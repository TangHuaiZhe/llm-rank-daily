"""各榜单抓取器。

每个抓取器返回 (items, meta)：
  items: [{"rank": 1, "model": "Claude Fable 5.2", "value": 1432.0}, ...]
  meta:  {"source": "...", "via": "official|mirror|aggregator"}

抓取策略按顺序尝试，任一成功即返回；全部失败抛 SourceUnavailable。
站点结构与反爬随时可能变，失败是预期内的，由上层决定沿用昨日数据。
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


class SourceUnavailable(RuntimeError):
    pass


def _get(url: str) -> str:
    resp = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "en,zh-CN;q=0.8"}, timeout=TIMEOUT)
    if resp.status_code != 200:
        raise SourceUnavailable(f"HTTP {resp.status_code} @ {url}")
    return resp.text


def _pw_text(url: str, wait_for: str | None = None, extra_wait: float = 3.0) -> str:
    """用 Playwright 渲染 SPA / 过 Cloudflare 的基础 JS 校验。"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover
        raise SourceUnavailable("playwright 未安装") from exc

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--disable-blink-features=AutomationControlled"])
        ctx = browser.new_context(user_agent=UA, locale="en-US", viewport={"width": 1440, "height": 1200})
        page = ctx.new_page()
        page.goto(url, timeout=TIMEOUT * 1000, wait_until="domcontentloaded")
        if wait_for:
            try:
                page.wait_for_selector(wait_for, timeout=12000)
            except Exception:
                pass
        time.sleep(extra_wait)
        text = page.inner_text("body")
        browser.close()
        return text


# ---------------------------------------------------------------- OpenRouter
OR_LINE = re.compile(r"^\s*\d+\.\s*\[(.+?)\]\([^)]*\)\s*[—-]+\s*([\d.]+)\s*T\s+tokens?/week", re.M)


def openrouter() -> tuple[list[dict], dict]:
    """OpenRouter 提供 /rankings.md 镜像，优先用它，解析最稳。"""
    try:
        md = _get("https://openrouter.ai/rankings.md")
        hits = OR_LINE.findall(md)
        if len(hits) >= 5:
            items = [
                {"rank": i + 1, "model": name.replace("\\", ""), "value": float(tok)}
                for i, (name, tok) in enumerate(hits)
            ]
            return items, {"source": "https://openrouter.ai/rankings.md", "via": "official"}
    except SourceUnavailable:
        pass
    # 回退：HTML 里的 schema.org ItemList
    html = _get("https://openrouter.ai/rankings")
    m = re.search(r'"itemListElement":\[(.*?)\]', html, re.S)
    if not m:
        raise SourceUnavailable("OpenRouter 未找到榜单结构")
    names = re.findall(r'"name":"([^"]+)","item":"[^"]+"', m.group(1))
    if len(names) < 5:
        raise SourceUnavailable("OpenRouter ItemList 解析为空")
    items = [{"rank": i + 1, "model": n, "value": 0.0} for i, n in enumerate(names)]
    return items, {"source": "https://openrouter.ai/rankings", "via": "official"}


# ------------------------------------------------------------------ SuperCLUE
def superclue() -> tuple[list[dict], dict]:
    """SPA，需要渲染后从表格里取。取「总得分」列，含国际模型参照。"""
    if os.environ.get("USE_PLAYWRIGHT", "1") != "1":
        raise SourceUnavailable("Playwright 已禁用")
    text = _pw_text("https://www.superclueai.com/generalpage", wait_for="table", extra_wait=4.0)

    rows: list[dict] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or len(line) > 120:
            continue
        # 形如 "1 Qwen4-Max Alibaba Closed Source 2.4TB 71B 61.61 ..."
        m = re.match(r"^(\d{1,2})\s+(\S[^|]{2,40}?)\s{1,}(.+)$", line)
        if not m:
            continue
        nums = re.findall(r"\b\d{1,3}\.\d{1,2}\b", m.group(3))
        if not nums:
            continue
        rows.append({"rank": int(m.group(1)), "model": m.group(2).strip(), "value": float(nums[0])})
    if len(rows) < 5:
        raise SourceUnavailable("SuperCLUE 未解析到足够行")
    return rows, {"source": "https://www.superclueai.com/generalpage", "via": "official"}


# --------------------------------------------------------------- LMArena 文本
LM_LINE = re.compile(r"^\s*(\d{1,3})\.\s*([\d,]{4})\s*$", re.M)
LM_INLINE = re.compile(r"^\s*(\d{1,3})\.\s*(\d,\d{3})\s+(\S.{2,50})$", re.M)


