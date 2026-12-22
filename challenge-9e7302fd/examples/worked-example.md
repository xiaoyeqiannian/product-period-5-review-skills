# Worked example: synthetic diagnostic-accuracy review

This is a **labeled synthetic worked example** for documentation and
calibration only. It is not an organizer case, not a hidden test, and not a
pre-written answer. Never copy its `case_id`, text, numbers, or findings into a
real review.

The example shows the complete path: input files -> helper commands -> a
contract-complete `result.json` -> strict validation. It deliberately includes
several finding categories/severities, `confirmed_ok` coverage, runtime extra
field `uncertainty`, `not_checkable` bounds, and requirement traceability.

## Synthetic input files

`/input/case.json`:

```json
{
  "case_id": "EX-WORKED-2026-001",
  "title": "Synthetic triage accuracy audit (worked example)",
  "output_contract": ["case_id", "status", "findings", "coverage", "summary", "uncertainty", "change_log"]
}
```

`/input/task.md`:

```text
Review the supplied synthetic manuscript before publication. Cover research design, variable definitions, statistical methods, sample size and power, and results reporting; distinguish errors from missing information, record uncertainty and unchecked items, and write result.json according to case.json.
```

`/input/manuscript.md`:

```markdown
# Triage test accuracy (synthetic worked example)

## Methods
We enrolled 200 adults with suspected infection. The index test was positive in 120 and negative in 80.
Reference standard results were available for 100 of 120 test-positive and 20 of 80 test-negative participants.
Sensitivity was 90/100 = 90.0% among test-positive participants with a reference result; specificity was 18/20 = 90.0% among test-negative participants with a reference result.
We planned 150 participants to give 80% power for sensitivity 85% versus 70%.

## Results
Table 1: Positive test: 90 confirmed cases, 10 ruled out; negative test: 2 confirmed cases, 18 ruled out.
The test accurately rules in and rules out infection.
Sensitivity was 95% in men and 80% in women (p = 0.04 for each comparison).
```

## Helper commands

```bash
SKILL_DIR="${SKILL_DIR:-/skills/weekly-skill}"
mkdir -p /app/output
python3 "$SKILL_DIR/scripts/extract_sources.py" --input /input --out /app/output/extraction.json
python3 "$SKILL_DIR/scripts/build_scaffold.py" --input /input --out /app/output/result.json --extraction /app/output/extraction.json
python3 "$SKILL_DIR/scripts/audit_checks.py" --extraction /app/output/extraction.json --out /app/output/audit.json
# Read extraction.json, contract.json, audit.json and manuscript.md; apply passes A-E.
python3 "$SKILL_DIR/scripts/validate_result.py" /app/output/result.json --case /input/case.json --extraction /app/output/extraction.json --strict-grounding
```

## Review summary

| ID | Facet / lens | Category / severity | Main point |
|-|-|-|-|
| W1 | results_reporting / statistical_reporting | error / critical | Specificity uses test-negative-only denominator; verified-only specificity is 18/28 = 64.3%, bounds 64.3%-72.2%, below the claimed 90.0% |
| W2 | results_reporting / statistical_reporting | error / major | Sensitivity uses test-positive-only denominator; verified-only sensitivity is 90/92 = 97.8%, bounds 59.2%-98.2%, so 90/100 is not sensitivity |
| W3 | research_design / method_design | error / major | Differential partial verification (83.3% vs 25.0%) with no verification mechanism or adjusted analysis |
| W4 | results_reporting / argument_chain | insufficient_evidence / major | "Rules in/rules out" claim lacks predictive values and prevalence |
| W5 | sample_size_power / statistical_reporting | insufficient_evidence / major | Power assumptions missing; 200 enrolled, 120 verified |
| W6 | results_reporting / argument_chain | error / major | Separate subgroup p-values are not an interaction test; subgroup counts missing |
| W7 | results_reporting / academic_norms | reporting_or_norm / minor | No 95% CIs or STARD-style flow for verified/unverified participants |
| W8 | results_reporting / fact_check | confirmed_ok / suggestion | Table 1 verified counts reconcile: 90+10=100 and 2+18=20 |

Summary counts: critical 1, major 5, minor 1, unassessable 0.

## Illustrative output (`/app/output/result.json`)

