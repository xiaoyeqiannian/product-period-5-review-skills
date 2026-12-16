# Minimal invocation example (synthetic — NOT a case answer)

This example uses an invented, obviously-synthetic case to show the interface. It is
not derived from any official case and must never be submitted as a result.

## 1. Synthetic input

`/input/case.json` (abridged):

```json
{
  "case_id": "SYNTHETIC-DEMO-001",
  "task": "Audit citation support in the supplied note.",
  "files": ["note.txt"],
  "output_contract": {
    "case_id": "string",
    "status": "string",
    "findings": "list",
    "evidence_ledger": "list",
    "sources_checked": "list",
    "category_summary": "object",
    "uncertainties": "list",
    "change_log": "list",
    "limits": "string"
  }
}
```

`note.txt`:

```text
1  Treatment X reduced mortality in all adults [Smith 2019].
2  Smith 2019 studied 120 adults aged 65+ with heart failure; the
3  mortality difference was not statistically significant.
```

## 2. Build the ledger and scaffold

```bash
python3 scripts/build_evidence_ledger.py --case /input/case.json --out-dir /app/output
```

Produces `/app/output/evidence_ledger.json` with locators such as
`note.txt#L1-L3`, `/app/output/work/text/note.txt.txt`, and a contract-complete
`/app/output/result.json` scaffold (`status: needs_review`, everything unjudged).

## 3. Fill one finding (illustrative shape only)

```json
{
  "finding_id": "F-001",
  "category": "citation_support",
  "severity": "major",
  "status": "confirmed",
  "location": "note.txt#L1-L3",
  "excerpt": "Treatment X reduced mortality in all adults [Smith 2019].",
  "citation_or_source": "[Smith 2019]",
  "judgement": "The claim generalises the cited trial beyond its stated population and certainty.",
  "evidence": "Source line 2 restricts the sample to adults aged 65+ with heart failure; line 3 states the mortality difference was not statistically significant. Dimensions population, certainty overreach.",
  "revision": "Restrict the claim to the studied population and describe the result as non-significant.",
  "support_class": "partially_supported",
  "support_dimensions": ["population_sample", "certainty_quantification"]
}
```

## 4. Validate

```bash
python3 scripts/validate_result.py \
    --case /input/case.json \
    --result /app/output/result.json \
    --ledger /app/output/evidence_ledger.json
# RESULT VALID
```

If the excerpt is paraphrased or the locator is invented, the validator prints
`FAIL` and exits non-zero — by design.
