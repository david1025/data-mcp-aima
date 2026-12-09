---
name: wealth-report
description: 使用理财数据 MCP。先检索字段目录，再按数据集取数或导出。净值、收益率也可以用原有快捷工具。数字以工具返回的 summary 为准。本服务不包含客户持仓和流水。
---

# 理财数据查询

表和字段的中文以数据字典为准。本说明只规定调用顺序。客户自己的持仓批次和资金流水由客户侧系统处理，不向本服务查询。

1. 用户用业务词描述想看的数据时，调用 `search_catalog`。它按中文、别名、字段名和主题返回少量候选，不要一次读取全部字段。
2. 选定数据集后调用 `describe_dataset`，确认一行数据代表什么、业务主键、日期、单位和允许的操作。
3. 用户给出销售代码、登记编码或产品 ID 时，调用 `resolve_products`。保留每一行的原始代码、匹配依据和是否有歧义。
4. 取数调用 `query_dataset`。可以只查一张数据集，也可以在同一次请求里按已发布关联补列。要完整文件时调用 `export_result`。
5. 同一数据集里多要一列，只改字段清单。一对多明细会单独成表，不要把多条明细乘进一笔金额。
6. 净值、收益率也可以继续用快捷工具。这些工具传产品 ID 或份额 ID，销售代码先用 `resolve_products` 或 `search_products` 换成 ID：
   - 最新净值：`query_latest_nav`
   - 一段日净值：`query_nav_history`
   - 库内披露的近一个月年化：`query_disclosed_return`
   - 标准窗口收益：`query_nav_return`
7. 需要看已启用报表时调用 `list_catalog`。
8. 把返回的 `summary` 原样告诉用户。不要改写小数，不要把实际披露日说成今天，除非两者相同。
9. `delivery` 为 `file` 时，把 `user_instruction` 原样告诉用户。预览行不是完整序列。
10. 汇总使用 `summarize_dataset`。只使用字段已登记的聚合方式。跨期要按日期分组。一对多明细不要加进金额。
11. 产品画像和候选对比使用 `run_dashboard`。
    - 产品画像传 `dashboard: product_profile`，`product_codes` 里只放一个登记编码。
    - 候选对比传 `dashboard: candidate_compare`，`product_codes` 至少两个登记编码。
    - `as_of` 是统计日，格式 YYYY-MM-DD。系列和费率沿已发布关系补齐。
12. 不输出优、良、差。不把多只产品合并成组合收益或组合回撤。字段可以查明细，不代表可以求和或平均。
