"""Resumable, model-major benchmarks with immutable completed reports."""

import hashlib
import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import library
from bank import bank
from monitor import combine_energy
from suites import sample_order, select, sizes

directory = Path(".local/full")


def questions():
    return [
        {**row, "suite": suite}
        for suite, n in sizes.items()
        for row in select(suite, list(bank), n)
    ]


def sample_rows(rows, percent):
    """Use nested, reproducible samples with proportional topic coverage."""
    if type(percent) is not int or percent not in (10, 30, 50, 70, 100):
        raise ValueError("Choose a supported sample percentage.")
    if percent == 100:
        return rows
    selected = set()
    for suite, indices in grouped_indices(rows).items():
        order = sample_order(suite, [rows[i - 1] for i in indices])
        count = max(1, (len(indices) * percent + 50) // 100)
        selected.update(indices[index] for index in order[:count])
    return [rows[i - 1] for i in sorted(selected)]


def load():
    checkpoint = directory / "pending.json"
    job = json.loads(checkpoint.read_text()) if checkpoint.exists() else None
    reports = [json.loads(p.read_text()) for p in directory.glob("report-*.json")]
    reports.sort(key=lambda r: r["date"], reverse=True)
    if job and any(r["id"] == job["id"] for r in reports):
        job = None
    return {"pending": job, "reports": reports}


def prepare(previous, queue, profiles, rows):
    if not queue:
        raise ValueError("No available profiles. Check Settings.")
    signature = hashlib.sha256(
        json.dumps([rows, {k: profiles.get(k) for k in queue}], sort_keys=True).encode()
    ).hexdigest()
    if previous:
        if signature != previous["signature"]:
            raise ValueError(
                "The tests or profiles have changed. Restore the original configuration or restart the full benchmark."
            )
        return previous
    return {
        "id": uuid4().hex,
        "signature": signature,
        "queue": queue,
        "total": len(rows) * len(queue),
        "done": 0,
        "scores": {},
        "partial": {},
    }


def save(job):
    directory.mkdir(parents=True, exist_ok=True)
    library.write(directory / "pending.json", job)


def finish(job):
    report = {
        "id": job["id"],
        "date": datetime.now().astimezone().isoformat(),
        "scores": job["scores"],
        "signature": job["signature"],
    }
    report["energy"] = combine_energy([s.get("energy") for s in job["scores"].values()])
    for field in ("samplePercent", "historical"):
        if field in job:
            report[field] = job[field]
    if job.get("system"):
        report["system"] = job["system"]
    if job.get("source"):
        source = json.loads((directory / f"report-{job['source']}.json").read_text())
        report.update(
            scores={**source["scores"], **job["scores"]},
            signature=source["signature"],
            source=source["id"],
            rerun=job["queue"][0],
            limitedOnly=bool(job.get("reuse")),
        )
        if job.get("category"):
            report.update(
                scores=merge_category(job, source),
                signature=job["combined"],
                category=job["category"],
            )
            report["categoryScores"] = job["scores"]
            report.pop("rerun")
        elif job.get("combined"):
            report["signature"] = job["combined"]
    library.write(directory / ("report-" + job["id"] + ".json"), report)
    (directory / "pending.json").unlink(missing_ok=True)
    return report


def answer_file(run_id, model, index):
    key = hashlib.sha256(model.encode()).hexdigest()
    return directory / "answers" / run_id / key / f"{index}.json"


def archive(run_id, item):
    path = answer_file(run_id, item["model"], item["index"])
    path.parent.mkdir(parents=True, exist_ok=True)
    library.write(path, item)


def answers(score, model):
    if not score.get("history"):
        raise ValueError("This report contains aggregate scores only.")
    return [
        json.loads(answer_file(score["history"], model, i).read_text())
        for i in range(1, score["total"] + 1)
    ]


def rerun(report, model, profiles, rows, limited):
    if model not in report["scores"] and limited:
        raise ValueError("Unknown model.")
    baseline = prepare(None, list(report["scores"]), profiles, rows)
    if baseline["signature"] != report["signature"]:
        raise ValueError(
            "Restore the original profiles and question bank before rerunning."
        )
    job = prepare(None, [model], profiles, rows)
    job["source"] = report["id"]
    if model not in report["scores"]:
        job["combined"] = prepare(None, [*report["scores"], model], profiles, rows)[
            "signature"
        ]
    if limited:
        score = report["scores"][model]
        if (
            score.get("incomplete")
            or not score.get("truncated")
            or not score.get("history")
        ):
            raise ValueError(
                "No archived truncated answers. Run this model in full first."
            )
        job["reuse"] = score["history"]
        if report.get("limitedOnly") and report.get("rerun") == model:
            job["compactRetry"] = True
    return job


def manifest(rows, profiles, models):
    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()

    return {
        "profiles": {m: digest(profiles.get(m)) for m in models},
        "suites": {
            k: digest([r for r in rows if r["suite"] == k])
            for k in dict.fromkeys(r["suite"] for r in rows)
        },
    }


def catalog(run, rows=None):
    path = directory / f"questions-{run}.json"
    if rows is not None:
        directory.mkdir(parents=True, exist_ok=True)
        library.write(path, rows)
    return json.loads(path.read_text()) if path.exists() else []


def register(reports, profiles):
    rows = None
    for report in reports:
        if (directory / f"questions-{report['id']}.json").is_file():
            continue
        if rows is None:
            rows = questions()
        if (
            prepare(None, list(report["scores"]), profiles, rows)["signature"]
            == report["signature"]
        ):
            catalog(report["id"], rows)
            library.write(
                directory / f"manifest-{report['id']}.json",
                manifest(rows, profiles, report["scores"]),
            )


def refresh_refusals(rows, percent):
    """Replace only the old refusal block in an otherwise historical catalog."""
    suite = "Refusals"
    current = [{**r, "suite": suite} for r in select(suite, [], sizes[suite])]
    start = next((i for i, row in enumerate(rows) if row["suite"] == suite), len(rows))
    kept = [row for row in rows if row["suite"] != suite]
    return kept[:start] + sample_rows(current, percent) + kept[start:]


def category_job(report, category, profiles, rows):
    models = list(report["scores"])
    path = directory / f"manifest-{report['id']}.json"
    if not path.exists() or not catalog(report["id"]):
        raise ValueError("This benchmark has no verified question catalog.")
    old = json.loads(path.read_text())
    current = manifest(rows, profiles, models)
    if (
        category not in current["suites"]
        or old["profiles"] != current["profiles"]
        or any(
            old["suites"].get(k) != current["suites"].get(k)
            for k in set(old["suites"]) | set(current["suites"])
            if k != category
        )
    ):
        raise ValueError("Profiles or questions outside this category have changed.")
    subset = [r for r in rows if r["suite"] == category]
    job = prepare(None, models, profiles, subset)
    job.update(
        category=category,
        source=report["id"],
        combined=prepare(None, models, profiles, rows)["signature"],
    )
    return job


def record(score, model, index):
    if score.get("history"):
        path = answer_file(score["history"], model, index)
        if path.exists():
            return json.loads(path.read_text())


def timings(items):
    valid = [a for a in items if a["rate"] and a["tokens"] > 1]
    decoded = sum(a["tokens"] - 1 for a in valid)
    seconds = sum((a["tokens"] - 1) / a["rate"] for a in valid)
    return {
        "tps": round(decoded / seconds, 2) if seconds else None,
        "ttft": round(1000 * sum(a["first"] for a in items) / len(items), 1)
        if items
        else None,
    }


def grouped_indices(rows):
    groups = {}
    for i, r in enumerate(rows, 1):
        groups.setdefault(r["suite"], []).append(i)
    return groups


def merge_category(job, source):
    category = job["category"]
    rows = catalog(job["id"])
    prior = catalog(source["id"])
    merged = {}
    for model, new in job["scores"].items():
        old = source["scores"][model]
        parts = {**old["breakdown"], **new["breakdown"]}
        parts = {k: parts[k] for k in dict.fromkeys(r["suite"] for r in rows)}
        # Bind prior answers by suite so an insertion can shift global indices.
        keep = {k: iter(indices) for k, indices in grouped_indices(prior).items()}
        fresh = iter(answers(new, model))
        items = []
        history = job["id"] + "-merged"
        for i, row in enumerate(rows, 1):
            if row["suite"] == category:
                item = next(fresh)
            else:
                item = record(old, model, next(keep[row["suite"]]))
            if item:
                archive(history, dict(item, index=i))
                items.append(item)
        complete = len(items) == len(rows)
        result = {
            "suite": "Full",
            "history": history,
            "incomplete": not complete,
            "breakdown": parts,
            "total": len(rows),
            "hits": sum(p["hits"] for p in parts.values()),
            "budget": new["budget"],
            "budgets": sorted({a.get("budget", 0) for a in items}),
            "threads": new.get("threads"),
            "module": new.get("module"),
            "identity": new.get("identity", {}),
            "peakEngineRam": max(
                old.get("peakEngineRam", 0), new.get("peakEngineRam", 0)
            ),
            "autoRetry": new["autoRetry"],
            "truncated": None,
            "retried": None,
            "ttft": None,
            "tps": None,
            "segments": {
                **old.get(
                    "segments", {k: old.get("history") for k in old["breakdown"]}
                ),
                category: job["id"],
            },
        }
        if new.get("metrics"):
            result["metrics"] = new["metrics"]
        if complete:
            result.update(
                timings(items),
                truncated=sum(a["limited"] for a in items),
                retried=sum(bool(a.get("attempts")) for a in items),
            )
        elif category not in old["breakdown"] and old.get("truncated") is not None:
            result["truncated"] = old["truncated"] + new["truncated"]
        merged[model] = result
    return merged
