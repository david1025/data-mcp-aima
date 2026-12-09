# 成立情况主题快速导航

> **主题**：成立情况确认项
> **版本**：v2.0.3
> **创建日期**：2026-07-26
> **最后更新**：2026-09-28（版本对齐主文档 v2.0.3；来源表短别名统一）

## 核心文档

| 文档 | 用途 |
|------|------|
| [成立情况导出底层逻辑.md](成立情况导出底层逻辑.md) | 完整的导出逻辑、数据源、字段规范、处理规则 |

## 相关代码

| 代码 | 用途 |
|------|------|
| `scripts/export_establishment_situation.py` | 完整版导出脚本 |
| `6、批量测试/测试数据/` | 历史任务代码归档（v3.0 迁移后，如 task_17/18/19/20） |

## 数据源

| 表名 | 维度 | 关键字段 |
|------|------|---------|
| `lh_dc_wealth_product` | 母产品 | actual_start_date, actual_raising_statement, actual_raising_amount |
| `lh_dc_wealth_sub_product` | 子产品 | actual_start_date, actual_raising_statement, actual_raising_amount |
| `lh_dc_wealth_org` | 机构 | org_id, org_name, org_abbreviation, bank_classification |
| `lh_cal_wealth_classification` | 分类 | product_id, investment_type |

## 强制确认流程

```
[Step A] 成立类型
  ├─ ① 时间点成立：actual_start_date = A
  └─ ② 区间成立：A ≤ actual_start_date ≤ B

[Step B] 成立标准（与产品维度联动）
  ├─ 母产品：lh_dc_wealth_product.actual_start_date
  └─ 子产品：lh_dc_wealth_sub_product.actual_start_date

[Step C] 过滤条件
  └─ actual_raising_statement ≠ 5（必填）

[Step D] 数据导出
```

## 字段规范（混合维度）

| 字段名 | 说明 |
|--------|------|
| 母产品实际募集规模（万元） | 母产品维度规模 |
| 母产品实际募集情况说明 | 母产品维度说明 |
| 子产品实际募集规模（万元） | 子产品维度规模 |
| 子产品实际募集情况说明 | 子产品维度说明 |

## 快速开始

```python
from export_establishment_situation import export_establishment_situation

result = export_establishment_situation(
    start_date='2026-07-01',
    end_date='2026-07-31',
    establish_type='range',  # 区间成立
    product_dimension='sub',
    org_ids=None,  # None=全部
    non_interactive=True,
)
```

## 相关规则

> 本主题相关检查规则以 `check_rules` 运行时注册为准（规则编号随注册表变化，本 README 不手写维护）。

## 导出文件（v2.1.6 强制）

### 输出路径

```
exports/{项目名称}/
  ├── 成立情况_导出_{timestamp}.xlsx        ← 导出数据
  ├── 成立情况_导出_{timestamp}_概览.md     ← 导出概览
  ├── 成立情况_检查_{timestamp}.md          ← 检查报告（与导出文件同目录）
  ├── 成立情况_检查附表_{timestamp}.xlsx   ← 检查附表（与导出文件同目录）
  └── 分sheet页检查报告/                       ← 仅多 Sheet 时存在
```

### 文件命名示例

- 母产品维度：`成立情况_母产品_导出_20260725_232800.xlsx`
- 子产品维度：`成立情况_子产品_导出_20260725_232800.xlsx`
- 混合维度：`成立情况_混合_导出_20260725_232800.xlsx`

### 文件夹命名

- 允许字符：中文、英文、数字、下划线（_）、连字符（-）
- 长度限制：2-50 个字符
- 命名示例：`2026Q3_成立情况`、`中银理财美元存续产品`

**实现位置**：`scripts/path_manager.py::resolve_export_path()`

## 业务字段数量

> **业务字段口径与各表字段数以运行时统计为准**：由 [主题业务字段统计.py](../../3、导出数据统计/主题业务字段统计.py) 重新统计生成，权威落点见 [业务主题字段映射.md](../../1、数据库介绍/业务主题字段映射.md) 与 [业务数据导出总览.md](../业务数据导出总览.md) 的「业务字段统计」章节，本 README 不再手写各表条数。

> **统计口径**：业务字段 = 该主题涉及的数据源表在数据字典中的**全部可导出业务字段**（数据库字段全集）。技术字段不计入：内部 ID / 主键 / 外键（`id`、`*_id` 结尾）与内部系统标记（`valid`、`create_time`、`update_time`、`main_flag` 等）。相同字段名出现在不同数据表中视作不同字段，唯一键 = (表名, 字段名)。

## 维护责任人

- 主题负责人：成立情况组
- 维护人：开发组
- 最后更新：2026-09-20
