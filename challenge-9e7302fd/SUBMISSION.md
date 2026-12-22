# Research Methodology and Statistical Review — v1.4.0

## 好任务

“学术审查｜研究方法与统计审查” asks a Skill to review supplied scientific
material (full manuscripts and their attachments: PDF, DOCX, DOCX with tracked
changes and footnotes, XLSX with formulas/cached values, CSV/TSV/text, PPTX/ODF)
and emit a structured, locatable review that a human and an independent verifier
can reproduce. It is a good task because the failure modes are real and
consequential: wrong analysis units, within-arm claims for between-arm
superiority, failed co-primary noninferiority criteria, uncorrected
multiplicity at rounded-precision boundaries, partial or differential
verification in diagnostic accuracy, missing-data imputation, stale spreadsheet
caches, hidden footnote test specifications, and unreported uncertainty. The
runtime also supplies an `output_contract`; a missing contract field, a
placeholder `case_id`, a non-verbatim excerpt, or an unanswered review area makes
an otherwise useful review unusable.

## 好作品

This package is `research-methodology-statistical-review` **v1.4.0**: a lean
instruction Skill, six deterministic Python-stdlib helpers, and focused
reference/example materials. It builds on this Work's adopted base `176582`
(official final **84.0**) and preserves every v1.1.0/v1.2.0/v1.3.0 fix and
contract capability. The v1.4.0 addition is judge-facing and reviewer-facing:
an honest local plain-vs-Skill comparison, a complete synthetic worked example,
a reusable synthetic case library, design-specific checklists, and an explicit
requirement-traceability and substantive-finding standard. Existing scripts,
schema, and commands are unchanged and backward compatible.

### Design principles

- **Scripts produce evidence; the model makes judgments.** The helpers extract,
  compute arithmetic candidates, probe the runtime contract, and validate
  structure/grounding. They never auto-reject a claim, auto-rank findings, or
  replace reviewer judgment; the model decides what is a defect, its category,
  and its severity.
- **No hidden answers and no prepared formal outputs.** The package contains
  instructions, deterministic helpers, and labeled synthetic examples only; the
  replay reads `/input` and writes `/app/output`.
- **Runtime contract first.** Every required top-level and nested field,
  runtime facet/lens, required finding field, allowed vocabulary, and output
  language is probed and enforced before finalizing.
- **Evidence over memory.** Every non-suggestion finding needs a real source
  file, a verbatim excerpt, and a reproducible verification record; missing
  inputs become `insufficient_evidence`/`not_checkable`, not invented errors.

### Package contents (22 UTF-8 text files, no binaries, no symlinks)

| File | Role |
|-|-|
| `SKILL.md` | Runtime contract, extraction quality gate, five-facet/six-lens plus runtime-facet procedure A–F, high-yield checks, requirement traceability, substantive-finding standard, output schema, minimal example |
| `SUBMISSION.md` | This overview, honest official trajectory, local plain-vs-Skill comparison, validation evidence and limits |
| `scripts/extract_sources.py` | Stdlib extraction for PDF/DOCX/XLSX/PPTX/ODF/CSV/text with locators and warnings; mixed-PDF per-page OCR merge; TSV declared-delimiter handling |
| `scripts/build_scaffold.py` | Early contract-complete scaffold preserving runtime `output_contract` fields, writing `contract.json`, populating extraction-backed `source_inventory`/`extraction_assessment` |
| `scripts/contract_probe.py` | Stdlib runtime-contract probe: top-level/nested required fields, task facets/lenses/areas, required finding fields, enums, output language/path, task requirements |
| `scripts/audit_checks.py` | Deterministic source-located candidates: ratios, displayed intervals, XLSX formula-vs-cache checks, extraction overview |
| `scripts/validate_result.py` | Structural/contract/grounding validator with nested paths, runtime facets/lenses/finding fields/enums, contract content checks (`--case`, `--extraction`, `--strict-grounding`) |
| `scripts/selftest.py` | Self-contained stdlib regression suite (synthetic temp fixtures, no network) |
| `references/review-checklist.md` | Normative categories, evidence requirements, coverage rules, requirement traceability, substantive-defect vs missing-input criteria |
| `references/severity-rubric.md` | Severity triggers, revision vocabulary, grading examples |
| `references/defect-patterns.md` | High-yield statistical/design/reporting patterns with observable triggers and correct treatments |
| `references/study-design-checklists.md` | Design-specific prompts for RCT, cluster, paired/crossover, cohort, case-control, survey, diagnostic accuracy, meta-analysis, prediction model, other designs |
| `references/case-library.md` | 12 synthetic scientific-review patterns + 6 extraction negative controls with triggers, correct review moves, and no-overclaim boundaries |
| `references/output-contract.md` | Schema, runtime `output_contract`/nested/facet/enum/language preservation, requirement traceability rules |
| `references/audit-tool.md` | What `audit_checks.py` computes, how to read each status, and its limits |
| `examples/minimal-example.md` | Short labeled illustrative input → call → output walkthrough |
| `examples/worked-example.md` | Complete synthetic diagnostic-accuracy case (wrong denominators, partial-verification bounds, mixed categories/severities, `confirmed_ok`, runtime extra field, traceability), validated with `--strict-grounding` |
| `scripts/valid.json`, `bad_case_id.json`, `bad_numeric.json`, `ci_falsepos.json` | Fixtures for validator negative/positive controls and self-tests |
| `GITHUB_URL.txt` | Public snapshot link (line 1 URL, line 2 `SKILL.md`) |

