#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_floating_fee_info - 浮动费率信息导出模块

版本: v1.0.0
创建日期: 2026-09-23

主题定位：浮动费率（浮动管理费率 / 超额业绩报酬）
  该主题专门介绍浮动费率内容，数据源为 lh_dc_wealth_floating_commision_charge
  （产品浮动管理费率表，即理财产品的超额业绩报酬）。

【口径统一（与固定费率信息主题一致）】
  - "费率调整（费率变更）"：本质指**从对应日期之后实际执行的费率**，并不完全是"调整"的概念；
  - "说明书费率"：指**当前最新说明书展示的费率信息**。
  数据表字段 floating_commision_source 取值：1=产品说明书、2=费率变更（费率调整）。

【默认字段口径（重要）】
  - 除非用户特别指定，否则**不予导出**以下 3 个字段：
      rate_max（费率上限（%））、
      after_collection_yield_min（收取后收益率下限）、
      after_collection_yield_remarks（收取后收益率备注）。
  - 是否导出这 3 个字段由确认项「是否导出浮动费率可选字段」决定，默认=否；
    仅当用户主动确认=是（source='user'）时才追加（门禁 require_floating_fee_optional_export）。

数据源：
  - lh_dc_wealth_floating_commision_charge（产品浮动管理费率表）
  - lh_dc_wealth_sub_product（子产品基本信息）
  - lh_dc_wealth_product（母产品基本信息）
  - lh_dc_wealth_org（机构信息）

