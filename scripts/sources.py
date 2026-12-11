"""各榜单抓取器。

返回 (items, meta)：
  items: [{"rank": 1, "model": "Claude Fable 5.2", "value": 1432.0}, ...]
  meta:  {"source": "...", "via": "official|mirror|aggregator"}

重要现实：LMArena 与 Artificial Analysis 对 GitHub Actions 的机房 IP 直接
做 Cloudflare 封禁（返回约 685 字节的 blocked 页），抓不到 DOM，换 UA 或上
浏览器都无效。因此这两家一律走第三方镜像，官方地址仅作兜底保留。
"""
from __future__ import annotations

import os
import re
import time

import requests

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
TIMEOUT = int(os.environ.get("FETCH_TIMEOUT", "25"))

VENDOR_WORDS = [
    "Thinking Machines", "Moonshot AI", "Zhipu AI", "Google DeepMind", "Amazon", "Anthropic", "OpenAI",
    "Google", "Meta", "DeepSeek", "Alibaba", "Tencent", "MiniMax", "xAI", "Mistral", "NVIDIA", "Baidu",
    "Xiaomi", "Cohere", "Microsoft", "IBM", "Upstage", "ByteDance", "StepFun", "InclusionAI", "Z.ai",
]


class SourceUnavailable(RuntimeError):
    pass


def _get(url: str, attempts: int = 3) -> str:
    last = ""
    for i in range(attempts):
        try:
            resp = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"},
                                timeout=TIMEOUT + i * 15)
            if resp.status_code != 200:
                last = f"HTTP {resp.status_code}"
                continue
            body = resp.text
            if "you have been blocked" in body.lower() or len(body) < 2000:
                last = "被反爬拦截或内容异常"
                continue
            return body
        except Exception as exc:  # noqa: BLE001
            last = f"{type(exc).__name__}: {exc}"
            time.sleep(2 + i * 2)
    raise SourceUnavailable(f"{last} @ {url}")


def _pw_text(url: str, extra_wait: float = 5.0) -> str:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise SourceUnavailable("playwright 未安装") from exc
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--disable-blink-features=AutomationControlled"])
        ctx = browser.new_context(user_agent=UA, locale="zh-CN", viewport={"width": 1440, "height": 1400})
        page = ctx.new_page()
        page.goto(url, timeout=TIMEOUT * 1000, wait_until="domcontentloaded")
        time.sleep(extra_wait)
        text = page.inner_text("body")
        browser.close()
        if "you have been blocked" in text.lower():
            raise SourceUnavailable(f"被 Cloudflare 拦截（IP 层） @ {url}")
        return text


def _rows(html: str) -> list[list[str]]:
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
        cells = [c for c in cells if c]
        if len(cells) >= 2:
            out.append(cells)
    return out


def _split_vendor(text: str) -> tuple[str, str]:
    """'Claude Fable 5.2 Anthropic' → ('Claude Fable 5.2', 'Anthropic')"""
    t = text.strip()
    for v in VENDOR_WORDS:
        if t.endswith(" " + v):
            return t[: -len(v) - 1].strip(), v
    return t, ""


def _clean_name(name: str) -> str:
    """去掉聚合站粘在模型名后的徽标，如 'Claude Opus 5.5 (High)Top Claude'、
    'Gemini 3.7 Flash (High)Gemini 前 20 名里最便宜'。中英文模板都要覆盖。"""
    s = name.strip()
    s = re.split(r"[\u4e00-\u9fff]", s)[0]                       # 截掉中文徽标
    s = re.split(r"\b(Top|Highest|Cheapest|Best|Fastest|New)\b", s)[0]  # 截掉英文徽标
    s = re.sub(r"(Claude|Gemini|GPT|Qwen|DeepSeek|Kimi|GLM|Grok|Muse|Hy|Doubao|MiniMax|ERNIE|Step|"
               r"Meta|Google|OpenAI|Anthropic|Tencent|Alibaba|Zhipu|Moonshot|Mistral|xAI)\s*$", "", s)
    return s.strip()


# ------------------------------------------------------------------ OpenRouter
OR_LINE = re.compile(r"^\s*\d+\.\s*\[(.+?)\]\([^)]*\)\s*[—-]+\s*([\d.]+)\s*T\s+tokens?/week", re.M)


def openrouter():
    md = _get("https://openrouter.ai/rankings.md")
    hits = OR_LINE.findall(md)
    if len(hits) < 5:
        raise SourceUnavailable(f"OpenRouter markdown 解析不足（{len(hits)}）")
    items = [{"rank": i + 1, "model": n.replace("\\", "").strip(), "value": float(t)}
             for i, (n, t) in enumerate(hits)]
    return items, {"source": "https://openrouter.ai/rankings.md", "via": "official"}


