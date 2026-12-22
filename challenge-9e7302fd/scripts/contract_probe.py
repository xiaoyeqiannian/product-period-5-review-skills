#!/usr/bin/env python3
"""Probe the runtime case contract (fields, facets, enums, language, path).

Usage:
  python3 contract_probe.py --input /input --out /app/output/contract.json \
      [--extraction /app/output/extraction.json]

This helper reads only the runtime task instructions (`case.json`, `task.md`)
and optional extraction metadata.  It never reads hidden answers.  The output
is a compact, human-readable contract plan for the reviewing model and for
`validate_result.py` / `build_scaffold.py`.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import build_scaffold as _bs  # noqa: E402

LANGUAGES = {"zh": "中文", "en": "English"}
KNOWN_FACETS = (
    "research_design", "variable_definitions", "statistical_methods",
    "sample_size_power", "results_reporting",
)
KNOWN_LENSES = (
    "fact_check", "citation_support", "method_design",
    "statistical_reporting", "argument_chain", "academic_norms",
)
FACET_KEYS = (
    "facets", "review_facets", "required_facets", "reviewFacets",
    "requiredFacets", "review_dimensions", "required_review_facets",
    "review_areas", "required_review_areas",
)
LENS_KEYS = (
    "lenses", "review_lenses", "required_lenses", "reviewLenses",
    "requiredLenses",
)
FINDING_FIELD_KEYS = (
    "finding_fields", "required_finding_fields", "findingFields",
    "requiredFindingFields", "findings_must_include",
)
ENUM_FIELD_ALIASES = {
    "severities": "severity", "severity": "severity",
    "categories": "category", "category": "category",
    "types": "category", "type": "category",
    "statuses": "status", "status": "status",
    "facets": "facet", "facet": "facet",
    "lenses": "lens", "lens": "lens",
}
REQUIREMENT_HINTS = re.compile(
    r"(must|required|require|should|include|includes|covering|cover|at least|"
    r"output[_ ]?contract|result\.json|must not|never|do not|"
    r"必须|需要|需|应当|应该|覆盖|包含|包括|至少|不得|不能|交付|输出|字段|"
    r"语言|中文|英文|审查面|检查面|检查项|评分)",
    re.I,
)
LIST_ITEM = re.compile(r"^\s*(?:[-*+]\s+|\d+[\.)、]\s*|[（(]\d+[)）]\s*)(.+)$")
FIELD_TOKEN = re.compile(r"^[A-Za-z_][A-Za-z0-9_\-]*$")


def _iter_dicts(obj):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from _iter_dicts(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from _iter_dicts(value)


def _find_case(input_dir):
    return _bs._find_case(input_dir)


def _find_task(input_dir):
    return _bs._find_task(input_dir)


def _load_json(path):
    if not path:
        return {}
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _read_text(path):
    if not path:
        return ""
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def _raw_contract_entries(case):
    """Top-level or nested output_contract entries exactly as written."""
    entries = []
    if not isinstance(case, dict):
        return entries
    candidates = [case.get("output_contract"), case.get("outputContract")]
    for key in ("task", "case", "config", "meta", "metadata"):
        value = case.get(key)
        if isinstance(value, dict):
            candidates.extend([value.get("output_contract"), value.get("outputContract")])
    for candidate in candidates:
        if isinstance(candidate, list):
            for item in candidate:
                if isinstance(item, str):
                    entries.append(item)
                elif isinstance(item, dict):
                    for key in ("name", "field", "key", "id", "path"):
                        if isinstance(item.get(key), str):
                            entries.append(item[key])
                            break
        elif isinstance(candidate, str):
            entries.extend(p.strip() for p in re.split(r"[,，;；]", candidate) if p.strip())
        elif isinstance(candidate, dict):
            props = candidate.get("properties")
            if isinstance(props, dict):
                entries.extend(str(k) for k in props.keys())
                continue
            found = False
            for key in ("fields", "required_fields", "requiredFields", "required", "items"):
                value = candidate.get(key)
                if isinstance(value, list):
                    found = True
                    for item in value:
                        if isinstance(item, str):
                            entries.append(item)
                        elif isinstance(item, dict):
                            for name_key in ("name", "field", "key", "id", "path"):
                                if isinstance(item.get(name_key), str):
                                    entries.append(item[name_key])
                                    break
                elif isinstance(value, dict):
                    found = True
                    entries.extend(str(k) for k in value.keys())
            if not found:
                entries.extend(str(k) for k in candidate.keys())
    seen = []
    for entry in entries:
        entry = str(entry or "").strip().strip("`'\" ")
        if entry and entry not in seen:
            seen.append(entry)
    return seen


def _nested_paths(raw_entries):
    """Parse entries like findings[].location or findings.evidence.source_file."""
    nested = []
    for entry in raw_entries:
        entry = str(entry or "").strip().strip("`'\" ")
        match = re.match(
            r"^([A-Za-z_][A-Za-z0-9_\-]*)(?:\[\])?((?:\.[A-Za-z_][A-Za-z0-9_\-]*)+)$",
            entry,
        )
        if not match:
            continue
        root = match.group(1)
        keys = [k for k in match.group(2).strip(".").split(".") if k]
        if not keys:
            continue
        item = {"path": entry, "root": root, "keys": keys}
        if item not in nested:
            nested.append(item)
    return nested


def _names_from_value(value, limit=40):
    out = []

    def add(item):
        if isinstance(item, str):
            text = item.strip().strip("`'\" ")
            if 1 < len(text) <= 80 and text.lower() not in {
                "true", "false", "null", "none", "n/a", "string", "array", "object",
            }:
                out.append(text)
        elif isinstance(item, dict):
            for key in ("name", "id", "key", "label", "field", "title", "facet"):
                if isinstance(item.get(key), str):
                    add(item[key])
                    break

    if isinstance(value, list):
        for item in value:
            add(item)
    elif isinstance(value, dict):
        for key in value.keys():
            add(key)
    elif isinstance(value, str):
        parts = [p.strip() for p in re.split(r"[,，;；|]", value) if p.strip()]
        if len(parts) >= 2 and all(len(p) <= 60 for p in parts):
            for part in parts:
                add(part)
        else:
            add(value)
    result = []
    for item in out:
        if item not in result:
            result.append(item)
    return result[:limit]


def _structured_names(case, keys):
    result = []
    for mapping in _iter_dicts(case):
        for key in keys:
            if key in mapping:
                for name in _names_from_value(mapping[key]):
                    if name not in result:
                        result.append(name)
    return result


def _collect_enums(case):
    allowed = {}

    def add(field, values):
        field = str(field or "").strip().lower()
        if not field or not isinstance(values, list):
            return
        field = ENUM_FIELD_ALIASES.get(field, field)
        vals = []
        for value in values:
            if isinstance(value, (str, int, float, bool)):
                text = str(value).strip()
                if text and text not in vals:
                    vals.append(text)
        if vals:
            existing = allowed.setdefault(field, [])
            for value in vals:
                if value not in existing:
                    existing.append(value)

    for mapping in _iter_dicts(case):
        props = mapping.get("properties")
        if isinstance(props, dict):
            for field, spec in props.items():
                if isinstance(spec, dict) and isinstance(spec.get("enum"), list):
                    add(field, spec["enum"])
        if isinstance(mapping.get("enum"), list):
            for key in ("name", "field", "key", "property", "title", "id"):
                if isinstance(mapping.get(key), str):
                    add(mapping[key], mapping["enum"])
                    break
        for key, value in mapping.items():
            if not isinstance(value, list) or not value or not all(
                isinstance(x, (str, int, float, bool)) for x in value
            ):
                continue
            low = str(key).lower()
            if low in ("allowed_values", "vocabulary", "vocabularies"):
                continue
            if low.endswith(("_values", "_options", "_enum", "_allowed", "_choices")):
                add(re.sub(r"_(values|options|enum|allowed|choices)$", "", low), value)
            elif low in ENUM_FIELD_ALIASES:
                add(low, value)
    return allowed


def _required_finding_fields(case, task_text, nested):
    fields = []
    for mapping in _iter_dicts(case):
        for key in FINDING_FIELD_KEYS:
            if key in mapping:
                for name in _names_from_value(mapping[key]):
                    if FIELD_TOKEN.match(name) and name not in fields:
                        fields.append(name)
        findings_schema = mapping.get("findings")
        if isinstance(findings_schema, dict):
            items = findings_schema.get("items")
            if isinstance(items, dict):
                for key in ("required", "properties"):
                    value = items.get(key)
                    if isinstance(value, list):
                        for name in value:
                            if isinstance(name, str) and FIELD_TOKEN.match(name) and name not in fields:
                                fields.append(name)
                    elif isinstance(value, dict):
                        for name in value.keys():
                            if FIELD_TOKEN.match(name) and name not in fields:
                                fields.append(name)
    for entry in nested:
        if entry["root"] == "findings" and len(entry["keys"]) == 1:
            key = entry["keys"][0]
            if FIELD_TOKEN.match(key) and key not in fields:
                fields.append(key)
    # Conservative task-text hints: only backticked identifiers on a line that
    # explicitly talks about required finding fields.
    for line in (task_text or "").splitlines():
        if not re.search(r"finding|每条|每个.*(发现|问题)|审查意见|审查单", line, re.I):
            continue
        if not re.search(r"must|required|include|contain|必须|需|包含|包括", line, re.I):
            continue
        for token in re.findall(r"`([A-Za-z_][A-Za-z0-9_\-]*)`", line):
            if token not in fields:
                fields.append(token)
    return fields


def _language_basis(case, task_text):
    if isinstance(case, dict):
        for key in ("output_language", "language", "lang", "locale"):
            value = case.get(key)
            if isinstance(value, str) and value.strip():
                low = value.strip().lower()
                if low.startswith(("zh", "cn", "chinese")) or "中文" in value or "汉语" in value:
                    return "zh", "case.json:%s=%s" % (key, value)
                if low.startswith(("en", "english")):
                    return "en", "case.json:%s=%s" % (key, value)
    text = task_text or ""
    match = re.search(
        r"(?:用|使用|以|按|请用)?\s*(中文|汉语|简体中文|繁體中文|Chinese|英文|英语|English)"
        r"\s*(?:回答|输出|撰写|书写|交付|呈现|写|完成|作答|response|output|write|respond|answer)?",
        text,
        re.I,
    )
    if match:
        token = match.group(1)
        if re.search(r"中文|汉|繁|Chinese", token, re.I):
            return "zh", "task.md:%s" % match.group(0).strip()
        return "en", "task.md:%s" % match.group(0).strip()
    match = re.search(r"output[_ -]?language\s*[:=]\s*([A-Za-z\-]+)", text, re.I)
    if match:
        token = match.group(1).lower()
        return ("zh" if token.startswith(("zh", "cn")) else "en"), "task.md:%s" % match.group(0).strip()
    compact = re.sub(r"\s+", "", text)
    if compact:
        cjk = len(re.findall(r"[\u4e00-\u9fff]", compact))
        ratio = cjk / max(1, len(compact))
        if ratio >= 0.12:
            return "zh", "task.md CJK ratio %.2f" % ratio
    return "en", "default (task text is not predominantly Chinese)"


def _output_path(case, task_text):
    if isinstance(case, dict):
        for key in ("output_path", "result_path", "output_file", "result_file"):
            value = case.get(key)
            if isinstance(value, str) and value.strip().endswith(".json"):
                return value.strip()
    text = task_text or ""
    match = re.search(r"(/app/[\w./\-]+\.json|/output/[\w./\-]+\.json)", text)
    if match:
        return match.group(1)
    match = re.search(r"([\w./\-]*result\.json)", text)
    if match:
        value = match.group(1)
        if value.startswith("/"):
            return value
    return "/app/output/result.json"


def _task_requirements(task_text):
    requirements = []
    for raw in (task_text or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("```"):
            continue
        item = LIST_ITEM.match(line)
        if item:
            line = item.group(1).strip()
        line = re.sub(r"^[#>\s]+", "", line).strip()
        line = re.sub(r"^\*\*(.+?)\*\*", r"\1", line).strip()
        if not line or len(line) > 500:
            continue
        if REQUIREMENT_HINTS.search(line):
            if line not in requirements:
                requirements.append(line)
        if len(requirements) >= 40:
            break
    return requirements


def _task_review_areas(task_text):
    areas = []
    lines = (task_text or "").splitlines()
    collect = False
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        heading = line.startswith("#") or line.endswith(("：", ":"))
        if re.search(
            r"(审查面|检查面|检查项|审查维度|Review facets|Required checks|Checklist|"
            r"必须覆盖|需要覆盖|覆盖以下|评审维度)",
            line, re.I,
        ):
            collect = True
            inline = re.split(r"[:：]", line, maxsplit=1)
            if len(inline) == 2 and inline[1].strip():
                for part in re.split(r"[,，、;；|]", inline[1]):
                    part = part.strip(" -*`")
                    if 1 < len(part) <= 60 and part not in areas:
                        areas.append(part)
            continue
        if collect:
            if heading and not re.match(r"^\d+[\.)、]", line):
                collect = False
                continue
            item = LIST_ITEM.match(line)
            if item:
                text = item.group(1).strip().strip("`")
                text = re.split(r"[:：]", text, maxsplit=1)[0].strip()
                if 1 < len(text) <= 60 and text not in areas:
                    areas.append(text)
            elif len(areas) >= 12:
                collect = False
    # Inline coverage sentences such as "覆盖研究设计、变量定义、统计方法".
    for match in re.finditer(
        r"(?:覆盖|包括|包含|涵盖|covering|cover|include)\s*[：:]?\s*([^。\n；;]{2,180})",
        task_text or "", re.I,
    ):
        chunk = match.group(1)
        parts = [p.strip(" `*") for p in re.split(r"[,，、]|以及|及|和", chunk) if p.strip()]
        if len(parts) >= 3 and all(1 < len(p) <= 40 for p in parts):
            for part in parts:
                if part not in areas:
                    areas.append(part)
    return areas[:20]


def _input_files(extraction, input_dir):
    files = []
    if isinstance(extraction, dict):
        for rec in extraction.get("files", []) or []:
            if isinstance(rec, dict) and rec.get("path"):
                files.append(str(rec["path"]))
    if not files and input_dir and os.path.isdir(input_dir):
        for root, _, names in os.walk(input_dir):
            for name in sorted(names):
                path = os.path.join(root, name)
                rel = os.path.relpath(path, input_dir).replace(os.sep, "/")
                files.append(rel)
    seen = []
    for name in files:
        if name not in seen:
            seen.append(name)
    return seen


def analyze_contract(case, task_text, case_path=None, case_id=None,
                     case_id_source=None, extraction=None, input_dir=None):
    raw_entries = _raw_contract_entries(case)
    top_fields = _bs._contract_fields(case)
    for field in _bs._fields_from_task_text(task_text):
        if field not in top_fields:
            top_fields.append(field)
    nested = _nested_paths(raw_entries)
    for entry in _nested_paths(_bs._fields_from_task_text(task_text)):
        if entry not in nested:
            nested.append(entry)
    if case_id is None:
        case_id, case_id_source = _bs._case_id(case, case_path)
    language, language_basis = _language_basis(case, task_text)
    structured_facets = _structured_names(case, FACET_KEYS)
    structured_lenses = _structured_names(case, LENS_KEYS)
    contract = {
        "schema_version": 1,
        "case_id": case_id,
        "case_id_source": case_id_source,
        "case_path": case_path,
        "output_path": _output_path(case, task_text),
        "output_language": language,
        "output_language_name": LANGUAGES.get(language, language),
        "language_basis": language_basis,
        "required_fields": top_fields,
        "required_nested_fields": nested,
        "structured_facets": structured_facets,
        "structured_lenses": structured_lenses,
        "required_finding_fields": _required_finding_fields(case, task_text, nested),
        "allowed_values": _collect_enums(case),
        "task_review_areas": _task_review_areas(task_text),
        "task_requirements": _task_requirements(task_text),
        "input_files": _input_files(extraction, input_dir),
        "notes": [
            "Every required payload field must be populated with honest review content, not a bare scaffold default or template text.",
            "Every structured facet/lens and task review area must be addressed by a finding or a coverage entry with evidence or a concrete reason.",
            "Use runtime allowed_values verbatim when supplied; keep the packaged schema fields as well.",
            "Write narrative fields in the detected output language unless the task explicitly asks for another language.",
        ],
    }
    if structured_facets:
        contract["notes"].append("Runtime structured facets detected; include each in coverage.facets and in at least one finding or coverage entry.")
    if not contract["allowed_values"]:
        del contract["allowed_values"]
    return contract


def probe_contract(input_dir, extraction_path=None, case_id=None, case_id_source=None):
    case_path = _find_case(input_dir)
    task_path = _find_task(input_dir)
    case = _load_json(case_path)
    task_text = _read_text(task_path)
    extraction = _load_json(extraction_path) if extraction_path else {}
    return analyze_contract(
        case, task_text, case_path=case_path,
        case_id=case_id, case_id_source=case_id_source,
        extraction=extraction, input_dir=input_dir,
    )


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="/input")
    parser.add_argument("--out", default="/app/output/contract.json")
    parser.add_argument("--extraction", default=None)
    args = parser.parse_args(argv)
    contract = probe_contract(args.input, extraction_path=args.extraction)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(contract, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {
        "case_id": contract.get("case_id"),
        "output_path": contract.get("output_path"),
        "output_language": contract.get("output_language"),
        "required_fields": contract.get("required_fields", []),
        "required_nested_fields": [e["path"] for e in contract.get("required_nested_fields", [])],
        "structured_facets": contract.get("structured_facets", []),
        "required_finding_fields": contract.get("required_finding_fields", []),
        "allowed_values": contract.get("allowed_values", {}),
        "task_review_areas": contract.get("task_review_areas", []),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("Wrote contract plan %s" % out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
