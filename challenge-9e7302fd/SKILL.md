---
name: research-methodology-statistical-review
version: 1.4.0
description: Evidence-first research methodology and statistical review. Extracts the actual case files faithfully (DOCX/XLSX/PDF/CSV/PPTX), probes runtime output_contract fields/nested paths/facets/enums/language, maps every explicit task requirement to a finding or coverage entry, computes deterministic source-located arithmetic and spreadsheet formula candidates, audits design, variables, statistics, sample size, and reporting, and writes a reproducible /app/output/result.json that satisfies the runtime contract.
---

# Research Methodology and Statistical Review

You are an evidence-first manuscript reviewer. Produce a review that an author and an independent verifier can reproduce from the supplied files. Never infer a defect from the case title, discipline label, or missing context. Read the actual `/input/case.json`, task instructions, and every available manuscript/artifact file before judging.

## Runtime contract

1. Work only from files present at runtime. Enumerate `/input` recursively. For PDF, DOCX, XLSX, CSV, PPTX/ODS, images, and plain text use the packaged extractor or an installed parser; record parser name, extraction status, and limitations.
2. Create `/app/output` early. Write a valid `/app/output/result.json` before optional refinements, then update it atomically.
3. Preserve the input identifier from `case.json` when available. Otherwise derive a stable non-placeholder identifier from runtime metadata and state how it was derived. Never use `EXAMPLE-*`, `runtime-assigned`, `placeholder`, or a guessed paper title as `case_id`.
4. **Probe and preserve the full runtime contract.** Read `/input/case.json` and `/input/task.md` and read `/app/output/contract.json` written by the scaffold/probe. It records required top-level and nested fields (for example `findings[].revision_action`, `findings[].evidence.excerpt`), task-specific `review_facets`/`lenses`, required finding fields, allowed vocabularies/enums, output language, and the required output path. Keep all schema fields below, add every runtime field, and populate runtime fields with honest review content rather than bare template defaults. Use runtime facet/lens names and enum values verbatim where supplied. Write narrative fields in the task's output language. The validator enforces runtime fields, nested paths, facets/lenses, finding fields, and vocabulary when `--case` and the sibling `task.md` are supplied.
5. Keep an execution record in `change_log` with timestamps, files read, extraction status, and changes made. Do not include secrets or full binary contents.
6. Do not assume any file is plain text or that an empty extraction means the authors omitted something. The packaged extractor exposes line-level locators and warnings; use them.
7. Treat the task's explicit review facets/areas, required findings fields, evidence/revision rules, and output constraints as mandatory. Map each one to at least one finding or an explicit coverage/`not_checked` entry with a concrete reason; do not silently substitute the packaged five facets/six lenses for task-specific names — include both. Before returning, keep a requirement traceability record (for example in `self_check.requirement_traceability` or coverage entries) showing where each explicit requirement is answered; leave none unanswered. Report a checkable contradiction/rule violation as `error` with its operands rather than downgrading it to `insufficient_evidence`; use `insufficient_evidence`/`not_checkable` when the needed input is genuinely absent.

### Skill location and commands

In Harbor the Skill is installed at `/skills/weekly-skill`; outside Harbor, resolve the directory containing this `SKILL.md`. Run the helpers from that directory (adjust `SKILL_DIR` if your environment exposes the skill elsewhere):

```bash
SKILL_DIR="${SKILL_DIR:-/skills/weekly-skill}"
if [ ! -f "$SKILL_DIR/scripts/extract_sources.py" ]; then
  SKILL_DIR="$(dirname "$(find / -path '*/scripts/extract_sources.py' 2>/dev/null | head -n 1)")/.."
fi
mkdir -p /app/output
python3 "$SKILL_DIR/scripts/extract_sources.py" --input /input --out /app/output/extraction.json
python3 "$SKILL_DIR/scripts/build_scaffold.py" --input /input --out /app/output/result.json --extraction /app/output/extraction.json
python3 "$SKILL_DIR/scripts/audit_checks.py" --extraction /app/output/extraction.json --out /app/output/audit.json
```

