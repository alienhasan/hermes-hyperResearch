#!/usr/bin/env python3
"""
source_score.py — Tier-based URL scoring (stdlib only).  v1.1.0

Behaviour changes from 1.0.0 (all bug fixes, see CHANGELOG):
  * Rules match the HOSTNAME only, never the path. Prior versions searched the
    path too, so /files/report.gov promoted a blog to t1.
  * Patterns are domain-boundary anchored. Prior versions used unanchored
    re.search, so netflix.com matched "x.com" (t5), swift.com matched "ft.com"
    (t3), sun.org matched "un.org" (t1) and dropbox.com matched "x.com" (t5).
  * Domain table is data with apex + subdomain matching, so gov.uk (apex),
    www.gov.uk, ec.europa.eu and news.reuters.com are all classified sensibly.
  * Emits the registrable domain so verification can group subdomains.
  * Emits matched_rule so every tier is auditable.
  * Non-URLs are rejected/skipped loudly instead of scoring as t4.

Usage:
  python3 source_score.py "https://example.com" [more ...] [--json]
  python3 source_score.py --file urls.txt --out scores.csv
"""
import argparse
import csv
import json
import re
import sys
from urllib.parse import urlparse

TIER_BASE = {
    't1_authoritative': 100,
    't2_academic': 80,
    't3_major_media': 60,
    't4_general': 40,
    't5_forums_social': 20,
}

# Apex domains; matching covers every subdomain. t1 first (most specific wins).
TIER_DOMAINS = [
    ('t1_authoritative', [
        # EU / intergovernmental / standards
        'europa.eu', 'un.org', 'who.int', 'worldbank.org', 'imf.org', 'oecd.org',
        'bis.org', 'wto.org', 'undp.org', 'unhcr.org', 'w3.org', 'ietf.org',
        'iso.org', 'ieee.org', 'unesco.org', 'fao.org', 'nato.int',
        # US federal
        'sec.gov', 'nih.gov', 'nasa.gov', 'cdc.gov', 'noaa.gov', 'nist.gov',
        'fda.gov', 'epa.gov', 'usda.gov', 'treasury.gov', 'state.gov',
        'federalreserve.gov', 'ftc.gov', 'bls.gov', 'census.gov', 'gao.gov',
        'congress.gov', 'supremecourt.gov', 'justice.gov', 'energy.gov', 'nsf.gov',
        # Other national / statistical
        'gov.uk', 'ons.gov.uk', 'nhs.uk', 'rbi.org.in', 'sebi.gov.in',
        'btrc.gov.bd', 'bangladesh.gov.bd', 'stats.gov.cn', 'e-stat.go.jp',
        'abs.gov.au', 'statcan.gc.ca',
        # Primary research institutions
        'cern.ch', 'nber.org',
    ]),
    ('t2_academic', [
        'arxiv.org', 'biorxiv.org', 'medrxiv.org', 'ssrn.com', 'doi.org',
        'pubmed.ncbi.nlm.nih.gov', 'ncbi.nlm.nih.gov', 'nature.com', 'science.org',
        'sciencedirect.com', 'springer.com', 'wiley.com', 'tandfonline.com',
        'sagepub.com', 'cambridge.org', 'oup.com', 'jstor.org',
        'ieeexplore.ieee.org', 'dl.acm.org', 'semanticscholar.org', 'openalex.org',
        'plos.org', 'frontiersin.org', 'mdpi.com', 'cell.com', 'thelancet.com',
        'nejm.org', 'bmj.com', 'jamanetwork.com',
    ]),
    ('t3_major_media', [
        'reuters.com', 'apnews.com', 'bloomberg.com', 'ft.com', 'wsj.com',
        'bbc.co.uk', 'bbc.com', 'theguardian.com', 'economist.com', 'npr.org',
        'dw.com', 'aljazeera.com', 'nytimes.com', 'washingtonpost.com',
        'politico.com', 'axios.com', 'cnbc.com', 'latimes.com', 'spiegel.de',
        'lemonde.fr', 'asahi.com', 'scmp.com', 'thehindu.com', 'dawn.com',
        'thedailystar.net', 'bdnews24.com',
    ]),
    ('t5_forums_social', [
        'reddit.com', 'news.ycombinator.com', 'stackoverflow.com',
        'stackexchange.com', 'quora.com', 'x.com', 'twitter.com', 'youtube.com',
        'tiktok.com', 'facebook.com', 'instagram.com', 'linkedin.com',
        'discourse.org', 'producthunt.com', 'zhihu.com', 'weibo.com', 'v2ex.com',
    ]),
]

# TLD-shaped rules, hostname only, boundary anchored.
GENERIC_T1 = [
    re.compile(r'(^|\.)gov(\.[a-z]{2,3})?$'),
    re.compile(r'(^|\.)mil(\.[a-z]{2,3})?$'),
    re.compile(r'(^|\.)edu(\.[a-z]{2,3})?$'),
    re.compile(r'(^|\.)ac\.[a-z]{2}$'),
    re.compile(r'(^|\.)int$'),
]

