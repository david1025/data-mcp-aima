#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
product_selection_utils - 产品选择（子产品锚定）通用工具

版本: v1.1.0
创建日期: 2026-09-09
最后更新: 2026-09-28

职责：
  封装「产品选择」专题的核心逻辑——将外部给定的产品定位字段锚定为数据库中的子产品
  sub_id。外部定位字段常见组合为「登记编码（产品代码）」+「销售代码（发行机构/代销机构销售代码）」，
  例如：
    - 理财产品发行代码（银登编码）  → 登记编码 product_code
    - 行内产品编号                  → 代销机构销售代码 sale_org_sale_code
  锚定结果用于后续各业务主题按 sub_id 取数（如净值、收益率>0概率统计等）。

设计要点：
  1. 两段式匹配：
     - 首选：**代销机构信息表 lh_dc_wealth_affiliate_agencies**（JOIN 子产品表补齐登记编码/发行机构销售代码；
       禁用 app_product_data，与指定产品导出一致）；
     - 兜底：子产品表 lh_dc_wealth_sub_product 按（product_code + sale_code 前缀）匹配（唯一确定份额）。
  2. 主标识/初始份额优先：前缀回退时按 main_flag（主份额）、is_initial（初始份额）降序、销售代码长度降序
     排序后取首条，与成立情况/规模统计的「代表性子产品」口径一致。
  3. 纯查询封装：与数据库连接对象注入解耦，便于单元测试与复用。

接口速览：
  anchor_sub_ids(pairs, sale_org_id, db, chunk_size=200) -> （records, unmapped）
  build_sale_code_from_pairs(...)   # 兼容入口：生成锚定所需 (code, sale_code) 结构
