#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_fixed_fee_info - 固定费率信息导出模块

版本: v2.3.2
创建日期: 2026-07-26

v2.3.2 口径同步（2026-11-02，用户指令）：
  「调整前和调整后的实际执行费率 + 同一行展示」在时点导出下同样过滤"调整前全部为空"的首次调整记录
  （原仅区间导出生效）；由调用方 `scripts/batch/adapters/fixed_fee.py` 传
  `filter_first_adjustment=compare` 控制，本模块过滤逻辑不变（仍要求 merge_one_row + 对比列）。

v2.3.1 修复（2026-09-08，固定费率底稿质量审计）：
  1. 时点导出存续边界对齐通用口径：actual_end_date 由 '>=' 改为严格 '>'（到期日=统计日视为已到期，
     与数据提取规范 §I 规范 20 v4.5、检查规则 R015 一致），build_query_sql 与 _build_missing_fee_sqls 同步。
  2. 募集币种字典类型修正：FIXED_FEE_DICT_FIELDS 中 dict_type 由 'raising_currency' 改为 'currency'
     （lh_dc_wealth_constant_dict 实际只有 'currency' 类型，原写法导致字典未命中、募集币种列全空）。

v2.2.0 修复（2026-08-04，全主题审计）：
  1. 无费率记录产品保留基础信息行（用户原则"所有导出保留产品行"）：
     固定费率原以费率记录为起点 INNER JOIN 子产品，无费率记录产品被排除；
     现以待查子产品集合（org/投资性质二级/存续过滤）为基准差集补行，
     费率字段置空；adjustment+merge_one_row 的"首次调整过滤"不再误删补行。

v2.1.6 新规范（2026-11-02 确认项合并后）：
  1. 多重确认：
     - 费率导出内容（多选）：①说明书费率（source_type=1）/ ②实际执行费率（source_type=2）/
       ③调整前和调整后的实际执行费率（source_type=2，含对比）
     - ①+②/③ 同时选择 → 多口径输出方式：合并一张表 / 分开两张表
     - 选③ → 调整前后变化展示方式：同一行 / 分成多行
     - 时间范围：时点导出 / 区间导出
     - 产品维度：子产品（默认）/ 母产品（特殊匹配）
     - 数据表：由程序自动判定（默认显式传入；标准表 / 固定累进费率表）
  2. 单位规范：
     - 费率必须包含"（%）"列名后缀
     - 购买金额：元
     - 持有期限：天
  3. 母产品维度匹配规则（规范 47）：
     - main_flag DESC + is_initial DESC 排序，取第一条的 sub_id
  4. 调整幅度通用化：
     - 数字字段：显示具体调整幅度值
     - 非数字字段：填充"有调整"
     - 无调整：统一填写"--"

数据源：
  - lh_dc_wealth_commision_charge（产品固定费率表）
  - lh_dc_wealth_progressive_commission_charge（固定累进费率表）
  - lh_dc_wealth_sub_product（子产品基本信息）
  - lh_dc_wealth_product（母产品基本信息）
  - lh_dc_wealth_org（机构信息）

使用方式：
    from export_fixed_fee_info import export_fixed_fee_info
    result = export_fixed_fee_info(
        fee_type='disclosure',
        time_range='point',
        target_date='2026-07-11',
        product_dimension='sub',
        data_table='lh_dc_wealth_commision_charge',
        non_interactive=True,
    )
