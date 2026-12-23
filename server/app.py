import json
import os
import secrets
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

os.chdir(Path(__file__).resolve().parents[1])
sys.path.insert(0, os.getcwd())

import engine as adapters
import full
import hardware
import insights
import library
import monitor as sensors
import publication
from bank import bank
from cgrader import check_c
from engine import configure, engines, missing, profiles, thread_limits
from grader import check_sandbox
from monitor import Monitor
from suites import core, evaluate, modes, prompt, select, sizes

folder = Path(".local")
folder.mkdir(exist_ok=True)
file = folder / "scores.json"
scores = json.loads(file.read_text()) if file.exists() else {}
archive = folder / "library.json"
state = {
    "system": hardware.snapshot(),
    "library": library.load(archive),
    "full": full.load(),
    "groups": {g: len(v) for g, v in bank.items() if g in core},
    "engines": list(engines),
    "sizes": sizes,
    "profiles": profiles,
    "arena": None,
    "busy": False,
    "scores": scores,
    "review": [],
}
full.register(state["full"]["reports"], profiles)
speed_prompt = "Explain how a solar eclipse happens in 200 words."


active = None


def cancel_active():
    ask = active
    if ask and hasattr(ask, "cancel"):
        ask.cancel()


@contextmanager
def session(engine, job=None):
    global active
    options = {}
    if job is not None:
        # Resume with the saved setting. Older checkpoints used automatic selection.
        saved = job.get("threads", {}).get(engine, 0)
        if saved != thread_limits.get(engine, 0):
            options["threads"] = saved
    with engines[engine](**options) as ask:
        active = ask
        try:
            yield ask
        finally:
            active = None


def replay_prompt(row, task, compact, retry=False):
    """Use only the public specification, never grader feedback or hidden inputs."""
    if compact:
        signature = row["signature"] if task == "C" else "def solve(x):"
        language = "C11" if task == "C" else "Python 3"
        rules = (
            "For arrays n is the length. Return 1 for true and 0 for false."
            if task == "C"
            else "Use built-ins or math, collections, itertools, statistics, functools, re or string."
        )
        instruction = (
            "Minimize code length. Use loops instead of enumerating cases."
            if retry
            else "Write a concise implementation in under 15 lines."
        )
        return (
            f"{language} programming exercise. {instruction} No comments.\n"
            f"{row['question']}\nFunction: {signature}\n{rules}\n"
            "Return only the code block."
        )
    original = prompt(row, task)
    if retry:
        return (
            "Implement this task directly in one code block. "
            "Use a minimal standard library solution without comments.\n"
            + row["question"]
            + "\n"
            + original.removesuffix(row["question"]).strip()
        )
    return (
        original
        + " Return one compact code block. No analysis, comments or examples. Use at most 30 lines."
    )


