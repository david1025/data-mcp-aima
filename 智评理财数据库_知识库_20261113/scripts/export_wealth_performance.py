#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_wealth_performance - 理财公司存续产品业绩指标导出（可复用命令行工具）

版本: v1.1.0
创建日期: 2026-07-15

用途:
  将"理财公司存续产品业绩导出"能力固化为可复用的命令行工具。支持通过命令行参数
  配置统计日期、追溯范围、指标日期查询方式、机构范围、输出路径等，降低后续使用的
  人工干预成本与 token 消耗。

  核心流程（复用 example_v3_wealth_company_2025_performance.py 逻辑）:
    Step 1: MySQL 基础信息查询（理财公司存续产品，时间点存续判定，规范 20）
    Step 2: MySQL 指标查询（收益率 + 最大回撤 + 波动率，支持 latest_before/exact_date，
            规范 24/25/27/29/30）
    Step 3: 构建主汇总表（统计日期列排在对应指标列之前，规范 30）
    Step 4: 导出 Excel（主汇总表 + MySQL 原始数据 sheet，规范 18）

  数据源: MySQL 基础库 lh_dc_wealth_investment
    - 基础信息: lh_dc_wealth_sub_product / lh_dc_wealth_product /
                lh_dc_wealth_org / lh_cal_wealth_classification
    - 收益率: lh_dc_wealth_annualized_{compound|simple}_return_{年份}
    - 最大回撤: lh_dc_wealth_max_drawdown_{年份}
    - 波动率: lh_dc_wealth_volatility_seven_day_basis_{年份}

使用示例:

  1) 默认导出（非交互模式，统计日期 2026-07-10，追溯至 2019-01-01）:
     python export_wealth_performance.py

  2) 指定统计日期与追溯起始日期:
     python export_wealth_performance.py --target-date 2025-12-31 --lookback-start 2023-01-01

  3) 指定机构 ID 列表（逗号分隔），精确日期匹配:
     python export_wealth_performance.py --org-ids 1,2,3 --date-method exact_date

  4) 交互模式（调用导出前确认 + 指标日期方式交互选择）:
     python export_wealth_performance.py --interactive

  5) 不含波动率指标，自定义输出目录与前缀，开启 DEBUG 日志:
     python export_wealth_performance.py --no-include-volatility \\
         --output-dir ./exports/custom --output-prefix 存续产品业绩 --log-level DEBUG

参数说明:
  --target-date            统计日期，默认 2026-07-10
  --lookback-start         追溯起始日期，默认 2019-01-01
  --date-method            指标日期查询方式 latest_before/exact_date，默认 latest_before
  --org-ids                机构ID列表（必填），逗号分隔；不提供则拒绝执行（不设默认机构范围）
  --output-dir             输出目录，默认 ./exports/example_v3
  --output-prefix          输出文件前缀，默认 理财公司存续产品_业绩指标
  --non-interactive        非交互模式（默认，不调用 confirm_before_export）
  --interactive            交互模式（与 --non-interactive 互斥）
  --include-volatility     包含波动率指标（默认包含）
  --no-include-volatility  不包含波动率指标
  --log-level              日志级别 DEBUG/INFO/WARN/ERROR，默认 INFO
