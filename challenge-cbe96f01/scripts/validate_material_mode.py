#!/usr/bin/env python3
"""Gate declarative material degradation and forbid fabricated quotes.

A parser can honestly report `scanned_no_text_layer` or `abstract_only` while the
report still pretends to have reviewed methods, statistics and references. This
validator closes that gap:

* the result must carry the ledger's case-level `material_mode`;
* every supplied source must appear in `sources_checked` with its mode;
* a degraded case must declare `needs_review`/`failed` and a
  `material_mode_degraded` uncertainty;
* facets unavailable from the supplied form must stay `not_run`/`not_applicable`;
* no confirmed finding may rely on a source that has no readable text, and every
  non-empty excerpt in an abstract-only source must be verbatim in that abstract.

Usage:
    python3 validate_material_mode.py --case case.json --ledger evidence_ledger.json --result result.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

DEGRADED = {"missing", "unparseable", "scanned_no_text_layer", "image_only",
            "partial_text_layer", "abstract_only", "mixed"}
HARD_NO_TEXT = {"missing", "unparseable", "scanned_no_text_layer", "image_only"}
ABSTRACT_SCOPE = {"methods_statistics", "reasoning_chain", "academic_norms"}
FACETS = ["fact_verification", "citation_support", "source_reliability",
          "evidence_location", "methods_statistics", "reasoning_chain", "academic_norms"]


# Glyph-preserving normalisation tables shared by the ledger and every
# validator that checks verbatim containment.  See "Verbatim text normalisation"
# in SKILL.md.  A ligature is the SAME word as its two-letter spelling, and a
# no-break space is the SAME gap as a space, so canonicalising them cannot
# fabricate a match.  NFKC is intentionally NOT used: it would fold superscripts
# (``10³``→``103``) and could make distinct quantities match verbatim.
_LIGATURE_MAP = {
    "\ufb00": "ff",   # ﬀ LATIN SMALL LIGATURE FF
    "\ufb01": "fi",   # ﬁ LATIN SMALL LIGATURE FI
    "\ufb02": "fl",   # ﬂ LATIN SMALL LIGATURE FL
    "\ufb03": "ffi",  # ﬃ LATIN SMALL LIGATURE FFI
    "\ufb04": "ffl",  # ﬄ LATIN SMALL LIGATURE FFL
    "\u2010": "-",    # ‐ HYPHEN
    "\u2011": "-",    # ‑ NON-BREAKING HYPHEN
}
_NO_BREAK_SPACES = {"\u00a0": " ", "\u202f": " "}   # NBSP, narrow no-break space
_INVISIBLE = ("\u00ad", "\u200b")                     # soft hyphen, zero-width space


def norm_ws(text: str) -> str:
    """Collapse whitespace after glyph-preserving text normalisation.

    Ligature and hyphen glyphs are expanded to the ASCII spelling a reviewer
    would quote (``ﬁ``→``fi``, ``‑``→``-``), no-break spaces become spaces, and
    invisible soft/zero-width hyphens are dropped, all BEFORE the whitespace
    collapse.  These are the only conversions performed: they map a glyph to
    the letters it already shows, so a verbatim substring check can never be
    made to "match" by inventing content.  NFKC is deliberately NOT used because
    it folds superscripts (``10³``→``103``) and could fabricate a match between
    distinct quantities.  Non-string input returns "" so a missing excerpt never
    matches.
    """
    if not isinstance(text, str):
        return ""
    for lig, repl in _LIGATURE_MAP.items():
        text = text.replace(lig, repl)
    for nb, sp in _NO_BREAK_SPACES.items():
        text = text.replace(nb, sp)
    for inv in _INVISIBLE:
        text = text.replace(inv, "")
    return re.sub(r"\s+", " ", text).strip()


def load(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return json.load(fh)


def resolve_locator(location, index):
    """Resolve a finding location to its base locator, honouring the documented
    table/figure anchor grammar (``file.pdf#p12#tbl2`` / ``file.pdf#p12 (Table 2)``).
    Mirrors validate_result.py's ``ground_location`` so degradation checking does
    not silently skip a finding that uses an anchored locator."""
    if not location or not index:
        return None, None
    loc = str(location).strip()
    if loc in index:
        return loc, index[loc]
    for known in sorted(index, key=len, reverse=True):
        suffix = loc[len(known):] if loc.startswith(known) else ""
        if suffix and (suffix.startswith("#") or suffix.startswith(" (")):
            return known, index[known]
    return None, None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--result", required=True)
    ap.add_argument("--json-report", default=None)
    args = ap.parse_args()
    ledger = load(args.ledger)
    result = load(args.result)
    errors = []

    sources = [s for s in (ledger.get("sources") or []) if isinstance(s, dict)]
    source_modes = {str(s.get("file") or ""): str(s.get("material_mode") or "unknown")
                    for s in sources}
    locator_source = {}
    locator_text = {}
    for source in sources:
        for segment in source.get("segments") or []:
            loc = segment.get("locator")
            if loc:
                locator_source[loc] = str(source.get("file") or "")
                locator_text[loc] = norm_ws(segment.get("text") or "")
    for entry in ledger.get("evidence_ledger") or []:
        if isinstance(entry, dict) and entry.get("locator"):
            locator_source.setdefault(entry["locator"], str(entry.get("file") or ""))
            locator_text.setdefault(entry["locator"], norm_ws(entry.get("excerpt") or ""))

    ledger_mode = str(ledger.get("material_mode") or "unknown")
    result_mode = result.get("material_mode")
    if result_mode is None:
        errors.append("result.material_mode is missing; it must carry the ledger classification")
    elif str(result_mode) != ledger_mode:
        errors.append("result.material_mode %r does not match ledger %r" % (result_mode, ledger_mode))

    checked = result.get("sources_checked")
    checked = checked if isinstance(checked, list) else []
    checked_by_file = {str(item.get("file") or ""): item for item in checked if isinstance(item, dict)}
    for source in sources:
        name = str(source.get("file") or "")
        if name not in checked_by_file:
            errors.append("sources_checked omits ledger source %r" % name)
            continue
        row_mode = checked_by_file[name].get("material_mode")
        if row_mode is not None and str(row_mode) != str(source.get("material_mode")):
            errors.append("sources_checked[%r].material_mode %r != ledger %r"
                          % (name, row_mode, source.get("material_mode")))

    findings = result.get("findings")
    findings = findings if isinstance(findings, list) else []
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        fid = str(finding.get("finding_id") or "<unnamed>")
        loc = str(finding.get("location") or "")
        base_loc, _ = resolve_locator(loc, locator_source)
        # source_file is the material file name, looked up through the resolved
        # base locator (the locator_source map is keyed by base locators).
        source_file = locator_source.get(base_loc) if base_loc is not None else None
        mode = source_modes.get(source_file or "", "")
        excerpt = norm_ws(str(finding.get("excerpt") or ""))
        status = str(finding.get("status") or "")
        category = str(finding.get("category") or "")
        if mode in HARD_NO_TEXT:
            if status in {"confirmed", "likely"}:
                errors.append("%s confirms a finding on %s source %r" % (fid, mode, source_file))
            if excerpt and status != "not_found":
                errors.append("%s carries a non-empty excerpt for %s source %r; no text was read"
                              % (fid, mode, source_file))
        elif mode == "abstract_only":
            if status in {"confirmed", "likely"} and category in ABSTRACT_SCOPE:
                errors.append("%s confirms %s from an abstract-only source" % (fid, category))
            base_text = locator_text.get(base_loc) if base_loc else None
            if excerpt and base_text is not None and excerpt not in base_text:
                errors.append("%s excerpt is not verbatim in the abstract at %s" % (fid, loc))

    if ledger_mode in DEGRADED:
        if result.get("status") not in {"needs_review", "failed"}:
            errors.append("degraded material_mode %r requires status needs_review/failed, got %r"
                          % (ledger_mode, result.get("status")))
        uncertainties = result.get("uncertainties")
        uncertainties = uncertainties if isinstance(uncertainties, list) else []
        if not any(isinstance(u, dict) and u.get("kind") == "material_mode_degraded"
                   for u in uncertainties):
            errors.append("degraded material mode requires a material_mode_degraded uncertainty")
        unavailable = (ledger.get("degradation") or {}).get("unavailable_facets") or []
        summary = result.get("category_summary")
        summary = summary if isinstance(summary, dict) else {}
        for facet in unavailable:
            if summary.get(facet) not in {"not_run", "not_applicable"}:
                errors.append("unavailable facet %r must be not_run/not_applicable, got %r"
                              % (facet, summary.get(facet)))
        if result.get("degradation") is not None:
            declared = (result.get("degradation") or {}).get("unavailable_facets")
            if isinstance(declared, list) and set(declared) != set(unavailable):
                errors.append("result.degradation.unavailable_facets drifted from the ledger")

    report = {
        "schema": "citation-fact-verification/material-mode@1",
        "ok": not errors,
        "material_mode": ledger_mode,
        "material_modes": ledger.get("material_modes"),
        "errors": errors,
    }
    if args.json_report:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_report)), exist_ok=True)
        with open(args.json_report, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
