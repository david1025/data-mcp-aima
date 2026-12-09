# 每日评价结果导出

> **版本**: v1.8.2 | **创建日期**: 2026-08-11 | **最后更新**: 2026-10-13（版本对齐主文档 v1.8.2）
> **主题**: 每日评价结果导出（ES 评价数据库）

## 模块简介

每日评价结果业务主题从 **Elasticsearch 评价数据库** 读取"每日评价结果"数据，支持用户**导出当前最新评价结果**。

用户可选取业务目录（基础信息 / 评价评分 / 业绩指标 / 回撤明细 / 同类对比 / 预测数据 等），并在 v1.4 起通过**评分组合强制选择（§4.7）+ 业务小类辅助选择与关键词匹配（§4.8）**控制导出字段，输出 Excel 文件（含主数据 + 导出概览）。

> **击败比率口径（v1.7.2，2026-09-26）**：ES 端击败比率（`*beatRate` / `*peerBeatRate`）本来就是 **0-100 百分数**，导出**不做 ×100 缩放**、仅 `round(2)` 并加「（%）」后缀；值域校验为 **0-100**（越界告警并按原值导出，由 `R_DE_BEAT_RATE_RANGE` 捕获）。

> **人工分类权威来源**：[ES评价数据库_字段清单_业务视角.xlsx](../../1、数据库介绍/数据库字典/ES评价数据库_字段清单_业务视角.xlsx)「全字段清单」；字段规模、大类、小类与辅助选择批次以 `scripts/es_field_business_map.py` / `daily_evaluation_fields.py` 运行时为准。ES 字段名允许中文后缀，按源名称原样查询。

## 目录结构

```
每日评价结果/
├── README.md                          # 本文件
└── 每日评价结果导出底层逻辑.md          # 底层逻辑文档

# 代码模块统一在 scripts/ 目录下（参考 net_value 主题结构）:
scripts/
├── daily_evaluation_fields.py         # 字段定义 + 业务目录分类
├── daily_evaluation_utils.py          # 数据访问层（ES 查询、跨目录合并、单位归一化）
├── export_daily_evaluation.py         # 导出入口（CLI + 主流程）
├── test_daily_evaluation.py           # 单元测试（mock ES，以运行时测试为准）
└── batch/adapters/
    └── daily_evaluation.py            # batch 任务路由适配器
```

## 模块职责

| 模块 | 职责 | 依赖 |
|------|------|------|
| `daily_evaluation_fields.py` | 字段定义、目录分类、单位归一化常量 | 无外部依赖 |
| `daily_evaluation_utils.py` | ES 查询、跨目录合并、单位归一化 | es_client, daily_evaluation_fields |
| `export_daily_evaluation.py` | CLI 入口、主流程、Excel 输出 | daily_evaluation_fields/utils |
| `batch/adapters/daily_evaluation.py` | batch 任务路由适配器 | task_router, daily_evaluation_utils |
| `test_daily_evaluation.py` | 单元测试（mock ES，无需真实连接） | pytest/unittest |

## 业务目录

用户通过选取**业务目录**决定输出哪些字段（避免一次性输出全部字段；各目录字段总数以 `daily_evaluation_fields.py` 运行时注册为准）：

| 目录 | 短名 | ES 索引 |
|------|------|---------|
| 基础信息目录 | `main` | evaluates |
| 业绩指标目录 | `performance` | evaluates_performance |
| 资产配置目录 | `asset` | evaluates_asset |
| 交易规则目录 | `trade` | evaluates_trade |
| 费用信息目录 | `fee` | evaluates_fee |
| 投资经理目录 | `manager` | evaluates_manager |
| 同类对比目录 | `peer` | evaluates_peer |
| 回撤明细目录 | `drawdown_detail` | evaluates_drawdown_detail |
| 评价评分目录 | `score` | evaluates_score |
| 预测数据目录 | `prediction` | evaluates_prediction |

> **字段数量以运行时注册为准**：各业务目录的默认精选字段数（及目录全集字段数）以 `daily_evaluation_fields.py`（`CATEGORY_CN_NAME` / `DEFAULT_CATEGORIES` 及各目录字段模板常量）运行时注册为准，本 README 不再手写维护字段数。

**默认目录**：`main + score + performance + prediction`

> **评分字段归组顺序（用户确认 2026-08-20）**：评价评分目录按 **收益评价 → 风险评价 → 综合评价** 组织，综合评价（价值）固定置于收益、风险之后；评价结果类在输出中整体前置，**重点展示评价结果与价值**。对应 `daily_evaluation_fields.py` 的 `SCORE_CATEGORY_MAP / SCORE_PAIR_ORDER / BUSINESS_CATEGORY_OUTPUT_ORDER`（收益结果表 1 → 风险结果表 2 → 综合评价结果表 3）。

## 快速使用

### CLI 方式

