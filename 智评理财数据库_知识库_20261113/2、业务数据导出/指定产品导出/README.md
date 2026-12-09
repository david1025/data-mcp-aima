# 指定产品导出

> **版本**：v1.5.0（版本对齐主文档 [指定产品导出底层逻辑.md](指定产品导出底层逻辑.md)）
> **创建日期**：2026-09-24
> **最后更新**：2026-09-28（v1.5.0：清单匹配收敛为跨主题统一入口 resolve_sub_id_whitelist / resolve_specified_scope；v1.4.1：概览与检查报告显式记录 no_filter）
> **状态**：✅ 已开发

## 主题定位

在**用户已明确给出产品清单**的前提下导出：把清单中稀疏、可能不完整的产品标识，最大范围匹配到库内产品，补充「基础信息」21 字段后输出。

## 核心特性

- **不限成立日期**：用户已指定产品，不再按 `actual_start_date`/`first_raising_start_date` 收敛范围（`survival_type='no_filter'`）。
- **不剔除募集失败**：清单内 `实际募集情况说明 = 5` 的产品照常导出。
- **按输入类型匹配**：仅登记编码 → 母产品维度=本身、子份额维度=展开全部子份额；销售机构+销售机构销售代码 → 精确解析机构后经有效代销关系表映射，不命中不回退。
- **代表份额与异常**：代销关系同份额键多个 `sub_id` 取 `main_flag DESC, sub_id ASC` 第一条；不同份额键待确认；查询失败和全部无安全匹配显式报错。
- **白名单参数化**：`target_sub_ids` 以参数绑定并按每块最多 5000 个分块；fake 数据库回归验证，不代表已连接真实数据库或完成导出。
- **口径留痕一致**：导出概览和检查上下文显式记录 `survival_type='no_filter'`，指标日期标记为 `not_applicable`，不得回退成时间点存续。
- **输出维度确认（无默认）**：母产品维度 / 子份额维度必须由用户主动选择。
- **三类统一提醒**：匹配失败 / 匹配重复 / 匹配募集失败 合并为统一清单，对话 + 检查报告（R107）双通道提醒。
- **不适用规则集**：`R015 / R025 / R048 / R049 / R092` 置为不参与（报告显示 ⚪ 不适用）。
- **任务级范围统一入口（v1.5.0）**：本主题「清单匹配 → `sub_id` 集合」能力收敛为跨主题统一入口——`resolve_sub_id_whitelist(task)`（直接给定 `sub_id白名单`，或由清单文件经 `load_product_list` + `match_products` 匹配）与 `resolve_specified_scope(task, db)`（并反查发行机构 `org_ids`），供其余 11 个业务主题复用（底层逻辑 §12）；白名单为空时严格保持既有机构/日期语义。

## 确认项（项数以 `theme_linkage_registry` 运行时注册为准）

| 确认项 | 说明 |
|--------|------|
| 输出产品维度 | 无默认，强制用户选择；①母产品维度 / ②子份额维度 |
| 产品清单文件确认 | 任务内容未给出清单路径时触发；确认路径与列映射 |

## 代码入口

| 模块 | 说明 |
|------|------|
| [指定产品导出底层逻辑.md](指定产品导出底层逻辑.md) | 底层逻辑规范 |
| `scripts/specified_product_utils.py` | 清单解析 + 最大范围匹配 + 提醒构造 |
| `scripts/batch/adapters/specified_product.py` | `_exec_specified_product` 适配器 |
| `scripts/check_rules/specified_product_rules.py` | 检查规则 R107 |
| `scripts/test_specified_product_utils.py` | 单元测试（条数以运行时为准） |

## 输出

```
exports/{项目名称}/
  ├── 指定产品导出_导出_{timestamp}.xlsx
  ├── 指定产品导出_导出_{timestamp}_概览.md
  ├── 指定产品导出_检查_{timestamp}.md
  ├── 指定产品导出_检查附表_{timestamp}.xlsx
  └── 指定产品导出_修正清单_{timestamp}.xlsx（如有）
```
