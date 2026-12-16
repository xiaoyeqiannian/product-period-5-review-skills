#!/usr/bin/env python3
"""Check that every review family has an explicit, consistent outcome."""
from __future__ import annotations
import argparse
import json

CATEGORIES = {"fact_verification", "citation_support", "source_reliability", "evidence_location", "methods_statistics", "reasoning_chain", "academic_norms"}
OUTCOMES = {"checked_clear", "issues_found", "not_applicable", "not_run"}
STATUSES = {"confirmed", "likely", "needs_review", "not_found"}

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--result", required=True)
    args = ap.parse_args()
    try:
        with open(args.result, encoding="utf-8") as fh:
            result = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR cannot read result: {exc}")
        return 2
    errors = []
    summary = result.get("category_summary")
    if not isinstance(summary, dict):
        print("ERROR category_summary must be an object")
        return 1
    if set(summary) != CATEGORIES:
        errors.append("category_summary must contain exactly the seven review families")
    for category in CATEGORIES:
        if summary.get(category) not in OUTCOMES:
            errors.append(f"{category}: invalid or missing outcome {summary.get(category)!r}")
    findings = result.get("findings")
    if not isinstance(findings, list):
        errors.append("findings must be a list")
        findings = []
    by_category = {category: [] for category in CATEGORIES}
    for index, finding in enumerate(findings):
        if not isinstance(finding, dict):
            errors.append(f"findings[{index}] must be an object")
            continue
        category = finding.get("category")
        if category not in CATEGORIES:
            errors.append(f"findings[{index}] has invalid category {category!r}")
            continue
        if finding.get("status") not in STATUSES:
            errors.append(f"findings[{index}] has invalid status {finding.get('status')!r}")
        by_category[category].append(finding)
    for category in CATEGORIES:
        outcome = summary.get(category)
        rows = by_category[category]
        if outcome == "issues_found" and not rows:
            errors.append(f"{category}: issues_found requires at least one finding")
        # An issues_found summary must expose an actionable or unresolved
        # issue.  A category containing only not_found rows is semantically
        # clear and must use checked_clear instead.
        if outcome == "issues_found" and rows and all(
            row.get("status") == "not_found" for row in rows
        ):
            errors.append(
                f"{category}: issues_found cannot contain only not_found findings"
            )
        if outcome == "checked_clear" and any(row.get("status") != "not_found" for row in rows):
            errors.append(f"{category}: checked_clear requires only not_found findings")
        if outcome in {"not_applicable", "not_run"} and rows:
            errors.append(f"{category}: {outcome} cannot contain findings")
        if outcome == "not_run" and result.get("status") == "pass":
            errors.append(f"{category}: not_run is incompatible with result status pass")
        # A report with an unexamined family is incomplete even when another
        # family contains confirmed issues.  Keep the top-level state honest so
        # downstream consumers do not mistake a partial audit for a complete
        # issues report.  The runtime may still return the findings already
        # collected, but must label the result needs_review or failed.
        if outcome == "not_run" and result.get("status") in {"pass", "issues_found"}:
            errors.append(
                f"{category}: not_run requires top-level status needs_review or failed"
            )
    if errors:
        for error in errors:
            print("ERROR " + error)
        return 1
    print(json.dumps({"categories": len(CATEGORIES), "findings": len(findings), "valid": True}))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
