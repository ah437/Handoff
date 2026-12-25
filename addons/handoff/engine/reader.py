"""Reads CSV and Excel files the way customers really send them.

Handles old Windows encodings, semicolons, title rows above the header, blank rows and
a total row at the bottom. Values stay as text, and every row keeps its original number.
"""
import csv
import datetime
import io
import re
import zipfile
from dataclasses import dataclass, field

MAX_ROWS = 50_000


class ReadError(ValueError):
    pass


@dataclass
class Table:
    headers: list
    rows: list                      # [(row number in the file, {header: text})]
    notes: list = field(default_factory=list)
    total_rows: list = field(default_factory=list)

    def column(self, header):
        return [values[header] for _, values in self.rows]


def _text(value):
    if value is None:
        return ""
    if isinstance(value, datetime.datetime):
        return value.date().isoformat()
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).replace("\u00a0", " ").replace("\u202f", " ").strip()


def _csv_rows(raw, notes):
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
        notes.append("Saved in an older Windows format. Accents were converted.")
    sample = [line for line in text.splitlines()[:30] if line.strip()]
    if not sample:
        raise ReadError("This file is empty.")
    # The right delimiter splits most lines into the same number of cells.
    def steadiness(d):
        counts = [len(r) for r in csv.reader(sample, delimiter=d)]
        common = max(set(counts), key=counts.count)
        return (common > 1) * counts.count(common), common
    delimiter = max(",;\t|", key=steadiness)
    if delimiter != ",":
        notes.append({";": "Columns are split by semicolons.", "\t": "Columns are split by tabs.", "|": "Columns are split by bars."}[delimiter])
    return [[_text(c) for c in row] for row in csv.reader(io.StringIO(text), delimiter=delimiter)]


def _excel_rows(raw, notes):
    from openpyxl import load_workbook
    try:
        book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, ValueError, OSError):
        raise ReadError("This Excel file couldn't be opened. Save it again as .xlsx and retry.")
    sheets = [s for s in book.worksheets if s.sheet_state == "visible"]
    if len(sheets) > 1:
        notes.append(f"Only the first sheet, '{sheets[0].title}', was read. The file has {len(sheets)}.")
    rows = []
    for row in sheets[0].iter_rows(values_only=True):
        rows.append([_text(c) for c in row])
        if len(rows) > MAX_ROWS + 50:
            break
    return rows


def _header_index(rows):
    """The header is the first row that is about as wide as the data under it and has no numbers or dates."""
    width = max(sum(bool(c) for c in r) for r in rows[:40])
    for i, row in enumerate(rows[:20]):
        filled = [c for c in row if c]
        if len(filled) >= max(2, width * 0.7) and not any(re.fullmatch(r"[\d.,/$ -]+", c) for c in filled):
            return i
    raise ReadError("Couldn't find a row with column names.")


def read(name, raw):
    notes = []
    if name.lower().endswith((".xlsx", ".xlsm")):
        rows = _excel_rows(raw, notes)
    elif name.lower().endswith((".csv", ".txt", ".tsv")):
        rows = _csv_rows(raw, notes)
    else:
        raise ReadError("Use a .csv or .xlsx file.")
    if not any(any(r) for r in rows):
        raise ReadError("This file is empty.")
    top = _header_index(rows)
    if top:
        notes.append(f"Skipped {top} row{'s' if top > 1 else ''} above the column names.")
    headers, seen = [], {}
    for i, h in enumerate(rows[top]):
        h = re.sub(r"\s+", " ", h) or f"Column {i + 1}"
        seen[h] = seen.get(h, 0) + 1
        headers.append(h if seen[h] == 1 else f"{h} ({seen[h]})")
    body, blank = [], 0
    for number, row in enumerate(rows[top + 1:], top + 2):
        row = (row + [""] * len(headers))[:len(headers)]
        if any(row):
            body.append((number, dict(zip(headers, row))))
        else:
            blank += 1
    if len(body) > MAX_ROWS:
        raise ReadError(f"This file has more than {MAX_ROWS:,} rows. Split it first.")
    # A total row says so, near the end.
    totals = []
    while body and any(re.match(r"(grand )?total\b", c, re.I) for c in body[-1][1].values()):
        totals.insert(0, body.pop())
    if totals:
        notes.append("Left out the total row at the bottom.")
    if blank:
        notes.append(f"Skipped {blank} blank row{'s' if blank > 1 else ''}.")
    if not body:
        raise ReadError("This file has column names but no rows.")
    # Drop columns that have no name and no values.
    keep = [h for h in headers if not re.fullmatch(r"Column \d+", h) or any(v[h] for _, v in body)]
    return Table(keep, [(n, {h: v[h] for h in keep}) for n, v in body], notes, totals)
