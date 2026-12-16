#!/usr/bin/env python3
"""Validate runtime identity, contract, and material paths without substitution."""
from __future__ import annotations
import argparse, json, os, re
from datetime import datetime, timezone

def paths(value):
    if isinstance(value, str): return [value]
    if not isinstance(value, list): return []
    out=[]
    for x in value:
        if isinstance(x, str): out.append(x)
        elif isinstance(x, dict):
            for k in ("path","file","filepath","filename"):
                if isinstance(x.get(k), str): out.append(x[k]); break
    return out

def find_contract(case):
    """Accept the runtime's top-level or one-level nested contract shape."""
    if isinstance(case.get("output_contract"), dict):
        return case["output_contract"]
    for value in case.values():
        if isinstance(value, dict) and isinstance(value.get("output_contract"), dict):
            return value["output_contract"]
    return None

MODE_KEYS = {"material_mode","material_modes","input_mode","input_form","material_form","source_form","modality","document_form"}
MODE_ALIASES = {
    "abstract":"abstract_only","abstract_only":"abstract_only","abstractonly":"abstract_only",
    "summary_only":"abstract_only","summary":"abstract_only","only_abstract":"abstract_only",
    "scanned":"scanned_no_text_layer","scan":"scanned_no_text_layer","no_text_layer":"scanned_no_text_layer",
    "image_only":"image_only","image":"image_only","ocr":"scanned_no_text_layer",
    "full":"full_text","fulltext":"full_text","full_text":"full_text","text":"full_text","complete":"full_text",
    "missing":"missing","unparseable":"unparseable","invalid":"unparseable",
    "partial":"partial_text_layer","partial_text":"partial_text_layer","partial_text_layer":"partial_text_layer",
}
DEGRADED = {"missing","unparseable","scanned_no_text_layer","image_only","partial_text_layer","abstract_only"}
TEXT_EXTS = {".txt",".md",".markdown",".rst",".tex",".docx",".html",".htm",".csv",".tsv",".json",".bib"}
IMAGE_EXTS = {".png",".jpg",".jpeg",".tif",".tiff",".gif",".webp",".bmp"}

def declared_modes(case):
    found=[]
    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if str(key).lower() in MODE_KEYS:
                    values = value if isinstance(value, list) else [value]
                    for item in values:
                        if isinstance(item, str):
                            key2=re.sub(r"[^a-z0-9]+","_",item.lower()).strip("_")
                            if key2 in MODE_ALIASES: found.append(MODE_ALIASES[key2])
                walk(value)
        elif isinstance(node, list):
            for item in node: walk(item)
    walk(case)
    return sorted(set(found))

def mode_hint(raw, declared):
    ext=os.path.splitext(raw)[1].lower()
    if "abstract_only" in declared and ext in TEXT_EXTS: return "abstract_only", True
    if "scanned_no_text_layer" in declared and ext == ".pdf": return "scanned_no_text_layer", True
    if "image_only" in declared and ext in IMAGE_EXTS: return "image_only", True
    if ext in IMAGE_EXTS: return "image_only", True
    if ext == ".pdf": return "pdf_text_or_scan_pending", False
    return "unknown_until_ledger", False

ap=argparse.ArgumentParser(); ap.add_argument("--case", required=True); ap.add_argument("--out", required=True)
a=ap.parse_args()
with open(a.case, encoding="utf-8") as f: case=json.load(f)
cid=str(case.get("case_id", "")); issues=[]
if not cid or cid.lower() in {"tbd","runtime-assigned","unknown"} or re.match(r"^EXAMPLE-", cid, re.I): issues.append({"kind":"placeholder_case_id","recovery":"Use the real runtime case_id."})
contract = find_contract(case)
if not isinstance(contract, dict) or not contract: issues.append({"kind":"missing_output_contract","recovery":"Read output_contract before creating result.json."})
allp=[]
for k in ("files","file","inputs","input","materials","material","documents","document","sources","source","attachments","attachment"): allp += paths(case.get(k))
missing=[]
invalid=[]
case_root=os.path.realpath(os.path.dirname(a.case))
for raw in dict.fromkeys(allp):
    p=raw if os.path.isabs(raw) else os.path.join(os.path.dirname(a.case), raw)
    # Relative references must stay within the runtime case directory.  This
    # prevents a malformed case from causing the ledger pass to read unrelated
    # files through ../ traversal while retaining an explicit recovery record.
    if not os.path.isabs(raw):
        resolved=os.path.realpath(p)
        if resolved != case_root and not resolved.startswith(case_root + os.sep):
            invalid.append(raw)
            continue
    if not os.path.exists(p): missing.append(raw)
if allp and missing: issues.append({"kind":"missing_material","paths":missing,"recovery":"Do not substitute a sibling file; preserve needs_review."})
if invalid: issues.append({"kind":"invalid_material_path","paths":invalid,"recovery":"Replace the relative reference with a file inside the case directory, then rerun preflight."})
declared = declared_modes(case)
material_modes=[]
for raw in dict.fromkeys(allp):
    if raw in missing:
        mode, degraded = "missing", True
    else:
        mode, degraded = mode_hint(raw, declared)
    material_modes.append({"path":raw,"material_mode":mode,"degraded":degraded})
degraded_count=sum(1 for item in material_modes if item["degraded"])
notices=[]
if declared: notices.append({"kind":"declared_material_mode","modes":declared,"recovery":"The ledger classifies the actual bytes; a declared abstract/scan mode cannot be promoted without a full text layer."})
if degraded_count: notices.append({"kind":"material_mode_degraded","count":degraded_count,"recovery":"Keep unavailable facets not_run and do not quote text that was not read."})
report={"checked_at":datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),"case_id":cid or None,"material_count":len(dict.fromkeys(allp)),"missing_materials":missing,"invalid_material_paths":invalid,"declared_material_modes":declared,"material_modes":material_modes,"degraded_material_count":degraded_count,"notices":notices,"issues":issues,"ready":not issues}
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
with open(a.out,"w",encoding="utf-8") as f:
    json.dump(report,f,ensure_ascii=False,indent=2); f.write("\n")
print(json.dumps(report, ensure_ascii=False)); raise SystemExit(0 if not issues else 2)
