"""Local PDF production. Only escaped labels and numeric measurements enter TeX."""

import itertools
import subprocess
import tempfile
import unicodedata
from pathlib import Path

import full


def escape(value):
    label = (
        unicodedata.normalize("NFKD", str(value).replace("—", "-").replace("·", "/"))
        .encode("ascii", "ignore")
        .decode()
    )
    return "".join(
        c if c.isalnum() or c in " .,/-()+:" else "\\" + c if c in "_&%#$" else " "
        for c in label
    )


def questions(report, data):
    rows = full.catalog(report["id"]) if report else full.questions()
    if not rows:
        raise ValueError("Question catalog unavailable for this older report.")
    if "index" in data:
        i = int(data["index"])
        if not 1 <= i <= len(rows):
            raise ValueError("Invalid question")
        return (
            {
                name: full.record(score, name, i)
                for name, score in report["scores"].items()
            }
            if report
            else {}
        )
    selected = [
        {
            "index": i,
            "title": r["question"],
            "category": r["suite"],
            "topic": r.get("group", r.get("topic", "")),
            "choices": r.get("choices", []),
        }
        for i, r in enumerate(rows, 1)
        if (not data.get("category") or r["suite"] == data["category"])
        and data.get("search", "").casefold() in r["question"].casefold()
    ]
    start = max(0, int(data.get("page", 0))) * 20
    return {"total": len(selected), "rows": selected[start : start + 20]}


def derive(score, model, categories):
    parts = [score["breakdown"][c] for c in categories]
    hits = sum(p["hits"] for p in parts)
    total = sum(p["total"] for p in parts)
    items = [
        a
        for i in range(1, score["total"] + 1)
        if (a := full.record(score, model, i)) and a["category"] in categories
    ]
    samples = (
        [p for a in items for p in a.get("samples", [])]
        if len(items) == total and all(a.get("samples") for a in items)
        else []
    )
    stats = {}
    if len(items) == total:
        stats = full.timings(items)
        stats["truncated"] = sum(a["limited"] for a in items)
    elif total == score["total"]:
        stats = score
    return hits, total, stats, samples


def series(samples, key, ceiling):
    values = [(p["time"], p[key]) for p in samples if p.get(key) is not None]
    if len(values) < 2:
        return r"\textit{No recorded series.}\par"
    start, end = values[0][0], values[-1][0]
    span = max(0.01, end - start)
    # Downsample the drawing only. Retain the peak of each time bin.
    bins = {}
    for t, v in values:
        x = round(410 * (t - start) / span)
        bins[x] = max(v, bins.get(x, 0))
    dots = "".join(
        rf"\put({x},{42 * v / ceiling:.2f}){{\line(0,1){{1.5}}}}"
        for x, v in bins.items()
    )
    points = [(x, 42 * v / ceiling) for x, v in bins.items()]
    lines = "".join(
        rf"\Line({x},{y:.2f})({u},{v:.2f})"
        for (x, y), (u, v) in itertools.pairwise(points)
    )
    return rf"""\begin{{picture}}(420,51)
    \color{{gray}}\put(0,0){{\line(1,0){{410}}}}\put(0,42){{\line(1,0){{410}}}}
    \color{{teal}}{lines or dots}\end{{picture}}\par
    \footnotesize 0 to {span:.1f} s of sampled work \hfill Peak {max(bins.values()):.2f} \quad Mean {sum(v for _, v in values) / len(values):.2f}\par\medskip"""


