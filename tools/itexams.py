#!/usr/bin/env python3
"""Fetch + parse itexams pages (10 questions/page, answers in DOM).

Usage:
  python3 itexams.py <EXAM> <page1> [page2 ...] [--fresh]

Rate limits: itexams allows ~5 page-views per IP per day, then serves
checkpoint/login interstitials (free pool ~30 questions, checkpoint every 10).
Page views are counted per UTC day in .cache/itexams-quota.json; the script
warns when today's count exceeds the quota but still tries (interstitials are
detected and reported as 0-question pages). Pages are cached under
.cache/pages/itexams-<EXAM>-<page>.html; pass --fresh to re-fetch.

itexams markup note (changed 2026-12): questions are
<article class="cl-ref-question"> with .cl-ref-question-text, .cl-ref-option
buttons (data-option + span label + span text), and the answer inside
.cl-ref-explanation as "Correct Answer: BC". The older
examsPage__question-correct-answer class no longer exists.

Output: .cache/<EXAM>-itexams.json
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request
from datetime import date

UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
PAGES = os.path.join(CACHE, 'pages')
QUOTA_FILE = os.path.join(CACHE, 'itexams-quota.json')
DAILY_QUOTA = 5


def cookie_header(jar):
    if not jar or not os.path.exists(jar):
        return None
    pairs = []
    for line in open(jar):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        parts = line.split('\t')
        if len(parts) >= 7:
            pairs.append(f'{parts[5]}={parts[6]}')
    return '; '.join(pairs) if pairs else None


def load_quota():
    try:
        q = json.load(open(QUOTA_FILE))
    except Exception:
        q = {}
    today = date.today().isoformat()
    if q.get('date') != today:
        q = {'date': today, 'views': 0}
    return q


def save_quota(q):
    os.makedirs(CACHE, exist_ok=True)
    json.dump(q, open(QUOTA_FILE, 'w'), indent=1)


def strip_tags(s):
    s = re.sub(r'<br\s*/?>', '\n', s)
    s = re.sub(r'<[^>]+>', '', s)
    return re.sub(r'[ \t]+', ' ', s).strip()


def parse(html):
    qs = []
    for m in re.finditer(
            r'<article class="cl-ref-question"[^>]*>(.*?)</article>', html, re.S):
        block = m.group(1)
        qm = re.search(r'Question #(\d+)', block)
        tm = re.search(r'<em>\s*([^<]+?)\s*</em>', block)
        txt = re.search(r'class="cl-ref-question-text"\s*>(.*?)</div>', block, re.S)
        opts = re.findall(
            r'class="cl-ref-option"[^>]*data-option="([A-Z])"[^>]*>\s*'
            r'<span>[^<]*</span>\s*<span>(.*?)</span>',
            block, re.S)
        ans = re.search(r'Correct Answer:\s*([A-Z ]*)', block)
        qs.append({
            'n': int(qm.group(1)) if qm else None,
            'topic': strip_tags(tm.group(1)) if tm else None,
            'q': strip_tags(txt.group(1)) if txt else None,
            'choices': {o: strip_tags(t) for o, t in opts},
            'answer': (ans.group(1).replace(' ', '') if ans else '') or None,
        })
    return qs


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('exam')
    ap.add_argument('pages', nargs='+', type=int)
    ap.add_argument('--fresh', action='store_true')
    args = ap.parse_args()

    os.makedirs(PAGES, exist_ok=True)
    jar = os.path.join(CACHE, 'itexams-jar.txt')
    quota = load_quota()
    if quota['views'] >= DAILY_QUOTA:
        print(f'WARNING: itexams daily quota ({DAILY_QUOTA} page-views) already '
              f'reached today; expect checkpoint interstitials.')
    out = []
    fetched = 0
    for p in args.pages:
        path = os.path.join(PAGES, f'itexams-{args.exam}-{p}.html')
        if not args.fresh and os.path.exists(path) and os.path.getsize(path) > 3000:
            html = open(path, encoding='utf-8').read()
            print(f'page {p}: cached')
        else:
            req = urllib.request.Request(
                f'https://www.itexams.com/exam/{args.exam}/{p}',
                headers={'User-Agent': UA})
            ch = cookie_header(jar)
            if ch:
                req.add_header('Cookie', ch)
            with urllib.request.urlopen(req, timeout=30) as r:
                html = r.read().decode('utf-8', 'replace')
                final = r.geturl()
            open(path, 'w').write(html)
            fetched += 1
            quota['views'] += 1
            print(f'page {p}: fetched {len(html)} bytes final={final}')
            time.sleep(1.5)
        qs = parse(html)
        if not qs and 'checkpoint' in html.lower():
            print(f'  page {p}: checkpoint interstitial (quota reached?)')
        else:
            print(f'  page {p}: parsed {len(qs)} questions')
        out.extend(qs)
    save_quota(quota)
    dest = os.path.join(CACHE, f'{args.exam}-itexams.json')
    json.dump(out, open(dest, 'w'), indent=1)
    print(f'DONE {len(out)} questions (fetched {fetched}, '
          f"today's views {quota['views']}/{DAILY_QUOTA}) -> {dest}")


if __name__ == '__main__':
    main()
