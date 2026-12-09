#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
check_exemption - 豁免名单管理模块

版本: v1.0
创建日期: 2026-08-07

功能（依据：检查报告环节功能实现方案——豁免名单管理机制）：
  1. Excel 格式豁免名单存储系统：按检查规则ID（如 R026）分别建立独立文件
  2. 豁免名单字段：产品ID、子产品ID、登记编码、发行机构销售代码
  3. 动态维护：新增 / 修改 / 删除豁免记录（带版本控制）
  4. 按需加载：仅当检查规则发现异常数据时才加载对应规则的豁免名单
  5. 有效性验证：加载前验证数据格式正确、字段完整
  6. 与导出数据比对：仅统计当前导出数据中实际存在的豁免产品
  7. 数据库查询接口：通过登记编码查询补充完整产品信息
  8. 版本控制：记录每次修改的时间、内容及操作人员

豁免名单文件结构（每个规则一个 Excel 文件）：
  - Sheet1 "豁免名单"：产品ID | 子产品ID | 登记编码 | 发行机构销售代码 | 添加时间 | 操作人员 | 备注
  - Sheet2 "维护记录"：版本号 | 操作时间 | 操作类型 | 操作人员 | 变更内容
"""

import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

# 统一路径引导（规范：所有脚本通过 kb_path 推导项目根目录）
try:
    from kb_path import get_project_root
except ImportError:
    def get_project_root() -> str:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

__version__ = '1.0.0'

# ============================================================
# 常量定义
# ============================================================

# 豁免名单标准字段（需求规定：完整字段）
EXEMPTION_COLUMNS = ['产品ID', '子产品ID', '登记编码', '发行机构销售代码']

# 非标资产记录级复合豁免键字段（v1.2 可选；当行内存在时升级为记录级严格匹配）
#   记录级豁免需（登记编码+发行机构销售代码+变更日期+非标序号）全命中才豁免，
#   避免产品级宽匹配误豁免合规记录。
EXEMPTION_NON_COLS = ['变更日期', '非标序号']

# 底层资产记录级复合豁免键字段（v1.3 可选；当行内存在时升级为记录级严格匹配）
#   记录级豁免需（登记编码+发行机构销售代码+投资方式+底层资产序号）全命中才豁免
#   —— 即底层资产行主键（见《底层资产导出底层逻辑.md》§5.6）。
#   用途：仅豁免该条资产记录，避免产品级宽匹配掩盖同一产品/份额下其它资产行的异常。
EXEMPTION_ASSET_COLS = ['投资方式', '底层资产序号']

# 豁免名单附加维护字段（记录来源信息，不参与比对）
EXEMPTION_EXTRA_COLUMNS = ['添加时间', '操作人员', '备注']

# 维护记录字段（版本控制）
MAINTENANCE_COLUMNS = ['版本号', '操作时间', '操作类型', '操作人员', '变更内容']

# 豁免名单数据目录（业务视角：归属"4、已有数据检查"，与检查流程文档同域）
DEFAULT_EXEMPTION_DIR = os.path.join(
    get_project_root(), '4、已有数据检查', '豁免名单'
)

# 数据库连接名（基础数据库：母/子产品基本信息）
BASE_DB_NAME = 'lh_dc_wealth_investment'
# 子产品基本信息表（含 产品ID/子产品ID/登记编码/发行机构销售代码）
SUB_PRODUCT_TABLE = 'lh_dc_wealth_sub_product'

# 匹配键名常量
_KEY_SUB_IDS = 'sub_ids'
_KEY_REGISTER_CODES = 'register_codes'
_KEY_SALES_CODES = 'sales_codes'
_KEY_PRODUCT_IDS = 'product_ids'
_KEY_COMBOS = 'combos'
_KEY_NON_RECORDS = 'non_records'
_KEY_ASSET_RECORDS = 'asset_records'


# ============================================================
# 文件路径与存在性
# ============================================================

def exemption_file_path(rule_id: str) -> str:
    """返回指定规则的豁免名单文件路径

    Args:
        rule_id: 检查规则ID（如 'R026'）

    Returns:
        豁免名单 Excel 文件绝对路径
    """
    return os.path.join(DEFAULT_EXEMPTION_DIR, f'{rule_id}_豁免名单.xlsx')


def has_exemption(rule_id: str) -> bool:
    """判断指定规则是否存在豁免名单文件

    性能优化：检查引擎按需加载前先调用此函数，避免不必要的文件 IO。
    """
    return os.path.exists(exemption_file_path(rule_id))


def list_exemption_rules() -> List[str]:
    """列出所有已配置豁免名单的规则ID列表"""
    if not os.path.isdir(DEFAULT_EXEMPTION_DIR):
        return []
    rules = []
    for fname in os.listdir(DEFAULT_EXEMPTION_DIR):
        if fname.endswith('_豁免名单.xlsx'):
            rules.append(fname.replace('_豁免名单.xlsx', ''))
    return sorted(rules)


# ============================================================
# 有效性验证
# ============================================================

def validate_exemption(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    """豁免名单有效性验证（加载前执行）

    校验项：
      1. 字段完整性：必须包含 产品ID/子产品ID/登记编码/发行机构销售代码 四字段
      2. 记录有效性：每行至少一个标识字段（产品ID/子产品ID/登记编码）非空
      3. 格式正确性：登记编码必须为字母数字字符串（去除空值/纯空白）

    Args:
        df: 豁免名单 DataFrame

    Returns:
        (是否有效, 错误信息列表)
    """
    errors: List[str] = []
    if df is None or df.empty:
        return False, ['豁免名单为空']

    # 1. 字段完整性
    missing = [c for c in EXEMPTION_COLUMNS if c not in df.columns]
    if missing:
        return False, [f'缺少必需字段: {missing}']

    # 2. 记录有效性：至少一个标识字段非空
    id_cols = ['产品ID', '子产品ID', '登记编码']
    for idx, row in df.iterrows():
        has_id = any(
            _clean_str(row.get(c)) for c in id_cols
        )
        if not has_id:
            errors.append(f'第{idx + 1}行：产品ID/子产品ID/登记编码 均为空，无法作为豁免依据')

    # 3. 格式正确性：登记编码非空时必须为字母数字
    register_col = '登记编码'
    for idx, row in df.iterrows():
        val = _clean_str(row.get(register_col))
        if val and not val.replace('-', '').isalnum():
            errors.append(f'第{idx + 1}行：登记编码"{val}"包含非法字符（应为字母数字）')

    return len(errors) == 0, errors


def _clean_str(val: Any) -> str:
    """将任意值转为去除首尾空白的字符串（空值返回 ''）"""
    if val is None:
        return ''
    if pd.isna(val):
        return ''
    s = str(val).strip()
    if s.lower() in ('nan', 'none', 'null'):
        return ''
    return s


def _norm_date(val: Any) -> str:
    """将日期值归一化为 YYYY-MM-DD 字符串（空值/无效返回 ''）

    用于记录级复合豁免键的日期字段统一比较，避免
    datetime.date（'2026-07-31'）与 pandas Timestamp（'2026-07-31 00:00:00'）不一致。
    """
    if val is None:
        return ''
    try:
        if pd.isna(val):
            return ''
    except (TypeError, ValueError):
        pass
    if hasattr(val, 'strftime'):
        try:
            return val.strftime('%Y-%m-%d')
        except Exception:
            pass
    s = str(val).strip()
    if ' ' in s and '-' in s:
        s = s.split(' ')[0]
    return s


def _norm_serial(val: Any) -> str:
    """将非标序号归一化为整数字符串（1.0/1.00 → '1'），避免浮点与整型不一致"""
    s = _clean_str(val)
    if not s:
        return s
    try:
        f = float(s)
        if f == int(f):
            return str(int(f))
        return s
    except (ValueError, TypeError):
        return s


def _build_non_record_key(register_code: str, sales_code: str, date_val: str, serial_val: str) -> Tuple[str, str, str, str]:
    """构建非标资产记录级复合豁免键（四元组）"""
    return (
        _clean_str(register_code),
        _clean_str(sales_code),
        _norm_date(date_val),
        _norm_serial(serial_val),
    )


def _non_record_key_valid(key: Tuple[str, str, str, str]) -> bool:
    """判断记录级复合豁免键是否有效（登记编码+销售代码+变更日期+非标序号 全部非空）"""
    return bool(key[0] and key[1] and key[2] and key[3])


def _find_non_record_col(df: pd.DataFrame) -> Optional[str]:
    """返回非标资产日期列名（优先'变更日期'，兼容'非标统计日期'）"""
    for c in ('变更日期', '非标统计日期'):
        if c in df.columns:
            return c
    return None


def _find_non_serial_col(df: pd.DataFrame) -> Optional[str]:
    """返回非标资产序号列名（优先'序号'，兼容'非标资产序号'）"""
    for c in ('序号', '非标资产序号'):
        if c in df.columns:
            return c
    return None


# ---- 底层资产记录级复合豁免键（v1.3）------------------------------------

def _build_asset_record_key(register_code: str, sales_code: str,
                            invest_type: str, serial_val: str) -> Tuple[str, str, str, str]:
    """构建底层资产记录级复合豁免键（四元组）

    键 = 登记编码 + 发行机构销售代码 + 投资方式 + 底层资产序号，
    即底层资产行主键（见《底层资产导出底层逻辑.md》§5.6）。
    """
    return (
        _clean_str(register_code),
        _clean_str(sales_code),
        _clean_str(invest_type),
        _norm_serial(serial_val),
    )


def _asset_record_key_valid(key: Tuple[str, str, str, str]) -> bool:
    """判断底层资产记录级复合豁免键是否有效（四段全部非空）"""
    return bool(key[0] and key[1] and key[2] and key[3])


# ============================================================
# 豁免名单加载（按需加载）
# ============================================================

def load_exemption(
    rule_id: str,
    df: Optional[pd.DataFrame] = None,
    logger=None,
) -> Optional[pd.DataFrame]:
    """按需加载指定规则的豁免名单

    性能优化：仅当检查规则发现异常数据时才调用本函数。
    加载前执行有效性验证；验证失败返回 None 并记录告警。

    Args:
        rule_id: 检查规则ID（如 'R026'）
        df: 可选，当前导出数据 DataFrame。
            提供后返回的豁免名单仅保留"当前导出数据中实际存在的豁免产品"（需求 2/4）。
        logger: 可选日志对象

    Returns:
        豁免名单 DataFrame（已验证有效）；文件不存在或验证失败返回 None
    """
    path = exemption_file_path(rule_id)
    if not os.path.exists(path):
        return None

    try:
        raw = pd.read_excel(path, sheet_name='豁免名单', dtype=str)
    except Exception as e:
        if logger:
            logger.warn(f'豁免名单加载失败（{rule_id}）: {e}')
        return None

    # 有效性验证（需求 5）
    ok, errors = validate_exemption(raw)
    if not ok:
        if logger:
            logger.warn(f'豁免名单验证未通过（{rule_id}）: {errors}')
        return None

    # 与当前导出数据比对：仅保留实际存在的豁免产品（需求 2/4）
    if df is not None:
        raw = filter_existing(raw, df)

    return raw.reset_index(drop=True)


# ============================================================
# 与导出数据比对
# ============================================================

def _build_keys_from_df(df: pd.DataFrame) -> Dict[str, set]:
    """从导出数据 DataFrame 构建标识键集合

    用于判断豁免名单记录是否在当前导出数据中实际存在。
    """
    keys: Dict[str, set] = {
        _KEY_SUB_IDS: set(), _KEY_REGISTER_CODES: set(),
        _KEY_SALES_CODES: set(), _KEY_PRODUCT_IDS: set(),
        _KEY_COMBOS: set(), _KEY_NON_RECORDS: set(),
        _KEY_ASSET_RECORDS: set(),
    }

    def _fill(col, key):
        if col in df.columns:
            for v in df[col].dropna().unique():
                s = _clean_str(v)
                if s:
                    keys[key].add(s)

    _fill('子产品ID', _KEY_SUB_IDS)
    _fill('登记编码', _KEY_REGISTER_CODES)
    _fill('发行机构销售代码', _KEY_SALES_CODES)
    _fill('产品ID', _KEY_PRODUCT_IDS)

    # (登记编码, 发行机构销售代码) 组合
    if '登记编码' in df.columns and '发行机构销售代码' in df.columns:
        for _, row in df.iterrows():
            rc = _clean_str(row.get('登记编码'))
            sc = _clean_str(row.get('发行机构销售代码'))
            if rc and sc:
                keys[_KEY_COMBOS].add((rc, sc))

    # v1.2 非标资产记录级复合键（登记编码+销售代码+变更日期+非标序号）
    #   用于判断导出数据中是否实际存在该记录（filter_existing）
    _date_col = _find_non_record_col(df)
    _serial_col = _find_non_serial_col(df)
    if '登记编码' in df.columns and '发行机构销售代码' in df.columns \
            and _date_col and _serial_col:
        for _, row in df.iterrows():
            key = _build_non_record_key(
                row.get('登记编码'), row.get('发行机构销售代码'),
                row.get(_date_col), row.get(_serial_col),
            )
            if _non_record_key_valid(key):
                keys[_KEY_NON_RECORDS].add(key)

    # v1.3 底层资产记录级复合键（登记编码+销售代码+投资方式+底层资产序号）
    #   用于判断导出数据中是否实际存在该条资产记录（filter_existing）
    if all(c in df.columns for c in ('登记编码', '发行机构销售代码', '投资方式', '底层资产序号')):
        _asset_keys = set()
        for rc, sc, it, sn in zip(
            df['登记编码'], df['发行机构销售代码'], df['投资方式'], df['底层资产序号']
        ):
            key = _build_asset_record_key(rc, sc, it, sn)
            if _asset_record_key_valid(key):
                _asset_keys.add(key)
        keys[_KEY_ASSET_RECORDS] = _asset_keys

    return keys


def filter_existing(exemption_df: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
    """过滤豁免名单：仅保留当前导出数据中实际存在的豁免产品

    需求 2 示例：当前导出 1000 支产品中，在 R12 规则豁免名单的 100 个产品里
    实际存在 20 个 → 仅按 20 个计算。

    匹配规则：豁免名单记录与导出数据按任一标识键（子产品ID / (登记编码,销售代码)
    组合 / 登记编码 / 产品ID）命中即视为实际存在。

    Args:
        exemption_df: 豁免名单 DataFrame
        df: 当前导出数据 DataFrame

    Returns:
        过滤后的豁免名单 DataFrame
    """
    if exemption_df is None or exemption_df.empty:
        return exemption_df
    if df is None:
        return exemption_df

    keys = _build_keys_from_df(df)
    mask = exemption_df.apply(lambda row: _row_exists_in_keys(row, keys), axis=1)
    return exemption_df[mask].reset_index(drop=True)


def _row_exists_in_keys(row, keys: Dict[str, set]) -> bool:
    """判断豁免名单单行记录是否在当前导出数据中实际存在

    v1.2：若豁免行携带记录级复合键（变更日期+非标序号），则只按"该记录精确存在"
    判定；否则回落到产品级键（子产品ID/(登记编码,销售代码)/登记编码/产品ID）。
    """
    rc = _clean_str(row.get('登记编码'))
    sc = _clean_str(row.get('发行机构销售代码'))
    d = _clean_str(row.get('变更日期'))
    n = _clean_str(row.get('非标序号'))

    # 记录级：登记编码+销售代码+变更日期+非标序号 全命中才判定存在
    if d and n:
        key = _build_non_record_key(rc, sc, d, n)
        return _non_record_key_valid(key) and key in keys[_KEY_NON_RECORDS]

    # 记录级（底层资产 v1.3）：登记编码+销售代码+投资方式+底层资产序号 全命中才判定存在
    it = _clean_str(row.get('投资方式'))
    sn = _clean_str(row.get('底层资产序号'))
    if it and sn:
        key = _build_asset_record_key(rc, sc, it, sn)
        return _asset_record_key_valid(key) and key in keys[_KEY_ASSET_RECORDS]

    # 产品级（现有逻辑）
    sub_id = _clean_str(row.get('子产品ID'))
    pid = _clean_str(row.get('产品ID'))
    if rc and sc and (rc, sc) in keys[_KEY_COMBOS]:
        return True
    if sub_id and sub_id in keys[_KEY_SUB_IDS]:
        return True
    if rc and rc in keys[_KEY_REGISTER_CODES]:
        return True
    if pid and pid in keys[_KEY_PRODUCT_IDS]:
        return True
    return False


def count_products(exemption_df: pd.DataFrame) -> int:
    """统计豁免产品数（按子产品ID去重；子产品ID为空时按登记编码去重）"""
    if exemption_df is None or exemption_df.empty:
        return 0
    sub_ids = {_clean_str(v) for v in exemption_df['子产品ID'] if _clean_str(v)}
    if sub_ids:
        return len(sub_ids)
    codes = {_clean_str(v) for v in exemption_df['登记编码'] if _clean_str(v)}
    return len(codes)


# ============================================================
# 异常记录比对（检查引擎核心判定）
# ============================================================

def _build_exemption_keys(exemption_df: pd.DataFrame) -> Dict[str, set]:
    """从豁免名单构建匹配键集合

    v1.2：豁免行携带记录级复合键（变更日期+非标序号）→ 仅加入记录级键（严格匹配）；
    否则加入产品级键（子产品ID/登记编码/销售代码/产品ID/组合），维持既有宽匹配行为。
    """
    keys: Dict[str, set] = {
        _KEY_SUB_IDS: set(), _KEY_REGISTER_CODES: set(),
        _KEY_SALES_CODES: set(), _KEY_PRODUCT_IDS: set(),
        _KEY_COMBOS: set(), _KEY_NON_RECORDS: set(),
        _KEY_ASSET_RECORDS: set(),
    }
    for _, row in exemption_df.iterrows():
        rc = _clean_str(row.get('登记编码'))
        sc = _clean_str(row.get('发行机构销售代码'))
        d = _clean_str(row.get('变更日期'))
        n = _clean_str(row.get('非标序号'))
        if d and n:
            # 记录级：仅加入记录级复合键，避免产品级宽匹配
            key = _build_non_record_key(rc, sc, d, n)
            if _non_record_key_valid(key):
                keys[_KEY_NON_RECORDS].add(key)
            continue
        # 记录级（底层资产 v1.3）：仅加入记录级复合键，避免产品级宽匹配
        it = _clean_str(row.get('投资方式'))
        sn = _clean_str(row.get('底层资产序号'))
        if it and sn:
            key = _build_asset_record_key(rc, sc, it, sn)
            if _asset_record_key_valid(key):
                keys[_KEY_ASSET_RECORDS].add(key)
            continue
        # 产品级（现有逻辑）
        sub_id = _clean_str(row.get('子产品ID'))
        pid = _clean_str(row.get('产品ID'))
        if sub_id:
            keys[_KEY_SUB_IDS].add(sub_id)
        if rc:
            keys[_KEY_REGISTER_CODES].add(rc)
        if sc:
            keys[_KEY_SALES_CODES].add(sc)
        if pid:
            keys[_KEY_PRODUCT_IDS].add(pid)
        if rc and sc:
            keys[_KEY_COMBOS].add((rc, sc))
    return keys


def match_anomalies_to_exemption(anomalies, exemption_df: pd.DataFrame):
    """将异常记录与豁免名单比对

    匹配优先级（精确度降序）：
      1. 子产品ID 精确命中
      2. (登记编码, 发行机构销售代码) 组合命中
      3. 登记编码命中（一个登记编码可豁免多个销售代码，需求 6）
      4. 产品ID命中（兜底）

    Args:
        anomalies: 规则检查结果的异常记录列表（AnomalyRecord）
        exemption_df: 豁免名单 DataFrame（建议传入 filter_existing 后的结果）

    Returns:
        (被豁免的异常记录列表, 剩余异常记录列表)
    """
    if not anomalies:
        return [], []
    if exemption_df is None or exemption_df.empty:
        return [], list(anomalies)

    keys = _build_exemption_keys(exemption_df)
    exempted, remaining = [], []
    for a in anomalies:
        if _anomaly_in_keys(a, keys):
            exempted.append(a)
        else:
            remaining.append(a)
    return exempted, remaining


def _anomaly_in_keys(a, keys: Dict[str, set]) -> bool:
    """判断单条异常记录是否命中豁免键集合

    v1.2：优先做记录级复合豁免匹配（登记编码+发行机构销售代码+变更日期+非标序号 全命中），
    命中即豁免；否则回落到产品级键（子产品ID/组合/登记编码/产品ID）。
    """
    sub_id = _clean_str(getattr(a, 'sub_product_id', ''))
    rc = _clean_str(getattr(a, 'register_code', ''))
    sc = _clean_str(getattr(a, 'sales_code', ''))
    pid = _clean_str(getattr(a, 'product_id', ''))

    # 记录级复合豁免：仅当异常记录携带变更日期/非标序号且四键全命中才豁免
    _extra = getattr(a, 'extra', None) or {}
    d = _clean_str(_extra.get('变更日期', ''))
    n = _clean_str(_extra.get('非标序号', ''))
    if d and n:
        key = _build_non_record_key(rc, sc, d, n)
        if _non_record_key_valid(key) and key in keys[_KEY_NON_RECORDS]:
            return True

    # 记录级复合豁免（底层资产 v1.3）：仅当异常记录携带投资方式/底层资产序号
    #   且（登记编码+销售代码+投资方式+底层资产序号）全命中才豁免
    it = _clean_str(_extra.get('投资方式', ''))
    sn = _clean_str(_extra.get('底层资产序号', ''))
    if it and sn:
        key = _build_asset_record_key(rc, sc, it, sn)
        if _asset_record_key_valid(key) and key in keys[_KEY_ASSET_RECORDS]:
            return True

    # 产品级（现有逻辑）
    if sub_id and sub_id in keys[_KEY_SUB_IDS]:
        return True
    if rc and sc and (rc, sc) in keys[_KEY_COMBOS]:
        return True
    if rc and rc in keys[_KEY_REGISTER_CODES]:
        return True
    if pid and pid in keys[_KEY_PRODUCT_IDS]:
        return True
    return False


def apply_exemption_to_result(result, exemption_df: pd.DataFrame, df: pd.DataFrame,
                              logger=None) -> Tuple[int, int]:
    """将豁免名单应用到单个规则的检查结果（检查引擎调用）

    判定逻辑（需求 3）：
      - 排除豁免产品后，剩余异常数量为 0 → 判定该规则检查通过（passed=True）
      - 排除豁免产品后，仍存在异常 → 保留非豁免异常数据（passed 不变）
      - 无论结果如何，只要应用了豁免名单，summary 记录豁免信息供报告提示

    统计口径（需求 2）：
      - exempted_count（X）= 当前导出数据中实际存在的豁免产品数
        （豁免名单 ∩ 当前导出数据，按子产品ID去重）

    Args:
        result: CheckResult（未通过的异常规则）
        exemption_df: 豁免名单 DataFrame（已通过有效性验证）
        df: 当前导出数据 DataFrame
        logger: 可选日志对象

    Returns:
        (豁免产品数 X, 剩余异常记录数)
    """
    # 1. 仅统计当前导出数据中实际存在的豁免产品（需求 2）
    existing_df = filter_existing(exemption_df, df)
    exempted_count = count_products(existing_df)

    # 2. 比对异常记录，剔除豁免产品（需求 3）
    exempted_anomalies, remaining = match_anomalies_to_exemption(result.anomalies, existing_df)

    # 3. 更新结果
    result.summary['exempted_applied'] = True
    result.summary['exempted_count'] = exempted_count          # X：当前导出 ∩ 豁免名单（产品数）
    result.summary['exempted_records'] = len(exempted_anomalies)  # 被豁免的异常记录数
    result.summary['remaining_count'] = len(remaining)         # 剔除后剩余异常数
    # 附表用：当前导出数据中实际存在的豁免产品名单（完整字段，需求 4）
    result.summary['exempted_export_products'] = existing_df[EXEMPTION_COLUMNS].to_dict('records')
    # 报告详细清单用：被豁免的异常记录明细
    result.summary['exempted_anomaly_records'] = [a.to_dict() for a in exempted_anomalies]

    result.anomalies = remaining
    if not remaining:
        result.passed = True  # 需求 3：排除豁免后剩余为 0 → 判定通过

    if logger:
        logger.info(
            f'豁免名单应用（{result.rule_id}）：当前导出中实际存在豁免产品 {exempted_count} 个，'
            f'豁免异常记录 {len(exempted_anomalies)} 条，剩余异常 {len(remaining)} 条'
        )
    return exempted_count, len(remaining)


def apply_exemptions_to_results(all_results, df, logger=None) -> int:
    """批量应用豁免名单到所有规则检查结果（检查引擎 Step 4.5 调用）

    按需加载（需求 5）：仅当规则未通过且存在异常记录时，才加载对应规则的豁免名单。

    Args:
        all_results: 所有规则的 CheckResult 列表
        df: 当前导出数据 DataFrame
        logger: 可选日志对象

    Returns:
        应用了豁免名单的规则数
    """
    applied_rules = 0
    for result in all_results:
        if result.passed or not result.anomalies:
            continue
        if not has_exemption(result.rule_id):
            continue
        exemption_df = load_exemption(result.rule_id, df=None, logger=logger)
        if exemption_df is None:
            continue
        apply_exemption_to_result(result, exemption_df, df, logger=logger)
        applied_rules += 1
    return applied_rules


# ============================================================
# 动态维护（新增 / 修改 / 删除）+ 版本控制
# ============================================================

def _load_maintenance_history(rule_id: str) -> Tuple[int, List[Dict]]:
    """读取维护记录，返回 (当前最大版本号, 历史记录列表)"""
    path = exemption_file_path(rule_id)
    if not os.path.exists(path):
        return 0, []
    try:
        history_df = pd.read_excel(path, sheet_name='维护记录', dtype=str)
    except Exception:
        return 0, []
    history = history_df.to_dict('records') if not history_df.empty else []
    version = 0
    for h in history:
        try:
            version = max(version, int(h.get('版本号', 0)))
        except (TypeError, ValueError):
            continue
    return version, history


def _save_exemption_file(rule_id: str, exemption_df: pd.DataFrame,
                         operator: str, action: str, change_desc: str) -> str:
    """保存豁免名单文件（含版本控制维护记录）

    Args:
        rule_id: 规则ID
        exemption_df: 豁免名单数据（标准字段 + 附加维护字段）
        operator: 操作人员
        action: 操作类型（新增/修改/删除/初始化）
        change_desc: 变更内容描述

    Returns:
        保存的文件路径
    """
    os.makedirs(DEFAULT_EXEMPTION_DIR, exist_ok=True)
    path = exemption_file_path(rule_id)

    version, history = _load_maintenance_history(rule_id)
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    history.append({
        '版本号': version + 1,
        '操作时间': now,
        '操作类型': action,
        '操作人员': operator,
        '变更内容': change_desc,
    })

    with pd.ExcelWriter(path, engine='openpyxl') as writer:
        exemption_df.to_excel(writer, sheet_name='豁免名单', index=False)
        pd.DataFrame(history, columns=MAINTENANCE_COLUMNS).to_excel(
            writer, sheet_name='维护记录', index=False
        )
    return path


def _records_to_exemption_df(records) -> pd.DataFrame:
    """将记录列表转为豁免名单 DataFrame（统一字段与顺序）

    v1.2：支持记录级复合豁免键（变更日期/非标序号）。当任一记录携带
    变更日期+非标序号 时，保留这些字段，用于 R_NON_005 等记录级豁免。
    """
    rows = []
    has_non_record = any(
        (rec.get('变更日期') or rec.get('非标序号'))
        for rec in records if isinstance(rec, dict)
    )
    has_asset_record = any(
        (rec.get('投资方式') and rec.get('底层资产序号') is not None and _clean_str(rec.get('底层资产序号')))
        for rec in records if isinstance(rec, dict)
    )
    cols = list(EXEMPTION_COLUMNS)
    if has_non_record:
        cols = cols + list(EXEMPTION_NON_COLS)
    if has_asset_record:
        cols = cols + list(EXEMPTION_ASSET_COLS)
    for rec in records:
        row = {c: _clean_str(rec.get(c)) for c in EXEMPTION_COLUMNS}
        if has_non_record:
            for c in EXEMPTION_NON_COLS:
                row[c] = _clean_str(rec.get(c))
        if has_asset_record:
            for c in EXEMPTION_ASSET_COLS:
                row[c] = _clean_str(rec.get(c))
        row['添加时间'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        rows.append(row)
    return pd.DataFrame(rows, columns=cols + ['添加时间'])


def add_exemption(rule_id: str, records, operator: str = 'AI自动维护',
                  note: str = '') -> str:
    """新增豁免记录（需求 1：动态维护-新增）

    Args:
        rule_id: 规则ID（如 'R026'）
        records: 记录列表（每个元素为 dict，字段：产品ID/子产品ID/登记编码/发行机构销售代码）
        operator: 操作人员
        note: 备注说明

    Returns:
        保存的文件路径
    """
    new_df = _records_to_exemption_df(records)
    ok, errors = validate_exemption(new_df)
    if not ok:
        raise ValueError(f'新增豁免记录验证未通过: {errors}')

    existing = load_exemption(rule_id)
    if existing is None:
        # 初始化：仅保留标准字段，额外维护字段置空
        combined = new_df.copy()
    else:
        # v1.2：目标列 = 标准字段 + （若新记录含记录级复合键则追加）
        target_cols = list(EXEMPTION_COLUMNS)
        if '变更日期' in new_df.columns:
            target_cols = target_cols + list(EXEMPTION_NON_COLS)
        if '投资方式' in new_df.columns:
            target_cols = target_cols + list(EXEMPTION_ASSET_COLS)
        # 对齐 existing 到 target_cols（product-level 旧记录无记录级字段 → 补空字符串）
        aligned = existing.copy()
        for c in target_cols:
            if c not in aligned.columns:
                aligned[c] = ''
        combined = pd.concat([aligned[target_cols], new_df[target_cols]], ignore_index=True)
        # v1.2：去重键 = 全部目标键（含记录级复合键时按全键去重）
        combined = combined.drop_duplicates(subset=target_cols, keep='last')
        # v1.1 修复：合并时保留"添加时间"维护字段
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        existing_time_map = {}
        if '添加时间' in existing.columns:
            for _, _r in existing.iterrows():
                _key = tuple(str(_r.get(c, '')) for c in target_cols)
                existing_time_map[_key] = str(_r.get('添加时间', now_str))
        combined['添加时间'] = combined.apply(
            lambda _r: existing_time_map.get(
                tuple(str(_r[c]) for c in target_cols), now_str
            ),
            axis=1,
        )

    added = len(new_df)
    change_desc = f'新增 {added} 条豁免记录'
    if note:
        change_desc += f'；备注：{note}'
    return _save_exemption_file(rule_id, combined, operator, '新增', change_desc)


def delete_exemption(rule_id: str, register_codes: Optional[List[str]] = None,
                     sub_ids: Optional[List[str]] = None,
                     operator: str = 'AI自动维护') -> Tuple[int, str]:
    """删除豁免记录（需求 1：动态维护-删除）

    支持按 登记编码 / 子产品ID 删除；两个参数都提供时按"或"删除。

    Args:
        rule_id: 规则ID
        register_codes: 要删除的登记编码列表（可选）
        sub_ids: 要删除的子产品ID列表（可选）
        operator: 操作人员

    Returns:
        (删除条数, 保存的文件路径)
    """
    if not register_codes and not sub_ids:
        raise ValueError('delete_exemption 至少需提供 register_codes 或 sub_ids')

    existing = load_exemption(rule_id)
    if existing is None:
        raise FileNotFoundError(f'规则 {rule_id} 不存在豁免名单文件')

    codes_set = {_clean_str(c) for c in (register_codes or [])}
    subs_set = {_clean_str(s) for s in (sub_ids or [])}

    mask = existing.apply(
        lambda row: (_clean_str(row.get('登记编码')) in codes_set) or
                    (_clean_str(row.get('子产品ID')) in subs_set),
        axis=1,
    )
    deleted_df = existing[mask]
    remaining_df = existing[~mask].reset_index(drop=True)

    deleted_count = len(deleted_df)
    change_desc = f'删除 {deleted_count} 条豁免记录'
    if register_codes:
        change_desc += f'（登记编码: {register_codes}）'
    if sub_ids:
        change_desc += f'（子产品ID: {sub_ids}）'

    path = _save_exemption_file(rule_id, remaining_df, operator, '删除', change_desc)
    return deleted_count, path


def update_exemption(rule_id: str, old_register_code: str, new_record: Dict,
                     operator: str = 'AI自动维护', note: str = '') -> Tuple[int, str]:
    """修改豁免记录（需求 1：动态维护-修改）

    实现方式：删除旧记录（按登记编码）→ 追加新记录（合并去重）。

    Args:
        rule_id: 规则ID
        old_register_code: 被修改记录的登记编码（定位旧记录）
        new_record: 修改后的记录（dict，字段：产品ID/子产品ID/登记编码/发行机构销售代码）
        operator: 操作人员
        note: 备注说明

    Returns:
        (修改条数, 保存的文件路径)
    """
    existing = load_exemption(rule_id)
    if existing is None:
        raise FileNotFoundError(f'规则 {rule_id} 不存在豁免名单文件')

    codes_set = {_clean_str(old_register_code)}
    mask = existing.apply(
        lambda row: _clean_str(row.get('登记编码')) in codes_set, axis=1
    )
    affected = int(mask.sum())
    if affected == 0:
        raise ValueError(f'规则 {rule_id} 豁免名单中不存在登记编码 {old_register_code}')

    remaining_df = existing[~mask].reset_index(drop=True)
    new_df = _records_to_exemption_df([new_record])
    ok, errors = validate_exemption(new_df)
    if not ok:
        raise ValueError(f'修改后的记录验证未通过: {errors}')

    combined = pd.concat([remaining_df[EXEMPTION_COLUMNS], new_df[EXEMPTION_COLUMNS]],
                         ignore_index=True)
    # v1.1 修复：保留"添加时间"维护字段（与 add_exemption 语义一致）
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    existing_time_map = {}
    if '添加时间' in existing.columns:
        for _, _r in existing.iterrows():
            _key = tuple(str(_r.get(c, '')) for c in EXEMPTION_COLUMNS)
            existing_time_map[_key] = str(_r.get('添加时间', now_str))
    combined['添加时间'] = combined.apply(
        lambda _r: existing_time_map.get(
            tuple(str(_r[c]) for c in EXEMPTION_COLUMNS), now_str
        ),
        axis=1,
    )
    change_desc = f'修改 {affected} 条豁免记录（{old_register_code} → {new_record.get("登记编码", "")}）'
    if note:
        change_desc += f'；备注：{note}'
    return affected, _save_exemption_file(rule_id, combined, operator, '修改', change_desc)


# ============================================================
# 数据库查询接口（需求 6/7：通过登记编码补充完整产品信息）
# ============================================================

def query_products_by_register_code(
    register_codes: List[str],
    db=None,
    logger=None,
) -> pd.DataFrame:
    """通过登记编码查询子产品完整信息（数据库查询接口）

    从基础数据库 lh_dc_wealth_sub_product 查询：
      产品ID（product_id）、子产品ID（sub_id）、登记编码（product_code）、
      发行机构销售代码（sale_code）

    注意：一个登记编码可能对应多个发行机构销售代码（多份额子产品），
    本接口返回该登记编码的所有关联子产品记录。

    Args:
        register_codes: 登记编码列表
        db: 可选 CMyDb 实例（默认连接基础数据库 lh_dc_wealth_investment）
        logger: 可选日志对象

    Returns:
        DataFrame：产品ID | 子产品ID | 登记编码 | 发行机构销售代码
    """
    codes = [_clean_str(c) for c in register_codes if _clean_str(c)]
    if not codes:
        return pd.DataFrame(columns=EXEMPTION_COLUMNS)

    try:
        import mydb_module as mm
    except ImportError as e:
        if logger:
            logger.warn(f'无法导入 mydb_module（数据库查询不可用）: {e}')
        return pd.DataFrame(columns=EXEMPTION_COLUMNS)

    db = db if db is not None else mm.CMyDb(dbname=BASE_DB_NAME)
    try:
        db.reCoon()
        placeholders = ','.join(['%s'] * len(codes))
        sql = (
            f'SELECT product_id, sub_id, product_code, sale_code '
            f'FROM {SUB_PRODUCT_TABLE} '
            f'WHERE product_code IN ({placeholders}) AND valid = 1 '
            f'ORDER BY product_code, sub_id'
        )
        db.cursor.execute(sql, codes)
        rows = db.cursor.fetchall()
    except Exception as e:
        if logger:
            logger.warn(f'数据库查询失败（登记编码: {codes}）: {e}')
        return pd.DataFrame(columns=EXEMPTION_COLUMNS)

    data = [{
        '产品ID': r.get('product_id', ''),
        '子产品ID': r.get('sub_id', ''),
        '登记编码': r.get('product_code', ''),
        '发行机构销售代码': r.get('sale_code', ''),
    } for r in rows]
    return pd.DataFrame(data, columns=EXEMPTION_COLUMNS)


# ============================================================
# 报告辅助：豁免提示语
# ============================================================

def build_exemption_note(result) -> str:
    """构建豁免提示语（需求 3：报告明确提示）

    无论检查结果是否通过，只要应用了豁免名单，均返回提示：
      "排除了 X 个豁免名单中的产品后得到此结果"

    Args:
        result: CheckResult（summary 含豁免信息）

    Returns:
        提示语字符串
    """
    summary = result.summary or {}
    if not summary.get('exempted_applied'):
        return ''
    x = summary.get('exempted_count', 0)
    remaining = summary.get('remaining_count', result.anomaly_count)
    return f'排除了 {x} 个豁免名单中的产品后得到此结果（剩余异常 {remaining} 条）'
