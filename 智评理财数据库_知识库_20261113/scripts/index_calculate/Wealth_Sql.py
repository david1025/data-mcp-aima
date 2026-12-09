"""

本模块用于存储指标计算在银行理财里面需要的sql语句

"""

# 读取投资性质
investment_type = lambda product_id: """
            SELECT (SELECT dict_label
                    FROM sys_dict_data
                    WHERE dict_value = t.tzxz
                      AND dict_type = 'pro_tzxz') AS 'tzxz'
            FROM app_lc_product p
                    LEFT JOIN bs_task bt ON bt.task_id = p.task_id
                    LEFT JOIN lc_product_tzfw t ON p.product_id = t.product_id
            WHERE p.del_flag = '0'
              AND p.status = '0'
              AND bt.del_flag = '0'
              AND bt.status = '0'
              AND bt.task_status IN (4, 9)
              AND t.del_flag = '0'
              AND t.status = '0'
              AND p.product_id = '{}'
            ORDER BY t.sxrq DESC
            LIMIT 1;
""".format(product_id)

# 读取净值数据
net_value = lambda product_id: """
            SELECT j.jz_date AS 'net_worth_date',
                   j.dwjz    AS 'net_worth',
                   j.ljjz    AS 'accumulated_net',
                   j.fhje    AS 'dividend_amount',
                   j.wfsy    AS 'revenue_per_10k_share',
                   j.qrnhsyl AS 'yield_7d'
            FROM app_lc_product p
                     JOIN bs_task bt ON p.task_id = bt.task_id
                     JOIN lc_product_jz_history j on p.product_id = j.product_id
            WHERE p.del_flag = '0'
              AND p.status = '0'
              AND bt.del_flag = '0'
              AND bt.status = '0'
              AND bt.task_status IN (4, 9)
              AND j.del_flag = '0'
              AND j.status = '0'
              AND j.jz_date IS NOT NULL
              AND p.product_id = '{}';
        """.format(product_id)

# 读取工作日、交易日数据
workday_tradeday_sql = """
SELECT date,
       is_workday,
       is_tradeday
FROM `lh_workday_tradeday` lwt
WHERE valid = {}
""".format(1)

# 读取登记编码数据
product_code_sql = lambda product_id: """
            -- 获取指定product_id的product_code
            SELECT product_code
            FROM `app_lc_product`
            WHERE del_flag = '0'
              AND status = '0'
              AND product_id = '{}'
        """.format(product_id)

# 读取产品成立日期
product_start_date_sql = lambda product_code: """
            SELECT actual_start_date
            FROM `lh_dc_wealth_product_schedule`
            WHERE valid = 1
              AND product_code = '{}'
        """.format(product_code)

# 读取子产品成立日期
sub_product_start_date_sql = lambda product_id: """
            SELECT IFNULL(q.cpshclrq, q.cpclrq) AS 'product_start_date'
            FROM app_lc_product AS p
                     LEFT JOIN bs_task AS b ON p.task_id = b.task_id
                     LEFT JOIN lc_product_cprq AS q ON p.product_id = q.product_id
            WHERE p.del_flag = '0'
              AND p.status = '0'
              AND b.del_flag = '0'
              AND b.status = '0'
              AND b.task_status IN (4, 9)
              AND q.del_flag = '0'
              AND q.status = '0'
              AND p.product_id = '{}'
        """.format(product_id)

# 读取子产品的到期日
sub_product_end_date_sql = lambda product_id: """
            SELECT IFNULL(q.cpshjsrq, IFNULL(q.tqzzrq, IFNULL(yq.cpyqrq, IFNULL(q.cpjsrq, '2099-12-31')))) AS 'product_end_date'
            FROM app_lc_product AS p
                     LEFT JOIN bs_task AS b ON p.task_id = b.task_id
                     LEFT JOIN lc_product_cprq AS q ON q.product_id=p.product_id
                     LEFT JOIN (SELECT product_id,
                                       max(yqhcpdqr) AS 'cpyqrq'
                                FROM lc_product_cprq_yqqk
                                WHERE del_flag = '0'
                                  AND status = '0'
                                GROUP BY product_id) AS yq ON p.product_id = yq.product_id
            WHERE p.del_flag = '0'
              AND p.status = '0'
              AND b.del_flag = '0'
              AND b.status = '0'
              AND b.task_status IN (4, 9)
              AND q.del_flag = '0'
              AND q.status = '0'
              AND p.product_id = '{}';
        """.format(product_id)

# 读取每日收益率
daily_yield_sql = lambda product_id: """
            SELECT j.yield_date,
                   j.yield AS 'growth_dy'
            FROM app_lc_product p
                     JOIN bs_task bt ON p.task_id = bt.task_id
                     JOIN lc_product_jz_syl j ON p.product_id = j.product_id
            WHERE p.del_flag = '0'
              AND p.status = '0'
              AND bt.del_flag = '0'
              AND bt.status = '0'
              AND bt.task_status IN (4, 9)
              AND j.del_flag = '0'
              AND j.status = '0'
              AND p.product_id = '{}';
        """.format(product_id)

