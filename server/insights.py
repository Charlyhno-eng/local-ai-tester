"""Benchmark identity and rankings derived from recorded measurements."""

import hashlib
import json
import re
from functools import lru_cache
from math import isfinite
from pathlib import Path

import full

QUANT = re.compile(
    r"(?<![a-z0-9])((?:UD[-_])?(?:I?Q[0-9]+(?:_[A-Z0-9]+)*|TQ[12]_0|BF16|F16|F32))(?![a-z0-9])",
    re.IGNORECASE,
)


def identify(name, config, revision):
    path = Path(config.get("model", ""))
    meta = {"revision": revision}
    split = re.fullmatch(r"(.+)-[0-9]{5}-of-([0-9]{5})", path.stem)
    stem = split[1] if split else path.stem
    for text in (stem, name.partition(" — ")[0]):
        match = QUANT.search(text)
        if match:
            family = re.sub(
                r"[ .·_-]+", " ", text[: match.start()] + " " + text[match.end() :]
            ).strip()
            if family:
                meta.update(family=family.casefold(), quant=match[1].upper())
                break
    try:
        # Keep large GGUF files out of memory. A replacement invalidates the baseline.
        files = [path]
        if split:
            count = int(split[2])
            if not 1 <= count <= 1024:
                return meta
            files = [
                path.with_name(f"{stem}-{i:05d}-of-{count:05d}{path.suffix}")
                for i in range(1, count + 1)
            ]
        key = []
        for file in files:
            if not file.is_file():
                return meta
            info = file.stat()
            key.append([str(file.resolve()), info.st_size, info.st_mtime_ns])
        meta.update(
            weights=hashlib.sha256(json.dumps(key).encode()).hexdigest(),
            size=round(sum(item[1] for item in key) / 2**30, 4),
        )
    except OSError:
        pass
    return meta


def protocol(rows):
    digest = hashlib.sha256(json.dumps(rows, sort_keys=True).encode())
    for module in ("suites.py", "grader.py", "cgrader.py", "runner.py"):
        digest.update(Path(__file__).with_name(module).read_bytes())
    return digest.hexdigest()


def reading(answer, cpu, ram):
    """Average CPU by elapsed time and keep the largest sampled RAM value."""
    elapsed = weighted = peak = 0
    for point in answer.get("samples", []):
        duration = point.get("interval", 1)
        usage, memory = point.get(cpu), point.get(ram)
        if usage is None or memory is None or not 0 <= usage <= 100 or memory <= 0:
            continue
        peak = max(peak, memory)
        if duration > 0:
            elapsed += duration
            weighted += duration * usage
    return (weighted, elapsed, peak) if elapsed else None


@lru_cache(maxsize=24)
def observations(directory, history, name, total):
    # Reports are immutable. Keep only the numbers needed for comparison.
    items = {}
    for i in range(1, total + 1):
        a = full.record({"history": history}, name, i)
        if not a or a.get("hit") is None:
            continue
        engine = reading(a, "engineCpu", "engineRam")
        host = reading(a, "cpu", "ram")
        if not (host or engine):
            continue
        rate = a.get("rate") or 0
        tokens = max(0, a.get("tokens", 0) - 1) if rate > 0 and isfinite(rate) else 0
        items[i] = {
            "category": a["category"],
            "engine": engine,
            "host": host,
            "hit": a["hit"],
            "tokens": tokens,
            "seconds": tokens / rate if tokens else 0,
        }
    return items


def compare(scores, items, indices, category, ram):
    parts = {
        name: score["breakdown"].get(category) if category else score
        for name, score in scores.items()
    }
    parts = {name: part for name, part in parts.items() if part and part["total"]}
    if not parts:
        return None
    # Compare exactly the same questions and the same sensor scope for every model.
    scope = (
        "engine"
        if indices and all(items[name][i]["engine"] for name in parts for i in indices)
        else "host"
    )
    shared = [i for i in indices if all(items[name][i][scope] for name in parts)]
    rows = []
    for name in parts:
        values = [items[name][i] for i in shared]
        seconds = sum(x["seconds"] for x in values)
        if not seconds or not ram:
            break
        samples = [x[scope] for x in values]
        rows.append(
            {
                "name": name,
                "quality": sum(x["hit"] for x in values) / len(values),
                "speed": sum(x["tokens"] for x in values) / seconds,
                "cpu": sum(x[0] for x in samples) / sum(x[1] for x in samples),
                "ram": max(x[2] for x in samples),
            }
        )
    if len(rows) != len(parts):
        # Raw scores are useful even when there is no fair hardware comparison.
        raw = [
            {"name": name, "quality": s["hits"] / s["total"]}
            for name, s in parts.items()
        ]
        return {
            "rows": sorted(raw, key=lambda row: row["quality"], reverse=True),
            "count": 0,
        }
    fastest = max(row["speed"] for row in rows)
    for row in rows:
        row["rank"] = (
            70 * row["quality"]
            + 15 * row["speed"] / fastest
            + 7.5 * (1 - row["cpu"] / 100)
            + 7.5 * max(0, 1 - row["ram"] / ram)
        )
    rows.sort(key=lambda r: (r["rank"], r["quality"]), reverse=True)
    return {"rows": rows, "scope": scope, "count": len(shared)}


def rankings(report, ram):
    scores = report["scores"]
    items = {
        name: observations(full.directory, s["history"], name, s["total"])
        if s.get("history")
        else {}
        for name, s in scores.items()
    }
    if not items:
        return {}
    common = set.intersection(*(set(model) for model in items.values()))
    categories = dict.fromkeys(k for s in scores.values() for k in s["breakdown"])
    grouped = {key: [] for key in ["", *categories]}
    for i in sorted(common):
        labels = {model[i]["category"] for model in items.values()}
        if len(labels) == 1 and (category := labels.pop()) in categories:
            grouped[category].append(i)
            grouped[""].append(i)
    return {
        key: compare(scores, items, indices, key, ram)
        for key, indices in grouped.items()
    }
