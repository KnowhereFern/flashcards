# Cert Flashcards

Flashcard study app for five certification exams, served via GitHub Pages:

| Exam | Vendor | Questions |
|---|---|---|
| **CCA-F / CCAR-F** — Claude Certified Architect: Foundations | Anthropic | 137 |
| **CCAO-F** — Claude Certified Associate: Foundations (official code CCAO-F) | Anthropic | 117 |
| **AI-500** — Designing & Implementing Multi-Agent AI Solutions | Microsoft | 102 |
| **AI-103** — Developing AI Apps and Agents on Azure | Microsoft | 175 |
| **CIS-DF** — Certified Implementation Specialist: Data Foundations (CMDB & CSDM) | ServiceNow | 249 |

**Naming note:** CCA-F / CCAR-F is the *Claude Certified Architect – Foundations* exam. **CCAO-F is *Claude Certified Associate – Foundations*** — a separate business-user exam, not a second Architect exam. The two banks are separate exams with no duplicate questions.

**Study it here:** https://knowherefern.github.io/flashcards/ — on iPhone, open in Safari and use Share > Add to Home Screen. It installs as an app with its own icon, runs offline, and resumes where you left off.

**CIS-DF Study Kit tile:** the exam picker also links to the companion study kit app at `/cisdf-study-kit.html` (interactive study guide, flashcards, cheat sheet, CSDM 5 model, filterable practice questions, and a timed practice exam). It opens in its own tab/window and is precached by the service worker for offline use on the go.

## PWA

- **Installable** — web manifest + service worker (`sw.js`); Add to Home Screen on iOS gives a standalone app with the flashcards icon, no browser chrome
- **Offline** — app shell, icons, and the CIS-DF study kit (`cisdf-study-kit.html`) are precached; question data is cached on first load and refreshed in the background (stale-while-revalidate); bump `VER` in `sw.js` when changing the shell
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

The four original banks were merged and verified on **2026-12-05** and re-synced on **2026-12-24**; CCAO-F was first banked on **2026-12-24**; CCA-F gained 3 new ExamTopics questions (n=135–137) on **2026-12-30** (see SCRAPING-NOTES.md). Local `n` numbering is preserved everywhere — progress stored in localStorage keys on it; banks are stored **newest-first** (descending `n`, `tools/order-banks.py`), so newly added questions lead each exam. ExamCademy stays the primary source (guest-harvest of `/exams/<provider>/<exam>/q/<n>-<slug>` RSC payloads); itexams/ExamTopics/freecram/certlibrary are kept as cross-check sources. Answer keys are community recalls (ExamCademy keys are community-voted with explanations) — treat as calibration, not truth.

- **CIS-DF (249 questions)**: re-synced 2026-12-24 against the 248-q public ExamCademy pool. 9 duplicates consolidated into 8 keeps (83←113,269; 152←182; 101←224; 81←262; 110←112; 1←276; 19←268; 187←225), 1 source question appended (q214 → n=276, incident management). 8 answer conflicts kept local (n=202,167,165,126,104,40,80,150). Unmatched locals kept as-is: n=140,144 (legacy gaps, no source counterpart) + n=264–267.
- **AI-500 (102 questions)**: re-synced 2026-12-24. 2 duplicates consolidated (127→119 drag-drop dupe; 142→128 "a/an orchestrator" typo dupe, source q58 backs D). n=140 answer key fixed A→**ABE** (three-action question; the local explanation maps to choices A, B, E). 18 answer conflicts kept local per the 2026-12-05 audit (n=1,8,9,12,16,18,19,20,21,26,109,117,120,137,139,140,141,142). Unmatched locals kept as-is: n=2,136,143,145.
- **AI-103 (175 questions)**: re-synced 2026-12-24. 7 duplicates consolidated (115→83 content-understanding; 98,172→38 retry-evaluation variant; 171→137 reflection-pass variant; 157→67 memory; 169→25 RAG evaluator; 163→24 prompt shields). n=109 answer fixed D→**A** with the source explanation (ExamCademy q109 and islever both say endpoint URI + subscription key for "minimizes administrative effort"). The "improve response completeness" question is intentionally kept as two source-backed variants (n=38 retry-evaluation, n=137 reflection-pass) because each choice set contains exactly one application-code-loop option. 60 visual (image-only) questions keep their images with empty answers. Unmatched locals kept as-is: n=162,166,173–182.
- **CCAO-F (117 questions, Claude Certified Associate – Foundations)**: first banked 2026-12-24 with `tools/newexam.py` (source search → scaffold → harvest): ExamCademy `anthropic/ccao-f` ("CCAO-F: Claude Certified Associate — Foundations") claims 216 questions, 117 public (120–240 pipeline-gated); all 117 carry answers and explanations. itexams/ExamTopics pages exist (login/quota-gated); GitHub practice sets (mitsukigondo 35q, JordiiSM) not yet staged as xrefs. Card subtitle corrected 2026-12-28 (was mislabeled "Claude Certified Architect"; it is a separate Associate-level exam, not CCAR-F; zero cross-bank duplicate stems).
- **CCA-F (137 questions)**: re-verified 2026-12-24 against the full 134-source pool — verified no-op (0 appends, 0 consolidations; source-side dupes q82/q88 suppressed). 4 answer conflicts kept local (n=25,38,44,86). **2026-12-30: +3 questions appended (n=135–137)** from the ExamTopics CCAR-F Dec 22 2026 snapshot (137 q) — threads q57/q58/q134 matched nothing in the 134-question bank; answers D/D/B come from the thread comments (2/1/1 community comments, no official key — free tier ends at q30) and their explanations are derived from those comments. ExamTopics q1–30 official answers agree with the bank 30/30; 131/134 prior bank questions match the 134 discussion threads by choice text. ExamCademy canonical pool still shows 134 (checked 2026-12-30). 137/137 have explanations. Note: the official Anthropic Exam Guide **v1.2** (Dec 2026) post-dates this bank (built against v1.0, July 2026) — watch for drift on the next re-scrape.
- Answer keys are community recalls — treat as calibration, not truth. AI-500 is a brand-new exam; expect the dump to evolve, re-scrape periodically.

## Adding / updating an exam

Each `data-*.js` registers into `window.EXAM_DATA['<id>'] = { exam:{code,title,subtitle}, contexts:[], questions:[{n,domain,ctx,q,choices:{A..},answer:'D'|'BC',visual?,answerHtml?}] }`. Update the array (or re-scrape), bump the asset query/`sw.js` `VER` (and `app-version` in `index.html`), and push — Pages redeploys automatically. See SCRAPING-NOTES.md for the merge/verification format.

## Tests

`bash tests/run.sh` runs the headless leak audit (requires Chrome or `CHROME_BIN`). It loads the real app in an iframe and checks every card: reveal/hide, forward/back navigation, answer text/image clearing, alt text, Answers mode, bad saved positions, and shuffle-order restore.

## Disclaimer

Unofficial. Not endorsed by Anthropic, Microsoft, or ServiceNow. Community dumps may violate exam NDAs and contain wrong answers — for calibration only, at your own discretion.
