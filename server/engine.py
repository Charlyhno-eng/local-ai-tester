import json
import os
import subprocess as sp
import time
from contextlib import contextmanager
from functools import partial
from pathlib import Path

import library

settings = Path(".local/engines.json")


def defaults():
    result = {}
    for prefix, label, name in [
        ("QWEN", "Qwen4 · 35B-A3B UD-IQ3_XXS", "qwen4-35b-on-cpu"),
        ("LFM", "LFM3 · 1.7B Q4_K_M", "LFM3ngine"),
        ("CPM", "MiniCPM5 · 15B-A2.5B Q6_K", "CPM3ngine"),
    ]:
        config = Path.home() / ".config" / name / "model-path"
        fallback = (
            str(Path.home() / "Documents/Autres/IA-models/MiniCPM5-15B-A2.5B-Q6_K.gguf")
            if prefix == "CPM"
            else ""
        )
        result[label + " — " + name] = {
            "root": str(Path(os.getenv(prefix + "_HOME", "../" + name)).resolve()),
            "model": os.getenv(
                prefix + "_MODEL",
                config.read_text().strip() if config.exists() else fallback,
            ),
            "module": "build/" + name + "-engine.so",
        }
    return result


profiles = json.loads(settings.read_text()) if settings.exists() else defaults()
engines = {}


def missing(root, model, module):
    return [
        str(p)
        for p in (
            Path(root) / "src/app/engine_module.h",
            Path(root) / module,
            Path(model),
        )
        if not p.is_file()
    ]


def register():
    engines.clear()
    engines.update({key: partial(native, **cfg) for key, cfg in profiles.items()})


def configure(data):
    updated = profiles.copy()
    old = data.get("old")
    if old:
        del updated[old]
    if not data.get("remove"):
        key = data["name"].strip()
        if not key or key == "all" or key in updated or len(key) > 120:
            raise ValueError("Choose a unique profile name.")
        cfg = {
            k: str(Path(data[k].strip()).expanduser())
            for k in ("root", "model", "module")
        }
        if not all(Path(cfg[k]).is_absolute() for k in ("root", "model")):
            raise ValueError("Use absolute project and GGUF paths.")
        absent = missing(**cfg)
        if absent:
            raise ValueError("Missing file · " + absent[0])
        updated[key] = cfg
    if not updated:
        raise ValueError("Keep at least one profile.")
    library.write(settings, updated)
    profiles.clear()
    profiles.update(updated)
    register()


@contextmanager
def native(root, model, module):
    absent = missing(root, model, module)
    if absent:
        raise ValueError("Check Settings · Missing " + absent[0])
    binary = ".local/adapter"
    sp.run(
        ["cc", "-I" + str(Path(root) / "src"), "server/native.c", "-ldl", "-o", binary],
        check=True,
    )
    started = time.monotonic()
    with sp.Popen(
        [binary, Path(root) / module, model], stdin=sp.PIPE, stdout=sp.PIPE, text=True
    ) as proc:
        if proc.stdout.readline().strip() != "ready":
            raise RuntimeError("Engine failed to open. Check the terminal.")

        def ask(prompt, mode):
            if "\0" in prompt:
                raise ValueError("Null bytes are not allowed in prompts.")
            frame = mode + prompt.replace("\n", "\x1f") + "\n"
            if mode.islower():
                frame = mode + str(ask.budget) + ":" + frame[1:]
            proc.stdin.write(frame)
            proc.stdin.flush()
            parts = []
            while True:
                line = proc.stdout.readline()
                if not line:
                    raise RuntimeError("Engine stopped. Check the terminal.")
                if "!" in line:
                    ask.context = int(line.split("!")[1])
                    ask.expanded(ask.context)
                    parts.clear()
                    proc.stdin.write(frame)
                    proc.stdin.flush()
                    continue
                if "|" not in line:
                    break
                chunk, metrics = line.split("|")
                parts.append(chunk)
                n, rate, first, inputs = map(float, metrics.split())
                ask.live(int(n), rate, first, inputs)
            answer, tokens, rate, ttft, limited = line.split("\t")
            parts.append(answer)
            return (
                bytes.fromhex("".join(parts)).decode(errors="replace").strip(),
                int(tokens),
                float(rate),
                float(ttft),
                bool(int(limited)),
            )

        ask.budget = 1024
        ask.context = 4096
        ask.expanded = lambda size: None
        ask.cancel = proc.terminate
        ask.live = lambda *args: None
        ask.load = round(time.monotonic() - started, 3)
        try:
            yield ask
        finally:
            proc.stdin.close()


register()
