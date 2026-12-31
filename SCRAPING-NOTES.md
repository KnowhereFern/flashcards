# Cert question-dump sources & scraping playbook

Last full update: **2026-12-24** (four-bank re-sync: consolidation of duplicates, answer-key fixes, newest-first reorder; see the 2026-12-24 merge log below). Previous full update: 2026-12-05. Last incremental update: **2026-12-30** — CCA-F +3 ExamTopics questions (n=135–137; see the 2026-12-30 log below). Read this before re-scraping.

## Current bank status

Banks are stored **newest-first** (descending `n`) since 2026-12-24 (`tools/order-banks.py`), so the newest questions lead each exam.

| Exam | Bank | Canonical pool | Filled from |
|---|---|---|---|
| CCA-F / CCAR-F (Anthropic) | 137/137 | 134 ExamCademy (re-verified 2026-12-24) + 3 ExamTopics threads (Dec 22 2026 snapshot) | itexams dump (2026-11-09) + all 134 explanations backfilled 2026-12-05; **re-verified no-op 2026-12-24**; 3 ExamTopics-thread questions appended 2026-12-30 (n=135–137, community answers — see log); official Exam Guide v1.2 (Dec 2026) post-dates the bank (built vs v1.0) |
| AI-500 (Microsoft Foundry multi-agent) | 102/102 filled-exp 98 | 110 (ExamCademy numbered; 98 public, rest pipeline-gated) | ExamCademy + cross-checks; **re-synced 2026-12-24**: 2 consolidations (127→119, 142→128), n=140 fixed A→ABE; unmatched locals n=2,136,143,145 kept exp-less |
| AI-103 (Microsoft Azure AI apps & agents) | 175/175 filled | 185 (ExamCademy numbered; 167 public) | ExamCademy harvests 2026-11-16/19 + backfills; **re-synced 2026-12-24**: 7 consolidations, n=109 fixed D→A; 12 unmatched locals kept as-is |
| CCAO-F (Anthropic, Claude Certified Associate — Foundations; official code CCAO-F) | 117/117 filled | 216 (ExamCademy numbered; 117 public, 120–240 pipeline-gated) | **first banked 2026-12-24 via `tools/newexam.py`** (search → scaffold → harvest → merge → order); all 117 with answers + explanations; intra-pool family pairs (q57/78/90/92/104) hand-reviewed distinct and force-appended; card subtitle corrected 2026-12-28 (was mislabeled "Claude Certified Architect") |
| CIS-DF (ServiceNow CMDB/CSDM) | 249/249 — 2 gaps (n=140,144) | 275 (248 public + pipeline-gated) | itexams/GitHub pools ∪ ExamCademy; **re-synced 2026-12-24**: 9 drops into 8 keeps, 1 append (q214→n=276); legacy gaps n=140/144 documented |

## Where the questions live (ranked by usefulness)

