#!/usr/bin/env python3
"""Check both directions of the citation graph.

This gate is deliberately conservative. It reports citation markers observed in
the claim inventory that have no finding, and source-version records that are
never linked to an observed marker. It never assigns a scientific judgement.
"""
from __future__ import annotations
import argparse, json, sys

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inventory", required=True)
    ap.add_argument("--result", required=True)
    args = ap.parse_args()
    try:
        inventory = json.load(open(args.inventory, encoding="utf-8"))
        result = json.load(open(args.result, encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR cannot read inputs: {exc}")
        return 2
    rows = inventory.get("rows", [])
    findings = result.get("findings", [])
    def marker_values(value):
        """Normalize the inventory's scalar or multi-source marker shape."""
        if isinstance(value, list):
            return {str(item).strip() for item in value if str(item).strip()}
        if value:
            return {str(value).strip()}
        return set()

    observed = set()
    for row in rows:
        if isinstance(row, dict):
            observed.update(marker_values(row.get("citation_marker")))
    linked = {str(f.get("citation_or_source")).strip() for f in findings
              if isinstance(f, dict) and f.get("category") == "citation_support"
              and f.get("citation_or_source")}
    matches = [x for x in result.get("change_log", [])
               if isinstance(x, dict) and x.get("action") == "source_version_match"]
    matched = {str(x.get("marker")).strip() for x in matches if x.get("marker")}
    errors = []
    warnings = []
    def explicit_outcome(marker):
        for row in rows:
            if not isinstance(row, dict) or marker not in marker_values(row.get("citation_marker")):
                continue
            outcome = row.get("review_outcome")
            if outcome is None:
                outcome = {"not_applicable": "not_applicable",
                           "remains_uncertain": "needs_review"}.get(row.get("recheck_outcome"))
            if outcome in {"not_found", "not_applicable", "needs_review"}:
                return True
        return False
    for marker in sorted(observed):
        if marker not in linked and not explicit_outcome(marker):
            errors.append(f"observed citation marker has no finding or explicit outcome: {marker}")
        # A pending inventory row may legitimately lack a matching record. Once
        # a citation finding is emitted, source-version matching is mandatory.
        if marker in linked and marker not in matched:
            errors.append(f"observed citation marker has no source_version_match: {marker}")
    for marker in sorted(matched - observed):
        warnings.append(f"source_version_match marker not observed in inventory: {marker}")
    print(json.dumps({"observed_markers": len(observed), "linked_markers": len(linked),
                      "matching_records": len(matches), "warnings": warnings,
                      "errors": errors}, ensure_ascii=False))
    return 1 if errors else 0

if __name__ == "__main__":
    sys.exit(main())
