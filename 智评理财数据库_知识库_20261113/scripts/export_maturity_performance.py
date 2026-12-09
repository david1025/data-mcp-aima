#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_maturity_performance - 到期表现导出模块（v2.7）

版本: v2.7
创建日期: 2026-07-26
最后更新: 2026-11-11（机构范围参数化，移除硬编码理财子公司限制）

v2.7 变更（2026-11-11）：
  - build_query_sql / export_maturity_performance 新增 bank_classifications 入参，
    移除 SQL 中硬编码的 `o.bank_classification IN (1, 2, 3, 4, 5)`。
    机构范围一律由调用方（确认项「机构范围」/用户提示词/任务显式参数）决定，
    None 表示不按机构类型收窄；未指定时的阻断由适配器负责。

v2.1.26 修正（2026-10-16）：
  - compute_benchmark_judgment：收益率或兑付时基准任一为空时，判断列保留空值（不再误判为"否"）。
    依据《导出空值填充规则规范》§2.2/§2.4；旧实现 `NaN >= NaN` 恒为 False。

v2.1.5 新增规范：
  1. 双重强制确认：
     - 到期含义：投资周期到期 vs 产品到期（强制确认）
     - 兑付收益率类型：多选（披露/计算/综合）
     - 业绩比较基准维度：多选（4 种）
  2. 字段规范（选项 ② - 完整版）：
     1. 产品基本信息（20 个默认字段）
     2. 投资周期开始日期
     3. 投资周期结束日期
     4. 兑付类型
     5. 兑付数据备注
     6. 选择的兑付收益率
     7. 与业绩比较基准的判断结果
     8. 与业绩比较基准超过的幅度
  3. 唯一性判断：默认 4 字段组合，可自定义
  4. 数据来源：lh_dc_wealth_payment_summary（核心兑付表）

数据源：
  - lh_dc_wealth_sub_product（子产品基本信息）
  - lh_dc_wealth_payment_summary（兑付情况汇总表 - 核心）
  - lh_dc_wealth_product（母产品基本信息）
  - lh_dc_wealth_org（机构信息）
  - lh_cal_wealth_classification（产品分类）

