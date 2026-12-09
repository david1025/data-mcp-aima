#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_non_standard_asset - 非标资产投资管理主题导出（v1.3 产品全集重构）

版本: v1.3
创建日期: 2026-08-24
更新日期: 2026-08-26（产品全集重构，用户确认 2026-08-26）

业务主题：非标资产投资管理（非标准化债权类资产）

v1.3 重大变更（产品全集完整性，不可丢产品）：
  导出主体从「非标资产明细表」改为「产品全集主表 + LEFT JOIN 非标统计聚合」：
    - 主表：lh_dc_wealth_product + lh_dc_wealth_org + lh_cal_wealth_classification
            按 机构分类 / 投资性质二级（如纯固收类）/ 存续 三条件下沉 SQL，每产品一行；为基
    - 非标统计：按 product_id 聚合（月末/变动规模合计、非标项目数、多值顿号连接项目信息等），LEFT JOIN 到主表
    - 任一产品（含无非标投资）都保留在结果集，无非标记录产品的非标字段为空、投资状态='未投资非标资产'
  字段标准化：基本信息(按基本信息模块原始顺序) -> 非标资产投资状态 -> 非标统计日期 -> 非标资产序号
              -> 项目代码 -> 项目名称 -> 融资客户 -> 交易结构 -> [月末/变动金额（万元）]
              -> 剩余融资期限（月） -> 资产收益率（%） -> 风险状况 -> 组合占比（%）
  非标资产投资状态多条件判定（a/b/c 任一满足即"投资非标资产"）：
      a) 项目名称/项目代码/融资客户 至少一项非空
      b) 月末存续规模（万元）> 0
      c) 底层资产穿透前占比中同时含"非标"+"债"且 > 0（季度末方式一）
  强制/非强制字段规则：基本信息 + 非标强制字段（投资状态/非标统计日期/非标资产序号/
      项目代码/项目名称/融资客户）恒输出；其余非标字段（交易结构/规模/期限/收益率/风险状况/占比）
      仅当用户明确指定（include_non_forced_fields=True）才导出。

使用方式：
    from export_non_standard_asset import export_non_standard_asset
    result = export_non_standard_asset(
        org_ids=[515, 491],
        export_type='point',        # point=特定时点, change=时间段变动
        target_date='2026-06-30',   # point 必填
        start_date='2026-01-01',    # change 必填
        end_date='2026-08-18',      # change 必填
        date_mode='exact_date',     # exact_date / latest_before
        pure_classification='纯固收类',   # 投资性质二级筛选；None=不限
        include_non_forced_fields=False,
        non_interactive=True,
        output_dir='./exports/...',
        logger=logger,
    )
