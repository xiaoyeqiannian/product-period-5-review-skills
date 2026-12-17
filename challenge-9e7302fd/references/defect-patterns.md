# High-yield defect patterns

Use these as probes, not as assumptions: each pattern requires an observable
trigger in the supplied material. When inputs are absent, prefer
`insufficient_evidence`/`not_checkable` over inventing a defect.

## 1. Analysis unit and pseudoreplication

Trigger: enrollment/randomization count differs from analyzed observations
(e.g. 20 participants, 60 observations, ratio 3; repeated visits; bilaterally
paired eyes; clusters). A test treats observations as independent while the
design is clustered/paired/longitudinal.

Check: identify the unit of enrollment, allocation, and analysis; reconcile
counts; state whether independence is plausible. A correctly named test does
not fix a wrong unit. Grade `major`/`critical` when the primary inference uses
inflated N or ignores clustering; if the unit is unreadable, mark `partial`.
Revision: analyze at the enrolled/randomized unit or use a mixed/clustered
model with the correct denominator and report ICC/variance components.

## 2. Within-arm vs between-arm inference

Trigger: "both groups improved significantly from baseline (each p < 0.05),
therefore treatment is superior" with no between-arm contrast. Within-arm
p-values test change within each arm, not the difference between arms.

Check: look for a direct between-arm test, difference in changes
(difference-in-differences), ANCOVA/interaction, or a CI for the between-arm
effect. Distinguish two cases:
- No valid between-arm result: the superiority claim is unsupported
  (`major` error/insufficient evidence).
- A valid between-arm result exists and supports superiority: the result may
  stand, but the rationale citing within-arm tests is invalid (`minor`/`major`
  reporting or argument finding); do not call the effect false.
Report both locations (the two within-arm results and the conclusion).

## 3. Equivalence vs non-significance

Trigger: "no significant difference (p = 0.41), so the treatments are
equivalent/equally effective." A non-significant test is not evidence of no
effect.

Check: prespecified equivalence/non-inferiority margin, CI, and whether the CI
lies entirely within the margin. If no margin is reported, the equivalence
claim is unsupported (`insufficient_evidence`/`major`). An underpowered null
result is also not equivalence. Show the reported CI and margin; do not invent
a margin from the data.

## 4. Multiplicity: Bonferroni/Holm and display precision

- Bonferroni adjusted p: `p_adj = min(1, p_raw * m)` for a prespecified family
  of `m` hypotheses.
- Holm step-down: sort raw p ascending `p_(1) <= ... <= p_(m)`; adjusted
  `p_adj_(i) = max_{j<=i} min(1, (m-j+1) * p_(j))`; compare each to alpha.
- Recompute in spreadsheets by evaluating the formula, not by copying the
  cached value. Example: `=MIN(1,B2*C2)` with `B2=0.02, C2=4` gives `0.08`, not
  a cached `0.04`; report the formula/cache conflict as its own error if
  material.
- Precision trap: if only `p = 0.01` (two decimals) is shown, the exact value
  could be in `[0.005, 0.015)`; with `m = 4`, adjusted p is in `[0.02, 0.06)`
  and the 0.05 decision is indeterminate. Report the range and mark
  `not_checkable`/`needs_review`; do not assert a definitive error. If the
  range lies wholly on one side of the threshold (e.g. `0.08` to `0.12`), the
  decision is determinate.
- Check the family definition and whether the reported family size matches the
  tested outcomes; post-hoc selection changes `m`.

## 5. Paired vs independent tests and missing pairing

Trigger: same marginal means/SDs are reported for two paired measurements, or
a paired design (matched pairs, crossover, repeated measures) is analyzed as
independent groups. Marginal summaries do not determine the paired test result;
the test depends on within-pair differences/covariance.

Check: match the test to the design; if paired differences or correlation are
not supplied, do not compute a paired p-value. Mark `insufficient_evidence`
and state which paired data are needed. Conversely, identical marginal means
do not imply identical paired significance. Report denominator/pairing counts.

## 6. Sensitivity/specificity with partial verification

Trigger: index-test sensitivity/specificity reported from only verified
participants; many screened participants lack reference standard; claim that
sensitivity meets a threshold (e.g. ≥80%).

Definition: sensitivity = TP / (TP + FN) over all truly diseased participants,
not only those with verified disease status. If verification is incomplete,
set up bounds over unverified screen-positive and screen-negative cells:
let `x` be diseased among unverified screen-positives and `y` diseased among
unverified screen-negatives. With verified TP and FN fixed, sensitivity
increases with `x` and decreases with `y` (subject to the available cell
counts). Evaluate the minimum and maximum (enumerate bounds/integer ranges when
small). Report lower/upper bounds as fractions and percentages. Then:
- best case below threshold → claim contradicted (`major` error);
- worst case at/above threshold → claim supported (note verification limits);
- threshold inside the bound interval → indeterminate (`insufficient_evidence`,
  not a definitive error).
