# 权重配置说明

`weights.json` 里各字段的含义，改权重时对照本页看即可。

- `version`：口径版本号。**v1** 为五榜（含 LMArena 文本竞技场 20%）；**v2** 移除文本竞技场，剩余四榜重新分配为 agent 35% / intel 35% / usage 15% / zh 15%。跨版本的综合分不可直接比较。
- `boards[]`：参与加权的榜单。`key` 是内部短名（页面表头与 `dims` 字段都用它），`name` 是展示名，`weight` 是权重（四项之和必须为 1），`question` 说明它回答的问题。
- `score_rule`：
  - `top_score` 榜内第 1 名的得分（100）；
  - `step` 每降一位扣的分（5，最低到 0）；
  - `missing` 某模型未进入该榜时使用的中性分（50），**不剔除权重**，避免只在一个榜上靠前的模型被高估；
- `display_limit`：页面与 `data/<date>.json` 里 `ranking` 展示的行数（完整榜单保存在 `ranking_all_count` 与各榜 items 里）。

改权重后请同步更新仓库根目录 `README.md` 的表格，否则文档与代码会对不上。
