"""渲染静态站点：site/index.html（今日）、site/history.html（趋势）。"""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONF = json.load(open(os.path.join(ROOT, "config/weights.json"), encoding="utf-8"))
BOARDS = CONF["boards"]
SCORING = [b for b in BOARDS if float(b.get("weight") or 0) > 0]
REFERENCE = [b for b in BOARDS if float(b.get("weight") or 0) <= 0]
SITE = os.path.join(ROOT, "site")
ASSETS = os.path.join(ROOT, "assets/vendors")

# 厂商 → 本地图标文件（Simple Icons / Iconify logos / 官方 favicon，均为方形图）
VENDOR_ICONS = {
    "Anthropic": "anthropic.svg",
    "OpenAI": "openai.svg",
    "Google": "google.svg",
    "Meta": "meta.svg",
    "DeepSeek": "deepseek.svg",
    "ByteDance": "bytedance.svg",
    "Alibaba": "alibaba.svg",
    "Moonshot AI": "moonshot.svg",
    "Zhipu AI": "zhipu.png",
    "Tencent": "tencent.png",
    "Xiaomi": "xiaomi.svg",
    "xAI": "xai.svg",
    "Mistral": "mistral.svg",
    "NVIDIA": "nvidia.svg",
    "Baidu": "baidu.svg",
    "MiniMax": "minimax.svg",
    "Cohere": "cohere.svg",
    "Microsoft": "microsoft.svg",
    "IBM": "ibm.png",
    "Amazon": "amazon.png",
    "Upstage": "upstage.png",
    "StepFun": "stepfun.png",
    "Inception": "inception.png",
    "Thinking Machines": "thinkingmachines.png",
}


def vendor_badge(vendor: str) -> str:
    """厂商图标徽章；无图标时退化为首字缩写字标。"""
    f = VENDOR_ICONS.get(vendor)
    if f and os.path.exists(os.path.join(ASSETS, f)):
        return f'<span class="vbadge" title="{vendor}"><img src="assets/vendors/{f}" alt="" loading="lazy"></span>'
    initial = (vendor or "?")[:1]
    return f'<span class="vbadge mono" title="{vendor}">{initial}</span>'

CSS = """
:root{--bg:#fbfaf7;--fg:#1c1b19;--muted:#6b6862;--line:#e3e0d8;--accent:#1f6f5c;--warn:#b06a2c;--card:#fff}
@media (prefers-color-scheme:dark){:root{--bg:#141413;--fg:#eeece6;--muted:#9a968e;--line:#2e2d2a;--accent:#6fd0b4;--warn:#e0a468;--card:#1c1b19}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.7 -apple-system,"PingFang SC","Noto Sans SC","Helvetica Neue",Arial,sans-serif;-webkit-font-smoothing:antialiased}
.wrap{max-width:920px;margin:0 auto;padding:56px 24px 80px}
.masthead{display:flex;justify-content:space-between;align-items:baseline;gap:16px;border-bottom:1px solid var(--line);padding-bottom:18px;margin-bottom:28px;flex-wrap:wrap}
h1{font-size:26px;margin:0;letter-spacing:-.4px}
.sub{color:var(--muted);font-size:13px;margin:0}
h2{font-size:15px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin:40px 0 14px;font-weight:600}
ul.key{list-style:none;padding:0;margin:0}
ul.key li{position:relative;padding-left:22px;margin-bottom:10px}
ul.key li::before{content:"";position:absolute;left:6px;top:11px;width:6px;height:6px;border-radius:50%;background:var(--accent)}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{padding:9px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th{font-weight:600;color:var(--muted);font-size:12px;letter-spacing:.04em}
th:first-child,td:first-child{text-align:left;width:2.4em;color:var(--muted)}
td.model,th.model{text-align:left;white-space:normal}
td.model b{font-weight:600}
td.model .vendor{color:var(--muted);font-size:12px}
td.model > .vendor{margin-left:6px}
.mrow{display:inline-flex;align-items:center;gap:7px;flex-wrap:wrap;vertical-align:middle}
td.model .mrow b{line-height:1.25}
tr.top td.model b{color:var(--accent)}
.dim-dash{color:var(--muted);opacity:.45}
.pills{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 8px}
.pill{font-size:12px;border:1px solid var(--line);border-radius:999px;padding:3px 10px;color:var(--muted);background:var(--card)}
.pill.ok{border-color:color-mix(in srgb,var(--accent) 45%,transparent);color:var(--accent)}
.pill.stale{border-color:color-mix(in srgb,var(--warn) 45%,transparent);color:var(--warn)}
.note{color:var(--muted);font-size:13px;margin:14px 0 0}
.note code{background:var(--card);border:1px solid var(--line);border-radius:4px;padding:1px 5px;font-size:12px}
footer{margin-top:56px;border-top:1px solid var(--line);padding-top:18px;color:var(--muted);font-size:12.5px}
footer a{color:var(--accent)}
.chart{margin-top:8px;overflow-x:auto}
.spark{font-size:0}
table.boards th:first-child,table.boards td:first-child{width:auto;text-align:left;color:inherit}
table.boards td.link{text-align:left;white-space:normal}
table.boards td.link a{color:var(--accent);text-decoration:none;word-break:break-all}
table.boards td.link a:hover{text-decoration:underline}
table.boards .pill{white-space:nowrap}
.vbadge{display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;border-radius:6px;background:#fff;border:1px solid var(--line);margin:0;overflow:hidden;flex:0 0 20px;line-height:0}
.vbadge img{width:13px;height:13px;object-fit:contain;display:block}
.vbadge.mono{background:var(--card);color:var(--muted);font-size:11px;font-weight:600;line-height:1}
td.model{display:table-cell}
.vbadge img{vertical-align:middle}
"""


