#!/usr/bin/env python3
"""
selftest.py — Offline regression suite for Hermes HyperResearch.  v1.1.0
(stdlib only)

Run: python3 selftest.py
Expected: "ALL CHECKS PASSED", exit 0.

The suite is deliberately negative-heavy: most checks assert that bad input is
REJECTED or that a specific past bug stays fixed. Versions before 1.1.0 fail
~30 of these checks.
"""
import ast
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SKILL = SCRIPTS.parent
PASS = 0
FAIL = 0
REQUIRED_SCRIPTS = ['source_score.py', 'evidence_ledger.py', 'verify_claims.py',
                    'coverage.py', 'report_stats.py', 'cite_check.py', 'selftest.py']


def run(script, args, env=None, timeout=120):
    e = dict(os.environ)
    e.update(env or {})
    r = subprocess.run([sys.executable, str(SCRIPTS / script)] + args,
                       capture_output=True, text=True, timeout=timeout, env=e)
    return r.returncode, r.stdout, r.stderr


def check(cond, name, detail=''):
    global PASS, FAIL
    if cond:
        print('  ok   %s' % name)
        PASS += 1
    else:
        print('  FAIL %s%s' % (name, ('  [' + detail + ']') if detail else ''))
        FAIL += 1
    return bool(cond)


def section(t):
    print('\n-- %s' % t)


def write_ledger(path, rows):
    with open(path, 'w', encoding='utf-8') as f:
        for r in rows:
            r.setdefault('id', 'id%d' % len(r.get('claim', '')))
            r.setdefault('title', 't')
            r.setdefault('accessed', '2026-12-06')
            r.setdefault('added', '2026-12-06T00:00:00Z')
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    return path


def write_scores(path, pairs):
    with open(path, 'w', encoding='utf-8') as f:
        f.write('url,domain,registrable,tier,score,matched_rule\n')
        for url, domain, reg, tier in pairs:
            f.write('%s,%s,%s,%s,50,test\n' % (url, domain, reg, tier))
    return path


# --------------------------------------------------------------------------
def test_files_and_links():
    section('files and internal links')
    for s in REQUIRED_SCRIPTS:
        check((SCRIPTS / s).exists(), 'scripts/%s exists' % s)
    for d in ('references', 'templates'):
        check((SKILL / d).is_dir(), '%s/ exists' % d)

    skill_md = (SKILL / 'SKILL.md').read_text(encoding='utf-8')
    import re
    refs = set(re.findall(r'(?:references|templates)/[A-Za-z0-9_.\-]+\.md', skill_md))
    check(bool(refs), 'SKILL.md references at least one bundled file')
    for rel in sorted(refs):
        check((SKILL / rel).exists(), 'SKILL.md link resolves: %s' % rel,
              'missing file')

    # dangling skill references are allowed only when guarded by an "if installed" phrase
    for name in ('blocked-page-recovery', 'arxiv'):
        if name in skill_md:
            guarded = bool(re.search(re.escape(name) + r'[^\n]{0,80}(if installed|if available)',
                                     skill_md))
            check(guarded, 'reference to %r is guarded by "if available"' % name)


