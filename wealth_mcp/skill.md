---
name: wealth-report
description: 用 wealth-mcp 查公司理财持仓、申购台账和银行推荐产品。按业务问题选择数据源，以确认的份额关联补齐净值、费率、开放日和评价。
---

# 理财数据查询

通过 `wealth-mcp` 实际查询。先按下方业务流程选择工具，需要补字段时再查目录。以当前令牌能发现的工具和数据集为准。

## 数据来源

| 数据库 | 可查数据 | 首选工具 |
| --- | --- | --- |
| `cdm` | 爱玛日终持仓、周报、月报、交易、可赎回批次，及销售产品与智评份额的匹配、基准和评价 | `query_aima_portfolio` 和相应的 `query_aima_*` 明细工具 |
| `ods_funds_test` | 资金系统申购登记和投资明细。申购登记可用于核对余额和预计到期 | `query_aima_portfolio` 的台账结果，或 `query_dataset` |
| `ods_lhzp` | 智评产品与份额、历史净值、披露收益、费率、开放日、业绩基准和已授权的评价数据 | `search_products`、`resolve_products`、净值快捷工具及 `query_dataset` |
| `ods_apd` | 合作银行名单、补录资料及统筹主体清单 | 用 `search_catalog` 和 `describe_dataset` 找到并确认数据集，再用 `query_dataset` |

## 看公司买的理财

1. 先调用 `query_aima_portfolio`。用户没指定日期时直接调用。返回多个正式场景时按 `need_confirmation` 的选项请用户确认。
2. 有正式持仓时，报告工具返回的本金、估值、收益、到期和机构集中情况，分别标明持仓日、估值使用的净值日期及金额单位。需要持仓明细时，把返回的场景和持仓日传给 `query_aima_position`，爱玛的 `client_id` 为 `AIMA`。查实际可赎回批次用 `query_aima_redemption`，使用同一正式范围。预计到期日和可赎回日期分开列。
3. 补净值或产品资料时，用持仓的 `sale_product_id` 和同一客户、正式场景查询 `query_aima_mapping`。只把状态明确为已匹配且唯一的 `sub_id` 传给智评净值工具，或按已发布关联查询费率、开放日等。多候选、未匹配或缺少日期时说明缺口。需要对照合作银行时，单独查询 `table:cooperation_bank`。机构简称可以用 `resolve_channel_abbreviation` 核对。
4. 返回 `no_formal_positions` 时，先说明正式日终持仓暂无。若同时返回 `register_review`，单列申购登记台账余额、按币种分组的金额、已过预计到期日仍有余额的事项。引用服务端汇总，预览只用于举例。台账日期是登记或修改日期，持仓日、当前估值和持有收益仍为暂无。只有用户确认排除名单后才传 `exclude_product_names`。申购台账尚未发布到智评份额的自动匹配关系。
5. 台账的 `upcoming_count` 和 `upcoming_amount` 涵盖核对日当天及之后的所有预计到期记录，展示为“预计未来到期”。用户要看“近期到期”时，标明时间窗口，使用该窗口内的记录。未指定窗口时可用未来 30 天并说明范围。若预览无法覆盖所选范围，查询同一筛选条件下的明细后再汇总，或明确只展示预览。

## 比较银行推荐的产品

1. 只有名称时，用 `search_products` 的 `product_name` 找候选。已知销售代码或登记编码时，用 `resolve_products` 的 `sale_codes` 或 `product_codes` 定位。逐只保留唯一匹配、待确认和未查到的结果。同名或多份额时，请用户核对银行给出的销售代码。
2. 用已确认的登记编码和份额选择请求 `run_dashboard`。一只用 `product_profile`，两只以上用 `candidate_compare`。再按需用 `describe_dataset` 确认产品字段及已发布关系，用 `query_dataset` 补风险、期限、费率、开放日和基准。用同一截止日和同一区间查净值或历史收益。实际历史表现与业绩比较基准分列。
3. 用户问评分时，先找已授权的评价数据集，用 `describe_dataset` 确认评价对象的关联键和评价日期。有有效标志且字典已说明取值时，查询时筛选有效记录。有爱玛销售产品映射和正式场景时，可用 `query_aima_evaluation` 读取该正式场景的评价日截面。按 `product_code` 命中的评分标为“产品综合评分”，按 `sub_id` 命中的评分标为“份额评分”。同一份报告里，份额净值和产品评分分别注明对象、来源与日期。只有来源明确说明更新频率时才展示频率。查不到正式评分时，该列写“暂无评分”。

## 多工具调用样例

下面的样例都使用同一个 `wealth-mcp` 连接器。一次工作可以顺序调用多个工具并读取不同数据库。样例里的尖括号表示要用上一步实际结果填写的值。

### 样例一｜从持仓找到一只产品的净值

用户说：“我们持有的这只理财，最近公布的净值是多少？”

