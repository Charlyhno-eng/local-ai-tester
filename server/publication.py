"""Local PDF production. Only escaped labels and numeric measurements enter TeX."""

import base64
import subprocess
import tempfile
import unicodedata
from functools import lru_cache
from itertools import accumulate
from pathlib import Path
from statistics import mean

import full
from hardware import snapshot as system_snapshot
from suites import prompt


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


@lru_cache(maxsize=32)
def outcomes(directory, history, model, count):
    # Completed answer archives are immutable. Cache only verdicts.
    result = []
    for index in range(1, count + 1):
        answer = full.record({"history": history}, model, index) or {}
        result.append((answer.get("hit"), answer.get("limited"),
                       answer.get("verdict") in ("Refusal detected", "Refusal cue")))
    return result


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
    query = data.get("search", "").strip().casefold()
    exact_id = query.startswith("#") and query[1:].isdecimal()
    category = data.get("category")
    outcome = data.get("outcome")
    if outcome and report:
        columns = [
            outcomes(full.directory, score["history"], model, len(rows))
            for model, score in report["scores"].items() if score.get("history")
        ]
    selected = []
    start = max(0, int(data.get("page", 0))) * 20
    total = 0
    for i, row in enumerate(rows, 1):
        suite = row["suite"]
        if category and suite != category:
            continue
        topic = row.get("group", row.get("topic", ""))
        if exact_id:
            if query != f"#{i}":
                continue
        elif (
            query
            and query not in row["question"].casefold()
            and query not in topic.casefold()
        ):
            continue
        if outcome and report:
            values = [column[i - 1] for column in columns]
            hits = {hit for hit, _, _ in values if hit is not None}
            if not {
                "pass": True in hits,
                "fail": False in hits,
                "limited": any(limit for _, limit, _ in values),
                "refused": any(refused for _, _, refused in values),
                "split": len(hits) > 1,
            }.get(outcome):
                continue
        total += 1
        if start < total <= start + 20:
            # Older archives can lack the full function signature or options.
            try:
                reference = prompt(row, suite)
            except KeyError:
                reference = row["question"]
            selected.append(
                {
                    "index": i,
                    "title": row["question"],
                    "category": suite,
                    "topic": topic,
                    "choices": row.get("choices", []),
                    "prompt": reference,
                }
            )
    return {"total": total, "rows": selected}


