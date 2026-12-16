---
name: citation-fact-verification
version: 1.11.0
description: Evidence-first citation and fact verification for supplied scholarly material. Builds a locator-bound evidence ledger, classifies whether each citation actually supports its claim (fully / partially / unsupported / indeterminate), handles source version and retraction anomalies, and emits one structured, re-checkable finding list per case without inventing facts or answers.
---

# Citation and Fact Verification

## 1. Purpose and scope

Review the **actual files supplied at runtime** for the six required problem families,
with evidence location tracked as a cross-cutting gate, and return findings that a different reviewer can re-check line by line:

1. citation support (does the cited source entail the claim?),
2. fact / source reliability (publication state, version, correction, retraction),
3. evidence location (page / paragraph / table / figure / dataset row),
4. numerical and statistical consistency,
5. reasoning-chain completeness,
6. academic norms.

Evidence location is required for every finding and is also checked independently
as `evidence_location` in `category_summary`. It does not replace any of the six
required families. A case may therefore have clear outcomes for all six families
while still being `needs_review` when a source is present but its page, line, table,
figure, or row cannot be located.

**In scope:** problem discovery, locator-bound evidence, severity, revision advice,
honest uncertainty. **Out of scope:** polishing prose, writing a review article,
re-running the authors' statistics or modelling, and replacing the authors'
scientific judgement. Reading a paper or a dataset only *supports* a verification
conclusion; it is never the conclusion itself.

The evaluator runs this Skill on fixed, unseen cases. **This Skill contains no
expected findings, no case-specific answers, and no scores.** Every conclusion is
produced from the runtime input at run time.

## 2. When to use

Use when the task is to audit citation support, factual grounding, statistical
reporting, argument structure or academic norms of supplied scholarly material
(manuscript, PDF, preprint, abstract, table, dataset description), and the
deliverable is an itemised, evidence-located finding list.

Do not use for: literature review writing, translation, data analysis, or any task
whose output is the authors' corrected science rather than an audit.

## 3. Runtime inputs

- `/input/case.json` — case identity, task instructions, material descriptors, and
  the case `output_contract` (top-level or one level inside the runtime task object).
- `task.md` — the per-case task statement.
- The material files the case actually references (full text PDF, extracted text,
  tables, supplements, spreadsheets, and slide documents). Read the real bytes;
  never infer content from a file name, extension, or topic label. Spreadsheet and
  slide formats that the offline parser cannot decode are still registered in the
  ledger as `unparseable` or `needs_review`, with dependent findings kept at
  `needs_review`; they must never disappear from the source inventory.
- `environment/resources.yaml`, when present, lists preinstalled tools.

If a path listed by the case does not exist, record it as an explicit
`missing_material` uncertainty — do not substitute another file or region.
Relative material references that resolve outside the runtime case directory are
`invalid_material_path` inputs. The preflight record reports them with a recovery
action, and the ledger builder skips them even when invoked directly, so a
malformed case cannot make the audit read unrelated files.

## 4. Invocation (deterministic first pass)

Run the read-only input gate first. It writes a durable preflight record and returns non-zero for a placeholder identity, missing contract, or missing material. Do not substitute another file after a failed gate.

```bash
python3 scripts/preflight_inputs.py --case /input/case.json --out /app/output/input_preflight.json || true
```

The Skill ships deterministic helper and validation scripts. Run them from the package root (`/skills/weekly-skill`
after install, or the directory containing this `SKILL.md`).

