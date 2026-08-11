"""The entity registry for the measurer: the target, its competitors, and the
private labels we track. Stems (not full words) are matched morphologically by
mentions.py, so "двор" covers дворе/двора/дворов but not дворник/дворец.
"""
from __future__ import annotations

from typing import List

from .mentions import Entity, Form

# The regions/cities that confirm "Строительный двор" is OURS (Tyumen / Urals
# footprint) vs the unrelated namesakes elsewhere.
_OURS = ["тюмен", "тюмени", "урал", "сургут", "екатеринбург", "курган",
         "ханты", "югра", "тобольск", "sdvor"]
_NAMESAKES = ["чебоксар", "томск", "москв", "чуваш"]


def target() -> Entity:
    return Entity(
        key="sdvor", display="Строительный двор", kind="target",
        forms=[
            Form(["строительн", "двор"]),      # Строительный двор + все падежи
            Form(["стройдвор"]),               # Стройдвор / Стройдвора
            Form(["sdvor"]),
            Form(["сд"], weak=True),           # counts only if corroborated
        ],
        domains=["sdvor.com", "sdvor.ru"],
        confirm_context=_OURS,
        refute_context=_NAMESAKES,
        # If the answer describes a big Tyumen DIY chain with its own plant but
        # never names it, that's a ghost candidate for the panel.
        signatures=["сеть строительных магазинов в тюмени",
                    "крупнейшая строительная сеть тюмени",
                    "собственный автопарк"],
    )


def competitors() -> List[Entity]:
    return [
        Entity(key="lemana", display="Лемана Про", kind="competitor",
               forms=[Form(["лемана", "про"]), Form(["лемана"]),
                      Form(["леруа", "мерлен"]), Form(["leroy", "merlin"]),
                      Form(["lemana"])],
               domains=["lemanapro.ru", "leroymerlin.ru"]),
        Entity(key="petrovich", display="Петрович", kind="competitor",
               forms=[Form(["петрович"]), Form(["стд", "петрович"])],
               domains=["petrovich.ru"],
               # "Петрович" is also a patronymic — needs store/domain context.
               confirm_context=["магазин", "строит", "стд", "склад", "доставк",
                                "petrovich"],
               refute_context=["иван", "сергей", "дядя", "зовут"]),
        Entity(key="vseinstrumenti", display="ВсеИнструменты.ру", kind="competitor",
               forms=[Form(["всеинструменты"]), Form(["всединструменты"]),
                      Form(["все", "инструменты"])],
               domains=["vseinstrumenti.ru", "vseinstrumenty.ru"]),
        Entity(key="maxidom", display="Максидом", kind="competitor",
               forms=[Form(["максидом"])], domains=["maxidom.ru"]),
        Entity(key="saturn", display="Сатурн", kind="competitor",
               forms=[Form(["сатурн"])],
               domains=["saturn-r.ru", "saturnstroymarket.ru", "saturn.market"],
               # planet / many namesakes — needs building-materials context.
               confirm_context=["строймаркет", "стройматериал", "магазин",
                                "кровл", "фасад", "saturn"],
               refute_context=["планет", "ракет", "космос", "спутник"]),
        Entity(key="porevit", display="Поревит", kind="competitor",
               forms=[Form(["поревит"])], domains=["porevit.ru", "porevit.online"]),
        Entity(key="uralblok", display="Уралблок", kind="competitor",
               forms=[Form(["уралблок"]), Form(["урал", "блок"])],
               domains=["uralblok.ru", "ural-blok.ru"]),
        Entity(key="stroysnab72", display="Стройснаб72", kind="competitor",
               forms=[Form(["стройснаб72"]), Form(["стройснаб"]),
                      Form(["стройснаб", "72"])],
               domains=["stroysnab72.ru"]),
    ]


def own_labels() -> List[Entity]:
    return [
        Entity(key="junker", display="Юнкер", kind="own_label",
               forms=[Form(["юнкер"])], domains=[],
               # газоблок brand; namesake risk (junker = cadet), so require a
               # building-materials neighbourhood.
               confirm_context=["газоблок", "газобетон", "блок", "d500", "d400",
                                "завод", "тюмен"],
               refute_context=["юнкерс", "самолет", "офицер", "курсант"]),
        Entity(key="znak_ravenstva", display="Знак равенства", kind="own_label",
               forms=[Form(["знак", "равенства"]), Form(["знакравенства"])],
               domains=[]),
        Entity(key="marta", display="MARTA", kind="own_label",
               forms=[Form(["marta"]), Form(["марта"])], domains=[],
               confirm_context=["краск", "эмал", "грунт", "лкм"],
               # "8 марта" / a date, not the paint brand.
               refute_context=["8 марта", "восьмое марта", "марта 20", "поздрав"]),
        Entity(key="peter_paul", display="Peter Paul", kind="own_label",
               forms=[Form(["peter", "paul"]), Form(["питер", "пауль"])],
               domains=[]),
        Entity(key="yoko", display="Yoko", kind="own_label",
               forms=[Form(["yoko"]), Form(["йоко"])], domains=[],
               confirm_context=["инструмент", "шпател", "уровень", "валик"],
               refute_context=["ямаха", "оно", "суши"]),
    ]


def all_entities() -> List[Entity]:
    return [target()] + competitors() + own_labels()


def registry() -> List[Entity]:
    """Backwards-friendly alias."""
    return all_entities()
