"""Load benchmark data from UTF-8 JSON files next to this module."""

import json
from pathlib import Path


def load(filename):
    return json.loads(Path(__file__).with_name(filename).read_text(encoding="utf-8"))


def programming():
    python, c = [], []
    for index, row in enumerate(load("programming.json"), 1):
        languages = row.pop("languages")
        if (
            not languages
            or not set(languages) <= {"Python", "C"}
            or not row["inputs"]
            or len(row["inputs"]) != len(row["expected"])
        ):
            raise ValueError(f"Invalid programming.json exercise #{index}")
        if "Python" in languages:
            python.append({k: v for k, v in row.items() if k != "signature"})
        if "C" in languages:
            if not row.get("signature"):
                raise ValueError(f"Missing C signature in programming.json #{index}")
            c.append(row)
    return python, c


tasks, exercises = programming()
