"""Coding 专榜数据源：LLMBenchmark.ai 的 Coding Index（六项 coding benchmark 合成）。

页面：https://llmbenchmark.ai/rankings/vibe-coding
这是第三方已算好的指数，直接取用、不做二次加权，避免我们自造口径。
表内六项：Terminal-Bench 4 / Vibe Code Bench / SWE-bench (Vals) / LiveBench Coding /
FrontierCode / WebDev Arena(Elo)。未测项记为 None，页面显示「—」。
"""
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from sources import SourceUnavailable, _get  # noqa: E402

URL = "https://llmbenchmark.ai/rankings/vibe-coding"
BENCHES = ["tb4", "vibe", "swe", "livebench", "frontiercode", "webdev"]
BENCH_LABELS = {
    "tb4": "Terminal-Bench 4",
    "vibe": "Vibe Code Bench",
    "swe": "SWE-bench (Vals)",
    "livebench": "LiveBench Coding",
    "frontiercode": "FrontierCode",
    "webdev": "WebDev Arena",
}

VENDOR_FIX = {
    "Google DeepMind": "Google",
    "Alibaba Cloud": "Alibaba",
    "Moonshot": "Moonshot AI",
    "Zhipu": "Zhipu AI",
    "MiniMax AI": "MiniMax",
    "ByteDance Seed": "ByteDance",
}


def _num(text: str):
    t = text.strip()
    if not t or t.lower().startswith("no result") or t in {"—", "-"}:
        return None
    m = re.search(r"([\d,]+(?:\.\d+)?)", t)
    return float(m.group(1).replace(",", "")) if m else None


def fetch_coding() -> tuple[list[dict], dict]:
    html = _get(URL)
    rows = re.findall(r'(<tr class="row"[^>]*>)([\s\S]*?)</tr>', html)
    items = []
    for attrs, body in rows:
        idx = re.search(r'data-index="([\d.]+)"', attrs)
        name = re.search(r'data-short="([^"]+)"', attrs)
        maker = re.search(r'data-maker="([^"]+)"', attrs)
        order = re.search(r'data-i="(\d+)"', attrs)
        if not (idx and name and order):
            continue
        bench = re.findall(r'<td class="num d-bench">(?:<span class="mono tabular"|<span class="na")[^>]*>([^<]*)<', body)
        if len(bench) != len(BENCHES):
            continue
        vendor = VENDOR_FIX.get((maker.group(1) if maker else "").strip(), (maker.group(1) if maker else "").strip())
        items.append({
            "rank": int(order.group(1)) + 1,
            "model": name.group(1).strip(),
            "vendor": vendor or "其他",
            "index": float(idx.group(1)),
            "dims": {k: _num(v) for k, v in zip(BENCHES, bench)},
            "price_out": _num(re.search(r'data-price="([\d.]+)"', attrs).group(1)) if re.search(r'data-price="([\d.]+)"', attrs) else None,
        })
    if len(items) < 60:
        raise SourceUnavailable(f"Coding 表解析不足（{len(items)} 行）")
    items.sort(key=lambda x: x["rank"])
    return items, {"source": URL, "via": "mirror", "benchmarks": BENCHES}
