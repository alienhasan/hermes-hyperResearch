#!/usr/bin/env python3
"""
evidence_ledger.py — Append-only JSONL evidence ledger (stdlib only).  v1.1.0

Commands:
  init   <path> [--force]
  add    <path> --claim .. --url .. --title .. --quote .. --subq SQn --accessed YYYY-MM-DD
                 [--published YYYY-MM-DD] [--tier t1_authoritative] [--note ..]
  list   <path> [--subq SQ1] [--json] [--all]
  retract <path> <id> --reason "why"
  merge  <out> <in1> [<in2> ...]
  stats  <path>

v1.1.0 fixes:
  * Input validation: empty quotes, non-URLs, malformed dates and malformed
    sub-question tags are rejected instead of silently accepted.
  * Entry id hashes json([claim,url,quote,subq]) — the old "a|b|c" join could
    collide across fields, and omitting subq silently dropped legitimate reuse
    of one quote by a second sub-question.
  * init refuses to reuse a non-empty ledger unless --force (a new run on the
    same slug used to inherit stale evidence).
  * retract/merge/stats commands; tombstones are honoured by verify/coverage.
  * All files opened as UTF-8; argv containing surrogates (non-UTF-8 locale)
    is sanitised instead of crashing on write.
  * list tolerates structurally incomplete or corrupt lines.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, date, timezone
from pathlib import Path
from urllib.parse import urlparse

TIERS = ('t1_authoritative', 't2_academic', 't3_major_media', 't4_general',
         't5_forums_social', 'unknown')
SUBQ_RE = re.compile(r'^SQ(\d{1,3})$', re.IGNORECASE)
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def _clean(s):
    """Recover UTF-8 argv that a non-UTF-8 locale decoded as surrogates."""
    if s is None:
        return ''
    try:
        return s.encode('utf-8', 'surrogateescape').decode('utf-8', 'replace')
    except Exception:
        return str(s)


def compute_entry_id(entry):
    """Stable id over claim+url+quote+subq (JSON framing, no separator collisions)."""
    key = json.dumps([entry['claim'], entry['url'], entry['quote'], entry['subq']],
                     ensure_ascii=False, sort_keys=True).encode('utf-8')
    return hashlib.sha256(key).hexdigest()[:16]


def _fail(msg, code=2):
    print('ERROR: %s' % msg, file=sys.stderr)
    return code


def normalize_subq(raw):
    m = SUBQ_RE.match((raw or '').strip())
    return 'SQ%d' % int(m.group(1)) if m else None


def validate_date(raw, field):
    v = (raw or '').strip()
    if not DATE_RE.match(v):
        raise ValueError('%s must be YYYY-MM-DD (got %r)' % (field, raw))
    try:
        d = datetime.strptime(v, '%Y-%m-%d').date()
    except ValueError:
        raise ValueError('%s is not a real calendar date (got %r)' % (field, raw))
    return d


def normalize_url(raw):
    v = (raw or '').strip()
    if not v:
        raise ValueError('--url is empty')
    if '://' not in v:
        v = 'https://' + v
    p = urlparse(v)
    if p.scheme not in ('http', 'https'):
        raise ValueError('--url must be http(s), got %r' % raw)
    host = (p.hostname or '').strip('.')
    if not host or '.' not in host:
        raise ValueError('--url has no valid hostname: %r' % raw)
    return v


def load_records(path):
    """Return (entries, retracted_ids, errors). Tolerates corrupt/incomplete lines."""
    entries, retracted, errors = [], set(), []
    p = Path(path)
    if not p.exists():
        return entries, retracted, errors
    with open(p, 'r', encoding='utf-8', errors='replace') as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as e:
                errors.append('line %d: invalid JSON (%s)' % (lineno, e.msg))
                continue
            if not isinstance(rec, dict):
                errors.append('line %d: not a JSON object' % lineno)
                continue
            if rec.get('type') == 'retraction':
                if rec.get('id'):
                    retracted.add(rec['id'])
                continue
            missing = [k for k in ('claim', 'url', 'quote', 'subq') if not rec.get(k)]
            if missing:
                errors.append('line %d: missing %s' % (lineno, ', '.join(missing)))
                continue
            subq = normalize_subq(rec['subq'])
            if not subq:
                errors.append('line %d: invalid subq %r' % (lineno, rec['subq']))
                continue
            rec['subq'] = subq
            if not rec.get('id'):
                # hand-written or merged ledger: derive the deterministic id
                rec['id'] = compute_entry_id(rec)
            entries.append(rec)
    return entries, retracted, errors


def init_ledger(path, force=False):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.stat().st_size > 0 and not force:
        return _fail('%s already has evidence. Use a new run directory, or --force to '
                     'start a clean run (old evidence is destroyed).' % path)
    p.write_text('', encoding='utf-8')
    print('Initialized ledger at %s' % path)
    return 0


def _append(path, record):
    line = json.dumps(record, ensure_ascii=False) + '\n'
    with open(path, 'a', encoding='utf-8') as f:
        try:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            f.write(line)
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        except ImportError:      # Windows
            f.write(line)


def add_entry(path, args):
    claim = _clean(args.claim).strip()
    quote = _clean(args.quote).strip()
    title = _clean(args.title).strip()
    note = _clean(getattr(args, 'note', '') or '').strip()

    if not claim:
        return _fail('--claim is empty')
    if not quote:
        return _fail('--quote is empty. A claim without a verbatim quote is not evidence.')
    try:
        url = normalize_url(_clean(args.url))
    except ValueError as e:
        return _fail(str(e))
    subq = normalize_subq(_clean(args.subq))
    if not subq:
        return _fail('--subq must look like SQ1, SQ2, ... (got %r)' % args.subq)
    try:
        accessed = validate_date(_clean(args.accessed), '--accessed')
    except ValueError as e:
        return _fail(str(e))
    if accessed > date.today():
        return _fail('--accessed is in the future (%s); record the date you actually read it'
                     % accessed.isoformat())
    published = None
    if getattr(args, 'published', None):
        try:
            published = validate_date(args.published, '--published')
        except ValueError as e:
            return _fail(str(e))
        if published > accessed:
            return _fail('--published (%s) is after --accessed (%s)'
                         % (published.isoformat(), accessed.isoformat()))
    tier = getattr(args, 'tier', None)
    if tier and tier not in TIERS:
        return _fail('--tier must be one of %s' % ', '.join(TIERS))

    entry = {
        'id': '',
        'claim': claim,
        'url': url,
        'title': title,
        'quote': quote,
        'subq': subq,
        'accessed': accessed.isoformat(),
        'added': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
    }
    if published:
        entry['published'] = published.isoformat()
    if tier:
        entry['tier'] = tier
    if note:
        entry['note'] = note
    entry['id'] = compute_entry_id(entry)

    entries, retracted, _ = load_records(path)
    for existing in entries:
        if existing.get('id') == entry['id']:
            print('Duplicate entry skipped (id=%s, subq=%s)' % (entry['id'], entry['subq']))
            return 0

    _append(path, entry)
    print('Added entry %s for %s' % (entry['id'], entry['subq']))
    if len(quote) < 10:
        print('WARNING: quote is only %d chars — make sure it is verbatim and specific'
              % len(quote), file=sys.stderr)
    return 0


def list_entries(path, subq_filter=None, as_json=False, include_all=False):
    entries, retracted, errors = load_records(path)
    for e in errors:
        print('WARNING: skipped %s' % e, file=sys.stderr)
    if not Path(path).exists():
        print('Ledger not found: %s' % path)
        return 0
    if subq_filter:
        want = normalize_subq(subq_filter) or subq_filter.upper()
        entries = [e for e in entries if e.get('subq') == want]
    if not include_all:
        entries = [e for e in entries if e.get('id') not in retracted]

    if as_json:
        json.dump(entries, sys.stdout, indent=2, ensure_ascii=False)
        print()
        return 0

    for e in entries:
        claim = e.get('claim', '')
        quote = e.get('quote', '')
        flag = ' [RETRACTED]' if e.get('id') in retracted else ''
        print('[%s] %s%s | %s' % (e.get('id'), e.get('subq'), flag, claim[:90]))
        print('    Source: %s (%s)' % (e.get('title') or 'untitled', e.get('url')))
        print('    Quote: %s%s' % (quote[:130], '…' if len(quote) > 130 else ''))
        print()
    print('%d entr%s shown (%d retracted)' % (len(entries), 'y' if len(entries) == 1 else 'ies',
                                              len(retracted)))
    return 0


def retract_entry(path, entry_id, reason):
    entries, retracted, _ = load_records(path)
    if not any(e.get('id') == entry_id for e in entries):
        return _fail('no entry with id %s in %s' % (entry_id, path))
    if entry_id in retracted:
        print('Entry %s is already retracted' % entry_id)
        return 0
    _append(path, {
        'type': 'retraction',
        'id': entry_id,
        'reason': _clean(reason).strip(),
        'added': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
    })
    print('Retracted %s (%s)' % (entry_id, reason))
    return 0


def merge_ledgers(out, inputs):
    seen, merged, stats = set(), [], []
    for src in inputs:
        entries, retracted, errors = load_records(src)
        for e in entries:
            if e.get('id') in retracted:
                continue
            if e['id'] in seen:
                continue
            seen.add(e['id'])
            merged.append(e)
        stats.append('%s: %d kept, %d retracted, %d bad lines'
                     % (src, len(entries) - len([x for x in entries if x.get('id') in retracted]),
                        len(retracted), len(errors)))
    tmp = Path(out).with_suffix('.tmp')
    tmp.parent.mkdir(parents=True, exist_ok=True)
    with open(tmp, 'w', encoding='utf-8') as f:
        for e in merged:
            f.write(json.dumps(e, ensure_ascii=False) + '\n')
    os.replace(tmp, out)
    for s in stats:
        print('  ' + s)
    print('Merged %d unique entries into %s' % (len(merged), out))
    return 0


def print_stats(path):
    entries, retracted, errors = load_records(path)
    if not Path(path).exists():
        return _fail('ledger not found: %s' % path)
    subqs, domains, empty = set(), set(), 0
    for e in entries:
        if e['id'] in retracted:
            continue
        subqs.add(e.get('subq'))
        host = (urlparse(e.get('url', '')).hostname or '').lower()
        domains.add(host)
        if not (e.get('quote') or '').strip():
            empty += 1
    live = [e for e in entries if e['id'] not in retracted]
    print('Ledger: %s' % path)
    print('  entries: %d live / %d total (%d retracted, %d unreadable lines)'
          % (len(live), len(entries), len(retracted), len(errors)))
    print('  sub-questions: %s' % (', '.join(sorted(x for x in subqs if x)) or 'none'))
    print('  distinct hosts: %d' % len(domains))
    print('  empty quotes: %d' % empty)
    return 0


def main():
    ap = argparse.ArgumentParser(description='Evidence ledger CLI')
    sub = ap.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('init', help='Create/clear a ledger')
    p.add_argument('path')
    p.add_argument('--force', action='store_true', help='overwrite a non-empty ledger')

    p = sub.add_parser('add', help='Add an evidence entry')
    p.add_argument('path')
    p.add_argument('--claim', required=True)
    p.add_argument('--url', required=True)
    p.add_argument('--title', required=True)
    p.add_argument('--quote', required=True)
    p.add_argument('--subq', required=True)
    p.add_argument('--accessed', required=True, help='YYYY-MM-DD')
    p.add_argument('--published', help='YYYY-MM-DD, when the source was published')
    p.add_argument('--tier', help='t1_authoritative..t5_forums_social (optional annotation)')
    p.add_argument('--note', help='free-text note, e.g. "sentiment only"')

    p = sub.add_parser('list', help='List entries')
    p.add_argument('path')
    p.add_argument('--subq')
    p.add_argument('--json', action='store_true')
    p.add_argument('--all', action='store_true', help='include retracted entries')

    p = sub.add_parser('retract', help='Tombstone an entry (never deletes history)')
    p.add_argument('path')
    p.add_argument('id')
    p.add_argument('--reason', required=True)

    p = sub.add_parser('merge', help='Merge subagent ledgers, deduping by id')
    p.add_argument('out')
    p.add_argument('inputs', nargs='+')

    p = sub.add_parser('stats', help='Ledger health summary')
    p.add_argument('path')

    args = ap.parse_args()

    if args.cmd == 'init':
        return init_ledger(args.path, args.force)
    if args.cmd == 'add':
        return add_entry(args.path, args)
    if args.cmd == 'list':
        return list_entries(args.path, args.subq, args.json, args.all)
    if args.cmd == 'retract':
        return retract_entry(args.path, args.id, args.reason)
    if args.cmd == 'merge':
        return merge_ledgers(args.out, args.inputs)
    if args.cmd == 'stats':
        return print_stats(args.path)
    return 2


if __name__ == '__main__':
    sys.exit(main())
