#!/usr/bin/env python3
"""Validate a citation/fact-verification result against its case contract.

Deterministic, offline. Enforces the things human reviewers cannot easily check by
eye: contract field presence, real case_id, finding-field completeness, enum
membership, and — most importantly — that every confirmed/likely locator exists in
the evidence ledger and every excerpt is a verbatim (whitespace-normalised)
substring of the text at that locator.

Exit code 0 = valid, 1 = invalid, 2 = usage/IO error.

Usage:
    python3 validate_result.py --case /input/case.json --result /app/output/result.json
    python3 validate_result.py --case case.json --result result.json --ledger evidence_ledger.json
    python3 validate_result.py --case case.json --result result.json --json-report report.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

STANDARD_FIELDS = [
    "case_id", "status", "findings", "evidence_ledger", "sources_checked",
    "category_summary", "uncertainties", "change_log", "limits",
]
CATEGORIES = [
    "fact_verification", "citation_support", "source_reliability",
    "evidence_location", "methods_statistics", "reasoning_chain", "academic_norms",
]
FINDING_FIELDS = [
    "finding_id", "category", "severity", "status", "location", "excerpt",
    "citation_or_source", "judgement", "evidence", "revision",
]
SEVERITIES = {"critical", "major", "minor", "advisory"}
STATUSES = {"confirmed", "likely", "needs_review", "not_found"}
SUPPORT_CLASSES = {"fully_supported", "partially_supported", "unsupported", "indeterminate"}
SUPPORT_DIMENSIONS = {
    "population_sample", "design", "intervention_exposure", "outcome",
    "time_frame", "certainty_quantification",
}
RESULT_STATUSES = {"pass", "issues_found", "needs_review", "failed"}
CATEGORY_OUTCOMES = {"checked_clear", "issues_found", "not_applicable", "not_run"}
SOURCE_STATUSES = {"parsed", "missing", "needs_review", "unparseable", "unparsed"}
SOURCE_RELIABILITY = {"verified", "conflict", "unavailable", "needs_review"}
PLACEHOLDERS = {"example-", "tbd", "runtime-assigned", "placeholder", "unknown", "none", "null", "case-000", "xxx"}
CONTRACT_ALIASES = ("output_contract", "outputContract", "contract", "output_schema", "schema")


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


def normalize_contract(contract):
    if isinstance(contract, dict):
        return list(contract.keys())
    if isinstance(contract, list):
        out = []
        for item in contract:
            if isinstance(item, str):
                out.append(item)
            elif isinstance(item, dict):
                name = item.get("name") or item.get("field") or item.get("id") or item.get("key")
                if name:
                    out.append(str(name))
        return out
    if isinstance(contract, str):
        return list(dict.fromkeys(re.findall(r"\b([a-z][a-z0-9_]{2,})\b", contract)))
    return []


def contract_fields(case: dict):
    for key in CONTRACT_ALIASES:
        if key in case:
            return normalize_contract(case[key]), key
    for value in case.values():
        if isinstance(value, dict):
            for key in CONTRACT_ALIASES:
                if key in value:
                    return normalize_contract(value[key]), "nested." + key
    return [], None


def contract_specs(case: dict):
    """Return field specifications while preserving the flexible contract forms."""
    for key in CONTRACT_ALIASES:
        if key in case:
            raw = case[key]
            if isinstance(raw, dict):
                return raw
            if isinstance(raw, list):
                return {item: {"type": "any"} for item in raw if isinstance(item, str)}
            return {}
    for value in case.values():
        if isinstance(value, dict):
            for key in CONTRACT_ALIASES:
                if key in value and isinstance(value[key], dict):
                    return value[key]
    return {}


def contract_type_ok(value, spec):
    """Validate the small JSON type vocabulary used by runtime contracts.

    Contracts are intentionally open-ended, so an absent/unknown type remains
    permissive.  Known types are checked here to catch a structurally complete
    result that violates the case's declared output shape.
    """
    if not isinstance(spec, dict):
        return True
    expected = spec.get("type") or spec.get("json_type")
    if not isinstance(expected, str):
        return True
    expected = expected.lower().strip()
    checks = {
        "string": lambda v: isinstance(v, str),
        "str": lambda v: isinstance(v, str),
        "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
        "boolean": lambda v: isinstance(v, bool),
        "bool": lambda v: isinstance(v, bool),
        "array": lambda v: isinstance(v, list),
        "list": lambda v: isinstance(v, list),
        "object": lambda v: isinstance(v, dict),
        "map": lambda v: isinstance(v, dict),
        "null": lambda v: v is None,
        "any": lambda v: True,
    }
    checker = checks.get(expected)
    return True if checker is None else checker(value)


def case_identity(case: dict):
    """Find the runtime case identity so results cannot be cross-case mixed."""
    for key in ("case_id", "caseId", "id", "case", "case_name"):
        value = case.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, dict):
            for sub in ("id", "case_id", "name"):
                nested = value.get(sub)
                if isinstance(nested, str) and nested.strip():
                    return nested.strip()
    return None


def load_ledger(path: str):
    """Map every known locator to its normalised text."""
    if not path or not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        ledger = json.load(fh)
    index = {}
    for source in ledger.get("sources", []):
        for seg in source.get("segments", []):
            loc = seg.get("locator")
            if loc:
                index[loc] = norm_ws(seg.get("text") or seg.get("excerpt") or "")
    for entry in ledger.get("evidence_ledger", []) or []:
        if isinstance(entry, dict) and entry.get("locator"):
            index.setdefault(entry["locator"], norm_ws(entry.get("excerpt") or ""))
    return index


def load_ledger_sources(path: str):
    """Return source file/key names that are actually represented in the ledger."""
    if not path or not os.path.exists(path):
        return set()
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            ledger = json.load(fh)
    except Exception:
        return set()
    names = set()
    for source in ledger.get("sources", []) or []:
        if not isinstance(source, dict):
            continue
        for key in ("file", "id", "key", "source_id"):
            value = source.get(key)
            if isinstance(value, str) and value.strip():
                names.add(value.strip())
    return names


def iter_evidence_items(value):
    """Yield explicit evidence objects nested in list/dict evidence fields."""
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from iter_evidence_items(child)
    elif isinstance(value, list):
        for child in value:
            yield from iter_evidence_items(child)


def ground_location(location: str, ledger_index):
    """Return (locator, text) matched by a finding location, or (None, None)."""
    if not ledger_index or not location:
        return None, None
    loc = location.strip()
    if loc in ledger_index:
        return loc, ledger_index[loc]
    # A location may append an explicit anchor, e.g. "file.pdf#p12#tbl2"
    # or "file.pdf#p12 (Table 2)".  Do not accept arbitrary containment
    # such as "untrusted-file.pdf#p12" because that lets free-form text
    # masquerade as an observed locator.
    for known in sorted(ledger_index, key=len, reverse=True):
        suffix = loc[len(known):] if loc.startswith(known) else ""
        if suffix and (suffix.startswith("#") or suffix.startswith(" (")):
            return known, ledger_index[known]
    return None, None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--result", required=True)
    ap.add_argument("--ledger", default=None)
    ap.add_argument("--json-report", default=None)
    ap.add_argument("--require-grounding", action="store_true",
                    help="fail even if no ledger is available (only checks locator/excerpt shape)")
    args = ap.parse_args()

    errors, warnings, info = [], [], {}
    try:
        with open(args.case, "r", encoding="utf-8", errors="replace") as fh:
            case = json.load(fh)
    except Exception as exc:  # noqa: BLE001
        print("ERROR cannot read case file: %s" % exc)
        return 2
    try:
        with open(args.result, "r", encoding="utf-8", errors="replace") as fh:
            result = json.load(fh)
    except Exception as exc:  # noqa: BLE001
        print("ERROR result.json is not valid JSON: %s" % exc)
        return 1

    if not isinstance(result, dict):
        print("ERROR result.json root must be an object")
        return 1

    ledger_index = load_ledger(args.ledger) if args.ledger else None
    ledger_sources = load_ledger_sources(args.ledger) if args.ledger else set()
    if args.ledger and ledger_index is None:
        warnings.append("ledger file not found or empty: %s" % args.ledger)
    if not args.ledger and args.require_grounding:
        errors.append("--require-grounding set but no --ledger provided")

    # 1. case_id
    case_id = result.get("case_id")
    if not isinstance(case_id, str) or not case_id.strip():
        errors.append("case_id is missing or not a string")
    elif case_id.strip().lower() in PLACEHOLDERS or case_id.strip().lower().startswith("example-"):
        errors.append("case_id is a placeholder: %r" % case_id)
    expected_case_id = case_identity(case)
    if expected_case_id and isinstance(case_id, str) and case_id.strip() != expected_case_id:
        errors.append("case_id does not match runtime case: %r != %r" % (case_id, expected_case_id))

    # 2. contract fields
    fields, location = contract_fields(case)
    specs = contract_specs(case)
    info["contract_location"] = location
    info["contract_fields"] = fields
    for field in fields:
        if field not in result:
            errors.append("missing output_contract field: %s" % field)
        elif not contract_type_ok(result[field], specs.get(field)):
            declared = specs.get(field, {}).get("type") if isinstance(specs.get(field), dict) else None
            errors.append("output_contract field %s has wrong type; expected %s" % (field, declared))

    # 3. standard fields
    for field in STANDARD_FIELDS:
        if field not in result:
            errors.append("missing standard field: %s" % field)

    # 4. status
    if result.get("status") not in RESULT_STATUSES:
        errors.append("status must be one of %s, got %r" % (sorted(RESULT_STATUSES), result.get("status")))

    # 5. category_summary
    summary = result.get("category_summary")
    if not isinstance(summary, dict):
        errors.append("category_summary must be an object")
    else:
        for cat in CATEGORIES:
            if cat not in summary:
                errors.append("category_summary missing category: %s" % cat)
            elif summary[cat] not in CATEGORY_OUTCOMES:
                errors.append("category_summary[%s]=%r not in %s" % (cat, summary[cat], sorted(CATEGORY_OUTCOMES)))

    # A pass is a completed review, not merely an empty findings list. A case
    # may mark a genuinely irrelevant category not_applicable, but not_run
    # always means the result is partial and must not be reported as pass.
    if result.get("status") == "pass" and isinstance(summary, dict):
        unfinished = [cat for cat in CATEGORIES if summary.get(cat) == "not_run"]
        if unfinished:
            errors.append(
                "status=pass cannot leave categories not_run: %s"
                % ", ".join(unfinished)
            )

    # 6. findings
    sources_checked = result.get("sources_checked")
    source_states = {}
    if not isinstance(sources_checked, list):
        errors.append("sources_checked must be a list")
    else:
        seen_source_files = set()
        for i, source in enumerate(sources_checked):
            prefix = "sources_checked[%d]" % i
            if not isinstance(source, dict):
                errors.append("%s must be an object" % prefix)
                continue
            source_file = source.get("file")
            if not source_file:
                errors.append("%s missing file" % prefix)
            elif source_file in seen_source_files:
                errors.append("%s duplicates source file %r" % (prefix, source_file))
            else:
                seen_source_files.add(source_file)
                # Keep a conservative exact-match index for citation/source
                # consistency checks below.  We do not guess from titles or
                # substrings, because a marker may legitimately name a paper
                # rather than the local material file.
                source_states[str(source_file)] = (
                    source.get("status"), source.get("reliability"))
                for key in ("id", "key", "source_id"):
                    if source.get(key):
                        source_states[str(source[key])] = (
                            source.get("status"), source.get("reliability"))
                # A source may be external and therefore absent from the local
                # ledger, but it cannot honestly claim to have been parsed here.
                # Keep missing/unavailable/needs_review records valid so the
                # result can explicitly preserve an unresolved provenance.
                if (source.get("status") == "parsed" and ledger_sources
                        and str(source_file) not in ledger_sources):
                    errors.append(
                        "%s claims parsed source %r that is absent from evidence ledger"
                        % (prefix, source_file))
            # The output contract requires the parser to identify the material
            # type and preserve its version metadata.  A null version is
            # meaningful when no version is supplied, so validate key
            # presence rather than truthiness.
            source_type = source.get("type")
            if not isinstance(source_type, str) or not source_type.strip():
                errors.append("%s type must be a non-empty string" % prefix)
            if "version" not in source:
                errors.append("%s missing version" % prefix)
            if source.get("status") not in SOURCE_STATUSES:
                errors.append("%s status invalid: %r" % (prefix, source.get("status")))
            if source.get("reliability") not in SOURCE_RELIABILITY:
                errors.append("%s reliability invalid: %r" % (prefix, source.get("reliability")))
            elif source.get("status") in {"missing", "unparseable", "unparsed"} and source.get("reliability") == "verified":
                errors.append("%s cannot be verified when parser status is %s" % (prefix, source.get("status")))
        # Every material captured by the runtime ledger must have an explicit
        # provenance row.  Otherwise an agent could silently omit an
        # unreadable supplement or a conflicting version from sources_checked
        # while still producing a structurally valid report.
        if ledger_sources:
            omitted = sorted(name for name in ledger_sources if name not in seen_source_files)
            for name in omitted:
                errors.append("sources_checked omits ledger source %r" % name)

    # 7. findings
    findings = result.get("findings")
    if not isinstance(findings, list):
        errors.append("findings must be a list")
        findings = []
    seen_ids = set()
    grounded = 0
    for i, finding in enumerate(findings):
        prefix = "findings[%d]" % i
        if not isinstance(finding, dict):
            errors.append("%s must be an object" % prefix)
            continue
        fid = finding.get("finding_id")
        if not fid:
            errors.append("%s missing finding_id" % prefix)
        elif fid in seen_ids:
            errors.append("%s duplicate finding_id %r" % (prefix, fid))
        else:
            seen_ids.add(fid)
        for field in FINDING_FIELDS:
            if not finding.get(field) and field not in ("citation_or_source",):
                errors.append("%s missing %s" % (prefix, field))
        if not isinstance(finding.get("evidence"), (list, dict)):
            errors.append("%s evidence must be a list or object" % prefix)
        elif finding.get("status") in ("confirmed", "likely") and not finding.get("evidence"):
            errors.append("%s is %s but evidence is empty" % (prefix, finding.get("status")))
        # Evidence may carry additional locator/excerpt pairs.  Validate those
        # explicit machine-readable references too, otherwise a report could
        # pass with a grounded top-level location while its supporting record
        # points to a fabricated page, row, or line.
        if ledger_index is not None and isinstance(finding.get("evidence"), (list, dict)):
            for j, item in enumerate(iter_evidence_items(finding.get("evidence"))):
                ev_loc = item.get("locator")
                if not ev_loc:
                    continue
                matched_ev, ev_text = ground_location(str(ev_loc), ledger_index)
                if matched_ev is None:
                    errors.append("%s evidence[%d] locator not found in evidence ledger: %r"
                                  % (prefix, j, ev_loc))
                    continue
                ev_excerpt = item.get("excerpt")
                if not isinstance(ev_excerpt, str) or not norm_ws(ev_excerpt):
                    errors.append("%s evidence[%d] locator %s requires a non-empty verbatim excerpt"
                                  % (prefix, j, matched_ev))
                elif norm_ws(ev_excerpt) not in ev_text:
                    errors.append("%s evidence[%d] excerpt is not verbatim at %s"
                                  % (prefix, j, matched_ev))
        if not isinstance(finding.get("location"), str):
            errors.append("%s location must be a string" % prefix)
        if not isinstance(finding.get("excerpt"), str):
            errors.append("%s excerpt must be a string" % prefix)
        if finding.get("category") not in CATEGORIES:
            errors.append("%s category invalid: %r" % (prefix, finding.get("category")))
        if finding.get("severity") not in SEVERITIES:
            errors.append("%s severity invalid: %r" % (prefix, finding.get("severity")))
        if finding.get("status") not in STATUSES:
            errors.append("%s status invalid: %r" % (prefix, finding.get("status")))

        if finding.get("category") == "citation_support":
            support_class = finding.get("support_class")
            if support_class not in SUPPORT_CLASSES:
                errors.append("%s citation_support needs support_class in %s" % (prefix, sorted(SUPPORT_CLASSES)))
            elif support_class == "indeterminate" and finding.get("status") != "needs_review":
                errors.append("%s indeterminate citation support cannot have status %s; use needs_review" %
                              (prefix, finding.get("status")))
            if not finding.get("citation_or_source"):
                errors.append("%s citation_support needs citation_or_source" % prefix)
            # If the finding names a supplied source exactly, its support class
            # must reflect an unresolved source state.  This catches stale
            # copied judgements after a retraction/version conflict while
            # leaving free-form citation markers (e.g. [Smith 2019]) alone.
            named_source = str(finding.get("citation_or_source") or "").strip()
            source_state = source_states.get(named_source)
            if source_state and source_state[1] in {"conflict", "unavailable", "needs_review"} \
                    and support_class in {"fully_supported", "partially_supported"}:
                errors.append(
                    "%s names source %r with reliability=%s but support_class=%s; "
                    "use indeterminate/needs_review after source anomaly"
                    % (prefix, named_source, source_state[1], support_class))
            if not isinstance(finding.get("support_dimensions"), list) or not finding.get("support_dimensions"):
                errors.append("%s citation_support needs non-empty support_dimensions" % prefix)
            else:
                bad_dims = [d for d in finding["support_dimensions"]
                            if not isinstance(d, str) or d not in SUPPORT_DIMENSIONS]
                if bad_dims:
                    errors.append("%s citation_support has invalid support_dimensions %r; allowed=%s"
                                  % (prefix, bad_dims, sorted(SUPPORT_DIMENSIONS)))
                if len(set(finding["support_dimensions"])) != len(finding["support_dimensions"]):
                    errors.append("%s citation_support has duplicate support_dimensions" % prefix)
                # A fully supported citation is a positive result across the
                # complete comparison rubric.  Requiring all six dimensions
                # prevents a superficially grounded finding from skipping
                # population, design, outcome, time, or certainty checks.
                if (support_class == "fully_supported"
                        and set(finding["support_dimensions"]) != SUPPORT_DIMENSIONS):
                    errors.append(
                        "%s fully_supported citation must list all six support_dimensions"
                        % prefix)

        excerpt = norm_ws(finding.get("excerpt") or "")
        location_value = finding.get("location") or ""
        if finding.get("status") in ("confirmed", "likely"):
            if not excerpt:
                errors.append("%s is %s but has no excerpt" % (prefix, finding.get("status")))
            if ledger_index is not None:
                matched, text = ground_location(location_value, ledger_index)
                if matched is None:
                    errors.append("%s location not found in evidence ledger: %r" % (prefix, location_value))
                else:
                    grounded += 1
                    if excerpt and excerpt not in text:
                        errors.append(
                            "%s excerpt is not verbatim at %s (normalised substring check failed)"
                            % (prefix, matched))
            elif args.require_grounding:
                errors.append("%s cannot be grounded: no ledger" % prefix)

    info["findings"] = len(findings)
    info["grounded_confirmed"] = grounded

    # Keep the top-level state internally honest. A successful empty report
    # must not carry hidden findings, while an issues report must expose at
    # least one finding for a downstream reviewer to inspect.
    result_status = result.get("status")
    if result_status == "pass" and findings:
        errors.append("status=pass cannot include findings")
    if result_status == "issues_found" and not findings:
        errors.append("status=issues_found requires at least one finding")

    # 7. result structure, uncertainties and limits
    uncertainties = result.get("uncertainties")
    if not isinstance(uncertainties, list):
        errors.append("uncertainties must be a list")
    else:
        for i, item in enumerate(uncertainties):
            prefix = "uncertainties[%d]" % i
            if not isinstance(item, dict):
                errors.append("%s must be an object" % prefix)
                continue
            if not isinstance(item.get("kind"), str) or not item.get("kind").strip():
                errors.append("%s missing non-empty kind" % prefix)
            if not isinstance(item.get("detail"), str) or not item.get("detail").strip():
                errors.append("%s missing non-empty detail" % prefix)
            if not isinstance(item.get("recovery"), str) or not item.get("recovery").strip():
                errors.append("%s missing non-empty recovery" % prefix)
    if result.get("status") == "needs_review" and not uncertainties:
        errors.append("status=needs_review requires at least one uncertainty with recovery")

    result_ledger = result.get("evidence_ledger")
    if not isinstance(result_ledger, list):
        errors.append("evidence_ledger must be a list")
    elif ledger_index is not None:
        # The top-level ledger is part of the delivered audit record.  Check
        # each advertised locator against the runtime ledger so an agent cannot
        # pass with a fabricated, truncated, or stale evidence index.
        seen_result_locators = set()
        for i, item in enumerate(result_ledger):
            prefix = "evidence_ledger[%d]" % i
            if not isinstance(item, dict):
                errors.append("%s must be an object" % prefix)
                continue
            locator = item.get("locator")
            excerpt = item.get("excerpt")
            if not isinstance(locator, str) or not locator.strip():
                errors.append("%s requires a non-empty locator" % prefix)
                continue
            if locator in seen_result_locators:
                errors.append("%s duplicates locator %r" % (prefix, locator))
            seen_result_locators.add(locator)
            matched, ledger_text = ground_location(locator, ledger_index)
            if matched is None:
                errors.append("%s locator not found in evidence ledger: %r" % (prefix, locator))
                continue
            if not isinstance(excerpt, str) or not norm_ws(excerpt):
                errors.append("%s requires a non-empty verbatim excerpt" % prefix)
            elif norm_ws(excerpt) not in ledger_text:
                errors.append("%s excerpt is not verbatim at %s" % (prefix, matched))
            file_name = item.get("file")
            if not isinstance(file_name, str) or not file_name.strip():
                errors.append("%s requires a non-empty file" % prefix)
    if not isinstance(result.get("change_log"), list):
        errors.append("change_log must be a list")
    if not isinstance(result.get("limits"), str):
        errors.append("limits must be a string")
    if not result.get("limits"):
        warnings.append("limits is empty; a partial result must state its scope")

    report = {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "info": info,
    }
    if args.json_report:
        with open(args.json_report, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)

    for warning in warnings:
        print("WARN %s" % warning)
    for error in errors:
        print("FAIL %s" % error)
    print("SUMMARY findings=%d grounded=%d errors=%d warnings=%d"
          % (len(findings), grounded, len(errors), len(warnings)))
    print("RESULT %s" % ("VALID" if not errors else "INVALID"))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
