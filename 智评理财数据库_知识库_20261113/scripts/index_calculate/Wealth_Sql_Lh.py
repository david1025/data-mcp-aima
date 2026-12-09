"""

本模块与 Wealth_Sql.py 一一对应，用于存储指标计算在「基础库 lh_dc_wealth_investment」里需要的 sql 语句。

与 Wealth_Sql.py（录入库 apidata2）的关系：
1、函数名、入参、返回列名全部保持与 Wealth_Sql.py 一致，可被 DataBase_Info_module.DataBaseInfo
   通过 data_source='lh_dc_wealth_investment' 直接替换使用；
2、本模块的入参 product_id 实际是「子产品ID（sub_id）」，故所有 sql 均以 sub_id 作为过滤主键；
3、基础库统一使用 valid = 1 过滤（不再依赖 del_flag / status / bs_task.task_status）。

基础库缺失、按「留空/跳过」处理的概念（对应 sql 返回空结果集，由读取脚本跳过）：
1、交易日/工作日          lh_workday_tradeday           基础库无对应表
2、披露的每日收益率        lc_product_jz_syl             基础库无同构表
3、产品类型 pro_types      app_lc_product.pro_types      基础库产品表无该字段
4、业绩比较基准每日增长率  lc_product_yjbjjz_daily_growth 基础库无该表（仅「指标计算库」有 lh_dc_wealth_daily_growth_{年份}）
详见随附的「基础库缺失字段清单」。

"""

# 基础库历史净值表为「按年分表」，真实库为 _2019 ~ _2027 共 9 张（见《其他_字典.md》年份分表命名说明）
NET_WORTH_HISTORY_TABLE = 'lh_dc_wealth_product_net_worth_history_{year}'
# 现金管理类历史净值表（结构与按年分表一致）
NET_WORTH_CASH_TABLE = 'lh_dc_wealth_product_net_worth_history_cash'
# 需要拼接的年份分表范围
NET_WORTH_YEARS = list(range(2019, 2028))


def _net_worth_column_union(product_id):
    """按年分表 + 现金管理类表，拼出指定 sub_id 的净值数据 UNION ALL 片段"""
    select_columns = ("SELECT net_worth_date, net_worth, accumulated_net, dividend_amount, "
                      "revenue_per_10k_share, yield_7d ")
    parts = []
    for year in NET_WORTH_YEARS:
        parts.append(
            select_columns
            + "FROM {table} WHERE sub_id = '{product_id}' AND valid = 1".format(
                table=NET_WORTH_HISTORY_TABLE.format(year=year), product_id=product_id))
    parts.append(
        select_columns
        + "FROM {table} WHERE sub_id = '{product_id}' AND valid = 1".format(
            table=NET_WORTH_CASH_TABLE, product_id=product_id))
    return " UNION ALL ".join(parts)


# 读取投资性质（基础库：子产品关联母产品分类表，再取字典标签）
investment_type = lambda product_id: """
            SELECT (SELECT dict_label
                    FROM lh_dc_wealth_constant_dict
                    WHERE dict_value = c.investment_type
                      AND dict_type = 'investment_type') AS 'tzxz'
            FROM lh_dc_wealth_sub_product s
                     JOIN lh_cal_wealth_classification c ON s.product_id = c.product_id
            WHERE s.valid = 1
              AND s.sub_id = '{product_id}'
            LIMIT 1;
""".format(product_id=product_id)

# 读取净值数据（基础库：按年分表 + 现金管理类表，均按 sub_id 过滤）
net_value = lambda product_id: """
            SELECT *
            FROM ({net_worth_union}) AS nv
            ORDER BY net_worth_date;
""".format(net_worth_union=_net_worth_column_union(product_id))

# 读取工作日、交易日数据（基础库缺失，返回空结果集，由读取脚本跳过）
workday_tradeday_sql = """
SELECT NULL AS `date`,
       NULL AS `is_workday`,
       NULL AS `is_tradeday`
FROM lh_dc_wealth_product
WHERE 1 = 0
"""

# 读取登记编码数据（基础库：子产品表）
product_code_sql = lambda product_id: """
            SELECT product_code
            FROM lh_dc_wealth_sub_product
            WHERE valid = 1
              AND sub_id = '{product_id}'
            LIMIT 1;
""".format(product_id=product_id)

