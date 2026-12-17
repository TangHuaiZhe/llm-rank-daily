"""抓取 Coding 专榜并写入 data/coding/<date>.json（与主榜快照分开，不影响综合分）。"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from coding_src import fetch_coding  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "coding")


def latest_previous(date: str):
    if not os.path.isdir(OUT):
        return None
    olds = sorted(f[:-5] for f in os.listdir(OUT) if f.endswith(".json") and f[:-5] < date)
    if not olds:
        return None
    try:
        return json.load(open(os.path.join(OUT, olds[-1] + ".json"), encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def main() -> int:
    date = os.environ.get("RUN_DATE") or datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d")
    os.makedirs(OUT, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        items, meta = fetch_coding()
        payload = {"date": date, "generated_at": now, "ok": True, "stale": False,
                   "source": meta["source"], "via": meta["via"], "items": items}
        print(f"[ok]   coding {len(items)} 行  {meta['source']}")
    except Exception as exc:  # noqa: BLE001
        prev = latest_previous(date)
        payload = {"date": date, "generated_at": now, "ok": False, "stale": bool(prev),
                   "error": str(exc)[:300], "source": "https://llmbenchmark.ai/rankings/vibe-coding",
                   "via": "mirror", "items": (prev or {}).get("items", []),
                   "stale_from": (prev or {}).get("date")}
        print(f"[fail] coding {exc}")
    with open(os.path.join(OUT, f"{date}.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    return 0 if payload["ok"] or payload["items"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
