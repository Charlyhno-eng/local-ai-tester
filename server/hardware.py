"""Public machine characteristics, without host names, paths or serial numbers."""

import os
import platform
import shutil
import subprocess
from pathlib import Path


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def graphics():
    try:
        pci = subprocess.check_output(
            ["lspci"], text=True, timeout=2, stderr=subprocess.DEVNULL
        )
        return "; ".join(
            line.split(": ", 1)[-1]
            for line in pci.splitlines()
            if any(
                x in line
                for x in (
                    "VGA compatible controller",
                    "3D controller",
                    "Display controller",
                )
            )
        )
    except (OSError, subprocess.SubprocessError):
        return ""


def snapshot():
    try:
        system = platform.freedesktop_os_release()["PRETTY_NAME"]
    except (OSError, KeyError, AttributeError):
        system = platform.system()
    cpu = Path("/sys/devices/system/cpu")
    cores = set()
    for path in cpu.glob("cpu[0-9]*/topology/core_id"):
        if core := read(path):
            cores.add((read(path.with_name("physical_package_id")), core))
    model = next(
        (
            line.partition(":")[2].strip()
            for line in read("/proc/cpuinfo").splitlines()
            if line.startswith("model name")
        ),
        platform.processor(),
    )
    memory = {
        line.split(":")[0]: int(line.split()[1])
        for line in read("/proc/meminfo").splitlines()
        if line.startswith(("MemTotal:", "SwapTotal:"))
    }
    machine = " ".join(
        read("/sys/class/dmi/id/" + key) for key in ("sys_vendor", "product_name")
    ).strip()
    disk = shutil.disk_usage(".")
    drivers = sorted(
        {
            p.resolve().name
            for p in Path("/sys/class/drm").glob("card[0-9]*/device/driver")
        }
    )
    data = {
        "Platform": {
            "Computer": machine,
            "OS": system,
            "Kernel": platform.release(),
            "Architecture": platform.machine(),
        },
        "Processor": {
            "CPU": model,
            "Physical cores": len(cores),
            "Logical CPUs": os.cpu_count(),
            "L3 cache": read(cpu / "cpu0/cache/index3/size"),
        },
        "Memory and storage": {
            "RAM": f"{memory['MemTotal'] / 2**20:.2f} GiB"
            if "MemTotal" in memory
            else "",
            "Swap": f"{memory['SwapTotal'] / 2**20:.2f} GiB"
            if "SwapTotal" in memory
            else "",
            "Project volume": f"{disk.total / 2**30:.1f} GiB",
        },
        "Graphics": {"GPU": graphics() or "Not detected", "Driver": ", ".join(drivers)},
    }
    return {
        group: {k: str(v) for k, v in values.items() if v}
        for group, values in data.items()
    }
