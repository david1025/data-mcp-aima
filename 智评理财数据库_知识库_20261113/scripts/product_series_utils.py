#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
product_series_utils - 产品系列导出共享工具模块

版本: v1.0.0
创建日期: 2026-08-28

功能：
  提供产品系列（一级系列 / 二级系列）导出所需的共用逻辑，覆盖产品层级与机构层级两种场景：
  1. 产品层级：通过 lh_dc_wealth_product_series 的 product_id 关联主产品，
     一级系列关联 lh_dc_wealth_series（取 series_name），二级系列关联 lh_dc_wealth_sub_series（取 sub_series_name）。
  2. 机构层级：通过 lh_dc_wealth_series 的 org_id 关联机构表，
     并按机构类型判断是否补充二级系列（理财公司双系列，银行仅一级系列）。
  3. 语境判断：根据导出上下文自动识别当前为产品层级 / 机构层级。
  4. 字段映射：导出结果列名统一为「一级系列」「二级系列」。
  5. 标准备注：所有系列导出必须携带标准备注说明。
  6. 字段顺序：系列列（「一级系列」「二级系列」）追加到已有字段之后，
     不改变基础信息等主题的默认字段顺序（一级系列在前、二级系列在后）。

依赖：
  - scripts/mydb_module.py（CMyDb，read_data 返回 list[dict]）
  - 第三方 pandas（仅 enrich / build 函数使用，可缺省时自动降级）

