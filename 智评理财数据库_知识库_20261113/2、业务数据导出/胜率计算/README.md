# 胜率计算主题快速导航

> **主题**：胜率计算（单产品胜率）
> **版本**：v2.0.1（对齐主文档 [胜率计算导出底层逻辑.md](胜率计算导出底层逻辑.md) v2.0.1）
> **创建日期**：2026-11-09｜**最后更新**：2026-11-13（头部版本 v2.0.0→v2.0.1，对齐主文档 v2.0.1；正文口径未改，历史见 [README_历史变更.md](README_历史变更.md)）
> **任务分类**：`胜率计算`（`TASK_CATEGORY_MAP` 官方分类）
> **核心口径**：胜率 = 统计区间内「观测值满足比较条件」的观测数 ÷ 区间内有效观测数 × 100
> **权威指南**：[AI导出任务执行流程指南](../../AI导出任务执行流程指南.md)

## 一句话说清

| 用户问法 | 正确理解 |
|---|---|
| "近1年胜率" | 最近 1 年区间内，每天取一次观测值，达标占比（统计周期即统计区间） |
| "持有30天胜率" | 区间内每天取"当日回溯30天的**年化**收益率"，达标占比 |
| "大于等于0的胜率" | 比较方式选「大于等于」，0 算达标 |
| "比以前胜率高吗" | 本主题不做产品间比较（那走「每日评价结果」的击败比率） |

## 必须确认的维度

| 确认项 | 强制性 | 选项 |
|---|---|---|
| 胜率口径 | **多选强制** | ①每日年化 ②近7日年化 ③持有 N 天年化 ④其他 |
| 胜率比较对象 | **多选强制** | ①与 0 ②基准下限 ③基准上限 ④自定义阈值 |
| 胜率比较方式 | **单选强制** | ①严格大于 ②大于等于 ③其他 |
| 胜率统计周期 | **多选强制** | 近7日/近1月/近3月/近半年/近1年/近2年/近3年/本季以来/今年以来/成立以来 |
| 胜率持有天数 | 条件（口径③） | 需求已写明直接用；否则 7/30/90/180/365/730/1095 或自行输入 |
| 胜率基准缺失处理 | 条件（对象②③） | ①剔除分母 ②纳入判不达标 ③纳入判达标 |
| 胜率自定义阈值 | 条件（对象④） | 百分数 |
| 胜率导出布局 | 条件（口径或对象多选） | ①一个表多列 ②一个Excel多Sheet ③多个Excel |

## 数据源

| 数据 | 表 / 字段 |
|---|---|
| 每日年化收益率 | `lh_dc_wealth_annualized_daily_return_{年份}`：`ann_{simple\|compound}_daily_return` |
| 七日 / 持有 N 天年化收益率 | `lh_dc_wealth_annualized_{simple\|compound}_return_{年份}`：`{window}_annualized_*` |
| 自定义天数重算 | `lh_dc_wealth_daily_growth_{年份}`：`daily_growth` / `daily_growth_benchmark_lower` / `_upper` |
| 业绩比较基准下限 / 上限 | 与观测值**同表同前缀**的 `*_benchmark_lower` / `*_benchmark_upper`（禁止用 benchmark_summary） |
| 子产品与成立日 | `lh_dc_wealth_sub_product.actual_start_date` |
| 投资性质 | `lh_cal_wealth_classification.investment_type`（5=现金管理类→复利表） |

## 核心文档

| 文档 | 用途 |
|------|------|
| [胜率计算导出底层逻辑.md](胜率计算导出底层逻辑.md) | 完整口径、确认项、数据源、输出列、布局、检查规则 |
| [基础常识定期更新文档.md §二十一](../../0、治理总控/基础常识定期更新文档.md) | 常识口径（权威台账） |

## 相关代码

| 代码 | 用途 |
|------|------|
| [win_rate_utils.py](../../scripts/win_rate_utils.py) | 归一化、胜率纯函数、口径规格、取数、区间边界、汇总表 |
| [export_win_rate.py](../../scripts/export_win_rate.py) | 导出入口（三种布局） |
| [win_rate.py](../../scripts/batch/adapters/win_rate.py) | 任务路由适配器 |
| [win_rate_rules.py](../../scripts/check_rules/win_rate_rules.py) | R110 / R111 / R112 / R113 / R114 |
| [test_win_rate.py](../../scripts/test_win_rate.py) | 单元测试 |

## 快速开始

```python
from export_win_rate import export_win_rate

df = export_win_rate(
    db=db,
    stat_date='2026-11-09',
    periods=['month', 'establishment'],
    calibers=['daily', 'seven_day'],
    targets=['zero', 'bench_lower'],
    compare='gt',
    output_path='exports/胜率计算_导出_20261109.xlsx',
    layout='multi_sheet',
)
```

## 常见陷阱

1. **把统计周期当"窗口长度"**——v2.0.0 起统计周期就是统计区间；
2. **把持有 N 天当累计收益率**——错，是**年化**收益率；
3. **用 `lh_dc_wealth_benchmark_summary.benchmark_min` 作阈值**——该字段大量为空，必须取指标库基准字段；
4. **对指标库基准字段再做 ÷365×M 折算**——库内已折算，二次折算会系统性偏移；
5. **整批统一用单利表**——现金管理类必须走复利表；
6. **分母为 0 写 0%**——应留空，由 R110 兜底；
7. **把"有效观测数"当填充率分母**——填充率用「有值观测数 ÷ 应有观测数」，基准缺失不应拉低填充率；
8. **应有观测数不扣预热期**——`应有 = 区间行数 − 预热期`，预热期 = `max(0, 窗口天数 − max(0, 区间开始日 − 成立日))`；否则新成立产品的窗口未满会被误报为数据缺失。

## 维护责任人

- 口径：业务方（2026-11-09 确认，2026-11-10 修订）
- 代码：`scripts/win_rate_utils.py` / `scripts/export_win_rate.py`