使用方式：
    from export_floating_fee_info import export_floating_fee_info
    result = export_floating_fee_info(
        fee_type='disclosure',
        time_range='point',
        target_date='2026-09-23',
        product_dimension='sub',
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

from year_table_lookback import (
    get_month_start as _get_month_start,
    get_month_end as _get_month_end,
)

from export_confirmation import (
    confirm_floating_fee_type,
    confirm_floating_fee_time_range,
    confirm_floating_fee_product_dimension,
    confirm_floating_fee_adjustment_display,
    confirm_floating_fee_optional_fields,
    calc_adjustment_value,
    get_floating_fee_default_config,
    FEE_TYPE_DISCLOSURE,
    FEE_TYPE_ADJUSTMENT,
    FEE_TIME_RANGE_POINT,
    FEE_TIME_RANGE_INTERVAL,
    FEE_DIM_SUB,
    FEE_DIM_PRODUCT,
    FEE_DISPLAY_MERGE_ONE_ROW,
    FEE_DISPLAY_TWO_ROW,
    FEE_DISPLAY_ACTUAL_ONLY,
    FLOATING_FEE_TABLE,
    FLOATING_FEE_OPTIONAL_CN_FIELDS,
    CONFIRM_ITEM_FLOATING_FEE_OPTIONAL,
)

__version__ = '1.0.0'


# ============================================================
# 配置常量
# ============================================================

DB_NAME = 'lh_dc_wealth_investment'
BATCH_SIZE = 500

# 基础信息字段（21 个默认字段，与固定费率/基础产品信息主题口径一致）
BASIC_INFO_FIELDS = [
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额',
    '子产品主标识',
]

# 默认导出的浮动费率字段（不含可选 3 列）
FLOATING_DEFAULT_FEE_FIELDS = [
    '计费基础', '计费基础备注', '计算方式', '比例（%）',
]

# 可选字段（默认不导出，须用户确认）
FLOATING_OPTIONAL_FEE_FIELDS = list(FLOATING_FEE_OPTIONAL_CN_FIELDS)

# 浮动费率来源列（floating_commision_source，本地映射 1=说明书费率 / 2=费率调整）
FLOATING_SOURCE_CN = '浮动费率来源'

# 浮动费率日期列（floating_charge_date；列名固定，不随模式改名，对齐唯一键/排序口径）
FLOATING_DATE_CN = '浮动费率日期'

# 浮动费率序号列（serial_number -> 浮动费率序号；用户 2026-09-24 确认改名，整数展示）
FLOATING_SERIAL_CN = '浮动费率序号'

# 同步导出产品级业绩比较基准（可选，默认不导出；用户 2026-09-24 新增确认项）
FLOATING_BENCHMARK_CN_COLS = [
    '业绩比较基准下限（%）',
    '业绩比较基准中枢（%）',
    '业绩比较基准上限（%）',
]
# 三档 canonical 库字段（lh_dc_wealth_benchmark_summary）
FLOATING_BENCHMARK_CANONICAL = {
    '业绩比较基准下限（%）': 'benchmark_min',
    '业绩比较基准中枢（%）': 'benchmark_middle',
    '业绩比较基准上限（%）': 'benchmark_max',
}
CONFIRM_ITEM_FLOATING_FEE_BENCHMARK = '是否同步导出产品级业绩比较基准'

# 调整前后对比 - 数值字段组（调整前X / 调整后X / X调整幅度）
FLOATING_NUMERIC_COMPARE = [
    # (库字段, 中文名, 带单位中文列名)
    ('proportion', '比例', '比例（%）'),
]
# 调整前后对比 - 文本（非数值）字段组（调整前X / 调整后X；无论是否变化都展示）
FLOATING_TEXT_COMPARE = [
    ('billing_basis', '计费基础'),
    ('billing_basis_remarks', '计费基础备注'),
    ('calculation_method', '计算方式'),
]
# 可选数值字段组（默认不导出）
FLOATING_OPTIONAL_NUMERIC_COMPARE = [
    ('rate_max', '费率上限', '费率上限（%）'),
]
# 可选文本字段组（默认不导出）
FLOATING_OPTIONAL_TEXT_COMPARE = [
    ('after_collection_yield_min', '收取后收益率下限'),
    ('after_collection_yield_remarks', '收取后收益率备注'),
]


# ============================================================
# 可选字段导出门禁（默认不导出）
# ============================================================

def parse_floating_fee_optional_export(label) -> Optional[bool]:
    """解析『是否导出浮动费率可选字段』确认项取值 → bool（无法识别返回 None）。"""
    text = str(label or '').strip()
    if not text:
        return None
    if '否' in text or '不导出' in text or '不追加' in text:
        return False
    if '是' in text or '导出' in text or '追加' in text:
        return True
    return None


def get_floating_fee_optional_choice() -> Optional[bool]:
    """读取『是否导出浮动费率可选字段』的**用户主动确认**取值。

    仅认 source='user'；未确认 / batch / default / programmatic → None（默认不导出）。
    """
    try:
        from confirmation_status import get_records, is_item_active_confirmed
    except ImportError:
        return None
    if not is_item_active_confirmed(CONFIRM_ITEM_FLOATING_FEE_OPTIONAL):
        return None
    rec = get_records().get(CONFIRM_ITEM_FLOATING_FEE_OPTIONAL)
    return parse_floating_fee_optional_export(getattr(rec, 'value', ''))


def is_floating_fee_optional_requested() -> bool:
    """用户是否已主动确认「导出浮动费率可选字段=是」；其余一律 False（默认不导出）。"""
    return get_floating_fee_optional_choice() is True


def require_floating_fee_optional_export(requested: bool) -> bool:
    """可选字段追加门禁：核验用户确认与实现一致。

    - requested=True：要求确认项「是否导出浮动费率可选字段」已由用户**主动确认=是**
      （AskUserQuestion + user_confirmation_context 内注册 source='user'）；
      未确认 / 确认为否 → RuntimeError 阻断。
    - requested=False：不追加，不做要求（向后兼容，默认行为）。
    """
    if not requested:
        return False
    try:
        from confirmation_status import get_records, is_item_active_confirmed
    except ImportError:
        return True
    if not is_item_active_confirmed(CONFIRM_ITEM_FLOATING_FEE_OPTIONAL):
        raise RuntimeError(
            f'浮动费率可选字段门禁拦截：追加可选字段前必须由用户通过 AskUserQuestion '
            f'确认「{CONFIRM_ITEM_FLOATING_FEE_OPTIONAL}」，并在 user_confirmation_context 内以 '
            f'source="user" 注册（register_active_user_confirmed）。'
        )
    rec = get_records().get(CONFIRM_ITEM_FLOATING_FEE_OPTIONAL)
    confirmed = parse_floating_fee_optional_export(getattr(rec, 'value', ''))
    if confirmed is not True:
        raise RuntimeError(
            f'浮动费率可选字段门禁拦截：用户确认「{CONFIRM_ITEM_FLOATING_FEE_OPTIONAL}」为否/无法识别，'
            f'不应追加可选字段列（实现 requested=True 与确认不一致）。'
        )
    return True


# ============================================================
# 同步导出产品级业绩比较基准门禁（可选，默认不导出）
# ============================================================
# 用户 2026-09-24 确认新增：导出浮动费率时可选同步导出产品级业绩比较基准
#   （下限/中枢/上限 三档，按 sub_id 时点生效基准从 lh_dc_wealth_benchmark_summary 补全）。
# 仅当用户**主动确认=是**（source='user'）时追加；未确认/否/batch 预置 → 不追加。

def parse_floating_fee_benchmark_export(label) -> Optional[bool]:
    """解析『是否同步导出产品级业绩比较基准』确认项取值 → bool（无法识别返回 None）。"""
    text = str(label or '').strip()
    if not text:
        return None
    if '否' in text or '不导出' in text or '不追加' in text:
        return False
    if '是' in text or '导出' in text or '追加' in text:
        return True
    return None


def get_floating_fee_benchmark_choice() -> Optional[bool]:
    """读取『是否同步导出产品级业绩比较基准』的**用户主动确认**取值。

    仅认 source='user'；未确认 / batch / default / programmatic → None（默认不导出）。
    """
    try:
        from confirmation_status import get_records, is_item_active_confirmed
    except ImportError:
        return None
    if not is_item_active_confirmed(CONFIRM_ITEM_FLOATING_FEE_BENCHMARK):
        return None
    rec = get_records().get(CONFIRM_ITEM_FLOATING_FEE_BENCHMARK)
    return parse_floating_fee_benchmark_export(getattr(rec, 'value', ''))


def is_floating_fee_benchmark_requested() -> bool:
    """用户是否已主动确认「同步导出产品级业绩比较基准=是」；其余一律 False。"""
    return get_floating_fee_benchmark_choice() is True


def require_floating_fee_benchmark_export(requested: bool) -> bool:
    """业绩比较基准同步导出门禁：核验用户确认与实现一致。

    - requested=True：要求确认项已由用户**主动确认=是**；未确认 / 确认为否 → RuntimeError 阻断。
    - requested=False：不追加，不做要求（向后兼容，默认行为）。
    """
    if not requested:
        return False
    try:
        from confirmation_status import get_records, is_item_active_confirmed
    except ImportError:
        return True
    if not is_item_active_confirmed(CONFIRM_ITEM_FLOATING_FEE_BENCHMARK):
        raise RuntimeError(
            f'业绩比较基准同步导出门禁拦截：追加基准列前必须由用户通过 AskUserQuestion '
            f'确认「{CONFIRM_ITEM_FLOATING_FEE_BENCHMARK}」，并在 user_confirmation_context 内以 '
            f'source="user" 注册（register_active_user_confirmed）。'
        )
    rec = get_records().get(CONFIRM_ITEM_FLOATING_FEE_BENCHMARK)
    confirmed = parse_floating_fee_benchmark_export(getattr(rec, 'value', ''))
    if confirmed is not True:
        raise RuntimeError(
            f'业绩比较基准同步导出门禁拦截：用户确认「{CONFIRM_ITEM_FLOATING_FEE_BENCHMARK}」为否/无法识别，'
            f'不应追加业绩比较基准列（实现 requested=True 与确认不一致）。'
        )
    return True


def enrich_benchmark_bounds(df, db, as_of_date=None, logger=None):
    """按 sub_id 时点生效口径为 df 追加产品级业绩比较基准三档列。

    列名：业绩比较基准下限（%）/中枢（%）/上限（%）（取自 lh_dc_wealth_benchmark_summary）。
    复用共享入口 packing_price_utils.load_benchmark_bounds_by_sub_id（K4 唯一化口径）。
    """
    if df is None or df.empty or '子产品ID' not in df.columns:
        return df
    from packing_price_utils import load_benchmark_bounds_by_sub_id
    sub_ids = sorted(set(df['子产品ID'].astype(str).tolist()))
    wanted = list(FLOATING_BENCHMARK_CANONICAL.values())
    bench = load_benchmark_bounds_by_sub_id(db, sub_ids, as_of_date, wanted=wanted, use_log=logger)
    if bench is None or bench.empty:
        for cn in FLOATING_BENCHMARK_CN_COLS:
            df[cn] = None
        return df
    bench = bench.drop_duplicates(subset=['sub_id'])
    bmap = bench.set_index(bench['sub_id'].astype(str))
    for cn, canon in FLOATING_BENCHMARK_CANONICAL.items():
        df[cn] = (df['子产品ID'].astype(str).map(bmap[canon])
                  if canon in bmap.columns else None)
    if logger:
        logger.info(f'  已同步产品级业绩比较基准三档（下限/中枢/上限）：命中 {len(bench)} 个 sub_id')
    return df


# ============================================================
# SQL 构建
# ============================================================
def build_query_sql(
    fee_type='disclosure',
    time_range='point',
    target_date='2026-09-23',
    start_date='2026-09-01',
    end_date='2026-09-30',
    product_dimension='sub',
    data_table=FLOATING_FEE_TABLE,
    org_ids=None,
    secondary_classifications=None,
    target_sub_ids=None,
    include_optional_fields=False,
    include_adjustment_compare=True,
):
    """构建浮动费率信息查询 SQL。

    费率类型来源：floating_commision_source（1=产品说明书 / 2=费率变更）。
    时间字段：floating_charge_date。

    Returns:
        tuple: (主数据 SQL, 子产品匹配 SQL)
    """
    # floating_commision_source 映射（与固定费率 source_type 语义一致）
    source_type = 1 if fee_type == FEE_TYPE_DISCLOSURE else 2

    # 主表字段（浮动管理费率表）
    main_fields = """
        f.sub_id, f.serial_number, f.floating_charge_date,
        f.billing_basis, f.billing_basis_remarks, f.calculation_method,
        f.proportion, f.rate_max,
        f.after_collection_yield_min, f.after_collection_yield_remarks,
        f.floating_commision_source
    """

    # 费率调整 + 调整前后对比：使用 LAG() 取同 sub_id 的前一条浮动费率记录
    #   数值字段：比例（%）；可选数值字段：费率上限（%）（仅用户确认导出可选字段时生成）
    #   文本（非数值）字段：计费基础、计费基础备注、计算方式（无论是否变化都展示调整前/调整后）
    #   可选文本字段：收取后收益率下限、收取后收益率备注（仅用户确认导出可选字段时生成）
    if fee_type == FEE_TYPE_ADJUSTMENT and include_adjustment_compare:
        _win = "PARTITION BY f.sub_id ORDER BY f.floating_charge_date, f.serial_number"
        _extra = f"""
            , LAG(f.proportion) OVER ({_win}) AS before_proportion
            , f.proportion AS after_proportion
            , f.proportion - LAG(f.proportion) OVER ({_win}) AS proportion_amplitude
            , LAG(f.billing_basis) OVER ({_win}) AS before_billing_basis
            , f.billing_basis AS after_billing_basis
            , LAG(f.billing_basis_remarks) OVER ({_win}) AS before_billing_basis_remarks
            , f.billing_basis_remarks AS after_billing_basis_remarks
            , LAG(f.calculation_method) OVER ({_win}) AS before_calculation_method
            , f.calculation_method AS after_calculation_method
        """
        if include_optional_fields:
            _extra += f"""
            , LAG(f.rate_max) OVER ({_win}) AS before_rate_max
            , f.rate_max AS after_rate_max
            , f.rate_max - LAG(f.rate_max) OVER ({_win}) AS rate_max_amplitude
            , LAG(f.after_collection_yield_min) OVER ({_win}) AS before_after_collection_yield_min
            , f.after_collection_yield_min AS after_after_collection_yield_min
            , LAG(f.after_collection_yield_remarks) OVER ({_win}) AS before_after_collection_yield_remarks
            , f.after_collection_yield_remarks AS after_after_collection_yield_remarks
            """
        main_fields = main_fields.rstrip().rstrip(',') + _extra

    # 基础信息字段 + JOIN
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
    basic_joins = """
        LEFT JOIN lh_dc_wealth_product p ON s.product_id = p.product_id AND p.valid = 1
        LEFT JOIN lh_dc_wealth_org o ON s.org_id = o.id AND o.valid = 1
        LEFT JOIN lh_cal_wealth_classification cl ON s.product_id = cl.product_id AND cl.valid = 1
    """

    # 日期过滤
    if time_range == FEE_TIME_RANGE_POINT:
        date_filter = f"AND f.floating_charge_date <= '{target_date}'"
    else:
        date_filter = f"AND f.floating_charge_date >= '{start_date}' AND f.floating_charge_date <= '{end_date}'"

    # 机构过滤
    org_filter = ''
    if org_ids:
        org_ids_str = ','.join([str(o) for o in org_ids])
        org_filter = f'AND s.org_id IN ({org_ids_str})'

    # 子产品 ID 白名单（范围下沉）
    sub_id_filter = ''
    sub_id_filter_f = ''
    if target_sub_ids:
        _ids_str = ','.join([f"'{sid}'" for sid in target_sub_ids])
        sub_id_filter = f'AND s.sub_id IN ({_ids_str})'
        sub_id_filter_f = f'AND sub_id IN ({_ids_str})'

    # 投资性质二级过滤
    secondary_filter = ''
    if secondary_classifications:
        sec_list_str = "', '".join([str(s).replace("'", "''") for s in secondary_classifications])
        secondary_filter = f"AND cl.lh_secondary_classification1 IN ('{sec_list_str}')"

    # 存续筛选（仅时点导出；结束日期严格大于统计日，与规范 20 / R015 一致）
    survival_filter = ''
    if time_range == FEE_TIME_RANGE_POINT and target_date:
        survival_filter = (
            f"AND s.actual_start_date <= '{target_date}' "
            f"AND (s.actual_end_date IS NULL OR s.actual_end_date > '{target_date}')"
        )

    if time_range == FEE_TIME_RANGE_POINT:
        if source_type == 1:
            # 说明书费率：floating_charge_date 可能为空，不按日期筛选
            sql = f"""
            SELECT
                {main_fields},
                {basic_fields}
            FROM {data_table} f
            INNER JOIN lh_dc_wealth_sub_product s ON f.sub_id = s.sub_id AND s.valid = 1
            {basic_joins}
            WHERE f.valid = 1
              AND f.floating_commision_source = {source_type}
              {org_filter}
              {sub_id_filter}
              {secondary_filter}
              {survival_filter}
            ORDER BY s.product_code ASC, s.sale_code ASC, f.floating_charge_date ASC, f.serial_number ASC, f.floating_commision_source ASC
            """
        else:
            # 费率调整：按 floating_charge_date <= 统计日取最大记录
            sql = f"""
            SELECT
                {main_fields},
                {basic_fields}
            FROM {data_table} f
            INNER JOIN lh_dc_wealth_sub_product s ON f.sub_id = s.sub_id AND s.valid = 1
            {basic_joins}
            INNER JOIN (
                SELECT sub_id, MAX(floating_charge_date) AS max_floating_date
                FROM {data_table}
                WHERE valid = 1
                  AND floating_commision_source = {source_type}
                  AND floating_charge_date <= '{target_date}'
                  {sub_id_filter_f}
                GROUP BY sub_id
            ) t ON f.sub_id = t.sub_id AND f.floating_charge_date = t.max_floating_date
            WHERE f.valid = 1
              AND f.floating_commision_source = {source_type}
              {org_filter}
              {sub_id_filter}
              {secondary_filter}
              {survival_filter}
            ORDER BY s.product_code ASC, s.sale_code ASC, f.floating_charge_date ASC, f.serial_number ASC, f.floating_commision_source ASC
            """
    else:
        # 区间导出：全部记录
        sql = f"""
        SELECT
            {main_fields},
            {basic_fields}
        FROM {data_table} f
        INNER JOIN lh_dc_wealth_sub_product s ON f.sub_id = s.sub_id AND s.valid = 1
        {basic_joins}
        WHERE f.valid = 1
          AND f.floating_commision_source = {source_type}
          {date_filter}
          {org_filter}
          {sub_id_filter}
          {secondary_filter}
        ORDER BY s.product_code ASC, s.sale_code ASC, f.floating_charge_date ASC, f.serial_number ASC, f.floating_commision_source ASC
        """

    # 母产品维度匹配：取主子产品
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


def _build_missing_fee_sqls(
    fee_type='disclosure',
    time_range='point',
    target_date=None,
    start_date=None,
    end_date=None,
    data_table=FLOATING_FEE_TABLE,
    org_ids=None,
    secondary_classifications=None,
    target_sub_ids=None,
    include_optional_fields=False,
    include_adjustment_compare=True,
):
    """构建浮动费率"无费率记录产品补行"所需 SQL（保留产品行原则）。

    返回：
        tuple: (待查子产品集合 SQL, 补行 SQL 模板)
    """
    org_filter = ''
    if org_ids:
        org_ids_str = ','.join([str(o) for o in org_ids])
        org_filter = f'AND s.org_id IN ({org_ids_str})'

    sub_id_filter = ''
    if target_sub_ids:
        _ids_str = ','.join([f"'{sid}'" for sid in target_sub_ids])
        sub_id_filter = f'AND s.sub_id IN ({_ids_str})'

    secondary_filter = ''
    if secondary_classifications:
        sec_list_str = "', '".join([str(s).replace("'", "''") for s in secondary_classifications])
        secondary_filter = f"AND cl.lh_secondary_classification1 IN ('{sec_list_str}')"

    survival_filter = ''
    if time_range == FEE_TIME_RANGE_POINT and target_date:
        survival_filter = (
            f"AND s.actual_start_date <= '{target_date}' "
            f"AND (s.actual_end_date IS NULL OR s.actual_end_date > '{target_date}')"
        )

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

    null_fee_cols = (
        'NULL AS serial_number, NULL AS floating_charge_date, '
        'NULL AS billing_basis, NULL AS billing_basis_remarks, NULL AS calculation_method, '
        'NULL AS proportion, NULL AS rate_max, '
        'NULL AS after_collection_yield_min, NULL AS after_collection_yield_remarks, '
        'NULL AS floating_commision_source'
    )
    if fee_type == FEE_TYPE_ADJUSTMENT and include_adjustment_compare:
        null_fee_cols = (
            f'{null_fee_cols}, '
            'NULL AS before_proportion, NULL AS after_proportion, NULL AS proportion_amplitude, '
            'NULL AS before_billing_basis, NULL AS after_billing_basis, '
            'NULL AS before_billing_basis_remarks, NULL AS after_billing_basis_remarks, '
            'NULL AS before_calculation_method, NULL AS after_calculation_method'
        )
        if include_optional_fields:
            null_fee_cols = (
                f'{null_fee_cols}, '
                'NULL AS before_rate_max, NULL AS after_rate_max, NULL AS rate_max_amplitude, '
                'NULL AS before_after_collection_yield_min, NULL AS after_after_collection_yield_min, '
                'NULL AS before_after_collection_yield_remarks, NULL AS after_after_collection_yield_remarks'
            )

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


# ============================================================
# 字段重命名 / 中文化
# ============================================================

def rename_fields(df, data_table=FLOATING_FEE_TABLE, fee_type='disclosure',
                  display_mode='merge_one_row', include_adjustment_compare=True):
    """字段重命名（数据库字段 → 中文标签）。"""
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
        'actual_raising_statement': '实际募集情况说明',
        'serial_number': '浮动费率序号',
        'floating_charge_date': '浮动费率日期',
        'billing_basis': '计费基础',
        'billing_basis_remarks': '计费基础备注',
        'calculation_method': '计算方式',
        'proportion': '比例（%）',
        'rate_max': '费率上限（%）',
        'after_collection_yield_min': '收取后收益率下限',
        'after_collection_yield_remarks': '收取后收益率备注',
        'floating_commision_source': '浮动费率来源',
        # 调整前后对比（数值：调整前/调整后/调整幅度）
        'before_proportion': '调整前比例（%）',
        'after_proportion': '调整后比例（%）',
        'proportion_amplitude': '比例调整幅度',
        'before_rate_max': '调整前费率上限（%）',
        'after_rate_max': '调整后费率上限（%）',
        'rate_max_amplitude': '费率上限调整幅度',
        # 调整前后对比（文本：调整前/调整后，无论是否变化都展示）
        'before_billing_basis': '调整前计费基础',
        'after_billing_basis': '调整后计费基础',
        'before_billing_basis_remarks': '调整前计费基础备注',
        'after_billing_basis_remarks': '调整后计费基础备注',
        'before_calculation_method': '调整前计算方式',
        'after_calculation_method': '调整后计算方式',
        'before_after_collection_yield_min': '调整前收取后收益率下限',
        'after_after_collection_yield_min': '调整后收取后收益率下限',
        'before_after_collection_yield_remarks': '调整前收取后收益率备注',
        'after_after_collection_yield_remarks': '调整后收取后收益率备注',
    }

    # 浮动费率日期列名固定为「浮动费率日期」，不随模式改名（对齐唯一键/排序口径）
    return df.rename(columns=rename_map)