Do not substitute PPV/NPV for sensitivity. State whether the denominator uses
all enrolled/screened or only verified participants.

## 7. Attrition, exclusions, ITT, and denominator drift

Trigger: randomized/enrolled N differs from analyzed N; per-protocol or
complete-case analysis only; differential dropout; denominators change across
tables; post-randomization exclusions.

Check: participant flow and analysis population. Prefer ITT (analyze as
randomized) and report missing outcomes/sensitivity analyses. Large or
differential attrition can bias the effect and weaken causal claims
(`major`/`critical` if it plausibly reverses the primary result). If the
analysis population is unstated, that is `insufficient_evidence`, not proof of
bias. Reconcile counts across abstract, table, and text.

## 8. Subgroups, interaction, and Simpson's paradox

Trigger: "significant in subgroup A but not in B, so the effect differs";
overall and stratified effects point in opposite directions; many subgroup
tests without multiplicity control.

Check: a difference in significance is not a significant interaction. Require
an interaction test/CI; apply multiplicity for multiple subgroups; report
stratum weights if overall and subgroup directions reverse. Label exploratory
subgroup findings accordingly. Do not claim a subgroup-specific effect from
two separate significance tests alone.

## 9. Confidence intervals and test-statistic consistency

- CI must satisfy `lower <= estimate <= upper` and be on the same scale as the
  estimate (proportion 0.45 vs 45%, hazard ratio vs log-hazard).
- An estimate outside its CI, CI crossing null while claiming significance, or
  a CI incompatible with the test are `error`s with both locations.
- A symmetric `estimate ± 1.96*SE` check is only a plausibility check; do not
  call a CI wrong solely because a rounded approximation differs.
- Do not derive a new p-value from a rounded z/t/chi-square without knowing the
  test distribution, degrees of freedom, sidedness, and exact statistic.
- Check that a one-sided/two-sided specification (often in a footnote) matches
  the reported p-value and conclusion.

## 10. Sample size, power, and sidedness

Check target effect size, alpha, power, allocation, sidedness, dropout
allowance, and planned vs actual N. Reconcile sample-size calculation with the
test actually used. Post-hoc power calculated from the observed p-value is
uninformative; an underpowered study cannot establish no effect. If no
sample-size section is supplied, record `not_checked`/`not_checkable` rather
than inventing a required target.

## 11. DOCX revisions, footnotes, comments, and page locators

- The extractor reports the current document view: insertions included,
  deleted tracked-change text excluded. If tracked changes exist, do not flag a
  deleted value as current. If the current text and a deleted draft conflict,
  note the revision warning and judge current text.
- Read footnotes/endnotes/comments (`footnote N:` lines): they often carry the
  test sidedness, software, or definitions that change the decision. Example:
  `z = 1.80, alpha = 0.05`; one-sided upper p ≈ 0.036 (significant), two-sided
  p ≈ 0.072 (not significant). A footnote specifying the two-sided test can
  reverse the paper's significance claim.
- For PDFs, cite true pages from extractor `page_loc`; if the fallback warns
  page mapping is unverified, cite section text instead of a fabricated page.

## 12. Excel formulas, cached values, and sheet identity

- The extractor preserves workbook sheet order/names, cell coordinates, shared
  and inline strings, formulas, and cached values. Cite sheet name and cell
  (e.g. `Analysis!D2`), not sheet file number.
- Evaluate formula semantics (`MIN`, `MAX`, arithmetic, references) from raw
  inputs; cached `<v>` may be stale or manually overridden. A cached value that
  contradicts its formula is a data-integrity error; a conclusion based on the
  wrong value is a separate conclusion error if it changes significance.
- Primary vs sensitivity analyses may live in sheets whose file numbering
  differs from workbook order; always use the displayed sheet name and do not
  swap `Primary`/`Sensitivity`.
- Multiplicity formulas using rounded display values: show operands and result;
  propagate display-precision ranges when near a decision threshold.

## 13. Counts, percentages, rounding, and table/text consistency

Check sums of subgroup counts against totals, percentages against their stated
denominator, rounding consistency, duplicate rows/participants, swapped group
labels, and text vs table contradictions. Example: `18/40*100 = 45.0%`
(reported 47%, difference 2.0 percentage points; tolerance 0.1). Record both
locations. A label swap that reverses direction is `major`; a 2-point
percentage typo in a secondary table is usually `minor`.

## 14. Causal/design overreach and reporting norms

Observational association is not causation; check randomization, blinding,
temporal order, confounding control, selection, outcome switching/composite
endpoints, and whether the design supports the conclusion. If a reporting
guideline is named in the input use that version; otherwise phrase missing
CONSORT/STROBE/PRISMA items as transparency recommendations with the missing
context, not invented journal rules. If a cited source is not supplied, mark
citation support `not_checkable`.