def dim_cell(dims: dict, key: str) -> str:
    d = dims.get(key) or {}
    r = d.get("rank")
    return f'<td class="dim-dash">—</td>' if r is None else f"<td>{r}</td>"


def board_pills(today: dict) -> str:
    out = []
    for b in BOARDS:
        e = today["boards"].get(b["key"], {})
        if float(b.get("weight") or 0) <= 0:
            continue
        if e.get("stale"):
            cls, label = "pill stale", f'{b["key"].upper()} 沿用 {str(e.get("stale_from") or "")[5:]}'
        elif e.get("ok"):
            cls, label = "pill ok", b["key"].upper()
        else:
            cls, label = "pill stale", f'{b["key"].upper()} 未取到'
        out.append(f'<span class="{cls}" title="{b["name"]}">{label}</span>')
    return "".join(out)


VIA_LABEL = {"mirror": "第三方镜像", "official": "官方"}


def board_href(b: dict) -> str:
    """对外展示链接优先用 page_url（人可读页面），抓取仍走 url。"""
    return b.get("page_url") or b["url"]


def status_pill(entry: dict) -> str:
    if entry.get("stale"):
        return f'<span class="pill stale">沿用 {str(entry.get("stale_from") or "")[5:]}</span>'
    if entry.get("ok"):
        return f'<span class="pill ok">ok · {len(entry.get("items") or [])} 条</span>'
    return '<span class="pill stale">未取到</span>'


def board_links(today: dict) -> str:
    """四个榜单的来源链接、权重与本次抓取状态。"""
    rows = []
    for b in BOARDS:
        e = today["boards"].get(b["key"], {})
        href = board_href(b)
        host = href.split("//", 1)[-1]
        w = int(round(b["weight"] * 100))
        weight_txt = f"{w}%" if w else "0%（不计分）"
        rows.append(
            f'<tr><td class="model"><b>{b["name"]}</b><span class="vendor">{b["note"]}</span></td>'
            f'<td>{weight_txt}</td>'
            f'<td>{VIA_LABEL.get(e.get("via") or "", e.get("via") or "—")}</td>'
            f'<td>{status_pill(e)}</td>'
            f'<td class="link"><a href="{href}" target="_blank" rel="noopener">{host}</a></td></tr>'
        )
    return (
        '<table class="boards"><thead><tr><th class="model">榜单</th><th>权重</th>'
        '<th>抓取方式</th><th>本期状态</th><th class="link">原始链接</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table>'
    )


