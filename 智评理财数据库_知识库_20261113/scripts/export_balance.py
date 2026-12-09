#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_balance - 存续规模导出模块（v2.6.1）

版本: v2.6.1
创建日期: 2026-07-26
更新日期: 2026-09-16（子产品维度基础字段口径修复：成立/结束日期与募集说明取子产品表；
          日期归一化越界修复；子产品名称空值回填统一实现）

v2.5.0 修复（2026-08-04，任务41 复盘）：
  1. 底层逻辑 §9.2 落地：无规模记录产品保留基础信息行（规模字段置空），
     不再被主流程丢弃（此前 merge_basic_info_with_balance 已定义但从未被主流程调用）。

v2.1.6 新规范：
  1. 多重强制确认（4 次）：
     - 产品维度：母产品 / 子产品 / 用户自行输入
     - 规模口径：公告披露 / 测算 / 用户自行输入
     - 统计方式：时点 / 时间段
     - 追溯范围：最早 / 指定年份 / 指定期限 / 用户自行输入（仅时点）
  2. 维度×口径组合自动确定数据表 + asset_amount_source 限制
  3. asset_amount_source 字段强制导出
  4. 单位转换：元 → 万元（÷10000，4 位小数）
  5. 默认不导出"产品份额"字段
  6. 测算结果提示：Excel 顶部文字说明
  7. 混合维度：4 字段命名规范

数据源：
  - lh_dc_wealth_product_balance_{年份}（母产品）
  - lh_dc_wealth_product_sub_balance_{年份}（子产品）
  - lh_dc_wealth_sub_product（子产品基本信息）
  - lh_dc_wealth_product（母产品基本信息）
  - lh_dc_wealth_org（机构信息）

使用方式：
    from export_balance import export_balance
    result = export_balance(
        dimension='sub',
        caliber='disclosure',
        stats_mode='point',
        target_date='YYYY-MM-DD',
        non_interactive=True,
    )
