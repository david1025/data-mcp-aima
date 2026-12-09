#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
packing_price_utils - 打包价（同义：费前业绩比较基准）共享工具模块（v1.2）

版本: v1.2.0
创建日期: 2026-09-11
最后更新: 2026-09-24

打包价口径（同义：费前业绩比较基准；≠ 投资回报率）：
  打包价 = 业绩比较基准 + 固定管理费 + 托管费 + 销售费

  - 打包价下限（%） = 业绩比较基准下限（%） + 固定管理费（%） + 托管费（%） + 销售费（%）
  - 打包价中枢（%） = 业绩比较基准中枢（%） + 固定管理费（%） + 托管费（%） + 销售费（%）
  - 打包价上限（%） = 业绩比较基准上限（%） + 固定管理费（%） + 托管费（%） + 销售费（%）

口径说明：
  1. 单位一致：业绩比较基准下限/中枢/上限与固定费率字段均为"数据带%"
     （例：10 代表 10%），四者直接相加，结果同为百分比口径（%）。
  2. 三费固定为「固定管理费 + 托管费 + 销售费」，不含认购费/申购费/
     赎回费/其他费用。
  3. 缺值语义（遵循《数据提取规范》"禁止空值填充原则"）：四要素（基准 +
     三费）任一缺失或不可数值化 → 该项打包价无源可算，返回空（不按 0 填充）；
     三者（下限/中枢/上限）各算各的。
  4. 无上下限的基准类型（R076 法定为空：单一/范围指数型、单一/范围利率型、
     不设置、未披露）→ 对应打包价下限/上限为空；中枢亦为空。

数据源：
  - 业绩比较基准下限/中枢/上限：
      lh_dc_wealth_benchmark_summary.benchmark_min / benchmark_middle / benchmark_max
  - 固定管理费/托管费/销售费：
      lh_dc_wealth_commision_charge.fixed_management_fee / custody_fee / sales_fee

依据：基础常识定期更新文档 §十一「打包价口径」、《数据提取规范》规范 40.9、
      R090（打包价计算一致性检查）。
