#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
base_db_field_registry - 基础数据库字段注册表

版本: v3.1.0
创建日期: 2026-06-26
最后更新: 2026-07-02
修订历史:
  v3.0 (2026-07-02): 切换统一路径模板 (kb_path)
  v2.0 (2026-07-01): 初版

从 `kb_path.get_ai_knowledge_root()` 指向的数据字典 Excel
的"汇总表"sheet 页中，提取"数据库库名=基础数据库"的所有表+字段。

提供：
  - BASE_DB_FIELD_MAP:  Dict[table, Dict[en_name, cn_name]]
  - FIELD_CN_TO_TABLE:  Dict[cn_name, List[(table, en_name)]]
  - FIELD_EN_TO_TABLE:  Dict[en_name, List[(table, cn_name)]]
  - load_base_db_field_map(force_reload=False) -> 加载并缓存
  - get_field_table(cn_or_en) -> List[(table, en_name, cn_name)]
  - build_en_to_cn_reverse_map() -> Dict[en_name, cn_name]
  - is_field_in_base_db(cn_or_en) -> bool
"""

__version__ = '3.1.0'

import os
from functools import lru_cache

import kb_path  # 统一 sys.path 模板

import openpyxl

# 路径推导：使用 kb_path 而不是硬编码
DICT_XLSX = os.path.join(
    kb_path.get_ai_knowledge_root(),
    '联合智评_理财产品数据库字典（外发版IT表）-20260521.xlsx'
)
SUMMARY_SHEET_NAME = '汇总表'
BASE_DB_NAME = '基础数据库'

# 汇总表 sheet 的列定义：
#   [0]序号 [1]数据库库名 [2]表名 [3]表中文名 [4]业务主键
#   [5]表说明 [6]字段序号 [7]字段名 [8]类型 [9]中文注释
COL_DB = 1
COL_TABLE = 2
COL_EN = 7
COL_CN = 9


@lru_cache(maxsize=1)
def load_base_db_field_map(xlsx_path=DICT_XLSX):
    """
    解析 Excel 的"汇总表"sheet，提取"基础数据库"的所有表+字段。

    Returns:
        Dict[str, Dict[str, str]]:
            { table_name: { en_name: cn_name } }
    """
    if not os.path.exists(xlsx_path):
        raise FileNotFoundError(f'数据字典文件不存在: {xlsx_path}')

    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    if SUMMARY_SHEET_NAME not in wb.sheetnames:
        raise ValueError(f'汇总表 sheet 不存在: {xlsx_path}')

    ws = wb[SUMMARY_SHEET_NAME]
    result = {}

    for row in ws.iter_rows(values_only=True):
        if not row or len(row) <= COL_CN:
            continue
        if row[COL_DB] != BASE_DB_NAME:
            continue
        table = row[COL_TABLE]
        en_name = row[COL_EN]
        cn_name = row[COL_CN]
        if not table or not en_name or not cn_name:
            continue
        result.setdefault(table, {})[en_name] = cn_name

    wb.close()
    return result


def build_en_to_cn_reverse_map():
    """
    构建英文→中文的反向映射表（用于 ES 字段回填中文名）。

    Returns:
        Dict[str, str]: { en_name: cn_name }，如 {"productName": "产品名称"}
    """
    base_map = load_base_db_field_map()
    reverse = {}
    for _table, fields in base_map.items():
        for en_name, cn_name in fields.items():
            if en_name not in reverse:
                reverse[en_name] = cn_name
    return reverse


def get_field_table(cn_or_en_name):
    """
    根据中文字段名或英文字段名，查找它所在的基础数据库表（可能有多个）。

    匹配规则：
      1. 精确匹配（中文=中文 或 英文=英文）
      2. 通过 MANUAL_MAP 把中文转英文，再去匹配
      3. 通过反向 MANUAL_MAP 把英文转中文，再去匹配
      4. 中文模糊匹配（"产品名称" 匹配 "理财产品名称" 这种包含关系）

    Args:
        cn_or_en_name: 中文字段名（如 "产品名称"）或英文字段名（如 "productName"）

    Returns:
        List[Tuple[str, str, str]]: [(table, en_name, cn_name), ...]
    """
    base_map = load_base_db_field_map()
    results_set = set()
    results = []

    # 1. 精确匹配
    for table, fields in base_map.items():
        for en_name, cn_name in fields.items():
            if cn_or_en_name == cn_name or cn_or_en_name == en_name:
                key = (table, en_name, cn_name)
                if key not in results_set:
                    results_set.add(key)
                    results.append(key)

    # 2. 通过 MANUAL_MAP 做英文名映射（始终执行，与步骤1合并）
    try:
        import field_maps
        # 中文 → 英文
        en_candidate = field_maps.MANUAL_MAP.get(cn_or_en_name)
        if en_candidate:
            for table, fields in base_map.items():
                if en_candidate in fields:
                    key = (table, en_candidate, fields[en_candidate])
                    if key not in results_set:
                        results_set.add(key)
                        results.append(key)
        # 英文 → 中文
        cn_candidate = None
        for cn_k, en_v in field_maps.MANUAL_MAP.items():
            if en_v == cn_or_en_name:
                cn_candidate = cn_k
                break
        if cn_candidate:
            for table, fields in base_map.items():
                for en_name, cn_name in fields.items():
                    if cn_name == cn_candidate:
                        key = (table, en_name, cn_name)
                        if key not in results_set:
                            results_set.add(key)
                            results.append(key)

        # 2b. 驼峰→蛇形 + 所有映射常量的反向合并
        if en_candidate:
            snake_case = _camel_to_snake(en_candidate)
            if snake_case != en_candidate:
                for table, fields in base_map.items():
                    if snake_case in fields:
                        key = (table, snake_case, fields[snake_case])
                        if key not in results_set:
                            results_set.add(key)
                            results.append(key)

        # 2c. 合并所有映射常量（METRIC_MAP 等），做蛇形匹配
        all_cn_en = dict(field_maps.MANUAL_MAP)
        for attr in ('METRIC_MAP', 'PREDICTION_MAP', 'DRAWDOWN_DETAIL_MAP',
                      'PEER_METRIC_MAP', 'PEER_RANK_SUFFIX_MAP', 'PREDICTION_SUFFIX_MAP'):
            all_cn_en.update(getattr(field_maps, attr, {}))
        all_en = all_cn_en.get(cn_or_en_name)
        if all_en:
            all_snake = _camel_to_snake(all_en)
            if all_snake != all_en:
                for table, fields in base_map.items():
                    if all_snake in fields:
                        key = (table, all_snake, fields[all_snake])
                        if key not in results_set:
                            results_set.add(key)
                            results.append(key)

    except Exception:
        pass

    # 3. 中文模糊匹配（cn 包含 或 cn 被包含）
    for table, fields in base_map.items():
        for en_name, cn_name in fields.items():
            if cn_or_en_name in cn_name or cn_name in cn_or_en_name:
                key = (table, en_name, cn_name)
                if key not in results_set:
                    results_set.add(key)
                    results.append(key)

    return results


def is_field_in_base_db(cn_or_en_name):
    """判断字段是否在基础数据库中存在（按中英名匹配）"""
    return len(get_field_table(cn_or_en_name)) > 0


def get_all_cn_fields():
    """获取基础数据库中所有中文字段名（去重）"""
    base_map = load_base_db_field_map()
    cn_set = set()
    for fields in base_map.values():
        for cn_name in fields.values():
            cn_set.add(cn_name)
    return sorted(cn_set)


def get_table_pk(table_name):
    """
    从基础数据库某张表获取业务主键字段名。
    由于汇总表中业务主键在 [4] 列，我们重新读一次。

    Returns:
        str or None: 主键字段名（如 'product_id'）
    """
    wb = openpyxl.load_workbook(DICT_XLSX, read_only=True, data_only=True)
    ws = wb[SUMMARY_SHEET_NAME]
    pk = None
    for row in ws.iter_rows(values_only=True):
        if not row or len(row) <= 4:
            continue
        if row[COL_DB] == BASE_DB_NAME and row[COL_TABLE] == table_name:
            pk = row[4]
            break
    wb.close()
    return pk


def get_tables_for_key_type(key_type):
    """
    根据主键类型（product_id / sub_id / product_code / org_id），
    返回该主键作为业务主键的所有基础数据库表。

    Returns:
        List[Tuple[str, str]]: [(table, pk_col), ...]
    """
    wb = openpyxl.load_workbook(DICT_XLSX, read_only=True, data_only=True)
    ws = wb[SUMMARY_SHEET_NAME]
    results = []
    seen = set()
    for row in ws.iter_rows(values_only=True):
        if not row or len(row) <= 4:
            continue
        if row[COL_DB] != BASE_DB_NAME:
            continue
        pk = row[4]
        table = row[COL_TABLE]
        if not pk or not table or (table, pk) in seen:
            continue
        if key_type in str(pk):
            results.append((table, pk))
            seen.add((table, pk))
    wb.close()
    return results


# ============================================================
# 预加载缓存
# ============================================================
_BASE_DB_FIELD_MAP = None
_EN_TO_CN_REVERSE = None


def get_base_db_field_map():
    """懒加载模式：第一次访问时加载 Excel"""
    global _BASE_DB_FIELD_MAP
    if _BASE_DB_FIELD_MAP is None:
        _BASE_DB_FIELD_MAP = load_base_db_field_map()
    return _BASE_DB_FIELD_MAP


def get_en_to_cn_reverse():
    global _EN_TO_CN_REVERSE
    if _EN_TO_CN_REVERSE is None:
        _EN_TO_CN_REVERSE = build_en_to_cn_reverse_map()
    return _EN_TO_CN_REVERSE


# ============================================================
# 演示
# ============================================================
def _camel_to_snake(name):
    """驼峰命名转下划线命名: productName -> product_name"""
    if not name:
        return name
    result = []
    for i, c in enumerate(name):
        if c.isupper() and i > 0:
            result.append('_')
        result.append(c.lower())
    return ''.join(result)


if __name__ == '__main__':
    print('=' * 60)
    print('基础数据库字段注册表')
    print('=' * 60)

    field_map = get_base_db_field_map()
    print(f'基础数据库中包含的表数量: {len(field_map)}')
    total_fields = sum(len(v) for v in field_map.values())
    print(f'总字段数: {total_fields}')

    print()
    print('前 5 个表：')
    for t in list(field_map.keys())[:5]:
        print(f'  {t} ({len(field_map[t])} 字段)')

    print()
    print('字段查询测试：')
    test_fields = ['产品名称', '投资性质', '年化收益率', '回撤修复天数', 'productName', 'annualizedReturn']
    for f in test_fields:
        locs = get_field_table(f)
        if locs:
            print(f'  "{f}" 命中 {len(locs)} 处:')
            for table, en, cn in locs[:2]:
                print(f'    - {table}.{en} ({cn})')
        else:
            print(f'  "{f}" → 不在基础数据库')

    print()
    print('主键路由测试 (key_type=product_id)：')
    tables = get_tables_for_key_type('product_id')
    print(f'  product_id 为主键的表: {len(tables)} 个')
    for t, pk in tables[:5]:
        print(f'    - {t} ({pk})')
