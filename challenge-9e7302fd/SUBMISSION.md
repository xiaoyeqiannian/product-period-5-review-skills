# Research Methodology and Statistical Review — v1.2.0

## 好任务

“学术审查｜研究方法与统计审查” asks a Skill to review supplied scientific
material (manuscript sections, PDFs, DOCX, XLSX workbooks, CSV/tables) and emit
a structured, locatable review that a human and a verifier can reproduce. It is
a good task because the failure modes are real and consequential: wrong analysis
units, within-arm claims for between-arm superiority, uncorrected multiplicity,
stale spreadsheet caches, hidden footnote test specifications, partial
verification of diagnostic accuracy, and unreported uncertainty. The runtime
also supplies an `output_contract`; missing a contract field or returning a
placeholder `case_id` makes an otherwise useful review unusable.

## 好作品

This package is `research-methodology-statistical-review` **v1.2.0**, a lean
instruction Skill plus four deterministic stdlib helpers and focused reference
materials. It builds on the register-verified base `168253` (official platform
score **83.6667** in edition 2026-12, final) and preserves the v1.1.0 fixes that
raised the historical base `98965` (53.6667) while adding a deterministic audit
pass, per-page OCR for mixed PDFs, and a regression suite.

| File | Role |
|-|-|
| `SKILL.md` | Runtime contract, extraction quality gate, five-facet/six-lens review procedure, high-yield checks, audit helper usage, output schema, minimal illustrative example |
| `scripts/extract_sources.py` | Faithful stdlib extraction for PDF/DOCX/XLSX/PPTX/ODF/CSV/text with locators and warnings; mixed-PDF per-page OCR merge |
| `scripts/build_scaffold.py` | Early contract-complete result scaffold preserving runtime `output_contract` fields |
| `scripts/audit_checks.py` | Deterministic source-located candidates: ratios, displayed intervals, XLSX formula-vs-cache checks, extraction overview |
| `scripts/validate_result.py` | Structural/contract/grounding validator (`--case`, `--extraction`, `--strict-grounding`) |
| `scripts/selftest.py` | Self-contained stdlib regression suite for the helpers (no network, temp dirs only) |
| `references/review-checklist.md` | Normative categories, evidence requirements, coverage rules |
| `references/severity-rubric.md` | Severity triggers, revision vocabulary, grading examples |
| `references/defect-patterns.md` | High-yield statistical/design/reporting patterns with observable triggers |
| `references/output-contract.md` | Schema and runtime `output_contract` preservation rules |
| `references/audit-tool.md` | What `audit_checks.py` computes, how to read each status, and its limits |
| `examples/minimal-example.md` | Labeled illustrative input → call → output walkthrough |
| `SUBMISSION.md` | This overview and honest local evidence |

Key improvements over the historical base `98965` and the `168253` base:

- **Output contract fidelity:** the scaffold and validator parse both
  `/input/case.json` and `/input/task.md` and union their `output_contract`
  fields (including path-like entries such as `findings[].location`), preserve
  arbitrary runtime fields, and reject a missing required field or mismatched
  `case_id` when `--case /input/case.json` is supplied.
- **DOCX:** current text only (insertions included, deleted tracked-change text
  excluded) with warnings, plus footnotes/endnotes/comments with locators. This
  prevents deleted p-values from leaking as XML and exposes footnote test
  specifications (e.g., one-sided vs two-sided).
- **XLSX:** workbook sheet names/order, shared strings, inline strings, booleans,
  cell coordinates, formulas and cached values, with shared-formula children
  translated from their master cell. `audit_checks.py` independently recomputes
  supported formulas from referenced cells and reports `consistent`,
  `mismatch`, `no_cached_value`, `cached_not_numeric`, or `not_evaluated` with
  reasons, so formula/cache conflicts are visible instead of hidden.
- **PDF:** true `pdftotext -layout` pages, a stdlib page-mapping fallback that
  does not fabricate page 1, hex-string decoding, and an unreliable-text
  warning. Mixed text/image PDFs OCR the text-empty image pages (bounded to 6
  pages / 120s) and merge them in true page order with `page N (OCR)` locators;
  pages that could not be transcribed stay in `pages_without_text` with
  warnings. Pure scanned PDFs still use the bounded OCR fallback.
