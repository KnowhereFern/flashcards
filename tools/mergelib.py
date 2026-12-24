#!/usr/bin/env python3
"""Shared helpers for cert bank merging: data-*.js loading, normalization,
similarity, and cross-reference source parsing.

Similarity model (keep consistent with SCRAPING-NOTES.md):
  normalized word-token intersection / min-set size;
  >= 0.62 duplicate, 0.55-0.75 review band.
"""
import json
import os
import re
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
REPO = os.path.dirname(HERE)


# ---------- data-*.js loading ----------

def _extract_balanced(text, start):
    """Return (json_str, end_idx) for the JSON object/array starting at `start`."""
    depth = 0
    in_str = False
    esc = False
    i = start
    while i < len(text):
        c = text[i]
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
            elif c in '{[':
                depth += 1
            elif c in '}]':
                depth -= 1
                if depth == 0:
                    return text[start:i + 1], i + 1
        i += 1
    return None, -1


def load_data_js(path):
    """Load a data-*.js bank file; returns the exam dict (EXAM_DATA['id'] value)."""
    text = open(path, encoding='utf-8').read()
    m = re.search(r"EXAM_DATA\['([^']+)'\]\s*=\s*", text)
    if not m:
        raise ValueError(f'no EXAM_DATA assignment in {path}')
    start = text.index('{', m.end())
    jstr, _ = _extract_balanced(text, start)
    return json.loads(jstr)


def dump_data_js(path, data, header_comment=None):
    """Write a data-*.js file preserving the repo's compact one-line format."""
    text = open(path, encoding='utf-8').read()
    m = re.search(r"EXAM_DATA\['([^']+)'\]\s*=\s*", text)
    exam_id = m.group(1)
    if header_comment is None:
        header_comment = text.split('\n', 1)[0]
    body = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    out = (f'{header_comment}\n'
           f"window.EXAM_DATA = window.EXAM_DATA || {{}};\n"
           f"EXAM_DATA['{exam_id}'] = {body};\n")
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(out)
    os.replace(tmp, path)


# ---------- normalization & similarity ----------

_PUNCT = re.compile(r'[^\w\s]+')


def normalize(text):
    """Lowercase, strip punctuation/markdown, normalize whitespace."""
    if not text:
        return ''
    t = unicodedata.normalize('NFKD', str(text))
    t = t.replace('\u2019', "'").replace('\u2018', "'")
    t = t.replace('\u201c', '"').replace('\u201d', '"')
    t = re.sub(r'\*\*|__|`', '', t)               # markdown emphasis
    t = re.sub(r'!\[[^\]]*\]\([^)]*\)', ' ', t)   # markdown images
    t = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', t)  # markdown links -> text
    t = t.lower()
    t = _PUNCT.sub(' ', t)
    t = re.sub(r'\s+', ' ', t).strip()
    return t


def tokens(text):
    s = normalize(text)
    return set(s.split()) if s else set()


STOP = {'the', 'a', 'an', 'of', 'to', 'in', 'for', 'on', 'and', 'or', 'is',
        'are', 'which', 'what', 'when', 'how', 'this', 'that', 'it', 'its',
        'as', 'by', 'from', 'with', 'be', 'should', 'must', 'need', 'needs'}


def content_tokens(text):
    return {t for t in tokens(text) if t not in STOP and len(t) > 1}


def similarity(a, b):
    """Token-overlap / min-set similarity between two token sets."""
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def answer_key(ans):
    """Normalize an answer to a sorted string of letters."""
    if not ans:
        return ''
    if isinstance(ans, (list, tuple)):
        return ''.join(sorted(str(a).strip().upper() for a in ans if str(a).strip()))
    return ''.join(sorted(re.sub(r'[^A-Z]', '', str(ans).upper())))


# ---------- cross-reference source parsers ----------

def load_ivanbbaev(path=None):
    """IvanBBaev/CIS-DF site/questions.json (SecExams dump, 192 q)."""
    path = path or os.path.join(CACHE, 'ivanbbaev-questions.json')
    d = json.load(open(path))
    return [{'src': 'ivanbbaev', 'n': q.get('id'), 'stem': q.get('text', ''),
             'choices': {o['letter']: o['text'] for o in q.get('options', [])},
             'answer': answer_key(q.get('correct', [])), 'type': q.get('type', '')}
            for q in d]


def load_sandeep(path=None):
    """SandeepRana1001/ServiceNow-CIS-DF-Prep-Quiz Quiz 2/quiz-data.js."""
    path = path or os.path.join(CACHE, 'sandeep-quiz.js')
    text = open(path, encoding='utf-8').read()
    i = text.index('QUIZ_DATA')
    i = text.index('[', i)
    jstr, _ = _extract_balanced(text, i)
    try:
        d = json.loads(jstr)
    except Exception:
        s = re.sub(r',(\s*[}\]])', r'\1', jstr)                    # trailing commas
        s = re.sub(r'([{,]\s*)([A-Za-z_$][\w$]*)\s*:', r'\1"\2":', s)  # bare keys
        d = json.loads(s)
    out = []
    for q in d:
        opts = q.get('options', [])
        choices = {}
        for i, o in enumerate(opts):
            letter = chr(65 + i)
            if isinstance(o, dict):
                letter = o.get('letter', letter)
                choices[letter] = o.get('text', '')
            else:
                choices[letter] = str(o)
        corr = q.get('correct', q.get('answers', []))
        if isinstance(corr, (str, int)):
            corr = [corr]
        letters = []
        for c in corr:
            if isinstance(c, int):
                letters.append(chr(65 + c))
            else:
                letters.append(str(c).strip().upper())
        out.append({'src': 'sandeep', 'n': q.get('id'),
                    'stem': q.get('question', ''), 'choices': choices,
                    'answer': answer_key(letters), 'type': q.get('type', '')})
    return out


def load_itexams(path=None):
    """itexams harvest (.cache/<EXAM>-itexams.json)."""
    if path is None:
        import glob
        cands = sorted(glob.glob(os.path.join(CACHE, '*-itexams.json')))
        if not cands:
            raise FileNotFoundError('no *-itexams.json in .cache')
        path = cands[0]
    d = json.load(open(path))
    return [{'src': 'itexams', 'n': q.get('n'), 'stem': q.get('q', ''),
             'choices': q.get('choices', {}), 'answer': q.get('answer', ''),
             'topic': q.get('topic', '')} for q in d]


def load_quizmill(path=None):
    """quizmill/pack-claude-cert questions.json (310 q, CCA-F)."""
    path = path or os.path.join(CACHE, 'quizmill-questions.json')
    d = json.load(open(path))
    out = []
    for q in d:
        ck = q.get('correctKey')
        if isinstance(ck, list):
            ck = ''.join(ck)
        out.append({'src': 'quizmill', 'n': q.get('id'), 'stem': q.get('prompt', ''),
                    'choices': {o.get('key', ''): o.get('text', '')
                                for o in q.get('options', [])},
                    'answer': answer_key(ck or ''), 'type': q.get('source', '')})
    return out


def load_windinglabs(path=None):
    """Winding-Labs/claude-certified-architect-practice-questions questions.json (41 q)."""
    path = path or os.path.join(CACHE, 'windinglabs-questions.json')
    d = json.load(open(path))
    qs = d.get('questions', d) if isinstance(d, dict) else d
    return [{'src': 'windinglabs', 'n': q.get('id'), 'stem': q.get('question', ''),
             'choices': q.get('options', {}), 'answer': answer_key(q.get('answer', '')),
             'type': q.get('domain', '')} for q in qs]
