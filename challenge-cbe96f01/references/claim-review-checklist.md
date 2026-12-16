# Claim review worksheet

Use one worksheet row for each material claim that has a citation or makes a factual inference. This is a blank procedure, not an answer set.

| field | record |
|-|-|
| claim locator | exact `file#page` or `file#Lx-Ly` observed in the ledger |
| claim text | short verbatim excerpt from the supplied manuscript |
| citation marker | marker as printed, including grouped markers |
| candidate source | reference entry and supplied source file, or `unavailable` |
| six-dimension comparison | population/sample; design; intervention/exposure; outcome; time frame; certainty/quantification |
| support class | exactly one of `fully_supported`, `partially_supported`, `unsupported`, `indeterminate` |
| source state | `verified`, `conflict`, `unavailable`, or `needs_review` |
| decision boundary | one sentence stating the observed entailment or the missing evidence |
| severity and revision | severity tied to likely scientific impact, followed by an actionable revision |

For a grouped citation, keep all plausible source candidates in the row until the mapping is resolved. For a version conflict, make a separate source-reliability finding and link the dependent claim rows by their identifiers. If any compared dimension cannot be observed, use `indeterminate` and add a recovery action rather than filling the gap from memory.
