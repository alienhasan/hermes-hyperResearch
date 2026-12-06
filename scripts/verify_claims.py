#!/usr/bin/env python3
"""
verify_claims.py — Cross-source verification & contradiction detection.  v1.1.0
(stdlib only)

Usage:
  python3 verify_claims.py <evidence.jsonl> [--scores scores.csv]
                           --out verify.json [--adjudications adj.jsonl]

What changed in 1.1.0 (all bug fixes):
  * Domains are lowercased and collapsed to the registrable domain, so
    www.reuters.com / news.reuters.com / REUTERS.COM cannot manufacture
    "independent" corroboration from one publisher.
  * CORROBORATED now requires best tier >= t3, per the playbook. Two forums
    produce WEAK_SOURCES instead of a fact-level verdict.
  * A missing or stale scores.csv is reported loudly instead of silently
    downgrading every source to t4.
  * Contradiction detection rebuilt: negation is detected structurally next to
    a shared content word, antonym axes carry inflected forms (rose/fell,
    grew/faster), scope qualifiers ("in Europe" vs "in Asia") are separated
    into scope_pairs, and the meaningless not/is pair is gone.
  * Adjudications persist in adj.jsonl and survive re-runs; verify reports
    unresolved (not raw) contradiction counts.
  * Retracted ledger entries are excluded. Corrupt lines are reported, not
    silently dropped.
  * Candidate pairs come from a token inverted index instead of an O(n^2) scan.
"""
import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from urllib.parse import urlparse

# Reuse the exact same tier table as source_score.py so verification still knows
# what a domain is when scores.csv is missing. Imported, not copied — one table.
try:
    import os
    import sys as _sys
    _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    _sys.dont_write_bytecode = True          # do not litter the skill dir
    from source_score import classify as _auto_classify
except Exception:                       # pragma: no cover
    _auto_classify = None

TIER_ORDER = {
    't1_authoritative': 5, 't2_academic': 4, 't3_major_media': 3,
    't4_general': 2, 't5_forums_social': 1, 'unknown': 0,
}

# Same second-level suffix list as source_score.py (kept local: scripts are
# standalone by design, no package install).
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

STOPWORDS = set("""
a an the and or but if then than that this these those of in on at to for from by with
without into over under about across as is are was were be been being do does did done
has have had having it its their there here we you they he she i not no nor so such
also very more most less least much many few some any all each both either neither
can could may might must shall should will would up down out off again further once
which who whom whose what when where why how per via
""".split())

NEG_TOKENS = {'not', 'never', 'no', 'none', 'cannot', "can't", "isn't", "aren't",
              "wasn't", "weren't", "don't", "doesn't", "didn't", "won't", "nor"}

# Antonym axes: prefix stems, so inflections match (rises/rose/rising).
AXES = [
    ({'increas', 'rise', 'rose', 'risen', 'grow', 'grew', 'grown', 'expand',
      'gain', 'accelerat', 'surge', 'climb', 'soar', 'doubl', 'tripl', 'improv'},
     {'decreas', 'fall', 'fell', 'fallen', 'shrink', 'shrank', 'contract',
      'lose', 'lost', 'loss', 'drop', 'declin', 'reduc', 'slump', 'halve',
      'plummet', 'tumbl', 'worsen'}),
    ({'higher', 'more', 'faster', 'above', 'exceed', 'outpac'},
     {'lower', 'less', 'slower', 'below', 'under', 'lag'}),
    ({'legal', 'allowed', 'permitted', 'safe', 'effective', 'succeed',
      'succeeded', 'success', 'viable', 'possible', 'true'},
     {'illegal', 'prohibited', 'banned', 'unsafe', 'ineffective', 'fail',
      'failed', 'failure', 'unviable', 'impossible', 'false'}),
]