def _build_full_int_map(local_map):
    """将 {1: 'A', 2: 'B'} 转成 {1,'1',1.0,...} 兼容多种类型的映射。"""
    full_map = {}
    for k, v in local_map.items():
        full_map[k] = v
        full_map[str(k)] = v
        full_map[float(k)] = v
    return full_map


# 浮动费率主题专用的字典字段中文化规则
FLOATING_FEE_DICT_FIELDS = [
    ('raising_type', '募集方式', 'raising_type'),
    ('internal_rating', '风险等级', 'internal_rating'),
    ('investment_type', '投资性质', 'investment_type'),
    ('open_type', '开放类型', 'open_type'),
    ('raising_currency', '募集币种', 'currency'),
    ('bank_classification', '发行机构类型', 'bank_classification'),
    ('actual_raising_statement', '实际募集情况说明', '__local_actual_raising_statement__'),
    # 浮动费率专有字段
    ('billing_basis', '计费基础', 'billing_basis'),
    ('calculation_method', '计算方式', 'calculation_method'),
    ('after_collection_yield_min', '收取后收益率下限', 'after_collection_yield_baseline'),
    # 浮动费率来源（floating_commision_source）：本地映射，与固定费率口径统一
    ('floating_commision_source', FLOATING_SOURCE_CN, '__local_source_type__'),
]