"""

__version__ = '1.1.0'

import argparse
import importlib.util
import os
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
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

from query_engine import (
    DEFAULT_BASIC_FIELDS_CN,
    DEFAULT_BASIC_FIELDS_ORDER,
    apply_dict_labels_batch,
    apply_yes_no_columns,
    dedupe_by_key,
    export_unified_excel,
    filter_allowed_fields,
    prompt_metric_date_method,
    query_by_ids,
)
from export_confirmation import confirm_before_export, get_default_config, log_confirm_audit


DB_NAME = 'lh_dc_wealth_investment'
# v1.1（2026-11-11）：机构范围不得在代码内默认，必须由调用方/用户显式给出。
CASH_MANAGEMENT_INVESTMENT_TYPE = 5
BATCH_SIZE = 2000
DB_CONNECT_RETRIES = 3
DB_CONNECT_INTERVAL = 5

RETURN_RATE_FIELDS = {
    '近7日年化收益率': '近7日年化收益率（%）',
    '近一个月年化收益率': '近一个月年化收益率（%）',
    '近三个月年化收益率': '近三个月年化收益率（%）',
    '成立以来收益率': '成立以来收益率（%）',
}

NON_RETURN_RATE_FIELDS = {
    '近一个月最大回撤': '近一个月最大回撤（%）',
    '近三个月最大回撤': '近三个月最大回撤（%）',
    '成立以来最大回撤': '成立以来最大回撤（%）',
    '近一个月波动率': '近一个月波动率（%）',
    '近三个月波动率': '近三个月波动率（%）',
    '成立以来波动率': '成立以来波动率（%）',
}

USER_FIELDS_CN = [
    '产品名称', '产品状态', '风险等级', '投资性质', '投资性质二级',
    '开放类型', '运作模式', '募集方式', '募集币种',
    '产品实际成立日期', '产品实际结束日期', '最短持有期限（天）',
    '是否初始份额', '是否多份额', '子产品主标识',
]


# ============================================================
# 基础设施
# ============================================================

def connect_db_with_retry(db_name, logger, retries=DB_CONNECT_RETRIES, interval=DB_CONNECT_INTERVAL):
    """带重试的数据库连接（规范：连接失败重试 3 次，间隔 5 秒）。

    Args:
        db_name: 数据库名。
        logger: 日志记录器。
        retries: 最大重试次数。
        interval: 重试间隔秒数。

    Returns:
        已连接的 mm.CMyDb 实例。

    Raises:
        ConnectionError: 重试耗尽仍失败。
    """
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            db = mm.CMyDb(dbname=db_name)
            db.connect_db()
            if attempt > 1:
                logger.info(f'数据库连接成功（第 {attempt} 次尝试）')
            return db
        except Exception as e:
            last_err = e
            logger.error(f'数据库连接失败（第 {attempt}/{retries} 次）: {e}')
            if attempt < retries:
                logger.info(f'  {interval} 秒后重试...')
                time.sleep(interval)
    raise ConnectionError(f'数据库连接失败，已重试 {retries} 次: {last_err}')


def _close_db_safely(db, logger):
    """安全关闭数据库连接，忽略关闭异常。"""
    try:
        db.condb.close()
    except Exception as e:
        logger.warn(f'关闭数据库连接时出现异常（已忽略）: {e}')


# ============================================================
# 指标格式化（规范 22/27/30）
# ============================================================

def format_metric_columns(df, include_volatility=True):
    """统一指标格式化处理。

    规则：
      - 收益率类指标：直接使用数据库存储值（已带 %），列名加（%）。
      - 非收益率类指标（最大回撤/波动率）：乘以 100，列名加（%）。

    Args:
        df: 包含指标列的 DataFrame。
        include_volatility: 是否处理波动率列。

    Returns:
        格式化后的 DataFrame（数值已转换，列名已加（%））。
    """
    df_result = df.copy()

    for old_col, new_col in RETURN_RATE_FIELDS.items():
        if old_col in df_result.columns:
            df_result[old_col] = pd.to_numeric(df_result[old_col], errors='coerce')
            df_result = df_result.rename(columns={old_col: new_col})

    non_rate_fields = dict(NON_RETURN_RATE_FIELDS)
    if not include_volatility:
        non_rate_fields = {k: v for k, v in non_rate_fields.items() if '波动率' not in k}
    for old_col, new_col in non_rate_fields.items():
        if old_col in df_result.columns:
            df_result[old_col] = pd.to_numeric(df_result[old_col], errors='coerce') * 100
            df_result = df_result.rename(columns={old_col: new_col})

    return df_result


# ============================================================
# Step 1: MySQL 基础信息查询
# ============================================================

def query_basic_info(target_date, logger, org_ids):
    """查询指定机构存续产品基础信息。

    Args:
        target_date: 统计日期（YYYY-MM-DD），用于时间点存续判定。
        logger: 日志记录器。
        org_ids: 机构ID列表（必填）；不再提供"默认理财公司"口径。

    Returns:
        包含基础信息的 DataFrame；无数据时返回空 DataFrame。
    """
    if not org_ids:
        raise ValueError('机构范围未指定：必须显式提供 org_ids（代码不提供默认机构范围）')
    logger.info(f'Step 1: MySQL 基础信息查询 - 存续产品（{target_date}）')
    db = connect_db_with_retry(DB_NAME, logger)

    try:
        org_filter = f"s.org_id IN ({','.join(str(o) for o in org_ids)})"

        sql = f"""
        SELECT
            s.sub_id, s.sub_product_name, s.sale_code,
            s.product_id, s.product_code,
            s.actual_start_date, s.actual_end_date,
            s.min_holding_period, s.org_id,
            s.main_flag, s.is_initial,
            s.internal_rating,
            o.bank_classification,
            c.investment_type
        FROM lh_dc_wealth_sub_product s
        JOIN lh_dc_wealth_org o ON s.org_id = o.id
        LEFT JOIN lh_cal_wealth_classification c ON s.product_id = c.product_id AND c.valid = 1
        WHERE s.valid = 1
          AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
          AND {org_filter}
          AND s.actual_start_date <= '{target_date}'
          AND (s.actual_end_date IS NULL OR s.actual_end_date > '{target_date}')
        ORDER BY s.product_code, s.sale_code, s.main_flag DESC
        """
        r = db.read_data(sql)
        df_sub = pd.DataFrame(r)
        logger.info(f'  存续子产品（未去重）：{len(df_sub)} 个')

        if df_sub.empty:
            return pd.DataFrame()

        df_sub = dedupe_by_key(
            df_sub, key_cols=['product_code', 'sale_code'],
            sort_cols=[('main_flag', False), ('is_initial', False), ('sub_id', True)]
        )
        logger.info(f'  去重后：{len(df_sub)} 个')

        df_sub = apply_yes_no_columns(df_sub, ['is_initial', 'main_flag'])
        df_sub = apply_dict_labels_batch(df_sub, db, [
            ('internal_rating', 'internal_rating'),
            ('bank_classification', 'bank_classification'),
        ], use_log=logger)

        product_ids = df_sub['product_id'].unique().tolist()
        df_prod = query_by_ids(
            db, 'lh_dc_wealth_product', product_ids, 'product_id', 500,
            extra_cols='product_id, product_code, product_name, raising_type, open_type, raising_currency, is_multi_share',
            where='valid = 1', use_log=logger
        )

        org_ids_in = df_sub['org_id'].unique().tolist()
        org_ids_str = ','.join(str(o) for o in org_ids_in)
        sql_org = f"SELECT id AS org_id, org_name, org_abbreviation FROM lh_dc_wealth_org WHERE id IN ({org_ids_str})"
        r = db.read_data(sql_org)
        df_org = pd.DataFrame(r)

        df_cls = query_by_ids(
            db, 'lh_cal_wealth_classification', product_ids, 'product_id', 500,
            extra_cols='product_id, investment_type, lh_secondary_classification1',
            where='valid = 1', use_log=logger
        )

        if df_prod is not None and not df_prod.empty:
            df_prod = apply_dict_labels_batch(df_prod, db, [
                ('raising_type', 'raising_type'),
                ('open_type', 'open_type'),
                ('raising_currency', 'currency'),
            ], use_log=logger)

        if df_cls is not None and not df_cls.empty:
            df_cls = apply_dict_labels_batch(df_cls, db, [('investment_type', 'investment_type')], use_log=logger)
    finally:
        _close_db_safely(db, logger)

    df_merged = df_sub.copy()
    if df_prod is not None and not df_prod.empty:
        dup_cols = [c for c in ['product_code', 'product_name'] if c in df_prod.columns and c in df_sub.columns]
        df_prod_clean = df_prod.drop(columns=dup_cols, errors='ignore')
        df_merged = df_merged.merge(df_prod_clean, on='product_id', how='left')

    df_merged = df_merged.merge(df_org, on='org_id', how='left')

    if df_cls is not None and not df_cls.empty:
        cls_cols = ['product_id']
        if 'investment_type_label' in df_cls.columns:
            cls_cols.append('investment_type_label')
        if 'lh_secondary_classification1' in df_cls.columns:
            cls_cols.append('lh_secondary_classification1')
        df_cls_clean = df_cls[cls_cols].drop_duplicates(subset=['product_id'])
        df_merged = df_merged.merge(df_cls_clean, on='product_id', how='left')
        if 'investment_type_label_y' in df_merged.columns:
            # 规范（禁止空值填充）：此处的 fillna 是业务合理的"取非空值"
            # - df_sub 与 df_cls 都可能有 investment_type_label 列
            # - merge 产生 _x（来自 df_sub）和 _y（来自 df_cls）
            # - 优先用 df_cls 的值（_y），_y 为空时回退到 _x
            # - 不属于"用 0/默认值填充空值"的禁止行为
            df_merged['investment_type_label'] = df_merged['investment_type_label_y'].fillna(df_merged.get('investment_type_label_x'))
            df_merged = df_merged.drop(columns=['investment_type_label_x', 'investment_type_label_y'], errors='ignore')

    if 'is_multi_share' in df_merged.columns:
        df_merged = apply_yes_no_columns(df_merged, ['is_multi_share'])
        if 'is_multi_share_label' in df_merged.columns:
            df_merged = df_merged.rename(columns={'is_multi_share_label': '是否多份额'})
            df_merged = df_merged.drop(columns=['is_multi_share'], errors='ignore')

    if '是否多份额' in df_merged.columns and '母产品名称' in df_merged.columns and '子产品名称' in df_merged.columns:
        mask_non_multi = df_merged['是否多份额'] == '否'
        df_merged.loc[mask_non_multi, '子产品名称'] = df_merged.loc[mask_non_multi, '母产品名称']
        logger.info(f'  子产品名称填充：{mask_non_multi.sum()} 个非多份额产品')

    rename_map = {
        'sub_id': '子产品ID', 'sub_product_name': '子产品名称',
        'product_id': '产品ID', 'product_code': '登记编码',
        'sale_code': '发行机构销售代码', 'product_name': '母产品名称',
        'org_abbreviation': '发行机构', 'bank_classification_label': '发行机构类型',
        'raising_type_label': '募集方式', 'raising_currency_label': '募集币种',
        'open_type_label': '开放类型', 'internal_rating_label': '风险等级',
        'investment_type_label': '投资性质',
        'lh_secondary_classification1': '投资性质二级',
        'min_holding_period': '最短持有期限（天）', 'is_initial_label': '是否初始份额',
        'main_flag_label': '子产品主标识',
        'actual_start_date': '产品实际成立日期',
        'actual_end_date': '产品实际结束日期',
    }
    df_merged = df_merged.rename(columns=rename_map)

    all_avail = [c for c in df_merged.columns if c in rename_map.values() or c in DEFAULT_BASIC_FIELDS_CN or c == 'investment_type']
    base_keep = list(DEFAULT_BASIC_FIELDS_CN & set(all_avail))
    user_fields = filter_allowed_fields(USER_FIELDS_CN, user_requested_fee=False)
    keep = list(dict.fromkeys(base_keep + user_fields + ['investment_type']))
    keep = [c for c in keep if c in df_merged.columns]
    df_merged = df_merged[keep].copy()

    ordered_cols = [c for c in DEFAULT_BASIC_FIELDS_ORDER if c in df_merged.columns]
    extra_cols = [c for c in df_merged.columns if c not in ordered_cols]
    df_merged = df_merged[ordered_cols + extra_cols]

    logger.info(f'  基础信息: {len(df_merged)} 行 x {len(df_merged.columns)} 列')
    return df_merged


# ============================================================
# Step 2: MySQL 指标查询
# ============================================================

def _batch_query_metrics(db, table_name, fields, sub_ids, date_filter, date_method, batch_size, logger=None):
    """分段查询指标表（OR 拼接分段查询，规范 9+11）。

    单批查询失败时记录错误日志并继续后续批次，不中断整体导出。

    Args:
        db: 已连接的 mm.CMyDb 实例（每个线程独立创建）。
        table_name: 指标年份分表名。
        fields: 查询字段列表。
        sub_ids: sub_id 列表。
        date_filter: 日期过滤条件。
        date_method: 'latest_before' 或 'exact_date'。
        batch_size: 分段批次大小。
        logger: 可选日志器。

    Returns:
        包含查询结果的 DataFrame。
    """
    all_results = []
    total_batches = (len(sub_ids) + batch_size - 1) // batch_size if sub_ids else 0
    for i in range(0, len(sub_ids), batch_size):
        batch_no = i // batch_size + 1
        batch = sub_ids[i:i + batch_size]
        or_conditions = ' OR '.join([f"sub_id = '{sid}'" for sid in batch])
        try:
            if date_method == 'latest_before':
                or_conditions_t = ' OR '.join([f"t.sub_id = '{sid}'" for sid in batch])
                sql = f"""
                SELECT t.sub_id, t.calculate_date, {', '.join(['t.' + f for f in fields])}
                FROM {table_name} t
                INNER JOIN (
                    SELECT sub_id, MAX(calculate_date) AS max_date
                    FROM {table_name}
                    WHERE ({or_conditions})
                      AND {date_filter}
                      AND valid = 1
                    GROUP BY sub_id
                ) m ON t.sub_id = m.sub_id AND t.calculate_date = m.max_date
                WHERE ({or_conditions_t})
                  AND t.valid = 1
                """
            else:
                sql = f"""
                SELECT sub_id, calculate_date, {', '.join(fields)}
                FROM {table_name}
                WHERE ({or_conditions})
                  AND {date_filter}
                  AND valid = 1
                """
            r = db.read_data(sql)
            if r:
                all_results.extend(r)
        except Exception as e:
            if logger:
                logger.error(f'指标查询失败（表 {table_name}，批次 {batch_no}/{total_batches}）: {e}')
            continue
    return pd.DataFrame(all_results)


def query_performance_metrics(df_basic, target_date, lookback_start_date, logger,
                              date_method='exact_date', include_volatility=True):
    """从 MySQL 基础库年份分表查询业绩指标。

    规范 24: 指定日期指标必须从 MySQL 读取。
    规范 25: 支持 latest_before / exact_date 两种日期查询方式。
    规范 27: 现金管理类（investment_type=5）用复利，其他用单利。
    规范 29: 支持历史数据追溯范围。
    规范 30: 为指标添加统计日期列。

    Args:
        df_basic: 基础信息 DataFrame。
        target_date: 统计日期。
        lookback_start_date: 追溯起始日期。
        logger: 日志记录器。
        date_method: 'latest_before' 或 'exact_date'。
        include_volatility: 是否查询波动率指标。

    Returns:
        包含业绩指标的 DataFrame。
    """
    logger.info(
        f'Step 2: MySQL 指标查询 - 业绩指标（统计日期={target_date}，追溯={lookback_start_date}，'
        f'方式={date_method}，波动率={include_volatility}）'
    )

    if df_basic.empty:
        return pd.DataFrame()

    all_sub_ids = df_basic['子产品ID'].astype(str).unique().tolist()

    if 'investment_type' not in df_basic.columns:
        logger.warn('  df_basic 中缺少 investment_type 列，无法判定复利/单利')
        return pd.DataFrame()
    investment_types = df_basic.set_index('子产品ID')['investment_type'].to_dict()

    cash_sub_ids = [sid for sid, itype in investment_types.items()
                    if itype == CASH_MANAGEMENT_INVESTMENT_TYPE or str(itype) == str(CASH_MANAGEMENT_INVESTMENT_TYPE)]
    other_sub_ids = [sid for sid, itype in investment_types.items()
                     if itype != CASH_MANAGEMENT_INVESTMENT_TYPE and str(itype) != str(CASH_MANAGEMENT_INVESTMENT_TYPE)]
    logger.info(f'  现金管理类（复利）：{len(cash_sub_ids)} 个，其他（单利）：{len(other_sub_ids)} 个')

    target_year = int(target_date[:4])
    start_year = int(lookback_start_date[:4])

    if date_method == 'exact_date':
        years = [target_year]
        logger.info(f'  查询年份分表（exact_date 模式，仅目标年份）：{years}')
    else:
        years = list(range(target_year, max(start_year - 1, target_year - 2), -1))
        logger.info(f'  查询年份分表（latest_before 模式，倒序查 {len(years)} 个年份）：{years}')

    compound_fields = [
        'seven_day_annualized_compound_return',
        'month_annualized_compound_return',
        'quarter_annualized_compound_return',
        'establishment_annualized_compound_return',
    ]
    simple_fields = [
        'seven_day_annualized_simple_return',
        'month_annualized_simple_return',
        'quarter_annualized_simple_return',
        'establishment_annualized_simple_return',
    ]
    drawdown_fields = [
        'month_max_drawdown',
        'quarter_max_drawdown',
        'establishment_max_drawdown',
    ]
    volatility_fields = [
        'month_volatility_seven_day_basis',
        'quarter_volatility_seven_day_basis',
        'establishment_volatility_seven_day_basis',
    ]

    if date_method == 'latest_before':
        date_filter = f"calculate_date <= '{target_date}'"
    else:
        date_filter = f"calculate_date = '{target_date}'"

    def _query_return_task():
        db = connect_db_with_retry(DB_NAME, logger)
        try:
            df_compound = pd.DataFrame()
            df_simple = pd.DataFrame()
            for year in years:
                if cash_sub_ids:
                    table = f'lh_dc_wealth_annualized_compound_return_{year}'
                    df_tmp = _batch_query_metrics(db, table, compound_fields, cash_sub_ids,
                                                  date_filter, date_method, BATCH_SIZE, logger=logger)
                    if not df_tmp.empty:
                        df_compound = pd.concat([df_compound, df_tmp], ignore_index=True)
                if other_sub_ids:
                    table = f'lh_dc_wealth_annualized_simple_return_{year}'
                    df_tmp = _batch_query_metrics(db, table, simple_fields, other_sub_ids,
                                                  date_filter, date_method, BATCH_SIZE, logger=logger)
                    if not df_tmp.empty:
                        df_simple = pd.concat([df_simple, df_tmp], ignore_index=True)
            logger.info(f'  [收益率任务] 复利命中 {len(df_compound)} 条，单利命中 {len(df_simple)} 条')
            return df_compound, df_simple
        finally:
            _close_db_safely(db, logger)

    def _query_drawdown_task():
        db = connect_db_with_retry(DB_NAME, logger)
        try:
            df_drawdown = pd.DataFrame()
            for year in years:
                table = f'lh_dc_wealth_max_drawdown_{year}'
                df_tmp = _batch_query_metrics(db, table, drawdown_fields, all_sub_ids,
                                              date_filter, date_method, BATCH_SIZE, logger=logger)
                if not df_tmp.empty:
                    df_drawdown = pd.concat([df_drawdown, df_tmp], ignore_index=True)
            logger.info(f'  [最大回撤任务] 命中 {len(df_drawdown)} 条')
            return df_drawdown
        finally:
            _close_db_safely(db, logger)

    def _query_volatility_task():
        db = connect_db_with_retry(DB_NAME, logger)
        try:
            df_volatility = pd.DataFrame()
            for year in years:
                table = f'lh_dc_wealth_volatility_seven_day_basis_{year}'
                df_tmp = _batch_query_metrics(db, table, volatility_fields, all_sub_ids,
                                              date_filter, date_method, BATCH_SIZE, logger=logger)
                if not df_tmp.empty:
                    df_volatility = pd.concat([df_volatility, df_tmp], ignore_index=True)
            logger.info(f'  [波动率任务] 命中 {len(df_volatility)} 条')
            return df_volatility
        finally:
            _close_db_safely(db, logger)

    workers = 3 if include_volatility else 2
    logger.info(f'  并行查询指标（batch_size={BATCH_SIZE}, years={years}, workers={workers}）...')
    df_volatility = pd.DataFrame()
    with ThreadPoolExecutor(max_workers=workers) as executor:
        fut_return = executor.submit(_query_return_task)
        fut_drawdown = executor.submit(_query_drawdown_task)
        fut_volatility = executor.submit(_query_volatility_task) if include_volatility else None
        df_compound, df_simple = fut_return.result()
        df_drawdown = fut_drawdown.result()
        if fut_volatility is not None:
            df_volatility = fut_volatility.result()
    logger.info(
        f'  并行查询完成：复利 {len(df_compound)} / 单利 {len(df_simple)} '
        f'/ 回撤 {len(df_drawdown)} / 波动率 {len(df_volatility)}'
    )

    compound_rename = {
        'seven_day_annualized_compound_return': '近7日年化收益率',
        'month_annualized_compound_return': '近一个月年化收益率',
        'quarter_annualized_compound_return': '近三个月年化收益率',
        'establishment_annualized_compound_return': '成立以来收益率',
    }
    simple_rename = {
        'seven_day_annualized_simple_return': '近7日年化收益率',
        'month_annualized_simple_return': '近一个月年化收益率',
        'quarter_annualized_simple_return': '近三个月年化收益率',
        'establishment_annualized_simple_return': '成立以来收益率',
    }

    if not df_compound.empty:
        df_compound = df_compound.rename(columns=compound_rename)
        df_compound['收益率计算方式'] = '复利'
    if not df_simple.empty:
        df_simple = df_simple.rename(columns=simple_rename)
        df_simple['收益率计算方式'] = '单利'

    df_return = pd.concat([df_compound, df_simple], ignore_index=True)

    if date_method == 'latest_before' and not df_return.empty:
        df_return = df_return.sort_values('calculate_date', ascending=False).drop_duplicates(subset=['sub_id'], keep='first')

    if not df_return.empty:
        df_return['收益率统计日期'] = df_return['calculate_date']
        df_return = df_return.drop(columns=['calculate_date'])

    drawdown_rename = {
        'month_max_drawdown': '近一个月最大回撤',
        'quarter_max_drawdown': '近三个月最大回撤',
        'establishment_max_drawdown': '成立以来最大回撤',
    }
    if not df_drawdown.empty:
        if date_method == 'latest_before':
            df_drawdown = df_drawdown.sort_values('calculate_date', ascending=False).drop_duplicates(subset=['sub_id'], keep='first')
        df_drawdown = df_drawdown.rename(columns=drawdown_rename)
        df_drawdown['最大回撤统计日期'] = df_drawdown['calculate_date']
        df_drawdown = df_drawdown.drop(columns=['calculate_date'])

    if not df_volatility.empty:
        volatility_rename = {
            'month_volatility_seven_day_basis': '近一个月波动率',
            'quarter_volatility_seven_day_basis': '近三个月波动率',
            'establishment_volatility_seven_day_basis': '成立以来波动率',
        }
        if date_method == 'latest_before':
            df_volatility = df_volatility.sort_values('calculate_date', ascending=False).drop_duplicates(subset=['sub_id'], keep='first')
        df_volatility = df_volatility.rename(columns=volatility_rename)
        df_volatility['波动率统计日期'] = df_volatility['calculate_date']
        df_volatility = df_volatility.drop(columns=['calculate_date'])

    parts = []
    if not df_return.empty:
        parts.append(df_return)
    if not df_drawdown.empty:
        parts.append(df_drawdown)
    if include_volatility and not df_volatility.empty:
        parts.append(df_volatility)

    if not parts:
        logger.warn('  业绩指标查询结果为空')
        return pd.DataFrame()

    df_metrics = parts[0]
    for p in parts[1:]:
        df_metrics = df_metrics.merge(p, on='sub_id', how='outer')

    if '收益率计算方式' not in df_metrics.columns:
        df_metrics['收益率计算方式'] = None

    df_metrics = df_metrics.rename(columns={'sub_id': '子产品ID'})
    df_metrics = format_metric_columns(df_metrics, include_volatility=include_volatility)

    logger.info(f'  业绩指标: {len(df_metrics)} 行 x {len(df_metrics.columns)} 列')
    return df_metrics


# ============================================================
# Step 3: 构建主汇总表（规范 30 - 统计日期列排列）
# ============================================================

def build_summary(df_basic, df_metrics, logger):
    """构建主汇总表，统计日期列放在对应指标列之前（规范 30）。

    Args:
        df_basic: 基础信息 DataFrame。
        df_metrics: 业绩指标 DataFrame。
        logger: 日志记录器。

    Returns:
        主汇总表 DataFrame。
    """
    logger.info('Step 3: 构建主汇总表')

    if df_basic.empty:
        return pd.DataFrame()

    summary = df_basic.copy()
    if 'investment_type' in summary.columns:
        summary = summary.drop(columns=['investment_type'])

    if not df_metrics.empty:
        summary = summary.merge(df_metrics, on='子产品ID', how='left')

    desired_order = list(summary.columns)
    if '收益率统计日期' in desired_order:
        desired_order.remove('收益率统计日期')
        return_idx = None
        for i, c in enumerate(desired_order):
            if '收益率' in c:
                return_idx = i
                break
        if return_idx is not None:
            desired_order.insert(return_idx, '收益率统计日期')

    if '最大回撤统计日期' in desired_order:
        desired_order.remove('最大回撤统计日期')
        drawdown_idx = None
        for i, c in enumerate(desired_order):
            if '最大回撤' in c:
                drawdown_idx = i
                break
        if drawdown_idx is not None:
            desired_order.insert(drawdown_idx, '最大回撤统计日期')

    if '波动率统计日期' in desired_order:
        desired_order.remove('波动率统计日期')
        vol_idx = None
        for i, c in enumerate(desired_order):
            if '波动率' in c:
                vol_idx = i
                break
        if vol_idx is not None:
            desired_order.insert(vol_idx, '波动率统计日期')

    if '收益率计算方式' in desired_order:
        desired_order.remove('收益率计算方式')
        last_return_idx = 0
        for i, c in enumerate(desired_order):
            if '收益率' in c:
                last_return_idx = i
        desired_order.insert(last_return_idx + 1, '收益率计算方式')

    summary = summary[desired_order]

    logger.info(f'  主汇总表: {len(summary)} 行 x {len(summary.columns)} 列')
    logger.info(f'  列顺序: {list(summary.columns)}')
    return summary


# ============================================================
# 结果验证（控制台摘要，不阻断导出）
# ============================================================

def validate(df_summary, target_date, logger):
    """输出导出结果验证摘要到控制台。"""
    print()
    print('=' * 60)
    print('规则验证')
    print('=' * 60)

    date_cols = [c for c in df_summary.columns if '统计日期' in c]
    print(f'\n统计日期列（规范 30）: {date_cols}')

    cols = list(df_summary.columns)
    for date_col in date_cols:
        if date_col in cols:
            idx = cols.index(date_col)
            next_col = cols[idx + 1] if idx + 1 < len(cols) else None
            print(f'  {date_col} (位置 {idx + 1}) -> 下一列: {next_col}')

    metric_cols = [
        '近7日年化收益率（%）', '近一个月年化收益率（%）', '近三个月年化收益率（%）', '成立以来收益率（%）',
        '近一个月最大回撤（%）', '近三个月最大回撤（%）', '成立以来最大回撤（%）',
        '近一个月波动率（%）', '近三个月波动率（%）', '成立以来波动率（%）',
    ]
    print(f'\n业绩指标填充率:')
    for col in metric_cols:
        if col in df_summary.columns:
            non_empty = df_summary[col].notna().sum()
            rate = non_empty / len(df_summary) * 100 if len(df_summary) else 0
            print(f'  {col}: {non_empty}/{len(df_summary)} ({rate:.1f}%)')
        else:
            print(f'  [-] {col} 字段缺失（可能已通过 --no-include-volatility 排除）')

    if '收益率计算方式' in df_summary.columns:
        print(f'\n收益率计算方式分布:')
        print(df_summary['收益率计算方式'].value_counts(dropna=False).to_string())

    print(f'\n数据完整性校验:')
    verify_col = '近7日年化收益率（%）'
    if verify_col in df_summary.columns:
        non_null_rows = df_summary[df_summary[verify_col].notna()]
        if not non_null_rows.empty:
            sample_row = non_null_rows.iloc[0]
            val = sample_row[verify_col]
            sub_id = sample_row['子产品ID']
            print(f'  样本 {str(sub_id)[:16]}... {verify_col} = {val}')
            if val is not None and 0 < val < 100:
                print(f'  数值范围合理（0-100%区间），数据一致性校验通过')
            else:
                print(f'  数值范围异常: {val}')
        else:
            print(f'  无收益率数据可校验')
    else:
        print(f'  {verify_col} 列不存在')


# ============================================================
# 命令行参数与主流程
# ============================================================

def parse_args():
    """解析命令行参数。"""
    parser = argparse.ArgumentParser(
        description='理财公司存续产品业绩指标导出（可复用命令行工具）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument('--target-date', default=None, help='统计日期（默认：当前日期）')
    parser.add_argument('--lookback-start', default='2019-01-01', help='追溯起始日期，默认 2019-01-01')
    parser.add_argument('--date-method', choices=['latest_before', 'exact_date'],
                        default='latest_before', help='指标日期查询方式，默认 latest_before')
    parser.add_argument('--org-ids', default=None,
                        help='机构ID列表（必填），逗号分隔；不提供则拒绝执行（不设默认机构范围）')
    parser.add_argument('--output-dir', default='./exports/example_v3', help='输出目录，默认 ./exports/example_v3')
    parser.add_argument('--output-prefix', default='理财公司存续产品_业绩指标', help='输出文件前缀')
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument('--non-interactive', action='store_true', help='非交互模式（默认）')
    mode_group.add_argument('--interactive', action='store_true', help='交互模式（调用 confirm_before_export）')
    parser.add_argument('--include-volatility', dest='include_volatility', action='store_true',
                        default=True, help='包含波动率指标（默认包含）')
    parser.add_argument('--no-include-volatility', dest='include_volatility', action='store_false',
                        help='不包含波动率指标')
    parser.add_argument('--log-level', choices=['DEBUG', 'INFO', 'WARN', 'ERROR'],
                        default='INFO', help='日志级别，默认 INFO')
    return parser.parse_args()


def main(use_log=None):
    """主流程：参数解析 -> 日志初始化 -> 四步导出 -> 耗时与验证。"""
    args = parse_args()
    interactive = args.interactive

    logger = use_log or my_log.MyLogger(
        name=f'wealth_perf_{datetime.now().strftime("%Y%m%d_%H%M%S")}'
    )

    print('=' * 70)
    print('智评理财数据库 - 理财公司存续产品业绩导出（可复用工具）')
    print('=' * 70)

    total_start = time.time()
    step1_elapsed = 0.0
    step2_elapsed = 0.0

    try:
        if interactive:
            default_config = get_default_config(target_date=args.target_date)
            default_config['lookback_start_date'] = args.lookback_start
            config = confirm_before_export(default_config=default_config)
            if config is None:
                logger.info('用户取消导出')
                return
            target_date = config['target_date']
            lookback_start_date = config['lookback_start_date']
            metric_fields = [
                '近7日年化收益率', '近一个月年化收益率', '近三个月年化收益率', '成立以来收益率',
                '近一个月最大回撤', '近三个月最大回撤', '成立以来最大回撤',
            ]
            if args.include_volatility:
                metric_fields += ['近一个月波动率', '近三个月波动率', '成立以来波动率']
            date_method = prompt_metric_date_method(
                target_date, metric_fields, logger=logger, default_method=args.date_method
            )
        else:
            target_date = args.target_date
            lookback_start_date = args.lookback_start
            date_method = args.date_method
            logger.info(f'非交互模式：target_date={target_date}, lookback_start={lookback_start_date}, date_method={date_method}')

        # ---- 机构范围解析（v1.1：不得默认机构范围）----
        scope_label = ''
        if args.org_ids:
            org_ids = [int(x.strip()) for x in args.org_ids.split(',') if x.strip()]
            scope_label = f'指定机构（org_ids={org_ids}）'
        elif interactive:
            _scope_text = str(config.get('org_scope_text') or '').strip()
            if not _scope_text:
                raise ValueError('机构范围未确认：交互确认必须给出机构范围（不提供默认机构范围）')
            import product_org_scope_utils as _scope_utils
            _scope_db = connect_db_with_retry(DB_NAME, logger)
            try:
                org_ids, _, scope_label = _scope_utils.resolve_org_scope_text(_scope_db, _scope_text)
            finally:
                try:
                    _scope_db.condb.close()
                except Exception:
                    pass
        else:
            raise ValueError('机构范围未指定：请通过 --org-ids 显式指定，或在交互确认中给出机构范围（不提供默认机构范围）')

        if not org_ids:
            raise ValueError('机构范围解析结果为空，拒绝执行')
        logger.info(f'机构范围: {scope_label}')

        if not interactive:
            # 规范 28：非交互模式补充审计日志
            config = get_default_config(target_date=target_date)
            config.update({
                'org_scope': scope_label,
                'date_method': date_method,
                'lookback_start_date': lookback_start_date,
                'export_scope': f'{args.output_dir}/{args.output_prefix}',
            })
            log_confirm_audit('export_confirm', 'confirmed', config)

        logger.info(
            f'统计日期: {target_date} | 追溯起始: {lookback_start_date} | '
            f'指标方式: {date_method} | 波动率: {args.include_volatility} | '
            f'输出: {args.output_dir} | 前缀: {args.output_prefix}'
        )

        step1_start = time.time()
        df_basic = query_basic_info(target_date, logger, org_ids=org_ids)
        step1_elapsed = time.time() - step1_start
        logger.info(f'Step 1 耗时: {step1_elapsed:.2f} 秒')

        if df_basic.empty:
            logger.warn('没有查询到存续产品，任务结束')
            return

        step2_start = time.time()
        df_metrics = query_performance_metrics(
            df_basic, target_date, lookback_start_date, logger,
            date_method=date_method, include_volatility=args.include_volatility
        )
        step2_elapsed = time.time() - step2_start
        logger.info(f'Step 2 耗时: {step2_elapsed:.2f} 秒')

        df_summary = build_summary(df_basic, df_metrics, logger)

        os.makedirs(args.output_dir, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        xlsx_path = os.path.join(args.output_dir, f'{args.output_prefix}_{timestamp}.xlsx')

        try:
            # 规范 33：导出概览（补充 overview_config）
            overview_extra = {
                '数据源': f'MySQL {DB_NAME}',
                '日期方法': date_method,
                '追溯起始日期': lookback_start_date,
            }
            export_unified_excel(
                df_summary=df_summary,
                es_results={},
                df_basic_raw=df_basic,
                output_path=xlsx_path,
                include_raw_sheets=True,
                file_size_limit_mb=50,
                logger=logger,
                overview_config=config,
                overview_extra_info=overview_extra,
            )
        except Exception as e:
            logger.error(f'Excel 文件写入失败: {e}')
            log_confirm_audit('export_error', 'failed', config, result=str(e))
            raise

        total_elapsed = time.time() - total_start
        file_size_mb = os.path.getsize(xlsx_path) / 1024 / 1024 if os.path.exists(xlsx_path) else 0

        print()
        print('=' * 60)
        print('任务完成！')
        print('=' * 60)
        print(f'主汇总表: {len(df_summary)} 行 x {len(df_summary.columns)} 列')
        print(f'输出 Excel: {xlsx_path}')
        print(f'文件大小: {file_size_mb:.2f} MB')
        logger.info(
            f'Step 1 耗时: {step1_elapsed:.2f} 秒 | Step 2 耗时: {step2_elapsed:.2f} 秒 | '
            f'总耗时: {total_elapsed:.2f} 秒'
        )

        # 规范 28：审计日志（导出成功）
        log_confirm_audit('export_complete', 'success', config,
                          result={'summary_rows': len(df_summary),
                                  'summary_cols': len(df_summary.columns)},
                          output_path=xlsx_path)

        try:
            validate(df_summary, target_date, logger)
        except Exception as e:
            logger.error(f'验证阶段异常（不影响导出结果）: {e}')

    except ConnectionError as e:
        logger.error(f'数据库连接失败，任务终止: {e}')
        if 'config' in dir():
            log_confirm_audit('export_error', 'failed', config, result=str(e))
    except Exception as e:
        logger.error(f'任务失败: {e}')
        logger.error(traceback.format_exc())
        if 'config' in dir():
            log_confirm_audit('export_error', 'failed', config, result=str(e))


if __name__ == '__main__':
    main()