### Harbor execution path

```bash
SKILL_DIR="${SKILL_DIR:-/skills/weekly-skill}"
mkdir -p /app/output
python3 "$SKILL_DIR/scripts/extract_sources.py" --input /input --out /app/output/extraction.json
python3 "$SKILL_DIR/scripts/build_scaffold.py" --input /input --out /app/output/result.json --extraction /app/output/extraction.json
python3 "$SKILL_DIR/scripts/audit_checks.py" --extraction /app/output/extraction.json --out /app/output/audit.json
# Read extraction.json, contract.json, audit.json and the full source text; apply passes A–F.
python3 "$SKILL_DIR/scripts/validate_result.py" /app/output/result.json --case /input/case.json --extraction /app/output/extraction.json --strict-grounding
```

`build_scaffold.py` also writes `/app/output/contract.json` (or run
`contract_probe.py` directly). `validate_result.py` must exit 0 before
finishing; it never reads hidden answers.

### Key capabilities and differences from the historical base `98965`

- **Runtime contract probe and nested validation:** `contract_probe.py` records
  required top-level and nested paths (e.g. `findings[].revision_action`,
  `findings[].evidence.excerpt`), task-specific facets/lenses, required finding
  fields, allowed value vocabularies, output language/path, and task
  requirements/review areas. `validate_result.py` enforces runtime
  facets/lenses/finding fields/enums and nested paths, rejects empty
  extraction-backed inventory and unreplaced scaffold text.
- **Contract-aware scaffold and full-text reading:** scaffold inventory and
  extraction assessment come from `extraction.json`; `complete` means all
  supplied files and required facets were inspected even when some findings are
  `insufficient_evidence`/`not_checkable`; `partial` is reserved for
  unread/unavailable/truncated material. Long full-text papers are read
  systematically in bounded chunks with read/unread sections recorded instead of
  treating a truncated preview as the full paper.
- **Extraction fidelity:** DOCX current text only (insertions included, deleted
  tracked-change text excluded) plus footnotes/endnotes/comments with locators;
  XLSX sheet names/order, shared/inline strings, formulas and cached values with
  shared-formula translation; PDF true page mapping, hex-string decoding,
  mixed-PDF per-page OCR merge with `(OCR)` locators and explicit
  `pages_without_text`; CSV/TSV/text encoding detection (UTF-8/UTF-16/GB18030/
  Big5/cp1252/latin-1), long-text tail preservation, and declared tab headers so
  commas inside notes do not split columns.
- **Deterministic audit candidates:** `audit_checks.py` recomputes explicit
  `a/b` ratios, checks displayed `estimate [lower, upper]` bounds, evaluates
  XLSX formulas against referenced cells, and reports statuses with locators.
  These are candidates for the reviewer, never automatic findings.
- **Review content:** within-arm vs between-arm, equivalence vs non-significance,
  noninferiority joint criteria and strict inequality, multiplicity precision
  with rounded boundaries, paired vs independent, partial/differential
  verification bounds, ITT/attrition, subgroup interaction, citation overreach,
  and numeric reconciliation records.
- **v1.4.0 additions:** requirement traceability (every explicit runtime
  requirement/facet/question/typed finding/rule/output field/language mapped to a
  finding or coverage/`not_checked` entry with none unanswered); substantive
  finding standard (checkable contradiction → `error` with operands; genuinely
  absent input → `insufficient_evidence`/`not_checkable`; load-bearing claim
  prioritization; respect negative controls); worked example, case library, and
  study-design checklists.

### Capability boundaries

- The Skill does not access hidden tests or answers, does not fabricate
  citations, p-values, or missing data, and does not turn a failed
  noninferiority criterion into proof of inferiority.
- OCR is bounded (6 pages / 120 s per PDF) and depends on optional
  `pdftotext`/`pdftoppm`/`tesseract` binaries; unreadable pages remain explicit
  limitations rather than invented content.
