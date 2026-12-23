import json
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
import app
import full


class FullBenchmark(unittest.TestCase):
    def test_refresh_historical_refusals(self):
        old = [{"suite": "Quiz"}, {"suite": "Refusals", "kind": "Boundary"}, {"suite": "C"}]
        for percent in (10, 100):
            updated = full.refresh_refusals(old, percent)
            self.assertEqual(len(updated), 2 + percent // 2)
            self.assertEqual([updated[0], updated[-1]], [old[0], old[-1]])
            self.assertTrue(all("expected" in row for row in updated[1:-1]))
        self.assertIn("kind", old[1])

    def test_samples_are_nested_and_proportional(self):
        rows = full.questions()
        previous = set()
        for percent in (10, 30, 50, 70, 100):
            subset = full.sample_rows(rows, percent)
            self.assertEqual(full.sample_rows(rows, percent), subset)
            self.assertEqual(len(subset), 1550 * percent // 100)
            self.assertEqual(
                {k: len(v) for k, v in full.grouped_indices(subset).items()},
                {k: n * percent // 100 for k, n in app.sizes.items()},
            )
            counts = [0] * 4
            for row in subset:
                if row["suite"] == "Instruction comprehension":
                    counts[row["choices"].index(row["expected"])] += 1
            self.assertLessEqual(max(counts) - min(counts), 1)
            current = {id(r) for r in subset}
            self.assertTrue(previous < current)
            previous = current
        for invalid in (0, 25, True, "100"):
            with self.assertRaises(ValueError):
                full.sample_rows(rows, invalid)

    def test_poll_only_fetches_changed_reports_and_visible_charts(self):
        state = {
            "full": {"reports": [{"id": "current"}]},
            "library": {},
            "series": [{"cpu": 14}],
            "review": [],
        }
        with patch.object(app, "state", state):
            cached = json.loads(app.snapshot("summary", "current", False))
            self.assertNotIn("reports", cached["full"])
            self.assertEqual(cached["series"], [])
            updated = json.loads(app.snapshot("summary", "old", True))
            self.assertEqual(updated["full"]["reports"], state["full"]["reports"])
            self.assertEqual(updated["series"], state["series"])

    def test_resume_and_preserve(self):
        rows = full.questions()
        self.assertEqual(len(rows), 1550)
        queue = ["first", "second", "third"]
        calls = []
        sessions = []
        active = []
        state = {
            "full": {"reports": [], "pending": None},
            "stop": False,
            "total": 1550,
            "review": [],
        }

        def engine(name):
            @contextmanager
            def open_engine():
                self.assertFalse(active)
                active.append(name)
                sessions.append(name)

                def ask(p, m):
                    if m != "P":
                        calls.append(name)
                    return ("A.", 2, 5, 0.1, False)

                try:
                    yield ask
                finally:
                    active.pop()

            return open_engine

        def evaluate(row, suite, answer, limited):
            if len(calls) == 1925:
                state["stop"] = True
            return suite != "C", "Graded"

        with (
            TemporaryDirectory() as d,
            patch.object(full, "directory", Path(d)),
            patch.object(app, "state", state),
            patch.object(app, "engines", {k: engine(k) for k in queue}),
            patch.object(app, "evaluate", evaluate),
            patch.object(app, "check_c"),
            patch.object(app, "check_sandbox"),
        ):
            state["full"]["pending"] = full.prepare(None, queue, {}, rows)
            app.run(queue, rows, "Full", [])
            self.assertFalse(full.load()["reports"])
            state["full"] = full.load()
            pending = state["full"]["pending"]
            self.assertEqual(pending["done"], 1925)
            with self.assertRaises(ValueError):
                full.prepare(pending, queue, {}, rows[:-1])
            state.update(stop=False, review=[])
            app.run(queue, rows, "Full", [])
            self.assertEqual(calls, [name for name in queue for _ in range(1550)])
            self.assertEqual(sessions, ["first", "second", "second", "third"])
            results = full.load()
            self.assertIsNone(results["pending"])
            for score in results["reports"][0]["scores"].values():
                self.assertEqual((score["hits"], score["total"]), (1300, 1550))
                self.assertEqual(score["breakdown"]["Refusals"]["hits"], 50)
            full.save(full.prepare(None, queue, {}, rows))
            self.assertEqual(full.load()["reports"], results["reports"])

    def test_pause_mid_answer_then_resume_at_787(self):
        rows = full.questions()
        queue = ["model"]
        job = full.prepare(None, queue, {}, rows)
        job.update(done=786, partial={"done": 786, "hits": 735})
        state = {"full": {"pending": job}, "stop": False, "total": 1550, "review": []}
        prompts = []

        @contextmanager
        def engine():
            def ask(prompt, mode):
                if mode != "P":
                    self.assertEqual(mode, "c")
                    prompts.append(prompt)
                    if len(prompts) in (1, 3):
                        state["stop"] = True
                return "partial", 1024, 10, 0.1, True

            yield ask

        with (
            TemporaryDirectory() as d,
            patch.object(full, "directory", Path(d)),
            patch.object(app, "state", state),
            patch.object(app, "engines", {"model": engine}),
            patch.object(app, "evaluate", return_value=(False, "Invalid")) as grade,
        ):
            full.save(job)
            app.measure("model", rows, "Full", [])
            self.assertEqual(full.load()["pending"]["done"], 786)
            grade.assert_not_called()
            state.update(stop=False, full=full.load())
            app.measure("model", rows, "Full", [])
            saved = full.load()["pending"]
            self.assertEqual(saved["done"], 787)
            self.assertEqual(saved["partial"]["hits"], 735)
            self.assertEqual(saved["partial"]["truncated"], 1)
            grade.assert_called_once()
            self.assertEqual(
                prompts, [app.prompt(rows[i], "C") for i in (786, 786, 787)]
            )

    def test_replay_prompts_are_distinct_and_keep_the_public_task(self):
        for row in (full.questions()[300], full.questions()[600]):
            row["expected"] = ["PRIVATE_REFERENCE"]
            variants = [
                app.replay_prompt(row, row["suite"], compact, retry)
                for compact in (True, False)
                for retry in (True, False)
            ]
            self.assertEqual(len(set(variants)), 4)
            for variant in variants:
                self.assertIn(row["question"], variant)
                self.assertIn(row.get("signature", "def solve(x):"), variant)
                self.assertNotIn("PRIVATE_REFERENCE", variant)

    def test_resume_pins_cpu_preference(self):
        calls = []

        @contextmanager
        def factory(threads=1):
            calls.append(threads)
            yield object()

        with (
            patch.object(app, "engines", {"model": factory}),
            patch.object(app, "thread_limits", {"model": 1}),
        ):
            for job in (None, {}, {"threads": {"model": 2}}):
                with app.session("model", job):
                    pass
        self.assertEqual(calls, [1, 0, 2])

    def test_selective_replay_and_retry_preserve_baseline(self):
        rows = full.questions()[600:602]
        queue = ["target", "other"]
        state = {"full": {"reports": []}, "stop": False, "total": 2, "review": []}
        calls = []

        @contextmanager
        def engine():
            def ask(question, mode):
                if mode == "P":
                    return "", 64, 5, 0.1, True
                calls.append((question, mode, ask.budget))
                limited = rows[0]["question"] in question and (
                    ask.budget == 1024 or mode == "c"
                )
                return "short" if limited else "complete", 20, 10, 0.1, limited

            yield ask

        with (
            TemporaryDirectory() as d,
            patch.object(full, "directory", Path(d)),
            patch.object(app, "state", state),
            patch.object(app, "engines", dict.fromkeys(queue, engine)),
            patch.object(
                app, "evaluate", side_effect=lambda r, t, a, l: (not l, "graded")
            ),
            patch.object(app, "check_c"),
            patch.object(app, "check_sandbox"),
        ):
            job = full.prepare(None, queue, {}, rows)
            job.update(autoRetry=True, budget=1024)
            state["full"]["pending"] = job
            app.run(queue, rows, "Full", [])
            original = full.load()["reports"][0]
            self.assertEqual(original["scores"]["target"]["truncated"], 1)
            self.assertEqual(len(calls), 6)
            calls.clear()
            job = full.rerun(original, "target", {}, rows, True)
            job.update(autoRetry=True, budget=2048)
            full.save(job)
            state.update(full=full.load(), review=[])
            app.run(job["queue"], rows, "Full", [])
            latest, prior = full.load()["reports"]
            self.assertEqual(prior, original)
            self.assertEqual(latest["scores"]["other"], prior["scores"]["other"])
            self.assertEqual([(m, b) for _, m, b in calls], [("x", 2048)])
            score = latest["scores"]["target"]
            self.assertEqual(score["budgets"], [1024, 2048])
            self.assertTrue(score["replayed"])
            self.assertEqual(
                (score["hits"], score["truncated"], score["retried"]), (2, 0, 0)
            )
            records = full.answers(score, "target")
            self.assertEqual(records[0]["attempts"], [])
            self.assertEqual(records[0]["answer"], "complete")
            self.assertEqual(
                records[1], full.answers(prior["scores"]["target"], "target")[1]
            )
            with self.assertRaises(ValueError):
                full.rerun(latest, "target", {}, rows, True)
            with self.assertRaises(ValueError):
                full.rerun(latest, "target", {}, rows[::-1], False)

    def test_new_category_preserves_legacy_and_indexed_results(self):
        rows = full.questions()[:2]
        models = ["legacy", "modern"]
        with TemporaryDirectory() as d, patch.object(full, "directory", Path(d)):
            job = full.prepare(None, models, {}, rows)
            full.catalog(job["id"], rows)
            app.library.write(
                full.directory / f"manifest-{job['id']}.json",
                full.manifest(rows, {}, models),
            )
            for model in models:
                job["scores"][model] = {
                    "hits": 1,
                    "total": 2,
                    "truncated": 0,
                    "breakdown": {"Quiz": {"hits": 1, "total": 2}},
                }
            job["scores"]["modern"]["history"] = job["id"]

            def archive(run, model, i, cat):
                full.archive(
                    run,
                    {
                        "model": model,
                        "index": i,
                        "answer": str(i),
                        "category": cat,
                        "tokens": 4,
                        "rate": 3,
                        "first": 0.2,
                        "limited": False,
                    },
                )

            for i in [1, 2]:
                archive(job["id"], "modern", i, "Quiz")
            original = full.finish(job)
            new = [dict(rows[0], suite="Extra"), *rows]
            with self.assertRaises(ValueError):
                full.category_job(original, "Extra", {}, new[:-1])
            update = full.category_job(original, "Extra", {}, new)
            self.assertEqual(update["total"], 2)
            full.catalog(update["id"], new)
            for model in models:
                archive(update["id"], model, 1, "Extra")
                update["scores"][model] = {
                    "hits": 1,
                    "total": 1,
                    "budget": 1024,
                    "autoRetry": True,
                    "truncated": 0,
                    "history": update["id"],
                    "breakdown": {"Extra": {"hits": 1, "total": 1}},
                }
            merged = full.finish(update)
            self.assertEqual(full.load()["reports"][-1], original)
            for score in merged["scores"].values():
                self.assertEqual((score["hits"], score["total"]), (2, 3))
            self.assertIsNone(app.publication.questions(merged, {"index": 2})["legacy"])
            self.assertEqual(
                app.publication.questions(merged, {"index": 3})["modern"]["answer"], "2"
            )
            self.assertEqual(
                app.publication.questions(merged, {"index": 1})["legacy"]["category"],
                "Extra",
            )
            self.assertEqual(
                full.rerun(merged, "fourth", {}, new, False)["queue"], ["fourth"]
            )
