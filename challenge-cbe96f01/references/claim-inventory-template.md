# Claim inventory template

Use one row for every material factual or cited claim. This is an internal working
record and is not a prewritten answer. Keep the exact observed text and locator so a
second reviewer can repeat the comparison.

```text
claim_id:
claim_locator:              # observed file.pdf#pN, file.txt#LN-LM, or file.csv#rowN
claim_text:                 # verbatim, no paraphrase
citation_marker:            # marker as printed, or null when absent
claim_kind:                 # cited_claim | uncited_quantitative_claim | uncited_factual_claim
candidate_sources:          # reference keys or source files actually observed
source_locator:             # source-side locator, or null when unavailable
source_status:              # parsed | missing | needs_review | unparseable | unparsed
source_reliability:         # verified | conflict | unavailable | needs_review
support_dimensions:         # any of the six rubric dimensions, observed comparison
support_class:              # fully_supported | partially_supported | unsupported | indeterminate
decision_boundary:           # exact rule or missing evidence that drove the class
finding_id:                 # final finding id, or not_found
review_outcome:             # not_found | not_applicable | needs_review when no finding is needed
recheck_locator:             # competing locator revisited during contradiction pass
recheck_outcome:             # resolved | remains_uncertain | not_applicable
```

Do not fill an unavailable source with a guessed DOI, venue, version, or quotation.
If the marker maps to multiple candidates, retain all candidates and use
`support_class=indeterminate` until the supplied material resolves the mapping.

`uncited_quantitative_claim` and `uncited_factual_claim` are still review work.
For these rows, leave `citation_marker` null and assess factual grounding under
`fact_verification`; do not create a citation-support finding unless a supplied
source is actually linked. If the material does not provide enough evidence,
reconcile the row to `review_outcome=needs_review` with a concrete recovery action.
