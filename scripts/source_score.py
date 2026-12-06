#!/usr/bin/env python3
"""
source_score.py — Tier-based URL scoring (stdlib only).

Usage:
  python3 source_score.py "https://example.com" [--file urls.txt] [--out scores.csv] [--json]
"""
import argparse
import csv
import json
import re
import sys
from urllib.parse import urlparse

# Tier rules: domain suffix / pattern -> (tier_name, base_score)
TIER_RULES = [
    (r'\.gov(\..+)?$', ('t1_authoritative', 100)),
    (r'\.edu(\..+)?$', ('t1_authoritative', 100)),
    (r'\.mil(\..+)?$', ('t1_authoritative', 100)),
    (r'\.int(\..+)?$', ('t1_authoritative', 100)),
    (r'(who|un|oecd|imf|ietf|w3c|iso)\.org', ('t1_authoritative', 100)),
    (r'sec\.gov', ('t1_authoritative', 100)),
    (r'edgar\.sec\.gov', ('t1_authoritative', 100)),
    (r'arxiv\.org', ('t2_academic', 80)),
    (r'pubmed\.ncbi\.nlm\.nih\.gov', ('t2_academic', 80)),
    (r'doi\.org', ('t2_academic', 80)),
    (r'ieee\.org', ('t2_academic', 80)),
    (r'acm\.org', ('t2_academic', 80)),
    (r'(springer|elsevier|wiley|jstor)\.(com|org)', ('t2_academic', 80)),
    (r'semanticscholar\.org', ('t2_academic', 80)),
    (r'(reuters|apnews|bloomberg|ft|wsj|bbc|theguardian|economist|npr|dw)\.com', ('t3_major_media', 60)),
    (r'(reuters|apnews|bloomberg|ft|wsj|bbc|theguardian|economist|npr|dw)\.org', ('t3_major_media', 60)),
    (r'wikipedia\.org', ('t4_general', 40)),
]

DEFAULT_TIER = ('t4_general', 40)
T5_PATTERNS = [r'reddit\.com', r'news\.ycombinator\.com', r'stackoverflow\.com', r'quora\.com', r'x\.com', r'twitter\.com', r'youtube\.com']


def score_url(url: str) -> dict:
    parsed = urlparse(url)
    domain = parsed.netloc.lower()
    path = parsed.path.lower()

    # Check T5 first (forums/social)
    for pattern in T5_PATTERNS:
        if re.search(pattern, domain):
            base_tier, base_score = 't5_forums_social', 20
            break
    else:
        # Check tier rules
        for pattern, (base_tier, base_score) in TIER_RULES:
            if re.search(pattern, domain) or re.search(pattern, path):
                break
        else:
            base_tier, base_score = DEFAULT_TIER

    # Modifiers
    score = base_score
    if parsed.scheme == 'https':
        score += 5
    # Date in URL pattern (YYYY/MM/DD or YYYY-MM-DD)
    if re.search(r'(20\d{2})[-/](0?[1-9]|1[0-2])[-/](0?[1-9]|[12]\d|3[01])', url):
        score += 5
    score = min(score, 100)

    return {
        'url': url,
        'domain': domain,
        'tier': base_tier,
        'score': score
    }


def main():
    ap = argparse.ArgumentParser(description='Score URLs by source tier')
    ap.add_argument('urls', nargs='*', help='URLs to score')
    ap.add_argument('--file', '-f', help='File with one URL per line')
    ap.add_argument('--out', '-o', help='Output CSV file')
    ap.add_argument('--json', action='store_true', help='Output JSON to stdout')
    args = ap.parse_args()

    urls = list(args.urls)
    if args.file:
        with open(args.file, 'r') as f:
            urls.extend([line.strip() for line in f if line.strip()])

    if not urls:
        ap.error('No URLs provided')

    results = [score_url(u) for u in urls]

    if args.json:
        json.dump(results, sys.stdout, indent=2)
        print()
    elif args.out:
        with open(args.out, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['url', 'domain', 'tier', 'score'])
            writer.writeheader()
            writer.writerows(results)
        print(f'Wrote {len(results)} scores to {args.out}')
    else:
        for r in results:
            print(f"{r['score']:3d}  {r['tier']:20s}  {r['url']}")


if __name__ == '__main__':
    main()