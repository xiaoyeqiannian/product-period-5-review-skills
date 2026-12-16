# Output schema and contract rules

The runtime `case.json` may define an `output_contract`. **Every field it names must
appear in `result.json` at top level** with the same spelling. Never rename, drop, or
re-scope a contract field. Add this Skill's standard fields alongside it.

## Top-level result fields

| Field | Type | Required | Rules |
|-|-|-|-|
| `case_id` | string | yes | Real identifier from `/input/case.json`. Never `EXAMPLE-*`, `TBD`, `runtime-assigned`, `unknown`. |
| `status` | string | yes | `pass` \| `issues_found` \| `needs_review` \| `failed`. `pass` only if every category is checked clear or explicitly not applicable, with none marked `not_run`. |
| `findings` | array | yes | One object per issue; empty list is valid only with `status=pass`. |
| `evidence_ledger` | array | yes | `[{locator, excerpt, file}]`; may be the index of the full `evidence_ledger.json`. |
| `sources_checked` | array | yes | `[{file, status, type, version, reliability}]`. |
| `category_summary` | object | yes | All seven category keys, each `checked_clear` \| `issues_found` \| `not_applicable` \| `not_run`. |
| `uncertainties` | array | yes | `[{kind, detail, recovery}]` for every unverifiable item. |
| `change_log` | array | yes | `[{at, action, ...}]`, ISO-8601 UTC. |
| `limits` | string | yes | Explicit scope of what this run could not cover. Empty means "nothing missed" and must be true. |

## Finding object

| Field | Type | Rules |
|-|-|-|
| `finding_id` | string | Stable within the result, e.g. `F-001`; unique. |
| `category` | enum | `fact_verification`, `citation_support`, `source_reliability`, `evidence_location`, `methods_statistics`, `reasoning_chain`, `academic_norms`. |
| `severity` | enum | `critical` (invalidates a conclusion or is a serious norm breach), `major` (materially weakens support), `minor` (local imprecision), `advisory` (improvement only). |
| `status` | enum | `confirmed` (directly observed), `likely` (strong inference, say why), `needs_review` (cannot verify from input), `not_found` (checked and absent). |
| `location` | string | Locator into the ledger, e.g. `paper.pdf#p7`, `notes.txt#L22-L30`, `table1.csv#row14`. Required for confirmed/likely. |
| `excerpt` | string | Verbatim, ≤ 300 chars; must appear at `location`. |
| `citation_or_source` | string | The cited reference / source identity, or empty for non-citation findings. |
| `judgement` | string | What is wrong and why, in one or two sentences. |
| `evidence` | string | How the judgement was reached (compared dimensions, competing values, missing control). |
| `revision` | string | Concrete, actionable fix, or `withdraw claim` / `add citation` / `report limitation`. |
| `support_class` | enum | Citation-support findings only: `fully_supported`, `partially_supported`, `unsupported`, `indeterminate`. |
| `support_dimensions` | array | Citation-support findings only: one or more of `population_sample`, `design`, `intervention_exposure`, `outcome`, `time_frame`, `certainty_quantification`. |

## Type and honesty rules

- A field's value type must match what the case contract implies (list stays a list).
- Numbers reported by a finding must be copied exactly from the text, with both
  competing locations given; never recompute silently.
- `status=needs_review` items must carry a `recovery` entry in `uncertainties`.
- `status=not_found` is a real, checked outcome and must say where it was checked.
- An empty `findings` list with `status=issues_found` is a contradiction and fails
  validation.
