# Synthetic case library (calibration and reuse)

These are **synthetic, anonymized calibration cases** created for local testing
and reviewer training. They are not the organizer's inputs, not hidden test
cases, and not pre-written answers. Never copy a case identifier, wording, or
finding into a real review; use the patterns to recognize a trigger, choose the
right category/severity, and respect the no-overclaim boundary.

Each entry shows: synthetic trigger -> what a good review should establish ->
treatment and boundary. Cross references: `references/defect-patterns.md`,
`references/study-design-checklists.md`, `references/severity-rubric.md`.

## Part 1: Scientific review patterns

### C1. Noninferiority co-primary boundary (failed joint criterion)

- **Synthetic trigger:** a locked protocol says noninferiority requires both
  ITT and PP 95% CI lower bounds to be **strictly greater** than `-2.0` at
  table precision; the abstract says both analysis sets prove noninferiority
  and the abstract also claims confirmed superiority. Table: ITT `1.4 [0.2,
  2.6]`, PP `0.8 [-2.0, 3.6]`; protocol says superiority is exploratory only.
- **Correct review:** `error` + `critical` on the main claim. Check the joint
  criterion: `ITT lower 0.2 > -2.0` passes; `PP lower -2.0` is equal, not
  strictly greater, so the joint criterion fails and the abstract's "both
  prove noninferiority" is contradicted. A separate `major` finding covers the
  confirmatory superiority wording: the protocol restricts superiority to
  exploratory, and the PP interval crosses zero.
- **Boundary:** do not call the result "inferior" (a failed noninferiority
  criterion is not proof of inferiority), do not invent a p-value, and do not
  require a different analysis than the protocol's own rule.

### C2. Individual MID used as a between-group threshold

- **Synthetic trigger:** the discussion says an individual within-person
  3-point improvement threshold (from a cited reference) makes the observed
  between-group difference clinically important.
- **Correct review:** `error` + `major` under citation/fact check, quoting the
  manuscript claim and the supplied source text that defines the threshold as
  individual-level and gives no between-group MID. Recommend withdrawing the
  claim and separating responder thresholds from group contrasts.
- **Boundary:** if the cited source is not supplied, citation support is
  `not_checkable`, not an error; do not invent the missing reference.

### C3. Group-mean imputation of a missing outcome

- **Synthetic trigger:** 8 of 200 participants miss the final outcome and are
  imputed by group mean; conventional CIs are reported as if observed.
- **Correct review:** `reporting_or_norm` or `insufficient_evidence` + `major`
  (depending on whether the imputation is presented as a method flaw or a
  missing sensitivity analysis): mean imputation shrinks within-group variance
  and can make intervals too narrow; report number/pattern of missingness,
  imputation model, variance treatment, and sensitivity analysis under
  alternative assumptions.
- **Boundary:** do not assert a specific missingness mechanism from a bare
  mention of device failure; state what cannot be verified.

### C4. Pre-specified analysis population mismatch / unexplained PP exclusions

- **Synthetic trigger:** PP excludes 8 participants only "because of missing
  outcomes"; no adherence or protocol-deviation criteria are supplied.
- **Correct review:** `insufficient_evidence` + `major`: the PP definition and
  exclusion flow cannot be verified; list required inputs (ITT/PP definitions,
  per-arm flow, reasons). If the count arithmetic itself disagrees with the
  flow, make that a separate `error`.
- **Boundary:** missing details alone are not an error; contradictory counts
  are.

### C5. Sample-size arithmetic passes, basis missing

- **Synthetic trigger:** target 90 per arm with a 10% dropout allowance and
  200 randomized; the arithmetic `90/(1-0.10)=100`, `2*100=200` checks out,
  but no effect size, alpha, sidedness, or power assumptions are given for the
  noninferiority margin.
- **Correct review:** a `confirmed_ok` entry can record the arithmetic match,
  while a separate `insufficient_evidence` (minor/major) records the missing
  power basis. Do not call the arithmetic wrong.
- **Boundary:** an underpowered/unknown-power study is not automatically
  "negative"; post-hoc power from observed p is not informative.

### C6. Clustered school comparison analyzed with an independent z test

- **Synthetic trigger:** four schools of 50 students; two schools receive the
  program (70/100 above threshold) and two do not (50/100); the paper reports a
  two-proportion z test `p = 0.004` and a causal claim. A CSV gives
  below/exactly/above threshold counts. Baseline reading resources were not
  collected.
- **Correct review:**
  - Verify the threshold first: include `exactly 80`, giving 70/100 vs 50/100
    (strictly above 80 would give 47/100 vs 49/100, so do not "correct" the
    table incorrectly). The pooled z is `(0.70-0.50)/sqrt(0.6*0.4*(1/100+1/100))
    = 2.887`, two-sided `p ~= 0.0039`, so the arithmetic reproduces the naive
    test.
  - Then flag the design error (`error` + `critical`): allocation/analysis is
    clustered in four schools; the independent-student test ignores
    intra-cluster correlation and cluster-level degrees of freedom. Point to
    design effect `1 + (m - 1) * rho` and cluster-robust/permutation analysis.
  - A separate `major` finding covers the causal claim and unmeasured
    confounding (school self-selection, baseline reading resources not
    collected).
  - A subgroup claim "girls p = 0.02, boys p = 0.21" is not evidence of a
    gender difference: require an interaction test and multiplicity control.
  - Passing the individual-level target N does not guarantee cluster-level
    power.
- **Boundary:** do not misreport the table because of a threshold convention;
  do not invent an ICC value if not supplied; state that the design effect
  cannot be computed without `rho`.

### C7. Rounded p-values at a Holm boundary

- **Synthetic trigger:** three paired tests, Holm alpha `.05`, raw p shown to
  3 decimals: `X .017`, `Y .024`, `Z .041`; the raw data file is empty; the
  paper claims "two of three significant" or lists an ordering.