"""

from typing import Optional, List, Dict, Union

import pandas as pd

__version__ = '1.2.0'

__all__ = [
    'PACKING_PRICE_BOUNDS',
    'PACKING_PRICE_FEE_COMPONENTS',
    'PACKING_PRICE_FEE_COMPONENTS_CN_ALIAS',
    'BENCHMARK_BOUND_FIELD_CANDIDATES',
    'PACKING_PRICE_COLUMNS',
    'PACKING_PRICE_TOLERANCE',
    'PACKING_PRICE_BOUND_CANONICAL',
    'CONFIRM_ITEM_PACKING_PRICE',
    'compute_packing_price',
    'compute_packing_price_bounds',
    'add_packing_price_columns',
    'parse_packing_price_export',
    'get_packing_price_export_choice',
    'is_packing_price_export_requested',
    'require_packing_price_export',
    'load_fee_components_by_sub_id',
    'load_benchmark_bounds_by_sub_id',
    'enrich_packing_price',
]

# 打包价三档（口径顺序固定：下限 → 中枢 → 上限）
PACKING_PRICE_BOUNDS = ('下限', '中枢', '上限')

# 打包价三费组成（口径顺序固定：固定管理费 + 托管费 + 销售费）
PACKING_PRICE_FEE_COMPONENTS = ['fixed_management_fee', 'custody_fee', 'sales_fee']

# 三费中文列名兼容（如果调用方传入中文重命名后的列）
PACKING_PRICE_FEE_COMPONENTS_CN_ALIAS = {
    'fixed_management_fee': '固定管理费（%）',
    'custody_fee': '托管费（%）',
    'sales_fee': '销售费（%）',
}

# 业绩比较基准三档字段的列名候选（英文优先，兼容中文交付列）
BENCHMARK_BOUND_FIELD_CANDIDATES: Dict[str, List[str]] = {
    '下限': ['benchmark_min', '业绩比较基准下限（%）', '业绩比较基准下限'],
    '中枢': ['benchmark_middle', '业绩比较基准中枢（%）', '业绩比较基准中枢'],
    '上限': ['benchmark_max', '业绩比较基准上限（%）', '业绩比较基准上限'],
}

# 打包价输出列名（三档）
PACKING_PRICE_COLUMNS: Dict[str, str] = {
    '下限': '打包价下限（%）',
    '中枢': '打包价中枢（%）',
    '上限': '打包价上限（%）',
}

# 打包价回算一致性容差（浮点）
PACKING_PRICE_TOLERANCE = 1e-6


# ============================================================
# 数值归一化
# ============================================================

def _to_number(value):
    """数值归一化：可数值化返回 float，否则返回 None（空值/非数值均视为无源）。"""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    try:
        if pd.isna(value):
            return None
    except (ValueError, TypeError):
        pass
    if isinstance(value, str) and value.strip() in ('', 'nan', 'NaN', 'None'):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# ============================================================
# 打包价计算
# ============================================================

def compute_packing_price(benchmark_value,
                          fixed_management_fee,
                          custody_fee,
                          sales_fee) -> Optional[float]:
    """计算单项打包价 = 业绩比较基准（某档） + 固定管理费 + 托管费 + 销售费。

    口径：
      - 四要素（基准 + 三费）任一缺失或不可数值化 → 返回 None（无源可算，不按 0 填充）；
      - 四要素均可数值化 → 求和，保留 4 位小数。

    Args:
        benchmark_value: 业绩比较基准（下限/中枢/上限之一），"数据带%"口径（10 代表 10%）
        fixed_management_fee: 固定管理费（%）
        custody_fee: 托管费（%）
        sales_fee: 销售费（%）

    Returns:
        float | None: 打包价（百分比口径，保留 4 位小数）；任一要素无源时返回 None
    """
    parts = [
        _to_number(benchmark_value),
        _to_number(fixed_management_fee),
        _to_number(custody_fee),
        _to_number(sales_fee),
    ]
    if any(p is None for p in parts):
        return None
    return round(float(sum(parts)), 4)


def compute_packing_price_bounds(row: Union[pd.Series, dict],
                                 benchmark_cols: Optional[Dict[str, str]] = None,
                                 fee_cols: Optional[List[str]] = None) -> Dict[str, Optional[float]]:
    """对单行计算打包价下限/中枢/上限。

    Args:
        row: DataFrame 单行（pd.Series）或字典
        benchmark_cols: {'下限': 列名, '中枢': 列名, '上限': 列名}；缺省时按
            BENCHMARK_BOUND_FIELD_CANDIDATES 自动探测
        fee_cols: [固定管理费列名, 托管费列名, 销售费列名]；缺省时按英文/中文候选探测

    Returns:
        dict: {'下限': float|None, '中枢': float|None, '上限': float|None}
    """
    bench = benchmark_cols or _resolve_benchmark_cols(row)
    fees = fee_cols or _resolve_fee_cols(row)

    if fees is None:
        return {b: None for b in PACKING_PRICE_BOUNDS}

    f_fixed, f_custody, f_sales = fees
    result: Dict[str, Optional[float]] = {}
    for bound in PACKING_PRICE_BOUNDS:
        col = bench.get(bound)
        bench_val = _get_value(row, col) if col else None
        result[bound] = compute_packing_price(
            bench_val,
            _get_value(row, f_fixed),
            _get_value(row, f_custody),
            _get_value(row, f_sales),
        )
    return result


def add_packing_price_columns(df: pd.DataFrame,
                              benchmark_cols: Optional[Dict[str, str]] = None,
                              fee_cols: Optional[List[str]] = None,
                              output_cols: Optional[Dict[str, str]] = None,
                              use_cn_columns: bool = False) -> pd.DataFrame:
    """为 DataFrame 追加打包价下限/中枢/上限三列（统一入口）。

    行为：
      - 基准列：按 benchmark_cols 显式指定，否则按英文/中文候选自动探测；
        缺失的档位不产出该列（保持 DataFrame 不新增空列）。
      - 三费列：按 fee_cols 显式指定，否则按英文（use_cn_columns=False）或
        中文（use_cn_columns=True）候选自动探测；三费任一列缺失时全部档位返回空。
      - 不修改入参，返回新 DataFrame。

    Args:
        df: 输入 DataFrame（应含业绩比较基准与固定管理/托管/销售费列）
        benchmark_cols: 基准三档列名映射（可选）
        fee_cols: 三费列名（可选）
        output_cols: 输出列名映射（可选，默认 PACKING_PRICE_COLUMNS）
        use_cn_columns: 三费列是否使用中文列名（默认 False）

    Returns:
        pd.DataFrame: 追加了打包价列的新 DataFrame

    Raises:
        ValueError: df 非 DataFrame

    使用示例：
        df = add_packing_price_columns(df, use_cn_columns=True)
    """
    if not isinstance(df, pd.DataFrame):
        raise ValueError('add_packing_price_columns 需要 pandas.DataFrame 入参')

    out = df.copy()
    out_cols = output_cols or PACKING_PRICE_COLUMNS

    bench_cols = benchmark_cols or _resolve_benchmark_cols(df)
    if use_cn_columns and fee_cols is None:
        fee_cols = [PACKING_PRICE_FEE_COMPONENTS_CN_ALIAS[c]
                    for c in PACKING_PRICE_FEE_COMPONENTS]
    fees = fee_cols or _resolve_fee_cols(df)

    for bound in PACKING_PRICE_BOUNDS:
        bench_col = bench_cols.get(bound)
        if bench_col is None or bench_col not in out.columns:
            continue
        out_col = out_cols[bound]
        if fees is None or any(c not in out.columns for c in fees):
            out[out_col] = None
            continue
        f_fixed, f_custody, f_sales = fees
        out[out_col] = [
            compute_packing_price(
                row.get(bench_col),
                row.get(f_fixed),
                row.get(f_custody),
                row.get(f_sales),
            )
            for _, row in out.iterrows()
        ]
    return out


# ============================================================
# 列名探测辅助
# ============================================================

def _get_value(row: Union[pd.Series, dict], col):
    """从行/字典取值；列名为空返回 None。"""
    if col is None:
        return None
    if isinstance(row, pd.Series):
        return row.get(col)
    return row.get(col) if isinstance(row, dict) else None


def _has_col(container, col: str) -> bool:
    """判断列是否存在（兼容 DataFrame 的 columns 与 Series/dict 的索引/键）。"""
    if isinstance(container, pd.DataFrame):
        return col in container.columns
    if isinstance(container, pd.Series):
        return col in container.index
    if isinstance(container, dict):
        return col in container
    return False


def _resolve_benchmark_cols(container) -> Dict[str, str]:
    """按候选顺序探测业绩比较基准三档列名，返回 {档位: 列名}（可能不含某档）。"""
    resolved: Dict[str, str] = {}
    for bound, candidates in BENCHMARK_BOUND_FIELD_CANDIDATES.items():
        for c in candidates:
            if _has_col(container, c):
                resolved[bound] = c
                break
    return resolved


def _resolve_fee_cols(container) -> Optional[List[str]]:
    """探测三费列名（英文优先，回退中文）；任一档缺失返回 None。"""
    cols: List[str] = []
    for en in PACKING_PRICE_FEE_COMPONENTS:
        cn = PACKING_PRICE_FEE_COMPONENTS_CN_ALIAS[en]
        if _has_col(container, en):
            cols.append(en)
        elif _has_col(container, cn):
            cols.append(cn)
        else:
            return None
    return cols


# ============================================================
# 确认项：是否导出打包价（用户按需确认，默认不导出）
# ============================================================
# 打包价为**可选派生字段**：挂靠「业绩比较基准」/「固定费率」主题导出。
# 导出前必须由用户确认是否需要追加（确认项「是否导出打包价」）。
# 仅当用户**主动确认=是**（source='user'）时，导出侧才追加打包价三列；
# 未确认 / 否 / batch 预置 → 不追加（向后兼容，不影响既有导出）。
# 依据：《数据提取规范》规范 40.9、《基础常识定期更新文档》§十一。

CONFIRM_ITEM_PACKING_PRICE = '是否导出打包价'

# 业绩比较基准三档 <-> 库字段（canonical）
PACKING_PRICE_BOUND_CANONICAL = {
    '下限': 'benchmark_min',
    '中枢': 'benchmark_middle',
    '上限': 'benchmark_max',
}

# 数据源表 / 费率来源类型
FEE_TABLE = 'lh_dc_wealth_commision_charge'
FEE_SOURCE_ADJUSTMENT = 2   # 费率调整
FEE_SOURCE_DISCLOSURE = 1   # 说明书费率
BENCHMARK_SUMMARY_TABLE = 'lh_dc_wealth_benchmark_summary'


def parse_packing_price_export(label) -> Optional[bool]:
    """解析『是否导出打包价』确认项取值 → bool（无法识别返回 None）。

    兼容选项原文（如"①是（追加…）"/"②否（默认…）"）与直接取值（是/否/导出/不导出）。
    """
    text = str(label or '').strip()
    if not text:
        return None
    if '否' in text or '不导出' in text or '不追加' in text:
        return False
    if '是' in text or '导出' in text or '追加' in text:
        return True
    return None


def get_packing_price_export_choice() -> Optional[bool]:
    """读取『是否导出打包价』的**用户主动确认**取值。

    仅认 source='user'（AskUserQuestion 主动确认）；未确认 / batch / default /
    programmatic → None（视为未确认，默认不追加）。

    Returns:
        True/False = 用户已确认；None = 未由用户主动确认。
    """
    try:
        from confirmation_status import get_records, is_item_active_confirmed
    except ImportError:
        return None
    if not is_item_active_confirmed(CONFIRM_ITEM_PACKING_PRICE):
        return None
    rec = get_records().get(CONFIRM_ITEM_PACKING_PRICE)
    return parse_packing_price_export(getattr(rec, 'value', ''))


def is_packing_price_export_requested() -> bool:
    """用户是否已主动确认「导出打包价=是」；其余情况一律返回 False（默认不追加）。"""
    return get_packing_price_export_choice() is True


def require_packing_price_export(requested: bool) -> bool:
    """打包价追加门禁：核验用户确认与实现一致。

    - requested=True：要求『是否导出打包价』已由用户**主动确认=是**
      （AskUserQuestion + user_confirmation_context 内注册 source='user'）；
      未确认 / 确认为否 / 与实现不符 → RuntimeError 阻断。
    - requested=False：不追加，不做要求（向后兼容）。

    Args:
        requested: 本次代码是否将追加打包价列

    Returns:
        bool: 放行时返回 True（requested=False 时返回 False）

    Raises:
        RuntimeError: requested=True 但用户未主动确认=是。
        ImportError 场景（非 AI 人工终端，无 confirmation_status）不阻断。
    """
    if not requested:
        return False
    try:
        from confirmation_status import get_records, is_item_active_confirmed
    except ImportError:
        return True
    if not is_item_active_confirmed(CONFIRM_ITEM_PACKING_PRICE):
        raise RuntimeError(
            f'打包价追加门禁拦截：追加打包价前必须由用户通过 AskUserQuestion '
            f'确认「{CONFIRM_ITEM_PACKING_PRICE}」，并在 user_confirmation_context 内以 '
            f'source="user" 注册（register_active_user_confirmed）。'
        )
    rec = get_records().get(CONFIRM_ITEM_PACKING_PRICE)
    confirmed = parse_packing_price_export(getattr(rec, 'value', ''))
    if confirmed is not True:
        raise RuntimeError(
            f'打包价追加门禁拦截：用户确认「{CONFIRM_ITEM_PACKING_PRICE}」为否/无法识别，'
            f'不应追加打包价列（实现 requested=True 与确认不一致）。'
        )
    return True


# ============================================================
# 按 sub_id 从库补全基准 / 三费（导出入参与库联查）
# ============================================================

def load_fee_components_by_sub_id(db, sub_ids, as_of_date=None,
                                  fee_type: str = 'adjustment',
                                  wanted: Optional[List[str]] = None,
                                  use_log=None) -> pd.DataFrame:
    """按 sub_id 取三费（固定管理费/托管费/销售费）。

    口径：
      - fee_type='adjustment'（默认）：取 source_type=2 的费率调整记录；
        给 as_of_date 时仅取 `fee_date <= as_of_date`，每 sub_id 取 fee_date 最大者；
        该 sub_id 无调整记录时**回退** source_type=1（说明书费率）。
      - fee_type='disclosure'：仅取 source_type=1（说明书费率，fee_date 为空）。

    Args:
        db: CMyDb 数据库连接
        sub_ids: 子产品 ID 列表
        as_of_date: 统计日期（时点口径；None = 不限日期取最新）
        fee_type: 'adjustment'（默认）/ 'disclosure'
        wanted: 需返回的费率列（默认三费）
        use_log: 日志对象

    Returns:
        DataFrame: 列 = ['sub_id'] + wanted（每 sub_id 至多一行）
    """
    from data_extraction_utils import query_by_sub_ids

    wanted = list(wanted or PACKING_PRICE_FEE_COMPONENTS)
    sub_ids = [str(s) for s in (sub_ids or []) if s]
    empty = pd.DataFrame(columns=['sub_id'] + wanted)
    if not sub_ids:
        return empty

    cols = 'sub_id, fee_date, ' + ', '.join(f'`{c}`' for c in wanted)

    def _fetch(source_type: int, target_sub_ids: List[str], with_date: bool) -> pd.DataFrame:
        where = f'valid = 1 AND source_type = {source_type}'
        if with_date and as_of_date:
            where += f" AND fee_date <= '{as_of_date}'"
        df = query_by_sub_ids(db, FEE_TABLE, target_sub_ids,
                              extra_cols=cols, where=where, use_log=use_log)
        if df is None or df.empty:
            return empty.copy()
        df = df.copy()
        df['__fee_date__'] = pd.to_datetime(df.get('fee_date'), errors='coerce')
        df = df.sort_values(['sub_id', '__fee_date__'],
                            ascending=[True, False], na_position='last')
        df = df.drop_duplicates(subset=['sub_id'], keep='first')
        return df[['sub_id'] + wanted]

    if fee_type == 'disclosure':
        out = _fetch(FEE_SOURCE_DISCLOSURE, sub_ids, with_date=False)
    else:
        adj = _fetch(FEE_SOURCE_ADJUSTMENT, sub_ids, with_date=True)
        got = set(adj['sub_id'].astype(str)) if not adj.empty else set()
        missing = [s for s in sub_ids if s not in got]
        parts = [adj]
        if missing:
            parts.append(_fetch(FEE_SOURCE_DISCLOSURE, missing, with_date=False))
        out = pd.concat([p for p in parts if not p.empty], ignore_index=True) \
            if any(not p.empty for p in parts) else empty.copy()

    if out.empty:
        return empty
    return out[['sub_id'] + wanted].reset_index(drop=True)


def load_benchmark_bounds_by_sub_id(db, sub_ids, as_of_date=None,
                                    wanted: Optional[List[str]] = None,
                                    use_log=None) -> pd.DataFrame:
    """按 sub_id 取业绩比较基准三档（每产品"生效"基准唯一化，K4）。

    实现复用 benchmark_utils.select_effective_benchmark_per_product；
    给 as_of_date 时按"统计时点生效"口径收敛，否则取"最新生效"。

    Args:
        db: CMyDb 数据库连接
        sub_ids: 子产品 ID 列表
        as_of_date: 统计日期（None = 最新生效）
        wanted: 需返回的基准列（canonical：benchmark_min/middle/max）
        use_log: 日志对象

    Returns:
        DataFrame: 列 = ['sub_id'] + wanted（每 sub_id 至多一行）
    """
    import benchmark_utils as bu
    from data_extraction_utils import query_by_sub_ids

    wanted = list(wanted or list(PACKING_PRICE_BOUND_CANONICAL.values()))
    sub_ids = [str(s) for s in (sub_ids or []) if s]
    empty = pd.DataFrame(columns=['sub_id'] + wanted)
    if not sub_ids:
        return empty

    cols = ('sub_id, benchmark_start_date, benchmark_end_date, id, '
            'benchmark_min, benchmark_middle, benchmark_max')
    df = query_by_sub_ids(db, BENCHMARK_SUMMARY_TABLE, sub_ids,
                          extra_cols=cols, where='valid = 1', use_log=use_log)
    if df is None or df.empty:
        return empty
    df = bu.select_effective_benchmark_per_product(df, as_of_date=as_of_date)
    keep = ['sub_id'] + [c for c in wanted if c in df.columns]
    return df[keep].reset_index(drop=True)


def enrich_packing_price(df: pd.DataFrame, db, sub_id_col: Optional[str] = None,
                         as_of_date: Optional[str] = None,
                         fee_type: str = 'adjustment',
                         use_log=None) -> pd.DataFrame:
    """为含 sub_id 的 df 追加打包价下限/中枢/上限三列。

    - df 已含的基准/三费列优先使用；缺失侧按 sub_id 从库补全后再计算；
    - 不修改入参；返回新 DataFrame（原列保留，打包价三列追加末尾）。

    Args:
        df: 含「子产品ID」或 sub_id 的 DataFrame（如业绩比较基准/固定费率导出底稿）
        db: CMyDb 数据库连接
        sub_id_col: sub_id 列名（None = 自动探测「子产品ID」/ sub_id）
        as_of_date: 统计日期（时点口径；None = 最新生效/最新调整）
        fee_type: 三费口径 'adjustment'（默认）/ 'disclosure'
        use_log: 日志对象

    Returns:
        pd.DataFrame: 追加了「打包价下限（%）」「打包价中枢（%）」「打包价上限（%）」的新 DataFrame

    Raises:
        ValueError: df 非 DataFrame 或缺少 sub_id 列。
    """
    if not isinstance(df, pd.DataFrame):
        raise ValueError('enrich_packing_price 需要 pandas.DataFrame 入参')
    src_sub = sub_id_col or _resolve_col_name(df, ['子产品ID', 'sub_id'])
    if src_sub is None:
        raise ValueError('enrich_packing_price 需要 df 含「子产品ID」或 sub_id 列')

    work = df.copy()
    work['__packing_sub_id__'] = work[src_sub].astype(str)
    sub_ids = sorted(set(work['__packing_sub_id__'].tolist()))

    # 1) 基准三档：优先复用 df 已有列，缺失侧按 sub_id 补全
    missing_bounds: List[str] = []
    for bound in PACKING_PRICE_BOUNDS:
        canon = PACKING_PRICE_BOUND_CANONICAL[bound]
        col = _resolve_col_name(work, [canon] + BENCHMARK_BOUND_FIELD_CANDIDATES[bound])
        if col is None:
            missing_bounds.append(canon)
        elif col != canon:
            work[canon] = work[col]
    if missing_bounds:
        bench = load_benchmark_bounds_by_sub_id(db, sub_ids, as_of_date,
                                                wanted=missing_bounds, use_log=use_log)
        bmap = bench.drop_duplicates(subset=['sub_id']) if not bench.empty else bench
        if not bmap.empty:
            bmap = bmap.set_index(bmap['sub_id'].astype(str))
        for canon in missing_bounds:
            work[canon] = (work['__packing_sub_id__'].map(bmap[canon])
                           if (not bmap.empty and canon in bmap.columns) else None)

    # 2) 三费：优先复用 df 已有列，缺失侧按 sub_id 补全
    missing_fees: List[str] = []
    for canon in PACKING_PRICE_FEE_COMPONENTS:
        col = _resolve_col_name(work, [canon, PACKING_PRICE_FEE_COMPONENTS_CN_ALIAS[canon]])
        if col is None:
            missing_fees.append(canon)
    if missing_fees:
        fees = load_fee_components_by_sub_id(db, sub_ids, as_of_date,
                                             fee_type=fee_type, wanted=missing_fees,
                                             use_log=use_log)
        fmap = fees.drop_duplicates(subset=['sub_id']) if not fees.empty else fees
        if not fmap.empty:
            fmap = fmap.set_index(fmap['sub_id'].astype(str))
        for canon in missing_fees:
            work[canon] = (work['__packing_sub_id__'].map(fmap[canon])
                           if (not fmap.empty and canon in fmap.columns) else None)

    work = add_packing_price_columns(work)
    return work.drop(columns=['__packing_sub_id__'], errors='ignore')


def _resolve_col_name(container, candidates: List[str]) -> Optional[str]:
    """按候选顺序返回第一个实际存在的列名；均不存在返回 None。"""
    for c in candidates:
        if _has_col(container, c):
            return c
    return None


# ============================================================
# 单元测试（直接运行本文件可执行）
# ============================================================

def _run_self_tests() -> bool:
    """自检函数：验证打包价计算逻辑正确性。"""
    print('=' * 70)
    print('打包价（同义：费前业绩比较基准）计算单元测试')
    print('=' * 70)

    passed = 0
    failed = 0

    def _check(name, got, expected):
        nonlocal passed, failed
        if expected is None:
            ok = got is None
        elif got is None:
            ok = False
        else:
            ok = abs(got - expected) < 1e-9
        if ok:
            print(f'  [PASS] {name}: {got}')
            passed += 1
        else:
            print(f'  [FAIL] {name}: {got}, 期望 {expected}')
            failed += 1

    # 1. 正常求和
    _check('用例1 正常求和',
           compute_packing_price(3.5, 0.3, 0.05, 0.2), 4.05)
    # 2. 三费为 0（免费份额）仍可算
    _check('用例2 三费为0',
           compute_packing_price(2.0, 0.0, 0.0, 0.0), 2.0)
    # 3. 三费任一缺失 → 无源可算
    _check('用例3 托管费缺失', compute_packing_price(3.0, 0.3, None, 0.2), None)
    # 4. 基准缺失 → 无源可算
    _check('用例4 基准缺失', compute_packing_price(None, 0.3, 0.05, 0.2), None)
    # 5. 字符串数值
    _check('用例5 字符串数值',
           compute_packing_price('3.0', '0.3', '0.05', '0.2'), 3.55)
    # 6. 非数值 → 无源可算
    _check('用例6 非数值', compute_packing_price(3.0, 'N/A', 0.05, 0.2), None)
    # 7. 空字符串 → 无源可算
    _check('用例7 空字符串', compute_packing_price(3.0, 0.3, '', 0.2), None)
    # 8. 浮点_4位小数
    _check('用例8 小数精度', compute_packing_price(1.11111, 0.12345, 0.06789, 0.22222), 1.5247)

    # 9. DataFrame 批量：中英文列名
    df = pd.DataFrame([
        {'benchmark_min': 3.0, 'benchmark_middle': 3.5, 'benchmark_max': 4.0,
         'fixed_management_fee': 0.3, 'custody_fee': 0.05, 'sales_fee': 0.2},
        {'benchmark_min': 2.0, 'benchmark_middle': 2.5, 'benchmark_max': 3.0,
         'fixed_management_fee': 0.0, 'custody_fee': 0.0, 'sales_fee': 0.0},
    ])
    out = add_packing_price_columns(df)
    got = (
        list(out['打包价下限（%）']),
        list(out['打包价中枢（%）']),
        list(out['打包价上限（%）']),
    )
    expected = ([3.55, 2.0], [4.05, 2.5], [4.55, 3.0])
    if got == expected:
        print(f'  [PASS] 用例9 DataFrame批量: {got}')
        passed += 1
    else:
        print(f'  [FAIL] 用例9 DataFrame批量: {got}, 期望 {expected}')
        failed += 1

    # 10. 中文列名
    df_cn = pd.DataFrame([{
        '业绩比较基准下限（%）': 3.0, '业绩比较基准中枢（%）': 3.5,
        '业绩比较基准上限（%）': 4.0,
        '固定管理费（%）': 0.3, '托管费（%）': 0.05, '销售费（%）': 0.2,
    }])
    out_cn = add_packing_price_columns(df_cn, use_cn_columns=True)
    v = out_cn['打包价中枢（%）'].iloc[0]
    _check('用例10 中文列名', v, 4.05)

    # 11. 缺三费列 → 全部档位为空
    df_no_fee = pd.DataFrame([{
        'benchmark_min': 3.0, 'benchmark_middle': 3.5, 'benchmark_max': 4.0,
    }])
    out_nf = add_packing_price_columns(df_no_fee)
    all_null = all(pd.isna(out_nf[c]).all() for c in PACKING_PRICE_COLUMNS.values())
    if all_null:
        print('  [PASS] 用例11 缺三费列: 各档位为空')
        passed += 1
    else:
        print('  [FAIL] 用例11 缺三费列: 未按空值处理')
        failed += 1

    print()
    print('=' * 70)
    print(f'测试结果：{passed} 个通过，{failed} 个失败')
    print('=' * 70)
    return failed == 0


if __name__ == '__main__':
    import sys
    sys.exit(0 if _run_self_tests() else 1)
