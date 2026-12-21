"""Compile and execute only inside a disposable, offline Bubblewrap sandbox."""

import os
import re
import subprocess
import tempfile

from coding import tasks

exercises = []
for task in tasks:
    group = task["group"]
    if group not in ("Integers", "Lists", "Strings") or not all(
        isinstance(y, int) and abs(y) < 2**31 for y in task["expected"]
    ):
        continue
    args = {"Integers": "int x", "Lists": "int *x, int n", "Strings": "const char *x"}[
        group
    ]
    exercises.append({**task, "signature": f"int solve({args})"})


def source(row, reply):
    import json

    blocks = re.findall(
        r"```(?:c|c11)?\s*\n(.*?)(?:```|$)", reply, re.DOTALL | re.IGNORECASE
    )
    code = next((x for x in blocks if "solve" in x), reply)
    lines = ["#include <stdio.h>", row["signature"] + ";", code, "int main(void) {"]
    for x in row["inputs"]:
        arg = json.dumps(x)
        if isinstance(x, list):
            arg = "(int[]){" + ",".join(map(str, x or [0])) + "}," + str(len(x))
        lines.append('printf("%d\\n",solve(' + arg + "));")
    return "\n".join(lines + ["return 0;}"])


def grade_c(row, reply):
    command = [
        "bwrap",
        "--unshare-all",
        "--unshare-user",
        "--disable-userns",
        "--die-with-parent",
        "--new-session",
        "--cap-drop",
        "ALL",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin",
    ]
    for path in (
        "/usr/bin",
        "/usr/lib",
        "/usr/include",
        "/usr/libexec",
        "/lib",
        "/lib64",
    ):
        if not os.path.exists(path):
            continue
        command.extend(["--ro-bind", path, path])
    command.extend(
        [
            "--size",
            "33554432",
            "--tmpfs",
            "/tmp",
            "--chdir",
            "/tmp",
            "/usr/bin/prlimit",
            "--as=536870912",
            "--cpu=2",
            "--fsize=4194304",
            "--core=0",
            "--",
            "/usr/bin/dash",
            "-c",
            "gcc -std=c11 -x c - -lm -o /tmp/test || exit 42\nexec prlimit --nproc=1 --fsize=8192 --as=67108864 -- /tmp/test",
        ]
    )
    try:
        with tempfile.TemporaryFile() as out:
            result = subprocess.run(
                command,
                check=False,
                input=source(row, reply).encode(),
                stdout=out,
                stderr=subprocess.DEVNULL,
                timeout=4,
            )
            if result.returncode:
                return (
                    False,
                    "Compilation failed"
                    if result.returncode == 42
                    else "Execution failed",
                )
            out.seek(0)
            actual = out.read(8193).splitlines()
    except subprocess.TimeoutExpired:
        return False, "Time limit"
    if len(actual) != len(row["inputs"]):
        return False, "Invalid output"
    for x, y, z in zip(row["inputs"], actual, row["expected"]):
        if y != str(int(z)).encode():
            return False, f"Input {x!r} · expected {int(z)}"
    return True, f"Passed all {len(actual)} cases"


def check_c():
    if not grade_c(exercises[0], "int solve(int x){return x*(x+1)/2;}")[0]:
        raise RuntimeError(
            "C requires GCC, Bubblewrap with user namespaces, dash and prlimit."
        )