使用：from product_series_utils import ...
"""

__version__ = '1.0.0'

# === 统一引导：通过 importlib.util + kb_path 注入共享路径 ===
import importlib.util
import os as _os
import sys as _sys

_THIS_DIR = _os.path.dirname(_os.path.abspath(__file__))
_KB_ROOT = _os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = _os.path.join(_KB_ROOT, 'scripts')
_KB_PATH_FILE = _os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
_sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402,F401
# ======================================================================

from typing import Dict, List, Optional, Tuple

try:
    import pandas as pd
except ImportError:  # pragma: no cover
    pd = None


# ============================================================
# 常量定义
# ============================================================

__all__ = [
    # 表名
    'PRODUCT_SERIES_TABLE',
    'SERIES_TABLE',
    'SUB_SERIES_TABLE',
    'ORG_TABLE',
    # 字段映射
    'PRODUCT_SERIES_COLUMN_MAP',
    'LEVEL1_COLUMN',
    'LEVEL2_COLUMN',
    # 机构类型
    'WEALTH_MANAGEMENT_BC',
    'BANK_BC',
    # 备注
    'SERIES_REMARK',
    # 查询与判断
    'is_wealth_management_company',
    'resolve_series_dimension',
    'get_series_remark',
    'append_series_remark_to_note',
    # 底层查询
    'query_product_series_rows',
    'query_series_name_map',
    'query_sub_series_name_map',
    'query_org_series_rows',
    'query_org_sub_series_rows',
    'query_org_types',
    # 组装/富化
    'build_product_series_columns',
    'enrich_product_series',
    'build_institution_series_frame',
    'enrich_institution_series',
]


# ---------- 表名 ----------
PRODUCT_SERIES_TABLE = 'lh_dc_wealth_product_series'
SERIES_TABLE = 'lh_dc_wealth_series'
SUB_SERIES_TABLE = 'lh_dc_wealth_sub_series'
ORG_TABLE = 'lh_dc_wealth_org'

# ---------- 导出列名（字段映射唯一权威） ----------
LEVEL1_COLUMN = '一级系列'
LEVEL2_COLUMN = '二级系列'

# 产品层级：列名 -> 数据库取值字段
#   一级系列取值 lh_dc_wealth_series.series_name
#   二级系列取值 lh_dc_wealth_sub_series.sub_series_name
PRODUCT_SERIES_COLUMN_MAP = {
    LEVEL1_COLUMN: 'series_name',
    LEVEL2_COLUMN: 'sub_series_name',
}

# ---------- 机构类型（依据 lh_dc_wealth_org.bank_classification） ----------
#   1-5 = 5 类理财子公司（国有行/股份行/城商行/农商行/合资行理财子）
WEALTH_MANAGEMENT_BC = {1, 2, 3, 4, 5}
#   6-11 = 6 类银行本体（国有/股份制/城商/农商/外资/农村合作联社）
BANK_BC = {6, 7, 8, 9, 10, 11}


# ---------- 标准备注 ----------
SERIES_REMARK = (
    '一级系列参照各家机构划分标准。'
    '二级系列是在各家机构划分标准的基础上增加了智评的划分内容。'
)


# ============================================================
# 备注 / 机构类型 / 语境 判断
# ============================================================

def get_series_remark() -> str:
    """返回产品系列导出标准备注说明。"""
    return SERIES_REMARK


def append_series_remark_to_note(existing_note: Optional[str] = None) -> str:
    """将标准备注说明追加到已有说明，供「说明」列或文件说明部分使用。

    若已有说明非空，则在其后以换行连接；否则直接返回标准备注。
    """
    if existing_note and str(existing_note).strip():
        return f'{str(existing_note).strip()}\n{SERIES_REMARK}'
    return SERIES_REMARK


def is_wealth_management_company(bank_classification) -> bool:
    """判断机构是否为理财公司（理财子公司）。

    依据：lh_dc_wealth_org.bank_classification，
      1-5 = 5 类理财子公司；其余（6-11 等）为银行本体/非银等。
    """
    if bank_classification is None:
        return False
    try:
        return int(bank_classification) in WEALTH_MANAGEMENT_BC
    except (TypeError, ValueError):
        # 无法数值化时按字符串兜底匹配（如 '国有行理财子'）
        raw = str(bank_classification).strip()
        return '理财' in raw


def _dimension_keyword_map() -> Dict[str, List[str]]:
    """返回语境判断关键词映射。"""
    return {
        'product': [
            '产品维度', '产品层级', '产品级', '产品系列', '按产品',
            '产品id', 'product_id', '产品维度导出',
        ],
        'institution': [
            '机构维度', '机构层级', '机构级', '机构系列', '按机构',
            '发行机构', '机构维度导出', '按发行机构',
        ],
    }


def resolve_series_dimension(context: Optional[str]) -> str:
    """根据上下文语境自动判断当前导出需求是产品层级还是机构层级。

    优先级：
      1. 命中机构维度关键词 -> 'institution'
      2. 命中产品维度关键词 -> 'product'
      3. 均未命中 -> 默认 'product'（产品层级，符合默认同时导出一级/二级系列的约定）

    Returns:
        'product' 或 'institution'
    """
    if not context:
        return 'product'
    text = str(context)
    kw = _dimension_keyword_map()
    # 机构关键词优先（词更具体）
    for kw_text in kw['institution']:
        if kw_text in text:
            return 'institution'
    for kw_text in kw['product']:
        if kw_text in text:
            return 'product'
    return 'product'


# ============================================================
# SQL 辅助
# ============================================================

def _scalar_to_sql(value) -> str:
    """将标量转为 SQL 字面量：字符串加引号，数值原样。"""
    if isinstance(value, bool):
        return '1' if value else '0'
    if isinstance(value, int):
        return str(value)
    return f"'{str(value).replace(chr(39), chr(39) + chr(39))}'"


def _in_clause(values, placeholder: str = 'IN') -> Optional[str]:
    """构造 SQL IN 子句（不含括号外），空列表返回 None。"""
    vals = list(values)
    if not vals:
        return None
    # 去重并保持稳定顺序
    seen = set()
    uniq = []
    for v in vals:
        if v is None:
            continue
        key = str(v)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(v)
    if not uniq:
        return None
    inner = ','.join(_scalar_to_sql(v) for v in uniq)
    return f'{placeholder} ({inner})'


# ============================================================
# 底层查询：产品层级
# ============================================================

def query_product_series_rows(db, product_ids: List[str]) -> List[Dict]:
    """查询 lh_dc_wealth_product_series 中产品维度的系列关联。

    通过 product_id 关联主产品，返回含 product_id / series_id / sub_series_id 的行。
    仅保留 valid = 1 的有效记录。
    """
    if db is None or not product_ids:
        return []
    in_clause = _in_clause(product_ids)
    if in_clause is None:
        return []
    sql = (
        f"SELECT product_id, series_id, sub_series_id "
        f"FROM {PRODUCT_SERIES_TABLE} "
        f"WHERE valid = 1 AND product_id {in_clause}"
    )
    rows = db.read_data(sql)
    return rows or []


def query_series_name_map(db, series_ids: List[str]) -> Dict[str, str]:
    """查询 lh_dc_wealth_series 表，返回 {series_id: series_name} 映射。

    用于一级系列：series_id -> series_name（列名「一级系列」）。
    """
    if db is None or not series_ids:
        return {}
    in_clause = _in_clause(series_ids)
    if in_clause is None:
        return {}
    sql = (
        f"SELECT series_id, series_name "
        f"FROM {SERIES_TABLE} "
        f"WHERE valid = 1 AND series_id {in_clause}"
    )
    rows = db.read_data(sql) or []
    mapping = {}
    for row in rows:
        sid = row.get('series_id') or row.get('id')
        name = row.get('series_name')
        if sid is not None:
            mapping[str(sid)] = name
    return mapping


def query_sub_series_name_map(db, sub_series_ids: List[str]) -> Dict[str, str]:
    """查询 lh_dc_wealth_sub_series 表，返回 {sub_series_id: sub_series_name} 映射。

    用于二级系列：sub_series_id -> sub_series_name（列名「二级系列」）。
    依据外键：lh_dc_wealth_product_series.sub_series_id -> lh_dc_wealth_sub_series.sub_series_id。
    """
    if db is None or not sub_series_ids:
        return {}
    in_clause = _in_clause(sub_series_ids)
    if in_clause is None:
        return {}
    sql = (
        f"SELECT sub_series_id, sub_series_name "
        f"FROM {SUB_SERIES_TABLE} "
        f"WHERE valid = 1 AND sub_series_id {in_clause}"
    )
    rows = db.read_data(sql) or []
    mapping = {}
    for row in rows:
        sid = row.get('sub_series_id')
        name = row.get('sub_series_name')
        if sid is not None:
            mapping[str(sid)] = name
    return mapping


# ============================================================
# 底层查询：机构层级
# ============================================================

def query_org_types(db, org_ids: List[int]) -> Dict[int, Optional[int]]:
    """查询 lh_dc_wealth_org 表，返回 {org_id: bank_classification} 映射。

    用于机构类型判断：仅对存在机构的记录返回映射，未命中返回空值。
    """
    if db is None or not org_ids:
        return {}
    in_clause = _in_clause(org_ids)
    if in_clause is None:
        return {}
    sql = (
        f"SELECT id, bank_classification "
        f"FROM {ORG_TABLE} "
        f"WHERE valid = 1 AND id {in_clause}"
    )
    rows = db.read_data(sql) or []
    mapping = {}
    for row in rows:
        oid = row.get('id')
        if oid is not None:
            mapping[int(oid)] = row.get('bank_classification')
    return mapping


def query_org_series_rows(db, org_ids: List[int]) -> List[Dict]:
    """查询 lh_dc_wealth_series 表，返回机构维度的一级系列行。

    返回含 org_id / series_id / series_name 的行，用于机构维度一级系列导出。
    """
    if db is None or not org_ids:
        return []
    in_clause = _in_clause(org_ids)
    if in_clause is None:
        return []
    sql = (
        f"SELECT org_id, series_id, series_name "
        f"FROM {SERIES_TABLE} "
        f"WHERE valid = 1 AND org_id {in_clause}"
    )
    rows = db.read_data(sql) or []
    return rows


def query_org_sub_series_rows(db, org_ids: List[int]) -> List[Dict]:
    """查询 lh_dc_wealth_sub_series 表，返回机构维度的二级系列行。

    返回含 org_id / series_id / series_name / sub_series_id / sub_series_name 的行，
    用于机构维度二级系列导出（仅理财公司有二级系列）。
    """
    if db is None or not org_ids:
        return []
    in_clause = _in_clause(org_ids)
    if in_clause is None:
        return []
    sql = (
        f"SELECT org_id, series_id, series_name, sub_series_id, sub_series_name "
        f"FROM {SUB_SERIES_TABLE} "
        f"WHERE valid = 1 AND org_id {in_clause}"
    )
    rows = db.read_data(sql) or []
    return rows


# ============================================================
# 产品层级：组装 / 富化
# ============================================================

def build_product_series_columns(
    product_rows: List[Dict],
    series_name_map: Dict[str, str],
    sub_series_name_map: Dict[str, str],
    include_level2: bool = True,
) -> Dict[str, Dict[str, Optional[str]]]:
    """构建产品维度 series_id/sub_series_id -> 「一级系列/二级系列」名称映射。

    用于按 product_id 批量给产品表格追加系列列。返回：
      {
        series_id: {'一级系列': str, '二级系列': str},
        ...
      }

    参数：
      series_name_map: {series_id: series_name}（来自 query_series_name_map）
      sub_series_name_map: {sub_series_id: sub_series_name}（来自 query_sub_series_name_map）
      include_level2: 是否导出二级系列（默认 True）
    """
    result: Dict[str, Dict[str, Optional[str]]] = {}
    for row in product_rows:
        series_id = row.get('series_id')
        sub_series_id = row.get('sub_series_id')
        if series_id is None:
            continue
        key = str(series_id)
        if key in result:
            continue
        entry = {LEVEL1_COLUMN: series_name_map.get(key)}
        if include_level2:
            entry[LEVEL2_COLUMN] = (
                sub_series_name_map.get(str(sub_series_id)) if sub_series_id is not None else None
            )
        result[key] = entry
    return result


def enrich_product_series(
    df,
    db,
    product_id_col: str = 'product_id',
    include_level2: bool = True,
    level1_col: str = LEVEL1_COLUMN,
    level2_col: str = LEVEL2_COLUMN,
):
    """在产品层级 DataFrame 上追加「一级系列」「二级系列」列。

    默认同时导出一级系列与二级系列（除非调用方将 include_level2 置为 False）。
    一级系列取值 lh_dc_wealth_series.series_name，二级系列取值 lh_dc_wealth_sub_series.sub_series_name。

    本函数会在 df 内联追加列并返回 df。
    **字段顺序规则**：系列列（「一级系列」「二级系列」）追加到已有字段**之后**，
    不插入到已有字段之间，从而保证基础信息等主题的默认字段顺序不被改变。
    """
    if pd is None:
        raise ImportError('enrich_product_series 需要 pandas')
    if df is None or product_id_col not in df.columns:
        df[level1_col] = None
        df[level2_col] = None
        return df

    product_ids = [str(v) for v in df[product_id_col].dropna().unique().tolist()]
    product_rows = query_product_series_rows(db, product_ids)
    series_ids = [str(r.get('series_id')) for r in product_rows if r.get('series_id') is not None]
    sub_series_ids = [
        str(r.get('sub_series_id')) for r in product_rows if r.get('sub_series_id') is not None
    ]
    series_name_map = query_series_name_map(db, series_ids)
    sub_series_name_map = query_sub_series_name_map(db, sub_series_ids) if include_level2 else {}

    # product_id -> (一级系列, 二级系列)
    pid_to_entry: Dict[str, Dict[str, Optional[str]]] = {}
    for row in product_rows:
        pid = row.get('product_id')
        if pid is None:
            continue
        series_id = row.get('series_id')
        sub_series_id = row.get('sub_series_id')
        entry = {level1_col: None, level2_col: None}
        if series_id is not None:
            entry[level1_col] = series_name_map.get(str(series_id))
        if include_level2 and sub_series_id is not None:
            entry[level2_col] = sub_series_name_map.get(str(sub_series_id))
        pid_to_entry[str(pid)] = entry

    df[level1_col] = df[product_id_col].map(
        lambda v: (pid_to_entry.get(str(v)) or {}).get(level1_col)
    )
    series_cols = [level1_col]
    if include_level2:
        df[level2_col] = df[product_id_col].map(
            lambda v: (pid_to_entry.get(str(v)) or {}).get(level2_col)
        )
        series_cols.append(level2_col)

    # 系列列追加到已有字段之后，保持原字段顺序不被插入破坏。
    # 规则：系列主题的「一级系列」「二级系列」必须置于基础信息等已有字段之后，
    #       不得插入到字段之间（避免改变基础信息默认字段顺序）。
    cols = list(df.columns)
    for col in series_cols:
        if col in cols:
            cols.remove(col)
    cols.extend(series_cols)
    df = df[cols]
    return df


# ============================================================
# 机构层级：组装 / 富化
# ============================================================

def build_institution_series_frame(
    db,
    org_ids: List[int],
    include_level2: bool = True,
):
    """构建机构维度的系列枚举表（用于导出机构维度下涉及的系列内容）。

    返回 DataFrame，列为：「机构ID」、「一级系列」，以及（仅理财公司且 include_level2 时）「二级系列」。
    业务规则：目前仅理财公司设置了一级系列与二级系列，银行仅设置一级系列；
      因此二级系列仅对 bank_classification 1-5 的理财公司补充。

    一机构可对应多条一级系列，故结果为「机构 × 系列」的一对多枚举行。
    """
    if pd is None:
        raise ImportError('build_institution_series_frame 需要 pandas')
    org_ids = [int(oid) for oid in org_ids if oid is not None]
    if not org_ids:
        return pd.DataFrame(columns=['机构ID', LEVEL1_COLUMN, LEVEL2_COLUMN])

    org_types = query_org_types(db, org_ids)
    series_rows = query_org_series_rows(db, org_ids)
    sub_series_rows = query_org_sub_series_rows(db, org_ids) if include_level2 else []

    # 机构ID -> 是否理财公司
    org_is_wm = {oid: is_wealth_management_company(org_types.get(oid)) for oid in org_ids}

    # 一级系列：org_id -> [(series_name, series_id)]
    org_series: Dict[int, List[Tuple[str, str]]] = {}
    for row in series_rows:
        oid = row.get('org_id')
        if oid is None:
            continue
        org_series.setdefault(int(oid), []).append(
            (row.get('series_name'), row.get('series_id'))
        )

    # 二级系列：按 (org_id, series_id) 精细匹配，避免将一个机构的全部二级系列
    #   错误地合并到其名下所有一级系列。银行机构无二级系列，直接跳过。
    org_sub_series: Dict[Tuple[int, str], List[str]] = {}
    for row in sub_series_rows:
        oid = row.get('org_id')
        if oid is None:
            continue
        oid = int(oid)
        if not org_is_wm.get(oid, False):
            continue  # 银行机构无二级系列
        series_id = row.get('series_id')
        sub_name = row.get('sub_series_name')
        if series_id is None or not sub_name:
            continue
        org_sub_series.setdefault((oid, str(series_id)), []).append(sub_name)

    records = []
    for oid in org_ids:
        for series_name, series_id in org_series.get(oid, [('', None)]):
            rec = {'机构ID': oid, LEVEL1_COLUMN: series_name}
            if include_level2:
                subs = org_sub_series.get((oid, str(series_id)), [])
                rec[LEVEL2_COLUMN] = '、'.join(subs) if subs else ''
            records.append(rec)
    return pd.DataFrame(records, columns=['机构ID', LEVEL1_COLUMN] + ([LEVEL2_COLUMN] if include_level2 else []))


def enrich_institution_series(
    df,
    db,
    org_id_col: str = 'org_id',
    include_level2: bool = True,
    level1_col: str = LEVEL1_COLUMN,
    level2_col: str = LEVEL2_COLUMN,
):
    """在机构层级 DataFrame 上追加「一级系列」「二级系列」列。

    当同一机构存在多条系列时，以「、」连接后填入该机构单元格（聚合为一格）。
    二级系列仅对理财公司（bank_classification 1-5）补充，银行机构二级系列留空。
    **字段顺序规则**：系列列（「一级系列」「二级系列」）追加到已有字段**之后**，
    不插入到已有字段之间，从而保证机构/基础字段顺序不被改变。
    """
    if pd is None:
        raise ImportError('enrich_institution_series 需要 pandas')
    if df is None or org_id_col not in df.columns:
        df[level1_col] = None
        df[level2_col] = None
        return df

    org_ids = [int(v) for v in df[org_id_col].dropna().unique().tolist() if v is not None]
    org_types = query_org_types(db, org_ids)
    series_rows = query_org_series_rows(db, org_ids)
    sub_series_rows = query_org_sub_series_rows(db, org_ids) if include_level2 else []

    org_series: Dict[int, List[str]] = {}
    for row in series_rows:
        oid = row.get('org_id')
        if oid is None:
            continue
        name = row.get('series_name')
        if name:
            org_series.setdefault(int(oid), []).append(name)

    org_sub_series: Dict[int, List[str]] = {}
    for row in sub_series_rows:
        oid = row.get('org_id')
        if oid is None:
            continue
        oid = int(oid)
        if not is_wealth_management_company(org_types.get(oid)):
            continue
        name = row.get('sub_series_name')
        if name:
            org_sub_series.setdefault(oid, []).append(name)

    df[level1_col] = df[org_id_col].map(
        lambda v: '、'.join(org_series.get(int(v), [])) or None if v is not None else None
    )
    series_cols = [level1_col]
    if include_level2:
        df[level2_col] = df[org_id_col].map(
            lambda v: '、'.join(org_sub_series.get(int(v), [])) or None if v is not None else None
        )
        series_cols.append(level2_col)

    # 系列列追加到已有字段之后，保持原字段顺序不被插入破坏。
    # 规则：系列主题的「一级系列」「二级系列」必须置于机构/基础字段之后。
    cols = list(df.columns)
    for col in series_cols:
        if col in cols:
            cols.remove(col)
    cols.extend(series_cols)
    df = df[cols]
    return df
