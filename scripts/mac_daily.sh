#!/bin/zsh
# 在 Mac 本机抓取四个榜单 → 综合计算 → 提交当日快照 → 推送到 GitHub（由 Actions 负责构建/发布 Pages）
# 用法：scripts/mac_daily.sh   （LaunchAgent 每天 07:50 调用）
set -euo pipefail

cd "$HOME/Doubao/llm-rank-daily"

RUN_DATE="$(TZ=Asia/Shanghai date +%F)"
export RUN_DATE
LOG_DIR="$HOME/Doubao/llm-rank-daily/logs"
mkdir -p "$LOG_DIR"

echo "=== $(TZ=Asia/Shanghai date '+%F %T') 开始抓取 RUN_DATE=$RUN_DATE"

./.venv/bin/python scripts/fetch.py
./.venv/bin/python scripts/compute.py
./.venv/bin/python scripts/fetch_coding.py

if [[ ! -f "data/$RUN_DATE.json" || ! -f "data/coding/$RUN_DATE.json" ]]; then
  echo "致命：当日主榜或 coding 快照未生成" >&2
  exit 1
fi

git add "data/$RUN_DATE.json" "data/coding/$RUN_DATE.json"

if git diff --cached --quiet; then
  echo "快照无变化，跳过提交"
  exit 0
fi

git commit -m "data: $RUN_DATE 快照"

for i in 1 2 3; do
  if git push origin main; then
    echo "推送成功（第 $i 次尝试）"
    exit 0
  fi
  echo "推送被拒，rebase 后重试 $i"
  git -c core.editor=true pull --rebase --autostash origin main || true
  sleep $((i * 5))
done

echo "连续三次推送失败" >&2
exit 1
