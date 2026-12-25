#!/usr/bin/env python3
"""Apply an ExamCademy-pool merge to a local data-*.js bank.

Usage:
  python3 merge.py <local-data-js> <pool-json> <label> [--apply] [--since DATE]

Merge rules (SCRAPING-NOTES.md):
  - Keep existing `n` numbering and local answer keys; only fill what is missing.
  - Match by token-overlap similarity (>=0.62 duplicate, 0.55-0.75 review).
  - Fill missing `exp` / `domain` / `answer` on matched pairs from the source.
  - Consolidate intra-local duplicates (sim >= 0.62): keep the lower `n`,
    drop the higher, merge richer fields (visual/answerHtml/answer/exp/domain)
    into the kept entry; report answer conflicts.
  - Append unmatched source questions after max(n) (order-aware: ascending or
    descending banks), deduped against locals and each other.
  - Drag/drop & match sources become visual:true entries with an `ansimg-text`
    answerHtml mapping; stems are cleaned of markdown emphasis and DRAG DROP
    prefixes (Dec-11 formatting convention).

Default is a dry run; pass --apply to write. Prints a full change report.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mergelib import (load_data_js, dump_data_js, content_tokens, similarity,
                      answer_key, normalize, CACHE)

DUP_THRESHOLD = 0.62
REVIEW_LOW = 0.55


# ---------- source shaping ----------

def src_def(q):
    return q.get('definition') or {}


def src_stem(q):
    return src_def(q).get('stemRaw') or ''


def clean_stem(text):
    """Dec-11 convention: strip markdown emphasis, DRAG DROP prefixes, \\-artifacts."""
    if not text:
        return ''
    t = str(text)
    t = re.sub(r'\*\*([^*]+)\*\*', r'\1', t)   # **bold** -> bold
    t = t.replace('**', '').replace('__', '').replace('`', '')
    t = re.sub(r'^\s*DRAG\s+DROP\s*[:\-–]?\s*', '', t, flags=re.I)
    t = re.sub(r'\s*\\\s*\\\s*', '\n\n', t)     # \ \ artifacts -> paragraph break
    t = t.replace('CM DB', 'CMDB')
    t = re.sub(r'[ \t]+', ' ', t)
    return t.strip()


def clean_inline(text):
    """Choices render as plain text: strip markdown emphasis only."""
    if not text:
        return ''
    t = str(text)
    t = re.sub(r'\*\*([^*]+)\*\*', r'\1', t)
    t = t.replace('**', '').replace('`', '')
    return t.strip()


def has_unresolved_ref(text):
    return bool(re.search(r'\$[0-9a-f]{1,4}\b', str(text or '')))


def drop_unresolved(text):
    """Remove segments that are still broken $NN references."""
    if not text:
        return ''
    out = []
    for line in str(text).split('\n'):
        if re.fullmatch(r'\s*\$[0-9a-f]{1,4}\s*', line):
            continue
        out.append(line)
    return '\n'.join(out).strip()


def src_answer_letters(q):
    d = src_def(q)
    ans = [str(a).strip().upper() for a in (d.get('answers') or []) if str(a).strip()]
    return ''.join(sorted(ans))


def build_answer_html(q):
    """Render a drag_drop/match source answer as local ansimg-text HTML."""
    d = src_def(q)
    items = []
    for s in sorted(d.get('slots') or [], key=lambda x: x.get('index', 0)):
        label = clean_inline(s.get('label', ''))
        ans = clean_inline(s.get('answer', ''))
        if not label or not ans:
            continue
        if ans.startswith('http'):
            items.append(f'<li><strong>{label}</strong> &rarr; '
                         f'<img src="{ans}" alt="{ans}" loading="lazy"></li>')
        else:
            items.append(f'<li><strong>{label}</strong> &rarr; <strong>{ans}</strong></li>')
    if not items:
        # blanks/statements shapes
        for b in d.get('blanks') or []:
            if isinstance(b, dict) and b.get('answer'):
                items.append(f'<li><strong>{clean_inline(b.get("label") or b.get("id", ""))}'
                             f'</strong> &rarr; <strong>{clean_inline(b["answer"])}</strong></li>')
        for s in d.get('statements') or []:
            if isinstance(s, dict) and s.get('answer'):
                items.append(f'<li><strong>{clean_inline(s.get("text", ""))}'
                             f'</strong> &rarr; <strong>{clean_inline(s["answer"])}</strong></li>')
    if not items:
        return ''
    return ('<div class="ansimg-text"><p><strong>Answer mapping</strong></p><ul>'
            + ''.join(items) + '</ul></div>')


def is_visual_source(q):
    d = src_def(q)
    if d.get('type') in ('drag_drop', 'matching', 'match'):
        return True
    return bool((d.get('slots') or d.get('statements') or d.get('blanks'))
                and not d.get('choices'))


# ---------- matching ----------

def match(locals_, srcs):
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
    return l2s, s2l


def find_intra_dupes(locals_):
    ltx = {q['n']: content_tokens(q.get('q', '')) for q in locals_}
    lns = sorted(ltx)
    dupes = []   # (keep_n, drop_n, sim)
    for i, a in enumerate(lns):
        for b in lns[i + 1:]:
            s = similarity(ltx[a], ltx[b])
            if s >= DUP_THRESHOLD:
                dupes.append((a, b, s))
    return dupes


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('local')
    ap.add_argument('pool')
    ap.add_argument('label')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--since', default='2026-12-05')
    ap.add_argument('--consolidate', default='',
                    help='explicit keep:drop pairs, e.g. "83:113,269 152:182"')
    ap.add_argument('--append-srcs', default='',
                    help='source n to append regardless of best-local similarity')
    ap.add_argument('--skip-srcs', default='',
                    help='source n to suppress regardless of best-local similarity')
    ap.add_argument('--fix-answer', default='',
                    help='evidence-based answer fixes: "N:ANSWER[,N:ANSWER]"')
    ap.add_argument('--strip-dragdrop', default='',
                    help='local n whose leading "DRAG DROP" stem prefix to strip')
    ap.add_argument('--fix-exp-from', default='',
                    help='replace local exp with a source explanation: "N:SRC[,N:SRC]"')
    args = ap.parse_args()

    data = load_data_js(args.local)
    pool = json.load(open(args.pool))
    qs = data['questions']
    before = len(qs)
    by_n = {q['n']: q for q in qs}
    srcs = [q for q in pool['questions'] if q.get('definition')]
    src_by_n = {q['n']: q for q in srcs}
    report = []

    # ---- 1. match ----
    l2s, s2l = match(qs, srcs)

    # ---- 2. backfill matched pairs ----
    conflicts = []
    backfills = []
    for ln, (sn, s) in sorted(l2s.items()):
        if s < DUP_THRESHOLD:
            continue
        loc, src = by_n[ln], src_by_n[sn]
        d = src_def(src)
        la, sa = answer_key(loc.get('answer')), answer_key(src_answer_letters(src))
        if la and sa and la != sa:
            conflicts.append((ln, sn, la, sa))
        if not loc.get('exp') and d.get('explanation') and not has_unresolved_ref(d['explanation']):
            loc['exp'] = drop_unresolved(d['explanation'])
            backfills.append((ln, 'exp', f'src q{sn}'))
        if not loc.get('domain') and src.get('topic'):
            loc['domain'] = src['topic']
            backfills.append((ln, 'domain', f'src q{sn}'))
        if not loc.get('answer') and not loc.get('answerHtml') and sa:
            loc['answer'] = sa
            backfills.append((ln, 'answer', f'src q{sn}'))

    # ---- 3. consolidate (explicit list; auto DUP pairs reported only) ----
    consolidate = {}
    for part in args.consolidate.split():
        if ':' not in part:
            continue
        keep, drops = part.split(':', 1)
        consolidate[int(keep)] = [int(x) for x in drops.split(',') if x]
    dropped = {}
    for keep, drops in consolidate.items():
        if keep not in by_n:
            report.append(f'consolidate SKIP: keep n={keep} missing')
            continue
        kp = by_n[keep]
        for drop in drops:
            if drop not in by_n or drop in dropped:
                continue
            dp = by_n[drop]
            ka, da = answer_key(kp.get('answer')), answer_key(dp.get('answer'))
            if ka and da and ka != da:
                conflicts.append((keep, drop, ka, da, 'CONSOLIDATION'))
            # merge richer fields from the dropped entry into the kept one
            for field in ('answerHtml', 'visual'):
                if not kp.get(field) and dp.get(field):
                    kp[field] = dp[field]
            # upgrade: prefer an accessible ansimg-text mapping over an <img> answer
            kh, dh = str(kp.get('answerHtml') or ''), str(dp.get('answerHtml') or '')
            if '<img' in kh and 'ansimg-text' in dh:
                kp['answerHtml'] = dh
                report.append(f'consolidate n={drop}->n={keep}: upgraded answerHtml img->text')
            if not kp.get('exp') and dp.get('exp'):
                kp['exp'] = dp['exp']
            if not kp.get('domain') and dp.get('domain'):
                kp['domain'] = dp['domain']
            if not kp.get('answer') and dp.get('answer'):
                kp['answer'] = dp['answer']
            dropped[drop] = keep
            report.append(f'consolidate: dropped n={drop} into n={keep}')

    # auto-DUP pairs not in the explicit list: report as reviewed-kept
    for keep, drop, s in sorted(find_intra_dupes(qs), key=lambda x: x[1]):
        if drop in dropped or keep in dropped:
            continue
        if any(drop in v for v in consolidate.values()):
            continue
        report.append(f'reviewed-kept (not consolidated): n={keep} ~ n={drop} sim={s:.3f}')

    qs = [q for q in qs if q['n'] not in dropped]
    by_n = {q['n']: q for q in qs}

    # ---- 3b. explicit fixes (evidence-based; recorded in the report) ----
    for part in args.fix_answer.split(','):
        if ':' not in part:
            continue
        n_str, ans = part.split(':', 1)
        n = int(n_str)
        if n in by_n:
            old = answer_key(by_n[n].get('answer'))
            by_n[n]['answer'] = answer_key(ans)
            report.append(f'fix-answer: n={n} {old!r} -> {answer_key(ans)!r}')
        else:
            report.append(f'fix-answer SKIP: n={n} missing')
    for part in args.strip_dragdrop.split(','):
        if not part.strip():
            continue
        n = int(part)
        if n in by_n:
            q = by_n[n].get('q') or ''
            cleaned = re.sub(r'^\s*DRAG\s+DROP\s*[:\-]?\s*', '', q, flags=re.I)
            if cleaned != q:
                by_n[n]['q'] = cleaned
                report.append(f'strip-dragdrop: n={n} prefix removed')
    for part in args.fix_exp_from.split(','):
        if ':' not in part:
            continue
        n_str, s_str = part.split(':', 1)
        n, sn = int(n_str), int(s_str)
        if n not in by_n or sn not in src_by_n:
            report.append(f'fix-exp-from SKIP: n={n} src q{sn} missing')
            continue
        exp = (src_def(src_by_n[sn]).get('explanation') or '').strip()
        if exp and not has_unresolved_ref(exp):
            by_n[n]['exp'] = drop_unresolved(exp)
            report.append(f'fix-exp-from: n={n} exp replaced from src q{sn}')
        else:
            report.append(f'fix-exp-from SKIP: n={n} src q{sn} exp unresolved/empty')

    # ---- 4. append candidates ----
    force_append = {int(x) for x in args.append_srcs.split(',') if x}
    force_skip = {int(x) for x in args.skip_srcs.split(',') if x}
    ltx = {q['n']: content_tokens(q.get('q', '')) for q in qs}
    candidates = []
    for src in sorted(srcs, key=lambda x: x['n']):
        if src['n'] in s2l:
            continue
        st = content_tokens(src_stem(src))
        best_local = max(((similarity(st, lt), ln) for ln, lt in ltx.items()),
                         key=lambda x: x[0], default=(0, None))
        if src['n'] in force_skip:
            report.append(f'skip-append (forced): src q{src["n"]}')
            continue
        if src['n'] in force_append:
            report.append(f'force-append: src q{src["n"]} (best local n={best_local[1]} '
                          f'sim={best_local[0]:.3f} — reviewed as distinct question)')
        elif best_local[0] >= DUP_THRESHOLD:
            report.append(f'skip-append: src q{src["n"]} ~ local n={best_local[1]} '
                          f'(sim={best_local[0]:.3f})')
            continue
        elif best_local[0] >= REVIEW_LOW:
            report.append(f'REVIEW: src q{src["n"]} weak match local n={best_local[1]} '
                          f'(sim={best_local[0]:.3f}) — not appended')
            continue
        # dedupe against already-accepted candidates; forced appends were
        # hand-reviewed as distinct and bypass this too (family-preamble
        # inflation can exceed the threshold between genuinely different
        # questions, e.g. CCAO-F q57 diagnostic-steps vs q92 evaluation-checklist)
        dup = False
        if src['n'] not in force_append:
            for c in candidates:
                if similarity(st, content_tokens(src_stem(c['src']))) >= DUP_THRESHOLD:
                    dup = True
                    report.append(f'skip-append: src q{src["n"]} dup of src q{c["src"]["n"]}')
                    break
        if dup:
            continue
        candidates.append({'src': src, 'tokens': st})

    # assign n: after max(n), order-aware (default=0 for freshly scaffolded empty banks)
    max_n = max((q['n'] for q in qs), default=0)
    ns_sorted = [q['n'] for q in qs]
    descending = len(ns_sorted) > 1 and ns_sorted[0] > ns_sorted[-1]
    new_entries = []
    next_n = max_n
    for c in candidates:
        src = c['src']
        d = src_def(src)
        next_n += 1
        entry = {'n': next_n, 'domain': src.get('topic') or '', 'ctx': -1,
                 'q': clean_stem(src_stem(src))}
        if is_visual_source(src):
            entry['visual'] = True
            entry['choices'] = {}
            entry['answer'] = ''
            html = build_answer_html(src)
            if html:
                entry['answerHtml'] = html
        else:
            entry['choices'] = {cl.get('label', chr(65 + i)): clean_inline(cl.get('text', ''))
                                for i, cl in enumerate(d.get('choices') or [])}
            entry['answer'] = src_answer_letters(src)
        exp = drop_unresolved(d.get('explanation') or '')
        if exp:
            entry['exp'] = exp
        new_entries.append(entry)
        report.append(f'append: src q{src["n"]} -> n={next_n} '
                      f'[{src.get("qtype")}] topic={src.get("topic")!r} '
                      f'date={(src.get("dateCreated") or "?")[:10]} '
                      f'ans={entry["answer"]!r} {normalize(entry["q"])[:70]!r}')

    if descending:
        qs = sorted(new_entries, key=lambda e: -e['n']) + qs
    else:
        qs = qs + sorted(new_entries, key=lambda e: e['n'])
    data['questions'] = qs

    # ---- report ----
    print(f'== {args.label} merge ({"APPLY" if args.apply else "DRY-RUN"})')
    print(f'bank: {before} -> {len(qs)} questions '
          f'(+{len(new_entries)} appended, -{len(dropped)} consolidated)')
    print(f'\nmatched pairs (>= {DUP_THRESHOLD}): '
          f'{sum(1 for _, (sn, s) in l2s.items() if s >= DUP_THRESHOLD)}')
    print(f'backfills: {len(backfills)}')
    for ln, field, srcn in backfills:
        print(f'   n={ln} {field} <- {srcn}')
    print(f'\nanswer conflicts (local kept): {len(conflicts)}')
    for row in conflicts:
        print(f'   {row}')
    print(f'\nconsolidations: {len(dropped)}')
    for drop, keep in sorted(dropped.items()):
        print(f'   n={drop} merged into n={keep}')
    print(f'\nappend candidates: {len(candidates)}')
    print(f'\nfull report:')
    for line in report:
        print('   ' + line)

    # new-since note
    new_srcs = [q for q in srcs if (q.get('dateCreated') or '') > args.since]
    print(f'\nsources created after {args.since}: {len(new_srcs)} '
          f'({sum(1 for q in new_srcs if q["n"] in s2l)} matched, '
          f'{sum(1 for q in new_srcs if q["n"] not in s2l)} unmatched)')

    if args.apply:
        dump_data_js(args.local, data)
        print(f'\nWROTE {args.local}')
    else:
        print('\n(dry run — pass --apply to write)')


if __name__ == '__main__':
    main()
