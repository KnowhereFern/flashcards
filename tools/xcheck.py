#!/usr/bin/env python3
"""Cross-check a local cert bank against staged third-party xref sources.

Repeatable "is our bank still the best / most complete bank?" workflow for ANY
exam in the repo. For every staged source question it:

  1. matches the source stem to the local bank (token-overlap similarity,
     same >= 0.62 duplicate threshold as merge.py), and
  2. compares answer keys by choice TEXT, not letters - sources reorder
     choices, and letter-key comparison produced 82 false disagreements
     against SandeepRana1001 in the 2026-12-24 check (content-based: 110/126).

Per-source report: matched / agree / disagree / no-text-match / unmatched,
plus a REFRESH SIGNAL: unmatched > 0 means the source holds questions the
bank does not (candidate appends); disagreements are conflict-review
candidates for the next merge.

Sources are declared per exam in xcheck-sources.json (paths relative to this
directory). Sniffing is format-agnostic: stems from q/question/text/stem/
stemRaw/prompt; choices from dict or list (str, {letter|label|id,text});
correct from answer/answers/correct/correct_answers/correctKey (letters,
0-based indexes, or option ids). .js files with `const X = [...]` are parsed
by quoting unquoted keys + ast.literal_eval.

Usage (run from tools/):
    python3 xcheck.py cis-df
    python3 xcheck.py ccaf --sources itexams,quizmill
    python3 xcheck.py ai-103 --bank ../data-ai103.js
"""
import argparse
import ast
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mergelib import load_data_js, content_tokens, similarity, answer_key, normalize  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REGISTRY = os.path.join(HERE, 'xcheck-sources.json')
DUP_THRESHOLD = 0.62

STEM_KEYS = ('q', 'question', 'text', 'stem', 'stemRaw', 'prompt')
CORRECT_KEYS = ('answer', 'answers', 'correct', 'correct_answers',
                'correctAnswers', 'correctKey', 'correct_key')


def _stem_of(d):
    for k in STEM_KEYS:
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            return v
    return ''


def _choices_of(d):
    """Return (letter->text map, ordered text list, id->text map)."""
    ch = d.get('choices')
    if ch is None:
        ch = d.get('options')
    cmap, olist, idmap = {}, [], {}
    if isinstance(ch, dict):
        for k, v in ch.items():
            txt = v if isinstance(v, str) else (v.get('text') or '')
            cmap[str(k).strip()] = txt
            olist.append(txt)
    elif isinstance(ch, list):
        for i, o in enumerate(ch):
            if isinstance(o, str):
                lab = chr(65 + i)
                txt = o
            elif isinstance(o, dict):
                lab = str(o.get('letter') or o.get('label') or o.get('id') or chr(65 + i)).strip()
                txt = o.get('text') or o.get('value') or ''
                oid = str(o.get('id') or '').strip()
                if oid:
                    idmap[oid] = txt
            else:
                continue
            cmap[lab] = txt
            olist.append(txt)
    return cmap, olist, idmap


def _correct_texts(d):
    cmap, olist, idmap = _choices_of(d)
    raw = None
    for k in CORRECT_KEYS:
        v = d.get(k)
        if v not in (None, '', [], {}):
            raw = v
            break
    if raw is None:
        return []
    items = raw if isinstance(raw, list) else [raw]
    out = []
    for it in items:
        if isinstance(it, bool):
            continue
        if isinstance(it, int):  # 0-based option index (sandeep-quiz.js style)
            if 0 <= it < len(olist):
                out.append(olist[it])
            continue
        s = str(it).strip()
        if not s:
            continue
        if s in cmap or s.lower() in idmap:
            out.append(cmap.get(s) or idmap.get(s.lower()))
            continue
        # comma/space-joined letter keys ("B,C", "B C") and concatenated keys
        # ("BC", itexams style) -> split into single letter keys
        tokens = [t for t in re.split(r'[^A-Za-z]+', s) if t]
        if len(tokens) == 1 and len(tokens[0]) > 1 and set(tokens[0]) <= set('ABCDEFGHIJ'):
            tokens = list(tokens[0])
        if len(tokens) > 1:
            for t in tokens:
                out.append(cmap.get(t.upper()) or idmap.get(t.lower()) or t.upper())
            continue
        out.append(s)
    return [t for t in out if t]


def _load_jsonish(path):
    txt = open(path, encoding='utf-8').read()
    if path.endswith('.js') or 'const ' in txt[:200]:
        arr = txt[txt.index('['):txt.rindex(']') + 1]
        arr = re.sub(r'([{,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:', r'\1"\2":', arr)
        arr = re.sub(r'\b(true|false|null)\b',
                     lambda m: {'true': 'True', 'false': 'False', 'null': 'None'}[m.group(1)], arr)
        data = ast.literal_eval(arr)
    else:
        data = json.loads(txt)
    if isinstance(data, dict):
        for k in ('questions', 'items', 'data'):
            if isinstance(data.get(k), list):
                data = data[k]
                break
    if not isinstance(data, list):
        raise ValueError(f'{path}: not a list of question dicts')
    return data