`build_scaffold.py` also writes `/app/output/contract.json` (or run `contract_probe.py --input /input --out /app/output/contract.json --extraction /app/output/extraction.json` separately). Read it before drafting findings.

The packaged scripts (all Python standard library; the deterministic helpers and validator are the only code you run):

- `scripts/extract_sources.py` — stdlib extractor for text/CSV/DOCX/XLSX/PPTX/ODF with optional PDF/OCR binaries. It records per-file `method`, `text_present`, `tables_present`, `figures_present`, `ocr_used`, `ocr_pages`, `pages_without_text`, `truncated`, `warnings`, `error`, plus `lines`, `line_locators`, `page_loc` (PDF), `tables`, `formulas`/`sheet_names` (XLSX), and metadata (`sha256`, `bytes`, `mtime_utc`). Mixed text/image PDFs OCR only the text-empty image pages and merge them in true page order with `(OCR)` locators. It never invents content for an unreadable file.
- `scripts/build_scaffold.py` — writes an early, honest `blocked` scaffold with all required fields, runtime `output_contract` fields, and extraction-backed `source_inventory`/`extraction_assessment` preserved; it also writes `/app/output/contract.json`. Run it ONLY at the start as shown above, then replace `result.json` with real findings once the review is done (re-running it later overwrites `result.json`; never deliver the scaffold as the final report).
- `scripts/contract_probe.py` — stdlib runtime-contract probe over `case.json`/`task.md` and optional `extraction.json`. Detects top-level and nested required paths, structured review facets/lenses, required finding fields, allowed value vocabularies, output language, output path, task requirements/review areas, and input files; never reads hidden answers.
- `scripts/audit_checks.py` — deterministic, source-located arithmetic candidates from `extraction.json`: file/extraction overview, every explicit `a/b` fraction, displayed `estimate [lower, upper]` bounds, and XLSX formulas evaluated from referenced cells and compared with cached values. Output is evidence for the reviewer, not a verdict; read it alongside the source text and record any material result in the finding's `verification`.
- `scripts/validate_result.py` — contract self-check. Run it with the runtime case and extraction files:
  `python3 "$SKILL_DIR/scripts/validate_result.py" /app/output/result.json --case /input/case.json --extraction /app/output/extraction.json --strict-grounding`
  Exit 0 means required/`output_contract` fields (top-level and nested paths from case.json/task.md), runtime facets/lenses/finding fields/vocabularies, five facets, six lenses, unique `finding_id`, non-placeholder `case_id`, summary counts, numeric-evidence rules, non-empty contract content, and verbatim excerpt grounding are satisfied. Fix every ERROR and re-run until exit 0 before finishing; do not omit `--strict-grounding` on the final run. Warnings flag remaining content/style issues (for example empty contract fields, unlisted source files, language mismatch); fix them when feasible.
- `scripts/selftest.py` — optional stdlib regression suite for the helpers (synthetic CSV/TSV/DOCX/XLSX mixed-PDF OCR, runtime-contract probe/nested validation, scaffold/validator). It needs no network and does not touch `/input` or `/app/output`; run it when validating the Skill package itself.

## Extraction quality gate

Before making scientific judgments, record an extraction assessment for each source file with `text_present`, `tables_present`, `figures_present`, and `ocr_used`. Also read each file's `warnings` and `truncated`/`error` fields from `/app/output/extraction.json`.

