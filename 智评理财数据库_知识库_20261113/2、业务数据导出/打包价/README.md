# 打包价主题快速导航

> **主题**：打包价（同义：费前业绩比较基准）
> **版本**：v1.2.1（版本对齐主文档 [打包价导出底层逻辑.md](打包价导出底层逻辑.md)）
> **创建日期**：2026-09-11
> **核心原则**：打包价 = 业绩比较基准（下限/中枢/上限）+ 固定管理费 + 托管费 + 销售费（**同义：费前业绩比较基准；≠ 投资回报率**），由程序实时计算，**禁止**读取数据库打包价字段
> **权威指南**：[AI导出任务执行流程指南](../../AI导出任务执行流程指南.md)（执行规范一律以该指南为准）
> **最后更新**：2026-10-13（版本对齐主文档 v1.2.1；此前 2026-10-09 术语消歧）

## 主题定位

打包价为**派生主题**（非独立数据主题）：不新增数据源表，派生自「业绩比较基准」与「固定费率信息」，输出 `打包价下限（%）` / `打包价中枢（%）` / `打包价上限（%）` 三列。

## 核心文档

| 文档 | 用途 |
|------|------|
| [打包价导出底层逻辑.md](打包价导出底层逻辑.md) | 完整的口径、公式、数据源、单位与缺值规则、共享代码接口 |
| [基础常识定期更新文档 §十一](../../0、治理总控/基础常识定期更新文档.md) | 打包价术语的权威常识落点 |

## 相关代码

| 代码 | 用途 |
|------|------|
| [packing_price_utils.py](../../scripts/packing_price_utils.py) | 共享工具（单项求和 / 单行三档 / DataFrame 批量追加 / 从库补全 enrich / 确认门禁） |
| [test_packing_price_utils.py](../../scripts/test_packing_price_utils.py) | 单元测试（以运行时测试为准） |
| [benchmark_rules.py](../../scripts/check_rules/benchmark_rules.py) | 检查规则 R090（打包价计算一致性） |

## 可选集成（默认不导出，须用户确认）

打包价作为**可选派生字段**挂靠「业绩比较基准」与「固定费率」两个主题：

- 确认项：「是否导出打包价」（①是—追加三列 / ②否—默认不追加），交互式入口 `export_confirmation.confirm_packing_price_export()`；
- 门禁：`packing_price_utils.require_packing_price_export(True)` 仅认用户主动确认（`source='user'`）；未确认/否/batch 一律不追加（向后兼容）；
- 接线：`export_benchmark.py::export_benchmark_summary`、`export_fixed_fee_info.py::export_fixed_fee_info`（`enrich_packing_price` 从库补全缺失侧）。

## 计算公式

```
打包价下限（%） = 业绩比较基准下限（%） + 固定管理费（%） + 托管费（%） + 销售费（%）
打包价中枢（%） = 业绩比较基准中枢（%） + 固定管理费（%） + 托管费（%） + 销售费（%）
打包价上限（%） = 业绩比较基准上限（%） + 固定管理费（%） + 托管费（%） + 销售费（%）
```

> ⚠️ 三费固定为 **固定管理费 + 托管费 + 销售费**，不含认购 / 申购 / 赎回 / 其他费用。

## 数据表体系

| 数据表 | 提供字段 | 定位 |
|--------|----------|------|
| `lh_dc_wealth_benchmark_summary` | `benchmark_min` / `benchmark_middle` / `benchmark_max` | 业绩比较基准三档 |
| `lh_dc_wealth_commision_charge` | `fixed_management_fee` / `custody_fee` / `sales_fee` | 三项固定费率 |

## 关键口径速览

- **单位一致**：基准三档与三费均为"数据带%"（10 代表 10%），直接相加，不换算。
- **缺值不填 0**：四要素任一缺失/不可数值化 → 该项打包价为空；三费为 0（免费份额）属有效值。
- **无上下限类型**：基准类型无上下限时（R076 法定为空）→ 打包价下限/上限/中枢为空，不判异常。
- **份额锚定**：基准与三费须取同一 `sub_id`（规范 40.7）。

## 快速开始

```python
from packing_price_utils import add_packing_price_columns

df = add_packing_price_columns(df)                 # 英文列名
df = add_packing_price_columns(df, use_cn_columns=True)  # 中文列名
```

## 维护责任人

- 主题负责人：数据导出组
- 维护人：开发组
- 最后更新：2026-09-18
