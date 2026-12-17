# 大模型能力日报

每天北京时间 07:50，在本地 Mac mini 抓取公开榜单、按固定权重合成一份大模型能力排名，提交快照后由 GitHub Actions 构建静态页并发布到 GitHub Pages；08:30 推送日报。每天留一份 JSON 快照，可回溯、可复算。

抓取只在本机跑（`scripts/mac_daily.sh` + LaunchAgent `com.tangnb.llmrank.daily`），Actions 不再定时抓取：它只在 `data/**` 等路径有推送时构建发布，且当日快照已存在时跳过云端抓取。

> 这不是又一个"模型排行榜"，而是**多个榜单的加权复算**：单看任何一个榜都会被它的评测口径牵着走，这里把能力、偏好、真实用量和中文场景放在一起看。

## 页面

- `index.html`：今日综合排名（每行带厂商图标）+ 国产模型榜 + 数据源状态与榜单链接 + 算法说明
- `coding.html`：Coding 专榜（LLMBenchmark Coding Index，六项 coding 评测合成），全模型 101 行 + 国产子表，与综合榜口径分开
- `history.html`：每日快照与近期综合分趋势

## 参与合成的榜单

| key | 榜单 | 权重 | 它回答的问题 |
|---|---|---|---|
| `agent` | LMArena 智能体竞技场 | 50% | 真实 agent 会话里谁更能把事做完 |
| `intel` | Artificial Analysis 智能指数 | 50% | 客观评测下谁最聪明 |
| `usage` | OpenRouter 真实用量 | 0%（参考） | 开发者实际在用什么——只反映采用度，不是能力 |
| `zh` | SuperCLUE 中文综合 | 0%（参考） | 中文场景谁更强——只反映语种适配，不是能力 |

2026-12-16 起口径收敛到两个能力榜等权。原先参与计分的 OpenRouter 用量（周 token 消耗）与 SuperCLUE 中文综合（中文场景分）衡量的是采用度和语种适配，与"模型能力"不是一回事，权重置 0：仍照常抓取、仍在页面「榜单链接」区块展示状态与原始链接，但不再进入综合分。此前快照按四榜 35/35/15/15 计算，故 12-16 是口径断点，跨日分数不可直接比较。

原先还有一个「LMArena 文本竞技场（人类偏好）」维度。它被移除了：lmarena.ai 对 GitHub Actions 的机房 IP 做云防火墙封禁（返回 685 字节的 blocked 页，换 UA、上无头浏览器都无效），而能找到的镜像站要么只有 3 行有效数据，要么不提供完整文本榜。与其拿残表凑数，不如少一个维度并把权重重新分配。如果你在别的环境有稳定出口 IP，可以在 `scripts/sources.py` 里把该维度加回来。

权重写在 `config/weights.json`，改完提交即生效，历史快照按当时权重计算。

## 计分规则

- 榜内第 1 名记 100 分，每降一位减 5 分，最低 0 分；
- **某模型未进入某榜** ⇒ 该维度按**中性分 50** 计，不剔除权重。这样"只在一个榜上很靠前"的模型不会因为权重被重新归一而被高估；
- 综合分 = 权重 > 0 的能力维度（当前为智能体竞技场、AA 智能指数各 50%）加权平均；
- 页面上展示的是各维度的**位次**，破折号代表未上榜。

## 目录

```
assets/vendors/      厂商图标（Simple Icons / Iconify logos / 官方 favicon，方形，构建时复制进 site/assets/vendors）
config/weights.json   权重与榜单元信息
scripts/sources.py    各榜抓取器（官方 → 镜像 → 聚合站，逐级回退）
scripts/fetch.py      抓取调度，落 raw/<date>/<board>.json
scripts/compute.py    归一化 + 加权，落 data/<date>.json
scripts/build.py      渲染 site/
data/<date>.json      每日快照（提交进仓库，是唯一事实来源）
.github/workflows/daily.yml
```

## 本地跑

```bash
pip install -r requirements.txt
python -m playwright install chromium

python scripts/fetch.py      # 抓取，失败不中断
python scripts/compute.py    # 计算综合分
python scripts/build.py      # 生成 site/
open site/index.html
```

只想改算法不重抓数据：直接跑 `compute.py` + `build.py`。

## 几个已知限制

- **依赖本机在线**：抓取在 Mac mini 上跑（07:50），机器睡眠时任务会顺延到下次唤醒，可能赶不上 08:30 推送；建议把节能设置设为不休眠，或用 `pmset repeat wakeorpoweron` 定时唤醒。
- **60 天停用**：仓库连续 60 天无活动，定时工作流会被自动禁用。这里每天都会提交快照，正常不会触发；长期不跑需要手动 re-enable。
- **反爬**：LMArena 与 Artificial Analysis 有 Cloudflare 保护，GitHub 公有 runner 的 IP 也可能被拦。抓取器按"官方 → 镜像 → 聚合站"回退，全失败则沿用上一份数据并在页面标注，**不做任何估算补值**。
- **聚合源滞后**：回退到第三方聚合站时，数值可能比官方晚几小时到一天，页面 `via` 会标 `aggregator`。

## 扩充

新增一个榜单：在 `config/weights.json` 的 `boards` 里加一条，在 `scripts/sources.py` 的 `FETCHERS` 里注册同名 key 的抓取器即可，计算与渲染不用改。
<!-- build 20261211T034453Z -->
