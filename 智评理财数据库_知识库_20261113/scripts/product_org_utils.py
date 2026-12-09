# -*- coding: utf-8 -*-
"""
product_org_utils - 「产品机构」业务主题共享模块（v1.1.0）

主题定位：把同一产品的三类机构信息整合到一张表——
  1) 发行机构：沿用「基础信息」主题成熟口径，取子产品 `org_id → lh_dc_wealth_org`，
     输出「发行机构类型」「发行机构」，确保与基础信息主题完全一致；
  2) 代销机构：沿用「申赎情况」主题成熟口径，取
     `lh_dc_wealth_affiliate_agencies`（valid=1）`org_id → lh_dc_wealth_org`，
     输出代销机构ID/名称/销售代码/委托起止日期；
  3) 托管机构：取 `lh_dc_wealth_product_org_relation` 中
     `org_role=12（托管机构） AND rel_type=1（母产品关系） AND valid=1`，
     按 `org_id → lh_dc_wealth_org` 匹配机构名称。

v1.1.0 新增：
  - `fetch_product_org_base()` 按「关系口径」过滤产品范围：
    发行=`s.org_id`、代销=`affiliate_agencies`、托管=`product_org_relation org_role=12`；
  - 发行关系支持"历史发行"（含已到期）与"理财子公司"范围；
  - 保留 `fetch_basic_info()` 以兼容旧调用。

设计约束：
  - 本模块只做「查询 + 归并 + 维度整理」，不直接保存 Excel；
  - 发行机构块必须复用基础信息主题的字段来源与字典翻译；
  - 代销机构块必须与「申赎情况」主题使用同一张表、同一 valid 口径、
    同一「、」归并风格；
  - 托管机构块严格只取 org_role=12、rel_type=1、valid=1。

版本：v1.1.0（2026-11-02 新增关系口径）
"""

from __future__ import annotations

import datetime as _dt
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import pandas as pd

from product_org_scope_utils import (
    REL_ISSUE, REL_SALE, REL_CUSTODY,
)

__version__ = '1.1.0'

# ============================================================
# 数据源与字典常量（运行时权威）
# ============================================================
ORG_TABLE = 'lh_dc_wealth_org'
SUB_PRODUCT_TABLE = 'lh_dc_wealth_sub_product'
PRODUCT_TABLE = 'lh_dc_wealth_product'
AFFILIATE_TABLE = 'lh_dc_wealth_affiliate_agencies'
ORG_RELATION_TABLE = 'lh_dc_wealth_product_org_relation'

ORG_ROLE_CUSTODIAN = 12      # 字典 org_role：12=托管机构
REL_TYPE_PRODUCT = 1         # 1=母产品与机构关系
QUERY_BATCH_SIZE = 5000

# ============================================================
# 维度与展示方式
# ============================================================
DIM_SUB = 'sub'
DIM_PRODUCT = 'product'

DISPLAY_MERGE = 'merge'      # 同一产品一个单元格，多个机构用「、」分隔（推荐）
DISPLAY_DETAIL = 'detail'    # 按代销机构逐行展开（托管机构仍合并）

# ============================================================
# 字段定义（导出列顺序的唯一权威）
# ============================================================
ISSUER_FIELDS = ['发行机构类型', '发行机构']
DISTRIBUTOR_FIELDS = ['代销机构ID', '代销机构', '销售代码', '委托起始日期', '委托结束日期']
CUSTODIAN_FIELDS = ['托管机构ID', '托管机构']

SUB_DIMENSION_FIELDS = [
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
] + ISSUER_FIELDS + DISTRIBUTOR_FIELDS + CUSTODIAN_FIELDS

PRODUCT_DIMENSION_FIELDS = [
    '产品ID', '登记编码', '母产品名称',
] + ISSUER_FIELDS + DISTRIBUTOR_FIELDS + CUSTODIAN_FIELDS


def fields_for_dimension(dimension: str) -> List[str]:
    """返回指定产品维度的导出字段顺序。"""
    return list(PRODUCT_DIMENSION_FIELDS if dimension == DIM_PRODUCT else SUB_DIMENSION_FIELDS)


def normalize_dimension(value: str, default: str = DIM_SUB) -> str:
    """把用户确认值归一为 'sub' / 'product'。"""
    text = str(value or '').strip()
    if not text:
        return default
    if '母产品' in text or text.lower() in ('product', 'mother'):
        return DIM_PRODUCT
    if '子产品' in text or '子份额' in text or text.lower() in ('sub', 'share'):
        return DIM_SUB
    return default