使用方式：
    from export_maturity_performance import export_maturity_performance
    result = export_maturity_performance(
        start_date='YYYY-MM-DD',
        end_date='YYYY-MM-DD',
        caliber='investment_cycle',
        yield_types=['combined'],
        benchmark_dims=['exceed_floor', 'exceed_central'],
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

from export_sheet_constants import MAIN_DATA_SHEET_NAME

# 日期派生工具（v2.1.7）
# v2.1.7 修复：删除未使用的导入
# - get_target_year, get_year_start, derive_default_dates: 未使用
from year_table_lookback import (
    get_month_start as _get_month_start,
    get_month_end as _get_month_end,
)

from export_confirmation import (
    confirm_maturity_meaning,
    confirm_payment_yield_types,
    confirm_benchmark_dimensions,
    confirm_uniqueness_keys,
    validate_yield_benchmark_match,
    get_maturity_performance_default_config,
    MATURITY_MEANING_INVESTMENT_CYCLE,
    MATURITY_MEANING_PRODUCT,
    PAYMENT_YIELD_DISCLOSED,
    PAYMENT_YIELD_CALCULATED,
    PAYMENT_YIELD_COMBINED,
    BENCHMARK_EXPORT_FLOOR,
    BENCHMARK_EXPORT_CENTRAL,
    BENCHMARK_EXPORT_CAP,
    BENCHMARK_EXPORT_NONE,
    DEFAULT_MATURITY_UNIQUENESS_KEYS,
)


# ============================================================
# 配置常量
# ============================================================

DB_NAME = 'lh_dc_wealth_investment'
BATCH_SIZE = 500

# v2.1.29 新增：到期表现默认排序规则与唯一性检查字段（自动执行，不作为确认环节）
#   唯一性检查字段：登记编码 + 发行机构销售代码 + 投资周期开始日期 + 投资周期结束日期
#   默认排序规则：登记编码升序 + 发行机构销售代码升序 + 投资周期开始日期升序 + 投资周期结束日期升序
MATURITY_DEFAULT_SORT_CONFIG = [
    ('登记编码', True),
    ('发行机构销售代码', True),
    ('投资周期开始日期', True),
    ('投资周期结束日期', True),
]
MATURITY_DEFAULT_UNIQUE_FIELDS = [
    '登记编码', '发行机构销售代码', '投资周期开始日期', '投资周期结束日期',
]

# 收益率字段映射
PAYMENT_YIELD_FIELD_MAP = {
    PAYMENT_YIELD_DISCLOSED: ('payment_yield', '披露兑付收益率（%）'),
    PAYMENT_YIELD_CALCULATED: ('cal_payment_yield', '计算兑付收益率（%）'),
    PAYMENT_YIELD_COMBINED: ('combined_payment_yield', '综合兑付收益率（%）'),
}

# 业务比较基准字段名（v2.1.6 修正：使用 payed_benchmark_* 字段名）
BENCHMARK_FIELDS = {
    'min': '业绩比较基准下限（%）',         # payed_benchmark_min
    'middle': '业绩比较基准中枢（%）',      # payed_benchmark_middle
    'max': '业绩比较基准上限（%）',          # payed_benchmark_max
}

# 业务比较基准列名模板
BENCHMARK_COL_TEMPLATES = {
    'exceed_floor': '兑付收益率是否达到业绩比较基准下限',
    'exceed_central': '兑付收益率是否达到业绩比较基准中枢',
    'exceed_cap': '兑付收益率是否达到业绩比较基准上限',
    'magnitude_floor': '兑付收益率超过业绩比较基准下限（%）',
    'magnitude_central': '兑付收益率超过业绩比较基准中枢（%）',
    'magnitude_cap': '兑付收益率超过业绩比较基准上限（%）',
}


# ============================================================
# 字段顺序定义（v2.1.5 规范）
# ============================================================

# 基础信息字段（21 个默认字段）
BASIC_INFO_FIELDS = [
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期', '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额',
    '子产品主标识',
]

# 完整字段顺序（选项 完整版）
def get_final_field_order(yield_types, benchmark_dims, caliber):
    """根据用户配置生成最终字段顺序（v2.1.5 规范）

    字段顺序：
    1. 产品基本信息
    2. 投资周期开始日期
    3. 投资周期结束日期
    4. 兑付类型
    5. 兑付数据备注
    6. 选择的兑付收益率
    7. 选择的兑付收益率与业绩比较基准的判断结果
    8. 选择的兑付收益率与业绩比较基准超过的幅度

    说明：两种到期含义（投资周期到期 / 产品到期）均为存在兑付记录的结果，
    均含投资周期起止日期，因此统一使用完整版字段顺序。
    """
    order = list(BASIC_INFO_FIELDS)

    # 投资周期起止日期 + 兑付类型 + 兑付数据备注
    order.extend(['投资周期开始日期', '投资周期结束日期'])
    order.extend(['兑付类型', '兑付数据备注'])

    # 6. 选择的兑付收益率
    for y_type in yield_types:
        _, cn_name = PAYMENT_YIELD_FIELD_MAP[y_type]
        order.append(cn_name)

    # 7. 业绩比较基准相关（v2.1.17 修复：字段顺序 基准值→是否达到→超过幅度）
    #   原代码顺序是"是否达到"→"超过幅度"（问题：基准值与判断列不连续）
    #   新顺序：每个基准的"基准值" + "是否达到" + "超过幅度" 三列相邻
    #   字段命名也调整：
    #     - "超过业绩比较基准X（%）" → "超过业绩比较基准X幅度（%）"（更明确"幅度"）
    #     - 保留"是否达到"原名（用户问题中使用的字段名）
    for dim in benchmark_dims:
        if dim == BENCHMARK_EXPORT_FLOOR:
            order.append('业绩比较基准下限（%）')
            for y_type in yield_types:
                _, cn_name = PAYMENT_YIELD_FIELD_MAP[y_type]
                yield_short = cn_name.replace('兑付收益率', '').replace('（%）', '')
                order.append(f'{yield_short}兑付收益率是否达到业绩比较基准下限')
                order.append(f'{yield_short}兑付收益率超过业绩比较基准下限幅度（%）')
        elif dim == BENCHMARK_EXPORT_CENTRAL:
            order.append('业绩比较基准中枢（%）')
            for y_type in yield_types:
                _, cn_name = PAYMENT_YIELD_FIELD_MAP[y_type]
                yield_short = cn_name.replace('兑付收益率', '').replace('（%）', '')
                order.append(f'{yield_short}兑付收益率是否达到业绩比较基准中枢')
                order.append(f'{yield_short}兑付收益率超过业绩比较基准中枢幅度（%）')
        elif dim == BENCHMARK_EXPORT_CAP:
            order.append('业绩比较基准上限（%）')
            for y_type in yield_types:
                _, cn_name = PAYMENT_YIELD_FIELD_MAP[y_type]
                yield_short = cn_name.replace('兑付收益率', '').replace('（%）', '')
                order.append(f'{yield_short}兑付收益率是否达到业绩比较基准上限')
                order.append(f'{yield_short}兑付收益率超过业绩比较基准上限幅度（%）')
        # BENCHMARK_EXPORT_NONE: 不生成任何业绩比较基准列

    return order


# ============================================================
# 数据查询与处理
# ============================================================

def _normalize_maturity_meaning(caliber):
    """兼容归一化：将历史口径值映射到新的到期含义标识

    历史口径值（已废弃）：
      - 'actual_end_date'  → product（产品到期）
      - 'revenue_end_date' → investment_cycle（投资周期到期）
    新常量见 export_confirmation.MATURITY_MEANING_*。
    """
    if caliber in (MATURITY_MEANING_PRODUCT, 'actual_end_date'):
        return MATURITY_MEANING_PRODUCT
    # 默认（含 MATURITY_MEANING_INVESTMENT_CYCLE 与历史 'revenue_end_date'）→ 投资周期到期（推荐）
    return MATURITY_MEANING_INVESTMENT_CYCLE


def build_query_sql(caliber, start_date, end_date, yield_types, org_ids=None, field_filters=None, db=None,
                    bank_classifications=None):
    """构建查询 SQL（v2.1.5 规范 + v2.1.17 支持 field_filters）

    Args:
        caliber: 到期含义（investment_cycle=投资周期到期（推荐）/ product=产品到期）
        start_date: 起始日期
        end_date: 结束日期
        yield_types: 兑付收益率类型列表
        org_ids: 机构 ID 列表（None=不按机构 ID 收窄）
        bank_classifications: 发行机构类型编码列表（None=不按机构类型收窄）
            v2.7（2026-11-11）：机构范围改由确认项/提示词驱动，SQL 不再硬编码
            `bank_classification IN (1,2,3,4,5)`（原实现把范围锁死为理财子公司）。
        field_filters: 业务字段值筛选 dict
            支持的字段（与到期表现导出相关）：
              - 投资性质: 中文标签列表（自动转 dict_value 数字）
              - 投资性质二级: 字符串列表（与 c.lh_secondary_classification1 直接匹配）
              - 风险等级: 列表（与 s.internal_rating 直接匹配）
              - 募集方式: 列表（与 p.raising_type 直接匹配）
              - 发行机构类型: 中文标签列表（自动转 dict_value 数字）
              - 是否初始份额: 列表（0/1）
              - 是否多份额: 列表（0/1）
            例：{'投资性质': ['权益类']} → SQL 中追加
                AND c.investment_type IN (2)
        db: 数据库连接（用于字典翻译中文→数字 ID）
    """
    # 收益率字段
    yield_fields = [PAYMENT_YIELD_FIELD_MAP[y][0] for y in yield_types]
    yield_field_str = ', '.join([f'ps.{f}' for f in yield_fields])

    # v2.1.17 修复：业务字段值筛选（field_filters）
    #   关键：列名以数据库实际列名为准（已修正：c.investment_type 非 c.lh_investment_type）
    #   数字字段（投资性质、发行机构类型）需先做中文→数字翻译
    _FIELD_FILTER_MAP = {
        '投资性质': ('c.investment_type', 'dict_investment_type'),
        '投资性质二级': ('c.lh_secondary_classification1', 'string'),
        '风险等级': ('s.internal_rating', 'string'),
        '募集方式': ('p.raising_type', 'string'),
        '发行机构类型': ('o.bank_classification', 'dict_bank_classification'),
        '是否初始份额': ('s.is_initial', 'int'),
        '是否多份额': ('p.is_multi_share', 'int'),
    }
    extra_where = ''
    if field_filters:
        for fk, fvals in field_filters.items():
            if fk not in _FIELD_FILTER_MAP:
                continue
            col, ftype = _FIELD_FILTER_MAP[fk]
            if not fvals:
                continue
            if ftype == 'int':
                vals_str = ','.join([str(int(v)) for v in fvals])
            elif ftype.startswith('dict_'):
                # 字典翻译：中文标签 → 数字 dict_value
                dict_type = ftype.split('_', 1)[1]
                if db is not None:
                    from data_extraction_utils import get_dict_labels
                    # 先获取所有 dict_value → dict_label 映射
                    label_map = get_dict_labels(db, dict_type, use_log=None)
                    # 反向：label → value
                    label_to_value = {label: value for value, label in label_map.items()}
                    translated = []
                    for v in fvals:
                        if v in label_to_value:
                            translated.append(str(label_to_value[v]))
                        else:
                            # 如果已是数字，原样使用
                            try:
                                translated.append(str(int(v)))
                            except (ValueError, TypeError):
                                pass
                    vals_str = ','.join(translated)
                else:
                    # 无 db 时跳过（避免误删数据）
                    continue
            else:
                # string：用单引号包裹并转义
                vals_str = ','.join([f"'{str(v).replace(chr(39), chr(39)+chr(39))}'" for v in fvals])
            if vals_str:
                extra_where += f' AND {col} IN ({vals_str})'

    meaning = _normalize_maturity_meaning(caliber)

    # 产品基础集合（WHERE）：按产品实际到期日落在统计区间。产品维度不可因兑付空缺而减少，
    # 因此兑付表一律使用 LEFT JOIN，兑付匹配条件仅作用于 ON 子句。
    product_date_filter = (
        f"s.actual_end_date >= '{start_date}' "
        f"AND s.actual_end_date <= '{end_date}'"
    )

    if meaning == MATURITY_MEANING_PRODUCT:
        # 选项二：产品到期（LEFT JOIN 保留产品维度）
        #   仅关联 到期日 = 产品实际到期日 的兑付记录；无此记录的开放式产品，兑付字段为空
        join_payment = 'LEFT JOIN'
        payment_condition = "s.sub_id = ps.sub_id AND ps.revenue_end_date = s.actual_end_date"
    else:
        # 选项一：投资周期到期（推荐，LEFT JOIN 保留产品维度）
        #   关联所有和产品匹配上、且投资周期结束日落在统计区间的兑付记录（无到期日=实际到期日限制）
        join_payment = 'LEFT JOIN'
        payment_condition = (
            f"s.sub_id = ps.sub_id "
            f"AND ps.revenue_end_date >= '{start_date}' "
            f"AND ps.revenue_end_date <= '{end_date}'"
        )

    org_filter = ''
    if org_ids:
        org_ids_str = ','.join([str(o) for o in org_ids])
        org_filter = f'AND s.org_id IN ({org_ids_str})'

    # v2.7（2026-11-11）：机构类型范围由入参决定；None=不限（全部发行人）
    org_class_filter = ''
    if bank_classifications:
        _bc_str = ','.join([str(int(c)) for c in bank_classifications])
        org_class_filter = f'AND o.bank_classification IN ({_bc_str})'

    sql = f"""
    SELECT
        s.sub_id,
        s.sub_product_name,
        s.sale_code,
        s.product_id,
        s.product_code,
        s.actual_start_date,
        s.actual_end_date,
        s.actual_raising_statement,
        s.min_holding_period,
        s.main_flag,
        s.is_initial,
        s.internal_rating,
        o.org_abbreviation,
        o.bank_classification,
        p.product_name,
        p.raising_type,
        p.is_multi_share,
        p.open_type,
        p.raising_currency,
        c.investment_type,
        c.lh_secondary_classification1,
        ps.revenue_start_date,
        ps.revenue_end_date,
        ps.payment_type,
        ps.payment_remark,
        {yield_field_str},
        ps.payed_benchmark_min,
        ps.payed_benchmark_middle,
        ps.payed_benchmark_max
    FROM lh_dc_wealth_sub_product s
    JOIN lh_dc_wealth_org o ON s.org_id = o.id
    LEFT JOIN lh_dc_wealth_product p ON s.product_id = p.product_id AND p.valid = 1
    LEFT JOIN lh_cal_wealth_classification c ON s.product_id = c.product_id AND c.valid = 1
    {join_payment} lh_dc_wealth_payment_summary ps ON {payment_condition}
    WHERE s.valid = 1
      AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
      {org_filter}
      {org_class_filter}
      AND {product_date_filter}
      {extra_where}
    ORDER BY s.product_code, s.sale_code, s.sub_id
    """
    return sql


def compute_benchmark_judgment(df, yield_types, benchmark_dims):
    """计算业绩比较基准判断结果和超过幅度（v2.1.25 规范）

    v2.1.25 变更：从"维度选择"改为"导出选项多选"
    每个选中的基准维度导出 3 列：基准值 + 是否达到判断 + 超过幅度

    Args:
        df: 包含兑付收益率和业绩比较基准的 DataFrame
        yield_types: 选中的兑付收益率类型
        benchmark_dims: 选中的业绩比较基准导出选项

    Returns:
        DataFrame: 添加了判断结果和超过幅度列的 DataFrame
    """
    # 如果选择"不导出"，直接返回（主函数应已跳过调用，此处做防御性处理）
    if BENCHMARK_EXPORT_NONE in benchmark_dims:
        return df

    # v2.1.17 修复：业绩比较基准字段(payed_benchmark_min/middle/max)从数据库读出可能为
    #   object dtype（pandas 推断不到 numeric），需先转 numeric 再做减法
    for bcol in ['payed_benchmark_min', 'payed_benchmark_middle', 'payed_benchmark_max']:
        if bcol in df.columns:
            df[bcol] = pd.to_numeric(df[bcol], errors='coerce')

    # 基准维度配置：(常量, 数据库字段名, 中文标签)
    benchmark_configs = [
        (BENCHMARK_EXPORT_FLOOR, 'payed_benchmark_min', '下限'),
        (BENCHMARK_EXPORT_CENTRAL, 'payed_benchmark_middle', '中枢'),
        (BENCHMARK_EXPORT_CAP, 'payed_benchmark_max', '上限'),
    ]

    # 记录需要保留的基准值列
    keep_benchmark_cols = set()

    for dim, bcol, label in benchmark_configs:
        if dim not in benchmark_dims:
            continue
        if bcol not in df.columns:
            continue
        keep_benchmark_cols.add(bcol)

        for y_type in yield_types:
            y_field, y_cn = PAYMENT_YIELD_FIELD_MAP[y_type]
            if y_field in df.columns:
                df[y_field] = pd.to_numeric(df[y_field], errors='coerce')
            yield_short = y_cn.replace('兑付收益率', '').replace('（%）', '')

            # 是否达到判断（v2.1.17 字段命名：明确"是否"前缀 + 不含"幅度"）
            #   v2.1.26 空值修正：收益率或兑付时基准任一为空 → 判断列保留空值，不判"否"。
            #   依据《导出空值填充规则规范》§2.2（原始空值保留）/§2.4（禁止将布尔空值直接转为"否"）。
            #   旧实现 `NaN >= NaN` 恒为 False，会把"缺失"误判成"否"。
            judgment_col = f'{yield_short}兑付收益率是否达到业绩比较基准{label}'
            comparable = df[y_field].notna() & df[bcol].notna()
            judgment = pd.Series(index=df.index, dtype='object')
            judgment.loc[comparable] = (
                df.loc[comparable, y_field].ge(df.loc[comparable, bcol])
                .map({True: '是', False: '否'}))
            df[judgment_col] = judgment

            # 超过幅度（v2.1.17 修复：列名加"幅度"以区分判断列与幅度列）
            #   原名"超过业绩比较基准X（%）"与判断列名"是否达到业绩比较基准X"语义不同
            #   但 L342 旧实现仍可能写出未带"幅度"列名，需同步
            magnitude_col = f'{yield_short}兑付收益率超过业绩比较基准{label}幅度（%）'
            df[magnitude_col] = (df[y_field] - df[bcol]).round(4)

    # 删除未选中的基准值列（避免泄漏到导出结果）
    all_benchmark_cols = ['payed_benchmark_min', 'payed_benchmark_middle', 'payed_benchmark_max']
    drop_cols = [c for c in all_benchmark_cols if c not in keep_benchmark_cols and c in df.columns]
    if drop_cols:
        df = df.drop(columns=drop_cols)

    return df


def rename_fields(df, yield_types):
    """字段重命名（数据库字段 → 中文标签）"""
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
        'actual_raising_statement': '实际募集情况说明',
        'min_holding_period': '最短持有期限（天）',
        'is_initial': '是否初始份额',
        'is_multi_share': '是否多份额',
        'main_flag': '子产品主标识',
        'internal_rating': '风险等级',
        'open_type': '开放类型',
        'raising_currency': '募集币种',
        'investment_type': '投资性质',
        'lh_secondary_classification1': '投资性质二级',
        # 到期表现字段
        'revenue_start_date': '投资周期开始日期',
        'revenue_end_date': '投资周期结束日期',
        'payment_type': '兑付类型',
        'payment_remark': '兑付数据备注',
        # 业绩比较基准值字段（v2.1.25 新增）
        'payed_benchmark_min': '业绩比较基准下限（%）',
        'payed_benchmark_middle': '业绩比较基准中枢（%）',
        'payed_benchmark_max': '业绩比较基准上限（%）',
    }
    # 添加收益率字段重命名
    for y_type in yield_types:
        y_field, y_cn = PAYMENT_YIELD_FIELD_MAP[y_type]
        rename_map[y_field] = y_cn

    df = df.rename(columns=rename_map)
    return df


