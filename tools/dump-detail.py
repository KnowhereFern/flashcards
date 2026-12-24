#!/usr/bin/env python3
"""Dump full local entries and/or source entries for merge decisions.

Usage:
  python3 dump-detail.py <local-js> <pool-json> --locals 152,182 --srcs 194,214
"""
import argparse
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mergelib import load_data_js, content_tokens, similarity, answer_key


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('local')
    ap.add_argument('pool')
    ap.add_argument('--locals', default='')
    ap.add_argument('--srcs', default='')
    ap.add_argument('--match-locals', default='',
                    help='for each named local, show best source matches')
    args = ap.parse_args()

    data = load_data_js(args.local)
    pool = json.load(open(args.pool))
    by = {q['n']: q for q in data['questions']}
    srcs = {q['n']: q for q in pool['questions'] if q.get('definition')}

    for n in [int(x) for x in args.locals.split(',') if x]:
        q = by.get(n)
        if not q:
            print(f'local n={n}: MISSING')
            continue
        print(f'===== LOCAL n={n} domain={q.get("domain")!r} ans={answer_key(q.get("answer"))!r} '
              f'visual={bool(q.get("visual"))}')
        print('Q:', q.get('q', ''))
        print('CHOICES:', json.dumps(q.get('choices') or {}, ensure_ascii=False)[:600])
        if q.get('answerHtml'):
            print('ANSWERHTML:', q['answerHtml'][:500])
        print('EXP:', (q.get('exp') or '')[:400])
        print()

    for n in [int(x) for x in args.srcs.split(',') if x]:
        q = srcs.get(n)
        if not q:
            print(f'src q{n}: MISSING')
            continue
        d = q['definition']
        print(f'===== SRC q{n} type={d.get("type")} topic={q.get("topic")!r} '
              f'date={(q.get("dateCreated") or "?")[:10]} verified={q.get("status")!r}')
        print('STEM:', d.get('stemRaw', ''))
        print('CHOICES:', json.dumps({c.get("label"): c.get("text") for c in d.get("choices") or []},
                                     ensure_ascii=False)[:600])
        print('ANSWERS:', d.get('answers'), 'blanks:', d.get('blanks'))
        print('EXP:', (d.get('explanation') or '')[:300])
        print()

    for n in [int(x) for x in args.match_locals.split(',') if x]:
        q = by.get(n)
        if not q:
            continue
        lt = content_tokens(q.get('q', ''))
        scored = []
        for sn, sq in srcs.items():
            d = sq['definition']
            st = content_tokens(d.get('stemRaw', ''))
            scored.append((similarity(lt, st), sn))
        scored.sort(reverse=True)
        print(f'===== local n={n} best source matches:')
        for s, sn in scored[:4]:
            print(f'   src q{sn} sim={s:.3f} ans={answer_key(srcs[sn]["definition"].get("answers"))!r} '
                  f'{(srcs[sn]["definition"].get("stemRaw") or "")[:80]!r}')
        print()


if __name__ == '__main__':
    main()
