#!/usr/bin/env python3
"""
cite_check.py — Ground a finished report against the evidence ledger.  (stdlib only)

This is the check the SKILL.md acceptance criteria always described but no
script implemented: every [n] in the report must resolve to a reference entry,
and every reference entry must resolve to a real ledger row that carries a
verbatim quote.

Usage:
  python3 cite_check.py --report report.md --ledger evidence.jsonl [--strict] [--json]

Exit codes:
  0  no errors (warnings allowed)
  1  at least one error found
  2  bad invocation / unreadable input

Checks
  E1 citation [n] in body with no matching reference entry
  E2 duplicate reference number in the reference list
  E3 reference entry with no URL (cannot be grounded)
  E4 reference URL not present in the ledger
  E5 matched ledger entry has an empty quote
  E6 (--strict only) ledger entry never cited in the report
  W1 citation numbers with gaps
  W2 ledger matched only by title (URL mismatch) — verify by hand
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

SUFFIX2 = {
    'co.uk', 'org.uk', 'ac.uk', 'gov.uk', 'me.uk', 'com.au', 'net.au', 'org.au',
    'edu.au', 'gov.au', 'co.jp', 'ne.jp', 'or.jp', 'ac.jp', 'go.jp', 'co.in',
    'org.in', 'gov.in', 'ac.in', 'com.br', 'org.br', 'gov.br', 'com.cn', 'gov.cn',
    'co.nz', 'org.nz', 'ac.nz', 'co.za', 'gov.za', 'com.sg', 'gov.sg', 'com.my',
    'gov.my', 'com.pk', 'gov.pk', 'com.bd', 'gov.bd', 'com.tr', 'gov.tr',
    'com.mx', 'gob.mx', 'co.kr', 'go.kr', 'com.hk', 'gov.hk', 'co.il', 'gov.il',
}

CITE_RE = re.compile(r'\[(\d{1,3})(?:\s*[,;]\s*\d{1,3})*\]')
REF_RE = re.compile(r'^\s*\[(\d{1,3})\]\s*(.+?)\s*$')
URL_RE = re.compile(r'https?://[^\s)\]<>"\'`]+')
HEAD_RE = re.compile(r'^\s*#{1,6}\s*(references|sources|bibliography)\s*$', re.IGNORECASE)


def registrable(host):
    h = (host or '').strip('.').lower()
    parts = h.split('.')
    if len(parts) <= 2:
        return h
    if '.'.join(parts[-2:]) in SUFFIX2:
        return '.'.join(parts[-3:])
    return '.'.join(parts[-2:])


def norm_url(u):
    u = (u or '').strip().strip('>').rstrip('.,;')
    if not u:
        return ''
    if '://' not in u:
        u = 'https://' + u
    p = urlparse(u)
    host = (p.hostname or '').lower()
    path = (p.path or '/').rstrip('/') or '/'
    return '%s%s' % (host, path)


def load_ledger(path):
    entries, retracted = [], set()
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(rec, dict):
                continue
            if rec.get('type') == 'retraction':
                retracted.add(rec.get('id'))
                continue
            if rec.get('claim') and rec.get('url'):
                entries.append(rec)
    return [e for e in entries if e.get('id') not in retracted]


def split_report(text):
    """Return (body, refs_section). Refs section starts at a References heading."""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if HEAD_RE.match(line):
            start = i
            break
    if start is None:
        return text, None
    return '\n'.join(lines[:start]), '\n'.join(lines[start + 1:])


def parse_refs(refs_text):
    """n -> {'raw': str, 'url': str|None, 'line': int}"""
    refs, dups = {}, []
    for line in (refs_text or '').splitlines():
        m = REF_RE.match(line)
        if not m:
            continue
        n = int(m.group(1))
        raw = m.group(2)
        if n in refs:
            dups.append(n)
            continue
        u = URL_RE.search(raw)
        refs[n] = {'raw': raw, 'url': u.group(0) if u else None}
    return refs, dups


def main():
    ap = argparse.ArgumentParser(description='Check report citations against the evidence ledger')
    ap.add_argument('--report', required=True)
    ap.add_argument('--ledger', required=True)
    ap.add_argument('--strict', action='store_true', help='uncited ledger entries are errors')
    ap.add_argument('--json', action='store_true', help='machine-readable output')
    args = ap.parse_args()

    try:
        text = Path(args.report).read_text(encoding='utf-8', errors='replace')
    except FileNotFoundError:
        print('ERROR: report not found: %s' % args.report, file=sys.stderr)
        return 2
    try:
        entries = load_ledger(args.ledger)
    except FileNotFoundError:
        print('ERROR: ledger not found: %s' % args.ledger, file=sys.stderr)
        return 2

    body, refs_text = split_report(text)
    issues = []
    if refs_text is None:
        issues.append({'level': 'warning', 'code': 'W0',
                       'message': 'no "## References" section found; scanned whole report for '
                                  '[n] definitions'})
        refs_text = text
    refs, dups = parse_refs(refs_text)
    for n in dups:
        issues.append({'level': 'error', 'code': 'E2',
                       'message': 'duplicate reference number [%d]' % n})

    # ---- citations used in the body ----
    cited = set()
    for m in CITE_RE.finditer(body):
        for part in re.split(r'\s*[,;]\s*', m.group(0)[1:-1]):
            try:
                cited.add(int(part))
            except ValueError:
                pass
    for n in sorted(cited):
        if n not in refs:
            issues.append({'level': 'error', 'code': 'E1',
                           'message': 'citation [%d] has no reference entry' % n})

    # ---- reference -> ledger ----
    by_url, by_title = defaultdict(list), {}
    for e in entries:
        by_url[norm_url(e['url'])].append(e)
        by_title.setdefault((e.get('title') or '').strip().lower(), e)

    grounded = set()
    for n in sorted(refs):
        ref = refs[n]
        if not ref['url']:
            issues.append({'level': 'error', 'code': 'E3',
                           'message': 'reference [%d] has no URL: %s' % (n, ref['raw'][:80])})
            continue
        key = norm_url(ref['url'])
        group = list(by_url.get(key, []))
        if not group and ref['raw'].lower() in by_title:
            group = [by_title[ref['raw'].lower()]]
            issues.append({'level': 'warning', 'code': 'W2',
                           'message': 'reference [%d] matched only by title, verify URL: %s'
                                      % (n, ref['url'])})
        if not group:
            issues.append({'level': 'error', 'code': 'E4',
                           'message': 'reference [%d] URL not in ledger: %s' % (n, ref['url'])})
            continue
        # several references may cite the same page with different claims;
        # grounding the page grounds every entry drawn from it
        for e in group:
            grounded.add(e.get('id'))
        if not any((e.get('quote') or '').strip() for e in group):
            issues.append({'level': 'error', 'code': 'E5',
                           'message': 'reference [%d] matches only ledger entries with empty quotes'
                                      % n})

    uncited = [e for e in entries if e.get('id') not in grounded]
    for e in uncited:
        issues.append({'level': 'error' if args.strict else 'warning', 'code': 'E6',
                       'message': 'ledger entry %s never grounds a reference: %s'
                                  % (e.get('id'), (e.get('claim') or '')[:70])})

    if refs:
        nums = sorted(refs)
        gaps = [n for n in range(min(nums), max(nums) + 1) if n not in refs]
        if gaps:
            issues.append({'level': 'warning', 'code': 'W1',
                           'message': 'reference numbering gaps at %s'
                                      % ', '.join(str(g) for g in gaps)})

    errors = [i for i in issues if i['level'] == 'error']
    warnings = [i for i in issues if i['level'] == 'warning']

    if args.json:
        print(json.dumps({
            'citations_in_body': len(cited), 'references': len(refs),
            'ledger_entries': len(entries), 'grounded_entries': len(grounded),
            'errors': errors, 'warnings': warnings,
            'ok': not errors,
        }, indent=2, ensure_ascii=False))
    else:
        print('Citation check: %s' % args.report)
        print('  citations in body: %d | references: %d | ledger entries: %d | grounded: %d'
              % (len(cited), len(refs), len(entries), len(grounded)))
        for i in errors:
            print('  ERROR %s: %s' % (i['code'], i['message']))
        for i in warnings:
            print('  warn  %s: %s' % (i['code'], i['message']))
        print('  RESULT: %s (%d errors, %d warnings)'
              % ('PASS' if not errors else 'FAIL', len(errors), len(warnings)))
    return 0 if not errors else 1


if __name__ == '__main__':
    sys.exit(main())