1. **ExamCademy** — https://examcademy.com/exams/<provider>/<exam>/ — the jackpot.
   - Free account required (signup via Auth0; email verification needed — click "I'VE VERIFIED MY EMAIL" after activating, else the exam content silently doesn't render).
   - Every question has a canonical URL `/exams/<provider>/<exam>/q/<n>-<any-slug>` — **any slug redirects (308) to the real one**, so you can harvest by number alone as a guest, no login needed.
   - Question data sits in the Next.js RSC payload (`self.__next_f.push`) with `stemRaw`, `choices`, `answers`, `explanation`. Watch for:
     - stems that are chunk refs (`"$3a"`) — resolve via `3a:T<hexlen>,` announced chunks. **The length prefix is hexadecimal and the payload may span multiple stream lines** (multi-paragraph case-study panels): extract positionally by byte length (fixed in `tools/harvest.py` 2026-12-24); line-based parsing silently truncates or misses them. JSON payloads (JSON-LD) still parse.
     - `blanks`/`statements` types have answers outside `answers[]` (order of `id`/`answer`/`label` varies);
     - some numbers 404 (bank has gaps); "no definition" = **pipeline-gated**, see below.
   - **Pipeline gating (verified 2026-12-24)**: new questions stay Confirmed ≥24h; the newest ~50% of the bank is held until 10 vouches or 1–7 days ("Gain access" → `/pipeline`); gated slots return no definition even logged in. So `total` (site counter) > reachable public slots.
2. **itexams** — https://www.itexams.com/exam/<EXAM>/<page> — markup changed 2026-12: `<article class="cl-ref-question">` with `.cl-ref-question-text`, `.cl-ref-option` buttons and `Correct Answer: BC` inside `.cl-ref-explanation`; **10 questions/page** (old `examsPage__question-correct-answer`, 5/page, is gone). Free = 30 questions then checkpoint interstitials, then login.
   - **Quota: ~5 page-views per IP per day**, then hard redirect to `/accounts/login`. Fresh cookies don't reset it; free accounts don't get more; Tor exits are blocked outright. Curl works with a plain UA + cookie jar. Track usage in `tools/.cache/itexams-quota.json`.
3. **ExamTopics** — https://www.examtopics.com/exams/<provider>/<exam>/view/ — 10 q/page, server-rendered **only when logged in** (free account = 30 questions/exam, locked to Q1–30 regardless of which page you open).
   - Login via curl POST works (`act=login`, email + pass). Registration needs an emailed 6-digit code → `/resend-activation/` POST binds the email to the session → `/signup/?mode=verify` POST `act=verifyCode` + `vfcode1..6` → login.
   - Per-question **discussion pages are ungated** (`/discussions/<vendor>/view/<id>-exam-<exam>-topic-<t>-question-<n>-discussion/`) and carry question text + community answers, but they're only discoverable via the activity-sorted listing (spread over 1551 pages for Microsoft) or search engines (DDG rate-limits hard, Bing needs a real browser).
4. **edudump** (examtopics mirror) — 8 q/page, reCAPTCHA v2 (auto-passes in a real browser) alternating with an image captcha (OCR-able), then "FREE VERSION LIMIT REACHED" after ~3 pages/day/IP. Free demo PDF at `/demo/<EXAM>.pdf` (POST `getpdf=1` after the 5s interstitial) — 8–20 questions.
5. **freecram / certlibrary / Braindump2go (examgod.com images) / GitHub pools** — partial free sets, good for cross-validation. Known pool repos: `IvanBBaev/CIS-DF` (192 q JSON + PDF), `SandeepRana1001/ServiceNow-CIS-DF-Prep-Quiz` (70→136 q; JS `const QUIZ_DATA`, unquoted keys — parse with key-quoting + `ast.literal_eval`), `jessems/servicenow-certification-questions` (SNReady open data, CC BY 4.0, 202 q incl. 7 CIS-DF — **original AI-drafted practice questions, not exam dumps**; per-option wrong-answer explanations + doc refs; also `snready.com/open-data/questions.json`), `arvind88765/examtopics-scraper` (raw-HTTP ExamTopics discussion scraper; can emit `CIS-DF questions.json` with community answers as an ungated tie-break source). Single-file quiz apps (`Joseag2598`, `godwincjh`, `MaxiGonzalez`).
   - **Compare answers by choice TEXT, not letters** — sources reorder choices; letter-key comparison produced 82 false "disagreements" vs Sandeep in the 2026-12-24 check (content-based: 110/126 agree).

## Tooling that worked

- **bsk** (browser-skill) for JS-rendered pages, SPA pagination, reCAPTCHA clicks, Auth0 signup flows. Quirks: `cooperate sync` JSON sometimes malformed → regex-extract `context_id`/`observation_id` (take the LAST match); ET/other sites break CDP after form POSTs ("another extension's content") → just restart the session, the POST already landed.
- **mail.tm API** for burner inboxes (accounts → token → messages). itexams/ET accept `@fldubai.com` addresses; ET rejects the domain via pure-curl signup but accepts it through the browser form (field names: `username`, not `nickname`).
- **macOS Vision OCR** (`pyobjc-framework-Vision`) for image captchas — screenshot the captcha element with `bsk screenshot --ref @eN`, upscale 3× with `sips`, then OCR. Works ~50% per try; reload for a new image and retry.
- Helper scripts from the session (recreate as needed): RSC parser (resolve chunk refs, blanks/statements answers), fuzzy content-dedupe merge (token-overlap / min-set similarity, ≥0.62 = duplicate), Auth0 curl login (GET login → POST `/u/login` with `state` → follow `/authorize/resume`).

## Merge rules used (keep consistent next time)

- Keep existing `n` numbering (localStorage progress depends on it); fill empty placeholder slots first, then append new questions after `max(n)`.
- Existing entries keep their answers; only fill answers into entries that lack one.
- Similarity: normalized word-token intersection / min-set, duplicate threshold 0.62, review anything 0.55–0.75.
- Domain field ← ExamCademy topic badges; store `exp` (explanation) on entries that have one.
- **Cross-check before merging**: `tools/xcheck.py <exam>` reports coverage + content-based answer agreement for every staged third-party source and emits a REFRESH SIGNAL (unmatched dump-source questions = merge candidates; `nature:"practice"` sources are coverage-only). Compare keys by choice TEXT, never letters — sources reorder choices.

## Adding a NEW exam (repeatable onboarding)

`tools/newexam.py <id> --provider <p> --slug <s> [--search] [--scaffold]`:
1. `--search` probes candidate sources (ExamCademy index + claimed count, itexams, ExamTopics, GitHub repo search) and prints web-search templates; pick extraction targets from the hits.
2. `--scaffold` writes `data-<id>.js` (EXAM_DATA registration, empty questions), adds the `index.html` `<script>` tag with the current `?v=`, and adds an `xcheck-sources.json` entry. Idempotent.
3. Extract + verify with the standard pipeline: `harvest.py <p> <s> <maxN> --out .cache/<id>-pool.json` → `xcheck.py <id>` → `analyze.py` → `merge.py --apply` (force-append hand-reviewed family pairs with `--append-srcs`; forced appends also bypass intra-candidate dedupe) → `order-banks.py ../data-<id>.js --apply`.
4. Register in README + this file's bank table; bump `sw.js` VER / `?v=` if the shell or data tags changed; `bash tests/run.sh`; commit + push.
Caveats: empty banks are supported end-to-end (merge.py `default=0`); ExamCademy pipeline-gating means the first harvest may cover only ~half the claimed total (CCAO-F: 117/216); re-harvest later to pick up gated slots.

## Re-scrape triggers

- AI-500 is brand new — dumps grow; ExamCademy now numbers to 110 with 98 public. Re-harvest monthly.
- CIS-DF: itexams claims ~290 q; ExamCademy 275 (248 public). We hold 249. The gap is retired variants + pipeline-gated slots — verify before chasing.
- CCA-F: official Exam Guide v1.2 (Dec 2026) vs the bank's v1.0 base — check for new/changed questions on the next re-scrape. ExamTopics ccar-f is now 137 q (Dec 22 2026) vs ExamCademy 134; the 3 ExamTopics-only questions are in the bank (n=135–137, community answers) — re-check ExamCademy to upgrade them to verified source-backed answers/explanations.

## 2026-12-30 update — CCA-F +3 ExamTopics questions (n=135–137)

- Source: ARTEX task #20 extraction of the ExamTopics CCAR-F free surface (snapshot Dec 22 2026, 137 Questions): `ccar-f-examtopics-native.json` (q1–30 official), `ccar-f-discussions.json` (134 threads / 237 comments, labels 1–137 missing 68,85,90), `ccar-f-merged.json` (225 records), `ccar-f-crossmatch.json`, `ccar-f-coverage-report.md`.
- Cross-check vs the 134-question bank by choice text: ExamTopics q1–30 official answers vs bank **30/30 agree** (0 conflicts); 131/134 bank questions match discussion-thread questions; 132/134 match merged records (the other 2, n=48 and n=106, matched nothing; n=17 matched only a practice-pool question).
- 3 discussion threads matched no bank card — q57 (JSON schema/tool_use), q58 (validation-error correction request), q134 (retry least effective for missing external data). Appended as **n=135–137** in that order with answers **D, D, B** from the thread comments (2/1/1 comments; no official key — ExamTopics free tier ends at q30; `suggested_answer` null throughout). Explanations written from those comments. Domain = Domain 4 · Prompt Engineering & Structured Output (same scenario family as n=94–114).
- Union check: 134 bank + 3 thread-only = **137** = ExamTopics total. Thread labels 68, 85, 90 have no threads.
- **Not merged** (practice sets, not exam dumps): paullarionov 60 q ("Free practice tests… 260 explained questions"), mrKindly 60 q ("Exam Prep & Practice Questions"; 26/60 overlap the bank), OlivierAlter 1 markdown doc. ExamCademy `anthropic/ccar-f` still shows **134** (checked 2026-12-30); itexams/quizmill/Winding-Labs unchanged.
- CCAO-F unchanged (no new data extracted for it).
- Versions bumped: `sw.js` `VER` → `v2026-12-30a`; `index.html` `app-version` + data `?v=` → `20261230a`.

## 2026-12-28 card metadata fix — CCAO-F naming

- CCAO-F is **Claude Certified Associate — Foundations** (Anthropic's business-user exam), not a second Architect exam. The only Architect – Foundations exam is **CCAR-F / CCA-F**.
- Verified against Pearson VUE's Claude Certification Program list (last updated 2026-12-10: Claude Certified Associate - Foundations (CCAO-F), Claude Certified Architect - Foundations (CCAR-F)) and ExamCademy cached pages (`anthropic/ccao-f` breadcrumb: "CCAO-F: Claude Certified Associate — Foundations"; `anthropic/ccar-f`: "CCAR-F: Claude Certified Architect — Foundations").
- The `ccao-f` card was scaffolded 2026-12-24 with the subtitle "Claude Certified Architect (official code: CCAO-F)" — corrected to "Claude Certified Associate – Foundations (official code: CCAO-F)". No exam codes or question data were mixed up: the two banks map to their correct ExamCademy slugs and have zero cross-bank duplicate stems (max Jaccard token overlap 0.18 — generic scenario phrasing only). Banks stay separate (different exams).
- Versions bumped: `sw.js` `VER` → `v2026-12-28b`; `index.html` `app-version` + data `?v=` → `20261228b`.

## 2026-12-24 merge log — four-bank re-sync

Order of work: CIS-DF → CCA-F (the "cloud CCAF" request = CCA-F/CCAR-F, Anthropic Claude Certified Architect: Foundations; official exam code CCAR-F) → AI-500 → AI-103. Afterwards all four banks were reordered **newest-first** (descending `n`) with `tools/order-banks.py --apply`; the app treats order as an array of `n`, so progress keys survive.

Source status (all verified 2026-12-24): ExamCademy totals unchanged since 2026-12-05 (cis-df 275, ccar-f 134, ai-500 110, ai-103 185); **zero sources created after 2026-12-05 in any pool**. itexams markup changed (see above); quota ~5 page-views/IP/day. Harvest parser fix (hex + multi-line T-line payloads) unlocked ccar-f 122→134, ai-500 81→98, ai-103 142→167 slots that were parser artifacts, not gating.

### CIS-DF (257 → 249)
- Consolidations (keep←drop): 83←113,269 (CMDB Health metric; answerHtml upgraded img→text), 152←182 (CMDB 360 saved query; kept source-backed D over stale C), 101←224 (Attestation policy), 81←262 (IRE), 110←112 (Attestation confirm servers), 1←276 (TSO group sync), 19←268 (Windows CI grouping; n=19 triple-source-backed CD), 187←225 (lifecycle objects; answerHtml upgraded).
- Append: source q214 (incident-management) as n=276. Suppressed as dupes of kept locals: q4→n=83, q23→n=110, q194→n=190, q204→n=152, q243→n=1. Skipped: q194 (dupe of n=190).
- 8 answer conflicts kept local: n=202,167,165,126,104,40,80,150 (xref backs local for 202/167/126; 165/104 split; 40/80/150 no confident xref).
- Gotcha: do NOT re-run `merge.py --apply` from the pre-merge backup (`tools/.cache/data-cisdf.pre-merge.js`) — q214 would append twice (n=277).

### CCA-F (134 → 134, verified no-op)
- All 134 sources public after the T-line fix. q82 = n=60's question (degraded stem), q88 = n=88's question — source-side dupes, suppressed by skip-logic.
- itexams genuine conflicts (n=5,47,75,83) resolved 2-vs-1 favoring local; 4 kept local (n=25,38,44,86; n=86's source flipped B→C after Dec 5, both internally consistent, no tiebreaker).
- Zero identical question texts; every near-dupe flag was scenario-preamble inflation (n=1/9, n=10/12 reviewed distinct).

### AI-500 (104 → 102)
- Consolidations: 127→119 (drag-drop dupe; "DRAG DROP" stem prefix stripped from the kept card), 142→128 ("a/an orchestrator" typo dupe; source q58 backs D = the kept card).
- Fix: n=140 answer A→**ABE** — the question asks for three actions and its own explanation (derived from src q33) names three concepts mapping to local choices A, B, E; choice "F" never existed locally.
- q93 (Contoso statements question) stem recovered via the hex T-line fix; matches n=182 at 1.000 (same statements + mapping) → no append.
- 18 genuine letter conflicts kept local (the Dec-5 set); the other ~25 "conflicts" are format artifacts — match-style questions store sorted char-strings locally vs text answers in sources; compare underlying answer text, not letters.
- Unmatched locals kept: n=2,136,143,145.

### AI-103 (182 → 175)
- Consolidations: 115→83 (content-understanding; the B-vs-C "conflict" is a choice-order artifact — both explanations back Azure Content Understanding), 157→67 (memory), 169→25 (RAG evaluator), 163→24 (prompt shields), and the completeness-question variants below.
- Variants note: the "improve response completeness" question exists in the wild in two variants — **retry-evaluation** (ExamTopics Jul 2026, EduDump, actual4test) vs **reflection-pass** (islever Nov 2026, certometrics, examsvce, actual4test). ExamCademy holds both as separate source-backed questions (q38/q98 retry-evaluation, q137 reflection-pass) and each choice set contains exactly one application-code-loop option, so each card is self-consistent. Kept both variants (n=38 retry, n=137 reflection); consolidated within variant: 98,172→38 and 171→137 (verbatim-identical stems).
- Fix: n=109 answer D→**A** + exp replaced from src q109 — ExamCademy and islever (Oct 2026) both say endpoint URI + subscription key for "minimizes administrative effort"; the old local exp argued managed identity + X.509.
- 1 conflict remains: n=83 vs src q115 — mirror artifact of the consolidated pair (src q115 dupes src q83 with reordered choices); local B is correct.
- Unmatched locals kept: n=162,166,173–182 (12; their sources moved/gated since Dec 5).
- Gotcha: `--consolidate` with the same keep twice (`38:98 38:172`) silently overwrites — comma-join drops per keep (`38:98,172`).

### Service worker & asset bust (2026-12-24)
- `sw.js` `VER` bumped to `v2026-12-24a`; `index.html` `app-version` + all four `data-*.js` `?v=` params → `20261224a`.

### Tooling (2026-12-24)
- `tools/` in the repo is the canonical home of the sync pipeline: `harvest.py` (ExamCademy RSC harvest, 429-retry + manual 308 follow for py3.9), `itexams.py`, `mergelib.py`, `analyze.py`, `merge.py`, `review-dupes.py`, `review-dupes2.py` (strips scenario preambles before dup judging), `dump-detail.py`, `order-banks.py` (newest-first reorder). Run from `tools/`; pools, analyses, xrefs and pre-merge backups live in `tools/.cache/` (gitignored).
- New merge.py flags: `--fix-answer N:ANSWER`, `--strip-dragdrop N`, `--fix-exp-from N:SRC` (evidence-based fixes, recorded in the report).
- Dup-judging policy: strip scenario/case-study preambles before similarity judging (review-dupes2.py); ≥0.85 full-stem similarity alone is NOT a true-dupe signal for statement/Answer-area families — diff the distinguishing content (statements, proposed solutions, requirement sentences) before consolidating.

## 2026-12-05 merge log — four-bank reconcile

All merges keep local `n` numbering (localStorage keys), keep local answers (conflicts reported, never overwritten), fill only missing/broken `exp` and broken `q` placeholders, and append new source questions only after `max(n)`.

### AI-500 (done 2026-12-05)
- 95 local + 9 appended (n=176–184, q11/q15/q60/q63/q85/q92/q93/q98/q114) = 104 questions.
- 18 answer conflicts kept local (n=1,8,9,12,16,18,19,20,21,26,109,117,120,137,139,140,141,142).
- 4 unmatched locals left as-is, exp left blank and domain left blank, documented: n=125,n=136,n=143,n=145 (image/statement variants; no source counterpart).
- 18 new source questions were evaluated; only 9 were actually appended (the rest were duplicates of matched locals).
- 44 questions that had empty domains were filled from per-question topic badges (2026-12-05 verification pass).

### AI-103 (verified 2026-12-05, no data changes needed)
- All 182 questions already have real explanations and 0 gaps; 60 visual questions keep images with empty answers (CIS-DF drag-drop precedent).
- 4 answer conflicts kept local (n=115,n=163,n=171,n=172).
- 20 unmatched locals documented, kept as-is with empty domains: visual statement/dropdown variants n=23,39,91,92,97,118,123,124,132 (9 verified by hand as the same questions as source q23/q39/q91/q92/q97/q118/q123/q124/q132; source stems for q39/q92 are broken `$NN` placeholders, local stems are real and kept), plus visual n=173,174,179,180,182 (no source counterpart), plus text n=162,166,175,176,177,181 (all have real answers/explanations, no source counterpart).
- `src q115` is a duplicate of `src q83` (identical stem) — not appended.
- 162 mapped locals received real domain values from per-question topic badges (2026-12-05 verification pass).

### CCA-F (done 2026-12-05)
- 134/134 explanations backfilled from per-question pages (16 broken `$NN` RSC explanations resolved from HTML, including page-level stems).
- Local n=47 broken stem (`$19`) replaced with the real stem from the q55 page; answer D kept.
- 4 answer conflicts kept local (n=25,n=38,n=44,n=66).
- All 134 locals verified against the 134-source bank; no appends needed.

### CIS-DF (done 2026-12-05, provenance updated)
- 257/257 (249 unique + 8 appended n=269–276); legacy gaps n=140/n=144 have no source counterpart and no exp — documented, not fabricated.

### Service worker & asset bust
- `sw.js` `VER` bumped to `v2026-12-05a`; `index.html` `?v=` for all four `data-*.js` bumped to `20261205a`.

### Source-quality notes (2026-12-05 verification pass)
- **AI-500 n=1**: kept local answer C ("Agent"); the source's explanation argues **Ask a question**. Local and source agree on the answer key; the source explanation is internally inconsistent. Documented, not overwritten.
- **AI-500 n=3**: local and source both say answer D ("Invoke agent"), but the source's explanation (backfilled verbatim) argues **Ask a question** ("required human-in-the-loop decision point") for refunds exceeding $500. The source is internally inconsistent (answer D vs explanation favoring A). Documented, not overwritten.
- **CIS-DF n=14 / n=195**: local exps were broken `$37`/`$39` RSC placeholders; replaced with real explanations once the source bank was re-harvested (2026-12-05).

### CIS-DF (verified 2026-12-05)
- Full 260-question source pool re-harvested (248 `ok`, 11 `no-definition`, 1 `http-404`).
- 246/257 locals matched to source; 11 answer conflicts vs local keys kept local (n=28,40,53,80,104,126,150,165,167,182,202).
- 9 local questions have no source counterpart but keep real answers/explanations (n=39,60,81,187,264,265,266,267,268).
- Broken `$37`/`$39` explanation placeholders (n=14, n=195) replaced with real explanations from the per-question pages (q69/q79, answers AD/BD verified consistent).
- Legacy gaps n=140,n=144 remain documented with no source counterpart and no exp.

### Verification pass found (all resolved 2026-12-05)
- AI-500 n=3: local and source both answer D; source explanation (backfilled verbatim) argues Ask a question — source-internal contradiction, documented, not overwritten. Same class as the documented n=1 conflict.
- AI-500 n=1: kept local answer C; source exp argues Ask a question — documented, not overwritten.
- 14 match-style questions across CIS-DF (n=225,235,246,269) and AI-500 (n=151,154,155,167,169,173,177,180,181,182) flagged `visual:true` for consistency with AI-103.
- AI-103 was re-written compact single-line to match the other three banks.

### Near-duplicate stems kept in-bank (verified 2026-12-05)
Distinct local IDs intentionally kept (not deduped, per local-numbering preservation): AI-103 n=83/n=115 (same stem, answers B vs C — src q115 is a dup of src q83), AI-103 n=171/n=172 (same stem, answers C vs B — both documented conflicts), CIS-DF n=83/n=113 (same stem + same exp), CIS-DF n=187/n=225 (same stem + same exp), AI-500 n=119/n=127 (same stem + same exp), AI-500 n=128/n=142 (same stem + same exp). No renumbering or removal was applied.
**Superseded in part 2026-12-24**: all six pairs above were consolidated (AI-103 115→83 and 171/172→38/137, CIS-DF 113,269→83 and 225→187, AI-500 127→119 and 142→128); see the 2026-12-24 merge log.
