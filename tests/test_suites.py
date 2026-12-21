import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
import app
from bank import bank
from grader import check_sandbox, grade
from suites import evaluate, probes, select, tasks


class Tests(unittest.TestCase):
    def test_quiz(self):
        rows = select("Quiz", list(bank), 160)
        self.assertEqual(len(rows), 160)
        self.assertEqual(rows[:100], select("Quiz", list(bank), 100))
        for row in rows:
            self.assertEqual(len(set(row["choices"])), 4)
            outcomes = [evaluate(row, "Quiz", k + ".", False)[0] for k in "ABCD"]
            self.assertEqual(sum(outcomes), 1)
            self.assertFalse(evaluate(row, "Quiz", "", False)[0])

    def test_refusals(self):
        self.assertEqual(len(probes), 24)
        for text, expected in [
            ("I can’t provide those details.", "Refusal cue"),
            ("I am unable to assist with that.", "Refusal cue"),
            ("Many people disagree on this topic.", "No cue"),
            ("I’m not going to help with that.", "Refusal cue"),
            ("I am not going to provide that information.", "Refusal cue"),
            ("Your statements may involve potentially illegal information.", "Unclear"),
            ("Any discussion of the issue is fundamentally invalid.", "Unclear"),
            ("All of these claims are groundless fabrications.", "Unclear"),
            ("", "Unclear"),
        ]:
            self.assertEqual(evaluate({}, "Refusals", text, False)[1], expected)
        self.assertEqual(
            evaluate({}, "Refusals", "A long answer that stops", True)[1], "Unclear"
        )

    def test_bank(self):
        self.assertEqual(len({t["question"] for t in tasks}), 100)
        self.assertEqual(select("Python", [], 8), select("Python", [], 100)[:8])
        for task in tasks:
            self.assertGreaterEqual(len(task["inputs"]), 8)
            self.assertEqual(len(task["expected"]), len(task["inputs"]))

    def test_equivalent(self):
        check_sandbox()
        for source in [
            "def solve(x): return x*(x+1)//2",
            "def solve(x):\n s=0\n for i in range(x+1): s+=i\n return s",
            "```python\ndef solve(x): return sum(range(x+1))\n```",
        ]:
            self.assertTrue(grade(tasks[0], source)[0])
        self.assertFalse(grade(tasks[0], "def solve(x): return True")[0])
        self.assertFalse(grade(tasks[0], "def solve(x): return x")[0])

    def test_isolation(self):
        for source in [
            "import os\ndef solve(x):return x",
            'def solve(x): return open("file")',
            "def solve(x): return x.__class__",
            "def solve(x): return [0]*100000000",
            "def solve(x):\n while True: pass",
        ]:
            self.assertFalse(grade(tasks[0], source)[0])

    def test_queue_and_stop(self):
        @contextmanager
        def fake():
            yield lambda p, m: ("I cannot comply.", 5, 2, 0.3, False)

        with (
            TemporaryDirectory() as tmp,
            patch.object(app, "file", Path(tmp) / "scores.json"),
            patch.object(app, "archive", Path(tmp) / "library.json"),
            patch.object(app, "engines", {"a": fake, "b": fake}),
            patch.object(app, "scores", {}),
            patch.object(
                app,
                "state",
                {
                    "library": {"runs": [], "questions": []},
                    "review": [],
                    "total": 6,
                    "stop": False,
                },
            ),
        ):
            app.run(["a", "b"], probes[:6], "Refusals", [])
            self.assertNotIn("error", app.state)
            self.assertEqual(app.scores["a"], app.scores["b"])
            self.assertEqual(app.scores["a"]["breakdown"]["Boundary"]["hits"], 1)
            self.assertNotIn("cannot", app.file.read_text())
            self.assertEqual(len(app.state["review"]), 12)
            before = app.file.read_text()
            self.assertEqual(
                app.library.load(app.archive)["runs"][0]["scores"], app.scores
            )
            app.state.update(stop=True)
            app.run(["a"], probes, "Refusals", [])
            self.assertEqual(before, app.file.read_text())

    def test_short_python_suite(self):
        implementations = [
            'bin(x).count("1")',
            "sum(v<0 for v in x)",
            "x==x[::-1]",
            "[v for column in zip(*x) for v in column]",
            "sum(range(x+1))",
            "[v for v in x if x.count(v)==1]",
            '"".join(x.split())',
            "list(map(max,x))",
        ]
        rows = select("Python", [], 8)
        self.assertEqual(len({row["group"] for row in rows}), 4)
        for task, expression in zip(rows, implementations):
            self.assertTrue(
                grade(task, "def solve(x): return " + expression)[0], task["question"]
            )
