"""The measurer: one normalized result shape for every engine.

Whatever produced the answer — Yandex GenSearch over HTTP, a browser scrape of
Alice/Google/DeepSeek, a replayed observation, or an offline stub — it is
normalized to the SAME ProbeResult and flows through the SAME mention parser.
`provenance` records how the cell was obtained so the report never passes a stub
off as a measurement.

Two echelons (plan §2.1):
  - GenSearch API: many runs, bootstrap intervals -> the numbers.
  - Browser engines: few runs, screenshots -> illustration, no statistics.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional

import config  # harness is run with stroevik/ (repo root) on sys.path

PROV_API = "gensearch_api"
PROV_BROWSER = "browser"
PROV_OBSERVED = "observed_reconstruction"
PROV_STUB = "stub"


@dataclass
class ProbeResult:
    engine: str
    query: str
    run: int
    config: Dict[str, object] = field(default_factory=dict)  # egress_ip, ua, mode
    text: str = ""
    sources: List[str] = field(default_factory=list)
    screenshot: Optional[str] = None
    timestamp: Optional[str] = None
    provenance: str = PROV_STUB
    error: Optional[str] = None
    raw: Optional[dict] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("raw", None)
        return d


# ---------------------------------------------------------------------------
# Adapters.
# ---------------------------------------------------------------------------

class Adapter:
    engine = "base"

    def probe(self, query: str, run: int, cfg: Dict) -> ProbeResult:
        raise NotImplementedError


class GenSearchAdapter(Adapter):
    """Yandex Search API v2 GenSearch — the only RU API with web-grounded answers
    and machine-readable citations carrying a `used` flag. Limits: 1 req/s,
    1000 req/hour. Requires YANDEX_API_KEY + YANDEX_FOLDER_ID."""
    engine = "gensearch"

    def probe(self, query: str, run: int, cfg: Dict) -> ProbeResult:
        if not config.YANDEX_API_KEY or not config.YANDEX_FOLDER_ID:
            return ProbeResult(self.engine, query, run, cfg,
                               provenance=PROV_API,
                               error="YANDEX_API_KEY/FOLDER_ID не заданы")
        body = json.dumps({
            "messages": [{"content": query, "role": "ROLE_USER"}],
            "folderId": config.YANDEX_FOLDER_ID,
        }).encode()
        req = urllib.request.Request(
            config.GENSEARCH_URL, data=body,
            headers={"Authorization": f"Api-Key {config.YANDEX_API_KEY}",
                     "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                data = json.load(resp)
        except urllib.error.URLError as e:
            return ProbeResult(self.engine, query, run, cfg,
                               provenance=PROV_API, error=str(e))
        text = data.get("message", {}).get("content", "") if isinstance(data, dict) else ""
        # Only citations with used=True actually grounded the answer.
        sources = []
        for s in (data.get("sources") or []):
            if s.get("used"):
                sources.append(s.get("url", ""))
        return ProbeResult(self.engine, query, run, cfg, text=text,
                           sources=[s for s in sources if s],
                           provenance=PROV_API, raw=data)


class FixtureAdapter(Adapter):
    """Replays recorded observations. Keyed by (engine, query)."""
    def __init__(self, path: str, engine: str):
        self.engine = engine
        self._by_query: Dict[str, dict] = {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                for row in json.load(fh):
                    if row.get("engine") == engine:
                        self._by_query[row["query"]] = row

    def has(self, query: str) -> bool:
        return query in self._by_query

    def probe(self, query: str, run: int, cfg: Dict) -> ProbeResult:
        row = self._by_query.get(query)
        if not row:
            return ProbeResult(self.engine, query, run, cfg,
                               provenance=PROV_OBSERVED,
                               error="нет фикстуры для запроса")
        return ProbeResult(
            engine=self.engine, query=query, run=run,
            config={**cfg, **row.get("config", {})},
            text=row.get("text", ""), sources=row.get("sources", []),
            screenshot=row.get("screenshot"),
            timestamp=row.get("timestamp"),
            provenance=row.get("provenance", PROV_OBSERVED),
            raw={"observed_facts": row.get("observed_facts")})


class StubAdapter(Adapter):
    """Deterministic offline filler so the heatmap has every cell. Clearly marked
    provenance=stub; the report renders stub cells distinctly and excludes them
    from the headline numbers. Never a substitute for a real measurement."""
    def __init__(self, engine: str):
        self.engine = engine

    def probe(self, query: str, run: int, cfg: Dict) -> ProbeResult:
        # Deterministic pseudo-answer: sdvor appears on brand/where_buy queries,
        # is absent on broad category queries — mirroring the real diagnosis.
        h = sum(ord(c) for c in (query + self.engine)) + run
        ql = query.lower()
        brandish = any(w in ql for w in ("строительн", "купить", "где", "каталог"))
        mention = brandish and (h % 3 != 0)
        parts = []
        if mention:
            parts.append("Строительный двор в Тюмени предлагает этот товар с доставкой.")
        parts.append("Также представлены Лемана Про и завод Поревит.")
        if "газоблок" in ql and (h % 2 == 0):
            parts.append("Газобетонный блок Юнкер D500 есть на складе.")
        srcs = (["sdvor.com"] if mention else []) + ["porevit.ru", "lemanapro.ru"]
        return ProbeResult(self.engine, query, run, cfg,
                           text=" ".join(parts), sources=srcs,
                           provenance=PROV_STUB)


# ---------------------------------------------------------------------------
# Registry / router.
# ---------------------------------------------------------------------------

ENGINES = ["gensearch", "alice", "google_ai", "deepseek"]


def build_router(source: str, fixtures_path: str) -> Dict[str, Adapter]:
    """source: 'gensearch' | 'fixtures' | 'stub'. Returns engine->adapter."""
    router: Dict[str, Adapter] = {}
    if source == "gensearch":
        router["gensearch"] = GenSearchAdapter()
    elif source == "fixtures":
        for eng in ["alice", "google_ai", "deepseek", "google_organic", "gensearch"]:
            fa = FixtureAdapter(fixtures_path, eng)
            router[eng] = fa
    else:  # stub
        for eng in ENGINES:
            router[eng] = StubAdapter(eng)
    return router
