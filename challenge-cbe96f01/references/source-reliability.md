# Source reliability, version and retraction handling

Judgements about source identity come **only** from supplied metadata, the supplied
full text, or a permitted and logged lookup. Never infer from venue, author, or a
DOI-shaped string.

## Reliability states

| State | Meaning | Effect on dependent findings |
|-|-|-|
| `verified` | Identity and publication state confirmed from an authoritative record in-hand. | Support classes may be `fully_supported`. |
| `conflict` | Two supplied records disagree (preprint vs published results, two versions, erratum vs body). | Add a `source_reliability` finding; dependent support cannot exceed `partially_supported`. |
| `unavailable` | Source not supplied and lookup not permitted or failed. | Dependent support is `indeterminate`. |
| `needs_review` | Metadata present but insufficient to confirm state. | Dependent support is `indeterminate` unless the full text itself resolves the claim. |

## Version and publication checks

### Duplicate identity check

Treat repeated files or bibliography entries as separate observations until their
author/title, identifier, version metadata, and extracted content agree. Matching
filenames or DOI-shaped strings is insufficient. Preserve every physical file in
`sources_checked`; if identity or content conflicts, use
`anomaly_type: conflicting_metadata`, retain both keys, and make dependent marker
resolution `ambiguous` or `conflict` until the supplied record resolves it.

1. **Preprint ≠ published.** If the citing claim is only supported by the preprint
   version, report it; record both version locators.
2. **Corrections and errata** change what is supported. If a correction exists,
   re-evaluate the claim against the corrected value, not the original.
3. **Retraction**: any retracted source used as support is a `critical`
   `source_reliability` finding, and every dependent `citation_support` finding is at
   most `unsupported`/`indeterminate`.
4. **Duplicate / salami publication**: two works reporting the same data are flagged
   under `academic_norms`.
5. **Superseded guidelines or datasets**: state which version the claim relies on.

## Version record format

In `sources_checked` include:

```json
{"file": "paper.pdf", "status": "parsed", "type": "pdf",
 "version": "preprint v2 (2023-04); published version not supplied",
 "reliability": "conflict"}
```

`version` is free text but must be traceable to something observed. Use `null` when
unknown — never guess a year or a version number.
