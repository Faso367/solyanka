"""A tiny, dependency-free HTML model built on stdlib html.parser.

We only need what the page-readiness metrics (group B) ask about: the <title>,
the <h1>s, <link rel=canonical>, visible text, and how much of the content sits
in tables / lists / FAQ blocks. Not a full DOM — just enough, and testable.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Dict, List

_SKIP_TEXT_IN = {"script", "style", "noscript", "template"}
_BLOCKY = {"table", "ul", "ol", "dl"}


@dataclass
class Doc:
    title: str = ""
    h1: List[str] = field(default_factory=list)
    h2: List[str] = field(default_factory=list)
    canonical: str = ""
    meta_description: str = ""
    lang: str = ""
    text: str = ""              # all visible text
    structured_text: str = ""   # text inside tables/lists/dl
    faq_text: str = ""          # text inside elements marked as FAQ
    has_script: bool = False
    has_calculator: bool = False
    link_count: int = 0
    tag_counts: Dict[str, int] = field(default_factory=dict)


class _Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.doc = Doc()
        self._stack: List[str] = []
        self._block_depth = 0
        self._faq_depth = 0
        self._cur_heading = None
        self._buf: List[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.doc.tag_counts[tag] = self.doc.tag_counts.get(tag, 0) + 1
        self._stack.append(tag)
        if tag in _BLOCKY:
            self._block_depth += 1
        cls = (a.get("class", "") + " " + a.get("id", "")).lower()
        if "faq" in cls or a.get("itemtype", "").endswith("FAQPage"):
            self._faq_depth += 1
        if "calc" in cls or "калькулятор" in cls:
            self.doc.has_calculator = True
        if tag in ("h1", "h2"):
            self._cur_heading = tag
            self._buf = []
        if tag == "script":
            self.doc.has_script = True
        if tag == "html" and a.get("lang"):
            self.doc.lang = a["lang"]
        if tag == "link" and a.get("rel", "").lower() == "canonical":
            self.doc.canonical = a.get("href", "")
        if tag == "meta" and a.get("name", "").lower() == "description":
            self.doc.meta_description = a.get("content", "")
        if tag == "a":
            self.doc.link_count += 1

    def handle_endtag(self, tag):
        if self._stack and self._stack[-1] == tag:
            self._stack.pop()
        elif tag in self._stack:
            while self._stack and self._stack.pop() != tag:
                pass
        if tag in _BLOCKY and self._block_depth:
            self._block_depth -= 1
        if tag in ("h1", "h2") and self._cur_heading == tag:
            text = " ".join(self._buf).strip()
            (self.doc.h1 if tag == "h1" else self.doc.h2).append(text)
            self._cur_heading = None
            self._buf = []

    def handle_data(self, data):
        if not data.strip():
            return
        parent = self._stack[-1] if self._stack else ""
        if parent in _SKIP_TEXT_IN:
            return
        if self._cur_heading:
            self._buf.append(data.strip())
        if parent == "title":
            self.doc.title += data.strip()
            return
        self.doc.text += data
        if self._block_depth:
            self.doc.structured_text += data
        if self._faq_depth:
            self.doc.faq_text += data


def parse_html(html: str) -> Doc:
    c = _Collector()
    c.feed(html or "")
    c.close()
    d = c.doc
    d.text = re.sub(r"\s+", " ", d.text).strip()
    d.structured_text = re.sub(r"\s+", " ", d.structured_text).strip()
    d.faq_text = re.sub(r"\s+", " ", d.faq_text).strip()
    d.title = d.title.strip()
    return d
