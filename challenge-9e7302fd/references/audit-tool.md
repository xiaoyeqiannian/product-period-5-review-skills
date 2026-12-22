# Deterministic audit helper (`scripts/audit_checks.py`)

`audit_checks.py` reads `extraction.json` (it does not open `/input` itself)
and writes a JSON evidence file. It is a reproducible calculator and
extraction-diagnostic surface, not an automatic reviewer.

## Command

```bash
python3 scripts/audit_checks.py --extraction /app/output/extraction.json \
    --out /app/output/audit.json
```

Without `--out`, the JSON is printed to stdout. Exit code 0 means the audit
file was produced; invalid input JSON exits 1.

## What it contains

- `extraction_summary` and `files`: per-file `method`, `text_present`,
  `line_count`, `table_row_count`, `formula_count`, `ocr_used`, `ocr_pages`,
  `pages_without_text`, `truncated`, `warnings`, and `error`. Use this as an
  index into `extraction.json`; the full lines remain there.
- `ratio_candidates`: every explicit numeric `a/b` on an extracted line,
  recomputed as decimal and percentage with the source locator and full line
  excerpt. A zero denominator is reported as `division_by_zero`.
- `interval_candidates`: every explicit `estimate [lower, upper]` display.
  The helper checks `lower <= upper` and whether the displayed estimate lies
  inside the displayed bounds. It does not know whether the interval is a CI,
  credible interval, reference range, or something else; read the source.
- `formula_checks`: for XLSX formula cells recorded by the extractor, a safe
  evaluator recomputes the formula from the referenced cells' stored values
  and compares it with the cell's cached value. Supported syntax: numbers,
  cell and cross-sheet references, ranges inside functions, `+ - * / ^`,
  parentheses, and `SUM`, `AVERAGE`, `MIN`, `MAX`, `ABS`, `ROUND`, `POWER`.
  Status values:
  - `consistent`: recomputed value matches cached value within tolerance;
  - `mismatch`: recomputed value differs from cached value;
  - `no_cached_value`: formula exists but no cached value is stored;
  - `cached_not_numeric`: cached value cannot be compared numerically;
  - `not_evaluated`: unsupported syntax/function or non-numeric referenced
    cell; `reason` explains why.

## How to use it

Treat every item as a review candidate. Confirm the excerpt in the original
extraction, decide whether the check is material to the manuscript's claim,
and put the operands, formula, result, tolerance, and source locator into the
finding's `verification` when relevant. A candidate marked `mismatch` may be a
stale spreadsheet cache or an extraction limitation; a formula marked
`not_evaluated` means the helper could not compute it, not that the source is
wrong. The absence of a candidate means only that the pattern did not appear.

This keeps the model responsible for scientific judgment: the helper exposes
arithmetic and extraction facts, and the reviewer decides what they mean.
