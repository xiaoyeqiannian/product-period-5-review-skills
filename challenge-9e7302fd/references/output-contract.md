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
fields (for example `uncertainty`, `source_inventory`, `review`), include every
such field name at the top level of `result.json` **in addition to** the schema
fields above. If a required field is outside the schema, supply an honest value
or empty structure plus a note in `limitations`; never drop it. The packaged
`scripts/build_scaffold.py` parses both case.json and task.md and adds these
field names automatically; `scripts/validate_result.py --case /input/case.json`
reads task.md alongside it and rejects a result missing any of them.

## Status and coverage

- `status: complete` only when all five facets were actually inspected.
- `status: partial` when some source file/facet is unavailable or extraction
  warned of OCR/truncation/missing pages.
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
