"""One-second host samples and per-request inference counters."""

import os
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


def packages():
    return [
        p
        for p in Path("/sys/class/powercap").glob("*:*")
        if read(p / "name").startswith("package")
    ]


def joules(paths, before, after):
    total = 0
    for path, start, end in zip(paths, before, after):
        if end < start:
            limit = value(path / "max_energy_range_uj")
            if not limit or limit < start:
                return None
            end += limit
        total += end - start
    return total / 1e6


def combine_energy(items):
    if not items or not all(items):
        return None
    energy = sum(item["joules"] for item in items)
    seconds = sum(item["seconds"] for item in items)
    tokens = sum(item["tokens"] for item in items)
    if not energy or not seconds:
        return None
    return {
        "joules": energy,
        "seconds": seconds,
        "tokens": tokens,
        "wh": energy / 3600,
        "watts": energy / seconds,
        "efficiency": tokens / energy,
    }


class Monitor:
    def __init__(self, state):
        self.series = []
        self.capture = None
        self.lock = Lock()
        self.metrics = {}
        self.stop = Event()
        self.start = time.monotonic()
        self.previous = None
        self.pid = self.process_sample = None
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
        self.packages = packages()
        self.valid_energy = bool(self.packages)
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
        if self.pid:
            # Linux stat fields 14, 15 and 24, after the parenthesized comm.
            fields = read(f"/proc/{self.pid}/stat").rpartition(") ")[2].split()
            if len(fields) >= 22:
                ticks = int(fields[11]) + int(fields[12])
                sample["engineRam"] = round(
                    int(fields[21]) * os.sysconf("SC_PAGE_SIZE") / 2**30, 3
                )
                if self.process_sample:
                    previous, base = self.process_sample
                    if total > base:
                        share = 100 * (ticks - previous) / (total - base)
                        sample["engineCpu"] = round(min(100, max(0, share)), 2)
                self.process_sample = ticks, total
        if self.sensor:
            sample["temp"] = value(self.sensor / "temp1_input", 1000)
        energy = [value(path / "energy_uj") for path in self.packages]
        if None in energy:
            self.valid_energy = False
        if self.previous:
            t, n, i, e = self.previous
            if total > n:
                sample["cpu"] = round(100 * (1 - (idle - i) / (total - n)), 1)
            if self.valid_energy:
                delta = joules(self.packages, e, energy)
                if delta is None:
                    self.valid_energy = False
                else:
                    self.energy += delta
                    sample["watts"] = round(delta / (now - t), 2)
                    sample["wh"] = round(self.energy / 3600, 6)
                    if self.energy:
                        sample["efficiency"] = round(self.tokens / self.energy, 3)
        if not self.valid_energy:
            for field in ("watts", "wh", "efficiency"):
                self.metrics.pop(field, None)
        if "engineRam" in sample:
            sample["peakEngineRam"] = max(
                self.metrics.get("peakEngineRam", 0), sample["engineRam"]
            )
        self.previous = now, total, idle, energy
        self.metrics.update(sample)
        return dict(self.metrics, seconds=round(now - self.start, 2))

    def consumption(self, previous=None):
        if not self.valid_energy or not self.previous:
            return None
        current = {
            "joules": self.energy,
            "seconds": self.previous[0] - self.start,
            "tokens": self.tokens,
        }
        return combine_energy([previous, current] if previous else [current])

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
        if not self.pid and getattr(ask, "pid", None):
            self.pid = ask.pid
            self.append()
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
