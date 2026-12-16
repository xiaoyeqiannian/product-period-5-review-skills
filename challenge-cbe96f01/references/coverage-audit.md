# Seven-family coverage audit

Complete this blank worksheet once per runtime case after reading the ledger and
claim inventory. It records inspection coverage only. It contains no expected
finding or case-specific answer.

| category | inspected sections / locators | outcome | finding IDs or reason | recovery action |
|---|---|---|---|---|
| fact_verification |  | checked_clear / issues_found / not_applicable / not_run |  |  |
| citation_support |  | checked_clear / issues_found / not_applicable / not_run |  |  |
| source_reliability |  | checked_clear / issues_found / not_applicable / not_run |  |  |
| evidence_location |  | checked_clear / issues_found / not_applicable / not_run |  |  |
| methods_statistics |  | checked_clear / issues_found / not_applicable / not_run |  |  |
| reasoning_chain |  | checked_clear / issues_found / not_applicable / not_run |  |  |
| academic_norms |  | checked_clear / issues_found / not_applicable / not_run |  |  |

Use `not_applicable` only when the supplied material genuinely contains no
relevant claim or section. Use `not_run` when the material was inaccessible,
the budget ended, or inspection was otherwise incomplete. For `not_run`, add a
matching object to `uncertainties` with `kind`, `detail`, and a concrete
`recovery`, and set the result to `needs_review` or `failed` as appropriate.

The runtime result still carries the seven-key `category_summary` required by
the validator. `source_reliability` is summarised separately because it is a
provenance state that can affect citation findings across the six families.
