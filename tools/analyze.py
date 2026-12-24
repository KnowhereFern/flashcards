#!/usr/bin/env python3
"""Analyze a harvested ExamCademy pool against a local bank.

Usage:
  python3 analyze.py <local-data-js> <pool-json> <label> [--xref-dir DIR]

Reports: matched pairs + answer conflicts, weak (review-band) matches,
unmatched locals, unmatched sources (append candidates), sources created
after the last update, intra-local near-duplicate pairs, and cross-reference
validation against itexams/ivanbbaev/sandeep pools found in --xref-dir
(default .cache).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mergelib import (load_data_js, content_tokens, similarity, answer_key,
                      normalize, CACHE, load_ivanbbaev, load_sandeep,
                      load_itexams, load_quizmill, load_windinglabs)

DUP_THRESHOLD = 0.62
REVIEW_LOW = 0.55


def src_stem(q):
    d = q.get('definition') or {}
    return d.get('stemRaw') or q.get('stem') or ''


def src_answer(q):
    d = q.get('definition') or {}
    ans = list(d.get('answers') or [])
    for b in d.get('blanks') or []:
        if isinstance(b, dict) and b.get('answer'):
            ans.append(b['answer'])
    return answer_key(ans)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('local')
    ap.add_argument('pool')
    ap.add_argument('label')
    ap.add_argument('--xref-dir', default=CACHE)
    ap.add_argument('--since', default='2026-12-05',
                    help='flag sources created after this date as new')
    args = ap.parse_args()

    local = load_data_js(args.local)
    pool = json.load(open(args.pool))
    locals_ = local['questions']
    srcs = [q for q in pool['questions'] if q.get('definition')]
    print(f'== {args.label}: local={len(locals_)} source-ok={len(srcs)} '
          f'source-total-field={pool.get("total")}')

    # ---- one-to-one matching (greedy by similarity desc) ----
    ltx = {q['n']: content_tokens(q.get('q', '')) for q in locals_}
    stx = {q['n']: content_tokens(src_stem(q)) for q in srcs}
    pairs = []
    for ln, lt in ltx.items():
        for sn, st in stx.items():
            s = similarity(lt, st)
            if s >= REVIEW_LOW:
                pairs.append((s, ln, sn))
    pairs.sort(key=lambda x: -x[0])
    l2s, s2l = {}, {}
    for s, ln, sn in pairs:
        if ln in l2s or sn in s2l:
            continue
        l2s[ln] = (sn, s)
        s2l[sn] = (ln, s)

    matched = [(s, ln, sn) for s, ln, sn in pairs
               if ln in l2s and l2s[ln][1] == s and s >= REVIEW_LOW]
    print(f'\n-- matched pairs: {len(matched)} '
          f'(>= {DUP_THRESHOLD}: {sum(1 for s, _, _ in matched if s >= DUP_THRESHOLD)}, '
          f'review band: {sum(1 for s, _, _ in matched if s < DUP_THRESHOLD)})')

    by_n = {q['n']: q for q in locals_}
    src_by_n = {q['n']: q for q in srcs}
    conflicts = []
    weak = []
    for s, ln, sn in matched:
        la = answer_key(by_n[ln].get('answer'))
        sa = src_answer(src_by_n[sn])
        if s < DUP_THRESHOLD:
            weak.append((round(s, 3), ln, sn, la, sa))
        if la and sa and la != sa:
            conflicts.append((ln, sn, la, sa))
    print(f'\n-- answer conflicts (local kept): {len(conflicts)}')
    for ln, sn, la, sa in conflicts:
        print(f'   local n={ln} vs src q{sn}: local={la} src={sa}')
    print(f'\n-- weak matches (review band {REVIEW_LOW}-{DUP_THRESHOLD}): {len(weak)}')
    for s, ln, sn, la, sa in weak:
        print(f'   sim={s} local n={ln} vs src q{sn} (local={la} src={sa}) '
              f'{normalize(src_stem(src_by_n[sn]))[:70]!r}')

    unmatched_locals = [q['n'] for q in locals_ if q['n'] not in l2s]
    unmatched_srcs = [q for q in srcs if q['n'] not in s2l]
    print(f'\n-- unmatched locals ({len(unmatched_locals)}): {unmatched_locals}')
    print(f'\n-- unmatched sources ({len(unmatched_srcs)}) -> append candidates:')
    for q in sorted(unmatched_srcs, key=lambda x: x['n']):
        print(f'   src q{q["n"]} [{q.get("qtype")}] topic={q.get("topic")!r} '
              f'date={(q.get("dateCreated") or "?")[:10]} '
              f'verified={q.get("status")!r} ans={src_answer(q)!r}')
        print(f'      {normalize(src_stem(q))[:110]!r}')

    new_srcs = [q for q in srcs if (q.get('dateCreated') or '') > args.since]
    print(f'\n-- sources created after {args.since}: {len(new_srcs)}')
    for q in sorted(new_srcs, key=lambda x: x['n']):
        m = ('MATCHED local n=%s' % l2s[q['n']][0]) if q['n'] in s2l else 'UNMATCHED'
        print(f'   src q{q["n"]} date={(q.get("dateCreated") or "?")[:10]} {m} '
              f'{normalize(src_stem(q))[:80]!r}')

    # ---- intra-local near-duplicates ----
    print(f'\n-- intra-local near-duplicate pairs (sim >= {REVIEW_LOW}):')
    lns = sorted(ltx)
    seen = 0
    for i, a in enumerate(lns):
        for b in lns[i + 1:]:
            s = similarity(ltx[a], ltx[b])
            if s >= REVIEW_LOW:
                seen += 1
                tag = 'DUP' if s >= DUP_THRESHOLD else 'review'
                print(f'   [{tag}] n={a} vs n={b} sim={s:.3f} '
                      f'ans {answer_key(by_n[a].get("answer"))!r}/'
                      f'{answer_key(by_n[b].get("answer"))!r} '
                      f'{normalize(by_n[a].get("q", ""))[:70]!r}')
    if not seen:
        print('   (none)')

    # ---- cross-reference validation ----
    print('\n-- cross-reference validation:')
    xdir = args.xref_dir
    import glob
    xref_sets = []
    p = os.path.join(xdir, 'ivanbbaev-questions.json')
    if os.path.exists(p):
        try:
            xref_sets.append(('ivanbbaev', load_ivanbbaev(p)))
        except Exception as e:
            print(f'   ivanbbaev: error {e}')
    p = os.path.join(xdir, 'sandeep-quiz.js')
    if os.path.exists(p):
        try:
            xref_sets.append(('sandeep', load_sandeep(p)))
        except Exception as e:
            print(f'   sandeep: error {e}')
    for p in sorted(glob.glob(os.path.join(xdir, '*-itexams.json'))):
        try:
            xref_sets.append(('itexams', load_itexams(p)))
        except Exception as e:
            print(f'   itexams: error {e}')
    for fname, loader, label in (('quizmill-questions.json', load_quizmill, 'quizmill'),
                                 ('windinglabs-questions.json', load_windinglabs,
                                  'windinglabs')):
        p = os.path.join(xdir, fname)
        if os.path.exists(p):
            try:
                xref_sets.append((label, loader(p)))
            except Exception as e:
                print(f'   {label}: error {e}')
    if not xref_sets:
        print('   (no cross-reference sources found in %s)' % xdir)
    for label, xs in xref_sets:
        agree = disagree = 0
        details = []
        for ln, (sn, s) in l2s.items():
            if s < DUP_THRESHOLD:
                continue
            la = answer_key(by_n[ln].get('answer'))
            best = None
            for x in xs:
                xs2 = similarity(content_tokens(by_n[ln].get('q', '')),
                                 content_tokens(x['stem']))
                if xs2 >= DUP_THRESHOLD and (best is None or xs2 > best[0]):
                    best = (xs2, x)
            if best:
                xa = answer_key(best[1]['answer'])
                if xa == la:
                    agree += 1
                else:
                    disagree += 1
                    details.append((ln, best[1]['n'], la, xa))
        print(f'   {label}: {len(xs)} q; matched-vs-local agree={agree} '
              f'disagree={disagree}')
        for ln, xn, la, xa in details:
            print(f'      local n={ln} vs {label} #{xn}: local={la} xref={xa}')


if __name__ == '__main__':
    main()
