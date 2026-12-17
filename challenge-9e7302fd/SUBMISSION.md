# Research Methodology and Statistical Review — v1.1.0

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

This package is `research-methodology-statistical-review` **v1.1.0**, a lean
instruction Skill plus three deterministic stdlib helpers and focused reference
materials. It builds on the register-verified base `98965` (platform score
53.6667 in edition 2026-12) and fixes the concrete extraction and contract gaps
found in that base.

| File | Role |
|-|-|
| `SKILL.md` | Runtime contract, extraction quality gate, five-facet/six-lens review procedure, high-yield checks, output schema, minimal illustrative example |
| `scripts/extract_sources.py` | Faithful stdlib extraction for PDF/DOCX/XLSX/PPTX/ODF/CSV/text with locators and warnings |
| `scripts/build_scaffold.py` | Early contract-complete result scaffold preserving runtime `output_contract` fields |
| `scripts/validate_result.py` | Structural/contract/grounding validator (`--case`, `--extraction`, `--strict-grounding`) |
| `references/review-checklist.md` | Normative categories, evidence requirements, coverage rules |
| `references/severity-rubric.md` | Severity triggers, revision vocabulary, grading examples |
| `references/defect-patterns.md` | High-yield statistical/design/reporting patterns with observable triggers |
| `references/output-contract.md` | Schema and runtime `output_contract` preservation rules |
| `examples/minimal-example.md` | Labeled illustrative input → call → output walkthrough |
| `SUBMISSION.md` | This overview and honest local evidence |

Key improvements over the base:

- **Output contract fidelity:** the scaffold and validator parse both
  `/input/case.json` and `/input/task.md` and union their `output_contract`
  fields (including nested-ish entries such as `findings[].location`), preserve
  arbitrary runtime fields, and reject a missing required field or mismatched
  `case_id` when `--case /input/case.json` is supplied.
- **DOCX:** current text only (insertions included, deleted tracked-change text
  excluded) with warnings, plus footnotes/endnotes/comments with locators. This
  prevents deleted p-values from leaking as XML and exposes footnote test
  specifications (e.g., one-sided vs two-sided).
- **XLSX:** workbook sheet names/order, shared strings, inline strings, booleans,
  cell coordinates, formulas and cached values, with shared-formula children
  translated from their master cell. Formula/cache conflicts are visible
  instead of hidden.
- **PDF:** true `pdftotext -layout` pages, warnings for image-only pages, a
  stdlib page-mapping fallback that does not fabricate page 1, hex-string
  decoding, and an unreliable-text warning; OCR is bounded to 6 pages / 120s
  with skipped-page warnings and recorded honestly.
- **CSV/text:** BOM/UTF-8/UTF-16/GB18030/Big5/cp1252/latin-1 decoding, long-text
  tail preservation with visible truncation (including CSV warnings) instead of
  silent loss.
- **Review content:** explicit non-overflagging rules, within-arm vs between-arm,
  equivalence vs non-significance, multiplicity precision, paired vs independent,
  sensitivity bounds under partial verification, ITT/attrition, subgroup
  interaction, and numeric reconciliation records.

GITHUB_URL.txt points to the public package snapshot:
`https://github.com/xiaoyeqiannian/product-period-5-review-skills/tree/main/challenge-9e7302fd`
(line 1) and `SKILL.md` (line 2). Anonymous HTTP 200 was verified for the tree
page and raw `SKILL.md`/`SUBMISSION.md`. The package has 15 UTF-8 text files
(about 158 KB total; largest file about 56 KB), no binaries, no symlinks,
and no hidden files.

## 好效果

**Honest scope:** the inherited `98965` platform score is 53.6667
(`scoreIsFinal=true`, 2026-11-22, from the prior Work). This v1.1.0 candidate is
a new attempt; its **official score is not yet known** at package time. No
hidden-case answer or synthetic score is claimed as official. Local tests below
are synthetic regression evidence only.

Local A/B evidence (baseline `bases/98965/candidate` vs this candidate),
recorded in the Work-local evidence directory
`research/20261217T144059Z/regression-report.json` with script `regression.py`
and UTC timestamp (this evidence directory is outside the submitted Skill
package; the summary is reproduced here):

- Extraction A/B: **10/10 passed**. Highlights:
  - tracked-change DOCX: candidate returns `TABLE 1 R1: p=0.08` and excludes the
    deleted `p=0.01` plus XML junk; base leaks both;
  - footnote DOCX: candidate exposes `FOOTNOTE 9: one-sided z test (upper tail)`
    / `two-sided z test`; base omits footnotes;
  - GB18030 CSV: candidate returns `是,0.03` / `否,0.03`; base returns
    replacement characters;
  - XLSX shared/inline strings: candidate resolves `Treatment`/`Control` and
    inline labels; base emits shared-string indexes;
  - XLSX sheet order: candidate preserves `Primary`/`Sensitivity` (and reversed
    workbooks) by name; base loses names;
  - XLSX formula/cache: candidate shows
    `D2=0.08 [formula: =MIN(1,B2*C2)]` and a cached-value warning; base shows
    only `0.08`;
  - long text: candidate reads all 60,003 lines including the final
    `Final primary interaction test (two-sided): p=0.81`; base silently stops at
    2,000,000 characters;
  - PDF fallback without `pdftotext`: candidate maps true pages `[1, 2]`; base
    assigns all lines to page 1; with `pdftotext` candidate dedupes blank lines.
- Validator/contract A/B: **9/9 passed**. Candidate accepts valid and
  `ci_falsepos` fixtures, rejects placeholder `case_id`, bad numeric evidence,
  duplicate `finding_id`, missing `output_contract` field, and bad grounding
  under `--strict-grounding`; scaffold preserves `uncertainty`,
  `source_inventory`, and `review-notes`.
- Additional review-fix checks: **9/9 passed** (task.md/case.json contract
  union in scaffold and validator, type-appropriate defaults, shared XLSX
  formula translation, CSV warning retention, PDF hex/gibberish handling, OCR
  budget bounds, and strict source-file requirement).
- End-to-end local run on the synthetic R formula/cache fixture: extractor →
  scaffold → evidence-grounded result → strict validator exited **0**. The
  result records both the cached `0.08` and `=MIN(1,B2*C2)=0.04`, and notes the
  manuscript significance claim is consistent with the formula but not the
  cache.

These are local synthetic checks, not hidden-test results. The expected gain is
in review correctness and reproducibility (actual review content and contract
handling), which the official rubric weights most heavily; the package does not
claim a numerical official improvement before the platform returns one.
