#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_purchase - 申赎情况主题导出模块（v1.2）

版本: v1.2
创建日期: 2026-07-26
最后更新: 2026-10-09（版本元数据对齐）

本模块提供申赎情况主题的完整导出功能：
  1. 代销机构导出（affiliate_agencies，v1.1 支持时点有效过滤）
  2. 购买相关导出（purchase）
  3. 赎回相关导出（redemption）
  4. 字段筛选（仅导出用户要求的字段）
  5. 单位转换（元/份/天/周/月）
  6. 数据合并（"、"连接）
  7. 销售对象联动导出

v1.1（2026-09-10）新增：
  - build_distributor_query / export_distributor 支持 as_of_date：
    代销记录时点有效过滤，起止日期为空（NULL）视为无边界=长期有效
    （规范 40.3；条件由 purchase_utils.build_consignment_effective_condition 统一生成）。
v1.2（2026-09-10）新增（K2）：
  - export_distributor 在做代销"在架"筛选（as_of_date 时点有效）前，强制调用
    purchase_utils.require_on_shelf_source(ON_SHELF_SOURCE_CONSIGNMENT)，
    要求用户已通过 AskUserQuestion 确认在架证据来源为代销表（source='user'）；
    未确认/口径不符直接阻断，杜绝静默假定数据源（代销表 vs 货架表）。
