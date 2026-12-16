#!/usr/bin/env python3
"""Enforce locator completeness and downgrade ungrounded findings.

`validate_result.py` rejects a report whose excerpt is not verbatim. That is the
right final gate, but it forces the auditing agent to choose between failing and
hand-editing evidence after the fact. This pass applies the same rule earlier and
deterministically: every finding whose locator or excerpt cannot be grounded is
downgraded to `needs_review` (citation support becomes `indeterminate`), with an
uncertainty and a change-log entry naming the failed check. A finding is never
silently deleted and its text is never rewritten.

It also applies declarative material degradation: a confirmed finding cannot be
located in a source classified as missing/unparseable/scanned/image-only, and an
abstract-only source cannot support confirmed methods, reasoning-chain or
academic-norm findings that require the full text.

Usage:
    python3 enforce_locator_integrity.py --result result.json --ledger evidence_ledger.json
    python3 enforce_locator_integrity.py --result result.json --ledger ledger.json --check
    python3 enforce_locator_integrity.py ... --out result.enforced.json --json-report locator.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

ABSTRACT_SCOPE_CATEGORIES = {"methods_statistics", "reasoning_chain", "academic_norms"}
HARD_DEGRADED = {"missing", "unparseable", "scanned_no_text_layer", "image_only"}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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


def iter_evidence_items(value):
    """Yield every nested evidence object that names a locator."""
    if isinstance(value, dict):
        if "locator" in value:
            yield value
        for item in value.values():
            yield from iter_evidence_items(item)
    elif isinstance(value, list):
        for item in value:
            yield from iter_evidence_items(item)


def resolve_locator(location, index):
    """Resolve a finding location to its base ledger locator, honouring the
    documented anchor grammar.

    SKILL.md section 5.1 allows a table/figure anchor appended to an observed
    locator, e.g. ``file.pdf#p12#tbl2`` or ``file.pdf#p12 (Table 2)``. The
    ledger only stores page/line/row locators, so an anchored location must be
    resolved back to its base locator before grounding. This mirrors
    validate_result.py's ``ground_location`` so the early pass and the final
    gate always agree.

    Returns ``(base_locator, text)`` or ``(None, None)``. Arbitrary containment
    such as ``untrusted-file.pdf#p12`` is rejected, matching the final validator.
    """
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


def load_ledger(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        ledger = json.load(fh)
    index = {}
    locator_source = {}
    source_modes = {}
    for source in ledger.get("sources", []) or []:
        if not isinstance(source, dict):
            continue
        file_name = str(source.get("file") or source.get("id") or source.get("key") or "")
        mode = str(source.get("material_mode") or "unknown")
        if file_name:
            source_modes[file_name] = mode
        for segment in source.get("segments", []) or []:
            locator = segment.get("locator")
            if locator:
                index[locator] = norm_ws(segment.get("text") or segment.get("excerpt") or "")
                locator_source[locator] = file_name
    for entry in ledger.get("evidence_ledger", []) or []:
        if isinstance(entry, dict) and entry.get("locator"):
            index.setdefault(entry["locator"], norm_ws(entry.get("excerpt") or ""))
            locator_source.setdefault(entry["locator"], str(entry.get("file") or ""))
    return index, locator_source, source_modes


def check_finding(finding, index, locator_source, source_modes):
    """Return a list of concrete grounding failures for one finding."""
    issues = []
    locator = str(finding.get("location") or "").strip()
    excerpt = norm_ws(str(finding.get("excerpt") or ""))
    matched, text = resolve_locator(locator, index)
    if not locator:
        issues.append({"kind": "missing_locator", "detail": "finding has no location"})
    elif matched is None:
        issues.append({"kind": "unknown_locator", "locator": locator,
                       "detail": "location does not exist in the evidence ledger"})
    elif not excerpt:
        issues.append({"kind": "missing_excerpt", "locator": locator,
                       "detail": "finding has no verbatim excerpt"})
    elif excerpt not in text:
        issues.append({"kind": "excerpt_not_verbatim", "locator": locator,
                       "detail": "excerpt is not a normalised substring of the ledger text"})

    for position, item in enumerate(iter_evidence_items(finding.get("evidence"))):
        ev_locator = str(item.get("locator") or "").strip()
        ev_matched, ev_text = resolve_locator(ev_locator, index)
        ev_excerpt = norm_ws(str(item.get("excerpt") or ""))
        if ev_matched is None:
            issues.append({"kind": "evidence_unknown_locator", "locator": ev_locator,
                           "detail": "evidence[%d] locator is absent from the ledger" % position})
        elif not ev_excerpt:
            issues.append({"kind": "evidence_missing_excerpt", "locator": ev_locator,
                           "detail": "evidence[%d] has a locator but no verbatim excerpt" % position})
        elif ev_excerpt not in ev_text:
            issues.append({"kind": "evidence_excerpt_not_verbatim", "locator": ev_locator,
                           "detail": "evidence[%d] excerpt is not verbatim at its locator" % position})

    source_file = locator_source.get(matched or locator)
    mode = source_modes.get(source_file or "", "")
    category = str(finding.get("category") or "")
    if mode in HARD_DEGRADED:
        issues.append({"kind": "degraded_material", "locator": locator,
                       "detail": "source %r is %s; no confirmed finding may rely on it"
                                 % (source_file, mode)})
    elif mode == "abstract_only" and category in ABSTRACT_SCOPE_CATEGORIES:
        issues.append({"kind": "abstract_only_scope", "locator": locator,
                       "detail": "%s cannot be confirmed from an abstract-only source" % category})
    return issues


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--result", required=True)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--check", action="store_true",
                    help="report remaining failures; do not rewrite the result")
    ap.add_argument("--json-report", default=None)
    args = ap.parse_args()

    with open(args.result, "r", encoding="utf-8") as fh:
        result = json.load(fh)
    index, locator_source, source_modes = load_ledger(args.ledger)

    findings = result.get("findings")
    findings = findings if isinstance(findings, list) else []
    downgraded = []
    failing = []
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        issues = check_finding(finding, index, locator_source, source_modes)
        fid = str(finding.get("finding_id") or "<unnamed>")
        if not issues:
            if finding.get("status") in {"confirmed", "likely"}:
                finding["locator_check"] = {
                    "status": "verified",
                    "checked_locator": finding.get("location"),
                    "rule": "normalised excerpt containment + material-mode scope",
                }
            continue
        failing.append({"finding_id": fid, "issues": issues,
                        "status_before": finding.get("status"),
                        "status": finding.get("status")})
        if finding.get("status") in {"confirmed", "likely"}:
            previous_status = finding.get("status")
            finding["status"] = "needs_review"
            if finding.get("category") == "citation_support":
                finding["support_class"] = "indeterminate"
            finding["locator_check"] = {
                "status": "downgraded",
                "previous_status": previous_status,
                "checked_locator": finding.get("location"),
                "issues": issues,
                "rule": "unverifiable evidence cannot remain confirmed/likely",
            }
            downgraded.append({"finding_id": fid, "previous_status": previous_status,
                               "issues": issues})

    if downgraded:
        result["status"] = "needs_review" if result.get("status") != "failed" else "failed"
        uncertainties = result.get("uncertainties")
        if not isinstance(uncertainties, list):
            uncertainties = []
        existing = {(u.get("kind"), u.get("detail")) for u in uncertainties if isinstance(u, dict)}
        for item in downgraded:
            detail = "; ".join(issue["detail"] for issue in item["issues"])
            candidate = {
                "kind": "locator_integrity",
                "detail": "%s downgraded from %s: %s" % (
                    item["finding_id"], item["previous_status"], detail),
                "recovery": ("Re-open the observed locator, copy a verbatim excerpt, or replace "
                             "the source/version; keep the finding at needs_review until then."),
            }
            if (candidate["kind"], candidate["detail"]) not in existing:
                uncertainties.append(candidate)
                existing.add((candidate["kind"], candidate["detail"]))
        result["uncertainties"] = uncertainties
        change_log = result.get("change_log")
        if not isinstance(change_log, list):
            change_log = []
        change_log.append({
            "at": now(),
            "action": "enforced locator integrity; downgraded ungrounded findings",
            "finding_ids": [item["finding_id"] for item in downgraded],
            "rule": "verbatim containment + material-mode scope",
        })
        result["change_log"] = change_log

    # Report and exit code must describe the result after the pass, not the
    # pre-downgrade status. A finding that was just made needs_review is a
    # successfully enforced finding, not a remaining failure. In --check mode
    # nothing is written, so the exit code instead signals that enforcement is
    # still needed (any failing finding that is still confirmed/likely).
    current_status = {str(f.get("finding_id")): f.get("status")
                      for f in findings if isinstance(f, dict)}
    for item in failing:
        item["status"] = current_status.get(item["finding_id"], item["status"])

    if args.check:
        ok = not any(item.get("status_before") in {"confirmed", "likely"} for item in failing)
    else:
        ok = not any(item["status"] in {"confirmed", "likely"} for item in failing)

    report = {
        "schema": "citation-fact-verification/locator-integrity@1",
        "findings": len(findings),
        "downgraded": downgraded,
        "remaining_failures": failing,
        "source_modes": source_modes,
        "ok": ok,
    }

    if not args.check:
        out = args.out or args.result
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        report["out"] = out
    if args.json_report:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_report)), exist_ok=True)
        with open(args.json_report, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
