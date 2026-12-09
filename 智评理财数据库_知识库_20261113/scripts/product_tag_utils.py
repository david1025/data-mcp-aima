#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
product_tag_utils - 产品标签导出共享工具模块

版本: v1.1.1
创建日期: 2026-09-22

功能：
  提供理财产品「产品标签」导出所需的共用逻辑，覆盖母产品维度与子产品维度两种标签：
  1. 母产品标签：来源 lh_dc_wealth_tag_product_code，tag_code 关联字典 dict_type='tag_code'。
  2. 子产品标签：来源 lh_dc_wealth_tag_sale_code，tag_code 关联字典 dict_type='tag_code_share'（份额标签）。
  3. 字典优先查询：先查 lh_dc_wealth_constant_dict 定位标签（模糊匹配），再回查标签表获取产品。
  4. 模糊匹配：别名表（近义词/口语化表述）+ 子串包含（长标签优先），解决"养老产品/养老金产品"等表述差异。
  5. 导出两列：结果统一区分「母产品标签」「子产品标签」，一产品多标签以「、」连接。
  6. 字段顺序：标签列追加到已有字段之后，不插入字段之间。

v1.1.0（2026-09-22）新增（支撑"标签筛选 + 按涉及维度回填列"）：
  - `match_scope_by_tag()`：按标签文字过滤产品范围（product_code / product_code+sale_code）；
  - `get_tag_task_spec()`：从 task 读取标签规格（筛选文本/维度/导出维度）；
  - `enrich_product_tags()` 新增 `include_product_tag` / `include_sale_tag`：按**本次涉及维度**选择性导出列；
  - `columns_for_dimensions()`、`find_codes_by_tag()` 增 `sale_pairs`。

v1.1.1（2026-09-22）：`enrich_product_tags()` 新增 `after_cols` —— 标签列**紧跟指定块之后**
  （如基本信息块），实现"产品标签字段紧接基本信息模块"的列位置口径。

字典取值实核（2026-09-22 连库）：
  - dict_type='tag_code'（产品标签，14 值）：混合估值法产品 / 摊余成本法产品 / 存款及存单产品 /
    目标盈产品 / 可质押产品 / 可定投产品 / FOF产品 / MOM产品 / ESG产品 / 乡村振兴产品 /
    慈善理财 / 测试产品 / 有色金属与军工主题 / 黄金+
  - dict_type='tag_code_share'（份额标签，8 值）：新客专属产品 / 个人养老金产品 / 养老产品 /
    测试产品 / 理财夜市产品 / 边疆专属 / 定投产品 / 无收益不收取管理费产品
  - 注意：两套字典 dict_value 有重叠（1-8 含义不同），必须按 dict_type 区分。

依赖：
  - scripts/mydb_module.py（CMyDb，read_data 返回 list[dict]）
  - 第三方 pandas（仅 enrich 函数使用，可缺省时自动降级）

