#!/usr/bin/env python3
"""Self-contained regression checks for the Skill's deterministic helpers.

Usage:
  python3 selftest.py

Uses only the Python standard library and temporary directories.  It builds
small DOCX/XLSX/CSV/TSV fixtures, simulates PDF OCR tooling in memory, and
verifies extraction, audit arithmetic, scaffold contract preservation, and
strict-grounding validation without network access.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _run_script(name, args, cwd=None):
    return subprocess.run(
        [sys.executable, str(HERE / name)] + [str(a) for a in args],
        capture_output=True, text=True, cwd=cwd,
    )


def _load_extractor():
    spec = importlib.util.spec_from_file_location("skill_extract_sources", HERE / "extract_sources.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_docx(path):
    doc = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body>'
        '<w:p><w:r><w:t>Main </w:t></w:r>'
        '<w:ins w:id="1" w:author="A"><w:r><w:t>inserted</w:t></w:r></w:ins>'
        '<w:del w:id="2" w:author="A"><w:r><w:delText>deleted</w:delText></w:r></w:del>'
        '</w:p>'
        '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Cell A</w:t></w:r></w:p></w:tc>'
        '<w:tc><w:p><w:r><w:t>Cell B</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
        '</w:body></w:document>'
    )
    footnotes = (
        '<w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:footnote w:id="1"><w:p><w:r><w:t>Footnote note</w:t></w:r></w:p></w:footnote>'
        '</w:footnotes>'
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", doc)
        z.writestr("word/footnotes.xml", footnotes)


def _write_xlsx(path):
    workbook = (
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets>'
        '<sheet name="Summary" sheetId="1" r:id="rId2"/>'
        '<sheet name="Data" sheetId="2" r:id="rId1"/>'
        '</sheets></workbook>'
    )
    rels = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '</Relationships>'
    )
    summary = (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        '<row r="1">'
        '<c r="A1"><v>1</v></c><c r="B1"><v>2</v></c>'
        '<c r="C1"><f>A1+B1</f><v>4</v></c>'
        '<c r="D1"><f>SUM(A1:B1)</f><v>3</v></c>'
        '</row>'
        '<row r="2"><c r="A2"><v>2</v></c><c r="B2"><v>3</v></c></row>'
        '</sheetData></worksheet>'
    )
    data = (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        '<row r="1"><c r="A1"><v>10</v></c></row>'
        '</sheetData></worksheet>'
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", workbook)
        z.writestr("xl/_rels/workbook.xml.rels", rels)
        z.writestr("xl/worksheets/sheet1.xml", summary)
        z.writestr("xl/worksheets/sheet2.xml", data)


def _extract_dir(input_dir, output_json):
    proc = _run_script("extract_sources.py", ["--input", input_dir, "--out", output_json])
    assert proc.returncode == 0, "extract_sources failed: %s\n%s" % (proc.stdout, proc.stderr)
    return json.loads(Path(output_json).read_text(encoding="utf-8"))


def test_csv_tsv_encodings(tmp):
    inp = tmp / "csv-input"
    inp.mkdir()
    (inp / "plain.tsv").write_text("id\tnote,verbatim\tevent\nA\tfirst,second\t1\nB\tok,yes\t0\n", encoding="utf-8")
    (inp / "gb.csv").write_bytes("组别,人数\n干预,12\n对照,10\n".encode("gb18030"))
    ex = _extract_dir(inp, tmp / "csv-extraction.json")
    records = {r["path"]: r for r in ex["files"]}
    tsv = records["plain.tsv"]
    assert tsv["csv_delimiter"] == "\t", tsv
    assert tsv["csv_rows"][0] == ["id", "note,verbatim", "event"], tsv["csv_rows"]
    assert tsv["csv_rows"][1] == ["A", "first,second", "1"], tsv["csv_rows"]
    assert len(tsv["csv_rows"][2]) == 3, tsv["csv_rows"]
    gb = records["gb.csv"]
    assert gb["encoding"] == "gb18030", gb["encoding"]
    assert any("干预" in line for line in gb["lines"]), gb["lines"]


def test_docx_revisions_and_footnotes(tmp):
    inp = tmp / "docx-input"
    inp.mkdir()
    _write_docx(inp / "paper.docx")
    ex = _extract_dir(inp, tmp / "docx-extraction.json")
    rec = ex["files"][0]
    joined = "\n".join(rec["lines"])
    assert "Main inserted" in joined, rec["lines"]
    assert "deleted" not in joined, rec["lines"]
    assert "TABLE 1 R1: Cell A | Cell B" in joined, rec["lines"]
    assert "FOOTNOTE 1: Footnote note" in joined, rec["lines"]
    assert rec["revisions"] == {"insertions": 1, "deletions": 1}, rec.get("revisions")
    assert any("tracked changes present" in w for w in rec["warnings"]), rec["warnings"]


def test_xlsx_order_and_formula_audit(tmp):
    inp = tmp / "xlsx-input"
    inp.mkdir()
    _write_xlsx(inp / "book.xlsx")
    ex = _extract_dir(inp, tmp / "xlsx-extraction.json")
    rec = ex["files"][0]
    assert rec["sheet_names"] == ["Summary", "Data"], rec.get("sheet_names")
    assert rec["lines"][0].startswith('SHEET "Summary"'), rec["lines"][0]
    assert rec["lines"][-1].startswith('SHEET "Data"'), rec["lines"][-1]
    audit_path = tmp / "xlsx-audit.json"
    proc = _run_script("audit_checks.py", ["--extraction", tmp / "xlsx-extraction.json", "--out", audit_path])
    assert proc.returncode == 0, "audit_checks failed: %s\n%s" % (proc.stdout, proc.stderr)
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    checks = {c["formula"]: c for c in audit["formula_checks"]}
    mismatch = checks["=A1+B1"]
    assert mismatch["status"] == "mismatch", mismatch
    assert mismatch["evaluated_value"] == "3", mismatch
    assert mismatch["cached_value"] == "4", mismatch
    consistent = checks["=SUM(A1:B1)"]
    assert consistent["status"] == "consistent", consistent
    assert consistent["evaluated_value"] == "3", consistent


def test_scaffold_contract_and_validator(tmp):
    inp = tmp / "scaffold-input"
    inp.mkdir()
    files = ["case_id", "status", "summary", "coverage", "findings", "evidence_index",
             "not_checked", "change_log", "limitations", "self_check"]
    (inp / "case.json").write_text(json.dumps({
        "case_id": "SELFTEST-1",
        "output_contract": files + ["extra_note"],
    }, ensure_ascii=False), encoding="utf-8")
    (inp / "task.md").write_text("Review the source. Output result.json.\n", encoding="utf-8")
    (inp / "note.txt").write_text("No inferential claims.\n", encoding="utf-8")
    ex = _extract_dir(inp, tmp / "scaffold-extraction.json")
    assert any(r["path"] == "note.txt" for r in ex["files"])
    result_path = tmp / "result.json"
    proc = _run_script("build_scaffold.py", [
        "--input", inp, "--out", result_path, "--extraction", tmp / "scaffold-extraction.json"])
    assert proc.returncode == 0, "build_scaffold failed: %s\n%s" % (proc.stdout, proc.stderr)
    result = json.loads(result_path.read_text(encoding="utf-8"))
    assert result["case_id"] == "SELFTEST-1", result["case_id"]
    assert result["status"] == "blocked", result["status"]
    assert "extra_note" in result, sorted(result)
    proc = _run_script("validate_result.py", [
        result_path, "--case", inp / "case.json",
        "--extraction", tmp / "scaffold-extraction.json", "--strict-grounding"])
    assert proc.returncode == 0, "validator rejected scaffold: %s\n%s" % (proc.stdout, proc.stderr)
    result["summary"]["critical_count"] = 1
    bad_path = tmp / "bad-result.json"
    bad_path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    proc = _run_script("validate_result.py", [
        bad_path, "--case", inp / "case.json",
        "--extraction", tmp / "scaffold-extraction.json", "--strict-grounding"])
    assert proc.returncode != 0, "validator accepted mismatched summary counts"


def test_runtime_contract_probe_and_nested_validation(tmp):
    inp = tmp / "contract-input"
    inp.mkdir()
    contract_fields = [
        "case_id", "status", "summary", "coverage", "findings", "evidence_index",
        "not_checked", "change_log", "limitations", "self_check", "uncertainty",
        "source_inventory", "findings[].revision_action", "findings[].evidence.excerpt",
    ]
    case = {
        "case_id": "SELFTEST-CONTRACT",
        "output_contract": contract_fields,
        "review_facets": ["research_design", "claim_alignment"],
        "required_finding_fields": ["evidence_quote"],
        "severity_values": ["critical", "major", "minor", "unassessable"],
        "output_language": "zh",
    }
    (inp / "case.json").write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")
    (inp / "task.md").write_text(
        "请用中文完成审查，覆盖研究设计、变量定义、统计方法、样本量、结果报告。"
        "Findings must include `evidence_quote`.\n", encoding="utf-8")
    (inp / "note.txt").write_text("No inferential claims.\n", encoding="utf-8")
    ex_path = tmp / "contract-extraction.json"
    _extract_dir(inp, ex_path)
    scaffold_path = tmp / "scaffold.json"
    proc = _run_script("build_scaffold.py", [
        "--input", inp, "--out", scaffold_path, "--extraction", ex_path])
    assert proc.returncode == 0, "build_scaffold failed: %s\n%s" % (proc.stdout, proc.stderr)
    contract_path = tmp / "contract.json"
    assert contract_path.is_file(), "build_scaffold did not write contract.json"
    plan = json.loads(contract_path.read_text(encoding="utf-8"))
    assert plan["case_id"] == "SELFTEST-CONTRACT", plan
    assert plan["output_language"] == "zh", plan
    assert "claim_alignment" in plan["structured_facets"], plan
    assert "evidence_quote" in plan["required_finding_fields"], plan
    nested_paths = [e["path"] for e in plan["required_nested_fields"]]
    assert "findings[].revision_action" in nested_paths, nested_paths
    assert "findings[].evidence.excerpt" in nested_paths, nested_paths
    assert "uncertainty" in plan["required_fields"], plan
    scaffold = json.loads(scaffold_path.read_text(encoding="utf-8"))
    assert scaffold["status"] == "blocked"
    assert any(x.get("file") == "note.txt" and x.get("status") == "extracted"
               for x in scaffold.get("source_inventory", [])), scaffold.get("source_inventory")
    probe_path = tmp / "probe-contract.json"
    proc = _run_script("contract_probe.py", [
        "--input", inp, "--out", probe_path, "--extraction", ex_path])
    assert proc.returncode == 0, "contract_probe failed: %s\n%s" % (proc.stdout, proc.stderr)
    assert json.loads(probe_path.read_text(encoding="utf-8"))["structured_facets"] == plan["structured_facets"]

    facets = {name: "checked" for name in (
        "research_design", "variable_definitions", "statistical_methods",
        "sample_size_power", "results_reporting", "claim_alignment")}
    lenses = {name: "checked" for name in (
        "fact_check", "citation_support", "method_design",
        "statistical_reporting", "argument_chain", "academic_norms")}
    finding = {
        "finding_id": "F1", "facet": "claim_alignment", "lens": "argument_chain",
        "category": "error", "severity": "major", "status": "confirmed",
        "location": "note.txt line 1",
        "evidence": {"source_file": "note.txt", "excerpt": "No inferential claims.",
                     "evidence_status": "available"},
        "judgment": "结论缺少支持。", "impact": "影响解读。",
        "revision_action": "补充依据或限定结论。", "verification": "not_checkable",
        "confidence": "medium", "evidence_quote": "No inferential claims.",
    }
    result = {
        "case_id": "SELFTEST-CONTRACT", "status": "complete",
        "summary": {"overall_assessment": "发现一处问题。", "critical_count": 0,
                    "major_count": 1, "minor_count": 0, "unassessable_count": 0},
        "coverage": {"facets": facets, "lenses": lenses},
        "findings": [finding], "evidence_index": [], "not_checked": [],
        "change_log": [], "limitations": [], "self_check": {
            "all_findings_have_location": True,
            "all_findings_have_category_and_severity": True,
            "uncertainty_marked": True},
        "uncertainty": [], "source_inventory": [{"file": "note.txt", "status": "extracted"}],
    }
    good = tmp / "good-result.json"
    good.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    proc = _run_script("validate_result.py", [
        good, "--case", inp / "case.json", "--extraction", ex_path, "--strict-grounding"])
    assert proc.returncode == 0, "validator rejected runtime-contract result: %s\n%s" % (proc.stdout, proc.stderr)

    def rejected(mutator, label):
        bad = json.loads(json.dumps(result))
        mutator(bad)
        bad_path = tmp / ("bad-%s.json" % label)
        bad_path.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
        proc = _run_script("validate_result.py", [
            bad_path, "--case", inp / "case.json", "--extraction", ex_path])
        assert proc.returncode != 0, "validator accepted %s" % label

    rejected(lambda r: r["findings"][0].pop("revision_action"), "missing-nested")
    rejected(lambda r: r["findings"][0]["evidence"].pop("excerpt"), "missing-deep-nested")
    rejected(lambda r: r["findings"][0].pop("evidence_quote"), "missing-finding-field")
    rejected(lambda r: r["coverage"]["facets"].pop("claim_alignment"), "missing-runtime-facet")


def test_mixed_pdf_per_page_ocr(tmp):
    extractor = _load_extractor()
    pdf_path = tmp / "mixed.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\n/Type /Page\n/Subtype /Image\n")

    def fake_run(cmd, timeout=120):
        base = os.path.basename(cmd[0])
        if base == "pdftotext":
            return 0, b"Page one text\f\fPage three text", b""
        if base == "pdftoppm":
            first = int(cmd[cmd.index("-f") + 1])
            last = int(cmd[cmd.index("-l") + 1])
            prefix = cmd[-1]
            for page in range(first, last + 1):
                Path("%s-%d.png" % (prefix, page)).write_bytes(b"png")
            return 0, b"", b""
        if base == "tesseract":
            if "--list-langs" in cmd:
                return 0, b"eng\nchi_sim\n", b""
            page = int(os.path.basename(cmd[1]).rsplit("-", 1)[1].split(".")[0])
            return 0, ("OCR page %d line" % page).encode("utf-8"), b""
        return 127, b"", b"unknown command"

    real_which = extractor.shutil.which
    real_run = extractor._run
    try:
        extractor.shutil.which = lambda name: "/fake/" + name if name in (
            "pdftotext", "pdftoppm", "tesseract") else None
        extractor._run = fake_run
        rec = extractor.extract_pdf(str(pdf_path))
        assert rec["method"] == "pdftotext-layout+ocr", rec
        assert rec["lines"] == ["Page one text", "OCR page 2 line", "Page three text"], rec["lines"]
        assert rec["page_loc"] == [1, 2, 3], rec["page_loc"]
        assert rec["line_locators"] == ["page 1", "page 2 (OCR)", "page 3"], rec["line_locators"]
        assert rec["ocr_used"] is True and rec["ocr_pages"] == [2], rec
        assert rec["pages_without_text"] == [], rec
        assert rec["page_count"] == 3, rec
        assert any("OCR via tesseract" in w for w in rec["warnings"]), rec["warnings"]
        selected, used, note = extractor._pdf_ocr_pages(pdf_path, page_count=5, pages=[2, 4])
        assert [n for n, _ in selected] == [2, 4], selected
        assert used is True and "only the first" not in note, note
    finally:
        extractor.shutil.which = real_which
        extractor._run = real_run


def test_audit_ratio_and_interval(tmp):
    extraction = {
        "files": [{
            "path": "paper.txt",
            "kind": "text",
            "method": "text-decoded",
            "text_present": True,
            "lines": [
                "Rates: 70/100 and 50/100.",
                "Effect 0.8 [\u22122.0, 3.6]; ITT 1.4 [0.2, 2.6].",
            ],
            "line_locators": ["line 1", "line 2"],
            "warnings": [],
        }]
    }
    ext_path = tmp / "audit-extraction.json"
    out_path = tmp / "audit.json"
    ext_path.write_text(json.dumps(extraction, ensure_ascii=False), encoding="utf-8")
    proc = _run_script("audit_checks.py", ["--extraction", ext_path, "--out", out_path])
    assert proc.returncode == 0, "audit failed: %s\n%s" % (proc.stdout, proc.stderr)
    audit = json.loads(out_path.read_text(encoding="utf-8"))
    ratios = audit["ratio_candidates"]
    assert [(r["numerator"], r["denominator"], r["percent"]) for r in ratios] == [
        ("70", "100", 70.0), ("50", "100", 50.0)], ratios
    assert all(r["location"].startswith("paper.txt line ") for r in ratios), ratios
    intervals = audit["interval_candidates"]
    assert len(intervals) == 2, intervals
    assert intervals[0]["lower"] == "-2.0" and intervals[0]["status"] == "estimate_inside_displayed_bounds", intervals
    assert intervals[1]["estimate"] == "1.4" and intervals[1]["status"] == "estimate_inside_displayed_bounds", intervals


def main():
    tests = [
        test_csv_tsv_encodings,
        test_docx_revisions_and_footnotes,
        test_xlsx_order_and_formula_audit,
        test_scaffold_contract_and_validator,
        test_runtime_contract_probe_and_nested_validation,
        test_mixed_pdf_per_page_ocr,
        test_audit_ratio_and_interval,
    ]
    with tempfile.TemporaryDirectory(prefix="skill-selftest-") as dirname:
        root = Path(dirname)
        for index, test in enumerate(tests, 1):
            case_tmp = root / ("t%d" % index)
            case_tmp.mkdir()
            test(case_tmp)
            print("PASS %s" % test.__name__)
    print("OK: %d self-tests passed" % len(tests))
    return 0


if __name__ == "__main__":
    sys.exit(main())