SCOPE_CAP = re.compile(r'\b(?:in|across|within|for|among|throughout|inside)\s+'
                       r'((?:the\s+)?[A-Z][\w&.\-]*(?:\s+[A-Z][\w&.\-]*){0,2})')
SCOPE_TIME = re.compile(r'\b(20\d{2}|Q[1-4]|H[12]|FY\d{2})\b')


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


def host_of(url):
    try:
        raw = url if '://' in url else 'https://' + url
        return (urlparse(raw).hostname or '').lower()
    except ValueError:
        return ''


def normalize_claim(text):
    return re.sub(r'\s+', ' ', (text or '').lower().strip())


def tokens(text):
    return re.findall(r"[a-z0-9][a-z0-9%.'\-]*", (text or '').lower())


def content_tokens(text):
    return [t for t in tokens(text) if len(t) > 1 and t not in STOPWORDS]


# --- paraphrase support -------------------------------------------------
# Canonical forms so the same finding worded differently still groups:
# "12 percent" -> "12pct", and a tight verb-family map. This table exists to
# recognise the SAME assertion, not to merge related findings — keep it small.
NUM_PCT = re.compile(r'(\d+(?:[.,]\d+)?)\s*(?:%|percent\b|per\s?cent\b)', re.IGNORECASE)
SYNONYMS = {
    'grew': 'increase', 'grow': 'increase', 'grows': 'increase', 'grown': 'increase',
    'rose': 'increase', 'rise': 'increase', 'rises': 'increase', 'risen': 'increase',
    'increased': 'increase', 'increases': 'increase', 'expanded': 'increase',
    'expands': 'increase', 'climbed': 'increase', 'surged': 'increase',
    'gained': 'increase', 'doubled': 'increase', 'tripled': 'increase',
    'fell': 'decrease', 'fall': 'decrease', 'falls': 'decrease', 'fallen': 'decrease',
    'declined': 'decrease', 'declines': 'decrease', 'decreased': 'decrease',
    'decreases': 'decrease', 'shrank': 'decrease', 'shrink': 'decrease',
    'dropped': 'decrease', 'contracted': 'decrease', 'slumped': 'decrease',
    'halved': 'decrease',
    'percentage': 'pct', 'percent': 'pct',
}


def canon_text(text):
    return NUM_PCT.sub(lambda m: m.group(1).replace(',', '') + 'pct', text or '')


def canon_tokens(text):
    return [SYNONYMS.get(t, t) for t in content_tokens(canon_text(text))]


def jaccard(a, b):
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def can_merge(a, b, threshold):
    """True when two claims assert the same thing (paraphrase-safe)."""
    ta, tb = canon_tokens(a['claim']), canon_tokens(b['claim'])
    if min(len(ta), len(tb)) < 4:
        return False
    ratio = len(ta) / float(len(tb))
    if ratio < 0.6 or ratio > 1.67:
        return False
    if scope_qualifiers(a['claim']) != scope_qualifiers(b['claim']):
        return False
    return jaccard(ta, tb) >= threshold


def _same(a, b):
    return a == b or (len(a) >= 4 and len(b) >= 4 and a[:4] == b[:4])


def shared_content(t1, t2):
    out = []
    for a in t1:
        for b in t2:
            if _same(a, b):
                out.append(a)
                break
    return out


def axis_polarity(toks_sets, axis):
    pos, neg = axis
    has_pos = any(any(t.startswith(p) for p in pos) for t in toks_sets)
    has_neg = any(any(t.startswith(n) for n in neg) for t in toks_sets)
    if has_pos and has_neg:
        return 0          # claim contradicts itself / discusses both sides
    return 1 if has_pos else (-1 if has_neg else 0)


def scope_qualifiers(text):
    q = set()
    for m in SCOPE_CAP.finditer(text or ''):
        q.add('cap:' + m.group(1).strip().lower())
    for m in SCOPE_TIME.finditer(text or ''):
        q.add('time:' + m.group(1).lower())
    return q