```bash
# 1. Build the locator-bound evidence ledger and a contract-complete result scaffold.
python3 scripts/build_evidence_ledger.py \
    --case /input/case.json \
    --out-dir /app/output

# 2. Create a neutral claim inventory from the ledger. This indexes observed
#    sentences only and makes no truth or support judgement.
python3 scripts/build_claim_inventory.py \
    --ledger /app/output/evidence_ledger.json \
    --out /app/output/claim_inventory.json

# 3. Read /app/output/evidence_ledger.json and claim_inventory.json, inspect source text, and fill findings
#    in /app/output/result.json (never delete fields the scaffold created).
#    Before finalising, complete references/coverage-audit.md for all seven review families.
#    A not_run row must be reflected in status, uncertainties, and limits.

# 4. Stabilise the edited findings before any gate: content-hash finding_id,
#    remove exact duplicates, canonical order, and record a reproducibility
#    digest. The same input plus the same judgements therefore yields the same
#    ID set, order and digest on every rerun.
python3 scripts/stabilize_findings.py \
    --result /app/output/result.json \
    --ledger /app/output/evidence_ledger.json

# 5. Enforce locator integrity. This applies the same verbatim-containment and
#    material-scope rule as the final validator, but early and deterministically:
#    a finding whose locator or excerpt cannot be grounded is downgraded to
#    needs_review (citation support becomes indeterminate) with an uncertainty
#    and change-log entry. Nothing is deleted and no text is rewritten. Run the
#    read-only check first; when it exits non-zero, apply the pass and then
#    re-stabilise so the digest covers the downgraded status.
python3 scripts/enforce_locator_integrity.py \
    --result /app/output/result.json \
    --ledger /app/output/evidence_ledger.json \
    --check --json-report /app/output/locator_integrity.check.json || true
python3 scripts/enforce_locator_integrity.py \
    --result /app/output/result.json \
    --ledger /app/output/evidence_ledger.json \
    --json-report /app/output/locator_integrity.json
python3 scripts/stabilize_findings.py \
    --result /app/output/result.json \
    --ledger /app/output/evidence_ledger.json

# 6. Reconcile every inventory row to a finding or an explicit review outcome,
#    AFTER steps 4-5 so the row uses the final finding_id, support_class and
#    status. Set claim_inventory.rows[*].finding_id to a real finding_id, or set
#    review_outcome to not_found, not_applicable, or needs_review. Never leave
#    an observed claim pending or silently omit it from the report.
python3 scripts/validate_claim_coverage.py \
    --inventory /app/output/claim_inventory.json \
    --result /app/output/result.json

# 7. Check both directions of the citation graph. Every observed marker must
# have a finding or explicit review outcome and a source-version match record.
python3 scripts/validate_citation_graph.py \
    --inventory /app/output/claim_inventory.json \
    --result /app/output/result.json

# 8. Ensure every review family has an explicit outcome and no contradictory rows.
python3 scripts/validate_category_coverage.py \
    --result /app/output/result.json

# 9. Enforce a reproducible source/version match for every citation finding.
python3 scripts/validate_source_matching.py \
    --result /app/output/result.json

# 10. Gate declarative material degradation: the result must carry the ledger's
#     material_mode, every source must appear with its mode, unavailable facets
#     must stay not_run/not_applicable, and no confirmed finding or invented
#     quote may rely on a source with no readable text.
python3 scripts/validate_material_mode.py \
    --case /input/case.json \
    --ledger /app/output/evidence_ledger.json \
    --result /app/output/result.json \
    --json-report /app/output/material_mode.json

# 11. Validate the finished result before returning it.
python3 scripts/validate_result.py \
    --case /input/case.json \
    --result /app/output/result.json \
    --ledger /app/output/evidence_ledger.json

# 12. Check that the delivered output directory still contains a real case
# identity and every field required by the runtime contract.
python3 scripts/validate_output_artifacts.py \
    --case /input/case.json \
    --output-dir /app/output

# 13. Verify durable recovery checkpoints against the files they name.
python3 scripts/validate_recovery_checkpoints.py \
    --result /app/output/result.json \
    --output-dir /app/output
```

If the runtime `output_contract` declares editable documents, slides, diagrams,
or other rendered artifacts, create the editable file under `/app/output` and a
real rendered PDF and/or PNG preview there before the final gate. Use an
installed renderer when available and record its command, version, and result in
`change_log`. Do not create a preview by renaming an editable file, writing an
empty placeholder, or embedding a screenshot in JSON. If rendering is
unavailable, preserve the editable artifact, set `status=needs_review`, add an
uncertainty naming the missing preview and a concrete recovery command, and let
`validate_output_artifacts.py` fail when the contract marks that preview as
required. The preview is an inspection aid only; all scientific claims remain
in `result.json` with locator-bound evidence.

The scripts are deterministic, offline, and read-only with respect to the input. When a case explicitly lists materials, that list is authoritative; sibling-file discovery is used only when no material reference is present, preventing unrelated runtime artifacts from entering the ledger. CSV and TSV materials use strict logical-record parsing, so quoted delimiters and embedded newlines remain in one row locator; malformed streams are recorded as unparseable instead of being treated as valid evidence. Ledger segments retain complete normalized text for grounding while excerpts remain short for display, so claims near the end of long pages or rows remain re-checkable. Claim indexing recognizes bracketed, numeric parenthetical, Unicode superscript, and author-year citation markers, while keeping statistical parentheses out of the citation queue. Structural labels such as `[Figure 1]`, `[Table 2]`, appendix/page anchors, and equation labels are filtered from citation markers, while the surrounding quantitative or factual claim remains indexed. A Unicode superscript run that directly follows a digit (``10³``) is a numeric exponent, not a reference, and is excluded from the citation queue; a superscript after a word or punctuation is kept as a candidate citation marker.
For HTML/HTM materials, the ledger uses Python's standard-library HTML parser to
strip markup, preserve block boundaries, and decode character references before
assigning line locators. This makes excerpts match the visible document text
instead of serialized tags or entities. Malformed HTML is recorded as
`unparseable` with a recovery action.

They never browse the network, never invent a locator, and never mark an
unchecked item as verified. Step 2 (judgement) is done by the agent reading the
extracted text; the scripts only structure and police the evidence.

Locator validation accepts an observed locator exactly, or an explicit table/
figure anchor appended with `#` or parentheses. Free-form text that merely
contains a known locator is rejected, preventing fabricated prefixes from being
treated as grounded evidence.

Before accepting a result, the validator also checks declared `output_contract` field types when the runtime contract supplies a standard JSON type (`string`, `number`, `integer`, `boolean`, `array`, `object`, or `null`). Unknown or omitted type labels remain permissive so case-specific schemas are not rejected.

