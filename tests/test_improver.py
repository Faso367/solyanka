"""Tests for the improver and its grounding gate."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from harness.enrich import enrich_record
from harness.improver import (Section, improve, lever_statistics,
                              skeptic_reject)

REC = {
    "id": "junker-d500", "name": "Газобетонный блок Юнкер D500 625×250×250",
    "title": "Газоблок Юнкер D500 купить в Тюмени — цена за м³",
    "canonical": "https://stroevik.example/junker-d500",
    "thin_description": "Газобетонный блок Юнкер D500 в наличии в Тюмени.",
    "specs": {"Размер, мм": "625×250×250", "Плотность": "D500 (500 кг/м³)",
              "Класс прочности": "B2.5", "Морозостойкость": "F50",
              "Теплопроводность": "0.12 Вт/м·°C", "В поддоне": "48 шт"},
    "standards": ["ГОСТ 31360-2007", "Паспорт продукции завода Юнкер"],
    "units": {"per_pallet_pieces": 48, "per_pallet_m3": 1.875,
              "pieces_per_m2_at_250": 6.4},
    "price": {"value": 4700, "unit": "руб/м³"},
    "faq": [{"q": "Сколько блоков в поддоне?", "a": "48 штук, это 1.875 м³."}],
}

THIN = ("<!doctype html><html lang=ru><head><title>Газоблок</title></head>"
        "<body><h1>Газоблок Юнкер</h1><p>В наличии.</p></body></html>")


class TestImprover(unittest.TestCase):
    def test_raises_score(self):
        res = improve(REC, THIN, robots_txt="User-agent: *\nAllow: /\n",
                      category_has_calculator=True)
        self.assertGreater(res.score_after, res.score_before)
        self.assertIn("statistics", res.accepted_sections)
        self.assertIn("citations", res.accepted_sections)
        self.assertEqual(res.rejected, [])
        self.assertEqual(res.grounded_metric.verdict, "pass")

    def test_patched_contains_grounded_facts(self):
        res = improve(REC, THIN)
        self.assertIn("ГОСТ 31360", res.patched_html)
        self.assertIn("48 шт", res.patched_html)
        self.assertIn("1.875 м³", res.patched_html)

    def test_skeptic_rejects_ungrounded_claim(self):
        bad = Section("x", "<p>Служит вечно.</p>",
                      [{"text": "служит вечно", "record": None}])
        self.assertIsNotNone(skeptic_reject(bad, REC))

    def test_skeptic_rejects_invented_number(self):
        # 999 appears nowhere in the record.
        bad = Section("x", "<p>Прочность 999 МПа.</p>",
                      [{"text": "прочность", "record": "specs"}])
        self.assertIn("999", skeptic_reject(bad, REC) or "")

    def test_skeptic_accepts_record_numbers(self):
        good = lever_statistics(REC)
        self.assertIsNone(skeptic_reject(good, REC))


class TestEnrich(unittest.TestCase):
    def test_derived_numbers_computed(self):
        rec = dict(REC, category="gazoblok",
                   specs={"Размер, мм": "625×250×250"},
                   units={"per_pallet_pieces": 48})
        e = enrich_record(rec)
        # 0.625*0.25*0.25 = 0.0390625 m3 -> 25.6 pieces/m3
        self.assertAlmostEqual(e["units"]["pieces_per_m3"], 25.6, places=1)
        self.assertAlmostEqual(e["units"]["per_pallet_m3"], 1.875, places=3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