"""

import importlib.util
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Union

import pandas as pd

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

import mydb_module as mm


# ============================================================
# 配置常量
# ============================================================

DB_NAME = 'lh_dc_wealth_investment'
BATCH_SIZE = 500

# 非标资产导出类型
NON_EXPORT_POINT = 'point'      # 选项一：特定时点非标资产查询（产品全集 + _scale 聚合）
NON_EXPORT_CHANGE = 'change'    # 选项二：时间段内非标资产变动查询（产品全集 + non 聚合）

# 变更类型字典（change_type，dict_type='change_type'）
CHANGE_TYPE_LOCAL_MAP = {
    '1': '增加', '2': '减少', '3': '存续',
    '1.0': '增加', '2.0': '减少', '3.0': '存续',
}

# 风险状况标准值中文转义（risk_status_std）
# 权威映射（用户确认 2026-08-26）：1=正常、2=其他、3=未披露。
# 优先取明细 risk_status 文本；文本为空时按此映射标准值回填。
RISK_STATUS_STD_LABEL = {
    1: '正常',
    2: '其他',
    3: '未披露',
}

# 非标资产投资状态判定零值集合（占比兜底用的历史口径，保留兼容）
NON_INVEST_ZERO_VALUES = {0, 0.0, '0', '0.00', '0.0', None, ''}

# 发行机构类型中文标签（bank_classification 数字 → 中文）
_BANK_CLASSIFICATION_LABEL = {
    1: '国有行理财子', 2: '股份行理财子', 3: '城商行理财子', 4: '农商行理财子',
    5: '合资行理财子', 6: '国有银行', 7: '股份制银行', 8: '城商行', 9: '农商行',
    10: '外资银行', 11: '农村合作联社', 12: '民营银行', 13: '其他银行',
    14: '平台机构', 15: '证券公司', 16: '资管机构', 17: '其他非银机构', 18: '直销银行',
}

# 基础信息字段 → dict_type（字典翻译）
_NON_BASIC_FIELD_DICT_TYPES = {
    '募集方式': 'raising_type',
    '开放类型': 'open_type',
    '募集币种': 'currency',
    '投资性质': 'investment_type',
    '实际募集情况说明': 'actual_raising_statement',
}


def _translate_non_standard_basic_fields(df: pd.DataFrame, db, logger=None) -> pd.DataFrame:
    """对基础信息字典字段做中文翻译；翻译失败保留原值。是否多份额 1/0 → 是/否。"""
    from data_extraction_utils import apply_field_value_labels
    for cn_field, dict_type in _NON_BASIC_FIELD_DICT_TYPES.items():
        if cn_field not in df.columns:
            continue
        try:
            df = apply_field_value_labels(
                df, db, cn_field, dict_type=dict_type,
                target_col=f'{cn_field}_label', use_log=logger,
            )
            if f'{cn_field}_label' in df.columns:
                df[cn_field] = df[f'{cn_field}_label'].fillna(df[cn_field])
                df = df.drop(columns=[f'{cn_field}_label'])
        except Exception as e:
            if logger:
                logger.warn(f'  [翻译失败] {cn_field}({dict_type}): {e}')
    if '是否多份额' in df.columns:
        is_multi_map = {1: '是', 0: '否', '1': '是', '0': '否'}
        df['是否多份额'] = df['是否多份额'].map(
            lambda x: is_multi_map.get(x, '是' if x in (1, '1', True) else '否')
            if pd.notna(x) else None
        )
    return df


# ============================================================
# 非标资产投资状态判定（v1.3 多条件）
# ============================================================

def _is_nonempty(value) -> bool:
    """判断值是否非空（非 None/NaN/空串/'nan'/'none'/'null'）"""
    if value is None:
        return False
    try:
        if pd.isna(value):
            return False
    except (ValueError, TypeError):
        pass
    s = str(value).strip()
    return s != '' and s.lower() not in ('nan', 'none', 'null')


def _to_float(value) -> Optional[float]:
    """转为浮点；空/非法返回 None"""
    if not _is_nonempty(value):
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def classify_non_invest_status(proportion_value) -> str:
    """（历史兼容，保留）按「组合占比」单值判定：0/0.00/空 → 未投资；否则投资。

    注：v1.3 起导出层统一改用 judge_non_invest_status(row) 多条件判定，
     本函数仅用于对单值占比的兜底判断（如方式一底层占比的占比部分）。
    """
    if proportion_value is None:
        return '未投资非标资产'
    try:
        if pd.isna(proportion_value):
            return '未投资非标资产'
    except (ValueError, TypeError):
        pass
    try:
        s = str(proportion_value).strip()
        if s == '' or s.lower() in ('nan', 'none', 'null'):
            return '未投资非标资产'
        from decimal import Decimal, InvalidOperation
        d = Decimal(s)
        return '未投资非标资产' if d == 0 else '投资非标资产'
    except (InvalidOperation, ValueError, TypeError):
        return '未投资非标资产'


def judge_non_invest_status(row: Dict) -> str:
    """非标资产投资状态多条件判定（v1.3）

    满足以下任一条件 → '投资非标资产'：
      a) 项目名称、项目代码、融资客户中至少一项非空；
      b) 月末存续规模（万元）> 0；
      c) 底层资产（穿透前）占比中同时含"非标"+"债"关键字且 > 0（季度末方式一）。
    三者均不满足 → '未投资非标资产'。
    """
    # 条件 a：项目信息至少一项非空
    if any(_is_nonempty(row.get(c)) for c in ('项目名称', '项目代码', '融资客户')):
        return '投资非标资产'
    # 条件 b：月末存续规模（万元）> 0
    scale = _to_float(row.get('月末存续规模（万元）'))
    if scale is not None and scale > 0:
        return '投资非标资产'
    # 条件 c：底层资产占比含"非标"+"债"且 > 0（仅当提供该列，否则跳过）
    und = row.get('底层资产非标债占比（%）')
    if _is_nonempty(und):
        und_label = str(row.get('底层资产大类名称', '') or '')
        und_val = _to_float(und)
        if ('非标' in und_label and '债' in und_label) and und_val is not None and und_val > 0:
            return '投资非标资产'
    return '未投资非标资产'


def _is_non_invest_zero(value) -> bool:
    return classify_non_invest_status(value) == '未投资非标资产'


# ============================================================
# 字段顺序（v1.3 产品全集标准化）
# ============================================================

# 基本信息字段（按基本信息模块原始字段顺序，恒导出）
BASIC_FIELD_ORDER = [
    '产品ID', '登记编码', '母产品名称', '发行机构', '发行机构类型',
    '募集方式', '产品实际成立日期', '产品实际结束日期', '实际募集情况说明',
    '投资性质', '投资性质二级', '开放类型', '募集币种', '是否多份额',
]

# 非标强制字段（恒导出）—— 非标资产投资状态 / 非标统计日期 / 非标资产序号 / 项目代码 / 项目名称 / 融资客户
NON_FORCED_FIELDS = [
    '非标资产投资状态', '非标统计日期', '非标资产序号',
    '项目代码', '项目名称', '融资客户',
]

# 非标非强制字段（仅当 include_non_forced_fields=True 才导出）
NON_OPTIONAL_FIELDS_POINT = [
    '交易结构', '月末存续规模（万元）', '较上月变动规模（万元）',
    '剩余融资期限（月）', '资产收益率（%）', '风险状况', '组合占比（%）',
]
NON_OPTIONAL_FIELDS_CHANGE = [
    '交易结构', '变动金额（万元）',
    '剩余融资期限（月）', '资产收益率（%）', '风险状况', '组合占比（%）',
]

# 完整标准字段顺序（基本信息 → 非标字段）
def _full_field_order(optional_fields: List[str]) -> List[str]:
    return BASIC_FIELD_ORDER + NON_FORCED_FIELDS + optional_fields

POINT_FIELD_ORDER = _full_field_order(NON_OPTIONAL_FIELDS_POINT)
CHANGE_FIELD_ORDER = _full_field_order(NON_OPTIONAL_FIELDS_CHANGE)


# ============================================================
# 通用工具
# ============================================================

def _org_sql_product(org_ids: Optional[List[int]]) -> str:
    if not org_ids:
        return '1=1'
    ids = ','.join([str(int(o)) for o in org_ids])
    return f'p.org_id IN ({ids})'


def _round_wan(value) -> Optional[float]:
    if value is None or (isinstance(value, str) and value.strip() == ''):
        return None
    try:
        return round(float(value) / 10000.0, 4)
    except (ValueError, TypeError):
        return None


def _reorder_columns(df: pd.DataFrame, field_order: List[str], logger=None) -> pd.DataFrame:
    existing = [c for c in field_order if c in df.columns]
    extras = [c for c in df.columns if c not in existing]
    df = df[existing + extras]
    if logger:
        logger.info(f'  字段顺序：{len(existing)} 个规范字段 + {len(extras)} 个额外字段')
    return df


def _apply_field_order_and_optional(df: pd.DataFrame, export_type: str,
                                    include_non_forced_fields: bool, logger=None) -> pd.DataFrame:
    """按标准字段顺序重排；非强制字段仅当 include_non_forced_fields=True 才保留。

    v1.3：非强制字段默认可丢弃（仅当用户指定才保留），避免其作为额外列残留。
    """
    optional = NON_OPTIONAL_FIELDS_CHANGE if export_type == NON_EXPORT_CHANGE else NON_OPTIONAL_FIELDS_POINT
    cols = list(BASIC_FIELD_ORDER)
    force_list = list(NON_FORCED_FIELDS)
    if export_type == NON_EXPORT_CHANGE:
        # 变更类型（新增/减少/存续）在序号之后、项目代码之前（文档 §5.3 选项二字段顺序）
        if '变更类型' in df.columns and '变更类型' not in force_list:
            idx = force_list.index('非标资产序号') if '非标资产序号' in force_list else len(force_list)
            force_list.insert(idx + 1, '变更类型')
    cols = cols + force_list
    if include_non_forced_fields:
        cols = cols + optional
    cols = [c for c in cols if c in df.columns]
    if logger:
        logger.info(f'  字段顺序(产品全集)：{len(cols)} 个标准字段'
                    f'（非强制字段{"含" if include_non_forced_fields else "不含"}）')
    return df[cols].copy()


# ============================================================
# 产品全集主表查询（v1.3）
# ============================================================

def _query_product_universe(db, org_ids, export_type, target_date, start_date, end_date,
                            pure_classification=None, logger=None) -> pd.DataFrame:
    """查询「产品全集」主表（每产品一行）

    条件：
      - 发行机构（org_ids → bank_classification）
      - 投资性质二级（pure_classification，如'纯固收类'）
      - 存续（point：成立≤target 且 (结束为空 或 >target) 且 !=5；change：区间语义）
    """
    org_cond = _org_sql_product(org_ids) if org_ids else '1=1'
    pure_cond = f"AND cc.lh_secondary_classification1 = '{pure_classification}'" if pure_classification else ''
    if export_type == NON_EXPORT_CHANGE:
        survival = (
            f"AND p.actual_start_date <= '{end_date}'"
            f"AND (p.actual_end_date IS NULL OR p.actual_end_date > '{start_date}')"
            f"AND p.actual_raising_statement != 5"
        )
    else:
        survival = (
            f"AND p.actual_start_date IS NOT NULL AND p.actual_start_date <= '{target_date}'"
            f"AND (p.actual_end_date IS NULL OR p.actual_end_date > '{target_date}')"
            f"AND p.actual_raising_statement != 5"
        )
    sql = f"""
        SELECT p.product_id, p.product_code, p.product_name,
               o.org_abbreviation, o.bank_classification,
               p.raising_type, p.raising_currency, p.open_type,
               p.actual_start_date, p.actual_end_date, p.actual_raising_statement,
               p.is_multi_share,
               cc.investment_type, cc.lh_secondary_classification1
        FROM lh_dc_wealth_product p
        JOIN lh_dc_wealth_org o ON p.org_id = o.id AND o.valid = 1
        LEFT JOIN (
            SELECT product_id, MAX(investment_type) investment_type,
                   MAX(lh_secondary_classification1) lh_secondary_classification1
            FROM lh_cal_wealth_classification WHERE valid = 1 GROUP BY product_id
        ) cc ON cc.product_id = p.product_id
        WHERE p.valid = 1
          AND {org_cond}
          {pure_cond}
          {survival}
        ORDER BY p.product_code ASC
    """
    db.connect_db()
    r = db.read_data(sql)
    if not r:
        if logger:
            logger.info(f'  产品全集查询：0 行')
        return pd.DataFrame()
    df = pd.DataFrame(r)
    if logger:
        logger.info(f'  产品全集查询：{len(df)} 行（每产品一行）')
    return df


# ============================================================
# 非标明细查询（v1.4：保留每条非标记录，LEFT JOIN 到产品全集，不可丢明细）
# ============================================================

def _query_non_details(db, export_type, target_date, start_date, end_date,
                       date_mode='exact_date', change_types=None, logger=None) -> pd.DataFrame:
    """查询非标资产**明细**（一条非标记录一行），用于 LEFT JOIN 产品全集。

    - 同一产品如有多个非标项目 → 多行（不再聚合）；
    - 非标资产序号：point（_scale 无序号）用 ROW_NUMBER 按(产品,统计日期)生成整数；
      change（non 表原生 serial_number）直接用原序号（整数）；
    - 风险状况保留明细原始文本（risk_status），risk_status_std 另列供中文转义回填。
    - change_types：仅保留指定变更类型（如 [1,2] 增加/减少，排除存续=3）。
    """
    change_type_cond = ''
    if export_type == NON_EXPORT_CHANGE:
        date_cond = f"a.change_date BETWEEN '{start_date}' AND '{end_date}'"
        if change_types:
            ids = ','.join([str(int(t)) for t in change_types])
            change_type_cond = f" AND a.change_type IN ({ids})"
        serial_expr = 'a.serial_number AS non_serial'
        join_on = 'p2.product_id = a.product_id'
        table = 'lh_dc_wealth_asset_details_non a'
        scale_cols = 'a.change_amount/10000 AS change_scale_wan'
        # change 表字段
        scale_out_key = '变动金额（万元）'
        stat_date_col = 'a.change_date AS non_stat_date'
        change_type_col = 'a.change_type AS non_change_type'
        risk_status_std_col = 'NULL AS risk_status_std'
    else:
        change_type_col = 'NULL AS non_change_type'
        risk_status_std_col = 'a.risk_status_std AS risk_status_std'
        if date_mode == 'latest_before':
            date_cond = (
                f"a.calculate_date = (SELECT MAX(x.calculate_date) FROM "
                f"lh_dc_wealth_asset_details_non_scale x "
                f"WHERE x.valid = 1 AND x.calculate_date <= '{target_date}')"
            )
        else:
            date_cond = f"a.calculate_date = '{target_date}'"
        serial_expr = (
            "ROW_NUMBER() OVER (PARTITION BY a.product_code, a.calculate_date "
            "ORDER BY a.project_code, a.project_name, a.id) AS non_serial"
        )
        join_on = 'p2.product_code = a.product_code'
        table = 'lh_dc_wealth_asset_details_non_scale a'
        scale_cols = ('a.asset_amount/10000 AS month_end_scale_wan, '
                      'a.change_amount/10000 AS change_scale_wan')
        scale_out_key = '月末存续规模（万元）'
        stat_date_col = 'a.calculate_date AS non_stat_date'

    sql = f"""
        SELECT p2.product_id, p2.product_code,
               {stat_date_col},
               {serial_expr},
               {change_type_col},
               a.project_code, a.project_name, a.customer,
               a.transaction_structure_model,
               {scale_cols},
               a.remaining_financing_period, a.return_of_assets,
               a.risk_status, {risk_status_std_col}, a.proportion_of_portfolio
        FROM {table}
        JOIN lh_dc_wealth_product p2 ON {join_on} AND p2.valid = 1
        WHERE a.valid = 1 AND {date_cond}{change_type_cond}
        ORDER BY p2.product_code ASC, non_stat_date ASC, non_serial ASC
    """
    db.connect_db()
    r = db.read_data(sql)
    if not r:
        if logger:
            logger.info(f'  非标明细查询：0 行')
        return pd.DataFrame()
    df = pd.DataFrame(r)
    if logger:
        logger.info(f'  非标明细查询：{len(df)} 行（保留明细，一产品多条）')

    # 统一列名（明细级）；join 键保留 product_id，供主函数 LEFT JOIN（展开）
    out = pd.DataFrame()
    out['product_id'] = df['product_id']
    out['非标统计日期'] = pd.to_datetime(df['non_stat_date'], errors='coerce').dt.date
    out['非标资产序号'] = pd.to_numeric(df['non_serial'], errors='coerce').apply(
        lambda x: int(x) if pd.notna(x) else None
    )
    if export_type == NON_EXPORT_CHANGE:
        out['变更类型'] = df.get('non_change_type').map(
            lambda x: CHANGE_TYPE_LOCAL_MAP.get(str(x).strip() if x is not None else '', x)
            if x is not None else None
        )
    out['项目代码'] = df.get('project_code')
    out['项目名称'] = df.get('project_name')
    out['融资客户'] = df.get('customer')
    out['交易结构'] = df.get('transaction_structure_model')
    if export_type == NON_EXPORT_CHANGE:
        out['变动金额（万元）'] = df.get('change_scale_wan')
    else:
        out['月末存续规模（万元）'] = df.get('month_end_scale_wan')
        out['较上月变动规模（万元）'] = df.get('change_scale_wan')
    out['剩余融资期限（月）'] = df.get('remaining_financing_period')
    out['资产收益率（%）'] = df.get('return_of_assets')
    out['风险状况'] = df.get('risk_status')          # 明细原始文本（如"正常"）
    out['风险状况标准码'] = pd.to_numeric(df.get('risk_status_std'), errors='coerce')
    out['组合占比（%）'] = df.get('proportion_of_portfolio')
    return out


# ============================================================
# 顶层导出函数（v1.3 产品全集组装）
# ============================================================

def export_non_standard_asset(
    org_ids: Optional[List[int]] = None,
    export_type: str = NON_EXPORT_POINT,
    target_date: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    date_mode: str = 'exact_date',
    pure_classification: Optional[str] = None,
    change_types: Optional[List[int]] = None,
    include_non_forced_fields: bool = False,
    non_interactive: bool = True,
    output_dir: Optional[str] = None,
    logger=None,
) -> Dict:
    """非标资产导出主函数（产品全集，不可丢产品）

    Args:
        org_ids: 机构 ID 列表（bank_classification 数字，None=不限）
        export_type: 'point'（选项一，产品全集 + _scale 聚合）/ 'change'（选项二，产品全集 + non 聚合）
        target_date: 特定时点（point 必填）
        start_date / end_date: 变动时间段（change 必填）
        date_mode: 'exact_date' / 'latest_before'
        pure_classification: 投资性质二级筛选（如'纯固收类'），None=不限
        change_types: 仅保留指定非标变更类型（如 [1,2]=增加/减少，排除存续=3）；None=不限
        include_non_forced_fields: 是否导出非强制非标字段（默认 False 仅强制字段）
        non_interactive / output_dir / logger
    Returns:
        dict: {export_type, rows_total, dataframes, table_name, product_count}
    """
    if export_type not in (NON_EXPORT_POINT, NON_EXPORT_CHANGE):
        raise ValueError(f'非标资产导出类型非法: {export_type}（必须为 point / change）')
    if date_mode not in ('exact_date', 'latest_before'):
        raise ValueError(f'非标资产日期口径非法: {date_mode}')

    if export_type == NON_EXPORT_POINT:
        if not target_date:
            raise ValueError('特定时点查询必须指定 target_date')
    else:
        if not start_date or not end_date:
            raise ValueError('时间段变动查询必须指定 start_date 与 end_date')
        if start_date > end_date:
            raise ValueError(f'变动时间段非法：{start_date} > {end_date}')

    db = mm.CMyDb(dbname=DB_NAME)
    db.connect_db()
    try:
        # 1) 产品全集主表（每产品一行，含纯固收/机构/存续）
        df_products = _query_product_universe(
            db, org_ids, export_type, target_date, start_date, end_date,
            pure_classification=pure_classification, logger=logger,
        )
        # 2) 非标明细（保留每条非标记录，LEFT JOIN 展开）
        df_non = _query_non_details(
            db, export_type, target_date, start_date, end_date,
            date_mode=date_mode, change_types=change_types, logger=logger,
        )
        if df_products.empty:
            table_name = 'lh_dc_wealth_asset_details_non_scale' if export_type == NON_EXPORT_POINT else 'lh_dc_wealth_asset_details_non'
            return {'export_type': export_type, 'mode': export_type, 'table_name': table_name,
                    'rows_total': 0, 'dataframes': [], 'product_count': 0, 'filepath': None}

        # 3) LEFT JOIN：产品全集 保留一切产品；有非标记录的产品展开为多条明细行（不丢明细）
        df = df_products.merge(df_non, on='product_id', how='left')

        # 4) 字段重命名（基础信息 + 机构）
        rename_map = {
            'product_id': '产品ID',
            'product_code': '登记编码',
            'product_name': '母产品名称',
            'org_abbreviation': '发行机构',
            'raising_type': '募集方式',
            'raising_currency': '募集币种',
            'open_type': '开放类型',
            'actual_start_date': '产品实际成立日期',
            'actual_end_date': '产品实际结束日期',
            'actual_raising_statement': '实际募集情况说明',
            'is_multi_share': '是否多份额',
            'investment_type': '投资性质',
            'lh_secondary_classification1': '投资性质二级',
        }
        df = df.rename(columns=rename_map)

        # 发行机构类型：bank_classification → 中文
        if 'bank_classification' in df.columns:
            df['发行机构类型'] = pd.to_numeric(df['bank_classification'], errors='coerce').map(_BANK_CLASSIFICATION_LABEL)
            df = df.drop(columns=['bank_classification'])

        # 基础信息字典翻译
        df = _translate_non_standard_basic_fields(df, db, logger)

        # 5) 风险状况：优先明细原始文本（如"正常"）；为空时用「风险状况标准值」（std）中文转义回填
        if '风险状况标准码' in df.columns:
            std_numeric = pd.to_numeric(df['风险状况标准码'], errors='coerce')
            std_label = std_numeric.apply(
                lambda x: RISK_STATUS_STD_LABEL.get(int(x), None) if pd.notna(x) else None
            )
            risk_status = df.get('风险状况', pd.Series(index=df.index, dtype=object)).copy()
            empty_mask = risk_status.isna() | (risk_status.astype(str).str.strip() == '')
            risk_status.loc[empty_mask] = std_label.where(empty_mask)
            df['风险状况'] = risk_status
            df = df.drop(columns=['风险状况标准码'])
        elif '风险状况' not in df.columns:
            df['风险状况'] = None

        # 6) 非标资产投资状态：多条件判定（a/b/c 任一即投资）
        df['非标资产投资状态'] = df.apply(judge_non_invest_status, axis=1)

        # 7) 字段顺序 + 强制/非强制字段开关
        df = _apply_field_order_and_optional(
            df, export_type, include_non_forced_fields, logger=logger,
        )

        # 7.1) 默认排序：登记编码升序 → 发行机构销售代码(如有)升序 → 非标统计日期升序 → 非标资产序号升序
        sort_cols = [c for c in ('登记编码', '发行机构销售代码', '非标统计日期', '非标资产序号') if c in df.columns]
        if sort_cols:
            tmp_seq = None
            # 非标资产序号为 object（int/None 混合），需用数值临时键才能正确升序
            if '非标资产序号' in sort_cols:
                df['_sort_seq'] = pd.to_numeric(df['非标资产序号'], errors='coerce')
                sort_cols = ['_sort_seq' if c == '非标资产序号' else c for c in sort_cols]
                tmp_seq = '_sort_seq'
            df = df.sort_values(by=sort_cols, ascending=True, na_position='last').reset_index(drop=True)
            if tmp_seq:
                df = df.drop(columns=[tmp_seq])

        dataframes = [df] if df is not None and not df.empty else []
        product_count = len(df) if df is not None else 0
        table_name = 'lh_dc_wealth_asset_details_non_scale' if export_type == NON_EXPORT_POINT else 'lh_dc_wealth_asset_details_non'

        # 8) 写 Excel（指定 output_dir 时）
        filepath = None
        if output_dir is not None and df is not None and not df.empty:
            os.makedirs(output_dir, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            export_name = _build_export_name(export_type, target_date, start_date, end_date)
            filename = f'{export_name}_导出_{timestamp}.xlsx'
            filepath = os.path.join(output_dir, filename)
            with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
                sheet_name = '特定时点非标资产查询' if export_type == NON_EXPORT_POINT else '时间段内非标资产变动查询'
                df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
            try:
                import openpyxl as _opx
                from disclaimer_sheet import add_disclaimer_sheet
                _wb = _opx.load_workbook(filepath)
                add_disclaimer_sheet(_wb)
                _wb.save(filepath)
            except Exception:
                pass
            if logger:
                logger.info(f'导出文件已保存：{filepath}')

        return {
            'export_type': export_type, 'mode': export_type, 'table_name': table_name,
            'rows_total': len(df) if df is not None else 0, 'dataframes': dataframes,
            'product_count': product_count, 'filepath': filepath,
        }
    finally:
        try:
            db.condb.close()
        except Exception:
            pass


def _build_export_name(export_type, target_date, start_date, end_date) -> str:
    if export_type == NON_EXPORT_POINT:
        return f'非标资产_特定时点_{target_date}'
    return f'非标资产_变动_{start_date}至{end_date}'


def main():
    import argparse
    parser = argparse.ArgumentParser(description='非标资产导出（产品全集）')
    parser.add_argument('--type', choices=[NON_EXPORT_POINT, NON_EXPORT_CHANGE], default=NON_EXPORT_POINT)
    parser.add_argument('--target-date', default=None)
    parser.add_argument('--start-date', default=None)
    parser.add_argument('--end-date', default=None)
    parser.add_argument('--org-ids', default=None, help='逗号分隔的 bank_classification 机构分类')
    parser.add_argument('--pure-classification', default=None, help='投资性质二级，如"纯固收类"')
    parser.add_argument('--include-non-forced', action='store_true')
    args = parser.parse_args()
    org_ids = [int(x) for x in args.org_ids.split(',')] if args.org_ids else None
    result = export_non_standard_asset(
        org_ids=org_ids, export_type=args.type, target_date=args.target_date,
        start_date=args.start_date, end_date=args.end_date,
        pure_classification=args.pure_classification,
        include_non_forced_fields=args.include_non_forced,
        output_dir='.',
    )
    print(result)


if __name__ == '__main__':
    main()
