"""Record enrichment: derived numbers are COMPUTED BY CODE and written into the
record, never free-typed by a model. So any prose that cites a derived value is
grounded by construction, and the improver's skeptic passes it because the number
really is in the record — "модель предлагает, код располагает".
"""
from __future__ import annotations

import re
from typing import Dict

_DIM = re.compile(r"(\d+)\s*[x×х*]\s*(\d+)\s*[x×х*]\s*(\d+)")


def _block_dims_m(specs: Dict[str, str]):
    """Find LxWxH in mm anywhere in specs; return (a,b,c) in metres or None."""
    for v in specs.values():
        m = _DIM.search(str(v))
        if m:
            return tuple(int(x) / 1000.0 for x in m.groups())
    return None


def enrich_record(rec: dict) -> dict:
    """Return a copy with code-computed derived unit fields added."""
    rec = dict(rec)
    units = dict(rec.get("units", {}))
    specs = rec.get("specs", {})

    dims = _block_dims_m(specs)
    if dims and rec.get("category") == "gazoblok":
        a, b, c = dims
        block_m3 = round(a * b * c, 6)
        if block_m3 > 0:
            units.setdefault("m3_per_block", block_m3)
            units.setdefault("pieces_per_m3", round(1.0 / block_m3, 1))
        # store dimensions in metres and the ложковая-face area, so prose that
        # does metric arithmetic (0.625 × 0.25 = 0.15625 m²) is grounded by code.
        units.setdefault("length_m", round(a, 4))
        units.setdefault("height_m", round(b, 4))
        units.setdefault("thickness_m", round(c, 4))
        units.setdefault("face_area_m2", round(a * b, 5))
        # pallet consistency: if pieces known, derive pallet m3
        if units.get("per_pallet_pieces") and not units.get("per_pallet_m3"):
            units["per_pallet_m3"] = round(units["per_pallet_pieces"] * block_m3, 3)

    rec["units"] = units
    return rec