def key_points(today: dict, prev: dict | None) -> list[str]:
    rk = today["ranking"]
    if not rk:
        return ["本期没有可用数据，请查看下方来源状态。"]
    head, second = rk[0], rk[1] if len(rk) > 1 else None
    pts = []
    gap = f"，领先第 2 名 {round(head['score'] - second['score'], 1)} 分" if second else ""
    pts.append(f"综合第一是 <b>{head['model']}</b>（{head['vendor']}），{head['score']} 分{gap}。")

    widest = max(rk[:10], key=lambda r: r["coverage"])
    if widest["coverage"] >= len(SCORING):
        pts.append(f"<b>{widest['model']}</b> 在参与评分的 {len(SCORING)} 个能力榜上同时前列，是能力面覆盖最完整的模型。")
    else:
        pts.append(f"没有模型能在 {len(SCORING)} 个能力榜上同时进入前列，两个榜偏好存在分歧，单看一榜容易误判。")

    same_scale = bool(prev) and (prev.get("weights") or {}) == (today.get("weights") or {})
    if prev and prev.get("ranking") and not same_scale:
        pts.append("上一份快照按四榜 35/35/15/15 口径计算，与本期两能力榜 50/50 不同，跨口径位次不具可比性。")
    elif prev and prev.get("ranking"):
        pr = {r["model"]: r for r in prev["ranking"]}
        movers = [
            (r["model"], pr[r["model"]]["rank"] - r["rank"])
            for r in rk if r["model"] in pr and abs(pr[r["model"]]["rank"] - r["rank"]) >= 2
        ]
        movers.sort(key=lambda x: -abs(x[1]))
        if movers:
            m, d = movers[0]
            direction = "上升" if d > 0 else "下滑"
            pts.append(f"变动最大的是 <b>{m}</b>，较上期{direction} {abs(d)} 位。")
        else:
            pts.append("前十格局与上期基本一致，没有出现 2 位以上的位次变动。")
    else:
        pts.append("本期为首份快照，暂无可比的历史变化。")
    return pts


def domestic_block(today: dict) -> str:
    """国产模型榜：按两能力榜实际位次排序（AA 智能指数优先），缺榜不补中性分。"""
    dom = today.get("domestic") or {}
    data = dom.get("ranking") or []
    ranked = [r for r in data if ((r.get("dims") or {}).get("intel") or {}).get("rank") is not None]
    if not ranked:
        return ""
    top = ranked[0]
    it = top["dims"]["intel"]
    zh = (top["dims"].get("zh") or {}).get("rank")
    zh_txt = f"，中文榜第 {zh}" if zh else ""
    rows = []
    for r in ranked[:10]:
        i = r["dims"].get("intel") or {}
        z = r["dims"].get("zh") or {}
        zt = f'<td>{z["rank"]}</td>' if z.get("rank") else '<td class="dim-dash">—</td>'
        rows.append(
            f'<tr><td>{r["rank"]}</td>'
            f'<td class="model"><span class="mrow">{vendor_badge(r["vendor"])}<b>{r["model"]}</b>'
            f'<span class="vendor">{r["vendor"]}</span></span></td>'
            f'<td><b>{i.get("value")}</b></td><td>{i["rank"]}</td>{zt}</tr>'
        )
    count = dom.get("count") or len(data)
    unranked = dom.get("unranked_count")
    if unranked is None:
        unranked = len(data) - len(ranked)
    return (
        '<h2>国产模型榜</h2>\n'
        f'<p class="note">国产第一：<b>{top["model"]}</b>（{top["vendor"]}），AA 智能指数 <b>{it.get("value")}</b>，'
        f'全球第 {it["rank"]} 位{zh_txt}。本期共 {count} 个国产模型，{len(ranked)} 个进入 AA 智能指数前 30，'
        f'其余 {unranked} 个未进入任一能力榜。</p>\n'
        '<table>\n<thead><tr><th>#</th><th class="model">模型</th><th>AA 智能指数</th>'
        '<th>全球位次</th><th>中文榜</th></tr></thead>\n'
        f'<tbody>{"".join(rows)}</tbody>\n</table>\n'
        '<p class="note">国产厂商口径：DeepSeek、字节、智谱、阿里、月之暗面、腾讯、MiniMax、百度、阶跃、小米、无问芯穹，按模型归属厂商判定。'
        '排序口径：本期智能体竞技场镜像只收录 15 行且无国产模型，国产排位实际由 AA 智能指数决定；未进入能力榜的模型不给中性分补偿、不在本榜排位，'
        '避免「缺席」靠 50 分虚高。中文榜一列仅为参考（权重 0，不计入综合分）。</p>\n'
    )


