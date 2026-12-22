"""Benchmark definitions. Share comparable exercises across the two runtimes."""

from .algorithms import shared
from .c_extra import extra
from .foundations import tasks as foundations

tasks = foundations + shared
exercises = []
for task in tasks + extra:
    if task["group"] == "Matrices" or not all(
        isinstance(y, int) and abs(y) < 2**31 for y in task["expected"]
    ):
        continue
    args = {int: "int x", list: "int *x, int n", str: "const char *x"}[
        type(task["inputs"][0])
    ]
    exercises.append({**task, "signature": f"int solve({args})"})