def normalize_display_mode(value: str, default: str = DISPLAY_MERGE) -> str:
    """把用户确认值归一为 'merge' / 'detail'。

    推荐值为合并单元格；用户明确选择「逐行/展开/明细」时才切换为明细模式。
    """
    text = str(value or '').strip()
    if not text:
        return default
    if text.lower() == DISPLAY_DETAIL:
        return DISPLAY_DETAIL
    if text.lower() == DISPLAY_MERGE:
        return DISPLAY_MERGE
    if any(k in text for k in ('逐行', '展开', '明细', '一户一行')):
        return DISPLAY_DETAIL
    if any(k in text for k in ('合并', '同一单元格', '顿号')):
        return DISPLAY_MERGE
    return default


# ============================================================
# 通用小工具
# ============================================================
def _as_text(value) -> str:
    """空值统一转为空字符串，其余转字符串。"""
    if value is None:
        return ''
    try:
        if pd.isna(value):
            return ''
    except (TypeError, ValueError):
        pass
    return str(value)


def _fmt_date(value) -> str:
    """日期统一为 YYYY-MM-DD；空值返回空字符串。"""
    if value is None:
        return ''
    if isinstance(value, _dt.datetime):
        return value.date().isoformat()
    if isinstance(value, _dt.date):
        return value.isoformat()
    text = _as_text(value)
    return text


def _chunks(values: Sequence[str], size: int = QUERY_BATCH_SIZE):
    for i in range(0, len(values), size):
        yield values[i:i + size]


def _org_sort_key(org_id) -> Tuple[int, int, str]:
    """机构ID排序：数字优先按数值升序，非数字按字符串升序排后。"""
    try:
        return (0, int(org_id), '')
    except (TypeError, ValueError):
        return (1, 0, _as_text(org_id))


def sort_unique_tuples(rows: Iterable[Tuple]) -> List[Tuple[str, ...]]:
    """机构元组去重 + 稳定排序。

    排序口径：机构ID升序 → 其余字段（销售代码/起止日期）升序；
    同一元组只保留一条。所有值统一转字符串，空值转空字符串。
    """
    normalized = [tuple(_as_text(v) for v in row) for row in rows]
    seen = set()
    unique = []
    for row in normalized:
        if row in seen:
            continue
        seen.add(row)
        unique.append(row)
    unique.sort(key=lambda r: (_org_sort_key(r[0]) if r else (1, 0, ''), r[1:]))
    return unique


def merge_tuples(rows: Sequence[Tuple], width: int) -> List[str]:
    """把多条机构记录按列合并为「、」连接的单值。

    关键点：按元组**位置**对齐，而不是各列独立去重，避免
    「代销机构ID 有 2 个、代销机构名称只有 1 个」这类错位。
    缺失字段用空字符串占位，保证各列「、」分段数量一致。
    """
    ordered = sort_unique_tuples(rows)
    if not ordered:
        return [''] * width
    merged = []
    for i in range(width):
        merged.append('、'.join(row[i] if i < len(row) else '' for row in ordered))
    return merged


# ============================================================
# 查询：发行机构块（复用基础信息主题权威口径）
# ============================================================
def fetch_basic_info(
    db,
    org_ids: Sequence[int],
    target_date: str,
    survival_type: str = 'point',
    date_range: Optional[Tuple[str, str]] = None,
    target_sub_ids: Optional[Sequence[str]] = None,
    logger=None,
) -> pd.DataFrame:
    """查询产品基础信息（含发行机构类型/发行机构）。

    复用 `query_engine.mysql_query_basic_info`，并关闭其默认去重，
    由本模块按主题维度统一去重，确保发行机构块与「基础信息」主题一致。
    """
    from query_engine import mysql_query_basic_info
    from basic_info_fields import DEFAULT_BASIC_FIELDS_ORDER

    return mysql_query_basic_info(
        db=db,
        target_org_ids=list(org_ids),
        target_date=target_date,
        fields_cn=list(DEFAULT_BASIC_FIELDS_ORDER),
        logger=logger,
        survival_type=survival_type,
        date_range=date_range,
        product_dimension=DIM_SUB,
        target_sub_ids=list(target_sub_ids) if target_sub_ids else None,
        enable_dedupe=False,
        include_new_share_flag=False,
        new_issue_date_field='first_raising_start_date',
    )


