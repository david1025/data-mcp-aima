#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_app_daily_products - 指定银行手机银行 APP 每日货架理财产品全量导出
（v3.2：目标银行必须由调用方显式传入，不设默认机构）

版本: v1.0.0
创建日期: 2026-07-31

任务：
  在用户指定的多家银行手机银行 APP 中，提取指定日期范围内展示的理财产品，
  基于每日货架表做全量导出，不增加收益率类型限制，不增加排名限制。

数据源：
  - lh_dc_wealth_app_daily_product_data（APP 每日产品表，含 shelf_yield/shelf_yield_type）
  - lh_dc_wealth_org（机构表，按名称查 org_id）
  - lh_dc_wealth_app_product_data（APP 产品汇总表，补全产品信息）
  - lh_dc_wealth_sub_product（子产品表，通过 cross_db_join 关联）
  - lh_dc_wealth_product（母产品表，通过 cross_db_join 关联）

注：版本历史从原 export_app_yield_top10.py 迁移，当前模块统一为 v1.0.0 起步。

v3.0.0 8 项系统性优化：
  1. 文件路径与命名规范（统一委托路径管理模块生成导出目录与文件路径）
  2. 基础库字段校验（对齐默认 20 字段列表，移除产品状态/收益类型/是否首期，补充母产品名称/发行机构类型/投资性质/募集币种/是否多份额/子产品主标识）
  3. 收益率上限降级处理（extract_yield_range 底层实现，导出脚本添加校验日志）
  4. 字段名称标准化（"银行"->"销售银行"，"销售代码"->"发行机构销售代码"）
  5. 导出字段顺序规范（ID字段 -> 基础库字段 -> 货架数据字段 -> 其他货架相关数据）
  6. 数据范围控制（严格限定 2026-07-13 至 2026-07-17）
  7. 分 sheet 检查报告（每个 sheet 单独检查后合并，汇总 sheet 不纳入检查）
  8. 收益率检查逻辑优化（展示收益率字段自动豁免 R018 重新率检查）

v3.1.0 4 项优化：
  1. 导出概览页结构优化（新增"导出概览"Sheet，删除汇总页 6c 异常情况模块，统计 sheet 页数量）
  2. 数据完整性补充（关联 lh_cal_wealth_classification 表修正投资性质，翻译失败回退原始值）
  3. 字段值转义处理（是否初始份额 0/1 -> 否/是，使用 _label_with_fallback 元素级回退）
  6. 收益率统计日期显示调整（"统计日期" -> "货架统计日期"，对齐 APP 货架数据语义）

v3.2.0 集成共享模块与字段标准化：
  - 集成 shelf_data_utils 共享模块（classify_yield_type / apply_conditional_yield_range /
    label_with_fallback / yes_no_fallback / RAISING_CURRENCY_LOCAL_MAP / DAILY_PRODUCT_EXPORT_FIELDS）
  - 字段名称标准化（收益率取值 -> 展示收益率，收益率类型(原始) -> 展示收益率类型）
  - 新增展示收益率分类字段（使用 classify_yield_type 统一分类）
  - 新增收益率上下限条件提取规则（仅当分类为"收益"时才提取，使用 apply_conditional_yield_range）
  - 新增实际募集情况说明字段（sub_actual_raising_statement）
  - 字段顺序规范化（ID -> 基础库 -> 货架数据 -> 销售状态 -> 展示收益率）

依据规范：
  - 规范 6/7/8/10/22/28/31/33/34/35/36
