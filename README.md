# Cert Flashcards

Flashcard study app for four certification exams, served via GitHub Pages:

| Exam | Vendor | Questions |
|---|---|---|
| **CCA-F / CCAR-F** — Claude Certified Architect: Foundations | Anthropic | 134 |
| **AI-500** — Designing & Implementing Multi-Agent AI Solutions | Microsoft | 104 |
| **AI-103** — Developing AI Apps and Agents on Azure | Microsoft | 182 |
| **CIS-DF** — Certified Implementation Specialist: Data Foundations (CMDB & CSDM) | ServiceNow | 257 |

**Study it here:** https://knowherefern.github.io/flashcards/ — on iPhone, open in Safari and use Share > Add to Home Screen. It installs as an app with its own icon, runs offline, and resumes where you left off.

## PWA

- **Installable** — web manifest + service worker (`sw.js`); Add to Home Screen on iOS gives a standalone app with the flashcards icon, no browser chrome
- **Offline** — app shell and icons are precached; question data is cached on first load and refreshed in the background (stale-while-revalidate); bump `VER` in `sw.js` when changing the shell
- **Offline question/answer images** — remote question and answer images have a long HTTP cache; they are warmed in the background when you open an exam on a non-slow connection and get an offline placeholder if they were never cached
- **Resume** — the last-open exam, position, shuffle order, and revealed card are saved to localStorage and restored on load (or after force-quitting/reinstalling… well, until iOS evicts storage — export/import is the backup)

## Features

- **Study mode** — question and choices are always visible; Show answer highlights the correct choice(s), multi-select keys included
- **Explanations** — when a bank has an explanation for a question, it appears under the answer with its source links
- **Answers-on mode** — keep answers visible while paging through a bank; multiple-choice cards show only the correct choice(s), not the distractors
- **Shuffle** — randomize the order; the shuffled order is persisted and restored on reload
- **Session resume** — exam, position, shuffle order, and the last revealed card are restored on load
- **Case-study panels** — case-study scenarios are stored once and shown as an expandable panel per question
- **Visual questions** — question images render inline; drag-and-drop/hotspot items show their answer image or text on reveal, with alt text and an offline/blocked-source fallback
- **Progress export/import** — move progress between devices (Mac and iPhone have separate localStorage); imports are validated and clamped
- **PWA** — installable shell, offline question data, and keyboard shortcuts (`space`, `←`, `→`)

## Data provenance

All four banks were merged and verified on **2026-12-05** (see SCRAPING-NOTES.md). Local `n` numbering is preserved everywhere — progress stored in localStorage keys on it. ExamCademy stays the primary source (guest-harvest of `/exams/<provider>/<exam>/q/<n>-<slug>` RSC payloads); itexams/ExamTopics/freecram/certlibrary are kept as cross-check sources. Answer keys are community recalls (ExamCademy keys are community-voted with explanations) — treat as calibration, not truth.

- **CIS-DF (257 questions)**: 249 original (246 matched to the 248-`ok` source pool; 9 unmatched locals documented below) + 8 appended (n=269–276). 11 answer conflicts vs local keys kept local (n=28,40,53,80,104,126,150,165,167,182,202). 9 local questions have no source counterpart but keep real answers/explanations (n=39,60,81,187,264,265,266,267,268). Legacy gaps n=140 and n=144 have no source counterpart and no explanation — documented, not fabricated. Broken `$NN` explanation placeholders (n=14, n=195) were replaced with real explanations from the per-question pages.
- **AI-500 (104 questions)**: 95 local entries + 9 appended from ExamCademy (n=176–184). 100/104 have real explanations; n=125,136,143,145 are image/statement variants with no source counterpart — kept, exp left blank. 18 answer conflicts vs local keys kept local (n=1,8,9,12,16,18,19,20,21,26,109,117,120,137,139,140,141,142). All 44 questions that had empty domains were filled from the per-question topic badges; the remaining 4 unmatched locals keep empty domains.
- **AI-103 (182 questions)**: 182/182 have real explanations (backfilled from the RSC payload). 60 visual (image-only) questions keep their images with empty answers, matching the CIS-DF drag-drop precedent. 162 mapped questions carry real domains from per-question topic badges; the 20 unmatched locals (9 verified as same questions as source, 5 distinct visuals, 6 distinct text variants) keep empty domains — documented, kept as-is. 4 answer conflicts vs local keys kept local (n=115,163,171,172).
- **CCA-F (134 questions)**: 134/134 have real explanations (backfilled from the same per-question pages; broken `$NN` explanations resolved from the page HTML, incl. one broken local stem n=47, replaced with the real stem). 4 answer conflicts vs local keys kept local (n=25,n=38,n=44,n=66). All 134 locals verified against the 134-source bank; no appends needed.
- Answer keys are community recalls — treat as calibration, not truth. AI-500 is a brand-new exam; expect the dump to evolve, re-scrape periodically.

## Adding / updating an exam

Each `data-*.js` registers into `window.EXAM_DATA['<id>'] = { exam:{code,title,subtitle}, contexts:[], questions:[{n,domain,ctx,q,choices:{A..},answer:'D'|'BC',visual?,answerHtml?}] }`. Update the array (or re-scrape), bump the asset query/`sw.js` `VER` (and `app-version` in `index.html`), and push — Pages redeploys automatically. See SCRAPING-NOTES.md for the merge/verification format.

## Tests

`bash tests/run.sh` runs the headless leak audit (requires Chrome or `CHROME_BIN`). It loads the real app in an iframe and checks every card: reveal/hide, forward/back navigation, answer text/image clearing, alt text, Answers mode, bad saved positions, and shuffle-order restore.

## Disclaimer

Unofficial. Not endorsed by Anthropic, Microsoft, or ServiceNow. Community dumps may violate exam NDAs and contain wrong answers — for calibration only, at your own discretion.