The final output gate also honors `output_contract.requiredFiles` (or
`required_files`) when present. Each declared relative path must exist as a real, non-symlink file
under `/app/output`; absolute paths, path traversal, and symlink targets outside
the output directory are rejected. This keeps a
missing editable artifact or preview from passing solely because `result.json`
has the right keys. The gate accepts the contract at the case root or inside one
runtime task object, matching both supported case shapes.
When `requiredFiles` is present it must be an array, and each entry must be a non-empty relative path (or an object with a `path`). If the contract declares `requireAllFormats`, it must be an array of format names and every named extension must be present in `/app/output`; malformed declarations fail closed instead of being silently ignored.
For required PDF and PNG previews, the final gate also checks the file signature and rejects empty or mislabeled placeholders. PNG previews must expose non-zero width and height in the IHDR header. This check is structural only; visual scientific content remains the runtime agent's responsibility.

Before accepting a result, the validator also checks every `sources_checked` row
for a real file name, a non-empty material `type`, an explicit `version` key, a parser state (`parsed`, `missing`, `needs_review`,
`unparseable`, or `unparsed`), and a reliability state (`verified`, `conflict`,
`unavailable`, or `needs_review`). It rejects duplicate source rows and rejects
the contradictory combination of a missing or unparseable source with
`reliability=verified`. This prevents malformed source metadata from being
mistaken for a completed provenance check.

If any review family is `not_run`, the top-level `status` must be
`needs_review` or `failed`, even when another family already has findings. This
prevents a partial audit from being presented as a complete issues report.

When a finding's `citation_or_source` exactly names a supplied source file or
source key, validation also cross-checks its reliability state. A source marked
`conflict`, `unavailable`, or `needs_review` cannot retain a
`fully_supported` or `partially_supported` citation judgement. Re-review it as
`support_class=indeterminate` with `status=needs_review`. Free-form bibliography
markers remain unmatched rather than being resolved by guesswork. Every material source present in the generated evidence ledger must also appear in `sources_checked`, including missing, unparseable, and supplemental files.

The validator also reconciles every top-level `evidence_ledger` entry against the
generated runtime ledger. Each entry must name a non-empty file and observed
locator, use a verbatim excerpt, and avoid duplicate or unknown locators. Keep
the delivered index as a faithful subset of the runtime ledger rather than
hand-editing it after review.

A worked, clearly-labelled **synthetic** invocation is in
`examples/minimal-invocation.md`. It is an interface illustration, not a case answer.

Run the audit in this order so a partial run remains useful and restartable. First
build and persist the ledger. Next create a claim inventory from the supplied text,
with one row per cited or factual claim and its observed locator. Then classify
support and reliability, reconcile numbers, and write findings incrementally.
Finally validate the JSON. If a later step fails, keep the ledger and return
`status=needs_review` with a specific uncertainty and recovery action. Never rerun
a failed external lookup blindly, and never upgrade a citation after its source is
marked `conflict`, `unavailable`, or `needs_review`.

The generated `claim_inventory.json` is an internal working record, not a substitute for findings.
Before finalisation, every row must be reconciled by `validate_claim_coverage.py`.
For citation rows, keep `support_class` and the ordered `support_dimensions` list
identical in the inventory and its linked finding. The coverage gate rejects either
field drifting during the final editing pass.
For each row preserve the claim locator, verbatim claim text, citation marker,
candidate source(s), the six support dimensions, source state, decision boundary,
and the resulting finding identifier. A grouped marker remains unresolved until
all plausible candidates have been checked. If a source/version anomaly is found,
record the anomaly first, link dependent claim rows to it, and downgrade their
support class to `indeterminate` whenever the affected source cannot be resolved.

The ledger builder rejects template identities such as `EXAMPLE-*`, `TBD`,
`runtime-assigned`, and `unknown`. Such an identity leaves `case_id` unset and
adds a `placeholder_case_id` uncertainty with a recovery action, so a partial
scaffold cannot be mistaken for a platform-run result. Replace it only with the
real case identity from `/input/case.json` before validation and delivery.

## 5. Method

### 5.1 Build the evidence ledger first

For every supplied file record: resolved path, byte size, detected type, parse
backend, parse status, and — when the material is a PDF — the page count and a
per-page or per-line locator. Keep a short **verbatim** excerpt (≤ 300 characters)
for each segment. Canonical locator grammars:

- `file.pdf#p12` — PDF page (1-based).
- `file.txt#L40-L58` — line span in a text/CSV/JSON/LaTeX source.
- `file.pdf#p12#tbl2` / `#fig3` — table or figure anchored on a page, when the
  caption or label is visible in extracted text.
- `file.csv#row17` — dataset row, when a header or row index is unambiguous.

Never emit a locator whose page/line/row you did not actually observe. If the only
available identifier is the file itself, say so and set the finding to
`needs_review` rather than inventing precision.

### 5.1.1 Declarative material degradation

