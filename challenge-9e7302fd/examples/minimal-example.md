# Minimal invocation example (illustrative ONLY)

This is a labeled rehearsal for demonstrating the input → call → output shape.
It is **not** a formal case, a hidden test, or a pre-written answer. Never copy
its `case_id`, findings, text, or numbers into a real review.

## Input files

`/input/case.json`:

```json
{
  "case_id": "EX-REHEARSAL-001",
  "task": "Review the statistical claim against the supplied table and report locatable findings.",
  "output_contract": ["case_id", "status", "findings", "coverage", "uncertainty"]
}
```

`/input/manuscript.md`:

```markdown
## Methods
We randomized 40 participants (20 per arm). The primary outcome was response at 4 weeks.
## Results
Table 1: 18/40 (45%) responded with treatment vs 9/40 (22.5%) with control; p = 0.03.
## Conclusion
The treatment clearly caused a significant improvement.
```

## Call

```bash
SKILL_DIR="${SKILL_DIR:-/skills/weekly-skill}"
mkdir -p /app/output
python3 "$SKILL_DIR/scripts/extract_sources.py" --input /input --out /app/output/extraction.json
python3 "$SKILL_DIR/scripts/build_scaffold.py" --input /input --out /app/output/result.json --extraction /app/output/extraction.json
# Read /app/output/extraction.json, /app/output/contract.json and the source files; apply passes A-F in SKILL.md.
python3 "$SKILL_DIR/scripts/validate_result.py" /app/output/result.json --case /input/case.json --extraction /app/output/extraction.json --strict-grounding
```

## Illustrative output (`/app/output/result.json`, excerpt)

```json
{
  "case_id": "EX-REHEARSAL-001",
  "status": "complete",
  "uncertainty": [],
  "summary": {
    "overall_assessment": "The numeric result matches Table 1, but the causal wording exceeds the design and the uncertainty/output-contract fields need explicit treatment.",
    "critical_count": 0,
    "major_count": 1,
    "minor_count": 0,
    "unassessable_count": 0
  },
  "findings": [
    {
      "finding_id": "F-001",
      "facet": "results_reporting",
      "lens": "argument_chain",
      "category": "error",
      "severity": "major",
      "status": "confirmed",
      "location": "Conclusion, sentence 1",
      "evidence": {
        "source_file": "manuscript.md",
        "excerpt": "The treatment clearly caused a significant improvement.",
        "evidence_status": "available"
      },
      "judgment": "A randomized comparison with a single p-value does not establish 'clearly caused' without blinding and a broader causal design; the conclusion overstates the evidence.",
      "impact": "Readers may overstate causal certainty and ignore uncertainty.",
      "revision_action": "Use proportionate association wording, report the effect size with a confidence interval, and state the design limitations.",
      "verification": "Design: randomized 40 participants; result: 18/40 (45%) vs 9/40 (22.5%), p = 0.03 (Table 1). A single p-value does not establish causation; verify the confidence interval is reported.",
      "confidence": "high"
    }
  ],
  "coverage": {
    "facets": {
      "research_design": {"status": "checked", "issues": []},
      "variable_definitions": {"status": "checked", "issues": []},
      "statistical_methods": {"status": "partial", "issues": ["confidence interval not reported"]},
      "sample_size_power": {"status": "not_checkable", "issues": []},
      "results_reporting": {"status": "checked", "issues": []}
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
  "evidence_index": [
    {"location": "Results, Table 1", "source_file": "manuscript.md", "excerpt": "18/40 (45%) responded with treatment vs 9/40 (22.5%) with control; p = 0.03.", "evidence_status": "available"}
  ],
  "not_checked": [
    {"item": "sample-size justification", "reason": "no power calculation supplied", "needed_input": "target effect size, alpha, power, and planned N"}
  ],
  "change_log": [
    {"time": "2026-01-01T00:00:00Z", "action": "fresh checklist run", "files": ["manuscript.md"]}
  ],
  "limitations": ["Illustrative rehearsal only; not a formal case."],
  "self_check": {
    "all_findings_have_location": true,
    "all_findings_have_category_and_severity": true,
    "uncertainty_marked": true,
    "source_files_read": ["manuscript.md"]
  }
}
```

Note that the example `output_contract` asks for `uncertainty`: the run keeps
that top-level field (`[]`) AND the full schema. In a real case, populate any
extra contract field honestly; the scaffold and validator handle field
presence, but the review content is your responsibility.

For a fuller synthetic case (diagnostic accuracy with partial verification,
wrong denominators, bounds, mixed categories, `confirmed_ok`, and requirement
traceability), see `examples/worked-example.md`.
