#!/usr/bin/env python3
"""Check that every indexed claim is accounted for in the final result.

The inventory is an observation index, not a verdict.  This small offline gate
prevents an observed claim from disappearing between review passes.
"""
from __future__ import annotations

import argparse
import json
import sys

SUPPORT = {"fully_supported", "partially_supported", "unsupported", "indeterminate"}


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
    findings = result.get("findings", [])
    finding_ids = {f.get("finding_id") for f in findings if isinstance(f, dict)}
    finding_map = {
        f.get("finding_id"): f for f in findings
        if isinstance(f, dict) and f.get("finding_id")
    }
    errors = []
    rows = inventory.get("rows", [])
    if not isinstance(rows, list):
        print("ERROR inventory.rows must be a list")
        return 1
    seen_claim_ids = set()
    for row in rows:
        if not isinstance(row, dict) or not row.get("claim_id"):
            errors.append("inventory row missing claim_id")
            continue
        cid = row["claim_id"]
        if cid in seen_claim_ids:
            errors.append(f"{cid}: duplicate claim_id")
        seen_claim_ids.add(cid)
        fid = row.get("finding_id")
        outcome = row.get("review_outcome")
        # Accept the historical field emitted by older inventories while
        # preferring the explicit review_outcome vocabulary.
        if outcome is None:
            legacy = row.get("recheck_outcome")
            outcome = {"not_applicable": "not_applicable", "remains_uncertain": "needs_review"}.get(legacy)
        support = row.get("support_class")
        if fid:
            if fid not in finding_ids:
                errors.append(f"{cid}: finding_id {fid!r} is absent from result.findings")
            else:
                finding = finding_map[fid]
                # The inventory is the audit trail for the support judgement.
                # A later hand edit must not silently change the class in the
                # result without updating the inventory row as well.
                if finding.get("category") == "citation_support":
                    if finding.get("support_class") != support:
                        errors.append(
                            f"{cid}: support_class {support!r} disagrees with "
                            f"finding {fid!r} ({finding.get('support_class')!r})"
                        )
                    inventory_dims = row.get("support_dimensions")
                    finding_dims = finding.get("support_dimensions")
                    if not isinstance(inventory_dims, list) or not inventory_dims:
                        errors.append(f"{cid}: citation claim needs non-empty support_dimensions")
                    elif finding_dims != inventory_dims:
                        errors.append(
                            f"{cid}: support_dimensions {inventory_dims!r} disagrees with "
                            f"finding {fid!r} ({finding_dims!r})"
                        )
        elif outcome not in {"not_found", "not_applicable", "needs_review"}:
            errors.append(f"{cid}: set finding_id or explicit review_outcome")
        if support not in SUPPORT:
            errors.append(f"{cid}: invalid support_class {support!r}")
    if errors:
        for error in errors:
            print("ERROR " + error)
        return 1
    print(json.dumps({"claims": len(rows), "accounted": len(rows)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
