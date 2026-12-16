#!/usr/bin/env python3
"""Validate durable recovery checkpoints against output files.

The check is intentionally offline. It verifies that each checkpoint names a
known stage, a case id, existing relative files, and matching SHA-256 digests.
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path

STAGES = {"preflight", "ledger", "inventory", "matching", "review", "validation"}
UTC_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--result", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    result_path = Path(args.result).resolve()
    output = Path(args.output_dir).resolve()
    data = json.loads(result_path.read_text(encoding="utf-8"))
    result_case_id = data.get("case_id")
    checkpoints = [x for x in data.get("change_log", [])
                   if isinstance(x, dict) and ("stage" in x or "checkpoint" in x)]
    errors = []
    for i, cp in enumerate(checkpoints):
        stage = cp.get("stage")
        if stage not in STAGES:
            errors.append(f"checkpoint[{i}] invalid stage")
        recorded_at = cp.get("recorded_at")
        if not isinstance(recorded_at, str) or not UTC_TIMESTAMP.fullmatch(recorded_at):
            errors.append(f"checkpoint[{i}] recorded_at must be UTC ISO-8601 (YYYY-MM-DDTHH:MM:SSZ)")
        if not cp.get("case_id"):
            errors.append(f"checkpoint[{i}] missing case_id")
        elif result_case_id and cp.get("case_id") != result_case_id:
            errors.append(f"checkpoint[{i}] case_id mismatch")
        files = cp.get("files", cp.get("output_files", []))
        digests = cp.get("sha256", cp.get("digests", {}))
        if not isinstance(files, list) or not files:
            errors.append(f"checkpoint[{i}] missing files")
            continue
        if not isinstance(digests, dict):
            errors.append(f"checkpoint[{i}] missing sha256 map")
            continue
        for name in files:
            if not isinstance(name, str) or not name or Path(name).is_absolute() or ".." in Path(name).parts:
                errors.append(f"checkpoint[{i}] invalid relative file")
                continue
            path = (output / name).resolve()
            try:
                path.relative_to(output)
            except ValueError:
                errors.append(f"checkpoint[{i}] file escapes output: {name}")
                continue
            if not path.is_file() or path.is_symlink():
                errors.append(f"checkpoint[{i}] missing file: {name}")
                continue
            expected = digests.get(name)
            if not isinstance(expected, str) or expected != digest(path):
                errors.append(f"checkpoint[{i}] digest mismatch: {name}")
    if errors:
        print(json.dumps({"ok": False, "errors": errors}, ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, "checkpoints": len(checkpoints)}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