def _empty_base_dataframe() -> pd.DataFrame:
    return pd.DataFrame(columns=[
        '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
        '母产品名称', '子产品名称', '发行机构类型', '发行机构',
        '子产品主标识', '是否初始份额',
    ])


def _load_bank_classification_map(db) -> Dict[str, str]:
    rows = db.read_data(
        "SELECT dict_value, dict_label FROM lh_dc_wealth_constant_dict "
        "WHERE dict_type='bank_classification' AND valid=1"
    ) or []
    return {str(r.get('dict_value')): r.get('dict_label') or '' for r in rows}


def _build_scope_where(scope: Dict[str, object], target_date: str,
                       survival_type: str = 'point',
                       date_range: Optional[Tuple[str, str]] = None) -> Optional[str]:
    """构建角色过滤 WHERE。

    发行分支可使用"历史"条件（含已到期）；代销/托管分支始终按当前存续。
    通用存续模式（point/point_today/range/no_date_founded/no_date_established/no_filter）
    会同步作用于关系范围，避免"关系口径"与"存续模式"互相矛盾。
    """
    roles = scope.get('roles') or set()

    if survival_type == 'no_filter':
        current_cond = '1 = 1'
        history_cond = '1 = 1'
    else:
        start_date = target_date
        end_date = target_date
        if survival_type == 'range' and date_range:
            start_date, end_date = date_range[0], date_range[1]

        if survival_type == 'no_date_founded':
            current_cond = "(s.actual_raising_statement IS NULL OR s.actual_raising_statement <> 5)"
        elif survival_type == 'no_date_established':
            current_cond = (
                f"(s.actual_start_date <= '{end_date}' "
                f"AND (s.actual_raising_statement IS NULL OR s.actual_raising_statement <> 5))"
            )
        else:
            current_cond = (
                f"(s.actual_start_date <= '{end_date}' "
                f"AND (s.actual_end_date IS NULL OR s.actual_end_date > '{start_date}') "
                f"AND (s.actual_raising_statement IS NULL OR s.actual_raising_statement <> 5))"
            )
        history_cond = (
            f"(s.actual_start_date <= '{end_date}' "
            f"AND (s.actual_raising_statement IS NULL OR s.actual_raising_statement <> 5))"
        )

    branches: List[str] = []

    issue_ids = [int(i) for i in (scope.get('issue_org_ids') or []) if i is not None]
    if REL_ISSUE in roles and issue_ids:
        cond = history_cond if scope.get('issue_history') else current_cond
        id_str = ','.join(str(i) for i in issue_ids)
        branches.append(f"({cond} AND s.org_id IN ({id_str}))")

    sale_ids = [int(i) for i in (scope.get('sale_org_ids') or []) if i is not None]
    if REL_SALE in roles and sale_ids:
        id_str = ','.join(str(i) for i in sale_ids)
        branches.append(
            f"({current_cond} AND EXISTS ("
            f"SELECT 1 FROM {AFFILIATE_TABLE} a "
            f"WHERE a.sub_id = s.sub_id AND a.valid = 1 AND a.org_id IN ({id_str})"
            f"))"
        )

    custody_ids = [int(i) for i in (scope.get('custody_org_ids') or []) if i is not None]
    if REL_CUSTODY in roles and custody_ids:
        id_str = ','.join(str(i) for i in custody_ids)
        branches.append(
            f"({current_cond} AND EXISTS ("
            f"SELECT 1 FROM {ORG_RELATION_TABLE} r "
            f"WHERE r.product_id = s.product_id "
            f"AND r.org_role = {ORG_ROLE_CUSTODIAN} AND r.rel_type = {REL_TYPE_PRODUCT} "
            f"AND r.valid = 1 AND r.org_id IN ({id_str})"
            f"))"
        )

    if not branches:
        return None
    return '(' + ' OR '.join(branches) + ')'