"""

import importlib.util
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parents[0]
_KB_PATH_FILE = _PROJECT_ROOT / 'scripts' / 'kb_path.py'
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

import pandas as pd
import mydb_module as mm

from export_sheet_constants import MAIN_DATA_SHEET_NAME

import packing_price_utils as ppu

# 日期派生工具（v2.1.7：不硬编码日期）
# v2.1.7 修复：删除未使用的导入
# - get_target_year, get_year_start, derive_default_dates: 未使用
from year_table_lookback import (
    get_month_start as _get_month_start,
    get_month_end as _get_month_end,
)

from export_confirmation import (
    confirm_fee_type,
    confirm_fee_time_range,
    confirm_fee_product_dimension,
    confirm_fee_adjustment_display,
    confirm_fee_data_table,
    calc_adjustment_value,
    get_fixed_fee_default_config,
    FEE_TYPE_DISCLOSURE,
    FEE_TYPE_ADJUSTMENT,
    FEE_TIME_RANGE_POINT,
    FEE_TIME_RANGE_INTERVAL,
    FEE_DIM_SUB,
    FEE_DIM_PRODUCT,
    FEE_DISPLAY_MERGE_ONE_ROW,
    FEE_DISPLAY_TWO_ROW,
    FEE_DISPLAY_ACTUAL_ONLY,
    FEE_TABLE_COMMISSION,
    FEE_TABLE_PROGRESSIVE,
)


# ============================================================
# 配置常量
# ============================================================

DB_NAME = 'lh_dc_wealth_investment'
BATCH_SIZE = 500

# 费率字段名（固定后缀（%））
FEE_FIELDS = [
    '销售费（%）', '托管费（%）', '固定管理费（%）',
    '认购费（%）', '申购费（%）', '赎回费（%）',
]

# 调整幅度字段（v2.1.6 通用化）
# v2.1.28 修复：完整定义 §5.5 字段顺序
#   依据：底层逻辑文档 §5.5 字段顺序（费率调整 / 区间导出 / 选项一合并）
#     调整前销售费（%）、调整后销售费（%）、销售费调整幅度
#     调整前托管费（%）、调整后托管费（%）、托管费调整幅度
#     调整前固定管理费（%）、调整后固定管理费（%）、固定管理费调整幅度
#     调整前认购费（%）、调整后认购费（%）、认购费调整幅度
#     调整前申购费（%）、调整后申购费（%）、申购费调整幅度
#     调整前赎回费（%）、调整后赎回费（%）、赎回费调整幅度
#   v2.1.28 实现：每组费率 3 列（调整前 + 调整后 + 调整幅度）
ADJUSTMENT_FIELDS = [
    # 销售费
    '调整前销售费（%）', '调整后销售费（%）', '销售费调整幅度',
    # 托管费
    '调整前托管费（%）', '调整后托管费（%）', '托管费调整幅度',
    # 固定管理费
    '调整前固定管理费（%）', '调整后固定管理费（%）', '固定管理费调整幅度',
    # 认购费
    '调整前认购费（%）', '调整后认购费（%）', '认购费调整幅度',
    # 申购费
    '调整前申购费（%）', '调整后申购费（%）', '申购费调整幅度',
    # 赎回费
    '调整前赎回费（%）', '调整后赎回费（%）', '赎回费调整幅度',
]

# 限制条件字段（v2.1.6 强制列名后缀）
CONDITION_FIELDS = [
    '购买金额（元）', '持有期限（天）',
]

# 基础信息字段（21 个默认字段）
BASIC_INFO_FIELDS = [
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',  # v2.1.25 新增：tinyint 取值 1-5 表示募集状态
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额',
    '子产品主标识',
]


# ============================================================
# SQL 构建
# ============================================================

def build_query_sql(
    fee_type='disclosure',
    time_range='point',
    target_date='2026-07-11',
    start_date='2026-07-01',
    end_date='2026-07-31',
    product_dimension='sub',
    data_table='lh_dc_wealth_commision_charge',
    org_ids=None,
    secondary_classifications=None,  # v2.1.30 新增：投资性质二级过滤（如 ['固收增强类']）
    target_sub_ids=None,  # v2.3.0 新增：子产品 ID 白名单（范围下沉，SQL 层过滤）
    include_adjustment_compare=True,  # v2.3.0 新增：是否生成调整前后对比列（LAG）
):
    """构建固定费率信息查询 SQL（v2.1.6）

    Args:
        fee_type: 费率类型（disclosure / adjustment）
        time_range: 时间范围（point / interval）
        target_date: 统计日期（时点导出使用）
        start_date: 起始日期（区间导出使用）
        end_date: 结束日期（区间导出使用）
        product_dimension: 产品维度（sub / product）
        data_table: 数据表
        org_ids: 机构 ID 列表
        secondary_classifications: 投资性质二级过滤列表（如 ['固收增强类']）
            v2.1.30 新增：仅过滤产品范围（lh_cal_wealth_classification.lh_secondary_classification1）
        target_sub_ids: 子产品 ID 白名单列表（可选）。
            v2.3.0 新增：多主题任务"路径2（先限制后导出）"场景下，
            基础信息主题先确定 sub_id 集合，固定费率查询按该白名单精确下沉，
            避免全量加载后 Python 层过滤（符合《数据提取规范 §I 范围下沉规范》）。

    Returns:
        tuple: (主数据 SQL, 子产品匹配 SQL)
    """
    # source_type 映射
    source_type = 1 if fee_type == FEE_TYPE_DISCLOSURE else 2

    # 主表字段（统一使用 commision_charge 字段名）
    if data_table == FEE_TABLE_PROGRESSIVE:
        # 固定累进费率表
        # v2.1.21 修复：移除 c.fee_type（数据库表中不存在，由代码层 fee_type 参数区分）
        main_fields = """
            c.sub_id, c.fee_date, c.purchase_amount, c.holding_period,
            c.charge_rate, c.source_type
        """
    else:
        # 标准产品固定费率表
        # v2.1.21 修复：字段名与数据库实际表结构对齐
        #   旧字段名（代码）→ 新字段名（数据库 lh_dc_wealth_commision_charge）
        #   sale_charge_rate → sales_fee
        #   custody_charge_rate → custody_fee
        #   fixed_management_rate → fixed_management_fee
        #   subscription_charge_rate → subscription_fee
        #   purchase_charge_rate → init_subscription_fee
        #   redemption_charge_rate → redemption_fee
        #   other_charge_rate → other_fee
        #   other_charge_desc → other_fee_statement
        #   移除 c.fee_type（数据库表中不存在，由代码层 fee_type 参数区分）
        #   保留 AS 别名使下游 rename_map 无需改动
        main_fields = """
            c.sub_id, c.fee_date,
            c.sales_fee AS sale_charge_rate,
            c.custody_fee AS custody_charge_rate,
            c.fixed_management_fee AS fixed_management_rate,
            c.subscription_fee AS subscription_charge_rate,
            c.init_subscription_fee AS purchase_charge_rate,
            c.redemption_fee AS redemption_charge_rate,
            c.other_fee AS other_charge_rate, c.other_fee_statement AS other_charge_desc,
            c.source_type
        """

    # v2.1.28 新增：费率调整 + merge_one_row 模式下加入"调整前"列
    #   依据：底层逻辑文档 §5.5 字段顺序（费率调整 / 选项一合并）
    #     调整前销售费（%）、调整后销售费（%）、销售费调整幅度
    #   实现：使用 MySQL 8.0 LAG() window function 取同 sub_id 的前一条费率记录
    #     PARTITION BY sub_id ORDER BY fee_date
    #     LAG(sales_fee) OVER (...) AS before_sales_fee
    #   注意：仅在 fee_type=adjustment + display_mode=merge_one_row 时添加
    # v2.3.0：include_adjustment_compare=False 时不生成 LAG 对比列（用户只需时点生效费率）
    if fee_type == FEE_TYPE_ADJUSTMENT and include_adjustment_compare:
        # 全部费率字段（含调整前）
        main_fields = main_fields.rstrip().rstrip(',') + """,
            -- v2.1.28 调整前字段（LAG window function）
            LAG(c.sales_fee) OVER (PARTITION BY c.sub_id ORDER BY c.fee_date) AS before_sales_fee,
            LAG(c.custody_fee) OVER (PARTITION BY c.sub_id ORDER BY c.fee_date) AS before_custody_fee,
            LAG(c.fixed_management_fee) OVER (PARTITION BY c.sub_id ORDER BY c.fee_date) AS before_fixed_management_fee,
            LAG(c.subscription_fee) OVER (PARTITION BY c.sub_id ORDER BY c.fee_date) AS before_subscription_fee,
            LAG(c.init_subscription_fee) OVER (PARTITION BY c.sub_id ORDER BY c.fee_date) AS before_init_subscription_fee,
            LAG(c.redemption_fee) OVER (PARTITION BY c.sub_id ORDER BY c.fee_date) AS before_redemption_fee,
            c.sales_fee AS after_sales_fee,
            c.custody_fee AS after_custody_fee,
            c.fixed_management_fee AS after_fixed_management_fee,
            c.subscription_fee AS after_subscription_fee,
            c.init_subscription_fee AS after_init_subscription_fee,
            c.redemption_fee AS after_redemption_fee,
            -- v2.1.28 调整幅度字段（= 调整后 - 调整前）
            c.sales_fee - LAG(c.sales_fee) OVER (PARTITION BY c.sub_id ORDER BY c.fee_date) AS sales_fee_amplitude,
            c.custody_fee - LAG(c.custody_fee) OVER (PARTITION BY c.sub_id ORDER BY c.fee_date) AS custody_fee_amplitude,
            c.fixed_management_fee - LAG(c.fixed_management_fee) OVER (PARTITION BY c.sub_id ORDER BY c.fee_date) AS fixed_management_fee_amplitude,
            c.subscription_fee - LAG(c.subscription_fee) OVER (PARTITION BY c.sub_id ORDER BY c.fee_date) AS subscription_fee_amplitude,
            c.init_subscription_fee - LAG(c.init_subscription_fee) OVER (PARTITION BY c.sub_id ORDER BY c.fee_date) AS init_subscription_fee_amplitude,
            c.redemption_fee - LAG(c.redemption_fee) OVER (PARTITION BY c.sub_id ORDER BY c.fee_date) AS redemption_fee_amplitude,
            -- 用户 2026-09-23 确认：文本类字段也需要调整前/调整后（无论是否变化都展示）
            LAG(c.other_fee_statement) OVER (PARTITION BY c.sub_id ORDER BY c.fee_date) AS before_other_charge_desc,
            c.other_fee_statement AS after_other_charge_desc
        """

    # 基础信息字段（参照 export_maturity_performance.py 的 JOIN 模式）
    # v2.1.24 修复：移除 s.org_id（不应作为业务字段对外提供，仅用于内部 JOIN 过滤）
    # v2.1.25 修复：补充 s.actual_raising_statement（实际募集情况说明，21 个默认字段 v4.5）
    basic_fields = """
            s.product_id, s.product_code, s.sale_code,
            s.sub_product_name, s.actual_start_date, s.actual_end_date,
            s.min_holding_period,
            s.actual_raising_statement,
            s.main_flag, s.is_initial, s.internal_rating,
            p.product_name, p.raising_type, p.is_multi_share,
            p.open_type, p.raising_currency,
            o.org_abbreviation, o.bank_classification,
            cl.investment_type, cl.lh_secondary_classification1
    """

    # 基础信息表 JOIN（参照 export_maturity_performance.py）
    # 注：使用 cl 作为 classification 的别名，避免与 data_table 的 c 别名冲突
    basic_joins = """
        LEFT JOIN lh_dc_wealth_product p ON s.product_id = p.product_id AND p.valid = 1
        LEFT JOIN lh_dc_wealth_org o ON s.org_id = o.id AND o.valid = 1
        LEFT JOIN lh_cal_wealth_classification cl ON s.product_id = cl.product_id AND cl.valid = 1
    """

    # 日期过滤
    if time_range == FEE_TIME_RANGE_POINT:
        date_filter = f"AND c.fee_date <= '{target_date}'"
    else:
        date_filter = f"AND c.fee_date >= '{start_date}' AND c.fee_date <= '{end_date}'"

    # 机构过滤
    org_filter = ''
    if org_ids:
        org_ids_str = ','.join([str(o) for o in org_ids])
        org_filter = f'AND s.org_id IN ({org_ids_str})'

    # v2.3.0 新增：子产品 ID 白名单过滤（范围下沉，SQL 层过滤）
    #   多主题任务"路径2"场景：基础信息主题先确定 sub_id 集合，
    #   固定费率按白名单精确下沉，避免全量加载后 Python 层过滤。
    #   注意：白名单可能较大（9万+），SQL 需按批次执行（调用方分批传入 target_sub_ids）。
    sub_id_filter = ''
    sub_id_filter_c = ''  # v2.3.0：max_fee_date 子查询（无表别名前缀）用
    if target_sub_ids:
        _ids_str = ','.join([f"'{sid}'" for sid in target_sub_ids])
        sub_id_filter = f'AND s.sub_id IN ({_ids_str})'
        sub_id_filter_c = f'AND sub_id IN ({_ids_str})'

    # v2.1.30 新增：投资性质二级过滤（如 ['固收增强类']）
    #   业务背景：任务27"固收增强类产品费率调整前后对比查询"——产品范围限定在固收增强类
    #   实现：lh_cal_wealth_classification.lh_secondary_classification1 IN (...)
    #   依据：底层投资性质二级字典（lh_cal_wealth_classification 表）
    secondary_filter = ''
    if secondary_classifications:
        # SQL 注入防护：使用参数化查询
        # 简化：二次过滤在 Python 端进行（lh_cal_wealth_classification 已经有 lh_secondary_classification1 字段）
        sec_list_str = "', '".join([str(s).replace("'", "''") for s in secondary_classifications])
        secondary_filter = f"AND cl.lh_secondary_classification1 IN ('{sec_list_str}')"

    # v2.1.21 新增：产品存续状态筛选
    #   v2.3.1 修复（2026-09-08）：时点存续边界对齐通用口径（规范 20 v4.5 / R015）：结束日期必须严格大于统计日
    #   存续定义：actual_start_date <= target_date AND (actual_end_date IS NULL OR actual_end_date > target_date)
    survival_filter = ''
    if time_range == FEE_TIME_RANGE_POINT and target_date:
        survival_filter = (
            f"AND s.actual_start_date <= '{target_date}' "
            f"AND (s.actual_end_date IS NULL OR s.actual_end_date > '{target_date}')"
        )

    # 时点导出：取 fee_date 最大记录
    # v2.1.21 修复：source_type=1（说明书费率）的 fee_date 全部为 NULL
    #   原因：说明书费率是产品成立时确定的费率，无具体调整日期
    #   修复：source_type=1 时不按 fee_date 筛选，直接取所有有效记录
    #         source_type=2（费率调整）时保持原逻辑（按 fee_date 筛选取最大）
    if time_range == FEE_TIME_RANGE_POINT:
        if source_type == 1:
            # 说明书费率：fee_date 全为 NULL，不按 fee_date 筛选
            sql = f"""
            SELECT
                {main_fields},
                {basic_fields}
            FROM {data_table} c
            INNER JOIN lh_dc_wealth_sub_product s ON c.sub_id = s.sub_id AND s.valid = 1
            {basic_joins}
            WHERE c.valid = 1
              AND c.source_type = {source_type}
              {org_filter}
              {sub_id_filter}
              {secondary_filter}
              {survival_filter}
            ORDER BY s.product_code, s.sale_code, s.main_flag DESC, s.is_initial DESC
            """
        elif include_adjustment_compare:
            # v2.3.2（2026-11-02）：对比口径 + 时点导出
            #   必须在**完整历史**上计算 LAG（调整前），再取每个 sub_id 的最新一条；
            #   否则先按 MAX(fee_date) 过滤再 LAG，窗口内每 sub_id 只有 1 行，调整前恒为空。
            sql = f"""
            SELECT t.*
            FROM (
                SELECT
                    {main_fields},
                    {basic_fields}
                FROM {data_table} c
                INNER JOIN lh_dc_wealth_sub_product s ON c.sub_id = s.sub_id AND s.valid = 1
                {basic_joins}
                WHERE c.valid = 1
                  AND c.source_type = {source_type}
                  {date_filter}
                  {org_filter}
                  {sub_id_filter}
                  {secondary_filter}
                  {survival_filter}
            ) t
            INNER JOIN (
                SELECT sub_id, MAX(fee_date) AS max_fee_date
                FROM {data_table}
                WHERE valid = 1
                  AND source_type = {source_type}
                  AND fee_date <= '{target_date}'
                  {sub_id_filter_c}
                GROUP BY sub_id
            ) t2 ON t.sub_id = t2.sub_id AND t.fee_date = t2.max_fee_date
            ORDER BY t.product_code, t.sale_code, t.main_flag DESC, t.is_initial DESC
            """
        else:
            # 费率调整：按 fee_date <= target_date 筛选取最大记录
            sql = f"""
            SELECT
                {main_fields},
                {basic_fields}
            FROM {data_table} c
            INNER JOIN lh_dc_wealth_sub_product s ON c.sub_id = s.sub_id AND s.valid = 1
            {basic_joins}
            INNER JOIN (
                SELECT sub_id, MAX(fee_date) AS max_fee_date
                FROM {data_table}
                WHERE valid = 1
                  AND source_type = {source_type}
                  AND fee_date <= '{target_date}'
                  {sub_id_filter_c}
                GROUP BY sub_id
            ) t ON c.sub_id = t.sub_id AND c.fee_date = t.max_fee_date
            WHERE c.valid = 1
              AND c.source_type = {source_type}
              {org_filter}
              {sub_id_filter}
              {secondary_filter}
              {survival_filter}
            ORDER BY s.product_code, s.sale_code, s.main_flag DESC, s.is_initial DESC
            """
    else:
        # 区间导出：所有记录
        sql = f"""
        SELECT
            {main_fields},
            {basic_fields}
        FROM {data_table} c
        INNER JOIN lh_dc_wealth_sub_product s ON c.sub_id = s.sub_id AND s.valid = 1
        {basic_joins}
        WHERE c.valid = 1
          AND c.source_type = {source_type}
          {date_filter}
          {org_filter}
          {sub_id_filter}
          {secondary_filter}
        ORDER BY s.product_code, s.sale_code, s.main_flag DESC, s.is_initial DESC, c.fee_date DESC
        """

    # 母产品维度匹配：获取主子产品
    if product_dimension == FEE_DIM_PRODUCT:
        mvp_sql = f"""
        SELECT s.product_id, s.sub_id
        FROM (
            SELECT
                product_id, sub_id,
                ROW_NUMBER() OVER (
                    PARTITION BY product_id
                    ORDER BY main_flag DESC, is_initial DESC
                ) AS rn
            FROM lh_dc_wealth_sub_product
            WHERE valid = 1
        ) s
        WHERE s.rn = 1
        """
    else:
        mvp_sql = None

    return sql, mvp_sql


def rename_fields(df, data_table, fee_type='disclosure', display_mode='merge_one_row',
                  include_adjustment_compare=True):  # v2.3.0 新增
    """字段重命名（数据库字段 → 中文标签）

    v2.1.23 修复：补充 source_type → 费率类型（v2.1.22 漏处理）
      依据：底层数据库字段 `commision_charge.source_type` 取值 1/2（说明书费率/费率调整）
      列名应中文化，与 `fee_type` 参数语义对齐，避免 R008 字段名中文化检查失败

    v2.1.24 修复：移除 org_id 字段导出（不应作为业务字段对外提供，
      仅用于内部 JOIN 过滤；用户反馈 org_id 不需要出现在导出文件中）

    v2.1.28 修复：费率调整 + merge_one_row 模式下 fee_date → 调整日期
      依据：底层逻辑文档 §5.5 字段顺序
        基础信息 → 调整日期 → 调整前X（%）/调整后X（%）/X调整幅度
      注意：fee_date 在不同模式下的命名不同：
        - 说明书费率 / 时点导出：费率日期
        - 费率调整 / 选项一合并：调整日期
        - 费率调整 / 选项二分两行：统计日期
      v2.3.0：include_adjustment_compare=False 时不生成调整前后对比，
        fee_date 保持"费率日期"（用户只需时点生效费率）。
    """
    rename_map = {
        'product_id': '产品ID',
        'sub_id': '子产品ID',
        'product_code': '登记编码',
        'sale_code': '发行机构销售代码',
        'product_name': '母产品名称',
        'sub_product_name': '子产品名称',
        'org_abbreviation': '发行机构',
        'bank_classification': '发行机构类型',
        'raising_type': '募集方式',
        'actual_start_date': '产品实际成立日期',
        'actual_end_date': '产品实际结束日期',
        'min_holding_period': '最短持有期限（天）',
        'is_initial': '是否初始份额',
        'is_multi_share': '是否多份额',
        'main_flag': '子产品主标识',
        'internal_rating': '风险等级',
        'open_type': '开放类型',
        'raising_currency': '募集币种',
        'investment_type': '投资性质',
        'lh_secondary_classification1': '投资性质二级',
        'actual_raising_statement': '实际募集情况说明',  # v2.1.25 新增
        'sale_charge_rate': '销售费（%）',
        'custody_charge_rate': '托管费（%）',
        'fixed_management_rate': '固定管理费（%）',
        'subscription_charge_rate': '认购费（%）',
        'purchase_charge_rate': '申购费（%）',
        'redemption_charge_rate': '赎回费（%）',
        'other_charge_rate': '其他费用（%）',
        'other_charge_desc': '其他费率描述',
        'purchase_amount': '购买金额（元）',
        'holding_period': '持有期限（天）',
        'charge_rate': '费率（%）',
        'fee_date': '费率日期',  # 区间导出模式
        'source_type': '费率类型',  # v2.1.23 新增：1=说明书费率 / 2=费率调整
        # v2.1.28 修复：新增"调整前/调整后/调整幅度"字段映射（费率调整 + merge_one_row 模式）
        #   依据：底层逻辑文档 §5.5 字段顺序
        'before_sales_fee': '调整前销售费（%）',
        'before_custody_fee': '调整前托管费（%）',
        'before_fixed_management_fee': '调整前固定管理费（%）',
        'before_subscription_fee': '调整前认购费（%）',
        'before_init_subscription_fee': '调整前申购费（%）',
        'before_redemption_fee': '调整前赎回费（%）',
        'after_sales_fee': '调整后销售费（%）',
        'after_custody_fee': '调整后托管费（%）',
        'after_fixed_management_fee': '调整后固定管理费（%）',
        'after_subscription_fee': '调整后认购费（%）',
        'after_init_subscription_fee': '调整后申购费（%）',
        'after_redemption_fee': '调整后赎回费（%）',
        'sales_fee_amplitude': '销售费调整幅度',
        'custody_fee_amplitude': '托管费调整幅度',
        'fixed_management_fee_amplitude': '固定管理费调整幅度',
        'subscription_fee_amplitude': '认购费调整幅度',
        'init_subscription_fee_amplitude': '申购费调整幅度',
        'redemption_fee_amplitude': '赎回费调整幅度',
        # 文本类字段调整前/调整后（用户 2026-09-23 确认）
        'before_other_charge_desc': '调整前其他费率描述',
        'after_other_charge_desc': '调整后其他费率描述',
    }

    # v2.1.28 修复：fee_date 在不同模式下命名不同
    #   依据：底层逻辑文档 §5.4（时点导出"费率日期"）/ §5.5（合并"调整日期"）/ §5.6（分两行"统计日期"）
    #   v2.3.0：include_adjustment_compare=False 时不生成调整前后对比，fee_date 保持"费率日期"
    if fee_type == FEE_TYPE_ADJUSTMENT and display_mode == FEE_DISPLAY_MERGE_ONE_ROW and include_adjustment_compare:
        rename_map['fee_date'] = '调整日期'
    elif fee_type == FEE_TYPE_ADJUSTMENT and display_mode == FEE_DISPLAY_TWO_ROW and include_adjustment_compare:
        rename_map['fee_date'] = '统计日期'
    # else: 默认 '费率日期'（保持原行为）

    if data_table == FEE_TABLE_PROGRESSIVE:
        # 累进费率特殊字段
        pass

    df = df.rename(columns=rename_map)

    # v2.1.26 修复：恢复"费率日期"字段导出（业务要求）
    #   v2.1.25 曾误判过滤，依据用户最新要求"不允许过滤费率日期"，
    #   恢复导出该字段（与底层逻辑文档 §5.4 字段顺序保持一致）。
    #   R009 规则的触发需要由调用方根据 fee_included 标志位来切换，本模块
    #   默认导出费率日期（与文档 §5.4 "基础信息 → 费率日期 → 销售费..." 一致）。
    # v2.1.28：在费率调整+合并模式下，'fee_date' 已被改名为'调整日期'

    return df


# v2.1.25 修复：构建完整本地映射字典（包含 int / str / float 三种 key 形式）
def _build_full_int_map(local_map):
    """将 {1: 'A', 2: 'B'} 转成 {1: 'A', '1': 'A', 1.0: 'A', 2: 'B', ...}

    用途：处理 pandas 读 tinyint 可能产生 int、str 或 float 三种类型值的情况
    """
    full_map = {}
    for k, v in local_map.items():
        full_map[k] = v          # int 形式
        full_map[str(k)] = v      # str 形式
        full_map[float(k)] = v    # float 形式（如 1.0）
    return full_map


# v2.1.23 新增：固定费率信息主题专用的字典字段中文化规则
#   用于 apply_fixed_fee_chinese_transform() 函数，避免重复硬编码
# v2.1.25 修复：补充 actual_raising_statement（实际募集情况说明）
FIXED_FEE_DICT_FIELDS = [
    # (数据库列名, 中文列名, dict_type)
    # 募集方式：通过 lh_dc_wealth_constant_dict 的 raising_type 字典翻译
    ('raising_type', '募集方式', 'raising_type'),
    # 风险等级：通过 internal_rating 字典翻译
    ('internal_rating', '风险等级', 'internal_rating'),
    # 投资性质：通过 investment_type 字典翻译
    ('investment_type', '投资性质', 'investment_type'),
    # 开放类型：通过 open_type 字典翻译
    ('open_type', '开放类型', 'open_type'),
    # 募集币种：通过 currency 字典翻译（v2.3.1 修复 2026-09-08：原误用 raising_currency，字典表无该类型导致全空；
    #   dict_type 应以 lh_dc_wealth_constant_dict 实际类型 'currency' 为准，与 export_underlying_asset_v2 等一致）
    ('raising_currency', '募集币种', 'currency'),
    # 发行机构类型：通过 bank_classification 字典翻译
    ('bank_classification', '发行机构类型', 'bank_classification'),
    # 实际募集情况说明：v2.1.25 新增，本地映射
    #   tinyint 取值 1-5：
    #     1=未成立、2=有公告有数据、3=有公告无数据、4=未找到成立公告、5=募集失败
    ('actual_raising_statement', '实际募集情况说明', '__local_actual_raising_statement__'),
    # 费率类型：通过 source_type 本地映射（数据库 lh_dc_wealth_constant_dict 中无）
    #   v2.1.23：本主题专用本地映射：
    #     1=说明书费率、2=费率调整
    ('source_type', '费率类型', '__local_source_type__'),
]


def apply_fixed_fee_chinese_transform(df, db=None, logger=None):
    """固定费率信息主题的中文化转换（v2.1.23 新增，v2.1.25 扩展）

    依次完成：
      1. 布尔值转 是/否（基于列名以 是否 开头 或 含 主标识）
      2. 字典字段中文化（数字代码 → 中文标签，包括 raising_type 等）
      3. 本主题专用本地映射：
         - source_type → 说明书费率/费率调整
         - actual_raising_statement → 未成立/有公告有数据/有公告无数据/未找到成立公告/募集失败

    Args:
        df:  已调用 rename_fields 的 DataFrame（列名为中文）
        db:  数据库连接（None 时跳过字典翻译）
        logger: 日志对象

    Returns:
        中文化完成的 DataFrame
    """
    from data_extraction_utils import apply_field_value_labels

    # 步骤 1：布尔值转 是/否（处理 is_initial、is_multi_share 等 0/1 字段）
    #   rename_fields 已将 is_initial → 是否初始份额、is_multi_share → 是否多份额
    #   这两个字段以"是否"开头，但并非 is_ 开头，需用单独的转换
    bool_cn_cols = [c for c in df.columns
                    if c.startswith('是否') or '主标识' in c]
    bool_map_01 = {0: '否', 1: '是', 0.0: '否', 1.0: '是',
                   '0': '否', '1': '是', '0.0': '否', '1.0': '是'}
    for col in bool_cn_cols:
        if col in df.columns:
            df[col] = df[col].map(bool_map_01).fillna(df[col])
            if logger:
                logger.info(f'  布尔值中文化：{col} → 是/否')

    # 步骤 2：字典字段中文化 + 本地映射
    #   df 列名为中文，src_col 参数（如 raising_type）只是用于查 dict_type，
    #   实际数据仍存在于 cn_col 列中
    #   v2.1.25 修复：分离本地映射与字典表翻译
    #     - 本地映射（不需要数据库）始终执行
    #     - 字典表翻译仅在 db 非 None 时执行
    for src_col, cn_col, dict_type in FIXED_FEE_DICT_FIELDS:
        if cn_col not in df.columns:
            continue
        # v2.1.23：本主题专用本地映射（字典表中没有 source_type 字段）
        if dict_type == '__local_source_type__':
            local_map = {1: '说明书费率', 2: '费率调整'}
            full_map = _build_full_int_map(local_map)
            # v2.1.25 修复：先转 int 再 map（避免 numpy int64 lookup 失败）
            df[cn_col] = df[cn_col].astype('Int64').map(full_map).fillna(df[cn_col])
            if logger:
                logger.info(f'  本地映射：{cn_col} 1=说明书费率/2=费率调整')
            continue
        # v2.1.25 新增：实际募集情况说明本地映射
        if dict_type == '__local_actual_raising_statement__':
            local_map = {
                1: '未成立',
                2: '有公告有数据',
                3: '有公告无数据',
                4: '未找到成立公告',
                5: '募集失败',
            }
            full_map = _build_full_int_map(local_map)
            # v2.1.25 修复：先转 int 再 map（避免 numpy int64 lookup 失败）
            df[cn_col] = df[cn_col].astype('Int64').map(full_map).fillna(df[cn_col])
            if logger:
                logger.info(f'  本地映射：{cn_col} 1=未成立/2=有公告有数据/3=有公告无数据/4=未找到成立公告/5=募集失败')
            continue
        # 字典表翻译（仅 db 非 None 时执行）
        if db is not None:
            df = apply_field_value_labels(
                df, db, source_col=cn_col, dict_type=dict_type,
                target_col=f'{cn_col}_label', use_log=logger,
            )
            # 用 label 列覆盖原列（如"募集方式"数字 → "公募/私募"中文）
            label_col = f'{cn_col}_label'
            if label_col in df.columns:
                df[cn_col] = df[label_col]
                df = df.drop(columns=[label_col])

    if logger:
        logger.info(f'  字典字段中文化完成：{[c for _, c, _ in FIXED_FEE_DICT_FIELDS]}')

    return df


def get_field_order(fee_type, display_mode, include_adjustment_compare=True):
    """获取字段顺序（v2.1.6 规范）"""
    if fee_type == FEE_TYPE_ADJUSTMENT and display_mode == FEE_DISPLAY_MERGE_ONE_ROW and include_adjustment_compare:
        # 调整前后合并为一行（文本类 其他费率描述 也展示调整前/调整后，用户 2026-09-23 确认）
        return BASIC_INFO_FIELDS + ['调整日期'] + ADJUSTMENT_FIELDS + \
               ['调整前其他费率描述', '调整后其他费率描述']
    elif fee_type == FEE_TYPE_ADJUSTMENT and display_mode == FEE_DISPLAY_TWO_ROW and include_adjustment_compare:
        # 调整前后分两行
        return BASIC_INFO_FIELDS + ['统计日期'] + FEE_FIELDS
    elif fee_type == FEE_TYPE_ADJUSTMENT and not include_adjustment_compare:
        # v2.3.0：不生成调整前后对比，仅时点生效费率（费率日期 + 基本费率 + 费用总计）
        return BASIC_INFO_FIELDS + ['费率日期'] + FEE_FIELDS + \
               ['其他费用（%）', '其他费率描述', '费用总计（%）'] + \
               CONDITION_FIELDS
    else:
        # 说明书费率 / 时点导出
        return BASIC_INFO_FIELDS + ['费率日期'] + FEE_FIELDS + \
               ['其他费用（%）', '其他费率描述', '费用总计（%）'] + \
               CONDITION_FIELDS  # v2.1.6 强制：购买金额（元）、持有期限（天）


def compute_fee_total(df, logger=None):
    """费率合计（%）实时计算（v2.1.6 强制）

    **核心原则**：不使用数据库中的 `total_fixed_fee` 字段，必须由程序实时计算。

    计算公式：
        费用总计（%）= 销售费（%） + 托管费（%） + 固定管理费（%）
                  + 申购费（%） + 赎回费（%） + 其他费用（%）

    注意：
        - 缺失的费率列保持为 NaN，不填充为 0
        - 至少 6 项费率中至少 1 项为有效数值，否则费用总计为 NULL
        - 计算结果保留 4 位小数

    Args:
        df: DataFrame（必须含 6 项费率列）
        logger: 日志对象

    Returns:
        DataFrame: 添加了"费用总计（%）"列的 DataFrame
    """
    try:
        import pandas as pd
        import math

        fee_components = [
            '销售费（%）', '托管费（%）', '固定管理费（%）',
            '申购费（%）', '赎回费（%）', '其他费用（%）',
        ]
        # 认购费不计入合计（独立列，但不算入总费率）
        # 依据 fee_calculator.calc_total_fixed_fee 实现

        available = [c for c in fee_components if c in df.columns]
        if not available:
            if logger:
                logger.warn('无 6 项费率列，无法计算费用总计（%）')
            df['费用总计（%）'] = None
            return df

        # 转换数值为 numeric
        for col in available:
            df[col] = pd.to_numeric(df[col], errors='coerce')

        # 实时计算：每一行各项费率求和
        df['费用总计（%）'] = df[available].sum(axis=1, min_count=1).round(4)

        if logger:
            non_null = df['费用总计（%）'].notna().sum()
            logger.info(f'  费用总计（%）实时计算完成：{non_null} 行有值')

        return df
    except Exception as e:
        if logger:
            logger.error(f'费用总计（%）计算失败: {e}')
        df['费用总计（%）'] = None
        return df


# ============================================================
# 主导出函数
# ============================================================

def _build_missing_fee_sqls(
    fee_type='disclosure',
    time_range='point',
    target_date=None,
    start_date=None,
    end_date=None,
    data_table=FEE_TABLE_COMMISSION,
    org_ids=None,
    secondary_classifications=None,
    target_sub_ids=None,  # v2.3.0 新增：子产品 ID 白名单（范围下沉，SQL 层过滤）
    include_adjustment_compare=True,  # v2.3.0 新增：与 build_query_sql 对齐
):
    """构建固定费率"无费率记录产品补行"所需 SQL（v2.2.0，全主题审计）

    用户原则（2026-08-04）：**所有导出都必须保留满足筛选条件的产品行**。
    固定费率原以费率记录为起点 INNER JOIN 子产品，无费率记录产品被排除。

    返回：
        tuple: (待查子产品集合 SQL, 补行 SQL 模板)
          - 待查集合：满足 org/投资性质二级/存续过滤的子产品
            （过滤语义与 build_query_sql 对齐）
          - 补行模板：费率列置空 + 基础信息列，WHERE 占位 {ids}
    """
    # 机构过滤（与 build_query_sql 一致）
    org_filter = ''
    if org_ids:
        org_ids_str = ','.join([str(o) for o in org_ids])
        org_filter = f'AND s.org_id IN ({org_ids_str})'

    # v2.3.0 新增：子产品 ID 白名单过滤（与 build_query_sql 一致）
    sub_id_filter = ''
    if target_sub_ids:
        _ids_str = ','.join([f"'{sid}'" for sid in target_sub_ids])
        sub_id_filter = f'AND s.sub_id IN ({_ids_str})'

    # 投资性质二级过滤
    secondary_filter = ''
    if secondary_classifications:
        sec_list_str = "', '".join([str(s).replace("'", "''") for s in secondary_classifications])
        secondary_filter = f"AND cl.lh_secondary_classification1 IN ('{sec_list_str}')"

    # 存续过滤（仅时点导出，与 build_query_sql 的 survival_filter 一致）
    #   v2.3.1（2026-09-08）：边界对齐通用口径（严格 > 统计日）
    survival_filter = ''
    if time_range == FEE_TIME_RANGE_POINT and target_date:
        survival_filter = (
            f"AND s.actual_start_date <= '{target_date}' "
            f"AND (s.actual_end_date IS NULL OR s.actual_end_date > '{target_date}')"
        )

    # 待查子产品集合 SQL（排除募集失败=5，与主流程 Python 层过滤一致）
    scope_sql = f"""
        SELECT DISTINCT s.sub_id
        FROM lh_dc_wealth_sub_product s
        LEFT JOIN lh_cal_wealth_classification cl ON s.product_id = cl.product_id AND cl.valid = 1
        WHERE s.valid = 1
          AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
          {org_filter}
          {sub_id_filter}
          {secondary_filter}
          {survival_filter}
          AND (s.actual_raising_statement IS NULL OR s.actual_raising_statement != 5)
    """

    # 补行费率列置空（列名与 build_query_sql 的 main_fields 一致）
    if data_table == FEE_TABLE_PROGRESSIVE:
        null_fee_cols = (
            'NULL AS fee_date, NULL AS purchase_amount, '
            'NULL AS holding_period, NULL AS charge_rate, NULL AS source_type'
        )
    else:
        null_fee_cols = (
            'NULL AS fee_date, '
            'NULL AS sale_charge_rate, NULL AS custody_charge_rate, '
            'NULL AS fixed_management_rate, NULL AS subscription_charge_rate, '
            'NULL AS purchase_charge_rate, NULL AS redemption_charge_rate, '
            'NULL AS other_charge_rate, NULL AS other_charge_desc, '
            'NULL AS source_type'
        )
        if fee_type == FEE_TYPE_ADJUSTMENT and include_adjustment_compare:
            # 费率调整模式额外列（before/after/幅度），与 main_fields 对齐
            _before = (
                'NULL AS before_sales_fee, NULL AS before_custody_fee, '
                'NULL AS before_fixed_management_fee, NULL AS before_subscription_fee, '
                'NULL AS before_init_subscription_fee, NULL AS before_redemption_fee'
            )
            _after = (
                'NULL AS after_sales_fee, NULL AS after_custody_fee, '
                'NULL AS after_fixed_management_fee, NULL AS after_subscription_fee, '
                'NULL AS after_init_subscription_fee, NULL AS after_redemption_fee'
            )
            _amplitude = (
                'NULL AS sales_fee_amplitude, NULL AS custody_fee_amplitude, '
                'NULL AS fixed_management_fee_amplitude, NULL AS subscription_fee_amplitude, '
                'NULL AS init_subscription_fee_amplitude, NULL AS redemption_fee_amplitude'
            )
            null_fee_cols = f'{null_fee_cols}, {_before}, {_after}, {_amplitude}, NULL AS before_other_charge_desc, NULL AS after_other_charge_desc'

    # 基础信息列（与 build_query_sql 的 basic_fields 一致）
    basic_fields = """
            s.product_id, s.product_code, s.sale_code,
            s.sub_product_name, s.actual_start_date, s.actual_end_date,
            s.min_holding_period,
            s.actual_raising_statement,
            s.main_flag, s.is_initial, s.internal_rating,
            p.product_name, p.raising_type, p.is_multi_share,
            p.open_type, p.raising_currency,
            o.org_abbreviation, o.bank_classification,
            cl.investment_type, cl.lh_secondary_classification1
    """

    # 补行 SQL 模板（sub_id IN 由调用方分批填充）
    miss_sql_template = f"""
        SELECT s.sub_id, {null_fee_cols},
               {basic_fields}
        FROM lh_dc_wealth_sub_product s
        LEFT JOIN lh_dc_wealth_product p ON s.product_id = p.product_id AND p.valid = 1
        LEFT JOIN lh_dc_wealth_org o ON s.org_id = o.id AND o.valid = 1
        LEFT JOIN lh_cal_wealth_classification cl ON s.product_id = cl.product_id AND cl.valid = 1
        WHERE s.sub_id IN ({{ids}}) AND s.valid = 1
          AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
    """

    return scope_sql, miss_sql_template


def _filter_first_adjustments(df: pd.DataFrame, logger=None) -> pd.DataFrame:
    """过滤"调整前全部为空"的首次调整记录（v2.1.29 新增）

    业务背景：任务主题"产品费率调整前后对比查询"——核心是"费率调整情况"（费率变动监控）
    过滤规则：
      - 6 个"调整前"字段（销售/托管/固定管理/认购/申购/赎回）**全部为空**的记录 → 过滤
      - 6 个"调整前"字段中**任一非空**的记录 → 保留（有真实的费率变动）
    依据：底层逻辑文档 §5.5（v2.1.29 修复说明）

    Args:
        df: 已调用 rename_fields + apply_fixed_fee_chinese_transform 的 DataFrame
        logger: 日志对象

    Returns:
        过滤后的 DataFrame（首次调整已被移除）
    """
    if df is None or df.empty:
        return df

    # v2.1.29 修复：仅在"费率调整+合并"模式下过滤
    #   说明书费率 / 费率调整+分两行 模式下，不存在"调整前"列，不应过滤
    before_cols = [
        '调整前销售费（%）', '调整前托管费（%）', '调整前固定管理费（%）',
        '调整前认购费（%）', '调整前申购费（%）', '调整前赎回费（%）',
    ]
    # 检查这些列是否存在
    existing_cols = [c for c in before_cols if c in df.columns]
    if not existing_cols:
        return df

    before_count = len(df)

    # v2.1.29 修复：使用 | 与 & 组合判断
    #   保留条件：6 个"调整前"字段中**任一非空**（即至少有一次费率变动）
    #   过滤条件：6 个"调整前"字段**全部为空**（首次调整，无历史可对比）
    mask_all_none = df[existing_cols].isna().all(axis=1)
    # v2.2.0 修复（全主题审计，用户原则"所有导出保留产品行"）：
    #   无费率记录补行（费率日期为空）不属于"首次调整"，应保留——
    #   仅对"有费率日期"的记录执行首次调整过滤
    _fee_date_col = None
    for _c in ('调整日期', '费率日期', '统计日期'):
        if _c in df.columns:
            _fee_date_col = _c
            break
    if _fee_date_col is not None:
        mask_all_none = mask_all_none & df[_fee_date_col].notna()
    df_filtered = df[~mask_all_none].copy()

    after_count = len(df_filtered)
    filtered_count = before_count - after_count

    if logger and filtered_count > 0:
        logger.info(
            f'  v2.1.29 过滤首次调整（调整前全部为空）: {before_count} -> {after_count} '
            f'（去除 {filtered_count} 条首次调整）'
        )

    return df_filtered


def export_fixed_fee_info(
    fee_type: str = FEE_TYPE_DISCLOSURE,
    time_range: str = FEE_TIME_RANGE_POINT,
    target_date: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    product_dimension: str = FEE_DIM_SUB,
    display_mode: str = FEE_DISPLAY_MERGE_ONE_ROW,
    data_table: str = FEE_TABLE_COMMISSION,
    org_ids: Optional[List[int]] = None,
    non_interactive: bool = True,
    output_path: Optional[str] = None,
    logger=None,
    dedup_by_main_flag: bool = False,
    filter_first_adjustment: bool = False,  # v2.1.29 新增：是否过滤首次调整
    secondary_classifications: Optional[List[str]] = None,  # v2.1.30 新增：投资性质二级过滤
    target_sub_ids: Optional[List[str]] = None,  # v2.3.0 新增：子产品 ID 白名单
    include_adjustment_compare: bool = True,  # v2.3.0 新增：是否生成调整前后对比列
    task: Optional[Dict] = None,
    overview_config: Optional[Dict] = None,
) -> Dict:
    """固定费率信息导出主函数（v2.1.22）

    v2.1.22 新增：
      - dedup_by_main_flag: 子产品主标识去重开关
      - task: 任务字典（用于生成导出概览的用户原始需求模块）
      - overview_config: 概览配置（用于生成导出概览 sheet 和 MD 文档）

    v2.1.29 新增：
      - filter_first_adjustment: 是否过滤首次调整（调整前全部为空的记录）
        默认 False（保持向后兼容）
        任务 26 显式启用 True（依据用户确认"过滤调整前为空的数据"）

    v2.3.0 新增：
      - target_sub_ids: 子产品 ID 白名单（范围下沉，SQL 层过滤）。
        多主题任务"路径2（先限制后导出）"场景：基础信息主题先确定 sub_id 集合，
        固定费率按白名单精确下沉，避免全量加载后 Python 层过滤。
        白名单 9万+ 时自动分批执行（每批 500 个 sub_id，按 sub_id 分键保证
        LAG() OVER (PARTITION BY sub_id) 窗口计算正确）。

    Args:
        fee_type: 费率类型
        time_range: 时间范围
        target_date: 统计日期
        start_date: 起始日期
        end_date: 结束日期
        product_dimension: 产品维度
        display_mode: 展示方式（仅费率调整生效）
        data_table: 数据表
        org_ids: 机构 ID 列表
        non_interactive: 非交互模式
        output_path: 输出路径
        logger: 日志对象
        dedup_by_main_flag: v2.1.22 新增 - 是否按子产品主标识去重（默认 False）
        target_sub_ids: v2.3.0 新增 - 子产品 ID 白名单（SQL 层范围下沉）
        task: v2.1.22 新增 - 任务字典（用于生成导出概览）
        overview_config: v2.1.22 新增 - 概览配置字典（org_scope/issuer_types 等）

    Returns:
        dict: {
            'row_count': 总行数,
            'fee_type': 费率类型,
            'time_range': 时间范围,
            'product_dimension': 产品维度,
            'field_count': 字段数,
        }
    """
    # 2026-09-26：展示方式=仅实际执行费率（默认口径，FEE_DISPLAY_ACTUAL_ONLY）时，
    #   不生成"调整前/调整后"对比列（等价 include_adjustment_compare=False）。
    if display_mode == FEE_DISPLAY_ACTUAL_ONLY:
        include_adjustment_compare = False

    # v2.1.7：日期参数 None 时使用当前日期派生
    if target_date is None:
        target_date = datetime.now().strftime('%Y-%m-%d')
    if start_date is None:
        start_date = _get_month_start(target_date)
    if end_date is None:
        end_date = _get_month_end(target_date)

    if logger:
        logger.info(f'固定费率信息导出：费率类型={fee_type}, 时间范围={time_range}, 产品维度={product_dimension}')
        logger.info(f'  数据表: {data_table}')

    # 1. 数据库连接
    db = mm.CMyDb(dbname=DB_NAME)
    db.connect_db()

    try:
        # 2. 构建母产品维度映射 SQL（主数据 SQL 在步骤 4 按批次重建）
        # v2.1.30 新增：透传 secondary_classifications（投资性质二级过滤）
        _mvp_sql_pre = build_query_sql(
            fee_type=fee_type,
            time_range=time_range,
            target_date=target_date,
            start_date=start_date,
            end_date=end_date,
            product_dimension=product_dimension,
            data_table=data_table,
            org_ids=org_ids,
            secondary_classifications=secondary_classifications,
            include_adjustment_compare=include_adjustment_compare,
        )
        mvp_sql = _mvp_sql_pre[1]

        # 3. 母产品维度：先获取主子产品映射
        if product_dimension == FEE_DIM_PRODUCT and mvp_sql:
            r_mvp = db.read_data(mvp_sql)
            if r_mvp:
                df_mvp = pd.DataFrame(r_mvp)
                # 转换为 product_id → sub_id 映射
                sub_id_map = dict(zip(df_mvp['product_id'], df_mvp['sub_id']))
            else:
                sub_id_map = {}
        else:
            sub_id_map = {}

        # 4. 执行主查询
        # v2.3.0：支持 target_sub_ids 分批查询（白名单 9万+ 时不能一次 IN）
        #   分批键 = sub_id，保证同一 sub_id 的全部费率记录在同一批，
        #   LAG() OVER (PARTITION BY sub_id) 窗口计算不受分批影响。
        _sub_id_list = target_sub_ids or [None]  # None 表示不分批（一次全量）
        _chunk_dfs = []
        _sub_batch = 500
        for _i in range(0, len(_sub_id_list), _sub_batch):
            _chunk = _sub_id_list[_i:_i + _sub_batch]
            _chunk_sql, _ = build_query_sql(
                fee_type=fee_type,
                time_range=time_range,
                target_date=target_date,
                start_date=start_date,
                end_date=end_date,
                product_dimension=product_dimension,
                data_table=data_table,
                org_ids=org_ids,
                secondary_classifications=secondary_classifications,
                target_sub_ids=_chunk if target_sub_ids else None,
                include_adjustment_compare=include_adjustment_compare,
            )
            _r = db.read_data(_chunk_sql)
            if _r:
                _chunk_dfs.append(pd.DataFrame(_r))
            if logger and target_sub_ids and (_i + _sub_batch) % (5 * _sub_batch) == 0:
                logger.info(f'  [target_sub_ids] 已查询 {min(_i + _sub_batch, len(_sub_id_list))}/{len(_sub_id_list)} 个子产品')
        df = pd.concat(_chunk_dfs, ignore_index=True) if _chunk_dfs else pd.DataFrame()
        if logger:
            logger.info(f'  查询到 {len(df)} 条记录')

        # 4.5 v2.2.0 修复（全主题审计，用户原则"所有导出保留产品行"）：
        #   无费率记录产品保留基础信息行（费率字段置空）——以待查子产品集合为
        #   基准，与主查询已出现的 sub_id 取差集补行。
        try:
            # v2.3.0：target_sub_ids 时 scope 查询同样分批（白名单 9万+ 不能一次 IN）
            _scope_sub_ids = set()
            _scope_ids_list = target_sub_ids or [None]
            for _si in range(0, len(_scope_ids_list), _sub_batch):
                _scope_chunk = _scope_ids_list[_si:_si + _sub_batch]
                _scope_sql, _miss_sql_tpl = _build_missing_fee_sqls(
                    fee_type=fee_type,
                    time_range=time_range,
                    target_date=target_date,
                    start_date=start_date,
                    end_date=end_date,
                    data_table=data_table,
                    org_ids=org_ids,
                    secondary_classifications=secondary_classifications,
                    target_sub_ids=_scope_chunk if target_sub_ids else None,
                    include_adjustment_compare=include_adjustment_compare,
                )
                _scope_r = db.read_data(_scope_sql)
                if _scope_r:
                    _scope_sub_ids |= {str(x['sub_id']) for x in _scope_r}
            if _scope_sub_ids:
                _present_sub_ids = (
                    set(df['sub_id'].astype(str))
                    if not df.empty and 'sub_id' in df.columns else set()
                )
                _missing_ids = sorted(_scope_sub_ids - _present_sub_ids)
                # 母产品维度：仅补代表性子产品（与主查询 sub_id_map 一致）
                if product_dimension == FEE_DIM_PRODUCT and sub_id_map:
                    _mvp_ids = {str(v) for v in sub_id_map.values()}
                    _missing_ids = [sid for sid in _missing_ids if sid in _mvp_ids]
                if _missing_ids:
                    _miss_dfs = []
                    for _i in range(0, len(_missing_ids), BATCH_SIZE):
                        _chunk = _missing_ids[_i:_i + BATCH_SIZE]
                        _ids_str = ','.join([f"'{sid}'" for sid in _chunk])
                        _r2 = db.read_data(_miss_sql_tpl.format(ids=_ids_str))
                        if _r2:
                            _miss_dfs.append(pd.DataFrame(_r2))
                    if _miss_dfs:
                        _miss_df = pd.concat(_miss_dfs, ignore_index=True)
                        df = pd.concat([df, _miss_df], ignore_index=True)
                        if logger:
                            logger.info(
                                f'  §9.2 无费率记录产品保留基础信息行：{len(_miss_df)} 行'
                                f'（费率字段置空）'
                            )
        except Exception as _e:
            if logger:
                logger.warn(f'  §9.2 无费率记录保留失败（不影响主数据）: {_e}')

        if df.empty:
            return {
                'row_count': 0,
                'fee_type': fee_type,
                'time_range': time_range,
                'product_dimension': product_dimension,
                'field_count': 0,
            }

        # 5. 母产品维度：过滤 sub_id
        if product_dimension == FEE_DIM_PRODUCT and sub_id_map:
            df = df[df['sub_id'].isin(sub_id_map.values())]

        # 5.5 v2.1.27 新增 / v2.1.29 修正：过滤"募集失败"产品
        #   原因：用户要求"募集失败的产品也被导出来了"——这明显是错误的
        #   业务依据（对齐数据提取规范 §主题G + R048 检查规则）：
        #     - "募集失败"（tinyint=5）：产品募集失败，无费率变动，必须排除
        #   v2.1.29 修正：移除对"未成立"（tinyint=1）的过滤
        #     原因：用户从未要求过滤"未成立"产品；数据提取规范的存续状态规则
        #           和 R048 检查规则均只要求 actual_raising_statement != 5（募集失败），
        #           不涉及 tinyint=1（未成立）。v2.1.27 自行扩展过滤"未成立"超出用户要求。
        #     "未成立"（tinyint=1）：保留（与成立情况模块、R048 规则保持一致）
        #     "未找到成立公告"（tinyint=4）：保留（产品已成立但公告未找到）
        #     "有公告无数据"（tinyint=3）：保留（产品已成立但费率数据缺失）
        if 'actual_raising_statement' in df.columns:
            before_count = len(df)
            # 仅排除 tinyint=5（募集失败），与数据提取规范 §主题G、R048 保持一致
            excluded_values = {5}
            df = df[~df['actual_raising_statement'].isin(excluded_values)]
            after_count = len(df)
            if logger and before_count != after_count:
                logger.info(
                    f'  过滤募集失败产品: {before_count} -> {after_count} '
                    f'（去除 {before_count - after_count} 条）'
                )

        # 6. 字段重命名
        # v2.1.28 修复：传入 fee_type 和 display_mode 参数
        #   原因：费率调整 + merge_one_row 模式下 fee_date 应改名为"调整日期"
        #   依据：底层逻辑文档 §5.5 字段顺序
        df = rename_fields(df, data_table, fee_type=fee_type, display_mode=display_mode,
                           include_adjustment_compare=include_adjustment_compare)

        # 6.5 v2.1.23 修复：完整中文化转换（解决 R005/R008/R003 全部失败）
        #   旧版本只翻译发行机构类型 1 个字段，导致：
        #     - R008 失败：source_type 未翻译为「费率类型」
        #     - R005 失败：募集方式/风险等级/投资性质/开放类型/募集币种 等字典字段仍是数字
        #     - R003 失败：是否初始份额/是否多份额 仍是 0/1
        #   新版本调用 apply_fixed_fee_chinese_transform() 一次性完成
        df = apply_fixed_fee_chinese_transform(df, db=db, logger=logger)

        # 7. 费率合计（%）实时计算（v2.1.6 强制：不使用数据库字段）
        if fee_type == FEE_TYPE_DISCLOSURE or fee_type == FEE_TYPE_ADJUSTMENT:
            df = compute_fee_total(df, logger)

        # 7.4 v2.1.29 新增：过滤首次调整（调整前全部为空的记录）
        #   业务背景：任务主题"费率调整前后对比"——核心是"费率调整情况"（费率变动监控）
        #   过滤规则：6 个"调整前"字段全部为空的记录（首次调整，无历史可对比）
        #   依据：底层逻辑文档 §5.5 v2.1.29 修复说明
        #   v2.3.0：include_adjustment_compare=False 时无"调整前"列，该过滤自然失效
        if (filter_first_adjustment and fee_type == FEE_TYPE_ADJUSTMENT
                and display_mode == FEE_DISPLAY_MERGE_ONE_ROW and include_adjustment_compare):
            df = _filter_first_adjustments(df, logger)

        # 7.5 v2.1.22 新增：子产品主标识去重（防重复机制）
        # v2.1.26 修复：基于"原始 0/1 数值"或"中文化后的 是/否"做主份额判断
        #   关键 bug：v2.1.23 中文化后"是/否"按 Unicode 排序"否">"是"，
        #   直接 ascending=False 会让"否"排在前导致主份额被错误删除
        #   解决：用"是"/1 标记的"is_main"辅助列做排序，再删除该列
        # v2.1.28 修复：去重键增加"调整日期"（merge_one_row 模式）/"费率日期"（其他模式）
        #   原因：v2.1.28 实现"调整前/后合并"后，同 sub_id 会有多个费率调整时间点
        #   之前按 (登记编码, 销售代码) 去重会错误地把多个时间点合并为 1 条
        #   正确：每个 (登记编码, 销售代码, 费率日期) 组合保留 1 条
        if dedup_by_main_flag and '子产品主标识' in df.columns:
            before_count = len(df)
            # 检查去重键是否存在
            dedup_keys = []
            if '登记编码' in df.columns:
                dedup_keys.append('登记编码')
            if '发行机构销售代码' in df.columns:
                dedup_keys.append('发行机构销售代码')
            # v2.1.28 新增：增加"费率日期"作为去重键（v2.1.26.1 修复）
            #   场景：merge_one_row 模式下"调整日期"列与 fee_date 同源
            #   目的：保留每个费率调整时间点
            if '调整日期' in df.columns:
                dedup_keys.append('调整日期')
            elif '费率日期' in df.columns:
                dedup_keys.append('费率日期')
            elif '统计日期' in df.columns:
                dedup_keys.append('统计日期')

            if dedup_keys:
                # v2.1.26 修复：把 NaN/None/'' 统一为"无销售代码"标识
                #   原 bug：数据库中同一产品的子产品 sale_code 可能是 NULL 或 ''，
                #   导致 drop_duplicates 把它们视为不同组
                if '发行机构销售代码' in df.columns:
                    df['__sale_code_normalized__'] = df['发行机构销售代码'].fillna('').astype(str).str.strip()
                    df['__sale_code_normalized__'] = df['__sale_code_normalized__'].replace('', '__NO_SALE_CODE__')
                    # 用规范化列做去重（暂存到 df 末尾，最后删除）
                    actual_dedup_keys = ['登记编码', '__sale_code_normalized__']
                else:
                    actual_dedup_keys = ['登记编码']
                # v2.1.28 新增：把"调整日期/费率日期/统计日期"加入去重键
                for k in ['调整日期', '费率日期', '统计日期']:
                    if k in df.columns:
                        actual_dedup_keys.append(k)

                # v2.1.26 修复：构建"主份额标志"列（int 1=主份额 / 0=非主份额）
                #   兼容 0/1 数值 和 "是/否" 中文化两种形态
                if pd.api.types.is_numeric_dtype(df['子产品主标识']):
                    main_flag_int = df['子产品主标识']
                else:
                    main_flag_int = df['子产品主标识'].map({'是': 1, '否': 0}).fillna(0).astype(int)

                # 临时加列用于排序（不动 df 原始列）
                sort_key_col = '__main_flag_int__'
                df[sort_key_col] = main_flag_int

                # 按 main_flag_int DESC 排序，确保主份额=1 排在前面
                df = df.sort_values(
                    by=actual_dedup_keys + [sort_key_col],
                    ascending=[True] * len(actual_dedup_keys) + [False],
                )
                df = df.drop_duplicates(subset=actual_dedup_keys, keep='first')
                # 删除临时列
                df = df.drop(columns=[sort_key_col] +
                             (['__sale_code_normalized__']
                              if '__sale_code_normalized__' in df.columns else []))
                after_count = len(df)
                if logger:
                    logger.info(
                        f'  子产品主标识去重: {before_count} -> {after_count} '
                        f'(去除 {before_count - after_count} 条重复)'
                    )
                # 数据校验：去重后每个产品仅保留 1 条记录
                dup_check = df.duplicated(subset=['登记编码'], keep=False).sum()
                if dup_check > 0 and logger:
                    logger.warn(
                        f'  子产品主标识去重校验告警: 仍存在 {dup_check} 条重复记录'
                    )

        # 8. 字段顺序
        field_order = get_field_order(fee_type, display_mode, include_adjustment_compare=include_adjustment_compare)
        existing = [c for c in field_order if c in df.columns]
        extras = [c for c in df.columns if c not in existing]
        df = df[existing + extras]

        # 8.5 可选派生字段（规范 40.9）：按用户确认追加打包价三列
        #   仅当用户主动确认「是否导出打包价」=是（source='user'）时追加；
        #   未确认/否/batch 均不追加（向后兼容）。
        packing_price_added = False
        if ppu.is_packing_price_export_requested():
            ppu.require_packing_price_export(True)
            df = ppu.enrich_packing_price(
                df, db, sub_id_col='子产品ID',
                as_of_date=target_date if time_range == FEE_TIME_RANGE_POINT else None,
                fee_type=('disclosure' if fee_type == FEE_TYPE_DISCLOSURE else 'adjustment'),
                use_log=logger,
            )
            packing_price_added = True
            if logger:
                logger.info('  已按用户确认追加打包价（下限/中枢/上限）')

        # v2.1.22：初始化概览路径（避免未定义引用）
        overview_md_path = None

        # 9. 保存（可选）
        if output_path:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            # v2.1.22 重构：先以 pandas ExcelWriter 高性能写入主数据 sheet，
            #   再用 openpyxl 加载后插入「导出概览」sheet。
            #   比逐单元格 openpyxl 写入快 10-100 倍（针对 9 万行 ×32 列）
            sheet_name = MAIN_DATA_SHEET_NAME
            try:
                with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                    df.to_excel(writer, sheet_name=sheet_name, index=False)
            except Exception as e:
                if logger:
                    logger.error(f'主数据 sheet 写入失败: {e}')
                raise

            # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
            # 先插一次，保证即使后续概览生成失败，文件也带声明页；
            # 概览成功后会在最终保存前重新置顶（见下方 add_disclaimer_sheet）
            try:
                from disclaimer_sheet import add_disclaimer_sheet
                from openpyxl import load_workbook as _load_wb_disclaimer
                _wb_disclaimer = _load_wb_disclaimer(output_path)
                try:
                    add_disclaimer_sheet(_wb_disclaimer)
                    _wb_disclaimer.save(output_path)
                finally:
                    _wb_disclaimer.close()
            except Exception:
                pass

            # v2.1.22 新增：生成导出概览 sheet 和 MD 文档
            try:
                from openpyxl import load_workbook
                from export_overview import generate_and_save_overview

                # 加载已写入主数据的 Excel
                wb = load_workbook(output_path)
                # 构建概览配置
                config = {
                    'product_dimension': product_dimension,
                    'target_date': target_date,
                    'survival_type': 'point' if time_range == FEE_TIME_RANGE_POINT else 'range',
                    'date_method': 'exact_date',
                }
                if overview_config:
                    config.update(overview_config)
                # 生成概览（在第一个位置插入"导出概览" sheet，并写 MD 文档）
                _overview, overview_md_path = generate_and_save_overview(
                    config=config,
                    df_summary=df,
                    output_path=output_path,
                    wb=wb,
                    task=task,
                )
                # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
                # 概览 sheet 会插到第 0 位，需将声明页重新置顶后再保存
                from disclaimer_sheet import add_disclaimer_sheet
                add_disclaimer_sheet(wb)
                wb.save(output_path)
                if logger and overview_md_path:
                    logger.info(f'  已生成导出概览: {overview_md_path}')
            except Exception as e:
                if logger:
                    logger.warn(f'  导出概览生成失败（不影响主数据）: {e}')
                overview_md_path = None

            if logger:
                logger.info(f'  已保存: {output_path}')

        return {
            'row_count': len(df),
            'fee_type': fee_type,
            'time_range': time_range,
            'product_dimension': product_dimension,
            'display_mode': display_mode,
            'data_table': data_table,
            'field_count': len(df.columns),
            'target_date': target_date,
            'start_date': start_date,
            'end_date': end_date,
            'overview_md_path': overview_md_path if output_path else None,
            'include_packing_price': packing_price_added,
        }
    finally:
        try:
            db.condb.close()
        except Exception:
            pass


# ============================================================
# CLI 入口
# ============================================================

def main():
    """命令行入口"""
    import argparse
    import my_log

    parser = argparse.ArgumentParser(description='固定费率信息导出 v2.1.22')
    # v2.1.22：默认费率类型改为 adjustment（费率调整）
    parser.add_argument('--fee-type', choices=['disclosure', 'adjustment'],
                        default='adjustment')
    parser.add_argument('--time-range', choices=['point', 'interval'],
                        default='point')
    # v2.1.7：不硬编码日期，None 表示使用当前日期
    parser.add_argument('--target-date', default=None)
    parser.add_argument('--start-date', default=None)
    parser.add_argument('--end-date', default=None)
    parser.add_argument('--product-dimension', choices=['sub', 'product'],
                        default='sub')
    parser.add_argument('--display-mode', choices=['merge_one_row', 'two_row'],
                        default='merge_one_row')
    parser.add_argument('--data-table', default='lh_dc_wealth_commision_charge')
    parser.add_argument('--non-interactive', action='store_true', default=True)
    # v2.1.22 新增：子产品主标识去重开关
    parser.add_argument('--dedup-by-main-flag', action='store_true', default=False,
                        help='按子产品主标识去重（每个产品仅保留主份额记录）')

    args = parser.parse_args()
    logger = my_log.MyLogger(name=f'fixed_fee_v2_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    print('=' * 70)
    print('固定费率信息导出 v2.1.22')
    print('=' * 70)
    print(f'费率类型: {args.fee_type}')
    print(f'时间范围: {args.time_range}')
    print(f'产品维度: {args.product_dimension}')
    print(f'数据表: {args.data_table}')
    print(f'主标识去重: {args.dedup_by_main_flag}')

    result = export_fixed_fee_info(
        fee_type=args.fee_type,
        time_range=args.time_range,
        target_date=args.target_date,
        start_date=args.start_date,
        end_date=args.end_date,
        product_dimension=args.product_dimension,
        display_mode=args.display_mode,
        data_table=args.data_table,
        non_interactive=args.non_interactive,
        logger=logger,
        dedup_by_main_flag=args.dedup_by_main_flag,
    )

    print()
    print('=' * 70)
    print('导出完成')
    print('=' * 70)
    print(f'  总行数: {result["row_count"]}')
    print(f'  字段数: {result["field_count"]}')

    return result


if __name__ == '__main__':
    main()
