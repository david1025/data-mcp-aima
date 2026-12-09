# 基础产品信息导出

> **版本**: v2.4.3 | **创建日期**: 2026-07-27 | **最后更新**: 2026-10-13（版本对齐主文档 v2.4.3）

## 模块简介

基础产品信息导出是所有业务数据导出任务的基础层，提供产品基本信息（产品ID、登记编码、发行机构、募集方式、存续日期等21个字段）的查询与导出能力。

本模块从 `scripts/query_engine.py` 拆分而来，实现了基本信息的模块化管理。

## 目录结构

> v3.0 架构统一迁移后（2026-08-03）：本主题代码模块已平铺入 `scripts/` 唯一代码目录，主题文件夹仅保留 .md 文档（规范 37.1）。

```
基础产品信息/
├── README.md                          # 本文件
├── 基础产品信息导出底层逻辑.md          # 底层逻辑文档
└── （代码模块位于 scripts/ 下，见下）
```

**相关代码模块（scripts/）**：

| 模块 | 职责 |
|------|------|
| `scripts/basic_info_fields.py` | 字段定义、维度筛选规则（字段集合/顺序/重命名映射唯一权威） |
| `scripts/basic_info_fields_runtime.py` | 字段运行时适配层 |
| `scripts/export_basic_info.py` | 导出入口模块（查询+导出封装） |

## 模块职责

| 模块 | 职责 | 依赖 |
|------|------|------|
| `basic_info_fields.py` | 字段定义、维度筛选规则 | 无外部依赖 |
| `export_basic_info.py` | 查询入口、导出流程封装 | query_engine.py, basic_info_fields.py |

## 核心字段（21个，规范 12 v3.1）

| 序号 | 字段名 | 数据来源 | 说明 |
|------|--------|---------|------|
| 1 | 产品ID | lh_dc_wealth_sub_product | 母产品业务主键 |
| 2 | 子产品ID | lh_dc_wealth_sub_product | 子产品业务主键 |
| 3 | 登记编码 | lh_dc_wealth_sub_product | 产品登记编码 |
| 4 | 发行机构销售代码 | lh_dc_wealth_sub_product | 机构内销售代码 |
| 5 | 母产品名称 | lh_dc_wealth_product | 产品全称 |
| 6 | 子产品名称 | lh_dc_wealth_sub_product | 子产品全称 |
| 7 | 发行机构类型 | lh_dc_wealth_org.bank_classification | 字典翻译 |
| 8 | 发行机构 | lh_dc_wealth_org | 机构简称 |
| 9 | 募集方式 | lh_dc_wealth_product | 公募/私募（母产品表，2026-08-21 修正：此前误标子产品表） |
| 10 | 产品实际成立日期 | lh_dc_wealth_sub_product | actual_start_date |
| 11 | 产品实际结束日期 | lh_dc_wealth_sub_product | actual_end_date |
| 12 | 实际募集情况说明 | lh_dc_wealth_sub_product | actual_raising_statement |
| 13 | 风险等级 | lh_dc_wealth_sub_product | internal_rating |
| 14 | 投资性质 | lh_cal_wealth_classification | investment_type |
| 15 | 投资性质二级 | lh_cal_wealth_classification | lh_secondary_classification1 |
| 16 | 开放类型 | lh_dc_wealth_product | open_type（母产品表） |
| 17 | 募集币种 | lh_dc_wealth_product | raising_currency（母产品表） |
| 18 | 最短持有期限（天） | lh_dc_wealth_sub_product | min_holding_period |
| 19 | 是否初始份额 | lh_dc_wealth_sub_product | is_initial |
| 20 | 是否多份额 | lh_dc_wealth_product | is_multi_share（母产品表） |
| 21 | 子产品主标识 | lh_dc_wealth_sub_product | main_flag |

> **子产品维度附加派生字段（2026-09-14 新增，不计入上述 21 个默认字段）**：子产品维度导出时自动追加
> 「母产品实际成立日期」「是否为新增份额」两列，**列序位于「是否初始份额」之前**：
> `… → 最短持有期限（天） → 母产品实际成立日期 → 是否为新增份额 → 是否初始份额 → 是否多份额 → 子产品主标识`。
> 母产品维度不追加（母产品维度无"份额"概念）。口径详见 [基础产品信息导出底层逻辑.md](基础产品信息导出底层逻辑.md) §3.1。

> **系列字段扩展规则**：当在基础信息基础上追加「一级系列」「二级系列」等系列字段时，
> 系列字段置于全部基础信息字段之后，不插入到基础信息字段之间，确保上述 21 个默认字段顺序不被改变。

## 导出场景

| 场景 | 支持状态 | 说明 |
|------|---------|------|
| 按发行机构名称筛选 | ✅ | 通过 task_router.parse_org_scope 解析 |
| 按发行机构类型筛选 | ✅ | 通过 ORG_TYPE_KEYWORDS 关键词映射 |
| 按存续状态筛选 | ✅ | 7 种（6 + `new_issue`） |
| 母产品维度导出 | ✅ | 去除子产品专属3字段，18字段 |
| 子产品维度导出 | ✅ | 全部21字段 |

## 引用机制

其他模块引用基本信息功能时，应从本模块导入：

```python
# 字段定义
from basic_info_fields import (
    DEFAULT_BASIC_FIELDS_ORDER,
    get_dimension_fields_order,
    filter_fields_by_dimension,
)

# 查询和导出
from export_basic_info import query_basic_info, export_basic_info
```

`scripts/query_engine.py` 仍保留 re-export 以兼容现有代码。

## 业务字段数量

> **业务字段口径与各表字段数以运行时统计为准**：由 [主题业务字段统计.py](../../3、导出数据统计/主题业务字段统计.py) 重新统计生成，权威落点见 [业务主题字段映射.md](../../1、数据库介绍/业务主题字段映射.md) 与 [业务数据导出总览.md](../业务数据导出总览.md) 的「业务字段统计」章节，本 README 不再手写各表条数。

> **统计口径**：业务字段 = 该主题涉及的数据源表在数据字典中的**全部可导出业务字段**（数据库字段全集）。技术字段不计入：内部 ID / 主键 / 外键（`id`、`*_id` 结尾）与内部系统标记（`valid`、`create_time`、`update_time`、`main_flag` 等）。相同字段名出现在不同数据表中视作不同字段，唯一键 = (表名, 字段名)。

## 相关文档

- [基础产品信息导出底层逻辑](基础产品信息导出底层逻辑.md)
- [数据提取规范](../数据提取规范.md)
- [通用导出文件要求模板](../通用导出文件要求模板.md)
- [操作流程规范文档](../操作流程规范文档.md)
