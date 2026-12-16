# Review triage and recovery order

Use this order after the ledger and claim inventory exist. It keeps a partial run
useful and prevents a missing prerequisite from being mistaken for a clear result.

1. **Material availability** — reconcile every case-listed path with
   `sources_checked`. Keep missing, unparseable, and inaccessible files as explicit
   rows. Stop dependent source and citation judgements at `indeterminate`.
2. **Source identity** — resolve the cited marker to supplied reference content or
   record competing candidates. Record correction, retraction, and preprint /
   publication divergence before judging support.
3. **Evidence grounding** — use only observed page, line, table, figure, or row
   locators. If a claim has no observed locator, set its outcome to `needs_review`.
4. **Claim support** — compare all six support dimensions, then assign exactly one
   support class. A source entry or matching title alone is not evidence of support.
5. **Cross-section checks** — compare exact values and wording across abstract,
   methods, results, tables, figures, and supplements. Preserve both locations for
   any discrepancy.
6. **Coverage and final validation** — account for every inventory row, set all
   seven category outcomes, record unchecked work in `uncertainties` and `limits`,
   then run all three validators.

If a later stage fails, retain the earlier artifacts and resume at the first failed
stage. Do not rerun an external lookup or upgrade a judgement without new supplied
evidence.
