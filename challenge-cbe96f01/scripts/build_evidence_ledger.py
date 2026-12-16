#!/usr/bin/env python3
"""Build a locator-bound evidence ledger and a contract-complete result scaffold.

Offline and deterministic. Reads the runtime case file plus the material files it
references, extracts text with the best available backend, assigns stable locators
(file#pN, file#Lx-Ly, file#rowN), and writes:

    <out_dir>/evidence_ledger.json   locator -> verbatim text index
    <out_dir>/work/text/<name>.txt   full extracted text for the auditing agent
    <out_dir>/result.json            scaffold with all output_contract fields

It NEVER invents content, a locator, or a source status. Unparsable material is
recorded as needs_review with the backend and error message.

Usage:
    python3 build_evidence_ledger.py --case /input/case.json --out-dir /app/output
    python3 build_evidence_ledger.py --case case.json --out-dir out --force
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from html.parser import HTMLParser
from datetime import datetime, timezone

TEXT_EXTS = {
    ".txt", ".md", ".markdown", ".rst", ".csv", ".tsv", ".json", ".jsonl",
    ".bib", ".tex", ".html", ".htm", ".xml", ".yaml", ".yml", ".log", ".srt",
}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".gif", ".webp", ".bmp"}
PDF_EXTS = {".pdf"}
DOCX_EXTS = {".docx"}
MAX_SEGMENT_TEXT = 4000
MAX_EXCERPT = 300

MATERIAL_KEYS = (
    "files", "file", "inputs", "input", "materials", "material", "documents",
    "document", "sources", "source", "attachments", "attachment", "artifacts",
    "manuscript", "manuscripts", "pdf", "pdfs", "paper", "papers",
    "datasets", "data_files", "supplements", "resources",
)
# Keep material discovery broader than the parsers.  Office spreadsheets and
# slide decks are valid scholarly inputs even when this offline extractor cannot
# read their binary structures.  Registering them as sources lets the report
# preserve an explicit ``unparseable``/``needs_review`` branch instead of
# silently dropping the material and pretending the audit was complete.
PATH_LIKE = re.compile(
    r"\.(pdf|txt|md|markdown|rst|csv|tsv|json|jsonl|bib|tex|doc|docx|xls|xlsx|ods|ppt|pptx|"
    r"html|htm|xml|yaml|yml|png|jpg|jpeg|tif|tiff|gif|webp|bmp)$", re.I
)
CONTRACT_ALIASES = ("output_contract", "outputContract", "contract", "output_schema", "schema")


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# Glyph-preserving normalisation tables shared by the ledger and every
# validator that checks verbatim containment.  See "Verbatim text normalisation"
# in SKILL.md.  A ligature is the SAME word as its two-letter spelling, and a
# no-break space is the SAME gap as a space, so canonicalising them cannot
# fabricate a match.  NFKC is intentionally NOT used: it would fold superscripts
# (``10³``→``103``) and could make distinct quantities match verbatim.
_LIGATURE_MAP = {
    "\ufb00": "ff",   # ﬀ LATIN SMALL LIGATURE FF
    "\ufb01": "fi",   # ﬁ LATIN SMALL LIGATURE FI
    "\ufb02": "fl",   # ﬂ LATIN SMALL LIGATURE FL
    "\ufb03": "ffi",  # ﬃ LATIN SMALL LIGATURE FFI
    "\ufb04": "ffl",  # ﬄ LATIN SMALL LIGATURE FFL
    "\u2010": "-",    # ‐ HYPHEN
    "\u2011": "-",    # ‑ NON-BREAKING HYPHEN
}
_NO_BREAK_SPACES = {"\u00a0": " ", "\u202f": " "}   # NBSP, narrow no-break space
_INVISIBLE = ("\u00ad", "\u200b")                     # soft hyphen, zero-width space


def norm_ws(text: str) -> str:
    """Collapse whitespace after glyph-preserving text normalisation.

    Ligature and hyphen glyphs are expanded to the ASCII spelling a reviewer
    would quote (``ﬁ``→``fi``, ``‑``→``-``), no-break spaces become spaces, and
    invisible soft/zero-width hyphens are dropped, all BEFORE the whitespace
    collapse.  These are the only conversions performed: they map a glyph to
    the letters it already shows, so a verbatim substring check can never be
    made to "match" by inventing content.  NFKC is deliberately NOT used because
    it folds superscripts (``10³``→``103``) and could fabricate a match between
    distinct quantities.  Non-string input returns "" so a missing excerpt never
    matches.
    """
    if not isinstance(text, str):
        return ""
    for lig, repl in _LIGATURE_MAP.items():
        text = text.replace(lig, repl)
    for nb, sp in _NO_BREAK_SPACES.items():
        text = text.replace(nb, sp)
    for inv in _INVISIBLE:
        text = text.replace(inv, "")
    return re.sub(r"\s+", " ", text).strip()


def join_hyphen_linebreaks(text: str) -> str:
    """Keep a hard hyphen that ends a line and continue onto the next line.

    ``veri-\\nfied`` → ``veri-fied`` and ``state-of-the-\\nart`` →
    ``state-of-the-art``: the hyphen is **kept** (removing it would fabricate
    the spelling of a compound word), and the line break is collapsed to
    nothing so the later whitespace collapse does not inject a space inside the
    word.  A hyphen followed by a space before the newline keeps that space —
    it is a hanging dash or a range, not a word join.  Applied to the raw
    page/line text BEFORE whitespace collapse so the newline position is still
    visible.
    """
    if not isinstance(text, str):
        return text
    return re.sub(r"-(\r?\n)", "-", text)


# Material-form vocabulary used by the preflight/ledger and the final gate.
# The ordering is worst-first: a case containing one unreadable source must not
# be presented as a full-text audit merely because another source parsed.
MATERIAL_MODES = (
    "missing", "unparseable", "scanned_no_text_layer", "image_only",
    "partial_text_layer", "abstract_only", "mixed", "full_text",
)
DEGRADED_MATERIAL_MODES = {
    "missing", "unparseable", "scanned_no_text_layer", "image_only",
    "partial_text_layer", "abstract_only", "mixed",
}
MODE_ALIASES = {
    "abstract": "abstract_only", "abstract_only": "abstract_only",
    "abstractonly": "abstract_only", "summary_only": "abstract_only",
    "summary": "abstract_only", "only_abstract": "abstract_only",
    "scanned": "scanned_no_text_layer", "scan": "scanned_no_text_layer",
    "no_text_layer": "scanned_no_text_layer", "notextlayer": "scanned_no_text_layer",
    "image_only": "image_only", "image": "image_only", "ocr": "scanned_no_text_layer",
    "full": "full_text", "fulltext": "full_text", "full_text": "full_text",
    "text": "full_text", "complete": "full_text",
    "missing": "missing", "unparseable": "unparseable", "invalid": "unparseable",
    "partial": "partial_text_layer", "partial_text": "partial_text_layer",
    "partial_text_layer": "partial_text_layer", "mixed": "mixed",
}
MODE_KEYS = {
    "material_mode", "material_modes", "input_mode", "input_form",
    "material_form", "source_form", "modality", "document_form",
}
# Headings that indicate a document continues beyond an abstract.  The match is
# deliberately conservative: a mention of "method" in prose is not a heading.
SECTION_HEADING = re.compile(
    r"(?im)^[ \t]*(?:[0-9]+\.?[ \t]*)?"
    r"(abstract|introduction|background|methods?|materials? and methods?|"
    r"results?|discussion|conclusions?|references|bibliography|"
    r"acknowledg(?:e)?ments?|funding|competing interests|"
    r"conflicts? of interest|data availability|supplementary)\b"
)


def normalize_material_mode(value):
    if not isinstance(value, str):
        return None
    key = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return MODE_ALIASES.get(key)


def declared_material_modes(case: dict):
    """Collect modes the runtime case explicitly declares, if any."""
    found = []

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if str(key).lower() in MODE_KEYS:
                    values = value if isinstance(value, list) else [value]
                    for item in values:
                        mode = normalize_material_mode(item)
                        if mode:
                            found.append(mode)
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(case)
    return sorted(set(found))


def declared_mode_for_source(source, declared):
    """Apply a case-level declaration only to a source form that can carry it."""
    declared = set(declared or ())
    if "abstract_only" in declared and source.get("type") in {
        "txt", "md", "markdown", "rst", "tex", "docx", "html", "htm",
    }:
        return "abstract_only"
    if "scanned_no_text_layer" in declared and source.get("type") == "pdf":
        return "scanned_no_text_layer"
    if "image_only" in declared and source.get("type") in {
        x.lstrip(".") for x in IMAGE_EXTS
    }:
        return "image_only"
    return None


def looks_abstract_only(text: str) -> bool:
    """Conservative abstract-only detector for a single text source.

    It requires an abstract heading/marker, a short document, and no more than
    one full-paper section heading.  A normal manuscript therefore stays
    `full_text`, while a supplied abstract is downgraded instead of being
    treated as if methods, results, and references had been inspected.
    """
    if not isinstance(text, str):
        return False
    body = text.strip()
    if len(body) < 80 or len(body) > 4000:
        return False
    headings = [m.group(1).strip().lower() for m in SECTION_HEADING.finditer(body)]
    names = set(headings)
    if "abstract" not in names and not re.search(r"\babstract\b", body[:500], re.I):
        return False
    full_markers = {
        "introduction", "background", "method", "methods",
        "materials and methods", "material and methods", "results",
        "result", "discussion", "conclusion", "conclusions", "references",
        "bibliography",
    }
    return len(names & full_markers) <= 1


def choose_ledger_mode(per_source):
    """Return the case-level material mode, favouring the most degraded form."""
    modes = [m for m in per_source if m]
    if not modes:
        return "missing"
    distinct = sorted(set(modes))
    if len(distinct) > 1:
        # A case that mixes a full manuscript with a supply that cannot be read
        # is still degraded for the unreadable part; report `mixed` and keep the
        # per-source modes authoritative for finding-level checks.
        return "mixed"
    return distinct[0]


def classify_material_mode(source, full_text, declared):
    """Classify one parsed source without guessing at absent content."""
    forced = declared_mode_for_source(source, declared)
    if forced:
        return forced
    if source.get("status") == "missing":
        return "missing"
    if source.get("status") == "unparseable":
        return "unparseable"
    ext = "." + str(source.get("type") or "").lower()
    if ext in IMAGE_EXTS:
        return "image_only"
    if source.get("status") == "needs_review" and ext in PDF_EXTS:
        return "scanned_no_text_layer"
    if source.get("status") != "parsed":
        return "unparseable"
    if ext in PDF_EXTS:
        segments = source.get("segments") or []
        empty = sum(1 for seg in segments if seg.get("empty"))
        if empty:
            return "partial_text_layer"
    if ext in {".txt", ".md", ".markdown", ".rst", ".tex", ".docx", ".html", ".htm"}:
        if looks_abstract_only(full_text):
            return "abstract_only"
    return "full_text"


def safe_name(path: str) -> str:
    base = os.path.basename(path)
    base = re.sub(r"[^A-Za-z0-9._-]", "_", base) or "material"
    return base


def load_json(path: str):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return json.load(fh)


def find_contract(case: dict):
    """Return (dict_of_fields, location_string) for the case output_contract."""
    for key in CONTRACT_ALIASES:
        if key in case:
            return normalize_contract(case[key]), key
    for value in case.values():
        if isinstance(value, dict):
            for key in CONTRACT_ALIASES:
                if key in value:
                    return normalize_contract(value[key]), "nested." + key
    return {}, None


def normalize_contract(contract):
    """Coerce many contract shapes into {field: spec}."""
    if contract is None:
        return {}
    if isinstance(contract, dict):
        return dict(contract)
    if isinstance(contract, list):
        out = {}
        for item in contract:
            if isinstance(item, str):
                out[item] = {"type": "any"}
            elif isinstance(item, dict):
                name = item.get("name") or item.get("field") or item.get("id") or item.get("key")
                if name:
                    out[str(name)] = item
        return out
    if isinstance(contract, str):
        fields = re.findall(r"\b([a-z][a-z0-9_]{2,})\b", contract)
        return {f: {"type": "any"} for f in dict.fromkeys(fields)}
    return {}


def collect_material_refs(case: dict, case_dir: str):
    """Find candidate material paths referenced by the case."""
    found = []

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in MATERIAL_KEYS:
                    harvest(value)
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    def harvest(node):
        if isinstance(node, str):
            if PATH_LIKE.search(node):
                found.append(node)
        elif isinstance(node, dict):
            for key in ("path", "file", "filename", "name", "uri", "url", "src"):
                value = node.get(key)
                if isinstance(value, str) and PATH_LIKE.search(value):
                    found.append(value)
        elif isinstance(node, list):
            for item in node:
                harvest(item)

    walk(case)
    # Only fall back to sibling discovery when the case gives no material refs.
    # An explicit list is authoritative, otherwise unrelated runtime artifacts can
    # pollute the evidence ledger and create false evidence locations.
    if not found:
        excluded = {"case.json", "task.md", "config.json"}
        try:
            for name in sorted(os.listdir(case_dir)):
                full = os.path.join(case_dir, name)
                if os.path.isfile(full) and name not in excluded and PATH_LIKE.search(name):
                    found.append(name)
        except OSError:
            pass

    resolved, seen = [], set()
    case_root = os.path.realpath(case_dir)
    for ref in found:
        path = ref if os.path.isabs(ref) else os.path.join(case_dir, ref)
        path = os.path.normpath(path)
        # Keep the ledger reader inside the runtime case tree.  Preflight emits
        # the structured invalid_material_path issue, while this second guard
        # prevents direct ledger invocation from bypassing that boundary.
        if not os.path.isabs(ref):
            real = os.path.realpath(path)
            if real != case_root and not real.startswith(case_root + os.sep):
                continue
        if path in seen:
            continue
        seen.add(path)
        resolved.append(path)
    return resolved


def pdf_pages_pdftotext(path: str):
    exe = shutil.which("pdftotext")
    if not exe:
        return None, "pdftotext not found"
    try:
        proc = subprocess.run(
            [exe, "-layout", path, "-"],
            capture_output=True, text=True, timeout=120,
        )
    except Exception as exc:  # noqa: BLE001
        return None, "pdftotext failed: %s" % exc
    if proc.returncode != 0:
        return None, "pdftotext rc=%s: %s" % (proc.returncode, norm_ws(proc.stderr)[:200])
    pages = proc.stdout.split("\f")
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    return pages, None


def pdf_pages_pypdf(path: str):
    try:
        from pypdf import PdfReader  # type: ignore
    except Exception:  # noqa: BLE001
        try:
            from PyPDF2 import PdfReader  # type: ignore
        except Exception:  # noqa: BLE001
            return None, "no pypdf/PyPDF2"
    try:
        reader = PdfReader(path)
        pages = [(page.extract_text() or "") for page in reader.pages]
        if not any(p.strip() for p in pages):
            return pages, "pypdf extracted no text (scanned PDF?)"
        return pages, None
    except Exception as exc:  # noqa: BLE001
        return None, "pypdf failed: %s" % exc


def docx_text(path: str):
    try:
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("word/document.xml").decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return None, "docx read failed: %s" % exc
    # Preserve Word structural boundaries before removing XML tags.  A plain
    # tag strip joins adjacent runs and table cells (for example ``First`` +
    # ``Second``), which can fabricate a different claim or citation excerpt.
    xml = re.sub(r"<w:(?:tab|br)\b[^>]*/?>", "\t", xml)
    xml = re.sub(r"</w:r>", " ", xml)
    xml = re.sub(r"</w:(?:p|tr|tc)>", "\n", xml)
    xml = re.sub(r"<w:cr\b[^>]*/?>", "\n", xml)
    text = re.sub(r"<[^>]+>", "", xml)
    # Decode XML character entities after tag removal so the ledger contains
    # the text a reviewer sees in Word, rather than serialized XML spelling
    # such as ``&amp;``. This keeps verbatim excerpts groundable.
    text = html.unescape(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n[ \t]+", "\n", text)
    text = text.strip()
    return text, None


def read_text_file(path: str):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(), None
    except Exception as exc:  # noqa: BLE001
        return None, "read failed: %s" % exc


class _VisibleHTML(HTMLParser):
    """Collect visible HTML text while retaining paragraph/block boundaries."""
    BLOCKS = {"p", "div", "li", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6", "tr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        if data.strip():
            self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag.lower() in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag.lower() in self.BLOCKS:
            self.parts.append("\n")

    def text(self):
        text = "".join(self.parts)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n[ \t]+", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


def html_visible_text(raw: str):
    parser = _VisibleHTML()
    try:
        parser.feed(raw)
        parser.close()
    except Exception as exc:  # noqa: BLE001
        return None, "html parse failed: %s" % exc
    return parser.text(), None


def segments_from_pages(name: str, pages):
    segs = []
    for idx, page in enumerate(pages, start=1):
        text = norm_ws(join_hyphen_linebreaks(page))
        if not text:
            segs.append({
                "locator": "%s#p%d" % (name, idx),
                "text": "",
                "excerpt": "",
                "empty": True,
            })
            continue
        segs.append({
            "locator": "%s#p%d" % (name, idx),
            # Keep the complete normalized page text for grounding.  The short
            # excerpt is only a display aid.  Truncating the indexed text made
            # legitimate claims near the end of a long page impossible to
            # validate against the ledger.
            "text": text,
            "excerpt": text[:MAX_EXCERPT],
            "empty": False,
            "truncated": False,
        })
    return segs


def segments_from_lines(name: str, text: str, block: int = 8):
    lines = text.splitlines()
    segs = []
    for start in range(0, max(len(lines), 1), block):
        chunk = lines[start:start + block]
        if not lines:
            chunk = [""]
        joined = norm_ws(join_hyphen_linebreaks("\n".join(chunk)))
        segs.append({
            "locator": "%s#L%d-L%d" % (name, start + 1, min(start + block, max(len(lines), 1))),
            "text": joined,
            "excerpt": joined[:MAX_EXCERPT],
            "empty": not joined,
        })
    return segs


def segments_from_rows(name: str, text: str):
    """Create one locator per logical CSV/TSV record, preserving header context.

    csv.reader is used instead of splitlines so quoted delimiters and embedded
    newlines remain part of the same record.  A malformed stream is surfaced to
    the caller rather than silently producing misleading row evidence.
    """
    if not text.strip():
        return [{"locator": "%s#row1" % name, "text": "", "excerpt": "", "empty": True}]
    delimiter = "\t" if os.path.splitext(name)[1].lower() == ".tsv" else ","
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True))
    except (csv.Error, UnicodeError) as exc:
        raise ValueError("malformed %s: %s" % (delimiter == "\t" and "TSV" or "CSV", exc)) from exc
    if not rows:
        return [{"locator": "%s#row1" % name, "text": "", "excerpt": "", "empty": True}]
    header = norm_ws(" | ".join(rows[0]))
    segs = []
    for row_no, row in enumerate(rows[1:], start=1):
        row_text = norm_ws(" | ".join(row))
        combined = (header + " | " + row_text).strip(" |")
        segs.append({
            "locator": "%s#row%d" % (name, row_no),
            "text": combined,
            "excerpt": combined[:MAX_EXCERPT],
            "empty": not row_text,
            "row": row_no,
        })
    return segs


def parse_material(name: str, path: str, text_dir: str):
    """Return a source record with parse metadata and segments."""
    ext = os.path.splitext(name)[1].lower()
    record = {
        "file": name,
        "path": path,
        "bytes": None,
        "type": ext.lstrip(".") or "unknown",
        "backend": None,
        "status": "unparsed",
        "page_count": None,
        "segments": [],
        "note": None,
    }
    try:
        record["bytes"] = os.path.getsize(path)
    except OSError:
        record["status"] = "missing"
        record["note"] = "file not found"
        return record

    if ext in PDF_EXTS:
        pages, err = pdf_pages_pdftotext(path)
        backend = "pdftotext"
        if pages is None:
            pages, err2 = pdf_pages_pypdf(path)
            backend = "pypdf"
            if pages is None:
                record["backend"] = backend
                record["status"] = "unparseable"
                record["note"] = "%s | %s" % (err, err2)
                return record
        record["backend"] = backend
        record["page_count"] = len(pages)
        segments = segments_from_pages(name, pages)
        record["segments"] = segments
        non_empty = sum(1 for s in segments if not s["empty"])
        if non_empty == 0:
            record["status"] = "needs_review"
            record["note"] = "no text layer detected; OCR required (scanned PDF?)"
        else:
            record["status"] = "parsed"
            if non_empty < len(segments):
                record["note"] = "%d/%d pages without extractable text" % (len(segments) - non_empty, len(segments))
        full = "\n\n".join("=== %s ===\n%s" % (s["locator"], s["text"]) for s in segments)
        with open(os.path.join(text_dir, safe_name(name) + ".txt"), "w", encoding="utf-8") as fh:
            fh.write(full)
        return record

    if ext in DOCX_EXTS:
        text, err = docx_text(path)
        record["backend"] = "zipfile(document.xml)"
        if text is None:
            record["status"] = "unparseable"
            record["note"] = err
            return record
        record["segments"] = segments_from_lines(name, text)
        record["status"] = "parsed"
        with open(os.path.join(text_dir, safe_name(name) + ".txt"), "w", encoding="utf-8") as fh:
            fh.write(text)
        return record

    if ext in IMAGE_EXTS:
        record["status"] = "needs_review"
        record["note"] = "raster image; requires OCR tool before any text claim"
        return record

    # These container formats require a dedicated extractor.  Treat them as an
    # explicit source with an honest parser failure rather than decoding ZIP or
    # legacy binary bytes as if they were manuscript text.
    if ext in {".doc", ".xls", ".xlsx", ".ods", ".ppt", ".pptx"}:
        record["status"] = "unparseable"
        record["note"] = "office container format requires a dedicated parser"
        return record

    text, err = read_text_file(path)
    if text is None:
        record["status"] = "unparseable"
        record["note"] = err
        return record
    if ext in {".html", ".htm"}:
        visible, html_err = html_visible_text(text)
        if visible is None:
            record["backend"] = "html.parser"
            record["status"] = "unparseable"
            record["note"] = html_err
            return record
        text = visible
        record["backend"] = "html.parser"
        record["segments"] = segments_from_lines(name, text)
        record["status"] = "parsed"
        with open(os.path.join(text_dir, safe_name(name) + ".txt"), "w", encoding="utf-8") as fh:
            fh.write(text)
        return record
    if ext not in TEXT_EXTS:
        printable = sum(1 for ch in text[:2000] if ch.isprintable() or ch in "\n\t")
        if text and printable / max(len(text[:2000]), 1) < 0.8:
            record["status"] = "unparseable"
            record["note"] = "binary or unknown encoding"
            return record
    record["backend"] = "text"
    if ext in {".csv", ".tsv"}:
        try:
            record["segments"] = segments_from_rows(name, text)
        except ValueError as exc:
            record["status"] = "unparseable"
            record["note"] = str(exc)
            return record
    else:
        record["segments"] = segments_from_lines(name, text)
    record["status"] = "parsed"
    with open(os.path.join(text_dir, safe_name(name) + ".txt"), "w", encoding="utf-8") as fh:
        fh.write(text)
    return record


def extract_case_id(case: dict):
    for key in ("case_id", "caseId", "id", "case", "case_name"):
        value = case.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, dict):
            for sub in ("id", "case_id", "name"):
                if isinstance(value.get(sub), str):
                    return value[sub].strip()
    return None


def valid_runtime_case_id(value):
    """Return a real runtime identity, rejecting template placeholders."""
    if not isinstance(value, str):
        return None
    candidate = value.strip()
    if not candidate:
        return None
    lowered = candidate.lower()
    if candidate.upper().startswith("EXAMPLE-") or lowered in {
        "tbd", "todo", "runtime-assigned", "runtime_assigned", "unknown",
    }:
        return None
    return candidate


def contract_default(spec):
    """Scaffold value for a contract field, inferred from its spec text."""
    text = json.dumps(spec, ensure_ascii=False).lower() if not isinstance(spec, str) else spec.lower()
    if any(tok in text for tok in ("list", "array", "findings", "items")):
        return []
    if any(tok in text for tok in ("dict", "object", "mapping")):
        return {}
    if "bool" in text:
        return False
    if any(tok in text for tok in ("int", "number", "score", "count")):
        return 0
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--force", action="store_true", help="overwrite an existing result.json")
    args = ap.parse_args()

    out_dir = os.path.abspath(args.out_dir)
    case_path = os.path.abspath(args.case)
    case_dir = os.path.dirname(case_path) or "."
    text_dir = os.path.join(out_dir, "work", "text")
    os.makedirs(text_dir, exist_ok=True)

    ledger = {
        "schema": "citation-fact-verification/evidence-ledger@1",
        "generated_at": now(),
        "case_path": case_path,
        "case_id": None,
        "contract_location": None,
        "contract_fields": {},
        "sources": [],
        "uncertainties": [],
        "counts": {},
    }

    case_error = None
    case = {}
    try:
        case = load_json(case_path)
    except Exception as exc:  # noqa: BLE001
        case_error = "case.json unreadable: %s" % exc

    if case_error:
        ledger["uncertainties"].append({
            "kind": "case_unreadable",
            "detail": case_error,
            "recovery": "Fix or re-fetch the runtime case file; do not fabricate a case_id.",
        })
    else:
        raw_case_id = extract_case_id(case)
        ledger["case_id"] = valid_runtime_case_id(raw_case_id)
        if raw_case_id and ledger["case_id"] is None:
            ledger["uncertainties"].append({
                "kind": "placeholder_case_id",
                "detail": "Runtime case identity is a template placeholder: %s" % raw_case_id,
                "recovery": "Use the case_id supplied by the platform before finalising result.json.",
            })
        contract, location = find_contract(case)
        ledger["contract_fields"] = contract
        ledger["contract_location"] = location
        if not contract:
            ledger["uncertainties"].append({
                "kind": "contract_not_found",
                "detail": "No output_contract found in the case file.",
                "recovery": "Read task.md for required fields and list them explicitly in result.json.",
            })
        refs = collect_material_refs(case, case_dir)
        for ref in refs:
            ledger["sources"].append(parse_material(os.path.basename(ref), ref, text_dir))

    parsed = [s for s in ledger["sources"] if s["status"] == "parsed"]
    ledger["counts"] = {
        "sources": len(ledger["sources"]),
        "parsed": len(parsed),
        "segments": sum(len(s["segments"]) for s in ledger["sources"]),
    }

    # ---- material-form classification ----------------------------------------
    # A parser status alone does not say whether an abstract was supplied in
    # place of the full paper.  Classify each source from the bytes that were
    # actually read, honour an explicit case declaration, and expose the result
    # so the final gate can require a declarative degradation instead of a
    # confident review of material that was never available.
    declared_modes = declared_material_modes(case)
    for source in ledger["sources"]:
        full_text = ""
        text_path = os.path.join(text_dir, safe_name(source["file"]) + ".txt")
        if os.path.exists(text_path):
            try:
                with open(text_path, "r", encoding="utf-8", errors="replace") as fh:
                    full_text = fh.read()
            except OSError:
                full_text = ""
        source["material_mode"] = classify_material_mode(source, full_text, declared_modes)
    ledger["material_modes"] = sorted({s["material_mode"] for s in ledger["sources"]})
    ledger["material_mode"] = choose_ledger_mode(
        [s["material_mode"] for s in ledger["sources"]])
    ledger["declared_material_modes"] = declared_modes
    unavailable_by_mode = {
        "missing": ["fact_verification", "citation_support", "source_reliability",
                    "evidence_location", "methods_statistics", "reasoning_chain", "academic_norms"],
        "unparseable": ["fact_verification", "citation_support", "source_reliability",
                        "evidence_location", "methods_statistics", "reasoning_chain", "academic_norms"],
        "scanned_no_text_layer": ["fact_verification", "citation_support", "source_reliability",
                                  "evidence_location", "methods_statistics", "reasoning_chain", "academic_norms"],
        "image_only": ["fact_verification", "citation_support", "source_reliability",
                       "evidence_location", "methods_statistics", "reasoning_chain", "academic_norms"],
        "partial_text_layer": ["methods_statistics"],
        "abstract_only": ["methods_statistics", "reasoning_chain", "academic_norms"],
        # A mixed case is degraded (at least one source is unreadable), but its
        # facet availability is per-source rather than global: the full-text
        # source can still support fact/citation/statistics checks, so no facet
        # is globally unavailable. validate_material_mode.py enforces the
        # per-source rules via each finding's resolved locator.
        "mixed": [],
        "full_text": [],
    }
    ledger["degradation"] = {
        "mode": ledger["material_mode"],
        "degraded": ledger["material_mode"] in DEGRADED_MATERIAL_MODES,
        "affected_sources": [s["file"] for s in ledger["sources"]
                             if s["material_mode"] in DEGRADED_MATERIAL_MODES],
        "unavailable_facets": unavailable_by_mode.get(ledger["material_mode"], []),
        "required_result_status": ("needs_review"
                                   if ledger["material_mode"] in DEGRADED_MATERIAL_MODES
                                   else None),
        "rule": ("Findings may only cite text actually present in the ledger. "
                 "Facets marked unavailable must be not_run/not_applicable; "
                 "no quote may be invented for an unreadable source."),
    }

    recovery_by_status = {
        "missing": "Locate or re-export the referenced material; do not substitute another file.",
        "needs_review": "Run an OCR/text-extraction tool if available, else record page-level needs_review.",
        "unparseable": "Try another parser backend; if none works, mark dependent findings needs_review.",
        "unparsed": "Re-run extraction; if it fails, mark dependent findings needs_review.",
    }
    for source in ledger["sources"]:
        if source["status"] != "parsed":
            ledger["uncertainties"].append({
                "kind": "material_%s" % source["status"],
                "detail": "%s: %s" % (source["file"], source["note"]),
                "recovery": recovery_by_status.get(source["status"], "Keep dependent findings at needs_review."),
            })
        if source["material_mode"] in DEGRADED_MATERIAL_MODES:
            ledger["uncertainties"].append({
                "kind": "material_mode_degraded",
                "detail": ("%s classified as %s; unavailable facets: %s"
                           % (source["file"], source["material_mode"],
                              ", ".join(unavailable_by_mode.get(source["material_mode"], [])))),
                "recovery": (
                    "Obtain the full text (or an OCR/text layer) and rerun the ledger. "
                    "Until then restrict the report to locators that exist and mark the "
                    "unavailable facets not_run/not_applicable."
                ),
            })
    if ledger["degradation"]["degraded"] and ledger["material_mode"] not in {
        s["material_mode"] for s in ledger["sources"]
    }:
        ledger["uncertainties"].append({
            "kind": "material_mode_degraded",
            "detail": "Case-level material mode is %s (mixed source forms)." % ledger["material_mode"],
            "recovery": "Review each source form separately; keep unavailable facets not_run.",
        })


    # A fresh scaffold is intentionally incomplete, but it must still be a
    # valid partial result.  The validator requires every needs_review result
    # to state what remains unresolved and how to resume.  Parsed input does
    # not create a source-level uncertainty, so record the pending judgement
    # pass explicitly instead of emitting an invalid empty list.
    if not ledger["uncertainties"]:
        ledger["uncertainties"].append({
            "kind": "review_pending",
            "detail": "Evidence was indexed, but no claim support or category judgement has been completed.",
            "recovery": "Read claim_inventory.json, inspect the supplied material, reconcile every claim, and rerun all validators.",
        })

    with open(os.path.join(out_dir, "evidence_ledger.json"), "w", encoding="utf-8") as fh:
        json.dump(ledger, fh, ensure_ascii=False, indent=2)

    # ---- result.json scaffold -------------------------------------------------
    result_path = os.path.join(out_dir, "result.json")
    scaffold = {}
    for field, spec in ledger["contract_fields"].items():
        scaffold[field] = contract_default(spec)

    six = ["fact_verification", "citation_support", "source_reliability",
           "evidence_location", "methods_statistics", "reasoning_chain", "academic_norms"]
    scaffold.update({
        "case_id": ledger["case_id"],
        "status": "needs_review",
        "material_mode": ledger["material_mode"],
        "material_modes": ledger["material_modes"],
        "degradation": ledger["degradation"],
        "findings": scaffold.get("findings", []),
        "evidence_ledger": [{"locator": s["locator"], "excerpt": s["excerpt"], "file": src["file"]}
                            for src in ledger["sources"] for s in src["segments"] if s["excerpt"]][:400],
        "sources_checked": [{"file": s["file"], "status": s["status"], "type": s["type"],
                             "material_mode": s["material_mode"],
                             "version": None, "reliability": "needs_review"} for s in ledger["sources"]],
        "category_summary": {cat: "not_run" for cat in six},
        "uncertainties": ledger["uncertainties"],
        "change_log": [{"at": now(), "action": "built evidence ledger and scaffold",
                        "sources": len(ledger["sources"]), "segments": ledger["counts"]["segments"],
                        "material_mode": ledger["material_mode"]}],
        "limits": ("Scaffold only: no finding has been judged yet. "
                   "The auditing agent must inspect the ledger text and fill findings. "
                   "Material mode: %s. Unavailable facets: %s."
                   % (ledger["material_mode"],
                      ", ".join(ledger["degradation"]["unavailable_facets"]) or "none")),
    })

    if os.path.exists(result_path) and not args.force:
        alt = os.path.join(out_dir, "result.scaffold.json")
        with open(alt, "w", encoding="utf-8") as fh:
            json.dump(scaffold, fh, ensure_ascii=False, indent=2)
        print("existing result.json kept; scaffold written to %s" % alt)
    else:
        with open(result_path, "w", encoding="utf-8") as fh:
            json.dump(scaffold, fh, ensure_ascii=False, indent=2)
        print("scaffold written to %s" % result_path)

    print("ledger: %s" % os.path.join(out_dir, "evidence_ledger.json"))
    print("sources=%d parsed=%d segments=%d" % (
        ledger["counts"]["sources"], ledger["counts"]["parsed"], ledger["counts"]["segments"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
