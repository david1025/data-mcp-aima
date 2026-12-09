#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
db_field_priority_registry - MySQL 与 ES 同义字段优先级注册表

版本: v1.0
创建日期: 2026-08-25
最后更新: 2026-08-25

背景（2026-08-25）:
    进行 MySQL 与 ES 跨数据源查询时，两个数据源存在"业务含义相同但命名不同"的字段。
    典型案例：
      - MySQL `lh_dc_wealth_sub_product.min_holding_period`（最短持有期限（天））
      - ES    `evaluates.investmentCycleDays`（投资周期（天））
    这类同义字段在合并/导出时会产生冲突（例如 ES 侧缺失被误判为"投资周期缺失"，
    而 MySQL 侧其实有准确值）。

规范（约定）:
    当 MySQL 与 ES 提供同一业务含义的字段时，一律以 MySQL 值为准（MySQL 优先）。
    ES 仅作为 MySQL 缺失时的回退值。

本模块为"共享约束"落点，供所有跨 MySQL/ES 合并逻辑复用，避免各主题重复实现：
  - query_engine.build_summary_table       （列级去重：ES 同义字段剔除，保留 MySQL）
  - daily_evaluation_utils.merge_with_mysql_primary（记录级：同义字段归并到 MySQL 列）

设计原则:
    - 仅依赖标准库（可选 pandas 用于空值判断），不 import 任何业务模块，避免循环依赖；
    - 注册表可扩展：后续确认新的同义字段对，仅在 SYNONYM_FIELD_GROUPS 中追加即可。

提供接口:
    - SYNONYM_FIELD_GROUPS / synopsis_fields()
    - get_mysql_authority_for_es()
    - get_mysql_cn_column_for_es()
    - get_es_synonyms_for_mysql()
    - is_es_synonym_field()
    - resolve_value_mysql_priority()
    - apply_mysql_priority_to_records()
    - drop_es_synonym_columns()
