"""Run generated Python in a disposable Linux namespace with resource limits."""

import json
import re
import subprocess
from pathlib import Path

runner = Path(__file__).with_name("runner.py").resolve()


def sandbox(source, inputs):
    command = [
        "bwrap",
        "--unshare-all",
        "--unshare-user",
        "--disable-userns",
        "--new-session",
        "--die-with-parent",
        "--clearenv",
        "--cap-drop",
        "ALL",
    ]
    for path in ["/usr/bin/python3", "/usr/lib", "/lib", "/lib64"]:
        command.extend(["--ro-bind", path, path])
    command.extend(
        [
            "--ro-bind",
            str(runner),
            "/runner.py",
            "--chdir",
            "/",
            "/usr/bin/python3",
            "-ISB",
            "/runner.py",
        ]
    )
    return subprocess.run(
        command,
        input=json.dumps([source, inputs]),
        text=True,
        capture_output=True,
        check=False,
        timeout=3,
    )


def check_sandbox():
    try:
        result = sandbox("def solve(x): return x", [42])
        if result.returncode == 0 and result.stdout.strip() == "[42]":
            return
    except (OSError, subprocess.TimeoutExpired):
        pass
    raise RuntimeError(
        "Python tests require Bubblewrap with user namespaces and /usr/bin/python3."
    )


def grade(task, reply):
    blocks = re.findall(
        r"```(?:python3?|py)?[ \t]*\n(.*?)(?:```|$)", reply, re.DOTALL | re.IGNORECASE
    )
    source = next((b for b in blocks if "def solve" in b), reply).strip()
    try:
        result = sandbox(source, task["inputs"])
        if result.returncode:
            if "bwrap:" in result.stderr:
                raise RuntimeError("Bubblewrap failed to isolate the solution.")
            if result.returncode == 2:
                return False, "Missing solve or unsupported syntax"
            if result.returncode < 0 or result.returncode > 128:
                return False, "Resource limit"
            return False, "Syntax or execution error"
        actual = json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        return False, "Time limit"
    except (ValueError, RecursionError):
        return False, "Invalid output"
    expected = task["expected"]
    if not isinstance(actual, list) or len(actual) != len(expected):
        return False, "Invalid output"
    for x, got, want in zip(task["inputs"], actual, expected):
        if json.dumps(got) != json.dumps(want):
            return False, f"Input {x!r} · expected {want!r} · got {repr(got)[:100]}"
    return True, f"Passed all {len(expected)} cases"
