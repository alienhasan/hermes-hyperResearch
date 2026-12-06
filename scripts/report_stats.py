#!/usr/bin/env python3
"""
report_stats.py — Generate methodology block for report (stdlib only).

Usage:
  python3 report_stats.py --ledger evidence.jsonl --verify verify.json --queries 12 --rounds 2 --topic "Solid-state batteries"
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from urllib.parse import urlparse


def main():
    ap = argparse.ArgumentParser(description='Generate methodology block')
    ap.add_argument('--ledger', required=True)
    ap.add_argument('--verify', required=True)
    ap.add_argument('--queries', type=int, required=True)
    ap.add_argument('--rounds', type=int, required=True)
    ap.add_argument('--topic', required=True)
    args = ap.parse_args()

    # Load ledger
    entries = []
    with open(args.ledger, 'r') as f:
        for line in f:
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                pass

    # Load verification
    with open(args.verify, 'r') as f:
        verify = json.load(f)

    # Compute stats
    domains = set()
    subqs = set()
    tiers = set()
    for e in entries:
        domain = urlparse(e['url']).netloc
        domains.add(domain)
        subqs.add(e.get('subq', ''))
    for g in verify.get('groups', []):
        tiers.add(g.get('best_tier', 'unknown'))

    # Verdict counts
    verified = len(verify.get('verified_claims', []))
    corroborated = len(verify.get('corroborated_claims', []))
    single = len(verify.get('single_source_claims', []))
    contradictions = len(verify.get('contradiction_pairs', []))

    # Output methodology block
    out = []
    out.append("## Methodology")
    out.append(f"- **Topic**: {args.topic}")
    out.append(f"- **Date**: {datetime.now(timezone.utc).strftime('%Y-%m-%d')}")
    out.append(f"- **Research rounds**: {args.rounds}")
    out.append(f"- **Search queries issued**: {args.queries}")
    out.append(f"- **Sources read (full extraction)**: {len(entries)} entries from {len(domains)} domains")
    out.append(f"- **Sub-questions addressed**: {len(subqs)}")
    out.append(f"- **Source tiers represented**: {', '.join(sorted(tiers))}")
    out.append(f"- **Verification outcomes**:")
    out.append(f"  - VERIFIED (≥2 domains incl. t1/t2): {verified}")
    out.append(f"  - CORROBORATED (≥2 domains): {corroborated}")
    out.append(f"  - SINGLE_SOURCE: {single}")
    out.append(f"  - CONTRADICTION_REVIEW flags: {contradictions}")
    out.append(f"- **Evidence ledger**: append-only JSONL with claim, verbatim quote, URL, sub-question tag, access date")
    out.append(f"- **Tools**: Hermes `web_search`/`web_extract`, stdlib verification scripts (source_score, evidence_ledger, verify_claims, coverage)")
    out.append(f"- **Limitations**: domain-tier heuristics; lexical contradiction detection; subagent file-concat merge")

    print('\n'.join(out))


if __name__ == '__main__':
    main()