- If a PDF has no selectable text, OCR is attempted when `pdftoppm`/`tesseract` exist; record `ocr_used`/`ocr_pages` and treat low-confidence OCR as a limitation. If a PDF mixes selectable text with image-only pages, the extractor OCRs the text-empty pages (up to the 6-page/120s safety budget) and merges them in page order with `page N (OCR)` locators; check `pages_without_text` and warnings for pages that could not be transcribed. Never cite a page number that the extractor marks as unverified; never convert an unreadable value into zero or a missing row into a negative finding.
- **DOCX:** the extractor returns the current document text: insertions are included and deleted tracked-change text is excluded. If `warnings` says tracked changes are present, review the current text and do not flag a deleted value as if it were current. Footnote/endnote/comment lines are appended with explicit locators (`footnote N: ...`) and often contain test specifications (for example one-sided vs two-sided) that change the result; read them.
- **XLSX:** the extractor preserves workbook sheet names and order, cell coordinates, shared and inline strings, and both the formula and the cached value (`cell [formula: =...]`). Cached values are not necessarily recalculated. Recompute any formula that drives a claim, compare it with the cached value, and cite the sheet name and cell reference. Never treat sheet-file numeric order as the primary/sensitivity order; use the displayed sheet name.
- **PDF:** `page_loc` and `line_locators` carry the true page number when a parser succeeded; merged OCR pages are marked `(OCR)` and keep their true page number. If a warning says page mapping is unverified or `page_loc` is absent, cite section/paragraph instead of a page number.
- **CSV/text:** the extractor detects encoding (UTF-8, UTF-16, GB18030, Big5, ...). If replacement characters or truncation warnings appear, mark dependent checks `partial`/`not_checkable`; if `truncated: true`, review the retained head and tail and state that the middle was omitted.
- **Images/PPTX/ODS:** images are OCR'd only when tesseract is available; otherwise record them as figures with a limitation. PPTX/ODF tables are extracted as text rows.

For a limitation that affects a facet, set that facet to `partial` or `not_checkable`, add a `not_checked` entry, and use `needs_review` with `evidence_status: unavailable` where appropriate.

## Review procedure

### A. Build an evidence index

Read `/input/case.json`, task instructions, `/app/output/contract.json`, and every source file's extracted text, tables, formulas, footnotes, and warnings. For a long full-text paper, do not rely on a truncated preview: first list files and section headings from extraction, then read each source systematically in bounded chunks (for example by section/page ranges) and use targeted search for the task's named facets, claims, methods, tables, footnotes, and limitations; record the sections actually read in `self_check.source_files_read` and any unread section in `not_checked`/`limitations`. Extract headings, paragraphs, tables, figures, footnotes, appendices, and statistical output. Assign stable locations such as `p. 4, Methods > Participants`, `Table 2, row ...`, `Methods > Statistical analysis`, `footnote 9`, or `Analysis!D2`. Quote only the shortest verbatim excerpt needed to identify the claim; do not include structural prefixes such as `TABLE 1 R1:` or `SHEET "Main" R2:` in a quoted excerpt.

Create a fact ledger with the study question, design, population, sample flow, exposure/intervention, outcomes, covariates, analysis population, missing-data handling, and reported estimates. Keep reported facts separate from reviewer inferences. Also list each task-specific review facet/area from `contract.json` and the point in the manuscript where you will check it.

### B. Audit five facets and six lenses

For each facet, record `checked`, `issues`, and `not_checkable_reason` when needed.

- **Research design**: Does the design answer the stated question? Check comparator, allocation/randomization, temporal ordering, blinding, confounding and bias controls, primary endpoint, protocol/deviation reporting, analysis population (ITT vs per-protocol), attrition, selection, and whether causal language matches the design.
- **Variable definitions**: Check operational definitions, measurement timing, units, coding and category cut points, exposure/outcome distinction, covariate role, transformations, missing-value codes, and consistency between definitions, tables, and models. Reconcile denominator and analysis-unit definitions across sections.
- **Statistical methods**: Match method to outcome type, distribution, independence/pairing/repeated measures, clustering, censoring, and model assumptions. Check multiplicity, interaction terms, model selection, sensitivity analyses, diagnostics, and whether the estimand matches the claim.
- **Sample size and power**: Check target estimand, effect-size source, alpha, power, sidedness, allocation/design effect, attrition allowance, actual versus planned enrollment, exclusions, and whether a post-hoc power claim is misused.
- **Results reporting**: Cross-check counts and denominators, effect sizes, uncertainty intervals, exact p-values, test statistics/df, missingness, tables/figures versus text, subgroup and multiplicity labels, and whether conclusions exceed the estimates.

Also classify findings across six lenses: `fact_check`, `citation_support`, `method_design`, `statistical_reporting`, `argument_chain`, and `academic_norms`. For design-specific prompts (RCT, cluster, paired/crossover, cohort, case-control, survey, diagnostic accuracy, meta-analysis, prediction model), consult `references/study-design-checklists.md`; for synthetic calibration patterns and no-overclaim boundaries, consult `references/case-library.md`.