def load_source(spec):
    """Return list of (stem, [correct option texts]) for one registry entry."""
    path = spec['path'] if os.path.isabs(spec['path']) else os.path.join(HERE, spec['path'])
    data = _load_jsonish(path)
    fk, fv = spec.get('filter_key'), spec.get('filter_val')
    if fk:
        kept = []
        for d in data:
            if fk == 'id_prefix':
                if str(d.get('id', '')).startswith(fv):
                    kept.append(d)
            elif str(d.get(fk)) == fv:
                kept.append(d)
        data = kept
    out = []
    for d in data:
        if not isinstance(d, dict):
            continue
        stem = _stem_of(d)
        if stem.strip():
            out.append((stem, _correct_texts(d)))
    return out


def choice_texts(bq):
    return {k: normalize(v or '') for k, v in (bq.get('choices') or {}).items()}


def content_compare(bq, src_correct_texts):
    """Map source-correct option TEXTS onto local choice letters."""
    ct = choice_texts(bq)
    la = answer_key(bq.get('answer'))
    got = set()
    for t in src_correct_texts:
        tn = normalize(t or '')
        if not tn:
            continue
        hit = None
        for k, v in ct.items():
            if v == tn:
                hit = k
                break
        if hit is None:
            for k, v in ct.items():
                if v and similarity(content_tokens(tn), content_tokens(v)) >= 0.9:
                    hit = k
                    break
        if hit:
            got.add(hit)
    return (''.join(sorted(got)) or None), la


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('exam', help='exam id as in xcheck-sources.json (e.g. cis-df)')
    ap.add_argument('--bank', default=None, help='override bank path')
    ap.add_argument('--sources', default='', help='comma-separated source names to limit to')
    ap.add_argument('--out', default='', help='also write the report here')
    args = ap.parse_args()

    registry = json.load(open(REGISTRY))
    entry = registry.get(args.exam)
    if entry is None:
        print(f'xcheck: no registry entry for {args.exam!r}; known: {sorted(registry)}')
        return 2
    bank_path = args.bank or os.path.join(HERE, entry.get('bank', f'../data-{args.exam}.js'))
    bank = load_data_js(bank_path)['questions']
    by = {q['n']: q for q in bank}
    btx = [(q['n'], content_tokens(q['q']), q) for q in bank]

    want = {s for s in args.sources.split(',') if s}
    specs = [s for s in entry.get('sources', []) if not want or s.get('name') in want]

    lines = [f'== xcheck {args.exam}: bank={len(bank)}q sources={len(specs)}']
    total_unmatched = 0
    for spec in specs:
        name = spec.get('name', spec['path'])
        nature = spec.get('nature', 'dump')
        try:
            items = load_source(spec)
        except Exception as e:  # noqa: BLE001 - report, don't crash the run
            lines.append(f'-- {name}: LOAD FAIL {type(e).__name__}: {e}')
            continue
        matched = agree = disagree = nomatch = 0
        dis, un = [], []
        for stem, correct_texts in items:
            st = content_tokens(stem)
            s, n, bq = max(((similarity(st, bt), nn, q) for nn, bt, q in btx), default=(0, 0, None))
            if s < DUP_THRESHOLD:
                un.append((round(s, 2), stem[:90]))
                continue
            matched += 1
            ca, la = content_compare(bq, correct_texts)
            if ca is None:
                nomatch += 1
            elif ca == la:
                agree += 1
            else:
                disagree += 1
                dis.append((n, la, ca, [t[:70] for t in correct_texts], stem[:70]))
        if nature == 'practice':
            # original (non-dump) practice sets: coverage is informational,
            # unmatched questions are expected and are NOT refresh candidates
            lines.append(f'-- {name} [practice set]: n={len(items)} matched={matched} '
                         f'agree={agree} disagree={disagree} no-text-match={nomatch} '
                         f'unmatched={len(un)} (original questions, coverage-only)')
        else:
            total_unmatched += len(un)
            lines.append(f'-- {name}: n={len(items)} matched={matched} agree={agree} '
                         f'disagree={disagree} no-text-match={nomatch} unmatched={len(un)}')
        for n, la, ca, src, stem in dis[:10]:
            lines.append(f'   DISAGREE n={n} local={la} src-content={ca} :: {stem}')
            lines.append(f'      src-correct: {src}')
        for s, stem in un[:6]:
            lines.append(f'   UNMATCHED sim={s} :: {stem}')
    lines.append('')
    if not specs:
        lines.append(f'REFRESH SIGNAL: no xref sources staged for {args.exam}; '
                     'stage them in xcheck-sources.json (see tools/README.md) or itexams/GitHub per SCRAPING-NOTES.md.')
    elif total_unmatched:
        lines.append(f'REFRESH SIGNAL: {total_unmatched} dump-source questions are NOT in the bank '
                     '-> harvest/merge candidates; disagreements above are conflict-review candidates.')
    else:
        lines.append('REFRESH SIGNAL: none - bank covers every staged dump-source question; '
                     'disagreements (if any) are review-band conflicts, keys kept local unless 2+ sources flip them.')
    report = '\n'.join(lines)
    print(report)
    out = args.out or os.path.join(HERE, '.cache', f'{args.exam}-xcheck.txt')
    with open(out, 'w', encoding='utf-8') as f:
        f.write(report + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())