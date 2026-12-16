# Exception branches: structured, non-fabricated handling

Every branch below must end in a recorded outcome. Fabricating text, a locator, a
version, or a score is never an acceptable recovery.

## Missing material

- Detect: a path referenced by `case.json` does not exist, or `build_evidence_ledger.py`
  reports `status: "missing"`.
- Do: keep the file in `sources_checked` with `status: "missing"`; add an uncertainty
  `{kind: "missing_material", detail, recovery}`.
- Never: substitute a similarly named file, or reason from the title.

## Scanned PDF / no text layer

- Detect: PDF parses but every page is empty, or an image extension is supplied.
- Do: record `page_count` if known; mark the source `needs_review`; if an OCR tool is
  listed in `environment/resources.yaml`, run it and record the engine and page range;
  otherwise keep page-level `needs_review` findings and state the OCR gap in `limits`.
- Never: describe a figure or table from a file you could not read.

## Unparseable file

- Detect: parser returns an error.
- Do: record `backend` and the exact error in `note`; produce `status: "failed"` for
  that source. If the unreadable file is essential to the case, the report `status`
  is `needs_review` (partial) or `failed` (nothing usable), with `limits` explaining.
- Preserve any partial text already extracted from other sources.

## Ambiguous citation marker

- Detect: an in-text marker maps to more than one reference entry, or a grouped
  citation `[12-15]` cannot be attributed per claim.
- Do: `support_class: "indeterminate"`, list both candidate sources in
  `citation_or_source`, and give the marker's locator.
- Never: pick the more convenient reference.

## Cited source not supplied

- Do: `support_class: "indeterminate"`; `sources_checked` entry with
  `reliability: "unavailable"`; uncertainty with recovery
  `"supply cited source or permit lookup"`.
- Never: rate support from the citing paper's own paraphrase.

## Retracted / corrected / version-changed source

- Do: `source_reliability` finding at `critical` (retraction) or `major`
  (unrecorded correction / version divergence); downgrade dependent
  `citation_support` findings; record both locators.
- Cascade the downgrade through the claim inventory before writing findings. Each
  dependent row must retain `source_state` (`conflict`, `unavailable`, or
  `needs_review`), the source locator that triggered it, and the prior claim
  locator. The resulting citation finding uses `support_class: "indeterminate"`,
  `status: "needs_review"`, and names the unresolved competing identifiers in
  `citation_or_source`; do not leave a stale `fully_supported` or
  `partially_supported` value in a copied row.
- If the versions can be reconciled from supplied metadata, record the resolution
  in `change_log` with both identifiers and keep the observed source locator. Only
  then may the dependent claim be reclassified on a fresh comparison pass.
- Never: silently use the superseded value.

## Database or lookup permission denied

- Do: record the attempted action, the resource, and the denial as an `uncertainty`
  (`kind: "access_denied"`); set dependent classes to `indeterminate`.
- Never: fill metadata from memory or a plausibly-shaped identifier.

## Partial run / budget exhausted

- Do: write an honest partial `result.json` early, set `status: "needs_review"` (or
  `"failed"` if nothing was auditable), and enumerate unchecked categories in
  `category_summary` as `not_run` and in `limits`.
- Never: mark an unchecked category `checked_clear` or `pass`.

## Empty / tiny case

- Do: audit what exists; categories with no relevant content become `not_applicable`
  with a one-line justification in `evidence_ledger` or `limits`.
