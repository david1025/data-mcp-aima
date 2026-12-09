#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_establishment_situation - 成立情况导出模块

版本: v2.1.6
创建日期: 2026-07-26

v2.1.6 新规范：
  1. 双重强制确认：
     - 成立类型：时间点成立 / 区间成立
     - 成立标准（产品维度）：母产品 / 子产品 / 混合
  2. 实际募集情况说明字段必填（≠ 5 强制过滤）
  3. 募集规模单位转换：元 → 万元（÷10000，4 位小数）
  4. 混合维度 4 字段命名规范：
     - 母产品实际募集规模
     - 母产品实际募集情况说明
     - 子产品实际募集规模
     - 子产品实际募集情况说明

数据源：
  - lh_dc_wealth_product（母产品）
  - lh_dc_wealth_sub_product（子产品）
  - lh_dc_wealth_org（机构）
  - lh_cal_wealth_classification（分类）

使用方式：
    from export_establishment_situation import export_establishment_situation
    result = export_establishment_situation(
        start_date='2026-07-01',
        end_date='2026-07-31',
        establish_type='range',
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

# v2.1.9 新增：字典翻译工具（让 bc 数字 → 中文标签）
from data_extraction_utils import (
    apply_yes_no_columns,
    apply_dict_labels_batch,
)

# 日期派生工具（v2.1.7）
# v2.1.7 修复：删除未使用的导入
# - get_target_year, get_year_start, derive_default_dates: 未使用
from year_table_lookback import (
    get_month_start as _get_month_start,
    get_month_end as _get_month_end,
)

from export_confirmation import (
    confirm_establish_situation_type,
    confirm_establish_situation_standard,
    validate_raising_statement_not_5,
    convert_raising_amount_to_wan,
    get_establish_situation_default_config,
    ESTABLISH_SITUATION_TYPE_POINT,
    ESTABLISH_SITUATION_TYPE_RANGE,
    ESTABLISH_SITUATION_DIM_PRODUCT,
    ESTABLISH_SITUATION_DIM_SUB,
    ESTABLISH_SITUATION_DIM_BOTH,
    EXCLUDED_RAISING_STATEMENT,
)


# ============================================================
# 配置常量
# ============================================================

DB_NAME = 'lh_dc_wealth_investment'
BATCH_SIZE = 500

# 默认字段顺序（母产品维度）- 18 个基础字段
# 依据：数据提取规范 § 0 规范 2 维度字段筛选规则
#   母产品维度：忽略 子产品ID、发行机构销售代码、子产品名称
MOTHER_PRODUCT_FIELDS = [
    '产品ID', '登记编码',
    '母产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额',
    '子产品主标识',
    '实际募集规模（万元）',
]

# 默认字段顺序（子产品维度）- 21 个基础字段
# 依据：数据提取规范 § 0 规范 12 v3.9 权威清单（共 20 个 + v4.5 实际募集情况说明）
SUB_PRODUCT_FIELDS = [
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额',
    '子产品主标识',
    '实际募集规模（万元）',
]

# 混合维度字段顺序（4 字段命名规范）- 24 个字段
# v2.1.16 修复：去掉重复的"实际募集情况说明"（与"子产品实际募集情况说明"语义重复）
#   统一加"（万元）"后缀，与子产品维度字段名规范一致
MIXED_DIM_FIELDS = [
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '母产品实际募集规模（万元）',                  # 母产品扩展
    '母产品实际募集情况说明',                      # 母产品扩展
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额',
    '子产品主标识',
    '子产品实际募集规模（万元）',                  # 子产品扩展
    '子产品实际募集情况说明',                      # 子产品扩展
]


# ============================================================
# SQL 构建
# ============================================================

def build_query_sql(product_dimension, establish_type, start_date, end_date,
                     org_ids=None, point_date=None, investment_type=None,
                     parent_date_filter=False):
    """构建查询 SQL

    Args:
        product_dimension: 产品维度 (product / sub / both)
        establish_type: 成立类型 (point / range)
        start_date: 起始日期
        end_date: 结束日期
        org_ids: 机构 ID 列表
        point_date: 时间点成立的目标日期（仅 establish_type='point' 时使用）
        investment_type: 投资性质数字代码（1=固收/2=权益/3=衍生品/4=混合/5=现金管理），
                         None 表示不筛选。v2.1.18 新增。
        parent_date_filter: 是否按母产品实际成立日期过滤（仅混合维度生效）。
            True 时混合维度以 p_sub.actual_start_date **与 s.actual_start_date 同时**落在
            成立区间判定（母产品与子产品实际成立日期双条件 AND），并额外导出母产品
            实际成立日期/实际结束日期（parent_actual_start_date/end_date）。v2.2 新增，v2.3 收紧。

    Returns:
        str: SQL 语句
    """
    # 日期过滤
    if establish_type == ESTABLISH_SITUATION_TYPE_POINT:
        if point_date is None:
            point_date = end_date
        date_filter_product = f"p.actual_start_date = '{point_date}'"
        date_filter_sub = f"s.actual_start_date = '{point_date}'"
    else:
        date_filter_product = (
            f"p.actual_start_date >= '{start_date}' "
            f"AND p.actual_start_date <= '{end_date}'"
        )
        date_filter_sub = (
            f"s.actual_start_date >= '{start_date}' "
            f"AND s.actual_start_date <= '{end_date}'"
        )

    # v2.1.10 升级：允许空值 + 排除 5（SQL 层允许 NULL，DataFrame 层补充中文值过滤）
    raise_filter_product = f"AND (p.actual_raising_statement IS NULL OR p.actual_raising_statement <> {EXCLUDED_RAISING_STATEMENT})"
    raise_filter_sub = f"AND (s.actual_raising_statement IS NULL OR s.actual_raising_statement <> {EXCLUDED_RAISING_STATEMENT})"

    # 机构过滤
    # 子产品维度用 s.org_id，母产品维度用 p.org_id（母产品表 lh_dc_wealth_product 有 org_id 字段）
    org_filter = ''
    org_filter_product = ''
    if org_ids:
        org_ids_str = ','.join([str(o) for o in org_ids])
        org_filter = f'AND s.org_id IN ({org_ids_str})'
        org_filter_product = f'AND p.org_id IN ({org_ids_str})'

    # v2.1.18 新增：投资性质过滤（SQL 层筛选，提升性能）
    #   数字代码：1=固收/2=权益/3=衍生品/4=混合/5=现金管理
    #   依据：lh_dc_wealth_constant_dict (dict_type='investment_type')
    inv_type_filter = ''
    if investment_type is not None:
        inv_type_filter = f'AND cls.investment_type = {int(investment_type)}'

    if product_dimension == ESTABLISH_SITUATION_DIM_PRODUCT:
        # 母产品维度
        # v2.1.9 修复：以下 7 个字段不在 product 表，参照子产品维度 LEFT JOIN 关联表取
        #   is_initial / internal_rating / main_flag -> lh_dc_wealth_sub_product (s.)
        #   bank_classification / org_abbreviation -> lh_dc_wealth_org (o.)
        #   investment_type / lh_secondary_classification1 -> lh_cal_wealth_classification (cls.)
        sql = f"""
        SELECT
            p.product_id,
            p.product_code,
            p.product_name,
            p.raising_type,
            p.actual_start_date,
            p.actual_end_date,
            p.actual_raising_statement,
            ROUND(p.actual_raising_amount / 10000.0, 4) AS actual_raising_amount_wan,
            p.raising_currency,
            p.open_type,
            p.is_multi_share,
            s.is_initial,
            p.min_holding_period,
            o.bank_classification,
            p.org_id,
            o.org_abbreviation,
            s.internal_rating,
            cls.investment_type,
            cls.lh_secondary_classification1,
            s.main_flag
        FROM lh_dc_wealth_product p
        LEFT JOIN lh_dc_wealth_sub_product s ON p.product_id = s.product_id AND s.valid = 1
        LEFT JOIN lh_dc_wealth_org o ON p.org_id = o.id AND o.valid = 1
        LEFT JOIN lh_cal_wealth_classification cls ON p.product_id = cls.product_id AND cls.valid = 1
        WHERE p.valid = 1
          AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
          {org_filter_product}
          AND {date_filter_product}
          {raise_filter_product}
          {inv_type_filter}
        -- 规范 47：母产品维度统一按 main_flag DESC（主份额优先）再 is_initial DESC（初始份额）取首条，
        --   保证同一母产品下代表性子产品最先出现（后续模块按 产品ID keep=first 即取主份额/初始份额）。
        ORDER BY p.product_code, s.main_flag DESC, s.is_initial DESC, s.sub_id ASC
        """
    elif product_dimension == ESTABLISH_SITUATION_DIM_SUB:
        # 子产品维度
        # v2.1.9 修复：子产品表没有 sub_product_code / product_name 字段（DESCRIBE 验证）
        #   实际表结构：sub_id, sub_name, sub_sname, product_id, product_code, sale_code, ...
        #   没有 sub_product_code / product_name——之前 SQL 触发 MySQL 1054 错误
        #   修复：sub_product_code 删除；product_name 改为 LEFT JOIN product 表取 p.product_name
        sql = f"""
        SELECT
            s.sub_id,
            s.sub_product_name,
            s.product_id,
            s.product_code,
            p.product_name,
            s.sale_code,
            s.actual_start_date,
            s.actual_end_date,
            s.actual_raising_statement,
            ROUND(s.actual_raising_amount / 10000.0, 4) AS actual_raising_amount_wan,
            -- v2.1.9 修复：以下 5 个字段在子产品表不存在，改从 product 表取（p.）
            p.raising_type,
            p.raising_currency,
            p.open_type,
            s.is_initial,
            p.is_multi_share,
            s.min_holding_period,
            s.main_flag,
            s.internal_rating,
            s.org_id,
            -- v2.1.9 修复：bank_classification / org_abbreviation 在 org 表
            o.bank_classification,
            o.org_abbreviation,
            -- v2.1.9 修复：investment_type / lh_secondary_classification1 在 classification 表
            cls.investment_type,
            cls.lh_secondary_classification1
        FROM lh_dc_wealth_sub_product s
        LEFT JOIN lh_dc_wealth_product p ON s.product_id = p.product_id AND p.valid = 1
        LEFT JOIN lh_cal_wealth_classification cls ON s.product_id = cls.product_id AND cls.valid = 1
        LEFT JOIN lh_dc_wealth_org o ON s.org_id = o.id AND o.valid = 1
        WHERE s.valid = 1
          AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
          {org_filter}
          AND {date_filter_sub}
          {raise_filter_sub}
          {inv_type_filter}
        -- v2.1.15 修复：子产品维度按 main_flag DESC 排序（主标识=1 在前）
        --   依据：数据提取规范 §2 子产品 main_flag 降序排序
        --   同一 (product_code, sale_code) 下，main_flag=1 的子产品排在前，
        --   后续去重（DISTINCT/keep='first'）取主产品，避免重复导出。
        --   规范 47：同 main_flag 下再按 is_initial DESC 取初始份额为更能代表产品。
        ORDER BY s.product_code, s.sale_code, s.main_flag DESC, s.is_initial DESC, s.sub_id ASC
        """
    else:
        # 混合维度（v2.1.6 规范）
        # v2.1.9 修复：s.product_name → p_sub.product_name（子产品表无 product_name）
        # v2.2 新增：parent_date_filter=True 时按母产品实际成立日期（p_sub.actual_start_date）
        #   判定成立区间，并额外导出母产品实际成立日期/实际结束日期（parent_actual_start_date/end_date）
        # v2.3 收紧：parent_date_filter=True 时母产品与子产品实际成立日期**同时**落在区间
        #   （母+子双条件 AND），匹配"母产品和子产品成立日期都在 X 月"的需求口径
        if parent_date_filter:
            if establish_type == ESTABLISH_SITUATION_TYPE_POINT:
                date_filter_mixed = (
                    f"p_sub.actual_start_date = '{point_date or end_date}' "
                    f"AND s.actual_start_date = '{point_date or end_date}'"
                )
            else:
                date_filter_mixed = (
                    f"p_sub.actual_start_date >= '{start_date}' "
                    f"AND p_sub.actual_start_date <= '{end_date}' "
                    f"AND s.actual_start_date >= '{start_date}' "
                    f"AND s.actual_start_date <= '{end_date}'"
                )
            parent_date_cols = (
                ',\n            p_sub.actual_start_date AS parent_actual_start_date,\n'
                '            p_sub.actual_end_date AS parent_actual_end_date'
            )
        else:
            date_filter_mixed = date_filter_sub
            parent_date_cols = ''
        sql = f"""
        SELECT
            s.sub_id,
            s.sub_product_name,
            s.product_id,
            s.product_code,
            p_sub.product_name,
            s.sale_code,
            s.actual_start_date,
            s.actual_end_date,
            s.actual_raising_statement,
            ROUND(s.actual_raising_amount / 10000.0, 4) AS actual_raising_amount_wan,
            -- v2.1.9 修复：5 个字段从 product 表取（p_sub.）
            p_sub.raising_type,
            p_sub.raising_currency,
            p_sub.open_type,
            s.is_initial,
            p_sub.is_multi_share,
            s.min_holding_period,
            s.main_flag,
            s.internal_rating,
            s.org_id,
            -- v2.1.9 修复：bank_classification / org_abbreviation 在 org 表
            o.bank_classification,
            o.org_abbreviation,
            -- v2.1.9 修复：investment_type / lh_secondary_classification1 在 classification 表
            cls.investment_type,
            cls.lh_secondary_classification1,
            p_sub.actual_raising_statement AS parent_raising_statement,
            ROUND(p_sub.actual_raising_amount / 10000.0, 4) AS parent_raising_amount_wan{parent_date_cols}
        FROM lh_dc_wealth_sub_product s
        LEFT JOIN lh_dc_wealth_product p_sub ON s.product_id = p_sub.product_id AND p_sub.valid = 1
        LEFT JOIN lh_cal_wealth_classification cls ON s.product_id = cls.product_id AND cls.valid = 1
        LEFT JOIN lh_dc_wealth_org o ON s.org_id = o.id AND o.valid = 1
        WHERE s.valid = 1
          AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
          {org_filter}
          AND {date_filter_mixed}
          {raise_filter_sub}
          {inv_type_filter}
        -- v2.1.16 修复：混合维度也按 main_flag DESC 排序（与子产品维度一致）
        --   规范 47：同 main_flag 下再按 is_initial DESC 取初始份额
        ORDER BY s.product_code, s.sale_code, s.main_flag DESC, s.is_initial DESC, s.sub_id ASC
        """

    return sql


def rename_fields(df, product_dimension):
    """字段重命名（数据库字段 → 中文标签）"""
    # v2.1.9 修复：删除 'sub_product_code'（子产品表无此字段）
    rename_map = {
        'product_id': '产品ID',
        'sub_id': '子产品ID',
        'product_code': '登记编码',
        'product_name': '母产品名称',
        'sub_product_name': '子产品名称',
        'sale_code': '发行机构销售代码',
        'org_abbreviation': '发行机构',
        'bank_classification': '发行机构类型',
        'raising_type': '募集方式',
        'actual_start_date': '产品实际成立日期',
        'actual_end_date': '产品实际结束日期',
        'actual_raising_statement': '实际募集情况说明',
        'actual_raising_amount_wan': '实际募集规模（万元）',
        'raising_currency': '募集币种',
        'open_type': '开放类型',
        'is_initial': '是否初始份额',
        'is_multi_share': '是否多份额',
        'min_holding_period': '最短持有期限（天）',
        'main_flag': '子产品主标识',
        'internal_rating': '风险等级',
        'investment_type': '投资性质',
        'lh_secondary_classification1': '投资性质二级',
    }

    # v2.1.16 修复：混合维度特殊字段命名
    #   母产品字段：加"（万元）"后缀（与子产品维度规范一致）
    #   子产品字段：从默认名改为带"子产品"前缀的规范名（避免与母产品字段混淆）
    if product_dimension == ESTABLISH_SITUATION_DIM_BOTH:
        rename_map['parent_raising_statement'] = '母产品实际募集情况说明'
        rename_map['parent_raising_amount_wan'] = '母产品实际募集规模（万元）'
        # v2.2 新增：母产品实际成立日期/实际结束日期（按母产品成立日期过滤时导出）
        rename_map['parent_actual_start_date'] = '母产品实际成立日期'
        rename_map['parent_actual_end_date'] = '母产品实际结束日期'
        # 子产品字段特化（覆盖默认映射）
        rename_map['actual_raising_statement'] = '子产品实际募集情况说明'
        rename_map['actual_raising_amount_wan'] = '子产品实际募集规模（万元）'

    df = df.rename(columns=rename_map)
    return df


def get_field_order(product_dimension):
    """获取字段顺序"""
    if product_dimension == ESTABLISH_SITUATION_DIM_PRODUCT:
        return list(MOTHER_PRODUCT_FIELDS)
    elif product_dimension == ESTABLISH_SITUATION_DIM_SUB:
        return list(SUB_PRODUCT_FIELDS)
    else:
        return list(MIXED_DIM_FIELDS)


def dedupe_mother_product(df):
    """母产品维度去重：每母产品（产品ID）取一条代表性子产品（纯函数，v2.3 / 规范 47）。

    核心原则（数据提取规范 规范 47：母产品维度统一口径）：
      按 子产品主标识（main_flag）降序 → 是否初始份额（is_initial）降序 排序后取首条；
      即主份额优先，同 main_flag 下初始份额优先。

    本函数在 DataFrame 上按 子产品主标识（main_flag）降序、是否初始份额（is_initial）降序排序，
    再按 产品ID keep=first 取每个母产品的一条代表性子产品。
    解决此前"SQL 仅按 product_code 排序 + 盲取首条"导致选中非代表性子产品的问题。

    参数:
      df: 成立情况母产品维度 DataFrame（须含列 产品ID、是否初始份额、子产品主标识）。

    返回:
      pd.DataFrame: 去重后的代表性子产品记录（每母产品一条）。
    """
    if df is None or df.empty:
        return df
    if '产品ID' not in df.columns:
        return df.drop_duplicates().reset_index(drop=True) if not df.empty else df
    _sort_cols = []
    for _c, _asc in [('子产品主标识', False), ('是否初始份额', False)]:
        if _c in df.columns:
            _sort_cols.append((_c, _asc))
    if _sort_cols:
        df = df.sort_values(
            by=[c for c, _ in _sort_cols],
            ascending=[a for _, a in _sort_cols],
            kind='mergesort').reset_index(drop=True)
    return df.drop_duplicates(subset=['产品ID'], keep='first').reset_index(drop=True)


# ============================================================
# 主导出函数
# ============================================================

def export_establishment_situation(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    establish_type: str = ESTABLISH_SITUATION_TYPE_RANGE,
    product_dimension: str = ESTABLISH_SITUATION_DIM_SUB,
    point_date: Optional[str] = None,
    org_ids: Optional[List[int]] = None,
    non_interactive: bool = True,
    output_path: Optional[str] = None,
    field_filters: Optional[Dict] = None,
    parent_date_filter: bool = False,  # v2.2 新增
    logger=None,
) -> Dict:
    """成立情况导出主函数（v2.1.6）

    Args:
        start_date: 起始日期
        end_date: 结束日期
        establish_type: 成立类型
        product_dimension: 产品维度
        point_date: 时间点成立的目标日期
        org_ids: 机构 ID 列表
        non_interactive: 非交互模式
        output_path: 输出路径
        field_filters: 业务字段值筛选条件（v2.1.18 新增）
            支持的 key：'投资性质'（值为中文列表，如 ['权益类']）
            其它字段筛选在 DataFrame 层面执行
        logger: 日志对象

    Returns:
        dict: {
            'row_count': 总行数,
            'establish_type': 成立类型,
            'product_dimension': 产品维度,
            'raising_statement_check': 实际募集情况说明校验结果,
            'field_count': 字段数,
        }
    """
    # v2.1.7：日期参数 None 时使用当前日期派生
    if start_date is None:
        start_date = _get_month_start(datetime.now().strftime('%Y-%m-%d'))
    if end_date is None:
        end_date = _get_month_end(datetime.now().strftime('%Y-%m-%d'))

    if logger:
        logger.info(f'成立情况导出：成立类型={establish_type}, 产品维度={product_dimension}')
        logger.info(f'  日期范围: {start_date} ~ {end_date}')
        if field_filters:
            logger.info(f'  业务字段筛选: {field_filters}')

    # v2.1.18 新增：投资性质中文 -> 数字代码映射
    #   依据：lh_dc_wealth_constant_dict (dict_type='investment_type')
    INVESTMENT_TYPE_CODE_MAP = {
        '固定收益类': 1,
        '权益类': 2,
        '商品及金融衍生品类': 3,
        '混合类': 4,
        '现金管理类': 5,
    }

    # 从 field_filters 中提取投资性质筛选，转成数字代码供 SQL 层使用
    investment_type_code = None
    if field_filters and '投资性质' in field_filters:
        inv_values = field_filters['投资性质']
        # inv_values 可能是列表 ['权益类'] 或 dict {'values': [...], 'match_mode': ...}
        if isinstance(inv_values, dict):
            inv_values = inv_values.get('values', [])
        if inv_values:
            # 取第一个值（投资性质通常只选一个）
            inv_label = inv_values[0]
            investment_type_code = INVESTMENT_TYPE_CODE_MAP.get(inv_label)
            if investment_type_code is None and logger:
                logger.warning(f'  投资性质 "{inv_label}" 未找到对应数字代码，跳过 SQL 层筛选')

    # 1. 数据库连接
    db = mm.CMyDb(dbname=DB_NAME)
    db.connect_db()

    try:
        # 2. 构建并执行 SQL
        sql = build_query_sql(
            product_dimension=product_dimension,
            establish_type=establish_type,
            start_date=start_date,
            end_date=end_date,
            org_ids=org_ids,
            point_date=point_date,
            investment_type=investment_type_code,
            parent_date_filter=parent_date_filter,
        )
        r = db.read_data(sql)
        df = pd.DataFrame(r) if r else pd.DataFrame()
        if logger:
            logger.info(f'  查询到 {len(df)} 条记录')

        if df.empty:
            return {
                'row_count': 0,
                'establish_type': establish_type,
                'product_dimension': product_dimension,
                'raising_statement_check': {'passed': True, 'total_count': 0, 'excluded_count': 0, 'included_count': 0},
                'field_count': 0,
            }

        # 3. 字段重命名
        df = rename_fields(df, product_dimension)

        # 3.1 子产品维度去重（v2.1.15 新增，v2.1.16 扩展到混合维度）
        #   同一 (产品ID, 发行机构销售代码) 下可能存在 main_flag=0/1 两条子产品记录
        #   SQL 已按 main_flag DESC 排序，此处用 drop_duplicates 保留第一条（即主标识=1 的主产品）
        #   依据：数据提取规范 §2.3 子产品 main_flag 降序排序
        # v2.1.16 修复：混合维度也需要去重（之前只对 sub 维度生效，导致 both 维度出现重复行）
        # v2.3 新增 / 规范 47 统一：母产品维度去重 —— 每母产品（产品ID）取一条代表性子产品，
        #   按 main_flag DESC（主份额优先）+ is_initial DESC（初始份额）排序后 keep=first，
        #   避免此前“SQL 仅按 product_code 排序 + 盲取首条”导致取到非代表性子产品。
        #   若代表性子产品仍为 非初始份额（是否初始份额=否），由检查规则 R079 记录为底层数据错误。
        if product_dimension == ESTABLISH_SITUATION_DIM_PRODUCT:
            _before = len(df)
            df = dedupe_mother_product(df)
            _after = len(df)
            if logger and _before != _after:
                logger.info(f'  v2.3 母产品维度去重：{_before} -> {_after} 条 '
                            f'（按 产品ID keep=first，main_flag=1 优先、is_initial=1 次之，规范 47）')
        elif product_dimension in (ESTABLISH_SITUATION_DIM_SUB, ESTABLISH_SITUATION_DIM_BOTH):
            _before = len(df)
            _dedup_keys = ['产品ID', '发行机构销售代码']
            _exist_keys = [k for k in _dedup_keys if k in df.columns]
            if _exist_keys:
                df = df.drop_duplicates(subset=_exist_keys, keep='first').reset_index(drop=True)
                _after = len(df)
                if logger and _before != _after:
                    logger.info(f'  v2.1.15 子产品去重：{_before} -> {_after} 条 '
                                f'（按 {_exist_keys} keep=first，main_flag=1 优先）')

        # 3.5 字典翻译（v2.1.9 新增，v2.1.16 升级）
        #   之前只有 rename_fields（列名 rename），数据值仍是字典码（如 bc=3）
        #   现在按 query_engine.py 模式做 apply_yes_no_columns + apply_dict_labels_batch
        #   翻译：发行机构类型(bc)、募集方式、风险等级、实际募集情况说明、
        #         投资性质、开放类型、募集币种
        # v2.1.16 修复：混合维度下"母产品实际募集情况说明"也需要字典翻译
        #   之前 parent_raising_statement 未翻译，导致显示数字 1/2/4 而非中文
        df = apply_yes_no_columns(df, ['是否初始份额', '是否多份额', '子产品主标识'])
        # 用 _label 列覆盖原值（让 是/否 替换 0/1），然后删除 _label
        for col in ['是否初始份额', '是否多份额', '子产品主标识']:
            label_col = col + '_label'
            if label_col in df.columns:
                df[col] = df[label_col]
                df = df.drop(columns=[label_col])

        # v2.1.16：根据维度动态构建字典翻译列表
        _dict_translate_pairs = [
            ('发行机构类型', 'bank_classification'),
            ('募集方式', 'raising_type'),
            ('风险等级', 'internal_rating'),
            ('投资性质', 'investment_type'),
            ('开放类型', 'open_type'),
            ('募集币种', 'currency'),
        ]
        if product_dimension == ESTABLISH_SITUATION_DIM_BOTH:
            # 混合维度：子产品和母产品的募集情况说明都需要翻译
            _dict_translate_pairs.append(('子产品实际募集情况说明', 'actual_raising_statement'))
            _dict_translate_pairs.append(('母产品实际募集情况说明', 'actual_raising_statement'))
        else:
            _dict_translate_pairs.append(('实际募集情况说明', 'actual_raising_statement'))

        df = apply_dict_labels_batch(df, db, _dict_translate_pairs, use_log=logger)
        # 删掉原始数字列，保留 _label 列（让中文作为最终值）
        # v2.1.9 简化：直接覆盖原列（rename + 中文值替换）
        for col, dict_type in _dict_translate_pairs:
            label_col = col + '_label'
            if label_col in df.columns:
                df[col] = df[label_col]
                df = df.drop(columns=[label_col])
        # 删除中间列 org_id（不该出现在导出中）
        if 'org_id' in df.columns:
            df = df.drop(columns=['org_id'])

        # v2.1.10 升级：DataFrame 层过滤（允许空值 + 排除 5 / "募集失败" / "失败"）
        #   SQL 层已排除 actual_raising_statement = 5（同时允许 NULL）
        #   此处补充：排除字典翻译后中文值为"募集失败"/"失败"的记录，保留空值
        # v2.1.16 修复：混合维度下字段名为"子产品实际募集情况说明"
        _raise_field = '子产品实际募集情况说明' if product_dimension == ESTABLISH_SITUATION_DIM_BOTH else '实际募集情况说明'
        if _raise_field in df.columns:
            _before_count = len(df)
            _excluded_values = [5, '5', '募集失败', '失败']
            _mask_keep = df[_raise_field].isna() | (~df[_raise_field].isin(_excluded_values))
            df = df[_mask_keep].reset_index(drop=True)
            if logger:
                _excluded_count = _before_count - len(df)
                logger.info(f'  v2.1.10 过滤：排除 {_excluded_count} 条（值=5/"募集失败"/"失败"），'
                            f'保留 {len(df)} 条（含空值）')

        # 4. 实际募集情况说明校验（确保 ≠ 5）
        raise_check = validate_raising_statement_not_5(df, raise_field=_raise_field, logger=logger)
        if logger:
            logger.info(f'  实际募集情况说明校验: 总 {raise_check["total_count"]} 条，'
                        f'排除 {raise_check["excluded_count"]} 条，'
                        f'保留 {raise_check["included_count"]} 条')

        # 5. 字段顺序
        field_order = get_field_order(product_dimension)
        existing = [c for c in field_order if c in df.columns]
        extras = [c for c in df.columns if c not in existing]
        df = df[existing + extras]

        # 5.1 v2.2 新增：母产品实际成立日期/实际结束日期列位置固定
        #   插入锚点：母产品实际募集规模（万元）之前（母产品扩展块起始）
        #   仅当列存在时执行（非 parent_date_filter 场景无此列，跳过）
        if product_dimension == ESTABLISH_SITUATION_DIM_BOTH:
            _anchor = '母产品实际募集规模（万元）'
            for _new_col in ('母产品实际结束日期', '母产品实际成立日期'):
                if _new_col in df.columns:
                    _cols = list(df.columns)
                    _cols.remove(_new_col)
                    _idx = _cols.index(_anchor) if _anchor in _cols else len(_cols)
                    _cols.insert(_idx, _new_col)
                    df = df[_cols]

        # 6. 混合维度字段名规范校验（v2.1.16 升级：warn → raise）
        if product_dimension == ESTABLISH_SITUATION_DIM_BOTH:
            # 混合维度使用 4 字段命名规范
            required_fields = [
                '母产品实际募集规模（万元）',
                '母产品实际募集情况说明',
                '子产品实际募集规模（万元）',
                '子产品实际募集情况说明',
            ]
            missing = [f for f in required_fields if f not in df.columns]
            if missing:
                raise ValueError(
                    f'混合维度字段缺失: {missing}。'
                    f'请检查 rename_fields 的 both 分支是否正确映射了子产品字段。'
                )

        # v2.1.20 新增：DataFrame 层业务字段值筛选
        #   支持募集方式、募集币种、风险等级、是否初始份额等字段的筛选
        #   在字典翻译后执行（翻译前是数字代码，翻译后是中文值）
        if field_filters:
            _before_filter = len(df)
            for field_name, filter_value in field_filters.items():
                # 跳过投资性质（已在 SQL 层筛选）
                if field_name == '投资性质':
                    continue
                # 跳过字符串字段（dict 格式，由其他机制处理）
                if isinstance(filter_value, dict):
                    continue
                if field_name not in df.columns:
                    if logger:
                        logger.warning(f'  v2.1.20 筛选：字段 "{field_name}" 不在 DataFrame 中，跳过')
                    continue

                values = filter_value if isinstance(filter_value, list) else [filter_value]
                _before = len(df)

                if field_name == '募集币种' and '外币' in values:
                    # "外币" = 非人民币（排除人民币和空值）
                    df = df[
                        df['募集币种'].notna()
                        & (df['募集币种'].astype(str).str.strip() != '')
                        & (df['募集币种'] != '人民币')
                    ].reset_index(drop=True)
                else:
                    df = df[df[field_name].isin(values)].reset_index(drop=True)

                _after = len(df)
                if logger and _before != _after:
                    logger.info(f'  v2.1.20 筛选：{field_name}={values}，'
                                f'{_before} → {_after} 条（排除 {_before - _after} 条）')

            if logger and _before_filter != len(df):
                logger.info(f'  v2.1.20 总筛选：{_before_filter} → {len(df)} 条')

        # 7. 保存（可选）
        if output_path:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='成立情况', index=False)
                # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
                from disclaimer_sheet import add_disclaimer_sheet
                add_disclaimer_sheet(writer.book)
            if logger:
                logger.info(f'  已保存: {output_path}')

        return {
            'row_count': len(df),
            'establish_type': establish_type,
            'product_dimension': product_dimension,
            'raising_statement_check': raise_check,
            'field_count': len(df.columns),
            'start_date': start_date,
            'end_date': end_date,
            'point_date': point_date,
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

    parser = argparse.ArgumentParser(description='成立情况导出 v2.1.6')
    # v2.1.7：不硬编码日期
    parser.add_argument('--start-date', default=None)
    parser.add_argument('--end-date', default=None)
    parser.add_argument('--establish-type', choices=['point', 'range'],
                        default='range')
    parser.add_argument('--product-dimension', choices=['product', 'sub', 'both'],
                        default='sub')
    parser.add_argument('--point-date', default=None, help='时间点成立的目标日期')
    parser.add_argument('--non-interactive', action='store_true', default=True)

    args = parser.parse_args()
    logger = my_log.MyLogger(name=f'establish_v2_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    print('=' * 70)
    print('成立情况导出 v2.1.6')
    print('=' * 70)
    print(f'日期范围: {args.start_date} ~ {args.end_date}')
    print(f'成立类型: {args.establish_type}')
    print(f'产品维度: {args.product_dimension}')

    result = export_establishment_situation(
        start_date=args.start_date,
        end_date=args.end_date,
        establish_type=args.establish_type,
        product_dimension=args.product_dimension,
        point_date=args.point_date,
        non_interactive=args.non_interactive,
        logger=logger,
    )

    print()
    print('=' * 70)
    print('导出完成')
    print('=' * 70)
    print(f'  总行数: {result["row_count"]}')
    print(f'  字段数: {result["field_count"]}')
    rc = result['raising_statement_check']
    print(f'  实际募集情况说明 ≠ 5 校验: 保留 {rc["included_count"]}/{rc["total_count"]} 条')

    return result


if __name__ == '__main__':
    main()