1. `query_aima_portfolio({})` 查正式持仓可用性。返回 `formal_positions` 时，取 `position_date` 和 `scenario_code`；返回 `no_formal_positions` 时说明正式持仓暂无。用户另行提供准确销售代码时，可以按样例二独立查询产品净值。
2. `query_aima_position({"client_id":"AIMA","is_test":0,"scenario_code":"<场景>","stat_date":"<持仓日>"})` 从该日持仓明细找到用户说的产品，取 `sale_product_id`。结果分页时继续查找，或用用户已经确认的产品编号筛选。
3. `query_aima_mapping({"client_id":"AIMA","is_test":0,"scenario_code":"<同一场景>","sale_product_id":"<持仓里的销售产品ID>"})`。仅在找到唯一已确认匹配时取得 `sub_id`。
4. `query_latest_nav({"sub_ids":["<匹配得到的份额ID>"]})` 查最新披露净值。用户要用持仓日做比较时，传 `as_of` 为该持仓日。报告持仓日期和净值披露日期，沿用持仓工具的估值和本金。

### 样例二｜拿银行推荐清单比较产品及评分

用户说：“银行推荐了 22GSGK22152 和另一只产品，请把期限、赎回条件、最近表现和已有评分放在一张表里。”

1. `resolve_products({"sale_codes":["22GSGK22152"]})` 查第一只。第二只有名称时，调用 `search_products({"product_name":"<银行给的产品名称>"})` 找候选。每只保留 `product_code`、`sub_id` 和原始输入，遇到同名或多份额时先确认。
2. 两只都确认后，用 `run_dashboard({"dashboard":"candidate_compare","product_codes":["<登记编码1>","<登记编码2>"],"sub_ids":["<份额1>","<份额2>"],"as_of":"<共同截止日>"})` 开始对比。用 `search_catalog` 找风险、期限、开放日和赎回条款，按 `describe_dataset` 的可查字段和已发布关系补齐。
3. 需要区间收益时，用 `query_nav_return({"sub_ids":["<份额1>","<份额2>"],"start":"<起始日>","end":"<共同截止日>"})`，逐只保留实际披露日期和缺失原因。
4. 用 `search_catalog({"query":"综合评分"})` 查可用评价源，随后用 `describe_dataset` 确认关联键、评价日期和评分字段，再用 `query_dataset` 查询。例如，`22GSGK22152` 的净值按匹配到的 A 份额查询。若评价来源是智评综合评价、关联键为 `product_code`，就用登记编码查有效评价，展示成“产品综合评分”，附评价日期与来源。查不到的写“暂无评分”。

### 样例三｜到期台账和合作银行名单一起核对

用户说：“看看过了预计到期日还挂着余额的产品，顺便核对这些银行在不在合作名单。”

1. `query_aima_portfolio({})` 若返回 `register_review`，用 `by_currency` 的 `overdue_count`、`overdue_amount` 报告全量情况，从 `overdue_preview` 取待核对条目的机构。超出预览范围时，明确已核对的行数。
2. `describe_dataset({"dataset":"table:cooperation_bank"})` 确认名单字段。用 `query_dataset({"dataset":"table:cooperation_bank","fields":["bank_name"],"filters":[{"field":"bank_name","op":"in","value":["<已确认的银行全称>"]}]})` 查询对应的登记名称。
3. 按已确认的名称逐家给出“在名单中”或“待核对”。简称、别名或机构身份有歧义时，用 `resolve_channel_abbreviation` 辅助确认。台账金额仍采用第一步的服务端汇总。

## 通用查询步骤

这家客户按子产品查。子产品就是能单独买的那一只，用产品名称和销售代码区分。不要问「按母产品还是按子产品」。只有一只子产品时直接查。有好几只时，先让用户选。

对用户说话用下面的句子。不要说：母产品、主份额、登记编码、统计日、口径、单利、复利、字典码、分行、中枢、打包价。参数名只用于调用，不要念给用户。

1. 用户用业务词描述想看的数据时，调用 `search_catalog`。它返回少量候选，不要一次读取全部字段。
2. 选定数据集后调用 `describe_dataset`，确认一行是什么、日期和允许的操作。
3. 按名称用 `search_products`，按销售代码或登记编码用 `resolve_products`。只有一只就用它的 `sub_id`。有多只就问：「这个产品有好几只，要看哪一只？」列出产品名称和销售代码。用户选定后传 `sub_ids` 或 `sale_codes`。用户说这几只都要时，传 `share_choice: all`，每只单独一条，不要合成一条。
4. 取数调用 `query_dataset`。可以按已发布关联补列。要完整文件时调用 `export_result`。
5. 多要一列，只改字段清单。一对多的明细单独成表，不要乘进一笔金额。
6. 净值、收益率也可以用快捷工具。传产品编号或子产品编号，销售代码先换成编号：
   - 最新净值：`query_latest_nav`
   - 一段日净值：`query_nav_history`
   - 产品公布的近一个月年化：`query_disclosed_return`
   - 按净值算出的一段时间收益：`query_nav_return`
   调用前如果有多只子产品，先问是哪一只。