def fetch_product_org_base(
    db,
    scope: Dict[str, object],
    target_date: str,
    target_sub_ids: Optional[Sequence[str]] = None,
    survival_type: str = 'point',
    date_range: Optional[Tuple[str, str]] = None,
    logger=None,
) -> pd.DataFrame:
    """按「关系口径 + 发行主体口径」查询产品机构底稿。

    与基础信息主题使用相同的发行机构字段来源（sub_product.org_id → org），
    但产品范围不再只按发行机构圈定，而是支持：
      - 发行：s.org_id IN (银行/理财子)；
      - 代销：EXISTS affiliate_agencies（org_id=银行，valid=1）；
      - 托管：EXISTS product_org_relation（org_role=12、rel_type=1、valid=1，org_id=银行）。
    发行分支可选"历史"口径（含已到期，但排除募集失败）。
    """
    scope_where = _build_scope_where(scope, target_date, survival_type, date_range)
    if not scope_where:
        if target_sub_ids:
            # 指定产品清单场景：允许只按 sub_id 白名单取数（不再要求角色机构范围）
            scope_where = '1 = 1'
        else:
            if logger:
                logger.warn('[产品机构] 关系范围内没有可用机构，返回空结果')
            return _empty_base_dataframe()

    base_where = (
        "s.valid = 1 "
        "AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)"
    )
    id_chunks: List[Optional[List[str]]] = [None]
    if target_sub_ids:
        ids = [str(s) for s in target_sub_ids if _as_text(s)]
        id_chunks = [list(c) for c in _chunks(ids)] or [[]]

    frames: List[pd.DataFrame] = []
    for chunk in id_chunks:
        where = f"{base_where} AND {scope_where}"
        params = None
        if chunk is not None:
            if not chunk:
                return _empty_base_dataframe()
            placeholders = ','.join(['%s'] * len(chunk))
            where += f" AND s.sub_id IN ({placeholders})"
            params = tuple(chunk)

        sql = f"""
            SELECT s.sub_id AS `子产品ID`,
                   s.product_id AS `产品ID`,
                   s.product_code AS `登记编码`,
                   s.sale_code AS `发行机构销售代码`,
                   s.sub_product_name AS `子产品名称`,
                   p.product_name AS `母产品名称`,
                   o.org_abbreviation AS `发行机构`,
                   o.bank_classification AS `__bank_classification__`,
                   s.main_flag AS `子产品主标识`,
                   s.is_initial AS `是否初始份额`
            FROM {SUB_PRODUCT_TABLE} s
            JOIN {PRODUCT_TABLE} p ON s.product_id = p.product_id AND p.valid = 1
            LEFT JOIN {ORG_TABLE} o ON s.org_id = o.id AND o.valid = 1
            WHERE {where}
            ORDER BY s.product_code, s.sale_code, s.main_flag DESC,
                     s.is_initial DESC, s.sub_id
        """
        rows = db.read_data(sql, params) or []
        if rows:
            frames.append(pd.DataFrame(rows))

    if not frames:
        return _empty_base_dataframe()

    df = pd.concat(frames, ignore_index=True)
    dict_map = _load_bank_classification_map(db)
    df['发行机构类型'] = df['__bank_classification__'].map(
        lambda v: dict_map.get(str(v), '' if v is None else str(v))
    )
    df['发行机构'] = df['发行机构'].map(_as_text)
    df['子产品名称'] = df['子产品名称'].map(_as_text)
    df = df.drop(columns=['__bank_classification__'], errors='ignore')
    if logger:
        logger.info(f'[产品机构] 关系范围底稿：{len(df)} 行（按角色过滤后）')
    return df


def dedupe_by_dimension(df: pd.DataFrame, dimension: str, logger=None) -> pd.DataFrame:
    """按主题维度取代表性子产品（统一复用共享去重函数）。

    - 子产品维度：登记编码 + 发行机构销售代码，main_flag DESC / is_initial DESC 取首条；
    - 母产品维度：登记编码，main_flag DESC / is_initial DESC 取首条（规范 47）。
    """
    from data_extraction_utils import dedupe_sub_product_by_main_flag

    return dedupe_sub_product_by_main_flag(
        df,
        logger=logger,
        task_category='产品机构',
        product_dimension=dimension,
    )