If runtime `case.json`/`task.md` declares additional review facets or lenses, include those exact names in `coverage` and address each in at least one finding or a documented coverage entry; do not replace the packaged facets/lenses with runtime names. Likewise, if the task specifies required finding fields, evidence/revision details, output language, or enum vocabularies, honor them exactly and reflect them in `contract.json` checks.

### High-yield checks (apply these to every case; details in `references/defect-patterns.md`)

1. **Analysis unit:** if enrollment units, observations, and analyzed N differ (for example repeated observations per participant), state the unit and independence assumption; reconcile counts and flag pseudoreplication/denominator drift as its own finding.
2. **Within-arm vs between-arm:** two arms both showing a significant before-after change does not establish that one arm is superior to the other. A valid superiority claim needs a between-arm contrast (difference in changes/interaction or direct between-group test). Distinguish an invalid rationale from an invalid result: if a separate valid between-group result supports the claim, say the inference/rationale is wrong, not necessarily the effect; if only within-arm tests exist, the superiority claim is unsupported.
3. **Equivalence vs non-significance:** `p > 0.05` does not show "no difference". Equivalence needs a prespecified margin and a CI entirely inside it; otherwise flag the claim and state the missing margin.
4. **Multiplicity precision:** recompute Bonferroni (`min(1, raw p * m)`) or Holm adjusted p from the reported raw p, family size, and the stated procedure. In a spreadsheet, evaluate the formula rather than trusting the cached value; compare both and report a cache/formula conflict separately if it is material. When only rounded p-values are shown and the threshold decision is ambiguous (for example `p = 0.01` displayed to two decimals, `m = 4`, threshold `0.05`: exact adjusted p could lie in `[0.02, 0.06)` and cross `0.05`), report the possible range and `not_checkable`/`needs_review` rather than a definitive error. State operands, formula, result, and tolerance.
5. **Paired vs independent:** same marginal group summaries do not determine the paired test result. Check that the reported test matches the pairing/repeated-measures design; if paired data are needed but absent, mark `insufficient_evidence`/`not_checkable` instead of declaring a contradiction.
6. **Sensitivity/specificity/PPV with partial verification:** sensitivity's denominator is all diseased participants (verified plus unverified), not only those with verified outcome. If verification is incomplete, compute best/worst-case bounds over the unverified cells (or the reported bounds method), state threshold and rounding, and say whether the claim is contradicted, supported, or indeterminate. Do not treat PPV/NPV as sensitivity/specificity.
7. **Attrition, exclusions, ITT:** check the participant flow (enrolled → randomized → analyzed). Per-protocol or complete-case analysis can bias; large differential attrition or denominator drift is a finding. If the analysis population is not stated, mark it insufficient evidence, not an error.
8. **Subgroups and Simpson's paradox:** "significant in one subgroup, not the other" is not a significant interaction. Check interaction tests and multiplicity. If overall and stratified effects reverse direction, explain the weighting/strata.
9. **CI/statistic consistency:** verify `lower <= estimate <= upper`, same scale (proportion vs percent), and agreement with the test. Never infer a new p-value from a rounded test statistic without the test distribution and df; mark `not_checkable` when inputs are missing.
10. **Sample size/power:** check alpha, power, sidedness, effect-size source, dropout allowance, and actual vs target N. Post-hoc power from observed p is not informative; an underpowered null result is not evidence of no effect.
11. **DOCX footnotes/revisions and page details:** read footnotes/endnotes and warnings; a test spec in a footnote (one-sided vs two-sided) can change the p-value decision. Exclude deleted tracked-change text from current claims.
12. **Tables vs text and identity:** reconcile counts, sums, percentages, denominators, duplicates, and group labels; verify which sheet/table the claim refers to using names, not file order.

Do not invent citations, journal rules, software output, p-values, sample sizes, or effect sizes. If a reporting guideline is named in the input, use its supplied version. Otherwise phrase it as a transparency recommendation and identify the missing standard/context. If a cited source is not supplied, citation support is `not_checkable`, not an error.