def negated_shared(text, shared):
    """True if a negation token sits immediately before a shared content word."""
    if not shared:
        return False
    toks = tokens(text)
    for i, t in enumerate(toks):
        if t in NEG_TOKENS or t.endswith("n't"):
            for cand in toks[i + 1:i + 4]:
                if cand in STOPWORDS:
                    continue
                if any(_same(cand, s) for s in shared):
                    return True
                break          # only the first content word after the negation
    return False


def pair_id(a_norm, b_norm):
    key = json.dumps(sorted([a_norm, b_norm]), ensure_ascii=False).encode('utf-8')
    return hashlib.sha256(key).hexdigest()[:12]


def load_scores(path):
    """host -> tier and registrable -> tier. Returns (maps, missing_file)."""
    host_tier, reg_tier, bad = {}, {}, []
    if not path:
        return (host_tier, reg_tier, bad), False
    try:
        with open(path, 'r', encoding='utf-8', newline='') as f:
            for row in csv.DictReader(f):
                host = (row.get('domain') or '').strip().lower()
                tier = (row.get('tier') or '').strip()
                if not host or tier not in TIER_ORDER:
                    bad.append(host or '?')
                    continue
                host_tier[host] = tier
                reg = (row.get('registrable') or '').strip().lower() or registrable_domain(host)
                reg_tier.setdefault(reg, tier)
    except FileNotFoundError:
        return (host_tier, reg_tier, bad), True
    return (host_tier, reg_tier, bad), False


def load_ledger(path):
    entries, retracted, errors = [], set(), []
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as e:
                errors.append('line %d: %s' % (lineno, e.msg))
                continue
            if not isinstance(rec, dict):
                errors.append('line %d: not an object' % lineno)
                continue
            if rec.get('type') == 'retraction':
                if rec.get('id'):
                    retracted.add(rec['id'])
                continue
            if not rec.get('claim') or not rec.get('url'):
                errors.append('line %d: missing claim/url' % lineno)
                continue
            entries.append(rec)
    return entries, retracted, errors


def load_adjudications(path):
    adj = {}
    if not path:
        return adj
    try:
        f = open(path, 'r', encoding='utf-8', errors='replace')
    except FileNotFoundError:
        return adj          # no adjudications recorded yet — first run
    with f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict) and rec.get('pair_id'):
                adj[rec['pair_id']] = rec
    return adj


