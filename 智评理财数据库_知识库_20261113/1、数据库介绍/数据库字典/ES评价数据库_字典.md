# ES 评价数据库 - 字典

> **版本**：v1.6
> **创建日期**：2026-07-02
> **最后更新**：2026-10-10（按用户完成分类的最新 Excel 同步；当前 ES 存在性与历史保留字段须区分）
> **数据源**：Elasticsearch 7.17，连接配置以 `scripts/field_maps.py::ES_HOST` 为准（当前默认白名单地址 `http://8.140.252.47:9200`，见 [数据库连接异常处理机制.md](../数据库连接异常处理机制.md)）
> **索引口径**：本字典重点描述 `evaluates` 与 `evaluates_*` 评价家族；其他业务索引和运维索引须分开统计，当前索引集合以 ES 实际连接结果为准。
> **字段清单口径**：以最新 [ES评价数据库_字段清单_业务视角.xlsx](ES评价数据库_字段清单_业务视角.xlsx)「全字段清单」及 `scripts/es_field_business_map.py` 生成结果为准；Excel 包含当前字段和历史保留字段，不能将其行数当作当前 ES mapping 字段数。
> **数据总量**：动态值，运行 `python scripts/runtime_stats_check.py --with-es` 查询；下文注明日期的旧文档量仅为历史快照。
> **确认状态**：✅ 30/30 用户确认项已纳入字典

---

## 📋 目录

