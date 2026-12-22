#!/usr/bin/env python3
"""Validate the result.json contract without reading any case answers.

Usage:
  python3 validate_result.py result.json
  python3 validate_result.py result.json --case /input/case.json \
      --extraction /app/output/extraction.json [--strict-grounding]

Structural checks:
  * required top-level fields and honest (non-placeholder) case_id
  * all runtime `output_contract` field names are present (when --case given)
  * coverage over all five facets and all six lenses with legal statuses
  * unique finding_id and legal facet/lens/category/severity
  * every finding has a location and reproducible fields
  * summary counts match findings
  * numeric claims carry formula/operands/tolerance or not_checkable
  * excerpt grounding against extraction.json (warnings; errors with
    --strict-grounding)

Exit code 0 = contract satisfied (warnings allowed unless strict), 1 = rejected.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

FACETS = {"research_design", "variable_definitions", "statistical_methods",
          "sample_size_power", "results_reporting"}
LENSES = {"fact_check", "citation_support", "method_design",
          "statistical_reporting", "argument_chain", "academic_norms"}
COVERAGE_STATUS = {"checked", "partial", "not_checkable"}
CATEGORIES = {"error", "insufficient_evidence", "reporting_or_norm",
              "recommendation", "confirmed_ok"}
SEVERITIES = {"critical", "major", "minor", "suggestion", "unassessable"}
REQUIRED = {"case_id", "status", "summary", "coverage", "findings",
            "evidence_index", "not_checked", "change_log", "limitations", "self_check"}
SUMMARY_COUNTS = {"critical_count": "critical", "major_count": "major",
                  "minor_count": "minor", "unassessable_count": "unassessable"}
FINDING_REQUIRED = ("finding_id", "facet", "lens", "category", "severity", "status",
                    "location", "evidence", "judgment", "impact", "revision_action",
                    "verification", "confidence")

# Boundary-token numeric claim detector. Word boundaries only; no bare "ci".
NUMERIC_PATTERNS = (
    re.compile(r"\bp-?\s*value\b"),
    re.compile(r"\bp\s*[<=>]\s*0?\.\d"),
    re.compile(r"\bci\b"),
    re.compile(r"confidence interval"),
    re.compile(r"\b(percent|percentage|proportion)\b"),
    re.compile(r"\bdenominator\b"),
    re.compile(r"\b(odds|risk|hazard)\s+ratio\b"),
    re.compile(r"\b(mean|median|sd|se|standard deviation|standard error)\b"),
    re.compile(r"\bdegrees?\s+of\s+freedom\b"),
    re.compile(r"\bd\s*f\s*="),
)
NUMERIC_EVIDENCE = ("formula", "operand", "tolerance", "not_checkable")
FIELD_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_\-]*$")


def fail(msg):
    print("ERROR: " + msg)
    return 1


def is_numeric_claim(finding):
    blob = json.dumps(finding, ensure_ascii=False).lower()
    return any(p.search(blob) for p in NUMERIC_PATTERNS)


def _flatten_items(value):
    out = []
    if isinstance(value, list):
        for item in value:
            if isinstance(item, str):
                out.append(item)
            elif isinstance(item, dict):
                for k in ("name", "field", "key", "id"):
                    if isinstance(item.get(k), str):
                        out.append(item[k])
                        break
    return out


def _normalize_field_name(f):
    f = str(f or "").strip().strip("`'\" ")
    # Accept path-ish contract entries such as findings[].location or findings.location.
    f = re.split(r"[\[\.]", f)[0].strip().strip("`'\" ")
    return f


def output_contract_fields(case):
    """Best-effort extraction of field names from case.json output_contract."""
    candidates = []
    if isinstance(case, dict):
        candidates.append(case.get("output_contract"))
        candidates.append(case.get("outputContract"))
        for key in ("task", "case", "config", "meta", "metadata"):
            v = case.get(key)
            if isinstance(v, dict):
                candidates.append(v.get("output_contract"))
                candidates.append(v.get("outputContract"))
    fields = []
    for c in candidates:
        if isinstance(c, list):
            fields.extend(_flatten_items(c))
        elif isinstance(c, str):
            parts = [p.strip() for p in c.split(",") if p.strip()]
            norm = [_normalize_field_name(p) for p in parts]
            if len(parts) >= 2 and all(FIELD_NAME_RE.match(p) for p in norm):
                fields.extend(parts)
        elif isinstance(c, dict):
            props = c.get("properties")
            if isinstance(props, dict):
                fields.extend(str(k) for k in props.keys())
                continue
            found = False
            for key in ("fields", "required_fields", "requiredFields", "required", "items"):
                if isinstance(c.get(key), list):
                    found = True
                    fields.extend(_flatten_items(c[key]))
            if not found:
                fields.extend(k for k in c.keys() if isinstance(k, str))
    seen = []
    for f in fields:
        f = _normalize_field_name(f)
        if f and FIELD_NAME_RE.match(f) and f not in seen:
            seen.append(f)
    return seen


def case_id_from_case(case):
    if not isinstance(case, dict):
        return None
    for key in ("case_id", "caseId", "id"):
        v = case.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    for key in ("case", "task", "meta", "metadata"):
        v = case.get(key)
        if isinstance(v, dict):
            cid = case_id_from_case(v)
            if cid:
                return cid
    return None


def _normalize_for_match(text):
    text = str(text or "")
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2212", "-").replace("\u2013", "-").replace("\u2014", "-")
    text = re.sub(r"\s+", " ", text)
    # Treat p = 0.03 and p=0.03 as equivalent during grounding.
    text = re.sub(r"\s*([<>=≤≥±])\s*", r"\1", text)
    return text.strip().lower()


def _fragments(excerpt):
    parts = re.split(r"\s*(?:\.\.\.|\u2026)\s*", str(excerpt or ""))
    return [p for p in (_normalize_for_match(x).strip(" \"'") for x in parts) if len(p) >= 3]


def _corpus_for_source(extraction, source_file):
    """Return normalized concatenated text for a source file, or None."""
    if not extraction:
        return None
    files = extraction.get("files", []) if isinstance(extraction, dict) else []
    target = str(source_file or "").replace("\\", "/").lstrip("./")
    base = target.rsplit("/", 1)[-1]
    for rec in files:
        rel = str(rec.get("path", "")).replace("\\", "/").lstrip("./")
        if rel == target or rel.rsplit("/", 1)[-1] == base or (target and rel.endswith("/" + target)):
            chunks = []
            chunks.extend(str(x) for x in rec.get("lines", []))
            # Structured tables may contain content not present in lines.
            for tbl in rec.get("tables", []) or []:
                for row in tbl.get("rows", []) or []:
                    if isinstance(row, list):
                        chunks.append(" | ".join(str(x) for x in row))
                    elif isinstance(row, dict):
                        chunks.append(" | ".join(str(c.get("value", "")) for c in row.get("cells", [])))
            return _normalize_for_match("\n".join(chunks))
    return None


def check_grounding(data, extraction, strict, warnings):
    errors = []
    # Check finding excerpts and evidence_index excerpts.
    checks = []
    for i, f in enumerate(data.get("findings", []), 1):
        if not isinstance(f, dict):
            continue
        ev = f.get("evidence") if isinstance(f.get("evidence"), dict) else {}
        excerpt = ev.get("excerpt")
        source = ev.get("source_file")
        if not source:
            # If location names a known file, use it.
            loc = str(f.get("location", ""))
            for rec in extraction.get("files", []) if isinstance(extraction, dict) else []:
                name = str(rec.get("path", ""))
                if name and (name in loc or name.rsplit("/", 1)[-1] in loc):
                    source = name
                    break
        if excerpt and ev.get("evidence_status") == "available":
            if source:
                checks.append((("finding %d" % i), source, excerpt))
            else:
                msg = "finding %d: available excerpt has no evidence.source_file" % i
                (errors if strict else warnings).append(msg)
    for i, item in enumerate(data.get("evidence_index", []) or [], 1):
        if isinstance(item, dict) and item.get("excerpt") and item.get("evidence_status") == "available":
            src = item.get("source_file") or item.get("file")
            if src:
                checks.append((("evidence_index %d" % i), src, item["excerpt"]))
            else:
                msg = "evidence_index %d: available excerpt has no source_file" % i
                (errors if strict else warnings).append(msg)
    for label, source, excerpt in checks:
        corpus = _corpus_for_source(extraction, source)
        if corpus is None:
            msg = "%s: source_file %r not found in extraction.json" % (label, source)
            (errors if strict else warnings).append(msg)
            continue
        frags = _fragments(excerpt)
        if not frags:
            continue
        missing = [frag for frag in frags if frag not in corpus]
        if missing:
            msg = "%s: excerpt not found verbatim in %r (first missing fragment: %r)" % (
                label, source, missing[0][:120])
            (errors if strict else warnings).append(msg)
    return errors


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
    if not tok or not FIELD_NAME_RE.match(tok):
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


def task_contract_fields(text):
    """Conservatively parse output_contract field names from task.md."""
    fields = []
    if not text:
        return fields

    def collect(obj):
        if isinstance(obj, list):
            vals = [x for x in obj if isinstance(x, str)]
            if vals and all(_valid_task_field_token(v) for v in vals):
                fields.extend(vals)
        elif isinstance(obj, dict):
            fields.extend(output_contract_fields(obj))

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


def _value_present(value):
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    return True


def _runtime_context(case, task_text, case_path, extraction):
    try:
        import contract_probe
    except Exception:
        return {}
    try:
        return contract_probe.analyze_contract(
            case or {}, task_text or "", case_path=case_path,
            extraction=extraction or {}, input_dir=None,
        )
    except Exception:
        return {}


def _check_nested_value(data, entry):
    root = entry.get("root")
    keys = entry.get("keys") or []
    if not root or not keys:
        return None
    if root == "findings":
        findings = data.get("findings")
        if not isinstance(findings, list):
            return "findings must be an array for contract path %s" % entry.get("path")
        for index, finding in enumerate(findings, 1):
            if not isinstance(finding, dict):
                return "finding %d must be an object for contract path %s" % (index, entry.get("path"))
            current = finding
            for key in keys:
                if not isinstance(current, dict) or key not in current:
                    return "finding %d missing nested contract field %s" % (index, entry.get("path"))
                current = current[key]
            if not _value_present(current):
                return "finding %d has empty nested contract field %s" % (index, entry.get("path"))
        return None
    current = data.get(root)
    if not isinstance(current, dict):
        return "missing nested contract path %s" % entry.get("path")
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return "missing nested contract path %s" % entry.get("path")
        current = current[key]
    if not _value_present(current):
        return "empty nested contract path %s" % entry.get("path")
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("result")
    ap.add_argument("--case", default=None)
    ap.add_argument("--task", default=None)
    ap.add_argument("--extraction", default=None)
    ap.add_argument("--strict-grounding", action="store_true")
    args = ap.parse_args(argv)
    path = args.result
    warnings = []

    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as exc:
        return fail("invalid JSON: %s" % exc)
    if not isinstance(data, dict):
        return fail("top-level JSON must be an object")

    missing = REQUIRED - set(data)
    if missing:
        return fail("missing top-level fields: " + ", ".join(sorted(missing)))

    extraction_data = {}
    if args.extraction:
        try:
            extraction_data = json.loads(Path(args.extraction).read_text(encoding="utf-8"))
        except Exception as exc:
            return fail("invalid extraction.json: %s" % exc)

    case = None
    contract_fields = []
    expected_case_id = None
    task_text = ""
    if args.case:
        try:
            case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        except Exception as exc:
            warnings.append("could not read --case %s: %s" % (args.case, exc))
        if case is not None:
            contract_fields = output_contract_fields(case)
            expected_case_id = case_id_from_case(case)
    task_paths = []
    if args.task:
        task_paths.append(Path(args.task))
    if args.case:
        task_paths.append(Path(args.case).with_name("task.md"))
    for tp in task_paths:
        try:
            if tp.is_file():
                content = tp.read_text(encoding="utf-8", errors="replace")
                task_text += "\n" + content
                for f in task_contract_fields(content):
                    if f not in contract_fields:
                        contract_fields.append(f)
        except Exception as exc:
            warnings.append("could not read task instructions %s: %s" % (tp, exc))

    runtime = _runtime_context(case if case is not None else {}, task_text, args.case, extraction_data)
    for f in runtime.get("required_fields", []):
        if isinstance(f, str) and f and f not in contract_fields:
            contract_fields.append(f)
    missing_contract = [f for f in contract_fields if f not in data]
    if missing_contract:
        return fail("missing output_contract field(s): " + ", ".join(missing_contract))

    nested_fields = runtime.get("required_nested_fields", [])
    for entry in nested_fields:
        problem = _check_nested_value(data, entry)
        if problem:
            return fail(problem)

    structured_facets = [str(x) for x in runtime.get("structured_facets", []) if str(x).strip()]
    structured_lenses = [str(x) for x in runtime.get("structured_lenses", []) if str(x).strip()]
    allowed_values = runtime.get("allowed_values", {}) or {}
    facet_allowed = set(FACETS) | {str(x) for x in structured_facets} | {
        str(x) for x in allowed_values.get("facet", [])}
    lens_allowed = set(LENSES) | {str(x) for x in structured_lenses} | {
        str(x) for x in allowed_values.get("lens", [])}
    category_allowed = set(CATEGORIES) | {str(x) for x in allowed_values.get("category", [])}
    severity_allowed = set(SEVERITIES) | {str(x) for x in allowed_values.get("severity", [])}
    required_finding_fields = [str(x) for x in runtime.get("required_finding_fields", []) if str(x).strip()]

    # Known semantic contract fields should carry runtime content, not bare defaults.
    if extraction_data:
        extracted_paths = [str(r.get("path")) for r in extraction_data.get("files", [])
                           if isinstance(r, dict) and r.get("path")
                           and os.path.basename(str(r.get("path"))).lower() not in {"case.json", "task.md"}]
        if "source_inventory" in data:
            inv = data.get("source_inventory")
            if isinstance(inv, list):
                listed = {str(x.get("file") or x.get("path")) for x in inv if isinstance(x, dict)}
                listed.discard("None")
                missing_files = [f for f in extracted_paths if f not in listed]
                if missing_files:
                    warnings.append("source_inventory does not list extraction file(s): " + ", ".join(missing_files))
                if not inv and extracted_paths and data.get("status") != "blocked":
                    return fail("source_inventory is empty while extraction has files; populate it from extraction.json")
        if "source_files" in data:
            sf = data.get("source_files")
            if isinstance(sf, list) and not sf and extracted_paths and data.get("status") != "blocked":
                return fail("source_files is empty while extraction has files; list the inspected source files")
    for field in contract_fields:
        if field in REQUIRED or field in {"uncertainty", "uncertainties"}:
            continue
        value = data.get(field)
        if value in (None, "", [], {}) and isinstance(value, (list, dict, str)):
            warnings.append("required contract field %s is empty/default; populate it with runtime content" % field)
    if data.get("status") != "blocked":
        blob = json.dumps(data, ensure_ascii=False)
        if "Scaffold created before review" in blob or "scaffold only; review not yet performed" in blob:
            return fail("result still contains scaffold placeholder text; replace it with real review content")

    cid = data["case_id"]
    if (not isinstance(cid, str) or not cid.strip()
            or cid.startswith("EXAMPLE-")
            or cid.lower() in {"runtime-assigned", "example", "placeholder", "unknown"}):
        return fail("case_id must be a non-placeholder runtime identifier")
    if expected_case_id and cid != expected_case_id:
        return fail("case_id %r does not match case.json %r" % (cid, expected_case_id))

    status = data["status"]
    if status not in {"complete", "partial", "blocked"}:
        return fail("invalid status")

    cov = data["coverage"]
    if not isinstance(cov, dict):
        return fail("coverage must be an object")
    facets = cov.get("facets", {})
    lenses = cov.get("lenses", {})
    required_facets = set(FACETS) | set(structured_facets)
    required_lenses = set(LENSES) | set(structured_lenses)
    if not isinstance(facets, dict) or set(facets) < required_facets:
        missing_runtime = sorted(required_facets - set(facets) if isinstance(facets, dict) else required_facets)
        return fail("coverage.facets must contain all required facets; missing: "
                    + ", ".join(missing_runtime))
    if not isinstance(lenses, dict) or set(lenses) < required_lenses:
        missing_runtime = sorted(required_lenses - set(lenses) if isinstance(lenses, dict) else required_lenses)
        return fail("coverage.lenses must contain all required lenses; missing: "
                    + ", ".join(missing_runtime))
    for name, entry in facets.items():
        st = entry.get("status") if isinstance(entry, dict) else entry
        if st not in COVERAGE_STATUS:
            return fail("coverage facet %s has invalid status" % name)
        if isinstance(entry, dict) and "issues" in entry and not isinstance(entry["issues"], list):
            return fail("coverage facet %s issues must be an array" % name)
    for name, entry in lenses.items():
        st = entry.get("status") if isinstance(entry, dict) else entry
        if st not in COVERAGE_STATUS:
            return fail("coverage lens %s has invalid status" % name)
    if status == "complete" and any(
            (entry.get("status") if isinstance(entry, dict) else entry) != "checked"
            for entry in facets.values()):
        warnings.append("report status is complete but at least one facet is not checked")

    findings = data["findings"]
    if not isinstance(findings, list):
        return fail("findings must be an array")
    if not findings and status != "blocked":
        warnings.append("findings is empty but status != blocked; confirm that a clean review was intended")

    severity_tally = {v: 0 for v in severity_allowed}
    seen_ids = set()
    for i, f in enumerate(findings, 1):
        if not isinstance(f, dict):
            return fail("finding %d must be an object" % i)
        for key in FINDING_REQUIRED:
            if key not in f:
                return fail("finding %d missing %s" % (i, key))
        fid = str(f.get("finding_id") or "").strip()
        if not fid:
            return fail("finding %d has empty finding_id" % i)
        if fid in seen_ids:
            return fail("duplicate finding_id %r" % fid)
        seen_ids.add(fid)
        for key in ("location", "judgment", "impact", "revision_action", "verification",
                    "status", "confidence"):
            if not isinstance(f.get(key), str) or not f.get(key).strip():
                return fail("finding %d has empty %s" % (i, key))
        for key in required_finding_fields:
            if key not in f or not _value_present(f.get(key)):
                return fail("finding %d missing runtime-required finding field %s" % (i, key))
        if f["facet"] not in facet_allowed:
            return fail("finding %d invalid facet: %r" % (i, f["facet"]))
        if f["lens"] not in lens_allowed:
            return fail("finding %d invalid lens: %r" % (i, f["lens"]))
        if f["category"] not in category_allowed:
            return fail("finding %d invalid category" % i)
        if f["severity"] not in severity_allowed:
            return fail("finding %d invalid severity" % i)
        severity_tally[f["severity"]] = severity_tally.get(f["severity"], 0) + 1
        if f["category"] == "recommendation" and f["severity"] in {"critical", "major"}:
            warnings.append("finding %d is a recommendation but severity %s; recommendations are not demonstrated defects" % (i, f["severity"]))
        if f["category"] == "confirmed_ok" and f["severity"] in {"critical", "major"}:
            warnings.append("finding %d is confirmed_ok but severity %s" % (i, f["severity"]))
        ev = f["evidence"]
        if not isinstance(ev, dict) or ev.get("evidence_status") not in {"available", "unavailable"}:
            return fail("finding %d evidence_status required" % i)
        if ev.get("evidence_status") == "available" and not ev.get("excerpt"):
            warnings.append("finding %d has available evidence but no excerpt" % i)
        if is_numeric_claim(f) and f["category"] != "confirmed_ok":
            blob = json.dumps(f, ensure_ascii=False).lower()
            if not any(tok in blob for tok in NUMERIC_EVIDENCE):
                return fail("finding %d numeric claim needs "
                            "formula/operands/tolerance or not_checkable" % i)

    summary = data["summary"]
    if not isinstance(summary, dict):
        return fail("summary must be an object")
    if not isinstance(summary.get("overall_assessment"), str) or not summary["overall_assessment"].strip():
        warnings.append("summary.overall_assessment is empty")
    for count_key, severity in SUMMARY_COUNTS.items():
        if count_key not in summary:
            return fail("summary missing %s" % count_key)
        if not isinstance(summary[count_key], int) or summary[count_key] < 0:
            return fail("summary.%s must be a non-negative integer" % count_key)
        if summary[count_key] != severity_tally.get(severity, 0):
            return fail("summary.%s=%s does not match %d %s finding(s)"
                        % (count_key, summary[count_key], severity_tally.get(severity, 0), severity))

    for key, typ in (("evidence_index", list), ("not_checked", list),
                     ("change_log", list), ("limitations", list), ("self_check", dict)):
        if not isinstance(data[key], typ):
            return fail("%s must be a %s" % (key, typ.__name__))
    sc = data["self_check"]
    for key in ("all_findings_have_location", "all_findings_have_category_and_severity", "uncertainty_marked"):
        if key in sc and sc[key] is not True:
            warnings.append("self_check.%s is not true" % key)

    if runtime.get("output_language") == "zh":
        narrative = str(summary.get("overall_assessment", ""))
        narrative += " ".join(str(f.get("judgment", "")) for f in findings if isinstance(f, dict))
        if narrative.strip() and not re.search(r"[\u4e00-\u9fff]", narrative):
            warnings.append("task instruction language is zh but narrative fields contain no Chinese text")

    if args.extraction or args.strict_grounding:
        extraction = extraction_data
        grounding_errors = check_grounding(data, extraction, args.strict_grounding, warnings)
        if grounding_errors:
            for msg in grounding_errors:
                print("ERROR: " + msg)
            return 1

    for msg in warnings:
        print("WARNING: " + msg)
    print("OK: %s (%d findings, five facets and six lenses present%s)"
          % (path, len(findings), ", %d warning(s)" % len(warnings) if warnings else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
