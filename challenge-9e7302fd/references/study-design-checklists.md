# Study-design checklists

Use these lists as prompts for the reviewer, not as automatic verdict rules.
For each runtime case, map every explicit task facet/area and question to a
finding or a documented coverage entry. A checklist item is a finding only when
the supplied material contains a checkable contradiction or a required detail is
missing; otherwise record `checked` or `not_checkable` with the reason. Cross
references: `references/defect-patterns.md` for observable triggers,
`references/case-library.md` for synthetic calibration cases,
`references/severity-rubric.md` for grading.

## Randomized parallel-arm trial

- **Question and estimand:** population, intervention, comparator, primary
  outcome, time point, analysis population (ITT/PP), and whether the conclusion
  matches the prespecified primary analysis.
- **Randomization and allocation:** sequence generation, allocation
  concealment, stratification factors, imbalance, and whether reported baseline
  differences are expected by chance or suggest a design/analysis problem.
- **Blinding:** participants, assessors, and analysts; outcome subjectivity.
- **Primary/secondary/multiplicity:** hierarchy of endpoints, alpha spending,
  co-primary criteria (both/all must pass), and multiplicity correction.
- **Noninferiority/equivalence:** prespecified margin and rationale, strict vs
  non-strict inequality, sidedness, ITT and PP (or per-protocol) criteria,
  whether the CI lies wholly inside the margin, and the difference between
  "not noninferior" and "inferior". Do not turn a failed noninferiority test
  into an inferiority claim.
- **Missing data and exclusions:** participant flow, denominators, missingness
  mechanism, imputation model, and sensitivity analyses (mean/zero imputation
  generally underestimates uncertainty).
- **Sample size:** target effect, alpha, power, sidedness, allocation, dropout
  allowance, and actual vs planned enrollment.
- **Reporting:** exact p-values with test/df, effect sizes with CIs, harms,
  protocol deviations, CONSORT-style flow, and registration if claimed.

## Cluster-randomized or clustered-sampling study

- **Unit of allocation vs analysis:** clusters (schools, clinics, wards) vs
  individuals; observations are not independent within clusters.
- **Cluster count and size:** number of clusters, cluster-size variation,
  cluster-level degrees of freedom, and whether the analysis has enough
  clusters for the chosen model.
- **Intra-cluster correlation:** ICC, design effect `1 + (m - 1) * rho`, and
  whether CIs/p-values account for it. An individual-level test treating
  clustered observations as independent is usually anti-conservative.
- **Baseline balance and confounding:** cluster-level baseline differences,
  self-selection of clusters/participants, co-interventions, and whether a
  single between-group contrast supports causal wording.
- **Subgroups:** subgroup analyses need interaction tests and multiplicity
  control; "significant in one subgroup, not the other" is not a significant
  interaction.
- **Sample size/power:** independent-sample formulas overstate power under
  clustering; check design effect, cluster size, and attrition.

## Crossover, paired, or repeated-measures study

- **Pairing structure:** matched pairs, crossover periods, or repeated
  observations; confirm the same unit contributes paired measurements.
- **Order and carryover:** washout, period effects, sequence allocation, and
  whether the analysis matches the design.
- **Paired vs independent inference:** marginal group summaries do not
  determine a paired test; check pairing correlations and within-unit change.
- **Missing pairs/periods:** withdrawal, incomplete pairs, and whether
  complete-case analysis biases the estimate.
- **Multiplicity and endpoints:** multiple paired tests (for example three
  outcomes) require a stated family and correction; check rounded-precision
  boundary cases with Holm/Bonferroni.
- **Sample size:** paired-design variance and correlation assumptions, not
  independent-group formulas.

## Cohort or longitudinal observational study

- **Temporality and eligibility:** exposure precedes outcome, cohort entry,
  immortal-time risk, and clear start of follow-up.
- **Exposure/outcome definitions:** dose, duration, category cut points,
  time-varying exposure, competing risks, and person-time denominators.
- **Confounding:** measured confounders, adjustment set, residual confounding,
  and whether causal language is proportionate to an observational design.
- **Selection and attrition:** loss to follow-up, informative censoring,
  differential missingness, and inverse-probability or sensitivity analyses.
- **Model assumptions:** proportional hazards, linearity, collinearity,
  overdispersion, and whether the effect measure matches the model.
- **Reporting:** STROBE-style flow, adjusted and unadjusted estimates, CIs,
  and calibration/hosmer-lemeshow where relevant.

## Case-control study

- **Sampling and matching:** source population, incident vs prevalent cases,
  control selection, matching factors, and matched analysis.