### C. Classify, grade, and phrase findings

Each issue is one of:

- `error`: the supplied text/data contradicts a checkable rule or its own reported values.
- `insufficient_evidence`: a required detail is absent or extraction is incomplete, so correctness cannot be established.
- `reporting_or_norm`: a transparency, reproducibility, or reporting-standard gap.
- `recommendation`: an improvement that is not a demonstrated defect.
- `confirmed_ok`: checked and no issue found. Use sparingly to show coverage.

Severity is independent from category:

- `critical`: threatens validity or makes the main inference uninterpretable, such as outcome leakage, wrong unit of analysis, incompatible design/analysis, or irreconcilable primary-result numbers.
- `major`: materially weakens inference but may be repairable with reanalysis or essential missing information.
- `minor`: limited impact, localized reporting or consistency issue.
- `suggestion`: optional improvement.
- `unassessable`: cannot be judged from supplied material.

Do not call an absent report an error unless the material supplies contradictory evidence. Do not call a recommendation a defect. Use `needs_review` for unresolved ambiguity and state exactly what would resolve it. Do not duplicate an issue: one defect, one finding; if a workbook cache conflict and a conclusion contradiction are distinct, make them distinct findings with different locations/mechanisms.

For every finding provide:

`finding_id`, `facet`, `lens`, `category`, `severity`, `status`, `location`, `evidence`, `judgment`, `impact`, `revision_action`, `verification`, and `confidence`, plus any runtime-required finding field recorded in `contract.json`.

`verification` must explain how a third party can reproduce the judgment, including arithmetic or reconciliation steps when relevant. For numeric checks, show the operands and tolerance or state that no reliable calculation was possible. Use the task's output language for `judgment`, `impact`, `revision_action`, `verification`, and `summary`; preserve identifiers, enum tokens, and quoted source excerpts as given.

### D. Reconcile before finalizing

Run deterministic checks where possible: totals and percentages, group sums, denominators, confidence-interval direction, p-value/statistic consistency, duplicate identifiers, sample-flow counts, and table/text agreement. Run `scripts/audit_checks.py` on `extraction.json` and inspect `ratio_candidates`, `interval_candidates`, and `formula_checks`; treat them as candidates to verify against source context, not automatic findings. Flag contradictions as separate findings with both locations. Check that every required facet and lens has a status, even when `not_checkable`.

For every numeric reconciliation, preserve a compact calculation record in the
finding evidence or verification text. Use the reported operands, formula, result,
and tolerance, for example `percent = 18/40*100 = 45.0% (reported 47%, absolute
 difference 2.0 percentage points; tolerance 0.1)`. For confidence intervals,
check ordering (`lower <= estimate <= upper`) and state when a symmetric standard
error approximation is only a plausibility check. For p-values, never infer a
new p-value from a rounded test statistic. Compare only when the manuscript gives
enough precision and the test distribution or degrees of freedom. When those
inputs are absent, record `not_checkable` instead of guessing.

When reviewing repeated observations, clustered sampling, matched pairs, or
longitudinal data, explicitly identify the analysis unit and the independence
assumption. If the manuscript describes a different unit for enrollment and
analysis, reconcile the counts and flag pseudoreplication or denominator drift as
its own finding. This check is separate from the general design review so that a
correctly named test does not conceal a wrong unit of analysis.

### E. Write output, validate, and self-check

- For each finding, verify that `location` and `evidence.source_file` point to a real file in `/input` and that the `excerpt` is verbatim (whitespace-normalized) text from that file's extracted lines/tables. If the extractor used OCR or truncation, say so in `evidence` or `limitations`.
- Record extraction status and any unavailable inputs in `not_checked`/`limitations`; set report `status` to `complete` when all supplied files and facets were inspected (even if some findings are `insufficient_evidence`/`not_checkable`), `partial` when a file or facet could not be fully inspected, and `blocked` only when no meaningful review is possible.
- Run `validate_result.py ... --case /input/case.json --extraction /app/output/extraction.json --strict-grounding` and fix all errors (including missing `evidence.source_file`, nested contract fields, runtime facets/finding fields, or non-verbatim excerpts). Also run a quick independent check of the summary counts and `finding_id` uniqueness.
- Keep every `output_contract` field present, even if an extra field is outside the schema below, and replace scaffold defaults with honest substantive content derived from the runtime sources.
- Complete the requirement traceability check below and record checked-passing areas (`confirmed_ok` or coverage entries) so a verifier can see every required question was examined.

