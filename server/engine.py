import subprocess as sp
import tempfile
import time
from contextlib import contextmanager
from functools import partial
from pathlib import Path

import cpu

profiles = {}
engines = {}
catalog_error = ""


def reload_profiles():
    global catalog_error
    try:
        updated = cpu.favorites(cpu.ROOT)
        catalog_error = ""
    except (OSError, ValueError, KeyError, sp.SubprocessError) as exc:
        updated = {}
        catalog_error = f"Cannot load CPU-inference favorites from {cpu.ROOT}: {exc}"
    profiles.clear()
    profiles.update(updated)
    engines.clear()
    engines.update({key: partial(native, **cfg) for key, cfg in profiles.items()})


def missing(root, model, module):
    paths = (Path(root) / "native/engine.h", Path(root) / module, Path(model))
    return [str(path) for path in paths if not path.is_file()]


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
    binary = cpu.build(Path(root))
    started = time.monotonic()
    with (
        tempfile.TemporaryFile() as log,
        sp.Popen(
            [binary, model, str(threads)],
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


reload_profiles()


def revision(config):
    if not config:
        return None
    try:
        return cpu.revision(Path(config["root"]))
    except OSError:
        return None