```bash
# v1.4 起必须指定评分组合（三选≥1，支持多选）
python scripts/export_daily_evaluation.py --score-pair 收益评分+收益评分击败

# 多选评分组合（收益+综合，12 个字段按固定顺序）
python scripts/export_daily_evaluation.py --score-pair 收益评分+收益评分击败,综合评分+综合评分击败

# 评分组合 + 辅助业务小类
python scripts/export_daily_evaluation.py --score-pair 收益评分+收益评分击败 --sub-category 同类同期限收益击败

# 限定产品状态 / 机构类型
python scripts/export_daily_evaluation.py --score-pair 收益评分+收益评分击败 --product-status 存续 --institution-type 国有行理财子

# 测试模式（限流 1000 条）
python scripts/export_daily_evaluation.py --score-pair 收益评分+收益评分击败 --max-results 1000
```

### 编程方式

```python
from export_daily_evaluation import export_daily_evaluation

result_path = export_daily_evaluation(
    categories=['main', 'score', 'performance', 'prediction'],
    score_pairs=['收益评分+收益评分击败'],            # v1.4 强制，≥1
    sub_categories=['同类同期限收益击败'],            # v1.4 辅助，可选
    product_status='存续',
    institution_type=None,
    output_dir='./exports',
    output_prefix='每日评价结果',
)
print(f'导出文件: {result_path}')
```

### batch 任务方式

在任务管理表中新增任务，`任务分类` 列填 `每日评价结果`：

| 字段 | 示例 |
|------|------|
| 任务分类 | `每日评价结果` |
| 任务主题 | `每日评价结果导出_全市场` |
| 任务内容 | `导出每日评价结果，包括基础信息、评价评分、业绩指标 --score-pair 收益评分+收益评分击败` |
| 导出文件路径 | `批量测试/测试数据/每日评价结果/xxx` |

任务内容支持：
- 显式参数：`--score-pair 收益评分+收益评分击败`（v1.4 强制）/ `--categories main,score,performance` / `--sub-category 同类同期限收益击败`
- 关键词：`包括基础信息、评价评分` → 自动识别目录；`收益评分+收益评分击败` → 自动识别评分组合
- 关键词模糊匹配（§4.8.2）：任务内容含字段名/业务小类关键词时自动匹配并提供全字段/指定字段两选项

## 数据源与单位归一化

| 项 | 说明 |
|----|------|
| 数据源 | Elasticsearch 7.17 @ `http://172.17.83.197:9200`（计划切换白名单模式 `http://8.140.252.47:9200`，环境变量 `ES_HOST` 切换） |
| 主键 | `productId + subId`（所有业务索引共享） |
| 关联策略 | **两阶段：sub_id 精确优先 + product_id 回退** |
| 单位归一化 | 百分比字段（`annualizedReturn` / `maxDrawdown` / `salesFee` 等）ES 已 ×100，导出时 **/100** 归一化为小数（与 MySQL 对齐） |
| "最新" 含义 | ES 每天全删全入，"最新" = 当前快照，**无日期限制** |

## 关联回退策略（v1.1 新增）

ES 多个评价索引理论上应通过 `subId` 一一对应，但部分索引（如 `evaluates_score` 只覆盖 85k/93k 产品）会出现 subId 关联失败。系统采用两阶段关联：

```
阶段 1: subId 直接关联（精确匹配）
  ↓ 失败
阶段 2: productId 回退关联（同母产品的其他 subId 记录）
  ↓ 失败
标记: __join_mode = 'none'（孤儿，主数据保留但其他目录字段为空）
```

每条记录的关联模式显示在导出概览 sheet 中，便于追溯。`__join_mode` 是内部字段，不会进入 Excel 数据列。

## 性能特性

| 维度 | 实现 |
|------|------|
| 大批量查询 | raw urllib 替代 elasticsearch-py（避开 _source 截断 bug） |
| 大结果集分页 | search_after 替代 scroll（避免 ES 内存爆炸） |
| 多目录拉取 | ThreadPoolExecutor 并行（最多 4 并发） |
| 假 hit 过滤 | `_is_real_hit()` 应用层剔除 |
| 字段白名单 | `_source = True` 返回完整（避开 text 字段 bug），应用层过滤 |

## 测试

```bash
# 全部测试
python -m pytest scripts/test_daily_evaluation.py -v

# 单类测试
python -m pytest scripts/test_daily_evaluation.py::TestDailyEvaluationFields -v

# 直接运行（unittest）
python scripts/test_daily_evaluation.py
```

测试覆盖与用例数：**以运行时测试为准**（`python -m pytest scripts/test_daily_evaluation.py`），无需真实 ES 连接。

## 相关文档

- [每日评价结果导出底层逻辑](每日评价结果导出底层逻辑.md)
- [数据提取规范](../数据提取规范.md)（§E ES 数据源）
- [ES评价数据库_字典](../../1、数据库介绍/数据库字典/ES评价数据库_字典.md)
- [ES_字段类型映射](../../1、数据库介绍/数据库字典/ES_字段类型映射.md)
- [新任务开发规范](../新任务开发规范.md)
- [业务数据导出总览](../业务数据导出总览.md)

## 版本记录

> 版本变更见 [README_历史变更.md](README_历史变更.md)。
