import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, "server")
import engine
import insights
import monitor


class Insights(unittest.TestCase):
    def test_variants_and_split_weights(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "Tiny-7B-UD-IQ3_XXS-00001-of-00002.gguf"
            first.write_bytes(b"x" * 1048576)
            self.assertNotIn("weights", insights.identify("A", {"model": first}, "r"))
            second = root / "Tiny-7B-UD-IQ3_XXS-00002-of-00002.gguf"
            second.write_bytes(b"x" * 1048576)
            a = insights.identify("A", {"model": first}, "r")
            b = insights.identify("B", {"model": "Tiny-7B-Q4_K_M.gguf"}, "r")
            self.assertEqual(a["family"], b["family"])
            self.assertEqual((a["quant"], b["quant"]), ("UD-IQ3_XXS", "Q4_K_M"))
            self.assertAlmostEqual(a["size"], 2 / 1024, places=4)
            second.write_bytes(b"x")
            self.assertNotEqual(
                a["weights"], insights.identify("A", {"model": first}, "r")["weights"]
            )

    def test_revision_tracks_module_replacement(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src/app").mkdir(parents=True)
            (root / "src/app/engine_module.h").touch()
            config = {"root": root, "module": "module.so"}
            self.assertIsNone(engine.revision(config))
            (root / "module.so").write_bytes(b"one")
            build = engine.revision(config)
            (root / "module.so").write_bytes(b"two")
            self.assertNotEqual(build, engine.revision(config))

    def test_rankings_require_comparable_observations(self):
        scores = {
            name: {
                "hits": 1,
                "total": 2,
                "history": "run",
                "breakdown": {
                    "C": {"hits": 1, "total": 1},
                    "Quiz": {"hits": 0, "total": 1},
                },
            }
            for name in ("a", "b")
        }

        def answer(score, model, i):
            if i == 2 and model == "a":
                return None
            return {
                "category": "C" if i == 1 else "Quiz",
                "hit": i == 1,
                "tokens": 101,
                "rate": 13 if model == "a" else 10,
                "samples": [
                    {"cpu": 20, "ram": 4, "interval": 1},
                    {"cpu": 60, "ram": 3, "interval": 3},
                ],
            }

        self.addCleanup(insights.observations.cache_clear)
        with patch.object(insights.full, "record", side_effect=answer):
            ranks = insights.rankings({"scores": scores}, 16)
        self.assertEqual(ranks[""]["count"], 1)
        self.assertEqual(ranks["C"]["scope"], "host")
        first = ranks["C"]["rows"][0]
        self.assertEqual(
            (first["name"], first["speed"], first["cpu"], first["ram"]),
            ("a", 13, 50, 4),
        )
        self.assertEqual(first["quality"], 1)
        self.assertNotIn("rank", ranks["Quiz"]["rows"][0])
        self.assertEqual(insights.rankings({"scores": {}}, 16), {})

    def test_engine_cost_and_category_change_the_order(self):
        def answer(score, model, i):
            return {
                "category": "C" if i == 1 else "Quiz",
                "hit": i == 1 or model == "b",
                "tokens": 11,
                "rate": 20 if i == 1 else 10,
                "samples": [
                    {
                        "cpu": 90,
                        "ram": 12,
                        "interval": 1,
                        "engineCpu": 10 if model == "a" else 80,
                        "engineRam": 2 if model == "a" else 8,
                    }
                ],
            }

        scores = {
            name: {
                "hits": 1 if name == "a" else 2,
                "total": 2,
                "history": "cost",
                "breakdown": {
                    "C": {"total": 1, "hits": 1},
                    "Quiz": {"total": 1, "hits": int(name == "b")},
                },
            }
            for name in ("a", "b")
        }
        self.addCleanup(insights.observations.cache_clear)
        with patch.object(insights.full, "record", side_effect=answer):
            ranks = insights.rankings({"scores": scores}, 16)
        self.assertEqual(ranks[""]["scope"], "engine")
        self.assertEqual(ranks[""]["rows"][0]["name"], "b")
        self.assertAlmostEqual(ranks[""]["rows"][0]["speed"], 20 / 1.5)
        self.assertEqual(ranks["C"]["rows"][0]["name"], "a")
        self.assertEqual(ranks["C"]["rows"][0]["speed"], 20)

    def test_package_rollover_and_resume(self):
        with patch.object(monitor, "value", return_value=10000000):
            self.assertEqual(
                monitor.joules(
                    [Path("a"), Path("b")], [9000000, 1000000], [1000000, 2000000]
                ),
                3,
            )
        a = {"joules": 1200, "tokens": 4800, "seconds": 60}
        b = {"joules": 2400, "tokens": 2400, "seconds": 30}
        result = monitor.combine_energy([a, b])
        self.assertEqual(
            (result["wh"], result["watts"], result["efficiency"]), (1, 40, 2)
        )
        self.assertIsNone(monitor.combine_energy([a, None]))
