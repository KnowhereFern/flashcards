#!/usr/bin/env python3
"""Find true intra-local duplicates after stripping shared scenario preambles.

Scenario-based exams (CCA-F) reuse one preamble across many distinct questions,
which inflates token-overlap similarity. This strips known preambles, then
recomputes similarity on the remaining ask.

Usage: python3 review-dupes2.py <local-data-js>
"""
import sys
import os
import re

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mergelib import load_data_js, content_tokens, similarity, answer_key, normalize

DUP = 0.62
REVIEW_LOW = 0.55

PREAMBLES = [
    # CCA-F scenario preambles
    'You are using Claude Code to accelerate software development. Your team uses it for '
    'code generation, refactoring, debugging, and documentation. You need to integrate it into '
    'your development workflow with custom slash commands, CLAUDE.md configurations, and '
    'understand when to use plan mode vs direct execution.',
    'You are building developer productivity tools using the Claude Agent SDK. The agent helps '
    'engineers explore unfamiliar codebases, understand legacy systems, generate boilerplate '
    'code, and automate repetitive tasks. It uses the built-in tools (Read, Write, Bash, Grep, '
    'Glob) and integrates with Model Context Protocol (MCP) servers.',
    # CIS-DF-style shared scenario openers
    'The CMDB Configuration Management team has successfully developed a healthy and trusted CMDB.',
    # CCA-F structured-extraction scenario preamble
    'You are building a structured data extraction system using Claude. The system extracts '
    'information from unstructured documents, validates the output using JavaScript Object '
    'Notation (JSON) schemas, and maintains high accuracy. It must handle edge cases gracefully '
    'and integrate with downstream systems.',
    # CCA-F CI/CD scenario preamble
    'You are integrating Claude Code into your Continuous Integration/Continuous Deployment '
    '(CI/CD) pipeline. The system runs automated code reviews, generates test cases, and '
    'provides feedback on pull requests. You need to design prompts that provide actionable '
    'feedback and minimize false positives.',
    # CCA-F multi-agent research scenario preamble
    'You are building a multi-agent research system using the Claude Agent SDK. A coordinator '
    'agent delegates to specialized subagents: one searches the web, one analyzes documents, one '
    'synthesizes findings, and one generates reports. The system researches topics and produces '
    'comprehensive, cited reports.',
]


def strip_preamble(q):
    t = normalize(q)
    for p in PREAMBLES:
        pn = normalize(p)
        if t.startswith(pn[:60]):
            # remove the preamble token prefix (fuzzy: match by token count)
            ptoks = pn.split()
            qtoks = t.split()
            # find longest prefix of qtoks matching ptoks
            k = 0
            while k < len(ptoks) and k < len(qtoks) and qtoks[k] == ptoks[k]:
                k += 1
            if k >= len(ptoks) * 0.8:
                t = ' '.join(qtoks[k:])
    return t


def main():
    path = sys.argv[1]
    data = load_data_js(path)
    qs = data['questions']
    by = {q['n']: q for q in qs}
    ltx = {q['n']: content_tokens(strip_preamble(q.get('q', ''))) for q in qs}
    lns = sorted(ltx)
    pairs = []
    for i, a in enumerate(lns):
        for b in lns[i + 1:]:
            s = similarity(ltx[a], ltx[b])
            if s >= REVIEW_LOW:
                pairs.append((s, a, b))
    pairs.sort(reverse=True)
    print(f'post-preamble-strip pairs >= {REVIEW_LOW}: {len(pairs)}')
    for s, a, b in pairs:
        tag = 'DUP' if s >= DUP else 'review'
        print(f'[{tag}] n={a} ~ n={b} sim={s:.3f} '
              f'ans {answer_key(by[a].get("answer"))!r}/{answer_key(by[b].get("answer"))!r}')
        print(f'   A: {strip_preamble(by[a].get("q", ""))[:110]!r}')
        print(f'   B: {strip_preamble(by[b].get("q", ""))[:110]!r}')


if __name__ == '__main__':
    main()
