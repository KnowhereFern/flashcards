# Cert bank sync tools

Reusable tooling for updating the four question banks (`data-*.js`) from
upstream dump sources. Workflow and merge rules live in
`../SCRAPING-NOTES.md`; this directory is the executable side.

## Files

| File | Purpose |
|---|---|
| `harvest.py` | Guest-harvest an ExamCademy exam's numbered question pool via the Next.js RSC payload |
| `itexams.py` | Fetch + parse itexams pages (answers in DOM); tracks the daily page-view quota |
| `mergelib.py` | Shared helpers: `data-*.js` loader, text normalization, token-overlap similarity, cross-ref parsers |
| `analyze.py` | Diff a harvested pool against a local bank: matches, answer conflicts, append candidates, near-dupes, cross-ref validation |
| `merge.py` | Apply an analyzed merge to a `data-*.js` bank (fill exp/answers, append new, consolidate dupes, evidence-based fixes) |
| `review-dupes.py` / `review-dupes2.py` | Dump near-dupe pairs for hand review; `2` strips scenario/case-study preambles first so family inflation doesn't mask true dupes |
| `dump-detail.py` | Print full local questions (or best-matching locals for a source n) for side-by-side review |
| `order-banks.py` | Reorder a bank's `order` array (default: newest-first, descending n) — `--apply` writes |
| `.cache/` | Working cache (gitignored): harvested page HTML, pool JSONs, analyses, xrefs, pre-merge backups, quota state |

## merge.py decision flags

`--consolidate "KEEP:DROPS[,DROPS] ..."` — space-separated keep:drop pairs; **multiple drops for one keep must be comma-joined** (`38:98,172`), repeating the same keep overwrites it. Keeps the lower `n`, merges richer `answerHtml`/`visual`/`exp`/`domain`/`answer` from the dropped card (img→ansimg-text upgrade wins).
`--append-srcs N,...` / `--skip-srcs N,...` — force-append or suppress specific source numbers regardless of best-local similarity.
`--fix-answer "N:ANSWER,..."` — evidence-based answer-key correction (recorded in the report; use when ≥2 independent sources agree against the local key).
`--strip-dragdrop N,...` — remove a leading `DRAG DROP` stem prefix.
`--fix-exp-from "N:SRC,..."` — replace a local explanation with the matched source's explanation (use after `--fix-answer` when the old exp argues the wrong key).

Dup-judging policy: similarity ≥0.85 on full stems is NOT by itself a true-dupe
signal for statement/Answer-area/case-study families — diff the distinguishing
content (statements, proposed solutions, requirement sentences) before
consolidating. Pre-merge backups land in `.cache/data-<exam>.pre-merge.js`.

## Rate limits (respect these)

- **ExamCademy** — no hard quota observed; `harvest.py` waits `--delay`
  (default 0.22 s) between numbered requests. Any slug works:
  `/exams/<provider>/<exam>/q/<n>-anything` 308-redirects to the real slug,
  so harvest by number alone as a guest. Note: Python < 3.11 does not auto-follow
  308s in `urllib` (http_error_308 was added in 3.11); `harvest.py` follows them
  manually so it works on any Python 3.
- **itexams** — ~5 page-views per IP per day, then checkpoint/login interstitials
  (free pool is now ~30 questions with a checkpoint every 10). Pages are cached
  under `.cache/pages/`; `itexams.py` keeps `.cache/itexams-quota.json` so a day's
  budget is tracked across runs. Use `--fresh` to re-fetch despite cache.
- **ExamTopics** — free = 30 locked questions; discussion pages ungated but hard
  to discover at scale. Not scripted here; use only for spot checks.
- **GitHub pools** — raw.githubusercontent.com, no quota concerns.

## Typical run (one exam)

```bash
cd tools
python3.12 harvest.py servicenow cis-df 320            # -> .cache/cis-df-pool.json
python3.12 itexams.py CIS-DF 1 2 3 4 5                 # quota-tracked cross-ref fetch
python3.12 analyze.py ../data-cisdf.js .cache/cis-df-pool.json CIS-DF
# review the report, then:
python3.12 merge.py ../data-cisdf.js .cache/cis-df-pool.json CIS-DF
```

Re-running `harvest.py` is safe and resumable: cached pages are skipped unless
`--fresh` is passed (pass `--fresh` for a monthly re-sync so changed/new
questions are picked up).

## Cadence

Exam dumps grow. Suggested: re-harvest monthly (ExamCademy first, itexams as
quota allows), always re-running `analyze.py` before `merge.py` and reviewing
the conflict/duplicate report. See the `cert-flashcard-sync` skill. A monthly
OpenCode automation (`cert-banks-monthly-resync`, cron `0 9 1 * *`) drives this
workflow unattended; if all pools are unchanged it stops without committing.

Banks are stored newest-first (descending `n`) since 2026-12-24; new appends
are prepended by `merge.py` (order-aware), and `order-banks.py --apply`
re-asserts the invariant after hand edits.