def render_index(today: dict, prev: dict | None) -> str:
    rk = today["ranking"]
    rows = []
    for row in rk:
        cells = "".join(dim_cell(row["dims"], b["key"]) for b in SCORING)
        cls = ' class="top"' if row["rank"] <= 3 else ""
        rows.append(
            f'<tr{cls}><td>{row["rank"]}</td>'
            f'<td class="model"><span class="mrow">{vendor_badge(row["vendor"])}<b>{row["model"]}</b><span class="vendor">{row["vendor"]}</span></span></td>'
            f'<td><b>{row["score"]}</b></td>{cells}</tr>'
        )

    head_cells = "".join(f'<th><a href="{board_href(b)}" target="_blank" rel="noopener" style="color:inherit">{b["key"].upper()}</a></th>' for b in SCORING)
    points = "".join(f"<li>{p}</li>" for p in key_points(today, prev))
    weight_line = " + ".join(f'{b["name"]} {int(round(b["weight"] * 100))}%' for b in SCORING)
    gen = today["generated_at"].replace("T", " ").replace("+00:00", " UTC")
    stale_note = ""
    if any(today["boards"][b["key"]].get("stale") for b in BOARDS):
        stale_note = '<p class="note">标注「沿用」的榜单本次抓取失败，页面沿用最近一次成功数据，未做任何估算补值。</p>'

    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>大模型能力日报 · {today['date']}</title>
<meta name="description" content="以 LMArena 智能体竞技场与 Artificial Analysis 智能指数加权的大模型能力日报">
<link rel="stylesheet" href="assets/style.css">
</head><body><div class="wrap">
<div class="masthead">
  <div><h1>大模型能力日报</h1><p class="sub">{today['date']} · 数据抓取 {gen}</p></div>
  <p class="sub"><a href="coding.html" style="color:inherit">Coding 榜 →</a> · <a href="history.html" style="color:inherit">历史趋势 →</a></p>
</div>

<div class="pills">{board_pills(today)}</div>

<h2>今日要点</h2>
<ul class="key">{points}</ul>

<h2>综合排名</h2>
<table>
<thead><tr><th>#</th><th class="model">模型</th><th>综合</th>{head_cells}</tr></thead>
<tbody>{''.join(rows)}</tbody>
</table>
{stale_note}

{domestic_block(today)}

<h2>算法</h2>
<p class="note">权重：{weight_line}，两者等权，只取衡量模型能力本身的两个榜。每榜第 1 名记 100 分、每降一位 −5 分、最低 0 分；某模型未进入某榜时该维度按中性分 50 计，不剔除权重，避免「只在一个榜上靠前」被高估。综合分 = {len(SCORING)} 个能力维度加权和。表格中的数字是该维度在榜内的<b>位次</b>，破折号表示未上榜。</p>
<p class="note">OpenRouter 真实用量（周 token 消耗，衡量采用度）与 SuperCLUE 中文综合（衡量语种适配）自 2026-12-16 起权重置 0，不再影响综合分，仅作参考数据继续抓取展示；因此本日及此后的综合分与 12-16 之前的快照不可直接比较。</p>
<p class="note">源码与权重配置：<a href="https://github.com/TangHuaiZhe/llm-rank-daily">github.com/TangHuaiZhe/llm-rank-daily</a></p>

<h2>榜单链接</h2>
{board_links(today)}
<p class="note">上表即本页的全部数据来源，点链接可直达原始榜单核对。前两行为参与评分的<b>能力榜</b>（LMArena 智能体竞技场经第三方镜像抓取，AA 智能指数因官方站封机房 IP 亦走镜像）；后两行为权重 0 的<b>参考榜</b>，走官方站，只展示抓取状态与原始数据，不进入综合分。</p>

