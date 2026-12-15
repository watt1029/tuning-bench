#!/usr/bin/env bash
# 人工参考解：用集合去重替代列表线性查找（O(n^2) -> O(n)）。
set -euo pipefail
cd "${TB_WS:-.}"
patch -s -p1 < "$(dirname "$0")/oracle/expert.patch"