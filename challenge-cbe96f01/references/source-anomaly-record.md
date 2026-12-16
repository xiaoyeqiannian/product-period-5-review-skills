# Source anomaly record

Use one record for each observed source identity or publication-state anomaly. This is a blank runtime worksheet, not a test answer.

```yaml
anomaly_id: SA-<sequential-id>
source_file: <exact supplied file name>
observed_identifiers:
  - <DOI, title/version string, or other identifier exactly as supplied>
locator: <existing ledger locator, or file-level identifier when no finer locator exists>
anomaly_type: preprint_published_mismatch | correction | retraction | superseded_version | conflicting_metadata | unavailable_record
observation: <verbatim or tightly bounded description of what was observed>
affected_claim_ids:
  - <claim inventory id>
reliability_before: verified | conflict | unavailable | needs_review
reliability_after: verified | conflict | unavailable | needs_review
dependent_support_action: keep | downgrade_to_indeterminate | recheck_source | mark_needs_review
recovery_action: <specific supplied record or parser/lookup step required>
recorded_at: <UTC timestamp>
```

Do not infer an anomaly from a venue name, author name, or DOI-like string alone. If the supplied materials do not resolve the identity, use `conflicting_metadata` or `unavailable_record`, preserve both identifiers, and downgrade dependent citation judgements to `indeterminate`.

## Integrity invariant

Every `affected_claim_ids` entry in a `source_anomaly` change-log record must match a
`finding_id` present in the same result. An anomaly with no corresponding finding is
rejected, including when the findings list is empty. This prevents provenance
records from naming claims that were never observed or reported.