"""

__version__ = '1.0.0'

# ============================================================
# 同义字段语义组注册表
# ============================================================
# 结构说明：每个元素是一个语义组，代表某个"业务含义"同时存在于 MySQL 与 ES。
#   - mysql_en   : MySQL 基碨字段英文名（snake_case，权威标识）
#   - mysql_cn   : MySQL 侧导出/入库使用的中文列名
#   - es_fields  : 与上述 MySQL 字段含义相同的 ES 英文字段名列表
#
# 扩展方式：确认新同义字段对后，在下方追加一个语义组（保持 es_fields 为列表）。
SYNONYM_FIELD_GROUPS = [
    {
        'semantic': '投资周期/最短持有期限（天）',
        'mysql_en': 'min_holding_period',
        'mysql_cn': '最短持有期限（天）',
        'es_fields': ['investmentCycleDays'],
    },
]


def synopsis_fields():
    """返回注册表概要，便于日志/文档引用。

    Returns:
        List[dict]: 每个语义组的简化视图
    """
    return [
        {'semantic': g['semantic'], 'mysql_en': g['mysql_en'],
         'mysql_cn': g['mysql_cn'], 'es_fields': list(g['es_fields'])}
        for g in SYNONYM_FIELD_GROUPS
    ]


# ============================================================
# 反向映射构建
# ============================================================

def _build_es_to_mysql():
    """构建 ES 字段 -> MySQL 权威字段 的反向映射。

    Returns:
        Dict[str, dict]: { es_field_en: {'mysql_en': ..., 'mysql_cn': ...} }
    """
    mapping = {}
    for g in SYNONYM_FIELD_GROUPS:
        for es_en in g['es_fields']:
            mapping[es_en] = {
                'mysql_en': g['mysql_en'],
                'mysql_cn': g['mysql_cn'],
            }
    return mapping


def _build_mysql_to_es():
    """构建 MySQL 字段（英文/中文）-> 同义 ES 字段列表 的正向映射。

    Returns:
        Dict[str, List[str]]: { mysql_en 或 mysql_cn: [es_field_en, ...] }
    """
    mapping = {}
    for g in SYNONYM_FIELD_GROUPS:
        key_en = g['mysql_en']
        key_cn = g['mysql_cn']
        mapping.setdefault(key_en, list()).extend(g['es_fields'])
        if key_cn and key_cn != key_en:
            mapping.setdefault(key_cn, list()).extend(g['es_fields'])
    return mapping


_ES_TO_MYSQL = _build_es_to_mysql()
_MYSQL_TO_ES = _build_mysql_to_es()


def get_mysql_authority_for_es(es_field_en):
    """给定 ES 英文字段名，返回其同义的 MySQL 权威字段标识。

    Args:
        es_field_en: ES 英文字段名（如 'investmentCycleDays'）

    Returns:
        str or None: MySQL 权威英文字段名（如 'min_holding_period'），无同义时返回 None
    """
    if not es_field_en:
        return None
    entry = _ES_TO_MYSQL.get(es_field_en)
    return entry['mysql_en'] if entry else None


def get_mysql_cn_column_for_es(es_field_en):
    """给定 ES 英文字段名，返回其同义的 MySQL 权威中文列名。

    Args:
        es_field_en: ES 英文字段名（如 'investmentCycleDays'）

    Returns:
        str or None: MySQL 中文列名（如 '最短持有期限（天）'），无同义时返回 None
    """
    if not es_field_en:
        return None
    entry = _ES_TO_MYSQL.get(es_field_en)
    return entry['mysql_cn'] if entry else None


def get_es_synonyms_for_mysql(mysql_identifier):
    """给定 MySQL 字段（英文名或中文列名），返回与之同义的 ES 字段列表。

    Args:
        mysql_identifier: MySQL 字段英文名（snake_case）或中文列名

    Returns:
        List[str]: 同义 ES 英文字段名列表（无同义时为空列表）
    """
    if not mysql_identifier:
        return []
    return list(_MYSQL_TO_ES.get(mysql_identifier, []))


def is_es_synonym_field(es_field_en):
    """判断给定 ES 英文字段是否在某 MySQL 字段的同义映射中。

    Args:
        es_field_en: ES 英文字段名

    Returns:
        bool
    """
    return bool(get_mysql_authority_for_es(es_field_en))


# ============================================================
# 值级：MySQL 优先取值
# ============================================================

def _is_empty(value):
    """判断字段值是否为空（None / NaN / 空字符串）。

    Args:
        value: 任意值

    Returns:
        bool
    """
    if value is None:
        return True
    try:
        import pandas as pd
        if pd is not None:
            try:
                if pd.isna(value):
                    return True
            except (TypeError, ValueError):
                pass
    except ImportError:
        pass
    if isinstance(value, str) and value.strip() == '':
        return True
    return False


def resolve_value_mysql_priority(mysql_value, es_value):
    """值级 MySQL 优先：MySQL 非空用 MySQL，否则回退到 ES。

    注意：0 / 0.0 / False 等非空"零值"视为有效值，不会被 ES 覆盖。

    Args:
        mysql_value: MySQL 侧字段值
        es_value: ES 侧字段值（同义字段）

    Returns:
        最终值（MySQL 优先，缺失时用 ES）
    """
    if not _is_empty(mysql_value):
        return mysql_value
    return es_value


# ============================================================
# 记录级（List[dict]）：同义字段归并与 MySQL 优先
# ============================================================

def apply_mysql_priority_to_records(records):
    """对记录列表做"MySQL 优先"的同义字段归一化。

    对每条记录：
      1. 若存在 ES 同义字段（英文 key）且存在对应 MySQL 中文列：
         - MySQL 列为空时用 ES 值回填；
         - 删除 ES 同义字段列（保留 MySQL 权威列，避免导出重复/冲突列）。
      2. 若 MySQL 权威中文列不存在，则把 ES 值挂到该中文列名下并删除 ES 列。

    Args:
        records: List[dict]，每条记录含 MySQL 中文列 + ES 英文字段列

    Returns:
        List[dict]: 归一化后的记录列表（原地修改并返回）
    """
    if not records:
        return records

    for rec in records:
        for key in list(rec.keys()):
            mysql_cn = get_mysql_cn_column_for_es(key)
            if not mysql_cn:
                continue
            es_val = rec.get(key)
            if mysql_cn in rec:
                if _is_empty(rec.get(mysql_cn)) and not _is_empty(es_val):
                    rec[mysql_cn] = es_val
                del rec[key]
            else:
                rec[mysql_cn] = es_val
                del rec[key]
    return records


# ============================================================
# 列级（DataFrame 列集合）：剔除与 MySQL 同义的 ES 列
# ============================================================

def drop_es_synonym_columns(columns, mysql_columns):
    """从 ES 列名列表中剔除与 MySQL 同义字段冲突的列。

    用于 DataFrame 合并前的"哪些 ES 列应被舍弃"判断（保留 MySQL 权威列）。

    Args:
        columns: 待判断的 ES 列名列表（英文字段，可含 '[category]_' 前缀）
        mysql_columns: 当前 DataFrame 已有的 MySQL 列名（中文列名）集合

    Returns:
        set: 应剔除的 ES 列名（原始列名子集）
    """
    if not columns:
        return set()
    if mysql_columns is None:
        return set()

    dropped = set()
    for c in columns:
        clean_name = c
        # 去除 '[category]_' 前缀（与 build_summary_table 处理一致）
        if c.startswith('[') and ']_' in c:
            clean_name = c.split(']_', 1)[1]
        mysql_cn = get_mysql_cn_column_for_es(clean_name)
        if mysql_cn and mysql_cn in mysql_columns:
            dropped.add(c)
    return dropped


# ============================================================
# 演示
# ============================================================

if __name__ == '__main__':
    print('=' * 60)
    print('MySQL 与 ES 同义字段优先级注册表')
    print('=' * 60)

    print('\n同义字段语义组:')
    for g in synopsis_fields():
        print(f'  - {g["semantic"]}: mysql={g["mysql_en"]}({g["mysql_cn"]}) '
              f'<-> es={g["es_fields"]}')

    print('\n反向查询测试:')
    for es in ['investmentCycleDays', 'productName']:
        print(f'  ES {es} -> MySQL 权威: {get_mysql_authority_for_es(es)}, '
              f'中文列: {get_mysql_cn_column_for_es(es)}')

    print('\n正向查询测试:')
    for mysql in ['min_holding_period', '最短持有期限（天）']:
        print(f'  MySQL {mysql} -> ES 同义: {get_es_synonyms_for_mysql(mysql)}')

    print('\n值级 MySQL 优先测试:')
    for mv, ev in [(91, None), (None, 1), (0, 5), (None, None)]:
        print(f'  mysql={mv}, es={ev} -> {resolve_value_mysql_priority(mv, ev)}')

    print('\n记录级归一化测试:')
    records = [
        {'子产品ID': 's1', '最短持有期限（天）': 91, 'investmentCycleDays': None},
        {'子产品ID': 's2', '最短持有期限（天）': None, 'investmentCycleDays': 1},
        {'子产品ID': 's3', 'investmentCycleDays': 30},
    ]
    for r in apply_mysql_priority_to_records(records):
        print(f'  {r}')

    print('\n列级剔除测试:')
    cols = ['[main]_investmentCycleDays', 'peerProductType', '[score]_strategyScore']
    mysql_cols = {'最短持有期限（天）', '产品ID'}
    print(f'  应剔除: {drop_es_synonym_columns(cols, mysql_cols)}')