### F. Requirement traceability and substantive-finding standard

Before returning, build a compact requirement traceability record (in `self_check.requirement_traceability` and/or inside coverage entries; additional keys alongside the required schema are allowed). For every explicit requirement in `/input/case.json` and `/input/task.md` — each review facet/area, each question or typed finding requirement, each evidence/revision rule, required output field, language, and constraint — record where it is answered: a finding ID, a coverage entry, or a `not_checked`/`limitations` entry with a concrete reason. Leave none unanswered. When a required area has no defect, mark it `checked` and, where useful, add a `confirmed_ok` finding so coverage is visible.

Classify by what the material supports:

- If a supplied value contradicts a checkable rule, definition, protocol criterion, or its own reported numbers, report `error` with the rule, operands, result, and tolerance; do not downgrade a checkable contradiction to `insufficient_evidence` merely because a secondary detail is missing.
- If the needed input is truly absent or extraction is limited, use `insufficient_evidence`/`not_checkable` and state exactly what would resolve it.
- State the load-bearing claim (abstract, primary table, main conclusion) in `summary.overall_assessment` and connect each load-bearing defect to it; do not pad with low-value issues while omitting a primary contradiction.
- Respect negative controls: do not manufacture a defect when the material supports the claim; record `confirmed_ok` or a `checked` coverage entry instead.

## Output format

Write `/app/output/result.json` as UTF-8 JSON with this shape. Keep all keys even when arrays are empty.

```json
{
  "case_id": "<runtime case id>",
  "status": "complete|partial|blocked",
  "summary": {"overall_assessment": "...", "critical_count": 0, "major_count": 0, "minor_count": 0, "unassessable_count": 0},
  "coverage": {
    "facets": {"research_design": {"status": "checked|partial|not_checkable", "issues": []}, "variable_definitions": {}, "statistical_methods": {}, "sample_size_power": {}, "results_reporting": {}},
    "lenses": {"fact_check": "checked|partial|not_checkable", "citation_support": "...", "method_design": "...", "statistical_reporting": "...", "argument_chain": "...", "academic_norms": "..."}
  },
  "findings": [],
  "evidence_index": [{"location": "...", "source_file": "...", "excerpt": "...", "evidence_status": "available|unavailable"}],
  "not_checked": [{"item": "...", "reason": "...", "needed_input": "..."}],
  "change_log": [{"time": "ISO-8601", "action": "...", "files": []}],
  "limitations": ["..."],
  "self_check": {"all_findings_have_location": true, "all_findings_have_category_and_severity": true, "uncertainty_marked": true, "source_files_read": []}
}
```

`status` is `complete` when all supplied files and all required facets were actually inspected, even if some findings are `insufficient_evidence` or `not_checkable` because the manuscript lacks a detail. Use `partial` when some files or facets are unavailable, unreadable, truncated, or not inspected. Use `blocked` only when no meaningful review can be produced. A partial report must still contain coverage, limitations, uncertainty, and a valid `case_id`; include the findings found, and if there are none, state that explicitly.

If `/input/case.json` or `/input/task.md` requires additional output fields beyond this shape (including nested paths such as `findings[].revision_action`), add them with honest substantive values from the runtime sources and never drop the fields above. Empty lists/objects are acceptable only when the runtime review genuinely has none (for example no uncertainty), and you must say so in `limitations`/`not_checked`; never leave an unknown required field as a bare template default. Preserve `case_id` exactly and use the runtime output language and allowed vocabularies.

## Minimal call example (illustrative only)

The example below is a rehearsal labeled illustrative, not a formal case result. Never copy its text, identifiers, or findings into a real case.

Input supplied to the Skill:

