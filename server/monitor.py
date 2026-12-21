"""One-second host samples and per-request inference counters."""

import shutil
import subprocess
import time
from math import ceil
from pathlib import Path
from statistics import median
from threading import Event, Thread


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def value(path, scale=1):
    try:
        return round(float(read(path)) / scale, 3)
    except ValueError:
        return None


def gpu():

    if shutil.which("nvidia-smi"):
        try:
            line = subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=utilization.gpu,memory.used,temperature.gpu,power.draw",
                    "--format=csv,noheader,nounits",
                    "-i",
                    "0",
                ],
                timeout=0.8,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            return {
                k: float(v)
                for k, v in zip(("gpu", "vram", "gpuTemp", "gpuPower"), line.split(","))
                if v.strip().replace(".", "").isdigit()
            }
        except (OSError, subprocess.SubprocessError):
            pass
    for card in Path("/sys/class/drm").glob("card[0-9]*/device"):
        if (card / "gpu_busy_percent").exists():
            hw = next((card / "hwmon").glob("hwmon*"), card)
            return {
                "gpu": value(card / "gpu_busy_percent"),
                "vram": value(card / "mem_info_vram_used", 1048576),
                "gpuTemp": value(hw / "temp1_input", 1000),
                "gpuPower": value(hw / "power1_average", 1e6),
            }
    return {}


class Monitor:
    def __init__(self, state):
        self.intel = next(
            Path("/sys/class/drm").glob("card*/power/rc6_residency_ms"), None
        )
        self.rc6 = None
        self.series = []
        self.metrics = {}
        self.stop = Event()
        self.start = time.monotonic()
        self.previous = None
        self.energy = 0
        self.times = []
        self.tokens = 0
        self.sensor = next(
            (
                p
                for p in Path("/sys/class/hwmon").glob("hwmon*")
                if read(p / "name")
                in ("coretemp", "k10temp", "zenpower", "cpu_thermal")
            ),
            None,
        )
        self.rapl = next(
            (
                p
                for p in Path("/sys/class/powercap").glob("*:*")
                if read(p / "name").startswith("package")
            ),
            None,
        )
        self.thread = Thread(target=self.loop, daemon=True)
        state.update(series=self.series, metrics=self.metrics)

    def hardware(self):
        now = time.monotonic()
        cpu = list(map(int, read("/proc/stat").splitlines()[0].split()[1:9]))
        total, idle = sum(cpu), sum(cpu[3:5])
        mem = {
            line.split()[0]: int(line.split()[1])
            for line in read("/proc/meminfo").splitlines()
            if line.startswith(("MemTotal", "MemAvailable"))
        }
        used = mem["MemTotal:"] - mem["MemAvailable:"]
        sample = {
            "ram": round(used / 1048576, 2),
            "ramPct": round(100 * used / mem["MemTotal:"], 1),
        }
        if self.intel:
            sample["gpuClock"] = value(self.intel.parent.parent / "gt_cur_freq_mhz")
            rc6 = value(self.intel)
            if (
                self.previous
                and self.rc6 is not None
                and rc6 is not None
                and now > self.previous[0]
            ):
                sample["awake"] = round(
                    max(
                        0,
                        min(
                            100,
                            100 - (rc6 - self.rc6) / (10 * (now - self.previous[0])),
                        ),
                    ),
                    1,
                )
            self.rc6 = rc6
        if self.sensor:
            sample["temp"] = value(self.sensor / "temp1_input", 1000)
        energy = value(self.rapl / "energy_uj") if self.rapl else None
        if self.previous:
            t, n, i, e = self.previous
            if total > n:
                sample["cpu"] = round(100 * (1 - (idle - i) / (total - n)), 1)
            if energy is not None and e is not None:
                delta = energy - e
                if delta < 0:
                    delta += value(self.rapl / "max_energy_range_uj") or 0
                if delta >= 0:
                    self.energy += delta / 1e6
                    sample["watts"] = round(delta / 1e6 / (now - t), 2)
                    if self.energy:
                        sample["efficiency"] = round(
                            self.metrics.get("tokens", 0) / self.energy, 3
                        )
        self.previous = now, total, idle, energy
        self.metrics.update(sample)
        return dict(self.metrics, seconds=round(now - self.start, 2))

    def loop(self):
        while not self.stop.wait(1):
            self.metrics.update(gpu())
            if not self.stop.is_set():
                self.append()

    def append(self):
        self.series.append(self.hardware())
        del self.series[:-120]

    def __enter__(self):
        self.append()
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.stop.set()
        self.thread.join()
        self.append()

    def live(self, n, rate, first, inputs):
        self.metrics.update(
            tokens=self.tokens + n,
            rate=round(rate, 2) if rate else None,
            first=round(first * 1000, 1),
            prefill=round(inputs / first, 1) if first and inputs > 0 else None,
        )

    def ask(self, ask, prompt, mode):
        ask.live = self.live
        self.metrics.update(load=getattr(ask, "load", None))
        start = time.monotonic()
        result = ask(prompt, mode)
        elapsed = time.monotonic() - start
        _, n, rate, first, _ = result
        self.tokens += n
        self.metrics.update(
            tokens=self.tokens,
            rate=round(rate, 2) if rate else None,
            first=round(first * 1000, 1),
        )
        if mode != "P":
            self.times.append(elapsed * 1000)
            self.metrics.update(
                p50=round(median(self.times), 1),
                p95=round(sorted(self.times)[ceil(len(self.times) * 0.95) - 1], 1),
            )
        return result
