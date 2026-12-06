#!/usr/bin/env python3
"""
report_stats.py — Generate the methodology block for a report.  v1.1.0
(stdlib only)

Usage:
  python3 report_stats.py --ledger evidence.jsonl [--verify verify.json]
                          --queries N --rounds N --topic "..." [--mode general]

v1.1.0 fixes:
  * "Sources read" now counts distinct URLs and distinct registrable domains,
    not ledger rows (one page can yield five entries; it is still one source).
  * Contradictions are reported as flags + unresolved, using the adjudication
    state from verify.json, instead of implying zero conflicts exist.
  * --verify is optional: a missing verification step is stated, not crashed on.
  * Dates use the local timezone of the machine doing the research.
  * Retracted entries and unreadable lines are excluded and disclosed.
"""
import argparse
import json
import sys
from datetime import datetime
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


def registrable(host):
    h = (host or '').strip('.').lower()
    parts = h.split('.')
    if len(parts) <= 2:
        return h
    if '.'.join(parts[-2:]) in SUFFIX2:
        return '.'.join(parts[-3:])
    return '.'.join(parts[-2:])


def load_ledger(path):
    entries, retracted, bad = [], set(), 0
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                bad += 1
                continue
            if not isinstance(rec, dict):
                bad += 1
                continue
            if rec.get('type') == 'retraction':
                if rec.get('id'):
                    retracted.add(rec['id'])
                continue
            if rec.get('claim') and rec.get('url'):
                entries.append(rec)
            else:
                bad += 1
    live = [e for e in entries if e.get('id') not in retracted]
    return live, len(retracted), bad


def main():
    ap = argparse.ArgumentParser(description='Generate methodology block')
    ap.add_argument('--ledger', required=True)
    ap.add_argument('--verify', help='verify.json (optional)')
    ap.add_argument('--queries', type=int, required=True)
    ap.add_argument('--rounds', type=int, required=True)
    ap.add_argument('--topic', required=True)
    ap.add_argument('--mode', default='general',
                    help='technical|academic|business|market|general')
    args = ap.parse_args()

    if args.queries < 0 or args.rounds < 0:
        print('ERROR: --queries and --rounds must be >= 0', file=sys.stderr)
        return 2

    try:
        entries, retracted, bad = load_ledger(args.ledger)
    except FileNotFoundError:
        print('ERROR: ledger not found: %s' % args.ledger, file=sys.stderr)
        return 2

    verify = None
    if args.verify:
        try:
            with open(args.verify, 'r', encoding='utf-8') as f:
                verify = json.load(f)
        except FileNotFoundError:
            print('WARNING: verify file not found (%s); methodology will say verification '
                  'was not run.' % args.verify, file=sys.stderr)
        except json.JSONDecodeError as e:
            print('ERROR: verify file is not valid JSON: %s' % e, file=sys.stderr)
            return 2

    urls, domains, subqs, tiers, ages = set(), set(), set(), set(), []
    for e in entries:
        urls.add(e['url'])
        host = (urlparse(e['url']).hostname or '').lower()
        domains.add(registrable(host))
        subqs.add(e.get('subq'))
        if e.get('tier'):
            tiers.add(e['tier'])
        if e.get('published'):
            ages.append(e['published'])

    out = ['## Methodology']
    out.append('- **Topic**: %s' % args.topic)
    out.append('- **Mode**: %s' % args.mode)
    out.append('- **Date**: %s' % datetime.now().astimezone().strftime('%Y-%m-%d'))
    out.append('- **Research rounds**: %d (of 3 allowed)' % args.rounds)
    out.append('- **Search queries issued**: %d' % args.queries)
    out.append('- **Sources read**: %d distinct URL(s) across %d registrable domain(s), '
               'recorded as %d ledger entr%s'
               % (len(urls), len(domains), len(entries),
                  'y' if len(entries) == 1 else 'ies'))
    out.append('- **Sub-questions addressed**: %d' % len([s for s in subqs if s]))
    if tiers:
        out.append('- **Source tiers (ledger annotations)**: %s' % ', '.join(sorted(tiers)))
    out.append('- **Evidence ledger**: append-only JSONL; every entry carries claim, verbatim '
               'quote, URL, sub-question tag and access date')
    out.append('- **Tools**: Hermes `web_search` / `web_extract`, plus stdlib scripts '
               '(source_score, evidence_ledger, verify_claims, coverage, cite_check, report_stats)')

    if verify:
        verified = len(verify.get('verified_claims', []))
        corroborated = len(verify.get('corroborated_claims', []))
        weak = len(verify.get('weak_source_claims', []))
        single = len(verify.get('single_source_claims', []))
        flags = len(verify.get('contradiction_pairs', []))
        unresolved = verify.get('unresolved_contradictions',
                                sum(1 for p in verify.get('contradiction_pairs', [])
                                    if p.get('unresolved', True)))
        scope = len(verify.get('scope_pairs', []))
        vgroups = verify.get('groups', [])
        vtiers = sorted({g.get('best_tier', 'unknown') for g in vgroups})
        if vtiers:
            out.append('- **Source tiers (verification)**: %s' % ', '.join(vtiers))
        out.append('- **Verification outcomes**:')
        out.append('  - VERIFIED (2+ registrable domains incl. t1/t2): %d' % verified)
        out.append('  - CORROBORATED (2+ domains, best tier >= t3): %d' % corroborated)
        out.append('  - WEAK_SOURCES (2+ domains but all t4/t5): %d' % weak)
        out.append('  - SINGLE_SOURCE: %d' % single)
        out.append('  - CONTRADICTION_REVIEW flags: %d (%d unresolved, %d adjudicated)'
                   % (flags, unresolved, flags - unresolved))
        out.append('  - SCOPE_DIFFERENCE (routed out of contradictions): %d' % scope)
        merged = verify.get('stats', {}).get('merged_groups')
        if merged:
            out.append('  - Paraphrase groups merged (variants listed in verify.json): %d' % merged)
    else:
        out.append('- **Verification**: not run (no verify.json supplied) — treat every claim '
                   'as single-source')

    disclosures = []
    if retracted:
        disclosures.append('%d retracted entr%s excluded'
                           % (retracted, 'y' if retracted == 1 else 'ies'))
    if bad:
        disclosures.append('%d unreadable ledger line(s) skipped' % bad)
    if len(domains) <= 2 and domains:
        disclosures.append('only %d registrable domain(s): corroboration is limited'
                           % len(domains))
    if disclosures:
        out.append('- **Disclosures**: %s' % '; '.join(disclosures))

    out.append('- **Limitations**: domain-tier heuristics; lexical contradiction detection '
               '(adjudicated by hand where flagged); coverage thresholds are policy, not proof')

    print('\n'.join(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
