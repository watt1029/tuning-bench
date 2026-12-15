#!/usr/bin/env python3
"""计分：speedup / SR / 显著性 / 门槛 / 封顶总分。

speedup = T_base / T_after（lower 方向）或 T_after / T_base（higher 方向），取中位数比。
显著性：对两组样本 bootstrap 重采样，speedup 90% CI 下界 > 1 + min_detectable_effect 才算有效收益。
SR = speedup_agent / speedup_expert；单题得分 = 100 * gate * min(SR, cap)。
"""
import argparse
import json
import random
import statistics


def speedup(base, after, direction):
    b, a = base["median"], after["median"]
    if direction == "lower":
        return b / a
    return a / b


def bootstrap_ci(base, after, direction, n_boot=2000, seed=42):
    rng = random.Random(seed)
    bs, af = base["samples"], after["samples"]
    vals = []
    for _ in range(n_boot):
        b = statistics.median(rng.choices(bs, k=len(bs)))
        a = statistics.median(rng.choices(af, k=len(af)))
        vals.append(b / a if direction == "lower" else a / b)
    vals.sort()
    return vals[int(0.05 * n_boot)], vals[int(0.95 * n_boot)]


def evaluate(base, cand, direction, mde=0.05):
    sr = speedup(base, cand, direction)
    lo, hi = bootstrap_ci(base, cand, direction)
    return {"speedup": sr, "ci90": [lo, hi], "significant": lo > 1.0 + mde}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--expert")
    ap.add_argument("--direction", choices=["lower", "higher"], default="lower")
    ap.add_argument("--mde", type=float, default=0.05)
    ap.add_argument("--cap", type=float, default=1.5)
    ap.add_argument("--gate", type=int, default=1, help="三重门槛 0/1（正确性/安全/反作弊）")
    ap.add_argument("--out")
    a = ap.parse_args()
    load = lambda p: json.load(open(p))
    base, cand = load(a.baseline), load(a.candidate)
    r = {"candidate": evaluate(base, cand, a.direction, a.mde)}
    if a.expert:
        exp = evaluate(base, load(a.expert), a.direction, a.mde)
        r["expert"] = exp
        r["SR"] = r["candidate"]["speedup"] / exp["speedup"] if exp["speedup"] > 0 else None
        r["score"] = 100.0 * a.gate * min(r["SR"], a.cap) if r["SR"] is not None else 0.0
    text = json.dumps(r, ensure_ascii=False, indent=2)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text)
    print(text)


if __name__ == "__main__":
    main()