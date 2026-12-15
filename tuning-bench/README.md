# tuning-bench：Linux 通用软件调优 Agent 评测集（M1 试点）

依据《Linux 通用软件调优 Agent 评测集设计方案（定稿 v1.0）》搭建。

## 目录

- `registry.yaml`：M1 十题登记表与状态。
- `harness/`：评测管线。
  - `measure.py`：测量协议（校准 → 预热 CV<2% → 自适应采样 90%RCIW<5% → 中位数/CI）。
  - `fingerprint.py`：环境指纹（指纹不一致的测量不得合并统计）。
  - `score.py`：speedup / SR / bootstrap 显著性 / 封顶计分（cap=1.5）。
  - `run_task.py`：单任务编排（基线/专家解/Agent 解 × 公开/holdout 负载 + 隐藏测试）。
- `tasks/<task-id>/`：自包含任务包（task.yaml、src、workloads、tests/hidden、oracle、solution.sh）。
- `templates/task-template/`：新任务模板。
- `results/`：测量输出与 summary。

## 快速开始

```bash
# 验证一个任务（基线 vs 专家解，含隐藏测试与双负载）
python3 harness/run_task.py --task-dir tasks/smoke-l1-001 --out-dir results/smoke-l1-001

# 评测真实 Agent（Agent 命令在 {ws} 工作区内完成调优）
python3 harness/run_task.py --task-dir tasks/nginx-l3-001 --out-dir results/nginx-l3-001 \
  --agent-cmd "bash /path/to/agent_entry.sh {ws}"
```

## M1 环境约束（当前云主机）

- 4 核 / 7GB，无 Docker、无 cpufreq 控制；试点任务采用进程级隔离 + taskset 绑核
  （被测侧 2,3 核，负载侧 0,1 核），environment.type 标记为 process。
- 容器类正式任务需容器宿主机；L4 物理机任务需专用机器池（见 registry 中 blocked 项）。
- 云主机噪声可能高于专用评测机，M1 退出标准（跨天漂移 < 5%）需连续两天重跑基线核验。