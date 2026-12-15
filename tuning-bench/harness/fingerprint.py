#!/usr/bin/env python3
"""环境指纹：指纹不一致的测量不得合并统计。"""
import json
import os
import platform
import subprocess
import sys
import time


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def _cmd(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True,
                              timeout=10).stdout.strip().splitlines()[0]
    except Exception:
        return None


def fingerprint():
    cpu = None
    info = _read("/proc/cpuinfo") or ""
    for line in info.splitlines():
        if line.startswith("model name"):
            cpu = line.split(":", 1)[1].strip()
            break
    return {
        "hostname": platform.node(),
        "kernel": platform.release(),
        "arch": platform.machine(),
        "cpu_model": cpu,
        "nproc": os.cpu_count(),
        "mem_total_kb": next((int(l.split()[1]) for l in (_read("/proc/meminfo") or "").splitlines()
                              if l.startswith("MemTotal")), None),
        "python": platform.python_version(),
        "gcc": _cmd("gcc --version"),
        "nginx": _cmd("nginx -v 2>&1"),
        "governor": _read("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"),
        "aslr": _read("/proc/sys/kernel/randomize_va_space"),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else None
    fp = fingerprint()
    text = json.dumps(fp, ensure_ascii=False, indent=2)
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "w") as f:
            f.write(text)
    print(text)