def derive(score, model, categories):
    parts = [score["breakdown"][c] for c in categories]
    hits = sum(p["hits"] for p in parts)
    total = sum(p["total"] for p in parts)
    items = [
        dict(a, index=i)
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


PREAMBLE = r"""\documentclass[10pt,a4paper]{article}
\usepackage[hmargin=28mm,vmargin=25mm,headheight=14pt,headsep=6mm,footskip=9mm]{geometry}
\usepackage[T1]{fontenc}
\usepackage{lmodern,array,microtype,booktabs,longtable,fancyhdr,pgfplots,caption,needspace}
\pgfplotsset{compat=1.17}
\definecolor{ink}{HTML}{191B20}
\definecolor{accent}{HTML}{036D70}
\definecolor{muted}{HTML}{425368}
\pagestyle{fancy}\fancyhf{}
\renewcommand{\sectionmark}[1]{\markright{\thesection.\enspace #1}}
\renewcommand{\subsectionmark}[1]{}
\fancyhead[L]{\small\itshape\rightmark}
\fancyfoot[L]{\small Local language models under a shared workload}
\fancyfoot[R]{\small\thepage}
\renewcommand{\footrulewidth}{.4pt}
\setlength{\parindent}{1.5em}
\setlength{\tabcolsep}{3pt}
\linespread{1.04}
\raggedbottom
\widowpenalty=10000
\clubpenalty=10000
\renewcommand{\arraystretch}{1.18}
\DeclareCaptionLabelSeparator{dash}{\enspace--\enspace}
\captionsetup{font=small,labelfont=sc,labelsep=dash,singlelinecheck=false,skip=7pt}
\newenvironment{plotblock}{\par\addvspace{3mm}\noindent
  \begin{minipage}{\linewidth}\centering}{\end{minipage}\par\addvspace{3mm}}
\newcommand{\note}[1]{\par\addvspace{3pt}{\small\noindent #1\par}}
\begin{document}\color{ink}
"""
COLORS = ["006FAB", "C44D12", "008567", "864DA6", "AB2863", "76621B"]
MARKS = ["*", "square*", "triangle*", "diamond*", "pentagon*", "+"]


def curve(traces, xlabel, ylabel, caption, opts=""):

    plot = [
        r"""\begin{plotblock}
\begin{tikzpicture}
\begin{axis}[width=.96\linewidth,height=64mm,axis lines*=left,
axis line style={black!30},tick style={draw=none},ymajorgrids,
grid style={black!10},font=\small\sffamily,scaled ticks=false,
legend columns=3,legend style={/tikz/every even column/.append style={column sep=9pt},draw=none,font=\small\sffamily,at={(0.5,1.02)},anchor=south},
xlabel={"""
        + xlabel
        + "},ylabel={"
        + ylabel
        + "},"
        + ("legend columns=1," if len(traces) > 3 else "")
        + opts
        + "]"
    ]
    for i, points in enumerate(traces):
        if not points:
            continue
        coords = " ".join(f"({x:.5f},{y:.5f})" for x, y in points)
        mark = MARKS[i % len(MARKS)]
        line = ["solid", "dashed", "densely dotted"][i % 3]
        step = max(1, len(points) // 9)
        plot.append(
            rf"\addplot+[color=m{i},{line},line width=1.35pt,mark={mark},mark repeat={step},mark size={3.5 if len(points) == 1 else 1.8}pt,mark options={{solid,fill=m{i}}}] coordinates {{{coords}}};\addlegendentry{{\csname legend{i}\endcsname}}"
        )
    plot.append(
        r"\end{axis}\end{tikzpicture}\captionof{figure}{"
        + caption
        + r"}\end{plotblock}"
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


def shared_observations(rows):
    """Match archive positions, never the offset in a sparse list of answers."""
    common = set.intersection(*({a["index"] for a in items} for *_, items in rows))
    if not common:
        return rows, 0
    matched = []
    for model, _, _, _, items in rows:
        records = [a for a in items if a["index"] in common]
        stats = full.timings(records)
        stats["truncated"] = sum(a["limited"] for a in records)
        matched.append(
            (model, sum(a["hit"] for a in records), len(common), stats, records)
        )
    return matched, len(common)


def active_seconds(item):
    return sum(p.get("interval", 0) for p in item.get("samples", []))


def throughput_series(items, elapsed=False):
    """Pool decode durations in consecutive windows, excluding the first token."""
    size = max(1, (len(items) + 99) // 100)
    time = 0
    points = []
    for start in range(0, len(items), size):
        block = items[start : start + size]
        time += sum(active_seconds(a) for a in block)
        rate = full.timings(block)["tps"]
        if rate is not None:
            points.append((time / 60 if elapsed else start + len(block), rate))
    return points


def timeline_section(rows, n):
    timed = all(active_seconds(a) > 0 for *_, items in rows for a in items)
    size = max(1, (n + 99) // 100)
    out = [
        r"\Needspace{96mm}\section{Decode speed across the run}",
        rf"Each point pools up to {size} successive answers. The rate is the number of decoded tokens after the first divided by their combined decode time. Windows retain archive order. A change in the question mix can also change the rate.",
    ]
    if all(a["tokens"] == 2 for *_, items in rows for a in items):
        out.append(
            r"\textbf{Short output constraint.} Every answer contains two tokens. Each contributes just one timed decode step. These rates should not be extrapolated to long-form generation."
        )
    for elapsed in (False, True):
        if elapsed and not timed:
            out.append(
                r"\note{Active time is unavailable for part of the selection. Only the question-aligned series is shown.}"
            )
            continue
        out.append(
            curve(
                [throughput_series(items, elapsed) for *_, items in rows],
                "Recorded active minutes" if elapsed else "Shared question index",
                "Tokens/s",
                "Recorded time accumulates sampling intervals for the selected answers. Loading and gaps between captures are excluded. Shorter curves indicate earlier completion."
                if elapsed
                else "Aligned question windows. Compare vertical positions at a common question index to control for task order.",
                "height=57mm,ymin=0,xmin=0",
            )
        )
    out.append(r"""\subsection{Throughput and service time}
\begin{longtable}{p{52mm}rrrrr}\toprule
Model & Tokens & First 10\% & Last 10\% & Minutes & Ans./min \\ \midrule\endhead""")
    for i, (*_, items) in enumerate(rows):
        k = max(1, len(items) // 10)
        rates = [full.timings(part)["tps"] for part in (items[:k], items[-k:])]
        minutes = sum(map(active_seconds, items)) / 60
        values = [
            str(sum(a["tokens"] for a in items)),
            *(str(r) if r is not None else "--" for r in rates),
            f"{minutes:.2f}" if timed else "--",
            f"{len(items) / minutes:.1f}" if timed else "--",
        ]
        out.append(legend(i) + " & " + " & ".join(values) + r" \\")
    out.append(
        r"\bottomrule\end{longtable}\note{Tokens include the first token of each retained answer. The first and last windows report pooled tokens/s. Answers per minute include waiting for the first token.}"
    )
    return out


def evidence_section(rows, n):
    """Only compare item-level outcomes where the archive positions match."""
    out = [
        r"\Needspace{96mm}\section{Question-level analysis}",
        rf"The following comparisons use {n} common answers per model. The same questions are aligned by their catalog positions. Each row describes a different view of the same observations.",
    ]
    groups = list(dict.fromkeys(a["category"] for a in rows[0][-1]))
    out.append(r"""\subsection{Performance by workload}
\begin{longtable}{p{50mm}rrrrr}\toprule
Model & Correct & Tokens/s & TTFT (ms) & Capped & Retries \\ \midrule\endhead""")
    for category in groups:
        out.append(r"\multicolumn{6}{l}{\bfseries " + escape(category) + r"}\\*")
        for i, (*_, items) in enumerate(rows):
            pool = [a for a in items if a["category"] == category]
            stats = full.timings(pool)
            values = [
                f"{sum(a['hit'] for a in pool)}/{len(pool)}",
                str(stats["tps"] or "--"),
                str(stats["ttft"]),
                str(sum(a["limited"] for a in pool)),
                str(sum(len(a.get("attempts", [])) for a in pool)),
            ]
            out.append(legend(i) + " & " + " & ".join(values) + r" \\")
        out.append(r"\addlinespace")
    out.append(
        r"\bottomrule\end{longtable}\note{TTFT is mean time to the first token. Capped counts retained answers reaching the output limit. Retries count preceding attempts stored with those answers.}"
    )
    if len(rows) > 1:
        out.append(r"""\subsection{Where models disagree}
\begin{longtable}{p{42mm}p{42mm}rrrr}\toprule
Model A & Model B & Both & A only & B only & Neither \\ \midrule\endhead""")
        for i, (*_, left) in enumerate(rows):
            for j in range(i + 1, len(rows)):
                counts = [0] * 4
                for a, b in zip(left, rows[j][-1]):
                    counts[2 * int(a["hit"]) + int(b["hit"])] += 1
                out.append(
                    legend(i)
                    + " & "
                    + legend(j)
                    + " & "
                    + " & ".join(map(str, reversed(counts)))
                    + r" \\"
                )
        out.append(
            r"\bottomrule\end{longtable}\note{Each pair partitions the shared questions by which models answered correctly. Both and neither refer to correctness, irrespective of the exact text.}"
        )
    return out


def diagnostics_section(rows, n):
    """Describe shared errors and host telemetry without imputing missing data."""
    out = [
        r"\Needspace{96mm}\section{Error patterns and operating conditions}",
        rf"All counts below use the same {n} questions. A shared error means that every selected model failed the item, even if they gave different answers.",
    ]
    by_category = {}
    for answers in zip(*(items for *_, items in rows)):
        hits = sum(a["hit"] for a in answers)
        counts = by_category.setdefault(answers[0]["category"], [0, 0, 0])
        counts[0 if hits == len(rows) else 1 if hits else 2] += 1
    out.append(r"""\subsection{Agreement by category}
\begin{longtable}{lrrr}\toprule
Category & All correct & Mixed & All incorrect \\ \midrule\endhead""")
    for title, counts in by_category.items():
        out.append(escape(title) + " & " + " & ".join(map(str, counts)) + r" \\")
    out.append(
        r"\midrule Total & "
        + " & ".join(str(sum(values)) for values in zip(*by_category.values()))
        + r" \\ \bottomrule\end{longtable}"
    )
    out.append(r"""\subsection{Largest source of errors per model}
\begin{longtable}{l l r r}\toprule Model & Category & Errors & Share of errors \\ \midrule\endhead""")
    for i, (*_, items) in enumerate(rows):
        errors = {
            c: sum(not a["hit"] for a in items if a["category"] == c)
            for c in by_category
        }
        total = sum(errors.values())
        worst = max(errors, key=errors.get)
        if total:
            out.append(
                legend(i)
                + " & "
                + escape(worst)
                + rf" & {errors[worst]}/{total} & {100 * errors[worst] / total:.1f}\% \\"
            )
        else:
            out.append(legend(i) + r" & No errors & 0 & -- \\")
    out.append(
        r"\bottomrule\end{longtable}\note{This measures contribution to the error count. Larger categories can account for more errors even if their accuracy is higher. Ties use the first category in archive order.}"
    )

    def temperatures(item):
        return [s["temp"] for s in item.get("samples", []) if s.get("temp") is not None]

    if not all(temperatures(a) for *_, items in rows for a in items):
        out.append(
            r"\note{A full temperature trace is unavailable for this selection.}"
        )
        return out
    step = (n + 99) // 100
    series = []
    out.append(r"""\Needspace{108mm}\subsection{Host temperature}
\begin{longtable}{lrrr}\toprule Model & Minimum & Mean & Maximum \\ \midrule\endhead""")
    for i, (*_, items) in enumerate(rows):
        readings = [temperatures(a) for a in items]
        values = [t for group in readings for t in group]
        out.append(
            legend(i)
            + rf" & {min(values):.1f} & {mean(values):.1f} & {max(values):.1f} \\"
        )
        series.append(
            [
                (
                    min(n, j + step),
                    mean(mean(group) for group in readings[j : j + step]),
                )
                for j in range(0, n, step)
            ]
        )
    out.append(r"\bottomrule\end{longtable}")
    out.append(
        curve(
            series,
            "Shared question index",
            r"Temperature ($^\circ$C)",
            "Host sensor readings in degrees Celsius. The plot averages question means. Table statistics use all samples. Background activity and run order affect readings, so these data alone cannot establish thermal throttling.",
            "height=51mm",
        )
    )
    return out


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
    detail, shared = shared_observations(rows)
    scope = shared or n
    unavailable = []
    for section, label in [
        ("timeline", "decode speed over time"),
        ("progress", "cumulative accuracy"),
        ("latency", "latency"),
        ("rate", "throughput"),
        ("cpu", "CPU"),
        ("ram", "RAM"),
    ]:
        if section not in include:
            continue
        if section in {"cpu", "ram"}:
            available = all(trace(items, section) for *_, items in detail)
            if (
                not available
                and (scope == n or len(rows) == 1)
                and all(
                    n == scores[m]["total"]
                    and scores[m].get("metrics", {}).get(section) is not None
                    for m, *_ in rows
                )
            ):
                continue  # Final readings only, without a partial chart.
        elif section == "progress":
            available = all(len(items) == scope for *_, items in detail)
        else:
            available = all(
                distribution(
                    items, "rate" if section in {"rate", "timeline"} else "first"
                )
                for *_, items in detail
            )
        if not available or not shared:
            unavailable.append(label)
            include.remove(section)
    noun = "model" if len(rows) == 1 else "models"
    out = [
        PREAMBLE,
        r"\begin{center}{\LARGE\bfseries Local language models\\[3pt] under a shared workload\par}\vspace{3mm}",
        r"\small\textsc{Local AI Tester}\quad "
        + escape(report.get("date", "")[:10])
        + r"\quad / \quad Run "
        + escape(report.get("id", "")[:12])
        + r"\end{center}",
        r"\begin{abstract}",
        f"We evaluate {len(rows)} {noun} over {n} questions per model across "
        + (f"{len(cats)} categories." if len(cats) > 1 else escape(cats[0]) + "."),
    ]
    if "scores" in include:
        out.append(
            escape(rows[0][0].split(" · ")[0])
            + (
                " records the highest observed score of "
                if len(rows) > 1
                else " scores "
            )
            + rf"{rows[0][1]}/{n} ({100 * rows[0][1] / n:.1f}\%)."
        )
        if len(rows) > 1:
            out.append(
                f"The difference between the two highest scores is {rows[0][1] - rows[1][1]} points."
            )
    if shared and include & {"speed", "timeline", "rate"}:
        fastest = max(detail, key=lambda row: row[3].get("tps") or 0)
        if fastest[3].get("tps"):
            out.append(
                escape(fastest[0].split(" · ")[0])
                + (
                    " has the highest observed decode rate at "
                    if len(rows) > 1
                    else " decodes at "
                )
                + f"{fastest[3]['tps']:.2f} tokens/s on {scope} archived answers."
            )
    out.extend(
        [
            r"\end{abstract}",
            r"\section{Experimental setup}",
            r"\subsection{Models and inference engines}",
        ]
    )
    short_names = [escape(m.split(" · ")[0]) for m, *_ in rows]
    names = [escape(m.partition(" — ")[0].replace(" · ", " ")) for m, *_ in rows]
    for i, (m, *_) in enumerate(rows):
        label = names[i]
        if names.count(label) > 1:
            label += f" (variant {names[:i].count(label) + 1})"
        engine = escape(m.partition(" — ")[2])
        key = short_names[i] if short_names.count(short_names[i]) == 1 else label
        out.append(rf"\expandafter\def\csname legend{i}\endcsname{{{key}}}")
        out.append(
            rf"\definecolor{{m{i}}}{{HTML}}{{{COLORS[i % len(COLORS)]}}}\noindent\textcolor{{m{i}}}{{\rule{{.8em}}{{.8em}}}}\enspace\textbf{{{label}}}"
            + (r" \quad " + engine if engine else "")
            + r"\par"
        )
    out.append(r"\subsection{Test system}")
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
            r"\par\addvspace{2mm}{\raggedright\noindent\textbf{"
            + escape(title)
            + r"}\par\nopagebreak\noindent "
            + r"\\ ".join(filter(None, lines))
            + r"\par}"
        )
    if report.get("historical"):
        out.append(
            r"\note{Historical totals retain the original category assignments and exercise counts.}"
        )
    if scope < n:
        out.append(
            rf"\note{{Accuracy totals cover {n} questions. The speed index, timing, resource and progress charts use the same {scope} questions with archived answers for every selected model.}}"
        )
    if scope < n and len(rows) == 1:
        out.append(
            rf"\note{{No matching observations were saved for {n - scope} questions. Resource coverage is relative to all {n} selected questions.}}"
        )
    if unavailable:
        out.append(
            r"\note{No matching observations across all selected models for "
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
        out.append(r"\Needspace{78mm}\section{Comparative results}")
    if "scores" in include:
        out.extend(
            columns(
                f"Overall accuracy across {n} questions per model",
                [(i, 100 * h / n, f"{h}/{n}") for i, (_, h, *_) in enumerate(rows)],
                height=36,
            )
        )
        out.extend(accuracy_section(rows, cats, scores, n))
    if "comparison" in include:
        out.extend(comparison_section(detail, scope))
    if "timeline" in include:
        out.extend(timeline_section(detail, scope))
    if "speed" in include and shared and all(len(r[-1]) == scope for r in detail):
        out.extend(evidence_section(detail, scope))
    if "speed" in include:
        out.append(r"\Needspace{96mm}\section{Inference and accuracy profiles}")
        out.extend(speed_section(detail, scores, scope))
    out.extend(profiles_section(detail, include, scope))
    out.extend(
        resources_section(detail, scores, include, n if len(rows) == 1 else scope)
    )
    if "diagnostics" in include:
        if shared and all(len(r[-1]) == scope for r in detail):
            out.extend(diagnostics_section(detail, scope))
        else:
            out.append(
                r"\note{Error patterns require matching per-question records for the selected models.}"
            )
    out.append(r"\end{document}")
    return "\n".join(out)


def legend(i):
    return rf"\csname legend{i}\endcsname"


def columns(title, values, height=48, comparison=False):
    """Keep full labels below each group and the same zero baseline across panels."""
    for start in range(0, len(values), 3):
        panel = values[start : start + 3]
        span = 141
        width = span / len(panel)
        yield r"\begin{plotblock}"
        if comparison:
            yield (
                r"\small\sffamily\textcolor{muted}{\rule{3mm}{3mm}} Accuracy"
                r"\qquad\textcolor{orange!75!black}{\rule{3mm}{3mm}} Relative speed"
                r"\qquad\textcolor{accent}{\rule{3mm}{3mm}} \textbf{Index}\par\vspace{4mm}"
            )
        yield rf"\begin{{tikzpicture}}[x=1mm,y={height / 100}mm,font=\sffamily\small]"
        for tick in range(0, 101, 25):
            yield rf"\draw[black!15] (0,{tick}) -- ({span},{tick});\node[left,muted] at (0,{tick}) {{{tick}}};"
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
                if value is None:
                    bars = [(x, accuracy, "muted")]
                    label += r"\\[3pt]\textcolor{muted}{Speed unavailable}"
                else:
                    label += (
                        rf"\\[3pt]\textcolor{{accent}}{{\bfseries {value:.1f} / 100}}"
                    )
            else:
                bars = [(x, value, f"m{i}")]
                label += rf"\\[2pt]\textcolor{{muted}}{{{details[0]} correct}}"
            half = 5 if comparison else 10
            for center, score, color in bars:
                text = f"{score:.1f}" if comparison else rf"{score:.1f}\%"
                yield rf"\fill[{color}] ({center - half},0) rectangle ({center + half},{score:.5f});"
                yield rf"\node[above,font=\sffamily\footnotesize\bfseries] at ({center},{score:.5f}) {{{text}}};"
            yield rf"\node[below=2mm,align=center,text width={width - 2}mm] at ({x},0) {{{label}}};"
        yield r"\end{tikzpicture}\captionof{figure}{" + title + r".}\end{plotblock}"


def accuracy_section(rows, cats, scores, n):
    out = []
    gaps = {
        c: [
            100 * scores[m]["breakdown"][c]["hits"] / scores[m]["breakdown"][c]["total"]
            for m, *_ in rows
        ]
        for c in cats
    }
    widest = max(cats, key=lambda c: max(gaps[c]) - min(gaps[c]))
    out.append(r"\subsection{Accuracy and task sensitivity}")
    if len(rows) > 1:
        out.append(
            rf"\textbf{{Results.}} The overall spread is {100 * (rows[0][1] - rows[-1][1]) / n:.1f} percentage points. The largest category gap occurs in "
            + escape(widest)
            + rf" ({min(gaps[widest]):.1f}\% to {max(gaps[widest]):.1f}\%)."
        )
    out.append(
        r"\note{One point per correct answer. Code must pass every hidden case. Unclear answers receive zero credit. Results describe this fixed question set.}"
    )
    for start in range(0, len(rows), 3):
        panel = rows[start : start + 3]
        out.append(
            r"\begin{longtable}{p{40mm}"
            + "r" * len(panel)
            + r"}\toprule Category & "
            + " & ".join(
                r"\multicolumn{1}{p{33mm}}{\raggedleft "
                + legend(start + i)
                + r"\arraybackslash}"
                for i in range(len(panel))
            )
            + r" \\ \midrule\endhead"
        )
        for c in cats:
            cells = []
            for m, *_ in panel:
                part = scores[m]["breakdown"][c]
                cell = f"{part['hits']}/{part['total']} correct"
                if part["hits"] / part["total"] * 100 >= max(gaps[c]) - 1e-8:
                    cell = r"\textbf{" + cell + "}"
                cells.append(cell)
            out.append(escape(c) + " & " + " & ".join(cells) + r" \\")
        out.append(r"\bottomrule\end{longtable}")
    out.append(
        r"\note{Bold entries mark the highest observed accuracy in each row, including ties. Category sizes vary, so each category contributes in proportion to its number of questions.}"
    )
    return out


def speed_section(rows, scores, n):
    out = []
    out.append(r"""\subsection{Inference efficiency}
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
    if len(measured) < 2:
        return [r"\note{A relative speed index requires at least two measured models.}"]
    fastest = max(rate for _, rate, _ in measured)
    values = []
    for i, rate, accuracy in measured:
        speed = 100 * rate / fastest
        index = 2 * speed * accuracy / (speed + accuracy)
        values.append((i, index, accuracy, speed))
    values.sort(key=lambda row: -row[1])
    values.extend(
        (i, None, 100 * h / n, None)
        for i, (_, h, _, stats, _) in enumerate(rows)
        if not (stats.get("tps") or 0) > 0
    )
    out = list(
        columns(
            f"Speed and accuracy index ({n} questions)",
            values,
            height=54,
            comparison=True,
        )
    )
    out.append(
        rf"\note{{Models are ranked by the harmonic mean of accuracy and relative speed. All three measures use a 0 to 100 scale. The fastest model sets the speed reference at {fastest:.1f} tokens/s. The index uses {n} questions per model.}}"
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
            "Running fraction correct in the shared archive order. Shifts may reflect a change in category.",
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
                out.append(r"\Needspace{105mm}\section{Inference and accuracy profiles}")
            out.append(
                rf"\note{{Analysis scope: {n} questions per model. Percentiles range from 1 to 99.}}"
            )
            started = True
        if key == "first" and "progress" in include and "rate" in include:
            out.append(r"\Needspace{110mm}\section{Response latency}")
        out.append(r"\Needspace{78mm}\subsection{" + title + "}")
        out.append(
            curve(
                traces,
                xlabel,
                ylabel,
                caption,
                "height=55mm,ymin=0,ymax=105"
                if key == "progress"
                else "height=55mm,ymin=0,xmin=0,xmax=100",
            )
        )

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
            if "timeline" in include and n > 1 and all(len(r[-1]) == n for r in rows):
                out.extend(latency_evolution(rows, n))
    return out


def latency_evolution(rows, n):
    size = max(1, (n + 99) // 100)
    series = []
    for *_, items in rows:
        series.append(
            [
                (min(i + size, n), 1000 * mean(a["first"] for a in items[i : i + size]))
                for i in range(0, len(items), size)
            ]
        )
    out = [
        r"\subsection{First-token latency across the run}",
        curve(
            series,
            "Shared question index",
            "Milliseconds",
            f"Mean waiting time per window of up to {size} questions. A larger value means a longer wait before any output is visible.",
            "height=57mm,ymin=0",
        ),
    ]
    if all(active_seconds(a) > 0 for *_, items in rows for a in items):
        out.append(r"""\Needspace{48mm}\subsection{Where the time goes}
\begin{longtable}{lrrrr}\toprule
Model & Active (s) & First tokens (s) & Decode (s) & Correct/min \\ \midrule\endhead""")
        for i, (*_, items) in enumerate(rows):
            active = sum(map(active_seconds, items))
            wait = sum(a["first"] for a in items)
            decode = sum(
                (a["tokens"] - 1) / a["rate"]
                for a in items
                if a["rate"] and a["tokens"] > 1
            )
            correct = sum(a["hit"] for a in items)
            out.append(
                legend(i)
                + rf" & {active:.1f} & {wait:.1f} & {decode:.1f} & {60 * correct / active:.2f} \\"
            )
        out.append(
            r"\bottomrule\end{longtable}\note{Active time includes capture overhead and any repeated attempts. First-token and decode durations describe the retained outputs only. Correct answers per minute use active time.}"
        )
    return out


def resources_section(rows, scores, include, n):
    out = []
    hardware = include & {"ram", "cpu"}
    if hardware:
        out.append(r"\Needspace{115mm}")
        out.append(
            r"\section{Host resource utilization}\note{CPU is the busy fraction across all logical processors. RAM is total minus available memory. Both include other applications. Final readings are single observations and cannot establish average model cost.}"
        )
        for key, label, unit in [
            ("cpu", "Processor load", r"Busy (\%)"),
            ("ram", "Memory footprint", "GiB"),
        ]:
            if key not in hardware:
                continue

            traces = [trace(items, key) for *_, items in rows]
            # Align different inference speeds by question when coverage is complete.
            aligned = len(rows) > 1 and all(
                any(p.get(key) is not None for p in a.get("samples", []))
                for *_, items in rows
                for a in items
            )
            if aligned:
                traces = []
                step = (n + 159) // 160
                for *_, items in rows:
                    averages = [
                        mean(p[key] for p in a["samples"] if p.get(key) is not None)
                        for a in items
                    ]
                    traces.append(
                        [
                            (min(i + step, n), mean(averages[i : i + step]))
                            for i in range(0, n, step)
                        ]
                    )
            out.append(r"\subsection{" + label + "}")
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
                if final is None and items:
                    final = next(
                        (
                            p[key]
                            for p in reversed(items[-1].get("samples", []))
                            if p.get(key) is not None
                        ),
                        None,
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
            if all(traces):
                axis = "ymin=0"
                if key == "cpu":
                    # Preserve a labelled percentage scale while separating close traces.
                    readings = [v for series in traces for _, v in series]
                    low = max(0, int(min(readings) // 5) * 5 - 5)
                    high = min(100, int(max(readings) // 5) * 5 + 10)
                    axis = f"ymin={low},ymax={high}"
                out.append(
                    curve(
                        traces,
                        "Shared question index"
                        if aligned
                        else "Recorded active time (s)",
                        unit,
                        "Curves align models by question, averaging per-question readings in up to 160 bins. Tables use raw samples."
                        if aligned
                        else "Only sampled questions are shown. Gaps between sessions are excluded. Dense traces show mean readings in up to 160 time bins. Table statistics use raw samples.",
                        "height=54mm," + axis,
                    )
                )

    return out


def pdf(report, data):
    tex = source(report, data)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "benchmark.tex"
        path.write_text(tex)
        try:
            command = [
                "pdflatex",
                "-no-shell-escape",
                "-halt-on-error",
                "-interaction=batchmode",
                path.name,
            ]
            for _ in range(2):
                subprocess.run(
                    command, cwd=tmp, timeout=45, stdout=subprocess.DEVNULL, check=True
                )
                if "Table widths have changed" not in path.with_suffix(
                    ".log"
                ).read_text(errors="replace"):
                    break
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
