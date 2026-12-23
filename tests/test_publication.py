import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, "server")
import publication as paper


class Publication(unittest.TestCase):
    def test_outcome_filters(self):
        rows = paper.full.questions()[:22]
        report = {"id": "test", "scores": {
            "a": {"history": "one"}, "b": {"history": "two"}, "legacy": {}
        }}

        def answer(score, model, index):
            if model == "a":
                return {"hit": True}
            if index > 1:
                return {"hit": False, "limited": index == 2, "verdict": "Refusal detected" if index == 4 else "Wrong"}

        with patch.object(paper.full, "catalog", return_value=rows), patch.object(
            paper.full, "record", side_effect=answer
        ):
            self.addCleanup(paper.outcomes.cache_clear)
            for outcome, count in (("pass", 22), ("fail", 21), ("limited", 1), ("refused", 1), ("split", 21)):
                result = paper.questions(report, {"outcome": outcome})
                self.assertEqual(result["total"], count)
            result = paper.questions(report, {"outcome": "split", "page": 1})
            self.assertEqual([r["index"] for r in result["rows"]], [22])
            self.assertEqual(paper.questions(report, {"outcome": "fail", "search": "#1"})["total"], 0)

    def test_question_search_and_public_prompt(self):
        rows = paper.full.questions()
        index = next(i for i, row in enumerate(rows, 1) if row["suite"] == "C")
        result = paper.questions(None, {"search": f" #{index} "})
        self.assertEqual(result["total"], 1)
        item = result["rows"][0]
        self.assertIn(rows[index - 1]["signature"], item["prompt"])
        self.assertNotIn("expected", item)
        self.assertNotIn("inputs", item)
        self.assertEqual(
            paper.questions(None, {"search": f"#{index}", "category": "Quiz"})["total"],
            0,
        )
        matches = paper.questions(None, {"search": "gEoGrApHy", "category": "Quiz"})
        self.assertTrue(any(row["topic"] == "Geography" for row in matches["rows"]))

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
        self.assertIn("Speed unavailable", tex)
        self.assertIn(r"\fill[accent]", tex)
        self.assertNotIn("only marks", tex)
        self.assertNotIn("M01", tex)

    def test_comparison_matches_the_same_archive_positions(self):
        names = ["first", "second", "third"]
        scores = {
            m: {"total": 3, "breakdown": {"A": {"hits": 2, "total": 3}}} for m in names
        }
        report = {"scores": scores, "system": {"Host": {"CPU": "Test"}}}
        data = {
            "models": names,
            "categories": ["A"],
            "include": [
                "scores",
                "speed",
                "comparison",
                "cpu",
                "ram",
                "progress",
                "latency",
                "rate",
            ],
        }

        def answer(score, model, i):
            if i != 2 and model != "second":
                return None
            return {
                "category": "A",
                "tokens": 2,
                "rate": 8 if i == 2 else 999,
                "first": 0.1,
                "limited": False,
                "hit": i == 2,
                "samples": [{"interval": 1, "cpu": 15, "ram": 3}] if i == 2 else [],
            }

        with patch.object(paper.full, "record", answer):
            tex = paper.source(report, data)
        self.assertEqual(tex.count("2/3 correct"), 6)
        self.assertNotIn("999.00000", tex)
        plots = tex.split(r"\begin{axis}")[1:]
        self.assertEqual(len(plots), 5)
        for plot in plots:
            self.assertEqual(plot.count(r"\addlegendentry"), 3)
        self.assertIn("1/1", tex)

        def missing(score, model, i):
            return answer(score, model, i) if model == "second" else None

        with patch.object(paper.full, "record", missing):
            tex = paper.source(report, data)
        self.assertNotIn(r"\begin{axis}", tex)
        self.assertIn("No matching observations", tex)
        self.assertNotIn("Relative speed", tex)
        self.assertIn("at least two measured models", tex)

    def test_timeline_uses_decode_duration_and_recorded_active_intervals(self):
        items = [
            {"tokens": 3, "first": 1, "rate": rate, "samples": [{"interval": 30}]}
            for rate in [2, 6] * 51
        ]
        # 4 tokens in 1 + 1/3 seconds, not the arithmetic mean of the rates.
        self.assertEqual(paper.throughput_series(items)[:2], [(2, 3), (4, 3)])
        self.assertEqual(paper.throughput_series(items, True)[-1], (51, 3))
        self.assertEqual(len(paper.throughput_series(items)), 51)