def apply_floating_fee_chinese_transform(df, db=None, logger=None):
    """浮动费率主题的中文化转换。

    依次完成：
      1. 布尔值转 是/否（列名以"是否"开头或含"主标识"）
      2. 字典字段中文化（billing_basis / calculation_method / after_collection_yield_baseline 等），
         含调整前后文本列（调整前计费基础 / 调整后计费基础 等，使用同一 dict_type）
      3. 本主题专用本地映射：
         - floating_commision_source → 说明书费率/费率调整
         - actual_raising_statement → 未成立/有公告有数据/有公告无数据/未找到成立公告/募集失败
    """
    from data_extraction_utils import apply_field_value_labels

    # 步骤 1：布尔值转 是/否
    bool_cn_cols = [c for c in df.columns if c.startswith('是否') or '主标识' in c]
    bool_map_01 = {0: '否', 1: '是', 0.0: '否', 1.0: '是',
                   '0': '否', '1': '是', '0.0': '否', '1.0': '是'}
    for col in bool_cn_cols:
        if col in df.columns:
            df[col] = df[col].map(bool_map_01).fillna(df[col])

    # 步骤 2：字典字段中文化 + 本地映射（含调整前/调整后文本列）
    for src_col, cn_col, dict_type in FLOATING_FEE_DICT_FIELDS:
        for col in (cn_col, f'调整前{cn_col}', f'调整后{cn_col}'):
            if col not in df.columns:
                continue
            if dict_type == '__local_source_type__':
                full_map = _build_full_int_map({1: '说明书费率', 2: '费率调整'})
                df[col] = df[col].astype('Int64').map(full_map).fillna(df[col])
                continue
            if dict_type == '__local_actual_raising_statement__':
                full_map = _build_full_int_map({
                    1: '未成立', 2: '有公告有数据', 3: '有公告无数据',
                    4: '未找到成立公告', 5: '募集失败',
                })
                df[col] = df[col].astype('Int64').map(full_map).fillna(df[col])
                continue
            if db is not None:
                df = apply_field_value_labels(
                    df, db, source_col=col, dict_type=dict_type,
                    target_col=f'{col}_label', use_log=logger,
                )
                label_col = f'{col}_label'
                if label_col in df.columns:
                    df[col] = df[label_col]
                    df = df.drop(columns=[label_col])

    return df


