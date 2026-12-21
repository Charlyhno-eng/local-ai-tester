import os
import subprocess as sp
from contextlib import contextmanager
from functools import partial
from pathlib import Path


@contextmanager
def native(prefix, fallback=None):
    name = "qwen4-35b-on-cpu" if prefix == "QWEN" else prefix + "3ngine"
    root = Path(os.getenv(prefix + "_HOME", "../" + name))
    config = Path.home() / ".config" / name / "model-path"
    model = os.getenv(prefix + "_MODEL")
    if not model:
        model = config.read_text().strip() if config.exists() else fallback
    if not model or not Path(model).is_file():
        raise FileNotFoundError(f"Set {prefix}_MODEL to a valid GGUF file.")
    binary = ".local/" + prefix
    sp.run(
        ["cc", "-I" + str(root / "src"), "server/native.c", "-ldl", "-o", binary],
        check=True,
    )
    with sp.Popen(
        [binary, root / "build" / (name + "-engine.so"), model],
        stdin=sp.PIPE,
        stdout=sp.PIPE,
        text=True,
    ) as proc:

        def ask(prompt, mode):
            if len(prompt.encode()) > 4090:
                raise ValueError("Prompt too long.")
            proc.stdin.write(mode + prompt.replace("\n", "\x1f") + "\n")
            proc.stdin.flush()
            line = proc.stdout.readline()
            if not line:
                raise RuntimeError("Engine stopped. Check the terminal for details.")
            answer, tokens, rate, ttft, limited = line.split("\t")
            answer = bytes.fromhex(answer).decode(errors="replace").strip()
            return answer, int(tokens), float(rate), float(ttft), bool(int(limited))

        try:
            yield ask
        finally:
            proc.stdin.close()


engines = {
    "Qwen4 · 35B-A3B UD-IQ3_XXS — qwen4-35b-on-cpu": partial(native, "QWEN"),
    "LFM3 · 1.7B Q4_K_M — LFM3ngine": partial(native, "LFM"),
    "MiniCPM5 · 15B-A2.5B Q6_K — CPM3ngine": partial(
        native,
        "CPM",
        Path.home() / "Documents/Autres/IA-models/MiniCPM5-15B-A2.5B-Q6_K.gguf",
    ),
}
