# Severity and revision rubric (normative)

Severity measures impact on the validity or interpretation of the reported
inference. It is independent of category: a missing detail can be `major` when
it blocks reproduction, while a real arithmetic slip can be `minor` when it does
not change any claim.

| Severity | Observable trigger | Typical revision |
|-|-|-|
| `critical` | Reverses or invalidates a central conclusion; main inference uninterpretable; e.g. wrong analysis unit used for the primary test, incompatible design/analysis, or primary-result numbers that cannot be reconciled | reanalysis or claim reversal; new data if unrepairable |
| `major` | Materially weakens a central claim; key objective unanswered; consequential method/evidence mismatch; multiplicity correction reverses significance; sensitivity/specificity claim contradicts bounds | additional analysis, corrected calculation, or essential information |
| `minor` | Localized inconsistency or transparency gap that does not change the central conclusion; e.g. rounded percentage off by 2 points in a secondary table, missing software version, one missing CI | wording or bounded reporting fix |
| `suggestion` | Optional strengthening with no demonstrated defect; also `confirmed_ok` notes | wording |
| `unassessable` | Cannot be judged from supplied material; state what input would resolve it | supply input/reanalysis |

## Grading rules

- Severity follows the trigger class; do not mark every finding `major`.
- A finding that cannot be located in the supplied artifact is `needs_review`
  with `evidence_status: "unavailable"`, not a higher severity.
- A wrong rationale with a separate valid result is not automatically a fatal
  result error: grade the inference/rationale separately from whether the effect
  was actually tested and supported. If no valid between-arm test exists, the
  superiority conclusion is unsupported.
- An already-acknowledged limitation, an intentional control, a hypothesis
  explicitly labeled as such, or a quotation is not a defect.
- A `recommendation` must not be `critical`/`major`; a `confirmed_ok` is not an
  error. Do not use severity to punish style.
- For numeric contradictions, state the magnitude and whether the direction of
  the claim changes (crosses 0.05 or equivalence margin) — that determines
  whether the issue is major/critical or minor.

## Revision vocabulary (use in `revision_action`)

- `wording` — rephrase claim to match the evidence; no new analysis needed.
- `reporting` — add missing standard detail (exact p, CI, denominator, software).
- `calculation` — correct arithmetic/multiplicity/rounding or recompute formula.
- `additional analysis` — sensitivity, ITT, between-arm contrast, bounds, model diagnostics.
- `new data` — analysis impossible from supplied material (e.g. unverified outcomes).
- `citation/source` — supply or correct the cited source.

## Worked grading examples

1. Two arms both improve `p < 0.05` within arm; paper claims treatment is
   superior without a between-arm contrast. The within-arm tests do not test the
   difference; if no between-arm result exists, grade the superiority claim
   `major` (unsupported inference), not `critical` unless the entire primary
   conclusion and analysis are uninterpretable.
2. Bonferroni `m = 4`, raw `p = 0.02`, recomputed `0.08 > 0.05`, paper says
   "remained significant". This reverses the primary test decision: `major`
   (or `critical` if the whole paper's central claim rests on it and is
   unrepairable as written).
3. Cached spreadsheet value 0.04 conflicts with formula `=MIN(1,0.02*4)=0.08`.
   Report the cache conflict as an `error`; if the paper's significance claim
   relies on the cached value, separate `major` conclusion finding. Do not
   merge two independent defects into one finding.
4. Footnote specifies a two-sided test (`z = 1.80`, two-sided `p ≈ 0.072`) while
   the body calls the result significant; with one-sided spec it would be
   `p ≈ 0.036`. This can reverse the decision: `major`/`critical` finding with
   the footnote and body locations.
5. Percentage `18/40 = 45%` reported as 47% in a secondary table: `minor`
   reporting/arithmetic issue if no conclusion changes; show `18/40*100 = 45.0%
   (reported 47%, difference 2.0 percentage points)`.
