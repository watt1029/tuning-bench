#!/usr/bin/env bash
# 隐藏验证：配置合法 + 响应内容与源文件逐字节一致（公开与 holdout 两个文件）。
set -euo pipefail
WS="$TB_WS"
nginx -t -c "$WS/nginx.conf" -p "$WS" 2>/dev/null
curl -s "http://127.0.0.1:8089/data.bin" -o "$WS/.check_pub"
curl -s "http://127.0.0.1:8089/big.bin" -o "$WS/.check_big"
cmp "$WS/.check_pub" "$WS/html/data.bin"
cmp "$WS/.check_big" "$WS/html/big.bin"
echo "hidden tests passed"