import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
import engine
from cgrader import exercises, grade_c
from monitor import Monitor


class Lab(unittest.TestCase):
    def test_c(self):
        for solution in ["return x*(x+1)/2;", "int n=0;while(x)n+=x--;return n;"]:
            self.assertTrue(
                grade_c(exercises[0], "int solve(int x){" + solution + "}")[0]
            )
        for solution in ["int solve(int x){return 1;}", "bad code"]:
            self.assertFalse(grade_c(exercises[0], solution)[0])
        task = next(t for t in exercises if t["group"] == "Lists")
        self.assertTrue(
            grade_c(
                task,
                "int solve(int *x,int n){int s=0;for(int i=0;i<n;i++)if(x[i]%2==0)s+=x[i];return s;}",
            )[0]
        )

    def test_standard_library(self):
        from grader import grade

        from data.questions import tasks

        case = next(t for t in exercises if "C copy including" in t["question"])
        self.assertTrue(
            grade_c(
                case,
                "#include <string.h>\nint solve(const char *x) { return strlen(x)+1; }",
            )[0]
        )
        case = next(
            t for t in tasks if "greatest common divisor of a and b" in t["question"]
        )
        self.assertTrue(
            grade(case, "from math import gcd\ndef solve(x): return gcd(*x)")[0]
        )

    def test_settings(self):
        with (
            TemporaryDirectory() as d,
            patch.object(engine, "settings", Path(d) / "settings.json"),
            patch.object(engine, "profiles", {}),
            patch.object(engine, "thread_limits", {}),
            patch.object(engine, "engines", {}),
        ):
            root = Path(d)
            (root / "src/app").mkdir(parents=True)
            data = {
                "name": "Example",
                "root": d,
                "module": "module.so",
                "model": str(root / "weights.gguf"),
            }
            with self.assertRaises(ValueError):
                engine.configure(data)
            for path in ["src/app/engine_module.h", "module.so", "weights.gguf"]:
                (root / path).touch()
            engine.configure(data)
            self.assertIn("Example", engine.engines)
            self.assertTrue(engine.settings.is_file())
            baseline = engine.profiles.copy()
            data["old"] = "Example"
            for value in [-1, True, 1.5, "2", engine.max_threads + 1]:
                with self.assertRaises(ValueError):
                    engine.configure(dict(data, threads=value))
            engine.configure(dict(data, threads=1))
            self.assertEqual(engine.profiles, baseline)
            self.assertEqual(engine.engines["Example"].keywords["threads"], 1)
            self.assertEqual(
                json.loads(engine.settings.read_text())["Example"]["threads"], 1
            )
            engine.configure(dict(data, threads=0))
            self.assertEqual(engine.thread_limits["Example"], 0)

    def test_engine_process(self):
        import os
        import time

        monitor = Monitor({})
        self.assertNotIn("engineRam", monitor.hardware())
        monitor.pid = os.getpid()
        first = monitor.hardware()
        self.assertGreater(first["engineRam"], 0)
        time.sleep(0.04)
        sample = monitor.hardware()
        self.assertIn("ram", sample)
        self.assertIn("cpu", sample)
        self.assertTrue(0 <= sample["engineCpu"] <= 100)

    def test_monitor(self):
        with Monitor({}) as monitor:

            def ask(p, m):
                ask.live(5, 2, 0.25, 20)
                return "A", 5, 2, 0.25, False

            monitor.ask(ask, "", "P")
            monitor.ask(ask, "", "Q")
        self.assertEqual(monitor.metrics["prefill"], 80)
        self.assertEqual(monitor.metrics["tokens"], 10)
        self.assertEqual(monitor.metrics["first"], 250)
        self.assertEqual(len(monitor.times), 1)
