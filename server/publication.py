"""Local PDF production. Only escaped labels and numeric measurements enter TeX."""

import base64
import subprocess
import tempfile
import unicodedata
from itertools import accumulate
from pathlib import Path
from statistics import mean

import full
from hardware import snapshot as system_snapshot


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
    stats = {}
    if len(items) == total:
        stats = full.timings(items)
        stats["truncated"] = sum(a["limited"] for a in items)
    elif total == score["total"]:
        stats = score
    return hits, total, stats, items


PREAMBLE = r"""\documentclass[11pt,a4paper]{article}
\usepackage[margin=22mm,headheight=14pt]{geometry}
\usepackage[T1]{fontenc}
\usepackage{lmodern,booktabs,longtable,fancyhdr,pgfplots}
\pgfplotsset{compat=1.17}
\definecolor{ink}{HTML}{152742}
\definecolor{accent}{HTML}{036D70}
\definecolor{muted}{HTML}{485E76}
\pagestyle{fancy}\fancyhf{}
\fancyhead[L]{\sffamily\small\bfseries\color{accent}LOCAL AI TESTER}
\fancyhead[R]{\sffamily\small\color{muted}EXPERIMENTAL RESULTS}
\fancyfoot[R]{\sffamily\small\thepage}
\setlength{\parindent}{0pt}
\setlength{\parskip}{7pt}
\setlength{\tabcolsep}{4pt}
\linespread{1.09}
\raggedbottom
\renewcommand{\arraystretch}{1.5}
\newcounter{plot}
\newcommand{\plotcaption}[1]{\stepcounter{plot}\note{\textbf{Figure \theplot.} #1}}
\newcommand{\heading}[1]{\par\addvspace{11mm}{\sffamily\Large\bfseries #1\par}\nopagebreak\vspace{3mm}}
\newcommand{\note}[1]{\par{\small\color{muted}#1\par}}
\begin{document}\color{ink}
"""
COLORS = ["006FAB", "C44D12", "008567", "864DA6", "AB2863", "76621B"]
MARKS = ["*", "square*", "triangle*", "diamond*", "pentagon*", "+"]


