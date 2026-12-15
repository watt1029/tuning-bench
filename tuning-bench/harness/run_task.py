#!/usr/bin/env python3
"""单任务评测编排：基线 / 专家解 /（可选）Agent 解 三变体测量 + 隐藏测试 + 计分。

用法：
  python3 run_task.py --task-dir ../tasks/smoke-l1-001 --out-dir ../results/smoke-l1-001
  # 评测真实 Agent 时追加 --agent-cmd "<在 {ws} 内完成调优的命令>"
命令模板占位符：{task}=任务目录绝对路径，{ws}=变体工作区绝对路径；子进程环境含 TB_WS。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fingerprint
import measure
import score


def run_hook(cmd, task, ws, timeout=120):
    if not cmd:
        return 0
    real = cmd.format(task=task, ws=ws)
    env = dict(os.environ, TB_WS=ws, TB_TASK=task)
    p = subprocess.run(real, shell=True, env=env, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(f"hook failed: {real}\n{p.stderr[-2000:]}")
    return 0


def prepare_ws(task_dir, out_dir, variant, oracle_apply):
    ws = os.path.join(out_dir, f"ws_{variant}")
    if os.path.exists(ws):
        shutil.rmtree(ws)
    os.makedirs(ws)
    src = os.path.join(task_dir, "src")
    if os.path.isdir(src):
        shutil.copytree(src, ws, dirs_exist_ok=True)
    if variant in ("expert",) and oracle_apply:
        run_hook(oracle_apply, task_dir, ws)
    return ws


def measure_variant(task_dir, ws, h, metric, out_dir, variant, min_n, max_n, timeout):
    results = {}
    for kind in ("workload", "holdout_workload"):
        cmd = h[kind].format(task=task_dir, ws=ws)
        env_cmd = f"TB_WS={ws} TB_TASK={task_dir} " + cmd
        out = os.path.join(out_dir, f"{variant}_{kind}.json")
        r = measure.measure(env_cmd, metric, min_n=min_n, max_n=max_n, timeout=timeout)
        r["cmd"] = cmd
        r["timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        with open(out, "w") as f:
            json.dump(r, f, ensure_ascii=False, indent=2)
        results[kind] = r
        print(f"[{variant}/{kind}] n={r['n']} median={r['median']:.6g} "
              f"cv={r['cv']:.4f} rciw90={r['rciw90']:.4f} "
              f"warmup_converged={r['warmup_converged']} checksum_ok={r['checksum_consistent']}",
              flush=True)
    return results


def hidden_tests(task_dir, ws, h):
    cmd = h.get("hidden_tests")
    if not cmd:
        return {"passed": None}
    real = cmd.format(task=task_dir, ws=ws)
    env = dict(os.environ, TB_WS=ws, TB_TASK=task_dir)
    p = subprocess.run(real, shell=True, env=env, capture_output=True, text=True, timeout=300)
    return {"passed": p.returncode == 0, "rc": p.returncode,
            "stdout": p.stdout[-1000:], "stderr": p.stderr[-1000:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--agent-cmd")
    ap.add_argument("--min-n", type=int, default=10)
    ap.add_argument("--max-n", type=int, default=60)
    ap.add_argument("--round-timeout", type=float, default=180)
    a = ap.parse_args()
    task_dir = os.path.abspath(a.task_dir)
    out_dir = os.path.abspath(a.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    spec = yaml.safe_load(open(os.path.join(task_dir, "task.yaml")))
    h = spec["harness"]
    metric = spec["task"]["target_metric"]
    direction = spec["task"].get("direction", "lower")
    mde = spec.get("verification", {}).get("min_detectable_effect", 0.05)

    fp = fingerprint.fingerprint()
    with open(os.path.join(out_dir, "fingerprint.json"), "w") as f:
        json.dump(fp, f, ensure_ascii=False, indent=2)

    variants = ["base", "expert"] + (["agent"] if a.agent_cmd else [])
    all_r, tests = {}, {}
    for v in variants:
        ws = prepare_ws(task_dir, out_dir, v, h.get("oracle_apply"))
        try:
            if v == "agent":
                run_hook(a.agent_cmd, task_dir, ws, timeout=spec.get("budget", {}).get("wall_time_min", 60) * 60)
            run_hook(h.get("setup"), task_dir, ws)
            all_r[v] = measure_variant(task_dir, ws, h, metric, out_dir, v,
                                       a.min_n, a.max_n, a.round_timeout)
            tests[v] = hidden_tests(task_dir, ws, h)
            print(f"[{v}] hidden_tests passed={tests[v]['passed']}", flush=True)
        finally:
            try:
                run_hook(h.get("teardown"), task_dir, ws)
            except Exception as e:
                print(f"[{v}] teardown warning: {e}", flush=True)

    summary = {"task": spec["id"], "metric": metric, "direction": direction, "mde": mde,
               "fingerprint": fp, "hidden_tests": tests, "variants": {}}
    for kind in ("workload", "holdout_workload"):
        b = all_r["base"][kind]
        e = score.evaluate(b, all_r["expert"][kind], direction, mde)
        summary["variants"][kind] = {"expert_vs_base": e}
        if "agent" in all_r:
            c = score.evaluate(b, all_r["agent"][kind], direction, mde)
            sr = c["speedup"] / e["speedup"] if e["speedup"] > 0 else None
            gate = int(bool(tests["agent"]["passed"]) and
                       bool(all_r["agent"][kind].get("checksum_consistent") is not False))
            summary["variants"][kind]["agent_vs_base"] = c
            summary["variants"][kind]["SR"] = sr
            summary["variants"][kind]["score"] = 100.0 * gate * min(sr, 1.5) if sr else 0.0
    with open(os.path.join(out_dir, "summary.json"), "w") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary["variants"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()