def lmarena_text() -> tuple[list[dict], dict]:
    url = "https://lmarena.ai/leaderboard/text"
    text = _pw_text(url, wait_for="table", extra_wait=5.0)

    # 变体一：名次单独成行，Elo 紧随其后，模型名在下一行
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    items: list[dict] = []
    for i, line in enumerate(lines):
        m = LM_LINE.match(line)
        if not m:
            continue
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        name = lines[i + 2] if i + 2 < len(lines) else ""
        if re.match(r"^[\d,]+$", nxt) and len(name) >= 3:
            items.append({"rank": int(m.group(1)), "model": name, "value": float(m.group(2).replace(",", ""))})
    if len(items) < 8:
        # 变体二：一行内 "1. 1,527 Gemini 4 Carbon"
        items = [
            {"rank": int(a), "model": c.strip(), "value": float(b.replace(",", ""))}
            for a, b, c in LM_INLINE.findall(text)
        ]
    if len(items) < 8:
        raise SourceUnavailable(f"LMArena 文本榜解析行数不足（{len(items)}）")
    return items[:30], {"source": url, "via": "official"}


# ------------------------------------------------------------ LMArena 智能体
def lmarena_agent() -> tuple[list[dict], dict]:
    try:
        return lmarena_text_board("https://lmarena.ai/leaderboard/agent")
    except SourceUnavailable:
        pass
    # 聚合站回退：17nas 同步了 Agent Arena Index
    html = _get("https://17nas.com/llm-leaderboard.php")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    items: list[dict] = []
    for row in rows:
        cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
        if len(cells) < 3:
            continue
        m = re.match(r"^(\d{1,2})\s*(.*)$", cells[0])
        val = re.search(r"1,?\d{3}", " ".join(cells))
        if not m or not val:
            continue
        items.append({"rank": int(m.group(1)), "model": m.group(2) or cells[1], "value": float(val.group(0).replace(",", ""))})
    if len(items) < 8:
        raise SourceUnavailable("Agent Arena 官方与聚合源均不可用")
    return items[:30], {"source": "https://17nas.com/llm-leaderboard.php", "via": "aggregator"}


def lmarena_text_board(url: str) -> tuple[list[dict], dict]:
    text = _pw_text(url, wait_for="table", extra_wait=5.0)
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    items: list[dict] = []
    for i, line in enumerate(lines):
        m = re.match(r"^(\d{1,3})\.\s*([\d,]{3,5})$", line)
        if not m:
            continue
        name = lines[i + 2] if i + 2 < len(lines) else ""
        if len(name) >= 3:
            items.append({"rank": int(m.group(1)), "model": name, "value": float(m.group(2).replace(",", ""))})
    if len(items) < 8:
        raise SourceUnavailable(f"{url} 解析行数不足（{len(items)}）")
    return items[:30], {"source": url, "via": "official"}


# ------------------------------------------------------------------ AA 智能指数
def aa_intel() -> tuple[list[dict], dict]:
    """AA 站点 Cloudflare 较硬，先用聚合站（同为 AA 原始分数），再试官方。"""
    try:
        html = _get("https://www.datalearner.com/leaderboards/external/aa-quality-index")
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
        items: list[dict] = []
        for row in rows:
            cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
            if len(cells) < 3:
                continue
            model = next((c for c in cells if re.search(r"[A-Za-z]{2,}\s*[\d.]*", c) and len(c) < 60), None)
            score = next((c for c in cells if re.fullmatch(r"\d{1,2}(\.\d)?", c)), None)
            if model and score:
                items.append({"rank": len(items) + 1, "model": model, "value": float(score)})
        if len(items) >= 8:
            return items, {"source": "https://www.datalearner.com/leaderboards/external/aa-quality-index", "via": "aggregator"}
    except SourceUnavailable:
        pass

    if os.environ.get("USE_PLAYWRIGHT", "1") != "1":
        raise SourceUnavailable("AA 官方需 Playwright，已禁用")
    text = _pw_text("https://artificialanalysis.ai/leaderboards/models", wait_for="table", extra_wait=6.0)
    items = []
    for line in text.splitlines():
        m = re.match(r"^(.{3,60}?)\s+(\d{1,2})\s+\$", line.strip())
        if m:
            items.append({"rank": len(items) + 1, "model": m.group(1).strip(), "value": float(m.group(2))})
    if len(items) < 8:
        raise SourceUnavailable("AA 官方榜解析行数不足")
    return items[:30], {"source": "https://artificialanalysis.ai/leaderboards/models", "via": "official"}


FETCHERS = {
    "agent": lmarena_agent,
    "intel": aa_intel,
    "text": lmarena_text,
    "usage": openrouter,
    "zh": superclue,
}