#!/usr/bin/env python3
"""Enumerate and extract runtime case sources with faithful structure.

Usage:
  python3 extract_sources.py --input /input [--out extraction.json]

Design goals (v1.1.0):
  * Never raise on one unreadable file: record a limitation instead of
    inventing content.
  * Preserve what the original artifact says: DOCX paragraphs/tables/footnotes
    (current text with tracked insertions accepted and deletions excluded),
    XLSX sheet names/order, cell coordinates, shared/inline strings, formulas
    and cached values, PDF true page numbers (and never fabricate page 1),
    CSV encoding detection (UTF-8/GB18030/Big5/...).
  * Make every extracted line traceable with `line_locators`; PDFs also carry
    `page_loc`.  Flag truncation, OCR use, and parser limitations explicitly.

The script is stdlib-only for Office/CSV/text.  It uses `pdftotext` and
optional OCR binaries when present, with honest fallbacks when absent.
"""
from __future__ import annotations

import argparse
import codecs
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from xml.etree import ElementTree as ET

TEXT_EXT = {".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".jsonl", ".yaml", ".yml",
            ".tex", ".rst", ".html", ".htm", ".xml", ".log", ".srt"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp"}
OFFICE_EXT = {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"}
PDF_EXT = {".pdf"}
MAX_TEXT_CHARS = 6_000_000
MAX_OCR_PAGES = 6
OCR_DEADLINE_SECONDS = 120
MAX_OCR_CHARS = 400_000
MAX_XLSX_ROWS = 50_000

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"


def _local(tag):
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _norm_newlines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _lines_from_text(text):
    lines = [ln.rstrip() for ln in _norm_newlines(text).split("\n")]
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _clip_text(text, limit=MAX_TEXT_CHARS):
    if len(text) <= limit:
        return text, False, len(text)
    half = limit // 2
    clipped = text[:half] + "\n[... TRUNCATED: omitted middle of file ...]\n" + text[-half:]
    return clipped, True, len(text)


def _decode_text(data):
    """Decode bytes without silently mangling GB18030/Big5 CSVs."""
    if data.startswith(codecs.BOM_UTF8):
        return data.decode("utf-8-sig", "replace"), "utf-8-sig"
    # UTF-32LE BOM starts with the UTF-16LE BOM bytes, so check UTF-32 first.
    if data.startswith(codecs.BOM_UTF32_LE) or data.startswith(codecs.BOM_UTF32_BE):
        return data.decode("utf-32", "replace"), "utf-32"
    if data.startswith(codecs.BOM_UTF16_LE) or data.startswith(codecs.BOM_UTF16_BE):
        return data.decode("utf-16", "replace"), "utf-16"
    for enc in ("utf-8", "gb18030", "big5", "cp1252", "latin-1"):
        try:
            return data.decode(enc), enc
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", "replace"), "utf-8-replace"


def _run(cmd, timeout=120):
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return proc.returncode, proc.stdout, proc.stderr
    except FileNotFoundError:
        return 127, b"", b"executable not found"
    except subprocess.TimeoutExpired:
        return 124, b"", b"timeout"
    except Exception as exc:  # pragma: no cover - defensive
        return 1, b"", str(exc).encode("utf-8", "replace")


# ---------------------------------------------------------------------------
# Plain text / CSV
# ---------------------------------------------------------------------------

def extract_plain(path, kind="text"):
    with open(path, "rb") as fh:
        raw = fh.read()
    text, encoding = _decode_text(raw)
    text, truncated, total_chars = _clip_text(text)
    rec = {
        "method": "text-decoded",
        "encoding": encoding,
        "lines": _lines_from_text(text),
        "line_locators": ["line %d" % (i + 1) for i in range(len(_lines_from_text(text)))],
        "text_present": bool(text.strip()),
        "truncated": truncated,
        "total_chars": total_chars,
        "warnings": [],
    }
    if truncated:
        rec["warnings"].append(
            "text exceeded %d characters; middle omitted (head+tail retained); verify conclusions that depend on omitted text" % MAX_TEXT_CHARS)
    if encoding in ("utf-8-replace",):
        rec["warnings"].append("UTF-8 replacement characters present; file may be binary or use an unsupported encoding")
    if kind == "csv":
        csv_rec = _extract_csv_table(text, encoding, path.lower().endswith(".tsv"))
        csv_warnings = csv_rec.pop("warnings", [])
        rec.update(csv_rec)
        rec["warnings"].extend(csv_warnings)
    return rec


def _extract_csv_table(text, encoding, tsv=False):
    sample = text[:8192]
    dialect = None
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except Exception:
        dialect = None
    rows = []
    error = None
    warnings = []
    try:
        if tsv:
            header = next((r for r in csv.reader(io.StringIO(text), dialect="excel-tab") if r), [])
            if len(header) > 1:
                if getattr(dialect, "delimiter", None) != "\t":
                    warnings.append("Delimiter detection uncertain or conflicts with TSV header; using tabs. Verify columns against source.")
                dialect = csv.excel_tab
            elif header:
                warnings.append("No tab separator in TSV header; verify detected columns against source.")
        reader = csv.reader(io.StringIO(text), dialect) if dialect is not None else csv.reader(io.StringIO(text))
        for i, row in enumerate(reader):
            if i >= MAX_XLSX_ROWS:
                error = "CSV row cap %d reached" % MAX_XLSX_ROWS
                break
            rows.append(row)
    except Exception as exc:
        error = "CSV parse error: %s: %s" % (type(exc).__name__, exc)
    return {
        "encoding": encoding,
        "csv_delimiter": getattr(dialect, "delimiter", None) if dialect is not None else ",",
        "csv_rows": rows,
        "method": "csv-decoded",
        "warnings": warnings + (["CSV dialect auto-detect failed; parsed as comma-separated"] if dialect is None and rows and "\t" not in text[:200] else []) + ([error] if error else []),
    }


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------

def _w_para_text(p):
    parts = []

    def walk(el):
        for child in el:
            ln = _local(child.tag)
            # Tracked deletions are excluded: extracted text is the current
            # document view (insertions accepted, deletions not part of text).
            if ln in ("del", "moveFrom", "delText", "delInstrText"):
                continue
            if ln == "t":
                parts.append(child.text or "")
            elif ln == "tab":
                parts.append("\t")
            elif ln in ("br", "cr"):
                parts.append("\n")
            elif ln == "noBreakHyphen":
                parts.append("-")
            elif ln == "instrText":
                continue
            else:
                walk(child)

    walk(p)
    return "".join(parts)


def _docx_blocks(root):
    """Yield ('p', elem) / ('tbl', elem) in document order, unwrapping wrappers."""
    for child in root:
        ln = _local(child.tag)
        if ln == "p":
            yield ("p", child)
        elif ln == "tbl":
            yield ("tbl", child)
        elif ln in ("sectPr", "tblPr", "trPr", "tcPr"):
            continue
        else:
            # Wrappers such as w:body, w:sdt, w:customXml, etc.
            yield from _docx_blocks(child)


def _docx_table_rows(tbl):
    trs = []

    def collect_tr(el):
        for child in el:
            ln = _local(child.tag)
            if ln == "tr":
                trs.append(child)
            elif ln in ("sdt", "sdtContent", "customXml", "customXmlContent"):
                collect_tr(child)

    collect_tr(tbl)
    rows = []
    for tr in trs:
        cells = []

        def collect_tc(el):
            for child in el:
                ln = _local(child.tag)
                if ln == "tc":
                    paras = []

                    def collect_p(el2):
                        for c2 in el2:
                            l2 = _local(c2.tag)
                            if l2 == "p":
                                paras.append(_w_para_text(c2))
                            elif l2 == "tbl":
                                for r in _docx_table_rows(c2):
                                    paras.append(" / ".join(r))
                            elif l2 in ("sdt", "sdtContent", "customXml", "customXmlContent"):
                                collect_p(c2)

                    collect_p(child)
                    cell_text = " / ".join(x for x in paras if x.strip())
                    cells.append(cell_text.strip())
                elif ln in ("sdt", "sdtContent", "customXml", "customXmlContent"):
                    collect_tc(child)

        collect_tc(tr)
        rows.append(cells)
    return rows


def _docx_notes(root, label):
    out = []
    for note in root:
        if _local(note.tag) not in ("footnote", "endnote"):
            continue
        nid = note.attrib.get("{%s}id" % W_NS) or note.attrib.get("id")
        parts = []
        for p in note.iter("{%s}p" % W_NS):
            txt = _w_para_text(p)
            if txt.strip():
                parts.append(txt.strip())
        if not parts:
            continue
        if nid in ("-1", "0", None):
            continue
        out.append((nid, " ".join(parts)))
    return out


def _docx_headers_footers(z):
    out = []
    names = z.namelist()
    for n in sorted(x for x in names if re.match(r"word/(header|footer)\d*\.xml$", x)):
        try:
            root = ET.fromstring(z.read(n))
        except Exception:
            continue
        parts = []
        for p in root.iter("{%s}p" % W_NS):
            txt = _w_para_text(p)
            if txt.strip():
                parts.append(txt.strip())
        if parts:
            out.append((n, " ".join(parts)))
    return out


def extract_docx(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "word/document.xml" not in names:
            return {"method": "stdlib-docx", "lines": [], "line_locators": [],
                    "text_present": False, "tables_present": False, "figures_present": False,
                    "error": "missing word/document.xml", "warnings": []}
        doc_xml = z.read("word/document.xml")
        root = ET.fromstring(doc_xml)
        doc_text = doc_xml.decode("utf-8", "replace")
        insertions = len(re.findall(r"<w:ins\b", doc_text))
        deletions = len(re.findall(r"<w:del\b", doc_text))
        lines = []
        locators = []
        tables = []
        p_idx = 0
        t_idx = 0
        for kind, elem in _docx_blocks(root):
            if kind == "p":
                p_idx += 1
                text = _w_para_text(elem)
                if text.strip():
                    for sub in _norm_newlines(text).split("\n"):
                        if sub.strip():
                            lines.append(sub.strip())
                            locators.append("paragraph %d" % p_idx)
            else:
                t_idx += 1
                rows = _docx_table_rows(elem)
                tables.append({"table": t_idx, "rows": rows})
                for r_i, row in enumerate(rows, 1):
                    lines.append("TABLE %d R%d: %s" % (t_idx, r_i, " | ".join(row)))
                    locators.append("table %d row %d" % (t_idx, r_i))
        for nid, text in _docx_notes_root(z, names, "word/footnotes.xml"):
            for sub in _norm_newlines(text).split("\n"):
                if sub.strip():
                    lines.append("FOOTNOTE %s: %s" % (nid, sub.strip()))
                    locators.append("footnote %s" % nid)
        for nid, text in _docx_notes_root(z, names, "word/endnotes.xml"):
            for sub in _norm_newlines(text).split("\n"):
                if sub.strip():
                    lines.append("ENDNOTE %s: %s" % (nid, sub.strip()))
                    locators.append("endnote %s" % nid)
        for n, text in _docx_headers_footers(z):
            lines.append("[%s] %s" % (os.path.basename(n).upper(), text))
            locators.append(os.path.basename(n))
        comments = _docx_comments(z, names)
        for cid, text in comments:
            lines.append("COMMENT %s: %s" % (cid, text))
            locators.append("comment %s" % cid)
        figures = any(n.startswith("word/media/") for n in names)
        warnings = []
        if insertions or deletions:
            warnings.append(
                "tracked changes present (insertions=%d, deletions=%d); extracted current text: insertions included, deleted text excluded" % (insertions, deletions))
        if comments:
            warnings.append("comments are present; they may contain author notes or corrections")
        return {
            "method": "stdlib-docx-xml",
            "lines": lines,
            "line_locators": locators,
            "tables": tables,
            "tables_present": bool(tables),
            "figures_present": figures,
            "revisions": {"insertions": insertions, "deletions": deletions},
            "text_present": bool(lines),
            "warnings": warnings,
        }


def _docx_notes_root(z, names, part):
    if part not in names:
        return []
    try:
        root = ET.fromstring(z.read(part))
    except Exception:
        return []
    return _docx_notes(root, part)


def _docx_comments(z, names):
    part = "word/comments.xml"
    if part not in names:
        return []
    try:
        root = ET.fromstring(z.read(part))
    except Exception:
        return []
    out = []
    for c in root:
        if _local(c.tag) != "comment":
            continue
        cid = c.attrib.get("{%s}id" % W_NS) or c.attrib.get("id")
        parts = []
        for p in c.iter("{%s}p" % W_NS):
            txt = _w_para_text(p)
            if txt.strip():
                parts.append(txt.strip())
        if parts:
            out.append((cid or "?", " ".join(parts)))
    return out


# ---------------------------------------------------------------------------
# XLSX
# ---------------------------------------------------------------------------

def _col_letter(n):
    out = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(65 + rem) + out
    return out


def _xlsx_shared_strings(z, names):
    if "xl/sharedStrings.xml" not in names:
        return []
    try:
        root = ET.fromstring(z.read("xl/sharedStrings.xml"))
    except Exception:
        return []
    out = []
    for si in root:
        if _local(si.tag) != "si":
            continue
        parts = []
        for node in si.iter():
            if _local(node.tag) == "t":
                parts.append(node.text or "")
        out.append("".join(parts))
    return out


def _xlsx_workbook_sheets(z, names):
    rels = {}
    if "xl/_rels/workbook.xml.rels" in names:
        try:
            root = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
            for rel in root:
                if _local(rel.tag) != "Relationship":
                    continue
                rid = rel.attrib.get("Id")
                target = rel.attrib.get("Target", "")
                if not rid or not target:
                    continue
                if target.startswith("/"):
                    target = target.lstrip("/")
                elif not target.startswith("xl/"):
                    target = "xl/" + target
                rels[rid] = os.path.normpath(target)
        except Exception:
            rels = {}
    sheets = []
    if "xl/workbook.xml" in names:
        try:
            root = ET.fromstring(z.read("xl/workbook.xml"))
            for node in root.iter():
                if _local(node.tag) != "sheet":
                    continue
                name = node.attrib.get("name") or ("Sheet%d" % (len(sheets) + 1))
                rid = None
                for k, v in node.attrib.items():
                    if _local(k) == "id":
                        rid = v
                sheets.append((name, rels.get(rid)))
        except Exception:
            sheets = []
    if not sheets:
        fallback = sorted(n for n in names if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        sheets = [("Sheet%d" % (i + 1), n) for i, n in enumerate(fallback)]
    # drop unresolved targets and attach any remaining sheets deterministically
    seen = set()
    resolved = []
    for name, target in sheets:
        if target and target in names:
            resolved.append((name, target))
            seen.add(target)
    for n in sorted(x for x in names if re.match(r"xl/worksheets/sheet\d+\.xml$", x)):
        if n not in seen:
            resolved.append(("Sheet%d" % (len(resolved) + 1), n))
    return resolved


def _xlsx_cell_value(cell, shared, warnings, sheet_name):
    ctype = cell.attrib.get("t")
    formula = None
    raw_v = ""
    is_el = None
    for child in cell:
        ln = _local(child.tag)
        if ln == "f":
            formula = child.text or ""
        elif ln == "v":
            raw_v = child.text or ""
        elif ln == "is":
            is_el = child
    if ctype == "s":
        try:
            value = shared[int(raw_v)]
        except (ValueError, IndexError):
            value = raw_v
            warnings.append("sheet %r: sharedString index %r not found" % (sheet_name, raw_v))
    elif ctype == "inlineStr":
        if is_el is not None:
            value = "".join(t.text or "" for t in is_el.iter() if _local(t.tag) == "t")
        else:
            value = raw_v
    elif ctype == "b":
        value = "TRUE" if raw_v.strip() in ("1", "true", "TRUE") else "FALSE"
    elif ctype in ("str", "e", "d"):
        value = raw_v
    else:
        value = raw_v
    return value, formula


def _xlsx_formula_attrs(cell):
    for child in cell:
        if _local(child.tag) == "f":
            return (child.attrib.get("t"), child.attrib.get("si"), child.attrib.get("ref"))
    return (None, None, None)


def _col_index(letters):
    n = 0
    for ch in (letters or "").upper():
        if "A" <= ch <= "Z":
            n = n * 26 + (ord(ch) - 64)
    return n


def _xlsx_translate_formula(formula, from_ref, to_ref):
    """Translate relative A1 refs from a shared-formula master to a child cell."""
    m1 = re.match(r"([A-Za-z]+)(\d+)", from_ref or "")
    m2 = re.match(r"([A-Za-z]+)(\d+)", to_ref or "")
    if not formula or not m1 or not m2:
        return formula
    dc = _col_index(m2.group(1)) - _col_index(m1.group(1))
    dr = int(m2.group(2)) - int(m1.group(2))
    if dc == 0 and dr == 0:
        return formula

    def repl(m):
        cabs, cols, rabs, rows = m.group(1), m.group(2), m.group(3), m.group(4)
        c = _col_index(cols) + (0 if cabs else dc)
        r = int(rows) + (0 if rabs else dr)
        if c < 1 or r < 1:
            return m.group(0)
        return "%s%s%s%d" % (cabs, _col_letter(c), rabs, r)

    parts = re.split(r'("(?:[^"]|"")*")', formula)
    out = []
    for part in parts:
        if part.startswith('"') and part.endswith('"'):
            out.append(part)
        else:
            out.append(re.sub(r"(?<![A-Za-z0-9_])(\$?)([A-Za-z]{1,3})(\$?)(\d+)\b", repl, part))
    return "".join(out)


def extract_xlsx(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        shared = _xlsx_shared_strings(z, names)
        sheets = _xlsx_workbook_sheets(z, names)
        lines = []
        locators = []
        tables = []
        formulas = []
        warnings = []
        for s_idx, (sheet_name, part) in enumerate(sheets, 1):
            try:
                root = ET.fromstring(z.read(part))
            except Exception as exc:
                warnings.append("sheet %r (%s) could not be parsed: %s" % (sheet_name, part, exc))
                continue
            rows = []
            shared_masters = {}
            shared_pending = []
            row_iter = list(root.iter())
            for elem in row_iter:
                if _local(elem.tag) != "row":
                    continue
                r_attr = elem.attrib.get("r")
                try:
                    r_num = int(r_attr) if r_attr else len(rows) + 1
                except ValueError:
                    r_num = len(rows) + 1
                cells = []
                col_idx = 0
                for cell in elem:
                    if _local(cell.tag) != "c":
                        continue
                    ref = cell.attrib.get("r")
                    if not ref:
                        col_idx += 1
                        ref = "%s%d" % (_col_letter(col_idx), r_num)
                    else:
                        m = re.match(r"([A-Za-z]+)(\d+)", ref)
                        if m:
                            col_idx = 0
                            for ch in m.group(1).upper():
                                col_idx = col_idx * 26 + (ord(ch) - 64)
                    value, formula = _xlsx_cell_value(cell, shared, warnings, sheet_name)
                    ftype, fsi, fref = _xlsx_formula_attrs(cell)
                    rec_cell = {"ref": ref, "value": value, "formula": formula, "type": cell.attrib.get("t")}
                    if ftype == "shared":
                        if formula:
                            rec_cell["formula_shared_master"] = ref
                            shared_masters[fsi] = (ref, formula)
                        else:
                            rec_cell["_shared_si"] = fsi
                            shared_pending.append(rec_cell)
                    cells.append(rec_cell)
                rows.append({"row": r_num, "cells": cells})
                if len(rows) >= MAX_XLSX_ROWS:
                    warnings.append("sheet %r: row cap %d reached; remaining rows omitted" % (sheet_name, MAX_XLSX_ROWS))
                    break
            for rec_cell in shared_pending:
                si = rec_cell.get("_shared_si")
                if si in shared_masters:
                    master_ref, master_formula = shared_masters[si]
                    rec_cell["formula"] = _xlsx_translate_formula(master_formula, master_ref, rec_cell["ref"])
                    rec_cell["formula_shared_from"] = master_ref
                else:
                    warnings.append("sheet %r cell %s: shared formula si=%r has no master formula; cached value shown" %
                                    (sheet_name, rec_cell["ref"], si))
            for row in rows:
                r_num = row["row"]
                cells = row["cells"]
                if not any((c["value"] or "").strip() or c["formula"] for c in cells):
                    continue
                parts = []
                for c in cells:
                    if not (c["value"] or "").strip() and c["formula"] is None:
                        continue
                    if c["formula"] is not None:
                        formulas.append({"sheet": sheet_name, "cell": c["ref"],
                                         "formula": "=" + c["formula"], "cached_value": c["value"]})
                    piece = "%s=%s" % (c["ref"], c["value"])
                    if c["formula"] is not None:
                        piece += " [formula: =%s]" % c["formula"]
                    if c.get("formula_shared_master"):
                        piece += " [shared master]"
                    elif c.get("formula_shared_from"):
                        piece += " [shared from %s]" % c["formula_shared_from"]
                    parts.append(piece)
                if parts:
                    lines.append("SHEET %s R%d: %s" % (json.dumps(sheet_name, ensure_ascii=False), r_num, " | ".join(parts)))
                    locators.append("sheet %s row %d" % (json.dumps(sheet_name, ensure_ascii=False), r_num))
            for row in rows:
                for c in row["cells"]:
                    c.pop("_shared_si", None)
            tables.append({"index": s_idx, "name": sheet_name, "part": part, "rows": rows})
        if formulas:
            warnings.append(
                "formula cells present (%d); values shown are stored cached values, not necessarily recalculated; recompute with the formula where a decision depends on it" % len(formulas))
        return {
            "method": "stdlib-xlsx-xml",
            "lines": lines,
            "line_locators": locators,
            "tables": tables,
            "sheet_names": [name for name, _ in sheets],
            "formulas": formulas,
            "text_present": bool(lines),
            "tables_present": bool(tables),
            "figures_present": any(n.startswith("xl/media/") for n in names),
            "warnings": warnings,
        }


# ---------------------------------------------------------------------------
# PPTX
# ---------------------------------------------------------------------------

def _pptx_paragraph_text(p):
    parts = []
    for node in p.iter():
        if _local(node.tag) == "t":
            parts.append(node.text or "")
    return "".join(parts)


def extract_pptx(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        slides = []
        for n in names:
            m = re.match(r"ppt/slides/slide(\d+)\.xml$", n)
            if m:
                slides.append((int(m.group(1)), n))
        slides.sort()
        lines = []
        locators = []
        tables = []
        for num, part in slides:
            try:
                root = ET.fromstring(z.read(part))
            except Exception:
                continue
            # paragraphs
            for p in root.iter():
                if _local(p.tag) != "p":
                    continue
                txt = _pptx_paragraph_text(p).strip()
                if txt:
                    lines.append("SLIDE %d: %s" % (num, txt))
                    locators.append("slide %d" % num)
            # tables
            t_count = 0
            for tbl in root.iter():
                if _local(tbl.tag) != "tbl":
                    continue
                t_count += 1
                rows = []
                for tr in tbl:
                    if _local(tr.tag) != "tr":
                        continue
                    cells = []
                    for tc in tr:
                        if _local(tc.tag) != "tc":
                            continue
                        cell_paras = []
                        for p in tc.iter():
                            if _local(p.tag) == "p":
                                txt = _pptx_paragraph_text(p).strip()
                                if txt:
                                    cell_paras.append(txt)
                        cells.append(" / ".join(cell_paras))
                    rows.append(cells)
                tables.append({"slide": num, "table": t_count, "rows": rows})
        return {
            "method": "stdlib-pptx-xml",
            "lines": lines,
            "line_locators": locators,
            "tables": tables,
            "text_present": bool(lines),
            "tables_present": bool(tables),
            "figures_present": any(n.startswith("ppt/media/") for n in names),
            "warnings": [],
        }


# ---------------------------------------------------------------------------
# ODF (minimal)
# ---------------------------------------------------------------------------

def extract_odf(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "content.xml" not in names:
            return {"method": "stdlib-odf", "lines": [], "line_locators": [], "text_present": False,
                    "tables_present": False, "figures_present": any(n.startswith("Pictures/") for n in names),
                    "error": "missing content.xml", "warnings": []}
        root = ET.fromstring(z.read("content.xml"))
        lines = []
        locators = []
        tables = []
        para_idx = 0

        def walk(el):
            nonlocal para_idx
            for child in el:
                ln = _local(child.tag)
                if ln in ("p", "h"):
                    txt = "".join(child.itertext()).strip()
                    if txt:
                        para_idx += 1
                        lines.append(txt)
                        locators.append("%s %d" % (ln, para_idx))
                elif ln == "table":
                    rows = []
                    for tr in child:
                        if _local(tr.tag) != "row":
                            continue
                        cells = []
                        for tc in tr:
                            if _local(tc.tag) not in ("cell", "covered-table-cell"):
                                continue
                            cells.append(" / ".join(x.strip() for x in tc.itertext() if x.strip()))
                        rows.append(cells)
                    tables.append({"rows": rows})
                    for i, row in enumerate(rows, 1):
                        lines.append("TABLE %d R%d: %s" % (len(tables), i, " | ".join(row)))
                        locators.append("table %d row %d" % (len(tables), i))
                else:
                    walk(child)

        walk(root)
        return {
            "method": "stdlib-odf-xml",
            "lines": lines,
            "line_locators": locators,
            "tables": tables,
            "text_present": bool(lines),
            "tables_present": bool(tables),
            "figures_present": any(n.startswith("Pictures/") for n in names),
            "warnings": [],
        }


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------

def _pdf_uncompress(raw):
    try:
        import zlib
        return zlib.decompress(raw)
    except Exception:
        try:
            import zlib
            return zlib.decompress(raw, -15)
        except Exception:
            return raw


def _decode_pdf_literal(s):
    out = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        i += 1
        if i >= len(s):
            break
        c = s[i]
        if c in "nrtbf":
            out.append({"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f"}[c])
            i += 1
        elif c in "()\\":
            out.append(c)
            i += 1
        elif c in "\r\n":
            # line continuation
            if c == "\r" and i + 1 < len(s) and s[i + 1] == "\n":
                i += 2
            else:
                i += 1
        elif c.isdigit():
            j = i
            while j < len(s) and j < i + 3 and s[j].isdigit():
                j += 1
            try:
                out.append(chr(int(s[i:j], 8)))
            except ValueError:
                out.append(s[i:j])
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _decode_pdf_hex(hex_text):
    h = re.sub(r"[^0-9A-Fa-f]", "", hex_text or "")
    if not h:
        return ""
    if len(h) % 2:
        h += "0"
    try:
        raw = bytes.fromhex(h)
    except ValueError:
        return ""
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", "replace")
    if raw.startswith(b"\xff\xfe"):
        return raw[2:].decode("utf-16-le", "replace")
    if len(raw) >= 4 and len(raw) % 2 == 0:
        zeros = sum(1 for b in raw[0::2] if b == 0)
        if zeros >= max(2, len(raw) // 4):
            return raw.decode("utf-16-be", "replace")
    return raw.decode("latin-1", "replace")


def _pdf_text_unreliable(lines):
    joined = "".join(lines)
    if len(joined) < 12:
        return False
    controls = sum(1 for ch in joined if ord(ch) < 32 and ch not in "\n\r\t")
    replacement = joined.count("\ufffd")
    total = max(1, len(joined))
    return controls > max(2, int(0.02 * total)) or replacement > max(2, int(0.05 * total))


def _pdf_stream_text(stream_bytes):
    try:
        text = stream_bytes.decode("latin-1")
    except Exception:
        return []
    out = []
    # Extract text-showing operators from BT..ET blocks when present.
    blocks = re.findall(r"BT(.*?)ET", text, re.S) or [text]
    token_re = re.compile(
        r"(?P<lit>\((?:\\.|[^\\()])*\))\s*Tj|"
        r"(?P<hex><[0-9A-Fa-f\s]+>)\s*Tj|"
        r"(?P<lit2>\((?:\\.|[^\\()])*\))\s*'|"
        r"(?P<arr>\[(?:\\.|[^\\\[\]])*?\])\s*TJ|"
        r"(?P<move>T\*|Td|TD)\b"
    )
    for block in blocks:
        pieces = []
        for m in token_re.finditer(block):
            if m.group("lit"):
                s = m.group("lit")
                pieces.append(_decode_pdf_literal(s[1:-1]))
            elif m.group("hex"):
                pieces.append(_decode_pdf_hex(m.group("hex")[1:-1]))
            elif m.group("lit2"):
                s = m.group("lit2")
                pieces.append(_decode_pdf_literal(s[1:-1]))
            elif m.group("arr"):
                inside = m.group("arr")[1:-1]
                vals = []
                for sm in re.finditer(r"\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f\s]+>", inside):
                    tok = sm.group(0)
                    if tok.startswith("("):
                        vals.append(_decode_pdf_literal(tok[1:-1]))
                    else:
                        vals.append(_decode_pdf_hex(tok[1:-1]))
                pieces.append("".join(vals))
            else:
                pieces.append("\n")
        joined = "".join(pieces)
        if joined.strip():
            out.extend(_lines_from_text(joined))
    return out


def _pdf_objects(data):
    objs = {}
    for m in re.finditer(rb"(?m)^(\d+)\s+(\d+)\s+obj\b(.*?)\bendobj\b", data, re.S):
        try:
            num = int(m.group(1))
        except ValueError:
            continue
        objs[num] = m.group(3)
    return objs


def _pdf_object_stream(body):
    m = re.search(rb"stream\r?\n", body)
    if not m:
        return None
    start = m.end()
    end = body.find(b"endstream", start)
    if end < 0:
        return None
    raw = body[start:end]
    if raw.endswith(b"\r\n"):
        raw = raw[:-2]
    elif raw.endswith(b"\n") or raw.endswith(b"\r"):
        raw = raw[:-1]
    return raw


def _pdf_page_order(objs, data):
    # Find catalog /Pages root.
    root_ref = None
    for num, body in objs.items():
        if re.search(rb"/Type\s*/Catalog\b", body):
            m = re.search(rb"/Pages\s+(\d+)\s+0\s+R", body)
            if m:
                root_ref = int(m.group(1))
                break
    ordered = []
    seen = set()

    def visit(num):
        if num in seen:
            return
        seen.add(num)
        body = objs.get(num)
        if body is None:
            return
        if re.search(rb"/Type\s*/Page\b(?!s)", body):
            ordered.append(num)
            return
        kids = None
        m = re.search(rb"/Kids\s*\[(.*?)\]", body, re.S)
        if m:
            kids = [int(x) for x in re.findall(rb"(\d+)\s+0\s+R", m.group(1))]
        else:
            m = re.search(rb"/Kids\s+(\d+)\s+0\s+R", body)
            if m:
                kids = [int(m.group(1))]
        if kids:
            for k in kids:
                visit(k)

    if root_ref is not None:
        visit(root_ref)
    if not ordered:
        ordered = sorted(num for num, body in objs.items() if re.search(rb"/Type\s*/Page\b(?!s)", body))
    return ordered


def _pdf_pages_stdlib(path, data):
    objs = _pdf_objects(data)
    if not objs:
        return [], "no PDF objects parsed"
    order = _pdf_page_order(objs, data)
    pages = []
    for page_num, obj_num in enumerate(order, 1):
        body = objs.get(obj_num, b"")
        contents = []
        m = re.search(rb"/Contents\s+(\d+)\s+0\s+R", body)
        if m:
            contents.append(int(m.group(1)))
        else:
            m = re.search(rb"/Contents\s*\[(.*?)\]", body, re.S)
            if m:
                contents.extend(int(x) for x in re.findall(rb"(\d+)\s+0\s+R", m.group(1)))
        page_lines = []
        for cnum in contents:
            cbody = objs.get(cnum)
            if cbody is None:
                continue
            raw = _pdf_object_stream(cbody)
            if raw is None:
                continue
            desc = cbody.split(b"stream", 1)[0]
            if b"/FlateDecode" in desc:
                raw = _pdf_uncompress(raw)
            elif b"/Filter" in desc:
                # unsupported filter; try raw anyway
                pass
            page_lines.extend(_pdf_stream_text(raw))
        if page_lines:
            pages.append((page_num, page_lines))
    return pages, None if pages else "no text found in page content streams"


def _pdf_all_streams_text(data):
    """Last-resort text extraction with honest unknown page numbers."""
    objs = _pdf_objects(data)
    lines = []
    bodies = [objs[k] for k in sorted(objs)] if objs else []
    if not bodies:
        for m in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
            lines.extend(_pdf_stream_text(m.group(1)))
        return lines
    for body in bodies:
        raw = _pdf_object_stream(body)
        if raw is None:
            continue
        desc = body.split(b"stream", 1)[0]
        if b"/FlateDecode" in desc:
            raw = _pdf_uncompress(raw)
        lines.extend(_pdf_stream_text(raw))
    deduped = []
    for ln in lines:
        if not deduped or deduped[-1] != ln:
            deduped.append(ln)
    return deduped


def _pdf_page_count(data):
    m = re.search(rb"/Type\s*/Pages\b[^>]*?/Count\s+(\d+)", data, re.S)
    if m:
        try:
            return int(m.group(1))
        except ValueError:
            pass
    # Fallback: number of page objects (may exclude inherited pages, so lower bound).
    n = len(re.findall(rb"/Type\s*/Page\b", data))
    return n if n else None


def _pdf_ocr_page_groups(page_nums):
    groups = []
    for page_num in sorted(set(page_nums)):
        if groups and page_num == groups[-1][1] + 1:
            groups[-1] = (groups[-1][0], page_num)
        else:
            groups.append((page_num, page_num))
    return groups


def _pdf_ocr_pages(path, page_count=None, pages=None):
    pdftoppm = shutil.which("pdftoppm")
    tesseract = shutil.which("tesseract")
    if not pdftoppm or not tesseract:
        return [], False, "OCR tools unavailable (pdftoppm=%s, tesseract=%s)" % (bool(pdftoppm), bool(tesseract))
    langs = "eng"
    rc, out, _ = _run([tesseract, "--list-langs"], timeout=20)
    if rc == 0 and b"chi_sim" in out:
        langs = "eng+chi_sim"
    requested = None
    if pages is not None:
        requested = sorted({int(p) for p in pages if isinstance(p, int) and p >= 1})
        selected = requested[:MAX_OCR_PAGES]
        if not selected:
            return [], False, "OCR requested with no eligible page numbers"
    else:
        max_pages = min(MAX_OCR_PAGES, page_count) if page_count else MAX_OCR_PAGES
        selected = list(range(1, max_pages + 1))
    if not selected:
        return [], False, "OCR had no page numbers to render"
    tmp = tempfile.mkdtemp(prefix="skill-ocr-")
    deadline = time.monotonic() + OCR_DEADLINE_SECONDS
    render_errors = []
    try:
        for first, last in _pdf_ocr_page_groups(selected):
            prefix = os.path.join(tmp, "page-%d" % first)
            remaining = max(5, int(deadline - time.monotonic()))
            rc, out, err = _run([pdftoppm, "-r", "200", "-png", "-f", str(first), "-l", str(last), path, prefix],
                                timeout=min(180, remaining))
            if rc != 0:
                render_errors.append("pages %d-%d: %s" % (first, last, err.decode("utf-8", "replace")[:160]))
        files = []
        selected_set = set(selected)
        for fn in os.listdir(tmp):
            m = re.search(r"-(\d+)\.png$", fn)
            if m:
                num = int(m.group(1))
                if num in selected_set:
                    files.append((num, os.path.join(tmp, fn)))
        files.sort()
        if not files:
            note = "pdftoppm produced no page images"
            if render_errors:
                note += " (%s)" % "; ".join(render_errors[:3])
            return [], False, note
        pages_out = []
        stopped_early = False
        for num, fn in files:
            remaining = deadline - time.monotonic()
            if remaining <= 2:
                stopped_early = True
                break
            rc, out, err = _run([tesseract, fn, "stdout", "-l", langs],
                                timeout=min(90, max(5, int(remaining))))
            if rc == 0:
                text = out.decode("utf-8", "replace").strip()
                if text:
                    pages_out.append((num, _lines_from_text(text)))
        note = ("OCR via tesseract (%s); text may contain recognition errors" % langs) if pages_out else "OCR produced no text"
        if render_errors:
            note += "; pdftoppm failed for %s" % "; ".join(render_errors[:3])
        if stopped_early:
            note += "; OCR stopped at the %ds safety deadline before all rendered pages were transcribed" % OCR_DEADLINE_SECONDS
        if pages is None and page_count and page_count > len(selected):
            note += "; only the first %d of %d pages were eligible for OCR" % (len(selected), page_count)
        elif pages is not None and requested is not None and len(requested) > len(selected):
            note += "; only the first %d of %d selected pages were eligible for OCR" % (len(selected), len(requested))
        return pages_out, bool(pages_out), note
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def extract_pdf(path):
    data = open(path, "rb").read()
    figures = bool(re.search(rb"/Subtype\s*/Image\b", data))
    warnings = []
    pdftotext = shutil.which("pdftotext")
    if pdftotext:
        rc, out, err = _run([pdftotext, "-layout", "-enc", "UTF-8", path, "-"], timeout=120)
        if rc == 0 and out.strip():
            text = out.decode("utf-8", "replace")
            page_chunks = text.split("\f")
            if page_chunks and page_chunks[-1] == "":
                page_chunks = page_chunks[:-1]
            page_count = len(page_chunks)
            per_page = {}
            empty_pages = []
            for page_num, chunk in enumerate(page_chunks, 1):
                page_lines = _lines_from_text(chunk)
                while page_lines and not page_lines[0].strip():
                    page_lines.pop(0)
                while page_lines and not page_lines[-1].strip():
                    page_lines.pop()
                per_page[page_num] = page_lines
                if not page_lines:
                    empty_pages.append(page_num)
            ocr_map = {}
            ocr_note = ""
            if empty_pages and figures:
                ocr_results, _, ocr_note = _pdf_ocr_pages(path, page_count=page_count, pages=empty_pages)
                ocr_map = {p: ls for p, ls in ocr_results if any(x.strip() for x in ls)}
            lines = []
            locators = []
            page_loc = []
            for page_num in range(1, page_count + 1):
                if page_num in ocr_map:
                    for ln in ocr_map[page_num]:
                        if not ln.strip():
                            continue
                        lines.append(ln)
                        locators.append("page %d (OCR)" % page_num)
                        page_loc.append(page_num)
                else:
                    for ln in per_page.get(page_num, []):
                        lines.append(ln)
                        locators.append("page %d" % page_num)
                        page_loc.append(page_num)
            remaining_empty = [p for p in empty_pages if p not in ocr_map]
            if ocr_map:
                warnings.append(ocr_note)
            elif empty_pages and figures and ocr_note:
                warnings.append(
                    "OCR attempted for page(s) %s but unavailable or produced no text: %s" %
                    (",".join(str(x) for x in empty_pages[:20]) + (" ..." if len(empty_pages) > 20 else ""), ocr_note))
            if remaining_empty:
                warnings.append(
                    "pdftotext returned no text for page(s) %s; these may be image-only/scanned pages and were not OCR'd in this pass" %
                    ",".join(str(x) for x in remaining_empty[:20]) + (" ..." if len(remaining_empty) > 20 else ""))
            if lines:
                return {
                    "method": "pdftotext-layout+ocr" if ocr_map else "pdftotext-layout",
                    "lines": lines,
                    "line_locators": locators,
                    "page_loc": page_loc,
                    "page_count": page_count,
                    "pages_without_text": remaining_empty,
                    "text_present": True,
                    "tables_present": None,
                    "figures_present": figures,
                    "ocr_used": bool(ocr_map),
                    "ocr_pages": sorted(ocr_map),
                    "warnings": warnings,
                }
        else:
            warnings.append("pdftotext produced no text (rc=%d)" % rc)
    # Try optional Python PDF libraries if present.
    for mod_name in ("pypdf", "PyPDF2", "pdfplumber", "fitz"):
        try:
            if mod_name in ("pypdf", "PyPDF2"):
                mod = __import__(mod_name)
                Reader = mod.PdfReader
                reader = Reader(path)
                chunks = []
                for i, page in enumerate(reader.pages, 1):
                    txt = page.extract_text() or ""
                    chunks.append((i, _lines_from_text(txt)))
                pages = [(i, ls) for i, ls in chunks if any(x.strip() for x in ls)]
                method = "python-%s" % mod_name
            elif mod_name == "pdfplumber":
                mod = __import__(mod_name)
                with mod.open(path) as pdf:
                    pages = []
                    for i, page in enumerate(pdf.pages, 1):
                        txt = page.extract_text() or ""
                        ls = _lines_from_text(txt)
                        if any(x.strip() for x in ls):
                            pages.append((i, ls))
                method = "python-pdfplumber"
            else:
                mod = __import__(mod_name)
                doc = mod.open(path)
                pages = []
                for i in range(doc.page_count):
                    ls = _lines_from_text(doc[i].get_text("text") or "")
                    if any(x.strip() for x in ls):
                        pages.append((i + 1, ls))
                method = "python-pymupdf"
            if pages:
                lines, locators, page_loc = [], [], []
                for page_num, page_lines in pages:
                    for ln in page_lines:
                        if not ln.strip():
                            continue
                        lines.append(ln)
                        locators.append("page %d" % page_num)
                        page_loc.append(page_num)
                return {
                    "method": method,
                    "lines": lines,
                    "line_locators": locators,
                    "page_loc": page_loc,
                    "page_count": max(i for i, _ in pages),
                    "text_present": True,
                    "tables_present": None,
                    "figures_present": figures,
                    "warnings": warnings,
                }
        except Exception:
            continue
    # Stdlib per-page fallback (never fabricates page 1 for all streams).
    pages, err = _pdf_pages_stdlib(path, data)
    if pages:
        lines, locators, page_loc = [], [], []
        empty_pages = []
        for page_num, page_lines in pages:
            kept = 0
            for ln in page_lines:
                if not ln.strip():
                    continue
                lines.append(ln)
                locators.append("page %d" % page_num)
                page_loc.append(page_num)
                kept += 1
            if not kept:
                empty_pages.append(page_num)
        warnings.append("stdlib PDF page mapping used; verify page numbers against the PDF viewer")
        if empty_pages:
            warnings.append("stdlib PDF extraction found no text for page(s) %s" % ",".join(str(x) for x in empty_pages[:20]))
        if _pdf_text_unreliable(lines):
            warnings.append("stdlib PDF text may be unreliable (CID/ToUnicode/hex decoding incomplete); verify against the original PDF or OCR")
        return {
            "method": "stdlib-pdf-pages",
            "lines": lines,
            "line_locators": locators,
            "page_loc": page_loc,
            "page_count": len(pages),
            "pages_without_text": empty_pages,
            "text_present": True,
            "tables_present": None,
            "figures_present": figures,
            "warnings": warnings,
        }
    # Last resort: text streams exist but page mapping could not be resolved.
    all_lines = _pdf_all_streams_text(data)
    if all_lines:
        warnings.append("page mapping unavailable; extracted text from content streams with unknown page numbers; do not cite page numbers from this fallback")
        if _pdf_text_unreliable(all_lines):
            warnings.append("stdlib PDF text may be unreliable (CID/ToUnicode/hex decoding incomplete); verify against the original PDF or OCR")
        return {
            "method": "stdlib-pdf-textruns-page-unknown",
            "lines": all_lines,
            "line_locators": ["page unknown"] * len(all_lines),
            "page_loc": [],
            "text_present": True,
            "tables_present": None,
            "figures_present": figures,
            "warnings": warnings,
        }
    # No selectable text: try OCR if tools exist.
    page_count = _pdf_page_count(data)
    ocr_pages, ocr_used, ocr_note = _pdf_ocr_pages(path, page_count=page_count)
    if ocr_pages:
        lines, locators, page_loc = [], [], []
        for page_num, page_lines in ocr_pages:
            for ln in page_lines:
                if not ln.strip():
                    continue
                lines.append(ln)
                locators.append("page %d (OCR)" % page_num)
                page_loc.append(page_num)
        warnings.append(ocr_note)
        return {
            "method": "pdftoppm+tesseract-ocr",
            "lines": lines,
            "line_locators": locators,
            "page_loc": page_loc,
            "page_count": page_count or max(i for i, _ in ocr_pages),
            "text_present": True,
            "tables_present": None,
            "figures_present": figures,
            "ocr_used": True,
            "ocr_pages": [i for i, _ in ocr_pages],
            "warnings": warnings,
        }
    warnings.append(ocr_note)
    warnings.append("no selectable text found; treat as scanned/unreadable")
    return {
        "method": "pdf-no-text",
        "lines": [],
        "line_locators": [],
        "page_loc": [],
        "text_present": False,
        "tables_present": None,
        "figures_present": figures,
        "ocr_used": False,
        "page_count": page_count,
        "warnings": warnings,
        "error": "no selectable text layer" if err else None,
    }


# ---------------------------------------------------------------------------
# Images / other
# ---------------------------------------------------------------------------

def extract_image(path):
    rec = {
        "method": "image-not-ocr",
        "lines": [],
        "line_locators": [],
        "text_present": False,
        "tables_present": False,
        "figures_present": True,
        "ocr_used": False,
        "warnings": [],
    }
    try:
        from PIL import Image
        with Image.open(path) as img:
            rec["image_size"] = {"width": img.width, "height": img.height, "mode": img.mode}
    except Exception:
        pass
    tesseract = shutil.which("tesseract")
    if tesseract:
        langs = "eng"
        rc, out, _ = _run([tesseract, "--list-langs"], timeout=20)
        if rc == 0 and b"chi_sim" in out:
            langs = "eng+chi_sim"
        rc, out, err = _run([tesseract, path, "stdout", "-l", langs], timeout=90)
        if rc == 0 and out.strip():
            text = out.decode("utf-8", "replace")[:MAX_OCR_CHARS]
            rec.update({
                "method": "tesseract-ocr",
                "lines": _lines_from_text(text),
                "line_locators": ["OCR line %d" % (i + 1) for i in range(len(_lines_from_text(text)))],
                "text_present": True,
                "ocr_used": True,
                "warnings": ["OCR text may contain recognition errors"],
            })
            return rec
        rec["warnings"].append("tesseract OCR produced no text")
    else:
        rec["warnings"].append("OCR tools unavailable; image treated as figure, not transcribed")
    return rec


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def classify(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in PDF_EXT:
        return "pdf"
    if ext in OFFICE_EXT:
        return ext.lstrip(".")
    if ext in IMAGE_EXT:
        return "image"
    if ext in TEXT_EXT:
        return "csv" if ext in (".csv", ".tsv") else "text"
    return "other"


def extract_one(path, root):
    rel = os.path.relpath(path, root) if root and os.path.isdir(root) else path
    kind = classify(path)
    rec = {
        "path": rel,
        "kind": kind,
        "text_present": None,
        "tables_present": None,
        "figures_present": None,
        "ocr_used": False,
        "method": None,
        "lines": [],
        "line_locators": [],
        "page_loc": [],
        "truncated": False,
        "warnings": [],
        "error": None,
    }
    try:
        stat = os.stat(path)
        rec["bytes"] = stat.st_size
        rec["mtime_utc"] = datetime.fromtimestamp(stat.st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(path, "rb") as fh:
            rec["sha256"] = _sha256(fh.read())
    except Exception as exc:
        rec["error"] = "stat/read failed: %s: %s" % (type(exc).__name__, exc)
        return rec
    try:
        if kind in ("text", "csv"):
            r = extract_plain(path, kind)
            rec.update(r)
            rec["text_present"] = bool(r.get("lines"))
        elif kind == "docx":
            r = extract_docx(path)
            rec.update(r)
            rec["text_present"] = bool(r.get("lines"))
        elif kind == "xlsx":
            r = extract_xlsx(path)
            rec.update(r)
            rec["text_present"] = bool(r.get("lines"))
        elif kind == "pptx":
            r = extract_pptx(path)
            rec.update(r)
            rec["text_present"] = bool(r.get("lines"))
        elif kind in ("odt", "ods", "odp"):
            r = extract_odf(path)
            rec.update(r)
            rec["text_present"] = bool(r.get("lines"))
        elif kind == "pdf":
            r = extract_pdf(path)
            rec.update(r)
            if rec.get("text_present") is None:
                rec["text_present"] = bool(r.get("lines"))
        elif kind == "image":
            r = extract_image(path)
            rec.update(r)
        else:
            rec["method"] = "unsupported-extension"
            rec["text_present"] = False
            rec["warnings"].append("extension not recognized; not parsed")
    except Exception as exc:  # keep going; a broken file is a limitation, not content
        rec["error"] = "%s: %s" % (type(exc).__name__, exc)
        rec["method"] = rec["method"] or "failed"
        rec["text_present"] = False
        rec["lines"] = []
        rec["line_locators"] = []
    # Keep parallel arrays consistent.
    if rec.get("line_locators") and len(rec["line_locators"]) != len(rec["lines"]):
        rec["line_locators"] = rec["line_locators"][:len(rec["lines"])]
    if rec.get("page_loc") and len(rec["page_loc"]) != len(rec["lines"]):
        rec["page_loc"] = rec["page_loc"][:len(rec["lines"])]
    if rec.get("line_locators") and not rec["page_loc"] and kind == "pdf":
        rec["page_loc"] = []
    return rec


def walk(root):
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        for fn in sorted(filenames):
            files.append(os.path.join(dirpath, fn))
    return sorted(files)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    records = []
    if os.path.isdir(args.input):
        for p in walk(args.input):
            records.append(extract_one(p, args.input))
    else:
        records.append({"path": args.input, "kind": "missing", "text_present": False,
                        "method": "input-not-found", "lines": [], "line_locators": [],
                        "page_loc": [], "error": "input path does not exist",
                        "tables_present": None, "figures_present": None, "ocr_used": False,
                        "truncated": False, "warnings": []})
    doc = {
        "input_root": args.input,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "files": records,
        "summary": {
            "file_count": len(records),
            "text_files": sum(1 for r in records if r.get("text_present")),
            "unreadable_files": [r["path"] for r in records if not r.get("text_present")],
            "ocr_files": [r["path"] for r in records if r.get("ocr_used")],
            "truncated_files": [r["path"] for r in records if r.get("truncated")],
            "warning_count": sum(len(r.get("warnings") or []) for r in records),
        },
    }
    out = json.dumps(doc, ensure_ascii=False, indent=2)
    if args.out:
        out_dir = os.path.dirname(os.path.abspath(args.out))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with io.open(args.out, "w", encoding="utf-8") as fh:
            fh.write(out)
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
