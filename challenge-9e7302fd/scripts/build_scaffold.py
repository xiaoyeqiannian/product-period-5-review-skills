#!/usr/bin/env python3
"""Create an early, schema-valid result.json scaffold for the runtime case.

Usage:
  python3 build_scaffold.py --input /input --out /app/output/result.json \
      [--extraction /app/output/extraction.json]

The scaffold is intentionally honest: it records `status: "blocked"` with no
findings until the reviewer replaces it with real, evidence-grounded findings.
It exists so a valid contract-complete file is on disk from the start and so
every runtime `output_contract` field name is preserved.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


def _find_case(input_dir):
    for rel in ("case.json", "task/case.json", "input/case.json"):
        p = os.path.join(input_dir, rel)
        if os.path.isfile(p):
            return p
    for root, _, files in os.walk(input_dir):
        for fn in sorted(files):
            if fn.lower() == "case.json":
                return os.path.join(root, fn)
    return None


def _case_id(case, case_path):
    if isinstance(case, dict):
        for key in ("case_id", "caseId", "id"):
            v = case.get(key)
            if isinstance(v, str) and v.strip():
                return v.strip(), "case.json:%s" % key
        for key in ("case", "task", "meta", "metadata"):
            v = case.get(key)
            if isinstance(v, dict):
                cid, src = _case_id(v, case_path)
                if cid:
                    return cid, "%s.%s" % (key, src)
    digest = hashlib.sha256(Path(case_path).read_bytes()).hexdigest()[:8] if case_path else "nocase"
    return "runtime-case-%s" % digest, "derived from sha256(case.json)"


def _contract_fields(case):
    if not isinstance(case, dict):
        return []
    candidates = [case.get("output_contract"), case.get("outputContract")]
    for key in ("task", "case", "config", "meta", "metadata"):
        v = case.get(key)
        if isinstance(v, dict):
            candidates.extend([v.get("output_contract"), v.get("outputContract")])
    fields = []
    for c in candidates:
        if isinstance(c, list):
            for item in c:
                if isinstance(item, str):
                    fields.append(item)
                elif isinstance(item, dict):
                    for k in ("name", "field", "key", "id"):
                        if isinstance(item.get(k), str):
                            fields.append(item[k])
                            break
        elif isinstance(c, str):
            parts = [p.strip() for p in c.split(",") if p.strip()]
            norm = [re.split(r"[\[\.]", p)[0].strip().strip("`'\" ") for p in parts]
            if len(parts) >= 2 and all(n and re.match(r"^[A-Za-z_][A-Za-z0-9_\-]*$", n) for n in norm):
                fields.extend(parts)
        elif isinstance(c, dict):
            props = c.get("properties")
            if isinstance(props, dict):
                fields.extend(str(k) for k in props.keys())
                continue
            inner = False
            for key in ("fields", "required_fields", "requiredFields", "required", "items"):
                if isinstance(c.get(key), list):
                    inner = True
                    for item in c[key]:
                        if isinstance(item, str):
                            fields.append(item)
                        elif isinstance(item, dict):
                            for k in ("name", "field", "key", "id"):
                                if isinstance(item.get(k), str):
                                    fields.append(item[k])
                                    break
                elif isinstance(c.get(key), dict):
                    inner = True
                    fields.extend(str(k) for k in c[key].keys())
            if not inner:
                fields.extend(str(k) for k in c.keys())
    out = []
    for f in fields:
        f = str(f or "").strip().strip("`'\" ")
        f = re.split(r"[\[\.]", f)[0].strip().strip("`'\" ")
        if f and f.replace("-", "_").isidentifier() and f not in out:
            out.append(f)
    return out


_KNOWN_CONTRACT_FIELDS = {
    "case_id", "status", "summary", "coverage", "findings", "evidence_index",
    "not_checked", "change_log", "limitations", "self_check", "uncertainty",
    "uncertainties", "source_inventory", "source_files", "extraction_assessment",
    "review", "report", "notes", "metadata", "issues", "results", "verdict",
    "primary_result", "overall_assessment", "assessment", "conclusion",
    "review_notes", "review-notes",
}
_TASK_FIELD_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "must", "should",
    "include", "includes", "including", "result", "results", "json", "field",
    "fields", "required", "optional", "additional", "output", "outputs",
    "contract", "schema", "example", "format", "content", "value", "values",
    "list", "object", "array", "string", "boolean", "number", "true", "false",
    "null", "task", "case", "file", "files", "input", "app", "runtime",
}


def _valid_task_field_token(tok):
    tok = str(tok or "").strip().strip("`'\".,:; ")
    tok = re.split(r"[\[\.]", tok)[0].strip().strip("`'\" ")
    if not tok or not re.match(r"^[A-Za-z_][A-Za-z0-9_\-]*$", tok):
        return False
    low = tok.lower()
    if low in _TASK_FIELD_STOPWORDS:
        return False
    if "_" in tok or "-" in tok:
        return True
    if low in _KNOWN_CONTRACT_FIELDS:
        return True
    if re.search(r"[a-z][A-Z]", tok):
        return True
    return False


def _fields_from_task_text(text):
    """Conservatively parse output_contract field names mentioned in task.md."""
    fields = []
    if not text:
        return fields

    def collect(obj):
        if isinstance(obj, list):
            vals = [x for x in obj if isinstance(x, str)]
            if vals and all(_valid_task_field_token(v) for v in vals):
                fields.extend(vals)
        elif isinstance(obj, dict):
            fields.extend(_contract_fields(obj))

    for m in re.finditer(r"```(?:json|json5)?\s*\n(.*?)```", text, re.S | re.I):
        block = m.group(1).strip()
        for cand in [block] + [ln for ln in block.splitlines() if ln.strip()]:
            try:
                obj = json.loads(cand)
            except Exception:
                continue
            collect(obj)
    stripped = text.strip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            collect(json.loads(stripped))
        except Exception:
            pass
    for m in re.finditer(r"output[\s_-]?contract\s*[:=]\s*\[([^\]]*)\]", text, re.I | re.S):
        for groups in re.findall(r'"([^"]+)"|\'([^\']+)\'|`([^`]+)`|([A-Za-z_][A-Za-z0-9_\-]*)', m.group(1)):
            val = next((x for x in groups if x), "")
            if _valid_task_field_token(val):
                fields.append(val)
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        if not re.search(r"output[\s_-]?contract", line, re.I):
            continue
        tail = re.split(r"output[\s_-]?contract\s*[:=]", line, maxsplit=1, flags=re.I)
        if len(tail) == 2:
            cand = tail[1].strip()
            if cand and not cand.startswith("["):
                parts = [p.strip().strip("`'\" ") for p in re.split(r"[,，;；|]", cand) if p.strip()]
                if len(parts) >= 2 and all(_valid_task_field_token(p) for p in parts):
                    fields.extend(parts)
        for l in lines[idx + 1: min(len(lines), idx + 36)]:
            l = l.strip()
            if not l:
                continue
            if l.startswith("#") or l.startswith("```"):
                break
            for b in re.findall(r"`([^`]+)`", l):
                if _valid_task_field_token(b):
                    fields.append(b)
            if l.startswith("|"):
                for c in l.strip("|").split("|"):
                    c = c.strip().strip("`* ")
                    if _valid_task_field_token(c):
                        fields.append(c)
            elif l.startswith(("-", "*", "+")) or re.match(r"^\d+[\.)]", l):
                cand = re.sub(r"^[-*+\d\.)\s]+", "", l).strip().strip("`")
                tok = re.split(r"[\s:：]", cand)[0].strip().strip("`")
                if _valid_task_field_token(tok):
                    fields.append(tok)
    out = []
    for f in fields:
        f = str(f or "").strip().strip("`'\" ")
        f = re.split(r"[\[\.]", f)[0].strip().strip("`'\" ")
        if f and f not in out and _valid_task_field_token(f):
            out.append(f)
    return out


def _find_task(input_dir):
    for rel in ("task.md", "TASK.md", "input/task.md"):
        p = os.path.join(input_dir, rel)
        if os.path.isfile(p):
            return p
    for root, _, files in os.walk(input_dir):
        for fn in sorted(files):
            if fn.lower() == "task.md":
                return os.path.join(root, fn)
    return None


def _default_for_unknown(name):
    n = str(name or "").lower()
    if n in {"review", "report", "metadata", "assessment", "result", "primary_result", "summary"}:
        return {}
    if n.endswith(("s", "_list", "_notes", "notes", "inventory", "uncertainty", "uncertainties")) or n in {"issues", "items"}:
        return []
    return ""


def _defaults_for_field(name, case_id, extracted_files, now):
    mapping = {
        "case_id": case_id,
        "status": "blocked",
        "summary": {
            "overall_assessment": "Scaffold created before review; replace with evidence-grounded findings.",
            "critical_count": 0,
            "major_count": 0,
            "minor_count": 0,
            "unassessable_count": 0,
        },
        "coverage": {
            "facets": {k: {"status": "not_checkable", "issues": []} for k in (
                "research_design", "variable_definitions", "statistical_methods",
                "sample_size_power", "results_reporting")},
            "lenses": {k: "not_checkable" for k in (
                "fact_check", "citation_support", "method_design",
                "statistical_reporting", "argument_chain", "academic_norms")},
        },
        "findings": [],
        "evidence_index": [],
        "not_checked": [],
        "change_log": [{"time": now, "action": "scaffold created", "files": []}],
        "limitations": ["scaffold only; review not yet performed"],
        "self_check": {
            "all_findings_have_location": True,
            "all_findings_have_category_and_severity": True,
            "uncertainty_marked": True,
            "source_files_read": extracted_files,
        },
        "uncertainty": [],
        "uncertainties": [],
        "limitations": ["scaffold only; review not yet performed"],
        "source_inventory": [{"file": f, "status": "pending"} for f in extracted_files],
        "source_files": extracted_files,
        "extraction_assessment": {"files": [{"file": f, "status": "pending"} for f in extracted_files]},
        "review": {},
        "report": {},
        "notes": [],
        "metadata": {"case_id": case_id, "created_at": now, "scaffold": True},
    }
    if name in mapping:
        return mapping[name]
    return _default_for_unknown(name)


def _inventory_from_extraction(extraction):
    records = []
    if isinstance(extraction, dict):
        for rec in extraction.get("files", []) or []:
            if not isinstance(rec, dict) or not rec.get("path"):
                continue
            text_present = bool(rec.get("text_present"))
            tables_present = bool(rec.get("tables_present"))
            figures_present = bool(rec.get("figures_present"))
            error = rec.get("error")
            if error:
                status = "unreadable"
            elif text_present or tables_present or figures_present or rec.get("formulas"):
                status = "extracted"
            elif rec.get("truncated"):
                status = "partial"
            else:
                status = "empty"
            warnings = rec.get("warnings") or []
            records.append({
                "file": rec.get("path"),
                "status": status,
                "method": rec.get("method"),
                "text_present": text_present,
                "tables_present": tables_present,
                "figures_present": figures_present,
                "ocr_used": bool(rec.get("ocr_used")),
                "truncated": bool(rec.get("truncated")),
                "warning_count": len(warnings) if isinstance(warnings, list) else 0,
                "error": error,
            })
    return records


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--out", default="/app/output/result.json")
    ap.add_argument("--extraction", default=None)
    ap.add_argument("--contract-out", default=None,
                    help="Runtime contract plan output (default: contract.json next to result.json)")
    args = ap.parse_args(argv)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    case_path = _find_case(args.input)
    case = {}
    if case_path:
        try:
            case = json.loads(Path(case_path).read_text(encoding="utf-8"))
        except Exception:
            case = {}
    case_id, source = _case_id(case, case_path)
    extracted_files = []
    extraction = {}
    if args.extraction and os.path.isfile(args.extraction):
        try:
            extraction = json.loads(Path(args.extraction).read_text(encoding="utf-8"))
            extracted_files = [r.get("path") for r in extraction.get("files", []) if r.get("path")]
        except Exception:
            pass
    inventory = _inventory_from_extraction(extraction)
    contract_path = args.contract_out
    if not contract_path:
        contract_path = str(Path(args.out).with_name("contract.json"))
    try:
        import contract_probe
        task_path = _find_task(args.input)
        task_text = Path(task_path).read_text(encoding="utf-8", errors="replace") if task_path else ""
        contract_plan = contract_probe.analyze_contract(
            case, task_text, case_path=case_path, case_id=case_id,
            case_id_source=source, extraction=extraction, input_dir=args.input,
        )
        contract_plan["output_path"] = args.out
        Path(contract_path).parent.mkdir(parents=True, exist_ok=True)
        Path(contract_path).write_text(
            json.dumps(contract_plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Exception as exc:
        print("WARNING: contract plan could not be written: %s" % exc, file=sys.stderr)
        contract_path = None
    contract = _contract_fields(case)
    task_path = _find_task(args.input)
    if task_path:
        try:
            task_text = Path(task_path).read_text(encoding="utf-8", errors="replace")
            for f in _fields_from_task_text(task_text):
                if f not in contract:
                    contract.append(f)
        except Exception:
            pass
    result = {}
    # Always include the Skill's required schema fields first.
    for name in ("case_id", "status", "summary", "coverage", "findings",
                 "evidence_index", "not_checked", "change_log", "limitations", "self_check"):
        result[name] = _defaults_for_field(name, case_id, extracted_files, now)
    # Then preserve every runtime output_contract field name.
    for name in contract:
        result.setdefault(name, _defaults_for_field(name, case_id, extracted_files, now))
    if inventory:
        result["source_inventory"] = inventory
        result["source_files"] = extracted_files
        result["extraction_assessment"] = {
            "files": inventory,
            "read_count": sum(1 for r in inventory if r["status"] == "extracted"),
            "unreadable_count": sum(1 for r in inventory if r["status"] == "unreadable"),
            "truncated_count": sum(1 for r in inventory if r["truncated"]),
        }
    result["change_log"] = [{"time": now, "action": "scaffold created", "files": extracted_files,
                             "case_id_source": source}]
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Wrote scaffold %s (case_id=%s, contract_fields=%s%s)"
          % (out_path, case_id, ",".join(contract) if contract else "none",
             ", contract_plan=%s" % contract_path if contract_path else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
