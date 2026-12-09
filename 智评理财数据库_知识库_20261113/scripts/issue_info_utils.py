#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
issue_info_utils - 发行信息导出共享工具模块

版本: v1.4.0
创建日期: 2026-07-25

概述：
  本模块为发行信息主题导出提供共享工具函数和常量定义。
  支持母产品维度和子产品维度的差异化展示，包含募集开始日期、
  募集结束日期等发行核心字段。

功能模块：
  1. 数据源表选择（resolve_issue_source_table）
  2. 发行筛选SQL构建（build_issue_filter_sql）
  3. 发行日期合理性校验（validate_issue_dates）
  4. 导出字段顺序定义（SUB_ISSUE_FIELDS / PRODUCT_ISSUE_FIELDS）

依据规范：
  - 规范 41（主题 P：新发/发行产品）
"""

__version__ = '1.4.0'
__created__ = '2026-07-25'

import importlib.util
import os
import sys
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple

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


# ============================================================
# 常量定义
# ============================================================

# 发行类型
ISSUE_TYPE_POINT = 'point'    # 时间点发行
ISSUE_TYPE_RANGE = 'range'    # 区间发行
ISSUE_TYPE_CUSTOM = 'custom'  # 客户自行输入

# 发行标准（按维度分支）
ISSUE_STANDARD_SUB_POINT = 'sub_point'          # 子产品时间点发行
ISSUE_STANDARD_SUB_RANGE = 'sub_range'          # 子产品区间发行
ISSUE_STANDARD_PRODUCT_POINT = 'product_point'  # 母产品时间点发行
ISSUE_STANDARD_PRODUCT_RANGE = 'product_range'  # 母产品区间发行

# 数据源表
PRODUCT_TABLE = 'lh_dc_wealth_product'          # 母产品基本信息表
SUB_PRODUCT_TABLE = 'lh_dc_wealth_sub_product'  # 子产品基本信息表
ORG_TABLE = 'lh_dc_wealth_org'                  # 机构表
CLASSIFICATION_TABLE = 'lh_cal_wealth_classification'  # 当前投资性质分类表


# ============================================================
# 1. 数据源表选择
# ============================================================

def resolve_issue_source_table(dimension: str = 'sub') -> str:
    """按维度选择发行信息数据源主表

    Args:
        dimension: 产品维度（'sub'=子产品，'product'=母产品）

    Returns:
        str: 数据源主表名
    """
    if dimension == 'product':
        return PRODUCT_TABLE
    return SUB_PRODUCT_TABLE


# ============================================================
# 2. 导出字段顺序
# ============================================================

# 子产品维度导出字段顺序（21字段）
SUB_ISSUE_FIELDS = [
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '募集开始日期', '募集结束日期',
    '产品实际成立日期', '产品实际结束日期', '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额',
]

# 母产品维度导出字段顺序（18字段，去除子产品专属字段）
PRODUCT_ISSUE_FIELDS = [
    '产品ID', '登记编码', '母产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '募集开始日期', '募集结束日期',
    '产品实际成立日期', '产品实际结束日期', '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额',
]

# 子产品专属字段（母产品维度下移除）
SUB_PRODUCT_ONLY_FIELDS = {'子产品ID', '发行机构销售代码', '子产品名称'}


def get_issue_fields(dimension: str = 'sub') -> List[str]:
    """按维度获取导出字段顺序

    Args:
        dimension: 产品维度

    Returns:
        List[str]: 字段顺序列表
    """
    if dimension == 'product':
        return list(PRODUCT_ISSUE_FIELDS)
    return list(SUB_ISSUE_FIELDS)


# ============================================================
# 3. 发行筛选SQL构建
# ============================================================

def build_issue_filter_sql(
    issue_type: str,
    date_params: Dict[str, str],
    org_ids: Optional[List[int]] = None,
    dimension: str = 'sub',
    extra_where: Optional[str] = None,
) -> str:
    """构建发行信息筛选SQL

    根据发行类型和维度构建查询SQL：
      - point 模式：募集开始日期 <= T <= 募集结束日期
      - range 模式：A <= 募集开始日期 <= B

    Args:
        issue_type: 发行类型（point/range/custom）
        date_params: 日期参数
            - point: {'target_date': 'YYYY-MM-DD'}
            - range: {'date_start': 'YYYY-MM-DD', 'date_end': 'YYYY-MM-DD'}
        org_ids: 机构id列表（可选）
        dimension: 产品维度
        extra_where: 额外WHERE条件（可选）

    Returns:
        str: 完整的SELECT SQL
    """
    if dimension == 'product':
        main_table = PRODUCT_TABLE
        main_alias = 'p'
        join_clause = ''
        raising_start_col = f'{main_alias}.first_raising_start_date'
        raising_end_col = f'{main_alias}.first_raising_end_date'
    else:
        main_table = SUB_PRODUCT_TABLE
        main_alias = 's'
        # 子产品维度需JOIN母产品表获取raising_type等字段，并JOIN分类表获取投资性质
        join_clause = (
            f'JOIN {PRODUCT_TABLE} p ON {main_alias}.product_id = p.product_id '
            f'JOIN {ORG_TABLE} o ON p.org_id = o.id '
            f'LEFT JOIN {CLASSIFICATION_TABLE} c ON {main_alias}.product_id = c.product_id AND c.valid = 1'
        )
        raising_start_col = f'{main_alias}.first_raising_start_date'
        raising_end_col = f'{main_alias}.first_raising_end_date'

    # 构建发行类型筛选条件
    where_parts = [f'{main_alias}.valid = 1']

    if issue_type == ISSUE_TYPE_POINT:
        target_date = date_params.get('target_date', '')
        if not target_date:
            raise ValueError('point模式必须提供 target_date')
        where_parts.append(f"{raising_start_col} <= '{target_date}'")
        where_parts.append(f"{raising_end_col} >= '{target_date}'")
    elif issue_type == ISSUE_TYPE_RANGE:
        date_start = date_params.get('date_start', '')
        date_end = date_params.get('date_end', '')
        if not date_start or not date_end:
            raise ValueError('range模式必须提供 date_start 和 date_end')
        where_parts.append(f"{raising_start_col} >= '{date_start}'")
        where_parts.append(f"{raising_start_col} <= '{date_end}'")
    elif issue_type == ISSUE_TYPE_CUSTOM:
        # custom模式不添加发行日期筛选，由extra_where控制
        pass
    else:
        raise ValueError(f'未知发行类型: {issue_type}')

    # 机构筛选
    if org_ids:
        org_ids_str = ','.join(str(i) for i in org_ids)
        if dimension == 'product':
            where_parts.append(f'p.org_id IN ({org_ids_str})')
        else:
            where_parts.append(f'p.org_id IN ({org_ids_str})')

    if extra_where:
        where_parts.append(extra_where)

    where_clause = ' AND '.join(where_parts)

    # 构建完整SQL
    if dimension == 'product':
        sql = (
            f'SELECT p.product_id AS 产品ID, p.product_code AS 登记编码, '
            f'p.product_name AS 母产品名称, '
            f'o.bank_classification AS 发行机构类型, o.org_name AS 发行机构, '
            f'p.raising_type AS 募集方式, '
            f'p.first_raising_start_date AS 募集开始日期, '
            f'p.first_raising_end_date AS 募集结束日期, '
            f'p.actual_start_date AS 产品实际成立日期, '
            f'p.actual_end_date AS 产品实际结束日期, '
            f'p.actual_raising_statement AS 实际募集情况说明, '
            f'NULL AS 风险等级, '
            f'c.investment_type AS 投资性质, '
            f'c.lh_secondary_classification1 AS 投资性质二级, '
            f'p.open_type AS 开放类型, '
            f'p.raising_currency AS 募集币种, '
            f'p.min_holding_period AS 最短持有期限（天）, '
            f'NULL AS 是否初始份额 '
            f'FROM {main_table} {main_alias} '
            f'JOIN {ORG_TABLE} o ON {main_alias}.org_id = o.id '
            f'LEFT JOIN {CLASSIFICATION_TABLE} c ON {main_alias}.product_id = c.product_id AND c.valid = 1 '
            f'WHERE {where_clause}'
        )
    else:
        sql = (
            f'SELECT p.product_id AS 产品ID, s.sub_id AS 子产品ID, '
            f'p.product_code AS 登记编码, s.sale_code AS 发行机构销售代码, '
            f'p.product_name AS 母产品名称, s.sub_product_name AS 子产品名称, '
            f'o.bank_classification AS 发行机构类型, o.org_name AS 发行机构, '
            f'p.raising_type AS 募集方式, '
            f's.first_raising_start_date AS 募集开始日期, '
            f's.first_raising_end_date AS 募集结束日期, '
            f's.actual_start_date AS 产品实际成立日期, '
            f'p.actual_end_date AS 产品实际结束日期, '
            f'p.actual_raising_statement AS 实际募集情况说明, '
            f's.internal_rating AS 风险等级, '
            f'c.investment_type AS 投资性质, '
            f'c.lh_secondary_classification1 AS 投资性质二级, '
            f'p.open_type AS 开放类型, '
            f'p.raising_currency AS 募集币种, '
            f'p.min_holding_period AS 最短持有期限（天）, '
            f's.is_initial AS 是否初始份额 '
            f'FROM {main_table} {main_alias} '
            f'{join_clause} '
            f'WHERE {where_clause}'
        )

    return sql


# ============================================================
# 4. 发行日期合理性校验
# ============================================================

def validate_issue_dates(
    df: pd.DataFrame,
    issue_type: Optional[str] = None,
    date_params: Optional[Dict[str, str]] = None,
) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
    """校验发行日期合理性

    校验规则：
      1. 募集开始日期 <= 募集结束日期
      2. 产品实际成立日期 >= 募集开始日期（如成立日期存在）
      3. 时间点模式：target_date 应在 [募集开始日期, 募集结束日期] 区间内
      4. 区间模式：募集开始日期应在 [date_start, date_end] 区间内

    Args:
        df: 待校验的DataFrame
        issue_type: 发行类型（可选）
        date_params: 日期参数（可选）

    Returns:
        Tuple[DataFrame, List[Dict]]:
          - 校验后的DataFrame（新增 _issue_date_valid 列）
          - 异常记录列表
    """
    if df is None or df.empty:
        return df, []

    df = df.copy()
    anomalies: List[Dict[str, Any]] = []

    start_col = '募集开始日期'
    end_col = '募集结束日期'
    establish_col = '产品实际成立日期'

    # 转换为日期类型
    for col in [start_col, end_col, establish_col]:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce').dt.date

    # 校验1：募集开始日期 <= 募集结束日期
    if start_col in df.columns and end_col in df.columns:
        mask = (df[start_col].notna()) & (df[end_col].notna()) & (df[start_col] > df[end_col])
        for idx in df[mask].index:
            anomalies.append({
                'row_index': int(idx),
                'rule': 'start_after_end',
                'message': f"募集开始日期 {df.loc[idx, start_col]} 晚于募集结束日期 {df.loc[idx, end_col]}",
                'severity': 'critical',
            })

    # 校验2：产品实际成立日期 >= 募集开始日期
    if establish_col in df.columns and start_col in df.columns:
        mask = (df[establish_col].notna()) & (df[start_col].notna()) & (df[establish_col] < df[start_col])
        for idx in df[mask].index:
            anomalies.append({
                'row_index': int(idx),
                'rule': 'establish_before_start',
                'message': f"产品实际成立日期 {df.loc[idx, establish_col]} 早于募集开始日期 {df.loc[idx, start_col]}",
                'severity': 'critical',
            })

    # 校验3：时间点模式 - target_date 应在募集期内
    if issue_type == ISSUE_TYPE_POINT and date_params:
        target_date_str = date_params.get('target_date', '')
        if target_date_str:
            target_date = pd.to_datetime(target_date_str).date()
            if start_col in df.columns and end_col in df.columns:
                mask = (
                    (df[start_col].notna()) & (df[end_col].notna()) &
                    ~((df[start_col] <= target_date) & (df[end_col] >= target_date))
                )
                for idx in df[mask].index:
                    anomalies.append({
                        'row_index': int(idx),
                        'rule': 'target_date_outside_range',
                        'message': f"时间点 {target_date_str} 不在募集期 [{df.loc[idx, start_col]}, {df.loc[idx, end_col]}] 内",
                        'severity': 'critical',
                    })

    # 校验4：区间模式 - 募集开始日期应在 [A, B] 内
    if issue_type == ISSUE_TYPE_RANGE and date_params:
        date_start_str = date_params.get('date_start', '')
        date_end_str = date_params.get('date_end', '')
        if date_start_str and date_end_str and start_col in df.columns:
            date_start = pd.to_datetime(date_start_str).date()
            date_end = pd.to_datetime(date_end_str).date()
            mask = (df[start_col].notna()) & ~((df[start_col] >= date_start) & (df[start_col] <= date_end))
            for idx in df[mask].index:
                anomalies.append({
                    'row_index': int(idx),
                    'rule': 'start_outside_range',
                    'message': f"募集开始日期 {df.loc[idx, start_col]} 不在区间 [{date_start_str}, {date_end_str}] 内",
                    'severity': 'critical',
                })

    # 标记校验结果
    valid_mask = pd.Series(True, index=df.index)
    for a in anomalies:
        valid_mask.at[a['row_index']] = False
    df['_issue_date_valid'] = valid_mask

    return df, anomalies


# ============================================================
# 5. 辅助函数
# ============================================================

def parse_issue_standard(standard_code: str, dimension: str = 'sub') -> Dict[str, Any]:
    """解析发行标准代码

    Args:
        standard_code: 发行标准代码（'1'/'2'/'3'/'4'）
        dimension: 产品维度

    Returns:
        Dict: 发行标准详情
    """
    standards = {
        'sub': {
            '1': {'code': ISSUE_STANDARD_SUB_POINT, 'desc': '子产品时间点发行', 'table': SUB_PRODUCT_TABLE},
            '2': {'code': ISSUE_STANDARD_SUB_RANGE, 'desc': '子产品区间发行', 'table': SUB_PRODUCT_TABLE},
        },
        'product': {
            '1': {'code': ISSUE_STANDARD_PRODUCT_POINT, 'desc': '母产品时间点发行', 'table': PRODUCT_TABLE},
            '2': {'code': ISSUE_STANDARD_PRODUCT_RANGE, 'desc': '母产品区间发行', 'table': PRODUCT_TABLE},
        },
    }
    return standards.get(dimension, {}).get(standard_code, {})


def is_mandatory_confirmed(confirmed_items: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """检查发行信息确认项是否已强制确认

    Args:
        confirmed_items: 已确认的项字典

    Returns:
        Tuple[bool, List[str]]: (是否全部确认, 未确认项列表)
    """
    required = ['新发或发行类型', '新发或发行标准确认']
    unconfirmed = [r for r in required if r not in confirmed_items]
    return (len(unconfirmed) == 0, unconfirmed)


# ============================================================
# 6. 字典翻译
# ============================================================

def translate_issue_dict_labels(df: pd.DataFrame, db, logger=None) -> pd.DataFrame:
    """发行信息字典翻译（bank_classification -> 发行机构类型中文标签）

    在执行 build_issue_filter_sql 获取 DataFrame 后调用此函数，
    将"发行机构类型"列的数字代码翻译为中文标签。

    参照 export_establishment_situation.py 的实现模式。

    Args:
        df: 含"发行机构类型"列的 DataFrame
        db: CMyDb 连接
        logger: 日志对象

    Returns:
        pd.DataFrame: 翻译后的 DataFrame
    """
    from data_extraction_utils import apply_dict_labels_batch

    if df is None or df.empty:
        return df

    if '发行机构类型' not in df.columns:
        return df

    df = apply_dict_labels_batch(
        df, db, [('发行机构类型', 'bank_classification')], use_log=logger,
    )
    label_col = '发行机构类型_label'
    if label_col in df.columns:
        df['发行机构类型'] = df[label_col]
        df = df.drop(columns=[label_col])

    return df