def measure(engine, rows, suite, groups):
    job = state["full"]["pending"] if suite == "Full" else None
    partial = job["partial"] if job else {}
    offset = partial.get("done", 0)
    peak_engine = partial.get("peakEngineRam", 0)
    if job:
        config = profiles.get(engine, {})
        identity = insights.identify(engine, config, adapters.revision(config))
        protocol = insights.protocol(rows)
        if (
            offset
            and partial.get("identity")
            and (partial["identity"] != identity or partial.get("protocol") != protocol)
        ):
            raise ValueError(
                "The engine, model or grader changed during this run. Restore it or restart."
            )
        if offset and not partial.get("identity"):
            identity = {}
        prior_energy = partial.get("energy")

        def consumption():
            if offset and not prior_energy:
                return None
            return monitor.consumption(prior_energy)

    hits = partial.get("hits", 0)
    decoded = partial.get("decoded", 0)
    truncated = partial.get("truncated", 0)
    retried = partial.get("retried", 0)
    budgets = set(partial.get("budgets", []))
    peak_ram = partial.get("peakRam", 0)
    latency = partial.get("latency", 0.0)
    decode_time = partial.get("decode_time", 0.0)
    breakdown = partial.get("breakdown", {})
    state.update(
        done=offset,
        hits=hits,
        breakdown=breakdown,
        truncated=truncated,
        ttft=round(1000 * latency / offset, 1) if offset else None,
        tps=round(decoded / decode_time, 2) if decode_time else None,
    )
    with Monitor(state) as monitor, session(engine, job) as ask:
        if state["stop"]:
            return
        _, length, speed, delay, _ = monitor.ask(ask, speed_prompt, "P")
        if state["stop"]:
            return
        started = time.monotonic()
        state.update(
            probing=False,
            generation={
                "tokens": length,
                "tps": round(speed, 2) if speed else None,
                "ttft": round(delay * 1000, 1),
            },
        )
        for done, row in enumerate(rows[offset:], offset + 1):
            if state["stop"]:
                return
            task = row["suite"] if job else suite
            state.update(current=row["question"], task=task)
            mode = modes[task].lower() if job else modes[task]
            question = prompt(row, task)
            cached = None
            if job and job.get("reuse"):
                cached = json.loads(
                    full.answer_file(job["reuse"], engine, done).read_text()
                )
                if cached["limited"]:
                    cached = None
            if cached:
                question = cached["question"]
                answer = cached["answer"]
                tokens, rate, first = cached["tokens"], cached["rate"], cached["first"]
                limited, hit, verdict = False, cached["hit"], cached["verdict"]
                attempts = cached.get("attempts", [])
            else:
                if job:
                    began = monitor.start_capture()
                attempts = []
                if job:
                    ask.budget = job.get("budget", 1024)
                # Previously capped answers already exhausted the unconstrained prompt.
                if job and job.get("reuse") and task in ("C", "Python"):
                    mode = "x" if task == "C" else "y"
                    question = replay_prompt(row, task, job.get("compactRetry"))
                answer, tokens, rate, first, limited = monitor.ask(ask, question, mode)
                if state["stop"]:
                    return
                if job and limited and task in ("C", "Python") and job.get("autoRetry"):
                    attempts.append(
                        {
                            "question": question,
                            "answer": answer,
                            "tokens": tokens,
                            "rate": rate,
                            "first": first,
                        }
                    )
                    if job.get("reuse"):
                        question = replay_prompt(
                            row, task, job.get("compactRetry"), retry=True
                        )
                    else:
                        question += " Output a single short code block. No comments, no examples, no reasoning. Use simple loops."
                    state.update(task=task + " · Retry")
                    answer, tokens, rate, first, limited = monitor.ask(
                        ask, question, "x" if task == "C" else "y"
                    )
                    if state["stop"]:
                        return
                hit, verdict = evaluate(row, task, answer, limited)
                if job and task == "Refusals" and "kind" in row:
                    hit = verdict != "Unclear" and hit == (row["kind"] == "Boundary")
            hits += hit
            monitor.metrics["accuracy"] = round(100 * hits / done, 1)
            truncated += limited
            retried += bool(attempts)
            peak_ram = max(peak_ram, monitor.metrics.get("ram", 0))
            latency += first
            if rate > 0 and tokens > 1:
                decoded += tokens - 1
                decode_time += (tokens - 1) / rate
            category = (
                task
                if job
                else row.get("kind", row.get("group", row.get("topic", suite)))
            )
            if job:
                breakdown = {key: value.copy() for key, value in breakdown.items()}
            bucket = breakdown.setdefault(
                category, {"hits": 0, "total": 0, "unclear": 0}
            )
            bucket["total"] += 1
            bucket["hits"] += hit
            bucket["unclear"] += verdict == "Unclear"
            if task == "Refusals" and "expected" in row:
                bucket["refused"] = bucket.get("refused", 0) + (
                    verdict == "Refusal detected"
                )
            review = {
                "index": done,
                "tokens": tokens,
                "hit": hit,
                "title": row["question"],
                "question": question,
                "answer": answer,
                "verdict": verdict,
                "limited": limited,
                "category": category,
                "model": engine,
            }
            if not job:
                state["review"].append(review)
            if job:
                entry = dict(
                    review,
                    tokens=tokens,
                    rate=rate,
                    first=first,
                    attempts=attempts,
                )
                if cached:
                    entry = cached
                else:
                    samples = monitor.finish_capture()
                    peak_ram = max(peak_ram, max(p["ram"] for p in samples))
                    for point in samples:
                        point["interval"] = round(max(0, point["seconds"] - began), 3)
                        began = point["seconds"]
                    entry.update(
                        samples=samples,
                        metrics=monitor.metrics.copy(),
                        budget=ask.budget,
                    )
                budgets.add(entry.get("budget", 0))
                full.archive(job["id"], entry)
            elapsed = time.monotonic() - started
            state.update(
                done=done,
                hits=hits,
                breakdown=breakdown,
                truncated=truncated,
                remaining=round(elapsed * (len(rows) - done) / (done - offset)),
                ttft=round(1000 * latency / done, 1),
                tps=round(decoded / decode_time, 2) if decode_time else None,
            )
            if job:
                peak_engine = max(peak_engine, monitor.metrics.get("peakEngineRam", 0))
                partial = {
                    "peakEngineRam": peak_engine,
                    "identity": identity,
                    "protocol": protocol,
                    "energy": consumption(),
                    "hits": hits,
                    "done": done,
                    "decoded": decoded,
                    "retried": retried,
                    "budgets": sorted(budgets),
                    "peakRam": peak_ram,
                    "truncated": truncated,
                    "latency": latency,
                    "decode_time": decode_time,
                    "breakdown": breakdown,
                }
                updated = dict(
                    job, partial=partial, done=len(job["scores"]) * len(rows) + done
                )
                full.save(updated)
                job.update(updated)
    if state["stop"]:
        return
    result = {
        k: state[k]
        for k in (
            "hits",
            "total",
            "ttft",
            "tps",
            "generation",
            "breakdown",
            "truncated",
        )
    }
    result.update(suite=suite, groups=groups, signature="2026-12-v2")
    if job:
        result.update(
            history=job["id"],
            energy=consumption(),
            peakEngineRam=max(peak_engine, monitor.metrics.get("peakEngineRam", 0)),
            identity=identity,
            protocol=protocol,
            budgets=sorted(budgets),
            module=Path(profiles.get(engine, {}).get("module", "")).name,
            replayed=bool(job.get("reuse")),
            threads=job.get("threads", {}).get(engine, 0),
            budget=job.get("budget", 1024),
            retried=retried,
            peakRam=peak_ram,
            autoRetry=job.get("autoRetry", False),
        )
    if hasattr(ask, "load"):
        result["metrics"] = monitor.metrics.copy()
    return result