"""

import importlib.util
import os
import sys
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Any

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

from purchase_utils import (
    # 常量
    SCENARIO_DISTRIBUTOR,
    SCENARIO_PURCHASE,
    SCENARIO_REDEMPTION,
    SCENARIO_CUSTOM,
    DIMENSION_PRODUCT,
    DIMENSION_SUB,
    DISTRIBUTOR_FIELDS,
    PURCHASE_FIELDS,
    REDEMPTION_FIELDS,
    AMOUNT_FIELDS,
    SHARE_FIELDS,
    FREQUENCY_UNIT_FIELDS,
    # 函数
    identify_scenario,
    validate_scenario_matches,
    build_sub_id_query_sql,
    build_consignment_effective_condition,
    require_on_shelf_source,
    ON_SHELF_SOURCE_CONSIGNMENT,
    merge_distributor_values,
    merge_distributor_by_dimension,
    merge_by_field,
    merge_sales_object_by_dimension,
    convert_frequency_unit,
    convert_amount_field,
    convert_share_field,
    convert_all_frequency_units_in_record,
    get_fields_by_scenario,
    filter_fields_by_user_request,
    get_column_label,
    get_column_labels,
    validate_customer_type_2fields,
    validate_amount_field_label,
    validate_share_field_label,
    validate_field_labels,
    validate_sql_no_is_initial_main_flag_filter,
)


# ============================================================
# 数据源表常量
# ============================================================

# 代销机构表
TABLE_AFFILIATE_AGENCIES = 'lh_dc_wealth_affiliate_agencies'

# 购买相关表
TABLE_PURCHASE = 'lh_dc_wealth_purchase'

# 赎回相关表
TABLE_REDEMPTION = 'lh_dc_wealth_redemption'

# 子产品表
TABLE_SUB_PRODUCT = 'lh_dc_wealth_sub_product'

# 机构表
TABLE_ORG = 'lh_dc_wealth_org'


# ============================================================
# 1. 场景识别
# ============================================================

def detect_scenario(text: str) -> str:
    """检测用户需求中的场景类型

    Args:
        text: 用户需求文本

    Returns:
        场景类型
    """
    return identify_scenario(text)


# ============================================================
# 2. SQL 查询构建
# ============================================================

def build_sub_id_query(product_dimension: str,
                        product_code: str,
                        sale_code: Optional[str] = None) -> str:
    """构建 sub_id 收集 SQL

    Args:
        product_dimension: 产品维度
        product_code: 登记编码
        sale_code: 发行机构销售代码（子产品维度）

    Returns:
        SQL 语句
    """
    return build_sub_id_query_sql(
        product_dimension=product_dimension,
        product_code=product_code,
        sale_code=sale_code,
        sub_product_table=TABLE_SUB_PRODUCT,
    )


def build_distributor_query(sub_ids: List[str],
                            as_of_date: Optional[str] = None) -> str:
    """构建代销机构查询 SQL

    Args:
        sub_ids: sub_id 列表
        as_of_date: 统计日期（YYYY-MM-DD）。传入时对代销记录追加"时点有效"过滤：
            代销起止日期为空（NULL）视为无边界=长期有效（规范 40.3）。
            None（默认）表示不做日期过滤，保持既有行为不变。

    Returns:
        SQL 语句
    """
    if not sub_ids:
        return ''

    placeholders = ', '.join(['?' for _ in sub_ids])
    filters = [
        f'a.sub_id IN ({placeholders})',
        'a.valid = 1',
    ]
    if as_of_date:
        filters.append(build_consignment_effective_condition(
            as_of_date, 'a.consignment_start_date', 'a.consignment_end_date'))
    where_clause = '\n      AND '.join(filters)
    return f"""
    SELECT
        a.sub_id,
        a.org_id,
        a.sale_code,
        a.consignment_start_date,
        a.consignment_end_date,
        o.org_abbreviation
    FROM {TABLE_AFFILIATE_AGENCIES} a
    LEFT JOIN {TABLE_ORG} o ON a.org_id = o.id
    WHERE {where_clause}
    """.strip()


def build_purchase_query(sub_ids: List[str]) -> str:
    """构建购买相关查询 SQL

    Args:
        sub_ids: sub_id 列表

    Returns:
        SQL 语句
    """
    if not sub_ids:
        return ''

    placeholders = ', '.join(['?' for _ in sub_ids])
    return f"""
    SELECT
        sub_id,
        init_subscription_start_amount,
        init_subscription_inc_amount,
        subscription_start_amount,
        subscription_inc_amount,
        sales_area,
        customer_type,
        customer_remark,
        subscription_frequency_unit,
        subscription_frequency,
        subscription_period_unit,
        subscription_term,
        min_holding_share
    FROM {TABLE_PURCHASE}
    WHERE sub_id IN ({placeholders})
      AND valid = 1
    """.strip()


def build_redemption_query(sub_ids: List[str]) -> str:
    """构建赎回相关查询 SQL

    Args:
        sub_ids: sub_id 列表

    Returns:
        SQL 语句
    """
    if not sub_ids:
        return ''

    placeholders = ', '.join(['?' for _ in sub_ids])
    return f"""
    SELECT
        sub_id,
        max_redemption_share,
        redemption_incremental_shares,
        min_redemption_share,
        redemption_frequency_unit,
        redemption_frequency_value,
        redemption_period_units,
        redemption_period,
        is_principal_redeemed_one_time
    FROM {TABLE_REDEMPTION}
    WHERE sub_id IN ({placeholders})
      AND valid = 1
    """.strip()


# ============================================================
# 3. 数据处理
# ============================================================

def process_distributor_records(records: List[Dict]) -> Dict[str, Dict]:
    """处理代销机构记录

    Args:
        records: 原始记录

    Returns:
        按 sub_id 处理的字典 {sub_id: {org_abbreviation: "..."}}

    处理规则：
        - 同一 sub_id 的多个机构用"、"连接
        - 去重保序
    """
    org_merged = merge_distributor_values(records)
    return {sub_id: {'org_abbreviation': value} for sub_id, value in org_merged.items()}


def process_purchase_records(records: List[Dict]) -> Dict[str, Dict]:
    """处理购买相关记录

    Args:
        records: 原始记录

    Returns:
        按 sub_id 处理的字典

    处理规则：
        - 频率单位字段转换为中文
        - 金额字段保持原值（添加"（元）"列名标识）
        - 份额字段保持原值（添加"（份）"列名标识）
    """
    result = {}
    for record in records:
        sub_id = record.get('sub_id')
        if not sub_id:
            continue

        # 转换记录中的频率单位字段
        converted = convert_all_frequency_units_in_record(record)

        # 合并每个字段
        if sub_id not in result:
            result[sub_id] = {}
        for field, value in converted.items():
            if field == 'sub_id':
                continue
            if value is None or value == '':
                continue

            if field in result[sub_id]:
                # 合并多个值
                existing = result[sub_id][field].split('、')
                value_str = str(value)
                if value_str not in existing:
                    result[sub_id][field] = existing + [value_str]
                    result[sub_id][field] = '、'.join(result[sub_id][field].split('、'))
            else:
                result[sub_id][field] = str(value)

    return result


def process_redemption_records(records: List[Dict]) -> Dict[str, Dict]:
    """处理赎回相关记录

    Args:
        records: 原始记录

    Returns:
        按 sub_id 处理的字典

    处理规则：
        - 频率单位字段转换为中文
        - 金额字段保持原值（添加"（元）"列名标识）
        - 份额字段保持原值（添加"（份）"列名标识）
    """
    result = {}
    for record in records:
        sub_id = record.get('sub_id')
        if not sub_id:
            continue

        # 转换记录中的频率单位字段
        converted = convert_all_frequency_units_in_record(record)

        # 合并每个字段
        if sub_id not in result:
            result[sub_id] = {}
        for field, value in converted.items():
            if field == 'sub_id':
                continue
            if value is None or value == '':
                continue

            if field in result[sub_id]:
                # 合并多个值
                existing = result[sub_id][field].split('、')
                value_str = str(value)
                if value_str not in existing:
                    result[sub_id][field] = existing + [value_str]
                    result[sub_id][field] = '、'.join(result[sub_id][field].split('、'))
            else:
                result[sub_id][field] = str(value)

    return result


# ============================================================
# 4. 数据合并（按维度）
# ============================================================

# ============================================================
# 5. 主要导出函数
# ============================================================

def export_distributor(product_dimension: str,
                        product_code: str,
                        sale_code: Optional[str] = None,
                        user_requested_fields: Optional[List[str]] = None,
                        db_connector=None,
                        as_of_date: Optional[str] = None) -> Dict[str, Any]:
    """导出代销机构数据

    Args:
        product_dimension: 产品维度
        product_code: 登记编码
        sale_code: 发行机构销售代码（子产品维度）
        user_requested_fields: 用户明确要求的字段
        db_connector: 数据库连接对象（None 表示使用模拟数据）
        as_of_date: 统计日期（YYYY-MM-DD）。传入时只取"时点有效"的代销记录：
            代销起止日期为空（NULL）视为无边界=长期有效（规范 40.3）。
            None（默认）不过滤日期，保持既有行为不变。

    Returns:
        {
            'scenario': '代销机构',
            'dimension': product_dimension,
            'fields': List[str],
            'data': List[Dict],
            'sql_list': Dict[str, str]
        }

    规则：
        - 仅导出用户明确要求的字段
        - 数据合并用"、"连接
        - 不应用 is_initial 和 main_flag 筛选
    """
    # 0. K2 在架门禁：代销在架筛选（as_of_date 时点有效）前，强制确认在架证据来源为代销表
    if as_of_date is not None:
        require_on_shelf_source(ON_SHELF_SOURCE_CONSIGNMENT)

    # 1. 验证 SQL
    sub_id_sql = build_sub_id_query(product_dimension, product_code, sale_code)
    valid, errors = validate_sql_no_is_initial_main_flag_filter(sub_id_sql)
    if not valid:
        raise ValueError(f'SQL 校验失败: {errors}')

    # 2. 字段筛选
    available_fields = list(DISTRIBUTOR_FIELDS.keys())
    if user_requested_fields:
        fields = filter_fields_by_user_request(available_fields, user_requested_fields)
        if not fields:
            raise ValueError('筛选后字段为空，请检查用户要求')
    else:
        fields = available_fields

    # 3. 验证字段列名
    valid, errors = validate_field_labels(fields)
    if not valid:
        raise ValueError(f'字段列名校验失败: {errors}')

    # 4. 构建 SQL
    sql_list = {
        'sub_id_query': sub_id_sql,
        'data_query': '',  # 待查询时填充
    }

    # 5. 查询数据（实际生产时调用 db_connector）
    data_records = []
    if db_connector:
        # 实际查询
        sub_ids_result = db_connector.execute_query(sub_id_sql, (product_code, sale_code) if sale_code else (product_code,))
        sub_ids = [row['sub_id'] for row in sub_ids_result]

        if sub_ids:
            data_sql = build_distributor_query(sub_ids, as_of_date)
            sql_list['data_query'] = data_sql
            data_records = db_connector.execute_query(data_sql, sub_ids)

    # 6. 处理数据
    # 母产品维度（规范 40）：必须汇总该登记编码下**全部 valid=1 份额的全部 sub_id**
    #   的代销机构，去重后顿号连接为单行；子产品维度仍按 sub_id 输出。
    if product_dimension == DIMENSION_PRODUCT:
        _recs = []
        for row in data_records:
            _recs.append({
                'sub_id': row.get('sub_id'),
                'product_code': product_code,
                'sale_code': row.get('sale_code'),
                'org_id': row.get('org_id'),
                'org_abbreviation': row.get('org_abbreviation'),
            })
        merged = merge_distributor_by_dimension(_recs, DIMENSION_PRODUCT)
        channel = merged.get(str(product_code), '')
        # 母产品维度只有一行：登记编码 + 合并后的代销机构；其余份额级字段（子产品ID/销售代码/委托日期）不适用
        _row = {'product_code': product_code, 'org_abbreviation': channel}
        export_data = [{f: _row.get(f, '') for f in fields}]
        return {
            'scenario': SCENARIO_DISTRIBUTOR,
            'dimension': product_dimension,
            'fields': fields,
            'data': export_data,
            'sql_list': sql_list,
            'column_labels': get_column_labels(fields),
        }

    processed = process_distributor_records(data_records)

    # 7. 生成导出数据
    export_data = []
    for sub_id, processed_data in processed.items():
        row = {'sub_id': sub_id}
        for field in fields:
            if field == 'sub_id':
                continue
            row[field] = processed_data.get(DISTRIBUTOR_FIELDS.get(field, field), '')
        export_data.append(row)

    return {
        'scenario': SCENARIO_DISTRIBUTOR,
        'dimension': product_dimension,
        'fields': fields,
        'data': export_data,
        'sql_list': sql_list,
        'column_labels': get_column_labels(fields),
    }


def export_purchase(product_dimension: str,
                     product_code: str,
                     sale_code: Optional[str] = None,
                     user_requested_fields: Optional[List[str]] = None,
                     db_connector=None) -> Dict[str, Any]:
    """导出购买相关数据

    Args:
        product_dimension: 产品维度
        product_code: 登记编码
        sale_code: 发行机构销售代码（子产品维度）
        user_requested_fields: 用户明确要求的字段
        db_connector: 数据库连接对象

    Returns:
        导出结果字典
    """
    # 1. 验证 SQL
    sub_id_sql = build_sub_id_query(product_dimension, product_code, sale_code)
    valid, errors = validate_sql_no_is_initial_main_flag_filter(sub_id_sql)
    if not valid:
        raise ValueError(f'SQL 校验失败: {errors}')

    # 2. 字段筛选
    available_fields = list(PURCHASE_FIELDS.keys())
    if user_requested_fields:
        fields = filter_fields_by_user_request(available_fields, user_requested_fields)
        if not fields:
            raise ValueError('筛选后字段为空，请检查用户要求')
    else:
        fields = available_fields

    # 3. 销售对象联动校验
    valid, msg = validate_customer_type_2fields(fields)
    if not valid:
        raise ValueError(f'销售对象联动校验失败: {msg}')

    # 4. 验证字段列名
    valid, errors = validate_field_labels(fields)
    if not valid:
        raise ValueError(f'字段列名校验失败: {errors}')

    # 5. 构建 SQL
    sql_list = {
        'sub_id_query': sub_id_sql,
        'data_query': '',
    }

    # 6. 查询数据
    data_records = []
    if db_connector:
        sub_ids_result = db_connector.execute_query(sub_id_sql, (product_code, sale_code) if sale_code else (product_code,))
        sub_ids = [row['sub_id'] for row in sub_ids_result]

        if sub_ids:
            data_sql = build_purchase_query(sub_ids)
            sql_list['data_query'] = data_sql
            data_records = db_connector.execute_query(data_sql, sub_ids)

    # 7. 处理数据
    processed = process_purchase_records(data_records)

    # 8. 生成导出数据
    export_data = []
    for sub_id, processed_data in processed.items():
        row = {'sub_id': sub_id}
        for field in fields:
            if field == 'sub_id':
                continue
            row[field] = processed_data.get(field, '')
        export_data.append(row)

    return {
        'scenario': SCENARIO_PURCHASE,
        'dimension': product_dimension,
        'fields': fields,
        'data': export_data,
        'sql_list': sql_list,
        'column_labels': get_column_labels(fields),
    }


def export_redemption(product_dimension: str,
                       product_code: str,
                       sale_code: Optional[str] = None,
                       user_requested_fields: Optional[List[str]] = None,
                       db_connector=None) -> Dict[str, Any]:
    """导出赎回相关数据

    Args:
        product_dimension: 产品维度
        product_code: 登记编码
        sale_code: 发行机构销售代码（子产品维度）
        user_requested_fields: 用户明确要求的字段
        db_connector: 数据库连接对象

    Returns:
        导出结果字典
    """
    # 1. 验证 SQL
    sub_id_sql = build_sub_id_query(product_dimension, product_code, sale_code)
    valid, errors = validate_sql_no_is_initial_main_flag_filter(sub_id_sql)
    if not valid:
        raise ValueError(f'SQL 校验失败: {errors}')

    # 2. 字段筛选
    available_fields = list(REDEMPTION_FIELDS.keys())
    if user_requested_fields:
        fields = filter_fields_by_user_request(available_fields, user_requested_fields)
        if not fields:
            raise ValueError('筛选后字段为空，请检查用户要求')
    else:
        fields = available_fields

    # 3. 验证字段列名
    valid, errors = validate_field_labels(fields)
    if not valid:
        raise ValueError(f'字段列名校验失败: {errors}')

    # 4. 构建 SQL
    sql_list = {
        'sub_id_query': sub_id_sql,
        'data_query': '',
    }

    # 5. 查询数据
    data_records = []
    if db_connector:
        sub_ids_result = db_connector.execute_query(sub_id_sql, (product_code, sale_code) if sale_code else (product_code,))
        sub_ids = [row['sub_id'] for row in sub_ids_result]

        if sub_ids:
            data_sql = build_redemption_query(sub_ids)
            sql_list['data_query'] = data_sql
            data_records = db_connector.execute_query(data_sql, sub_ids)

    # 6. 处理数据
    processed = process_redemption_records(data_records)

    # 7. 生成导出数据
    export_data = []
    for sub_id, processed_data in processed.items():
        row = {'sub_id': sub_id}
        for field in fields:
            if field == 'sub_id':
                continue
            row[field] = processed_data.get(field, '')
        export_data.append(row)

    return {
        'scenario': SCENARIO_REDEMPTION,
        'dimension': product_dimension,
        'fields': fields,
        'data': export_data,
        'sql_list': sql_list,
        'column_labels': get_column_labels(fields),
    }


# ============================================================
# 6. 统一导出入口
# ============================================================

def export_purchase_scenario(scenario: str,
                              product_dimension: str,
                              product_code: str,
                              sale_code: Optional[str] = None,
                              user_requested_fields: Optional[List[str]] = None,
                              db_connector=None,
                              as_of_date: Optional[str] = None) -> Dict[str, Any]:
    """统一申赎情况导出入口

    Args:
        scenario: 场景类型（distributor/purchase/redemption）
        product_dimension: 产品维度
        product_code: 登记编码
        sale_code: 发行机构销售代码（子产品维度）
        user_requested_fields: 用户明确要求的字段
        db_connector: 数据库连接对象
        as_of_date: 统计日期（YYYY-MM-DD）；仅代销机构场景生效（时点有效过滤，规范 40.3）

    Returns:
        导出结果字典

    Raises:
        ValueError: 场景类型无效或字段校验失败
    """
    if scenario == SCENARIO_DISTRIBUTOR:
        return export_distributor(product_dimension, product_code, sale_code,
                                   user_requested_fields, db_connector, as_of_date)
    elif scenario == SCENARIO_PURCHASE:
        return export_purchase(product_dimension, product_code, sale_code,
                                user_requested_fields, db_connector)
    elif scenario == SCENARIO_REDEMPTION:
        return export_redemption(product_dimension, product_code, sale_code,
                                  user_requested_fields, db_connector)
    else:
        raise ValueError(f'不支持的场景类型: {scenario}')


# ============================================================
# 7. 验证导出请求
# ============================================================

def validate_export_request(scenario: str,
                             product_dimension: str,
                             product_code: str,
                             sale_code: Optional[str],
                             user_requested_fields: List[str]) -> Tuple[bool, List[str]]:
    """验证导出请求

    Args:
        scenario: 场景类型
        product_dimension: 产品维度
        product_code: 登记编码
        sale_code: 销售代码
        user_requested_fields: 用户要求的字段

    Returns:
        (是否合法, 错误信息列表)
    """
    errors = []

    # 1. 场景校验
    if scenario not in (SCENARIO_DISTRIBUTOR, SCENARIO_PURCHASE, SCENARIO_REDEMPTION):
        errors.append(f'无效的场景类型: {scenario}')

    # 2. 维度校验
    if product_dimension not in (DIMENSION_PRODUCT, DIMENSION_SUB):
        errors.append(f'无效的产品维度: {product_dimension}')

    # 3. 子产品维度必须提供 sale_code
    if product_dimension == DIMENSION_SUB and not sale_code:
        errors.append('子产品维度必须提供 sale_code')

    # 4. 字段与场景匹配性校验
    if user_requested_fields:
        valid, msg = validate_scenario_matches(scenario, user_requested_fields)
        if not valid:
            errors.append(msg)

    # 5. 销售对象联动校验
    if scenario == SCENARIO_PURCHASE and user_requested_fields:
        valid, msg = validate_customer_type_2fields(user_requested_fields)
        if not valid:
            errors.append(msg)

    return len(errors) == 0, errors


__version__ = '1.2.0'
