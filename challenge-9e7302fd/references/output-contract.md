# Output contract

## Runtime result path

The Skill must emit `/app/output/result.json` (UTF-8 JSON) using the schema in
`SKILL.md`. The same document should also be reachable at the path required by
the runtime task; do not rename fields required by `/input/case.json`. Keep
extraction records in `/app/output/extraction.json`; evidence locations in
`result.json` are source-file-relative and human-readable.

## Required top-level fields

`case_id`, `status`, `summary`, `coverage`, `findings`, `evidence_index`,
`not_checked`, `change_log`, `limitations`, `self_check`.

`case_id` comes from runtime input (`/input/case.json`), never from a prepared
example, a directory name guess, or a placeholder such as `runtime-assigned`,
`EXAMPLE-*`, or `placeholder`. If `case.json` has no identifier, derive a
stable `runtime-case-<sha8>` identifier and record how in `change_log`.

## Runtime `output_contract` fields

If `/input/case.json` or `/input/task.md` lists additional required output
fields (for example `uncertainty`, `source_inventory`, `review`) or nested
paths (for example `findings[].revision_action`, `findings[].evidence.excerpt`),
include every such field at the top level or nested path of `result.json` **in
addition to** the schema fields above. Populate them with honest, substantive
review content from the runtime sources; empty structures are acceptable only
when the review genuinely has no items and the reason is documented in
`limitations`/`not_checked`. Never leave scaffold defaults or template text as
the final answer.

`scripts/contract_probe.py` (also invoked by `build_scaffold.py`) writes
`/app/output/contract.json` describing required fields and nested paths, runtime
`review_facets`/`lenses`, required finding fields, allowed value vocabularies,
output language/path, task requirements, and input files. `build_scaffold.py`
adds runtime fields and extraction-backed `source_inventory`/`extraction_assessment`;
`validate_result.py --case /input/case.json` reads task.md alongside it and
rejects missing top-level or nested fields, missing runtime facets/lenses or
finding fields, illegal runtime enum values, empty known contract content, and
remaining scaffold placeholder text. Runtime facet names are added to the five
packaged facets (not substituted for them), and narrative fields must use the
task's output language.

## Status and coverage

- `status: complete` when all supplied files and required facets (the five
  packaged facets plus any runtime facets) were actually inspected, even if
  some findings are `insufficient_evidence` or `not_checkable`.
- `status: partial` when a source file/facet is unavailable, unreadable,
  truncated, or not inspected, or extraction warned of OCR/truncation/missing
  pages.
- `status: blocked` only when no meaningful review can be produced.
- Use `coverage` entries `checked`, `partial`, or `not_checkable`; list
  uncheckable items and needed inputs in `not_checked`.
- `summary` counts (`critical_count`, `major_count`, `minor_count`,
  `unassessable_count`) must exactly match the findings by severity.

## Evidence and finding fields

Every finding has:
`finding_id` (unique), `facet`, `lens`, `category`, `severity`, `status`,
`location`, `evidence`, `judgment`, `impact`, `revision_action`,
`verification`, `confidence`.

`evidence` contains `source_file`, `excerpt`, and `evidence_status`
(`available` or `unavailable`). When extraction used OCR or truncation, state
the limitation in `excerpt`/`judgment`/`limitations` so the locator is not
overstated. `verification` must let a third party repeat numeric checks;
include operands, formula, result, and tolerance or state `not_checkable`.

## Requirement traceability

Every explicit requirement in `/input/case.json` and `/input/task.md` (review
facets/areas, questions, required finding fields, evidence/revision rules,
required output fields, output language, constraints) must map to a finding or
a coverage/`not_checked` entry with a concrete reason. Record the mapping in
`self_check.requirement_traceability` and/or inside coverage entries. Additional
keys alongside the required schema are allowed: the validator checks the
required core fields, nested runtime paths, facets/lenses, finding fields,
vocabularies, and excerpt grounding, and does not reject extra documented keys.
`examples/worked-example.md` shows a validated traceability record. See
`references/review-checklist.md` for the substantive-defect vs missing-input
rule and `references/study-design-checklists.md` /
`references/case-library.md` for design prompts and synthetic calibration cases.

## Validation

Run:

```bash
python3 /skills/weekly-skill/scripts/validate_result.py /app/output/result.json \
  --case /input/case.json --extraction /app/output/extraction.json \
  --strict-grounding
```

Exit 0 = structural contract and strict excerpt grounding satisfied. Fix all
`ERROR` lines, including excerpts that are not verbatim or findings missing
`evidence.source_file`. The validator does not read hidden answers; it only
checks structure, runtime contract fields, and grounding against the
extractor's output.