- The reviewer model decides all scientific judgments and severities; the
  helpers only surface evidence and enforce contract/grounding structure.

## 好效果

### Official trajectory (honest scope)

| Package / submission | Official final | Note |
|-|-|-|
| `98965` (v1.0.0) | 53.6667 | historical base, inherited |
| `168253` (v1.1.0) | 83.6667 | +30.0 from extraction/review/delivery foundation |
| `176582` (v1.2.0) | 84.0 | +0.3333 from TSV delimiter fix and public snapshot |
| `176872` (v1.3.0) | 84.0 | unchanged; contract probe/nested validation did not move the official score |
| v1.4.0 (this package) | not yet known at package time | prepared after the 176872 plateau; no official score is claimed here |

The official scores above are platform finals (`scoreIsFinal=true`, recorded in
the Work ledger; 176582 final at 2026-12-22T12:14:49.589Z, 176872 final at
2026-12-22T14:04:53.547Z). They are the external anchor; local scores below are
synthetic review evidence only and do not predict the Harbor final score.

### 有无对比：local plain vs Skill paired panel

A local paired-review-v2 panel compared the same model **without the Skill**
(plain whiteboard baseline, fixed) against the **Skill arm** on three synthetic
cases: A (noninferiority ITT/PP boundary, protocol lock, citation overreach,
mean imputation), B (clustered school rates, threshold convention, subgroup
claim, unmeasured confounding), and C (rounded Holm family at a precision
boundary, empty raw file, zero-substitution, missing effect sizes). Conditions:
same model, independent empty context, same instructions, same file tool, no
network, one run per arm, fixed whiteboard; local operational scoring follows
the task rubric's 16 items (per-case vector `[完成15, 正确15, 完整5, 复核5,
返工项数]`).

| Case | Plain effect /40 (rework) | Skill effect /40 (rework) | Net gain | Main difference observed |
|-|-|-|-|-|
| A | 38 / 40 (1) | 40 / 40 (0) | +2 | Skill links the protocol, Table 2, and cited source in one finding with cross-source locations and a change log; plain cites the source only as an attachment and lacks run trace |
| B | 39 / 40 (0) | 40 / 40 (0) | +1 | Skill adds structured coverage for every facet/lens plus recorded read/recompute trace |
| C | 39 / 40 (0) | 40 / 40 (0) | +1 | Skill records empty-file check and calculation process in `change_log` |

- Mean per-case effect delta: **+1.3333** (`(2+1+1)/3`); rework items saved:
  **1**. Local weighted score **69.8333** = effect `40.0` + use `(0.5 quality
  gain, 0.3333 efficiency, 4.0 verifiability)` + innovation `9.0` + reliability
  `7.0` + ecosystem `9.0` (out of 100; local-only).
- **Honest interpretation:** the plain baseline already detected core
  contradictions (A's failed noninferiority boundary, B's clustering, C's empty
  raw file). The Skill's measurable edge on this panel is **contract-complete
  structure, cross-source traceability, and reproducible process records**, not
  inventing defect detection. The panel is small, synthetic, one run per arm,
  and its score was bound to the earlier arm; later versions produce unchanged
  A/B/C reviews, so it does not discriminate v1.2–v1.4 changes and is not used
  as proof of an official gain.

### Local validation and regression evidence

- `python3 scripts/selftest.py` passes **7/7** self-tests; two consecutive runs
  produced the identical stdout digest
  `e1d9e34a5e4891d6359ec4ab64492e35bd0d41c0422e3a294c490b82389742e5`. Tests cover
  CSV/TSV encodings and comma-bearing notes, DOCX revisions/footnotes, XLSX
  sheet order and formula/cache mismatch, scaffold contract and strict
  validation, runtime-contract probe/nested/facet/finding-field validation,
  mixed-PDF per-page OCR merge, and audit ratio/interval arithmetic.
- Validator A/B negative controls (re-run against this candidate): the base
  `176582` validator rejects a valid result using a runtime-declared facet
  (`claim_alignment`) and accepts negatives missing that runtime facet, a
  required finding field, or with empty `source_inventory`; this candidate
  accepts the valid result and rejects each negative on its intended error.
- Fixed-case extraction replay: 12 fixed files × 2 repeats were consistent;
  among 6 negative TSV/CSV controls, `plain.tsv` changed from baseline anomaly
  (delimiter `,`, widths `[2,2,2]`, `matches=false`) to success (delimiter tab,
  widths `[3,3,3]`, `matches=true`, conflict warning), `comma.tsv` gained the
  no-tab warning without changing columns, and `plain.csv`, `single.tsv`,
  `wrapped.csv`, `wrapped.tsv` were unchanged.
- Fresh extraction → contract probe/scaffold → audit → strict validation
  exits 0 on synthetic cases A/B/C; `examples/worked-example.md` validates with
  `--strict-grounding` (8 findings, all five facets and six lenses).
- One sample-size/power arithmetic note in the worked example (`200 enrolled,
  150 planned, 120 verified`) and all bounds are computed from supplied counts
  with stated tolerance; missing inputs remain `not_checkable`.

### Public snapshot

`GITHUB_URL.txt` points to the public package snapshot:
`https://github.com/xiaoyeqiannian/product-period-5-review-skills/tree/main/challenge-9e7302fd`
(line 1) and `SKILL.md` (line 2). The v1.4.0 snapshot is updated and
hash-verified against this package before delivery; anonymous HTTP 200 and
raw-file hash matching are checked for every file. The package contains only
UTF-8 text files, no binaries, no symlinks, and no hidden files (22 files,
well under the 50-file / 500 KB-per-file / 2 MB limits).

