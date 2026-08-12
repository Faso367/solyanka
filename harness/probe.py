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


def parse_jsonish(raw: str) -> List[dict]:
    """Parse a body that may be a single JSON object OR a stream of JSON objects.

    GenSearch v2 gen/search streams its answer as several JSON objects (ndjson,
    sometimes just concatenated). `json.load` on that raises and, previously,
    left text empty -> a false 0% share of voice. This accepts both: one object,
    newline-delimited objects, or back-to-back objects (via raw_decode)."""
    raw = (raw or "").strip()
    if not raw:
        return []
    try:
        v = json.loads(raw)
        return v if isinstance(v, list) else [v]
    except json.JSONDecodeError:
        pass
    objs: List[dict] = []
    dec = json.JSONDecoder()
    i, n = 0, len(raw)
    while i < n:
        while i < n and raw[i] in " \r\n\t":
            i += 1
        if i >= n:
            break
        try:
            obj, end = dec.raw_decode(raw, i)
            objs.append(obj)
            i = end
        except json.JSONDecodeError:
            nl = raw.find("\n", i)
            if nl == -1:
                break
            i = nl + 1
    return objs


def extract_gensearch(objs: List[dict]):
    """From the parsed GenSearch objects, pull (answer_text, used_source_urls).

    Robust to a `result` wrapper, to content living in `message.content` or as a
    list of parts, and to streamed snapshots (the fullest content wins). Only
    citations without `used == False` are kept — the `used` flag marks the ones
    that actually grounded the answer."""
    text = ""
    sources: List[str] = []
    seen = set()
    for o in objs:
        node = o.get("result", o) if isinstance(o, dict) else {}
        if not isinstance(node, dict):
            node = o if isinstance(o, dict) else {}
        msg = node.get("message") or {}
        content = ""
        if isinstance(msg, dict):
            content = msg.get("content") or msg.get("text") or ""
        elif isinstance(msg, str):
            content = msg
        if not content:
            content = node.get("content") or ""
        if isinstance(content, list):
            content = " ".join(
                (c.get("text", "") if isinstance(c, dict) else str(c))
                for c in content)
        if content and len(content) > len(text):
            text = content
        for s in (node.get("sources") or []):
            if not isinstance(s, dict):
                continue
            if s.get("used") is False:
                continue
            url = s.get("url") or s.get("link") or ""
            if url and url not in seen:
                seen.add(url)
                sources.append(url)
    return text, sources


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
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8", "replace")
        except urllib.error.URLError as e:
            return ProbeResult(self.engine, query, run, cfg,
                               provenance=PROV_API, error=str(e))
        objs = parse_jsonish(raw)
        text, sources = extract_gensearch(objs)
        err = None if text else "пустой текст ответа (проверь формат raw)"
        return ProbeResult(self.engine, query, run, cfg, text=text,
                           sources=sources, provenance=PROV_API, error=err,
                           raw={"n_objs": len(objs), "raw_head": raw[:2000]})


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
