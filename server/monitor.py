"""One-second host samples and per-request inference counters."""

import time
from bisect import insort
from math import ceil
from pathlib import Path
from threading import Event, Lock, Thread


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


class Monitor:
    def __init__(self, state):
        self.series = []
        self.capture = None
        self.lock = Lock()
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
        with open("/proc/stat") as stats:
            cpu = list(map(int, stats.readline().split()[1:9]))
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
            if not self.stop.is_set():
                self.append()

    def start_capture(self):
        with self.lock:
            self.capture = []
            return time.monotonic() - self.start

    def finish_capture(self):
        with self.lock:
            self._append()
            samples, self.capture = self.capture, None
            return samples

    def append(self):
        with self.lock:
            self._append()

    def _append(self):
        sample = self.hardware()
        self.series.append(sample)
        if self.capture is not None:
            self.capture.append(sample)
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
            answerTokens=n,
            rate=round(rate, 2) if rate else None,
            first=round(first * 1000, 1),
            prefill=round(inputs / first, 1) if first and inputs > 0 else None,
        )

    def ask(self, ask, prompt, mode):
        ask.live = self.live
        self.metrics["cpuThreads"] = getattr(ask, "threads", 0)

        def expanded(size):
            self.metrics.update(context=size, rate=None, first=None, prefill=None)

        ask.expanded = expanded
        self.metrics.update(context=getattr(ask, "context", None), answerTokens=0)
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
            insort(self.times, elapsed * 1000)
            n = len(self.times)
            self.metrics.update(
                p50=round((self.times[(n - 1) // 2] + self.times[n // 2]) / 2, 1),
                p95=round(self.times[ceil(n * 0.95) - 1], 1),
            )
        return result