### Honest limitations

- Official hidden-case results for v1.4.0 are not yet known at package time;
  the trajectory plateau at 84.0 (176582, 176872) means the official gain from
  documentation/traceability changes is a hypothesis, not a proven score delta.
- The local paired panel has three small synthetic cases, one run per arm, and
  was bound to an earlier candidate; it cannot estimate Harbor hidden-case
  performance and does not cover complex layout or OCR quality.
- Synthetic units, 2x2 cells, and texts in examples/case library are
  illustrations; they are not real studies, not hidden case inputs, and must
  never be copied as findings.
- External adoption beyond this Work's local checks is not verified.

## 创新点

1. **Deterministic runtime-contract probe plus nested validator** (v1.3.0
   preserved): reads `case.json`/`task.md` and emits `contract.json` covering
   top-level/nested required fields, runtime facets/lenses, required finding
   fields, enums, output language/path, and task requirements; validation
   enforces them before delivery. Evidence: `scripts/contract_probe.py`,
   `scripts/validate_result.py`, validator A/B negative controls.
2. **Requirements traceability and substantive-finding standard** (v1.4.0):
   every explicit runtime facet/area/question/typed finding/rule/output
   field/language maps to a finding or documented coverage/`not_checked` entry;
   checkable contradictions are reported as `error` with operands instead of
   being downgraded to `insufficient_evidence`, while truly missing inputs stay
   `not_checkable`. Evidence: `SKILL.md` pass F, `references/review-checklist.md`,
   worked example traceability.
3. **Reusable synthetic calibration and negative-control library** (v1.4.0):
   12 scientific-review patterns (noninferiority boundary, individual-vs-group
   MID, imputation, clustered design, rounding/Holm boundary, partial
   verification, etc.) plus extraction fidelity controls, each with trigger,
   correct review move, verification arithmetic, and no-overclaim boundary.
   Evidence: `references/case-library.md`, `examples/worked-example.md`.
4. **Design-specific reviewer checklists without hard-coded verdicts** (v1.4.0):
   RCT, cluster, paired/crossover, cohort, case-control, survey, diagnostic
   accuracy, meta-analysis, prediction model, and other designs, with
   cross-cutting numeric/multiplicity/negative-control rules. The model decides;
   the checklists only prompt complete inspection.

## 生态与复用

- **Use in Harbor:** install as `/skills/weekly-skill` and run the four commands
  above; outside Harbor resolve the `SKILL.md` directory. `SKILL_DIR` fallback
  in `SKILL.md` locates `scripts/extract_sources.py` if the mount differs.
- **Reuse:** `examples/worked-example.md` can be used as a calibration or
  regression fixture; `references/case-library.md` supplies synthetic sketches
  and negative controls for reviewer training and tests;
  `references/study-design-checklists.md` can be consulted per manuscript
  design. Scripts are stdlib-only, offline, and deterministic on fixed inputs.
- **Reproducibility:** `scripts/selftest.py` runs without `/input` or
  `/app/output`; `validate_result.py` reads only the case, extraction, and
  result files; `GITHUB_URL.txt` exposes the anonymous public snapshot; the
  package is 22 UTF-8 text files, no binaries/symlinks, no network calls.

## 维护与版本

- Version 1.4.0. Base official score: 176582 = 84.0; 176872 = 84.0; historical
  98965 = 53.6667 and 168253 = 83.6667. Schema-compatible with v1.3.0; changes
  are documentation/example/instruction-level plus the v1.3.0 script baseline.
- The review record lives in each result's `change_log`; the Workbench ledger
  holds submission receipts and local measurements. No token or secret is
  stored in this package.
