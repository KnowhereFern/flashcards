#!/usr/bin/env python3
"""Cluster intra-local DUP pairs into components and dump full stems for review.

Usage: python3 review-dupes.py <local-data-js> [min-sim]
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mergelib import load_data_js, content_tokens, similarity, answer_key

DUP = 0.62


def main():
    path = sys.argv[1]
    data = load_data_js(path)
    qs = data['questions']
    by = {q['n']: q for q in qs}
    ltx = {q['n']: content_tokens(q.get('q', '')) for q in qs}
    lns = sorted(ltx)

    # edges
    edges = {}
    for i, a in enumerate(lns):
        for b in lns[i + 1:]:
            s = similarity(ltx[a], ltx[b])
            if s >= DUP:
                edges.setdefault(a, set()).add(b)
                edges.setdefault(b, set()).add(a)

    # components
    seen = set()
    comps = []
    for n in lns:
        if n in seen or n not in edges:
            continue
        stack = [n]
        comp = set()
        while stack:
            x = stack.pop()
            if x in comp:
                continue
            comp.add(x)
            stack.extend(edges.get(x, ()))
        seen |= comp
        comps.append(sorted(comp))
    comps.sort(key=lambda c: -len(c))

    print(f'{len(comps)} components involving {sum(len(c) for c in comps)} questions\n')
    for ci, comp in enumerate(comps, 1):
        print(f'===== COMPONENT {ci}: n={comp}')
        for n in comp:
            q = by[n]
            print(f'--- n={n} domain={q.get("domain")!r} ans={answer_key(q.get("answer"))!r} '
                  f'visual={bool(q.get("visual"))} answerHtml={"Y" if q.get("answerHtml") else "N"}')
            print(f'    Q: {q.get("q", "")[:400]}')
            exp = (q.get('exp') or '')[:150]
            print(f'    EXP: {exp!r}')
        # pairwise sims within component
        print('  pairwise sims:')
        for i, a in enumerate(comp):
            for b in comp[i + 1:]:
                s = similarity(ltx[a], ltx[b])
                print(f'    n={a} ~ n={b}: {s:.3f} '
                      f'ans {answer_key(by[a].get("answer"))!r}/{answer_key(by[b].get("answer"))!r}')
        print()


if __name__ == '__main__':
    main()
