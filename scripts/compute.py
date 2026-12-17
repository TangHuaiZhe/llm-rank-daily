"""把各榜原始名次折算成 0–100 分，加权合成综合榜，输出 data/<date>.json。

规则（可在 config/weights.json 里改）：
  榜内第 1 名 = 100 分，每降一位 −5 分，最低 0；
  某模型未上榜某维度 ⇒ 该维度按中性分 50 计（不按缺失剔除），
  这样「只在一个榜上很靠前」的模型不会因为权重被重新归一而被高估。
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONF = json.load(open(os.path.join(ROOT, "config/weights.json"), encoding="utf-8"))
BOARDS = CONF["boards"]
SCORING = [b for b in BOARDS if float(b.get("weight") or 0) > 0]  # 只有权重>0 的榜参与综合分
RULE = CONF["score_rule"]
TOTAL_W = sum(b["weight"] for b in SCORING)

DOMESTIC_VENDORS = {
    "DeepSeek", "ByteDance", "Zhipu AI", "Alibaba", "Moonshot AI", "Tencent",
    "MiniMax", "Baidu", "StepFun", "Xiaomi", "InclusionAI",
}

VENDORS = {
    "gemini": "Google", "google": "Google", "claude": "Anthropic", "gpt": "OpenAI", "openai": "OpenAI",
    "muse": "Meta", "llama": "Meta", "deepseek": "DeepSeek", "kimi": "Moonshot AI", "qwen": "Alibaba",
    "glm": "Zhipu AI", "z-ai": "Zhipu AI", "hy": "Tencent", "hunyuan": "Tencent", "minimax": "MiniMax",
    "ernie": "Baidu", "grok": "xAI", "mistral": "Mistral", "nemotron": "NVIDIA", "doubao": "ByteDance",
    "seed": "ByteDance", "step": "StepFun", "ling": "InclusionAI", "mimo": "Xiaomi", "command": "Cohere",
    "phi": "Microsoft", "granite": "IBM", "nova": "Amazon", "amazon": "Amazon", "solar": "Upstage",
    "mercury": "Inception", "inkling": "Thinking Machines", "longcat": "ByteDance", "quasar": "Quasar",
}

PAREN = re.compile(r"\s*\([^)]*\)")
DASH = re.compile(r"[\u2010-\u2015\-_]+")


def canon(name: str) -> str:
    s = name.strip()
    s = re.sub(r"\s+by\s+[A-Za-z0-9 .\-]+$", "", s, flags=re.I)
    s = PAREN.sub("", s)
    s = DASH.sub(" ", s)
    s = re.sub(r"更多成绩|默认回退|preview|exp\b", "", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip().lower()
    s = re.sub(r"\s\d{4,6}$", "", s)   # 去掉 1017 / 0902 / 260915 这类发布日快照号
    # 去掉聚合站粘连的推理档位后缀，如 "fable 5.2max" / "neonxhigh"
    s = re.sub(r"(max|xhigh|high|medium|low|thinking|reasoning|non reasoning)$", "", s).strip()
    return s


def vendor_of(name: str) -> str:
    low = name.lower()
    for token, vendor in VENDORS.items():
        if low.startswith(token) or f" {token}" in f" {low}":
            return vendor
    return "其他"


def score_of(rank: float) -> float:
    s = RULE["top_score"] - (rank - 1) * RULE["step"]
    return float(max(RULE["min"], min(RULE["max"], s)))


def load_previous(date: str) -> dict:
    """找最近一份含有效榜单项的历史数据，用于断源时沿用。"""
    data_dir = os.path.join(ROOT, "data")
    if not os.path.isdir(data_dir):
        return {}
    for fn in sorted(os.listdir(data_dir), reverse=True):
        if not fn.endswith(".json") or fn.startswith(date):
            continue
        try:
            prev = json.load(open(os.path.join(data_dir, fn), encoding="utf-8"))
        except Exception:
            continue
        if prev.get("boards"):
            return prev
    return {}


def main() -> int:
    date = os.environ.get("RUN_DATE") or datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d")
    raw_dir = os.path.join(ROOT, "raw", date)
    prev = load_previous(date)

    boards_out, rank_lists = {}, {}
    for b in BOARDS:
        key = b["key"]
        path = os.path.join(raw_dir, f"{key}.json")
        payload = {}
        if os.path.exists(path):
            payload = json.load(open(path, encoding="utf-8"))

        ok = bool(payload.get("ok")) and len(payload.get("items", [])) >= 5
        if ok:
            items = payload["items"]
            entry = {
                "name": b["name"], "ok": True, "stale": False, "status": "ok",
                "source": payload.get("meta", {}).get("source", b["url"]),
                "via": payload.get("meta", {}).get("via", "official"),
                "fetched_at": payload.get("fetched_at"),
                "items": items,
            }
        else:
            # 降级：沿用最近一次可用数据
            fallback = (prev.get("boards") or {}).get(key) or {}
            items = fallback.get("items", [])
            entry = {
                "name": b["name"], "ok": bool(items), "stale": bool(items),
                "status": "stale" if items else "down",
                "source": fallback.get("source", b["url"]),
                "via": fallback.get("via", "official"),
                "fetched_at": fallback.get("fetched_at"),
                "stale_from": fallback.get("date") or prev.get("date"),
                "error": payload.get("error", "本次未抓到"),
                "items": items,
            }
        items = sorted(entry["items"], key=lambda it: (it.get("rank") or 999, -(it.get("value") or 0)))
        for i, it in enumerate(items, 1):
            it["rank_original"] = it.get("rank")
            it["rank"] = i
        entry["items"] = items
        boards_out[key] = entry
        rank_lists[key] = items

    # 汇总所有出现过的模型
    display: dict[str, str] = {}
    for b in BOARDS:  # 按权重顺序取展示名，靠前的榜命名更规范
        for it in rank_lists[b["key"]]:
            key = canon(it["model"])
            if key and key not in display:
                show = re.sub(r"\s*\((?:max|high|xhigh|medium|low|thinking|reasoning|non[- ]?reasoning)\)\s*$",
                              "", it["model"].strip(), flags=re.I)
                if " " not in show:
                    show = re.sub(r"-\d{4,6}$", "", show).replace("-", " ")  # 中文榜连字符命名统一成空格
                display[key] = re.sub(r"\s+", " ", show)

    ranking = []
    for key, name in display.items():
        dims, total, coverage = {}, 0.0, 0
        for b in BOARDS:
            hit = next((it for it in rank_lists[b["key"]] if canon(it["model"]) == key), None)
            if hit is None:
                dims[b["key"]] = {"rank": None, "score": RULE["missing"], "value": None}
            else:
                dims[b["key"]] = {"rank": hit["rank"], "score": score_of(hit["rank"]), "value": hit.get("value")}
                if b in SCORING:
                    coverage += 1
        for b in SCORING:
            total += dims[b["key"]]["score"] * b["weight"]
        ranking.append({
            "model": name,
            "vendor": vendor_of(name),
            "score": round(total / TOTAL_W, 1),
            "coverage": coverage,
            "dims": dims,
        })

    ranking.sort(key=lambda r: (-r["score"], -r["coverage"], r["model"]))
    for i, row in enumerate(ranking, 1):
        row["rank"] = i

    # 国产模型子榜：沿用同一套综合分，只在国产厂商（按模型归属厂商判定）内部重新排位
    # 国产子榜：国产模型普遍缺席智能体榜，用中性分 50 排序会让“完全缺席”排在“已上榜但位次靠后”前面，
    # 故国产榜不套用综合分排序，改按两榜中的实际位次（AA 智能指数优先）排，未上榜即无位次。
    def dom_key(r):
        it = r["dims"].get("intel") or {}
        ag = r["dims"].get("agent") or {}
        return (it.get("rank") is None, it.get("rank") or 999, ag.get("rank") or 999, r["model"])

    domestic = [
        {
            "model": row["model"], "vendor": row["vendor"], "score": row["score"],
            "coverage": row["coverage"], "dims": row["dims"], "overall_rank": row["rank"],
        }
        for row in ranking if row["vendor"] in DOMESTIC_VENDORS
    ]
    domestic.sort(key=dom_key)
    for i, row in enumerate(domestic, 1):
        row["rank"] = i
    unranked = sum(1 for r in domestic if r["dims"]["agent"].get("rank") is None and r["dims"]["intel"].get("rank") is None)

    out = {
        "date": date,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "weights": {b["key"]: b["weight"] for b in BOARDS},
        "scoring_keys": [b["key"] for b in SCORING],
        "score_rule": RULE,
        "boards": boards_out,
        "ranking": ranking[: CONF.get("display_limit", 20)],
        "ranking_all_count": len(ranking),
        "domestic": {
            "vendors": sorted(DOMESTIC_VENDORS),
            "count": len(domestic),
            "unranked_count": unranked,
            "ranking": domestic[:30],
        },
    }

    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    dst = os.path.join(ROOT, "data", f"{date}.json")
    with open(dst, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)

    stale = [k for k, v in boards_out.items() if v["status"] == "stale"]
    down = [k for k, v in boards_out.items() if v["status"] == "down"]
    print(f"综合榜 {len(ranking)} 个模型 → {dst}")
    print("沿用旧数据：" + (", ".join(stale) if stale else "无"))
    print("完全缺失：" + (", ".join(down) if down else "无"))
    for row in ranking[:10]:
        print(f"  {row['rank']:>2}. {row['model']:<26} {row['score']:>5.1f}  覆盖 {row['coverage']}/{len(SCORING)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())