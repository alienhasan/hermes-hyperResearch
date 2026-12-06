#!/usr/bin/env python3
"""
selftest.py — Offline self-test for Hermes HyperResearch skill (stdlib only).

Run: python3 selftest.py
Expected: "ALL CHECKS PASSED", exit 0
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL_DIR = Path(__file__).parent
PASS = 0
FAIL = 0


def run_script(script_name: str, args: list) -> tuple:
    """Run a script and return (exit_code, stdout, stderr)."""
    script_path = SKILL_DIR / script_name
    cmd = [sys.executable, str(script_path)] + args
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    return result.returncode, result.stdout, result.stderr


def check(condition: bool, name: str):
    global PASS, FAIL
    if condition:
        print(f"  ✓ {name}")
        PASS += 1
    else:
        print(f"  ✗ {name}")
        FAIL += 1


def test_source_score():
    print("Testing source_score.py...")
    # Test gov domain → t1
    code, out, _ = run_script('source_score.py', ['https://www.nih.gov/research'])
    check(code == 0 and 't1_authoritative' in out, 'gov domain → t1_authoritative')

    # Test arxiv → t2
    code, out, _ = run_script('source_score.py', ['https://arxiv.org/abs/2301.00001'])
    check(code == 0 and 't2_academic' in out, 'arxiv → t2_academic')

    # Test Reddit → t5
    code, out, _ = run_script('source_score.py', ['https://reddit.com/r/test'])
    check(code == 0 and 't5_forums_social' in out, 'reddit → t5_forums_social')

    # Test unknown → t4
    code, out, _ = run_script('source_score.py', ['https://example.com/page'])
    check(code == 0 and 't4_general' in out, 'unknown → t4_general')

    # Test JSON output
    code, out, _ = run_script('source_score.py', ['https://nih.gov', '--json'])
    check(code == 0, 'JSON output works')
    try:
        data = json.loads(out)
        check(isinstance(data, list) and data[0]['tier'] == 't1_authoritative', 'JSON structure correct')
    except json.JSONDecodeError:
        check(False, 'JSON output valid')


def test_evidence_ledger():
    print("Testing evidence_ledger.py...")
    with tempfile.TemporaryDirectory() as td:
        ledger = Path(td) / 'evidence.jsonl'

        # Init
        code, out, _ = run_script('evidence_ledger.py', ['init', str(ledger)])
        check(code == 0 and ledger.exists(), 'init creates file')

        # Add entry
        code, out, _ = run_script('evidence_ledger.py', [
            'add', str(ledger),
            '--claim', 'Test claim',
            '--url', 'https://example.com',
            '--title', 'Test Title',
            '--quote', 'Verbatim quote from source',
            '--subq', 'SQ1',
            '--accessed', '2026-12-06'
        ])
        check(code == 0 and 'Added entry' in out, 'add entry works')

        # Duplicate rejected
        code, out, _ = run_script('evidence_ledger.py', [
            'add', str(ledger),
            '--claim', 'Test claim',
            '--url', 'https://example.com',
            '--title', 'Test Title',
            '--quote', 'Verbatim quote from source',
            '--subq', 'SQ1',
            '--accessed', '2026-12-06'
        ])
        check(code == 0 and 'Duplicate entry skipped' in out, 'duplicate rejection works')

        # List entries
        code, out, _ = run_script('evidence_ledger.py', ['list', str(ledger)])
        check(code == 0 and 'Test claim' in out, 'list works')

        # JSON list
        code, out, _ = run_script('evidence_ledger.py', ['list', str(ledger), '--json'])
        check(code == 0, 'JSON list works')
        try:
            data = json.loads(out)
            check(len(data) == 1 and data[0]['claim'] == 'Test claim', 'JSON list structure')
        except json.JSONDecodeError:
            check(False, 'JSON list valid')


def test_verify_claims():
    print("Testing verify_claims.py...")
    with tempfile.TemporaryDirectory() as td:
        ledger = Path(td) / 'evidence.jsonl'
        scores = Path(td) / 'scores.csv'
        verify_out = Path(td) / 'verify.json'

        # Create ledger with test data
        entries = [
            {'claim': 'Fusion energy output increased significantly', 'url': 'https://nih.gov/1', 'title': 'NIH', 'quote': 'Fusion energy output increased significantly in 2022', 'subq': 'SQ1', 'accessed': '2026-12-06', 'added': '2026-12-06T00:00:00Z'},
            {'claim': 'Fusion energy output increased significantly', 'url': 'https://energy.gov/2', 'title': 'DOE', 'quote': 'Fusion energy output increased confirmed', 'subq': 'SQ1', 'accessed': '2026-12-06', 'added': '2026-12-06T00:00:00Z'},
            {'claim': 'Fusion energy output decreased', 'url': 'https://example.com/3', 'title': 'Blog', 'quote': 'Fusion energy output decreased recently', 'subq': 'SQ1', 'accessed': '2026-12-06', 'added': '2026-12-06T00:00:00Z'},
            {'claim': 'Single source claim', 'url': 'https://single.com/4', 'title': 'Single', 'quote': 'Only one source says this', 'subq': 'SQ2', 'accessed': '2026-12-06', 'added': '2026-12-06T00:00:00Z'},
        ]
        # Add IDs
        import hashlib
        for e in entries:
            e['id'] = hashlib.sha256(f"{e['claim']}|{e['url']}|{e['quote']}".encode()).hexdigest()[:16]
        with open(ledger, 'w') as f:
            for e in entries:
                f.write(json.dumps(e) + '\n')

        # Create scores.csv
        with open(scores, 'w') as f:
            f.write('url,domain,tier,score\n')
            f.write('https://nih.gov/1,nih.gov,t1_authoritative,100\n')
            f.write('https://energy.gov/2,energy.gov,t1_authoritative,100\n')
            f.write('https://example.com/3,example.com,t4_general,40\n')
            f.write('https://single.com/4,single.com,t4_general,40\n')

        # Run verification
        code, out, _ = run_script('verify_claims.py', [str(ledger), '--scores', str(scores), '--out', str(verify_out)])
        check(code == 0, 'verify_claims runs')

        with open(verify_out) as f:
            verify = json.load(f)

        check(len(verify.get('verified_claims', [])) >= 1, 'VERIFIED claim detected (cross-domain t1)')
        check(len(verify.get('single_source_claims', [])) >= 1, 'SINGLE_SOURCE flagged')
        check(len(verify.get('contradiction_pairs', [])) >= 1, 'CONTRADICTION_REVIEW detected (increased vs decreased)')


def test_coverage():
    print("Testing coverage.py...")
    with tempfile.TemporaryDirectory() as td:
        plan = Path(td) / 'plan.md'
        ledger = Path(td) / 'evidence.jsonl'
        out = Path(td) / 'coverage.json'

        # Write plan
        plan.write_text("""# Research Plan