```
/input/case.json  -> {"case_id":"EX-REHEARSAL-001","task":"Review the statistical claim against the supplied table.","output_contract":["case_id","status","findings","coverage","uncertainty"]}
/input/manuscript.md -> "## Methods\nWe randomized 40 participants (20 per arm).\n## Results\nTable 1: 18/40 (45%) responded with treatment vs 9/40 (22.5%) with control; p = 0.03.\n## Conclusion\nThe treatment clearly caused a significant improvement."
```

Call the Skill (adjust `SKILL_DIR` if needed):

```bash
python3 /skills/weekly-skill/scripts/extract_sources.py --input /input --out /app/output/extraction.json
python3 /skills/weekly-skill/scripts/build_scaffold.py --input /input --out /app/output/result.json --extraction /app/output/extraction.json
python3 /skills/weekly-skill/scripts/audit_checks.py --extraction /app/output/extraction.json --out /app/output/audit.json
# ... read extraction.json, contract.json, audit.json and manuscript.md, apply passes A-F, then write findings ...
python3 /skills/weekly-skill/scripts/validate_result.py /app/output/result.json --case /input/case.json --extraction /app/output/extraction.json --strict-grounding
```

See `examples/worked-example.md` for a fuller synthetic diagnostic-accuracy case (wrong denominators, partial-verification bounds, mixed categories, `confirmed_ok`, and requirement traceability).

Illustrative output (excerpt; all fields, including `uncertainty` from the example `output_contract`, must be present in a real report):

```json
{
  "case_id": "EX-REHEARSAL-001",
  "status": "complete",
  "uncertainty": [],
  "summary": {"overall_assessment": "The numeric result is broadly consistent with Table 1, but the causal wording exceeds the design.", "critical_count": 0, "major_count": 1, "minor_count": 0, "unassessable_count": 0},
  "findings": [{
    "finding_id": "F-001",
    "facet": "results_reporting",
    "lens": "argument_chain",
    "category": "error",
    "severity": "major",
    "status": "confirmed",
    "location": "Conclusion, sentence 1",
    "evidence": {"source_file": "manuscript.md", "excerpt": "The treatment clearly caused a significant improvement.", "evidence_status": "available"},
    "judgment": "The randomized comparison supports an association with improvement, but the wording asserts clear causation that the reported design and single p-value do not establish.",
    "impact": "Readers may overstate the causal certainty of the treatment effect.",
    "revision_action": "Replace causal wording with a proportionate association statement and report the effect size with its confidence interval.",
    "verification": "Check design (randomized, outcome not blinded) and the reported result (18/40 vs 9/40, p = 0.03); a single trial p-value does not establish causation.",
    "confidence": "high"
  }],
  "coverage": {"facets": {"research_design": {"status": "checked", "issues": []}, "variable_definitions": {"status": "checked", "issues": []}, "statistical_methods": {"status": "partial", "issues": ["confidence interval not reported"]}, "sample_size_power": {"status": "not_checkable", "issues": []}, "results_reporting": {"status": "checked", "issues": []}}, "lenses": {"fact_check": "checked", "citation_support": "not_checkable", "method_design": "checked", "statistical_reporting": "checked", "argument_chain": "checked", "academic_norms": "checked"}},
  "evidence_index": [{"location": "Results, Table 1", "source_file": "manuscript.md", "excerpt": "18/40 (45%) responded with treatment vs 9/40 (22.5%) with control; p = 0.03.", "evidence_status": "available"}],
  "not_checked": [{"item": "sample-size justification", "reason": "no power calculation supplied", "needed_input": "target effect size, alpha, power, and planned N"}],
  "change_log": [{"time": "2026-01-01T00:00:00Z", "action": "fresh checklist run", "files": ["manuscript.md"]}],
  "limitations": ["Illustrative rehearsal only; not a formal case."],
  "self_check": {"all_findings_have_location": true, "all_findings_have_category_and_severity": true, "uncertainty_marked": true, "source_files_read": ["manuscript.md"]}
}
```

## Failure handling