The ledger classifies what was actually read, not what a file name or topic label
promises. Each source gets a `material_mode`:

- `full_text` — a readable full manuscript or complete material.
- `abstract_only` — an abstract/summary supplied in place of the full paper.
- `partial_text_layer` — a PDF where some pages have no extractable text.
- `scanned_no_text_layer` / `image_only` — no readable text; OCR is required.
- `unparseable` / `missing` — the file could not be decoded, or does not exist.
- `mixed` — several source forms with different readability. A mixed case is
  degraded (at least one source is unreadable) and therefore requires
  `status=needs_review`/`failed`; its facet availability is per-source rather
  than global, so the full-text source may still support confirmed checks while
  the unreadable source stays `needs_review`.

The ledger also writes `material_modes`, a case-level `material_mode`, and a
`degradation` object naming the `unavailable_facets` and the required result
status. `result.json` must copy `material_mode` and `degradation`, and every
`sources_checked` row must repeat its source's mode. When the case is degraded:

1. set `status` to `needs_review` or `failed`, never `pass`/`issues_found`;
2. add a `material_mode_degraded` uncertainty with a concrete recovery action
   (obtain the full text or run OCR, then rerun the ledger);
3. keep unavailable facets `not_run` or `not_applicable` in `category_summary`;
4. never invent a quote or a page locator for text that was not read. When a
   claim can only be tied to an unreadable source, either omit the finding and
   keep the observation in `uncertainties`, or record it with
   `status=not_found`, the page that exists as `location`, and the claim text
   under review as `excerpt`; state in `judgement` that no readable text layer
   exists. Never mark such a finding `confirmed` or `likely`, and never present
   invented source text as a quote. From an `abstract_only` source,
   `methods_statistics`, `reasoning_chain` and `academic_norms` cannot be
   `confirmed` or `likely`, because those facets need the full paper.

An explicit case declaration of `abstract_only` or `scanned_no_text_layer` is
honoured only for a compatible source form; the actual bytes still decide whether
anything was readable. `validate_material_mode.py` enforces this branch and fails
a report that claims a confident review of material it never read.

### 5.2 Classify citation support with four classes

Use `references/claim-review-checklist.md` as a blank worksheet while reviewing claims. It makes the claim-to-source comparison explicit and leaves an auditable record when a grouped marker, missing source, or version conflict prevents a decision. For repeatable runs, copy the row schema in `references/claim-inventory-template.md` into the working record before writing findings. This prevents claims that were observed but never classified from disappearing between the ledger and the final report. Follow `references/review-triage.md` when a prerequisite is missing or a run is partial.

For every material claim that carries a citation, compare the **claim** with the
**cited source's own scope** across six dimensions: population/sample, design,
intervention/exposure, outcome, time frame, and certainty/quantification. Then assign
exactly one class (rules in `references/citation-support-rubric.md`):

- `fully_supported` — every dimension is entailed by the cited source.
- `partially_supported` — the source supports the direction, but the claim overreaches
  on at least one dimension (scope, magnitude, certainty, or time frame).
- `unsupported` — the source does not entail the claim, or the citation does not
  support the sentence at all.
- `indeterminate` — the cited source text cannot be retrieved, is ambiguous, or the
  mapping between in-text marker and reference entry is unresolvable.

Use only these six values in `support_dimensions`: `population_sample`, `design`,
`intervention_exposure`, `outcome`, `time_frame`, and `certainty_quantification`.
For a `fully_supported` judgement, list all six dimensions explicitly. A partial,
unsupported, or indeterminate judgement may list the dimensions that fail or remain
unresolved, but must still include at least one dimension.
The fixed vocabulary makes the reason for a partial or unsupported judgement
machine-checkable and comparable across cases.

**Citation presence is not citation support.** A resolvable reference entry alone is
never `fully_supported`; the source content must be inspected. Record the class, the
dimension(s) that drove it, and the source locator in `support_class`,
`support_dimensions`, and `citation_or_source`.

Claims without a citation are still review work. The claim inventory labels them
as `uncited_quantitative_claim` or `uncited_factual_claim`; assess their grounding
under `fact_verification`, and reconcile each row to a finding or an explicit
`needs_review`, `not_found`, or `not_applicable` outcome. Do not attach a
citation-support judgement unless a supplied source is actually linked.

### 5.3 Check source identity, version and publication state

Use only supplied metadata or permitted, logged lookup results. Mark each source
`verified`, `conflict`, `unavailable`, or `needs_review`.
`references/source-reliability.md` gives the decision table. Core rules:

- A preprint and its published version are **different** sources; a claim supported
  only by the preprint must not be reported as supported by the published article.
- Retracted, corrected, or superseded material is flagged even when the text is
  internally consistent.
- Never infer reliability from venue name, author, or DOI-looking strings alone.

If source identity, publication state, correction, or retraction cannot be resolved
from supplied material or an allowed lookup, preserve competing identifiers in
`sources_checked`, mark the source `needs_review` or `unavailable`, and downgrade
affected citation judgements to `indeterminate`. Report a version conflict
separately from citation entailment so reviewers can distinguish source support from
use of the wrong or changed version.

