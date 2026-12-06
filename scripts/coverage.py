#!/usr/bin/env python3
"""
coverage.py — Gap analysis between research plan and evidence ledger (stdlib only).

Usage:
  python3 coverage.py --plan plan.md --ledger evidence.jsonl --out coverage.json
"""
import argparse
import json
import re
import sys
from collections import defaultdict


def parse_plan(plan_path: str) -> list:
    """Extract sub-questions from plan.md (lines starting with SQ1:, SQ2:, etc.)"""
    subqs = []
    with open(plan_path, 'r') as f:
        for line in f:
            line = line.strip()
            m = re.match(r'^\d*\.?\s*(SQ\d+):\s*(.+)', line, re.IGNORECASE)
            if m:
                subqs.append({'tag': m.group(1).upper(), 'question': m.group(2).strip()})
    return subqs


def load_ledger(ledger_path: str) -> dict:
    """Load ledger and count entries per sub-question."""
    counts = defaultdict(int)
    domains_per_sq = defaultdict(set)
    with open(ledger_path, 'r') as f:
        for line in f:
            try:
                e = json.loads(line)
                subq = e.get('subq', '').upper()
                if subq:
                    counts[subq] += 1
                    # Extract domain
                    from urllib.parse import urlparse
                    domain = urlparse(e['url']).netloc
                    domains_per_sq[subq].add(domain)
            except json.JSONDecodeError:
                pass
    return {'counts': counts, 'domains': domains_per_sq}


def assess_coverage(subqs: list, ledger_data: dict) -> dict:
    """Assess coverage per sub-question."""
    results = []
    for sq in subqs:
        tag = sq['tag']
        count = ledger_data['counts'].get(tag, 0)
        domain_count = len(ledger_data['domains'].get(tag, set()))

        if count == 0:
            status = 'gap'
        elif count < 2 or domain_count < 2:
            status = 'weak'
        else:
            status = 'covered'

        results.append({
            'subq': tag,
            'question': sq['question'],
            'entries': count,
            'domains': domain_count,
            'status': status
        })

    return {
        'per_subq': results,
        'summary': {
            'total': len(subqs),
            'covered': sum(1 for r in results if r['status'] == 'covered'),
            'weak': sum(1 for r in results if r['status'] == 'weak'),
            'gap': sum(1 for r in results if r['status'] == 'gap')
        }
    }


def main():
    ap = argparse.ArgumentParser(description='Coverage analysis')
    ap.add_argument('--plan', required=True)
    ap.add_argument('--ledger', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()

    subqs = parse_plan(args.plan)
    if not subqs:
        print('ERROR: No sub-questions found in plan (expected lines like "SQ1: ...")')
        sys.exit(1)

    ledger_data = load_ledger(args.ledger)
    coverage = assess_coverage(subqs, ledger_data)

    with open(args.out, 'w') as f:
        json.dump(coverage, f, indent=2)

    print(f'Coverage analysis → {args.out}')
    for r in coverage['per_subq']:
        print(f"  {r['subq']}: {r['status'].upper()} (entries={r['entries']}, domains={r['domains']})")
    print(f"  Summary: {coverage['summary']}")


if __name__ == '__main__':
    main()