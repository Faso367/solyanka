"""Deterministic mention parser — the tested core of the measurer.

Philosophy from the Exoskeleton: the model proposes, the code decides. Whatever
an engine answered — API, network capture, browser scrape, hand entry — every
answer flows through THIS one parser, or two runs are not comparable.

Four real traps, each with a rule and a test (see tests/test_mentions.py):
  1. Morphology   — "Строительного двора", "в Строительном дворе", "Стройдвор".
  2. Namesakes    — unrelated ООО "Строительный двор" (Cheboksary/Tomsk/Moscow);
                    "Петрович"/"Сатурн" as a patronymic/planet, not the store.
  3. Generic use  — "во дворе строительного объекта" is not the brand.
  4. Ghost cites  — the brand described without its name (Semrush: 62% of brand
                    mentions omit the name). Deterministic code can only FLAG a
                    candidate; a model panel adjudicates it (resolve_disputed).

Design: closed brand vocabulary + a suffix-whitelist stemmer. We never blindly
strip endings; a token matches a stem only if the leftover suffix is a real
Russian inflection ending. So "дворе"/"двора" match stem "двор", but
"дворник"/"дворец" do not.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence

# ---------------------------------------------------------------------------
# Morphology: suffix-whitelist stemmer over a closed vocabulary.
# ---------------------------------------------------------------------------

# Noun + adjective inflection endings we accept as "same word, other case".
# Ordered longest-first so the greedy check strips the maximal valid ending.
_ENDINGS = sorted({
    "", "а", "я", "у", "ю", "е", "ы", "и", "о",
    "ой", "ей", "ов", "ев", "ам", "ям", "ах", "ях", "ом", "ем", "ью", "ии",
    "ого", "его", "ому", "ему", "ым", "им", "ыми", "ими",
    "ая", "яя", "ую", "юю", "ое", "ее", "ый", "ий", "ые", "ие", "ых", "их",
}, key=len, reverse=True)
_ENDING_SET = set(_ENDINGS)


def token_matches_stem(token: str, stem: str) -> bool:
    """True if `token` is `stem` plus a valid Russian inflection ending.

    'дворе' vs 'двор' -> 'е' in endings -> True.
    'дворник' vs 'двор' -> 'ник' not an ending -> False.
    """
    if not token.startswith(stem):
        return False
    suffix = token[len(stem):]
    return suffix in _ENDING_SET


_WORD_RE = re.compile(r"[а-яёa-z0-9]+", re.IGNORECASE)


def tokenize(text: str) -> List[str]:
    return _WORD_RE.findall((text or "").lower().replace("ё", "е"))


# ---------------------------------------------------------------------------
# Entity specification.
# ---------------------------------------------------------------------------

@dataclass
class Form:
    """One way to write a brand. `stems` are matched against consecutive tokens.

    A single-element `stems` is a one-word form (e.g. 'стройдвор'); multi-element
    is an ordered phrase (['строительн', 'двор']) that must appear adjacent and
    IN ORDER — order is a discriminator ("во дворе строительного" is reversed and
    must not match).
    """
    stems: Sequence[str]
    weak: bool = False  # weak forms (e.g. "СД") count only if corroborated


@dataclass
class Entity:
    key: str
    display: str
    kind: str                       # "target" | "competitor" | "own_label"
    forms: List[Form] = field(default_factory=list)
    domains: List[str] = field(default_factory=list)
    # Context tokens that CONFIRM this is our entity (city/region) or REFUTE it
    # (a namesake's city). Used only to resolve the namesake trap.
    confirm_context: List[str] = field(default_factory=list)
    refute_context: List[str] = field(default_factory=list)
    # Signature descriptions for ghost detection (brand implied, name absent).
    signatures: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Match results.
# ---------------------------------------------------------------------------

@dataclass
class Mention:
    key: str
    display: str
    kind: str
    mentioned: bool
    via: str                        # "name" | "domain" | "both" | "none"
    confidence: str                 # "high" | "medium" | "disputed"
    first_pos: Optional[int] = None  # token index of first name hit
    prominence: Optional[float] = None  # 0.0 = very start, 1.0 = very end
    name_hits: int = 0
    cited_domain: bool = False
    note: str = ""


@dataclass
class MentionReport:
    text: str
    n_tokens: int
    entities: Dict[str, Mention]
    ghost_candidates: List[str] = field(default_factory=list)
    disputed: List[str] = field(default_factory=list)

    def get(self, key: str) -> Optional[Mention]:
        return self.entities.get(key)

    def mentioned_keys(self) -> List[str]:
        return [k for k, m in self.entities.items() if m.mentioned]


# ---------------------------------------------------------------------------
# Parser.
# ---------------------------------------------------------------------------

class MentionParser:
    def __init__(self, entities: Sequence[Entity]):
        self.entities = list(entities)

    def _find_forms(self, tokens: List[str], entity: Entity):
        """Yield (first_pos, form) for every name occurrence of `entity`."""
        n = len(tokens)
        for form in entity.forms:
            k = len(form.stems)
            for i in range(0, n - k + 1):
                if all(token_matches_stem(tokens[i + j], form.stems[j])
                       for j in range(k)):
                    yield i, form

    @staticmethod
    def _domain_cited(sources: Sequence[str], domains: Sequence[str]) -> bool:
        blob = " ".join(sources or []).lower()
        return any(d.lower() in blob for d in domains)

    def _resolve_namesake(self, entity: Entity, tokens: List[str]) -> Optional[str]:
        """Return 'confirm', 'refute', or None (ambiguous) for a name hit."""
        joined = " ".join(tokens)
        has_confirm = any(c in joined for c in entity.confirm_context)
        has_refute = any(c in joined for c in entity.refute_context)
        if has_refute and not has_confirm:
            return "refute"
        if has_confirm and not has_refute:
            return "confirm"
        if has_confirm and has_refute:
            return None
        return None  # no context either way

    def parse(self, text: str, sources: Optional[Sequence[str]] = None) -> MentionReport:
        sources = sources or []
        tokens = tokenize(text)
        n = len(tokens)
        joined = " ".join(tokens)
        report = MentionReport(text=text or "", n_tokens=n, entities={})

        for ent in self.entities:
            occurrences = list(self._find_forms(tokens, ent))
            strong = [(i, f) for i, f in occurrences if not f.weak]
            weak = [(i, f) for i, f in occurrences if f.weak]
            cited = self._domain_cited(sources, ent.domains)

            # Weak forms (e.g. "СД") only count with corroboration.
            corroborated = bool(strong) or cited
            effective = strong if strong else (weak if corroborated else [])

            mentioned = bool(effective) or cited
            first_pos = min((i for i, _ in effective), default=None)
            prominence = (first_pos / n) if (first_pos is not None and n) else None

            if effective and cited:
                via = "both"
            elif effective:
                via = "name"
            elif cited:
                via = "domain"
            else:
                via = "none"

            confidence = "high"
            note = ""
            # Namesake / attribution check (only entities that declare context).
            if effective and (ent.confirm_context or ent.refute_context):
                verdict = self._resolve_namesake(ent, tokens)
                if verdict == "refute":
                    mentioned = cited  # only our-domain citation would keep it
                    confidence = "disputed"
                    note = "namesake context (другой регион)"
                    if not cited:
                        report.disputed.append(ent.key)
                elif verdict is None:
                    confidence = "medium"
                    note = "attribution unresolved"

            if via == "domain" and not effective:
                confidence = "medium"
                note = note or "cited by domain, name not spelled out"

            report.entities[ent.key] = Mention(
                key=ent.key, display=ent.display, kind=ent.kind,
                mentioned=mentioned, via=via, confidence=confidence,
                first_pos=first_pos, prominence=prominence,
                name_hits=len(strong), cited_domain=cited, note=note,
            )

            # Ghost candidate: no name, no citation, but a signature phrase is present.
            if not mentioned and ent.signatures:
                if any(sig in joined for sig in ent.signatures):
                    report.ghost_candidates.append(ent.key)

        return report


# ---------------------------------------------------------------------------
# Optional model-panel adjudication of disputed / ghost cases.
# ---------------------------------------------------------------------------

def resolve_disputed(report: MentionReport,
                     panel: Optional[Callable[[str, str, str], bool]] = None) -> MentionReport:
    """Hook for the three-lens model panel (linguist / attributor / ghost-hunter).

    `panel(entity_key, question, text) -> bool` is called only on disputed and
    ghost-candidate cases. When no panel is wired, disputed stays disputed and
    ghosts stay flagged — the deterministic verdict is never silently upgraded.
    """
    if panel is None:
        return report
    for key in list(report.disputed):
        m = report.entities.get(key)
        if m and panel(key, "attribution", report.text):
            m.mentioned, m.confidence, m.note = True, "high", "panel-confirmed"
    for key in list(report.ghost_candidates):
        m = report.entities.get(key)
        if m and panel(key, "ghost", report.text):
            m.mentioned, m.via, m.confidence = True, "ghost", "medium"
            m.note = "panel-confirmed ghost"
    return report