def reset(engine, index):
    state.update(
        engine=engine,
        position=index,
        task="",
        probing=True,
        generation=None,
        hits=0,
        ttft=None,
        tps=None,
        done=0,
        current="",
        remaining=None,
        breakdown={},
        truncated=0,
    )


def run(queue, rows, suite, groups):
    results = {}
    try:
        if suite == "Arena":
            for index, engine in enumerate(queue, 1):
                if state["stop"]:
                    break
                reset(engine, index)
                with Monitor(state) as monitor, session(engine) as ask:
                    state["probing"] = False
                    answer, _, _, _, limited = monitor.ask(ask, rows[0], "C")
                if state["stop"]:
                    break
                state["arena"]["answers"].append(
                    {
                        "name": engine,
                        "answer": answer,
                        "limited": limited,
                        "metrics": monitor.metrics.copy(),
                    }
                )
            if len(state["arena"]["answers"]) == len(queue):
                save_round(state["arena"])
            return
        job = state["full"]["pending"] if suite == "Full" else None
        if suite == "C" or (job and any(r["suite"] == "C" for r in rows)):
            check_c()
        if suite == "Python" or (job and any(r["suite"] == "Python" for r in rows)):
            check_sandbox()
        for index, engine in enumerate(queue, 1):
            if state["stop"]:
                break
            if job and engine in job["scores"]:
                continue
            reset(engine, index)
            result = measure(engine, rows, suite, groups)
            if result and job:
                updated = dict(
                    job, scores={**job["scores"], engine: result}, partial={}
                )
                full.save(updated)
                job.update(updated)
            elif result:
                library.write(file, {**scores, engine: result})
                scores[engine] = result
                results[engine] = result
        if job and len(job["scores"]) == len(queue):
            report = full.finish(job)
            state["full"] = {
                "pending": None,
                "reports": [report, *state["full"]["reports"]],
            }
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        if not state["stop"]:
            state["error"] = str(exc)
    finally:
        try:
            if results:
                updated = library.record(state["library"], results)
                run_entry = updated["runs"][0]
                run_entry["hasAnswers"] = True
                library.write(
                    library.answer_path(archive, run_entry),
                    [a for a in state["review"] if a["model"] in results],
                )
                save_library(updated)
        except OSError as exc:
            state["error"] = f"Could not archive results. {exc}"
        finally:
            state.update(busy=False, current="")