# 读取产品成立日期（基础库：母产品表）
product_start_date_sql = lambda product_code: """
            SELECT actual_start_date
            FROM lh_dc_wealth_product
            WHERE valid = 1
              AND product_code = '{product_code}'
            LIMIT 1;
""".format(product_code=product_code)

# 读取子产品成立日期（基础库：子产品表）
sub_product_start_date_sql = lambda product_id: """
            SELECT IFNULL(actual_start_date, product_start_date) AS 'product_start_date'
            FROM lh_dc_wealth_sub_product
            WHERE valid = 1
              AND sub_id = '{product_id}'
            LIMIT 1;
""".format(product_id=product_id)

# 读取子产品的到期日（基础库：子产品表）
sub_product_end_date_sql = lambda product_id: """
            SELECT IFNULL(actual_end_date, IFNULL(product_end_date, '2099-12-31')) AS 'product_end_date'
            FROM lh_dc_wealth_sub_product
            WHERE valid = 1
              AND sub_id = '{product_id}'
            LIMIT 1;
""".format(product_id=product_id)

# 读取每日收益率（基础库缺失，返回空结果集，由读取脚本跳过）
daily_yield_sql = lambda product_id: """
            SELECT NULL AS yield_date,
                   NULL AS 'growth_dy'
            FROM lh_dc_wealth_product
            WHERE 1 = 0;
""".format(product_id=product_id)

# 读取产品的数据库中业绩比较基准每日增长率（基础库缺失，返回空结果集，由读取脚本跳过）
benchmark_daily_growth_sql = lambda product_id: """
        SELECT NULL AS calculate_date,
               NULL AS zp_sale_code,
               NULL AS 'benchmark_type',
               NULL AS 'daily_growth_benchmark_lower',
               NULL AS 'daily_growth_benchmark_upper'
        FROM lh_dc_wealth_product
        WHERE 1 = 0;
""".format(product_id=product_id)

# 读取数值型业绩比较基准的数值（基础库：数值型业绩比较基准历史数据表）
numeric_benchmark_sql = lambda product_id: """
        SELECT execution_date    AS 'benchmark_date',
               MIN(benchmark_min) AS 'benchmark_min',
               MAX(benchmark_max) AS 'benchmark_max'
        FROM lh_dc_wealth_benchmark_numeric
        WHERE valid = 1
          AND sub_id = '{product_id}'
        GROUP BY execution_date;
""".format(product_id=product_id)

# 读取指数型业绩比较基准的下限权重（基础库：指数型业绩比较基准历史数据表，is_range=1）
benchmark_formula_lower_sql = lambda product_id: """
        SELECT index_id     AS 'benchmark_index_id',
               weight_value AS 'benchmark_index_weight'
        FROM lh_dc_wealth_benchmark_index
        WHERE valid = 1
          AND sub_id = '{product_id}'
          AND is_range = 1;
""".format(product_id=product_id)

# 读取指数型业绩比较基准的上限权重（基础库：指数型业绩比较基准历史数据表，is_range=2）
benchmark_formula_upper_sql = lambda product_id: """
        SELECT index_id     AS 'benchmark_index_id',
               weight_value AS 'benchmark_index_weight'
        FROM lh_dc_wealth_benchmark_index
        WHERE valid = 1
          AND sub_id = '{product_id}'
          AND is_range = 2;
""".format(product_id=product_id)

# 读取指数型业绩比较基准下线的浮动内容（基础库：指数型业绩比较基准浮动部分表）
index_benchmark_min_float_sql = lambda product_id: """
            SELECT benchmark_floating_lower_limit AS 'benchmark_min_float'
            FROM lh_dc_wealth_benchmark_floating
            WHERE valid = 1
              AND sub_id = '{product_id}';
""".format(product_id=product_id)

# 读取指数型业绩比较基准上线的浮动内容（基础库：指数型业绩比较基准浮动部分表）
index_benchmark_max_float_sql = lambda product_id: """
            SELECT benchmark_floating_upper_limit AS 'benchmark_max_float'
            FROM lh_dc_wealth_benchmark_floating
            WHERE valid = 1
              AND sub_id = '{product_id}';
""".format(product_id=product_id)

