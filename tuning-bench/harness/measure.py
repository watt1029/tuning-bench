#!/usr/bin/env python3
"""测量协议核心：校准 -> 预热(CV<2%) -> 自适应采样(90%RCIW<5%) -> 中位数/置信区间报告。

工作负载命令每轮执行一次，stdout 最后一行输出 JSON，含目标指标字段，例如：
  {"runtime_s": 0.21, "checksum": 123}
环境变量 TB_ITER_SCALE 由校准阶段注入，负载脚本应将其乘入内部迭代次数，
并按迭代数归一化上报指标，保证不同 scale 下指标可比。
"""
import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import time

# 90% 双侧 t 临界值表（df -> t），中间线性插值，避免依赖 scipy
T_TABLE = {
    9: 1.833, 10: 1.812, 11: 1.796, 12: 1.782, 13: 1.771, 14: 1.761,
    15: 1.753, 16: 1.746, 17: 1.740, 18: 1.734, 19: 1.729, 20: 1.725,
    24: 1.711, 29: 1.699, 39: 1.685, 59: 1.671,
}


def t_crit(df: int) -> float:
    keys = sorted(T_TABLE)
    if df <= keys[0]:
        return T_TABLE[keys[0]]
    if df >= keys[-1]:
        return T_TABLE[keys[-1]]
    if df in T_TABLE:
        return T_TABLE[df]
    lo = max(k for k in keys if k <= df)
    hi = min(k for k in keys if k >= df)
    f = (df - lo) / (hi - lo)
    return T_TABLE[lo] * (1 - f) + T_TABLE[hi] * f


def run_round(cmd: str, scale: int, timeout: float):
    env = dict(os.environ)
    env["TB_ITER_SCALE"] = str(scale)
    t0 = time.monotonic()
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                       env=env, timeout=timeout)
    wall = time.monotonic() - t0
    if p.returncode != 0:
        raise RuntimeError(f"workload failed (rc={p.returncode}):\n{p.stderr[-2000:]}")
    json_lines = [l for l in p.stdout.strip().splitlines() if l.strip().startswith("{")]
    if not json_lines:
        raise RuntimeError(f"workload produced no JSON metric line:\n{p.stdout[-500:]}")
    return json.loads(json_lines[-1]), wall


def cv(xs):
    m = statistics.mean(xs)
    return statistics.stdev(xs) / m if len(xs) > 1 and m > 0 else float("inf")


def measure(cmd, metric, min_round=0.05, warmup_max=10, warmup_window=5,
            warmup_cv=0.02, min_n=10, max_n=60, target_rciw=0.05, timeout=180):
    # 1) 校准：单轮时长远高于计时分辨率与调度抖动
    data, wall = run_round(cmd, 1, timeout)
    if metric not in data:
        raise RuntimeError(f"metric '{metric}' not in workload output: {data}")
    scale = 1
    if wall < min_round:
        scale = min(1000, max(1, math.ceil(min_round / max(wall, 1e-4))))
        data, wall = run_round(cmd, scale, timeout)

    # 2) 预热：滑动窗口 CV 收敛
    warm = []
    converged = False
    for _ in range(warmup_max):
        data, _ = run_round(cmd, scale, timeout)
        warm.append(float(data[metric]))
        if len(warm) >= warmup_window and cv(warm[-warmup_window:]) < warmup_cv:
            converged = True
            break

    # 3) 自适应采样：90% 相对置信区间宽度 < target
    samples = []
    checksums = []
    for i in range(max_n):
        data, _ = run_round(cmd, scale, timeout)
        samples.append(float(data[metric]))
        if "checksum" in data:
            checksums.append(data["checksum"])
        if len(samples) >= min_n:
            m = statistics.mean(samples)
            sd = statistics.stdev(samples)
            half = t_crit(len(samples) - 1) * sd / math.sqrt(len(samples))
            rciw = 2 * half / m if m > 0 else float("inf")
            if rciw < target_rciw:
                break
    m = statistics.mean(samples)
    sd = statistics.stdev(samples) if len(samples) > 1 else 0.0
    half = t_crit(len(samples) - 1) * sd / math.sqrt(len(samples)) if len(samples) > 1 else 0.0
    return {
        "metric": metric,
        "n": len(samples),
        "median": statistics.median(samples),
        "mean": m,
        "stdev": sd,
        "cv": sd / m if m > 0 else None,
        "ci90_half": half,
        "rciw90": 2 * half / m if m > 0 else None,
        "iter_scale": scale,
        "warmup_rounds": len(warm),
        "warmup_converged": converged,
        "checksum_consistent": len(set(map(str, checksums))) <= 1 if checksums else None,
        "samples": samples,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cmd", required=True)
    ap.add_argument("--metric", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--min-round", type=float, default=0.05)
    ap.add_argument("--min-n", type=int, default=10)
    ap.add_argument("--max-n", type=int, default=60)
    ap.add_argument("--timeout", type=float, default=180)
    a = ap.parse_args()
    r = measure(a.cmd, a.metric, min_round=a.min_round, min_n=a.min_n,
                max_n=a.max_n, timeout=a.timeout)
    r["cmd"] = a.cmd
    r["timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(r, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: r[k] for k in ("metric", "n", "median", "cv", "rciw90",
                                        "warmup_converged", "checksum_consistent")}))


if __name__ == "__main__":
    main()