- **Measurement:** exposure ascertainment, recall bias, interviewer blinding,
  and exposure timing relative to outcome.
- **Odds ratio interpretation:** OR vs risk/rate ratio, baseline prevalence,
  and whether the conclusion treats OR as a direct risk.
- **Selection/spectrum bias:** control definition, exclusions, missing
  exposures, and representativeness.
- **Multiplicity and subgroups:** prespecified interactions and reporting.

## Cross-sectional or survey study

- **Sampling frame and response:** target population, sampling design,
  weights, nonresponse, and whether estimates generalize.
- **Design-based inference:** stratification, clustering, finite-population
  correction, and correct degrees of freedom.
- **Measures:** questionnaire validity/reliability, cut points, self-report
  bias, and consistency of variable definitions across tables.
- **Prevalence vs incidence:** cross-sectional data do not establish temporal
  order or incidence; causal wording is an overclaim.
- **Missing data:** item nonresponse, imputation, and denominator choices.

## Diagnostic accuracy or screening study

- **Target condition and reference standard:** definition, timing, blinding,
  and whether the reference standard was applied to all participants.
- **Partial/differential verification:** verification fraction by index-test
  result and by subgroup; unverified cells create uncertainty. Report bounds
  or verification-adjusted estimates; do not treat verified-only proportions
  as sensitivity/specificity without stating the conditioning.
- **2x2 arithmetic:** sensitivity = TP / (TP + FN) among all diseased;
  specificity = TN / (TN + FP) among all non-diseased; PPV/NPV depend on
  prevalence. Recomputed denominators must include verified and unverified
  participants as the bounds method requires.
- **Thresholds and spectrum:** cutoff prespecification, spectrum of disease,
  test reproducibility, and indeterminate results.
- **Clinical utility:** "rules in/rules out" requires predictive values or
  decision analysis with prevalence; accuracy alone does not establish it.
- **Reporting:** STARD-style flow diagram, CIs for accuracy estimates, and
  sample-size and verification assumptions.

## Systematic review or meta-analysis

- **Protocol and search:** question, databases, search dates, screening
  process, and eligibility criteria; absence of a protocol/reporting item is a
  transparency gap, not proof of a wrong result.
- **Risk of bias and extraction:** duplicate extraction, study-level
  appraisal, and outcome definitions across studies.
- **Synthesis:** fixed vs random effects, heterogeneity (`I^2`, `Q`, tau), and
  whether pooling is justified by clinical/methodological similarity.
- **Reporting bias and overlap:** publication bias, small-study effects,
  overlapping cohorts, and selective outcome reporting.
- **Certainty:** GRADE-style summary and whether conclusions match certainty;
  do not invent a pooled estimate when the inputs are absent.

## Prediction model or machine-learning study

- **Development vs validation:** training/validation/test separation, external
  validation, leakage of predictors or outcomes, and whether performance is
  reported on held-out data.
- **Model complexity and sample size:** events per variable, penalization,
  tuning, optimism correction, and calibration.
- **Performance:** discrimination (AUC) with CIs, calibration slope/intercept or
  curves, decision-curve utility, and subgroup performance.
- **Missing data and preprocessing:** imputation fitted inside resampling,
  scaling, and category handling.
- **Reporting:** full model specification, code/data availability, and
  TRIPOD-style reporting; do not infer clinical benefit from AUC alone.

## Other designs and single-arm reports

- **Single-arm/pre-post studies:** no concurrent comparator, regression to the
  mean, and confounding by time; within-arm change cannot establish
  superiority over another arm.
- **Case series/case reports:** denominator and selection unknown; descriptive
  claims only.
- **Qualitative/mixed methods:** sampling, coding, reflexivity, integration,
  and whether quantitative and qualitative conclusions are consistent.
- **Laboratory/preclinical:** randomization, blinding, sample-size
  justification, replication, and whether animal-to-human claims are bounded.

## Cross-cutting verification rules

- Match every numeric claim to its own denominator, unit, time point, and
  table column before recomputing; record operands, formula, result, and
  tolerance.
- When rounding prevents a threshold decision (for example Holm threshold
  `.05/3 = .016666...` with `p = .017` shown to 3 decimals), report the range
  and mark `not_checkable`/`needs_review` instead of declaring a pass/fail.
- When a required input is absent or extraction is limited, use
  `insufficient_evidence`/`not_checkable`, not a fabricated error.
- Prefer load-bearing findings (abstract, primary table, primary conclusion)
  and include `confirmed_ok` entries for checked facets that pass so coverage is
  visible without inflating defect counts.
