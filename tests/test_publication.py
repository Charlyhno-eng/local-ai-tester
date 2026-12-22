import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, "server")
import publication as paper


class Publication(unittest.TestCase):
    def test_partial_samples_are_not_extrapolated(self):
        items = [
            {},
            {"samples": [{"interval": 2, "cpu": 5}, {"interval": 3, "cpu": 15}]},
            {"samples": [{"interval": 1, "cpu": 20}]},
        ]
        self.assertEqual(paper.trace(items, "cpu"), [(2, 5), (5, 15), (6, 20)])
        self.assertEqual(paper.trace(items, "ram"), [])
        dense = [{"samples": [{"interval": 1, "cpu": 10} for _ in range(600)]}]
        self.assertLessEqual(len(paper.trace(dense, "cpu")), 160)

    def test_percentiles_exclude_missing_decode_rates(self):
        items = [
            {"rate": 3, "tokens": 1, "first": 0.8},
            {"rate": None, "tokens": 3, "first": 0.25},
            {"rate": 40, "tokens": 16, "first": 0.15},
        ]
        self.assertEqual(paper.distribution(items, "rate")[0], (1, 40))
        self.assertEqual(paper.distribution(items, "first")[49], (50, 250))
        self.assertEqual(paper.distribution([], "first"), [])

    def test_legacy_and_partial_archives(self):
        score = {
            "hits": 1,
            "total": 2,
            "breakdown": {"A": {"hits": 1, "total": 1}, "B": {"hits": 0, "total": 1}},
            "tps": 12,
            "metrics": {"ram": 9.75, "cpu": 31.2},
        }
        report = {"id": "id", "date": "2026-01-01", "scores": {"model": score}}
        data = {
            "models": ["model"],
            "categories": ["A"],
            "include": ["speed", "ram", "cpu", "progress"],
        }
        legacy = paper.source(report, data)
        self.assertNotIn("9.75", legacy)
        self.assertNotIn("coordinates", legacy)
        record = {
            "category": "A",
            "tokens": 6,
            "rate": 10,
            "first": 0.1,
            "limited": False,
            "hit": True,
            "samples": [{"interval": 1, "ram": 1, "cpu": 40}],
        }
        with patch.object(paper.full, "record", side_effect=[record, None]):
            data["categories"].append("B")
            tex = paper.source(report, data)
        self.assertIn("9.75 & 1/2", tex)
        self.assertIn("(1.00000,40.00000)", tex)
        self.assertNotIn("(2.00000,50.00000)", tex)
        self.assertIn("No matching observations", tex)

    def test_labels_do_not_insert_tex(self):
        self.assertNotIn(r"\input", paper.escape(r"model \input{test}"))
        self.assertEqual(paper.escape("A_3 & B"), r"A\_3 \& B")

    def test_variant_names_and_relative_speed(self):
        names = [
            "LFM3 · 1.7B Q4_K_M — Engine A",
            "LFM3 · 1.7B Q6_K — Engine B",
            "LFM3 · 1.7B Q6_K — Engine C",
        ]
        scores = {
            name: {
                "total": 2,
                "breakdown": {"A": {"hits": hits, "total": 2}},
                "tps": rate,
            }
            for name, hits, rate in zip(names, (1, 2, 0), (40, 20, None))
        }
        report = {"scores": scores, "system": {"Platform": {"OS": "Example OS"}}}
        data = {
            "models": names,
            "categories": ["A"],
            "include": ["scores", "comparison"],
        }
        tex = paper.source(report, data)
        self.assertIn("Example OS", tex)
        self.assertIn(r"LFM3 1.7B Q4\_K\_M", tex)
        for i in [1, 2]:
            self.assertIn(r"LFM3 1.7B Q6\_K (variant " + str(i) + ")", tex)
        self.assertNotIn("Engine", tex.split("Overall accuracy")[-1])
        self.assertEqual(tex.count("66.7 / 100"), 2)
        self.assertIn("Relative speed", tex)
        self.assertIn(r"\fill[accent]", tex)
        self.assertNotIn("only marks", tex)
        self.assertNotIn("M01", tex)