"""

__version__ = '1.0.0'

import importlib.util
import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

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
import kb_path  # noqa: E402

import pandas as pd
import mydb_module as mm
import my_log

# ============================================================
# 依赖模块导入
# ============================================================

# 优化 3：集成 extract_numbers 标准化收益率提取
from data_extraction_utils import (
    extract_yield_range,
    query_by_ids,
    apply_yes_no_columns,
)
from field_value_maps import FIELD_VALUE_MAPS, apply_local_value_map

# 保留 log_confirm_audit 审计日志（优化 1：移除 confirm_before_export，简化流程）
from export_confirmation import log_confirm_audit
from path_manager import resolve_export_dir, resolve_export_path, resolve_check_path

# 优化 4：集成 cross_db_join 模块
from cross_db_join import (
    CrossDbJoinExecutor,
    CrossDbJoinSpec,
)

# 集成货架数据共享工具模块
from shelf_data_utils import (
    classify_yield_type,
    apply_conditional_yield_range,
    label_with_fallback as _label_with_fallback,
    yes_no_fallback as _yes_no_fallback,
    RAISING_CURRENCY_LOCAL_MAP,
    DAILY_PRODUCT_EXPORT_FIELDS,
)
from check_report_runtime import generate_shelf_check_report_bundle
from export_overview import generate_shelf_export_overview
from export_summary import generate_shelf_summary_sheet, select_delivery_sheet_names


# ============================================================
# 任务常量
# ============================================================

# 目标银行（v3.2：不得在代码内默认机构；由调用方按用户提示词/确认项显式传入）
# 结构：[{'name': '银行简称', 'aliases': ['全称', ...]}, ...]
TARGET_BANKS = []

# 优化 6：数据范围控制（业务固定窗口，CLI 可通过 --date-start/--date-end 覆盖）
# 默认值是任务特定的业务窗口，调用方可在命令行覆盖
DATE_START = '2026-07-13'
DATE_END = '2026-07-17'

# 数据库连接 key（APP 货架表实际存储在基础数据库中，经实际探测确认）
APP_DB_KEY = 'lh_dc_wealth_investment'   # APP 货架表所在库
BASE_DB_KEY = 'lh_dc_wealth_investment'  # 基础库所在库（同一库）

# 优化 3：收益率提取策略（用于排序的代表值）
YIELD_SORT_STRATEGY = 'lower'  # 'lower' / 'upper' / 'mid'

# 默认导出名称（优化 1：export_name 参数默认值）
DEFAULT_EXPORT_NAME = 'APP每日货架全量导出'


# ============================================================
# 步骤 1：查询目标银行的 org_id
# ============================================================

def resolve_bank_org_ids(db, logger=None):
    """通过 org_name 精确匹配查询目标银行的 org_id（目标银行由 TARGET_BANKS 显式给定）

    使用精确匹配（=）避免匹配到子公司，如"工商银行（亚洲）"。

    Args:
        db: CMyDb 数据库连接
        logger: 日志对象

    Returns:
        List[Dict]: [{'name': '上海银行', 'org_id': 490, 'org_name': '上海银行'}]
    """
    results = []
    for bank in TARGET_BANKS:
        found = None
        aliases = bank.get('aliases') or [bank['name']]
        for alias in aliases:
            # 规范 8：valid=1 过滤；使用精确匹配避免子公司干扰
            sql = (
                f"SELECT id, org_name FROM lh_dc_wealth_org "
                f"WHERE valid = 1 AND org_name = '{alias}' LIMIT 1"
            )
            if logger:
                logger.info(f'[银行解析] {bank["name"]} 精确匹配 {alias}')
            r = db.read_data(sql)
            if r:
                found = {'name': bank['name'], 'org_id': r[0]['id'], 'org_name': r[0]['org_name']}
                break
        if found:
            results.append(found)
            if logger:
                logger.info(f'  -> 命中: org_id={found["org_id"]}, org_name={found["org_name"]}')
        else:
            if logger:
                logger.warn(f'  -> 未命中: {bank["name"]}')
    return results


# ============================================================
# 步骤 2：提取每日产品表数据（优化 5：不再按 app_product_id 去重）
# ============================================================

def query_app_daily_products(db, org_id, date_start, date_end, logger=None):
    """查询指定银行在日期范围内的 APP 每日产品数据

    优化 5：不按 app_product_id 去重，保留所有 (capture_date, app_product_id) 记录，
    以支持指定日期范围内的全量导出。

    优化 6：严格限定日期范围 date_start ~ date_end。

    Args:
        db: CMyDb 数据库连接
        org_id: 银行机构 id
        date_start: 起始日期 YYYY-MM-DD
        date_end: 结束日期 YYYY-MM-DD
        logger: 日志对象

    Returns:
        DataFrame: 包含所有日期的原始记录
    """
    cols = (
        'capture_date, app_product_id, app_name, sale_org_id, sale_agency, '
        'sale_name, sale_status, sale_status_std, '
        'shelf_yield, shelf_yield_type, num_of_purchase, issue_org_id, '
        'issue_agency, sub_id, issue_org_sale_code, product_code'
    )
    # 规范 8/10：valid=1 过滤，利用索引
    # 优化 6：严格限定日期范围
    sql = (
        f"SELECT {cols} FROM lh_dc_wealth_app_daily_product_data "
        f"WHERE valid = 1 "
        f"AND sale_org_id = {org_id} "
        f"AND capture_date >= '{date_start}' "
        f"AND capture_date <= '{date_end}'"
    )
    if logger:
        logger.info(f'[每日产品] 查询 org_id={org_id}, 日期范围={date_start}~{date_end}')
    r = db.read_data(sql)
    df = pd.DataFrame(r) if r else pd.DataFrame()
    if logger:
        logger.info(f'  原始记录: {len(df)} 行（保留全部日期，不去重）')
    return df


# ============================================================
# 步骤 3：关联 APP 产品汇总表补全产品信息
# ============================================================

def enrich_product_info(app_db, df, logger=None):
    """通过 app_product_id 关联 lh_dc_wealth_app_product_data 补全信息

    Args:
        app_db: APP 数据库连接
        df: 源 DataFrame
        logger: 日志对象

    Returns:
        DataFrame: 补全后的 DataFrame
    """
    if df.empty:
        return df
    app_product_ids = df['app_product_id'].dropna().astype(str).unique().tolist()
    if not app_product_ids:
        return df

    if logger:
        logger.info(f'[产品汇总] 关联 {len(app_product_ids)} 个 app_product_id')
    df_product = query_by_ids(
        app_db, 'lh_dc_wealth_app_product_data', app_product_ids, 'app_product_id',
        batch_size=500,
        extra_cols='app_product_id, sale_name, issue_agency, sub_id, product_code',
        where='valid = 1',
        use_log=logger,
    )
    if df_product is None or df_product.empty:
        return df

    # 重命名避免冲突
    df_product = df_product.rename(columns={
        'sale_name': 'app_prod_sale_name',
        'issue_agency': 'app_prod_issue_agency',
        'sub_id': 'app_prod_sub_id',
        'product_code': 'app_prod_product_code',
    })
    df = df.merge(
        df_product[['app_product_id', 'app_prod_sale_name', 'app_prod_issue_agency',
                    'app_prod_sub_id', 'app_prod_product_code']],
        on='app_product_id', how='left',
    )
    return df


# ============================================================
# 步骤 4：关联基础库产品信息（优化 2：扩展字段列表 + 优化 4：cross_db_join 集成）
# ============================================================

def enrich_base_library_info(df, logger=None):
    """关联基础库产品信息（子产品表、母产品表、机构表）

    优化 2：对齐基础库默认 20 字段列表，扩展关联字段：
      - 子产品表(lh_dc_wealth_sub_product)：
        sub_product_name, sale_code, internal_rating, actual_start_date,
        actual_end_date, min_holding_period, main_flag, is_initial, product_id
        （移除 product_revenue_type）
      - 母产品表(lh_dc_wealth_product)：
        product_name(新增), raising_type, raising_currency, open_type,
        is_multi_share(新增), org_id
        （移除 oper_pattern, product_status）
      - 机构表(lh_dc_wealth_org)：
        org_name, org_abbreviation(新增), bank_classification(新增)

    Args:
        df: 源 DataFrame（需包含 sub_id 列）
        logger: 日志对象

    Returns:
        DataFrame: 关联基础库信息后的 DataFrame
    """
    if df is None or df.empty:
        return df

    # 1. 关联子产品表（通过 sub_id）
    spec_sub = CrossDbJoinSpec(
        source_col='sub_id',
        target_db_key=BASE_DB_KEY,
        target_table='lh_dc_wealth_sub_product',
        target_fields=[
            'sub_id', 'sub_product_name', 'sale_code', 'internal_rating',
            'actual_start_date', 'actual_end_date', 'actual_raising_statement',
            'min_holding_period', 'main_flag', 'is_initial', 'product_id',
        ],
        field_prefix='sub_',
        extra_where='valid = 1',
    )

    # 2. 关联母产品表（通过 product_id，注意此时 product_id 来自子产品表，列名为 sub_product_id）
    # 优化 2：新增 product_name, is_multi_share；移除 oper_pattern, product_status
    spec_product = CrossDbJoinSpec(
        source_col='sub_product_id',
        target_db_key=BASE_DB_KEY,
        target_table='lh_dc_wealth_product',
        target_fields=[
            'product_id', 'product_name', 'raising_type', 'raising_currency',
            'open_type', 'is_multi_share', 'org_id',
        ],
        target_col='product_id',  # 母产品表通过 product_id 关联（非 source_col 同名）
        field_prefix='product_',
        extra_where='valid = 1',
    )

    # 3. 关联机构表（通过 issue_org_id 获取发行机构名称和类型）
    # 优化 2：新增 org_abbreviation, bank_classification
    # 注意：APP 表 issue_org_id 是 varchar，org 表 id 是 int，需统一类型
    if 'issue_org_id' in df.columns:
        df['issue_org_id'] = pd.to_numeric(df['issue_org_id'], errors='coerce')
    spec_org = CrossDbJoinSpec(
        source_col='issue_org_id',
        target_db_key=BASE_DB_KEY,
        target_table='lh_dc_wealth_org',
        target_fields=['id', 'org_name', 'org_abbreviation', 'bank_classification'],
        target_col='id',
        field_prefix='org_',
        extra_where='valid = 1',
    )

    # 4. 关联分类表（通过 product_id 获取投资性质）-- 优化 2a（v3.1.0）
    # 注意：此时 product_id 已通过子产品表关联，列名为 sub_product_id
    spec_classification = CrossDbJoinSpec(
        source_col='sub_product_id',
        target_db_key=BASE_DB_KEY,
        target_table='lh_cal_wealth_classification',
        target_fields=['product_id', 'investment_type', 'lh_secondary_classification1'],
        target_col='product_id',  # 分类表通过 product_id 关联（非 source_col 同名）
        field_prefix='classification_',
        extra_where='valid = 1',
    )

    executor = CrossDbJoinExecutor(logger=logger)
    try:
        df = executor.join_multiple(df, [spec_sub, spec_product, spec_org, spec_classification])
    finally:
        executor.close()

    if logger:
        logger.info(f'[基础库关联] 完成，当前列数: {len(df.columns)}')
    return df


# 募集币种本地映射兜底：使用 shelf_data_utils.RAISING_CURRENCY_LOCAL_MAP（共享模块统一管理）


def apply_dict_translations(df, db, logger=None):
    """手动应用字典翻译（优化 2：扩展字典翻译字段）

    对基础库关联得到的原始字段值进行字典翻译。
    使用 data_extraction_utils.apply_dict_labels_batch 查询字典表。

    优化 2 字典翻译映射：
      - sub_internal_rating -> internal_rating
      - product_raising_type -> raising_type
      - product_raising_currency -> raising_currency（新增）
      - product_open_type -> open_type
      - org_bank_classification -> bank_classification（新增）
    （移除 sub_product_revenue_type, product_oper_pattern, product_product_status）

    布尔字段转是/否：
      - sub_main_flag
      - sub_is_initial
      - product_is_multi_share（新增）

    Args:
        df: 源 DataFrame
        db: CMyDb 数据库连接
        logger: 日志对象

    Returns:
        DataFrame: 添加了 _label 后缀翻译列的 DataFrame
    """
    if df is None or df.empty:
        return df

    # 字典翻译映射：[(列名, 字典类型名), ...]
    # 字典类型名需在 lh_dc_wealth_constant_dict 表中注册
    dict_mappings = [
        ('sub_internal_rating', 'internal_rating'),
        ('sub_actual_raising_statement', 'actual_raising_statement'),
        ('product_raising_type', 'raising_type'),
        ('product_raising_currency', 'currency'),  # v3.2 修复：币种字典类型为 'currency'（非 'raising_currency'）
        ('product_open_type', 'open_type'),
        ('org_bank_classification', 'bank_classification'),
        # 优化 2a（v3.1.0）：投资性质字典翻译（关联 lh_cal_wealth_classification 表）
        ('classification_investment_type', 'investment_type'),
    ]

    # 布尔字段转是/否
    yes_no_cols = ['sub_main_flag', 'sub_is_initial', 'product_is_multi_share']

    # 优化 2b（v3.1.0）：逐个字段翻译，避免一个失败影响全部
    from data_extraction_utils import apply_dict_labels
    for source_col, dict_type in dict_mappings:
        if source_col not in df.columns:
            if logger:
                logger.warn(f'[字典翻译] 字段 {source_col} 不存在，跳过')
            continue
        try:
            df = apply_dict_labels(df, db, dict_type, source_col, use_log=logger)
        except Exception as e:
            if logger:
                logger.warn(f'[字典翻译] {source_col} 翻译失败: {e}')

    # 募集币种兜底逻辑：字典表无数据（翻译后全为空）时使用本地映射补充
    # 背景：lh_dc_wealth_constant_dict 表中 dict_type='raising_currency' 无数据
    if 'product_raising_currency_label' in df.columns and 'product_raising_currency' in df.columns:
        label_series = df['product_raising_currency_label']
        # 检查翻译后是否全为空/NaN（字符串形式的全空也判定为空）
        is_all_empty = label_series.isna().all() or (
            label_series.astype(str).str.strip() == ''
        ).all()
        if is_all_empty:
            if logger:
                logger.warn('[字典翻译] product_raising_currency 字典表无数据，使用本地映射补充')
            # 构建兼容 '2' 和 '2.0' 两种形式的映射（tinyint 读取后可能为 float）
            local_compat = {}
            for k, v in RAISING_CURRENCY_LOCAL_MAP.items():
                local_compat[k] = v
                local_compat[f'{k}.0'] = v
            df['product_raising_currency_label'] = df['product_raising_currency'].astype(str).map(local_compat)
            if logger:
                filled = df['product_raising_currency_label'].notna().sum()
                logger.info(f'  本地映射补充 {filled} 条募集币种')

    # 布尔字段逐个翻译
    for col in yes_no_cols:
        if col not in df.columns:
            continue
        try:
            df = apply_yes_no_columns(df, [col])
        except Exception as e:
            if logger:
                logger.warn(f'[布尔翻译] {col} 翻译失败: {e}')

    return df

# ============================================================
# 步骤 7：构建最终导出 DataFrame（优化 4/5：字段标准化 + 顺序规范）
# ============================================================

def build_export_df(df_full, bank_name):
    """构建 APP 每日货架全量导出 DataFrame。

    优化 4：字段名称标准化
      - '银行' -> '销售银行'
      - '销售代码' -> '发行机构销售代码'
      - 'APP渠道' -> '销售渠道'
      - '数据日期' -> '统计日期'（v3.1.0 优化 6 进一步改为 '货架统计日期'）

    优化 5：导出字段顺序规范
      1. ID 字段（产品ID、子产品ID、App产品ID）
      2. 基础库基础字段（登记编码、发行机构销售代码、母产品名称、子产品名称等，对齐默认 20 字段列表）
      3. 货架数据字段（销售银行、销售渠道、货架统计日期、代销机构销售代码、App产品名称）
      4. 其他货架相关数据（展示收益率取值、展示收益率下限/上限、展示收益率类型、销售状态）

    优化 2：基础库字段校验
      - 移除：产品状态、产品收益类型、是否首期
      - 新增：母产品名称、发行机构类型、投资性质、投资性质二级、募集币种、是否多份额、子产品主标识

    v3.1.0 优化：
      - 2a：投资性质/投资性质二级关联 lh_cal_wealth_classification 表
      - 2b：开放类型/募集币种/是否多份额/子产品主标识 翻译失败时元素级回退到原始值（_label_with_fallback）
      - 3：是否初始份额 0/1 -> 否/是（apply_yes_no_columns + _label_with_fallback）
      - 6：'统计日期' -> '货架统计日期'（对齐 APP 货架数据 capture_date 语义）

    优化 8：收益率检查逻辑
      导出的收益率字段为"展示收益率下限（%）"/"展示收益率上限（%）"，属于展示收益率数据。
      R018 规则会自动识别并跳过展示收益率数据的重新率检查。

    Args:
        df_full: 全量 DataFrame
        bank_name: 银行名称

    Returns:
        DataFrame: 最终导出 DataFrame（即使输入为空也带完整列名，确保 Excel 表头写入）
    """
    _EXPORT_COLUMNS = list(DAILY_PRODUCT_EXPORT_FIELDS) + ['展示收益率']

    if df_full is None or df_full.empty:
        return pd.DataFrame(columns=_EXPORT_COLUMNS)

    df_full = df_full.copy()

    # 统一货架统计日期为 date 类型（对齐 export_shelf_data.py 的处理方式）
    if 'capture_date' in df_full.columns:
        df_full['capture_date'] = pd.to_datetime(df_full['capture_date'], errors='coerce').dt.date

    # app_product_id 空值校验
    if 'app_product_id' in df_full.columns and df_full['app_product_id'].isna().any():
        empty_count = df_full['app_product_id'].isna().sum()
        import warnings
        warnings.warn(f'app_product_id 有 {empty_count} 个空值，可能影响数据追溯')

    # 销售状态转义（规范 7）
    if 'sale_status_std' in df_full.columns:
        df_full = apply_local_value_map(
            df_full, 'sale_status_std',
            FIELD_VALUE_MAPS.get('sale_status_std', {}), '销售状态',
        )

    # 优化 5：按规范顺序构建导出字段
    # 预计算展示收益率分类（统一使用 shelf_data_utils.classify_yield_type）
    yield_type_raw = df_full.get('shelf_yield_type', '')
    if hasattr(yield_type_raw, 'apply'):
        yield_category = classify_yield_type(yield_type_raw)
    else:
        yield_category = ''

    # 条件提取收益率上下限（仅当分类为"收益"时才提取）
    raw_yield = df_full.get('shelf_yield', '')
    if hasattr(raw_yield, 'apply'):
        yield_range = raw_yield.apply(extract_yield_range)
        yield_lower_raw = yield_range.apply(lambda item: item[0] if item else None)
        yield_upper_raw = yield_range.apply(lambda item: item[1] if item else None)
    else:
        yield_range = extract_yield_range(raw_yield)
        yield_lower_raw = yield_range[0] if yield_range else None
        yield_upper_raw = yield_range[1] if yield_range else None
    if hasattr(yield_lower_raw, 'where') and hasattr(yield_category, '__eq__'):
        yield_lower, yield_upper = apply_conditional_yield_range(
            yield_lower_raw, yield_upper_raw, yield_category
        )
    else:
        yield_lower = yield_lower_raw
        yield_upper = yield_upper_raw

    out = pd.DataFrame({
        # 1. ID 字段
        '产品ID': df_full.get('sub_product_id', ''),
        '子产品ID': df_full.get('sub_id', ''),
        'App产品ID': df_full['app_product_id'],

        # 2. 基础库基础字段（对齐默认 21 字段列表，含实际募集情况说明）
        '登记编码': df_full.get('product_code', df_full.get('app_prod_product_code', '')),
        '发行机构销售代码': df_full.get('sub_sale_code', ''),
        '母产品名称': df_full.get('product_product_name', ''),
        '子产品名称': df_full.get('sub_sub_product_name', ''),
        '发行机构类型': df_full.get('org_bank_classification_label', ''),
        # v3.2.1 修复：发行机构使用机构简称（org_abbreviation），与基础信息模块保持一致
        #   优先取机构简称，回退机构全称，再回退 APP 表原始机构名
        '发行机构': df_full.get('org_org_abbreviation', df_full.get('org_org_name', df_full.get('issue_agency', ''))),
        '募集方式': _label_with_fallback(df_full, 'product_raising_type_label', 'product_raising_type'),
        '产品实际成立日期': df_full.get('sub_actual_start_date', ''),
        '产品实际结束日期': df_full.get('sub_actual_end_date', ''),
        '实际募集情况说明': df_full.get('sub_actual_raising_statement_label',
                              df_full.get('sub_actual_raising_statement', '')),
        '风险等级': df_full.get('sub_internal_rating_label',
                              df_full.get('sub_internal_rating', '')),
        '投资性质': df_full.get('classification_investment_type_label',
                              df_full.get('classification_investment_type', '')),
        '投资性质二级': df_full.get('classification_lh_secondary_classification1', ''),
        '开放类型': _label_with_fallback(df_full, 'product_open_type_label', 'product_open_type'),
        '募集币种': _label_with_fallback(df_full, 'product_raising_currency_label', 'product_raising_currency'),
        '最短持有期限（天）': df_full.get('sub_min_holding_period', ''),
        '是否初始份额': _yes_no_fallback(df_full, 'sub_is_initial_label', 'sub_is_initial'),
        '是否多份额': _yes_no_fallback(df_full, 'product_is_multi_share_label', 'product_is_multi_share'),
        '子产品主标识': _yes_no_fallback(df_full, 'sub_main_flag_label', 'sub_main_flag'),

        # 3. 货架数据字段（v2.1.5 修复：销售银行用 detail 表的 sale_agency 字段）
        '销售银行': df_full.get('sale_agency', bank_name) if 'sale_agency' in df_full.columns else bank_name,
        '销售渠道': df_full.get('app_name', ''),
        '货架统计日期': df_full.get('capture_date', ''),
        '代销机构销售代码': df_full.get('issue_org_sale_code', ''),
        'App产品名称': df_full.get('sale_name', df_full.get('app_prod_sale_name', '')),

        # 4. 销售状态（字段转义处理）
        '销售状态': df_full.get('销售状态', ''),

        # 5. 展示收益率相关字段
        '展示收益率类型': df_full.get('shelf_yield_type', ''),
        '展示收益率分类': yield_category,
        '展示收益率下限（%）': yield_lower,
        '展示收益率上限（%）': yield_upper,

        # 6. 全量展示字段
        '展示收益率': df_full.get('shelf_yield', ''),
    })

    return out


def build_summary_sheet(ws, all_sheets, summary_rows, target_banks,
                        target_date_start, target_date_end, logger=None):
    """构建增强汇总 Sheet（优化 6，v3.1.0 移除 6c 异常情况模块）

    包含 3 个结构化内容模块（v3.1.0 起移除 6c 异常情况概述）：
      6a. 关键统计指标：各银行全量导出记录的最高/最低/平均/中位数收益率
      6b. 数据分布分析：收益率区间分布表（3%以下 / 3-4% / 4-5% / 5-8% / 8%以上）
      6d. 趋势变化说明：各银行每日导出记录数变化 / 收益率均值每日变化趋势

    Args:
        ws: openpyxl Worksheet
        all_sheets: Dict[sheet_name, DataFrame] 各银行导出数据
        summary_rows: List[Dict] 各银行汇总行
        target_banks: 目标银行列表
        target_date_start: 起始日期
        target_date_end: 结束日期
        logger: 日志对象
    """
    delivery_sheet_names = select_delivery_sheet_names(
        all_sheets,
        excluded_sheet_names={'汇总', '导出概览', '检查报告'},
    )
    delivery_sheets = {
        sheet_name: all_sheets[sheet_name]
        for sheet_name in delivery_sheet_names
    }

    # ---------- 6a. 关键统计指标 ----------
    headers_6a = ['银行', '记录数', '最高(%)', '最低(%)', '平均(%)', '中位数(%)']
    data_6a = []
    for sheet_name, df_sheet in delivery_sheets.items():
        if df_sheet is None or df_sheet.empty:
            continue
        if '展示收益率下限（%）' not in df_sheet.columns:
            continue
        # 使用收益率下限作为统计基准
        vals = pd.to_numeric(df_sheet['展示收益率下限（%）'], errors='coerce').dropna()
        if len(vals) == 0:
            continue
        data_6a.append([
            sheet_name, len(vals),
            round(float(vals.max()), 2),
            round(float(vals.min()), 2),
            round(float(vals.mean()), 2),
            round(float(vals.median()), 2),
        ])
    # ---------- 6b. 数据分布分析 ----------
    headers_6b = ['收益率区间', '记录数', '占比(%)']
    bins_6b = [
        ('3%以下', lambda v: v < 3),
        ('3-4%', lambda v: 3 <= v < 4),
        ('4-5%', lambda v: 4 <= v < 5),
        ('5-8%', lambda v: 5 <= v < 8),
        ('8%以上', lambda v: v >= 8),
    ]
    data_6b = []
    total_count = 0
    bin_counts = {label: 0 for label, _ in bins_6b}
    for _, df_sheet in delivery_sheets.items():
        if df_sheet is None or df_sheet.empty:
            continue
        if '展示收益率下限（%）' not in df_sheet.columns:
            continue
        vals = pd.to_numeric(df_sheet['展示收益率下限（%）'], errors='coerce').dropna()
        for label, cond in bins_6b:
            cnt = int(sum(cond(v) for v in vals))
            bin_counts[label] += cnt
            total_count += cnt
    for label, _ in bins_6b:
        cnt = bin_counts[label]
        ratio = round(cnt / total_count * 100, 2) if total_count > 0 else 0
        data_6b.append([label, cnt, ratio])

    # ---------- 6c. 异常情况概述 ----------
    # 优化 1b（v3.1.0）：移除 6c 异常情况概述模块
    # 原模块包含收益率异常值清单（>10% 或 <0%）、app_product_id 空值统计、shelf_yield 空值率
    # v3.1.0 起该模块已删除，异常情况改由数据检查报告（R0xx 规则）覆盖

    # ---------- 6d. 趋势变化说明 ----------
    headers_6d = ['银行', '货架统计日期', '导出记录数', '平均展示收益率下限(%)']
    data_6d = []
    for sheet_name, df_sheet in delivery_sheets.items():
        if df_sheet is None or df_sheet.empty:
            continue
        # 优化 6（v3.1.0）：原"统计日期"已改为"货架统计日期"
        if '货架统计日期' not in df_sheet.columns:
            continue
        for date, group in df_sheet.groupby('货架统计日期'):
            vals = (
                pd.to_numeric(group['展示收益率下限（%）'], errors='coerce').dropna()
                if '展示收益率下限（%）' in group.columns else pd.Series(dtype=float)
            )
            data_6d.append([
                sheet_name, date,
                len(group), round(float(vals.mean()), 2) if len(vals) > 0 else '',
            ])

    title_rows = [
        f'{len(target_banks)} 家银行 APP 每日货架全量导出汇总（{target_date_start} ~ {target_date_end}）',
        f'生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
        f'目标银行: {", ".join(b["name"] for b in target_banks)}',
        f'日期范围: {target_date_start} ~ {target_date_end}',
        '筛选规则: 按银行范围与日期范围全量导出，不限制收益率类型，不限制排名',
        f'收益率排序策略: {YIELD_SORT_STRATEGY}（代表值取值方式）',
    ]
    section_blocks = [
        {
            'title': '【6a】关键统计指标：各银行全量收益率统计',
            'headers': headers_6a,
            'rows': data_6a,
        },
        {
            'title': '【6b】数据分布分析：收益率区间分布表',
            'headers': headers_6b,
            'rows': data_6b,
        },
        {
            'title': '【6d】趋势变化说明：各银行每日导出记录数与收益率均值变化',
            'headers': headers_6d,
            'rows': data_6d,
        },
    ]
    base_summary_block = {
        'title': '【基础汇总】各银行全量导出数量统计',
        'headers': ['银行', '导出记录数', '原始记录数'],
        'rows': [
            [r.get('银行', ''), r.get('导出记录数', 0), r.get('原始记录数', 0)]
            for r in summary_rows
        ],
    }

    return generate_shelf_summary_sheet(
        ws=ws,
        title_rows=title_rows,
        section_blocks=section_blocks,
        base_summary_block=base_summary_block,
    )


# ============================================================
# 步骤 8b：导出概览 Sheet（优化 1a，v3.1.0）
# ============================================================

def build_overview_sheet(ws, export_name, timestamp, target_banks,
                        date_start, date_end, customer_sheet_count,
                        total_records=None,
                        org_scope=None, stats_date=None,
                        output_result_path=None, overview_result_path=None,
                        logger=None, wb=None, output_path='',
                        df_summary=None):
    """通过共享包装器生成 APP 每日货架全量导出概览。

    兼容历史调用方式：允许旧代码继续传入 `ws`，但实际概览内容统一委托
    `generate_shelf_export_overview()` 生成，避免本地重复维护。
    """
    del overview_result_path, logger

    workbook = wb or (ws.parent if ws is not None else None)
    bank_names = ', '.join(b['name'] for b in target_banks)
    resolved_org_scope = org_scope or bank_names
    resolved_stats_date = stats_date or f'{date_start} ~ {date_end}'
    resolved_output_path = output_path or output_result_path or os.path.abspath(
        f'{export_name}_导出.xlsx'
    )
    summary_df = df_summary if df_summary is not None else pd.DataFrame(
        index=range(total_records or 0)
    )

    return generate_shelf_export_overview(
        wb=workbook,
        output_path=resolved_output_path,
        export_name=export_name,
        df_summary=summary_df,
        org_scope=resolved_org_scope,
        stats_date=resolved_stats_date,
        data_source='APP货架数据表（lh_dc_wealth_app_daily_product_data）',
        base_join_desc='子产品表、母产品表、机构表、分类表',
        sheet_count=customer_sheet_count,
        total_records=total_records,
        date_range=f'{date_start} ~ {date_end}',
        filter_rule='按银行范围与日期范围全量导出，不限制收益率类型，不限制排名',
        export_scope='指定日期范围内的每日货架全量产品',
        date_method='latest_before',
        extra_info={
            '生成时间': timestamp,
            '目标银行': resolved_org_scope,
            '导出内容说明': (
                f'本次导出包含{len(target_banks)}家银行手机银行APP渠道在'
                f'{date_start}至{date_end}期间展示的理财产品全量数据。'
                '导出结果包含基础库产品基本信息（21个默认字段，含实际募集情况说明）'
                '和货架数据（展示收益率、销售状态等）。'
            ),
        },
    )


# ============================================================
# 步骤 8-9：数据检查报告共享包装器
# ============================================================

def build_check_report_bundle(*, xlsx_path, export_dir, export_name, timestamp,
                              all_sheets, customer_sheet_count,
                              target_date_start, target_date_end, logger=None,
                              requirement_spec=None):
    """构建 APP 每日货架全量导出的检查报告包并委托共享运行时执行。"""
    bank_names = ', '.join(b['name'] for b in TARGET_BANKS)
    basic_info_rows = [
        ('导出名称', export_name),
        ('日期范围', f'{target_date_start} ~ {target_date_end}'),
        ('目标银行', bank_names),
        ('数据来源', 'APP货架数据表（lh_dc_wealth_app_daily_product_data）'),
        ('基础库关联', '子产品表、母产品表、机构表、分类表'),
        ('导出范围', '指定日期范围内的每日货架全量产品'),
        ('筛选规则', '按银行范围与日期范围全量导出，不限制收益率类型，不限制排名'),
        ('检查范围', f'{len(all_sheets)} 个 sheet（排除汇总表和导出概览）'),
        ('sheet页数量', str(customer_sheet_count)),
    ]

    # 未传入 requirement_spec 时，用确认参数构造检查上下文，
    # 避免检查报告从数据自动推导出错误的统计日期/存续/机构范围元数据。
    if not requirement_spec:
        requirement_spec = {
            'task_category': '货架数据',
            'export_source': 'APP货架数据表（lh_dc_wealth_app_daily_product_data）',
            'overview_config': {
                'product_dimension': 'sub',
                'date_method': 'latest_before',
                'survival_type': 'no_filter',
                'target_date': f'{target_date_start} ~ {target_date_end}',
                'lookback_start_date': target_date_start,
                'org_scope': bank_names,
            },
            'product_scope': {
                'target_date': target_date_end,
                'survival_type': 'no_filter',
                'survival_date_range': [target_date_start, target_date_end],
                'dimension': 'sub',
                'org_scope': bank_names,
                'task_category': '货架数据',
                'export_source': 'APP货架数据表（lh_dc_wealth_app_daily_product_data）',
            },
            'uniqueness_fields': ['登记编码', '销售银行', '代销机构销售代码'],
            'uniqueness_dimension': 'sub',
            'uniqueness_composite_enabled': False,
        }

    return generate_shelf_check_report_bundle(
        xlsx_path=xlsx_path,
        export_dir=export_dir,
        export_name=export_name,
        timestamp=timestamp,
        all_sheets=all_sheets,
        basic_info_rows=basic_info_rows,
        excluded_sheet_names={'汇总'},
        requirement_spec=requirement_spec,
        logger=logger,
    )


# ============================================================
# 主流程
# ============================================================

def main(export_name=DEFAULT_EXPORT_NAME,
         target_date_start=DATE_START, target_date_end=DATE_END,
         interactive=False, banks=None):
    """主流程

    完整执行 8 项优化（v3.0.0）+ 4 项优化（v3.1.0）：

    v3.0.0 8 项系统性优化：
      1. 文件路径与命名规范（相对路径 ./examples/{export_name}/）
      2. 基础库字段校验（对齐默认 20 字段列表）
      3. 收益率上限降级处理（校验日志）
      4. 字段名称标准化
      5. 导出字段顺序规范
      6. 数据范围控制（严格限定 2026-07-13 至 2026-07-17）
      7. 分 sheet 检查报告
      8. 收益率检查逻辑优化（展示收益率字段豁免 R018）

    v3.1.0 4 项优化：
      1. 导出概览页结构优化（新增"导出概览"Sheet + 删除汇总页 6c + sheet 页数量统计）
      2. 数据完整性补充（关联分类表修正投资性质 + 翻译失败回退原始值）
      3. 字段值转义处理（是否初始份额 0/1 -> 否/是）
      6. 收益率统计日期显示调整（"统计日期" -> "货架统计日期"）

    v3.2.0 集成共享模块与字段标准化：
      - 集成 shelf_data_utils 共享模块
      - 字段名称标准化（收益率取值->展示收益率，收益率类型(原始)->展示收益率类型）
      - 新增展示收益率分类字段（classify_yield_type）
      - 新增收益率上下限条件提取规则（apply_conditional_yield_range）
      - 新增实际募集情况说明字段
      - 字段顺序规范化

    Args:
        export_name: 本次导出名称（作为输出文件夹名）
        target_date_start: 起始日期 YYYY-MM-DD
        target_date_end: 结束日期 YYYY-MM-DD
        interactive: 是否交互模式（保留参数，不再调用 confirm_before_export）

    Returns:
        Optional[str]: 导出文件路径，失败返回 None
    """
    if not banks:
        raise ValueError(
            '机构范围未指定：必须显式传入 banks（来自用户提示词或确认项），'
            '代码不提供默认银行清单'
        )
    global TARGET_BANKS
    TARGET_BANKS = list(banks)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    logger = my_log.MyLogger(name=f'app_daily_products_v1_{timestamp}')

    logger.info('=' * 70)
    logger.info(f'APP 每日货架全量导出 v{__version__}: {target_date_start} ~ {target_date_end}')
    logger.info(f'本次导出名称: {export_name}')
    logger.info(f'目标银行: {", ".join(b["name"] for b in TARGET_BANKS)}')
    logger.info(f'收益率排序策略: {YIELD_SORT_STRATEGY}')
    logger.info('=' * 70)

    # ============================================================
    # 优化 1：文件路径与命名规范（统一路径管理）
    # ============================================================
    # 导出路径统一委托 path_manager 构造
    # 导出名称已通过 AskUserQuestion 确认（在脚本外完成）
    # 不再调用 confirm_before_export（简化流程，AskUserQuestion 已确认导出名称）
    # 保留 log_confirm_audit 审计日志
    EXPORT_DIR = resolve_export_dir(export_name)
    EXPORT_XLSX = resolve_export_path(export_name, f'{export_name}_导出_{timestamp}.xlsx')
    CHECK_REPORT = resolve_check_path(export_name, f'{export_name}_检查_{timestamp}.md')

    # 审计配置
    audit_config = {
        'product_dimension': 'sub',
        'target_date': f'{target_date_start}~{target_date_end}',
        'org_scope': f'{len(TARGET_BANKS)} 家银行（{", ".join(b["name"] for b in TARGET_BANKS[:3])}等）',
        'export_scope': '按银行范围与日期范围全量导出，不限制收益率类型，不限制排名',
        'data_source': 'APP数据库（lh_dc_wealth_investment）',
        'yield_sort_strategy': YIELD_SORT_STRATEGY,
        'export_name': export_name,
        'export_xlsx_path': EXPORT_XLSX,
        'check_report_path': CHECK_REPORT,
    }

    logger.info(f'输出目录: {EXPORT_DIR}')
    logger.info(f'导出文件: {EXPORT_XLSX}')
    logger.info(f'检查报告: {CHECK_REPORT}')

    log_confirm_audit('app_daily_products_confirm', 'confirmed', audit_config)

    # 确保输出目录存在
    os.makedirs(EXPORT_DIR, exist_ok=True)

    # 连接数据库
    app_db = mm.CMyDb(dbname=APP_DB_KEY)
    app_db.connect_db()
    base_db = mm.CMyDb(dbname=BASE_DB_KEY)
    base_db.connect_db()

    try:
        # Step 1: 解析目标银行 org_id
        logger.info(f'[Step 1] 解析 {len(TARGET_BANKS)} 家目标银行 org_id')
        banks = resolve_bank_org_ids(base_db, logger=logger)
        if len(banks) < len(TARGET_BANKS):
            missing = set(b['name'] for b in TARGET_BANKS) - set(b['name'] for b in banks)
            logger.warn(f'仅解析到 {len(banks)}/{len(TARGET_BANKS)} 家银行，缺失: {missing}')
        logger.info(f'  解析结果: {[(b["name"], b["org_id"]) for b in banks]}')

        # Step 2-7: 逐家银行提取数据、关联基础库并构建全量导出
        logger.info('[Step 2-7] 逐家银行提取并构建每日货架全量导出数据')
        all_sheets = {}  # {sheet_name: DataFrame}
        summary_rows = []

        for bank in banks:
            bank_name = bank['name']
            org_id = bank['org_id']
            logger.info(f'--- 处理: {bank_name} (org_id={org_id}) ---')

            # 优化 6：查询每日产品表（严格限定日期范围，不再按 app_product_id 去重）
            df = query_app_daily_products(
                app_db, org_id, target_date_start, target_date_end, logger=logger,
            )
            if df.empty:
                logger.warn(f'  {bank_name} 无数据，跳过')
                summary_rows.append({
                    '银行': bank_name, '导出记录数': 0, '原始记录数': 0,
                })
                continue

            original_count = len(df)

            # 关联 APP 产品汇总表
            df = enrich_product_info(app_db, df, logger=logger)

            # 优化 2/4：关联基础库产品信息（cross_db_join，扩展字段列表）
            df = enrich_base_library_info(df, logger=logger)

            # 优化 2：手动应用字典翻译（扩展字典翻译字段）
            df = apply_dict_translations(df, base_db, logger=logger)

            # 构建全量导出 DataFrame（字段标准化 + 顺序规范）
            bank_combined = build_export_df(df, bank_name)
            sheet_name = bank_name[:28]  # Excel sheet 名长度限制 31
            all_sheets[sheet_name] = bank_combined

            summary_rows.append({
                '银行': bank_name,
                '导出记录数': len(bank_combined),
                '原始记录数': original_count,
            })

        # Step 8: 导出 Excel（优化 6：增强汇总 Sheet，v3.1.0：新增导出概览页）
        logger.info('[Step 8] 导出 Excel（含导出概览 + 全量汇总 Sheet）')
        xlsx_path = EXPORT_XLSX

        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment

        wb = Workbook()
        # 删除默认 sheet
        wb.remove(wb.active)

        # 优化 1a/1c（v3.1.0）：导出概览 Sheet（插入到第一个位置）
        # 交付客户的 sheet 页数量 = 1 个汇总 + N 个银行数据页
        # 不含：导出概览页、检查报告页、mysql拼接结果页
        customer_sheet_count = 1 + len(all_sheets)
        ws_overview = wb.create_sheet('导出概览', 0)  # 插入到第一个位置
        build_overview_sheet(
            ws_overview, export_name,
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            TARGET_BANKS, target_date_start, target_date_end,
            customer_sheet_count,
            total_records=sum(len(df) for df in all_sheets.values()),
            output_result_path=xlsx_path,
            logger=logger,
        )

        # 优化 6：增强汇总 Sheet（汇总 sheet 不纳入检查范围）
        ws_summary = wb.create_sheet('汇总')
        build_summary_sheet(
            ws_summary, all_sheets, summary_rows, TARGET_BANKS,
            target_date_start, target_date_end, logger=logger,
        )

        # 各银行 sheet（header 在第 1 行，便于检查模块读取）
        for sheet_name, df_sheet in all_sheets.items():
            ws = wb.create_sheet(sheet_name)

            # 表头（第 1 行）
            for j, col in enumerate(df_sheet.columns, start=1):
                cell = ws.cell(row=1, column=j, value=col)
                cell.font = Font(bold=True, color='FFFFFF')
                cell.fill = PatternFill('solid', fgColor='4472C4')
                cell.alignment = Alignment(horizontal='center')

            # 数据（第 2 行起）
            for i, row in enumerate(df_sheet.itertuples(index=False), start=2):
                for j, val in enumerate(row, start=1):
                    cell = ws.cell(row=i, column=j, value=val)
                    col_name = df_sheet.columns[j - 1]
                    # 数值列格式化
                    if col_name in ('展示收益率下限（%）', '展示收益率上限（%）') \
                            and isinstance(val, (int, float)):
                        cell.number_format = '0.00'
                    # 日期列格式化
                    date_cols = {'货架统计日期', '产品实际成立日期', '产品实际结束日期'}
                    if col_name in date_cols and val is not None:
                        cell.number_format = 'yyyy-mm-dd'

            # 列宽
            for j, col in enumerate(df_sheet.columns, start=1):
                try:
                    max_len = max(
                        len(str(col)),
                        df_sheet[col].astype(str).str.len().max() if len(df_sheet) > 0 else 0,
                    )
                except Exception:
                    max_len = len(str(col))
                col_letter = chr(64 + j) if j <= 26 else 'A'
                ws.column_dimensions[col_letter].width = min(max_len + 4, 30)

        # 写入 Excel 元数据（便于检查模块读取表头行）
        wb.properties.title = f'header_row=1;protocol_version=v3.2;generated_at={timestamp}'

        # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
        from disclaimer_sheet import add_disclaimer_sheet
        add_disclaimer_sheet(wb)

        wb.save(xlsx_path)

        # 输出统计
        total_records = sum(len(df) for df in all_sheets.values())
        print()
        print('=' * 70)
        print(f'导出完成（v{__version__}）')
        print('=' * 70)
        print(f'本次导出名称: {export_name}')
        print(f'输出目录: {os.path.abspath(EXPORT_DIR)}')
        print(f'输出文件: {os.path.abspath(xlsx_path)}')
        print(f'文件大小: {os.path.getsize(xlsx_path) / 1024:.2f} KB')
        # 优化 1c（v3.1.0）：sheet 页数量统计（交付客户页数，不含导出概览页/检查报告页）
        print(f'交付客户 Sheet 数: {customer_sheet_count}（含汇总 + {len(all_sheets)} 个银行数据页）')
        print(f'Excel 总 Sheet 数: {len(wb.sheetnames)}（含导出概览页）')
        print(f'总记录数: {total_records}')
        print()
        print('各银行导出记录数:')
        for row in summary_rows:
            print(f'  {row["银行"]}: 导出记录={row.get("导出记录数", 0)}, '
                  f'原始记录={row.get("原始记录数", 0)}')

        log_confirm_audit(
            'app_daily_products_complete', 'success', audit_config,
            result={'customer_sheets': customer_sheet_count,
                    'total_sheets': len(wb.sheetnames),
                    'records': total_records},
            output_path=xlsx_path,
        )

        # 优化 7：检查报告流程下沉到共享运行时
        logger.info('[Step 9] 执行共享检查报告流程（优化 7）')
        check_bundle = build_check_report_bundle(
            xlsx_path=xlsx_path,
            export_dir=EXPORT_DIR,
            export_name=export_name,
            timestamp=timestamp,
            all_sheets=all_sheets,
            customer_sheet_count=customer_sheet_count,
            target_date_start=target_date_start,
            target_date_end=target_date_end,
            logger=logger,
        )
        check_reports = check_bundle.get('check_reports', [])
        merged_report_path = check_bundle.get('merged_report_path')
        if check_reports and merged_report_path:
            logger.info(f'合并检查报告: {merged_report_path}')
            print(f'检查报告: {os.path.abspath(merged_report_path)}')
        else:
            logger.warn('无 sheet 检查报告生成')

        return xlsx_path

    except Exception as e:
        logger.error(f'导出失败: {e}')
        import traceback
        logger.error(traceback.format_exc())
        log_confirm_audit('app_daily_products_error', 'failed', audit_config, result=str(e))
        raise
    finally:
        try:
            app_db.condb.close()
            base_db.condb.close()
        except Exception as e:
            if logger:
                logger.warn(f'关闭数据库连接时异常: {e}')


# ============================================================
# 命令行入口
# ============================================================

if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description=f'APP 每日货架全量导出（v{__version__}；机构必填）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f'''
版本: v{__version__}
v3.0.0 8 项系统性优化：
  1. 文件路径与命名规范（相对路径 ./examples/{{export_name}}/）
  2. 基础库字段校验（对齐默认 20 字段列表）
  3. 收益率上限降级处理（校验日志）
  4. 字段名称标准化
  5. 导出字段顺序规范
  6. 数据范围控制（严格限定 2026-07-13 至 2026-07-17）
  7. 分 sheet 检查报告
  8. 收益率检查逻辑优化（展示收益率字段豁免 R018）

v3.1.0 4 项优化：
  1. 导出概览页结构优化（新增"导出概览"Sheet + 删除汇总页 6c + sheet 页数量统计）
  2. 数据完整性补充（关联分类表修正投资性质 + 翻译失败回退原始值）
  3. 字段值转义处理（是否初始份额 0/1 -> 否/是）
  6. 收益率统计日期显示调整（"统计日期" -> "货架统计日期"）

v3.2.0 集成共享模块与字段标准化：
  - 集成 shelf_data_utils 共享模块
  - 字段名称标准化（收益率取值->展示收益率，收益率类型(原始)->展示收益率类型）
  - 新增展示收益率分类字段（classify_yield_type）
  - 新增收益率上下限条件提取规则（apply_conditional_yield_range）
  - 新增实际募集情况说明字段
  - 字段顺序规范化

示例:
  python export_app_daily_products.py
  python export_app_daily_products.py --export-name 自定义导出名称
  python export_app_daily_products.py --date-start 2026-07-13 --date-end 2026-07-17
        ''',
    )
    parser.add_argument('--export-name', default=DEFAULT_EXPORT_NAME,
                        help=f'本次导出名称（作为输出文件夹名），默认 {DEFAULT_EXPORT_NAME}')
    parser.add_argument('--date-start', default=DATE_START,
                        help=f'起始日期 YYYY-MM-DD，默认 {DATE_START}')
    parser.add_argument('--date-end', default=DATE_END,
                        help=f'结束日期 YYYY-MM-DD，默认 {DATE_END}')
    parser.add_argument('--interactive', action='store_true',
                        help='交互模式（保留参数，不再调用 confirm_before_export）')
    parser.add_argument('--banks', nargs='+', required=True,
                        help='目标银行简称列表（必填，如 上海银行 浦发银行；不设默认机构）')
    parser.add_argument('--version', action='version',
                        version=f'export_app_daily_products v{__version__}')
    args = parser.parse_args()

    _banks = []
    for _n in args.banks:
        _aliases = [_n]
        if _n.endswith('银行'):
            _aliases.append(f'{_n}股份有限公司')
        _banks.append({'name': _n, 'aliases': _aliases})

    main(
        export_name=args.export_name,
        target_date_start=args.date_start,
        target_date_end=args.date_end,
        interactive=args.interactive,
        banks=_banks,
    )