def check_uniqueness(df, uniqueness_keys, logger=None):
    """唯一性检查（v2.1.5 规范）

    Args:
        df: 待检查的 DataFrame
        uniqueness_keys: 唯一性字段列表
        logger: 日志对象

    Returns:
        dict: {'passed': bool, 'anomaly_count': int, 'anomalies': [...]}
    """
    available = [k for k in uniqueness_keys if k in df.columns]
    if not available:
        return {'passed': True, 'anomaly_count': 0, 'anomalies': []}

    duplicates = df[df.duplicated(subset=available, keep=False)]
    anomaly_count = len(duplicates)
    passed = anomaly_count == 0

    result = {
        'passed': passed,
        'anomaly_count': anomaly_count,
        'anomalies': [],
        'uniqueness_keys': available,
    }

    if logger:
        if passed:
            logger.info(f'  ✅ 唯一性检查通过：{available} 唯一')
        else:
            logger.warn(f'  ⚠️ 唯一性检查异常：{anomaly_count} 条记录违反唯一性约束 {available}')

    return result


# ============================================================
# 主导出函数
# ============================================================

def export_maturity_performance(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    caliber: str = MATURITY_MEANING_INVESTMENT_CYCLE,
    yield_types: Optional[List[str]] = None,
    benchmark_dims: Optional[List[str]] = None,
    uniqueness_keys: Optional[List[str]] = None,
    org_ids: Optional[List[int]] = None,
    bank_classifications: Optional[List[int]] = None,
    non_interactive: bool = True,
    output_path: Optional[str] = None,
    logger=None,
    field_filters: Optional[Dict[str, list]] = None,
) -> Dict:
    """到期表现导出主函数（v2.1.5 + v2.1.17 支持 field_filters）

    Args:
        start_date: 起始日期
        end_date: 结束日期
        caliber: 到期含义（investment_cycle=投资周期到期（推荐）/ product=产品到期）
        yield_types: 兑付收益率类型列表
        benchmark_dims: 业绩比较基准维度列表
        uniqueness_keys: 唯一性字段列表
        org_ids: 机构 ID 列表（None=不按机构 ID 收窄）
        bank_classifications: 发行机构类型编码列表（None=不按机构类型收窄）
        non_interactive: 非交互模式
        output_path: 输出路径
        field_filters: 业务字段值筛选 dict（如 {'投资性质': ['权益类']}）
        logger: 日志对象

    Returns:
        dict: {
            'row_count': 总行数,
            'caliber': 口径,
            'yield_types': 收益率类型,
            'benchmark_dims': 维度,
            'uniqueness_check': 唯一性检查结果,
            'field_count': 字段数,
        }
    """
    if yield_types is None:
        yield_types = [PAYMENT_YIELD_COMBINED]
    if benchmark_dims is None:
        benchmark_dims = [
            BENCHMARK_EXPORT_FLOOR,
            BENCHMARK_EXPORT_CENTRAL,
            BENCHMARK_EXPORT_CAP,
        ]
    if uniqueness_keys is None:
        uniqueness_keys = DEFAULT_MATURITY_UNIQUENESS_KEYS[:]

    # v2.1.7：日期参数 None 时使用当前日期派生
    if start_date is None:
        start_date = _get_month_start(datetime.now().strftime('%Y-%m-%d'))
    if end_date is None:
        end_date = _get_month_end(datetime.now().strftime('%Y-%m-%d'))

    # 1. 逻辑校验
    if not validate_yield_benchmark_match(yield_types, benchmark_dims, logger):
        raise ValueError('兑付收益率与业绩比较基准导出选项匹配校验失败')

    # 2. 数据库连接
    db = mm.CMyDb(dbname=DB_NAME)
    db.connect_db()

    try:
        # 3. 构建并执行 SQL（v2.1.17：透传 field_filters + db 用于字典翻译）
        sql = build_query_sql(caliber, start_date, end_date, yield_types, org_ids,
                              field_filters=field_filters, db=db,
                              bank_classifications=bank_classifications)
        if logger:
            logger.info(f'到期表现导出：口径={caliber}, 日期={start_date} ~ {end_date}')
            logger.info(f'  兑付收益率: {yield_types}')
            logger.info(f'  业绩比较基准导出选项: {benchmark_dims}')
            if field_filters:
                logger.info(f'  业务字段值筛选: {field_filters}')

        r = db.read_data(sql)
        df = pd.DataFrame(r) if r else pd.DataFrame()
        if logger:
            logger.info(f'  查询到 {len(df)} 条记录')

        if df.empty:
            return {
                'row_count': 0,
                'caliber': caliber,
                'yield_types': yield_types,
                'benchmark_dims': benchmark_dims,
                'uniqueness_check': {'passed': True, 'anomaly_count': 0, 'anomalies': []},
                'field_count': 0,
            }

        # 4. 计算业绩比较基准判断结果
        if BENCHMARK_EXPORT_NONE in benchmark_dims:
            # 选择"不导出"时跳过计算，并删除原始基准值列
            _drop_benchmark_cols = [
                c for c in ['payed_benchmark_min', 'payed_benchmark_middle', 'payed_benchmark_max']
                if c in df.columns
            ]
            if _drop_benchmark_cols:
                df = df.drop(columns=_drop_benchmark_cols)
        else:
            df = compute_benchmark_judgment(df, yield_types, benchmark_dims)

        # v2.1.17 修复（关键顺序）：必须在 rename 之前执行 dedupe
        #   原代码顺序：apply_yes_no_columns -> rename -> dedupe
        #   问题：apply_yes_no_columns 把 main_flag 转中文"是/否"并替换原列
        #        → rename_fields 把"是/否"列重命名为"子产品主标识"
        #        → dedupe_sub_product_by_main_flag 找不到 main_flag 列（已是中文）→ 跳过去重
        #   后果：HXYYK0110 这种"主份额+非主份额"场景，错误地保留了 main_flag=0 的记录
        #   修复：先 dedupe（用英文 main_flag 列），再 apply_yes_no_columns，再 rename
        from data_extraction_utils import dedupe_sub_product_by_main_flag, apply_yes_no_columns
        # 4.5 阶段 1：先做 main_flag 去重（必须在 rename 之前）
        df = dedupe_sub_product_by_main_flag(df, logger=logger, task_category='到期表现')

        # 4.5 阶段 2：布尔值中文化（必须在 rename 之前，列名是英文）
        _bool_cols_pre = ['main_flag', 'is_initial', 'is_multi_share']
        df = apply_yes_no_columns(df, _bool_cols_pre)
        # 把 {col}_label 替换原列（不依赖 rename_fields）
        for _c in _bool_cols_pre:
            if f'{_c}_label' in df.columns:
                df[_c] = df[f'{_c}_label']
                df = df.drop(columns=[f'{_c}_label'])

        # 5. 字段重命名
        df = rename_fields(df, yield_types)

        # 5.5 v2.1.17 修复：字典翻译：数字代码 -> 中文标签
        #   关键：rename_fields 后列名是中文，source_col 必须用中文（与 df 列名一致）
        from data_extraction_utils import apply_dict_labels_batch, apply_dict_labels
        _dict_mappings = [
            ('发行机构类型', 'bank_classification'),
            ('募集方式', 'raising_type'),
            ('开放类型', 'open_type'),
            # v2.2.1 修复：募集币种字典类型正确名为 'currency'（非 'raising_currency'），
            #   否则查不到字典→label 全空→募集币种被清空（数据提取规范 §字典表 currency）。
            ('募集币种', 'currency'),
            ('风险等级', 'internal_rating'),
            ('投资性质', 'investment_type'),
            ('兑付类型', 'payment_type'),
            ('兑付数据备注', 'payment_remark'),
            # v2.1.17 新增：之前漏的"实际募集情况说明"中文化
            ('实际募集情况说明', 'actual_raising_statement'),
        ]
        df = apply_dict_labels_batch(df, db, _dict_mappings, use_log=logger)
        # 回填：{列名}_label -> {列名}，并删除临时 _label 列
        for _col, _ in _dict_mappings:
            _label_col = f'{_col}_label'
            if _label_col in df.columns:
                df[_col] = df[_label_col]
                df = df.drop(columns=[_label_col])

        # 5.7 v2.1.17 修复：移除多余字段（org_id/org_name/英文DB字段）
        #   即使 SQL 已被修复，仍兜底移除（防御性）
        for _extra_col in ['org_id', 'org_name', 'payed_benchmark_min', 'payed_benchmark_middle', 'payed_benchmark_max']:
            if _extra_col in df.columns:
                df = df.drop(columns=[_extra_col])

        # 5.8 v2.1.29 新增：默认排序规则（自动执行，不作为确认环节）
        #   依据用户要求：在用户未提供特别说明的情况下，统一设置为
        #   "登记编码升序 + 发行机构销售代码升序 + 投资周期开始日期升序 + 投资周期结束日期升序"
        #   的多级排序方式。排序在字段重命名后、字段顺序整理前执行。
        _sort_cols = []
        _sort_asc = []
        for _col, _asc in MATURITY_DEFAULT_SORT_CONFIG:
            if _col in df.columns:
                _sort_cols.append(_col)
                _sort_asc.append(_asc)
        if _sort_cols:
            df = df.sort_values(by=_sort_cols, ascending=_sort_asc).reset_index(drop=True)
            if logger:
                logger.info(
                    f'  默认排序（自动执行，非确认项）: 字段={_sort_cols}, 升序={_sort_asc}'
                )

        # 6. 唯一性检查（v2.1.29 起自动执行，不作为确认环节）
        #   使用 MATURITY_DEFAULT_UNIQUE_FIELDS 作为默认字段组合
        #   若调用方传入自定义 uniqueness_keys，则使用自定义字段
        _effective_unique_keys = uniqueness_keys if uniqueness_keys else MATURITY_DEFAULT_UNIQUE_FIELDS
        uniqueness_check = check_uniqueness(df, _effective_unique_keys, logger)

        # 7. 字段顺序
        field_order = get_final_field_order(yield_types, benchmark_dims, caliber)
        existing = [c for c in field_order if c in df.columns]
        extras = [c for c in df.columns if c not in existing]
        df = df[existing + extras]

        # 8. 保存（可选）
        if output_path:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name=MAIN_DATA_SHEET_NAME, index=False)
                # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
                from disclaimer_sheet import add_disclaimer_sheet
                add_disclaimer_sheet(writer.book)
            if logger:
                logger.info(f'  已保存: {output_path}')

        return {
            'row_count': len(df),
            'caliber': caliber,
            'yield_types': yield_types,
            'benchmark_dims': benchmark_dims,
            'uniqueness_check': uniqueness_check,
            'field_count': len(df.columns),
            'uniqueness_keys': uniqueness_keys,
            'start_date': start_date,
            'end_date': end_date,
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

    parser = argparse.ArgumentParser(description='到期表现导出 v2.1.5')
    parser.add_argument('--start-date', default=None)
    parser.add_argument('--end-date', default=None)
    parser.add_argument('--caliber', choices=['investment_cycle', 'product', 'actual_end_date', 'revenue_end_date'],
                        default='investment_cycle')
    parser.add_argument('--yield-types', nargs='+',
                        choices=['disclosed', 'calculated', 'combined'],
                        default=['combined'])
    parser.add_argument('--benchmark-dims', nargs='+',
                        choices=['benchmark_floor', 'benchmark_central', 'benchmark_cap', 'benchmark_none'],
                        default=['benchmark_floor', 'benchmark_central', 'benchmark_cap'])
    parser.add_argument('--non-interactive', action='store_true', default=True)
    # v2.7：机构范围参数化（None=不限制机构类型，由确认项/提示词决定）
    parser.add_argument('--bank-classifications', nargs='+', type=int, default=None,
                        help='发行机构类型编码（1-18），留空=不按机构类型限制')

    args = parser.parse_args()
    logger = my_log.MyLogger(name=f'maturity_v2_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    print('=' * 70)
    print('到期表现导出 v2.1.5')
    print('=' * 70)
    print(f'起始日期: {args.start_date}')
    print(f'结束日期: {args.end_date}')
    print(f'到期含义: {args.caliber}')
    print(f'兑付收益率: {args.yield_types}')
    print(f'业绩比较基准: {args.benchmark_dims}')

    result = export_maturity_performance(
        start_date=args.start_date,
        end_date=args.end_date,
        caliber=args.caliber,
        yield_types=args.yield_types,
        benchmark_dims=args.benchmark_dims,
        bank_classifications=args.bank_classifications,
        non_interactive=args.non_interactive,
        logger=logger,
    )

    print()
    print('=' * 70)
    print('导出完成')
    print('=' * 70)
    print(f'  总行数: {result["row_count"]}')
    print(f'  字段数: {result["field_count"]}')
    uc = result['uniqueness_check']
    if uc['passed']:
        print('  唯一性检查: 通过')
    else:
        print(f'  唯一性检查: 异常 {uc["anomaly_count"]} 条')

    return result


if __name__ == '__main__':
    main()
