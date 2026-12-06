#!/usr/bin/env python3
"""
verify_claims.py — Cross-source verification & contradiction detection (stdlib only).

Usage:
  python3 verify_claims.py <evidence.jsonl> --scores <scores.csv> --out <verify.json>
"""
import argparse
import csv
import json
import re
import sys
from collections import defaultdict


# Antonym/negation pairs for contradiction detection
ANTONYM_PAIRS = [
    (r'\bincrease[sd]?\b', r'\bdecrease[sd]?\b'),
    (r'\bgrow[sn]?\b', r'\bshrink[sn]?\b'),
    (r'\brise[sd]?\b', r'\bfall[sn]?\b'),
    (r'\bhigher\b', r'\blower\b'),
    (r'\bmore\b', r'\bless\b'),
    (r'\byes\b', r'\bno\b'),
    (r'\btrue\b', r'\bfalse\b'),
    (r'\bnot\b', r'\bis\b'),
    (r'\bno\b', r'\byes\b'),
    (r'\bcannot\b', r'\bcan\b'),
    (r'\bwill not\b', r'\bwill\b'),
    (r'\bfailed?\b', r'\bsucceed[eds]?\b'),
    (r'\bworse\b', r'\bbetter\b'),
    (r'\blost\b', r'\bwon\b'),
    (r'\bdecline[ds]?\b', r'\bimprove[ds]?\b'),
]


def load_scores(scores_path: str) -> dict:
    """Load domain -> tier mapping from scores.csv"""
    domain_tier = {}
    if scores_path:
        try:
            with open(scores_path, 'r') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    domain_tier[row['domain']] = row['tier']
        except FileNotFoundError:
            pass
    return domain_tier


def normalize_claim(text: str) -> str:
    """Normalize claim for comparison: lowercase, remove extra whitespace."""
    return re.sub(r'\s+', ' ', text.lower().strip())


def claims_similar(c1: str, c2: str, threshold: float = 0.5) -> bool:
    """Simple Jaccard similarity on word sets."""
    w1 = set(normalize_claim(c1).split())
    w2 = set(normalize_claim(c2).split())
    if not w1 or not w2:
        return False
    inter = len(w1 & w2)
    union = len(w1 | w2)
    return (inter / union) >= threshold


def has_antonym(c1: str, c2: str) -> bool:
    """Check if two claims contain antonym pairs."""
    c1_low = c1.lower()
    c2_low = c2.lower()
    for pos, neg in ANTONYM_PAIRS:
        if (re.search(pos, c1_low) and re.search(neg, c2_low)) or \
           (re.search(neg, c1_low) and re.search(pos, c2_low)):
            return True
    return False


def best_tier(tiers: list) -> str:
    """Return highest tier from a list (t1 > t2 > t3 > t4 > t5)."""
    order = {'t1_authoritative': 5, 't2_academic': 4, 't3_major_media': 3, 't4_general': 2, 't5_forums_social': 1}
    return max(tiers, key=lambda t: order.get(t, 0)) if tiers else 'unknown'


def main():
    ap = argparse.ArgumentParser(description='Verify claims across sources')
    ap.add_argument('ledger', help='evidence.jsonl path')
    ap.add_argument('--scores', help='scores.csv path')
    ap.add_argument('--out', required=True, help='Output verify.json')
    args = ap.parse_args()

    domain_tier = load_scores(args.scores)

    # Load ledger entries
    entries = []
    with open(args.ledger, 'r') as f:
        for line in f:
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                pass

    # Group by normalized claim
    claim_groups = defaultdict(list)
    for e in entries:
        key = normalize_claim(e['claim'])
        claim_groups[key].append(e)

    results = {
        'groups': [],
        'contradiction_pairs': [],
        'single_source_claims': [],
        'verified_claims': [],
        'corroborated_claims': []
    }

    for norm_claim, group in claim_groups.items():
        domains = set(e['url'].split('/')[2] for e in group if '://' in e['url'])
        tiers = [domain_tier.get(d, 't4_general') for d in domains]
        best = best_tier(tiers)

        group_info = {
            'claim': group[0]['claim'],
            'normalized': norm_claim,
            'sources': len(group),
            'domains': sorted(domains),
            'best_tier': best,
            'entries': [{'id': e['id'], 'url': e['url'], 'subq': e['subq']} for e in group]
        }

        if len(domains) >= 2 and best in ('t1_authoritative', 't2_academic'):
            group_info['verdict'] = 'VERIFIED'
            results['verified_claims'].append(group_info)
        elif len(domains) >= 2:
            group_info['verdict'] = 'CORROBORATED'
            results['corroborated_claims'].append(group_info)
        else:
            group_info['verdict'] = 'SINGLE_SOURCE'
            results['single_source_claims'].append(group_info)

        results['groups'].append(group_info)

    # Contradiction detection between groups
    group_list = results['groups']
    for i, g1 in enumerate(group_list):
        for g2 in group_list[i+1:]:
            if claims_similar(g1['normalized'], g2['normalized']) and has_antonym(g1['claim'], g2['claim']):
                results['contradiction_pairs'].append({
                    'claim_a': g1['claim'],
                    'claim_b': g2['claim'],
                    'sources_a': g1['domains'],
                    'sources_b': g2['domains'],
                    'verdict': 'CONTRADICTION_REVIEW'
                })

    with open(args.out, 'w') as f:
        json.dump(results, f, indent=2)

    print(f'Verification complete → {args.out}')
    print(f"  Groups: {len(results['groups'])} | VERIFIED: {len(results['verified_claims'])} | "
          f"CORROBORATED: {len(results['corroborated_claims'])} | "
          f"SINGLE_SOURCE: {len(results['single_source_claims'])} | "
          f"Contradictions: {len(results['contradiction_pairs'])}")


if __name__ == '__main__':
    main()