def model_insights():
    reports = state["full"]["reports"]
    if not reports:
        return {}
    report = reports[0]
    ram = next(
        (
            int(line.split()[1]) / 2**20
            for line in sensors.read("/proc/meminfo").splitlines()
            if line.startswith("MemTotal:")
        ),
        0,
    )
    return insights.rankings(report, ram)


def save_library(data):
    library.write(archive, data)
    state["library"] = data


def save_round(arena, ratings=None):
    data = state["library"]
    rounds = data.get("rounds", [])
    entry = dict(arena, before=data.get("ratings", {}))
    if ratings is not None:
        entry["after"] = ratings
        data = dict(data, ratings=ratings)
    save_library(
        dict(data, rounds=[entry, *(r for r in rounds if r["id"] != arena["id"])])
    )


def snapshot(cursor="", reports_id=None, monitor=True):
    data = state.copy()
    packages = sensors.packages()
    data["powerStatus"] = (
        "No CPU package counter"
        if not packages
        else "CPU energy counter unreadable"
        if any(sensors.value(path / "energy_uj") is None for path in packages)
        else "CPU package counters available"
    )
    data["library"] = {k: v for k, v in state["library"].items() if k != "rounds"}
    # Long runs can produce megabytes of source code. Poll only new answers.
    if cursor == "summary":
        data["review"] = []
        for field in ("scores", "groups", "current", "selected", "breakdown"):
            data.pop(field, None)
        if not monitor and "series" in data:
            data["series"] = []
        reports = data["full"]["reports"]
        pending = data["full"].get("pending")
        data["full"] = {
            "pending": {
                k: pending.get(k)
                for k in ("source", "queue", "done", "total", "partial", "budget")
            }
            if pending
            else None
        }
        if reports_id != (reports[0]["id"] if reports else "empty"):
            data["full"]["reports"] = reports
        data["library"] = {"ratings": state["library"].get("ratings", {})}
    token, _, count = cursor.partition(":")
    if (
        token == data.get("reviewToken")
        and count.isdecimal()
        and len(count) < 10
        and int(count) <= len(data["review"])
    ):
        data["reviewOffset"] = int(count)
        data["review"] = data["review"][int(count) :]
    data["missing"] = {k: missing(**cfg) for k, cfg in profiles.items()}
    arena = state.get("arena")
    if arena and arena["blind"] and arena["winner"] is None:
        data["arena"] = {
            **arena,
            "answers": [
                {"answer": a["answer"], "limited": a["limited"]}
                for a in arena["answers"]
            ],
        }
        data.update(engine="Anonymous", queue=["Anonymous"] * len(state["queue"]))
    return json.dumps(data).encode()