# 获取指数的基本信息（基础库：参考指数基本信息表）
index_info_sql = lambda index_id: """
            SELECT
                id AS 'index_id',
                index_name,
                index_code,
                (SELECT dict_label
                 FROM lh_dc_wealth_constant_dict
                 WHERE dict_value = index_type
                   AND dict_type = 'index_type') AS 'index_type'
            FROM
                lh_dc_wealth_index_info
            WHERE
                valid = 1
                AND id = '{index_id}';
""".format(index_id=index_id)

# 获取指数数据（基础库：业绩比较基准参考指数历史数据表）
index_data_sql = lambda index_id: """
            SELECT
                index_date        AS 'index_date',
                value_closing_price AS 'index_value',
                value_yield       AS 'index_return'
            FROM
                lh_dc_wealth_index_data
            WHERE
                valid = 1
            AND index_id = '{index_id}';
""".format(index_id=index_id)

# 获取无风险收益率的7日年化收益率（基础库同名表 lh_dc_wealth_market_benchmark）
risk_free_rate_seven_day_annualized_return_sql = lambda sub_product_start_date: """
            SELECT calculate_date,
                   seven_day_annualized_simple_return / 100 AS 'seven_day_annualized_simple_return'
            FROM `lh_dc_wealth_market_benchmark`
            WHERE valid = 1
              AND benchmark_name = '{}'
              AND calculate_date >= '{}';
""".format('无风险收益率', sub_product_start_date)

# 获取无风险收益率的每日增长率（基础库同名表 lh_dc_wealth_market_benchmark）
risk_free_rate_daily_growth_sql = lambda sub_product_start_date: """
            SELECT calculate_date,
                   daily_growth AS 'daily_growth'
            FROM `lh_dc_wealth_market_benchmark`
            WHERE valid = 1
              AND benchmark_name = '{}'
              AND calculate_date >= '{}';
""".format('无风险收益率', sub_product_start_date)

# 获取产品的基本类型（基础库缺失，返回空结果集，由读取脚本跳过）
pro_types_sql = lambda product_id: """
    SELECT NULL AS 'pro_types'
            FROM `lh_dc_wealth_product`
            WHERE 1 = 0;
""".format(product_id=product_id)

# 获取说明书费率（基础库：产品固定费率表，source_type=1 产品说明书）
instruction_fixed_fee = lambda product_id: """
            SELECT sales_fee   AS 'sales_fee',
                   custody_fee AS 'custody_fee',
                   fixed_management_fee AS 'fixed_management_fee'
            FROM lh_dc_wealth_commision_charge
            WHERE valid = 1
              AND source_type = 1
              AND sub_id = '{product_id}';
""".format(product_id=product_id)

# 获取历史费率（基础库：产品固定费率表，source_type=2 费率调整）
history_fixed_fee_sql = lambda product_id: """
            SELECT fee_date AS 'fee_date',
                   sales_fee   AS 'sales_fee',
                   custody_fee AS 'custody_fee',
                   fixed_management_fee AS 'fixed_management_fee'
            FROM lh_dc_wealth_commision_charge
            WHERE valid = 1
              AND source_type = 2
              AND sub_id = '{product_id}';
""".format(product_id=product_id)

# 获取市场收益率的7日年化收益率（基础库同名表 lh_dc_wealth_market_benchmark）
market_return_sql = lambda benchmark_type, sub_product_start_date: """
            SELECT calculate_date,
                   seven_day_annualized_simple_return / 100 AS 'seven_day_annualized_simple_return'
            FROM `lh_dc_wealth_market_benchmark`
            WHERE valid = 1
              AND benchmark_name = '{}'
              AND calculate_date >= '{}';
""".format(benchmark_type, sub_product_start_date)

# 获取产品的开放日期（基础库：产品开放日期信息表）
product_open_date_sql = lambda product_id: """
            SELECT DISTINCT od.revenue_start_date AS 'period_start_date',
                            od.revenue_end_date   AS 'period_end_date'
            FROM lh_dc_wealth_product_open_date AS od
                     JOIN lh_dc_wealth_sub_product AS s ON od.sub_id = s.sub_id
                     JOIN lh_dc_wealth_product AS p ON s.product_id = p.product_id
            WHERE od.valid = 1
              AND s.valid = 1
              AND p.valid = 1
              AND p.oper_pattern = 1
              AND s.min_holding_period > 1
              AND od.revenue_start_date < od.revenue_end_date
              AND od.revenue_end_date <= CURRENT_DATE
              AND od.sub_id = '{product_id}'
            ORDER BY period_start_date;
""".format(product_id=product_id)
