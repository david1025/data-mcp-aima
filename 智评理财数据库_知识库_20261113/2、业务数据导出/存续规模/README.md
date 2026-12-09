# 存续规模主题快速导航

> **主题**：存续规模确认项
> **版本**：v2.6.6
> **创建日期**：2026-07-26
> **最后更新**：2026-11-06（版本对齐主文档 v2.6.6）

## 核心文档

| 文档 | 用途 |
|------|------|
| [存续规模导出底层逻辑.md](存续规模导出底层逻辑.md) | 完整的导出逻辑、数据源、字段规范、处理规则 |

## 数据源

| 表名 | 维度 | 关键字段 |
|------|------|---------|
| `lh_dc_wealth_product_balance_{年份}` | 母产品 | asset_amount, balance_date, asset_amount_source |
| `lh_dc_wealth_product_sub_balance_{年份}` | 子产品 | asset_amount, balance_date, asset_amount_source |
| `lh_dc_wealth_sub_product` | 子产品基本信息 | sub_id, is_initial, main_flag |
| `lh_dc_wealth_product` | 母产品基本信息 | product_id, product_name |
| `lh_dc_wealth_org` | 机构 | org_id, org_name, org_abbreviation |

## 多重确认流程

```
[Step A] 产品维度
  ├─ ① 母产品维度
  ├─ ② 子产品维度
  └─ ③ 用户自行输入

[Step B] 规模口径
  ├─ ① 公告披露的存续规模
  ├─ ② 测算的存续规模
  └─ ③ 用户自行输入

[Step C] 统计方式
  ├─ ① 时点统计
  └─ ② 时间段统计

[Step D] 追溯范围（仅时点）
  ├─ ① 追溯到最早（2019）
  ├─ ② 追溯到指定年份
  ├─ ③ 追溯到指定期限
  └─ ④ 用户自行输入

[Step E] 数据导出（含测算结果提示）
```

## 维度×口径组合矩阵

| 维度 | 口径 | 数据表 | source 限制 |
|------|------|--------|----------|
| 母产品 | 公告披露 | product_balance_{年份} | IN (1, 8) |
| 母产品 | 测算 | product_balance_{年份} | != 6 |
| 子产品 | 公告披露 | product_sub_balance_{年份} | IN (1, 4) |
| 子产品 | 测算 | product_sub_balance_{年份} | source != 6（排除测算数据） |

## 单位规范

| 字段类型 | 单位 | 列名后缀 |
|---------|------|---------|
| 存续规模 | 万元 | **必须加"（万元）"** |
| 人民币计价规模 | 万元 | **必须加"（万元）"** |

## 测算结果提示（强制）

所有存续规模导出的 Excel 文件，**必须在结果上方增加文字说明**：
```
部分存续结果为联信智评测算结果，请注意，与真实情况存在差异
```

## 快速开始

> v2.2：`export_balance()` 已内嵌必填确认项门禁（规范 28），调用前须注册必填确认项（AI 场景必须由 interactive-confirm 本机确认弹窗 逐一确认后，用 register_confirmed_with_value 记录用户回答；禁止用 register_confirmed_batch 裸集合注册跳过确认）。

```python
from export_balance import export_balance
# 必填确认项必须逐一经 interactive-confirm 本机确认弹窗 确认后注册（带来源与真实取值）。
# 示例如下（真实场景应由用户逐项选择，而非此处代填）：
from confirmation_status import register_confirmed_with_value
register_confirmed_with_value('产品维度', '①母产品维度', source='user')
register_confirmed_with_value('存续产品模式', '①统计日期存续', source='user')

result = export_balance(
    dimension='sub',             # 子产品维度
    caliber='disclosure',         # 公告披露
    stats_mode='point',           # 时点统计
    target_date='2026-07-11',
    non_interactive=True,
)
# 导出完成后自动触发数据检查（规范 36），result['check_report_path'] 为检查报告路径
```

## 相关规则

> 存续规模主题存在**两套规则编号**，均有效：
> - **check_rules 注册规则**（随导出自动执行）：以 `scripts/check_rules` 运行时注册为准（规则编号与条数随注册表变化，本 README 不手写维护）；
> - **R_BAL_001~003**：《存续规模导出底层逻辑.md》§规则编号定义的**文档级内部异常标识**（人民币计价规模为空/原币非空人民币空/去重后重复记录，由 `export_balance.py` 的 `check_cny_balance_anomaly`/`validate_no_duplicate` 实现），采用 `R_BAL_*` 前缀占位，不占用 check_rules 注册表。

**文档级内部异常标识（R_BAL_001~003，export_balance.py 实现）**

- **R_BAL_001**（medium）人民币计价规模为空（原币规模也为空）
- **R_BAL_002**（critical）人民币计价规模为空（原币规模不为空）
- **R_BAL_003**（critical）同一 product_code + asset_date 去重后仍存在多条记录

## 导出文件（v2.1.6 强制）

### 输出路径

> v2.2：文件命名与确认项体系对齐，`{export_name}` = 用户确认的"导出文件和检查文件名称"（见底层逻辑文档 §10.5）。

```
exports/{项目名称}/
  ├── {export_name}_导出_{timestamp}.xlsx        ← 导出数据
  ├── {export_name}_导出_{timestamp}_概览.md     ← 导出概览
  ├── {export_name}_检查_{timestamp}.md          ← 检查报告（与导出文件同目录，规范 36 自动生成）
  ├── {export_name}_检查附表_{timestamp}.xlsx   ← 检查附表（与导出文件同目录）
  └── 分sheet页检查报告/                       ← 仅多 Sheet 时存在
```

### 文件命名示例

- 母产品规模：`中银理财美元存续规模_导出_20260725_232800.xlsx`
- 子产品规模：`中银理财美元子产品存续规模_导出_20260725_232800.xlsx`
- 混合维度：`存续规模混合_导出_20260725_232800.xlsx`

### 顶部提示（v2.1.6 强制）

存续规模导出文件（测算口径）**必须**在 Excel 顶部添加提示：

```
部分存续结果为联信智评测算结果，请注意，与真实情况存在差异
```

### 文件夹命名

- 允许字符：中文、英文、数字、下划线（_）、连字符（-）
- 长度限制：2-50 个字符
- 命名示例：`中银理财美元存续规模`、`2026Q2_存续规模`

**实现位置**：`scripts/path_manager.py::resolve_export_path()`

## 业务字段数量

> **业务字段口径与各表字段数以运行时统计为准**：由 [主题业务字段统计.py](../../3、导出数据统计/主题业务字段统计.py) 重新统计生成，权威落点见 [业务主题字段映射.md](../../1、数据库介绍/业务主题字段映射.md) 与 [业务数据导出总览.md](../业务数据导出总览.md) 的「业务字段统计」章节，本 README 不再手写各表条数。

> **统计口径**：业务字段 = 该主题涉及的数据源表在数据字典中的**全部可导出业务字段**（数据库字段全集）。技术字段不计入：内部 ID / 主键 / 外键（`id`、`*_id` 结尾）与内部系统标记（`valid`、`create_time`、`update_time`、`main_flag` 等）。相同字段名出现在不同数据表中视作不同字段，唯一键 = (表名, 字段名)。

## 维护责任人

- 主题负责人：存续规模组
- 维护人：开发组
- 最后更新：2026-09-20