# Second-level public suffixes (registrable domain = 3 labels).
SUFFIX2 = {
    'co.uk', 'org.uk', 'ac.uk', 'gov.uk', 'me.uk', 'ltd.uk', 'plc.uk',
    'com.au', 'net.au', 'org.au', 'edu.au', 'gov.au', 'id.au',
    'co.jp', 'ne.jp', 'or.jp', 'ac.jp', 'go.jp',
    'co.in', 'net.in', 'org.in', 'gov.in', 'ac.in', 'firm.in',
    'com.br', 'net.br', 'org.br', 'gov.br',
    'com.cn', 'net.cn', 'org.cn', 'gov.cn', 'edu.cn',
    'co.nz', 'org.nz', 'govt.nz', 'ac.nz',
    'co.za', 'org.za', 'gov.za', 'ac.za',
    'com.sg', 'edu.sg', 'gov.sg', 'com.my', 'gov.my', 'com.pk', 'gov.pk',
    'com.bd', 'gov.bd', 'com.tr', 'gov.tr', 'com.mx', 'gob.mx',
    'gv.at', 'or.at', 'co.kr', 'go.kr', 'or.kr', 'com.hk', 'gov.hk',
    'co.il', 'gov.il', 'com.sa', 'gov.sa', 'com.eg', 'gov.eg',
}

HOST_RE = re.compile(r'^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$')
IPV4_RE = re.compile(r'^\d{1,3}(?:\.\d{1,3}){3}$')


def registrable_domain(host):
    """Approximate eTLD+1, stdlib only. news.reuters.com -> reuters.com."""
    h = (host or '').strip('.').lower()
    if not h or IPV4_RE.match(h):
        return h
    parts = h.split('.')
    if len(parts) <= 2:
        return h
    if '.'.join(parts[-2:]) in SUFFIX2:
        return '.'.join(parts[-3:])
    return '.'.join(parts[-2:])


def parse_host(url):
    """Validated lowercase hostname, or None. Accepts scheme-less input."""
    raw = (url or '').strip()
    if not raw:
        return None
    if '://' not in raw:
        raw = 'https://' + raw
    try:
        p = urlparse(raw)
    except ValueError:
        return None
    host = (p.hostname or '').strip('.').lower()
    if not host:
        return None
    if host == 'localhost' or IPV4_RE.match(host) or HOST_RE.match(host):
        return host
    return None


def _domain_hit(host, domain):
    return host == domain or host.endswith('.' + domain)


def classify(host):
    """Return (tier, matched_rule). Tier is a prior, never a verdict."""
    for tier, domains in TIER_DOMAINS:
        for d in domains:
            if _domain_hit(host, d):
                return tier, d
    for rx in GENERIC_T1:
        if rx.search(host):
            return 't1_authoritative', rx.pattern
    return 't4_general', 'default'


def score_url(url):
    """Score one URL. Raises ValueError for non-URLs."""
    host = parse_host(url)
    if not host:
        raise ValueError('not a URL: %r' % (url,))
    tier, rule = classify(host)
    raw = url.strip()
    normalized = raw if '://' in raw else 'https://' + raw

    score = TIER_BASE[tier]
    if normalized.startswith('https://'):
        score += 5
    if re.search(r'(20\d{2})[-/](0?[1-9]|1[0-2])[-/](0?[1-9]|[12]\d|3[01])', normalized):
        score += 5
    score = min(score, 100)

    return {
        'url': normalized,
        'domain': host,
        'registrable': registrable_domain(host),
        'tier': tier,
        'score': score,
        'matched_rule': rule,
    }


def main():
    ap = argparse.ArgumentParser(description='Score URLs by source tier (hostname-anchored)')
    ap.add_argument('urls', nargs='*', help='URLs to score')
    ap.add_argument('--file', '-f', help='File with one URL per line (# comments allowed)')
    ap.add_argument('--out', '-o', help='Output CSV file')
    ap.add_argument('--json', action='store_true', help='Output JSON to stdout')
    args = ap.parse_args()

    candidates = list(args.urls)
    if args.file:
        try:
            with open(args.file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    candidates.append(line)
        except FileNotFoundError:
            print('ERROR: file not found: %s' % args.file, file=sys.stderr)
            return 2

    if not candidates:
        ap.error('No URLs provided')

    results, skipped = [], []
    for u in candidates:
        try:
            results.append(score_url(u))
        except ValueError as e:
            skipped.append(str(e))

    if skipped:
        print('WARNING: skipped %d invalid line(s): %s'
              % (len(skipped), '; '.join(skipped[:3])), file=sys.stderr)

    if not results:
        print('ERROR: no valid URLs to score', file=sys.stderr)
        return 2

    if args.json:
        json.dump(results, sys.stdout, indent=2, ensure_ascii=False)
        print()
    elif args.out:
        fields = ['url', 'domain', 'registrable', 'tier', 'score', 'matched_rule']
        with open(args.out, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(results)
        print('Wrote %d scores to %s' % (len(results), args.out))
    else:
        for r in results:
            print('%3d  %-20s %-24s %s' % (r['score'], r['tier'], r['matched_rule'], r['url']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