# ============================================================
# 字段顺序
# ============================================================

def get_field_order(fee_type, display_mode, include_optional_fields=False,
                    include_adjustment_compare=True, include_benchmark=False):
    """获取浮动费率字段顺序。

    - 说明书费率 / 时点 / 费率调整（无对比）：基础信息 → 浮动费率日期、浮动费率序号 → 默认费率字段 [→ 可选费率字段] → 浮动费率来源 [→ 业绩比较基准三档]
    - 费率调整 + 合并一行：基础信息 → 浮动费率日期、浮动费率序号 → 调整前/后比例（%）+ 比例调整幅度 [→ 费率上限组]
      → 调整前/后 计费基础、计费基础备注、计算方式 [→ 可选 收取后收益率下限/备注] → 浮动费率来源 [→ 业绩比较基准三档]
    - 费率调整 + 分两行：基础信息 → 浮动费率日期、浮动费率序号 → 默认费率字段 [→ 可选] → 浮动费率来源 [→ 业绩比较基准三档]

    用户 2026-09-24 确认：① 顺序为「浮动费率日期 → 浮动费率序号」；② 可选同步导出业绩比较基准三档（追加末尾）。
    """
    optional = FLOATING_OPTIONAL_FEE_FIELDS if include_optional_fields else []
    tail = [FLOATING_SOURCE_CN] + (list(FLOATING_BENCHMARK_CN_COLS) if include_benchmark else [])

    if fee_type == FEE_TYPE_ADJUSTMENT and display_mode == FEE_DISPLAY_MERGE_ONE_ROW and include_adjustment_compare:
        base = ['调整前比例（%）', '调整后比例（%）', '比例调整幅度']
        if include_optional_fields:
            base += ['调整前费率上限（%）', '调整后费率上限（%）', '费率上限调整幅度']
        base += [
            '调整前计费基础', '调整后计费基础',
            '调整前计费基础备注', '调整后计费基础备注',
            '调整前计算方式', '调整后计算方式',
        ]
        if include_optional_fields:
            base += [
                '调整前收取后收益率下限', '调整后收取后收益率下限',
                '调整前收取后收益率备注', '调整后收取后收益率备注',
            ]
        return BASIC_INFO_FIELDS + [FLOATING_DATE_CN, FLOATING_SERIAL_CN] + base + tail

    # 说明书费率 / 时点 / 费率调整（分两行 / 无对比）
    return (BASIC_INFO_FIELDS + [FLOATING_DATE_CN, FLOATING_SERIAL_CN]
            + FLOATING_DEFAULT_FEE_FIELDS + optional + tail)


def drop_default_excluded_fields(df, include_optional_fields, logger=None):
    """按默认字段口径剔除可选字段（未确认导出时）。"""
    if include_optional_fields:
        return df
    drop_cols = [c for c in FLOATING_OPTIONAL_FEE_FIELDS if c in df.columns]
    # 可选字段的调整前后对比列（费率上限 / 收取后收益率下限 / 备注）
    drop_cols += [c for c in (
        '调整前费率上限（%）', '调整后费率上限（%）', '费率上限调整幅度',
        '调整前收取后收益率下限', '调整后收取后收益率下限',
        '调整前收取后收益率备注', '调整后收取后收益率备注',
    ) if c in df.columns]
    if drop_cols:
        df = df.drop(columns=drop_cols)
        if logger:
            logger.info(f'  默认不导出可选字段，已剔除: {drop_cols}')
    return df


def _filter_first_adjustments(df, logger=None):
    """过滤"调整前全部为空"的首次调整记录（用户 2026-09-23 确认）。

    业务口径：同时展示调整前/调整后结果时，**不需要展示首次调整**——更早没有数据，
    第一次不算"调整"。规则：全部"调整前"字段为空且浮动费率日期非空的记录 → 过滤。

    仅费率调整+合并（merge_one_row）+生成对比列时生效；无"调整前"列时原样返回。
    """
    if df is None or df.empty:
        return df
    before_cols = [
        '调整前比例（%）', '调整前费率上限（%）',
        '调整前计费基础', '调整前计费基础备注', '调整前计算方式',
        '调整前收取后收益率下限', '调整前收取后收益率备注',
    ]
    existing_cols = [c for c in before_cols if c in df.columns]
    if not existing_cols:
        return df

    before_count = len(df)
    mask_all_none = df[existing_cols].isna().all(axis=1)
    if FLOATING_DATE_CN in df.columns:
        mask_all_none = mask_all_none & df[FLOATING_DATE_CN].notna()
    df_filtered = df[~mask_all_none].copy()
    if logger and before_count != len(df_filtered):
        logger.info(
            f'  过滤首次调整（调整前全部为空）: {before_count} -> {len(df_filtered)} '
            f'（去除 {before_count - len(df_filtered)} 条首次调整）'
        )
    return df_filtered


def _renumber_floating_serial(df, logger=None):
    """浮动费率序号：优先保留库内序号；仅对不满足"组内从 1 起且连续"的分组重编号。

    用户 2026-09-24 确认：优先按库内数据编号；仅当某分组（登记编码+发行机构销售代码+
    浮动费率日期+浮动费率来源）的序号不满足 [1,2,3,…] 时，才对**该组**按原序号升序
    重编号为 1,2,3…（只替换有问题的编号，合规分组保持库内原值）。

    Returns:
        处理后的 DataFrame（原地列值更新后的副本）
    """
    if df is None or df.empty or FLOATING_SERIAL_CN not in df.columns:
        return df
    key_candidates = ['登记编码', '发行机构销售代码', FLOATING_DATE_CN, FLOATING_SOURCE_CN]
    key_cols = [c for c in key_candidates if c in df.columns]
    if len(key_cols) < len(key_candidates):
        return df

    df = df.copy()
    df['__orig_serial__'] = pd.to_numeric(df[FLOATING_SERIAL_CN], errors='coerce')
    renumbered_groups = 0
    for _key, g in df.groupby(key_cols, dropna=False):
        vals = g['__orig_serial__'].dropna().astype(int).tolist()
        if not vals:
            continue
        # 合规判定：无空值、无重复、且恰好 = [1..N]
        if len(vals) == len(g) and sorted(vals) == list(range(1, len(vals) + 1)):
            continue
        renumbered_groups += 1
        ordered = g.sort_values(by='__orig_serial__', na_position='last', kind='stable')
        seq = 1
        for idx in ordered.index:
            if pd.isna(df.at[idx, '__orig_serial__']):
                continue
            df.at[idx, FLOATING_SERIAL_CN] = seq
            seq += 1

    df = df.drop(columns=['__orig_serial__'], errors='ignore')
    if logger and renumbered_groups:
        logger.info(f'  浮动费率序号分组重编号（仅修复不合规组）: {renumbered_groups} 组')
    return df


