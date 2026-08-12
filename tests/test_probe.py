"""Tests for GenSearch response parsing and full-entity tracking."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from harness.probe import parse_jsonish, extract_gensearch
from harness import runner
from harness import entities


class TestParseJsonish(unittest.TestCase):
    def test_single_object(self):
        objs = parse_jsonish('{"a": 1}')
        self.assertEqual(objs, [{"a": 1}])

    def test_ndjson_newline_separated(self):
        raw = '{"i": 1}\n{"i": 2}\n{"i": 3}\n'
        self.assertEqual([o["i"] for o in parse_jsonish(raw)], [1, 2, 3])

    def test_concatenated_no_newline(self):
        raw = '{"i": 1}{"i": 2}'   # back-to-back objects, no separator
        self.assertEqual([o["i"] for o in parse_jsonish(raw)], [1, 2])

    def test_empty(self):
        self.assertEqual(parse_jsonish(""), [])
        self.assertEqual(parse_jsonish("   \n "), [])


class TestExtractGenSearch(unittest.TestCase):
    def test_flat_shape_used_flag(self):
        objs = [{
            "message": {"role": "assistant", "content": "Строительный двор в Тюмени."},
            "sources": [{"url": "https://sdvor.com/x", "used": True},
                        {"url": "https://spam.ru", "used": False}],
        }]
        text, srcs = extract_gensearch(objs)
        self.assertIn("Строительный двор", text)
        self.assertEqual(srcs, ["https://sdvor.com/x"])   # used=False dropped

    def test_streaming_snapshots_fullest_wins(self):
        # streamed growing snapshots; the last has the full answer + sources
        objs = [
            {"message": {"content": "Строит"}},
            {"message": {"content": "Строительный дв"}},
            {"message": {"content": "Строительный двор — сеть в Тюмени."},
             "sources": [{"url": "https://sdvor.com", "used": True}]},
        ]
        text, srcs = extract_gensearch(objs)
        self.assertEqual(text, "Строительный двор — сеть в Тюмени.")
        self.assertEqual(srcs, ["https://sdvor.com"])

    def test_result_wrapper(self):
        objs = [{"result": {"message": {"content": "Ответ."},
                            "sources": [{"url": "https://a.ru", "used": True}]}}]
        text, srcs = extract_gensearch(objs)
        self.assertEqual(text, "Ответ.")
        self.assertEqual(srcs, ["https://a.ru"])

    def test_content_as_parts_list(self):
        objs = [{"message": {"content": [{"text": "часть 1 "}, {"text": "часть 2"}]}}]
        text, _ = extract_gensearch(objs)
        self.assertIn("часть 1", text)
        self.assertIn("часть 2", text)

    def test_sources_without_used_kept(self):
        objs = [{"message": {"content": "x"},
                 "sources": [{"url": "https://a.ru"}]}]  # no used flag
        _, srcs = extract_gensearch(objs)
        self.assertEqual(srcs, ["https://a.ru"])


class TestTrackKeys(unittest.TestCase):
    def test_tracks_all_entities(self):
        all_keys = [e.key for e in entities.all_entities()]
        self.assertEqual(set(runner.TRACK_KEYS), set(all_keys))
        # the competitors that used to drop out are now present
        for k in ("maxidom", "saturn", "vseinstrumenti"):
            self.assertIn(k, runner.TRACK_KEYS)
        self.assertGreaterEqual(len(runner.TRACK_KEYS), 14)


if __name__ == "__main__":
    unittest.main(verbosity=2)
