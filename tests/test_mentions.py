"""Tests for the deterministic mention parser — one per trap in the plan."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from harness.mentions import MentionParser, token_matches_stem, tokenize
from harness import entities


def P():
    return MentionParser(entities.all_entities())


class TestStemmer(unittest.TestCase):
    def test_valid_inflections_match(self):
        for tok in ["двор", "дворе", "двора", "дворов", "дворам", "двору"]:
            self.assertTrue(token_matches_stem(tok, "двор"), tok)

    def test_wrong_word_same_prefix_rejected(self):
        # janitor / palace share the prefix but are different words.
        self.assertFalse(token_matches_stem("дворник", "двор"))
        self.assertFalse(token_matches_stem("дворец", "двор"))
        self.assertFalse(token_matches_stem("дворняга", "двор"))

    def test_adjective_cases(self):
        for tok in ["строительный", "строительного", "строительном",
                    "строительным", "строительная"]:
            self.assertTrue(token_matches_stem(tok, "строительн"), tok)
        # "строительство" is a different word, not an inflection.
        self.assertFalse(token_matches_stem("строительство", "строительн"))

    def test_yo_normalized(self):
        self.assertEqual(tokenize("Всё во дворе"), ["все", "во", "дворе"])


class TestMorphology(unittest.TestCase):
    def test_prepositional_case(self):
        r = P().parse("Заказать можно в Строительном дворе в Тюмени.")
        self.assertTrue(r.get("sdvor").mentioned)
        self.assertEqual(r.get("sdvor").via, "name")
        self.assertEqual(r.get("sdvor").confidence, "high")

    def test_genitive_case(self):
        r = P().parse("Это товар из каталога Строительного двора, Тюмень.")
        self.assertTrue(r.get("sdvor").mentioned)

    def test_contracted_form(self):
        r = P().parse("Стройдвор — сеть магазинов в Тюмени.")
        self.assertTrue(r.get("sdvor").mentioned)


class TestGenericTrap(unittest.TestCase):
    def test_generic_reversed_order_not_brand(self):
        # "во дворе строительного объекта" — tokens (двор, строительн) reversed;
        # the brand requires order строительн -> двор.
        r = P().parse("Материалы лежат во дворе строительного объекта.")
        self.assertFalse(r.get("sdvor").mentioned)

    def test_janitor_not_brand(self):
        r = P().parse("Дворник во дворе убирал строительный мусор.")
        self.assertFalse(r.get("sdvor").mentioned)


class TestNamesakeTrap(unittest.TestCase):
    def test_namesake_city_refuted(self):
        r = P().parse('ООО «Строительный двор» из Чебоксар, Чувашия.')
        m = r.get("sdvor")
        self.assertFalse(m.mentioned)
        self.assertEqual(m.confidence, "disputed")
        self.assertIn("sdvor", r.disputed)

    def test_our_city_confirmed(self):
        r = P().parse("Строительный двор — тюменская сеть.")
        self.assertTrue(r.get("sdvor").mentioned)

    def test_domain_overrides_namesake(self):
        # Even with a namesake city, our own domain in sources keeps the citation.
        r = P().parse("Строительный двор из Томска",
                       sources=["https://sdvor.com/catalog"])
        self.assertTrue(r.get("sdvor").cited_domain)
        self.assertTrue(r.get("sdvor").mentioned)


class TestWeakForm(unittest.TestCase):
    def test_sd_alone_not_counted(self):
        r = P().parse("СД предлагает скидки на цемент.")
        self.assertFalse(r.get("sdvor").mentioned)

    def test_sd_corroborated_counted(self):
        r = P().parse("Стройдвор (СД) в Тюмени предлагает скидки.")
        self.assertTrue(r.get("sdvor").mentioned)


class TestDomainCitation(unittest.TestCase):
    def test_cited_without_name(self):
        r = P().parse("Купить газоблок можно в этом магазине.",
                       sources=["https://sdvor.com/gazoblok"])
        m = r.get("sdvor")
        self.assertTrue(m.mentioned)
        self.assertEqual(m.via, "domain")
        self.assertEqual(m.confidence, "medium")


class TestCompetitors(unittest.TestCase):
    def test_petrovich_store_context(self):
        r = P().parse("Строительный магазин Петрович доставит за день.")
        self.assertTrue(r.get("petrovich").mentioned)

    def test_petrovich_person_refuted(self):
        r = P().parse("Дядя Петрович, которого зовут Иван, пришёл в гости.")
        self.assertFalse(r.get("petrovich").mentioned)

    def test_lemana_variants(self):
        for txt in ["Лемана Про открыла магазин",
                    "бывший Леруа Мерлен", "Leroy Merlin"]:
            self.assertTrue(P().parse(txt).get("lemana").mentioned, txt)

    def test_uralblok_two_tokens(self):
        self.assertTrue(P().parse("Урал блок продаёт газобетон").get("uralblok").mentioned)

    def test_saturn_planet_refuted(self):
        r = P().parse("Сатурн — шестая планета от Солнца, спутник Титан.")
        self.assertFalse(r.get("saturn").mentioned)

    def test_saturn_store_confirmed(self):
        r = P().parse("Строймаркет Сатурн: кровля и фасады.")
        self.assertTrue(r.get("saturn").mentioned)


class TestOwnLabels(unittest.TestCase):
    def test_junker_gazoblok_context(self):
        r = P().parse("Газобетонный блок Юнкер D500, завод в Тюмени.")
        self.assertTrue(r.get("junker").mentioned)

    def test_junker_plane_refuted(self):
        r = P().parse("Юнкерс — немецкий самолёт, офицер и курсант.")
        self.assertFalse(r.get("junker").mentioned)

    def test_znak_ravenstva(self):
        self.assertTrue(P().parse("Цемент «Знак равенства» М500").get("znak_ravenstva").mentioned)


class TestGhostAndProminence(unittest.TestCase):
    def test_ghost_candidate_flagged(self):
        r = P().parse("В городе есть крупная сеть строительных магазинов в Тюмени "
                      "с собственным автопарком, но название не указано.")
        self.assertIn("sdvor", r.ghost_candidates)
        self.assertFalse(r.get("sdvor").mentioned)

    def test_prominence_earlier_is_smaller(self):
        early = P().parse("Строительный двор в Тюмени и ещё десять слов после него один два три")
        late = P().parse("Один два три четыре пять шесть семь Строительный двор в Тюмени")
        self.assertLess(early.get("sdvor").prominence, late.get("sdvor").prominence)


if __name__ == "__main__":
    unittest.main(verbosity=2)