"""

from typing import Any, Dict, List, Optional, Tuple

import importlib.util
import os
import sys

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_THIS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

__version__ = '1.1.0'

# 代销机构信息表名（代销关系唯一权威源；禁用 lh_dc_wealth_app_product_data）
AFFILIATE_TABLE = 'lh_dc_wealth_affiliate_agencies'
# 子产品表名
SUB_PRODUCT_TABLE = 'lh_dc_wealth_sub_product'


# ============================================================
# 通用查询（注入数据库连接，兼容 cursor / query_all 两种接口）
# ============================================================

def _in_list(values) -> str:
    """构造 SQL IN 列表（单引号转义，防止引号破坏）。"""
    return ",".join("'%s'" % str(v).replace("'", "''") for v in values)


def _fetch_rows(db, sql: str) -> List[Dict[str, Any]]:
    """执行 SQL 并返回行列表（dict 风格）。

    兼容两种连接对象约定：
      - 具有 cursor 属性（mydb_module.CMyDb）：connect_db + cursor.execute + fetchall；
      - 具有 query_all 方法：直接调用 query_all。
    """
    if db is None:
        return []
    try:
        if hasattr(db, 'cursor'):
            db.connect_db()
            db.cursor.execute(sql)
            return db.cursor.fetchall() or []
        if hasattr(db, 'query_all'):
            return db.query_all(sql) or []
    except Exception:
        return []
    return []


def _query_affiliate_map(db, sale_org_id, product_codes) -> Dict[Tuple[str, str], Tuple[str, str]]:
    """查询代销机构信息表（JOIN 子产品表），构建 (product_code, sale_org_sale_code)
    -> (sub_id, issue_org_sale_code) 映射。"""
    aff_map: Dict[Tuple[str, str], Tuple[str, str]] = {}
    if not product_codes:
        return aff_map
    for chunk in [product_codes[i:i + 200] for i in range(0, len(product_codes), 200)]:
        rows = _fetch_rows(db,
                           "SELECT s.product_code AS product_code, a.sale_code AS sale_org_sale_code, "
                           "a.sub_id AS sub_id, s.sale_code AS issue_org_sale_code "
                           "FROM %s a JOIN %s s ON a.sub_id=s.sub_id "
                           "WHERE a.org_id=%s AND a.valid=1 AND s.product_code IN (%s)"
                           % (AFFILIATE_TABLE, SUB_PRODUCT_TABLE, sale_org_id, _in_list(chunk)))
        for r in rows:
            key = (str(r['product_code']), str(r['sale_org_sale_code']))
            aff_map[key] = (r['sub_id'], r.get('issue_org_sale_code'))
    return aff_map


def _query_sub_candidates(db, product_code) -> List[Dict[str, Any]]:
    """查询子产品表某登记编码下的全部子产品候选（用于前缀回退）。"""
    rows = _fetch_rows(db,
                       "SELECT sub_id, sale_code, main_flag, is_initial "
                       "FROM %s WHERE product_code=%s" % (SUB_PRODUCT_TABLE, product_code))
    return rows or []


# ============================================================
# 子产品锚定主入口
# ============================================================

def _match_fallback(db, code, inner) -> Optional[str]:
    """前缀回退：未在代销机构信息表命中时，按 product_code + 子产品 sale_code 前缀匹配（唯一确定份额）。

    排序优先级（兼顾代表性子产品口径）：
      1) main_flag=1（主份额）优先；
      2) is_initial=1（初始份额）优先；
      3) sale_code 更长者优先（更具体）。
    """
    cand = _query_sub_candidates(db, code)
    cand = [s for s in cand if s.get('sale_code') and (
        str(inner).startswith(str(s['sale_code'])) or str(s['sale_code']).startswith(str(inner)))]
    if not cand:
        return None
    cand = sorted(cand, key=lambda s: (
        s['main_flag'] in (1, '1'),
        s['is_initial'] in (1, '1'),
        len(str(s['sale_code'])),
    ), reverse=True)
    return cand[0]['sub_id']


def anchor_sub_ids(pairs: List[Dict[str, Any]], sale_org_id, db,
                   code_field: str = 'code', inner_field: str = 'inner') -> Tuple[List[Dict[str, Any]], List[Tuple[str, str, str]]]:
    """将产品定位字段锚定为子产品 sub_id。

    参数:
      pairs: 每项含 code_field（登记编码）与 inner_field（销售代码）的字典列表，如
             [{'code': 'Z700...', 'inner': 'XL0001', ...}, ...]
      sale_org_id: 代销机构 org_id（如建设银行 2）
      db: 数据库连接
      code_field: 登记编码字段名（默认 'code'）
      inner_field: 销售代码字段名（默认 'inner'）
      chunk_size: 不用于此处（映射查询内部按 200 分批）

    返回:
      (records, unmapped):
        - records: 每项含 {code, inner, sub_id, map_src, issue_sale_code} 的锚定成功记录；
        - unmapped: [(code, inner, ...)] 未锚定列表。
    """
    if not pairs:
        return [], []
    # 预处理：仅保留两列非空
    valid = [p for p in pairs if p.get(code_field) is not None and p.get(inner_field) is not None]
    codes = sorted(set(str(p[code_field]) for p in valid))
    aff_map = _query_affiliate_map(db, sale_org_id, codes)

    records: List[Dict[str, Any]] = []
    unmapped: List[Tuple[str, str, str]] = []
    for p in valid:
        code = p[code_field]
        inner = p[inner_field]
        key = (str(code), str(inner))
        m = aff_map.get(key)
        if m:
            sid, issue_sale = m
            records.append({'code': code, 'inner': inner, 'sub_id': sid,
                            'map_src': 'affiliate_agencies', 'issue_sale_code': issue_sale})
        else:
            sid2 = _match_fallback(db, str(code), str(inner))
            if sid2:
                records.append({'code': code, 'inner': inner, 'sub_id': sid2,
                                'map_src': '子产品销售代码回退', 'issue_sale_code': None})
            else:
                unmapped.append((str(code), str(inner), str(p.get('pname', ''))))
    return records, unmapped


def collect_sub_ids(records: List[Dict[str, Any]]) -> List[str]:
    """从锚定记录中提取去重排序后的子产品ID列表。"""
    sub_ids = sorted({r['sub_id'] for r in records if r.get('sub_id')})
    return sub_ids