# ============================================================
# 查询：代销机构块（与「申赎情况」主题同源）
# ============================================================
def query_distributor_rows(db, sub_ids: Sequence[str], logger=None) -> Dict[str, List[Tuple]]:
    """按 sub_id 查询代销机构记录。

    数据源：lh_dc_wealth_affiliate_agencies（valid=1）
            LEFT JOIN lh_dc_wealth_org（按 org_id 匹配）。
    返回：{sub_id: [(org_id, 机构简称, 销售代码, 委托起始日期, 委托结束日期), ...]}
    说明：代销起止日期为空 = 无边界 = 长期有效（规范 40.3），此处保留空值。
    """
    ids = [str(s) for s in (sub_ids or []) if _as_text(s)]
    out: Dict[str, List[Tuple]] = {}
    if not ids:
        return out

    for chunk in _chunks(ids):
        placeholders = ','.join(['%s'] * len(chunk))
        sql = f"""
            SELECT a.sub_id, a.org_id, o.org_abbreviation,
                   a.sale_code, a.consignment_start_date, a.consignment_end_date
            FROM {AFFILIATE_TABLE} a
            LEFT JOIN {ORG_TABLE} o ON a.org_id = o.id
            WHERE a.valid = 1
              AND a.sub_id IN ({placeholders})
            ORDER BY a.sub_id, a.org_id, a.sale_code,
                     a.consignment_start_date, a.consignment_end_date
        """
        rows = db.read_data(sql, tuple(chunk)) or []
        for row in rows:
            sub_id = _as_text(row.get('sub_id'))
            org_id = row.get('org_id')
            if not sub_id or org_id is None:
                continue
            out.setdefault(sub_id, []).append((
                org_id,
                _as_text(row.get('org_abbreviation')),
                _as_text(row.get('sale_code')),
                _fmt_date(row.get('consignment_start_date')),
                _fmt_date(row.get('consignment_end_date')),
            ))
    if logger:
        logger.info(f'[产品机构] 代销机构查询完成：{len(out)} 个 sub_id 命中')
    return out


# ============================================================
# 查询：托管机构块（org_role=12）
# ============================================================
def query_custodian_rows(db, product_ids: Sequence[str], logger=None) -> Dict[str, List[Tuple]]:
    """按 product_id 查询托管机构记录。

    数据源：lh_dc_wealth_product_org_relation
            （org_role=12 托管机构、rel_type=1 母产品关系、valid=1）
            LEFT JOIN lh_dc_wealth_org（按 org_id 匹配）。
    返回：{product_id: [(org_id, 机构简称), ...]}
    """
    ids = [str(p) for p in (product_ids or []) if _as_text(p)]
    out: Dict[str, List[Tuple]] = {}
    if not ids:
        return out

    for chunk in _chunks(ids):
        placeholders = ','.join(['%s'] * len(chunk))
        sql = f"""
            SELECT r.product_id, r.org_id, o.org_abbreviation
            FROM {ORG_RELATION_TABLE} r
            LEFT JOIN {ORG_TABLE} o ON r.org_id = o.id
            WHERE r.org_role = {ORG_ROLE_CUSTODIAN}
              AND r.rel_type = {REL_TYPE_PRODUCT}
              AND r.valid = 1
              AND r.product_id IN ({placeholders})
            ORDER BY r.product_id, r.org_id
        """
        rows = db.read_data(sql, tuple(chunk)) or []
        for row in rows:
            product_id = _as_text(row.get('product_id'))
            org_id = row.get('org_id')
            if not product_id or org_id is None:
                continue
            out.setdefault(product_id, []).append((
                org_id,
                _as_text(row.get('org_abbreviation')),
            ))
    if logger:
        logger.info(f'[产品机构] 托管机构查询完成：{len(out)} 个 product_id 命中')
    return out


# ============================================================
# 归并：把子产品级代销记录汇总到主题维度
# ============================================================
def _row_key(row, dimension: str) -> Tuple[str, ...]:
    if dimension == DIM_PRODUCT:
        return (_as_text(row.get('登记编码')),)
    return (
        _as_text(row.get('登记编码')),
        _as_text(row.get('发行机构销售代码')),
    )


def aggregate_distributors(
    raw_df: pd.DataFrame,
    distributor_map: Dict[str, List[Tuple]],
    dimension: str,
) -> Dict[Tuple[str, ...], List[Tuple]]:
    """按主题维度汇总代销记录。

    关键口径：母产品维度要汇总该 product_code 下**所有** sub_id 的代销记录，
    不能只看代表性子产品，否则会漏掉只在副份额上架的代销渠道。
    """
    grouped: Dict[Tuple[str, ...], set] = {}
    if raw_df is None or raw_df.empty:
        return {}
    for _, row in raw_df.iterrows():
        key = _row_key(row, dimension)
        sub_id = _as_text(row.get('子产品ID'))
        if not sub_id:
            continue
        grouped.setdefault(key, set()).add(sub_id)

    out: Dict[Tuple[str, ...], List[Tuple]] = {}
    for key, sub_ids in grouped.items():
        records: List[Tuple] = []
        for sub_id in sorted(sub_ids):
            records.extend(distributor_map.get(sub_id, []))
        out[key] = sort_unique_tuples(records)
    return out


