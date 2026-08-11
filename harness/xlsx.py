"""Minimal, dependency-free reader for the one thing we need from .xlsx:
a stream of rows as lists of string cell values.

Why not openpyxl: the RU network truncates PyPI responses, so we keep the whole
harness stdlib-only. An .xlsx is a zip of XML; we stream both the shared-string
table and the sheet with ElementTree.iterparse so a 20 MB sheet never lands in
memory whole.
"""
from __future__ import annotations

import zipfile
from typing import Iterator, List
from xml.etree import ElementTree as ET

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _col_index(ref: str) -> int:
    """'A1' -> 0, 'B7' -> 1, 'AA3' -> 26. Column letters are base-26 (A=1)."""
    letters = "".join(ch for ch in ref if ch.isalpha())
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch.upper()) - ord("A") + 1)
    return n - 1


def _load_shared_strings(zf: zipfile.ZipFile) -> List[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    strings: List[str] = []
    with zf.open("xl/sharedStrings.xml") as fh:
        # Each <si> may hold a single <t> or several <r><t> runs; concatenate runs.
        buf: List[str] = []
        for event, elem in ET.iterparse(fh, events=("start", "end")):
            tag = elem.tag
            if event == "end" and tag == f"{_NS}si":
                strings.append("".join(buf))
                buf = []
                elem.clear()
            elif event == "end" and tag == f"{_NS}t":
                buf.append(elem.text or "")
    return strings


def read_rows(path: str, sheet: str = "xl/worksheets/sheet1.xml") -> Iterator[List[str]]:
    """Yield each row as a list of string cell values, gaps filled with ''.

    Inline strings (t="inlineStr") and shared strings (t="s") both resolve to
    text; everything else is passed through as its raw <v> text.
    """
    with zipfile.ZipFile(path) as zf:
        shared = _load_shared_strings(zf)
        with zf.open(sheet) as fh:
            row_cells: List[str] = []
            cur_col = -1
            cell_type = None
            cell_val_parts: List[str] = []
            for event, elem in ET.iterparse(fh, events=("start", "end")):
                tag = elem.tag
                if event == "start" and tag == f"{_NS}row":
                    row_cells = []
                    cur_col = -1
                elif event == "start" and tag == f"{_NS}c":
                    ref = elem.get("r", "")
                    cur_col = _col_index(ref) if ref else cur_col + 1
                    cell_type = elem.get("t")
                    cell_val_parts = []
                elif event == "end" and tag == f"{_NS}v":
                    cell_val_parts.append(elem.text or "")
                elif event == "end" and tag == f"{_NS}t" and cell_type == "inlineStr":
                    cell_val_parts.append(elem.text or "")
                elif event == "end" and tag == f"{_NS}c":
                    raw = "".join(cell_val_parts)
                    if cell_type == "s":
                        try:
                            value = shared[int(raw)]
                        except (ValueError, IndexError):
                            value = ""
                    else:
                        value = raw
                    while len(row_cells) < cur_col:
                        row_cells.append("")
                    row_cells.append(value)
                    elem.clear()
                elif event == "end" and tag == f"{_NS}row":
                    yield row_cells
                    elem.clear()