使用：from product_tag_utils import ...
"""

__version__ = '1.1.1'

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
    'TAG_PRODUCT_TABLE',
    'TAG_SALE_TABLE',
    'DICT_TABLE',
    # 维度
    'DIM_PRODUCT',
    'DIM_SALE',
    'DIMENSION_LABELS',
    # 字典类型
    'PRODUCT_TAG_DICT_TYPE',
    'SALE_TAG_DICT_TYPE',
    # 导出列名
    'PRODUCT_TAG_COLUMN',
    'SALE_TAG_COLUMN',
    'TAG_COLUMNS',
    # 备注
    'TAG_REMARK',
    # 字典快照与别名
    'TAG_DICT_SNAPSHOT',
    'TAG_ALIAS_MAP',
    # 模糊匹配
    'normalize_tag_text',
    'resolve_tag_candidates',
    'resolve_tag_label',
    'list_tag_dict',
    # 底层查询
    'query_tag_dict_rows',
    'build_tag_label_map',
    'query_product_tag_rows',
    'query_sale_tag_rows',
    'build_product_tag_map',
    'build_sale_tag_map_by_product',
    'build_sale_tag_map_by_sale',
    # 反向筛选（标签 → 产品）
    'find_codes_by_tag',
    'match_scope_by_tag',
    'get_tag_task_spec',
    # 组装/富化
    'enrich_product_tags',
    'columns_for_dimensions',
    'get_tag_remark',
    'append_tag_remark_to_note',
]


# ---------- 表名 ----------
TAG_PRODUCT_TABLE = 'lh_dc_wealth_tag_product_code'
TAG_SALE_TABLE = 'lh_dc_wealth_tag_sale_code'
DICT_TABLE = 'lh_dc_wealth_constant_dict'

# ---------- 维度 ----------
DIM_PRODUCT = 'product'
DIM_SALE = 'sale'
DIMENSION_LABELS = {
    DIM_PRODUCT: '母产品标签',
    DIM_SALE: '子产品标签',
}

# ---------- 字典类型（两套字典 dict_value 有重叠，必须区分） ----------
PRODUCT_TAG_DICT_TYPE = 'tag_code'
SALE_TAG_DICT_TYPE = 'tag_code_share'

# ---------- 导出列名（字段映射唯一权威） ----------
PRODUCT_TAG_COLUMN = '母产品标签'
SALE_TAG_COLUMN = '子产品标签'
TAG_COLUMNS = [PRODUCT_TAG_COLUMN, SALE_TAG_COLUMN]

# ---------- 标准备注 ----------
TAG_REMARK = (
    '产品标签为联信智评特殊产品标签体系。母产品标签取自母产品维度标签表'
    '（字典 tag_code），子产品标签取自分额维度标签表（字典 tag_code_share）；'
    '同一产品存在多个标签时以「、」连接。'
)


# ---------- 字典快照（离线兜底；在线以 query_tag_dict_rows 实查为准） ----------
TAG_DICT_SNAPSHOT: Dict[str, List[Tuple[str, str]]] = {
    PRODUCT_TAG_DICT_TYPE: [
        ('1', '混合估值法产品'),
        ('2', '摊余成本法产品'),
        ('3', '存款及存单产品'),
        ('4', '目标盈产品'),
        ('5', '可质押产品'),
        ('6', '可定投产品'),
        ('7', 'FOF产品'),
        ('8', 'MOM产品'),
        ('9', 'ESG产品'),
        ('10', '乡村振兴产品'),
        ('11', '慈善理财'),
        ('12', '测试产品'),
        ('13', '有色金属与军工主题'),
        ('14', '黄金+'),
    ],
    SALE_TAG_DICT_TYPE: [
        ('1', '新客专属产品'),
        ('2', '个人养老金产品'),
        ('3', '养老产品'),
        ('4', '测试产品'),
        ('5', '理财夜市产品'),
        ('6', '边疆专属'),
        ('7', '定投产品'),
        ('8', '无收益不收取管理费产品'),
    ],
}


# ---------- 别名表（用户口语化表述 → 标准标签） ----------
#   仅登记存在"表述差异 / 非连续子串"风险的映射；匹配时按长键优先。
TAG_ALIAS_MAP: Dict[str, str] = {
    '混合估值': '混合估值法产品',
    '混合估值法': '混合估值法产品',
    '摊余成本': '摊余成本法产品',
    '摊余成本法': '摊余成本法产品',
    '存款存单': '存款及存单产品',
    '存款及存单': '存款及存单产品',
    '存款单': '存款及存单产品',
    '目标盈': '目标盈产品',
    '可质押': '可质押产品',
    '可定投': '可定投产品',
    '定投': '定投产品',
    '定投理财': '定投产品',
    'fof': 'FOF产品',
    'fund of funds': 'FOF产品',
    '基金中的基金': 'FOF产品',
    'mom': 'MOM产品',
    'esg': 'ESG产品',
    '乡村振兴': '乡村振兴产品',
    '慈善理财': '慈善理财',
    '慈善': '慈善理财',
    '有色金属': '有色金属与军工主题',
    '军工': '有色金属与军工主题',
    '黄金+': '黄金+',
    '新客专属': '新客专属产品',
    '新客专享': '新客专属产品',
    '新客': '新客专属产品',
    '个人养老金': '个人养老金产品',
    '养老金产品': '个人养老金产品',
    '养老金': '个人养老金产品',
    '个人养老': '个人养老金产品',
    '养老产品': '养老产品',
    '养老理财': '养老产品',
    '养老理财产品': '养老产品',
    '养老': '养老产品',
    '理财夜市': '理财夜市产品',
    '夜市理财': '理财夜市产品',
    '夜市': '理财夜市产品',
    '边疆专属': '边疆专属',
    '边疆': '边疆专属',
    '无收益不收取管理费': '无收益不收取管理费产品',
    '无收益不收费': '无收益不收取管理费产品',
    '无收益不收管理费': '无收益不收取管理费产品',
    '测试产品': '测试产品',
    '测试': '测试产品',
}


# ============================================================
# 模糊匹配：字典优先
# ============================================================

def normalize_tag_text(text) -> str:
    """归一化标签文本：去空白、去常见后缀/标点、英文转小写。"""
    if text is None:
        return ''
    s = str(text).strip().lower()
    for ch in (' ', '\t', '\n', '　', '，', ',', '、', '；', ';', '。', '.', '：', ':', '（', '）', '(', ')', '"', "'", '“', '”'):
        s = s.replace(ch, '')
    return s


def _snapshot_label_to_value(dict_type: str) -> Dict[str, str]:
    """由快照构建 {归一化标签: dict_value} 映射。"""
    mapping: Dict[str, str] = {}
    for value, label in TAG_DICT_SNAPSHOT.get(dict_type, []):
        mapping[normalize_tag_text(label)] = value
    return mapping


def _resolve_dict_type(dimension: Optional[str]) -> Optional[str]:
    if dimension == DIM_PRODUCT:
        return PRODUCT_TAG_DICT_TYPE
    if dimension == DIM_SALE:
        return SALE_TAG_DICT_TYPE
    return None


def resolve_tag_candidates(
    text,
    dimension: Optional[str] = None,
) -> List[Dict[str, str]]:
    """按模糊匹配规则，将用户输入的标签文字解析为标准标签候选。

    匹配优先级：
      1. 精确命中标准标签（归一化后完全一致）；
      2. 别名表命中（归一化后一致）；
      3. 子串包含（长度 >= 3 的标签被输入包含，或输入被标签包含），长标签优先。

    参数：
      text: 用户输入文字（如"养老金产品""养老"）。
      dimension: 限定维度 'product'（母）/ 'sale'（子）；None 表示两套字典都查。

    返回：
      [{'dimension','dict_type','dict_value','dict_label','match_type'}, ...]
      无命中返回空列表；多候选时调用方应提示用户确认。
    """
    token = normalize_tag_text(text)
    if not token:
        return []

    dims = [dimension] if dimension in (DIM_PRODUCT, DIM_SALE) else [DIM_PRODUCT, DIM_SALE]
    results: List[Dict[str, str]] = []
    seen = set()

    def _add(dim, dict_type, value, label, match_type):
        key = (dim, value)
        if key in seen:
            return
        seen.add(key)
        results.append({
            'dimension': dim,
            'dict_type': dict_type,
            'dict_value': value,
            'dict_label': label,
            'match_type': match_type,
        })

    for dim in dims:
        dict_type = _resolve_dict_type(dim)
        labels = TAG_DICT_SNAPSHOT.get(dict_type, [])

        for value, label in labels:
            if normalize_tag_text(label) == token:
                _add(dim, dict_type, value, label, 'exact')

        if any(r['dimension'] == dim and r['match_type'] == 'exact' for r in results):
            continue

        alias_label = TAG_ALIAS_MAP.get(token)
        if alias_label:
            for value, label in labels:
                if label == alias_label:
                    _add(dim, dict_type, value, label, 'alias')

        for value, label in labels:
            key = normalize_tag_text(label)
            if len(key) >= 3 and (key in token or token in key):
                _add(dim, dict_type, value, label, 'fuzzy')

    return results


def resolve_tag_label(
    text,
    dimension: Optional[str] = None,
) -> Optional[str]:
    """将用户输入解析为唯一标准标签；多候选时返回 None（需用户确认）。"""
    candidates = resolve_tag_candidates(text, dimension=dimension)
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]['dict_label']
    labels = {c['dict_label'] for c in candidates}
    if len(labels) == 1:
        return next(iter(labels))
    return None


def list_tag_dict(db=None) -> Dict[str, List[Dict[str, str]]]:
    """返回标签字典内容 {dict_type: [{dict_value, dict_label, dimension}, ...]}。

    优先连库实查，失败时回退内置快照。
    """
    result: Dict[str, List[Dict[str, str]]] = {}
    for dict_type, dim in ((PRODUCT_TAG_DICT_TYPE, DIM_PRODUCT), (SALE_TAG_DICT_TYPE, DIM_SALE)):
        rows = query_tag_dict_rows(db, dict_type) if db is not None else []
        if rows:
            result[dict_type] = [
                {'dict_value': str(r.get('dict_value')), 'dict_label': r.get('dict_label'), 'dimension': dim}
                for r in rows
            ]
        else:
            result[dict_type] = [
                {'dict_value': v, 'dict_label': lb, 'dimension': dim}
                for v, lb in TAG_DICT_SNAPSHOT.get(dict_type, [])
            ]
    return result


# ============================================================
# SQL 辅助
# ============================================================

def _scalar_to_sql(value) -> str:
    if isinstance(value, bool):
        return '1' if value else '0'
    if isinstance(value, int):
        return str(value)
    return f"'{str(value).replace(chr(39), chr(39) + chr(39))}'"


def _in_clause(values) -> Optional[str]:
    if not values:
        return None
    seen = set()
    uniq = []
    for v in values:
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
    return f'IN ({inner})'


def _join_labels(labels: List[Optional[str]]) -> Optional[str]:
    """去重后以「、」连接标签；无有效标签返回 None。"""
    out: List[str] = []
    seen = set()
    for lb in labels:
        if lb is None:
            continue
        lb = str(lb).strip()
        if not lb or lb in seen:
            continue
        seen.add(lb)
        out.append(lb)
    return '、'.join(out) if out else None


# ============================================================
# 字典与标签表查询
# ============================================================

def query_tag_dict_rows(db, dict_type: str) -> List[Dict]:
    """查询 lh_dc_wealth_constant_dict 中指定 dict_type 的标签字典。"""
    if db is None or not dict_type:
        return []
    sql = (
        f"SELECT dict_value, dict_label, dict_sort "
        f"FROM {DICT_TABLE} "
        f"WHERE valid = 1 AND dict_type = {_scalar_to_sql(dict_type)} "
        f"ORDER BY dict_sort"
    )
    return db.read_data(sql) or []


def build_tag_label_map(db, dict_type: str) -> Dict[str, str]:
    """返回 {dict_value: dict_label} 映射；连库失败回退快照。"""
    rows = query_tag_dict_rows(db, dict_type)
    if rows:
        mapping = {}
        for r in rows:
            v = r.get('dict_value')
            if v is not None:
                mapping[str(v)] = r.get('dict_label')
        return mapping
    return {v: lb for v, lb in TAG_DICT_SNAPSHOT.get(dict_type, [])}


def query_product_tag_rows(db, product_codes: List[str]) -> List[Dict]:
    """查询母产品维度标签表 lh_dc_wealth_tag_product_code（valid=1）。"""
    if db is None or not product_codes:
        return []
    in_clause = _in_clause(product_codes)
    if in_clause is None:
        return []
    sql = (
        f"SELECT product_code, tag_code "
        f"FROM {TAG_PRODUCT_TABLE} "
        f"WHERE valid = 1 AND product_code {in_clause}"
    )
    return db.read_data(sql) or []


def query_sale_tag_rows(
    db,
    product_codes: Optional[List[str]] = None,
    sale_codes: Optional[List[str]] = None,
) -> List[Dict]:
    """查询子产品维度标签表 lh_dc_wealth_tag_sale_code（valid=1）。

    可按 product_code 或 sale_code 任一（或同时）过滤。
    """
    if db is None:
        return []
    conditions = ['valid = 1']
    if product_codes:
        c = _in_clause(product_codes)
        if c:
            conditions.append(f'product_code {c}')
    if sale_codes:
        c = _in_clause(sale_codes)
        if c:
            conditions.append(f'sale_code {c}')
    if len(conditions) == 1:
        return []
    sql = (
        f"SELECT product_code, sale_code, tag_code "
        f"FROM {TAG_SALE_TABLE} "
        f"WHERE {' AND '.join(conditions)}"
    )
    return db.read_data(sql) or []


def build_product_tag_map(db, product_codes: List[str]) -> Dict[str, str]:
    """构建 {product_code: 母产品标签（顿号连接）} 映射。"""
    rows = query_product_tag_rows(db, product_codes)
    if not rows:
        return {}
    label_map = build_tag_label_map(db, PRODUCT_TAG_DICT_TYPE)
    grouped: Dict[str, List[Optional[str]]] = {}
    for r in rows:
        pc = r.get('product_code')
        if pc is None:
            continue
        grouped.setdefault(str(pc), []).append(label_map.get(str(r.get('tag_code'))))
    return {pc: _join_labels(labels) for pc, labels in grouped.items()}


def build_sale_tag_map_by_product(db, product_codes: List[str]) -> Dict[str, str]:
    """构建 {product_code: 该母产品下全部子产品标签（顿号连接、去重）} 映射。"""
    rows = query_sale_tag_rows(db, product_codes=product_codes)
    if not rows:
        return {}
    label_map = build_tag_label_map(db, SALE_TAG_DICT_TYPE)
    grouped: Dict[str, List[Optional[str]]] = {}
    for r in rows:
        pc = r.get('product_code')
        if pc is None:
            continue
        grouped.setdefault(str(pc), []).append(label_map.get(str(r.get('tag_code'))))
    return {pc: _join_labels(labels) for pc, labels in grouped.items()}


def build_sale_tag_map_by_sale(db, pairs: List[Tuple[str, str]]) -> Dict[Tuple[str, str], str]:
    """构建 {(product_code, sale_code): 子产品标签（顿号连接）} 映射。"""
    if not pairs:
        return {}
    rows = query_sale_tag_rows(db, product_codes=[p[0] for p in pairs if p and p[0]])
    if not rows:
        return {}
    label_map = build_tag_label_map(db, SALE_TAG_DICT_TYPE)
    grouped: Dict[Tuple[str, str], List[Optional[str]]] = {}
    for r in rows:
        pc = r.get('product_code')
        sc = r.get('sale_code')
        if pc is None or sc is None:
            continue
        grouped.setdefault((str(pc), str(sc)), []).append(label_map.get(str(r.get('tag_code'))))
    return {k: _join_labels(v) for k, v in grouped.items()}


# ============================================================
# 反向筛选：标签文字 → 产品
# ============================================================

def find_codes_by_tag(db, text, dimension: Optional[str] = None) -> Dict[str, object]:
    """按标签文字模糊匹配，返回命中的产品编码。

    流程（字典优先）：模糊匹配标准标签 → 取 dict_value → 回查标签表 → 汇总产品编码。

    返回：
      {
        'candidates': [标准标签候选, ...],
        'matched_labels': [最终匹配的标准标签, ...],
        'ambiguous': bool,          # 多候选需用户确认
        'product_codes': [...],     # 命中的母产品登记编码
        'sale_codes': [...],        # 命中的子产品销售代码
      }
    """
    candidates = resolve_tag_candidates(text, dimension=dimension)
    result: Dict[str, object] = {
        'candidates': candidates,
        'matched_labels': [],
        'ambiguous': len({c['dict_label'] for c in candidates}) > 1,
        'product_codes': [],
        'sale_codes': [],
        'sale_pairs': [],
    }
    if not candidates or db is None:
        return result

    labels = []
    for c in candidates:
        if c['dict_label'] not in labels:
            labels.append(c['dict_label'])
    result['matched_labels'] = labels

    product_codes: List[str] = []
    sale_codes: List[str] = []
    sale_pairs: List[Tuple[str, str]] = []
    seen_pc, seen_sc, seen_pair = set(), set(), set()

    for c in candidates:
        value = c['dict_value']
        if c['dimension'] == DIM_PRODUCT:
            rows = db.read_data(
                f"SELECT DISTINCT product_code FROM {TAG_PRODUCT_TABLE} "
                f"WHERE valid = 1 AND tag_code = {_scalar_to_sql(value)}"
            ) or []
            for r in rows:
                pc = r.get('product_code')
                if pc is not None and str(pc) not in seen_pc:
                    seen_pc.add(str(pc))
                    product_codes.append(str(pc))
        else:
            rows = db.read_data(
                f"SELECT DISTINCT product_code, sale_code FROM {TAG_SALE_TABLE} "
                f"WHERE valid = 1 AND tag_code = {_scalar_to_sql(value)}"
            ) or []
            for r in rows:
                pc = r.get('product_code')
                sc = r.get('sale_code')
                if pc is not None and str(pc) not in seen_pc:
                    seen_pc.add(str(pc))
                    product_codes.append(str(pc))
                if sc is not None and str(sc) not in seen_sc:
                    seen_sc.add(str(sc))
                    sale_codes.append(str(sc))
                if pc is not None and sc is not None:
                    pair = (str(pc), str(sc))
                    if pair not in seen_pair:
                        seen_pair.add(pair)
                        sale_pairs.append(pair)

    result['product_codes'] = product_codes
    result['sale_codes'] = sale_codes
    result['sale_pairs'] = sale_pairs
    return result


def match_scope_by_tag(
    df,
    db,
    text,
    dimension: Optional[str] = None,
    product_code_col: str = '登记编码',
    sale_code_col: str = '发行机构销售代码',
):
    """按标签文字过滤 DataFrame（保留命中该标签的行）。

    - dimension='product'：按 `product_code`（登记编码）命中母产品标签；
    - dimension='sale'：按 `(product_code, sale_code)`（登记编码+发行机构销售代码）命中子产品标签。

    返回：(过滤后 DataFrame, 匹配信息 dict)；无命中或未匹配到标签时返回 (df, info) 中的空匹配。
    """
    if pd is None:
        raise ImportError('match_scope_by_tag 需要 pandas')
    info = find_codes_by_tag(db, text, dimension=dimension)
    if df is None:
        return df, info
    if info is None or not info.get('matched_labels'):
        return df.iloc[0:0], info
    if dimension == DIM_PRODUCT:
        if product_code_col not in df.columns:
            return df.iloc[0:0], info
        codes = set(info.get('product_codes') or [])
        mask = df[product_code_col].astype(str).isin(codes)
        return df[mask].copy(), info
    if product_code_col not in df.columns or sale_code_col not in df.columns:
        return df.iloc[0:0], info
    pairs = set(info.get('sale_pairs') or [])
    mask = [
        (str(pc), str(sc)) in pairs
        for pc, sc in zip(df[product_code_col], df[sale_code_col])
    ]
    return df[mask].copy(), info


def get_tag_task_spec(task: Optional[Dict] = None) -> Dict[str, object]:
    """从 task 读取产品标签规格（任务级扩展）。

    约定键：
      - `__need_product_tag__`：True 启用产品标签处理；
      - `__product_tag_filter__`：{'text': '养老金产品', 'dimension': 'sale'|'product'}，可选筛选条件；
      - `__product_tag_columns__`：['sale'] / ['product','sale']，可选，指定**导出维度**；
        缺省时取筛选维度（未筛选则为空 => 不追加列）。

    返回：
      {'enabled', 'filter_text', 'filter_dimension', 'export_dimensions'}
    """
    task = task or {}
    filt = task.get('__product_tag_filter__') or {}
    text = filt.get('text') or task.get('产品标签筛选')
    dim = filt.get('dimension') or task.get('产品标签筛选维度')
    if dim not in (DIM_PRODUCT, DIM_SALE):
        dim = None
    cols = task.get('__product_tag_columns__')
    if not cols:
        cols = [dim] if dim else []
    return {
        'enabled': bool(task.get('__need_product_tag__')) or bool(text),
        'filter_text': text,
        'filter_dimension': dim,
        'export_dimensions': [d for d in cols if d in (DIM_PRODUCT, DIM_SALE)],
    }


# ============================================================
# 备注
# ============================================================

def get_tag_remark() -> str:
    """返回产品标签导出标准备注说明。"""
    return TAG_REMARK


def append_tag_remark_to_note(existing_note: Optional[str] = None) -> str:
    """将标准备注说明追加到已有说明。"""
    if existing_note and str(existing_note).strip():
        return f'{str(existing_note).strip()}\n{TAG_REMARK}'
    return TAG_REMARK


# ============================================================
# 组装/富化
# ============================================================

def enrich_product_tags(
    df,
    db,
    product_code_col: str = '登记编码',
    sale_code_col: str = '发行机构销售代码',
    product_tag_col: str = PRODUCT_TAG_COLUMN,
    sale_tag_col: str = SALE_TAG_COLUMN,
    include_product_tag: bool = True,
    include_sale_tag: bool = True,
    after_cols: Optional[List[str]] = None,
):
    """在 DataFrame 上追加「母产品标签」和/或「子产品标签」列。

    - 母产品标签：按 product_code（登记编码）关联母产品维度标签表。
    - 子产品标签：
        · 存在 sale_code 列（子产品维度）→ 按 (product_code, sale_code) 取该份额标签；
        · 无 sale_code 列（母产品维度）→ 聚合该母产品下全部子产品标签去重合并。
    - `include_product_tag` / `include_sale_tag`：按**本次涉及的维度**选择性导出列
      （如仅按子产品标签筛选 → 只导出「子产品标签」列）。
    - **列位置（2026-09-22 用户口径）**：标签列默认追加到末尾；传入 `after_cols`
      （如基本信息块列名列表）时，标签列**紧跟该块之后**（即紧接基本信息模块），
      再排后续字段（如「收益率统计日期」与各指标）。列序固定「母产品标签 → 子产品标签」。
    """
    if pd is None:
        raise ImportError('enrich_product_tags 需要 pandas')

    if not include_product_tag and not include_sale_tag:
        return df

    if df is None or product_code_col not in df.columns:
        if include_product_tag:
            df[product_tag_col] = None
        if include_sale_tag:
            df[sale_tag_col] = None
        return df

    product_codes = [str(v) for v in df[product_code_col].dropna().unique().tolist()]

    if include_product_tag:
        product_map = build_product_tag_map(db, product_codes)
        df[product_tag_col] = df[product_code_col].map(lambda v: product_map.get(str(v)))

    if include_sale_tag:
        if sale_code_col in df.columns:
            pairs = [
                (str(pc), str(sc))
                for pc, sc in zip(df[product_code_col], df[sale_code_col])
                if pc is not None and sc is not None
            ]
            sale_map = build_sale_tag_map_by_sale(db, pairs)
            df[sale_tag_col] = [
                sale_map.get((str(pc), str(sc))) if pc is not None and sc is not None else None
                for pc, sc in zip(df[product_code_col], df[sale_code_col])
            ]
        else:
            sale_map = build_sale_tag_map_by_product(db, product_codes)
            df[sale_tag_col] = df[product_code_col].map(lambda v: sale_map.get(str(v)))

    tag_cols = []
    if include_product_tag:
        tag_cols.append(product_tag_col)
    if include_sale_tag:
        tag_cols.append(sale_tag_col)

    # 标签列位置：默认追加到末尾；传入 after_cols 时紧跟该块之后（紧接基本信息模块）
    cols = [c for c in df.columns if c not in tag_cols]
    anchor_set = set(after_cols or [])
    anchor_idx = -1
    if anchor_set:
        for i, c in enumerate(cols):
            if c in anchor_set:
                anchor_idx = i
    if anchor_idx >= 0:
        new_cols = cols[:anchor_idx + 1] + tag_cols + cols[anchor_idx + 1:]
    else:
        new_cols = cols + tag_cols
    df = df[new_cols]
    return df


def columns_for_dimensions(dimensions) -> List[str]:
    """把维度列表映射为导出列名列表（去重、保持 母→子 顺序）。"""
    order = [(DIM_PRODUCT, PRODUCT_TAG_COLUMN), (DIM_SALE, SALE_TAG_COLUMN)]
    dims = set(dimensions or [])
    return [col for dim, col in order if dim in dims]
