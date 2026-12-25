#!/usr/bin/env python3
"""Onboard a NEW exam into the cert-flashcards workflow: source search, scaffold, extract, register.

Supports the full "add a new exam" path used for bank refreshes and first-time
onboarding alike:

  --search    probe candidate question sources for the exam (ExamCademy index
              page + question count, itexams, ExamTopics, GitHub repo search)
              and print statuses/counts so you can pick extraction targets.
  --scaffold  write the data-<id>.js bank skeleton (EXAM_DATA registration,
              empty questions array), add its <script> tag to index.html
              (same ?v= as the existing data tags), and add an empty entry to
              xcheck-sources.json. Idempotent: existing pieces are left alone.
  (default)   print the remaining pipeline steps (harvest -> xcheck ->
              analyze -> merge -> order -> bump -> tests -> commit).

After scaffolding, extraction is the usual pipeline (run from tools/):
    python3 harvest.py <provider> <slug> <maxN> --out .cache/<id>-pool.json
    python3 xcheck.py <id>          # stage third-party sources first if any
    python3 analyze.py ../data-<id>.js .cache/<id>-pool.json <LABEL>
    python3 merge.py ../data-<id>.js .cache/<id>-pool.json <LABEL> --apply
    python3 order-banks.py <id> --apply   # newest-first invariant

Usage:
    python3 newexam.py ccao-f --provider anthropic --slug ccao-f --search
    python3 newexam.py ccao-f --provider anthropic --slug ccao-f --scaffold \
        --code CCAO-F --title "Anthropic CCAO-F Flashcards" --subtitle "..."
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
UA = {'User-Agent': 'Mozilla/5.0 (cert-flashcards-sync; newexam.py)'}


def fetch(url, timeout=30):
    """Return (status, text). status is the HTTP code, or 0/URLError code-ish."""
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.getcode(), r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, (e.read() or b'').decode('utf-8', 'replace')
    except Exception as e:  # noqa: BLE001 - discovery must not crash
        return 0, f'{type(e).__name__}: {e}'


def search(provider, slug, code):
    print(f'== source search: {code or slug} ({provider}/{slug})')
    st, body = fetch(f'https://examcademy.com/exams/{provider}/{slug}/1')
    m = re.search(r'(\d+)\s*(?:questions|Q&A)', body, re.I)
    print(f'  examcademy /exams/{provider}/{slug}/1 -> HTTP {st}'
          + (f', claims {m.group(1)} questions' if m and st == 200 else ''))
    if st == 200:
        print('    extraction: harvest.py follows /q/<n>-anything 308-redirects; guest RSC payload')
    st, _ = fetch(f'https://www.itexams.com/exam/{(code or slug).upper()}/1')
    print(f'  itexams /exam/{(code or slug).upper()}/1 -> HTTP {st} (quota ~5 page-views/IP/day)')
    st, _ = fetch(f'https://www.examtopics.com/exams/{provider}/{slug}/view/')
    print(f'  examtopics /exams/{provider}/{slug}/view/ -> HTTP {st} (server-render needs login; '
          'discussion pages ungated, see arvind88765/examtopics-scraper)')
    q = urllib.parse.quote(f'{slug} questions servicenow' if provider == 'servicenow' else f'{slug} questions')
    st, body = fetch(f'https://api.github.com/search/repositories?q={q}&per_page=5')
    if st == 200:
        try:
            items = json.loads(body).get('items', [])
            print(f'  github repo search -> {len(items)} hits')
            for it in items:
                print(f'    {it["full_name"]}  *{it["stargazers_count"]}  {(it.get("description") or "")[:70]}')
        except Exception:  # noqa: BLE001
            print(f'  github repo search -> HTTP {st}, unparseable')
    else:
        print(f'  github repo search -> HTTP {st}')
    print('  web-search templates (agent-side): "<EXAM> dump 2026", "<EXAM> questions json github", '
          '"<EXAM> practice questions free"')


def scaffold(exam_id, provider, slug, code, title, subtitle):
    data_path = os.path.join(REPO, f'data-{exam_id}.js')
    if os.path.exists(data_path):
        print(f'scaffold: {os.path.relpath(data_path, REPO)} already exists - leaving as-is')
    else:
        obj = {'exam': {'code': code, 'title': title, 'subtitle': subtitle},
               'contexts': [], 'questions': []}
        with open(data_path, 'w', encoding='utf-8') as f:
            f.write(f'// {code} practice questions — scaffolded {exam_id} bank. NOT official exam content.\n')
            f.write('window.EXAM_DATA = window.EXAM_DATA || {};\n')
            # id key in single quotes (repo convention + mergelib regex); object as strict JSON
            f.write("EXAM_DATA['%s'] = %s;\n"
                    % (exam_id, json.dumps(obj, ensure_ascii=False)))
        print(f'scaffold: wrote {os.path.relpath(data_path, REPO)} (empty bank)')
    idx = os.path.join(REPO, 'index.html')
    html = open(idx, encoding='utf-8').read()
    tag = f'<script src="data-{exam_id}.js'
    if tag in html:
        print('scaffold: index.html script tag already present')
    else:
        m = list(re.finditer(r'<script src="data-[a-z0-9]+\.js\?v=(\w+)"></script>', html))
        v = m[-1].group(1) if m else '20261224a'
        new = f'<script src="data-{exam_id}.js?v={v}"></script>'
        html = html[:m[-1].end()] + '\n' + new + html[m[-1].end():] if m else html
        open(idx, 'w', encoding='utf-8').write(html)
        print(f'scaffold: added index.html tag (?v={v})')
    reg_path = os.path.join(HERE, 'xcheck-sources.json')
    reg = json.load(open(reg_path))
    if exam_id in reg:
        print('scaffold: xcheck-sources.json entry already present')
    else:
        reg[exam_id] = {'bank': f'../data-{exam_id}.js', 'sources': []}
        with open(reg_path, 'w', encoding='utf-8') as f:
            json.dump(reg, f, indent=2)
            f.write('\n')
        print('scaffold: added xcheck-sources.json entry (stage sources via --search hits)')


def plan(exam_id, provider, slug, code):
    print(f'''next steps for {exam_id}:
  1. harvest:   python3 harvest.py {provider} {slug} 320 --out .cache/{exam_id}-pool.json
  2. xcheck:    python3 xcheck.py {exam_id}   (stage 3rd-party sources in xcheck-sources.json first)
  3. analyze:   python3 analyze.py ../data-{exam_id}.js .cache/{exam_id}-pool.json {code}
  4. merge:     python3 merge.py ../data-{exam_id}.js .cache/{exam_id}-pool.json {code} --apply
  5. order:     python3 order-banks.py ../data-{exam_id}.js --apply
  6. register:  README.md + SCRAPING-NOTES.md bank tables; sw.js VER + index.html ?v= if shell changed
  7. tests:     cd .. && bash tests/run.sh
  8. commit:    git commit && git push origin main''')


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('exam', help='local exam id / data-file suffix, e.g. ccao-f')
    ap.add_argument('--provider', default='', help='ExamCademy provider path, e.g. anthropic')
    ap.add_argument('--slug', default='', help='ExamCademy exam slug, e.g. ccao-f')
    ap.add_argument('--code', default='', help='display exam code, e.g. CCAO-F')
    ap.add_argument('--title', default='')
    ap.add_argument('--subtitle', default='')
    ap.add_argument('--search', action='store_true', help='probe candidate sources')
    ap.add_argument('--scaffold', action='store_true', help='write bank skeleton + register it')
    args = ap.parse_args()
    slug = args.slug or args.exam
    code = args.code or args.exam.upper()
    if args.search:
        if not args.provider:
            print('newexam: --provider required for --search')
            return 2
        search(args.provider, slug, code)
    if args.scaffold:
        title = args.title or f'{code} Flashcards'
        subtitle = args.subtitle or ''
        scaffold(args.exam, args.provider, slug, code, title, subtitle)
    if not args.search and not args.scaffold:
        plan(args.exam, args.provider or '<provider>', slug, code)
    return 0


if __name__ == '__main__':
    sys.exit(main())