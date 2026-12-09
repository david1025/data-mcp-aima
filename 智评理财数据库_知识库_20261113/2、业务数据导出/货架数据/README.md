# 货架数据主题快速导航

> **主题**：货架数据确认项
> **版本**：v2.3.0
> **创建日期**：2026-07-26
> **最后更新**：2026-11-11（版本对齐主文档 [货架数据导出底层逻辑.md](货架数据导出底层逻辑.md) v2.3.0：机构范围去硬编码）

## 核心文档

| 文档 | 用途 |
|------|------|
| [货架数据导出底层逻辑.md](货架数据导出底层逻辑.md) | 完整的货架数据导出逻辑 |

## 相关代码

| 代码 | 用途 |
|------|------|
| `app_shelf_query_engine.py` | APP 货架查询引擎 |
| `export_app_yield_top10.py`（已合并至 `export_app_daily_products.py`） | APP 货架收益率 TOP10 导出 |
| `export_shelf_data.py` | 货架数据导出 |
| `export_shelf_order_cmb.py` | 招商银行货架顺序导出 |
| `shelf_data_utils.py` | 货架数据工具函数 |

## 数据源

| 表名 | 用途 |
|------|------|
| `lh_dc_wealth_app_shelf_label_data` | 货架标签数据表 |
| `lh_dc_wealth_app_daily_product_data` | 每日产品数据表 |
| `lh_dc_wealth_product` | 母产品信息 |
| `lh_dc_wealth_sub_product` | 子产品信息 |
| `lh_dc_wealth_org` | 机构信息 |

## 子主题列表

| 子主题 | 文件 | 状态 |
|--------|------|------|
| 招商银行货架顺序 | `export_shelf_order_cmb.py` | ✅ |
| APP 货架收益率 TOP10 | `export_app_yield_top10.py`（已合并至 `export_app_daily_products.py`） | ✅ |
| 通用货架数据 | `export_shelf_data.py` | ✅ |

## 强制确认流程

```
[Step A] 货架范围确认
  └─ 招商银行 / APP 货架 / 全部

[Step B] 字段选择确认
  └─ 顺序 / 收益率 / 规模

[Step C] 时间范围确认

[Step D] 数据导出
```

## 快速开始

```python
from export_shelf_order_cmb import export_shelf_order_cmb

result = export_shelf_order_cmb(
    target_date='2026-07-24',
    non_interactive=True,
)
```

## 相关规则

> 本主题相关检查规则以 `check_rules` 运行时注册为准（规则编号随注册表变化，本 README 不手写维护）。

## 业务字段数量

> **业务字段口径与各表字段数以运行时统计为准**：由 [主题业务字段统计.py](../../3、导出数据统计/主题业务字段统计.py) 重新统计生成，权威落点见 [业务主题字段映射.md](../../1、数据库介绍/业务主题字段映射.md) 与 [业务数据导出总览.md](../业务数据导出总览.md) 的「业务字段统计」章节，本 README 不再手写各表条数。

> **统计口径**：业务字段 = 该主题涉及的数据源表在数据字典中的**全部可导出业务字段**（数据库字段全集）。技术字段不计入：内部 ID / 主键 / 外键（`id`、`*_id` 结尾）与内部系统标记（`valid`、`create_time`、`update_time`、`main_flag` 等）。相同字段名出现在不同数据表中视作不同字段，唯一键 = (表名, 字段名)。

## 维护责任人

- 主题负责人：APP 货架组
- 维护人：开发组
- 最后更新：2026-09-20
