#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
investment_scope_utils - 投资范围主题工具模块（v1.0）

版本: v1.0
创建日期: 2026-08-12

本模块提供「投资范围」业务主题的通用工具函数：
  1. 11 类导出字段分组定义（导出字段确认机制数据源）
  2. 字段 -> 中文列名映射（规范：比例类字段加"（%）"后缀）
  3. 是否类字段值转换（是/否）
  4. 最新生效记录选择规则（execute_date 倒序取第一条，空值记录排最后）
  5. 分类选择 -> 字段列表解析

数据源表：lh_dc_wealth_product_investment_scope（产品当前投资范围表）
  - 业务主键：product_id（母产品维度）
  - 字段注释与中文列名依据《基础数据库_字典.md》及《字典_中英文字段映射.md》
  - 比例类字段数据库存储值为乘以 100 后的结果（如 10 代表 10%），
    中文列名统一追加"（%）"后缀（与《字典_中英文字段映射.md》中
    "货币类资产投资比例下限（%）"等既有命名规范保持一致）
"""

__version__ = '1.0.0'

from typing import Dict, List, Optional, Any, Set
from datetime import date, datetime


# ============================================================
# 1. 11 类导出字段分组（导出字段确认机制数据源）
# ============================================================
# 说明：需求原稿中部分字段存在笔误重复（如"货币类"第二个 monetary_asset_min、
#      "是否类"重复项），此处以数据库实际字段为准去重补齐：
#      - 货币类：monetary_asset_min / monetary_asset_max / monetary_asset_remark
#      - 是否类：数据库实际 5 个 is_* 字段
#      （is_non_std_debt / is_preference / is_other_equity /
#        is_hedging_instrument / is_other_derivative_asset）

SCOPE_CATEGORY_FIELDS: Dict[str, List[str]] = {
    '货币类': ['monetary_asset_min', 'monetary_asset_max', 'monetary_asset_remark'],
    '固定收益类': ['fixed_income_asset_min', 'fixed_income_asset_max', 'fixed_income_asset_remark'],
    '标债类': ['std_debt_asset_min', 'std_debt_asset_max', 'std_debt_asset_remark'],
    '非标类': ['non_std_debt_asset_min', 'non_std_debt_asset_max', 'non_std_debt_asset_remark'],
    '权益类': ['equity_asset_min', 'equity_asset_max', 'equity_asset_remark'],
    '商品类': ['fin_dderivative_asset_min', 'fin_dderivative_asset_max', 'fin_dderivative_asset_remark'],
    '其他类': ['other_asset_min', 'other_asset_max', 'other_asset_remark'],
    '是否类': [
        'is_non_std_debt',
        'is_preference',
        'is_other_equity',
        'is_hedging_instrument',
        'is_other_derivative_asset',
    ],
    '优先股类': [
        'preference_stock_min', 'preference_stock_max', 'preference_stock_remark',
        'other_equity_min', 'other_equity_max', 'other_equity_remark',
    ],
    '国债期货类': [
        'hedging_instrument_min', 'hedging_instrument_max', 'hedging_instrument_remark',
        'other_derivative_asset_min', 'other_derivative_asset_max', 'other_derivative_asset_remark',
    ],
    '其他字段': [
        'execute_date', 'investment_type',
        'is_hook_target', 'hook_rate_max', 'hook_rate_min',
        'valid',
    ],
}

# 分类展示顺序（与用户需求 1-11 顺序一致）
SCOPE_CATEGORY_ORDER: List[str] = list(SCOPE_CATEGORY_FIELDS.keys())


# ============================================================
# 2. 字段 -> 中文列名映射
# ============================================================
# 比例类字段（数据库存 ×100 结果）中文列名追加"（%）"后缀；
# 是否类字段按《基础数据库_字典.md》中文注释原样输出（值转 是/否）。

SCOPE_FIELD_LABELS: Dict[str, str] = {
    # ---- 基础/其他字段 ----
    'execute_date': '生效日期',
    'investment_type': '投资性质',
    'is_hook_target': '是否投向挂钩标的',
    'hook_rate_max': '投向比例上限（%）',
    'hook_rate_min': '投向比例下限（%）',
    'valid': '是否有效',
    # ---- 货币类 ----
    'monetary_asset_min': '货币类资产投资比例下限（%）',
    'monetary_asset_max': '货币类资产投资比例上限（%）',
    'monetary_asset_remark': '货币类资产备注',
    # ---- 固定收益类 ----
    'fixed_income_asset_min': '固定收益类资产投资比例下限（%）',
    'fixed_income_asset_max': '固定收益类资产投资比例上限（%）',
    'fixed_income_asset_remark': '固定收益类资产备注',
    # ---- 标债类 ----
    'std_debt_asset_min': '标准化债权类资产投资比例下限（%）',
    'std_debt_asset_max': '标准化债权类资产投资比例上限（%）',
    'std_debt_asset_remark': '标准化债权类资产备注',
    # ---- 非标类 ----
    'non_std_debt_asset_min': '非标准化债权类资产投资比例下限（%）',
    'non_std_debt_asset_max': '非标准化债权类资产投资比例上限（%）',
    'non_std_debt_asset_remark': '非标准化债权类资产备注',
    # ---- 权益类 ----
    'equity_asset_min': '权益类资产投资比例下限（%）',
    'equity_asset_max': '权益类资产投资比例上限（%）',
    'equity_asset_remark': '权益类资产备注',
    # ---- 商品类 ----
    'fin_dderivative_asset_min': '商品及金融衍生品类资产投资比例下限（%）',
    'fin_dderivative_asset_max': '商品及金融衍生品类资产投资比例上限（%）',
    'fin_dderivative_asset_remark': '商品及金融衍生品类资产备注',
    # ---- 其他类 ----
    'other_asset_min': '其他资产或资产组合投资比例下限（%）',
    'other_asset_max': '其他资产或资产组合投资比例上限（%）',
    'other_asset_remark': '其他资产或资产组合备注',
    # ---- 是否类 ----
    'is_non_std_debt': '是否投资非标准化债权类资产',
    'is_preference': '是否投资（优先股、明股实债股权等）权益类资产',
    'is_other_equity': '是否投资于（除优先股外）权益类资产',
    'is_hedging_instrument': '是否投资于（国债期货、利率互换等衍生金融工具等）衍生品类资产',
    'is_other_derivative_asset': '是否投资于（除国债期货、利率互换等衍生金融工具等以外）衍生品类资产',
    # ---- 优先股类 ----
    'preference_stock_min': '（优先股、明股实债股权等）权益类资产投资比例下限（%）',
    'preference_stock_max': '（优先股、明股实债股权等）权益类资产投资比例上限（%）',
    'preference_stock_remark': '（优先股、明股实债股权等）权益类资产备注',
    'other_equity_min': '（除优先股外）权益类资产投资比例下限（%）',
    'other_equity_max': '（除优先股外）权益类资产投资比例上限（%）',
    'other_equity_remark': '（除优先股外）权益类资产备注',
    # ---- 国债期货类 ----
    'hedging_instrument_min': '（国债期货、利率互换等衍生金融工具等）衍生品类资产投资比例下限（%）',
    'hedging_instrument_max': '（国债期货、利率互换等衍生金融工具等）衍生品类资产投资比例上限（%）',
    'hedging_instrument_remark': '（国债期货、利率互换等衍生金融工具等）衍生品类资产备注',
    'other_derivative_asset_min': '（除国债期货、利率互换等衍生金融工具等以外）衍生品类资产投资比例下限（%）',
    'other_derivative_asset_max': '（除国债期货、利率互换等衍生金融工具等以外）衍生品类资产投资比例上限（%）',
    'other_derivative_asset_remark': '（除国债期货、利率互换等衍生金融工具等以外）衍生品类资产备注',
}

# 比例类字段（数据库存 ×100 结果，中文列名加"（%）"）
RATIO_FIELDS: Set[str] = {
    'monetary_asset_min', 'monetary_asset_max',
    'fixed_income_asset_min', 'fixed_income_asset_max',
    'std_debt_asset_min', 'std_debt_asset_max',
    'non_std_debt_asset_min', 'non_std_debt_asset_max',
    'equity_asset_min', 'equity_asset_max',
    'fin_dderivative_asset_min', 'fin_dderivative_asset_max',
    'other_asset_min', 'other_asset_max',
    'preference_stock_min', 'preference_stock_max',
    'other_equity_min', 'other_equity_max',
    'hedging_instrument_min', 'hedging_instrument_max',
    'other_derivative_asset_min', 'other_derivative_asset_max',
    'hook_rate_min', 'hook_rate_max',
}

# 是否类字段（0/1 -> 是/否）
BOOL_FIELDS: Set[str] = {
    'is_non_std_debt',
    'is_preference',
    'is_other_equity',
    'is_hedging_instrument',
    'is_other_derivative_asset',
    'is_hook_target',
    'valid',
}

# 需要字典翻译的字段
DICT_FIELDS: Dict[str, str] = {
    'investment_type': 'investment_type',  # 1:固定收益类,2:权益类,3:商品及金融衍生品类,4:混合类,5:现金管理类
}


# ============================================================
# 3. 分类选择 -> 字段列表解析
# ============================================================

def get_all_fields() -> List[str]:
    """返回全部可选字段（按分类顺序）"""
    fields: List[str] = []
    for category in SCOPE_CATEGORY_ORDER:
        for f in SCOPE_CATEGORY_FIELDS[category]:
            if f not in fields:
                fields.append(f)
    return fields


def get_category_fields(category: str) -> List[str]:
    """返回指定分类的字段列表"""
    return list(SCOPE_CATEGORY_FIELDS.get(category, []))


def resolve_fields_from_categories(categories: Optional[List[str]]) -> List[str]:
    """将用户选中的分类列表解析为有序字段列表

    Args:
        categories: 用户选中的分类名列表（如 ['货币类', '是否类']）。
            None 或空列表时返回全部字段（兜底，实际流程必须强制用户确认分类）。

    Returns:
        有序字段列表（按 SCOPE_CATEGORY_ORDER 顺序去重）
    """
    if not categories:
        return get_all_fields()
    selected: List[str] = []
    seen: Set[str] = set()
    # 按标准分类顺序遍历，保证输出列顺序稳定
    for category in SCOPE_CATEGORY_ORDER:
        if category in categories:
            for f in SCOPE_CATEGORY_FIELDS[category]:
                if f not in seen:
                    seen.add(f)
                    selected.append(f)
    # 用户自定义补充字段（不在 11 类中）
    for extra in categories:
        if extra in SCOPE_CATEGORY_ORDER:
            continue
        if extra in SCOPE_FIELD_LABELS and extra not in seen:
            seen.add(extra)
            selected.append(extra)
    return selected


def get_field_label(field: str) -> str:
    """获取字段的中文列名"""
    return SCOPE_FIELD_LABELS.get(field, field)


def get_column_labels(fields: List[str]) -> Dict[str, str]:
    """批量获取字段的中文列名映射 {字段: 中文列名}"""
    return {f: get_field_label(f) for f in fields}


def is_ratio_field(field: str) -> bool:
    """判断字段是否为比例类字段（列名需带"（%）"后缀）"""
    return field in RATIO_FIELDS


def is_bool_field(field: str) -> bool:
    """判断字段是否为是否类字段（值需转 是/否）"""
    return field in BOOL_FIELDS


# ============================================================
# 4. 是否类字段值转换（是/否）
# ============================================================

def convert_yes_no(value: Any) -> str:
    """将 0/1 值转换为 是/否 中文显示

    规则：
      - 1 / '1' / True -> '是'
      - 0 / '0' / False -> '否'
      - None / 空 -> ''（保持空值，由空值填充规则统一处理）
      - 其他值 -> 原样字符串
    """
    if value is None:
        return ''
    if isinstance(value, bool):
        return '是' if value else '否'
    if isinstance(value, (int, float)):
        return '是' if int(value) == 1 else '否'
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return ''
        if s in ('1', '是', 'TRUE', 'true', 'True', 'Y', 'y'):
            return '是'
        if s in ('0', '否', 'FALSE', 'false', 'False', 'N', 'n'):
            return '否'
        return s
    return str(value)


def apply_bool_conversion(records: List[Dict], fields: Optional[List[str]] = None) -> List[Dict]:
    """批量转换是否类字段值（是/否）

    Args:
        records: 原始记录列表
        fields: 需要转换的字段列表；None 时对 BOOL_FIELDS 全集转换

    Returns:
        转换后的记录列表（新建字典，不修改入参）
    """
    targets = fields if fields is not None else BOOL_FIELDS
    result = []
    for rec in records:
        new_rec = dict(rec)
        for f in targets:
            if f in new_rec and is_bool_field(f):
                new_rec[f] = convert_yes_no(new_rec[f])
        result.append(new_rec)
    return result


# ============================================================
# 5. 最新生效记录选择规则
# ============================================================
# 规则（需求第 4 点）：
#   - 通过 product_id 匹配到多条数据时，按 execute_date 字段倒序排列，选择第一条记录
#   - 空值记录（execute_date 为空/NULL）需排在最后再选择

def _normalize_date(value: Any) -> Optional[date]:
    """将 execute_date 值归一化为 date 对象；无法解析返回 None"""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y%m%d'):
            try:
                return datetime.strptime(s, fmt).date()
            except (ValueError, TypeError):
                continue
    return None


def select_latest_by_product(records: List[Dict], group_key: str = 'product_id') -> List[Dict]:
    """按 product_id 分组，每组按 execute_date 倒序取第一条（空值排最后）

    Args:
        records: 原始记录列表（每项为 dict，含 group_key 与 execute_date）
        group_key: 分组字段（默认 product_id，母产品维度关联键）

    Returns:
        每组一条记录构成的列表（保持各组首现顺序）

    排序规则：
      1. execute_date 非空的记录优先（空值/NULL 记录排最后）
      2. 非空记录按 execute_date 倒序（最新生效的排最前）
      3. 取每组排序后第一条
    """
    grouped: Dict[Any, List[Dict]] = {}
    for rec in records:
        key = rec.get(group_key)
        if key is None:
            key = ''
        grouped.setdefault(key, []).append(rec)

    result: List[Dict] = []
    for group in grouped.values():
        # 两段式排序：先按 execute_date 倒序排非空记录，空值记录整体排最后
        non_empty = [r for r in group if _normalize_date(r.get('execute_date')) is not None]
        empty = [r for r in group if _normalize_date(r.get('execute_date')) is None]
        non_empty.sort(key=lambda r: _normalize_date(r.get('execute_date')), reverse=True)
        group_sorted = non_empty + empty
        if group_sorted:
            result.append(group_sorted[0])
    return result


# ============================================================
# 6. 主题默认配置（供确认函数与适配器复用）
# ============================================================

def get_investment_scope_default_config(target_date: str = '',
                                        org_scope: str = '所有发行机构') -> Dict[str, Any]:
    """返回投资范围主题的默认配置（v2.1.6 通用配置生成器风格）

    Args:
        target_date: 统计日期（投资范围主题为"当前生效"语义，可空）
        org_scope: 机构范围描述

    Returns:
        默认配置字典
    """
    return {
        'theme': '投资范围',
        'product_dimension': 'product',        # 母产品维度（product_id 关联）
        'scope_table': 'lh_dc_wealth_product_investment_scope',
        'select_rule': 'execute_date DESC 取第一条（空值排最后）',
        'field_format': '中文列名；比例类加"（%）"；是否类转 是/否',
        'target_date': target_date,
        'org_scope': org_scope,
    }


if __name__ == '__main__':
    # 自检：打印 11 类字段与中文列名
    print('投资范围 11 类导出字段：')
    for cat in SCOPE_CATEGORY_ORDER:
        print(f'  {cat}: {SCOPE_CATEGORY_FIELDS[cat]}')
    print(f'\n全部字段数: {len(get_all_fields())}')
    print('比例类字段数: {0}, 是否类字段数: {1}'.format(len(RATIO_FIELDS), len(BOOL_FIELDS)))
