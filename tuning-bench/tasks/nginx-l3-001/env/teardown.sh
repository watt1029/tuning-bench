#!/usr/bin/env bash
# 停止被测 nginx 并确认端口释放。
WS="$1"
if [ -f "$WS/nginx.pid" ]; then
  nginx -c "$WS/nginx.conf" -p "$WS" -s quit 2>/dev/null || kill "$(cat "$WS/nginx.pid")" 2>/dev/null || true
fi
for i in $(seq 1 30); do
  if ! curl -s -o /dev/null --max-time 1 "http://127.0.0.1:8089/data.bin"; then exit 0; fi
  sleep 0.2
done
pkill -f "$WS/nginx.conf" 2>/dev/null || true
sleep 0.5