# ============================================================
# 说明书回填 / 跨来源择优（用户 2026-09-24 确认口径）
# ============================================================
FLOATING_DISCLOSURE_FILL_COLS = [
    '计费基础', '计费基础备注', '计算方式', '比例（%）',
    '费率上限（%）', '收取后收益率下限', '收取后收益率备注',
]


def merge_disclosure_fallback(df, disc_df, target_date, logger=None):
    """纯函数：将说明书（source=1）记录按「统计时点生效日期择新」回填到主表（source=2 结果）。

    口径（用户 2026-09-24 确认）：
      - 对每个 sub_id，在「实际执行」与「说明书」中取**生效日期最新**的一条；
      - 说明书生效日期 = floating_charge_date，若为空则取**份额实际成立日期**；
      - 说明书记录须满足 生效日期为空 或 ≤ 统计日期；
      - 仅当「无实际执行记录」或「说明书生效日期 晚于 实际执行日期」时，用说明书回填；
      - 回填时写入 计费基础/备注/计算方式/比例（%）等费率列，并置
        浮动费率日期=说明书生效日期、浮动费率序号=说明书序号、浮动费率来源=说明书费率。

    Args:
        df: 主表（已重命名+中文化，含 '子产品ID'、'产品实际成立日期'、'浮动费率日期' 等中文列）
        disc_df: 说明书记录（已重命名+中文化；仅需费率列 + '子产品ID'）
        target_date: 统计日期
    Returns:
        回填后的 df（副本）
    """
    if df is None or df.empty or disc_df is None or disc_df.empty:
        return df
    if '子产品ID' not in df.columns or '子产品ID' not in disc_df.columns:
        return df

    import pandas as _pd
    target = _pd.to_datetime(target_date)
    start_map = dict(zip(df['子产品ID'].astype(str), df.get('产品实际成立日期')))

    disc = disc_df.copy()
    # 生效日期：说明书日期为空 → 份额实际成立日期
    eff = []
    for sid, d in zip(disc['子产品ID'], disc.get(FLOATING_DATE_CN)):
        _eff = start_map.get(str(sid)) if (d is None or _pd.isna(d)) else d
        eff.append(_eff)
    disc['__eff_date__'] = eff
    disc['__eff_dt__'] = _pd.to_datetime(disc['__eff_date__'], errors='coerce')
    disc['__ser__'] = _pd.to_numeric(disc.get(FLOATING_SERIAL_CN), errors='coerce')
    disc = disc[disc['__eff_dt__'].isna() | (disc['__eff_dt__'] <= target)]
    if disc.empty:
        return df
    disc = disc.sort_values(['__eff_dt__', '__ser__'], ascending=True, na_position='first')
    best = disc.groupby('子产品ID', as_index=False).tail(1)
    best.index = best['子产品ID'].astype(str)

    fill_cols = [c for c in FLOATING_DISCLOSURE_FILL_COLS if c in df.columns]
    filled = 0
    for idx, row in df.iterrows():
        sid = str(row['子产品ID'])
        if sid not in best.index:
            continue
        b = best.loc[sid]
        disc_dt = b['__eff_dt__']
        adj_dt = _pd.to_datetime(row.get(FLOATING_DATE_CN), errors='coerce')
        if _pd.notna(adj_dt) and (_pd.isna(disc_dt) or disc_dt <= adj_dt):
            continue  # 实际执行更新或相同 → 保留实际执行
        for c in fill_cols:
            if c in b.index:
                df.at[idx, c] = b[c]
        df.at[idx, FLOATING_DATE_CN] = b['__eff_date__']
        if FLOATING_SERIAL_CN in df.columns:
            df.at[idx, FLOATING_SERIAL_CN] = b.get(FLOATING_SERIAL_CN)
        if FLOATING_SOURCE_CN in df.columns:
            df.at[idx, FLOATING_SOURCE_CN] = '说明书费率'
        filled += 1
    if logger and filled:
        logger.info(f'  说明书回填（无实际执行 / 说明书更接近统计时点）: {filled} 行')
    return df


def _apply_disclosure_fallback(df, db, target_date, logger=None):
    """查询说明书（source=1）记录并调用纯函数回填（DB 包装层）。"""
    if df is None or df.empty or '子产品ID' not in df.columns:
        return df
    sub_ids = sorted(set(df['子产品ID'].astype(str)))
    disc_rows = []
    for i in range(0, len(sub_ids), BATCH_SIZE):
        chunk = sub_ids[i:i + BATCH_SIZE]
        ids_str = ','.join("'%s'" % s.replace("'", "''") for s in chunk)
        sql = (
            "SELECT sub_id, serial_number, floating_charge_date, billing_basis, "
            "billing_basis_remarks, calculation_method, proportion, rate_max, "
            "after_collection_yield_min, after_collection_yield_remarks "
            f"FROM {FLOATING_FEE_TABLE} "
            f"WHERE floating_commision_source = 1 AND sub_id IN ({ids_str})"
        )
        r = db.read_data(sql)
        if r:
            disc_rows.extend(r)
    if not disc_rows:
        if logger:
            logger.info('  说明书回填：无说明书（source=1）记录')
        return df
    disc = pd.DataFrame(disc_rows)
    disc = rename_fields(disc)
    disc = apply_floating_fee_chinese_transform(disc, db=db, logger=logger)
    return merge_disclosure_fallback(df, disc, target_date, logger=logger)


