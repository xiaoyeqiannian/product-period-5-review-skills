# Review checklist (normative)

Every review must cover the five facets (`research_design`, `variable_definitions`,
`statistical_methods`, `sample_size_power`, `results_reporting`) and the six
lenses (`fact_check`, `citation_support`, `method_design`,
`statistical_reporting`, `argument_chain`, `academic_norms`), plus any runtime
facets/lenses declared in `case.json`/`task.md`. A facet or lens with no usable
evidence is `not_checkable`, never silently `checked`. Read `/app/output/contract.json`
for required nested fields, finding fields, allowed vocabularies, output language
and required review areas; map each runtime facet/area to a finding or a
documented coverage/`not_checked` entry.

## Finding categories

| Category | Meaning | Typical severity |
|-|-|-|
| `error` | Supplied text/data contradicts a checkable rule or its own reported values | major/critical (minor if localized) |
| `insufficient_evidence` | Required detail is missing or extraction is incomplete; correctness cannot be established | major/minor/unassessable |
| `reporting_or_norm` | Transparency, reproducibility, or reporting-standard gap | minor/suggestion |
| `recommendation` | Improvement with no demonstrated defect | suggestion |
| `confirmed_ok` | Checked and no issue found; use sparingly to document coverage | suggestion |

## Evidence requirements per finding

Every finding must have a unique `finding_id` and include:

- `facet`, `lens`, `category`, `severity`, `status`
- `location`: human-readable locator (`page 2`, `Methods > Statistical analysis`,
  `Table 1 row 2`, `footnote 9`, `Analysis!D2`, `SLIDE 4`)
- `evidence`: `{source_file, excerpt, evidence_status}`; use a short verbatim
  excerpt (whitespace-normalized, no structural prefixes) or
  `evidence_status: "unavailable"` with the reason
- `judgment`: what is wrong or unestablished, without overclaiming
- `impact`: consequence for interpretation/reproduction
- `revision_action`: concrete wording, analysis, or reporting change
- `verification`: calculation/reconciliation a third party can repeat, including
  operands, formula, result, and tolerance for numeric claims
- `confidence`: `high`, `medium`, or `low`

## Six-category checklist

| # | Category | Required evidence | Typical finding |
|-|-|-|-|
| 1 | Factual consistency | the two conflicting statements/data points, both located | `fact_check`, `error` |
| 2 | Citation support | citing sentence and, when supplied, cited passage | `citation_support`; not supplied = `not_checkable` |
| 3 | Evidence sufficiency | claim sentence + what the result/table actually shows | `insufficient_evidence` |
| 4 | Method design | objective sentence + method/analysis sentence | `method_design` |
| 5 | Reported statistics | prose claim + table/figure/formula/estimate | `statistical_reporting`, arithmetic shown |
| 6 | Reasoning chain / section transitions | premise locator + conclusion locator | `argument_chain`, `academic_norms` |

## Coverage rules

- `checked`: the relevant source text/tables were read and a judgment was made.
- `partial`: some material was read but not all, or extraction warned of OCR,
  truncation, missing pages, or unreadable parts.
- `not_checkable`: the required input is absent or unreadable; list what is
  needed in `not_checked`.
- `report.status` is `complete` when all supplied files and required facets
  were actually inspected (even if some findings are `insufficient_evidence` or
  `not_checkable`); use `partial` when a file/facet is unavailable, unreadable,
  truncated, or not inspected, and `blocked` only when no meaningful review is
  possible.
- Summary counts must equal the findings by severity; do not count suggestions
  in `unassessable_count`.

## Numeric grounding

- Quote reported operands before recomputing; state tolerance and rounding.
- Never infer a p-value from a rounded test statistic without the test
  distribution and degrees of freedom.
- When the reported precision cannot resolve a threshold decision, mark the
  finding `needs_review`/`not_checkable` with the possible range.
- Do not label a recommendation as a defect; do not label an acknowledged
  limitation as an error.