# ============================================================
# 构建导出 DataFrame
# ============================================================
def build_product_org_dataframe(
    df_basic: pd.DataFrame,
    raw_df: pd.DataFrame,
    distributor_map: Dict[str, List[Tuple]],
    custodian_map: Dict[str, List[Tuple]],
    dimension: str = DIM_SUB,
    display_mode: str = DISPLAY_MERGE,
    logger=None,
) -> pd.DataFrame:
    """构建「产品机构」主题导出 DataFrame。

    Args:
        df_basic: 基础信息原始结果（未去重，含发行机构块）
        raw_df: 同一次查询的原始明细（用于汇总全部 sub_id 的代销记录）
        distributor_map: {sub_id: 代销元组列表}
        custodian_map: {product_id: 托管元组列表}
        dimension: 'sub' 子产品维度 / 'product' 母产品维度
        display_mode: 'merge' 合并单元格 / 'detail' 按代销机构逐行展开
    """
    dimension = normalize_dimension(dimension)
    display_mode = normalize_display_mode(display_mode)
    columns = fields_for_dimension(dimension)
    if df_basic is None or df_basic.empty:
        return pd.DataFrame(columns=columns)

    base = dedupe_by_dimension(df_basic, dimension, logger=logger)
    if base is None or base.empty:
        return pd.DataFrame(columns=columns)

    dist_agg = aggregate_distributors(raw_df, distributor_map, dimension)

    records: List[Dict[str, str]] = []
    for _, row in base.iterrows():
        key = _row_key(row, dimension)
        product_id = _as_text(row.get('产品ID'))
        distributor_rows = dist_agg.get(key, [])
        custodian_rows = sort_unique_tuples(custodian_map.get(product_id, []))

        issue_values = [
            _as_text(row.get('发行机构类型')),
            _as_text(row.get('发行机构')),
        ]
        custodian_values = merge_tuples(custodian_rows, len(CUSTODIAN_FIELDS))

        base_rec: Dict[str, str] = {}
        if dimension == DIM_PRODUCT:
            base_rec.update({
                '产品ID': product_id,
                '登记编码': _as_text(row.get('登记编码')),
                '母产品名称': _as_text(row.get('母产品名称')),
            })
        else:
            base_rec.update({
                '产品ID': product_id,
                '子产品ID': _as_text(row.get('子产品ID')),
                '登记编码': _as_text(row.get('登记编码')),
                '发行机构销售代码': _as_text(row.get('发行机构销售代码')),
                '母产品名称': _as_text(row.get('母产品名称')),
                '子产品名称': _as_text(row.get('子产品名称')),
            })
        base_rec.update(dict(zip(ISSUER_FIELDS, issue_values)))

        if display_mode == DISPLAY_DETAIL and distributor_rows:
            for d_row in distributor_rows:
                rec = dict(base_rec)
                rec.update(dict(zip(DISTRIBUTOR_FIELDS, d_row)))
                rec.update(dict(zip(CUSTODIAN_FIELDS, custodian_values)))
                records.append(rec)
        else:
            distributor_values = merge_tuples(distributor_rows, len(DISTRIBUTOR_FIELDS))
            rec = dict(base_rec)
            rec.update(dict(zip(DISTRIBUTOR_FIELDS, distributor_values)))
            rec.update(dict(zip(CUSTODIAN_FIELDS, custodian_values)))
            records.append(rec)

    df = pd.DataFrame(records, columns=columns)

    # 规范排序：登记编码升序 → 发行机构销售代码升序（母产品维度无销售代码列）
    sort_cols = ['登记编码']
    if '发行机构销售代码' in df.columns:
        sort_cols.append('发行机构销售代码')
    if not df.empty:
        df = df.sort_values(by=sort_cols, ascending=True, kind='mergesort').reset_index(drop=True)
    return df


def collect_scope_ids(raw_df: pd.DataFrame) -> Tuple[List[str], List[str]]:
    """从原始基础信息结果提取去重后的 sub_id 与 product_id 列表。"""
    if raw_df is None or raw_df.empty:
        return [], []
    sub_ids = sorted({_as_text(v) for v in raw_df.get('子产品ID', []) if _as_text(v)})
    product_ids = sorted({_as_text(v) for v in raw_df.get('产品ID', []) if _as_text(v)})
    return sub_ids, product_ids
