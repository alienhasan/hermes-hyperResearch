#!/usr/bin/env python3
"""
coverage.py — Gap analysis between research plan and evidence ledger.  v1.1.0
(stdlib only)

Usage:
  python3 coverage.py --plan plan.md --ledger evidence.jsonl --out coverage.json
                      [--min-entries 3] [--min-domains 2] [--scores scores.csv]

v1.1.0 fixes:
  * "covered" now needs >=3 live evidence entries across >=2 registrable
    domains, matching the 3-8 sources per sub-question that Phases 2-3 require.
    (1.0.0 called two entries "covered", so under-sourced SQs passed.)
  * Entries with an empty quote count as invalid, not as coverage.
  * Ledger tags that are absent from the plan (orphans) are reported instead
    of silently dropped.
  * Plan parser accepts the usual markdown shapes: "SQ1:", "- SQ1 —",
    "**SQ1:**", "1. SQ1:", "### SQ1 —".
  * Retractions are skipped; corrupt lines are counted.
  * Missing plan/ledger produce a clean error instead of a traceback.
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from urllib.parse import urlparse

SUFFIX2 = {
    'co.uk', 'org.uk', 'ac.uk', 'gov.uk', 'me.uk', 'com.au', 'net.au', 'org.au',
    'edu.au', 'gov.au', 'co.jp', 'ne.jp', 'or.jp', 'ac.jp', 'go.jp', 'co.in',
    'net.in', 'org.in', 'gov.in', 'ac.in', 'com.br', 'net.br', 'org.br', 'gov.br',
    'com.cn', 'net.cn', 'org.cn', 'gov.cn', 'edu.cn', 'co.nz', 'org.nz', 'govt.nz',
    'ac.nz', 'co.za', 'org.za', 'gov.za', 'ac.za', 'com.sg', 'edu.sg', 'gov.sg',
    'com.my', 'gov.my', 'com.pk', 'gov.pk', 'com.bd', 'gov.bd', 'com.tr', 'gov.tr',
    'com.mx', 'gob.mx', 'gv.at', 'or.at', 'co.kr', 'go.kr', 'or.kr', 'com.hk',
    'gov.hk', 'co.il', 'gov.il', 'com.sa', 'gov.sa', 'com.eg', 'gov.eg',
}

TAG_RE = re.compile(r'^(?:SQ|Q)\s*(\d{1,3})\b\s*[:.\-—–)]*\s*(.+)$', re.IGNORECASE)


def registrable_domain(host):
    h = (host or '').strip('.').lower()
    if not h:
        return ''
    parts = h.split('.')
    if len(parts) <= 2:
        return h
    if '.'.join(parts[-2:]) in SUFFIX2:
        return '.'.join(parts[-3:])
    return '.'.join(parts[-2:])


def normalize_subq(raw):
    m = re.match(r'^SQ(\d{1,3})$', (raw or '').strip(), re.IGNORECASE)
    return 'SQ%d' % int(m.group(1)) if m else None


def parse_plan(plan_path):
    """Extract SQ tags. Returns (subqs, warnings)."""
    subqs, warnings, seen = [], [], set()
    with open(plan_path, 'r', encoding='utf-8', errors='replace') as f:
        for lineno, line in enumerate(f, 1):
            raw = line.strip()
            if not raw:
                continue
            s = re.sub(r'^[#>*•\-\+]+\s*', '', raw)
            s = re.sub(r'^\d+[.)]\s*', '', s)
            s = s.lstrip('*').strip()
            m = TAG_RE.match(s)
            if not m:
                continue
            tag = 'SQ%d' % int(m.group(1))
            question = m.group(2).strip().strip('*').strip()
            if not question:
                warnings.append('line %d: %s has no question text' % (lineno, tag))
                continue
            if tag in seen:
                warnings.append('line %d: duplicate tag %s' % (lineno, tag))
                continue
            seen.add(tag)
            subqs.append({'tag': tag, 'question': question})
    return subqs, warnings


def load_ledger(ledger_path):
    """Return per-SQ live/invalid counts, domains, tiers, retracted, errors."""
    counts = defaultdict(int)
    invalid = defaultdict(int)
    domains = defaultdict(set)
    tiers = defaultdict(list)
    retracted = set()
    bad_lines = 0
    orphans = set()

    with open(ledger_path, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                bad_lines += 1
                continue
            if not isinstance(e, dict):
                bad_lines += 1
                continue
            if e.get('type') == 'retraction':
                if e.get('id'):
                    retracted.add(e['id'])
                continue
            tag = normalize_subq(e.get('subq'))
            if not tag:
                orphans.add(str(e.get('subq')))
                continue
            if e.get('id') in retracted:
                continue
            if not (e.get('quote') or '').strip():
                invalid[tag] += 1
                continue
            counts[tag] += 1
            host = (urlparse(e.get('url') or '').hostname or '').lower()
            domains[tag].add(registrable_domain(host))
            if e.get('tier'):
                tiers[tag].append(e['tier'])
    return {
        'counts': counts, 'invalid': invalid, 'domains': domains, 'tiers': tiers,
        'retracted': retracted, 'bad_lines': bad_lines, 'orphans': orphans,
    }


def assess(subqs, data, min_entries, min_domains, scores_tier):
    results = []
    for sq in subqs:
        tag = sq['tag']
        count = data['counts'].get(tag, 0)
        domain_count = len(data['domains'].get(tag, set()))
        reasons = []

        if count == 0:
            status = 'gap'
            if data['invalid'].get(tag):
                reasons.append('%d entr(y/ies) with empty quote ignored'
                               % data['invalid'][tag])
        elif count < min_entries:
            status = 'weak'
            reasons.append('only %d source entr(y/ies), need %d' % (count, min_entries))
        elif domain_count < min_domains:
            status = 'weak'
            reasons.append('only %d domain(s), need %d' % (domain_count, min_domains))
        else:
            status = 'covered'

        sq_tiers = list(data['tiers'].get(tag, []))
        if scores_tier and sq_tiers and all(t == 't5_forums_social' for t in sq_tiers):
            status = 'weak' if status == 'covered' else status
            reasons.append('all sources are t5 (forums/social)')

        results.append({
            'subq': tag,
            'question': sq['question'],
            'entries': count,
            'invalid_entries': data['invalid'].get(tag, 0),
            'domains': domain_count,
            'status': status,
            'reasons': reasons,
        })

    planned = {r['subq'] for r in results}
    all_tags = {k for k in data['counts'] if k} | {k for k in data['invalid'] if k}
    orphans = sorted(all_tags - planned)

    return {
        'per_subq': results,
        'orphan_subqs': orphans,
        'unparsed_subq_values': sorted(data['orphans']),
        'summary': {
            'total': len(results),
            'covered': sum(1 for r in results if r['status'] == 'covered'),
            'weak': sum(1 for r in results if r['status'] == 'weak'),
            'gap': sum(1 for r in results if r['status'] == 'gap'),
            'retracted': len(data['retracted']),
            'bad_lines': data['bad_lines'],
            'min_entries': min_entries,
            'min_domains': min_domains,
        },
    }


def main():
    ap = argparse.ArgumentParser(description='Coverage analysis')
    ap.add_argument('--plan', required=True)
    ap.add_argument('--ledger', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--min-entries', type=int, default=3,
                    help='live evidence entries required for "covered" (default 3)')
    ap.add_argument('--min-domains', type=int, default=2,
                    help='distinct registrable domains required (default 2)')
    ap.add_argument('--scores', help='optional scores.csv, enables the t5-only check')
    args = ap.parse_args()

    try:
        subqs, warnings = parse_plan(args.plan)
    except FileNotFoundError:
        print('ERROR: plan not found: %s' % args.plan, file=sys.stderr)
        return 2
    except OSError as e:
        print('ERROR: cannot read plan %s: %s' % (args.plan, e), file=sys.stderr)
        return 2

    for w in warnings:
        print('WARNING: %s' % w, file=sys.stderr)
    if not subqs:
        print('ERROR: no sub-questions found in %s. Expected lines such as '
              '"SQ1: question" (also accepts "- SQ1 — question", "**SQ1:** question", '
              '"1. SQ1: question").' % args.plan, file=sys.stderr)
        return 2

    try:
        data = load_ledger(args.ledger)
    except FileNotFoundError:
        print('ERROR: ledger not found: %s (run evidence_ledger.py init/add first)'
              % args.ledger, file=sys.stderr)
        return 2
    except OSError as e:
        print('ERROR: cannot read ledger %s: %s' % (args.ledger, e), file=sys.stderr)
        return 2

    coverage = assess(subqs, data, args.min_entries, args.min_domains, bool(args.scores))

    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(coverage, f, indent=2, ensure_ascii=False)

    print('Coverage analysis → %s' % args.out)
    for r in coverage['per_subq']:
        extra = (' — ' + '; '.join(r['reasons'])) if r['reasons'] else ''
        print('  %s: %s (entries=%d, domains=%d)%s'
              % (r['subq'], r['status'].upper(), r['entries'], r['domains'], extra))
    if coverage['orphan_subqs']:
        print('  WARNING: ledger has tags not in the plan: %s'
              % ', '.join(coverage['orphan_subqs']), file=sys.stderr)
    s = coverage['summary']
    print('  Summary: covered=%d weak=%d gap=%d (need %d entries / %d domains)'
          % (s['covered'], s['weak'], s['gap'], s['min_entries'], s['min_domains']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