- **Correct review:** `insufficient_evidence`/`needs_review` + `major` on the
  multiplicity decision. Holm thresholds are `.05/3 = .016666...`,
  `.05/2 = .025`, `.05/1 = .05`. `X = .017` displayed to 3 decimals lies in
  `[.0165, .0175)`, which straddles `.01667`; if `X` fails, ordered testing
  stops and all three fail; if `X` passes, both `Y` and `Z` also pass their
  thresholds. Report both branches and request exact raw p-values or the empty
  raw file.
- **Boundary:** do not declare a definitive "significant" or "not significant"
  verdict from rounded values; compute only when input precision resolves the
  boundary.

### C8. Below-detection-limit values set to zero

- **Synthetic trigger:** a paired biomarker analysis sets values below the
  detection limit to zero and compares 30 fixed pairs; no prior power
  calculation and no effect sizes/intervals are reported.
- **Correct review:** separate findings: (a) `insufficient_evidence` or
  `reporting_or_norm` on the zero substitution and missing sensitivity
  analysis (left-censoring, limit value); (b) `reporting_or_norm` + `major` on
  missing effect sizes/CIs and a discussion that cites an unsupplied reference
  for "practical meaning" (`citation_support` `not_checkable`); (c) paired
  design is appropriate if the pairing is real, but 30 fixed pairs is not
  evidence of sufficient power (`recommendation`/`suggestion`, not an error).
- **Boundary:** do not treat a below-limit value as a measured zero or claim a
  specific bias direction without the limit and distribution.

### C9. DOCX tracked changes and footnote test specification

- **Synthetic trigger:** a DOCX contains deleted tracked-change text with an
  old p-value, and a footnote states that the reported test was one-sided.
- **Correct review:** use current text only (exclude deleted revisions); quote
  the footnote with its locator; re-evaluate the p-value decision under the
  stated sidedness only if the test statistic/df suffice. A discrepancy between
  abstract and current table is an `error`; a footnote that resolves ambiguity
  is evidence, not a defect.
- **Boundary:** never cite deleted revision text as the current value; if the
  extractor warns about tracked changes, state how you handled it.

### C10. XLSX formula vs cached value conflict

- **Synthetic trigger:** a workbook cell displays a cached p-value or
  percentage, but the stored formula (with referenced cells) would compute a
  different value; sheet order differs from file order.
- **Correct review:** evaluate the formula from referenced cells, report
  `consistent`, `mismatch`, `no_cached_value`, or `not_evaluated`; if a
  mismatch drives a reported conclusion, make the contradiction its own
  `error` with cell coordinates and both operands. Use sheet names, not XML
  order.
- **Boundary:** a stale cache is not automatically a scientific error unless
  it changes a reported claim; state the computation and tolerance.

### C11. Mixed text/image PDF page merge

- **Synthetic trigger:** a PDF has text pages and scanned image pages; OCR is
  available only for some pages.
- **Correct review:** cite true page numbers with `(OCR)` markers; report pages
  that could not be transcribed in `pages_without_text`/`limitations`; do not
  invent content or page numbers for unreadable pages.
- **Boundary:** low-confidence OCR is a limitation, not a contradiction.

### C12. Empty supplied file and missing external standard

- **Synthetic trigger:** an input attachment is 0 bytes, and the discussion
  cites an external guideline `[3]` for a threshold without supplying it.
- **Correct review:** record the empty file in extraction/`not_checked` (no
  content may be inferred); mark citation support `not_checkable`/`unassessable`
  with what is needed. If another claimed conclusion depends on the empty file,
  mark it `insufficient_evidence`, not an error.
- **Boundary:** do not fabricate the missing standard's version or threshold;
  an empty file is not proof that the authors omitted it from the study.

## Part 2: Extraction fidelity negative controls

These controls exercise deterministic extraction and validation, not scientific
judgment. They were run twice per arm with identical results locally.

| Control | Before | After | Correct review behavior |
|-|-|-|-|
| `plain.tsv` (tab header, comma inside a note cell) | delimiter `,`, widths `[2,2,2]`, `matches=false` | delimiter tab, widths `[3,3,3]`, `matches=true`, warning about TSV header conflict | preserve the declared tab columns; report the conflict warning to the reviewer |
| `comma.tsv` (comma-separated with a note column) | delimiter `,`, widths `[3,3,3]` | same columns plus warning that no tab separator was found | do not silently change CSV columns; keep the warning visible |
| `plain.csv`, `single.tsv`, `wrapped.csv`, `wrapped.tsv` | expected delimiter and widths | unchanged | no false delimiter switch |
| Tracked-change DOCX | deleted text could leak from XML | current text only + tracked-change warning; footnotes appended | review current text; cite footnote locators |
| XLSX formulas | cached values only | formula and cached value, shared-formula translation, formula audit statuses | recompute referenced cells before trusting a cached claim |
| Mixed PDF | page-mapping could fabricate page 1 | true `pdftotext` pages or explicit unverified fallback; OCR text-empty pages in order | cite only verified page locators |

## How to reuse this library

- **Calibration:** read a case sketch, write your own finding vector
  (`facet`, `lens`, `category`, `severity`) before reading the correct review,
  then compare reasoning and verification arithmetic.
- **Regression:** combine a sketch with `examples/worked-example.md` and the
  helper scripts to test extraction, contract probing, and validation on
  synthetic inputs.
- **Boundaries:** every entry records a no-overclaim boundary; when a new case
  lacks the trigger or the required input, use `not_checkable`/
  `insufficient_evidence` rather than forcing a finding.
- **Attribution:** these cases are synthetic; they are not official scores,
  hidden cases, or evidence about any named real study.