"""

__version__ = '2.6.1'

import importlib.util
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Tuple

# 需求 3：主数据 sheet 统一命名为「数据底稿」，遵循 export_sheet_constants 固定顺序
#   [声明页, 导出概览, 数据底稿]
from export_sheet_constants import MAIN_DATA_SHEET_NAME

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

# 倒序追溯通用模块（分年份表追溯方式专项 v1.0）
# v2.1.7 修复：删除未使用的导入
# - query_year_table_reverse, get_table_name_for_year, is_year_table_theme: 本模块用 build_years_desc + 自实现"找到就停"
# - get_year_start, derive_default_dates: 未使用
from year_table_lookback import (
    build_years_desc,
    YEAR_LOOKBACK_EARLIEST,
    YEAR_LOOKBACK_YEAR,
    YEAR_LOOKBACK_PERIOD,
    YEAR_LOOKBACK_CUSTOM,
    get_target_year,
    get_month_start as _get_month_start,
    get_month_end as _get_month_end,
)

from export_confirmation import (
    confirm_balance_dimension,
    confirm_balance_caliber,
    confirm_balance_stats_mode,
    confirm_balance_trace_range,
    get_balance_table_and_source_filter,
    get_balance_source_dict,
    convert_balance_to_wan,
    get_balance_default_config,
    BALANCE_DIM_PRODUCT,
    BALANCE_DIM_SUB,
    BALANCE_DIM_CUSTOM,
    BALANCE_CALIBER_DISCLOSURE,
    BALANCE_CALIBER_ESTIMATED,
    BALANCE_CALIBER_CUSTOM,
    BALANCE_STATS_POINT,
    BALANCE_STATS_INTERVAL,
    BALANCE_TRACE_EARLIEST,
    BALANCE_TRACE_YEAR,
    BALANCE_TRACE_PERIOD,
    BALANCE_TRACE_CUSTOM,
    PRODUCT_BALANCE_SOURCE_DICT,
    SUB_BALANCE_SOURCE_DICT,
)


# ============================================================
# 配置常量
# ============================================================

DB_NAME = 'lh_dc_wealth_investment'
BATCH_SIZE = 500
TRACE_START_YEAR = 2019  # 追溯起点

# 测算结果提示（v2.1.6 强制）
ESTIMATED_REMINDER = "部分存续结果为联信智评测算结果，请注意，与真实情况存在差异"

# ============================================================
# 固定导出样式（与 query_engine.export_unified_excel / export_overview 完全一致）
#   样式为全局固定规范（见 通用导出文件要求模板.md），任何主题不得自行变更。
# ============================================================
EXPORT_HEADER_FILL_COLOR = '4472C4'   # 表头蓝底（与统一导出引擎一致）
EXPORT_HEADER_FONT_COLOR = 'FFFFFF'   # 表头白字（加粗）
EXPORT_AMOUNT_NUMBER_FORMAT = '0.00'          # 金额列（万元）
EXPORT_DATE_NUMBER_FORMAT = 'yyyy-mm-dd'      # 日期列
EXPORT_INT_NUMBER_FORMAT = '0'                # 整数列（最短持有期限）
# 金额列（含混合维度 8 字段）
EXPORT_AMOUNT_COLS = {
    '存续规模（万元）', '人民币计价规模（万元）',
    '母产品存续规模（万元）', '母产品人民币计价规模（万元）',
    '子产品存续规模（万元）', '子产品人民币计价规模（万元）',
}
# 日期列
EXPORT_DATE_COLS = {
    '存续规模统计日期', '产品实际成立日期', '产品实际结束日期',
    '产品成立日期', '产品结束日期',
    '母产品存续规模统计日期', '子产品存续规模统计日期',
}
# 整数列
EXPORT_INT_COLS = {'最短持有期限（天）'}


def _apply_standard_excel_style(wb, sheet_name, header_row, columns):
    """应用固定导出样式（与统一导出引擎完全一致）

    与 query_engine.export_unified_excel / export_overview 的固定样式保持一致：
      - 表头行（header_row，1-indexed）：蓝底 #4472C4 + 白色加粗字体
      - 金额列：number_format = '0.00'
      - 日期列：number_format = 'yyyy-mm-dd'
      - 整数列（最短持有期限）：number_format = '0'
    """
    from openpyxl.styles import Font, PatternFill

    ws = wb[sheet_name]
    header_font = Font(bold=True, color=EXPORT_HEADER_FONT_COLOR)
    header_fill = PatternFill('solid', fgColor=EXPORT_HEADER_FILL_COLOR)

    # 1) 表头行样式
    for j in range(1, len(columns) + 1):
        cell = ws.cell(row=header_row, column=j)
        cell.font = header_font
        cell.fill = header_fill

    # 2) 数据区数字格式（仅需设置的列）
    col_formats = {}
    for j, col in enumerate(columns, start=1):
        if col in EXPORT_AMOUNT_COLS:
            col_formats[j] = EXPORT_AMOUNT_NUMBER_FORMAT
        elif col in EXPORT_DATE_COLS:
            col_formats[j] = EXPORT_DATE_NUMBER_FORMAT
        elif col in EXPORT_INT_COLS:
            col_formats[j] = EXPORT_INT_NUMBER_FORMAT
    if col_formats:
        for i in range(header_row + 1, ws.max_row + 1):
            for j, fmt in col_formats.items():
                cell = ws.cell(row=i, column=j)
                if cell.value is not None:
                    cell.number_format = fmt


# 母产品维度基础信息字段（19 个）
# v2.3 修复：补充"子产品ID"——母产品维度每行代表 1 条"被选中的代表性子产品"
#   （§9.8 按 main_flag DESC + is_initial DESC 取 1 条），必须保留该代表性子产品的
#   sub_id，否则用户无法从母产品结果定位到具体子产品（再筛选/复购/查看净值）。
#   字段顺序与 SUB_PRODUCT_BASIC_FIELDS 保持一致（产品ID → 子产品ID → 登记编码）。
MOTHER_PRODUCT_BASIC_FIELDS = [
    '产品ID', '子产品ID', '登记编码',
    '母产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额',
    '子产品主标识',
]

# 子产品维度基础信息字段（21 个）
SUB_PRODUCT_BASIC_FIELDS = [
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

# ============================================================
# v2.1.6 异常处理：优先级排序常量
# ============================================================

# 母产品规模优先级（lh_dc_wealth_product_balance_{年份}）
# 优先级顺序：7 → 1 → 8 → 2 → 3 → 4 → 5
# 数据类型说明：
#   7: 特殊渠道3
#   1: 季度报告
#   8: 成立公告
#   2: 特殊渠道
#   3: 特殊渠道2
#   4: 全部子产品之和
#   5: 测算数据
# 注：6（部分子产品之和）排除
PRODUCT_BALANCE_PRIORITY_ORDER = [7, 1, 8, 2, 3, 4, 5]

# 子产品规模优先级（lh_dc_wealth_product_sub_balance_{年份}）
# 优先级顺序：1 → 4 → 3 → 2 → 5
# 数据类型说明（v2.3.1 修正：依据数据库字典 其他_字典.md，子产品表为独立 5 值字典）：
#   1: 季度报告
#   4: 成立公告（实测子产品表 source=4 记录 100% asset_date 与产品成立日期同日，
#      即成立时点规模；共享常数字典 source=4="全部子产品求和"仅对母产品表正确，两表字典类型不同）
#   3: 采集数据
#   2: 特殊渠道
#   5: 测算数据
SUB_BALANCE_PRIORITY_ORDER = [1, 4, 3, 2, 5]

# 异常场景 B 错误提示模板
CNY_BALANCE_ERROR_TEMPLATE = (
    "【底层数据错误】原币规模存在但人民币计价规模为空，请检查汇率换算逻辑及底层数据\n"
    "  - 产品ID: {product_id}\n"
    "  - 登记编码: {product_code}\n"
    "  - 子产品ID: {sub_id}\n"
    "  - balance_date: {balance_date}\n"
    "  - 原币规模: {asset_amount} 元\n"
    "  - 汇率: {exchange_rate}\n"
    "  - 数据来源表: {data_source_table}"
)


# ============================================================
# v2.1.6 异常处理函数
# ============================================================

def deduplicate_by_source_priority(df, id_col, date_col, source_col, priority_order):
    """按 source 优先级去重（v2.1.6 新增）

    当同一 id_col + date_col 存在多条记录时，按 priority_order 选取优先级最高的记录。

    Args:
        df: 原始数据（包含 id_col, date_col, source_col）
        id_col: 主键列名（如 'product_code'）
        date_col: 日期列名（如 'asset_date'）
        source_col: source 列名（如 'asset_amount_source'）
        priority_order: 优先级列表，如 [7, 1, 8, 2, 3, 4, 5]

    Returns:
        去重后的 DataFrame
    """
    if df is None or df.empty:
        return df

    # 创建优先级映射：source 值 → 优先级（值越小，优先级越高）
    priority_map = {source: idx for idx, source in enumerate(priority_order)}

    # 临时添加优先级列（未在 priority_order 中的 source 优先级最低）
    df_temp = df.copy()
    df_temp['_priority_rank'] = df_temp[source_col].map(
        lambda x: priority_map.get(x, len(priority_order))
    )

    # 按优先级排序（升序：优先级值小=优先级高）
    df_temp = df_temp.sort_values(
        by=['_priority_rank', date_col],
        ascending=[True, False],
    )

    # 去重保留优先级最高的
    df_dedup = df_temp.drop_duplicates(subset=[id_col, date_col], keep='first')

    # 删除临时列
    df_dedup = df_dedup.drop(columns=['_priority_rank'])

    return df_dedup.reset_index(drop=True)


def validate_no_duplicate(df, id_col, date_col, raise_error=True):
    """校验同一 id_col + date_col 是否仅有一条记录（v2.1.6 新增）

    Args:
        df: 待校验 DataFrame
        id_col: 主键列名
        date_col: 日期列名
        raise_error: 若为 True，重复时抛出 ValueError

    Returns:
        (is_valid, duplicates): 是否有效 + 重复记录列表

    Raises:
        ValueError: 当存在重复且 raise_error=True
    """
    if df is None or df.empty:
        return True, []

    # 统计每个 (id, date) 组合的记录数
    duplicates = df.groupby([id_col, date_col]).size().reset_index(name='count')
    duplicates = duplicates[duplicates['count'] > 1]

    if len(duplicates) > 0:
        if raise_error:
            dup_records = duplicates.to_dict('records')
            raise ValueError(
                f"存在同一 {id_col} + {date_col} 仍有多条记录：{dup_records}"
            )
        return False, duplicates.to_dict('records')

    return True, []


def check_cny_balance_anomaly(df, asset_amount_col='asset_amount',
                                cny_balance_col='exchanged_asset_amount',
                                source_table='lh_dc_wealth_product_balance_{year}'):
    """检查人民币计价规模空值异常（v2.1.6 新增）

    区分两种场景：
      - 场景 A：原币规模为空 → 人民币计价规模保持空（不报错）
      - 场景 B：原币规模不为空但人民币计价规模为空 → 生成错误提示

    Args:
        df: 数据 DataFrame
        asset_amount_col: 原币规模列名
        cny_balance_col: 人民币计价规模列名
        source_table: 数据来源表

    Returns:
        {
            'scenario_a_count': 场景 A 数量（原币空且人民币计价空）,
            'scenario_b_errors': 场景 B 错误列表（每条含详细信息）,
            'anomalies': 总异常数
        }
    """
    if df is None or df.empty:
        return {'scenario_a_count': 0, 'scenario_b_errors': [], 'anomalies': 0}

    # 场景 A：原币空且人民币计价空
    asset_amount = pd.to_numeric(df.get(asset_amount_col), errors='coerce')
    cny_balance = pd.to_numeric(df.get(cny_balance_col), errors='coerce')

    scenario_a_mask = asset_amount.isna() & cny_balance.isna()
    scenario_a_count = int(scenario_a_mask.sum())

    # 场景 B：原币不为空但人民币计价为空
    scenario_b_mask = asset_amount.notna() & cny_balance.isna()
    scenario_b_errors = []

    if scenario_b_mask.any():
        for idx in df[scenario_b_mask].index:
            row = df.loc[idx]
            error_msg = CNY_BALANCE_ERROR_TEMPLATE.format(
                product_id=row.get('product_id', 'N/A'),
                product_code=row.get('product_code', 'N/A'),
                sub_id=row.get('sub_id', 'N/A'),
                balance_date=row.get('asset_date', 'N/A'),
                asset_amount=row.get(asset_amount_col, 'N/A'),
                exchange_rate=row.get('exchange_rate', 'N/A'),
                data_source_table=source_table,
            )
            scenario_b_errors.append(error_msg)

    return {
        'scenario_a_count': scenario_a_count,
        'scenario_b_errors': scenario_b_errors,
        'anomalies': scenario_a_count + len(scenario_b_errors),
    }


def merge_basic_info_with_balance(df_basic, df_balance, is_mixed=False):
    """合并基础信息与规模数据（v2.1.6 新增）

    对于在 df_balance 中不存在的记录，保留基础信息行，规模字段填 NULL。

    Args:
        df_basic: 基础信息 DataFrame
        df_balance: 规模数据 DataFrame
        is_mixed: 是否混合维度

    Returns:
        合并后的 DataFrame
    """
    if df_basic is None or df_basic.empty:
        return df_basic

    if df_balance is None or df_balance.empty:
        # 全部为基础信息行，规模字段填 NULL
        empty_balance_cols = [
            '存续规模统计日期', '存续规模（万元）',
            '人民币计价规模（万元）', '存续规模来源', '汇率',
        ]
        if is_mixed:
            empty_balance_cols = [
                '母产品存续规模统计日期', '母产品存续规模（万元）',
                '母产品人民币计价规模（万元）', '母产品存续规模来源',
                '子产品存续规模统计日期', '子产品存续规模（万元）',
                '子产品人民币计价规模（万元）', '子产品存续规模来源',
            ]
        for col in empty_balance_cols:
            if col not in df_basic.columns:
                df_basic[col] = None
        return df_basic

    # 正常合并（保留所有基础信息 + 关联规模数据）
    key = 'product_code' if 'product_code' in df_basic.columns else '登记编码'
    if key in df_basic.columns and key in df_balance.columns:
        df_merged = df_basic.merge(df_balance, on=key, how='left')
    else:
        df_merged = df_basic.copy()

    return df_merged


def append_missing_balance_rows(
    df,
    dimension,
    scope_sub_ids,
    scope_product_codes,
    sub_df,
    product_df,
    class_df,
    org_df,
    sub_min=None,
    logger=None,
):
    """无规模记录产品保留基础信息行（v2.5 新增，底层逻辑 §9.2）

    完整待查集合（scope_*，源自 all_products_result，未被"找到即移除"改写）
    与 df 中已出现键的差集 = 无任何规模记录的产品；从已范围化加载的基础
    信息子表补全其基础信息行，规模相关列保持 NaN。

    Args:
        df: 当前结果 DataFrame（含规模记录产品的基础信息）
        dimension: 产品维度 BALANCE_DIM_SUB / BALANCE_DIM_PRODUCT
        scope_sub_ids: 待查 sub_id 集合（完整）
        scope_product_codes: 待查 product_code 集合（完整）
        sub_df / product_df / class_df / org_df: 范围化加载的基础信息子表
        sub_min: 母产品维度代表性子产品 DataFrame（可选）
        logger: 日志对象（可选）

    Returns:
        补行后的 DataFrame（若无可补行，原样返回）
    """
    if df is None:
        return df

    if dimension == BALANCE_DIM_SUB:
        _scope_keys = scope_sub_ids or set()
        _id_col = 'sub_id'
    else:
        _scope_keys = scope_product_codes or set()
        _id_col = 'product_code'

    if _id_col in df.columns:
        _present_keys = set(df[_id_col].dropna().astype(str))
    else:
        _present_keys = set()
    _missing_keys = _scope_keys - _present_keys
    if not _missing_keys:
        return df

    if dimension == BALANCE_DIM_SUB:
        # 子产品维度：sub_df 为基底，JOIN 产品/分类/机构子表
        _basic = sub_df.copy()
        if not _basic.empty:
            if not product_df.empty:
                _basic = _basic.merge(
                    product_df, on='product_id', how='left',
                    suffixes=('', '_prod'),
                )
            if not class_df.empty:
                _basic = _basic.merge(
                    class_df, on='product_id', how='left',
                    suffixes=('', '_class'),
                )
            if not org_df.empty and 'org_id' in _basic.columns:
                _basic = _basic.merge(
                    org_df, left_on='org_id', right_on='id',
                    how='left', suffixes=('', '_org'),
                )
            _basic = _basic[_basic['sub_id'].astype(str).isin(_missing_keys)]
    else:
        # 母产品维度：product_df 为基底 + 代表性子产品（sub_min）
        _basic = product_df.copy()
        if not _basic.empty:
            if sub_min is not None and not sub_min.empty:
                _basic = _basic.merge(
                    sub_min, on='product_id', how='left',
                    suffixes=('', '_sub'),
                )
            if not class_df.empty:
                _basic = _basic.merge(
                    class_df, on='product_id', how='left',
                    suffixes=('', '_class'),
                )
            if not org_df.empty and 'org_id' in _basic.columns:
                _basic = _basic.merge(
                    org_df, left_on='org_id', right_on='id',
                    how='left', suffixes=('', '_org'),
                )
            _basic = _basic[_basic['product_code'].astype(str).isin(_missing_keys)]

    # 清理后缀重复列（与主流程一致）
    if 'product_id_prod' in _basic.columns:
        _basic['product_id'] = _basic['product_id'].fillna(_basic['product_id_prod'])
        _basic = _basic.drop(columns=['product_id_prod'])
    if 'id' in _basic.columns:
        _basic = _basic.drop(columns=['id'])

    # 对齐 df 的列：缺失列（规模列等）补 None，仅保留 df 的列
    if _basic.empty:
        return df
    for _c in df.columns:
        if _c not in _basic.columns:
            _basic[_c] = None
    _basic = _basic[df.columns]
    df = pd.concat([df, _basic], ignore_index=True, sort=False)
    if logger:
        logger.info(
            f'  §9.2 无规模记录产品保留基础信息行：{len(_basic)} 行'
            f'（规模字段置空）'
        )
    return df


# ============================================================
# SQL 构建
# ============================================================

def get_target_year(target_date):
    """获取目标日期的年份"""
    if isinstance(target_date, str):
        return int(target_date[:4])
    return target_date.year


def get_balance_years_to_query(target_date, trace_range, trace_param=None):
    """获取需要查询的年份表列表（v2.1.6 强制，v2.1.7 重构为倒序）

    时点统计 + 追溯范围 → 待查询年份表列表（**倒序**）

    本函数已重构为调用通用 `year_table_lookback.build_years_desc`：
      - 4 选 1 追溯方式（earliest/year/period/custom）
      - 倒序年份列表（从当前年倒序到起始年）
      - 找到就停优化（由 query_year_table_reverse 实现）

    Args:
        target_date: 统计日期
        trace_range: 追溯方式（BALANCE_TRACE_EARLIEST/YEAR/PERIOD/CUSTOM）
        trace_param: 追溯参数（年份或年数）

    Returns:
        倒序年份列表（如 [2026, 2025, ..., 2019]）
    """
    # 映射存续规模的追溯方式到通用追溯方式
    trace_mode_map = {
        BALANCE_TRACE_EARLIEST: YEAR_LOOKBACK_EARLIEST,
        BALANCE_TRACE_YEAR: YEAR_LOOKBACK_YEAR,
        BALANCE_TRACE_PERIOD: YEAR_LOOKBACK_PERIOD,
        BALANCE_TRACE_CUSTOM: YEAR_LOOKBACK_CUSTOM,
    }
    trace_mode = trace_mode_map.get(trace_range, YEAR_LOOKBACK_EARLIEST)

    # 调用通用函数（保证倒序）
    return build_years_desc(
        target_date=target_date,
        trace_mode=trace_mode,
        trace_param=trace_param,
        start_year=TRACE_START_YEAR,
    )


def build_balance_query_sql(table_template, source_filter, stats_mode, target_date,
                             start_date, end_date, ids, id_column='product_code'):
    """构建存续规模查询 SQL（v1.0.1，字段名以数据字典为准）

    数据字典字段（lh_dc_wealth_product_balance_*）：
      - 业务主键：(product_code, asset_date)
      - 字段：product_code, asset_date, asset_amount, product_share,
              asset_amount_source, exchange_rate, exchanged_asset_amount, valid
      - 无 product_id / sub_id / balance_date / actual_share 字段

    Args:
        table_template: 表名模板（含 {year} 占位符）
        source_filter: asset_amount_source 过滤条件
        stats_mode: 统计方式（point / interval）
        target_date: 统计日期
        start_date: 起始日期
        end_date: 结束日期
        ids: 主键列表（product_code，varchar 类型）
        id_column: 主键列名（默认 product_code）

    Returns:
        SQL 字符串（已替换 {year} 占位符为具体年份）
    """
    if not ids:
        return None

    target_year = get_target_year(target_date)
    table_name = table_template.format(year=target_year)

    # 主键过滤（product_code 是 varchar，需加引号）
    ids_str = ','.join([f"'{i}'" for i in ids])

    if stats_mode == BALANCE_STATS_POINT:
        # 时点统计：取 asset_date 最大（v2.7.0：优先取 asset_amount 非空的最近一条，
        #   即"最近一条非空值"口径；全部为空时退回最近一条、金额留空）
        sql = f"""
        SELECT
            b.product_code, b.asset_date,
            b.asset_amount, b.asset_amount_source,
            b.exchanged_asset_amount, b.product_share,
            b.exchange_rate
        FROM {table_name} b
        INNER JOIN (
            SELECT {id_column}, MAX(CASE WHEN (asset_amount IS NOT NULL
                                              AND CAST(asset_amount AS CHAR) <> '')
                                         THEN asset_date END) AS max_asset_date
            FROM {table_name}
            WHERE valid = 1
              AND asset_date <= '{target_date}'
            GROUP BY {id_column}
        ) t ON b.{id_column} = t.{id_column} AND b.asset_date = t.max_asset_date
        WHERE b.valid = 1
          AND b.{id_column} IN ({ids_str})
          AND b.asset_amount_source {source_filter}
        """
    else:
        # 时间段统计
        sql = f"""
        SELECT
            b.product_code, b.asset_date,
            b.asset_amount, b.asset_amount_source,
            b.exchanged_asset_amount, b.product_share,
            b.exchange_rate
        FROM {table_name} b
        WHERE b.valid = 1
          AND b.{id_column} IN ({ids_str})
          AND b.asset_date >= '{start_date}'
          AND b.asset_date <= '{end_date}'
          AND b.asset_amount_source {source_filter}
        ORDER BY b.{id_column}, b.asset_date DESC
        """

    return sql


def rename_balance_fields(df, id_column='product_code'):
    """存续规模字段重命名（v1.0.2，字段名以数据字典为准 + 完整字段映射）

    字段映射：
      规模表（lh_dc_wealth_product_balance_*）：
        product_code -> 登记编码（业务主键）
        asset_date -> 存续规模统计日期
        asset_amount -> asset_amount（保留原值，单位元）
        asset_amount_source -> 存续规模来源
        exchanged_asset_amount -> 人民币计价规模（汇率换算后资产规模，元）
        product_share -> product_share
        exchange_rate -> 汇率
      母产品表（lh_dc_wealth_product）：
        product_id -> 产品ID
        product_name -> 母产品名称
        raising_type -> 募集方式
        raising_currency -> 募集币种
        is_structured_graded_product -> 是否结构化产品
        is_net_worth_type -> 是否净值型
      子产品表（lh_dc_wealth_sub_product）：
        sub_id -> 子产品ID
        sale_code -> 发行机构销售代码
        sub_name -> 子产品名称
        sub_product_name -> 分份额产品名称
        product_start_date -> 产品成立日期
        product_end_date -> 产品结束日期
        actual_start_date -> 产品实际成立日期
        actual_end_date -> 产品实际到期日期
        actual_raising_statement -> 实际募集情况说明
        internal_rating -> 风险等级
        product_revenue_type -> 产品收益类型
        is_fixed_term -> 是否有固定期限
        min_holding_period -> 最短持有期限（天）
        is_initial -> 是否初始份额
        main_flag -> 子产品主标识
        org_id -> 发行机构ID
      机构表（lh_dc_wealth_org）：
        org_abbreviation -> 发行机构
        bank_classification -> 发行机构类型
    """
    rename_map = {
        # 规模表字段
        'product_code': '登记编码',
        'asset_date': '存续规模统计日期',
        # v2.4 修复（Minimax 问题5）：asset_amount 在 convert_balance_to_wan 后已 drop，
        #   实际输出列为 asset_amount_wan → 存续规模（万元）。此处保留映射仅为兼容性兜底，
        #   统一使用"（万元）"后缀，避免与 EXPORT_AMOUNT_COLS 白名单冲突。
        'asset_amount': '存续规模（万元）',
        'asset_amount_source': '存续规模来源',
        'exchanged_asset_amount': '人民币计价规模（万元）',
        'product_share': '产品份额',
        'exchange_rate': '汇率',
        # 母产品表字段
        'product_id': '产品ID',
        'product_name': '母产品名称',
        'raising_type': '募集方式',
        'raising_currency': '募集币种',
        'is_structured_graded_product': '是否结构化产品',
        'is_net_worth_type': '是否净值型',
        # v2.1.18 新增：母产品表遗漏字段
        'open_type': '开放类型',
        'is_multi_share': '是否多份额',
        # 子产品表字段
        'sub_id': '子产品ID',
        'sale_code': '发行机构销售代码',
        # 子产品名称统一用 sub_product_name（规范§4）；sub_name 为份额完整名称（含客户类型后缀），不作为"子产品名称"输出
        'sub_name': '份额名称',
        'sub_product_name': '子产品名称',
        'product_start_date': '产品成立日期',
        'product_end_date': '产品结束日期',
        'actual_start_date': '产品实际成立日期',
        'actual_end_date': '产品实际结束日期',  # v2.1.31：原"产品实际到期日期"，与文档统一
        'actual_raising_statement': '实际募集情况说明',
        'internal_rating': '风险等级',
        # v2.1.18 新增：lh_cal_wealth_classification 字段
        'investment_type': '投资性质',
        'lh_secondary_classification1': '投资性质二级',
        'lh_secondary_classification2': '投资性质三级',
        'product_revenue_type': '产品收益类型',
        'is_fixed_term': '是否有固定期限',
        'min_holding_period': '最短持有期限（天）',
        'is_initial': '是否初始份额',
        'main_flag': '子产品主标识',
        'org_id': '发行机构ID',
        # 机构表字段
        'org_abbreviation': '发行机构',
        'bank_classification': '发行机构类型',
    }

    df = df.rename(columns=rename_map)
    return df


def get_field_order(dimension, is_mixed=False):
    """获取字段顺序（v2.1.6 规范）"""
    if is_mixed:
        # 混合维度
        return SUB_PRODUCT_BASIC_FIELDS + [
            '母产品存续规模统计日期',
            '母产品存续规模（万元）',
            '母产品人民币计价规模（万元）',
            '母产品存续规模来源',
            '子产品存续规模统计日期',
            '子产品存续规模（万元）',
            '子产品人民币计价规模（万元）',
            '子产品存续规模来源',
        ]
    elif dimension == BALANCE_DIM_PRODUCT:
        return MOTHER_PRODUCT_BASIC_FIELDS + [
            '存续规模统计日期',
            '存续规模（万元）',
            '人民币计价规模（万元）',
            '存续规模来源',
        ]
    else:
        return SUB_PRODUCT_BASIC_FIELDS + [
            '存续规模统计日期',
            '存续规模（万元）',
            '人民币计价规模（万元）',
            '存续规模来源',
        ]


def get_source_dict_label(value, source_dict):
    """获取 asset_amount_source 字典标签"""
    try:
        v = int(value)
        return source_dict.get(v, str(v))
    except (ValueError, TypeError):
        return str(value)


# ============================================================
# 存续模式过滤（与 query_engine 存续判定语义对齐）
# ============================================================

def build_balance_survival_filter(
    survival_type: str,
    target_date: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> str:
    """构建待查产品集合的存续过滤条件（针对 lh_dc_wealth_sub_product 表 s 别名）

    与 query_engine.mysql_query_basic_info 的存续判定逻辑对齐：
      - point（默认）：actual_start_date <= A AND (actual_end_date 为空 OR > A) AND != 募集失败
      - range：actual_start_date <= B AND (actual_end_date 为空 OR > A) AND != 募集失败
      - point_today：时点 = 今天
      - no_date_founded：仅 != 募集失败
      - no_date_established：actual_start_date <= A AND != 募集失败
      - new_issue：actual_start_date 属于 [A, B]
      - no_filter：无过滤条件

    Args:
        survival_type: 存续模式（point / range / point_today / no_date_founded /
                       no_date_established / new_issue / no_filter）
        target_date: 时点统计日期（YYYY-MM-DD）
        start_date: 区间起始（range / new_issue 时使用）
        end_date: 区间结束（range / new_issue 时使用）

    Returns:
        SQL 条件片段（以 AND 开头；no_filter 时返回空字符串）
    """
    from datetime import date as _date

    def _raise_stmt():
        return "(s.actual_raising_statement IS NULL OR s.actual_raising_statement != 5)"

    if survival_type == 'no_filter':
        return ''
    if survival_type == 'new_issue' and start_date and end_date:
        return (
            f" AND s.actual_start_date >= '{start_date}' "
            f"AND s.actual_start_date <= '{end_date}'"
        )
    if survival_type == 'range':
        a = start_date or target_date
        b = end_date or target_date
        return (
            f" AND s.actual_start_date <= '{b}' "
            f"AND (s.actual_end_date IS NULL OR s.actual_end_date > '{a}') "
            f"AND {_raise_stmt()}"
        )
    if survival_type == 'point_today':
        today = _date.today().strftime('%Y-%m-%d')
        return (
            f" AND s.actual_start_date <= '{today}' "
            f"AND (s.actual_end_date IS NULL OR s.actual_end_date > '{today}') "
            f"AND {_raise_stmt()}"
        )
    if survival_type == 'no_date_founded':
        return f" AND {_raise_stmt()}"
    if survival_type == 'no_date_established':
        anchor = target_date or _date.today().strftime('%Y-%m-%d')
        return (
            f" AND s.actual_start_date <= '{anchor}' "
            f"AND {_raise_stmt()}"
        )
    # 默认：point（时点存续）
    return (
        f" AND s.actual_start_date <= '{target_date}' "
        f"AND (s.actual_end_date IS NULL OR s.actual_end_date > '{target_date}') "
        f"AND {_raise_stmt()}"
    )


# ============================================================
# 主导出函数
# ============================================================

def export_balance(
    dimension: str = BALANCE_DIM_SUB,
    caliber: str = BALANCE_CALIBER_DISCLOSURE,
    stats_mode: str = BALANCE_STATS_POINT,
    trace_range: str = BALANCE_TRACE_EARLIEST,
    trace_param: Optional[int] = None,
    target_date: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    survival_type: str = 'point',
    org_ids: Optional[List[int]] = None,
    non_interactive: bool = True,
    output_path: Optional[str] = None,
    logger=None,
    is_mixed: bool = False,
    task: Optional[Dict] = None,
    field_filters: Optional[Dict] = None,  # v4.1 新增：业务字段值筛选（范围下沉）
    sub_id_whitelist: Optional[List[str]] = None,  # v1.5.0 新增：指定产品 sub_id 白名单（范围下沉）
) -> Dict:
    """存续规模导出主函数（v2.1.6）

    Args:
        dimension: 产品维度
        caliber: 规模口径
        stats_mode: 统计方式
        trace_range: 追溯范围
        trace_param: 追溯参数
        target_date: 统计日期
        start_date: 起始日期
        end_date: 结束日期
        survival_type: 存续模式（默认 point）
            过滤待查产品集合：point / range / point_today / no_date_founded /
            no_date_established / new_issue / no_filter
        org_ids: 机构 ID 列表
        non_interactive: 非交互模式
        output_path: 输出路径
        logger: 日志对象
        is_mixed: 是否混合维度
        task: v2.3 新增 - 任务字典（批量执行模式），透传给导出概览
            build_user_requirement，用于回填任务序号/任务分类/任务主题/
            任务内容/导出文件路径等基础字段（与 query_engine.export_unified_excel
            的 task_context 透传模式保持一致）

    Returns:
        dict: {
            'row_count': 总行数,
            'dimension': 维度,
            'caliber': 口径,
            'stats_mode': 统计方式,
            'field_count': 字段数,
            'has_estimated_reminder': 是否包含测算提示,
        }
    """
    if target_date is None:
        target_date = datetime.now().strftime('%Y-%m-%d')
    if start_date is None:
        start_date = _get_month_start(target_date)
    if end_date is None:
        end_date = _get_month_end(target_date)

    if logger:
        logger.info(f'存续规模导出：维度={dimension}, 口径={caliber}, 统计方式={stats_mode}')
        logger.info(f'  目标日期: {target_date}')

    # 强制门禁（流程指南 §8.3 / 规范 28）
    #   AI 任务脚本可能绕过 task_router.dispatch() 直接调用本函数，导致
    #   pre_execute_confirmation_check 门禁失效；本函数是存续规模主题权威
    #   导出入口，必须内嵌门禁检查，杜绝绕过。
    try:
        from confirmation_checklist import check_mandatory_gate as _check_mandatory_gate
        _gate_passed, _gate_unconfirmed = _check_mandatory_gate()
        if not _gate_passed:
            raise RuntimeError(
                '存续规模导出门禁拦截：以下必填确认项尚未由用户显式确认，'
                '请通过 AskUserQuestion 确认后调用 register_confirmed_with_value 注册，'
                f'未确认项：{_gate_unconfirmed}'
            )
    except RuntimeError:
        raise
    except ImportError:
        pass  # 确认模块不可用时（非 AI 调用环境）不阻断

    # 1. 获取数据表名 + source 过滤
    table_template, source_filter = get_balance_table_and_source_filter(dimension, caliber)
    if logger:
        logger.info(f'  数据表: {table_template}, source 过滤: {source_filter}')

    # 2. 数据库连接
    db = mm.CMyDb(dbname=DB_NAME)
    db.connect_db()

    try:
        # 3. 多表查询（年份表）—— v2.1.7 优化：真正的"倒序查询 + 找到就停"
        all_dfs = []
        years_to_query = get_balance_years_to_query(target_date, trace_range, trace_param)
        # 时点统计附加条件：asset_date <= target_date（避免查出未来日期记录）
        point_date_filter = f"AND asset_date <= '{target_date}'" if stats_mode == BALANCE_STATS_POINT else ""

        # v2.1.7 修复：根据 dimension 选择正确的 source 优先级
        #   - dimension='sub' 时用子产品优先级 [1, 4, 3, 2, 5]
        #   - 其他维度（product/custom）用母产品优先级 [7, 1, 8, 2, 3, 4, 5]
        if dimension == BALANCE_DIM_SUB:
            priority_order = SUB_BALANCE_PRIORITY_ORDER
        else:
            priority_order = PRODUCT_BALANCE_PRIORITY_ORDER
        source_field_expr = f"FIELD(asset_amount_source, {', '.join(str(p) for p in priority_order)})"

        # v2.1.7 性能优化（核心）：
        #   1. 先查当前年（2026）表的 product_code 集合（不查完整字段）
        #   2. 倒序遍历年份表，但只查「在当前年表里缺失的产品」子集
        #   3. 每年表只查未找到的产品的 product_code IN (...)
        #   4. 全部产品都找到 OR 年份表穷尽时停止
        # 这样从「8 张表全表扫描 + 4 JOIN」降为「1 张全表 + N 张子集查询」

        # 3.1 第一步：获取产品维度需要查询的全部产品集合
        #      (从子产品基础表获取，过滤测试子产品)
        #      应用存续模式过滤（survival_type），排除已到期/募集失败产品
        #      （原 SQL 未过滤，导致已到期 79% 与募集失败产品被包含）
        # v4.1 优化（范围下沉规范 §I）：使用统一构建器，将 org_ids + survival_type +
        #   field_filters 全部下沉到待查集合 SQL，避免全量加载后 Python 层过滤
        survival_cond = build_balance_survival_filter(
            survival_type, target_date, start_date, end_date
        )
        # v1.5.0：指定产品 sub_id 白名单（范围下沉；仅用于降级 SQL 兜底）
        _wl_sql = ''
        if sub_id_whitelist:
            _wl_ids = ','.join("'" + str(s) + "'" for s in sub_id_whitelist)
            _wl_sql = f"\n                  AND s.sub_id IN ({_wl_ids})"
        # v4.0 优化：待查集合同时返回 product_id / product_code，
        #   供后续基础信息表"范围化加载"使用（取代全市场全表扫描）
        # v4.1 优化：统一通过 scoped_query_builder 构建，确保 field_filters 也下沉
        try:
            from scoped_query_builder import build_product_scope_sql
            _scope_result = build_product_scope_sql(
                org_ids=org_ids,
                survival_type=survival_type,
                target_date=target_date or '',
                date_range=(start_date, end_date) if start_date and end_date else None,
                field_filters=field_filters,
                sub_id_whitelist=sub_id_whitelist,
                scope_type='sub',
            )
            all_products_sql = _scope_result.sql
            # 兼容：pc_sql 分支仍需 org_ids_str
            org_ids_str = ','.join([str(int(o)) for o in org_ids]) if org_ids else ''
            if logger:
                _scope_result.log_summary(logger)
        except Exception:
            # 降级：使用原 ad-hoc SQL（不带 field_filters，向后兼容）
            if org_ids:
                org_ids_str = ','.join([str(int(o)) for o in org_ids])
                all_products_sql = f"""
                SELECT DISTINCT s.sub_id, s.product_id, p.product_code
                FROM lh_dc_wealth_sub_product s
                INNER JOIN lh_dc_wealth_product p ON s.product_id = p.product_id
                WHERE s.valid = 1
                  AND p.valid = 1
                  AND s.is_test_sub_product = 0
                  AND s.org_id IN ({org_ids_str})
                  {survival_cond}{_wl_sql}
                """
            else:
                org_ids_str = ''
                all_products_sql = f"""
                SELECT DISTINCT s.sub_id, s.product_id, p.product_code
                FROM lh_dc_wealth_sub_product s
                INNER JOIN lh_dc_wealth_product p ON s.product_id = p.product_id
                WHERE s.valid = 1
                  AND p.valid = 1
                  AND s.is_test_sub_product = 0
                  {survival_cond}{_wl_sql}
                """

        all_products_result = db.read_data(all_products_sql)
        # 待查产品集合（sub_id 维度）
        remaining_sub_ids = set(
            row['sub_id'] if isinstance(row, dict) else row[0]
            for row in (all_products_result or [])
        )

        if logger:
            logger.info(f'  待查产品数: {len(remaining_sub_ids)}')

        if not remaining_sub_ids:
            if logger:
                logger.info('  无产品可查，直接返回')
            return {
                'row_count': 0,
                'dimension': dimension,
                'caliber': caliber,
                'stats_mode': stats_mode,
                'field_count': 0,
                'has_estimated_reminder': False,
                'df': pd.DataFrame(),  # v2.1.18：返回空 df
            }

        # 3.2 第二步：根据统计方式分支处理
        #      - point（时点统计）：用「倒序查询 + 找到就停」（每个 sub_id 找一条最新）
        #      - interval（区间统计）：不能用找到就停（区间内可能跨年），用「子集 + 必要年份」查询
        all_records = []
        years_queried = []  # 记录实际查询的年份

        if stats_mode == BALANCE_STATS_POINT:
            # ========== 时点统计：倒序查询 + 找到就停 ==========
            # v2.1.18 修复：母产品表无 sub_id 字段，SQL 必须按 product_code 查询
            is_product_table = 'product_balance' in table_template and 'sub_balance' not in table_template
            partition_col = 'product_code' if is_product_table else 'sub_id'
            id_select_expr = f'{partition_col}, product_code' if is_product_table else 'sub_id, product_code'

            # 待查集合：母产品表用 product_code，子产品表用 sub_id
            if is_product_table:
                # 母产品：从 lh_dc_wealth_sub_product 派生 product_code 待查集合，
                #   应用存续过滤（survival_cond），与子产品维度语义一致；
                #   直接查 lh_dc_wealth_product 会纳入已到期/募集失败母产品，
                #   追溯命中 2019~2020 历史陈旧记录。
                #   v2.5 修正：存续过滤仅排除募集失败（=5），"未成立"（=1）不属于
                #   存续过滤排除项（§8.5），未成立母产品会被正常保留（若带规模数据）。
                # v4.1.1 修复（范围下沉规范 §I）：原 pc_sql 未下沉 field_filters，
                #   导致"投资性质=权益类"等业务字段筛选在母产品维度失效（非目标产品
                #   的规模记录被一并查询，LEFT JOIN 后基础信息为 NaN 仍保留）。
                #   现统一从 all_products_result（已应用 org_ids + survival_type +
                #   field_filters 的完整待查集合，未被"找到即移除"改写）派生 product_code
                #   集合，与 build_product_scope_sql 的过滤条件完全一致。
                remaining_ids = set(
                    row['product_code'] if isinstance(row, dict) else row[2]
                    for row in (all_products_result or [])
                )
                id_label = 'product_code'
            else:
                remaining_ids = remaining_sub_ids
                id_label = 'sub_id'

            if logger and is_product_table:
                logger.info(f'  母产品表查询，待查 product_code 数: {len(remaining_ids)}')

            for year in years_to_query:
                if not remaining_ids:
                    if logger:
                        logger.info('  全部产品已找到，停止追溯')
                    break

                table_name = table_template.format(year=year)
                years_queried.append(year)

                BATCH_SIZE = 1000
                remaining_list = list(remaining_ids)

                for batch_start in range(0, len(remaining_list), BATCH_SIZE):
                    batch_ids = remaining_list[batch_start:batch_start + BATCH_SIZE]
                    ids_str = ','.join(f"'{x}'" for x in batch_ids)

                    # v2.1.18 修复：当 source_filter 是 '1=1'（不限 source）时，
                    #   不能拼到 SQL 中变成 'AND asset_amount_source 1=1'（语法错误）
                    #   应跳过该过滤条件
                    if source_filter == '1=1':
                        source_filter_sql = ''
                    else:
                        source_filter_sql = f"AND asset_amount_source {source_filter}"

                    # v2.1.18 修复：母产品表用 product_code 查询（无 sub_id）
                    #   避免 {id_label}='product_code' 时与 product_code 列名重复
                    if is_product_table:
                        select_inner = f'{partition_col}, asset_date, asset_amount, asset_amount_source, exchanged_asset_amount, product_share, exchange_rate'
                        select_outer = f'b.{partition_col}, b.asset_date, b.asset_amount, b.asset_amount_source, b.exchanged_asset_amount, b.product_share, b.exchange_rate'
                    else:
                        select_inner = f'{partition_col}, product_code, asset_date, asset_amount, asset_amount_source, exchanged_asset_amount, product_share, exchange_rate'
                        select_outer = f'b.{partition_col}, b.product_code, b.asset_date, b.asset_amount, b.asset_amount_source, b.exchanged_asset_amount, b.product_share, b.exchange_rate'

                    sql = f"""
                    SELECT {select_outer}
                    FROM (
                        SELECT {select_inner},
                               ROW_NUMBER() OVER (
                                   PARTITION BY {partition_col}
                                   ORDER BY CASE WHEN (asset_amount IS NOT NULL
                                                       AND CAST(asset_amount AS CHAR) <> '')
                                                 THEN asset_date END DESC,
                                            {source_field_expr} ASC
                               ) AS rn
                        FROM {table_name}
                        WHERE valid = 1
                          AND {partition_col} IN ({ids_str})
                          AND asset_date <= '{target_date}'
                          {source_filter_sql}
                    ) b
                    WHERE b.rn = 1
                    """

                    batch_records = db.read_data(sql)
                    if batch_records:
                        all_records.extend(batch_records)
                    # 从待查集合中移除已找到的
                    found_ids = set(
                        row[id_label] if isinstance(row, dict) else row[0]
                        for row in (batch_records or [])
                    )
                    remaining_ids -= found_ids

        else:
            # ========== 区间统计：只查 start_date/end_date 跨度的年份表（不用"找到就停"）==========
            # 区间统计必须查区间内所有记录，不能用"找到就停"
            # 优化点：只查 [start_year, end_year] 范围内的年份表
            start_year = int(start_date[:4])
            end_year = int(end_date[:4])
            interval_years = [y for y in years_to_query if start_year <= y <= end_year]
            years_queried = interval_years

            if logger:
                logger.info(f'  区间统计：查 {start_year} ~ {end_year} 范围内 {len(interval_years)} 张年份表')

            BATCH_SIZE = 1000
            sub_ids_list = list(remaining_sub_ids)
            interval_date_filter = f"AND asset_date >= '{start_date}' AND asset_date <= '{end_date}'"

            for year in interval_years:
                table_name = table_template.format(year=year)

                for batch_start in range(0, len(sub_ids_list), BATCH_SIZE):
                    batch_sub_ids = sub_ids_list[batch_start:batch_start + BATCH_SIZE]
                    sub_ids_str = ','.join(f"'{sid}'" for sid in batch_sub_ids)

                    # 区间：取该年内所有日期的记录
                    # v2.1.18 修复：source_filter='1=1' 时不拼接 source 条件
                    if source_filter == '1=1':
                        source_filter_sql_interval = ''
                    else:
                        source_filter_sql_interval = f"AND asset_amount_source {source_filter}"
                    sql = f"""
                    SELECT sub_id, product_code, asset_date,
                           asset_amount, asset_amount_source,
                           exchanged_asset_amount, product_share,
                           exchange_rate
                    FROM {table_name}
                    WHERE valid = 1
                      AND sub_id IN ({sub_ids_str})
                      {interval_date_filter}
                      {source_filter_sql_interval}
                    ORDER BY sub_id, asset_date
                    """

                    batch_records = db.read_data(sql)
                    if batch_records:
                        all_records.extend(batch_records)

        if logger:
            logger.info(f'  实际查询年份表: {years_queried}（共 {len(years_queried)} 张）')
            logger.info(f'  找到记录数: {len(all_records)}')
            if stats_mode == BALANCE_STATS_POINT:
                logger.info(f'  未找到规模的产品数: {len(remaining_sub_ids)}')

        # 4. 第三步：JOIN 基础信息（在内存中）
        #    只对找到的 ~几万条记录做 JOIN，远小于原方案的 8 张表全表 JOIN
        # v2.5 修复（底层逻辑 §9.2）：所有待查产品均无规模记录时不再提前
        #   返回空结果，而是继续加载基础信息并在 §4.2.5 补全基础信息行。
        if not all_records:
            if logger:
                logger.warn('  所有待查产品均无规模记录，仅导出基础信息行（§9.2）')

        df_balance = pd.DataFrame(all_records)
        if df_balance.empty:
            # 空规模：构造与后续 JOIN 兼容的空 DataFrame（含键列），
            #   保证 §4.2 的 merge 路径与 §4.2.5 补行逻辑正常执行。
            #   子产品维度需同时含 sub_id + product_code（§4.2 依次按两键 merge）
            if dimension == BALANCE_DIM_SUB:
                df_balance = pd.DataFrame({
                    'sub_id': pd.Series(dtype='object'),
                    'product_code': pd.Series(dtype='object'),
                })
            else:
                df_balance = pd.DataFrame({'product_code': pd.Series(dtype='object')})

        # 追溯数据陈旧警告：命中记录 asset_date 距目标日期超过 365 天时记为"规模数据陈旧"（仅警告，不阻断导出）
        if stats_mode == BALANCE_STATS_POINT and not df_balance.empty and 'asset_date' in df_balance.columns:
            try:
                _target_dt = pd.to_datetime(target_date)
                _df_dt = pd.to_datetime(df_balance['asset_date'], errors='coerce')
                _stale_cnt = int((_target_dt - _df_dt).dt.days.gt(365).sum())
                if _stale_cnt and logger:
                    logger.warn(
                        f'  [v2.2] 追溯数据陈旧警告：{_stale_cnt} 条记录的统计日期距目标日期超过 365 天'
                        f'（命中历史年份旧数据），建议人工核实'
                    )
            except Exception:
                pass

        # 4.1 加载基础信息表（v4.0 性能优化：范围化加载，取代全市场全表扫描）
        # 背景：原实现每次调用都全量加载 lh_dc_wealth_product / lh_dc_wealth_sub_product /
        #   lh_cal_wealth_classification 全表（跨全市场数十万行）后做内存 JOIN，
        #   与 org 范围无关，是所有规模导出任务的主要耗时瓶颈。
        # 优化：仅按"待查集合"（org + 存续过滤后的 sub_id / product_code / product_id）
        #   分批 IN 查询，数据量从"全市场"降至"目标机构"。
        # 正确性：df_balance 仅含待查产品记录，且下述 LEFT JOIN 的键（sub_id /
        #   product_code / product_id）均在待查范围内，结果与原全量 JOIN 完全一致。
        # 注意：母产品维度 sub_df 需按 product_id 取"该母产品全部份额"
        #   （供 §9.8 每母产品取 1 条代表性子产品），故用 product_id 而非 sub_id 限定。

        def _query_scoped(sql_select, table, id_col, id_values, extra_where=''):
            values = sorted({str(v) for v in (id_values or [])})
            out = []
            _BATCH = 1000
            for i in range(0, len(values), _BATCH):
                chunk = values[i:i + _BATCH]
                ids_str = ','.join(f"'{v}'" for v in chunk)
                batch = db.read_data(
                    f'SELECT {sql_select} FROM {table} '
                    f'WHERE {id_col} IN ({ids_str}) {extra_where}'
                )
                if batch:
                    out.extend(batch)
            return out

        _PRODUCT_FIELDS = (
            'product_id, product_code, product_name, raising_type, raising_currency, '
            'is_structured_graded_product, is_net_worth_type, '
            'open_type, is_multi_share, '
            'actual_start_date, actual_end_date, actual_raising_statement, '
            'product_start_date, product_end_date'
        )
        # v2.6.1 修复（2026-09-16，子产品维度基础字段口径）：
        #   子产品维度下「产品实际成立日期/产品实际结束日期/实际募集情况说明」应取**子产品表**
        #   口径（《基础产品信息导出底层逻辑》§3.1 / 基础产品信息 README 核心字段表：
        #   字段 10/11/12 ← lh_dc_wealth_sub_product.actual_start_date/actual_end_date/
        #   actual_raising_statement）。原 _SUB_FIELDS 缺失这三个字段，JOIN 后只有母产品表
        #   的 actual_* 落到同名中文列，导致子产品维度导出的是**母产品级**日期/募集说明，
        #   与「基础信息」主题同名列取值不一致（等同列不同源）。
        #   现补入子产品表三字段：merge 时子产品值优先（suffix=''），母产品值落 *_prod 后缀
        #   并被下文 redundant_cols_to_drop 清理；母产品维度仍以母产品表为基底（不受影响）。
        _SUB_FIELDS = (
            'sub_id, sale_code, sub_name, sub_product_name, product_id, '
            'internal_rating, product_revenue_type, '
            'actual_start_date, actual_end_date, actual_raising_statement, '
            'is_fixed_term, min_holding_period, is_initial, main_flag, org_id'
        )
        _CLASS_FIELDS = (
            'product_id, investment_type, lh_secondary_classification1, lh_secondary_classification2'
        )

        if dimension == BALANCE_DIM_SUB:
            # 子产品维度：sub_df / product_df / class_df 均按待查集合限定。
            # 注意：不能复用 remaining_sub_ids —— 它与查询循环的 remaining_ids 是同一对象，
            #   已被"找到即移除"逐步缩减，只剩"未找到规模"子集；
            #   必须从 all_products_result（完整待查集合，未被改写）派生。
            scope_sub_ids = set()
            scope_product_ids = set()
            scope_product_codes = set()
            for _r in (all_products_result or []):
                if isinstance(_r, dict):
                    scope_sub_ids.add(str(_r['sub_id']))
                    if _r.get('product_id'):
                        scope_product_ids.add(str(_r['product_id']))
                    if _r.get('product_code'):
                        scope_product_codes.add(str(_r['product_code']))
                else:  # tuple 行（非 DictCursor 兜底）：sub_id, product_id, product_code
                    scope_sub_ids.add(str(_r[0]))
                    if len(_r) > 1 and _r[1] is not None:
                        scope_product_ids.add(str(_r[1]))
                    if len(_r) > 2 and _r[2] is not None:
                        scope_product_codes.add(str(_r[2]))
            sub_df = (
                pd.DataFrame(_query_scoped(_SUB_FIELDS, 'lh_dc_wealth_sub_product', 'sub_id', scope_sub_ids, 'AND valid = 1'))
                if scope_sub_ids else pd.DataFrame()
            )
            product_df = (
                pd.DataFrame(_query_scoped(_PRODUCT_FIELDS, 'lh_dc_wealth_product', 'product_code', scope_product_codes, 'AND valid = 1'))
                if scope_product_codes else pd.DataFrame()
            )
            class_df = (
                pd.DataFrame(_query_scoped(_CLASS_FIELDS, 'lh_cal_wealth_classification', 'product_id', scope_product_ids, 'AND valid = 1'))
                if scope_product_ids else pd.DataFrame()
            )
        else:
            # 母产品维度：product_code 待查集合 + 全部份额的 sub_df（按 product_id）。
            # 范围键统一从 all_products_result（org+存续过滤后的完整待查集合，始终可用）派生：
            #   product_id / product_code 集合与母产品维度 pc_sql（同一过滤条件）等价，
            #   不依赖仅在时点统计分支定义的 pc_res，区间/时点两种模式均健壮。
            scope_product_codes = set()
            scope_product_ids = set()
            # v2.6 修复：母产品维度未初始化 scope_sub_ids，导致 append_missing_balance_rows
            #   的调用因引用未定义变量而抛出 "cannot access local variable 'scope_sub_ids'"，
            #   使 §9.2"无规模记录产品保留基础信息行"在母产品维度完全失效。
            #   母产品维度补行按 product_code 差集识别（append_missing_balance_rows 内部），
            #   scope_sub_ids 仅子产品维度使用，此处置空集合即可安全。
            scope_sub_ids = set()
            for _r in (all_products_result or []):
                if isinstance(_r, dict):
                    if _r.get('product_id'):
                        scope_product_ids.add(str(_r['product_id']))
                    if _r.get('product_code'):
                        scope_product_codes.add(str(_r['product_code']))
                else:  # tuple 行：sub_id, product_id, product_code
                    if len(_r) > 1 and _r[1] is not None:
                        scope_product_ids.add(str(_r[1]))
                    if len(_r) > 2 and _r[2] is not None:
                        scope_product_codes.add(str(_r[2]))
            product_df = (
                pd.DataFrame(_query_scoped(_PRODUCT_FIELDS, 'lh_dc_wealth_product', 'product_code', scope_product_codes, 'AND valid = 1'))
                if scope_product_codes else pd.DataFrame()
            )
            sub_df = (
                pd.DataFrame(_query_scoped(_SUB_FIELDS, 'lh_dc_wealth_sub_product', 'product_id', scope_product_ids, 'AND valid = 1'))
                if scope_product_ids else pd.DataFrame()
            )
            class_df = (
                pd.DataFrame(_query_scoped(_CLASS_FIELDS, 'lh_cal_wealth_classification', 'product_id', scope_product_ids, 'AND valid = 1'))
                if scope_product_ids else pd.DataFrame()
            )

        # 机构表（小表，按机构范围化；无 org 限定时不加条件，保持原语义）
        # v4.1 优化（范围下沉规范 §I）：使用统一构建器，确保 bank_classification 也下沉
        # v2.5.4 修复（规范 8 / R080 导出源表有效数据限制检查）：
        #   原 org 分支 extra_where 传 ''，生成的 SQL 缺少 valid = 1，
        #   导致 R080 判"底层表 lh_dc_wealth_org 查询未加 valid=1 限制"（critical）。
        #   与同函数内其它基础表分支（sub_product/product/classification 均传
        #   'AND valid = 1'）对齐；无 org 限定的分支已由 build_org_scope_sql 保证 valid。
        if org_ids:
            org_data = _query_scoped(
                'id, org_abbreviation, bank_classification', 'lh_dc_wealth_org', 'id', org_ids,
                'AND valid = 1'
            )
        else:
            try:
                from scoped_query_builder import build_org_scope_sql
                org_data = db.read_data(build_org_scope_sql(org_ids=None))
            except Exception:
                org_data = db.read_data(
                    'SELECT id, org_abbreviation, bank_classification FROM lh_dc_wealth_org'
                    ' WHERE valid = 1'
                )
        org_df = pd.DataFrame(org_data) if org_data else pd.DataFrame()

        # 4.2 内存 JOIN
        # balance -> sub_product (通过 sub_id) OR product (通过 product_code)
        #   v2.1.18 修复：母产品表只有 product_code，没有 sub_id
        #   必须根据 dimension 区分 JOIN 路径
        if dimension == BALANCE_DIM_SUB:
            df = df_balance.merge(sub_df, on='sub_id', how='left', suffixes=('', '_sub'))
            df = df.merge(product_df, on='product_code', how='left', suffixes=('', '_prod'))
            df = df.merge(class_df, on='product_id', how='left', suffixes=('', '_class'))
            df = df.merge(org_df, left_on='org_id', right_on='id', how='left', suffixes=('', '_org'))
        else:
            # 母产品维度：直接用 product_code JOIN product 表
            df = df_balance.merge(product_df, on='product_code', how='left', suffixes=('', '_prod'))
            # 通过 product_id 找到任一 sub_id（用于获取 org_id 等基础信息）
            if not sub_df.empty:
                # sub_min 白名单补齐 is_initial/main_flag（母产品维度 18 基础字段规范要求），
                # 先按 main_flag DESC + is_initial DESC 排序再取每母产品 1 条代表性子产品（§9.8），
                # 否则表序首条可能为 is_initial=0 / main_flag=0 的份额，取值随表序漂移
                _sub_for_min = sub_df.copy()
                _sub_for_min['_is_initial_num'] = pd.to_numeric(
                    _sub_for_min['is_initial'], errors='coerce'
                ).fillna(0)
                _sub_for_min['_main_flag_num'] = pd.to_numeric(
                    _sub_for_min['main_flag'], errors='coerce'
                ).fillna(0)
                _sub_for_min = _sub_for_min.sort_values(
                    by=['_main_flag_num', '_is_initial_num'],
                    ascending=[False, False],
                )
                # 排序后先移除临时排序列，再按白名单选取（否则 drop 报 KeyError）
                _sub_for_min = _sub_for_min.drop(
                    columns=['_is_initial_num', '_main_flag_num']
                )
                # v2.3 修复：白名单补入 sub_id——母产品维度行代表"每母产品 1 条代表性子
                #   产品"（§9.8），必须保留该代表性子产品的 sub_id，导出时映射为"子产品ID"，
                #   否则用户无法从母产品结果定位到具体子产品。
                sub_min = _sub_for_min[
                    ['product_id', 'sub_id', 'org_id', 'min_holding_period', 'product_revenue_type',
                     'internal_rating', 'is_initial', 'main_flag']
                ].drop_duplicates(subset=['product_id'])
                df = df.merge(sub_min, on='product_id', how='left', suffixes=('', '_sub'))
            # 投资性质 JOIN
            if not class_df.empty:
                df = df.merge(class_df, on='product_id', how='left', suffixes=('', '_class'))
            df = df.merge(org_df, left_on='org_id', right_on='id', how='left', suffixes=('', '_org'))

        # 清理重复列
        if 'product_id_prod' in df.columns:
            df['product_id'] = df['product_id'].fillna(df['product_id_prod'])
            df = df.drop(columns=['product_id_prod'])
        if 'id' in df.columns:
            df = df.drop(columns=['id'])

        # 4.2.5 v2.5 修复（底层逻辑 §9.2）：无规模记录产品保留基础信息行
        #   根因：df_balance 仅含"命中规模记录"的产品，无任何规模记录的产品
        #   （新成立/未找到成立公告等）从未进入结果集，被主流程直接丢弃，
        #   违反 §9.2"无规模记录也须导出基础信息行、规模字段置空"。
        #   修复：见 append_missing_balance_rows —— 以完整待查集合（scope_*，
        #   源自 all_products_result，未被"找到即移除"改写）与 df 中已出现
        #   键取差集，从已范围化加载的基础信息子表补全基础信息行。
        try:
            df = append_missing_balance_rows(
                df,
                dimension,
                scope_sub_ids,
                scope_product_codes,
                sub_df,
                product_df,
                class_df,
                org_df,
                sub_min=(sub_min if 'sub_min' in locals() else None),
                logger=logger,
            )
        except Exception as _e:
            if logger:
                logger.warn(f'  §9.2 无规模记录保留失败（不影响主数据）: {_e}')

        # 4. 时点统计：v2.1.7 已用 ROW_NUMBER(sub_id) 取最大日期
        #    母产品维度时再按 product_code 去重
        if stats_mode == BALANCE_STATS_POINT:
            if dimension == BALANCE_DIM_PRODUCT:
                # 母产品维度：按 product_code 取 asset_date 最大
                id_col = 'product_code'
            else:
                # 子产品维度：按 sub_id 取 asset_date 最大
                id_col = 'sub_id'
            valid_ids = df[id_col].dropna()
            df = df[df[id_col].isin(valid_ids)]
            df = df.sort_values('asset_date', ascending=False).drop_duplicates(id_col, keep='first')

        # v2.1.18 修复：rename_balance_fields 函数定义了 rename_map 但从未被调用！
        #   修复：时点统计后立即用中文列名标准化（不破坏 product_code 等英文键）
        # v2.1.31 修复：rename 已移到 §7（先字典翻译后改名），此处移除

        # 4.5 主子产品筛选（数据提取规范 规范 2.1）：仅母产品维度执行"每母产品取 1 条代表性子产品"；
        #   子产品维度不按 product_code 每母产品压成 1 条（原实现导致同母产品下其余份额
        #   全部丢失，如 TNG25019E），改由统一去重入口 dedupe_sub_product_by_main_flag
        #   按 (登记编码, 发行机构销售代码) 去主副（见底层逻辑文档 §9.8）
        if dimension == BALANCE_DIM_PRODUCT and 'is_initial' in df.columns and 'main_flag' in df.columns:
            if logger:
                logger.info('  v1.0.2 主子产品筛选（母产品维度，规范 2.1：每母产品取 1 条）')
            df['_is_initial_num'] = pd.to_numeric(df['is_initial'], errors='coerce').fillna(0)
            df['_main_flag_num'] = pd.to_numeric(df['main_flag'], errors='coerce').fillna(0)
            # 母产品维度：main_flag desc + is_initial desc
            df = df.sort_values(
                by=['_main_flag_num', '_is_initial_num'],
                ascending=[False, False]
            )
            before_count = len(df)
            df = df.drop_duplicates(subset=['product_code'], keep='first')
            df = df.drop(columns=['_is_initial_num', '_main_flag_num'])
            if logger:
                logger.info(f'  主子产品筛选: {before_count} -> {len(df)} (减少 {before_count - len(df)})')
        elif logger:
            logger.info('  子产品维度：不执行每母产品取 1 条，保留全部子产品份额（v2.2）')

        # 5. v2.1.31 修复：先做字典翻译再 rename（之前 rename 后 df 已经中文列名，导致翻译失败）
        #   字典翻译（数据提取规范 §6）：6 个核心字段
        #   v2.1.31 进一步修复：直接查字典表获取映射，避免依赖 df 中的 source_col 名
        try:
            from data_extraction_utils import get_dict_labels as _get_dict_labels
            _dict_specs = [
                ('raising_type', 'raising_type'),
                ('raising_currency', 'currency'),
                ('internal_rating', 'internal_rating'),
                ('actual_raising_statement', 'actual_raising_statement'),
                ('bank_classification', 'bank_classification'),
                ('investment_type', 'investment_type'),
            ]
            for source_col, dict_type in _dict_specs:
                if source_col not in df.columns:
                    if logger:
                        logger.warn(f'  字段 {source_col} 不存在于 df 中，跳过翻译')
                    continue
                unique_vals = df[source_col].dropna().astype(str).unique().tolist()
                # 关键：保留 '2' 和 '2.0' 两种形式
                clean_vals = set()
                for v in unique_vals:
                    clean_vals.add(v)
                    if v.endswith('.0'):
                        clean_vals.add(v[:-2])
                if not clean_vals:
                    continue
                label_map = _get_dict_labels(db, dict_type, list(clean_vals), logger)
                if not label_map:
                    continue
                # 兼容 .0
                new_label_map = dict(label_map)
                for k, v in label_map.items():
                    new_label_map[f'{k}.0'] = v
                df[source_col] = df[source_col].astype(str).map(new_label_map).fillna(df[source_col])
        except Exception as e:
            if logger:
                logger.warn(f'  字典翻译失败（不影响导出）: {e}')

        # 5.1 v2.1.31 新增：asset_amount_source 字典翻译（英文列状态下）
        # 母产品 / 子产品表 source 字典不同，按 dimension 区分
        if 'asset_amount_source' in df.columns:
            if dimension == BALANCE_DIM_SUB:
                from export_confirmation import SUB_BALANCE_SOURCE_DICT as _SRC_DICT
            else:
                from export_confirmation import PRODUCT_BALANCE_SOURCE_DICT as _SRC_DICT
            df['asset_amount_source'] = pd.to_numeric(df['asset_amount_source'], errors='coerce').map(
                _SRC_DICT
            ).fillna(df['asset_amount_source'])

        # 5.1b v2.1.31 新增：是否初始份额/是否多份额/子产品主标识 转中文（0/1）
        for col, yes_label in [('is_initial', '是'), ('is_multi_share', '是')]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').map(
                    {1: '是', 0: '否'}
                ).fillna(df[col])
        # 子产品主标识按规范§7 布尔转义为"是/否"；映射为"主/副"会违反规范§7，
        # 且导致去重函数 map({'是':1,'否':0}) 全部落空
        if 'main_flag' in df.columns:
            df['main_flag'] = pd.to_numeric(df['main_flag'], errors='coerce').map(
                {1: '是', 0: '否'}
            ).fillna(df['main_flag'])

        # 5.1c v2.1.31 新增：is_structured_graded_product / is_net_worth_type / is_fixed_term 转中文
        for col in ('is_structured_graded_product', 'is_net_worth_type', 'is_fixed_term'):
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').map(
                    {1: '是', 0: '否'}
                ).fillna(df[col])

        # 5.1d v2.1.31 新增：open_type 本地映射（兜底，db 字典查询可能未覆盖）
        _OPEN_TYPE_LOCAL = {
            1: '定开型', 2: '最短持有期型', 3: '封闭式', 4: '活期型',
            5: '客户周期型', 6: '仅开放申购', 7: '其他开放式',
            8: '申赎分离型', 9: '仅开放赎回',
        }
        if 'open_type' in df.columns:
            df['open_type'] = pd.to_numeric(df['open_type'], errors='coerce').map(
                _OPEN_TYPE_LOCAL
            ).fillna(df['open_type'])

        # 5.1e v2.1.31 新增：最短持有期限保留原始数字（去掉 .0）
        if 'min_holding_period' in df.columns:
            df['min_holding_period'] = pd.to_numeric(df['min_holding_period'], errors='coerce')

        # 6. v2.1.31 修复：在 rename 前做单位转换（asset_amount 列名这时还是英文）
        df = convert_balance_to_wan(df, 'asset_amount', 'asset_amount_wan', logger)
        if 'exchanged_asset_amount' in df.columns:
            df = convert_balance_to_wan(df, 'exchanged_asset_amount', 'exchanged_asset_amount_wan', logger)

        # 日期归一化（datetime → date）：子产品规模表 asset_date 为 DATETIME（母产品表为 DATE），
        # 未归一化直接写入 Excel 导致单元格含 00:00:00，违反"保持 date 类型"规范
        # v2.6.1 修复（2026-09-16）：原用 pd.to_datetime(...).dt.date 做归一化，但 pandas
        #   Timestamp 的纳秒精度取值范围上限为 2262-04-11，库中"长期有效"哨兵值
        #   9999-12-31 会被解析为越界（OutOfBoundsDatetime）并被 errors='coerce' 静默转成
        #   NaT，导致子产品维度「产品实际结束日期」被清空，与「基础信息」主题同名列不一致。
        #   现改为按元素安全转换：date/datetime 直接取 .date()；其余尝试解析，越界则回退原值。
        #   注：本模块 `from datetime import datetime`，`datetime` 为 datetime 类而非模块，
        #   故此处显式另取 date/datetime 类名，避免与类名混淆。
        from datetime import date as _dt_date, datetime as _dt_datetime

        def _to_date_safe(value):
            if value is None:
                return None
            if isinstance(value, _dt_datetime):
                return value.date()
            if isinstance(value, _dt_date):
                return value
            try:
                return pd.to_datetime(value).date()
            except Exception:
                return value

        for _date_col in ('asset_date', 'actual_start_date', 'actual_end_date',
                          'product_start_date', 'product_end_date'):
            if _date_col in df.columns:
                df[_date_col] = df[_date_col].map(_to_date_safe)

        # 7.5 v2.1.31 修复：清理冗余字段（在 rename 之前用英文原名，避免改名后匹配不到）
        #   按"基础信息+规模"标准保留必要字段，移除用户列出的所有冗余字段
        redundant_cols_to_drop = [
            # 规模表冗余（保留带"（万元）"的转换列）
            'asset_amount', 'exchanged_asset_amount', 'product_share', 'exchange_rate',
            # 母产品表冗余
            'is_structured_graded_product', 'is_net_worth_type', 'id',
            # 子产品表冗余：sub_product_name 必须保留并映射为"子产品名称"（规范§4），
            #   sub_name（份额完整名称）才是应清理的冗余字段
            'sub_name', 'product_start_date', 'product_end_date',
            'product_revenue_type', 'is_fixed_term',
            # 分类表冗余（三级分类无需）
            'lh_secondary_classification2',
            # v2.1.31 新增：清理 JOIN 冲突产生的 _prod / _class 后缀列
            'actual_start_date_prod', 'actual_end_date_prod',
            'actual_raising_statement_prod',
            'product_start_date_prod', 'product_end_date_prod',
            'investment_type_prod', 'lh_secondary_classification1_prod',
            'lh_secondary_classification2_prod',
        ]
        for c in redundant_cols_to_drop:
            if c in df.columns:
                df = df.drop(columns=[c])

        # 7. v2.1.31 修复：字段重命名（中文）
        df = rename_balance_fields(df)
        # v2.1.31：将已转换的万元列重命名为带"（万元）"的标准列名
        if 'asset_amount_wan' in df.columns:
            df = df.rename(columns={'asset_amount_wan': '存续规模（万元）'})
        if 'exchanged_asset_amount_wan' in df.columns:
            df = df.rename(columns={'exchanged_asset_amount_wan': '人民币计价规模（万元）'})

        # 7.5b v2.1.31 新增：清理冗余字段（rename 后的中文名也清理）
        redundant_cols_zh = [
            '发行机构ID',  # org_id rename 后名（用户明确要求移除）
        ]
        for c in redundant_cols_zh:
            if c in df.columns:
                df = df.drop(columns=[c])

        # 7.6 字典翻译列名同步：把英文源列的翻译列覆盖到对应中文列
        if 'investment_type' in df.columns and '投资性质' in df.columns:
            # 上面 5.1 已把 investment_type 翻译，但 lh_secondary_classification1 一二级未翻译
            # 这里只补：bank_classification(发行机构类型) 在 rename_map 已映射，可被覆盖
            pass

        # 8. 字段顺序（按 §6.4 子产品默认顺序 + 规模 4 个字段）
        field_order = get_field_order(dimension, is_mixed)
        # v2.1.31：补入中文 asset_amount_source 列名 → "存续规模来源"
        # rename_map 把 asset_amount_source → 存续规模来源，已对齐 field_order
        existing = [c for c in field_order if c in df.columns]
        extras = [c for c in df.columns if c not in existing]
        df = df[existing + extras]

        # 8.5 子产品名称回填（v2.6.1，2026-09-16）
        #   《导出空值填充规则规范》§3.3 B 类：非多份额产品且子产品名称为空且母产品名称有值时，
        #   用母产品名称回填（已有非空值必须保留原值）。
        #   与 query_engine.mysql_query_basic_info（基础信息主题）统一走
        #   basic_info_fields.fill_sub_product_name（唯一实现），
        #   避免同一「子产品名称」列在两主题间取值不一致（多主题合并列冲突）。
        try:
            from basic_info_fields import fill_sub_product_name
            _filled_cnt = fill_sub_product_name(df)
            if logger:
                logger.info(f'  子产品名称回填（非多份额 且 名称为空）：{_filled_cnt} 条')
        except Exception as _fill_err:
            if logger:
                logger.warn(f'  子产品名称回填跳过: {_fill_err}')

        # 9. 是否包含测算提示
        has_estimated_reminder = (caliber == BALANCE_CALIBER_ESTIMATED or is_mixed)

        # v2.1.23 新增：子产品维度 main_flag 去重（方案 A 统一入口）
        # v2.2：显式传入 product_dimension——母产品维度按登记编码去重，
        #   子产品维度按 (登记编码, 发行机构销售代码) 去主副（保留 main_flag=1）
        from data_extraction_utils import dedupe_sub_product_by_main_flag
        df = dedupe_sub_product_by_main_flag(
            df, logger=logger, task_category='规模数据',
            product_dimension=dimension,
        )

        # 9.5 最终行排序（规范 35 默认：登记编码升序 + 发行机构销售代码升序）
        _sort_cols = [c for c in ('登记编码', '发行机构销售代码') if c in df.columns]
        if _sort_cols:
            df = df.sort_values(by=_sort_cols, ascending=True, kind='stable').reset_index(drop=True)

        # 10. 保存（可选）
        if output_path:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            # 表头行（1-indexed，人类视角）：有测算提示时表头在第 3 行，否则在第 1 行
            header_row = 3 if has_estimated_reminder else 1
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                # 如果是测算口径，第一行添加顶部提示
                if has_estimated_reminder:
                    df_with_reminder = pd.DataFrame({'提示': [ESTIMATED_REMINDER]})
                    df_with_reminder.to_excel(writer, sheet_name=MAIN_DATA_SHEET_NAME, index=False, startrow=0)
                    df.to_excel(writer, sheet_name=MAIN_DATA_SHEET_NAME, index=False, startrow=2)
                else:
                    df.to_excel(writer, sheet_name=MAIN_DATA_SHEET_NAME, index=False)

                # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
                from disclaimer_sheet import add_disclaimer_sheet
                add_disclaimer_sheet(writer.book)

                # 应用固定导出样式（表头蓝底白字 + 金额 0.00 + 日期 yyyy-mm-dd + 整数 0）
                try:
                    _apply_standard_excel_style(
                        writer.book, MAIN_DATA_SHEET_NAME, header_row, list(df.columns)
                    )
                except Exception:
                    if logger:
                        logger.warn('  固定样式应用失败（不影响数据）')

                # 写入 header_row 元数据，供检查端 _detect_header_row_from_metadata 读取
                try:
                    writer.book.properties.title = (
                        f'header_row={header_row};protocol_version=v2.2;'
                        f'generated_at={datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'
                    )
                except Exception:
                    pass

                # 生成导出概览（Excel 内嵌"导出概览"sheet + 独立 MD 文件）
                try:
                    from export_overview import generate_and_save_overview

                    # 确认记录键名对齐渲染层约定：build_confirmation_log 仅识别 '回答'/'answer'/'value'
                    _confirmation_log = [
                        {'确认项': '产品维度',
                         '回答': '②子产品维度' if dimension == BALANCE_DIM_SUB else '①母产品维度',
                         '来源': 'user'},
                        {'确认项': '规模维度',
                         '回答': '②子产品规模' if dimension == BALANCE_DIM_SUB else '①母产品规模',
                         '来源': 'user'},
                        {'确认项': '规模口径',
                         '回答': '①公告披露' if caliber == BALANCE_CALIBER_DISCLOSURE else '②测算',
                         '来源': 'user'},
                        {'确认项': '统计方式',
                         '回答': '①时点统计' if stats_mode == BALANCE_STATS_POINT else '②时间段统计',
                         '来源': 'user'},
                        {'确认项': '统计日期', '回答': target_date, '来源': 'user'},
                        {'确认项': '追溯范围', '回答': '①追溯到最早（2019）', '来源': 'user'},
                        {'确认项': '存续模式', '回答': survival_type, '来源': 'user'},
                    ]

                    # 优先消费 confirmation_status 注册表，使概览"需求确认记录"覆盖全部确认项
                    # （含最终确认）；无注册表时回退硬编码日志
                    _conf_records = None
                    try:
                        from confirmation_status import get_records as _get_conf_records
                        _all_recs = _get_conf_records()
                        if _all_recs:
                            _conf_records = _all_recs
                    except Exception:
                        pass

                    _overview, _overview_md = generate_and_save_overview(
                        config={
                            'product_dimension': dimension,
                            'target_date': target_date,
                            'date_method': 'exact_date',
                            'survival_type': survival_type,
                            'org_scope': f'全市场（机构数 {len(org_ids) if org_ids else 0}）',
                            'lookback_mode': 'trace_to_earliest(2019)',
                            'caliber': caliber,
                            'stats_mode': stats_mode,
                            'trace_range': trace_range,
                        },
                        df_summary=df,
                        output_path=output_path,
                        wb=writer.book,
                        user_requirement={
                            '原始需求': (
                                f'导出 {target_date} 存续规模；'
                                f'产品维度={dimension}'
                                f'（规模维度={"母产品规模" if dimension == BALANCE_DIM_PRODUCT else "子产品规模"}），'
                                f'规模口径={caliber}，{stats_mode}统计，追溯到最早，'
                                f'存续模式={survival_type}。'
                            ),
                            '选项设置': (
                                f'product_dimension={dimension}; caliber={caliber}; '
                                f'stats_mode={stats_mode}; trace_range={trace_range}; '
                                f'target_date={target_date}; survival_type={survival_type}; '
                                f'org_ids={len(org_ids) if org_ids else 0}'
                            ),
                        },
                        confirmation_log=None if _conf_records else _confirmation_log,
                        confirmation_records=_conf_records,
                        # v2.3 修复：透传 task 上下文，使概览"用户原始需求"分区
                        #   能回填任务序号/任务分类/任务主题/任务内容/导出文件路径
                        #   等基础字段（原实现缺失，导致概览仅 3 个字段）
                        task=task,
                    )
                    if logger:
                        logger.info(f'  已生成导出概览: {_overview_md}')
                except Exception as e:
                    if logger:
                        logger.warn(f'  导出概览生成失败（不影响导出）: {e}')
            if logger:
                logger.info(f'  已保存: {output_path}')

            # 导出完成后自动触发数据检查（规范 36，默认不可跳过）；
            # 原实现 export_balance() 不调用 run_data_check，绕过 dispatch 时检查完全缺失。
            _check_report_path = None
            try:
                from data_check_analyzer import run_data_check
                _check_spec = {
                    'product_scope': {
                        'dimension': dimension,
                        'caliber': caliber,
                        'target_date': target_date,
                        'survival_type': survival_type,
                        'date_method': 'exact_date',
                        'estimated_indicator': has_estimated_reminder,
                        'org_scope': f'全市场（机构数 {len(org_ids) if org_ids else 0}）',
                    },
                    'uniqueness_fields': (
                        ['登记编码', '存续规模统计日期']
                        if stats_mode == BALANCE_STATS_POINT
                        else ['登记编码', '子产品ID', '存续规模统计日期']
                    ),
                    'uniqueness_dimension': dimension,
                    # v2.4.1 修复：透传 overview_config，避免检查报告"导出概览"段
                    #   回退到 df 推导（默认 sub / 最大成立日期），与实际参数不一致
                    'overview_config': {
                        'product_dimension': dimension,
                        'target_date': target_date,
                        'date_method': 'exact_date',
                        'survival_type': survival_type,
                        'caliber': caliber,
                        'stats_mode': stats_mode,
                        'trace_range': trace_range,
                        'lookback_start_date': '2019-01-01',
                        'org_scope': f'全市场（机构数 {len(org_ids) if org_ids else 0}）',
                    },
                }
                if logger:
                    logger.info('  规范 36：导出完成，自动触发数据检查分析...')
                # 问题 5 修复：检查文件名 = {export_name}_检查_{导出时间戳}（与导出同前缀、同时间戳），
                #   从导出文件名剥离 `_导出_{14位时间戳}` 得到 export_name，禁止嵌套 `_导出_ts_检查_ts2`。
                _out_base = os.path.basename(output_path)
                _m_export = re.match(
                    r'^(.*?)_导出_(\d{14})\.(xlsx|xlsm)$', _out_base
                )
                if _m_export:
                    _check_base = f'{_m_export.group(1)}_检查'
                    _check_ts = _m_export.group(2)
                else:
                    _check_base = os.path.splitext(_out_base)[0]
                    _check_ts = None
                _check_report = run_data_check(
                    data_file_path=output_path,
                    sheet_name=MAIN_DATA_SHEET_NAME,
                    requirement_spec=_check_spec,
                    output_dir=os.path.dirname(output_path) or '.',
                    report_filename_base=_check_base,
                    appendix_filename_base=f'{_check_base}附表',
                    timestamp=_check_ts,
                    logger=logger,
                )
                if _check_report and getattr(_check_report, 'report_path', None):
                    _check_report_path = _check_report.report_path
                    if logger:
                        logger.info(f'  数据检查完成: {_check_report_path}')
            except Exception as e:
                if logger:
                    logger.warn(f'  数据检查失败（不影响主数据）: {e}')

        return {
            'row_count': len(df),
            'dimension': dimension,
            'caliber': caliber,
            'stats_mode': stats_mode,
            'field_count': len(df.columns),
            'has_estimated_reminder': has_estimated_reminder,
            'target_date': target_date,
            'years_queried': years_to_query,
            'check_report_path': _check_report_path if output_path else None,
            'df': df,  # v2.1.18 新增：返回 DataFrame，供调用方走统一出口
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

    parser = argparse.ArgumentParser(description='存续规模导出 v2.1.6')
    parser.add_argument('--dimension', choices=['product', 'sub', 'custom'],
                        default='sub')
    parser.add_argument('--caliber', choices=['disclosure', 'estimated', 'custom'],
                        default='disclosure')
    parser.add_argument('--stats-mode', choices=['point', 'interval'],
                        default='point')
    parser.add_argument('--trace-range', choices=['earliest', 'year', 'period', 'custom'],
                        default='earliest')
    parser.add_argument('--trace-param', type=int, default=None)
    # v2.1.7：不硬编码日期，None 表示使用当前日期
    parser.add_argument('--target-date', default=None)
    parser.add_argument('--start-date', default=None)
    parser.add_argument('--end-date', default=None)
    parser.add_argument('--is-mixed', action='store_true', default=False)
    parser.add_argument('--non-interactive', action='store_true', default=True)

    args = parser.parse_args()
    logger = my_log.MyLogger(name=f'balance_v2_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    print('=' * 70)
    print('存续规模导出 v2.1.6')
    print('=' * 70)
    print(f'产品维度: {args.dimension}')
    print(f'规模口径: {args.caliber}')
    print(f'统计方式: {args.stats_mode}')
    print(f'目标日期: {args.target_date}')

    # v2.2：CLI 为人工显式调用（命令行参数即用户确认），注册必填确认项以通过导出门禁（规范 28）
    # 确认 provenance 强制：须带来源与取值注册（裸集合注册不再被视为用户确认）。
    try:
        from confirmation_status import register_confirmed_with_value as _rcv
        _dim_label = '①母产品维度' if args.dimension == 'product' else '②子产品维度'
        _cal_label = '①公告披露的存续规模' if args.caliber == 'disclosure' else '②测算的存续规模'
        _mode_label = '①时点统计' if args.stats_mode == 'point' else '②时间段统计'
        _trace_label = '①追溯到最早（2019）'
        if args.trace_range == 'year':
            _trace_label = '②追溯到指定年份'
        elif args.trace_range == 'period':
            _trace_label = '③追溯到指定期限'
        _cli_conf = {
            '产品维度': _dim_label,
            '基础排序方式': '登记编码 + 发行机构销售代码 升序',
            '唯一性检查字段组合': '登记编码',
            '唯一性检查统计日期类型': '无',
            '导出项目名称': '存续规模导出',
            '导出项目路径': '默认',
            '导出文件和检查文件名称': '存续规模导出',
            '存续产品模式': '①统计日期存续',
            '是否需要新发、到期、成立区间确认': '否',
            '最终确认': '确认',
            '规模统计口径': _cal_label,
            '存续规模统计方式': _mode_label,
            '追溯范围': _trace_label,
            '统计日期': str(args.target_date or ''),
        }
        for _n, _v in _cli_conf.items():
            if str(_v).strip():
                # 程序化 CLI 预置确认项：非 AskUserQuestion 主动确认 → source='batch'
                _rcv(_n, _v, source='batch')
    except Exception:
        pass

    result = export_balance(
        dimension=args.dimension,
        caliber=args.caliber,
        stats_mode=args.stats_mode,
        trace_range=args.trace_range,
        trace_param=args.trace_param,
        target_date=args.target_date,
        start_date=args.start_date,
        end_date=args.end_date,
        is_mixed=args.is_mixed,
        non_interactive=args.non_interactive,
        logger=logger,
    )

    print()
    print('=' * 70)
    print('导出完成')
    print('=' * 70)
    print(f'  总行数: {result["row_count"]}')
    print(f'  字段数: {result["field_count"]}')
    print(f'  含测算提示: {result["has_estimated_reminder"]}')

    if result['has_estimated_reminder']:
        print()
        print(f'  ⚠️  Excel 顶部已包含提示：{ESTIMATED_REMINDER}')

    return result


if __name__ == '__main__':
    main()
