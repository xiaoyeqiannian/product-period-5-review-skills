#!/usr/bin/env python3
"""Make a result reproducible: content-hash finding IDs and canonical ordering.

The auditing agent writes findings in discovery order and with provisional IDs.
This deterministic pass assigns every finding an identifier derived from its
content (category, observed locator, verbatim excerpt, citation/source, support
class), removes exact duplicates, and sorts findings and ledger rows. Re-running
the same input therefore yields the same ID set, the same order and the same
content digest, which is what a second reviewer needs to compare two runs.

It does not judge support, alter excerpts, or invent evidence. If two findings
share the same identity they are the same finding and only the first is kept.

Usage:
    python3 stabilize_findings.py --result /app/output/result.json
    python3 stabilize_findings.py --result result.json --out result.stable.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

CATEGORY_ORDER = [
    "fact_verification", "citation_support", "source_reliability",
    "evidence_location", "methods_statistics", "reasoning_chain",
    "academic_norms",
]
STATUS_ORDER = ["confirmed", "likely", "needs_review", "not_found"]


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


def natural_key(value):
    """Stable file/locator ordering: note.txt#L2 before note.txt#L10."""
    parts = re.split(r"(\d+)", str(value or ""))
    return tuple((0, int(p)) if p.isdigit() else (1, p.lower()) for p in parts if p != "")


def sha256_json(value) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def finding_identity(finding):
    """Identity of a finding that must survive a repeated run.

    Judgement prose, severity and revision may be refined without becoming a
    different finding. The observed evidence (category + locator + verbatim
    excerpt + cited source + support class) is the stable identity.
    """
    return {
        "category": norm_ws(str(finding.get("category") or "")),
        "location": norm_ws(str(finding.get("location") or "")),
        "excerpt": norm_ws(str(finding.get("excerpt") or "")),
        "citation_or_source": norm_ws(str(finding.get("citation_or_source") or "")),
        "support_class": norm_ws(str(finding.get("support_class") or "")),
    }


def content_finding_id(finding) -> str:
    return "F-" + sha256_json(finding_identity(finding))[:12]


def finding_sort_key(finding):
    category = str(finding.get("category") or "")
    try:
        category_rank = CATEGORY_ORDER.index(category)
    except ValueError:
        category_rank = len(CATEGORY_ORDER)
    return (
        category_rank,
        natural_key(finding.get("location")),
        str(finding.get("finding_id") or ""),
    )


def stabilize(result: dict, ledger: dict | None = None) -> tuple[dict, dict]:
    findings = result.get("findings")
    if not isinstance(findings, list):
        findings = []
    deduped = []
    seen = set()
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        fid = content_finding_id(finding)
        if fid in seen:
            continue
        seen.add(fid)
        finding["finding_id"] = fid
        finding.pop("provisional_finding_id", None)
        deduped.append(finding)
    deduped.sort(key=finding_sort_key)
    result["findings"] = deduped

    evidence = result.get("evidence_ledger")
    if isinstance(evidence, list):
        evidence = [item for item in evidence if isinstance(item, dict)]
        evidence.sort(key=lambda item: (natural_key(item.get("file")),
                                        natural_key(item.get("locator"))))
        result["evidence_ledger"] = evidence

    sources = result.get("sources_checked")
    if isinstance(sources, list):
        sources = [item for item in sources if isinstance(item, dict)]
        sources.sort(key=lambda item: (natural_key(item.get("file")),
                                       str(item.get("status") or "")))
        result["sources_checked"] = sources

    uncertainties = result.get("uncertainties")
    if isinstance(uncertainties, list):
        uncertainties = [item for item in uncertainties if isinstance(item, dict)]
        uncertainties.sort(key=lambda item: (str(item.get("kind") or ""),
                                             norm_ws(str(item.get("detail") or ""))))
        result["uncertainties"] = uncertainties

    summary = result.get("category_summary")
    if isinstance(summary, dict):
        ordered = {cat: summary[cat] for cat in CATEGORY_ORDER if cat in summary}
        for key, value in summary.items():
            if key not in CATEGORY_ORDER:
                ordered[key] = value
        result["category_summary"] = ordered

    # Digest only the reproducible parts, never timestamps or change_log prose.
    canonical = {
        "case_id": result.get("case_id"),
        "status": result.get("status"),
        "material_mode": result.get("material_mode"),
        "findings": [
            {
                "finding_id": item.get("finding_id"),
                "identity": finding_identity(item),
                "status": item.get("status"),
                "severity": item.get("severity"),
            }
            for item in deduped
        ],
        "evidence_locators": [item.get("locator") for item in result.get("evidence_ledger", [])],
        "sources": [
            {"file": item.get("file"), "status": item.get("status"),
             "reliability": item.get("reliability"),
             "material_mode": item.get("material_mode")}
            for item in result.get("sources_checked", [])
        ],
        "category_summary": result.get("category_summary"),
    }
    report = {
        "schema": "citation-fact-verification/reproducibility@1",
        "canonical_sort": "category,location,finding_id; ledger(file,locator); sources(file,status)",
        "finding_ids": [item["finding_id"] for item in deduped],
        "finding_count": len(deduped),
        "content_digest": sha256_json(canonical),
        "identity_fields": ["category", "location", "excerpt", "citation_or_source", "support_class"],
    }
    result["reproducibility"] = report
    return result, report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--result", required=True)
    ap.add_argument("--out", default=None,
                    help="output path (default: rewrite --result in place)")
    ap.add_argument("--ledger", default=None,
                    help="optional evidence ledger; accepted for interface symmetry")
    args = ap.parse_args()
    with open(args.result, "r", encoding="utf-8") as fh:
        result = json.load(fh)
    ledger = None
    if args.ledger:
        with open(args.ledger, "r", encoding="utf-8") as fh:
            ledger = json.load(fh)
    result, report = stabilize(result, ledger)
    out = args.out or args.result
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(json.dumps({"out": out, **report}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
