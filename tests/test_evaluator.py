"""Tests for the GEO evaluator: group B on thin vs rich pages, robots, bootstrap,
coverage and the groundedness gate."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from harness.evaluator import (Question, evaluate_coverage, evaluate_page,
                               evaluate_robots, evaluate_visibility,
                               groundedness, keyword_density, readability,
                               _bootstrap_ci)
from harness.mentions import MentionParser
from harness import entities

THIN = """<!doctype html><html lang="ru"><head><title>Газоблок</title></head>
<body><h1>Газоблок</h1><p>Газоблок в наличии. Купить газоблок недорого. Газоблок
газоблок газоблок.</p></body></html>"""

RICH = """<!doctype html><html lang="ru"><head>
<title>Газобетонный блок Юнкер D500 купить в Тюмени — цена за м³</title>
<link rel="canonical" href="https://stroevik.example/gazoblok-junker-d500">
</head><body>
<h1>Газобетонный блок Юнкер D500 625×250×250 мм</h1>
<p>Блок автоклавного твердения по ГОСТ 31360-2007, марка по плотности D500,
класс прочности B2.5, морозостойкость F50. Паспорт продукции завода «Юнкер».</p>
<table><tr><td>Размер</td><td>625×250×250 мм</td></tr>
<tr><td>Плотность</td><td>500 кг/м³</td></tr>
<tr><td>В поддоне</td><td>48 шт</td></tr>
<tr><td>1 поддон</td><td>1.875 м³</td></tr></table>
<ul><li>Теплопроводность 0.12 Вт/м·°C</li><li>Цена 4700 руб за м³</li>
<li>На 1 м² кладки нужно 6.4 шт при толщине 250 мм</li></ul>
<div class="calculator">Калькулятор газоблока</div>
</body></html>"""

ROBOTS_OK = "User-agent: *\nAllow: /\n\nUser-agent: OAI-SearchBot\nAllow: /\n"
ROBOTS_BLOCK = "User-agent: OAI-SearchBot\nDisallow: /\n"


class TestGroupB(unittest.TestCase):
    def test_rich_beats_thin(self):
        thin = evaluate_page(THIN, robots_txt=ROBOTS_OK)
        rich = evaluate_page(RICH, robots_txt=ROBOTS_OK)
        self.assertGreater(rich.score, thin.score)
        self.assertGreater(rich.score, 70)

    def test_thin_flags_facts_and_canonical(self):
        thin = evaluate_page(THIN, robots_txt=ROBOTS_OK)
        by = {m.id: m for m in thin.metrics}
        self.assertEqual(by["B3"].verdict, "fail")   # no canonical
        self.assertIn(by["B7"].verdict, ("fail", "warn"))  # no standards

    def test_rich_facts_and_standards_pass(self):
        rich = evaluate_page(RICH, robots_txt=ROBOTS_OK)
        by = {m.id: m for m in rich.metrics}
        self.assertEqual(by["B3"].verdict, "pass")
        self.assertEqual(by["B7"].verdict, "pass")
        self.assertEqual(by["B10"].verdict, "pass")   # units + conversion
        self.assertEqual(by["B11"].verdict, "pass")   # calculator

    def test_keyword_stuffing_warned(self):
        thin = evaluate_page(THIN, robots_txt=ROBOTS_OK)
        by = {m.id: m for m in thin.metrics}
        self.assertEqual(by["B12"].verdict, "warn")   # 'газоблок' over-repeated


class TestRobots(unittest.TestCase):
    def test_allows(self):
        self.assertEqual(evaluate_robots(ROBOTS_OK).verdict, "pass")

    def test_blocks(self):
        self.assertEqual(evaluate_robots(ROBOTS_BLOCK).verdict, "fail")


class TestTextMetrics(unittest.TestCase):
    def test_keyword_density(self):
        kd = keyword_density("газоблок газоблок газоблок кирпич")
        self.assertEqual(kd["top_term"], "газоблок")
        self.assertGreater(kd["density"], 50)

    def test_readability_longer_is_heavier(self):
        short = readability("Блок лёгкий. Он тёплый. Цена низкая.")
        longn = readability("Данный высокотехнологичный газобетонный строительный "
                            "материал характеризуется исключительными "
                            "эксплуатационными теплоизоляционными показателями.")
        self.assertLess(short["burden"], longn["burden"])


class TestBootstrap(unittest.TestCase):
    def test_all_ones(self):
        ci = _bootstrap_ci([1, 1, 1, 1, 1])
        self.assertEqual(ci["point"], 1.0)

    def test_deterministic(self):
        a = _bootstrap_ci([1, 0, 1, 0, 1, 1, 0, 0])
        b = _bootstrap_ci([1, 0, 1, 0, 1, 1, 0, 0])
        self.assertEqual(a, b)
        self.assertLessEqual(a["lo"], a["point"])
        self.assertGreaterEqual(a["hi"], a["point"])


class TestVisibility(unittest.TestCase):
    def test_share_of_voice(self):
        parser = MentionParser(entities.all_entities())
        texts = [
            "Купить газоблок в Строительном дворе в Тюмени.",   # mentioned
            "Газоблок продаёт Поревит.",                        # not
            "Строительный двор, Тюмень — газобетон Юнкер.",     # mentioned
            "Уралблок и Поревит.",                              # not
        ]
        runs = [parser.parse(t) for t in texts]
        v = evaluate_visibility(runs, "sdvor")
        self.assertAlmostEqual(v.share_of_voice["point"], 0.5, places=2)


class TestCoverage(unittest.TestCase):
    def test_coverage_and_no_source(self):
        qs = [
            Question("q1", "Какая плотность?", ["d500", "500 кг/м³"]),
            Question("q2", "Сколько в поддоне?", ["48 шт"]),
            Question("q3", "Есть ли гарантия 100 лет?", ["100 лет"], source_available=False),
        ]
        gs = evaluate_coverage(RICH, qs)
        by = {m.id: m for m in gs.metrics}
        self.assertEqual(by["C:q1"].verdict, "pass")
        self.assertEqual(by["C:q2"].verdict, "pass")
        self.assertEqual(by["C:q3"].verdict, "info")

    def test_groundedness_gate(self):
        ok = groundedness([{"text": "D500", "record": "junker-d500"}])
        bad = groundedness([{"text": "служит 300 лет", "record": None}])
        self.assertEqual(ok.verdict, "pass")
        self.assertEqual(bad.verdict, "fail")


if __name__ == "__main__":
    unittest.main(verbosity=2)