- [1. 数据源总览](#1-数据源总览)
- [2. 索引间关联关系](#2-索引间关联关系)
- [3. 字段命名模式（动态字段）](#3-字段命名模式动态字段)
- [4. 各索引字段清单](#4-各索引字段清单)
- [5. 业务大类与业务小类分类](#5-业务大类与业务小类分类)
- [6. 中英文字段映射表](#6-中英文字段映射表)
- [7. 数据类型映射](#7-数据类型映射)
- [8. 字段业务含义说明](#8-字段业务含义说明)
- [9. 特殊字段处理规则](#9-特殊字段处理规则)
- [10. 已知不确定项](#10-已知不确定项)

---

## 1. 数据源总览

> 本表为 2026-10-10 实际 ES 只读查询与用户 Excel 逐行核验的自动生成快照。文档数、mapping 字段数与 Excel 保留清单记录数分别列示；后续查询须重新连接 ES，不将快照视为永久当前值。

| 索引 | ES 文档数 | 当前 mapping 一级字段数 | Excel 保留记录数 |
| --- | --- | --- | --- |
| evaluates | 2377 | 64 | 64 |
| evaluates_performance | 2375 | 99 | 99 |
| evaluates_asset | 2375 | 16 | 16 |
| evaluates_trade | 2377 | 33 | 33 |
| evaluates_fee | 2376 | 28 | 36 |
| evaluates_manager | 2197 | 16 | 20 |
| evaluates_peer | 1905 | 984 | 1094 |
| evaluates_drawdown_detail | 2374 | 252 | 252 |
| evaluates_score | 2197 | 80 | 80 |
| evaluates_prediction | 2197 | 38 | 38 |
| evaluates_field_mapping | 1679 | 3 | 3 |

其他业务索引：

| 索引 | ES 文档数 | mapping 一级字段数 |
| --- | --- | --- |
| wealth_daily_product | 21516778 | 24 |
| wealth_affiliate_agencies | 1156491 | 11 |

证据见 [本次 ES 实核快照](../../0、治理总控/20260801数据治理/审计证据_20261010_ES分类同步/es_live_snapshot.json)。当前保留清单中有历史字段未在 mapping 出现；其记录、中文名与业务分类保留，实际取数须先校验存在性。

---

## 2. 索引间关联关系

评价产品业务索引通过 **productId（母产品）** 和 **subId（子产品）** 关联；元数据及其他业务索引须按各自键单独处理：

```
┌─────────────────────────────────────────────────────┐
│  evaluates (主索引) - 产品基础信息         │
│  productId / subId 是主键                           │
└──────┬──────────────────────────────────────────────┘
       │ productId / subId
       ├─→ evaluates_performance (业绩指标)
       ├─→ evaluates_asset (资产配置)
       ├─→ evaluates_trade (交易规则)
       ├─→ evaluates_fee (费用信息)
       ├─→ evaluates_manager (投资经理)
       ├─→ evaluates_peer (同类对比)
       ├─→ evaluates_drawdown_detail (回撤明细)
       ├─→ evaluates_score (评价评分)
       └─→ evaluates_prediction (预测数据)

┌─────────────────────────────────────────────────────┐
│  evaluates_field_mapping (独立元数据索引)           │
│  cnName / enName / category 三元组                  │
└─────────────────────────────────────────────────────┘
```

---

## 3. 字段命名模式（动态字段）

ES 多个索引使用**模式化命名**动态生成大量字段：

### 时间窗口前缀

| 前缀                  | 含义     |
| ------------------- | ------ |
| `7d`                | 近 7 天  |
| `1m`                | 近 1 个月 |
| `3m`                | 近 3 个月 |
| `6m`                | 近 6 个月 |
| `1y`                | 近 1 年  |
| `2y`                | 近 2 年  |
| `3y`                | 近 3 年  |
| `ytd`               | 年初至今   |
| `sinceInception`    | 成立以来   |
| `sinceQuarterStart` | 季初至今   |

### 基础指标（用于 performance）

| 基础名                  | 中文    |
| -------------------- | ----- |
| `annualizedReturn`   | 年化收益率 |
| `maxDrawdown`        | 最大回撤  |
| `sharpeRatio`        | 夏普比率  |
| `calmarRatio`        | 卡玛比率  |
| `volatility`         | 波动率   |
| `downsideVolatility` | 下行波动率 |
| `informationRatio`   | 信息比率  |

### 聚合方式后缀（用于 peer）

| 后缀                    | 含义              |
| --------------------- | --------------- |
| `_peer_max`           | 同类产品最大值         |
| `_peer_min`           | 同类产品最小值         |
| `_peer_mean`          | 同类产品均值          |
| `_peer_median`        | 同类产品中位数         |
| `_peer_p25`           | 同类产品 25% 分位数    |
| `_peer_p75`           | 同类产品 75% 分位数    |
| `_peer_rank`          | 同类产品排名          |
| `_peer_beatCount`     | 跑赢同类产品次数        |
| `_peer_beatRate`      | 跑赢同类产品比例        |
| `_peer_beatRateScore` | 跑赢得分            |
| `_peer_排名评分` / `_peerSameTerm_排名评分` | 排名评分；中文后缀为 ES 字段原名，保留原样 |
| `_peerSameTerm_*`     | 同类同期限产品（多了期限匹配） |

### 聚合方式后缀（用于 drawdown_detail）

| 后缀                            | 含义           |
| ----------------------------- | ------------ |
| `drawdownCount`               | 回撤次数         |
| `belowNavCount`               | 破净次数         |
| `belowNavDrawdownCount`       | 破净回撤次数       |
| `belowBenchmarkDrawdownCount` | 跌破业绩比较基准回撤次数 |
| `reachBenchmarkCount`         | 触及业绩比较基准次数   |
| `reachBenchmarkDrawdownCount` | 触及业绩比较基准回撤次数 |
| `belowBenchmarkDrawdownCount` | 跌破业绩比较基准回撤次数 |
| `reachBenchmarkRate`          | 触及业绩比较基准比例   |
| `excessReturnCount`           | 超额收益次数       |
| `excessReturnRate`            | 超额收益比例       |
| `drawdownDaysRatio`           | 回撤天数比例       |
| `belowNavDaysRatio`           | 破净天数比例       |
| `drawdownMagnitudeStd`        | 回撤幅度标准差      |
| `avgDrawdownDays`             | 平均回撤天数       |
| `avgDrawdownMagnitude`        | 平均回撤幅度       |
| `avgRecoveryDays`             | 平均修复天数       |
| `avgBelowNavDays`             | 平均破净天数       |
| `avgDeclineDays`              | 平均下跌天数       |
| `maxDrawdownDays`             | 最大回撤天数       |
| `maxRecoveryDays`             | 最大修复天数       |
| `maxBelowNavDays`             | 最大破净天数       |
| `maxDeclineDays`              | 最大下跌天数       |
| `totalBelowNavDays`           | 累计破净天数       |
| `totalDeclineDays`            | 累计下跌天数       |
| `totalDrawdownDays`           | 累计回撤天数       |
| `totalRecoveryDays`           | 累计修复天数       |

---

## 4. 各索引字段清单

逐字段原名、中文名、类型、业务大类与业务小类以 [最新业务视角 Excel](ES评价数据库_字段清单_业务视角.xlsx)「全字段清单」为准；当前存在性及完整字段表见 [ES 业务索引数据字典](数据字典_ES评价_13索引.md)。本节仅按同一份 Excel 自动生成索引分类摘要，避免旧版手工字段表与新人工分类同时形成冲突来源。

> 2026-10-10 核验：清单全部记录已完成两级分类，当前 mapping 覆盖字段类型与清单一致。历史保留记录不代表当前可查询字段；`evaluates_field_mapping` 是独立元数据索引，不参与产品记录关联。

### 4.1 evaluates

> **业务大类分布**（2026-10-10 Excel 快照）：理财产品基本信息表 29 / 理财产品净值与规模表 6 / 理财产品收益评价数据表 5 / 理财产品综合评价数据表 4 / 理财产品综合评价结果表 3 / 理财产品技术表 3 / 理财产品收益评价结果表 3 / 理财产品风险评价结果表 3 / 理财产品交易规则表 2 / 理财产品基础信息表 2 / 同类同期限产品综合表 2 / 理财产品风险评价数据表 1 / 理财产品投资经理表 1
> **业务小类分布**（2026-10-10 Excel 快照）：基本信息 12 / 净值与规模 10 / 状态与日期 6 / 业绩表现 5 / 期限信息 4 / 投资性质 4 / 募集信息 4 / 综合评分 3 / 同类同期限对比 3 / 收益评分 3 / 风险评分 3 / 交易规则 2 / 产品标识 2 / 风险表现 1 / 投资经理 1 / 同类对比 1

### 4.2 evaluates_performance

> **业务大类分布**（2026-10-10 Excel 快照）：理财产品风险评价数据表 28 / 理财产品综合评价数据表 24 / 理财产品风险评价结果表 16 / 理财产品综合评价结果表 15 / 理财产品收益评价数据表 9 / 理财产品收益评价结果表 5 / 理财产品技术表 2
> **业务小类分布**（2026-10-10 Excel 快照）：风险表现 37 / 风险调整后收益 24 / 综合定量评分 15 / 业绩表现 9 / 风险定量评分 7 / 收益定量评分 5 / 产品标识 2

### 4.3 evaluates_asset

> **业务大类分布**（2026-10-10 Excel 快照）：理财产品资产配置表 14 / 理财产品技术表 2
> **业务小类分布**（2026-10-10 Excel 快照）：资产配置 14 / 产品标识 2

### 4.4 evaluates_trade

> **业务大类分布**（2026-10-10 Excel 快照）：理财产品交易规则表 24 / 理财产品业绩比较基准表 4 / 理财产品收益评价结果表 2 / 理财产品技术表 2 / 理财产品风险评价结果表 1
> **业务小类分布**（2026-10-10 Excel 快照）：交易规则 27 / 业绩比较基准 4 / 产品标识 2

### 4.5 evaluates_fee

> **业务大类分布**（2026-10-10 Excel 快照）：理财产品费率信息表 31 / 理财产品收益评价结果表 3 / 理财产品技术表 2
> **业务小类分布**（2026-10-10 Excel 快照）：费率信息 34 / 产品标识 2

### 4.6 evaluates_manager

> **业务大类分布**（2026-10-10 Excel 快照）：理财产品投资经理表 14 / 理财产品收益评价结果表 4 / 理财产品技术表 2
> **业务小类分布**（2026-10-10 Excel 快照）：投资经理 18 / 产品标识 2

### 4.7 evaluates_peer

> **业务大类分布**（2026-10-10 Excel 快照）：理财产品风险评价数据表 208 / 理财产品综合评价数据表 174 / 同类同期限产品风险表 150 / 同类产品风险表 150 / 同类同期限产品综合表 96 / 同类产品综合表 96 / 理财产品收益评价数据表 96 / 同类同期限产品收益表 54 / 同类产品收益表 54 / 理财产品综合评价结果表 6 / 理财产品风险评价结果表 6 / 理财产品收益评价结果表 2 / 理财产品技术表 2
> **业务小类分布**（2026-10-10 Excel 快照）：同类同期限对比 488 / 同类对比 488 / 同类同期限风险击败 26 / 同类风险击败 25 / 同类综合击败 21 / 同类同期限综合击败 20 / 同类同期限收益击败 12 / 同类收益击败 12 / 产品标识 2

字段原名可包含 `_排名评分` 中文后缀，如 `sinceInception_calmarRatio_peerSameTerm_排名评分`；它与 `_rank` 排名字段分别存在。动态窗口/指标/聚合组合须以实际 mapping 为准，不假设所有窗口具有相同后缀集合。

### 4.8 evaluates_drawdown_detail

> **业务大类分布**（2026-10-10 Excel 快照）：理财产品回撤详情数据表 160 / 理财产品破净详情数据表 50 / 理财产品达基详情数据表 40 / 理财产品技术表 2
> **业务小类分布**（2026-10-10 Excel 快照）：风险表现 230 / 业绩表现 20 / 产品标识 2

### 4.9 evaluates_score

> **业务大类分布**（2026-10-10 Excel 快照）：理财产品风险评价结果表 36 / 理财产品收益评价结果表 33 / 理财产品综合评价结果表 9 / 理财产品技术表 2
> **业务小类分布**（2026-10-10 Excel 快照）：风险定性评分 32 / 收益定性评分 28 / 综合定性评分 8 / 收益定量评分 5 / 风险定量评分 4 / 产品标识 2 / 综合定量评分 1

### 4.10 evaluates_prediction

> **业务大类分布**（2026-10-10 Excel 快照）：理财产品综合评价结果表 12 / 理财产品收益评价结果表 12 / 理财产品风险评价结果表 12 / 理财产品技术表 2
> **业务小类分布**（2026-10-10 Excel 快照）：综合评分效果 9 / 收益评分效果 9 / 风险评分效果 9 / 综合评分击败 3 / 收益评分击败 3 / 风险评分击败 3 / 产品标识 2

### 4.11 evaluates_field_mapping

> **业务大类分布**（2026-10-10 Excel 快照）：理财产品技术表 3
> **业务小类分布**（2026-10-10 Excel 快照）：字段元数据 3

---

## 5. 业务大类与业务小类分类

> **唯一分类来源**：[ES评价数据库_字段清单_业务视角.xlsx](ES评价数据库_字段清单_业务视角.xlsx)「全字段清单」的业务大类、业务小类两列（用户人工设置）。以下表格为 2026-10-10 从逐行清单自动统计的快照，后续更新须重新生成，不能沿用旧汇总工作表。
> **口径边界**：业务分类采用用户 Excel；字段名、类型和存在性采用当前 ES。清单包含历史保留字段，分类完成不等于所有字段当前可查询。
> **分类含义**：业务大类决定业务数据表归属，业务小类决定分析维度；业务小类与导出任务主题是不同维度。业务大类已覆盖基础信息、资产配置、交易规则等，不再限于旧版参考文件的输出 Sheet。

### 5.1 业务大类清单

| 业务大类 | 字段清单记录数 | 涉及索引（记录数） |
| --- | --- | --- |
| 理财产品风险评价数据表 | 237 | evaluates（1）、evaluates_performance（28）、evaluates_peer（208） |
| 理财产品综合评价数据表 | 202 | evaluates（4）、evaluates_performance（24）、evaluates_peer（174） |
| 理财产品回撤详情数据表 | 160 | evaluates_drawdown_detail（160） |
| 同类同期限产品风险表 | 150 | evaluates_peer（150） |
| 同类产品风险表 | 150 | evaluates_peer（150） |
| 理财产品收益评价数据表 | 110 | evaluates（5）、evaluates_performance（9）、evaluates_peer（96） |
| 同类同期限产品综合表 | 98 | evaluates（2）、evaluates_peer（96） |
| 同类产品综合表 | 96 | evaluates_peer（96） |
| 理财产品风险评价结果表 | 74 | evaluates（3）、evaluates_performance（16）、evaluates_trade（1）、evaluates_peer（6）、evaluates_score（36）、evaluates_prediction（12） |
| 理财产品收益评价结果表 | 64 | evaluates（3）、evaluates_performance（5）、evaluates_trade（2）、evaluates_fee（3）、evaluates_manager（4）、evaluates_peer（2）、evaluates_score（33）、evaluates_prediction（12） |
| 同类同期限产品收益表 | 54 | evaluates_peer（54） |
| 同类产品收益表 | 54 | evaluates_peer（54） |
| 理财产品破净详情数据表 | 50 | evaluates_drawdown_detail（50） |
| 理财产品综合评价结果表 | 45 | evaluates（3）、evaluates_performance（15）、evaluates_peer（6）、evaluates_score（9）、evaluates_prediction（12） |
| 理财产品达基详情数据表 | 40 | evaluates_drawdown_detail（40） |
| 理财产品费率信息表 | 31 | evaluates_fee（31） |
| 理财产品基本信息表 | 29 | evaluates（29） |
| 理财产品交易规则表 | 26 | evaluates（2）、evaluates_trade（24） |
| 理财产品技术表 | 24 | evaluates（3）、evaluates_performance（2）、evaluates_asset（2）、evaluates_trade（2）、evaluates_fee（2）、evaluates_manager（2）、evaluates_peer（2）、evaluates_drawdown_detail（2）、evaluates_score（2）、evaluates_prediction（2）、evaluates_field_mapping（3） |
| 理财产品投资经理表 | 15 | evaluates（1）、evaluates_manager（14） |
| 理财产品资产配置表 | 14 | evaluates_asset（14） |
| 理财产品净值与规模表 | 6 | evaluates（6） |
| 理财产品业绩比较基准表 | 4 | evaluates_trade（4） |
| 理财产品基础信息表 | 2 | evaluates（2） |

### 5.2 业务小类清单

评分、评分击败的小类通过评分组合机制选择；其余辅助小类从当前生成映射动态获取，按导出主题底层逻辑分批呈现，不硬编码批次数。

| 业务小类 | 字段清单记录数 | 涉及索引（记录数） |
| --- | --- | --- |
| 同类同期限对比 | 491 | evaluates（3）、evaluates_peer（488） |
| 同类对比 | 489 | evaluates（1）、evaluates_peer（488） |
| 风险表现 | 268 | evaluates（1）、evaluates_performance（37）、evaluates_drawdown_detail（230） |
| 业绩表现 | 34 | evaluates（5）、evaluates_performance（9）、evaluates_drawdown_detail（20） |
| 费率信息 | 34 | evaluates_fee（34） |
| 风险定性评分 | 32 | evaluates_score（32） |
| 交易规则 | 29 | evaluates（2）、evaluates_trade（27） |
| 收益定性评分 | 28 | evaluates_score（28） |
| 同类同期限风险击败 | 26 | evaluates_peer（26） |
| 同类风险击败 | 25 | evaluates_peer（25） |
| 风险调整后收益 | 24 | evaluates_performance（24） |
| 同类综合击败 | 21 | evaluates_peer（21） |
| 产品标识 | 20 | evaluates（2）、evaluates_performance（2）、evaluates_asset（2）、evaluates_trade（2）、evaluates_fee（2）、evaluates_manager（2）、evaluates_peer（2）、evaluates_drawdown_detail（2）、evaluates_score（2）、evaluates_prediction（2） |
| 同类同期限综合击败 | 20 | evaluates_peer（20） |
| 投资经理 | 19 | evaluates（1）、evaluates_manager（18） |
| 综合定量评分 | 16 | evaluates_performance（15）、evaluates_score（1） |
| 资产配置 | 14 | evaluates_asset（14） |
| 基本信息 | 12 | evaluates（12） |
| 同类同期限收益击败 | 12 | evaluates_peer（12） |
| 同类收益击败 | 12 | evaluates_peer（12） |
| 风险定量评分 | 11 | evaluates_performance（7）、evaluates_score（4） |
| 净值与规模 | 10 | evaluates（10） |
| 收益定量评分 | 10 | evaluates_performance（5）、evaluates_score（5） |
| 综合评分效果 | 9 | evaluates_prediction（9） |
| 收益评分效果 | 9 | evaluates_prediction（9） |
| 风险评分效果 | 9 | evaluates_prediction（9） |
| 综合定性评分 | 8 | evaluates_score（8） |
| 状态与日期 | 6 | evaluates（6） |
| 期限信息 | 4 | evaluates（4） |
| 投资性质 | 4 | evaluates（4） |
| 募集信息 | 4 | evaluates（4） |
| 业绩比较基准 | 4 | evaluates_trade（4） |
| 综合评分 | 3 | evaluates（3） |
| 收益评分 | 3 | evaluates（3） |
| 风险评分 | 3 | evaluates（3） |
| 综合评分击败 | 3 | evaluates_prediction（3） |
| 收益评分击败 | 3 | evaluates_prediction（3） |
| 风险评分击败 | 3 | evaluates_prediction（3） |
| 字段元数据 | 3 | evaluates_field_mapping（3） |

### 5.3 分类完整性与强制字段

本次逐行检查：业务大类、业务小类均已填写，没有未关联分类行。`productId`、`subId`、同类分组等强制字段仍按导出主题规则保留；元数据索引的分类只服务字典检索，不能当作产品数据索引关联导出。

### 5.4 业务大类 × 索引 分布矩阵

| 索引 | 理财产品净值与规模表 | 理财产品收益评价数据表 | 理财产品综合评价结果表 | 理财产品交易规则表 | 理财产品技术表 | 理财产品风险评价数据表 | 理财产品基本信息表 | 理财产品投资经理表 | 理财产品综合评价数据表 | 理财产品基础信息表 | 同类同期限产品综合表 | 理财产品收益评价结果表 | 理财产品风险评价结果表 | 理财产品资产配置表 | 理财产品业绩比较基准表 | 理财产品费率信息表 | 同类同期限产品收益表 | 同类产品收益表 | 同类产品综合表 | 同类同期限产品风险表 | 同类产品风险表 | 理财产品破净详情数据表 | 理财产品回撤详情数据表 | 理财产品达基详情数据表 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| evaluates | 6 | 5 | 3 | 2 | 3 | 1 | 29 | 1 | 4 | 2 | 2 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| evaluates_performance | 0 | 9 | 15 | 0 | 2 | 28 | 0 | 0 | 24 | 0 | 0 | 5 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| evaluates_asset | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| evaluates_trade | 0 | 0 | 0 | 24 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 1 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| evaluates_fee | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 31 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| evaluates_manager | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 14 | 0 | 0 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| evaluates_peer | 0 | 96 | 6 | 0 | 2 | 208 | 0 | 0 | 174 | 0 | 96 | 2 | 6 | 0 | 0 | 0 | 54 | 54 | 96 | 150 | 150 | 0 | 0 | 0 |
| evaluates_drawdown_detail | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 50 | 160 | 40 |
| evaluates_score | 0 | 0 | 9 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 33 | 36 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| evaluates_prediction | 0 | 0 | 12 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 12 | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| evaluates_field_mapping | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### 5.5 业务小类 × 索引 分布矩阵

字段级明细见 Excel「全字段清单」。运行 `python scripts/tools/gen_es_field_business_map.py` 更新 `scripts/es_field_business_map.py`，分类查询须以 `(索引, ES 字段原名)` 为标识；同名字段在不同索引中可有不同分类。

### 5.6 与导出主题的关系

导出前选择评分组合与业务小类，按生成分类映射筛选字段，并保留强制导出项。所选字段必须存在于当前 ES mapping；历史保留字段只作为字典与分类记录，不允许自动改名或静默替换成相似字段。具体选择机制与缺口处理以 [每日评价结果导出底层逻辑.md](../../2、业务数据导出/每日评价结果/每日评价结果导出底层逻辑.md) 为准。

---

## 6. 中英文字段映射表

### 6.1 完整映射来源

映射表来源：[scripts/field_maps.py](../../scripts/field_maps.py) 中的常量：

- `MANUAL_MAP`（中文→英文，约 100+ 条）
- `METRIC_MAP`（业绩指标）
- `PREDICTION_MAP`（预测字段）
- `DRAWDOWN_DETAIL_MAP`（回撤明细）
- `PEER_METRIC_MAP`（同类对比指标）
- `PEER_RANK_SUFFIX_MAP`（同类对比后缀）
- `PREDICTION_SUFFIX_MAP`（预测后缀）

静态映射与动态拼接共同解释字段，实际覆盖以运行时映射解析和字段清单对账结果为准。

### 6.2 映射来源与覆盖核对

完整字段中文名与人工业务分类以最新 Excel 为准；ES 元数据 `evaluates_field_mapping` 可补充实际字段中文名。`MANUAL_MAP` 的静态覆盖率不能代表完整动态字段的中文映射能力，禁止沿用旧版低覆盖率表判定为缺失。

分类映射按 `(索引, 字段原名)` 查询；元数据按 `(category, enName)` 查询，避免同名字段跨索引覆盖。中文名缺失时声明缺失，不能自行改写字段原名。

---

## 7. 数据类型映射

### 7.1 ES → Python 数据类型

| ES Type   | Python Type | Pandas Type | 说明            |
| --------- | ----------- | ----------- | ------------- |
| `keyword` | str         | object      | 精确匹配字符串       |
| `text`    | str         | object      | 分词字符串         |
| `date`    | str (ISO)   | datetime64  | YYYY-MM-DD 格式 |
| `long`    | int         | int64       | -             |
| `integer` | int         | int64       | -             |
| `double`  | float       | float64     | -             |
| `float`   | float       | float64     | -             |
| `boolean` | bool        | bool        | -             |

### 7.2 数值单位约定（✅ 已确认 2026-07-02）

#### 7.2.1 业绩指标单位（重要！与 MySQL 不同）

| 指标                         | ES 中是否 ×100 | MySQL 中是否 ×100 | 整合后约定                    |
| -------------------------- | ----------- | -------------- | ------------------------ |
| `annualizedReturn` 年化收益率   | ✅ 是         | ✅ 是            | **统一为小数**（ES 字段值需除以 100） |
| `maxDrawdown` 最大回撤         | ✅ 是         | ❌ 否            | **统一为小数**（ES 字段值需除以 100） |
| `volatility` 波动率           | ✅ 是         | ❌ 否            | **统一为小数**（ES 字段值需除以 100） |
| `downsideVolatility` 下行波动率 | ✅ 是         | ❌ 否            | **统一为小数**（ES 字段值需除以 100） |
| `sharpeRatio` 夏普比率         | ❌ 否         | ❌ 否            | 绝对值（如 1.5）               |
| `calmarRatio` 卡玛比率         | ❌ 否         | ❌ 否            | 绝对值                      |
| `informationRatio` 信息比率    | ❌ 否         | ❌ 否            | 绝对值                      |

**示例**：

| 数据源                        | `maxDrawdown` 字段值 | 实际意义             |
| -------------------------- | ----------------- | ---------------- |
| MySQL `lh_dc_wealth_*`     | 0.012921          | 1.2921%          |
| ES `evaluates_performance` | 1.2921            | 1.2921%（已被 ×100） |

> 跨数据源整合时，需要把 ES 中已乘 100 的值**除以 100**才能和 MySQL 对齐。

#### 7.2.2 费率单位

**所有费率字段单位是"已 ×100"的结果**。

| 字段                   | ES 字段值 | 实际意义      | 输出时字段名         |
| -------------------- | ------ | --------- | -------------- |
| `salesFee`           | 0.2    | 0.2% /年   | 销售费(%)         |
| `fixedManagementFee` | 0.3    | 0.3% /年   | 固定管理费(%)       |
| `custodyFee`         | 0.025  | 0.025% /年 | 托管费(%)         |
| `feeRate1-6`         | 50.0   | 50%       | feeRate1(%)    |
| `feeRateCap1-4`      | 2.0    | 2% 上限     | feeRateCap1(%) |

#### 7.2.3 其他单位

| 字段                                               | 单位    | 说明                           |
| ------------------------------------------------ | ----- | ---------------------------- |
| `actualRaisingScale` 实际募集规模                      | **元** | -                            |
| `latestScale` 最新规模                               | 元     | -                            |
| `scaleOneMonthAgo` 一月前规模                         | 元     | -                            |
| `scaleChangeRate` 规模变动率                          | %     | 公式：(最新 - 一个月前) / 一个月前 × 100% |
| `minHoldingShare` 最低持有份额                         | **份** | 份额的"份"                       |
| `minRedemptionShare` 最低赎回份额                      | **份** | -                            |
| `subscriptionStartPoint` 认购起点                    | 元     | -                            |
| `investmentManagerTenure` 任职时间                   | **天** | -                            |
| `drawdownDays` / `recoveryDays` / `belowNavDays` | **天** | 回撤/修复/破净天数                   |
| `*Score` 评分字段                                    | 0-100 | **两位小数离散值**，无规定步长            |

### 7.3 类型转换

| ES Type         | 处理方式                    | 原因                                      |
| --------------- | ----------------------- | --------------------------------------- |
| `text` (数值字段)   | 应手动转为 float             | ES 把很多数值字段存为 text（如 `annualizedReturn`） |
| `date`          | 用 `pd.to_datetime()` 转换 | -                                       |
| `keyword` 中的字典值 | 用 MANUAL_MAP 翻译         | 如 `riskLevel = "二级（中低风险）"`              |

### 7.4 跨数据源单位归一化代码

```python
def normalize_es_to_mysql_unit(value, field_name):
    """将 ES 字段值归一化为 MySQL 约定的小数单位"""
    PERCENT_FIELDS_ES = {
        'annualizedReturn', 'maxDrawdown', 'volatility', 'downsideVolatility',
        'salesFee', 'fixedManagementFee', 'custodyFee', 'subscriptionFee',
        'purchaseFee', 'redemptionFee',
        'subscriptionAndPurchaseAndRedemptionFee', 'salesAndManagementAndCustodyFee',
        'feeRate1', 'feeRate2', 'feeRate3', 'feeRate4', 'feeRate5', 'feeRate6',
        'feeRate1And2And3', 'feeRateCap1', 'feeRateCap2', 'feeRateCap3', 'feeRateCap4',
    }
    if field_name in PERCENT_FIELDS_ES and value is not None:
        try:
            return float(value) / 100
        except (ValueError, TypeError):
            return value
    return value
```

---

## 8. 字段业务含义说明

### 8.1 ID 字段（所有索引通用）

| 字段          | 业务含义                                     |
| ----------- | ---------------------------------------- |
| productId   | 母产品 ID，32 位 hash                         |
| subId       | 子产品 ID，32 位 hash，**唯一标识一条记录**（所有业务索引的主键） |
| productCode | 登记编码（银行业理财登记系统）                          |
| saleCode    | 销售代码（机构内部）                               |

### 8.2 时间字段

| 字段                                           | 业务含义              |
| -------------------------------------------- | ----------------- |
| date                                         | 数据快照日期（每天更新）      |
| productEstablishDate / subShareEstablishDate | 母产品/子产品实际成立日      |
| productEndDate / subShareEndDate             | 母产品/子产品实际结束日      |
| feeDate / floatingFeeDate                    | 费率适用日期 / 浮动费率开始日期 |

### 8.3 业绩指标字段

| 字段                 | 计算方法                 | 单位约定（ES 端）                  |
| ------------------ | -------------------- | --------------------------- |
| annualizedReturn   | 年化收益率                | ES ×100（如 1.2921 = 1.2921%） |
| maxDrawdown        | 最大回撤幅度（负数）           | ES ×100（如 -1.5 = -1.5%）     |
| sharpeRatio        | (年化收益 - 无风险利率) / 波动率 | 绝对值                         |
| calmarRatio        | 年化收益 / 最大回撤幅度        | 绝对值                         |
| volatility         | 收益率标准差年化             | ES ×100                     |
| downsideVolatility | 下行波动率                | ES ×100                     |
| informationRatio   | (策略收益 - 基准收益) / 跟踪误差 | 绝对值                         |

### 8.4 费率字段（✅ 已确认 2026-07-02）

| 字段                            | 业务含义            | 备注                                    |
| ----------------------------- | --------------- | ------------------------------------- |
| feeBasis1-6                   | 浮动费率**收费基础**    | 最多 6 个情景，指浮动费率在什么范围内进行收取（如"超过 2.45%"） |
| feeMethod1-6                  | 浮动费率**收费方式**    | "按全部资产的比例" / "按超额收益金额的比例" 等           |
| feeRate1-6                    | 浮动费率收取的**比例范围** | 取值 0-100，存储时去掉百分号，输出时字段名加"%"          |
| feeRate1And2And3              | 三档费率**简单求和**    | 用于阶梯费率合计                              |
| feeRateCap1-4                 | 浮动费率**上限**      | 如 feeRateCap1=2.0 表示"费率不超 2% /年"      |
| salesFee                      | 销售服务费           | 0.2 = 0.2% /年                         |
| fixedManagementFee            | 固定管理费           | -                                     |
| custodyFee                    | 托管费             | -                                     |
| subscriptionFee / purchaseFee | 认购/申购费          | -                                     |
| redemptionFee                 | 赎回费             | -                                     |

### 8.5 客户类型与产品分类（✅ 已确认 2026-07-02）

| 字段                                           | 业务含义       | 备注                                 |
| -------------------------------------------- | ---------- | ---------------------------------- |
| customerType                                 | 销售对象对应的字典值 | **不要深究**（销售对象），**不对外导出**           |
| actualRaisingScale                           | 实际募集规模     | 单位：**元**                           |
| scaleChangeRate                              | 规模变动率      | 公式：(最新 - 一个月前) / 一个月前 × 100%       |
| termType / termCategory / termNatureCategory | 期限相关分类     | **三个字段相互独立，没有关联**                  |
| isMultiShare                                 | 是否多份额      | 与 `isInitialShare`（是否初始份额）**相互独立** |
| generalOrSimplified                          | 一般/简易分类    | -                                  |
| productStrategy                              | 产品策略       | -                                  |
| hasInvestmentManagementReport                | 有无投资管理报告   | -                                  |

### 8.6 净值字段（✅ 已确认 2026-07-02）

| 字段                               | 业务含义                       |
| -------------------------------- | -------------------------- |
| rawLatestAccumulatedNav          | 产品**自己披露**的累计净值            |
| interpolatedLatestAccumulatedNav | **线性插值**计算的累计净值（用于缺失日期的估值） |
| rawLatestNavDate                 | 原始最新净值日期                   |
| interpolatedLatestNavDate        | 插值最新净值日期                   |

### 8.7 投资经理字段（✅ 已确认 2026-07-02）

| 字段                                      | 业务含义                            |
| --------------------------------------- | ------------------------------- |
| investmentManager1/2/3                  | 投资经理姓名（最多 3 个）                  |
| investmentManagerEducation1/2/3         | 投资经理学历（博士 > 硕士 > 本科 > 其他）       |
| investmentManagerExperience1/2/3        | 投资经理从业经验开始日期                    |
| investmentManagerHighestEducation       | 投资经理**最高学历**（按"博士>硕士>本科>其他"优先级） |
| investmentManagerCount                  | 投资经理人数                          |
| investmentManagerChangeCount            | 投资经理变更次数                        |
| investmentManagerTenure                 | 投资经理**任职时间（天）**                 |
| tenureStartDate1/2/3 / tenureEndDate1/2 | 任期起止日期（最多 3 个）                  |

### 8.8 同类对比字段（✅ 已确认 2026-07-02）

| 字段                       | 业务含义                                    |
| ------------------------ | --------------------------------------- |
| peerProductType          | 同类产品类型（与"同类产品类型"字段相同的产品）                |
| peerSameTermProductType  | 同类同期限产品类型（与"同类同期限产品类型"字段相同的产品）          |
| peerSameTermAvgBenchmark | 同类同期限产品的**平均**业绩比较基准                    |
| peerSameTermP25Benchmark | 同类同期限产品的**前 25% 分位数**业绩比较基准             |
| peer_beatCount           | 同类击败**数量**（产品打败了多少同类产品）                 |
| peer_beatRate            | 同类击败**比率**（= 击败数量 / (有效同类产品数 - 同排名产品数)） |
| peerSameTerm_beatCount   | 同类同期限击败数量                               |
| peerSameTerm_beatRate    | 同类同期限击败比率                               |

**示例**：同类产品排名为 1, 2, 2, 3, 3, 4，得分 3 的产品：

- 击败数量 = 1
- 击败比率 = 1 / 4 = 25%

### 8.9 回撤明细字段（✅ 已确认 2026-07-02）

| 字段                                                                           | 业务含义                               |
| ---------------------------------------------------------------------------- | ---------------------------------- |
| drawdownCount                                                                | **回撤次数**（净值下跌次数）                   |
| belowNavDrawdownCount                                                        | **破净回撤次数**（净值跌至 1.0 以下的回撤次数）       |
| reachBenchmarkRate                                                           | **达到业绩比较基准下限的比率**（净值触达业绩比较基准下限的比例） |
| excessReturnRate                                                             | **超过业绩比较基准上限的比率**（净值超过业绩比较基准上限的比例） |
| reachBenchmarkCount                                                          | 触及业绩比较基准次数                         |
| reachBenchmarkDrawdownCount                                                  | 触及业绩比较基准的回撤次数                      |
| belowBenchmarkDrawdownCount                                                  | 跌破业绩比较基准的回撤次数                      |
| belowNavCount                                                                | 破净次数                               |
| belowNavDaysRatio                                                            | 破净天数比例                             |
| drawdownDaysRatio                                                            | 回撤天数比例                             |
| drawdownMagnitudeStd                                                         | 回撤幅度标准差                            |
| avgDrawdownDays / avgRecoveryDays / avgBelowNavDays / avgDeclineDays         | 平均天数（回撤/修复/破净/下跌）                  |
| maxDrawdownDays / maxRecoveryDays / maxBelowNavDays / maxDeclineDays         | 最大天数                               |
| totalDrawdownDays / totalRecoveryDays / totalBelowNavDays / totalDeclineDays | 累计天数                               |

### 8.10 业绩预测字段（✅ 已确认 2026-07-02）

| 字段                                      | 业务含义              |
| --------------------------------------- | ----------------- |
| returnPredictionModelScore_rank         | 收益预测评分**全市场排名**   |
| returnPredictionModelScore_peerRank     | 收益预测评分**同类排名**    |
| returnPredictionModelScore_beatRate     | 收益预测评分**全市场跑赢比率** |
| returnPredictionModelScore_peerBeatRate | 收益预测评分**同类跑赢比率**  |
| returnPredictionTier1_rank              | 收益预测一级分档的全市场排名    |
| returnPredictionTier1_peerRank          | 收益预测一级分档的同类排名     |
| riskPredictionModelScore_*              | 风险预测的对应 4 个聚合方式   |
| comprehensivePredictionModelScore_*     | 综合预测的对应 4 个聚合方式   |

**预测类型 9 种 × 聚合方式 4 种 = 36 字段**

### 8.11 交易规则字段（✅ 已确认 2026-07-02）

| 字段                      | 业务含义           |
| ----------------------- | -------------- |
| purchaseFrequencyDays   | 申购频率（**间隔天数**） |
| redemptionFrequencyDays | 赎回频率（**间隔天数**） |
| 不开放申购（值为文本）             | **不存在申购**这件事情  |
| 不开放赎回（值为文本）             | **没有主动赎回**的情况  |

### 8.12 业绩比较基准字段

| 字段                  | 业务含义                                              |
| ------------------- | ------------------------------------------------- |
| benchmarkForm       | 业绩比较基准类型（单一数值型 / 范围型 / 单一利率型 / 单一债券指数型 / 单一股票指数型） |
| benchmarkLowerLimit | 业绩比较基准下限（%）                                       |
| benchmarkUpperLimit | 业绩比较基准上限（%）                                       |
| benchmarkMedian     | 业绩比较基准中位（%）                                       |

---

## 9. 特殊字段处理规则

### 9.1 动态字段处理

**问题**：`evaluates_peer` / `evaluates_drawdown_detail` / `evaluates_performance` 包含大量动态字段。

**处理规则**：

1. **不**在代码中硬编码完整字段列表
2. 使用**模式匹配**：`f"{time_window}_{metric}_{aggregation}"`
3. 按 [ES_字段类型映射.md](ES_字段类型映射.md) §3 的解析示例识别完整时间窗口和原始后缀
4. 模式只辅助识别字段结构（见 §3 命名模式表）；业务分类采用 Excel，业务含义采用已有确认口径或元数据，缺失时如实声明。

### 9.2 数据单位约定（✅ 已确认 2026-07-02）

| 字段                                                                       | ES 单位         | MySQL 单位 | 整合后约定                   |
| ------------------------------------------------------------------------ | ------------- | -------- | ----------------------- |
| `annualizedReturn` / `maxDrawdown` / `volatility` / `downsideVolatility` | **已 ×100**    | 小数       | **统一为小数**（ES 字段值除以 100） |
| `sharpeRatio` / `calmarRatio` / `informationRatio`                       | 绝对值           | 绝对值      | 绝对值                     |
| 所有费率字段（salesFee / fixedManagementFee / feeRate1-6 等）                     | **已 ×100**    | 小数       | **统一为小数**               |
| 规模字段（actualRaisingScale / latestScale / scaleOneMonthAgo）                | **元**         | 元        | 元                       |
| 比率字段（scaleChangeRate）                                                    | %             | %        | %                       |
| 得分字段（*Score）                                                             | 0-100（两位小数离散） | 0-100    | 0-100                   |
| 天数字段（recoveryDays / belowNavDays 等）                                      | **天**         | 天        | 天                       |
| 经理任职时间（investmentManagerTenure）                                          | **天**         | 天        | 天                       |
| 最低持有份额（minHoldingShare）                                                  | **份**         | 份        | 份                       |

### 9.3 缺失值处理

| 字段类型 | 缺失值约定                |
| ---- | -------------------- |
| 数值字段 | None（ES 中无值）         |
| 文本字段 | 空字符串 `""`            |
| 日期字段 | 不存在                  |
| 得分字段 | 0-100 范围内，None 表示未评分 |

### 9.4 主键唯一性

- `evaluates` / `evaluates_performance` / `evaluates_asset` 等：按 **subId** 唯一（每条记录对应一个子产品）
- `evaluates_field_mapping`：按 (enName, category) 唯一

### 9.5 跨索引一致性

评价产品业务索引的 `subId` 用于跨索引关联（同一条记录对应相同 subId）。**优先用 subId 关联**。

### 9.6 数据缺失情况说明

投资经理信息可能不完整；评分、同类对比、预测只覆盖满足条件的产品。因此跨索引关联应容许缺失，不能将较少的文档数解释为漏导出，也不能自行补值。当前覆盖量见 §1 的实核快照。

回撤明细中经既有业务确认的数值 `0.0` 表示没有相应回撤，不能自动当成空值。其他字段是否缺失须区分未提供字段、空字符串与数值零。

---

## 10. 已知不确定项

> **状态**：✅ **2026-07-02 全部 30 项已确认完成**，本节为历史记录。详细答复见 [ES_待用户确认清单.md](ES_待用户确认清单.md)。

### 10.1 已确认的 30 项（汇总）

| #   | 字段 / 主题                                                     | 确认结论                                    |
| --- | ----------------------------------------------------------- | --------------------------------------- |
| 1   | feeBasis1-6                                                 | 浮动费率的**收费基础**（最多 6 情景）                  |
| 2   | feeMethod1-6                                                | 浮动费率的**收费方式**                           |
| 3   | feeRate1-6 / feeRate1And2And3                               | 比例范围 0-100，**简单求和**                     |
| 4   | feeRateCap1-4                                               | 浮动费率**上限**（如 2.0 = 2% /年）               |
| 5   | customerType                                                | 销售对象字典值，**不对外导出**                       |
| 6   | termType / termCategory / termNatureCategory                | **三个字段相互独立**                            |
| 7   | isMultiShare / isInitialShare                               | **两个独立字段**                              |
| 8   | actualRaisingScale                                          | 单位 **元**                                |
| 9   | scaleChangeRate                                             | (最新-一个月前)/一个月前 × 100%                   |
| 10  | rawLatestAccumulatedNav vs interpolatedLatestAccumulatedNav | **原始披露 vs 线性插值**                        |
| 11  | investmentManagerHighestEducation                           | 优先级：博士 > 硕士 > 本科 > 其他                   |
| 12  | investmentManagerTenure                                     | 单位 **天**                                |
| 13  | purchaseFrequencyDays / redemptionFrequencyDays             | **间隔天数**，"不开放"指不存在该操作                   |
| 14  | peerSameTermAvgBenchmark / peerSameTermP25Benchmark         | 同"同类同期限产品类型"的产品                         |
| 15  | *Score 取值范围                                                 | 0-100，**两位小数离散值**                       |
| 16  | 业绩指标单位                                                      | **ES 已 ×100**（收益/回撤/波动/下行波动），MySQL 保留小数 |
| 17  | actualRaisingScale 单位                                       | 元（确认）                                   |
| 18  | minHoldingShare / minRedemptionShare                        | 份                                       |
| 19  | all fee fields 单位                                           | 已 ×100                                  |
| 20  | investmentManagerTenure 单位                                  | 天（确认）                                   |
| 21  | 回撤时间字段                                                      | 天                                       |
| 22  | _score 后缀字段                                                 | 对应评分结果                                  |
| 23  | peer_beatCount / peer_beatRate                              | **击败数量 / 击败比率**                         |
| 24  | peerSameTerm vs peer                                        | 多一步"同期限匹配"                              |
| 25  | drawdownCount / belowNavDrawdownCount                       | **回撤次数 / 破净回撤次数**                       |
| 26  | reachBenchmarkRate / excessReturnRate                       | **达到下限比率 / 超过上限比率**                     |
| 27  | _rank / _peerRank                                           | **全市场排名 / 同类排名**                        |
| 28  | 投资经理数据缺失                                                    | 大部分产品只 1 个经理或无经理                        |
| 29  | 评分/对比/预测索引文档数少                                              | **只对满足条件的产品进行评价**                       |
| 30  | drawdown_detail 字段为 0.0                                     | **确实没有回撤**（非数据未填充）                      |

---

## 📝 备注

- 原始字典提取与本次人工分类同步分开留痕；本次同步脚本位于 `exports/ES业务分类知识库同步_20261010/`。
- 中文字段与业务分类使用 Excel，字段原名和当前存在性使用实际 ES；二者用途分别保留。
- 第 5 章分类与「每日评价结果」导出主题联动（评分组合强制选择 + 业务小类辅助选择 + 存在性校验 + 强制导出项保留），详见 [每日评价结果导出底层逻辑.md](../../2、业务数据导出/每日评价结果/每日评价结果导出底层逻辑.md)
- 本次业务分类同步与字段命名修正见 [历史变更](ES评价数据库_字典_历史变更.md)。