Before resolving a marker, perform a duplicate-identity pass across
`sources_checked` and the supplied bibliography. Group records only when the
observed author/title, identifier, version evidence, and extracted content agree.
Do not merge files merely because filenames or DOI-shaped strings match. If two
records appear to describe the same work but disagree on title, identifier,
version, publication state, or extracted content, retain both source keys and
record a `conflicting_metadata` anomaly at an observed bibliography or file
locator. Leave the marker unresolved until the conflict is repaired. An agreeing
duplicate may share one resolved source key, but each physical file remains its
own `sources_checked` row with its parser state preserved.

For every anomaly, create one row using `references/source-anomaly-record.md` before revising dependent findings. The row must name the observed source identifiers and locator, anomaly type, affected claim IDs, reliability transition, and recovery action. Keep the anomaly as a separate `source_reliability` finding when it changes the interpretation of a claim. The matching validator also requires every anomaly identifier to resolve to an explicit `sources_checked` row, including when the inventory is otherwise empty. This ordering prevents a source from being silently downgraded without showing which conclusions were reconsidered.

The anomaly locator must also be one of the observed locators in the delivered
`evidence_ledger`; a prose-only location is rejected because another reviewer
could not independently re-check the version or retraction observation.

### 5.3.1 Reconcile both directions of the citation graph

After resolving in-text markers, perform the reverse check from each supplied
bibliography or source record back to the manuscript. A source that is listed but
never cited, or a marker that resolves to a different source key than the printed
reference entry, is a provenance finding even when the source itself is reliable.
Use the source's observed bibliography locator and the nearest relevant text
locator. Classify an unused entry as `not_found` with `severity=advisory` when it
is merely redundant, and as `needs_review` when the entry may be an orphaned or
mis-mapped citation. Do not infer that an unreferenced entry supports any claim.
Record the reverse-check outcome in `claim_inventory.json` or `change_log` so the
second reviewer can see that both graph directions were checked.

Treat a marker with no matching bibliography/source record as a distinct missing-
provenance failure. Create an explicit `sources_checked` row keyed by the marker
with `status=missing` and `reliability=unavailable`, then emit a
`citation_support` finding with `support_class=indeterminate` and
`status=needs_review`. Keep the marker's manuscript locator and the bibliography
region that was searched in the evidence ledger. Do not convert this case into
`unsupported`: absence of the cited source prevents a semantic comparison, so
the reviewer must supply the source or authorize a logged lookup before deciding
whether the claim is supported.

### 5.4 Cross-check numbers

Reconcile every reported quantity across abstract, body prose, tables, figures,
captions, and supplement: sample sizes and denominators, units, effect sizes,
confidence intervals, p-values, percentages, and rounding. Use the blank worksheet
in `references/numeric-consistency-checklist.md` as a durable ledger, with one row
per observed quantity. A row must retain the exact value, unit or scale, population,
time point, and observed locator. If no comparable occurrence exists, record
`outcome=checked` with `comparison_locator=null`; do not silently omit a singleton.
Report a mismatch only with **both** locations and the **exact** competing values.
For every `conflicts` or `unresolved` row, link a finding or an explicit recovery
action in `finding_id / recovery`. This keeps summary, body, table, caption, and
supplement discrepancies independently re-checkable after an interrupted run.

### 5.5 Inspect the argument chain

Look for conclusions that outrun the design (association stated as causation, single
site/cohort generalised to all populations), missing controls or comparators, circular
support, and discussion claims not traceable to the results.

### 5.6 Academic norms

Check authorship/contributions, duplicate or salami publication, data/code
availability statements, ethics approval and consent, funding and conflicts of
interest — **only** when the material or an authoritative supplied record contains the
relevant statement. Absence of a statement is itself reportable as a norm gap with a
clear locator of where it should have appeared.

### 5.7 Independent recheck before finalising a finding

Do a separate contradiction pass after the first inventory and before assigning a
`confirmed` or `likely` status. For each proposed finding, re-open the cited
locator and the nearest competing locator, such as the table behind an abstract
number or the published record beside a preprint. Compare the exact claim text,
the excerpt, and the six support dimensions again. If the second pass finds a
competing value, source identity, or interpretation that cannot be resolved from
supplied material, retain both observations in `evidence`, set `status=needs_review`,
add the reason to `uncertainties`, and use `support_class=indeterminate` for
affected citation findings. Do not resolve a disagreement by choosing the more
recent, more authoritative-looking, or more convenient source without an explicit
supplied record.

Record this pass in `change_log` with the reviewed finding identifiers and the
locators revisited. A finding may be promoted from `needs_review` only when the
recheck has an observed locator and a reproducible rule-based reason for resolving
the conflict. This keeps a plausible first reading from becoming an unsupported
fact and makes partial runs restartable.

### 5.7.1 Reproducibility and locator integrity

Two deterministic passes run after the judgements are written and before the
coverage gates, so a second reviewer can compare two runs mechanically.

