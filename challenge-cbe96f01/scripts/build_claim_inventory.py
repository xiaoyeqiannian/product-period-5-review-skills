#!/usr/bin/env python3
"""Create a neutral, locator-bound claim inventory from the evidence ledger.

This is an indexing aid only. It never decides whether a claim is true and never
adds a source or a citation. The reviewing agent must complete the source and
support fields after reading the supplied material.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

# Accept bracketed markers, numeric parenthetical markers, Unicode superscript
# numeric markers, and conventional author-year parentheticals. The year look-ahead prevents ordinary explanatory
# parentheses from becoming citations, while allowing ``et al.``, spaces,
# commas, semicolons and ``&`` used by multi-source author-year styles. Numeric
# parentheticals are deliberately narrow so statistical expressions such as
# ``(p=0.03)`` and ordinary measurements are not treated as references.
MARKER = re.compile(
    r"(?:\[[^\]\n]{1,120}\]"
    r"|\(\s*\d{1,3}(?:\s*[,;]\s*\d{1,3}|\s*[-–]\s*\d{1,3})*\s*\)"
    r"|[⁰¹²³⁴⁵⁶⁷⁸⁹]+(?:\s*[,;]\s*[⁰¹²³⁴⁵⁶⁷⁸⁹]+|\s*[-–]\s*[⁰¹²³⁴⁵⁶⁷⁸⁹]+)*"
    r"|\((?=[A-Z][^()\n]{1,160}\b(?:19|20)\d{2}\b)[^()\n]{1,180}\))"
)
CLAIM_WORDS = re.compile(
    r"\b(?:show(?:s|ed)?|demonstrat(?:e|es|ed)|found|report(?:s|ed)?|"
    r"conclud(?:e|es|ed)|associated|increased|decreased|significant|"
    r"higher|lower|all|none|always|never)\b", re.I
)
# Quantitative claims are evidence-bearing even when they contain no citation
# marker or argumentative verb.  Keep this as an indexing trigger only.
QUANT_WORDS = re.compile(
    r"(?:\b(?:n|N|p|P)\s*[=<>≤≥]\s*[-+]?\d|"
    r"\b\d+(?:\.\d+)?\s*%|"
    r"\b(?:CI|SD|SE|IQR|OR|RR|HR|r)\s*[=<>≤≥]?\s*[-+]?\d|"
    r"\b(?:sample|participants?|subjects?|observations?|replicates?|"
    r"cases?|controls?|mean|median|odds|risk|confidence interval|"
    r"standard deviation|standard error)\b|"
    r"\b\d+(?:\.\d+)?\s*(?:mg|g|kg|mL|L|μL|uL|mm|cm|m|h|min|s|days?|weeks?|years?)\b)",
    re.I,
)


# A citation marker made only of numeric superscripts, e.g. ``¹²`` or ``³``.
# The same glyphs are also used as **numeric exponents** (``10³`` = 10 cubed)
# and as unit powers (``cm³`` = cubic centimetre). Only the unambiguous case is
# filtered here: a superscript run that directly follows a digit is an exponent,
# not a bibliography reference. A superscript after a word or punctuation stays
# a candidate citation marker. Unit powers after a letter (``cm³``) are not
# distinguishable from a word-following citation without a unit dictionary, so
# they are deliberately left for the reviewing agent rather than auto-deleted.
SUPERSCRIPT_ONLY = re.compile(
    r"^[⁰¹²³⁴⁵⁶⁷⁸⁹]+(?:\s*[,;]\s*[⁰¹²³⁴⁵⁶⁷⁸⁹]+|\s*[-–]\s*[⁰¹²³⁴⁵⁶⁷⁸⁹]+)*$"
)


def is_numeric_exponent(match_start: int, sentence: str) -> bool:
    """True when a superscript marker run directly follows a digit (``10³``)."""
    return match_start > 0 and sentence[match_start - 1].isdigit()


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def citation_markers(sentence: str):
    """Return citation-like markers while excluding labels and exponents.

    Bracketed labels such as [Figure 1], [Table 2], [Appendix A], and page
    anchors are navigation metadata, not bibliography citations. Keeping them
    out of the citation queue avoids asking the reviewer to resolve a source
    that cannot support a claim. Unicode superscript runs that directly follow
    a digit (``10³``) are numeric exponents and are excluded the same way.
    """
    markers = []
    for match in MARKER.finditer(sentence):
        marker = match.group(0)
        inner = marker.strip("[]() ").strip().lower()
        if re.fullmatch(r"(?:figure|fig\.?|table|tbl\.?|appendix|section|supplement|page|eq(?:uation)?|panel)\s*[a-z]?\s*\d+[a-z]?", inner):
            continue
        if re.fullmatch(r"(?:fig\.?|table)\s*[a-z]?\s*[ivxlcdm]+", inner):
            continue
        if SUPERSCRIPT_ONLY.fullmatch(marker) and is_numeric_exponent(match.start(), sentence):
            continue
        markers.append(marker)
    return sorted(set(markers))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    ledger = json.loads(Path(args.ledger).read_text(encoding="utf-8"))
    rows = []
    n = 0
    for source in ledger.get("sources", []):
        for segment in source.get("segments", []):
            locator = segment.get("locator")
            text = norm(segment.get("text") or "")
            if not locator or not text:
                continue
            sentences = re.split(r"(?<=[.!?。！？])\s+", text)
            for sentence in sentences:
                sentence = norm(sentence)
                markers = citation_markers(sentence)
                if not sentence or not (
                    markers
                    or CLAIM_WORDS.search(sentence)
                    or QUANT_WORDS.search(sentence)
                ):
                    continue
                n += 1
                if markers:
                    claim_kind = "cited_claim"
                elif QUANT_WORDS.search(sentence):
                    claim_kind = "uncited_quantitative_claim"
                else:
                    claim_kind = "uncited_factual_claim"
                rows.append({
                    "claim_id": f"C-{n:04d}",
                    "claim_locator": locator,
                    "claim_text": sentence,
                    "citation_marker": markers[0] if len(markers) == 1 else (markers or None),
                    # Keep uncited factual assertions visible as fact-verification
                    # work. They must not be silently treated as citation checks.
                    "claim_kind": claim_kind,
                    "candidate_sources": [],
                    "source_locator": None,
                    "source_status": "needs_review",
                    "source_reliability": "needs_review",
                    "support_dimensions": [],
                    "support_class": "indeterminate",
                    "decision_boundary": "pending source-side comparison",
                    "finding_id": None,
                    # A newly indexed claim has been observed but not yet
                    # compared with its source.  Mark it explicitly as
                    # pending so an interrupted run remains resumable and
                    # the coverage gate cannot mistake it for an omitted row.
                    "review_outcome": "needs_review",
                    "recheck_locator": None,
                    "recheck_outcome": "remains_uncertain",
                })
    result = {
        "schema_version": "claim-inventory-1",
        "generated_from": str(Path(args.ledger).name),
        "rows": rows,
        "notes": ["Index only; no support or truth judgement is inferred."],
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"rows": len(rows), "out": str(out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
