#!/usr/bin/env python3
"""
evidence_ledger.py — Append-only JSONL evidence ledger (stdlib only).

Usage:
  python3 evidence_ledger.py init <path>
  python3 evidence_ledger.py add <path> --claim "..." --url "..." --title "..." --quote "..." --subq SQ1 --accessed 2026-12-06
  python3 evidence_ledger.py list <path> [--subq SQ1] [--json]
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def compute_entry_id(entry: dict) -> str:
    """Stable hash of claim+url+quote to detect duplicates."""
    key = f"{entry['claim']}|{entry['url']}|{entry['quote']}".encode()
    return hashlib.sha256(key).hexdigest()[:16]


def init_ledger(path: str):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).touch()
    print(f'Initialized ledger at {path}')


def add_entry(path: str, claim: str, url: str, title: str, quote: str, subq: str, accessed: str):
    entry = {
        'id': '',  # filled after
        'claim': claim,
        'url': url,
        'title': title,
        'quote': quote,
        'subq': subq,
        'accessed': accessed,
        'added': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    }
    entry['id'] = compute_entry_id(entry)

    # Check for duplicate
    if Path(path).exists():
        with open(path, 'r') as f:
            for line in f:
                try:
                    existing = json.loads(line)
                    if existing.get('id') == entry['id']:
                        print(f'Duplicate entry skipped (id={entry["id"]})')
                        return
                except json.JSONDecodeError:
                    pass

    with open(path, 'a') as f:
        f.write(json.dumps(entry, ensure_ascii=False) + '\n')
    print(f'Added entry {entry["id"]} for {subq}')


def list_entries(path: str, subq_filter: str = None, as_json: bool = False):
    if not Path(path).exists():
        print(f'Ledger not found: {path}')
        return

    entries = []
    with open(path, 'r') as f:
        for line in f:
            try:
                entry = json.loads(line)
                if subq_filter and entry.get('subq') != subq_filter:
                    continue
                entries.append(entry)
            except json.JSONDecodeError:
                pass

    if as_json:
        json.dump(entries, sys.stdout, indent=2)
        print()
    else:
        for e in entries:
            print(f"[{e['id']}] {e['subq']} | {e['claim'][:80]}...")
            print(f"    Source: {e['title']} ({e['url']})")
            print(f"    Quote: {e['quote'][:120]}...")
            print()


def main():
    ap = argparse.ArgumentParser(description='Evidence ledger CLI')
    sub = ap.add_subparsers(dest='cmd', required=True)

    ap_init = sub.add_parser('init', help='Initialize ledger file')
    ap_init.add_argument('path')

    ap_add = sub.add_parser('add', help='Add entry')
    ap_add.add_argument('path')
    ap_add.add_argument('--claim', required=True)
    ap_add.add_argument('--url', required=True)
    ap_add.add_argument('--title', required=True)
    ap_add.add_argument('--quote', required=True)
    ap_add.add_argument('--subq', required=True)
    ap_add.add_argument('--accessed', required=True)

    ap_list = sub.add_parser('list', help='List entries')
    ap_list.add_argument('path')
    ap_list.add_argument('--subq', help='Filter by sub-question tag')
    ap_list.add_argument('--json', action='store_true')

    args = ap.parse_args()

    if args.cmd == 'init':
        init_ledger(args.path)
    elif args.cmd == 'add':
        add_entry(args.path, args.claim, args.url, args.title, args.quote, args.subq, args.accessed)
    elif args.cmd == 'list':
        list_entries(args.path, args.subq, args.json)


if __name__ == '__main__':
    main()