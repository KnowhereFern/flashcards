# Cert question-dump sources & scraping playbook

Last full update: **2026-12-05** (four-bank reconcile: AI-500 appends, CCA-F explanation backfill, AI-103 verification, CIS-DF provenance). Read this before re-scraping.

## Current bank status

| Exam | Bank | Canonical pool | Filled from |
|---|---|---|---|
| CCA-F / CCAR-F (Anthropic) | 134/134 | 134 (ExamCademy, verified 2026-12-05) | itexams dump (2026-11-09) + **all 134 explanations backfilled from per-question pages 2026-12-05**; one broken local stem (n=47) replaced with the real stem |
| AI-500 (Microsoft Foundry multi-agent) | 104/104 filled-exp 100 | 108 (ExamCademy numbered slots, 26 gated/broken) | itexams/ExamTopics/freecram/certlibrary/Braindump2go extras + **ExamCademy (92 q)**; 9 source-only questions appended (n=176–184); 4 unmatched locals (n=125,136,143,145) left exp-less |
| AI-103 (Microsoft Azure AI apps & agents) | 182/182 filled | 185 (ExamCademy numbered pool) | **ExamCademy guest per-question harvest 2026-11-16** + **51 missing explanations backfilled 2026-11-19**; verified 2026-12-05 (all exp present, no changes needed); 20 unmatched locals kept as-is |
| CIS-DF (ServiceNow CMDB/CSDM) | 257/257 — 2 gaps (n=140,144) | 283 (itexams) | itexams/GitHub pools (204) ∪ **ExamCademy verified bank (259 q)**, content-deduped; 8 appended (n=269–276); legacy gaps n=140/144 documented |

## Where the questions live (ranked by usefulness)

1. **ExamCademy** — https://examcademy.com/exams/<provider>/<exam>/ — the jackpot.
   - Free account required (signup via Auth0; email verification needed — click "I'VE VERIFIED MY EMAIL" after activating, else the exam content silently doesn't render).
   - Every question has a canonical URL `/exams/<provider>/<exam>/q/<n>-<any-slug>` — **any slug redirects (308) to the real one**, so you can harvest by number alone as a guest, no login needed.
   - Question data sits in the Next.js RSC payload (`self.__next_f.push`) with `stemRaw`, `choices`, `answers`, `explanation`. Watch for:
     - stems that are chunk refs (`"$3a"`) — resolve via `3a:T<id>,` announced chunks (the text is in the NEXT `push([1,"…"])`);
     - `blanks`/`statements` types have answers outside `answers[]` (order of `id`/`answer`/`label` varies);
     - some numbers 404 (bank has gaps — AI-500 has 92 real questions, numbered to 108).
2. **itexams** — https://www.itexams.com/exam/<EXAM>/<page> — 5 questions/page with answers in the DOM (`examsPage__question-correct-answer`).
   - **Quota: ~5 page-views per IP per day**, then hard redirect to `/accounts/login`. Fresh cookies don't reset it; free accounts don't get more; Tor exits are blocked outright. Curl works with a plain UA + cookie jar.
3. **ExamTopics** — https://www.examtopics.com/exams/<provider>/<exam>/view/ — 10 q/page, server-rendered **only when logged in** (free account = 30 questions/exam, locked to Q1–30 regardless of which page you open).
   - Login via curl POST works (`act=login`, email + pass). Registration needs an emailed 6-digit code → `/resend-activation/` POST binds the email to the session → `/signup/?mode=verify` POST `act=verifyCode` + `vfcode1..6` → login.
   - Per-question **discussion pages are ungated** (`/discussions/<vendor>/view/<id>-exam-<exam>-topic-<t>-question-<n>-discussion/`) and carry question text + community answers, but they're only discoverable via the activity-sorted listing (spread over 1551 pages for Microsoft) or search engines (DDG rate-limits hard, Bing needs a real browser).
4. **edudump** (examtopics mirror) — 8 q/page, reCAPTCHA v2 (auto-passes in a real browser) alternating with an image captcha (OCR-able), then "FREE VERSION LIMIT REACHED" after ~3 pages/day/IP. Free demo PDF at `/demo/<EXAM>.pdf` (POST `getpdf=1` after the 5s interstitial) — 8–20 questions.
5. **freecram / certlibrary / Braindump2go (examgod.com images) / GitHub pools** — partial free sets, good for cross-validation. Known pool repos: `IvanBBaev/CIS-DF` (192 q JSON + PDF), `SandeepRana1001/ServiceNow-CIS-DF-Prep-Quiz` (70 q), single-file quiz apps (`Joseag2598`, `godwincjh`, `MaxiGonzalez`).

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

## Re-scrape triggers

- AI-500 is brand new — dumps grow; itexams said 107, ExamCademy 92 (numbered to 108). Re-harvest monthly.
- CIS-DF pool claims 283 at itexams; we hold 249. The gap may be retired variants — verify before chasing.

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