def curve(traces, xlabel, ylabel, caption, opts=""):

    plot = [
        r"""\par\begin{minipage}{\linewidth}\centering
\begin{tikzpicture}
\begin{axis}[width=.96\linewidth,height=78mm,axis lines*=left,
axis line style={black!30},tick style={draw=none},ymajorgrids,
grid style={black!10},font=\small\sffamily,scaled ticks=false,
legend columns=1,legend style={/tikz/every even column/.append style={column sep=9pt},draw=none,font=\small\sffamily,at={(0.5,1.02)},anchor=south},
xlabel={"""
        + xlabel
        + "},ylabel={"
        + ylabel
        + "},"
        + opts
        + "]"
    ]
    for i, points in enumerate(traces):
        if not points:
            continue
        coords = " ".join(f"({x:.5f},{y:.5f})" for x, y in points)
        mark = MARKS[i % len(MARKS)]
        line = ["solid", "dashed", "dotted"][(i // len(COLORS)) % 3]
        step = max(1, len(points) // 9)
        plot.append(
            rf"\addplot+[color=m{i},{line},line width=1.35pt,mark={mark},mark repeat={step},mark size={3.5 if len(points) == 1 else 1.8}pt,mark options={{solid,fill=m{i}}}] coordinates {{{coords}}};\addlegendentry{{\csname legend{i}\endcsname}}"
        )
    plot.append(
        r"\end{axis}\end{tikzpicture}\par\raggedright\plotcaption{"
        + caption
        + r"}\end{minipage}\par"
    )
    return "\n".join(plot)


def distribution(items, key):
    vals = sorted(
        a[key] * (1000 if key == "first" else 1)
        for a in items
        if a.get(key) is not None
        and (key != "rate" or (a["tokens"] > 1 and a[key] > 0))
    )
    if not vals:
        return []
    return [(p, vals[round((len(vals) - 1) * p / 100)]) for p in range(1, 100)]


def trace(items, key):
    # Concatenate active intervals only, keeping partial coverage explicit.
    t = 0
    values = []
    for a in items:
        for sample in a.get("samples", []):
            t += sample["interval"]
            if sample.get(key) is not None:
                values.append((t, sample[key]))
    if len(values) <= 160:
        return values
    bins = {}
    for x, y in values:
        bins.setdefault(int(159 * x / max(0.001, t)), []).append((x, y))
    return [(mean(x for x, _ in b), mean(y for _, y in b)) for b in bins.values()]


def source(report, data):
    models = list(dict.fromkeys(data["models"]))
    cats = list(dict.fromkeys(data["categories"]))
    include = set(data["include"])
    if not models or not cats or not include:
        raise ValueError("Choose models, categories and sections.")
    scores = report["scores"]
    rows = [(m, *derive(scores[m], m, cats)) for m in models]
    rows.sort(key=lambda r: -r[1] / r[2])
    n = rows[0][2]
    unavailable = []
    for section, label in [
        ("progress", "cumulative accuracy"),
        ("latency", "latency"),
        ("rate", "throughput"),
        ("cpu", "CPU"),
        ("ram", "RAM"),
    ]:
        if section not in include:
            continue
        if section in {"cpu", "ram"}:
            available = any(
                sample.get(section) is not None
                for *_, items in rows
                for a in items
                for sample in a.get("samples", [])
            )
            snapshot = any(
                n == scores[m]["total"]
                and scores[m].get("metrics", {}).get(section) is not None
                for m, *_ in rows
            )
            if snapshot:
                continue
        elif section == "progress":
            available = any(len(items) == n for *_, items in rows)
        else:
            available = any(
                distribution(items, "rate" if section == "rate" else "first")
                for *_, items in rows
            )
        if not available:
            unavailable.append(label)
            include.remove(section)
    noun = "model" if len(rows) == 1 else "models"
    out = [
        PREAMBLE,
        r"\fancyfoot[L]{\small\sffamily\color{muted}Local model benchmark}",
        r"{\LARGE\bfseries Local language model benchmark}\par",
        rf"\textsf{{{len(rows)} {noun} \quad / \quad {n} questions per model \quad / \quad "
        + escape(", ".join(cats))
        + r"}\par",
        r"\heading{Models and inference engines}",
    ]
    names = [escape(m.partition(" — ")[0].replace(" · ", " ")) for m, *_ in rows]
    for i, (m, *_) in enumerate(rows):
        label = names[i]
        if names.count(label) > 1:
            label += f" (variant {names[:i].count(label) + 1})"
        engine = escape(m.partition(" — ")[2])
        out.append(rf"\expandafter\def\csname legend{i}\endcsname{{{label}}}")
        out.append(
            rf"\definecolor{{m{i}}}{{HTML}}{{{COLORS[i % len(COLORS)]}}}\textcolor{{m{i}}}{{\sffamily\bfseries {label}}}"
            + (r" \quad " + engine if engine else "")
            + r"\par"
        )
    out.append(r"\heading{Test system}")
    if not report.get("system"):
        out.append(
            r"\note{System recorded at export. The original run did not save its hardware configuration.}"
        )
    elif report.get("source"):
        out.append(
            r"\note{Configuration of the latest run. Reused answers may come from other systems.}"
        )
    for title, fields in (report.get("system") or system_snapshot()).items():
        values = [escape(k + ": " + v) for k, v in fields.items()]
        split = {"Platform": 2, "Processor": 1}.get(title, len(values))
        separator = r" \enspace / \enspace "
        lines = [separator.join(values[:split]), separator.join(values[split:])]
        out.append(
            r"\par\addvspace{5mm}{\raggedright\textcolor{accent}{\textsf{\textbf{"
            + escape(title)
            + r"}}}\par\nopagebreak "
            + r"\\ ".join(filter(None, lines))
            + r"\par}"
        )
    if unavailable:
        out.append(
            r"\note{No matching observations were archived for "
            + ", ".join(unavailable)
            + ".}"
        )
    if (
        report.get("source")
        and not report.get("system")
        and include & {"scores", "speed"}
    ):
        out.append(
            r"\note{This report combines runs. Generation settings and host load may differ between models.}"
        )
    if include & {"scores", "comparison"}:
        out.append(r"\clearpage")
    if "scores" in include:
        out.extend(
            columns(
                "Overall accuracy",
                [(i, 100 * h / n, f"{h}/{n}") for i, (_, h, *_) in enumerate(rows)],
                height=58,
            )
        )
    if "comparison" in include:
        out.extend(comparison_section(rows, n))
    if "scores" in include:
        out.extend(accuracy_section(rows, cats, scores, n))
    if "speed" in include:
        out.append(r"\clearpage")
        out.extend(speed_section(rows, scores, n))
    out.extend(profiles_section(rows, include, n))
    out.extend(resources_section(rows, scores, include, n))
    out.append(r"\end{document}")
    return "\n".join(out)


def legend(i):
    return rf"\csname legend{i}\endcsname"


def columns(title, values, height=48, comparison=False):
    """Keep full labels below each group and the same zero baseline across panels."""
    for start in range(0, len(values), 3):
        panel = values[start : start + 3]
        width = 150 / len(panel)
        yield (
            r"\par\addvspace{11mm}\begin{minipage}{\linewidth}\heading{"
            + title
            + r"}\centering"
        )
        if comparison:
            yield (
                r"\small\sffamily\textcolor{muted}{\rule{3mm}{3mm}} Accuracy"
                r"\qquad\textcolor{orange!75!black}{\rule{3mm}{3mm}} Relative speed"
                r"\qquad\textcolor{accent}{\rule{3mm}{3mm}} \textbf{Index}\par\vspace{4mm}"
            )
        yield rf"\begin{{tikzpicture}}[x=1mm,y={height / 100}mm,font=\sffamily\small]"
        for tick in range(0, 101, 25):
            yield rf"\draw[black!15] (0,{tick}) -- (150,{tick});\node[left,muted] at (0,{tick}) {{{tick}}};"
        for j, (i, value, *details) in enumerate(panel):
            x = (j + 0.5) * width
            label = legend(i)
            if comparison:
                accuracy, speed = details
                bars = [
                    (x - 14, accuracy, "muted"),
                    (x, speed, "orange!75!black"),
                    (x + 14, value, "accent"),
                ]
                label += rf"\\[3pt]\textcolor{{accent}}{{\bfseries {value:.1f} / 100}}"
            else:
                bars = [(x, value, f"m{i}")]
                label += rf"\\[2pt]\textcolor{{muted}}{{{details[0]} correct}}"
            half = 5 if comparison else 10
            for center, score, color in bars:
                text = f"{score:.1f}" if comparison else rf"{score:.1f}\%"
                yield rf"\fill[{color}] ({center - half},0) rectangle ({center + half},{score:.5f});"
                yield rf"\node[above,font=\sffamily\footnotesize\bfseries] at ({center},{score:.5f}) {{{text}}};"
            yield rf"\node[below=2mm,align=center,text width={width - 2}mm] at ({x},0) {{{label}}};"
        yield r"\end{tikzpicture}\end{minipage}\par\vspace{3mm}"


def accuracy_section(rows, cats, scores, n):
    out = [r"\clearpage"]
    labels = {c: escape(c) for c in cats}
    gaps = {
        c: [
            100 * scores[m]["breakdown"][c]["hits"] / scores[m]["breakdown"][c]["total"]
            for m, *_ in rows
        ]
        for c in cats
    }
    widest = max(cats, key=lambda c: max(gaps[c]) - min(gaps[c]))
    out.append(r"\heading{Accuracy and task sensitivity}")
    if len(rows) > 1:
        out.append(
            rf"\textbf{{Results.}} The overall spread is {100 * (rows[0][1] - rows[-1][1]) / n:.1f} percentage points. The largest category gap occurs in "
            + escape(widest)
            + rf" ({min(gaps[widest]):.1f}\% to {max(gaps[widest]):.1f}\%)."
        )
    out.append(
        r"\note{One point per correct answer. Code must pass every hidden case. Unclear answers receive zero credit. Results describe this fixed question set.}"
    )
    for c in cats:
        parts = [scores[m]["breakdown"][c] for m, *_ in rows]
        out.extend(
            columns(
                labels[c],
                [
                    (i, gaps[c][i], f"{part['hits']}/{part['total']}")
                    for i, part in enumerate(parts)
                ],
            )
        )
    return out


def speed_section(rows, scores, n):
    out = []
    out.append(r"""\heading{Inference efficiency}
\begin{longtable}{p{53mm}rrrrr}\toprule Model & Tok/s & TTFT (ms) & Capped & Limit & Archive \\ \midrule\endhead""")
    for i, (m, h, _, s, items) in enumerate(rows, 1):
        values = [
            s.get("tps"),
            s.get("ttft"),
            s.get("truncated"),
            scores[m].get("budget"),
            f"{len(items)}/{n}",
        ]
        out.append(
            f"{legend(i - 1)} & "
            + " & ".join(str(v) if v is not None else "--" for v in values)
            + r" \\"
        )
    out.append(
        r"\bottomrule\end{longtable}\note{Decode counts tokens after the first divided by decoding time. TTFT is mean time to first token. Both use retained answers. Archive counts available individual records. A dash indicates missing data. Caps apply to the latest pass. Reused answers can have different budgets.}"
    )
    return out


def comparison_section(rows, n):
    measured = [
        (i, s["tps"], 100 * h / n)
        for i, (_, h, _, s, _) in enumerate(rows)
        if (s.get("tps") or 0) > 0
    ]
    if not measured:
        return [r"\note{No decoding rates are available for this selection.}"]
    fastest = max(rate for _, rate, _ in measured)
    values = []
    for i, rate, accuracy in measured:
        speed = 100 * rate / fastest
        index = 2 * speed * accuracy / (speed + accuracy)
        values.append((i, index, accuracy, speed))
    values.sort(key=lambda row: -row[1])
    out = list(columns("Speed and accuracy index", values, height=62, comparison=True))
    out.append(
        rf"\note{{Models are ranked by the harmonic mean of accuracy and relative speed. All three measures use a 0 to 100 scale. The fastest model sets the speed reference at {fastest:.1f} tokens/s. Models without timing data are omitted.}}"
    )
    return out


def profiles_section(rows, include, n):
    out = []
    started = False
    for key, title, xlabel, ylabel, caption in [
        (
            "rate",
            "Decode throughput",
            "Percentile",
            "Tokens/s",
            "Higher is faster. Only answers with at least two tokens and a measured decode rate are included.",
        ),
        (
            "progress",
            "Cumulative accuracy",
            "Question index",
            r"Correct (\%)",
            "Running fraction correct in benchmark order. Shifts may reflect a change in category.",
        ),
        (
            "first",
            "First-token latency",
            "Percentile",
            "Milliseconds",
            "Lower is faster. At percentile 95, roughly 95 percent of answers started within the plotted time.",
        ),
    ]:
        if ("latency" if key == "first" else key) not in include:
            continue
        traces = []
        for m, h, _, s, items in rows:
            if key == "progress":
                points = (
                    [
                        (j, 100 * v / j)
                        for j, v in enumerate(accumulate(a["hit"] for a in items), 1)
                        if j == n or j % max(1, n // 120) == 0
                    ]
                    if len(items) == n
                    else []
                )
            else:
                points = distribution(items, key)
            traces.append(points)
        if not started:
            if "speed" not in include:
                out.append(r"\clearpage")
            out.append(
                r"\note{Only archived responses contribute to the following curves. Percentiles range from 1 to 99.}"
            )
            started = True
        out.append(
            r"\par\addvspace{11mm}\begin{minipage}{\linewidth}\heading{" + title + "}"
        )
        out.append(
            curve(
                traces,
                xlabel,
                ylabel,
                caption,
                "height=68mm,ymin=0,ymax=105"
                if key == "progress"
                else "height=68mm,ymin=0,xmin=0,xmax=100",
            )
        )

        out.append(r"\end{minipage}\par")
        if key == "first":
            out.append(
                r"\begin{longtable}{p{63mm}rrr}\toprule Model & P50 (ms) & P90 (ms) & P95 (ms) \\ \midrule\endhead"
            )
            for i, points in enumerate(traces):
                if points:
                    out.append(
                        legend(i)
                        + " & "
                        + " & ".join(f"{points[p - 1][1]:.1f}" for p in (50, 90, 95))
                        + r" \\"
                    )
            out.append(r"\bottomrule\end{longtable}")
    return out


def resources_section(rows, scores, include, n):
    out = []
    hardware = include & {"ram", "cpu"}
    if hardware:
        out.append(r"\clearpage")
        out.append(
            r"\heading{Host resource utilization}\note{CPU is the busy fraction across all logical processors. RAM is total minus available memory. Both include other applications. Final readings are single observations and cannot establish average model cost.}"
        )
        for key, label, unit in [
            ("cpu", "Processor load", r"Busy (\%)"),
            ("ram", "Memory footprint", "GiB"),
        ]:
            if key not in hardware:
                continue
            if key == "ram" and "cpu" in hardware:
                out.append(r"\clearpage")
            traces = [trace(items, key) for *_, items in rows]
            out.append(r"\heading{" + label + "}")
            out.append(
                r"\begin{longtable}{p{53mm}rrrr}\toprule Model & Final ("
                + unit
                + r") & Coverage & Mean & Peak \\ \midrule\endhead"
            )
            for i, (m, h, _, s, items) in enumerate(rows, 1):
                final = (
                    scores[m].get("metrics", {}).get(key)
                    if n == scores[m]["total"]
                    else None
                )
                groups = [
                    [p[key] for p in a.get("samples", []) if p.get(key) is not None]
                    for a in items
                ]
                vals = [v for g in groups for v in g]
                stats = f"{mean(vals):.2f} & {max(vals):.2f}" if vals else "-- & --"
                out.append(
                    f"{legend(i - 1)} & {final if final is not None else '--'} & {sum(bool(g) for g in groups)}/{n} & "
                    + stats
                    + r" \\"
                )
            out.append(r"\bottomrule\end{longtable}")
            if any(traces):
                out.append(
                    curve(
                        traces,
                        "Recorded active time (s)",
                        unit,
                        "Only sampled questions are shown. Gaps between sessions are excluded. Dense traces show mean readings in up to 160 time bins. Table statistics use raw samples.",
                        "ymin=0,ymax=100" if key == "cpu" else "ymin=0",
                    )
                )

    return out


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


def preview(document):
    with tempfile.TemporaryDirectory() as tmp:
        try:
            subprocess.run(
                ["pdftoppm", "-scale-to", "1700", "-png", "-", "page"],
                input=document,
                cwd=tmp,
                timeout=30,
                check=True,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        pages = sorted(
            Path(tmp).glob("page-*.png"), key=lambda path: int(path.stem.split("-")[-1])
        )
        if pages:
            return {
                "pdf": base64.b64encode(document).decode(),
                "pages": [base64.b64encode(p.read_bytes()).decode() for p in pages],
            }
