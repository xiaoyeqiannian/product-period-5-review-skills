# Numeric and statistical consistency worksheet

Use one row for every quantity that can affect interpretation. This is a blank
worksheet for the runtime case, not a precomputed answer.

| quantity_id | quantity_kind | claim_locator | claim_excerpt | value_as_reported | unit_or_scale | comparison_locator | comparison_excerpt | comparison_value | comparison_unit | relation | outcome | finding_id / recovery |
|---|---|---|---|---:|---|---|---|---:|---|---|---|---|
| Q-001 | sample_size / denominator / effect / CI / p_value / percentage / unit | observed locator | verbatim text |  |  | observed locator | verbatim text |  |  | agrees / rounds_consistently / conflicts / unresolved | checked / issue / needs_review |  |

## Procedure

1. Extract quantities from the abstract, main text, tables, figure captions and
   supplements. Keep the exact value, unit, denominator and locator for each
   occurrence.
2. Compare occurrences only when they refer to the same population, analysis,
   time point and scale. A matching number with a different denominator is a
   conflict.
3. Treat rounding as consistent only when the unrounded value could produce both
   displayed values under the stated precision. Do not silently normalize units.
4. For a conflict, preserve both verbatim excerpts and values in the finding's
   `evidence`, assign a severity that reflects its effect on interpretation, and
   give an actionable revision. For an inaccessible table, image or supplement,
   use `needs_review` and record the recovery action instead of guessing.
5. Reconcile every row to a finding or an explicit `not_found`/`needs_review`
   outcome before final validation. A quantity with no comparison must still be
   recorded as checked or unresolved so it is not mistaken for an omitted check.