def source(report, data):
    models = list(dict.fromkeys(data["models"]))
    cats = list(dict.fromkeys(data["categories"]))
    include = set(data["include"])
    if not models or not cats or not include:
        raise ValueError("Choose models, categories and sections.")
    out = [
        r"""\documentclass[10pt,a4paper]{article}
\usepackage[margin=24mm]{geometry}
\usepackage{booktabs,longtable,xcolor,pict2e}
\definecolor{ink}{HTML}{182540}
\definecolor{teal}{HTML}{008875}
\renewcommand{\familydefault}{\sfdefault}
\setlength{\parindent}{0pt}
\setlength{\unitlength}{1pt}
\renewcommand{\arraystretch}{1.35}
\begin{document}\color{ink}\raggedright
{\color{teal}\bfseries LOCAL AI TESTER \hfill BENCHMARK REPORT}\par
\rule{\linewidth}{1pt}\par\bigskip
{\Huge\bfseries Model evaluation}\par\medskip""",
        escape(report["date"][:19].replace("T", " "))
        + " / "
        + escape(report["id"][:10])
        + r"\par\medskip",
        "Selected categories / " + escape(", ".join(cats)) + r"\par\bigskip",
    ]
    rows = [(m, *derive(report["scores"][m], m, cats)) for m in models]
    rows.sort(key=lambda r: -r[1] / r[2])
    for i, (m, *_) in enumerate(rows, 1):
        out.append(rf"\textbf{{M{i:02}}} \quad {escape(m)}\par")
    if "scores" in include:
        out.append(
            r"\section*{Accuracy} One point per correct answer. Unclear responses receive zero credit.\par\bigskip"
        )
        for cat in [None, *cats]:
            out.append(
                r"\medskip\textbf{" + escape(cat or "All selected questions") + r"}\par"
            )
            for i, (m, h, n, *_) in enumerate(rows, 1):
                if cat:
                    part = report["scores"][m]["breakdown"][cat]
                    h, n = part["hits"], part["total"]
                out.append(
                    rf"\makebox[32pt][l]{{M{i:02}}}\makebox[260pt][l]{{\color{{teal}}\rule{{{250 * h / n:.2f}pt}}{{7pt}}}} {h}/{n} \hfill \textbf{{{100 * h / n:.1f}\%}}\par"
                )
    if "speed" in include:
        out.append(r"""\section*{Inference}
\begin{longtable}{lrrrrr}\toprule Model & tok/s & TTFT (ms) & Truncated & RAM (GiB) & CPU (\%) \\ \midrule\endhead""")
        for i, (m, h, n, s, samples) in enumerate(rows, 1):

            def mean(key, samples=samples):
                vals = [p[key] for p in samples if p.get(key) is not None]
                return round(sum(vals) / len(vals), 2) if vals else None

            vals = [
                s.get("tps"),
                s.get("ttft"),
                s.get("truncated"),
                mean("ram"),
                mean("cpu"),
            ]
            out.append(
                f"M{i:02} & "
                + " & ".join(str(v) if v is not None else "--" for v in vals)
                + r" \\"
            )
        out.append(r"""\bottomrule\end{longtable}
\small Decode throughput and mean first-token latency use retained attempts. RAM and CPU are host-wide sample means. A dash indicates missing measurements.\par""")
    if include & {"ram", "cpu", "rate"} and include & {"scores", "speed"}:
        out.append(
            r"\clearpage{\color{teal}\bfseries LOCAL AI TESTER \hfill RESOURCE PROFILE}\par\rule{\linewidth}{1pt}\par\bigskip"
        )
        for i, (m, *_) in enumerate(rows, 1):
            out.append(rf"\textbf{{M{i:02}}} \quad {escape(m)}\par")
    for key, label in [
        ("ram", "Host memory / GiB"),
        ("cpu", "Host CPU / percent"),
        ("rate", "Decode / tokens per second"),
    ]:
        if key not in include:
            continue
        if not any(p.get(key) is not None for *_, samples in rows for p in samples):
            out.append(
                r"\section*{"
                + label
                + r"}No recorded time series for this selection.\par"
            )

            def snapshot(model, key=key):
                score = report["scores"][model]
                if set(cats) == set(score["breakdown"]):
                    return score.get("metrics", {}).get(key)

            readings = [
                (i, snapshot(m))
                for i, (m, *_) in enumerate(rows, 1)
                if snapshot(m) is not None
            ]
            if readings and key != "rate":
                out.append(
                    r"Final host readings only. These individual samples do not measure peak or average use.\par\medskip"
                )
                limit = 100 if key == "cpu" else max(1, max(v for _, v in readings))
                for i, v in readings:
                    out.append(
                        rf"M{i:02} \quad {{\color{{teal}}\rule{{{250 * v / limit:.2f}pt}}{{6pt}}}} \quad {v}\par"
                    )
            continue
        ceiling = (
            100
            if key == "cpu"
            else max(
                [1]
                + [
                    p[key]
                    for *_, samples in rows
                    for p in samples
                    if p.get(key) is not None
                ]
            )
        )
        out.append(
            r"\section*{"
            + label
            + "}"
            + rf"Shared vertical scale from 0 to {ceiling:.2f}. Horizontal scales follow each model's active time.\par\medskip"
        )
        for i, (m, h, n, s, samples) in enumerate(rows, 1):
            elapsed = 0
            points = []
            for p in samples:
                elapsed += p["interval"]
                points.append(dict(p, time=elapsed))
            out.append(
                r"\begin{minipage}{\linewidth}"
                + rf"\textbf{{M{i:02}}} / {escape(m)}\par "
                + series(points, key, ceiling)
                + r"\end{minipage}\par\bigskip"
            )
    out.append(
        r"\bigskip\hrule\medskip\footnotesize Local AI Tester / Measurements reflect this host and the selected benchmark. Hardware traces show sampled work only.\par"
    )
    out.append(r"\end{document}")
    return "\n".join(out)


def pdf(report, data):
    tex = source(report, data)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "benchmark.tex"
        path.write_text(tex)
        try:
            subprocess.run(
                [
                    "pdflatex",
                    "-no-shell-escape",
                    "-halt-on-error",
                    "-interaction=batchmode",
                    path.name,
                ],
                cwd=tmp,
                timeout=45,
                stdout=subprocess.DEVNULL,
                check=True,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError(
                "PDF compilation failed. Check the TeX Live installation."
            ) from exc
        return path.with_suffix(".pdf").read_bytes()