`stabilize_findings.py` derives each `finding_id` from the finding's stable
identity — category, observed locator, normalised verbatim excerpt, cited
source, and support class — not from discovery order. It removes exact
duplicates, sorts findings by category then natural locator order, sorts the
evidence ledger and `sources_checked`, and writes a `reproducibility` object with
`finding_ids`, `content_digest`, and the identity fields. Judgement prose,
severity and revision may be refined without changing the ID; a changed locator
or excerpt is a different finding, which is the intended signal that the
evidence changed. Re-running the same input with the same judgements therefore
produces the same ID set, order and digest.

`enforce_locator_integrity.py` applies the final validator's grounding rule
early. For every finding it checks that the `location` exists in the ledger, that
the normalised `excerpt` is a substring of that locator's text, that every
nested `evidence` item with a locator is grounded the same way, and that the
source's `material_mode` can support the category. A confirmed or likely finding
that fails is downgraded to `needs_review`; a citation-support finding also
becomes `support_class=indeterminate`. The pass adds a `locator_check` record, a
`locator_integrity` uncertainty with a recovery action, and a `change_log`
entry. It never deletes a finding and never rewrites its text, so the reviewer
can still see what was claimed and why it could not be grounded. Run it with
`--check` first; apply it when the check reports failures, then re-stabilise.

After these passes, reconcile `claim_inventory.json` rows against the final
`finding_id`, `support_class` and `status`; do not reconcile before them or the
coverage gate will see a stale class.

### 5.7.2 Verbatim text normalisation

The verbatim substring check runs on a glyph-preserving canonical form, applied
identically in the ledger and in every validator. A source text layer spells
the same word several ways; canonicalisation maps each spelling to the ASCII
form a reviewer would quote, and nothing more:

- Latin ligatures `ﬀ ﬁ ﬂ ﬃ ﬄ` → `ff fi fl ffi ffl`;
- Unicode hyphen glyphs `‐` (U+2010) and `‑` (U+2011) → `-`;
- no-break space (U+00A0) and narrow no-break space (U+202F) → space;
- invisible soft hyphen (U+00AD) and zero-width space (U+200B) are removed.

A hard hyphen that ends a physical line is kept and the line break collapsed to
nothing (`veri-\nfied` → `veri-fied`, `state-of-the-\nart` →
`state-of-the-art`), so the later whitespace collapse cannot inject a space
inside a word. The hyphen is never removed — deleting it would fabricate the
spelling of a compound word — and a hyphen followed by a space before the
newline keeps that space, so a hanging dash or a range is never merged.

Unicode NFKC is deliberately NOT used: it folds superscripts (`10³` → `103`)
and could make two mathematically distinct quantities match verbatim. Every
conversion above is glyph-preserving — it maps a glyph to the letters it already
shows — so the check cannot be satisfied by inventing content.

## 6. Output contract

`result.json` must contain **every field named in the case's original
`output_contract`**, with the case's real `case_id` (never `EXAMPLE-*`, `TBD`, or
`runtime-assigned`), plus this Skill's standard fields:

| Field | Meaning |
|-|-|
| `case_id` | Real case identifier from the runtime input |
| `status` | `pass` \| `issues_found` \| `needs_review` \| `failed` |
| `findings` | One object per issue (fields below) |
| `evidence_ledger` | Locator → verbatim excerpt index (may reference the full ledger file) |
| `sources_checked` | Per-source identity, version, and reliability state |
| `category_summary` | Per-category outcome: `checked_clear` \| `issues_found` \| `not_applicable` \| `not_run` |
| `uncertainties` | Everything not verifiable, with reason and recovery action |
| `change_log` | What was read/added since the previous version, with timestamps |
| `limits` | Explicit statement of what this run could not cover |

Finding object fields: `finding_id`, `category`, `severity`
(`critical` \| `major` \| `minor` \| `advisory`), `status`
(`confirmed` \| `likely` \| `needs_review` \| `not_found`), `location`, `excerpt`,
`citation_or_source`, `judgement`, `evidence`, `revision`; citation-support findings
add `support_class` and `support_dimensions`.

`evidence` must be a JSON list or object containing observed excerpts, locators,
or comparison notes. When an evidence item includes a `locator`, the validator
requires that locator to exist in the ledger and checks any supplied `excerpt`
verbatim, including nested evidence objects. `location` and `excerpt` are strings, `evidence_ledger` and
`change_log` are lists, and `limits` is a string. The validator rejects malformed
forms, including empty evidence on a `confirmed` or `likely` finding, so a
visually plausible report cannot bypass the re-checkable evidence contract.

Category values: `fact_verification`, `citation_support`, `source_reliability`,
`evidence_location`, `methods_statistics`, `reasoning_chain`, `academic_norms`.
The summary includes all seven categories. A `pass` result has no findings, and
an `issues_found` result has at least one finding. The validator enforces this
state invariant so a report cannot claim success while hiding discovered issues.
Contract field types and the full rubric live in `references/output-schema.md`.

`case_id` must be the real identifier; a partial result must say so in `limits` and
`status`, never silently omit a category.