def main():
    ap = argparse.ArgumentParser(description='Verify claims across sources')
    ap.add_argument('ledger', help='evidence.jsonl path')
    ap.add_argument('--scores', help='scores.csv path (recommended)')
    ap.add_argument('--adjudications', help='adj.jsonl of resolved contradiction pairs')
    ap.add_argument('--out', required=True, help='Output verify.json')
    ap.add_argument('--min-shared-tokens', type=int, default=2,
                    help='content words two claims must share to be contradiction candidates')
    ap.add_argument('--similarity-threshold', type=float, default=0.7,
                    help='Jaccard threshold for merging paraphrases (1.0 = exact only)')
    args = ap.parse_args()

    try:
        entries, retracted, errors = load_ledger(args.ledger)
    except FileNotFoundError:
        print('ERROR: ledger not found: %s' % args.ledger, file=sys.stderr)
        return 2

    try:
        (host_tier, reg_tier, bad_rows), scores_missing = load_scores(args.scores)
    except (OSError, UnicodeDecodeError) as e:
        print('ERROR: cannot read scores file %s: %s' % (args.scores, e), file=sys.stderr)
        return 2

    if args.scores and scores_missing:
        print('ERROR: scores file not found: %s (run source_score.py first)' % args.scores,
              file=sys.stderr)
        return 2
    if not args.scores:
        print('WARNING: no --scores supplied. Domains are classified with the built-in tier '
              'table; run source_score.py if you want an auditable scores.csv.', file=sys.stderr)

    live = [e for e in entries if e.get('id') not in retracted]
    if not live:
        print('ERROR: ledger has no live entries (retracted=%d, bad lines=%d)'
              % (len(retracted), len(errors)), file=sys.stderr)
        return 2

    missing_tiers = set()
    groups_map = defaultdict(list)
    for e in live:
        groups_map[normalize_claim(e['claim'])].append(e)

    results = {
        'groups': [], 'verified_claims': [], 'corroborated_claims': [],
        'weak_source_claims': [], 'single_source_claims': [],
        'contradiction_pairs': [], 'scope_pairs': [],
        'stats': {
            'entries': len(live), 'retracted': len(retracted), 'bad_lines': len(errors),
            'generated': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        },
    }

    exact = []
    for norm_claim in sorted(groups_map):
        group = groups_map[norm_claim]
        hosts, regs, tiers = set(), set(), []
        for e in group:
            h = host_of(e['url'])
            hosts.add(h)
            reg = registrable_domain(h)
            regs.add(reg)
            tier = host_tier.get(h) or reg_tier.get(reg) or e.get('tier')
            if not tier:
                rule = 'default'
                if _auto_classify:
                    tier, rule = _auto_classify(h)
                if rule == 'default':
                    missing_tiers.add(reg or h)
                tier = tier or 't4_general'
            tiers.append(tier)

        best = max(tiers, key=lambda t: TIER_ORDER.get(t, 0))
        exact.append({
            'claim': group[0]['claim'],
            'normalized': norm_claim,
            'entries': len(group),
            'sources': len({e['url'] for e in group}),
            'domains': sorted(regs),
            'best_tier': best,
            'subqs': sorted({e.get('subq') for e in group if e.get('subq')}),
            'entries_detail': [{'id': e.get('id'), 'url': e['url'], 'subq': e.get('subq')}
                               for e in group],
        })

    # ---- contradiction candidates via inverted index ----
    groups = exact
    keys = []
    for g in groups:
        toks = content_tokens(g['claim'])
        keys.append({t[:4] for t in toks})
    index = defaultdict(list)
    for gi, ks in enumerate(keys):
        for k in ks:
            index[k].append(gi)

    shared_n = Counter()
    for k, gis in index.items():
        if len(gis) < 2 or len(gis) > 400:      # skip degenerate/common tokens
            continue
        for a in range(len(gis)):
            for b in range(a + 1, len(gis)):
                shared_n[(gis[a], gis[b])] += 1

    adjudications = load_adjudications(args.adjudications)
    unresolved = 0
    for (i, j), n in sorted(shared_n.items()):
        if n < args.min_shared_tokens:
            continue
        ga, gb = groups[i], groups[j]
        ta, tb = content_tokens(ga['claim']), content_tokens(gb['claim'])
        alla, allb = tokens(ga['claim']), tokens(gb['claim'])
        shared = shared_content(ta, tb)
        if len({s[:4] for s in shared}) < args.min_shared_tokens:
            continue

        opposite = False
        for axis in AXES:
            pa, pb = axis_polarity(alla, axis), axis_polarity(allb, axis)
            if pa and pb and pa != pb:
                opposite = True
                break
        neg = (negated_shared(ga['claim'], shared) != negated_shared(gb['claim'], shared))
        if not (opposite or neg):
            continue

        pid = pair_id(ga['normalized'], gb['normalized'])
        adj = adjudications.get(pid)
        rec = {
            'pair_id': pid,
            'claim_a': ga['claim'],
            'claim_b': gb['claim'],
            'sources_a': ga['domains'],
            'sources_b': gb['domains'],
            'signal': 'antonym' if opposite else 'negation',
            'shared_terms': sorted({s for s in shared})[:8],
        }
        scopes_a, scopes_b = scope_qualifiers(ga['claim']), scope_qualifiers(gb['claim'])
        scope_diff = sorted(scopes_a ^ scopes_b)
        if scope_diff and not opposite:
            rec['verdict'] = 'SCOPE_DIFFERENCE'
            rec['scope_difference'] = scope_diff
            results['scope_pairs'].append(rec)
            continue
        if scope_diff:
            rec['possible_scope_difference'] = scope_diff
        rec['verdict'] = 'CONTRADICTION_REVIEW'
        if adj:
            rec['adjudication'] = adj
            rec['unresolved'] = False
        else:
            rec['unresolved'] = True
            unresolved += 1
        results['contradiction_pairs'].append(rec)

    # ---- merge paraphrases (never across a contradiction), then verdicts ----
    contradictory = set()
    for rec in results['contradiction_pairs']:
        contradictory.add(frozenset((normalize_claim(rec['claim_a']),
                                     normalize_claim(rec['claim_b']))))

    parent = list(range(len(exact)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri

    for (i, j), n in sorted(shared_n.items()):
        if n < 2 or find(i) == find(j):
            continue
        if frozenset((exact[i]['normalized'], exact[j]['normalized'])) in contradictory:
            continue
        if can_merge(exact[i], exact[j], args.similarity_threshold):
            union(i, j)

    clusters = defaultdict(list)
    for i, g in enumerate(exact):
        clusters[find(i)].append(g)

    merged_groups = 0
    for members in clusters.values():
        details = [d for m in members for d in m['entries_detail']]
        domains = sorted({d for m in members for d in m['domains']})
        subqs = sorted({s for m in members for s in m['subqs']})
        variants = sorted({m['claim'] for m in members})
        rep = max(members, key=lambda m: (m['entries'], len(m['claim'])))
        best = max((m['best_tier'] for m in members), key=lambda t: TIER_ORDER.get(t, 0))
        best_order = TIER_ORDER.get(best, 0)

        info = {
            'claim': rep['claim'],
            'normalized': rep['normalized'],
            'entries': len(details),
            'sources': len({d['url'] for d in details}),
            'domains': domains,
            'best_tier': best,
            'subqs': subqs,
            'verdict': 'SINGLE_SOURCE',
            'entries_detail': details,
        }
        if len(variants) > 1:
            info['claim_variants'] = variants
            merged_groups += 1

        if len(domains) >= 2 and best_order >= 4:
            info['verdict'] = 'VERIFIED'
            results['verified_claims'].append(info)
        elif len(domains) >= 2 and best_order >= 3:
            info['verdict'] = 'CORROBORATED'
            results['corroborated_claims'].append(info)
        elif len(domains) >= 2:
            info['verdict'] = 'WEAK_SOURCES'
            results['weak_source_claims'].append(info)
        else:
            results['single_source_claims'].append(info)
        results['groups'].append(info)

    results['groups'].sort(key=lambda g: g['normalized'])
    results['stats']['merged_groups'] = merged_groups

    results['unresolved_contradictions'] = unresolved
    results['stats']['domains_missing_tiers'] = sorted(missing_tiers)
    results['stats']['scores_supplied'] = bool(args.scores)

    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print('Verification complete → %s' % args.out)
    print('  Groups: %d | VERIFIED: %d | CORROBORATED: %d | WEAK_SOURCES: %d | '
          'SINGLE_SOURCE: %d | contradictions: %d (%d unresolved) | scope: %d'
          % (len(results['groups']), len(results['verified_claims']),
             len(results['corroborated_claims']), len(results['weak_source_claims']),
             len(results['single_source_claims']), len(results['contradiction_pairs']),
             unresolved, len(results['scope_pairs'])))
    if errors:
        print('  WARNING: %d unreadable ledger line(s) skipped' % len(errors), file=sys.stderr)
    if missing_tiers:
        print('  WARNING: %d domain(s) absent from scores.csv, defaulted to t4: %s'
              % (len(missing_tiers), ', '.join(sorted(missing_tiers)[:5])), file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