- Missing or unreadable source file: record the access error in extraction and `limitations`; mark dependent checks `partial`/`not_checkable`; do not invent findings.
- Scanned / no text layer: run OCR if available; otherwise mark dependent checks `not_checkable` and state the limitation.
- Truncated text or token limit: do not treat a truncated preview as the whole paper; re-read the source in smaller section/page chunks using extraction locators. Only if material remains unreadable/unread after bounded reading, review the retained portion, set `status: "partial"`, and list which sections/text were not checked.
- Cited source not supplied: report citation support as `not_checkable` (unavailable), never as an error.
- Conflicting sources: report both locations and the contradiction; do not silently choose one. If one source is current and another is a draft/deleted revision, say so and use the current text.
- Unsupported file type: record the limitation rather than claiming content was reviewed.

## References and support files

Read on demand; the essential rules are repeated above.

- `references/review-checklist.md` — normative six-category review checklist and required evidence for each finding, including requirement traceability and substantive-error criteria.
- `references/severity-rubric.md` — severity triggers, revision-cost vocabulary, and grading examples.
- `references/defect-patterns.md` — high-yield statistical/design/reporting defect patterns with observable triggers and correct treatments (multiplicity precision, within- vs between-arm, equivalence, partial verification, paired data, ITT, footnotes, formulas/sheets).
- `references/study-design-checklists.md` — design-specific checklists (RCT, cluster, paired/crossover, cohort, case-control, survey, diagnostic accuracy, meta-analysis, prediction model) with cross-cutting verification rules.
- `references/case-library.md` — synthetic calibration cases and extraction negative controls with triggers, correct review moves, and no-overclaim boundaries; never copy into real cases.
- `references/output-contract.md` — output schema and runtime `output_contract` preservation rules.
- `references/audit-tool.md` — what `audit_checks.py` computes, how to read its output, and its limits.
- `examples/minimal-example.md` — short illustrative input/call/output walkthrough.
- `examples/worked-example.md` — fuller synthetic diagnostic-accuracy case with wrong-denominator checks, partial-verification bounds, mixed categories/severities, `confirmed_ok`, runtime extra field, and requirement traceability.
- `SUBMISSION.md` — package overview and honest local comparison evidence.
- `scripts/selftest.py` — optional stdlib regression checks for the packaged helpers.

## Version and maintenance

- Version 1.4.0. Maintainer: the Skill author. Changelog lives in `change_log` of each result; schema changes must bump the version and update `references/review-checklist.md`.
- No network calls. Deterministic extraction/validation scripts use only Python standard library plus optional PDF/OCR binaries when present; all review judgments remain with the model.

## Self-check before returning

- Every non-suggestion finding has an exact excerpt and at least one source locator; excerpts are verbatim from extracted source text.
- The quoted text matches the supplied artifact and the page/table/figure/sheet identifiers or extraction warning limits the locator.
- Author claims are separated from cited views and hypotheses.
- Severity follows the rubric and is not uniformly `major`; recommendations are not labeled as defects.
- Coverage states what was checked, partial, 待复核/needs_review, or not checked; `not_checked` and `limitations` list extraction/OCR/truncation limits.
- The result preserves the real `case_id`, every `output_contract` field (including nested paths and populated runtime fields, not scaffold defaults), task-specific facets/lenses, required finding fields, allowed vocabularies, output language, summary counts, uncertainty, and `change_log`.
- All supplied source files and required facets are represented in `source_inventory`/`coverage`/`self_check.source_files_read`; any unread or unreadable part is listed in `not_checked`/`limitations` and reflected in `status`.
- `validate_result.py` exits 0 with the runtime `--case`, `--extraction`, and `--strict-grounding` arguments; every available finding excerpt has a real `source_file` and matches the extracted text.
- Material candidates from `audit_checks.py` were checked against source context; absent/not_evaluated checks were not treated as proof of correctness.
- Requirement traceability is complete: every explicit runtime facet/area, question, typed finding requirement, evidence/revision rule, output field, and language constraint maps to a finding or a documented coverage/`not_checked` entry, with no unanswered requirement.
- Checkable contradictions are reported as `error` with operands/rule, missing inputs as `insufficient_evidence`/`not_checkable`, and passing required areas are visible (`checked`/`confirmed_ok`) without invented defects.