# -------------------------------------------------------- AA 智能指数（镜像优先）
def aa_intel():
    try:
        html = _get("https://llmbenchmark.ai/rankings/intelligence")
        items = []
        for cells in _rows(html):
            m = re.match(r"^(\d{1,2})$", cells[0])
            if not m or len(cells) < 3:
                continue
            model, _ = _split_vendor(_clean_name(cells[1]))
            score = re.match(r"^(\d{1,3}(?:\.\d)?)$", cells[2])
            if not model or not score:
                continue
            val = float(score.group(1))
            if val > 100:
                continue
            items.append({"rank": int(m.group(1)), "model": model, "value": val})
        if len(items) >= 8:
            return items[:30], {"source": "https://llmbenchmark.ai/rankings/intelligence", "via": "mirror"}
    except SourceUnavailable:
        pass

    html = _get("https://www.datalearner.com/leaderboards/external/aa-quality-index")
    items = []
    for cells in _rows(html):
        if len(cells) < 3 or not re.search(r"[A-Za-z]", cells[0]):
            continue
        model = _clean_name(cells[0])
        m = re.match(r"^(\d{1,2})$", cells[2])
        if model and m:
            items.append({"rank": len(items) + 1, "model": model, "value": float(m.group(1))})
    if len(items) < 8:
        raise SourceUnavailable("AA 智能指数两个镜像源均解析失败")
    return items[:30], {"source": "https://www.datalearner.com/leaderboards/external/aa-quality-index", "via": "aggregator"}


# ------------------------------------------------ LMArena 智能体竞技场（镜像优先）
def lmarena_agent():
    last = "未尝试"
    for url in ("https://17nas.com/llm-leaderboard.php", "https://www.17nas.com/llm-leaderboard.php"):
        try:
            html = _get(url, attempts=4)
            items = []
            for cells in _rows(html):
                m = re.match(r"^(\d{1,3})\s+(.+)$", cells[0])
                val = re.match(r"^([\d,]{3,7})$", cells[1]) if len(cells) > 1 else None
                if not m or not val:
                    continue
                items.append({"rank": int(m.group(1)), "model": _clean_name(m.group(2)),
                              "value": float(val.group(1).replace(",", ""))})
            if len(items) >= 8:
                return items[:30], {"source": url, "via": "mirror"}
            last = f"仅解析到 {len(items)} 行"
        except SourceUnavailable as exc:
            last = str(exc)

    try:
        text = _pw_text("https://lmarena.ai/leaderboard/agent")
    except Exception as exc:  # noqa: BLE001
        raise SourceUnavailable(f"Agent Arena 镜像与官方均不可用（镜像：{last}；官方：{type(exc).__name__}）")
    items, lines = [], [s.strip() for s in text.splitlines() if s.strip()]
    for i, line in enumerate(lines):
        m = re.match(r"^(\d{1,3})\.\s*([\d,]{4})$", line)
        if m and i + 2 < len(lines):
            items.append({"rank": int(m.group(1)), "model": lines[i + 2],
                          "value": float(m.group(2).replace(",", ""))})
    if len(items) < 8:
        raise SourceUnavailable(f"Agent Arena 官方与镜像均不可用（镜像：{last}；官方解析 {len(items)} 行）")
    return items[:30], {"source": "https://lmarena.ai/leaderboard/agent", "via": "official"}


# ------------------------------------- LMArena 写作竞技场（人类偏好，镜像优先）
def lmarena_writing():
    try:
        html = _get("https://17nas.com/llm-writing-leaderboard.php")
        items = []
        for cells in _rows(html):
            if len(cells) < 3 or not re.match(r"^\d{1,3}$", cells[2]):
                continue
            score = re.match(r"^(\d{3,4}(?:\.\d+)?)", cells[1])
            if not score:
                continue
            name = _clean_name(cells[0])
            if len(name) < 3:
                continue
            items.append({"rank": int(cells[2]), "model": name, "value": float(score.group(1))})
        seen, dedup = set(), []
        for it in sorted(items, key=lambda x: x["rank"]):
            if it["model"] in seen:
                continue
            seen.add(it["model"])
            dedup.append(it)
        if len(dedup) >= 8:
            for i, it in enumerate(dedup, 1):
                it["rank"] = i
            return dedup[:30], {"source": "https://17nas.com/llm-writing-leaderboard.php", "via": "mirror"}
    except SourceUnavailable:
        pass

    text = _pw_text("https://lmarena.ai/leaderboard/text")
    items, lines = [], [s.strip() for s in text.splitlines() if s.strip()]
    for i, line in enumerate(lines):
        m = re.match(r"^(\d{1,3})\.\s*([\d,]{4})$", line)
        if m and i + 2 < len(lines):
            items.append({"rank": int(m.group(1)), "model": lines[i + 2],
                          "value": float(m.group(2).replace(",", ""))})
    if len(items) < 8:
        raise SourceUnavailable("写作竞技场镜像与 LMArena 官方均不可用")
    return items[:30], {"source": "https://lmarena.ai/leaderboard/text", "via": "official"}


# ------------------------------------------------------------------ SuperCLUE
def superclue():
    if os.environ.get("USE_PLAYWRIGHT", "1") != "1":
        raise SourceUnavailable("Playwright 已禁用")
    text = _pw_text("https://www.superclueai.com/generalpage", extra_wait=6.0)
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line or len(line) > 120:
            continue
        m = re.match(r"^(\d{1,2})\s+(\S[^|]{2,40}?)\s{1,}(.+)$", line)
        if not m:
            continue
        nums = re.findall(r"\b\d{1,3}\.\d{1,2}\b", m.group(3))
        if not nums:
            continue
        rows.append({"rank": int(m.group(1)), "model": m.group(2).strip(), "value": float(nums[0])})
    if len(rows) < 5:
        raise SourceUnavailable(f"SuperCLUE 未解析到足够行（{len(rows)}）")
    return rows, {"source": "https://www.superclueai.com/generalpage", "via": "official"}


FETCHERS = {
    "agent": lmarena_agent,
    "intel": aa_intel,
    "text": lmarena_writing,
    "usage": openrouter,
    "zh": superclue,
}