#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_investment_scope - 投资范围主题导出模块（v1.0）

版本: v1.0
创建日期: 2026-08-12

本模块提供「投资范围」业务主题的核心导出逻辑：
  1. 与母产品维度 product_id 关联查询（lh_dc_wealth_product_investment_scope
     JOIN lh_dc_wealth_product / lh_dc_wealth_org / lh_cal_wealth_classification）
  2. 最新生效记录选择规则（execute_date 倒序取第一条，空值记录排最后）
  3. 字段处理：字段名 -> 中文列名；比例类字段列名加"（%）"；
     是否类字段值转 是/否；投资性质字典翻译
  4. 返回按用户确认字段裁剪后的 DataFrame（统一导出管线负责 Excel/概览/检查）

依据文档：《投资范围导出底层逻辑.md》
数据表：  lh_dc_wealth_product_investment_scope（业务主键 product_id，当前生效投资范围）
"""

__version__ = '1.0.0'

import datetime
from typing import Dict, List, Optional, Any

import pandas as pd

from investment_scope_utils import (
    SCOPE_FIELD_LABELS,
    RATIO_FIELDS,
    BOOL_FIELDS,
    get_column_labels,
    resolve_fields_from_categories,
    select_latest_by_product,
    convert_yes_no,
)


# ============================================================
# 常量
# ============================================================

TABLE_SCOPE = 'lh_dc_wealth_product_investment_scope'
TABLE_PRODUCT = 'lh_dc_wealth_product'
TABLE_ORG = 'lh_dc_wealth_org'
TABLE_CLASSIFICATION = 'lh_cal_wealth_classification'

# 母产品维度基础信息字段（中文列名顺序）
PRODUCT_BASIC_FIELDS = [
    '产品ID',
    '登记编码',
    '母产品名称',
    '发行机构类型',
    '发行机构',
    '募集方式',
    '产品实际成立日期',
    '产品实际结束日期',
    '实际募集情况说明',
    '投资性质',
    '投资性质二级',
    '开放类型',
    '募集币种',
    '是否多份额',
]

# 本地字典兜底映射（与申赎情况适配器一致，防止字典表缺失维护）
# v1.1 修复：募集币种字典类型正确名为 'currency'（非 'raising_currency'），
#   且兜底值须与 lh_dc_wealth_constant_dict(dict_type='currency') 完全一致。
LOCAL_DICT_FALLBACK = {
    'currency': {
        '1': '人民币', '2': '美元', '3': '欧元', '4': '港币',
        '5': '日元', '6': '澳元', '7': '英镑', '8': '澳门元',
        '9': '卢布', '10': '加拿大元', '11': '克朗', '12': '法郎',
        '13': '新加坡元', '14': '新西兰元',
    },
    'investment_type': {
        '1': '固定收益类', '2': '权益类', '3': '商品及金融衍生品类',
        '4': '混合类', '5': '现金管理类',
    },
    'raising_type': {
        '1': '公募', '2': '私募',
    },
}


# ============================================================
# 存续条件构建
# ============================================================

def build_survival_conditions(survival_type: str, target_date: str) -> List[str]:
    """根据存续产品模式构建产品表过滤条件

    对应《confirmation_inference.py::SURVIVAL_MODES》6 种模式：
      point / point_today / range / no_date_founded / no_date_established / no_filter
    """
    conds: List[str] = []
    if survival_type in ('point', 'point_today'):
        d = target_date or datetime.date.today().strftime('%Y-%m-%d')
        conds.append(f"(p.actual_start_date IS NULL OR p.actual_start_date <= '{d}')")
        conds.append("(p.actual_end_date IS NULL OR p.actual_end_date > '%s')" % d)
        conds.append('(p.actual_raising_statement IS NULL OR p.actual_raising_statement != 5)')
    elif survival_type == 'range':
        conds.append('1=1')  # 区间边界由调用方 date_range 追加
    elif survival_type == 'no_date_founded':
        conds.append('(p.actual_raising_statement IS NULL OR p.actual_raising_statement != 5)')
    elif survival_type == 'no_date_established':
        d = target_date or datetime.date.today().strftime('%Y-%m-%d')
        conds.append(f"(p.actual_start_date IS NULL OR p.actual_start_date <= '{d}')")
        conds.append('(p.actual_raising_statement IS NULL OR p.actual_raising_statement != 5)')
    else:  # no_filter
        pass
    return conds


# ============================================================
# 主查询
# ============================================================

def query_investment_scope_data(
    db,
    org_ids: List[int],
    target_date: str,
    survival_type: str = 'point',
    selected_fields: Optional[List[str]] = None,
    date_range: tuple = None,
    sub_id_whitelist: Optional[List[str]] = None,  # v1.5.0 新增：指定产品 sub_id 白名单（范围下沉）
    logger=None,
) -> pd.DataFrame:
    """查询投资范围数据并应用字段处理，返回按用户确认字段裁剪的 DataFrame

    Args:
        db: CMyDb 数据库连接（已连接）
        org_ids: 机构 id 列表
        target_date: 统计日期（存续判定基准，可空）
        survival_type: 存续产品模式（point/point_today/range/no_date_founded/no_date_established/no_filter）
        selected_fields: 用户确认选中的投资范围字段（数据库字段名）
        date_range: 区间存续时的 (开始日期, 结束日期)
        logger: 日志对象

    Returns:
        处理完成的 DataFrame（中文列名），列为：
          产品基本信息（母产品维度 14 字段） + 用户选中的投资范围字段（中文列名）
    """
    if not org_ids:
        return pd.DataFrame()

    selected_fields = selected_fields or []
    org_ids_str = ','.join([str(o) for o in org_ids])

    # 1) 查询投资范围表（与母产品 product_id 关联，获取产品信息）
    #    注：表别名使用 isc，避免与 MySQL 保留字 `is` 冲突
    scope_sql = f"""
    SELECT
        isc.product_id,
        p.org_id AS _org_id,
        isc.execute_date,
        isc.monetary_asset_min, isc.monetary_asset_max, isc.monetary_asset_remark,
        isc.fixed_income_asset_min, isc.fixed_income_asset_max, isc.fixed_income_asset_remark,
        isc.std_debt_asset_min, isc.std_debt_asset_max, isc.std_debt_asset_remark,
        isc.non_std_debt_asset_min, isc.non_std_debt_asset_max, isc.non_std_debt_asset_remark,
        isc.equity_asset_min, isc.equity_asset_max, isc.equity_asset_remark,
        isc.fin_dderivative_asset_min, isc.fin_dderivative_asset_max, isc.fin_dderivative_asset_remark,
        isc.other_asset_min, isc.other_asset_max, isc.other_asset_remark,
        isc.is_non_std_debt, isc.is_preference, isc.is_other_equity,
        isc.is_hedging_instrument, isc.is_other_derivative_asset,
        isc.preference_stock_min, isc.preference_stock_max, isc.preference_stock_remark,
        isc.other_equity_min, isc.other_equity_max, isc.other_equity_remark,
        isc.hedging_instrument_min, isc.hedging_instrument_max, isc.hedging_instrument_remark,
        isc.other_derivative_asset_min, isc.other_derivative_asset_max, isc.other_derivative_asset_remark,
        isc.is_hook_target, isc.hook_rate_max, isc.hook_rate_min,
        isc.investment_type,
        isc.valid
    FROM {TABLE_SCOPE} isc
    INNER JOIN {TABLE_PRODUCT} p ON isc.product_id = p.product_id AND p.valid = 1
    WHERE isc.valid = 1
      AND p.org_id IN ({org_ids_str})
    """
    # 存续条件（母产品维度）
    surv_conds = build_survival_conditions(survival_type, target_date)
    if survival_type == 'range' and date_range:
        a, b = date_range
        if a:
            surv_conds.append(f"(p.actual_start_date IS NULL OR p.actual_start_date <= '{b}')")
            surv_conds.append("(p.actual_end_date IS NULL OR p.actual_end_date > '%s')" % a)
            surv_conds.append('(p.actual_raising_statement IS NULL OR p.actual_raising_statement != 5)')
    if surv_conds:
        scope_sql += ' AND ' + ' AND '.join(surv_conds)
    # v1.5.0：指定产品 sub_id 白名单——投资范围为母产品粒度，经子产品表反查 product_id 限定
    if sub_id_whitelist:
        _wl_ids = ','.join("'" + str(s) + "'" for s in sub_id_whitelist)
        scope_sql += (f"\n      AND p.product_id IN (SELECT s2.product_id FROM "
                      f"lh_dc_wealth_sub_product s2 WHERE s2.sub_id IN ({_wl_ids}))")
    scope_sql += f'\nORDER BY isc.product_id, isc.execute_date DESC'

    if logger:
        logger.info(f'[投资范围] 查询投资范围表: org_ids={org_ids[:5]}...({len(org_ids)}), '
                    f'survival={survival_type}, date={target_date}, 命中行待统计')

    scope_rows = db.read_data(scope_sql) or []

    # 2) 按 product_id 分组，execute_date 倒序取第一条（空值排最后）——"当前生效"记录
    scope_records = select_latest_by_product([dict(r) if isinstance(r, dict) else _row_to_dict(r) for r in scope_rows])

    if not scope_records:
        if logger:
            logger.warn('[投资范围] 无匹配记录')
        return pd.DataFrame()

    product_ids = [r.get('product_id') for r in scope_records if r.get('product_id')]
    product_ids_str = ','.join(['%s'] * len(product_ids))

    # 3) 查询母产品基础信息（与 product_id 关联）
    cur = db.condb.cursor()
    cur.execute(
        f'SELECT product_id, product_name, product_code, raising_type, open_type, '
        f'raising_currency, is_multi_share, actual_raising_statement, '
        f'actual_start_date, actual_end_date '
        f'FROM {TABLE_PRODUCT} WHERE product_id IN ({product_ids_str}) AND valid=1',
        tuple(product_ids),
    )
    prod_map = {r[0]: r for r in cur.fetchall()}

    cur.execute(
        f'SELECT product_id, investment_type, lh_secondary_classification1 '
        f'FROM {TABLE_CLASSIFICATION} WHERE product_id IN ({product_ids_str}) AND valid=1',
        tuple(product_ids),
    )
    class_map = {r[0]: r for r in cur.fetchall()}

    org_ids_ph = ','.join(['%s'] * len(org_ids))
    cur.execute(
        f'SELECT id, org_name, org_abbreviation, bank_classification '
        f'FROM {TABLE_ORG} WHERE id IN ({org_ids_ph}) AND valid=1',
        tuple(org_ids),
    )
    org_map = {r[0]: r for r in cur.fetchall()}

    # 4) 字典翻译（一次查字典表，构造本地 dict_map）
    cur.execute(
        "SELECT dict_type, dict_value, dict_label FROM lh_dc_wealth_constant_dict "
        "WHERE valid=1 AND dict_type IN ('raising_type','open_type','currency',"
        "'actual_raising_statement','bank_classification','investment_type')"
    )
    DICT_MAP: Dict[str, Dict[str, str]] = {}
    for dt, dict_value, dict_label in cur.fetchall():
        DICT_MAP.setdefault(dt, {})[str(dict_value)] = dict_label
    for dt, mp in LOCAL_DICT_FALLBACK.items():
        if dt not in DICT_MAP or not DICT_MAP[dt]:
            DICT_MAP[dt] = dict(mp)

    def _translate(dict_type: str, val: Any) -> Any:
        if val is None or val == '':
            return val
        return DICT_MAP.get(dict_type, {}).get(str(val), str(val))

    # 5) 组装记录：产品基础信息 + 选中的投资范围字段
    rows_out: List[Dict[str, Any]] = []
    for rec in scope_records:
        product_id = rec.get('product_id')
        prod = prod_map.get(product_id, ())
        cls = class_map.get(product_id, ())
        org = org_map.get(rec.get('_org_id'), ())

        def _date_only(v):
            if isinstance(v, datetime.datetime):
                return v.date()
            return v

        basic = {
            '产品ID': product_id or '',
            '登记编码': prod[2] if len(prod) > 2 else '',
            '母产品名称': prod[1] if len(prod) > 1 else '',
            '发行机构类型': _translate('bank_classification', org[3] if len(org) > 3 else None),
            '发行机构': org[1] if len(org) > 1 else (org[2] if len(org) > 2 else ''),
            '募集方式': _translate('raising_type', prod[3] if len(prod) > 3 else None),
            '产品实际成立日期': _date_only(prod[8]) if len(prod) > 8 else None,
            '产品实际结束日期': _date_only(prod[9]) if len(prod) > 9 else None,
            '实际募集情况说明': _translate('actual_raising_statement', prod[7] if len(prod) > 7 else None),
            '投资性质': _translate('investment_type', cls[1] if len(cls) > 1 else None),
            '投资性质二级': cls[2] if len(cls) > 2 else '',
            '开放类型': _translate('open_type', prod[4] if len(prod) > 4 else None),
            '募集币种': _translate('currency', prod[5] if len(prod) > 5 else None),
            '是否多份额': '是' if (len(prod) > 6 and prod[6] == 1) else '否',
        }

        row = dict(basic)
        for field in selected_fields:
            if field in rec:
                value = rec[field]
                # 是否类 -> 是/否
                if field in BOOL_FIELDS:
                    value = convert_yes_no(value)
                # 投资性质字典翻译
                elif field == 'investment_type':
                    value = _translate('investment_type', value)
                # 生效日期规范化为 date
                elif field == 'execute_date':
                    value = _date_only(value)
                row[SCOPE_FIELD_LABELS.get(field, field)] = value
        rows_out.append(row)

    df = pd.DataFrame(rows_out)

    # 6) 列顺序：产品基本信息 + 选中字段中文列名（去重保序）
    #    注：投资范围表自带 investment_type，与基础信息"投资性质"为同一列名，
    #       选中"其他字段"时以投资范围记录值为准（行组装时已覆盖），列名仅保留一份
    col_labels = get_column_labels(selected_fields)
    column_order = PRODUCT_BASIC_FIELDS + [col_labels[f] for f in selected_fields]
    seen: set = set()
    dedup_order = []
    for c in column_order:
        if c in df.columns and c not in seen:
            seen.add(c)
            dedup_order.append(c)
    df = df[dedup_order]

    if logger:
        logger.info(f'[投资范围] 导出 DataFrame: {len(df)} 行 × {len(df.columns)} 列')

    return df


def _row_to_dict(row) -> Dict[str, Any]:
    """将元组/序列行转换为 dict（按字段名）"""
    names = [
        'product_id', '_org_id', 'execute_date',
        'monetary_asset_min', 'monetary_asset_max', 'monetary_asset_remark',
        'fixed_income_asset_min', 'fixed_income_asset_max', 'fixed_income_asset_remark',
        'std_debt_asset_min', 'std_debt_asset_max', 'std_debt_asset_remark',
        'non_std_debt_asset_min', 'non_std_debt_asset_max', 'non_std_debt_asset_remark',
        'equity_asset_min', 'equity_asset_max', 'equity_asset_remark',
        'fin_dderivative_asset_min', 'fin_dderivative_asset_max', 'fin_dderivative_asset_remark',
        'other_asset_min', 'other_asset_max', 'other_asset_remark',
        'is_non_std_debt', 'is_preference', 'is_other_equity',
        'is_hedging_instrument', 'is_other_derivative_asset',
        'preference_stock_min', 'preference_stock_max', 'preference_stock_remark',
        'other_equity_min', 'other_equity_max', 'other_equity_remark',
        'hedging_instrument_min', 'hedging_instrument_max', 'hedging_instrument_remark',
        'other_derivative_asset_min', 'other_derivative_asset_max', 'other_derivative_asset_remark',
        'is_hook_target', 'hook_rate_max', 'hook_rate_min',
        'investment_type',
        'valid',
    ]
    return {n: v for n, v in zip(names, row)}


if __name__ == '__main__':
    # 自检：仅打印常量与工具函数说明，不连接数据库
    print('export_investment_scope v1.0')
    print('基础字段数:', len(PRODUCT_BASIC_FIELDS))
    print('选中字段示例列名:', get_column_labels(['monetary_asset_min', 'is_non_std_debt']))