## 7. Exception branches

Each branch produces a structured, non-fabricated outcome. Details and exact
result-field recipes are in `references/exception-branches.md`.

| Condition | Required handling |
|-|-|
| Material path missing | `missing_material` uncertainty; do not substitute |
| PDF has no text layer / scan | `material_mode=scanned_no_text_layer`; mark pages `needs_review` with page count; use OCR tool if available; never guess text or a locator |
| Abstract supplied instead of full text | `material_mode=abstract_only`; keep methods/statistics, argument-chain and norms facets `not_run`; quote only the abstract |
| PDF or file unparseable | record backend and error; `status=needs_review` or `failed` per scope |
| Citation marker ↔ reference entry ambiguous | `support_class=indeterminate`, cite both candidates |
| Cited source not supplied | `indeterminate` + `unavailable`; do not rate support from the claim alone |
| Source retracted / corrected / version-changed | `source_reliability` finding; downgrade dependent citation findings |
| Database or lookup permission denied | record `unavailable` with the attempted action; do not fabricate metadata |
| Partial run / budget exhausted | save honest partial `result.json`, list unchecked items in `limits` |

## 8. Self-check before returning

Run `scripts/validate_result.py`; it fails on any of the following, so fix them:

1. a `confirmed`/`likely` finding has an empty or unknown locator;
2. a cited `location` does not exist in the evidence ledger;
3. `excerpt` is not a verbatim substring of the ledger segment (whitespace-normalised);
4. a citation-support finding lacks `support_class` or `citation_or_source`, or marks
   `support_class=indeterminate` while claiming `status=confirmed`/`likely`;
   a `source_anomaly` names an affected citation finding that remains confirmed
   or likely instead of being downgraded to `indeterminate` with `needs_review`
   (or `not_found`);
5. any of the seven categories is absent from `category_summary`, or a `pass`
   result leaves a category marked `not_run`;
6. `case_id` is a placeholder, or an `output_contract` field is missing;
7. an unverifiable claim is presented as `confirmed` instead of `needs_review`;
8. a degraded `material_mode` does not declare `needs_review`/`failed`, omits the
   `material_mode_degraded` uncertainty, or keeps an unavailable facet checked;
9. a `stabilize_findings.py` rerun on the same judgements yields a different
   finding-ID set or `content_digest`.

Also confirm manually: every severity is justified by the finding's nature, every
revision is actionable, and no number, quote, or source was written that is not in
the input.

## 9. Resources, provenance, limits

- `scripts/preflight_inputs.py` — deterministic runtime identity, contract, and material-path gate.
- `scripts/build_evidence_ledger.py` — offline ledger/scaffold builder (stdlib only;
  optional external `pdftotext`, with `pypdf` fallback, else records `needs_review`).
- `scripts/stabilize_findings.py` — content-hash finding IDs, exact-duplicate removal, canonical order, reproducibility digest.
- `scripts/enforce_locator_integrity.py` — early verbatim/material-scope check; downgrades ungrounded findings without deleting them.
- `scripts/validate_material_mode.py` — declarative degradation and no-invented-quote gate.
- `scripts/validate_result.py` — contract and evidence-grounding validator.
- `scripts/validate_output_artifacts.py` — final output-directory and contract-field gate.
- `scripts/validate_recovery_checkpoints.py` — verifies durable stage checkpoints, path containment, and SHA-256 digests.
- `scripts/validate_category_coverage.py` — seven-family coverage and state-consistency gate.
- `scripts/validate_source_matching.py` — requires one unique source/version matching record for every citation finding, verifies candidate-key integrity, and enforces downgrade on unresolved matches.
- `scripts/validate_citation_graph.py` — checks both directions so observed markers cannot disappear and stale matching records are visible.
- `references/output-schema.md` — contract fields, enums, type rules.
- `references/citation-support-rubric.md` — four-class decision table.
- `references/source-reliability.md` — version / retraction / reliability states.
- `references/exception-branches.md` — failure recipes and recovery actions.
- `references/review-triage.md` — deterministic prerequisite and recovery order.
- `references/claim-review-checklist.md` — blank claim-to-source worksheet for reproducible review.
- `references/claim-inventory-template.md` — row schema for reconciling every observed claim.
- `references/multi-source-citation.md` — blank worksheet for claims carrying multiple markers.
- `references/numeric-consistency-checklist.md` — blank worksheet for cross-section quantity reconciliation.
- `examples/minimal-invocation.md` — labelled synthetic example.
- `references/coverage-audit.md` — blank seven-family coverage worksheet.


### 5.9 Source-version matching record

