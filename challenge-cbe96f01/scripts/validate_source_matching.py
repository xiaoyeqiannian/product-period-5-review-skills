#!/usr/bin/env python3
"""Check source-version matching records for citation findings.

The matching records are kept in result.change_log with action
``source_version_match``.  This gate is deliberately offline and only checks
that the record is reproducible from supplied metadata.
"""
from __future__ import annotations

import argparse
import json
import sys

REQUIRED = {
    "marker", "candidate_source_keys", "selected_source_key", "identity_basis",
    "version_basis", "publication_state", "resolution_status",
}
STATES = {"resolved", "ambiguous", "conflict", "unavailable"}
ANOMALY_REQUIRED = {
    "action", "anomaly_type", "source_identifiers", "locator",
    "affected_claim_ids", "reliability_transition", "recovery_action",
}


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
    findings = result.get("findings", [])
    finding_ids = {
        item.get("finding_id") for item in findings
        if isinstance(item, dict) and isinstance(item.get("finding_id"), str)
        and item.get("finding_id").strip()
    }
    supplied_source_keys = set()
    sources_checked = result.get("sources_checked", [])
    if isinstance(sources_checked, list):
        for source in sources_checked:
            if not isinstance(source, dict):
                continue
            for key in ("file", "id", "key", "source_id"):
                value = source.get(key)
                if isinstance(value, str) and value.strip():
                    supplied_source_keys.add(value.strip())
    # An anomaly must point to an observed ledger locator.  A free-form
    # location string would make provenance claims impossible to re-check.
    ledger_locators = set()
    ledger = result.get("evidence_ledger", [])
    if isinstance(ledger, list):
        for entry in ledger:
            if isinstance(entry, dict):
                locator = entry.get("locator")
                if isinstance(locator, str) and locator.strip():
                    ledger_locators.add(locator.strip())
    records = [x for x in result.get("change_log", [])
               if isinstance(x, dict) and x.get("action") == "source_version_match"]
    anomalies = [x for x in result.get("change_log", [])
                 if isinstance(x, dict) and x.get("action") == "source_anomaly"]
    by_marker = {}
    marker_counts = {}
    for record in records:
        marker = str(record.get("marker", "")).strip()
        if marker:
            marker_counts[marker] = marker_counts.get(marker, 0) + 1
            by_marker[marker] = record
    errors = []
    for i, anomaly in enumerate(anomalies):
        missing = sorted(ANOMALY_REQUIRED - set(anomaly))
        if missing:
            errors.append(f"source anomaly {i} missing: {', '.join(missing)}")
            continue
        if not isinstance(anomaly["anomaly_type"], str) or not anomaly["anomaly_type"].strip():
            errors.append(f"source anomaly {i} anomaly_type must be non-empty")
        if not isinstance(anomaly["source_identifiers"], list) or not anomaly["source_identifiers"]:
            errors.append(f"source anomaly {i} source_identifiers must be a non-empty list")
        elif not all(isinstance(value, str) and value.strip()
                     for value in anomaly["source_identifiers"]):
            errors.append(f"source anomaly {i} source_identifiers must contain non-empty strings")
        # An anomaly is provenance metadata, so it must be backed by the
        # explicit source inventory even when that inventory is otherwise
        # empty. Do not let an empty set make fabricated identifiers pass.
        elif not supplied_source_keys:
            errors.append(f"source anomaly {i} has no sources_checked provenance rows")
        elif (unknown := sorted(set(anomaly["source_identifiers"]) - supplied_source_keys)):
            errors.append(f"source anomaly {i} source_identifiers not present in sources_checked: {unknown}")
        if not isinstance(anomaly["affected_claim_ids"], list) or not anomaly["affected_claim_ids"]:
            errors.append(f"source anomaly {i} affected_claim_ids must be a non-empty list")
        elif not all(isinstance(value, str) and value.strip()
                     for value in anomaly["affected_claim_ids"]):
            errors.append(f"source anomaly {i} affected_claim_ids must contain non-empty strings")
        elif (unknown := sorted(set(anomaly["affected_claim_ids"]) - finding_ids)):
            errors.append(f"source anomaly {i} affected_claim_ids not present in findings: {unknown}")
        for field in ("locator", "reliability_transition", "recovery_action"):
            if not isinstance(anomaly[field], str) or not anomaly[field].strip():
                errors.append(f"source anomaly {i} {field} must be non-empty")
        # Every anomaly locator must resolve to an observed ledger entry.  Keep
        # this check unconditional so an empty or omitted ledger cannot turn a
        # free-form locator into apparently grounded provenance.
        if (isinstance(anomaly.get("locator"), str)
                and anomaly["locator"].strip() not in ledger_locators):
            errors.append(
                f"source anomaly {i} locator is not present in evidence_ledger: "
                f"{anomaly['locator']!r}"
            )
        # A source/version anomaly invalidates citation support until the
        # affected claim is independently rechecked. Enforce the downgrade
        # here so a well-formed anomaly cannot coexist with a falsely
        # confirmed citation finding.
        for claim_id in anomaly.get("affected_claim_ids", []):
            affected = next((f for f in findings
                             if isinstance(f, dict)
                             and f.get("finding_id") == claim_id), None)
            if isinstance(affected, dict) and affected.get("category") == "citation_support":
                if (affected.get("support_class") != "indeterminate"
                        or affected.get("status") not in {"needs_review", "not_found"}):
                    errors.append(
                        f"source anomaly {i} requires citation finding {claim_id!r} "
                        "to be indeterminate and needs_review/not_found"
                    )
    for i, record in enumerate(records):
        missing = sorted(REQUIRED - set(record))
        if missing:
            errors.append(f"matching record {i} missing: {', '.join(missing)}")
            continue
        marker = record.get("marker")
        if not isinstance(marker, str) or not marker.strip():
            errors.append(f"matching record {i} marker must be a non-empty citation marker")
        if not isinstance(record["candidate_source_keys"], list) or not record["candidate_source_keys"]:
            errors.append(f"matching record {i} candidate_source_keys must be non-empty list")
        elif not all(isinstance(key, str) and key.strip() for key in record["candidate_source_keys"]):
            errors.append(f"matching record {i} candidate_source_keys must contain non-empty strings")
        elif len(set(record["candidate_source_keys"])) != len(record["candidate_source_keys"]):
            errors.append(f"matching record {i} candidate_source_keys must be unique")
        else:
            # Every candidate must be backed by an explicit provenance row.
            # An empty sources_checked set must fail closed instead of allowing
            # fabricated keys to pass when no source inventory was supplied.
            unknown = sorted(set(record["candidate_source_keys"]) - supplied_source_keys)
            if unknown:
                errors.append(
                    f"matching record {i} candidate_source_keys not present in sources_checked: {unknown}"
                )
        if record["resolution_status"] not in STATES:
            errors.append(f"matching record {i} has invalid resolution_status")
        selected = record["selected_source_key"]
        if record["resolution_status"] == "resolved":
            if not isinstance(selected, str) or not selected.strip():
                errors.append(f"matching record {i} resolved without selected_source_key")
            elif selected not in record["candidate_source_keys"]:
                errors.append(f"matching record {i} selected_source_key is not one of candidate_source_keys")
        elif selected is not None:
            errors.append(f"matching record {i} unresolved status must have selected_source_key=null")
        if not isinstance(record["publication_state"], str) or not record["publication_state"].strip():
            errors.append(f"matching record {i} publication_state must be non-empty string")
        if not isinstance(record["identity_basis"], str) or not record["identity_basis"].strip():
            errors.append(f"matching record {i} identity_basis must quote observed evidence")
        if not isinstance(record["version_basis"], str) or not record["version_basis"].strip():
            errors.append(f"matching record {i} version_basis must state evidence or absence")
    for marker, count in marker_counts.items():
        if count > 1:
            errors.append(f"duplicate source_version_match marker {marker!r} ({count} records)")
    citation_count = 0
    for i, finding in enumerate(findings):
        if not isinstance(finding, dict) or finding.get("category") != "citation_support":
            continue
        citation_count += 1
        marker = str(finding.get("citation_or_source", "")).strip()
        if not marker or marker not in by_marker:
            errors.append(f"citation finding {i} has no source_version_match for marker {marker!r}")
        elif by_marker[marker].get("resolution_status") != "resolved" and finding.get("support_class") != "indeterminate":
            errors.append(f"citation finding {i} must be indeterminate when matching is unresolved")
    print(json.dumps({"matching_records": len(records), "citation_findings": citation_count,
                      "errors": errors}, ensure_ascii=False))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