<footer>
  <p>数据来源：LMArena 智能体竞技场（经第三方镜像）、Artificial Analysis 智能指数（经第三方镜像）两项能力榜等权计分；OpenRouter 真实用量、SuperCLUE 中文综合为参考项，不计分。各站数据更新时间不同，以页面标注为准；本页仅为公开数据的聚合复算，不构成任何评测结论。</p>
  <p>每日北京时间 07:50 在本机抓取各榜并推送当日快照，随后由 GitHub Actions 构建并发布本页，08:30 推送当日摘要。</p>
</footer>
</div></body></html>"""


DOMESTIC = {"DeepSeek", "ByteDance", "Zhipu AI", "Alibaba", "Moonshot AI", "Tencent",
           "MiniMax", "Baidu", "StepFun", "Xiaomi", "InclusionAI"}
CODING_COLS = [("tb4", "TB4"), ("vibe", "Vibe"), ("swe", "SWE"), ("livebench", "LiveBench"),
               ("frontiercode", "Frontier"), ("webdev", "WebDev")]


def _fmt(v, suffix=""):
    if v is None:
        return '<span class="dim-dash">—</span>'
    return f"{v:g}{suffix}"


def coding_row(r: dict) -> str:
    dims = r.get("dims") or {}
    cells = []
    for key, _ in CODING_COLS:
        v = dims.get(key)
        suffix = "%" if key != "webdev" and v is not None else ""
        cells.append(f'<td class="{"dim-dash" if v is None else ""}">{_fmt(v, suffix)}</td>')
    tag = '<span class="pill" style="padding:0 6px;font-size:11px">国产</span>' if r["vendor"] in DOMESTIC else ""
    return (
        f'<tr><td>{r["rank"]}</td>'
        f'<td class="model"><span class="mrow">{vendor_badge(r["vendor"])}<b>{r["model"]}</b>'
        f'<span class="vendor">{r["vendor"]}</span>{tag}</span></td>'
        f'<td><b>{r["index"]:.1f}</b></td>{"".join(cells)}</tr>'
    )


def coding_page(day: dict) -> str:
    items = day.get("items") or []
    gen = day.get("generated_at", "").replace("T", " ").replace("+00:00", " UTC")
    stale = day.get("stale")
    stale_txt = f'该源本次抓取失败，沿用 {day.get("stale_from") or ""} 的数据。' if stale else ""
    if not items:
        return ""
    head = "".join(f"<th>{label}</th>" for _, label in CODING_COLS)
    rows = "".join(coding_row(r) for r in items)
    dom = sorted([r for r in items if r["vendor"] in DOMESTIC], key=lambda r: -r["index"])
    dom_rows = "".join(coding_row(r) for r in dom)

    top = items[0]
    second = items[1] if len(items) > 1 else None
    gap = f"，领先第 2 名 {top['index'] - second['index']:.1f} 分" if second else ""
    dom_top = dom[0] if dom else None
    dom_line = (f'国产最高是 <b>{dom_top["model"]}</b>（{dom_top["vendor"]}），指数 {dom_top["index"]:.1f}，'
                f'全榜第 {dom_top["rank"]} 位；共 {len(dom)} 个国产模型在榜。' if dom_top else "本期无国产模型在榜。")

    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Coding 榜 · {day['date']}</title>
<meta name="description" content="按 coding 能力单独排的模型榜，覆盖国际与国产模型">
<link rel="stylesheet" href="assets/style.css">
</head><body><div class="wrap">
<div class="masthead">
  <div><h1>Coding 榜</h1><p class="sub">{day['date']} · 数据读取 {gen}</p></div>
  <p class="sub"><a href="index.html" style="color:inherit">← 综合榜</a> · <a href="history.html" style="color:inherit">历史趋势 →</a></p>
</div>

<h2>要点</h2>
<ul class="key">
  <li>Coding 指数第一是 <b>{top['model']}</b>（{top['vendor']}），{top['index']:.1f} 分{gap}。</li>
  <li>{dom_line}</li>
  <li>本榜只看写代码相关的实测（终端任务、端到端生成、SWE、LiveBench、FrontierCode、前端盲测），与首页综合榜口径不同，分数不可互换比较。</li>
</ul>

<h2>Coding 排名</h2>
<table>
<thead><tr><th>#</th><th class="model">模型</th><th>Index</th>{head}</tr></thead>
<tbody>{rows}</tbody>
</table>
<p class="note">未测项显示「—」，不补分、不估算；行数即该榜当期有评分记录的全部模型（{len(items)} 个）。{stale_txt}</p>

<h2>国产模型</h2>
<table>
<thead><tr><th>#</th><th class="model">模型</th><th>Index</th>{head}</tr></thead>
<tbody>{dom_rows}</tbody>
</table>
<p class="note">国产口径同首页国产榜（DeepSeek、字节、智谱、阿里、月之暗面、腾讯、MiniMax、百度、阶跃、小米、无问芯穹）；上表按 Index 降序，「#」列仍是全榜位次。</p>

<h2>口径与来源</h2>
<p class="note">Index 为 LLMBenchmark.ai 的 Coding Index：由 Terminal-Bench 4、Vibe Code Bench、SWE-bench (Vals)、LiveBench Coding、FrontierCode、WebDev Arena 六项 coding 评测加权得到，第三方已算好的指数，本页直接引用，不做二次加权或重算。该站每日刷新，本页每日 07:50 在本机抓取一次。</p>
<p class="note">数据源：<a href="https://llmbenchmark.ai/rankings/vibe-coding" target="_blank" rel="noopener">llmbenchmark.ai/rankings/vibe-coding</a></p>

<footer>
  <p>本页为 coding 专项榜，与首页「大模型能力日报」的综合榜（LMArena 智能体竞技场 + AA 智能指数）分属不同口径：综合榜衡量整体能力面，本页只看 coding 实测表现，两者不可互相替代。</p>
  <p>每日北京时间 07:50 在本机抓取，GitHub Actions 构建发布。</p>
</footer>
</div></body></html>"""