For each citation marker that resolves to one or more bibliography or supplied
source records, write a matching record before assigning citation support. The
record must contain `marker`, `candidate_source_keys`, `selected_source_key` (or
`null`), `identity_basis`, `version_basis`, `publication_state`, and
`resolution_status`. `identity_basis` must quote the observed author/title/DOI or
file locator used for the match. `version_basis` must quote the observed version,
date, correction, or retraction metadata, or explicitly state that it was absent.
Use `resolution_status=resolved` only when exactly one candidate is supported by
the supplied evidence. Use `ambiguous`, `conflict`, or `unavailable` otherwise,
and downgrade every dependent citation finding to `support_class=indeterminate`
with `status=needs_review`. Keep this record in `change_log` or the evidence
ledger so a second reviewer can reproduce the same source choice without relying
on a DOI-shaped string or venue reputation.

Version 1.11.0. Python ≥ 3.8, standard library only for correctness; a PDF text
backend improves page locators but its absence is handled explicitly, never faked.
When a source/version anomaly is recorded in `change_log`, the matching validator
requires its anomaly type, observed source identifiers and locator, affected claim
IDs, reliability transition, and recovery action. An incomplete anomaly record
fails closed instead of allowing a silent downgrade. It also rejects source
identifiers absent from `sources_checked` and affected claim IDs absent from the
result's findings, preserving referential integrity across the audit record.
Known limits: OCR quality on poor scans, sources behind paywalls, and reference lists
supplied as images are reported as `needs_review`, not resolved by assumption.

### 5.10 Durable recovery checkpoint

At each completed stage, persist a small `change_log` checkpoint before starting the next stage. The checkpoint must include `stage` (`preflight`, `ledger`, `inventory`, `matching`, `review`, or `validation`), `recorded_at` in exact UTC ISO-8601 form `YYYY-MM-DDTHH:MM:SSZ`, the current case id, the relative output files written, and a SHA-256 digest for each completed JSON artifact. The validator rejects a checkpoint whose case id differs from the result case id or whose timestamp is local-time, offset-based, or otherwise malformed. Record `input_preflight.json` and `evidence_ledger.json` before any judgement, then record the inventory before matching sources. On resume, verify those digests and continue from the last valid stage. If a digest is missing or differs, preserve the prior files, append a `needs_review` uncertainty naming the mismatch and recovery action, and rebuild only the affected downstream stage. Never repeat an unresolved external lookup solely because a process restarted.

A partial run must leave the latest valid checkpoint, ledger, inventory, and result scaffold in `/app/output`; its `status` and `limits` must identify the first incomplete stage. This makes interruption observable and prevents uncertain external effects from being replayed.

### Multi-source citation markers

When a sentence contains multiple citations, the claim inventory may store
`citation_marker` as a list. The citation-graph gate expands that list and
checks each marker independently, so one unresolved source cannot hide behind
another citation in the same sentence.

For a grouped marker, create one citation-support finding per marker after
checking each candidate source, or record an explicit `needs_review`,
`not_found`, or `not_applicable` outcome for the unresolved marker. Each emitted
finding must carry its own `source_version_match` record and the inventory row
must retain the same support class and ordered support dimensions. Use the blank
worksheet in `references/multi-source-citation.md` to prevent a sentence with
`[1,2]` from being counted as verified merely because source 1 was inspected.

Do not collapse several marker decisions into a sentence-level majority or an
average support class. A claim is `fully_supported` only when every cited source
needed for the stated scope has been resolved and the combined evidence covers
all six dimensions. If one marker is unresolved or has a reliability anomaly,
retain the other marker's independent result but classify the claim-level
conclusion as `indeterminate` and link the unresolved marker's finding. This
prevents a strong source from masking a missing, conflicting, or narrower source
in a grouped citation. Record the aggregation rule and the affected finding IDs
in `change_log` so a resumed run cannot silently promote the claim.

### Evidence object integrity

Every machine-readable object nested in a finding's `evidence` that names a
`locator` must also carry a non-empty `excerpt`. The excerpt must be copied from
the ledger segment at that locator after whitespace normalisation. Do not use a
locator-only pointer, a paraphrase, or a page number guessed from a citation.
If an underlying source is available only as an image or cannot be parsed, keep
the evidence item out of the confirmed finding, record the parser state in
`sources_checked`, and emit a `needs_review` finding with the recovery action.
This makes each secondary evidence pointer independently re-checkable instead of
letting a valid top-level location hide an unverifiable nested claim.

### 5.8 Coverage and recovery gate

Before returning, reconcile the six required families and the cross-cutting location gate explicitly in `category_summary`. Use `not_applicable` only when the material genuinely has no surface for that family. Use `not_run` when a parser, source, or time budget prevented the check, and set the top-level status to `needs_review` or `failed` with an uncertainty and a concrete recovery action. Never convert a missing locator into a guessed page or line. Preserve the ledger, claim inventory, and partial result so a resumed run can continue from the last completed stage without repeating uncertain external lookups.

The matching gate also requires unique candidate keys, a non-empty
`publication_state`, and `selected_source_key=null` for every unresolved status.
This prevents an unresolved marker from carrying a stale source selection into a
citation judgement.

It also requires every candidate source key in a matching record to correspond to
an explicit `file`, `id`, `key`, or `source_id` in `sources_checked`. A bibliography
marker may remain unresolved when no supplied source row can substantiate its
identity; inventing a key that is absent from the provenance inventory is rejected.