def test_stdlib_only():
    section('stdlib only (sibling scripts are allowed, PyPI packages are not)')
    names = getattr(sys, 'stdlib_module_names', None)
    if names is None:      # Python < 3.10
        names = {'argparse', 'ast', 'collections', 'csv', 'datetime', 'hashlib',
                 'json', 'os', 'pathlib', 're', 'subprocess', 'sys', 'tempfile',
                 'time', 'urllib'}
    local = {p.stem for p in SCRIPTS.glob('*.py')}      # source_score, etc.
    bad = []
    for script in sorted(SCRIPTS.glob('*.py')):
        tree = ast.parse(script.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name.split('.')[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods = [node.module.split('.')[0]]
            for m in mods:
                if m.startswith('_') or m == '__future__':
                    continue
                if m not in names and m not in local:
                    bad.append('%s: %s' % (script.name, m))
    check(not bad, 'every import is stdlib or a sibling script', '; '.join(bad))


def test_source_score():
    section('source_score.py')
    cases = [
        # regressions: unanchored regex / path matching used to mis-tier these
        ('https://netflix.com/browse', 't4_general'),
        ('https://www.dropbox.com/home', 't4_general'),
        ('https://swift.com/pricing', 't4_general'),
        ('https://sun.org/article', 't4_general'),
        ('https://blog.example.com/files/report.gov', 't4_general'),
        ('https://example.com/x.edu', 't4_general'),
        ('https://medium.com/@un.org/fan', 't4_general'),
        # authoritative sources that used to fall through to t4
        ('https://ec.europa.eu/x', 't1_authoritative'),
        ('https://digital-strategy.ec.europa.eu/x', 't1_authoritative'),
        ('https://gov.uk/x', 't1_authoritative'),
        ('https://www.gov.uk/x', 't1_authoritative'),
        ('https://www.worldbank.org/x', 't1_authoritative'),
        ('https://www.bis.org/x', 't1_authoritative'),
        ('https://www.nature.com/x', 't2_academic'),
        ('https://news.reuters.com/x', 't3_major_media'),
        ('https://harvard.edu/x', 't1_authoritative'),
        ('https://x.com/u', 't5_forums_social'),
        ('https://stackoverflow.com/q', 't5_forums_social'),
    ]
    code, out, err = run('source_score.py', [u for u, _ in cases] + ['--json'])
    if not check(code == 0, 'batch JSON run exits 0', err[:120]):
        return
    data = json.loads(out)
    got = {d['url']: d for d in data}
    for url, want in cases:
        d = got.get(url) or got.get('https://' + url)
        check(d is not None and d['tier'] == want, '%s -> %s' % (url, want),
              'got %s' % (d['tier'] if d else 'missing'))
    check(all('registrable' in d and 'matched_rule' in d for d in data),
          'output carries registrable + matched_rule')

    code, out, _ = run('source_score.py', ['https://news.reuters.com/x', '--json'])
    d = json.loads(out)[0]
    check(d['registrable'] == 'reuters.com', 'registrable domain collapses subdomain',
          d['registrable'])

    code, out, err = run('source_score.py', ['nih.gov/foo', '--json'])
    check(code == 0 and json.loads(out)[0]['tier'] == 't1_authoritative',
          'scheme-less URL is normalized, not silently t4')

    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / 'urls.txt'
        f.write_text('# comment\nhttps://arxiv.org/abs/1\n\nnot a url at all\n', encoding='utf-8')
        code, out, err = run('source_score.py', ['--file', str(f), '--json'])
        data = json.loads(out)
        check(code == 0 and len(data) == 1 and data[0]['tier'] == 't2_academic',
              '--file skips comments/blank/garbage', 'scored %d' % len(data))
        check('skipped' in err.lower(), 'skipped lines are reported on stderr')


def test_ledger():
    section('evidence_ledger.py')
    with tempfile.TemporaryDirectory() as td:
        led = Path(td) / 'e.jsonl'
        base = ['add', str(led), '--claim', 'Claim one', '--url', 'https://ec.europa.eu/a',
                '--title', 'T', '--quote', 'a verbatim sentence from the page',
                '--subq', 'SQ1', '--accessed', '2026-12-06']

        code, out, _ = run('evidence_ledger.py', ['init', str(led)])
        check(code == 0 and led.exists(), 'init creates ledger')
        code, out, _ = run('evidence_ledger.py', base)
        check(code == 0 and 'Added entry' in out, 'add works')

        code, out, err = run('evidence_ledger.py', ['init', str(led)])
        check(code != 0 and 'already has evidence' in err, 'init refuses to reuse a populated ledger')

        code, out, err = run('evidence_ledger.py',
                             ['add', str(led), '--claim', 'C', '--url', 'https://a.gov/1',
                              '--title', 'T', '--quote', '', '--subq', 'SQ1',
                              '--accessed', '2026-12-06'])
        check(code != 0, 'empty quote is rejected')

        code, out, err = run('evidence_ledger.py',
                             ['add', str(led), '--claim', 'C', '--url', 'not a url',
                              '--title', 'T', '--quote', 'a long enough quote',
                              '--subq', 'SQ1', '--accessed', '2026-12-06'])
        check(code != 0, 'non-URL is rejected')

        code, out, err = run('evidence_ledger.py',
                             ['add', str(led), '--claim', 'C', '--url', 'https://a.gov/1',
                              '--title', 'T', '--quote', 'a long enough quote',
                              '--subq', 'sq one', '--accessed', '2026-12-06'])
        check(code != 0, 'malformed sub-question tag is rejected')

        code, out, err = run('evidence_ledger.py',
                             ['add', str(led), '--claim', 'C', '--url', 'https://a.gov/1',
                              '--title', 'T', '--quote', 'a long enough quote',
                              '--subq', 'SQ1', '--accessed', '12/06/2026'])
        check(code != 0, 'malformed access date is rejected')

        code, out, err = run('evidence_ledger.py',
                             ['add', str(led), '--claim', 'C', '--url', 'https://a.gov/1',
                              '--title', 'T', '--quote', 'a long enough quote',
                              '--subq', 'SQ1', '--accessed', '2999-01-01'])
        check(code != 0, 'future access date is rejected')

        # subq normalization + reuse of one quote by a second sub-question
        code, out, _ = run('evidence_ledger.py',
                           ['add', str(led), '--claim', 'Claim one', '--url', 'https://ec.europa.eu/a',
                            '--title', 'T', '--quote', 'a verbatim sentence from the page',
                            '--subq', 'sq2', '--accessed', '2026-12-06'])
        check(code == 0 and 'SQ2' in out, 'same quote can serve a second sub-question')

        # id separator collision
        code, out, _ = run('evidence_ledger.py',
                           ['add', str(led), '--claim', 'A|B', '--url', 'https://a.gov/1',
                            '--title', 'T', '--quote', 'quote one here', '--subq', 'SQ1',
                            '--accessed', '2026-12-06'])
        code2, out2, _ = run('evidence_ledger.py',
                             ['add', str(led), '--claim', 'A', '--url', 'https://a.gov/2',
                              '--title', 'T', '--quote', 'quote one here', '--subq', 'SQ3',
                              '--accessed', '2026-12-06'])
        check('Duplicate' not in out2, 'pipe characters cannot collide ids')

        code, out, err = run('evidence_ledger.py', ['stats', str(led)])
        check(code == 0 and 'entries:' in out, 'stats works')

        # retraction
        entries = [json.loads(l) for l in led.read_text(encoding='utf-8').splitlines() if l.strip()]
        target = entries[0]['id']
        code, out, _ = run('evidence_ledger.py', ['retract', str(led), target, '--reason', 'bad quote'])
        check(code == 0 and 'Retracted' in out, 'retract works')
        code, out, _ = run('evidence_ledger.py', ['stats', str(led)])
        check('1 retracted' in out, 'stats reports retraction')

        # corrupt + incomplete lines are tolerated
        with open(led, 'a', encoding='utf-8') as f:
            f.write('{not json}\n')
            f.write('{"claim":"no id","url":"https://a.gov/9","quote":"q","subq":"SQ1"}\n')
            f.write('{"claim":"no quote","url":"https://a.gov/9","subq":"SQ1"}\n')
        code, out, err = run('evidence_ledger.py', ['list', str(led)])
        check(code == 0 and 'Traceback' not in err, 'list tolerates corrupt/incomplete lines')
        check('no id' in out, 'entry missing only an id gets a derived id')
        check('no quote' not in out, 'entry missing its quote is excluded')

        code, out, err = run('evidence_ledger.py', ['list', str(Path(td) / 'nope.jsonl')])
        check('Traceback' not in err and 'not found' in out.lower(),
              'missing ledger is a clean message')

        # merge dedupes
        a = Path(td) / 'a.jsonl'
        b = Path(td) / 'b.jsonl'
        row = {'id': 'x1', 'claim': 'C', 'url': 'https://a.gov/1', 'quote': 'q',
               'subq': 'SQ1', 'title': 't', 'accessed': '2026-12-06', 'added': 'z'}
        write_ledger(a, [row])
        write_ledger(b, [row, dict(row, id='x2', claim='C2')])
        out_p = Path(td) / 'm.jsonl'
        code, out, _ = run('evidence_ledger.py', ['merge', str(out_p), str(a), str(b)])
        n = len([l for l in out_p.read_text(encoding='utf-8').splitlines() if l.strip()])
        check(code == 0 and n == 2, 'merge dedupes by id', 'lines=%d' % n)


def test_verify():
    section('verify_claims.py')
    with tempfile.TemporaryDirectory() as td:
        def vrun(rows, scores=None, extra=None):
            led = write_ledger(Path(td) / 'e.jsonl', rows)
            out = Path(td) / 'v.json'
            args = [str(led), '--out', str(out)]
            if scores:
                args += ['--scores', write_scores(Path(td) / 's.csv', scores)]
            args += (extra or [])
            code, o, e = run('verify_claims.py', args)
            return code, (json.loads(out.read_text()) if out.exists() else None), o, e

        # subdomain collapse
        for label, u2 in [('www', 'https://www.reuters.com/b'),
                          ('news', 'https://news.reuters.com/b'),
                          ('case', 'https://REUTERS.COM/b')]:
            code, v, o, e = vrun([
                {'claim': 'Same thing happened', 'url': 'https://reuters.com/a', 'quote': 'q', 'subq': 'SQ1'},
                {'claim': 'Same thing happened', 'url': u2, 'quote': 'q', 'subq': 'SQ1'}])
            g = v['groups'][0]
            check(g['verdict'] == 'SINGLE_SOURCE' and g['domains'] == ['reuters.com'],
                  '%s subdomain is one publisher' % label, '%s %s' % (g['verdict'], g['domains']))

        # t5-only group cannot be CORROBORATED
        code, v, o, e = vrun([
            {'claim': 'Widget X is great', 'url': 'https://reddit.com/a', 'quote': 'q', 'subq': 'SQ1'},
            {'claim': 'Widget X is great', 'url': 'https://x.com/b', 'quote': 'q', 'subq': 'SQ1'}],
            [('https://reddit.com/a', 'reddit.com', 'reddit.com', 't5_forums_social'),
             ('https://x.com/b', 'x.com', 'x.com', 't5_forums_social')])
        check(v['groups'][0]['verdict'] == 'WEAK_SOURCES', 't5 + t5 -> WEAK_SOURCES',
              v['groups'][0]['verdict'])

        # VERIFIED requires t1/t2
        code, v, o, e = vrun([
            {'claim': 'Rates rose in 2025', 'url': 'https://ecb.europa.eu/a', 'quote': 'q', 'subq': 'SQ1'},
            {'claim': 'Rates rose in 2025', 'url': 'https://reuters.com/b', 'quote': 'q', 'subq': 'SQ1'}],
            [('https://ecb.europa.eu/a', 'ecb.europa.eu', 'europa.eu', 't1_authoritative'),
             ('https://reuters.com/b', 'reuters.com', 'reuters.com', 't3_major_media')])
        check(v['groups'][0]['verdict'] == 'VERIFIED', 't1 + t3 -> VERIFIED',
              v['groups'][0]['verdict'])

        # missing scores -> loud warning, built-in classifier takes over
        code, v, o, e = vrun([
            {'claim': 'C', 'url': 'https://a.gov/1', 'quote': 'q', 'subq': 'SQ1'},
            {'claim': 'C', 'url': 'https://b.edu/2', 'quote': 'q', 'subq': 'SQ1'}])
        check(code == 0 and 'WARNING' in e and 'classif' in e.lower(),
              'omitting --scores warns loudly')
        check(len(v['verified_claims']) == 1,
              'without scores, domains are auto-classified (a.gov + b.edu -> VERIFIED)',
              'verified=%d' % len(v['verified_claims']))

        # missing scores file -> error, not silence
        code, o, e = run('verify_claims.py', [str(Path(td) / 'e.jsonl'),
                                                 '--scores', str(Path(td) / 'nope.csv'),
                                                 '--out', str(Path(td) / 'v.json')])
        check(code == 2 and 'not found' in e, 'missing scores file is an error')
        # first run: adjudications file does not exist yet
        code, o, e = run('verify_claims.py', [str(Path(td) / 'e.jsonl'),
                                              '--adjudications', str(Path(td) / 'adj-first-run.jsonl'),
                                              '--out', str(Path(td) / 'v.json')])
        check(code == 0 and 'Traceback' not in e,
              '--adjudications tolerates a not-yet-created file', e.strip()[-120:])
        code, o, e = run('verify_claims.py', [str(Path(td) / 'none.jsonl'),
                                              '--out', str(Path(td) / 'v.json')])
        check(code == 2 and 'Traceback' not in e, 'missing ledger is a clean error')

        # retracted entries excluded
        led = Path(td) / 'r.jsonl'
        write_ledger(led, [
            {'id': 'k1', 'claim': 'Retracted claim', 'url': 'https://a.gov/1', 'quote': 'q', 'subq': 'SQ1'},
            {'id': 'k2', 'claim': 'Live claim', 'url': 'https://b.gov/2', 'quote': 'q', 'subq': 'SQ1'}])
        with open(led, 'a', encoding='utf-8') as f:
            f.write(json.dumps({'type': 'retraction', 'id': 'k1', 'reason': 'x'}) + '\n')
        out = Path(td) / 'v.json'
        run('verify_claims.py', [str(led), '--out', str(out)])
        v = json.loads(out.read_text())
        claims = [g['claim'] for g in v['groups']]
        check('Retracted claim' not in claims and v['stats']['retracted'] == 1,
              'retracted entries are excluded')

        # adjudication persistence
        led = write_ledger(Path(td) / 'c.jsonl', [
            {'id': 'q1', 'claim': 'Alpha output increased 10%', 'url': 'https://a.gov/1', 'quote': 'q', 'subq': 'SQ1'},
            {'id': 'q2', 'claim': 'Alpha output decreased 10%', 'url': 'https://b.org/2', 'quote': 'q', 'subq': 'SQ1'}])
        out = Path(td) / 'v.json'
        run('verify_claims.py', [str(led), '--out', str(out)])
        v1 = json.loads(out.read_text())
        pid = v1['contradiction_pairs'][0]['pair_id']
        adj = Path(td) / 'adj.jsonl'
        adj.write_text(json.dumps({'pair_id': pid, 'verdict': 'false_positive',
                                   'note': 'different scopes'}) + '\n', encoding='utf-8')
        run('verify_claims.py', [str(led), '--out', str(out), '--adjudications', str(adj)])
        v2 = json.loads(out.read_text())
        check(v2['unresolved_contradictions'] == 0 and
              v2['contradiction_pairs'][0].get('adjudication', {}).get('verdict') == 'false_positive',
              'adjudications survive a re-run')

        # labelled contradiction set
        pairs = [
            ('Fusion output increased significantly in 2022', 'Fusion output decreased significantly in 2022', True),
            ('Solar capacity rose 30% in 2024', 'Solar capacity fell 30% in 2024', True),
            ('The reactor achieved net energy gain', 'The reactor did not achieve net energy gain', True),
            ('Adoption grew faster than expected', 'Adoption grew slower than expected', True),
            ('Costs are lower than last year', 'Costs are higher than last year for premium tiers', True),
            ('The drug is effective', 'The drug is not effective in late-stage patients', True),
            ('The market is large', 'The market is not small', False),
            ('Q1 revenue declined while costs improved', 'Q1 revenue declined 5% year over year', False),
            ('Growth is slowing in Europe', 'Growth is not slowing in Asia', False),
            ('Wind is cheaper than coal in most regions', 'Wind is cheaper than coal in most regions today', False),
        ]
        rows = []
        for i, (a, b, _) in enumerate(pairs):
            rows.append({'id': 'a%d' % i, 'claim': a, 'url': 'https://a%d.gov/x' % i, 'quote': 'q', 'subq': 'SQ1'})
            rows.append({'id': 'b%d' % i, 'claim': b, 'url': 'https://b%d.org/y' % i, 'quote': 'q', 'subq': 'SQ2'})
        led = write_ledger(Path(td) / 'lab.jsonl', rows)
        out = Path(td) / 'v.json'
        run('verify_claims.py', [str(led), '--out', str(out)])
        v = json.loads(out.read_text())
        flagged = set()
        for pr in v['contradiction_pairs']:
            for i, (a, b, _) in enumerate(pairs):
                if {pr['claim_a'], pr['claim_b']} == {a, b}:
                    flagged.add(i)
        scope = set()
        for pr in v['scope_pairs']:
            for i, (a, b, _) in enumerate(pairs):
                if {pr['claim_a'], pr['claim_b']} == {a, b}:
                    scope.add(i)
        tp = sum(1 for i, (_, _, w) in enumerate(pairs) if w and i in flagged)
        fp = sum(1 for i, (_, _, w) in enumerate(pairs) if not w and i in flagged)
        fn = sum(1 for i, (_, _, w) in enumerate(pairs) if w and i not in flagged)
        prec = tp / (tp + fp) if tp + fp else 1.0
        rec = tp / (tp + fn) if tp + fn else 1.0
        check(prec >= 0.9 and rec >= 0.9,
              'contradiction precision/recall >= 0.9 on labelled pairs',
              'P=%.2f R=%.2f tp=%d fp=%d fn=%d' % (prec, rec, tp, fp, fn))
        check(8 in scope, 'cross-region claim routed to scope_pairs, not contradictions')

        # performance
        big = Path(td) / 'big.jsonl'
        with open(big, 'w', encoding='utf-8') as f:
            for i in range(1200):
                f.write(json.dumps({'id': 'i%d' % i,
                                    'claim': 'Distinct claim %d about segment %d rising %d percent' % (i, i % 13, i % 7),
                                    'url': 'https://d%d.com/p%d' % (i % 50, i),
                                    'quote': 'q', 'subq': 'SQ%d' % (i % 6 + 1),
                                    'title': 't', 'accessed': '2026-12-06'}) + '\n')
        out = Path(td) / 'v.json'
        t0 = time.time()
        code, o, e = run('verify_claims.py', [str(big), '--out', str(out)], timeout=120)
        dt = time.time() - t0
        check(code == 0 and dt < 10, '1200 entries verified in < 10s', '%.1fs' % dt)


def test_coverage():
    section('coverage.py')
    with tempfile.TemporaryDirectory() as td:
        plan = Path(td) / 'plan.md'
        led = Path(td) / 'e.jsonl'
        out = Path(td) / 'c.json'

        plan.write_text('# Plan\n\n## Sub-questions\n1. SQ1: What is A?\n2. SQ2: What is B?\n'
                        '3. SQ3: What is C?\n', encoding='utf-8')
        rows = []
        for i in range(3):
            rows.append({'id': 'a%d' % i, 'claim': 'A%d' % i, 'url': 'https://d%d.gov/x' % i,
                         'quote': 'quote here', 'subq': 'SQ1'})
        rows.append({'id': 'b1', 'claim': 'B1', 'url': 'https://b.org/x', 'quote': 'q',
                     'subq': 'SQ2'})
        rows.append({'id': 'b2', 'claim': 'B2', 'url': 'https://c.org/x', 'quote': 'q',
                     'subq': 'SQ2'})
        rows.append({'id': 'b3', 'claim': 'B3', 'url': 'https://d.org/x', 'quote': '',
                     'subq': 'SQ2'})
        rows.append({'id': 'o1', 'claim': 'O', 'url': 'https://e.org/x', 'quote': 'q',
                     'subq': 'SQ9'})
        write_ledger(led, rows)

        code, o, e = run('coverage.py', ['--plan', str(plan), '--ledger', str(led), '--out', str(out)])
        c = json.loads(out.read_text())
        st = {r['subq']: r for r in c['per_subq']}
        check(code == 0, 'coverage runs')
        check(st['SQ1']['status'] == 'covered', 'SQ1 (3 entries / 3 domains) -> covered',
              st['SQ1']['status'])
        check(st['SQ2']['status'] == 'weak', 'SQ2 (2 entries, 1 empty quote) -> weak',
              st['SQ2']['status'])
        check(st['SQ3']['status'] == 'gap', 'SQ3 -> gap')
        check('SQ9' in c['orphan_subqs'], 'orphan SQ9 reported')

        # 2 entries can no longer pass as covered
        plan2 = Path(td) / 'plan2.md'
        plan2.write_text('SQ1: only two?\n', encoding='utf-8')
        led2 = write_ledger(Path(td) / 'e2.jsonl', [
            {'id': 'p1', 'claim': 'P1', 'url': 'https://a.gov/1', 'quote': 'q', 'subq': 'SQ1'},
            {'id': 'p2', 'claim': 'P2', 'url': 'https://b.org/1', 'quote': 'q', 'subq': 'SQ1'}])
        run('coverage.py', ['--plan', str(plan2), '--ledger', str(led2), '--out', str(out)])
        c2 = json.loads(out.read_text())
        check(c2['per_subq'][0]['status'] == 'weak', '2 entries no longer count as covered',
              c2['per_subq'][0]['status'])

        # plan format variants
        for label, txt in [('bullet', '- SQ1: What is A?\n'),
                           ('bold', '**SQ1:** What is A?\n'),
                           ('heading', '### SQ1 — What is A?\n'),
                           ('numbered', '1. SQ1: What is A?\n'),
                           ('en-dash', 'SQ1 – What is A?\n')]:
            plan.write_text(txt, encoding='utf-8')
            code, o, e = run('coverage.py', ['--plan', str(plan), '--ledger', str(led), '--out', str(out)])
            ok = code == 0 and json.loads(out.read_text())['summary']['total'] == 1
            check(ok, 'parses plan style: %s' % label, e.strip()[:90])

        code, o, e = run('coverage.py', ['--plan', str(plan), '--ledger', str(Path(td) / 'none.jsonl'),
                                         '--out', str(out)])
        check(code == 2 and 'Traceback' not in e, 'missing ledger is a clean error')
        code, o, e = run('coverage.py', ['--plan', str(Path(td) / 'none.md'), '--ledger', str(led),
                                         '--out', str(out)])
        check(code == 2 and 'Traceback' not in e, 'missing plan is a clean error')


def test_report_stats():
    section('report_stats.py')
    with tempfile.TemporaryDirectory() as td:
        led = write_ledger(Path(td) / 'e.jsonl', [
            {'id': 's1', 'claim': 'C1', 'url': 'https://a.gov/1', 'quote': 'q', 'subq': 'SQ1'},
            {'id': 's2', 'claim': 'C2', 'url': 'https://a.gov/2', 'quote': 'q', 'subq': 'SQ1'},
            {'id': 's3', 'claim': 'C3', 'url': 'https://b.org/1', 'quote': 'q', 'subq': 'SQ2'}])
        out = run('report_stats.py', ['--ledger', str(led), '--queries', '10', '--rounds', '2',
                                      '--topic', 'T'])[1]
        check('3 distinct URL(s) across 2 registrable domain(s), recorded as 3 ledger entries'
              in out, 'sources counted as URLs, not ledger rows', out.splitlines()[5][:120])
        check('not run' in out, 'missing verify is stated, not crashed on')

        vpath = Path(td) / 'v.json'
        vpath.write_text(json.dumps({
            'groups': [{'best_tier': 't1_authoritative'}],
            'verified_claims': [{'claim': 'C1'}], 'corroborated_claims': [],
            'weak_source_claims': [], 'single_source_claims': [],
            'contradiction_pairs': [{'pair_id': 'p', 'unresolved': True},
                                    {'pair_id': 'q', 'unresolved': False}],
            'scope_pairs': [], 'unresolved_contradictions': 1}), encoding='utf-8')
        code, out, err = run('report_stats.py', ['--ledger', str(led), '--verify', str(vpath),
                                                 '--queries', '10', '--rounds', '2',
                                                 '--topic', 'T'])
        check(code == 0 and '1 unresolved' in out, 'unresolved contradictions reported', out[-200:])

        code, out, err = run('report_stats.py', ['--ledger', str(Path(td) / 'none.jsonl'),
                                                 '--queries', '1', '--rounds', '1', '--topic', 'T'])
        check(code == 2 and 'Traceback' not in err, 'missing ledger is a clean error')


def test_cite_check():
    section('cite_check.py')
    with tempfile.TemporaryDirectory() as td:
        led = write_ledger(Path(td) / 'e.jsonl', [
            {'id': 'c1', 'claim': 'Claim one', 'url': 'https://ec.europa.eu/a', 'quote': 'verbatim'},
            {'id': 'c2', 'claim': 'Claim two', 'url': 'https://reuters.com/b', 'quote': 'verbatim'}])
        rep = Path(td) / 'r.md'
        rep.write_text('# T\n\nFact one [1]. Fact two [2].\n\n## References\n'
                       '[1] EC, "x", https://ec.europa.eu/a (europa.eu, t1), accessed 2026-12-06.\n'
                       '[2] Reuters, "y", https://reuters.com/b (reuters.com, t3), accessed 2026-12-06.\n',
                       encoding='utf-8')
        code, out, err = run('cite_check.py', ['--report', str(rep), '--ledger', str(led)])
        check(code == 0 and 'PASS' in out, 'grounded report passes', out[-200:])

        rep.write_text('# T\n\nFact [1] and [3].\n\n## References\n'
                       '[1] EC, "x", https://ec.europa.eu/a\n', encoding='utf-8')
        code, out, err = run('cite_check.py', ['--report', str(rep), '--ledger', str(led)])
        check(code == 1 and 'E1' in out, 'dangling citation [3] is an error', out[-200:])

        rep.write_text('# T\n\nFact [1].\n\n## References\n[1] Blog, "z", https://random.com/z\n',
                       encoding='utf-8')
        code, out, err = run('cite_check.py', ['--report', str(rep), '--ledger', str(led)])
        check(code == 1 and 'E4' in out, 'reference absent from ledger is an error')

        rep.write_text('# T\n\nFact [1].\n\n## References\n'
                       '[1] EC, "x", https://ec.europa.eu/a\n', encoding='utf-8')
        code, out, err = run('cite_check.py', ['--report', str(rep), '--ledger', str(led)])
        check('E6' in out, 'uncited ledger entry reported')
        code2, out2, _ = run('cite_check.py', ['--report', str(rep), '--ledger', str(led), '--strict'])
        check(code2 == 1, '--strict turns uncited entries into a failure')


def test_encoding():
    section('encoding (non-ASCII)')
    with tempfile.TemporaryDirectory() as td:
        led = Path(td) / 'e.jsonl'
        args = ['add', str(led), '--claim', 'বাংলাদেশে ইন্টারনেট ব্যবহার বাড়ছে',
                '--url', 'https://btrc.gov.bd/x', '--title', 'BTRC',
                '--quote', 'ইন্টারনেট ব্যবহারকারীর সংখ্যা বেড়েছে',
                '--subq', 'SQ1', '--accessed', '2026-12-06']
        code, out, err = run('evidence_ledger.py', args, env={'LC_ALL': 'C', 'LANG': 'C',
                                                              'PYTHONUTF8': '0'})
        check(code == 0, 'non-ASCII entry survives a C locale', err.strip()[-160:])
        if code == 0:
            rec = json.loads(led.read_text(encoding='utf-8').strip())
            check('বাড়ছে' in rec['claim'], 'non-ASCII claim round-trips')


def main():
    print('=' * 64)
    print('Hermes HyperResearch SELF-TEST  (v1.1.0)')
    print('=' * 64)
    for fn in (test_files_and_links, test_stdlib_only, test_source_score, test_ledger,
               test_verify, test_coverage, test_report_stats, test_cite_check, test_encoding):
        try:
            fn()
        except Exception as e:
            check(False, '%s raised %s: %s' % (fn.__name__, type(e).__name__, e))
    print('=' * 64)
    print('Results: %d passed, %d failed' % (PASS, FAIL))
    if FAIL == 0:
        print('ALL CHECKS PASSED')
        return 0
    print('SOME CHECKS FAILED')
    return 1


if __name__ == '__main__':
    sys.exit(main())