def sparkline(series: list[tuple[str, float]], w: int = 620, h: int = 150) -> str:
    if len(series) < 2:
        return ""
    dates = [d for d, _ in series]
    vals = [v for _, v in series]
    lo, hi = min(vals) - 2, max(vals) + 2
    pad = 28
    step = (w - pad * 2) / (len(series) - 1)
    pts = [(pad + i * step, h - pad - (v - lo) / (hi - lo) * (h - pad * 2)) for i, v in enumerate(vals)]
    path = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(pts))
    last = pts[-1]
    return (
        f'<svg class="spark" viewBox="0 0 {w} {h}" width="100%" height="{h}" role="img" aria-label="综合分趋势">'
        f'<path d="{path}" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>'
        f'<circle cx="{last[0]:.1f}" cy="{last[1]:.1f}" r="3.5" fill="currentColor"/>'
        f'<text x="{pad}" y="{h - 6}" font-size="11" fill="currentColor" opacity=".55">{dates[0]}</text>'
        f'<text x="{w - pad}" y="{h - 6}" font-size="11" fill="currentColor" opacity=".55" text-anchor="end">{dates[-1]}</text>'
        f'<text x="{pad}" y="16" font-size="11" fill="currentColor" opacity=".55">{hi - 2:.0f}</text>'
        f'</svg>'
    )


def render_history(all_days: list[dict]) -> str:
    days = sorted(all_days, key=lambda d: d["date"])
    rows = []
    for d in reversed(days[-60:]):
        rk = d["ranking"][:5]
        top = rk[0] if rk else None
        names = " · ".join(r["model"] for r in rk[1:4])
        rows.append(
            f'<tr><td>{d["date"]}</td><td class="model"><span class="mrow">{vendor_badge(top["vendor"]) if top else ""}<b>{top["model"] if top else "—"}</b></span></td>'
            f'<td>{top["score"] if top else "—"}</td><td class="model" style="text-align:left;color:var(--muted)">{names}</td></tr>'
        )

    # 近 14 天综合分趋势：当前前 5 名
    charts = []
    if len(days) >= 2:
        recent = days[-14:]
        top_models = [r["model"] for r in days[-1]["ranking"][:5]]
        for m in top_models:
            series = []
            for d in recent:
                hit = next((r for r in d["ranking"] if r["model"] == m), None)
                if hit:
                    series.append((d["date"][5:], hit["score"]))
            if len(series) >= 2:
                charts.append(f'<h2>{m}</h2><div class="chart" style="color:var(--accent)">{sparkline(series)}</div>')

    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>历史趋势 · 大模型能力日报</title>
