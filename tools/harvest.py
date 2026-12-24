#!/usr/bin/env python3
"""Harvest an ExamCademy exam's numbered question pool as a guest.

Usage:
  python3 harvest.py <provider> <exam> [maxN] [--out NAME] [--fresh] [--delay S]

For n in 1..maxN: fetch https://examcademy.com/exams/<provider>/<exam>/q/<n>-x
(any slug 308-redirects to the real one), follow redirects, parse the Next.js
RSC flight payload, and extract the question `definition` (stemRaw/choices/
answers/blanks/statements/items/slots/explanation/answerText), topic badge,
verified status, JSON-LD dateCreated/dateModified, and the exam's total count.

Rate limits: --delay seconds between requests (default 0.22). No hard quota
observed; be polite.

Cache/resume: pages are cached under .cache/pages/<exam>-<n>.html and skipped
on re-run; pass --fresh to re-fetch everything (use for monthly re-syncs).
Stops early after 40 consecutive 404s beyond the last successful question.

Note: Python < 3.11 urllib does not auto-follow 308 redirects
(HTTPRedirectHandler.http_error_308 was added in 3.11); redirects are followed
manually here so any Python 3 works.

Output: .cache/<out> (default <exam>-pool.json):
  {exam, total, questions:[{n, status, qtype, topic, verified, dateCreated,
   dateModified, questionId, definition:{...}} | {n, status:'http-404'}]}
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
PAGES = os.path.join(CACHE, 'pages')


def fetch(url, dest, _depth=0, _retry=0):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'text/html'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
            status = r.status
    except urllib.error.HTTPError as e:
        if e.code == 429 and _retry < 3:
            # rate-limited: back off and retry (parallel harvest streams can trigger this)
            time.sleep(2.0 * (_retry + 1))
            return fetch(url, dest, _depth, _retry + 1)
        if e.code in (301, 302, 303, 307, 308) and _depth < 5:
            loc = e.headers.get('Location')
            if loc:
                return fetch(urllib.parse.urljoin(url, loc), dest, _depth + 1, _retry)
        raise
    tmp = dest + '.part'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, dest)  # atomic: never leave a partial page for the resume check
    return data.decode('utf-8', 'replace'), status


def extract_pushes(html):
    out = []
    for m in re.finditer(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', html):
        s = m.group(1)
        try:
            out.append(json.loads('"' + s + '"'))
        except Exception:
            out.append(s.encode().decode('unicode_escape'))
    return out


def parse_lines(chunks):
    """Return (stream, textmap): textmap maps flight-row id -> value for T rows.

    Flight T-row format: <id>:T<hex-length>,<payload>. The payload is the next
    `hex-length` BYTES of the stream (it may span multiple stream lines, e.g.
    multi-paragraph case-study text). Verified 2026-12-24: ccar-f q55 row
    `39:T458,...` (0x458=1112 bytes, multi-line stem) and ai-500 q93 row
    `3a:Tb21,...` (0xb21=2849 bytes, multi-line case-study panel). Line-based
    parsing truncates these; extract positionally instead.
    """
    stream = ''.join(chunks)
    textmap = {}
    sb = stream.encode('utf-8')
    for m in re.finditer(r'(?:^|\n)([0-9a-f]+):T([0-9a-f]+),', stream):
        rid, length = m.group(1), int(m.group(2), 16)
        byte_start = len(stream[:m.end()].encode('utf-8'))
        raw = sb[byte_start:byte_start + length]
        try:
            textmap[rid] = raw.decode('utf-8')
        except Exception:
            textmap[rid] = raw.decode('utf-8', 'ignore')
        # JSON payloads (e.g. JSON-LD objects) parse back to structured values
        try:
            textmap[rid] = json.loads(textmap[rid])
        except Exception:
            pass
    return stream, textmap


REF_RE = re.compile(r'^\$[0-9a-f]{1,4}$')


def deep_resolve(v, textmap):
    if isinstance(v, str):
        if REF_RE.match(v):
            key = v[1:]
            if key in textmap:
                return deep_resolve(textmap[key], textmap)
        return v
    if isinstance(v, list):
        return [deep_resolve(x, textmap) for x in v]
    if isinstance(v, dict):
        return {k: deep_resolve(x, textmap) for k, x in v.items()}
    return v


def extract_json_object(stream, key='"definition":'):
    """Balanced-brace scan for the JSON value following `key` (object or string ref)."""
    i = stream.find(key)
    if i < 0:
        return None
    i += len(key)
    while i < len(stream) and stream[i] in ' \t\r\n':
        i += 1
    if i >= len(stream):
        return None
    if stream[i] == '"':
        m = re.match(r'"((?:[^"\\]|\\.)*)"', stream[i:])
        if not m:
            return None
        try:
            return json.loads(m.group(0))
        except Exception:
            return None
    if stream[i] != '{':
        return None
    depth = 0
    in_str = False
    esc = False
    start = i
    while i < len(stream):
        c = stream[i]
        if in_str:
            if esc:
                esc = False
            elif c == '\\':
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == '{':
                depth += 1
            elif c == '}':
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(stream[start:i + 1])
                    except Exception:
                        return None
        i += 1
    return None


def parse_page(html):
    chunks = extract_pushes(html)
    stream, textmap = parse_lines(chunks)
    out = {}
    m = re.search(r'"current":(\d+),"total":(\d+)', stream)
    if m:
        out['current'] = int(m.group(1))
        out['total'] = int(m.group(2))
    for key in ('dateCreated', 'dateModified'):
        m = re.search(r'"%s":"([^"]+)"' % key, stream)
        if m:
            out[key] = m.group(1)
    m = re.search(r'"q-status","aria-label":"([^"]+)"', stream)
    if m:
        out['status'] = m.group(1)
    m = re.search(r'"topic-badge","children":"([^"]*)"', stream)
    if m:
        out['topic'] = m.group(1)
    m = re.search(r'"questionId":"([0-9a-f-]{36})"', stream)
    if m:
        out['questionId'] = m.group(1)
    definition = extract_json_object(stream)
    if isinstance(definition, str):
        definition = deep_resolve(definition, textmap)
    if isinstance(definition, dict):
        out['definition'] = deep_resolve(definition, textmap)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('provider')
    ap.add_argument('exam')
    ap.add_argument('maxN', nargs='?', type=int, default=320)
    ap.add_argument('--out', default=None)
    ap.add_argument('--fresh', action='store_true', help='re-fetch cached pages')
    ap.add_argument('--delay', type=float, default=0.22)
    args = ap.parse_args()

    os.makedirs(PAGES, exist_ok=True)
    out_name = args.out or f'{args.exam}-pool.json'
    results = []
    consecutive_404 = 0
    last_ok = 0
    total = None
    for n in range(1, args.maxN + 1):
        path = os.path.join(PAGES, f'{args.exam}-{n}.html')
        try:
            if not args.fresh and os.path.exists(path) and os.path.getsize(path) > 5000:
                html = open(path, encoding='utf-8').read()
            else:
                html, http = fetch(
                    f'https://examcademy.com/exams/{args.provider}/{args.exam}/q/{n}-x',
                    path)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                consecutive_404 += 1
                if consecutive_404 >= 40 and n - last_ok >= 40:
                    print(f'stopping at n={n}: 40 consecutive 404s after last ok n={last_ok}')
                    break
                results.append({'n': n, 'status': 'http-404'})
                continue
            results.append({'n': n, 'status': f'http-{e.code}'})
            continue
        except Exception as e:
            results.append({'n': n, 'status': f'err-{type(e).__name__}',
                            'error': str(e)[:200]})
            continue
        consecutive_404 = 0
        last_ok = n
        try:
            parsed = parse_page(html)
            parsed['n'] = n
            if parsed.get('total'):
                total = parsed['total']
            if 'definition' in parsed:
                parsed['qtype'] = parsed['definition'].get('type', '')
                results.append(parsed)
            else:
                parsed['qtype'] = 'no-definition'
                results.append(parsed)
        except Exception as e:
            results.append({'n': n, 'status': 'parse-error', 'error': str(e)[:200]})
        if n % 25 == 0:
            print(f'n={n} total={total} results={len(results)}', flush=True)
        time.sleep(args.delay)

    out_path = os.path.join(CACHE, out_name)
    with open(out_path, 'w') as f:
        json.dump({'exam': f'{args.provider}/{args.exam}', 'total': total,
                   'questions': results}, f, indent=1)
    ok = sum(1 for r in results if 'definition' in r)
    gaps = [r['n'] for r in results if r.get('status') != 'Verified'
            and 'definition' not in r]
    print(f'DONE ok={ok}/{len(results)} exam_total={total} -> {out_path}')
    if gaps:
        print(f'non-ok slots: {gaps}')


if __name__ == '__main__':
    main()
