# Research Methodology and Statistical Review — v1.5.0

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

This package is `research-methodology-statistical-review` **v1.5.0**, a lean
instruction Skill plus five deterministic stdlib helpers and focused reference
materials. It builds on the register-verified base `176872` (official platform
score **84.0** in edition 2026-12, final at 2026-12-22T14:04:53.547Z, byte-level
v1.3.0 core) and preserves all v1.1.0/v1.2.0/v1.3.0 fixes that raised the
historical base `98965` (53.6667) to `168253` (83.6667) and `176582`/`176872`
(84.0). In v1.5.0 we **drop the v1.4.0 review-facing additions** (worked-example,
case-library, study-design-checklists) that regressed the platform score to
82.3333 and instead keep the lean v1.3.0 core plus two focused rules: (1) findings
must be derived solely from the supplied files — no forced or planted defect
verdicts; (2) explicit request/time budget discipline so every facet and lens is
covered within the harness limits.

| File | Role |
|-|-|
| `SKILL.md` | Runtime contract, extraction quality gate, five-facet/six-lens plus runtime-facet review procedure, high-yield checks, audit helper usage, output schema, minimal illustrative example |
| `scripts/extract_sources.py` | Faithful stdlib extraction for PDF/DOCX/XLSX/PPTX/ODF/CSV/text with locators and warnings; mixed-PDF per-page OCR merge |
| `scripts/build_scaffold.py` | Early contract-complete result scaffold preserving runtime `output_contract` fields, writing `contract.json`, and populating extraction-backed source inventory |
| `scripts/contract_probe.py` | Stdlib runtime-contract probe: top-level/nested required fields, task facets/lenses, required finding fields, enums, output language/path, task requirements/review areas |
| `scripts/audit_checks.py` | Deterministic source-located candidates: ratios, displayed intervals, XLSX formula-vs-cache checks, extraction overview |
| `scripts/validate_result.py` | Structural/contract/grounding validator with nested paths, runtime facets/lenses/finding fields/enums, contract content checks (`--case`, `--extraction`, `--strict-grounding`) |
| `scripts/selftest.py` | Self-contained stdlib regression suite for the helpers (no network, temp dirs only) |
| `references/review-checklist.md` | Normative categories, evidence requirements, coverage rules including runtime facets |
| `references/severity-rubric.md` | Severity triggers, revision vocabulary, grading examples |
| `references/defect-patterns.md` | High-yield statistical/design/reporting patterns with observable triggers |
| `references/output-contract.md` | Schema, runtime `output_contract`/nested/facet/enum/language preservation rules |
| `references/audit-tool.md` | What `audit_checks.py` computes, how to read each status, and its limits |
| `examples/minimal-example.md` | Labeled illustrative input → call → output walkthrough |
| `SUBMISSION.md` | This overview and honest local evidence |

Key improvements over the historical base `98965` and the `168253`/`176582` bases:

- **Runtime contract probe and nested validation:** `contract_probe.py` writes
  `/app/output/contract.json` with required top-level and nested paths (for
  example `findings[].revision_action`, `findings[].evidence.excerpt`),
  task-specific facets/lenses, required finding fields, allowed value
  vocabularies, output language/path, task requirements/review areas, and input
  files. `build_scaffold.py` writes it automatically; `validate_result.py`
  enforces runtime facets/lenses/finding fields/enums and nested paths, rejects
  empty extraction-backed inventory, and rejects unreplaced scaffold text.
- **Contract-aware scaffold and status semantics:** scaffold source inventory
  and extraction assessment are populated from `extraction.json` (not pending
  placeholders); `complete` means all supplied files and required facets were
  inspected even when some findings are `insufficient_evidence`/`not_checkable`;
  `partial` is reserved for unread/unavailable/truncated material. Long
  full-text papers are read systematically in bounded chunks, with read/unread
  sections recorded, instead of treating a truncated preview as the full paper.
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
  runtime-contract probe with runtime facets/required finding fields/nested
  paths/enums/language, simulated mixed-PDF page OCR, and audit ratio/interval
  checks using only synthetic temporary fixtures.

GITHUB_URL.txt points to the public package snapshot:
`https://github.com/xiaoyeqiannian/product-period-5-review-skills/tree/main/challenge-9e7302fd`
(line 1) and `SKILL.md` (line 2). The v1.5.0 snapshot is updated and
hash-verified against this package before delivery; anonymous HTTP 200 and
raw-file hash matching are checked. The package contains only UTF-8 text files,
no binaries, no symlinks, and no hidden files.

## 好效果

**Honest scope:** `176872`/`176582` are this Work's best official scores
(**84.0**, `scoreIsFinal=true`); `168253` was the prior base (83.6667) and
`98965` the historical base (53.6667). v1.4.0 (`177148`) added review-facing
documents and scored **82.3333**; v1.5.0 reverts that addition, keeps the
84.0-scoring v1.3.0 core, and adds the two rules above. Its **official score is
not yet known** at package time. No hidden-case answer or synthetic score is
claimed as official.

Local evidence at package time:

- `python3 scripts/selftest.py` passes **7/7** self-tests; two consecutive runs
  produced the identical stdout digest
  `e1d9e34a5e4891d6359ec4ab64492e35bd0d41c0422e3a294c490b82389742e5`. Checks
  cover CSV/TSV encodings, DOCX revisions/footnotes, XLSX order and formula
  cache mismatch, scaffold contract and strict validation, runtime-contract
  probe/nested/facet/finding-field validation, mixed-PDF OCR merge with page
  locators, and audit ratio/interval arithmetic.
- A/B validator fixture (`evidence/v1.3.0/contract_probe_ab`): the base
  `176582` validator **rejects a valid result that uses a runtime-declared facet
  and accepts a negative result missing that runtime facet, a required finding
  field, and with empty `source_inventory`**; v1.3.0 accepts the valid result
  and rejects every one of those negatives (nested path, required finding field,
  runtime facet, empty inventory).
- On the paired-review-v2 local A/B/C inputs (noninferiority protocol, clustered
  school rates, rounded Holm family), fresh v1.3.0 extraction, scaffold/contract
  probe, audit, and strict validation all exit 0; the existing results include
  the audit candidates (two displayed intervals for A, two ratios for B, empty
  `raw.txt` extraction status for C) and pass validation.
- The Workbench paired-review-v2 contract recorded local score **69.8333** on
  `att-75aa4e40f0`; the synthetic local score is unchanged because the paired
  review results are unchanged. Local scores are synthetic review evidence only
  and do not predict the Harbor final score.
- Earlier local comparisons against historical base `98965` (recorded outside
  this package) showed extraction/validator improvements on tracked-change
  DOCX, footnotes, GB18030 CSV, XLSX shared strings/sheet order/formulas, long
  text tails, PDF fallback page mapping, placeholder `case_id`, bad numeric
  evidence, duplicate `finding_id`, missing `output_contract` field, and strict
  grounding.

The expected gain is in contract satisfaction, review correctness, auditability,
and reproducibility, which the official rubric weights heavily; the package does
not claim a numerical official improvement until the platform returns one.