# ============================================================
# 主导出函数
# ============================================================
def export_floating_fee_info(
    fee_type: str = FEE_TYPE_DISCLOSURE,
    time_range: str = FEE_TIME_RANGE_POINT,
    target_date: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    product_dimension: str = FEE_DIM_SUB,
    display_mode: str = FEE_DISPLAY_MERGE_ONE_ROW,
    data_table: str = FLOATING_FEE_TABLE,
    org_ids: Optional[List[int]] = None,
    non_interactive: bool = True,
    output_path: Optional[str] = None,
    logger=None,
    dedup_by_main_flag: bool = False,
    include_optional_fields: bool = False,
    secondary_classifications: Optional[List[str]] = None,
    target_sub_ids: Optional[List[str]] = None,
    include_adjustment_compare: bool = True,
    filter_first_adjustment: bool = False,
    include_benchmark: bool = False,
    disclosure_fallback: Optional[bool] = None,
    task: Optional[Dict] = None,
    overview_config: Optional[Dict] = None,
) -> Dict:
    """浮动费率信息导出主函数。

    Args:
        include_optional_fields: 是否导出可选 3 字段（费率上限（%）/收取后收益率下限/
            收取后收益率备注）。默认 False（不导出）。为 True 时须经门禁
            require_floating_fee_optional_export（用户主动确认=是）。
        target_sub_ids: 子产品 ID 白名单（范围下沉，SQL 层过滤）。
        include_adjustment_compare: 是否生成调整前后对比列（LAG）。
        include_benchmark: 是否同步导出产品级业绩比较基准三档（下限/中枢/上限，
            取自 lh_dc_wealth_benchmark_summary）。默认 False；为 True 时须经门禁
            require_floating_fee_benchmark_export（用户主动确认=是）。
        disclosure_fallback: 说明书回填/择优开关（用户 2026-09-24 确认口径）。
            - None（默认）：仅当 fee_type=实际执行费率 且 time_range=时点导出 时自动启用；
            - True/False：显式启用/关闭。
            启用后，对每个 sub_id 在「实际执行（source=2）」与「说明书（source=1）」中
            取**统计时点生效日期最新**的一条（实际执行优先；说明书日期为空则取份额实际成立日期），
            仅当说明书日期晚于实际执行日期（或无实际执行记录）时用说明书回填，
            并写入 浮动费率日期/浮动费率序号/浮动费率来源=说明书费率。
        filter_first_adjustment: 是否过滤首次调整（调整前全部为空的记录）。
            在"费率调整 + 合并一行 + 生成对比列"时**自动生效**（用户 2026-09-23 确认：
            同时展示调整前/调整后时不需要展示首次调整，第一次不算调整）。

    Returns:
        dict: 导出结果统计。
    """
    # 2026-09-26：展示方式=仅实际执行费率（默认口径，FEE_DISPLAY_ACTUAL_ONLY）时，
    #   不生成"调整前/调整后"对比列（等价 include_adjustment_compare=False）。
    if display_mode == FEE_DISPLAY_ACTUAL_ONLY:
        include_adjustment_compare = False

    if target_date is None:
        target_date = datetime.now().strftime('%Y-%m-%d')
    if start_date is None:
        start_date = _get_month_start(target_date)
    if end_date is None:
        end_date = _get_month_end(target_date)

    # 可选字段门禁：requested=True 时须用户主动确认=是
    if include_optional_fields:
        require_floating_fee_optional_export(True)
    # 业绩比较基准同步导出门禁：requested=True 时须用户主动确认=是
    if include_benchmark:
        require_floating_fee_benchmark_export(True)
    # 说明书回填/择优：默认在「实际执行费率 + 时点导出」时启用（用户 2026-09-24 确认口径）
    if disclosure_fallback is None:
        disclosure_fallback = (fee_type == FEE_TYPE_ADJUSTMENT
                               and time_range == FEE_TIME_RANGE_POINT)

    if logger:
        logger.info(f'浮动费率信息导出：费率类型={fee_type}, 时间范围={time_range}, 产品维度={product_dimension}')
        logger.info(f'  数据表: {data_table}')

    db = mm.CMyDb(dbname=DB_NAME)
    db.connect_db()
    try:
        # 母产品维度映射
        _mvp_sql_pre = build_query_sql(
            fee_type=fee_type, time_range=time_range, target_date=target_date,
            start_date=start_date, end_date=end_date,
            product_dimension=product_dimension, data_table=data_table,
            org_ids=org_ids, secondary_classifications=secondary_classifications,
            include_optional_fields=include_optional_fields,
            include_adjustment_compare=include_adjustment_compare,
        )
        mvp_sql = _mvp_sql_pre[1]
        if product_dimension == FEE_DIM_PRODUCT and mvp_sql:
            r_mvp = db.read_data(mvp_sql)
            sub_id_map = dict(zip(pd.DataFrame(r_mvp)['product_id'],
                                  pd.DataFrame(r_mvp)['sub_id'])) if r_mvp else {}
        else:
            sub_id_map = {}

        # 主查询（支持 target_sub_ids 分批）
        _sub_id_list = target_sub_ids or [None]
        _chunk_dfs = []
        for _i in range(0, len(_sub_id_list), BATCH_SIZE):
            _chunk = _sub_id_list[_i:_i + BATCH_SIZE]
            _chunk_sql, _ = build_query_sql(
                fee_type=fee_type, time_range=time_range, target_date=target_date,
                start_date=start_date, end_date=end_date,
                product_dimension=product_dimension, data_table=data_table,
                org_ids=org_ids, secondary_classifications=secondary_classifications,
                target_sub_ids=_chunk if target_sub_ids else None,
                include_optional_fields=include_optional_fields,
                include_adjustment_compare=include_adjustment_compare,
            )
            _r = db.read_data(_chunk_sql)
            if _r:
                _chunk_dfs.append(pd.DataFrame(_r))
        df = pd.concat(_chunk_dfs, ignore_index=True) if _chunk_dfs else pd.DataFrame()
        if logger:
            logger.info(f'  查询到 {len(df)} 条记录')

        # 无浮动费率记录产品保留基础信息行（费率字段置空）
        try:
            _scope_sub_ids = set()
            _scope_ids_list = target_sub_ids or [None]
            for _si in range(0, len(_scope_ids_list), BATCH_SIZE):
                _scope_chunk = _scope_ids_list[_si:_si + BATCH_SIZE]
                _scope_sql, _miss_sql_tpl = _build_missing_fee_sqls(
                    fee_type=fee_type, time_range=time_range, target_date=target_date,
                    start_date=start_date, end_date=end_date, data_table=data_table,
                    org_ids=org_ids, secondary_classifications=secondary_classifications,
                    target_sub_ids=_scope_chunk if target_sub_ids else None,
                    include_optional_fields=include_optional_fields,
                    include_adjustment_compare=include_adjustment_compare,
                )
                _scope_r = db.read_data(_scope_sql)
                if _scope_r:
                    _scope_sub_ids |= {str(x['sub_id']) for x in _scope_r}
            if _scope_sub_ids:
                _present_sub_ids = (set(df['sub_id'].astype(str))
                                    if not df.empty and 'sub_id' in df.columns else set())
                _missing_ids = sorted(_scope_sub_ids - _present_sub_ids)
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
                        df = pd.concat([df] + _miss_dfs, ignore_index=True)
                        if logger:
                            logger.info(f'  无浮动费率记录产品保留基础信息行：{len(_miss_dfs[0])}+ 行')
        except Exception as _e:
            if logger:
                logger.warn(f'  无费率记录保留失败（不影响主数据）: {_e}')

        if df.empty:
            return {
                'row_count': 0, 'fee_type': fee_type, 'time_range': time_range,
                'product_dimension': product_dimension, 'field_count': 0,
                'include_optional_fields': include_optional_fields,
            }

        # 母产品维度过滤
        if product_dimension == FEE_DIM_PRODUCT and sub_id_map:
            df = df[df['sub_id'].isin(sub_id_map.values())]

        # 过滤"募集失败"（tinyint=5）
        if 'actual_raising_statement' in df.columns:
            df = df[~df['actual_raising_statement'].isin({5})]

        # 字段重命名
        df = rename_fields(df, data_table, fee_type=fee_type, display_mode=display_mode,
                           include_adjustment_compare=include_adjustment_compare)

        # 中文化
        df = apply_floating_fee_chinese_transform(df, db=db, logger=logger)

        # 说明书回填/择优：实际执行费率 + 时点导出时，用说明书（source=1）补齐/择优（用户 2026-09-24 确认）
        if disclosure_fallback:
            df = _apply_disclosure_fallback(df, db, target_date, logger=logger)

        # 首次调整过滤（调整前全部为空）：费率调整+合并+生成对比列时自动生效
        # v1.5.0 修复（用户 2026-09-26 口径 + 用户 2026-09-23 确认）：**仅区间(range)**启用。
        #   时点(point)只返回 floating_charge_date<=统计日的最大一条=时点有效费率，不存在"前后两次"可比；
        #   若在时点仍按"调整前全空=首次调整"过滤，会把唯一有效记录全部剔除→结果为空。
        _effective_filter_first = filter_first_adjustment or (
            fee_type == FEE_TYPE_ADJUSTMENT
            and display_mode == FEE_DISPLAY_MERGE_ONE_ROW
            and include_adjustment_compare
            and time_range != FEE_TIME_RANGE_POINT
        )
        if _effective_filter_first:
            df = _filter_first_adjustments(df, logger=logger)

        # 默认字段口径：未确认导出时剔除可选字段
        df = drop_default_excluded_fields(df, include_optional_fields, logger=logger)

        # 费率调整 + 合并一行：基础费率列已被"调整前/调整后"取代，剔除基础列避免冗余
        if (fee_type == FEE_TYPE_ADJUSTMENT and display_mode == FEE_DISPLAY_MERGE_ONE_ROW
                and include_adjustment_compare):
            _superseded = [c for c in (
                '比例（%）', '费率上限（%）', '计费基础', '计费基础备注', '计算方式',
                '收取后收益率下限', '收取后收益率备注',
            ) if c in df.columns]
            if _superseded:
                df = df.drop(columns=_superseded)

        # 浮动费率序号：整数展示（serial_number；用户 2026-09-24 确认，禁止 Excel 显示 1.00）
        if FLOATING_SERIAL_CN in df.columns:
            df[FLOATING_SERIAL_CN] = pd.to_numeric(
                df[FLOATING_SERIAL_CN], errors='coerce').astype('Int64')

        # 可选：同步导出产品级业绩比较基准三档（用户 2026-09-24 新增确认项）
        if include_benchmark:
            df = enrich_benchmark_bounds(df, db, as_of_date=target_date, logger=logger)

        # 字段顺序
        field_order = get_field_order(
            fee_type, display_mode,
            include_optional_fields=include_optional_fields,
            include_adjustment_compare=include_adjustment_compare,
            include_benchmark=include_benchmark,
        )
        existing = [c for c in field_order if c in df.columns]
        extras = [c for c in df.columns if c not in existing]
        df = df[existing + extras]

        # 子产品主标识去重（可选）
        if dedup_by_main_flag and '子产品主标识' in df.columns and '登记编码' in df.columns:
            df['__sale_code_normalized__'] = (df['发行机构销售代码'].fillna('').astype(str).str.strip()
                                              if '发行机构销售代码' in df.columns else '')
            df['__sale_code_normalized__'] = df['__sale_code_normalized__'].replace('', '__NO_SALE_CODE__')
            dedup_keys = ['登记编码', '__sale_code_normalized__']
            for k in ('浮动费率日期',):
                if k in df.columns:
                    dedup_keys.append(k)
            if pd.api.types.is_numeric_dtype(df['子产品主标识']):
                main_flag_int = df['子产品主标识']
            else:
                main_flag_int = df['子产品主标识'].map({'是': 1, '否': 0}).fillna(0).astype(int)
            df['__main_flag_int__'] = main_flag_int
            df = df.sort_values(by=dedup_keys + ['__main_flag_int__'],
                                ascending=[True] * len(dedup_keys) + [False])
            df = df.drop_duplicates(subset=dedup_keys, keep='first')
            df = df.drop(columns=['__main_flag_int__', '__sale_code_normalized__'], errors='ignore')

        # 浮动费率序号：优先保留库内序号；仅对不满足"组内从 1 起连续"的分组重编号（用户 2026-09-24 确认）
        df = _renumber_floating_serial(df, logger=logger)
        if FLOATING_SERIAL_CN in df.columns:
            df[FLOATING_SERIAL_CN] = pd.to_numeric(
                df[FLOATING_SERIAL_CN], errors='coerce').astype('Int64')

        overview_md_path = None

        # 保存
        if output_path:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name=MAIN_DATA_SHEET_NAME, index=False)

            # 法律声明页（规范 45）
            try:
                from disclaimer_sheet import add_disclaimer_sheet
                from openpyxl import load_workbook as _load_wb
                _wb = _load_wb(output_path)
                try:
                    add_disclaimer_sheet(_wb)
                    _wb.save(output_path)
                finally:
                    _wb.close()
            except Exception:
                pass

            # 导出概览
            try:
                from openpyxl import load_workbook
                from export_overview import generate_and_save_overview
                wb = load_workbook(output_path)
                config = {
                    'product_dimension': product_dimension,
                    'target_date': target_date,
                    'survival_type': 'point' if time_range == FEE_TIME_RANGE_POINT else 'range',
                    'date_method': 'exact_date',
                }
                if overview_config:
                    config.update(overview_config)
                _overview, overview_md_path = generate_and_save_overview(
                    config=config, df_summary=df, output_path=output_path, wb=wb, task=task,
                )
                from disclaimer_sheet import add_disclaimer_sheet
                add_disclaimer_sheet(wb)
                wb.save(output_path)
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
            'include_optional_fields': include_optional_fields,
            'include_benchmark': include_benchmark,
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
    import argparse
    import my_log

    parser = argparse.ArgumentParser(description='浮动费率信息导出 v1.0.0')
    parser.add_argument('--fee-type', choices=['disclosure', 'adjustment'], default='disclosure')
    parser.add_argument('--time-range', choices=['point', 'interval'], default='point')
    parser.add_argument('--target-date', default=None)
    parser.add_argument('--start-date', default=None)
    parser.add_argument('--end-date', default=None)
    parser.add_argument('--product-dimension', choices=['sub', 'product'], default='sub')
    parser.add_argument('--display-mode', choices=['merge_one_row', 'two_row'], default='merge_one_row')
    parser.add_argument('--data-table', default=FLOATING_FEE_TABLE)
    parser.add_argument('--include-optional-fields', action='store_true', default=False,
                        help='导出可选字段（费率上限/收取后收益率下限/备注），默认不导出')

    args = parser.parse_args()
    logger = my_log.MyLogger(name=f'floating_fee_v1_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    result = export_floating_fee_info(
        fee_type=args.fee_type, time_range=args.time_range,
        target_date=args.target_date, start_date=args.start_date, end_date=args.end_date,
        product_dimension=args.product_dimension, display_mode=args.display_mode,
        data_table=args.data_table, non_interactive=True, logger=logger,
        include_optional_fields=args.include_optional_fields,
    )
    print(f'浮动费率导出完成：总行数={result["row_count"]}，字段数={result["field_count"]}')
    return result


if __name__ == '__main__':
    main()
