# Citation-support rubric: four classes

Citation support answers one question: **does the cited source, as written, entail the
claim as written?** Resolving the reference entry is necessary but not sufficient.

## Compare six dimensions

| Dimension | Ask |
|-|-|
| Population / sample | Same species, cohort, material, dataset, or population? |
| Design | Same study type (RCT, cohort, simulation, review)? |
| Intervention / exposure | Same treatment, variable, or condition? |
| Outcome | Same measured endpoint, and same direction? |
| Time frame | Same horizon, follow-up, or version? |
| Certainty / magnitude | Claim strength matches evidence strength? Numbers match? |

## Decision table

| Class | Condition | Typical trigger |
|-|-|-|
| `fully_supported` | All six dimensions entailed; no overreach. | Citation states exactly what the sentence claims. |
| `partially_supported` | Direction is supported but ≥1 dimension is overreached. | Association cited as causation; effect generalised beyond sample; single result quoted as established consensus; magnitude inflated; preprint cited as peer-reviewed. |
| `unsupported` | Source does not entail the claim, or supports the opposite/none. | Wrong endpoint; source studies a different population; source explicitly reports a null result; citation chain broken. |
| `indeterminate` | Source text not obtainable, ambiguous, or the marker cannot be mapped to one entry. | Paywalled/absent source; two references could match the marker; citation is a secondary citation and primary is unavailable. |

## Rules

1. `fully_supported` requires having read the **cited source**, not only the citing
   sentence. If the source is not in the input, the class is `indeterminate`.
2. "Citation exists" → this is an `evidence_location` observation, never a support class.
3. A claim with no citation at all is `fact_verification` (unsupported assertion),
   not `citation_support`.
4. Record driver dimensions in `support_dimensions` using only
   `population_sample`, `design`, `intervention_exposure`, `outcome`, `time_frame`,
   or `certainty_quantification`.
5. When two classes are arguable, choose the weaker support and say why in `evidence`.
6. Do not rate support from the citing paper's own summary of the cited work; rate it
   from the cited work's own text whenever supplied.

## Worked contrast (synthetic, for interface only)

- Claim: "Treatment X reduced mortality in all adults (Smith 2019)."
- Source: trial in adults ≥ 65 with heart failure, mortality reduction not significant.
- Class: `partially_supported`; dimensions `["population_sample","certainty_quantification"]`; the citation
  exists and the marker resolves, but the scope and certainty overreach.