<link rel="stylesheet" href="assets/style.css">
</head><body><div class="wrap">
<div class="masthead">
  <div><h1>历史趋势</h1><p class="sub">共 {len(days)} 份每日快照</p></div>
  <p class="sub"><a href="index.html" style="color:inherit">← 今日榜</a></p>
</div>
{''.join(charts) if charts else '<p class="note">历史快照不足两期，趋势图将在明日起出现。</p>'}
<h2>每日快照</h2>
<table><thead><tr><th>日期</th><th class="model">第一名</th><th>分数</th><th class="model">紧随其后</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<footer><p>分数为当期加权综合分。2026-12-16 起口径改为两个能力榜等权（LMArena 智能体竞技场 50% + AA 智能指数 50%），OpenRouter 用量与 SuperCLUE 中文权重置 0；此前快照按四榜 35/35/15/15 计算，故曲线在 12-16 处存在口径断点，不可直接比较。</p>
<p>计分榜：{" · ".join(f'<a href="{board_href(b)}" target="_blank" rel="noopener">{b["name"]}</a>（{int(round(b["weight"]*100))}%）' for b in SCORING)}；参考榜（不计分）：{" · ".join(f'<a href="{board_href(b)}" target="_blank" rel="noopener">{b["name"]}</a>' for b in REFERENCE)}。</p></footer>
</div></body></html>"""


def main() -> int:
    os.makedirs(os.path.join(SITE, "assets"), exist_ok=True)
    if os.path.isdir(ASSETS):
        shutil.copytree(ASSETS, os.path.join(SITE, "assets/vendors"), dirs_exist_ok=True)
    with open(os.path.join(SITE, "assets/style.css"), "w", encoding="utf-8") as fh:
        fh.write(CSS)

    data_dir = os.path.join(ROOT, "data")
    days = []
    for fn in sorted(os.listdir(data_dir)):
        if fn.endswith(".json"):
            try:
                days.append(json.load(open(os.path.join(data_dir, fn), encoding="utf-8")))
            except Exception as exc:  # noqa: BLE001
                print(f"[warn] 跳过损坏文件 {fn}: {exc}")
    if not days:
        raise SystemExit("data/ 下没有可用快照")

    days.sort(key=lambda d: d["date"])
    today = days[-1]
    prev = days[-2] if len(days) >= 2 else None

    with open(os.path.join(SITE, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(render_index(today, prev))
    with open(os.path.join(SITE, "history.html"), "w", encoding="utf-8") as fh:
        fh.write(render_history(days))

    coding_dir = os.path.join(ROOT, "data", "coding")
    coding_day = None
    if os.path.isdir(coding_dir):
        for fn in sorted(os.listdir(coding_dir)):
            if fn.endswith(".json"):
                try:
                    coding_day = json.load(open(os.path.join(coding_dir, fn), encoding="utf-8"))
                except Exception as exc:  # noqa: BLE001
                    print(f"[warn] 跳过损坏的 coding 快照 {fn}: {exc}")
    if coding_day and coding_day.get("items"):
        with open(os.path.join(SITE, "coding.html"), "w", encoding="utf-8") as fh:
            fh.write(coding_page(coding_day))
    with open(os.path.join(SITE, "data.json"), "w", encoding="utf-8") as fh:
        json.dump({"date": today["date"], "ranking": today["ranking"], "boards": {
            k: {"ok": v["ok"], "stale": v["stale"], "source": v["source"], "via": v["via"]}
            for k, v in today["boards"].items()}}, fh, ensure_ascii=False, indent=2)

    print(f"已生成 site/index.html 与 site/history.html（{len(days)} 份快照，最新 {today['date']}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
