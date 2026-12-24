#!/usr/bin/env python3
"""Normalize bank question order to newest-first (descending n).

Usage: python3 order-banks.py [--apply] [data-*.js ...]

Study order follows the questions array; the convention (since 2026-12-24,
extending the 2026-12-16 CIS-DF change) is newest-first: the highest `n`
(first) so studying starts with the newest questions. Each question keeps
its `n` (localStorage progress keys); only the array order changes.
Banks already descending are left untouched.

Default is a dry run; pass --apply to write.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mergelib import load_data_js, dump_data_js

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = ['data-cisdf.js', 'data-ccaf.js', 'data-ai500.js', 'data-ai103.js']


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('files', nargs='*', default=None)
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()
    files = args.files or [os.path.join(REPO, f) for f in DEFAULT]

    for path in files:
        data = load_data_js(path)
        qs = data['questions']
        ns = [q['n'] for q in qs]
        if len(ns) < 2:
            print(f'{os.path.basename(path)}: <2 questions, skip')
            continue
        if ns[0] > ns[-1]:
            print(f'{os.path.basename(path)}: already newest-first '
                  f'({ns[0]} .. {ns[-1]}), skip')
            continue
        data['questions'] = list(reversed(qs))
        print(f'{os.path.basename(path)}: REVERSED {ns[0]} .. {ns[-1]} -> '
              f'{ns[-1]} .. {ns[0]} ({len(qs)} questions)')
        if args.apply:
            dump_data_js(path, data)
            print(f'  wrote {path}')
    if not args.apply:
        print('(dry run — pass --apply to write)')


if __name__ == '__main__':
    main()