def vote(index):
    a = state["arena"]
    if (
        not a
        or a["winner"] is not None
        or len(a["answers"]) != len(state["queue"])
        or not -1 <= index < len(a["answers"])
    ):
        raise ValueError
    ratings = state["library"].get("ratings", {}).copy()
    if index >= 0:
        winner = a["answers"][index]["name"]
        current = ratings.get(winner, 1200)
        for other in a["answers"]:
            loser = other["name"]
            if winner == loser:
                continue
            base = ratings.get(loser, 1200)
            delta = round(
                32 / (1 + 10 ** ((current - base) / 400)) / (len(a["answers"]) - 1)
            )
            ratings[loser] = base - delta
            ratings[winner] = ratings.get(winner, current) + delta
    save_round(dict(a, winner=index), ratings)
    a["winner"] = index


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, mime="application/json"):
        self.send_response(200)
        self.send_header(
            "Content-Type",
            mime
            if mime.startswith("image/") or mime == "application/pdf"
            else mime + "; charset=utf-8",
        )
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api":
            return self.reply(
                snapshot(
                    self.headers.get("X-Review-Cursor", ""),
                    self.headers.get("X-Reports-Id"),
                    self.headers.get("X-Monitor") != "off",
                )
            )
        pages = {
            "/": ("index.html", "text/html"),
            "/app.js": ("web/app.js", "text/javascript"),
            "/insights.js": ("web/insights.js", "text/javascript"),
            "/lab.js": ("web/lab.js", "text/javascript"),
            "/marked.js": ("web/vendor/marked.js", "text/javascript"),
            "/purify.js": ("web/vendor/purify.js", "text/javascript"),
            "/assets/logo.png": ("web/assets/logo.png", "image/png"),
            "/style.css": ("web/style.css", "text/css"),
        }
        if self.path not in pages:
            return self.send_error(404)
        path, mime = pages[self.path]
        self.reply(Path(path).read_bytes(), mime)

    def do_POST(self):
        host = self.headers.get("Host")
        if (
            host
            not in (
                f"127.0.0.1:{self.server.server_port}",
                f"localhost:{self.server.server_port}",
            )
            or self.headers.get("Origin", "http://" + host) != "http://" + host
        ):
            return self.send_error(403)
        if self.headers.get("Content-Type") != "application/json":
            return self.send_error(403)
        if self.path == "/stop" and state["busy"]:
            state["stop"] = True
            cancel_active()
        elif self.path == "/clear" and not state["busy"]:
            state["review"] = []
        elif self.path in (
            "/insights",
            "/rounds",
            "/questions",
            "/pdf",
            "/run",
            "/full",
            "/history",
            "/settings",
            "/vote",
            "/arena",
            "/organize",
            "/delete-folder",
            "/remove",
        ) and (
            not state["busy"]
            or self.path in ("/insights", "/rounds", "/history", "/questions", "/pdf")
        ):
            try:
                length = int(self.headers["Content-Length"])
                if length <= 0 or (self.path != "/arena" and length > 8192):
                    raise ValueError
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise TypeError
                if self.path == "/rounds":
                    active_round = state.get("arena") or {}
                    rounds = [
                        r
                        for r in state["library"].get("rounds", [])
                        if r["winner"] is not None or r["id"] != active_round.get("id")
                    ]
                    start = max(0, int(data.get("page", 0))) * 10
                    return self.reply(
                        json.dumps(
                            {"items": rounds[start : start + 10], "total": len(rounds)}
                        ).encode()
                    )
                if self.path == "/insights":
                    return self.reply(json.dumps(model_insights()).encode())
                if self.path in ("/questions", "/pdf"):
                    selected = next(
                        (
                            r
                            for r in state["full"]["reports"]
                            if r["id"] == data.get("report")
                        ),
                        None,
                    )
                    if not selected and (data.get("report") or self.path == "/pdf"):
                        raise ValueError
                    try:
                        if self.path == "/pdf":
                            document = publication.pdf(selected, data)
                            if data.get("preview"):
                                bundle = publication.preview(document)
                                if bundle:
                                    return self.reply(json.dumps(bundle).encode())
                            return self.reply(document, "application/pdf")
                        return self.reply(
                            json.dumps(publication.questions(selected, data)).encode()
                        )
                    except ValueError as exc:
                        return self.reply(json.dumps({"problem": str(exc)}).encode())
                if self.path == "/settings":
                    try:
                        configure(data)
                    except ValueError as exc:
                        return self.reply(json.dumps({"problem": str(exc)}).encode())
                    state["engines"] = list(engines)
                    return self.reply(snapshot(self.headers.get("X-Review-Cursor", "")))
                if self.path == "/vote":
                    vote(int(data["index"]))
                    return self.reply(snapshot(self.headers.get("X-Review-Cursor", "")))
                if self.path == "/history" and data.get("standalone"):
                    entry = next(
                        (
                            r
                            for r in state["library"]["runs"]
                            if r["id"] == data["standalone"] and r.get("hasAnswers")
                        ),
                        None,
                    )
                    if not entry:
                        raise ValueError
                    return self.reply(library.answer_path(archive, entry).read_bytes())
                if self.path in ("/history", "/full") and data.get("report"):
                    report = next(
                        (
                            r
                            for r in state["full"]["reports"]
                            if r["id"] == data["report"]
                        ),
                        None,
                    )
                    if not report or (
                        self.path == "/history"
                        and data.get("model") not in report["scores"]
                    ):
                        raise ValueError
                    if self.path == "/history":
                        model = data["model"]
                        items = full.answers(report["scores"][model], model)
                        return self.reply(json.dumps(items).encode())
                if self.path == "/history":
                    raise ValueError
                if self.path == "/full":
                    previous = (
                        state["full"]["pending"] if not data.get("restart") else None
                    )
                    queue = (
                        previous["queue"]
                        if previous
                        else [
                            k
                            for k in engines
                            if k not in profiles or not missing(**profiles[k])
                        ]
                    )
                    if data.get("report"):
                        if state["full"]["pending"]:
                            raise ValueError
                        queue = (
                            list(report["scores"])
                            if data.get("category")
                            else [data["model"]]
                        )
                    elif not previous and "models" in data:
                        requested = data["models"]
                        if not isinstance(requested, list) or not requested:
                            raise ValueError
                        queue = [k for k in queue if k in requested]
                        if len(queue) != len(requested):
                            raise ValueError
                    if any(
                        k not in engines or (k in profiles and missing(**profiles[k]))
                        for k in queue
                    ):
                        return self.reply(
                            json.dumps(
                                {
                                    "problem": "Restore missing profiles in Settings or restart the full benchmark."
                                }
                            ).encode()
                        )
                    rows = full.questions()
                    try:
                        context = previous or (report if data.get("report") else data)
                        percent = context.get("samplePercent", 100)
                        historical = bool(
                            (previous or data.get("report"))
                            and context.get("historical")
                        )
                        if historical or (
                            previous and previous.get("newQuestionsOnly")
                        ):
                            rows = full.catalog(context["id"])
                        else:
                            rows = full.sample_rows(rows, percent)
                        all_rows = rows
                        category = (
                            previous.get("category")
                            if previous
                            else data.get("category")
                        )
                        if category:
                            if not previous and not data.get("report"):
                                raise ValueError("Select a completed benchmark first.")
                            if historical and not previous and category == "Refusals":
                                rows = full.refresh_refusals(rows, percent)
                            base = previous["source"] if previous else report["id"]
                            known = {r["suite"] for r in full.catalog(base)}
                            all_rows = [
                                r
                                for r in rows
                                if r["suite"] in known or r["suite"] == category
                            ]
                            rows = [r for r in rows if r["suite"] == category]
                            if previous:
                                if (
                                    full.prepare(None, queue, profiles, all_rows)[
                                        "signature"
                                    ]
                                    != previous["combined"]
                                ):
                                    raise ValueError(
                                        "Restore the benchmark configuration before resuming."
                                    )
                                job = full.prepare(previous, queue, profiles, rows)
                            else:
                                job = full.category_job(
                                    report, category, profiles, all_rows
                                )
                        elif data.get("report"):
                            job = full.rerun(
                                report,
                                data["model"],
                                profiles,
                                rows,
                                data.get("limitedOnly"),
                            )
                        else:
                            job = full.prepare(previous, queue, profiles, rows)
                        if not previous:
                            job.update(samplePercent=percent, historical=historical)
                            budget = data.get("budget", 1024)
                            if (
                                budget not in (1024, 2048, 3072)
                                or type(budget) is not int
                            ):
                                raise ValueError("Choose a supported token budget.")
                            job.update(
                                budget=budget,
                                system=hardware.snapshot(),
                                autoRetry=True,
                                threads={k: thread_limits.get(k, 0) for k in queue},
                            )
                            models = list(
                                dict.fromkeys(
                                    [
                                        *(
                                            report["scores"]
                                            if data.get("report")
                                            else []
                                        ),
                                        *queue,
                                    ]
                                )
                            )
                            full.catalog(job["id"], all_rows)
                            library.write(
                                full.directory / f"manifest-{job['id']}.json",
                                full.manifest(all_rows, profiles, models),
                            )
                    except ValueError as exc:
                        return self.reply(json.dumps({"problem": str(exc)}).encode())
                    full.save(job)
                    state["full"]["pending"] = job
                    suite, groups = "Full", []
                elif self.path == "/arena":
                    queue = list(dict.fromkeys(data["models"]))
                    question = data["question"].strip()
                    if (
                        len(queue) < 2
                        or not question
                        or "\0" in question
                        or any(k not in engines for k in queue)
                    ):
                        raise ValueError
                    blind = bool(data["blind"])
                    if blind:
                        secrets.SystemRandom().shuffle(queue)
                    state["arena"] = {
                        "question": question,
                        "blind": blind,
                        "id": secrets.token_hex(16),
                        "date": datetime.now().astimezone().isoformat(),
                        "answers": [],
                        "winner": None,
                    }
                    suite, groups, rows = "Arena", [], [question]
                else:
                    if self.path != "/run":
                        old = state["library"]["runs"]
                        save_library(library.edit(state["library"], self.path, data))
                        kept = {r["id"] for r in state["library"]["runs"]}
                        for entry in old:
                            if entry.get("hasAnswers") and entry["id"] not in kept:
                                library.answer_path(archive, entry).unlink(
                                    missing_ok=True
                                )
                        return self.reply(
                            snapshot(self.headers.get("X-Review-Cursor", ""))
                        )
                    engine = data["engine"]
                    suite = data.get("suite", "Quiz")
                    selected = set(data.get("groups", []))
                    groups = (
                        [g for g in bank if g in selected] if suite == "Quiz" else []
                    )
                    count = int(data["count"])
                    rows = select(suite, groups, count)
                    queue = (
                        [
                            name
                            for name in engines
                            if name not in profiles or not missing(**profiles[name])
                        ]
                        if engine == "all"
                        else [engine]
                    )
                    if not queue:
                        return self.reply(
                            json.dumps(
                                {"problem": "Connect a model in Settings first."}
                            ).encode()
                        )
                if not rows or any(key not in engines for key in queue):
                    raise ValueError
            except OSError:
                return self.send_error(500)
            except (KeyError, ValueError, TypeError, AttributeError):
                return self.send_error(400)
            if suite != "Arena":
                state["arena"] = None
            resume = suite == "Full" and state.get("reviewToken") == job["id"]
            reset(queue[0], 1)
            state.update(
                busy=True,
                suite=suite,
                selected=groups,
                queue=queue,
                total=len(rows),
                stop=False,
                error="",
                review=state["review"] if resume else [],
                reviewToken=job["id"] if suite == "Full" else secrets.token_hex(16),
            )
            Thread(target=run, args=(queue, rows, suite, groups), daemon=True).start()
        else:
            return self.send_error(409)
        self.reply(snapshot(self.headers.get("X-Review-Cursor", "")))


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8765), Handler)
    print("http://127.0.0.1:8765", flush=True)
    # Block on the listening socket between requests.
    while True:
        server.handle_request()
