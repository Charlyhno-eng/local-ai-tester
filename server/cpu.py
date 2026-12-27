"""CPU-inference catalog and native benchmark build."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.getenv("CPU_INFERENCE_HOME", "../CPU-inference")).expanduser().resolve()
MODULE = "native/cpu/runtime/engine.c"
FLAGS = [
    "-std=gnu11",
    "-O3",
    "-march=native",
    "-ffast-math",
    "-fopenmp",
]
# Run in the sibling project's import environment to avoid package name clashes.
CATALOG = """
import json
from backend.server import Library, MODELS, FILES
print(json.dumps(Library(MODELS, FILES).update('/models', None)['models']))
"""


def favorites(root):
    output = subprocess.check_output(
        [sys.executable, "-c", CATALOG],
        cwd=root,
        text=True,
        timeout=10,
        stderr=subprocess.PIPE,
    )
    result = {}
    for item in json.loads(output):
        if not item["favorite"]:
            continue
        name = item["name"] + " — CPU-inference"
        if name in result:
            name += " · " + item["id"][:10]
        result[name] = dict(root=str(root), module=MODULE, model=item["path"])
    return result


def sources(root):
    return sorted((root / "native/cpu").glob("*/*.c"))


def revision(root):
    digest = hashlib.sha256(repr(FLAGS).encode())
    for path in [
        Path("server/native.c"),
        Path("server/filter.h"),
        root / "native/engine.h",
        *sources(root),
        *sorted((root / "native/cpu").rglob("*.h")),
    ]:
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def build(root):
    folder = Path(".local/adapters")
    folder.mkdir(parents=True, exist_ok=True)
    binary = folder / revision(root)
    if not os.access(binary, os.X_OK):
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            target = Path(tmp) / "adapter"
            subprocess.run(
                [
                    "cc",
                    *FLAGS,
                    "-I",
                    root / "native",
                    "server/native.c",
                    *sources(root),
                    "-lm",
                    "-o",
                    target,
                ],
                check=True,
            )
            target.replace(binary)
    return binary