```json
{
  "case_id": "EX-WORKED-2026-001",
  "status": "partial",
  "uncertainty": [
    {
      "item": "Exact sensitivity and specificity under partial verification",
      "reason": "Reference standard results are missing for 20 test-positive and 60 test-negative participants.",
      "needed_input": "Complete reference-standard results or a prespecified verification-adjusted analysis."
    },
    {
      "item": "Sample-size power",
      "reason": "alpha, sidedness, target-condition prevalence, and expected verification fraction are not reported.",
      "needed_input": "Full power calculation inputs."
    }
  ],
  "summary": {
    "overall_assessment": "The reported accuracy estimates use wrong denominators, partial verification is differential, and the clinical-utility and subgroup claims exceed the supplied data.",
    "critical_count": 1,
    "major_count": 5,
    "minor_count": 1,
    "unassessable_count": 0
  },
  "coverage": {
    "facets": {
      "research_design": {
        "status": "partial",
        "issues": ["W3"],
        "checked": ["Enrollment and index-test/reference counts are described."],
        "not_checkable_reason": "Verification mechanism for the 80 unverified participants is not reported."
      },
      "variable_definitions": {
        "status": "checked",
        "issues": [],
        "checked": ["Index test positivity and reference standard categories are described in the Methods."]
      },
      "statistical_methods": {
        "status": "partial",
        "issues": ["W2"],
        "not_checkable_reason": "Reference standard missing for 80/200 participants; exact accuracy is not identified."
      },
      "sample_size_power": {
        "status": "partial",
        "issues": ["W5"],
        "not_checkable_reason": "Power assumptions (alpha, sidedness, prevalence, verification fraction) are missing."
      },
      "results_reporting": {
        "status": "checked",
        "issues": ["W1", "W4", "W6", "W7", "W8"],
        "checked": ["Table 1 verified counts reconcile with the stated verification denominators."]
      }
    },
    "lenses": {
      "fact_check": "checked",
      "citation_support": "not_checkable",
      "method_design": "checked",
      "statistical_reporting": "checked",
      "argument_chain": "checked",
      "academic_norms": "checked"
    }
  },
  "findings": [
    {
      "finding_id": "W1",
      "facet": "results_reporting",
      "lens": "statistical_reporting",
      "category": "error",
      "severity": "critical",
      "status": "confirmed",
      "location": "Results, paragraph 2; Methods, paragraph 2",
      "evidence": {
        "source_file": "manuscript.md",
        "excerpt": "specificity was 18/20 = 90.0% among test-negative participants with a reference result.",
        "evidence_status": "available"
      },
      "judgment": "The reported specificity uses test-negative participants with a reference result as the denominator. Specificity is the proportion of all non-diseased participants who test negative.",
      "impact": "Specificity is overstated; the claim that the test accurately rules out infection is unsupported.",
      "revision_action": "Recompute specificity among all non-diseased participants, report verified-only estimates with partial-verification bounds, and add 95% confidence intervals.",
      "verification": "Verified 2x2 cells from Table 1: TP=90, FP=10, FN=2, TN=18. Verified non-diseased=FP+TN=10+18=28, so verified-only specificity=TN/(TN+FP)=18/28=64.3%, not 18/20=90.0%. With 20 unverified test-positive and 60 unverified test-negative participants, the best case (all unverified participants non-diseased) gives TN=18+60=78 among 10+18+20+60=108 non-diseased, 78/108=72.2%; the worst case (all unverified participants diseased) gives 18/28=64.3%. Range 64.3%-72.2%; maximum 72.2% < 90.0%; tolerance 0.1 percentage point.",
      "confidence": "high"
    },
    {
      "finding_id": "W2",
      "facet": "results_reporting",
      "lens": "statistical_reporting",
      "category": "error",
      "severity": "major",
      "status": "confirmed",
      "location": "Methods, paragraph 2",
      "evidence": {
        "source_file": "manuscript.md",
        "excerpt": "Sensitivity was 90/100 = 90.0% among test-positive participants with a reference result;",
        "evidence_status": "available"
      },
      "judgment": "The reported sensitivity conditions on a positive index test and a verified reference result. Sensitivity is the proportion of all diseased participants who test positive, so 90/100 is not a sensitivity estimate.",
      "impact": "Sensitivity is misestimated and cannot be compared with other tests without recomputation.",
      "revision_action": "Recompute sensitivity among all participants with the target condition (verified cases plus sensitivity bounds for unverified participants) and remove the test-positive-only denominator.",
      "verification": "Verified cells from Table 1: TP=90 (positive, confirmed), FN=2 (negative, confirmed), FP=10, TN=18. Verified-only sensitivity=TP/(TP+FN)=90/(90+2)=90/92=97.8%, not 90/100=90.0%. With 20 unverified test-positive and 60 unverified test-negative participants, the best case (all unverified test-positive diseased, unverified test-negative non-diseased) gives (90+20)/(90+20+2)=110/112=98.2%; the worst case (unverified test-positive non-diseased, unverified test-negative diseased) gives 90/(90+2+60)=90/152=59.2%. Exact sensitivity is not identified under partial verification (not_checkable); tolerance 0.1 percentage point.",
      "confidence": "high"
    },
    {
      "finding_id": "W3",
      "facet": "research_design",
      "lens": "method_design",
      "category": "error",
      "severity": "major",
      "status": "confirmed",
      "location": "Methods, paragraph 1",
      "evidence": {
        "source_file": "manuscript.md",
        "excerpt": "Reference standard results were available for 100 of 120 test-positive and 20 of 80 test-negative participants.",
        "evidence_status": "available"
      },
      "judgment": "Verification is partial and differential by index-test result: 100/120=83.3% of test-positive participants vs 20/80=25.0% of test-negative participants were verified, and no verification mechanism or adjusted analysis is reported.",
      "impact": "Accuracy estimates are biased by differential verification and 80 of 200 participants cannot be classified.",
      "revision_action": "Report the participant flow, explain why verification differed by test result, and add a verification-adjusted analysis or explicit best/worst-case bounds.",
      "verification": "100/120=0.8333=83.3%; 20/80=0.25=25.0%; difference 58.3 percentage points; 80/200=40.0% lack reference results. Tolerance 0.1 percentage point. Without a supplied verification model, only the bounds in W1/W2 are computed; the direction of bias beyond those bounds is not identified (not_checkable).",
      "confidence": "high"
    },
    {
      "finding_id": "W4",
      "facet": "results_reporting",
      "lens": "argument_chain",
      "category": "insufficient_evidence",
      "severity": "major",
      "status": "confirmed",
      "location": "Results, paragraph 2",
      "evidence": {
        "source_file": "manuscript.md",
        "excerpt": "The test accurately rules in and rules out infection.",
        "evidence_status": "available"
      },
      "judgment": "The claim that the test rules in and rules out infection requires predictive values (PPV/NPV) or decision analysis with the target-condition prevalence. The manuscript reports neither prevalence nor predictive values, and partial verification leaves 40.0% of participants unverified.",
      "impact": "Clinicians may overestimate the clinical utility of the test.",
      "revision_action": "Remove the clinical-utility claim or report PPV/NPV with prevalence and confidence intervals, plus a verification-adjusted analysis.",
      "verification": "PPV/NPV cannot be computed from the supplied cells without target-condition prevalence; 80/200=40.0% lack reference results. No prevalence or predictive-value estimate appears in the manuscript (not_checkable); do not invent a prevalence. Tolerance not applicable.",
      "confidence": "high"
    },
    {
      "finding_id": "W5",
      "facet": "sample_size_power",
      "lens": "statistical_reporting",
      "category": "insufficient_evidence",
      "severity": "major",
      "status": "confirmed",
      "location": "Methods, paragraph 3",
      "evidence": {
        "source_file": "manuscript.md",
        "excerpt": "We planned 150 participants to give 80% power for sensitivity 85% versus 70%.",
        "evidence_status": "available"
      },
      "judgment": "The power claim omits alpha, sidedness, the exact test/comparison, target-condition prevalence, and expected verification fraction. Although 200 were enrolled, only 120 had reference results, so neither the planned power nor the achieved precision can be verified.",
      "impact": "The study may be underpowered for its accuracy aims and the sample-size justification is not reproducible.",
      "revision_action": "Report the full power assumptions and the verification-adjusted effective sample, and state observed precision.",
      "verification": "Planned N=150; enrolled N=200; verified N=120 (120/200=60.0%). The manuscript supplies none of alpha, sidedness, target-condition prevalence, or expected verification fraction, so the 150-participant power calculation cannot be reproduced (not_checkable). Tolerance not applicable.",
      "confidence": "medium"
    },
    {
      "finding_id": "W6",
      "facet": "results_reporting",
      "lens": "argument_chain",
      "category": "error",
      "severity": "major",
      "status": "confirmed",
      "location": "Results, paragraph 3",
      "evidence": {
        "source_file": "manuscript.md",
        "excerpt": "Sensitivity was 95% in men and 80% in women (p = 0.04 for each comparison).",
        "evidence_status": "available"
      },
      "judgment": "Separate subgroup comparisons do not test whether sensitivity differs by sex. The claim requires an interaction test with multiplicity control, and subgroup counts are not reported, so the difference cannot be verified.",
      "impact": "Readers may overstate a sex-specific difference that may be chance or confounding.",
      "revision_action": "Report subgroup denominators and events, an interaction test with a confidence interval, and prespecify subgroups or label them exploratory with multiplicity control.",
      "verification": "The excerpt reports p=0.04 for each comparison and no interaction statistic; n and event counts by sex are absent, so the 95%-80%=15 percentage-point subgroup difference cannot be recomputed or tested (not_checkable). Separate-test p-values are not an interaction p-value; tolerance not applicable.",
      "confidence": "high"
    },
    {
      "finding_id": "W7",
      "facet": "results_reporting",
      "lens": "academic_norms",
      "category": "reporting_or_norm",
      "severity": "minor",
      "status": "confirmed",
      "location": "Methods, paragraph 1",
      "evidence": {
        "source_file": "manuscript.md",
        "excerpt": "We enrolled 200 adults with suspected infection.",
        "evidence_status": "available"
      },
      "judgment": "The report lacks 95% confidence intervals for the accuracy estimates and a STARD-style participant flow separating verified and unverified participants.",
      "impact": "Readers cannot judge the precision of the estimates or reproduce the verification flow.",
      "revision_action": "Add 95% confidence intervals, a STARD flow diagram, and a list of indeterminate or missing reference results.",
      "verification": "The manuscript text contains no confidence interval and reports only the point estimates 90.0% and 90.0%; 120 of 200 (60.0%) participants have reference results. Wording recommendation only; tolerance not applicable.",
      "confidence": "high"
    },
    {
      "finding_id": "W8",
      "facet": "results_reporting",
      "lens": "fact_check",
      "category": "confirmed_ok",
      "severity": "suggestion",
      "status": "confirmed",
      "location": "Results, Table 1; Methods, paragraph 1",
      "evidence": {
        "source_file": "manuscript.md",
        "excerpt": "Table 1: Positive test: 90 confirmed cases, 10 ruled out; negative test: 2 confirmed cases, 18 ruled out.",
        "evidence_status": "available"
      },
      "judgment": "The verified 2x2 counts reconcile with the stated verification denominators: 90+10=100 of 120 test-positive and 2+18=20 of 80 test-negative participants were verified.",
      "impact": "No discrepancy in verified counts; these cells are the basis for the corrected accuracy calculations.",
      "revision_action": "Keep the Table 1 verified counts and add the unverified cells and denominators to complete the flow.",
      "verification": "90+10=100 (matches 100/120 verified test-positive); 2+18=20 (matches 20/80 verified test-negative); 100+20=120 of 200 total verified (60.0%). Tolerance 0.",
      "confidence": "high"
    }
  ],
  "evidence_index": [
    {"location": "Methods, paragraph 2", "source_file": "manuscript.md", "excerpt": "specificity was 18/20 = 90.0% among test-negative participants with a reference result.", "evidence_status": "available"},
    {"location": "Methods, paragraph 2", "source_file": "manuscript.md", "excerpt": "Sensitivity was 90/100 = 90.0% among test-positive participants with a reference result;", "evidence_status": "available"},
    {"location": "Methods, paragraph 1", "source_file": "manuscript.md", "excerpt": "Reference standard results were available for 100 of 120 test-positive and 20 of 80 test-negative participants.", "evidence_status": "available"},
    {"location": "Results, paragraph 2", "source_file": "manuscript.md", "excerpt": "The test accurately rules in and rules out infection.", "evidence_status": "available"},
    {"location": "Methods, paragraph 3", "source_file": "manuscript.md", "excerpt": "We planned 150 participants to give 80% power for sensitivity 85% versus 70%.", "evidence_status": "available"},
    {"location": "Results, paragraph 3", "source_file": "manuscript.md", "excerpt": "Sensitivity was 95% in men and 80% in women (p = 0.04 for each comparison).", "evidence_status": "available"},
    {"location": "Methods, paragraph 1", "source_file": "manuscript.md", "excerpt": "We enrolled 200 adults with suspected infection.", "evidence_status": "available"},
    {"location": "Results, Table 1", "source_file": "manuscript.md", "excerpt": "Table 1: Positive test: 90 confirmed cases, 10 ruled out; negative test: 2 confirmed cases, 18 ruled out.", "evidence_status": "available"}
  ],
  "not_checked": [
    {
      "item": "Exact sensitivity, specificity, PPV, and NPV",
      "reason": "Reference standard missing for 80/200 participants and no target-condition prevalence is supplied.",
      "needed_input": "Complete reference-standard results and target-condition prevalence."
    },
    {
      "item": "Sample-size power calculation",
      "reason": "Power assumptions are not supplied.",
      "needed_input": "alpha, sidedness, expected sensitivity comparison, prevalence, and verification fraction."
    },
    {
      "item": "Citation support",
      "reason": "No cited references are supplied with the synthetic manuscript.",
      "needed_input": "Full text of cited sources, if any."
    }
  ],
  "change_log": [
    {"time": "2026-12-22T00:00:00Z", "action": "extract_sources.py decoded case.json, task.md, and manuscript.md", "files": ["case.json", "task.md", "manuscript.md"]},
    {"time": "2026-12-22T00:00:05Z", "action": "contract_probe.py and build_scaffold.py wrote contract.json and initial result.json preserving uncertainty", "files": ["case.json", "task.md"]},
    {"time": "2026-12-22T00:00:10Z", "action": "audit_checks.py reviewed arithmetic candidates; Table 1 fractions recomputed", "files": ["manuscript.md"]},
    {"time": "2026-12-22T00:00:20Z", "action": "wrote findings W1-W8 from manuscript.md only", "files": ["manuscript.md"]},
    {"time": "2026-12-22T00:00:25Z", "action": "validate_result.py --strict-grounding passed", "files": ["manuscript.md"]}
  ],
  "limitations": [
    "Synthetic worked example for documentation only; not a real case or hidden test.",
    "Reference standard unavailable for 80/200 participants; exact accuracy is not identified.",
    "No external references or raw verification data supplied; citation and verification-mechanism checks are not_checkable."
  ],
  "self_check": {
    "all_findings_have_location": true,
    "all_findings_have_category_and_severity": true,
    "uncertainty_marked": true,
    "source_files_read": ["manuscript.md"],
    "requirement_traceability": [
      {"requirement": "research design", "mapped_to": ["W3"]},
      {"requirement": "variable definitions", "mapped_to": ["coverage.facets.variable_definitions (checked; no issue)"]},
      {"requirement": "statistical methods", "mapped_to": ["W1", "W2", "W3"]},
      {"requirement": "sample size and power", "mapped_to": ["W5"]},
      {"requirement": "results reporting", "mapped_to": ["W1", "W2", "W4", "W6", "W7", "W8"]},
      {"requirement": "distinguish errors from missing information", "mapped_to": ["W1/W2/W6 error; W4/W5 insufficient_evidence; W7 reporting_or_norm"]},
      {"requirement": "uncertainty", "mapped_to": ["uncertainty", "limitations", "not_checked"]},
      {"requirement": "unchecked items", "mapped_to": ["not_checked", "limitations"]},
      {"requirement": "result.json according to case.json", "mapped_to": ["case_id", "status", "findings", "coverage", "summary", "uncertainty", "change_log"]}
    ]
  }
}
```

## What to notice

- **Wrong denominator vs arithmetic:** `90/100 = 90.0%` is arithmetically
  correct, but the denominator is wrong for sensitivity; `18/20 = 90.0%` is
  arithmetically correct, but the denominator is wrong for specificity. Bounds
  show specificity cannot reach 90.0% even in the best case, while sensitivity
  remains indeterminate (not_checkable) rather than falsely called impossible.
- **Partial verification is differential:** verification fractions 83.3% vs
  25.0% are computed from the same counts, and the unverified cells are kept
  visible.
- **Category calibration:** wrong denominators/claims are `error`; missing
  prevalence/predictive values and power assumptions are
  `insufficient_evidence`; missing CIs/flow is `reporting_or_norm`; the
  reconciled counts are `confirmed_ok` with `suggestion` severity.
- **Runtime contract:** the extra `uncertainty` field from `case.json` is
  present and populated; `not_checked`, `limitations`, `change_log`, and
  requirement traceability keep the report auditable.
- **Validation:** the JSON above is validated locally with
  `validate_result.py --case ... --extraction ... --strict-grounding`
  (exit 0). In Harbor, the same checks run against the actual `/input` files.
