"""抓取调度：逐榜抓取，成功写 raw/<date>/<board>.json，失败只记录原因。

任何一榜失败都不应让整个任务失败——页面会标注该源未更新并沿用上一份可用数据。
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from sources import FETCHERS, SourceUnavailable  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOARDS = json.load(open(os.path.join(ROOT, "config/weights.json"), encoding="utf-8"))["boards"]


def main() -> int:
    date = os.environ.get("RUN_DATE") or datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d")
    out_dir = os.path.join(ROOT, "raw", date)
    os.makedirs(out_dir, exist_ok=True)

    summary, failures = {}, 0
    for board in BOARDS:
        key = board["key"]
        try:
            items, meta = FETCHERS[key]()
            payload = {
                "board": key,
                "date": date,
                "ok": True,
                "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "meta": meta,
                "items": items,
            }
            print(f"[ok]   {key:<6} {len(items):>3} 条  via {meta['via']}  {meta['source']}")
        except (SourceUnavailable, Exception) as exc:  # noqa: BLE001
            failures += 1
            payload = {
                "board": key,
                "date": date,
                "ok": False,
                "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "error": str(exc)[:300],
                "items": [],
            }
            print(f"[fail] {key:<6} {exc}")
            if os.environ.get("DEBUG"):
                traceback.print_exc()

        with open(os.path.join(out_dir, f"{key}.json"), "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)

    print(f"\n{len(BOARDS) - failures}/{len(BOARDS)} 个源抓取成功")
    # 全失败才视为管道异常；部分失败交由 compute 降级处理
    return 0 if failures < len(BOARDS) else 1


if __name__ == "__main__":
    raise SystemExit(main())