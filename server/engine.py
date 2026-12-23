import hashlib
import json
import os
import subprocess as sp
import tempfile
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
# Execution preferences are separate from the model identity used by archives.
max_threads = os.cpu_count() or 1
thread_limits = {key: cfg.pop("threads", 0) for key, cfg in profiles.items()}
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
    engines.update(
        {
            key: partial(native, **cfg, threads=thread_limits.get(key, 0))
            for key, cfg in profiles.items()
        }
    )


def configure(data):
    updated = profiles.copy()
    limits = thread_limits.copy()
    old = data.get("old")
    if old:
        del updated[old]
        limits.pop(old, None)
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
        threads = data.get("threads", thread_limits.get(old, 0))
        if type(threads) is not int or not 0 <= threads <= max_threads:
            raise ValueError(f"Choose Auto or 1 to {max_threads} CPU threads.")
        limits[key] = threads
        updated[key] = cfg
    if not updated:
        raise ValueError("Keep at least one profile.")
    library.write(
        settings, {k: dict(cfg, threads=limits.get(k, 0)) for k, cfg in updated.items()}
    )
    thread_limits.clear()
    thread_limits.update({k: limits[k] for k in updated})
    profiles.clear()
    profiles.update(updated)
    register()


def adapter(root):
    # Publish a complete binary atomically. Concurrent servers can share it safely.
    src = Path(root) / "src"
    digest = hashlib.sha256()
    for path in (
        Path("server/native.c"),
        src / "app/engine_module.h",
        src / "engine.h",
    ):
        if path.exists():
            digest.update(path.read_bytes())
    folder = Path(".local/adapters")
    folder.mkdir(parents=True, exist_ok=True)
    binary = folder / digest.hexdigest()
    if not os.access(binary, os.X_OK):
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            target = Path(tmp) / "adapter"
            sp.run(
                ["cc", "-I" + str(src), "server/native.c", "-ldl", "-o", target],
                check=True,
            )
            target.replace(binary)
    return binary


def failure(proc, log, module):
    code = proc.wait()
    log.seek(max(0, log.tell() - 2048))
    detail = log.read().decode(errors="replace").strip().splitlines()
    reason = detail[-1][:400] if detail else f"process exited with code {code}"
    if code == -9:
        reason = "process killed (SIGKILL). Check available memory and system logs."
    return RuntimeError(f"{Path(module).name} · {reason}")


@contextmanager
def native(root, model, module, threads=0):
    absent = missing(root, model, module)
    if absent:
        raise ValueError("Check Settings · Missing " + absent[0])
    binary = adapter(root)
    started = time.monotonic()
    with (
        tempfile.TemporaryFile() as log,
        sp.Popen(
            [binary, Path(root) / module, model, str(threads)],
            stdin=sp.PIPE,
            stdout=sp.PIPE,
            stderr=log,
            text=True,
        ) as proc,
    ):
        ready = proc.stdout.readline().strip()
        if ready != "ready":
            proc.stdin.close()
            raise failure(proc, log, module)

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
                    raise failure(proc, log, module)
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
        ask.pid = proc.pid
        ask.cancel = proc.terminate
        ask.live = lambda *args: None
        ask.threads = threads
        ask.load = round(time.monotonic() - started, 3)
        try:
            yield ask
        finally:
            proc.stdin.close()


register()


def revision(config):
    """Adapter-specific build identity. Future adapters can supply a release ID."""
    if not config:
        return None
    root = Path(config["root"])
    digest = hashlib.sha256()
    try:
        for path in (
            root / config["module"],
            Path("server/native.c"),
            root / "src/app/engine_module.h",
            root / "src/engine.h",
        ):
            if path.name == "engine.h" and not path.exists():
                continue
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
    except OSError:
        return None
    return digest.hexdigest()