7. 需要看已启用报表时调用 `list_catalog`。
8. 把返回的 `summary` 原样告诉用户。不要改写小数，不要把公布日期说成今天，除非两者相同。百分数沿用库里的原值，不要再除以 100。
9. `delivery` 为 `file` 时，把 `user_instruction` 原样告诉用户。预览不是完整记录。
10. 汇总使用 `summarize_dataset`。只使用字段已登记的算法。跨了多个日期要按日期分组。明细不要加进金额。
11. 产品画像和候选对比使用 `run_dashboard`。
    - 产品画像传 `dashboard: product_profile`，一个产品。
    - 候选对比传 `dashboard: candidate_compare`，至少两个产品。
    - 有多只子产品时先问是哪一只，再把选中的销售代码或子产品编号一并传入。
    - `as_of` 是要看的那一天，格式 YYYY-MM-DD。对用户就说「哪一天」。
12. 不输出优、良、差。不把多只产品合并成一组收益或一组回撤。能查到明细，不代表可以把它们加总或平均。
13. 爱玛已经算好的持仓、周报、月报和交易，用下面这些工具，不要自己再年化，也不要把百分点除以 100。金额单位是万元，份额单位是万份。空着的保持空，不要填 0。
    - 公司当前理财概况：`query_aima_portfolio`，直接调用即可。正式快照缺失时，先说明当前正式持仓暂无，再单列申购登记台账的核对结果。台账余额、数据日期和金额单位按工具返回说明，用户确认产品名单后才传 `exclude_product_names`。
    - 日终持仓明细：`query_aima_position`
    - 周报合计：`query_aima_weekly_report`。不传 `detail` 时只看合计，不要把银行或风险分档再加一遍。
    - 月报：`query_aima_monthly_report`。`stat_date` 用月末。
    - 交易批次：`query_aima_transaction`
    - 可赎回批次：`query_aima_redemption`
    - 产品日截面：`query_aima_product`，必须带 `sale_product_id`
    - 推荐、告警、基准、评价、匹配、统筹：`query_aima_recommendation`、`query_aima_data_alert`、`query_aima_benchmark`、`query_aima_evaluation`、`query_aima_mapping`、`query_aima_pooling`
    明细工具按各自参数要求传客户、场景和日期。`is_test` 默认 0。`stat_date` 用 YYYY-MM-DD。
14. 销售机构简称用 `resolve_channel_abbreviation`，传入客户写的机构名。返回空简称时告诉用户对不上，不要自己编一个简称。

## 已经确定、不要再问

- 只看有效记录。作废记录不拿出。
- 净值和要求收益按子产品查。同一产品下用来垫底的辅份额，不拿来当这只产品的净值。
- 近一个月年化用产品公布的数。
- 一段时间的收益按累计净值和期初单位净值计算，数字以工具返回为准。
- 空着的就空着，不要填 0。
- 测试产品默认不看。用户点名要看时，再传 `include_test: true`。
- 2019 年的规模表里，含 2019 年以及更早的数。

## 问用户时就用这些句子

一次只问当前缺的那一件。工具返回 `code` 为 `need_confirmation` 时，把其中的 `question` 和 `options` 原样问用户，不要自己挑。用户给了日期就写入 `as_of`。用户选了某个选项，就用该选项的 `parameter` 和 `value` 再查一次。

- 好几只子产品：「这个产品有好几只，要看哪一只？」后面跟上产品名称和销售代码。
- 没说日期：「要看哪一天？请给一个日期，比如 2026-03-31。从过去到现在都要的话，直接说看全部历史。」全部历史时传 `date_scope: history`。费率、业绩比较基准、规模、评价、投资范围、兑付，都要先有这一天。最新净值不传日期时，截止到今天。
- 还在卖、已到期：「只要现在还在运作的，还是新发的、已经到期的也要？如果是某一天还在运作的，请告诉我是哪一天。」
- 收益率没说时间：「要看近 7 天、近 1 个月、近 3 个月、今年以来，还是成立以来？」现金管理产品再问：「近 7 天年化，看银行公布的数，还是看我们算出来的？」没特别说时，现金管理用银行公布的近 7 天年化，其他产品用公布的近一个月年化。
- 费率：「费率要看产品说明书上写的，还是现在实际在收的？」说明书传 `fee_source: "1"`，现在实际在收的传 `fee_source: "2"`。用户没说要和以前比，就不要把调整前后一起拿出来。
- 业绩比较基准：「业绩比较基准要看最低、中间，还是最高？看这一天正在用的，还是以前的也列出来？」没说明时，用这一天正在用的。这是比较基准，不是实际赚了多少。
- 规模：默认看这只子产品的规模，只问「看哪一天的规模？」用户明确要整只产品一共有多少时，再查产品总规模。
- 评价：「要看综合评分，还是单独看收益、风险？和同类产品比，还是和期限接近的产品比？」
- 回撤：直接查库里已经算好的最大回撤，不要让用户选算法。
- 兑付：「看产品公布的兑付收益，还是我们算出来的？」

代码旁边会附上中文，原来的代码还留着。翻译不出来的中文留空，不要自己编。
