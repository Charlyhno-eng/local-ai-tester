import hashlib
import json
import os
import subprocess
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

os.chdir(Path(__file__).resolve().parents[1])
import library
from bank import bank
from engine import engines
from grader import check_sandbox
from suites import evaluate, modes, prompt, select, sizes

folder = Path(".local")
folder.mkdir(exist_ok=True)
file = folder / "scores.json"
scores = json.loads(file.read_text()) if file.exists() else {}
archive = folder / "library.json"
state = {
    "library": library.load(archive),
    "groups": {g: len(v) for g, v in bank.items()},
    "engines": list(engines),
    "sizes": sizes,
    "busy": False,
    "scores": scores,
    "review": [],
}
speed_prompt = "Explain how a solar eclipse happens in 200 words."


def measure(engine, rows, suite, groups):
    hits = decoded = truncated = 0
    latency = decode_time = 0.0
    breakdown = {}
    with engines[engine]() as ask:
        _, length, speed, delay, _ = ask(speed_prompt, "P")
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
        for done, row in enumerate(rows, 1):
            if state["stop"]:
                return
            state["current"] = row["question"]
            answer, tokens, rate, first, limited = ask(prompt(row, suite), modes[suite])
            if state["stop"]:
                return
            hit, verdict = evaluate(row, suite, answer, limited)
            hits += hit
            truncated += limited
            latency += first
            if rate > 0 and tokens > 1:
                decoded += tokens - 1
                decode_time += (tokens - 1) / rate
            category = row.get("kind", row.get("group", suite))
            bucket = breakdown.setdefault(
                category, {"hits": 0, "total": 0, "unclear": 0}
            )
            bucket["total"] += 1
            bucket["hits"] += hit
            bucket["unclear"] += verdict == "Unclear"
            question = prompt(row, suite) if suite == "Quiz" else row["question"]
            state["review"].append(
                {
                    "index": done,
                    "hit": hit,
                    "title": row["question"],
                    "question": question,
                    "answer": answer,
                    "verdict": verdict,
                    "limited": limited,
                    "category": category,
                    "model": engine.split(" ·")[0],
                }
            )
            elapsed = time.monotonic() - started
            state.update(
                done=done,
                hits=hits,
                breakdown=breakdown,
                truncated=truncated,
                remaining=round(elapsed * (len(rows) - done) / done),
                ttft=round(1000 * latency / done, 1),
                tps=round(decoded / decode_time, 2) if decode_time else None,
            )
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
    result.update(suite=suite, groups=groups)
    if suite == "Custom":
        result["signature"] = hashlib.sha256(
            json.dumps(rows, sort_keys=True).encode()
        ).hexdigest()
    return result


def reset(engine, index):
    state.update(
        engine=engine,
        position=index,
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
        if suite == "Python":
            check_sandbox()
        for index, engine in enumerate(queue, 1):
            if state["stop"]:
                break
            reset(engine, index)
            result = measure(engine, rows, suite, groups)
            if result:
                library.write(file, {**scores, engine: result})
                scores[engine] = result
                results[engine] = result
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        state["error"] = str(exc)
    finally:
        try:
            if results:
                save_library(library.record(state["library"], results))
        except OSError as exc:
            state["error"] = f"Could not archive results. {exc}"
        finally:
            state.update(busy=False, current="")


def save_library(data):
    library.write(archive, data)
    state["library"] = data


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, mime="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api":
            return self.reply(json.dumps(state).encode())
        pages = {
            "/": ("index.html", "text/html"),
            "/app.js": ("web/app.js", "text/javascript"),
            "/style.css": ("web/style.css", "text/css"),
        }
        if self.path not in pages:
            return self.send_error(404)
        path, mime = pages[self.path]
        self.reply(Path(path).read_bytes(), mime)

    def do_POST(self):
        if self.headers.get("Content-Type") != "application/json":
            return self.send_error(403)
        if self.path == "/stop" and state["busy"]:
            state["stop"] = True
        elif self.path == "/clear" and not state["busy"]:
            state["review"] = []
        elif (
            self.path in ("/run", "/organize", "/question", "/remove")
            and not state["busy"]
        ):
            try:
                length = int(self.headers["Content-Length"])
                if not 0 < length <= 8192:
                    raise ValueError
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise TypeError
                if self.path != "/run":
                    save_library(library.edit(state["library"], self.path, data))
                    return self.reply(json.dumps(state).encode())
                engine = data["engine"]
                suite = data.get("suite", "Quiz")
                selected = set(data.get("groups", []))
                groups = [g for g in bank if g in selected] if suite == "Quiz" else []
                count = int(data["count"])
                if suite == "Custom" and count > 0:
                    pool = state["library"]["questions"]
                    groups = list(
                        dict.fromkeys(
                            q["group"] for q in pool if q["group"] in selected
                        )
                    )
                    rows = [q for q in pool if q["group"] in groups][:count]
                else:
                    rows = select(suite, groups, count)
                queue = list(engines) if engine == "all" else [engine]
                if not rows or any(key not in engines for key in queue):
                    raise ValueError
            except OSError:
                return self.send_error(500)
            except (KeyError, ValueError, TypeError):
                return self.send_error(400)
            reset(queue[0], 1)
            state.update(
                busy=True,
                suite=suite,
                selected=groups,
                queue=queue,
                total=len(rows),
                stop=False,
                error="",
                review=[],
            )
            Thread(target=run, args=(queue, rows, suite, groups), daemon=True).start()
        else:
            return self.send_error(409)
        self.reply(json.dumps(state).encode())


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8765), Handler)
    print("http://127.0.0.1:8765", flush=True)
    server.serve_forever()
