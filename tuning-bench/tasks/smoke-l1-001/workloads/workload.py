#!/usr/bin/env python3
"""公开/holdout 负载：重复计数热点压测。指标 runtime_s 为单次调用耗时（按迭代归一化）。"""
import argparse
import json
import os
import random
import sys
import time

sys.path.insert(0, os.environ["TB_WS"])
from app import count_duplicates  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--iters", type=int, default=1)
    a = ap.parse_args()
    scale = int(os.environ.get("TB_ITER_SCALE", "1"))
    rng = random.Random(a.seed)
    items = [rng.randrange(0, a.n // 2) for _ in range(a.n)]
    rounds = a.iters * scale
    t0 = time.perf_counter()
    total = 0
    for _ in range(rounds):
        total += count_duplicates(items)
    dt = (time.perf_counter() - t0) / rounds
    print(json.dumps({"runtime_s": dt, "checksum": total}))


if __name__ == "__main__":
    main()