1. SQ1: What is the current state of fusion?
2. SQ2: What are the engineering challenges?
3. SQ3: When will commercial fusion arrive?
4. SQ4: Out of scope question
""")

        # Write ledger with entries for SQ1, SQ2 (weak), none for SQ3, SQ4
        entries = [
            {'claim': 'Fusion progress', 'url': 'https://a.gov/1', 'title': 'A', 'quote': 'Progress made', 'subq': 'SQ1', 'accessed': '2026-12-06', 'added': '2026-12-06T00:00:00Z'},
            {'claim': 'Fusion progress 2', 'url': 'https://b.gov/2', 'title': 'B', 'quote': 'More progress', 'subq': 'SQ1', 'accessed': '2026-12-06', 'added': '2026-12-06T00:00:00Z'},
            {'claim': 'Challenge', 'url': 'https://c.com/3', 'title': 'C', 'quote': 'Materials challenge', 'subq': 'SQ2', 'accessed': '2026-12-06', 'added': '2026-12-06T00:00:00Z'},
        ]
        import hashlib
        for e in entries:
            e['id'] = hashlib.sha256(f"{e['claim']}|{e['url']}|{e['quote']}".encode()).hexdigest()[:16]
        with open(ledger, 'w') as f:
            for e in entries:
                f.write(json.dumps(e) + '\n')

        code, stdout, _ = run_script('coverage.py', ['--plan', str(plan), '--ledger', str(ledger), '--out', str(out)])
        check(code == 0, 'coverage runs')

        with open(out) as f:
            cov = json.load(f)

        statuses = {r['subq']: r['status'] for r in cov['per_subq']}
        check(statuses.get('SQ1') == 'covered', 'SQ1 → covered (2+ entries, 2+ domains)')
        check(statuses.get('SQ2') == 'weak', 'SQ2 → weak (1 entry)')
        check(statuses.get('SQ3') == 'gap', 'SQ3 → gap (0 entries)')
        check(statuses.get('SQ4') == 'gap', 'SQ4 → gap (0 entries)')
        check(cov['summary']['covered'] == 1 and cov['summary']['weak'] == 1 and cov['summary']['gap'] == 2, 'Summary counts correct')


def test_report_stats():
    print("Testing report_stats.py...")
    with tempfile.TemporaryDirectory() as td:
        ledger = Path(td) / 'evidence.jsonl'
        verify = Path(td) / 'verify.json'

        # Minimal ledger
        entries = [
            {'claim': 'Test', 'url': 'https://a.gov/1', 'title': 'A', 'quote': 'Test', 'subq': 'SQ1', 'accessed': '2026-12-06', 'added': '2026-12-06T00:00:00Z'},
        ]
        import hashlib
        for e in entries:
            e['id'] = hashlib.sha256(f"{e['claim']}|{e['url']}|{e['quote']}".encode()).hexdigest()[:16]
        with open(ledger, 'w') as f:
            for e in entries:
                f.write(json.dumps(e) + '\n')

        # Minimal verify
        verify_data = {
            'groups': [{'best_tier': 't1_authoritative'}],
            'verified_claims': [{'claim': 'Test'}],
            'corroborated_claims': [],
            'single_source_claims': [],
            'contradiction_pairs': []
        }
        with open(verify, 'w') as f:
            json.dump(verify_data, f)

        code, out, _ = run_script('report_stats.py', [
            '--ledger', str(ledger),
            '--verify', str(verify),
            '--queries', '10',
            '--rounds', '2',
            '--topic', 'Test Topic'
        ])
        check(code == 0, 'report_stats runs')
        check('Test Topic' in out, 'Topic in output')
        check('VERIFIED' in out, 'Verification stats in output')
        check('t1_authoritative' in out, 'Tier in output')


def test_all_scripts_exist():
    print("Checking all scripts exist...")
    scripts = ['source_score.py', 'evidence_ledger.py', 'verify_claims.py',
               'coverage.py', 'report_stats.py', 'selftest.py']
    for s in scripts:
        check((SKILL_DIR / s).exists(), f'{s} exists')


def test_no_external_deps():
    print("Checking no external dependencies (stdlib only)...")
    import ast
    stdlib_modules = {
        'argparse', 'csv', 'json', 're', 'sys', 'hashlib', 'tempfile', 'pathlib',
        'datetime', 'collections', 'itertools', 'urllib', 'subprocess', 'ast'
    }
    for script in SKILL_DIR.glob('*.py'):
        with open(script) as f:
            tree = ast.parse(f.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    mod = alias.name.split('.')[0]
                    if mod not in stdlib_modules and not mod.startswith('_'):
                        check(False, f'{script.name}: external import {mod}')
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    mod = node.module.split('.')[0]
                    if mod not in stdlib_modules and not mod.startswith('_'):
                        check(False, f'{script.name}: external import {mod}')
    check(True, 'All imports are stdlib')


def main():
    print("=" * 60)
    print("Hermes HyperResearch SELF-TEST")
    print("=" * 60)

    test_all_scripts_exist()
    test_no_external_deps()
    test_source_score()
    test_evidence_ledger()
    test_verify_claims()
    test_coverage()
    test_report_stats()

    print("=" * 60)
    print(f"Results: {PASS} passed, {FAIL} failed")
    if FAIL == 0:
        print("ALL CHECKS PASSED")
        return 0
    else:
        print("SOME CHECKS FAILED")
        return 1


if __name__ == '__main__':
    sys.exit(main())