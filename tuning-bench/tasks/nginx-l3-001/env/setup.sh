#!/usr/bin/env bash
# 启动被测 nginx：worker 绑核 2,3；生成固定内容的负载文件（可复现）。
set -euo pipefail
WS="$1"
sed "s|__WS__|$WS|g" "$WS/nginx.conf.template" > "$WS/nginx.conf"
mkdir -p "$WS/html" "$WS/tmp"
python3 - "$WS" <<'PY'
import os, sys, random
ws = sys.argv[1]
rng = random.Random(42)
for name, size in (("data.bin", 4096), ("big.bin", 65536)):
    with open(os.path.join(ws, "html", name), "wb") as f:
        f.write(rng.randbytes(size))
PY
nginx -t -c "$WS/nginx.conf" -p "$WS" 2>/dev/null
taskset -c 2,3 nginx -c "$WS/nginx.conf" -p "$WS"
for i in $(seq 1 50); do
  if curl -s -o /dev/null "http://127.0.0.1:8089/data.bin"; then exit 0; fi
  sleep 0.1
done
echo "nginx did not become ready" >&2
exit 1