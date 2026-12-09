# 到期表现主题快速导航

> **主题**：到期表现确认项
> **版本**：v2.7
> **创建日期**：2026-07-26
> **最后更新**：2026-11-11（版本对齐主文档 v2.7：机构范围去硬编码，改由确认项/提示词决定）

## 核心文档

| 文档 | 用途 |
|------|------|
| [到期表现导出底层逻辑.md](到期表现导出底层逻辑.md) | 完整的导出逻辑、数据源、字段规范、处理规则 |

## 相关代码

| 代码 | 用途 |
|------|------|
| `scripts/export_maturity_performance.py` | 完整版导出脚本 |
| `6、批量测试/测试数据/` | 历史任务代码归档（v3.0 迁移后） |

## 数据源

- `lh_dc_wealth_sub_product` - 子产品基本信息
- `lh_dc_wealth_payment_summary` - **兑付情况汇总表（核心）**
- `lh_dc_wealth_product` - 母产品基本信息
- `lh_dc_wealth_org` - 机构信息
- `lh_cal_wealth_classification` - 产品分类

## 双重确认流程

```
[Step A] 到期含义确认（强制）
  ├─ ① 投资周期到期（investment_cycle，推荐）——封闭式或开放式产品中间的投资周期到期；
  使用 lh_dc_wealth_payment_summary 中所有和产品能匹配上的内容
  └─ ② 产品到期（product）——封闭式或开放式产品在产品层面整体到期；
  限制 lh_dc_wealth_payment_summary 中到期日必须和产品的实际到期日一致的结果

注：两种选项均以产品为主表，兑付表一律 LEFT JOIN（产品维度不缩减），仅 ON 匹配条件不同。

[Step B] 兑付收益率类型多选
  ├─ 披露（payment_yield）
  ├─ 计算（cal_payment_yield）
  └─ 综合（combined_payment_yield）

[Step C] 业绩比较基准维度多选
  ├─ 是否超过下限
  ├─ 是否超过中枢
  ├─ 是否超过上限
  └─ 超过幅度

[Step D] 数据导出（含自动排序与唯一性检查 — v2.1.29 起不再作为确认环节）
```

## 快速开始

```python
# 完整导出
from export_maturity_performance import export_maturity_performance

result = export_maturity_performance(
    start_date='2026-06-01',
    end_date='2026-06-30',
    caliber='investment_cycle',  # 到期含义：investment_cycle（投资周期到期，推荐）/ product（产品到期）
    yield_types=['combined', 'disclosed'],
    benchmark_dims=['benchmark_floor', 'benchmark_central', 'benchmark_cap'],  # 默认下限+中枢+上限；需要"超过幅度"时追加 'exceed_magnitude'
    non_interactive=True,
)
```

## 字段顺序（完整版 — 投资周期到期 / 产品到期统一使用）

```
1. 产品基本信息（21 个默认字段）
2. 投资周期开始日期
3. 投资周期结束日期
4. 兑付类型
5. 兑付数据备注
6. 选择的兑付收益率
7. 与业绩比较基准的判断结果
8. 与业绩比较基准超过的幅度
```

## 相关规则

> 本主题相关检查规则以 `check_rules` 运行时注册为准（规则编号随注册表变化，本 README 不手写维护）。

## 导出文件（v2.1.6 强制）

### 输出路径

```
exports/{项目名称}/
  ├── 到期表现_导出_{timestamp}.xlsx        ← 导出数据
  ├── 到期表现_导出_{timestamp}_概览.md     ← 导出概览
  ├── 到期表现_检查_{timestamp}.md          ← 检查报告（与导出文件同目录）
  ├── 到期表现_检查附表_{timestamp}.xlsx   ← 检查附表（与导出文件同目录）
  └── 分sheet页检查报告/                       ← 仅多 Sheet 时存在
```

### 文件命名示例

- 导出文件：`到期表现_导出_20260725_232800.xlsx`
- 检查报告：`到期表现_检查_20260725_232800.md`

### 文件夹命名

- 允许字符：中文、英文、数字、下划线（_）、连字符（-）
- 长度限制：2-50 个字符
- 命名示例：`2026Q2_到期表现`、`中银理财美元存续产品`

**实现位置**：`scripts/path_manager.py::resolve_export_path()`

## 维护责任人

- 主题负责人：到期表现组
- 维护人：开发组
- 最后更新：2026-09-20