# 读取产品的数据库中业绩比较基准每日增长率
benchmark_daily_growth_sql = lambda product_id: """
        SELECT lyg.calculate_date,
               alp.zp_sale_code,
               (SELECT dict_label
                FROM `sys_dict_data` lc_yjbjjzxs
                WHERE status = '0'
                  AND dict_type = 'lc_yjbjjzxs'
                  AND dict_value = lyg.yjbjjzxs) AS 'benchmark_type',
               lyg.yjbjjz_min_daily_growth       AS 'daily_growth_benchmark_lower',
               lyg.yjbjjz_max_daily_growth       AS 'daily_growth_benchmark_upper'
        FROM `app_lc_product` alp
                 JOIN (SELECT * FROM `lc_product_yjbjjz_daily_growth` WHERE valid = 1) AS lyg
                      ON alp.zp_sale_code = lyg.zp_sale_code
        WHERE alp.del_flag = '0'
          AND alp.status = '0'
          AND alp.product_id = '{}'
        """.format(product_id)

# 读取数值型业绩比较基准的数值
numeric_benchmark_sql = lambda product_id: """
        SELECT y.jz_date         AS 'benchmark_date',
               MIN(y.yjbjjz_min) AS 'benchmark_min',
               MAX(y.yjbjjz_max) AS 'benchmark_max'
        FROM app_lc_product p
                 JOIN bs_task AS b ON p.product_id = b.product_id
                 JOIN lc_product_yjbjjz_detail AS y ON p.product_id = y.product_id
        WHERE p.del_flag = '0'
          AND p.status = '0'
          AND b.del_flag = '0'
          AND b.status = '0'
          AND b.task_id IS NOT NULL
          AND b.task_status IN (4, 9)
          AND y.del_flag = '0'
          AND y.status = '0'
          AND p.product_id = '{}'
        GROUP BY y.jz_date
        """.format(product_id)

# 读取指数型业绩比较基准的下限
benchmark_formula_lower_sql = lambda product_id: """
        SELECT y.yjbjjzck AS 'benchmark_index_id',
               y.qz       AS 'benchmark_index_weight'
        FROM app_lc_product p
                 JOIN bs_task AS b ON p.product_id = b.product_id
                 JOIN lc_product_yjbjjz_ck AS y ON p.product_id = y.product_id
        WHERE p.del_flag = '0'
          AND p.status = '0'
          AND b.del_flag = '0'
          AND b.status = '0'
          AND b.task_id IS NOT NULL
          AND b.task_status IN (4, 9)
          AND y.del_flag = '0'
          AND y.status = '0'
          AND p.product_id = '{}'
          AND y.is_fw = 1
      """.format(product_id)

# 读取指数型业绩比较基准的上限
benchmark_formula_upper_sql = lambda product_id: """
      SELECT y.yjbjjzck AS 'benchmark_index_id',
             y.qz       AS 'benchmark_index_weight'
      FROM app_lc_product p
               JOIN bs_task AS b ON p.product_id = b.product_id
               JOIN lc_product_yjbjjz_ck AS y ON p.product_id = y.product_id
      WHERE p.del_flag = '0'
        AND p.status = '0'
        AND b.del_flag = '0'
        AND b.status = '0'
        AND b.task_id IS NOT NULL
        AND b.task_status IN (4, 9)
        AND y.del_flag = '0'
        AND y.status = '0'
        AND p.product_id = '{}'
        AND y.is_fw = 2
    """.format(product_id)

# 读取指数型业绩比较基准下线的浮动内容
index_benchmark_min_float_sql = lambda product_id: """
            SELECT
                l.yjbjjz_fdfy_min AS 'benchmark_min_float'
            FROM
                app_lc_product p
                LEFT JOIN bs_task AS b ON b.product_id=p.product_id
                LEFT JOIN lc_product AS l ON p.product_id = l.product_id
            WHERE
                p.del_flag = '0'
                AND p.status = '0'
                AND b.del_flag = '0'
                AND b.status = '0'
                AND b.task_id IS NOT NULL
                AND b.task_status IN (4, 9)
                AND l.del_flag = '0'
                AND l.status = '0' 
                AND p.product_id = '{}'
        """.format(product_id)

# 读取指数型业绩比较基准上线的浮动内容
index_benchmark_max_float_sql = lambda product_id: """
            SELECT
                l.yjbjjz_fdfy_max AS 'benchmark_max_float'
            FROM
                app_lc_product p
                LEFT JOIN bs_task AS b ON b.product_id=p.product_id
                LEFT JOIN lc_product AS l ON p.product_id = l.product_id
            WHERE
                p.del_flag = '0'
                AND p.status = '0'
                AND b.del_flag = '0'
                AND b.status = '0'
                AND b.task_id IS NOT NULL
                AND b.task_status IN (4, 9)
                AND l.del_flag = '0'
                AND l.status = '0' 
                AND p.product_id = '{}'
        """.format(product_id)