- **CSV/TSV/text:** BOM/UTF-8/UTF-16/GB18030/Big5/cp1252/latin-1 decoding and
  long-text tail preservation with visible truncation. For `.tsv` files, a
  multi-column tab header declares the delimiter, so commas inside notes do not
  split columns even when delimiter auto-detection prefers comma; conflicts
  produce a warning instead of silent column drift.
- **Deterministic audit helper:** `scripts/audit_checks.py` reads
  `extraction.json` and outputs `audit.json` with an extraction overview, every
  explicit `a/b` ratio recomputed as decimal/percentage, every displayed
  `estimate [lower, upper]` checked for ordering/containment, and XLSX formula
  comparisons. These are review candidates with source locators, never automatic
  findings: the reviewer decides relevance and interpretation.
- **Review content:** explicit non-overflagging rules, within-arm vs between-arm,
  equivalence vs non-significance, multiplicity precision, paired vs independent,
  sensitivity bounds under partial verification, ITT/attrition, subgroup
  interaction, and numeric reconciliation records.
- **Regression evidence:** `scripts/selftest.py` exercises GB18030 CSV, TSV with
  comma-bearing notes, DOCX tracked changes/footnotes, XLSX sheet order and
  formula/cache mismatch, scaffold contract preservation plus strict validator,
  simulated mixed-PDF page OCR, and audit ratio/interval checks using only
  synthetic temporary fixtures.

GITHUB_URL.txt points to the public package snapshot:
`https://github.com/xiaoyeqiannian/product-period-5-review-skills/tree/main/challenge-9e7302fd`
(line 1) and `SKILL.md` (line 2). Anonymous HTTP 200 and raw-file hash matching
for the snapshot are checked before delivery. The package contains only UTF-8
text files, no binaries, no symlinks, and no hidden files.

## 好效果

**Honest scope:** `168253` is this Work's adopted base with official final score
83.6667 (`scoreIsFinal=true`), verified in the Work ledger. This v1.2.0
candidate is a further attempt on top of that base; its **official score is not
yet known** at package time. No hidden-case answer or synthetic score is
claimed as official. The historical `98965` official score is 53.6667 and is
not this candidate's score.

Local evidence at package time:

- `python3 scripts/selftest.py` passes **6/6** self-tests; two consecutive runs
  produced the same output digest. Checks cover CSV/TSV encodings, DOCX
  revisions/footnotes, XLSX order and formula cache mismatch, scaffold contract
  and strict validation, mixed-PDF OCR merge with page locators, and audit
  ratio/interval arithmetic.
- The packaged extractor produces consistent TSV three-column output on the
  local controls (`plain.tsv`, `comma.tsv`, `wrapped.tsv`, `single.tsv`) and CSV
  controls, with warnings where delimiter auto-detection conflicts with the TSV header.
- On the paired-review-v2 local A/B/C inputs (noninferiority protocol, clustered
  school rates, rounded Holm family), the candidate's extraction, scaffold,
  audit, and result pipeline runs end to end; all three results pass
  `validate_result.py --case ... --extraction ... --strict-grounding` and include
  the audit candidates (two displayed intervals for A, two ratios for B, empty
  `raw.txt` extraction status for C) in their verification evidence.
- The Workbench paired-review-v2 contract recorded local score **69.8333** on
  the base + TSV-fix candidate (`att-75aa4e40f0`); the v1.2.0 candidate is
  evaluated against the same frozen contract with its own bound reports. Local
  scores are synthetic review evidence only and do not predict the Harbor final
  score.
- Earlier local comparisons against historical base `98965` (recorded outside
  this package) showed extraction/validator improvements on tracked-change
  DOCX, footnotes, GB18030 CSV, XLSX shared strings/sheet order/formulas, long
  text tails, PDF fallback page mapping, placeholder `case_id`, bad numeric
  evidence, duplicate `finding_id`, missing `output_contract` field, and strict
  grounding.

The expected gain is in review correctness, auditability, and reproducibility,
which the official rubric weights heavily; the package does not claim a
numerical official improvement until the platform returns one.
