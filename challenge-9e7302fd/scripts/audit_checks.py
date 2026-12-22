#!/usr/bin/env python3
"""Compute deterministic, source-located arithmetic candidates from extraction.json.

Usage:
  python3 audit_checks.py --extraction /app/output/extraction.json \
      [--out /app/output/audit.json]

This helper performs mechanical checks only:
  * per-file extraction overview (warnings, OCR pages, unreadable pages);
  * every explicit `a/b` fraction is recomputed as a decimal and percentage;
  * every explicit `estimate [lower, upper]` interval is checked for ordering
    and whether the estimate lies inside the displayed bounds;
  * XLSX formulas supported by the small safe evaluator are recomputed from
    referenced cell values and compared with the cached value.

Results are review candidates, not findings.  The reviewer decides whether a
candidate matters, what it means, and whether source context explains it.  A
check that is absent or marked not_evaluated means only that this helper did
not compute it; it does not mean the source is correct or incorrect.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, localcontext, ROUND_HALF_UP
from pathlib import Path

MINUS = "\u2212\u2013\u2014"
FRACTION_RE = re.compile(
    r"(?<![\d./])(?P<num>[+\-]?\d+(?:\.\d+)?)\s*/\s*(?P<den>[+\-]?\d+(?:\.\d+)?)(?![\d/]|\.\d)"
)
NUM = r"[+\-\u2212\u2013\u2014]?\d+(?:\.\d+)?"
INTERVAL_RE = re.compile(
    r"(?P<est>" + NUM + r")\s*(?P<pct>%?)\s*(?:\([^)]*\))?\s*"
    r"\[\s*(?P<lo>" + NUM + r")\s*[,，;]\s*(?P<hi>" + NUM + r")\s*\]"
)


def _norm_num_text(value):
    text = str(value or "").strip()
    for ch in MINUS:
        text = text.replace(ch, "-")
    return text.replace("\u00a0", " ").strip()


def _decimal(value):
    try:
        return Decimal(_norm_num_text(value).replace(",", ""))
    except (InvalidOperation, ValueError):
        return None


def _finite_float(value):
    if value is None:
        return None
    return float(value)


def _ratio_checks(files):
    out = []
    for rec in files:
        path = rec.get("path", "")
        lines = rec.get("lines") or []
        locators = rec.get("line_locators") or []
        for idx, text in enumerate(lines, 1):
            if not isinstance(text, str):
                continue
            for m in FRACTION_RE.finditer(text):
                num = _decimal(m.group("num"))
                den = _decimal(m.group("den"))
                locator = locators[idx - 1] if idx - 1 < len(locators) else "line %d" % idx
                item = {
                    "source_file": path,
                    "location": "%s %s" % (path, locator) if path else locator,
                    "line_number": idx,
                    "source_excerpt": text,
                    "numerator": str(num) if num is not None else m.group("num"),
                    "denominator": str(den) if den is not None else m.group("den"),
                }
                if den is None or den == 0:
                    item.update(status="division_by_zero", formula="%s/%s" % (m.group("num"), m.group("den")),
                                value=None, percent=None)
                else:
                    with localcontext() as ctx:
                        ctx.prec = 28
                        value = num / den
                        percent = value * Decimal(100)
                    rounded_value = value.quantize(Decimal("0.0000000001"))
                    rounded_percent = percent.quantize(Decimal("0.000001"))
                    exact_decimal = True
                    test = abs(den)
                    while test % 2 == 0:
                        test //= 2
                    while test % 5 == 0:
                        test //= 5
                    if test != 1:
                        exact_decimal = False
                    item.update(
                        status="computed",
                        formula="%s/%s = %s = %s%%" % (
                            m.group("num"), m.group("den"),
                            format(rounded_value.normalize(), "f"),
                            format(rounded_percent.normalize(), "f")),
                        value=_finite_float(rounded_value),
                        percent=_finite_float(rounded_percent),
                        exact_decimal=exact_decimal,
                    )
                out.append(item)
    return out


def _interval_checks(files):
    out = []
    for rec in files:
        path = rec.get("path", "")
        lines = rec.get("lines") or []
        locators = rec.get("line_locators") or []
        for idx, text in enumerate(lines, 1):
            if not isinstance(text, str):
                continue
            for m in INTERVAL_RE.finditer(text):
                est = _decimal(m.group("est"))
                lo = _decimal(m.group("lo"))
                hi = _decimal(m.group("hi"))
                locator = locators[idx - 1] if idx - 1 < len(locators) else "line %d" % idx
                item = {
                    "source_file": path,
                    "location": "%s %s" % (path, locator) if path else locator,
                    "line_number": idx,
                    "source_excerpt": text,
                    "estimate": str(est),
                    "lower": str(lo),
                    "upper": str(hi),
                    "percent_scale": bool(m.group("pct")),
                }
                if lo > hi:
                    item.update(status="bounds_inverted",
                                formula="lower %s > upper %s" % (lo, hi),
                                estimate_within_displayed_bounds=None)
                elif lo <= est <= hi:
                    item.update(status="estimate_inside_displayed_bounds",
                                formula="lower %s <= estimate %s <= upper %s" % (lo, est, hi),
                                estimate_within_displayed_bounds=True)
                else:
                    item.update(status="estimate_outside_displayed_bounds",
                                formula="not (%s <= %s <= %s)" % (lo, est, hi),
                                estimate_within_displayed_bounds=False)
                out.append(item)
    return out


class FormulaUnsupported(Exception):
    pass


def _strip_abs_ref(ref):
    return str(ref or "").replace("$", "").upper()


def _build_sheet_lookup(rec):
    sheets = {}
    for table in rec.get("tables") or []:
        if not isinstance(table, dict):
            continue
        if not isinstance(table.get("rows"), list):
            continue
        name = str(table.get("name", ""))
        cells = {}
        for row in table.get("rows") or []:
            if not isinstance(row, dict):
                continue
            for cell in row.get("cells") or []:
                if not isinstance(cell, dict):
                    continue
                ref = _strip_abs_ref(cell.get("ref"))
                if ref:
                    cells[ref] = cell.get("value", "")
        sheets[name.upper()] = cells
    return sheets


class FormulaParser:
    TOKEN_RE = re.compile(
        r"\s*(?:"
        r"(?P<range>(?:(?:'(?:[^']|'')+'|[A-Za-z_][A-Za-z0-9_ .\-]*)!)?"
        r"\$?[A-Za-z]{1,3}\$?\d+:\$?[A-Za-z]{1,3}\$?\d+)"
        r"|(?P<sheetref>(?:'(?:[^']|'')+'|[A-Za-z_][A-Za-z0-9_ .\-]*)!"
        r"\$?[A-Za-z]{1,3}\$?\d+)"
        r"|(?P<ref>\$?[A-Za-z]{1,3}\$?\d+)"
        r"|(?P<func>[A-Za-z_][A-Za-z0-9_.]*)\s*(?=\()"
        r"|(?P<number>\d+\.\d*|\.\d+|\d+)"
        r"|(?P<op>[+\-*/^(),%])"
        r")"
    )

    def __init__(self, formula, current_sheet, sheets):
        self.formula = formula
        self.current_sheet = str(current_sheet or "").upper()
        self.sheets = sheets
        self.tokens = []
        pos = 0
        while pos < len(formula):
            m = self.TOKEN_RE.match(formula, pos)
            if not m:
                if formula[pos:].strip() == "":
                    break
                raise FormulaUnsupported("unsupported syntax near %r" % formula[pos:pos + 20])
            pos = m.end()
            kind = m.lastgroup
            self.tokens.append((kind, m.group(kind)))
        self.i = 0

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else (None, None)

    def take(self):
        tok = self.peek()
        self.i += 1
        return tok

    def expect(self, value):
        kind, text = self.take()
        if text != value:
            raise FormulaUnsupported("expected %r, found %r" % (value, text))

    def parse(self):
        value = self.expr()
        if self.i != len(self.tokens):
            raise FormulaUnsupported("unexpected token %r" % (self.peek()[1],))
        return value

    def expr(self):
        value = self.term()
        while self.peek()[0] == "op" and self.peek()[1] in ("+", "-"):
            op = self.take()[1]
            rhs = self.term()
            self._require_scalar(value)
            self._require_scalar(rhs)
            value = value + rhs if op == "+" else value - rhs
        return value

    def term(self):
        value = self.power()
        while self.peek()[0] == "op" and self.peek()[1] in ("*", "/"):
            op = self.take()[1]
            rhs = self.power()
            self._require_scalar(value)
            self._require_scalar(rhs)
            if op == "/":
                if rhs == 0:
                    raise FormulaUnsupported("division by zero")
                value = value / rhs
            else:
                value = value * rhs
        return value

    def power(self):
        value = self.unary()
        if self.peek() == ("op", "^"):
            self.take()
            rhs = self.power()
            self._require_scalar(value)
            self._require_scalar(rhs)
            if value < 0 and rhs != rhs.to_integral_value():
                raise FormulaUnsupported("negative base with fractional exponent")
            value = value ** rhs
        return value

    def unary(self):
        kind, text = self.peek()
        if kind == "op" and text in ("+", "-"):
            self.take()
            val = self.unary()
            self._require_scalar(val)
            return val if text == "+" else -val
        return self.primary()

    def primary(self):
        kind, text = self.take()
        if kind == "number":
            return Decimal(text)
        if kind == "op" and text == "(":
            value = self.expr()
            self.expect(")")
            return value
        if kind == "ref":
            return self.cell_value(self.current_sheet, _strip_abs_ref(text))
        if kind == "sheetref":
            sheet, ref = self._split_sheet_ref(text)
            return self.cell_value(sheet, _strip_abs_ref(ref))
        if kind == "range":
            return self.range_values(text)
        if kind == "func":
            name = text.upper()
            if name.startswith("_XLFN."):
                name = name[6:]
            if name.startswith("_XLWS."):
                name = name[6:]
            self.expect("(")
            args = []
            if self.peek()[1] != ")":
                while True:
                    args.append(self.expr())
                    if self.peek() == ("op", ","):
                        self.take()
                        continue
                    break
            self.expect(")")
            return self.call(name, args)
        raise FormulaUnsupported("unexpected token %r" % (text,))

    @staticmethod
    def _require_scalar(value):
        if not isinstance(value, Decimal):
            raise FormulaUnsupported("range used where a scalar is required")

    def _split_sheet_ref(self, token):
        sheet, ref = token.rsplit("!", 1)
        if sheet.startswith("'") and sheet.endswith("'"):
            sheet = sheet[1:-1].replace("''", "'")
        return sheet.upper(), ref

    def range_values(self, token):
        # Range tokens may be on the current sheet or prefixed by sheet!.
        if "!" in token:
            sheet, refs = token.rsplit("!", 1)
            if sheet.startswith("'") and sheet.endswith("'"):
                sheet = sheet[1:-1].replace("''", "'")
        else:
            sheet, refs = self.current_sheet, token
        a, b = refs.split(":", 1)
        ma = re.match(r"\$?([A-Za-z]{1,3})\$?(\d+)$", a)
        mb = re.match(r"\$?([A-Za-z]{1,3})\$?(\d+)$", b)
        if not ma or not mb:
            raise FormulaUnsupported("invalid range %r" % token)

        def col_idx(letters):
            n = 0
            for ch in letters.upper():
                n = n * 26 + (ord(ch) - 64)
            return n

        def col_letter(n):
            out = ""
            while n > 0:
                n, rem = divmod(n - 1, 26)
                out = chr(65 + rem) + out
            return out

        c1, r1 = col_idx(ma.group(1)), int(ma.group(2))
        c2, r2 = col_idx(mb.group(1)), int(mb.group(2))
        if c1 > c2:
            c1, c2 = c2, c1
        if r1 > r2:
            r1, r2 = r2, r1
        if (c2 - c1 + 1) * (r2 - r1 + 1) > 10000:
            raise FormulaUnsupported("range too large to evaluate")
        values = []
        for r in range(r1, r2 + 1):
            for c in range(c1, c2 + 1):
                values.append(self.cell_value(sheet.upper(), "%s%d" % (col_letter(c), r)))
        return values

    def cell_value(self, sheet, ref):
        cells = self.sheets.get(sheet.upper())
        if cells is None:
            raise FormulaUnsupported("sheet %r not found" % sheet)
        if ref not in cells:
            # Blank cells evaluate as zero in arithmetic, but state it.
            return Decimal(0)
        raw = cells[ref]
        if raw is None:
            return Decimal(0)
        text = _norm_num_text(raw)
        if text == "":
            return Decimal(0)
        if text.upper() == "TRUE":
            return Decimal(1)
        if text.upper() == "FALSE":
            return Decimal(0)
        val = _decimal(text)
        if val is None:
            raise FormulaUnsupported("referenced cell %s!%s has non-numeric cached value %r" % (sheet, ref, raw))
        return val

    @staticmethod
    def _flatten(values, allow_scalar=True):
        flat = []
        for value in values:
            if isinstance(value, list):
                flat.extend(value)
            else:
                flat.append(value)
        return flat

    def call(self, name, args):
        if name == "SUM":
            return sum(self._flatten(args), Decimal(0))
        if name == "AVERAGE":
            vals = self._flatten(args)
            if not vals:
                raise FormulaUnsupported("AVERAGE with no values")
            return sum(vals, Decimal(0)) / Decimal(len(vals))
        if name == "MIN":
            vals = self._flatten(args)
            if not vals:
                raise FormulaUnsupported("MIN with no values")
            return min(vals)
        if name == "MAX":
            vals = self._flatten(args)
            if not vals:
                raise FormulaUnsupported("MAX with no values")
            return max(vals)
        if name == "ABS":
            if len(args) != 1:
                raise FormulaUnsupported("ABS expects one argument")
            self._require_scalar(args[0])
            return abs(args[0])
        if name == "ROUND":
            if len(args) not in (1, 2):
                raise FormulaUnsupported("ROUND expects one or two arguments")
            self._require_scalar(args[0])
            digits = 0
            if len(args) == 2:
                self._require_scalar(args[1])
                digits = int(args[1])
            quant = Decimal(1).scaleb(-digits)
            return args[0].quantize(quant, rounding=ROUND_HALF_UP)
        if name == "POWER":
            if len(args) != 2:
                raise FormulaUnsupported("POWER expects two arguments")
            self._require_scalar(args[0])
            self._require_scalar(args[1])
            if args[0] < 0 and args[1] != args[1].to_integral_value():
                raise FormulaUnsupported("negative base with fractional exponent")
            return args[0] ** args[1]
        raise FormulaUnsupported("unsupported function %s" % name)


def _format_decimal(value):
    if value is None:
        return None
    normalized = value.normalize()
    text = format(normalized, "f")
    return text


def _formula_checks(files):
    out = []
    for rec in files:
        formulas = rec.get("formulas")
        if not isinstance(formulas, list):
            continue
        sheets = _build_sheet_lookup(rec)
        path = rec.get("path", "")
        for entry in formulas:
            if not isinstance(entry, dict):
                continue
            sheet = entry.get("sheet", "")
            cell = entry.get("cell", "")
            formula = entry.get("formula") or ""
            cached_raw = entry.get("cached_value")
            item = {
                "source_file": path,
                "location": "sheet %s cell %s" % (sheet, cell),
                "sheet": sheet,
                "cell": cell,
                "formula": formula,
                "cached_value": cached_raw,
            }
            if not formula.startswith("="):
                item.update(status="not_evaluated", reason="formula does not start with =",
                            evaluated_value=None, evaluated_display=None, delta=None)
                out.append(item)
                continue
            body = formula[1:].strip()
            try:
                with localcontext() as ctx:
                    ctx.prec = 28
                    parser = FormulaParser(body, sheet, sheets)
                    evaluated = parser.parse()
                item["evaluated_value"] = _format_decimal(evaluated)
                item["evaluated_display"] = format(evaluated.normalize(), "f")
                cached = _decimal(cached_raw)
                if cached_raw is None or str(cached_raw).strip() == "":
                    item.update(status="no_cached_value",
                                reason="formula present but stored cached value is empty; compare with a recalculation in the spreadsheet application",
                                cached_number=None, delta=None)
                elif cached is None:
                    item.update(status="cached_not_numeric",
                                reason="stored cached value %r is not numeric" % (cached_raw,),
                                cached_number=None, delta=None)
                else:
                    delta = evaluated - cached
                    tolerance = max(Decimal("0.000000001"), abs(cached) * Decimal("0.000000001"))
                    item.update(
                        cached_number=_format_decimal(cached),
                        delta=_format_decimal(delta),
                        tolerance=_format_decimal(tolerance),
                        status="consistent" if abs(delta) <= tolerance else "mismatch",
                    )
            except FormulaUnsupported as exc:
                item.update(status="not_evaluated", reason=str(exc),
                            evaluated_value=None, evaluated_display=None, delta=None)
            except Exception as exc:
                item.update(status="not_evaluated", reason="%s: %s" % (type(exc).__name__, exc),
                            evaluated_value=None, evaluated_display=None, delta=None)
            out.append(item)
    return out


def _file_overview(files):
    overview = []
    for rec in files:
        lines = rec.get("lines") or []
        overview.append({
            "path": rec.get("path"),
            "kind": rec.get("kind"),
            "method": rec.get("method"),
            "encoding": rec.get("encoding"),
            "text_present": rec.get("text_present"),
            "line_count": len(lines),
            "table_row_count": len(rec.get("tables") or []),
            "formula_count": len(rec.get("formulas") or []),
            "ocr_used": bool(rec.get("ocr_used")),
            "ocr_pages": rec.get("ocr_pages") or [],
            "pages_without_text": rec.get("pages_without_text") or [],
            "truncated": bool(rec.get("truncated")),
            "warnings": rec.get("warnings") or [],
            "error": rec.get("error"),
        })
    return overview


def build_audit(extraction):
    files = extraction.get("files") if isinstance(extraction, dict) else None
    if not isinstance(files, list):
        files = []
    overview = _file_overview(files)
    ratios = _ratio_checks(files)
    intervals = _interval_checks(files)
    formulas = _formula_checks(files)
    formula_counts = {}
    for item in formulas:
        formula_counts[item["status"]] = formula_counts.get(item["status"], 0) + 1
    return {
        "schema": "audit-checks-v1",
        "generated_by": "audit_checks.py",
        "note": (
            "Deterministic arithmetic and extraction diagnostics only. "
            "These are review candidates for the reviewer to judge against source context, "
            "not findings or verdicts. An absent or not_evaluated check does not mean the source is correct."
        ),
        "extraction_summary": {
            "file_count": len(files),
            "files_with_text": sum(1 for r in files if r.get("text_present")),
            "files_with_warnings": sum(1 for r in files if r.get("warnings")),
            "files_with_error": sum(1 for r in files if r.get("error")),
            "ocr_files": [r.get("path") for r in files if r.get("ocr_used")],
            "pages_without_text_total": sum(len(r.get("pages_without_text") or []) for r in files),
            "ratio_candidates": len(ratios),
            "interval_candidates": len(intervals),
            "formula_candidates": len(formulas),
            "formula_status_counts": formula_counts,
        },
        "files": overview,
        "ratio_candidates": ratios,
        "interval_candidates": intervals,
        "formula_checks": formulas,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--extraction", required=True, help="extraction.json path")
    parser.add_argument("--out", help="optional output audit.json path")
    args = parser.parse_args(argv)
    try:
        with open(args.extraction, "r", encoding="utf-8") as fh:
            extraction = json.load(fh)
    except Exception as exc:
        print("ERROR: cannot read extraction JSON: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return 1
    audit = build_audit(extraction)
    text = json.dumps(audit, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = out_path.with_suffix(out_path.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(out_path)
        summary = audit["extraction_summary"]
        print("Wrote %s: %d files, %d ratio candidates, %d interval candidates, %d formula candidates" % (
            out_path, summary["file_count"], summary["ratio_candidates"],
            summary["interval_candidates"], summary["formula_candidates"]))
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