# 获取指数的基本信息
index_info_sql = lambda index_id: """
            SELECT 
                id AS 'index_id', 
                index_name, 
                index_code, 
                (SELECT dict_label
                 FROM sys_dict_data
                 WHERE dict_value = index_type
                   AND dict_type = 'index_type') AS 'index_type'
            FROM 
                bs_index 
            WHERE 
                del_flag='0' 
                AND id = '{}'
        """.format(index_id)

# 获取指数数据
index_data_sql = lambda index_id: """
            SELECT
                zsrq AS 'index_date',
                zssz AS 'index_value',
                zssyl AS 'index_return' 
            FROM
                bs_index_import 
            WHERE
                del_flag = '0'
            AND index_id = '{}'
        """.format(index_id)

# 获取无风险收益率的7日年化收益率
risk_free_rate_seven_day_annualized_return_sql = lambda sub_product_start_date: """
            SELECT calculate_date,
                   seven_day_annualized_simple_return / 100 AS 'seven_day_annualized_simple_return'
            FROM `lh_dc_wealth_market_benchmark`
            WHERE valid = 1
              AND benchmark_name = '{}'
              AND calculate_date >= '{}'
        """.format('无风险收益率', sub_product_start_date)

# 获取无风险收益率的每日增长率
risk_free_rate_daily_growth_sql = lambda sub_product_start_date: """
            SELECT calculate_date,
                   daily_growth AS 'daily_growth'
            FROM `lh_dc_wealth_market_benchmark`
            WHERE valid = 1
              AND benchmark_name = '{}'
              AND calculate_date >= '{}'
        """.format('无风险收益率', sub_product_start_date)

# 获取产品的基本类型
pro_types_sql = lambda product_id: """
    SELECT IF(alp.pro_types =2 ,'简易理财', IF(alp.pro_types=1, '一般理财', '其他')) AS 'pro_types'
            FROM `app_lc_product` AS alp
            WHERE alp.del_flag = '0'
              AND alp.status = '0'
              AND alp.product_id = '{}'
        """.format(product_id)

# 获取说明书费率
instruction_fixed_fee = lambda product_id: """
            SELECT fy.xsf   AS 'sales_fee',
                   fy.tgf   AS 'custody_fee',
                   fy.gdglf AS 'fixed_management_fee'
            FROM app_lc_product p
                     LEFT JOIN bs_task AS b ON p.task_id = b.task_id
                     LEFT JOIN lc_product_fy AS fy ON p.product_id = fy.product_id
            WHERE p.del_flag = '0'
              AND p.status = '0'
              AND b.del_flag = '0'
              AND b.status = '0'
              AND b.task_status IN (4, 9)
              AND fy.del_flag = '0'
              AND fy.status = '0'
              AND p.product_id = '{}';
        """.format(product_id)

# 获取历史费率
history_fixed_fee_sql = lambda product_id: """
            SELECT fy.fy_date AS 'fee_date',
                   fy.xsf     AS 'sales_fee',
                   fy.tgf     AS 'custody_fee',
                   fy.gdglf   AS 'fixed_management_fee'
            FROM app_lc_product p
                     LEFT JOIN bs_task AS b ON p.task_id = b.task_id
                     LEFT JOIN lc_product_cpfy AS fy ON p.product_id = fy.product_id
            WHERE p.del_flag = '0'
              AND p.status = '0'
              AND b.del_flag = '0'
              AND b.status = '0'
              AND b.task_status IN (4, 9)
              AND fy.del_flag = '0'
              AND fy.status = '0'
              AND p.product_id = '{}'
        """.format(product_id)

# 获取市场收益率的7日年化收益率
market_return_sql = lambda benchmark_type, sub_product_start_date: """
            SELECT calculate_date,
                   seven_day_annualized_simple_return / 100 AS 'seven_day_annualized_simple_return'
            FROM `lh_dc_wealth_market_benchmark`
            WHERE valid = 1
              AND benchmark_name = '{}'
              AND calculate_date >= '{}'
        """.format(benchmark_type, sub_product_start_date)

# 获取产品的开放日期
product_open_date_sql = lambda product_id: """
            SELECT DISTINCT kf.syqjrq AS 'period_start_date',
                            kf.syjzrq AS 'period_end_date'
            FROM app_lc_product AS p
                     JOIN bs_task AS b ON p.task_id = b.task_id
                     JOIN lc_product_kfgz_jg AS kf ON p.product_id = kf.product_id
                     JOIN lc_product_cprq AS q on q.product_id = p.product_id
            WHERE p.del_flag = '0'
              AND p.status = '0'
              AND p.is_kf = 1  -- 开放式产品
              AND b.del_flag = '0'
              AND b.status = '0'
              AND b.task_status IN (4, 9)
              AND q.status = '0'
              AND q.zdcyqx > 1 -- 最短持有周期大于1
              AND q.del_flag = '0'
              AND kf.syqjrq < kf.syjzrq
              AND kf.syjzrq <= CURRENT_DATE
              AND kf.del_flag = '0'
              AND kf.status = '0'
              AND p.task_id IS NOT NULL
              AND p.product_id = '{}'
            ORDER BY period_start_date
        """.format(product_id)
