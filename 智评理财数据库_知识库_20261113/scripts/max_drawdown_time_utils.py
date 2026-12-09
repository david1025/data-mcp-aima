#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
max_drawdown_time_utils - 最大回撤时间衍生字段：回撤持续时间 / 回撤修复时间

版本: v1.0.0
创建日期: 2026-09-22
最后更新: 2026-09-22

职责：
  承接「最大回撤持续时间」「最大回撤修复时间」两类衍生字段的通用计算。
  两类字段**不落库**，由最大回撤时间表的三个日期派生（单位：自然日天数）：

    最大回撤持续时间（天） = 最大回撤结束日期 − 最大回撤开始日期
    最大回撤修复时间（天） = 最大回撤修复日期 − 最大回撤结束日期

  支持两套口径（由注册表驱动、可持续扩展）：
    1. 统计周期口径（stats）——数据源 `lh_dc_wealth_max_drawdown_time_{年份}`
       （年份分表 2019 ~ 2027，业务主键 sub_id + calculate_date；
        每个时间窗口一组 {前缀}_max_drawdown_start_date / _end_date / _fix_date）。
    2. 投资周期口径（period）——数据源 `lh_dc_wealth_open_period_max_drawdown`
       （业务主键 sub_id + period_start_date + period_end_date；
        单组 period_max_drawdown_start_date / _end_date / _fix_date）。

设计要点：
  1. 纯函数优先：天数计算 / 列名生成 / DataFrame 附加列均与数据库解耦，便于单元测试与复用。
  2. 注册表驱动：时间窗口在此登记，新增窗口只需加一条注册项，无需改调用方。
  3. 与净值指标计算共享口径：时间窗口中文标签复用 net_value_metric_utils.TIME_WINDOW_PREFIX，
     回撤时间表名/日期列名与 net_value_metric_utils 注册保持一致，避免口径漂移。
  4. 缺值与异常口径（遵循"禁止空值填充原则"）：
       - 起点/终点任缺 → 持续时间为空；终点/修复日任缺（含未修复）→ 修复时间为空；
       - 修复日期早于结束日期、结束日期早于开始日期 → 属底层数据异常，输出为空（不臆造）。

接口速览：
  DRAWDOWN_CALIBER_STATS / DRAWDOWN_CALIBER_PERIOD     # 口径常量
  STATS_DRAWDOWN_TIME_TABLE / PERIOD_DRAWDOWN_TIME_TABLE  # 源表（模板/表名）
  DRAWDOWN_TIME_WINDOWS                                # 注册表（窗口 → 口径）
  DRAWDOWN_DURATION_COLUMN_TEMPLATE / _RECOVERY_COLUMN_TEMPLATE  # 列名模板
  days_between(start, end)                             # 自然日差（纯函数）
  max_drawdown_duration_days(start_date, end_date)     # 最大回撤持续时间（天）
  max_drawdown_recovery_days(end_date, fix_date)       # 最大回撤修复时间（天）
  compute_drawdown_time_metrics(start, end, fix)       # 返回 (持续时间, 修复时间)
  resolve_date_columns(window, caliber=None)           # 窗口 → 三个日期列名
  duration_column_name(window) / recovery_column_name(window)  # 中文列名
  add_drawdown_time_columns(df, windows=None, ...)     # 给含日期列的 DataFrame 追加时长列
  fetch_stats_drawdown_time_records(...)               # 取统计周期回撤时间记录
  fetch_period_drawdown_time_records(...)              # 取投资周期回撤时间记录
  build_drawdown_time_map(...)                         # sub_id → {窗口: {start,end,fix}}
  build_drawdown_time_columns(...)                     # sub_id → DataFrame（时长列）
"""

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Tuple

import datetime

import pandas as pd

# 统一引导：scripts/ 根目录模块导入共享模块前必须经 kb_path 引导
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

# 复用净值指标计算的时间窗口中文标签常量，保证窗口命名一致
try:
    from net_value_metric_utils import (
        TIME_WINDOW_PREFIX,
        MAX_DRAWDOWN_TIME_TABLE_TEMPLATE,
        PERIOD_MAX_DRAWDOWN_TIME_TABLE,
        DRAWDOWN_TIME_DATE_SUFFIXES,
    )
except Exception:  # pragma: no cover - 防御式降级
    TIME_WINDOW_PREFIX = {}
    MAX_DRAWDOWN_TIME_TABLE_TEMPLATE = 'lh_dc_wealth_max_drawdown_time_{year}'
    PERIOD_MAX_DRAWDOWN_TIME_TABLE = 'lh_dc_wealth_open_period_max_drawdown'
    DRAWDOWN_TIME_DATE_SUFFIXES = {
        'start': 'max_drawdown_start_date',
        'end': 'max_drawdown_end_date',
        'fix': 'max_drawdown_fix_date',
    }

__version__ = '1.0.0'


# ============================================================
# 1. 口径常量与源表
# ============================================================

DRAWDOWN_CALIBER_STATS = 'stats'      # 统计周期口径：按统计窗口，年份分表
DRAWDOWN_CALIBER_PERIOD = 'period'    # 投资周期口径：按开放（投资）周期

# 统计周期回撤时间表（年份分表，SQL 引用须用具体年份表名，如 _2026）
STATS_DRAWDOWN_TIME_TABLE = MAX_DRAWDOWN_TIME_TABLE_TEMPLATE
# 投资周期回撤时间表（单表）
PERIOD_DRAWDOWN_TIME_TABLE = PERIOD_MAX_DRAWDOWN_TIME_TABLE

# 统计周期：三日期列后缀（需拼窗口前缀），与 net_value_metric_utils 注册一致
STATS_DRAWDOWN_DATE_SUFFIX = DRAWDOWN_TIME_DATE_SUFFIXES
# 投资周期：三日期列完整列名（表内唯一一组，不带窗口前缀）
PERIOD_DRAWDOWN_DATE_COLUMNS = {
    'start': 'period_max_drawdown_start_date',
    'end': 'period_max_drawdown_end_date',
    'fix': 'period_max_drawdown_fix_date',
}

# 三日期维度的固定键顺序（开始 / 结束 / 修复）
DRAWDOWN_DATE_KINDS = ('start', 'end', 'fix')

# 年份分表范围
DRAWDOWN_TIME_YEAR_MIN = 2019
DRAWDOWN_TIME_YEAR_MAX = 2027

# 中文列名模板（自然日天数，带"（天）"单位后缀，与统计侧列名单位规范一致）
DRAWDOWN_DURATION_COLUMN_TEMPLATE = '{cn}最大回撤持续时间（天）'
DRAWDOWN_RECOVERY_COLUMN_TEMPLATE = '{cn}最大回撤修复时间（天）'

# 投资周期窗口中文标签（不在 TIME_WINDOW_PREFIX 内，单独登记）
PERIOD_WINDOW_CN = '投资周期'


# ============================================================
# 2. 注册表：最大回撤时间窗口 → 口径
# ============================================================

@dataclass(frozen=True)
class DrawdownTimeWindow:
    """一个最大回撤时间窗口的口径定义。"""
    window: str       # 数据库窗口前缀（投资周期为 'period'）
    caliber: str      # DRAWDOWN_CALIBER_STATS / DRAWDOWN_CALIBER_PERIOD


# 统计周期窗口（与最大回撤主表时间窗口一致；中文标签取自 TIME_WINDOW_PREFIX）
STATS_DRAWDOWN_WINDOWS: Tuple[str, ...] = (
    'seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
    'three_year', 'this_month', 'this_quarter', 'this_year', 'establishment',
)

# 全量注册表：窗口 → 口径定义
DRAWDOWN_TIME_WINDOWS: Dict[str, DrawdownTimeWindow] = {
    w: DrawdownTimeWindow(w, DRAWDOWN_CALIBER_STATS) for w in STATS_DRAWDOWN_WINDOWS
}
DRAWDOWN_TIME_WINDOWS['period'] = DrawdownTimeWindow('period', DRAWDOWN_CALIBER_PERIOD)

# 默认窗口集合
DEFAULT_STATS_WINDOWS: Tuple[str, ...] = STATS_DRAWDOWN_WINDOWS
DEFAULT_PERIOD_WINDOWS: Tuple[str, ...] = ('period',)


def window_cn(window: str) -> str:
    """获取窗口的中文标签；'period' 单独返回"投资周期"，其余回退 TIME_WINDOW_PREFIX。"""
    if window == 'period':
        return PERIOD_WINDOW_CN
    return TIME_WINDOW_PREFIX.get(window, window)


def resolve_caliber(window: str, caliber: Optional[str] = None) -> str:
    """解析窗口所属口径；显式传入 caliber 时优先，未登记窗口回退 stats。"""
    if caliber in (DRAWDOWN_CALIBER_STATS, DRAWDOWN_CALIBER_PERIOD):
        return caliber
    w = DRAWDOWN_TIME_WINDOWS.get(window)
    if w is not None:
        return w.caliber
    return DRAWDOWN_CALIBER_STATS


# ============================================================
# 3. 纯函数：自然日天数与两时长指标
# ============================================================

def _to_date(value) -> Optional[datetime.date]:
    """把任意日期/字符串/缺失值统一为 datetime.date；缺失返回 None。"""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    try:
        ts = pd.to_datetime(value)
    except Exception:
        return None
    if pd.isna(ts):
        return None
    return ts.date()


def days_between(start, end) -> Optional[int]:
    """返回 end − start 的自然日天数；任一端缺失返回 None。"""
    s = _to_date(start)
    e = _to_date(end)
    if s is None or e is None:
        return None
    return (e - s).days


def max_drawdown_duration_days(start_date, end_date) -> Optional[int]:
    """最大回撤持续时间（天）= 最大回撤结束日期 − 最大回撤开始日期（自然日）。

    口径：
      - 起点 / 终点任一缺失 → None；
      - 结束日期早于开始日期（异常）→ None（不臆造负值）。
    """
    delta = days_between(start_date, end_date)
    if delta is None or delta < 0:
        return None
    return delta


def max_drawdown_recovery_days(end_date, fix_date) -> Optional[int]:
    """最大回撤修复时间（天）= 最大回撤修复日期 − 最大回撤结束日期（自然日）。

    口径：
      - 终点 / 修复日期任一缺失（含尚未修复）→ None；
      - 修复日期早于结束日期（异常）→ None（不臆造负值）。
    """
    delta = days_between(end_date, fix_date)
    if delta is None or delta < 0:
        return None
    return delta


def compute_drawdown_time_metrics(start_date, end_date, fix_date) -> Tuple[Optional[int], Optional[int]]:
    """由三日期一次性派生 (最大回撤持续时间, 最大回撤修复时间)，单位：自然日天数。"""
    return (
        max_drawdown_duration_days(start_date, end_date),
        max_drawdown_recovery_days(end_date, fix_date),
    )


# ============================================================
# 4. 列名与日期列定位
# ============================================================

def resolve_date_columns(window: str, caliber: Optional[str] = None) -> Dict[str, str]:
    """返回窗口对应的三日期列名映射 {start/end/fix: 列名}。

    - 统计周期：拼窗口前缀，如 month → month_max_drawdown_start_date；
    - 投资周期：表内单组固定列名 period_max_drawdown_start_date / _end_date / _fix_date。
    """
    cal = resolve_caliber(window, caliber)
    if cal == DRAWDOWN_CALIBER_PERIOD:
        return dict(PERIOD_DRAWDOWN_DATE_COLUMNS)
    prefix = f'{window}_' if window else ''
    return {kind: f'{prefix}{suffix}' for kind, suffix in STATS_DRAWDOWN_DATE_SUFFIX.items()}


def duration_column_name(window: str) -> str:
    """最大回撤持续时间列中文名（带"（天）"后缀）。"""
    return DRAWDOWN_DURATION_COLUMN_TEMPLATE.format(cn=window_cn(window))


def recovery_column_name(window: str) -> str:
    """最大回撤修复时间列中文名（带"（天）"后缀）。"""
    return DRAWDOWN_RECOVERY_COLUMN_TEMPLATE.format(cn=window_cn(window))


def resolve_table_name(window: str, year: Optional[int] = None,
                       caliber: Optional[str] = None) -> str:
    """返回窗口对应的回撤时间表名（统计周期需给年份；投资周期忽略年份）。"""
    cal = resolve_caliber(window, caliber)
    if cal == DRAWDOWN_CALIBER_PERIOD:
        return PERIOD_DRAWDOWN_TIME_TABLE
    if year is None:
        raise ValueError('统计周期回撤时间表为年份分表，year 不可为空')
    return STATS_DRAWDOWN_TIME_TABLE.format(year=int(year))


# ============================================================
# 5. DataFrame 附加列（纯函数，与数据库解耦）
# ============================================================

def add_drawdown_time_columns(df: pd.DataFrame, windows: Optional[Iterable[str]] = None,
                              caliber: Optional[str] = None,
                              date_columns: Optional[Dict[str, Dict[str, str]]] = None,
                              inplace: bool = False) -> pd.DataFrame:
    """给含回撤三日期列的 DataFrame 追加"持续时间（天）/修复时间（天）"两列。

    参数:
      df: 含日期列的 DataFrame（行 = sub_id×统计日 等）
      windows: 需要处理的窗口列表；None 时取 df 中可解析的全部注册窗口
      caliber: 强制口径（None 时按窗口注册表判定）
      date_columns: 自定义日期列名映射 {window: {start/end/fix: 实际列名}}；
                    未提供时按 resolve_date_columns(window, caliber) 取默认列名
      inplace: True 时原地修改，False 时返回副本

    返回:
      追加了时长列后的 DataFrame；某窗口三日期列缺失时跳过该窗口（不报错）。
    """
    out = df if inplace else df.copy()
    if windows is None:
        windows = [w for w in DRAWDOWN_TIME_WINDOWS if _has_any_date_column(out, w, caliber, date_columns)]
    for window in windows:
        cols = (date_columns or {}).get(window) or resolve_date_columns(window, caliber)
        start_c, end_c, fix_c = cols.get('start'), cols.get('end'), cols.get('fix')
        if end_c is None or (start_c not in out.columns and fix_c not in out.columns):
            continue
        if start_c in out.columns and end_c in out.columns:
            out[duration_column_name(window)] = [
                max_drawdown_duration_days(s, e)
                for s, e in zip(out[start_c], out[end_c])
            ]
        if end_c in out.columns and fix_c in out.columns:
            out[recovery_column_name(window)] = [
                max_drawdown_recovery_days(e, f)
                for e, f in zip(out[end_c], out[fix_c])
            ]
    return out


def _has_any_date_column(df: pd.DataFrame, window: str, caliber: Optional[str],
                         date_columns: Optional[Dict[str, Dict[str, str]]]) -> bool:
    """判断 df 是否含该窗口的任一回撤日期列（用于自动挑选窗口）。"""
    cols = (date_columns or {}).get(window) or resolve_date_columns(window, caliber)
    return any(c in df.columns for c in cols.values())


# ============================================================
# 6. 数据读取（与数据库解耦，db 为空时返回空结果）
# ============================================================

def _in_list(values) -> str:
    """构造 SQL IN 列表（单引号转义，防止引号破坏）。"""
    return ','.join("'%s'" % str(v).replace("'", "''") for v in values)


def _fetch_rows(db, sql: str) -> List[Any]:
    """执行 SQL 并返回行（兼容 cursor 与 query_all 两种连接对象约定）。"""
    if db is None:
        return []
    if hasattr(db, 'read_data'):
        return db.read_data(sql) or []
    if hasattr(db, 'cursor'):
        db.connect_db()
        db.cursor.execute(sql)
        return db.cursor.fetchall() or []
    if hasattr(db, 'query_all'):
        return db.query_all(sql) or []
    return []


def _row_get(row, key, index_map=None, index=None):
    """兼容 dict / tuple 两种行风格取值。"""
    if isinstance(row, dict):
        return row.get(key)
    if index_map is not None and key in index_map:
        try:
            return row[index_map[key]]
        except (IndexError, TypeError):
            return None
    if index is not None:
        try:
            return row[index]
        except (IndexError, TypeError):
            return None
    return None


def _years_upto(target_year: int) -> List[int]:
    """返回 2019 ~ target_year 的年份分表年份列表。"""
    lo = DRAWDOWN_TIME_YEAR_MIN
    hi = min(max(int(target_year), lo), DRAWDOWN_TIME_YEAR_MAX)
    return list(range(lo, hi + 1))


def fetch_stats_drawdown_time_records(sub_ids: List[str], stats_date, db=None,
                                      windows: Optional[Iterable[str]] = None,
                                      years: Optional[List[int]] = None,
                                      valid_only: bool = True,
                                      latest_per_sub_id: bool = True) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """拉取统计周期口径的回撤三日期记录。

    数据源：`lh_dc_wealth_max_drawdown_time_{年份}`（sub_id + calculate_date）。

    参数:
      sub_ids: 子产品ID列表
      stats_date: 统计日期（取 calculate_date <= stats_date 的最新一条）
      db: 数据库连接（None 时返回空字典）
      windows: 需要读取的窗口（None 取全部统计周期窗口）
      years: 参与追溯的年份（None 自 2019 至统计日期当年）
      valid_only: 是否仅取有效记录（valid=1，默认 True）
      latest_per_sub_id: True 时每个 sub_id 仅保留最新 calculate_date 的一条

    返回:
      {sub_id: {window: {'start':…, 'end':…, 'fix':…}}}
    """
    if not sub_ids:
        return {}
    use_windows = list(windows) if windows else list(STATS_DRAWDOWN_WINDOWS)
    use_windows = [w for w in use_windows if resolve_caliber(w) == DRAWDOWN_CALIBER_STATS]
    if not use_windows:
        return {}

    stats_year = _to_date(stats_date)
    stats_year = stats_year.year if stats_year else datetime.date.today().year
    use_years = years if years else _years_upto(stats_year)

    date_fields = []
    for w in use_windows:
        cols = resolve_date_columns(w)
        date_fields.extend(cols[k] for k in DRAWDOWN_DATE_KINDS)

    select_cols = ', '.join(['sub_id', 'calculate_date'] + date_fields)
    where = [f"sub_id IN ({_in_list(sub_ids)})"]
    if stats_date is not None:
        where.append(f"calculate_date <= '{pd.to_datetime(stats_date).date()}'")
    if valid_only:
        where.append('valid = 1')

    rows: List[Any] = []
    for year in use_years:
        table = STATS_DRAWDOWN_TIME_TABLE.format(year=year)
        sql = f"SELECT {select_cols} FROM {table} WHERE " + ' AND '.join(where)
        try:
            rows.extend(_fetch_rows(db, sql))
        except Exception:
            continue

    return _assemble_stats_records(rows, use_windows, latest_per_sub_id)


def _assemble_stats_records(rows, windows, latest_per_sub_id: bool) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """把统计周期原始行装配为 {sub_id: {window: {start/end/fix}}}（纯函数，便于测试）。"""
    result: Dict[str, Dict[str, Dict[str, Any]]] = {}
    latest: Dict[str, Any] = {}
    for row in rows:
        sub_id = _row_get(row, 'sub_id')
        if sub_id is None:
            continue
        calc = _row_get(row, 'calculate_date')
        if latest_per_sub_id:
            prev = latest.get(sub_id)
            if prev is not None and _to_date(calc) is not None and _to_date(prev) is not None \
                    and _to_date(calc) < _to_date(prev):
                continue
            latest[sub_id] = calc
        per_window: Dict[str, Dict[str, Any]] = {}
        for w in windows:
            cols = resolve_date_columns(w)
            per_window[w] = {k: _row_get(row, cols[k]) for k in DRAWDOWN_DATE_KINDS}
        result[sub_id] = per_window
    return result


def fetch_period_drawdown_time_records(sub_ids: List[str], db=None,
                                       period_end_before=None,
                                       valid_only: bool = True,
                                       latest_per_sub_id: bool = True) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """拉取投资周期口径的回撤三日期记录。

    数据源：`lh_dc_wealth_open_period_max_drawdown`（sub_id + period_start_date + period_end_date）。

    参数:
      sub_ids: 子产品ID列表
      db: 数据库连接（None 时返回空字典）
      period_end_before: 仅取 period_end_date <= 该日期的已完成周期（None 不限）
      valid_only: 是否仅取有效记录（valid=1，默认 True）
      latest_per_sub_id: True 时每个 sub_id 仅保留 period_end_date 最新的一条

    返回:
      {sub_id: {'period': {'start':…, 'end':…, 'fix':…}}}
    """
    if not sub_ids:
        return {}
    cols = PERIOD_DRAWDOWN_DATE_COLUMNS
    select_cols = ', '.join(
        ['sub_id', 'period_start_date', 'period_end_date'] + [cols[k] for k in DRAWDOWN_DATE_KINDS])
    where = [f"sub_id IN ({_in_list(sub_ids)})"]
    if period_end_before is not None:
        where.append(f"period_end_date <= '{pd.to_datetime(period_end_before).date()}'")
    if valid_only:
        where.append('valid = 1')
    sql = f"SELECT {select_cols} FROM {PERIOD_DRAWDOWN_TIME_TABLE} WHERE " + ' AND '.join(where)
    try:
        rows = _fetch_rows(db, sql)
    except Exception:
        rows = []
    return _assemble_period_records(rows, latest_per_sub_id)


def _assemble_period_records(rows, latest_per_sub_id: bool) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """把投资周期原始行装配为 {sub_id: {'period': {start/end/fix}}}（纯函数）。"""
    result: Dict[str, Dict[str, Dict[str, Any]]] = {}
    latest: Dict[str, Any] = {}
    cols = PERIOD_DRAWDOWN_DATE_COLUMNS
    for row in rows:
        sub_id = _row_get(row, 'sub_id')
        if sub_id is None:
            continue
        if latest_per_sub_id:
            pend = _to_date(_row_get(row, 'period_end_date'))
            prev = latest.get(sub_id)
            if prev is not None and pend is not None and prev is not None and pend < prev:
                continue
            latest[sub_id] = pend
        result[sub_id] = {
            'period': {k: _row_get(row, cols[k]) for k in DRAWDOWN_DATE_KINDS}
        }
    return result


def build_drawdown_time_map(sub_ids: List[str], caliber: str = DRAWDOWN_CALIBER_STATS,
                            db=None, stats_date=None, period_end_before=None,
                            windows: Optional[Iterable[str]] = None,
                            years: Optional[List[int]] = None,
                            valid_only: bool = True,
                            latest_per_sub_id: bool = True) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """按口径取数并返回 {sub_id: {window: {'start'/'end'/'fix': 日期}}}。

    caliber='stats' → 走统计周期年份分表；caliber='period' → 走投资周期单表。
    """
    if caliber == DRAWDOWN_CALIBER_PERIOD:
        return fetch_period_drawdown_time_records(
            sub_ids, db=db, period_end_before=period_end_before,
            valid_only=valid_only, latest_per_sub_id=latest_per_sub_id)
    return fetch_stats_drawdown_time_records(
        sub_ids, stats_date=stats_date, db=db, windows=windows, years=years,
        valid_only=valid_only, latest_per_sub_id=latest_per_sub_id)


def build_drawdown_time_columns(sub_ids: List[str], caliber: str = DRAWDOWN_CALIBER_STATS,
                                db=None, stats_date=None, period_end_before=None,
                                windows: Optional[Iterable[str]] = None,
                                years: Optional[List[int]] = None,
                                valid_only: bool = True,
                                latest_per_sub_id: bool = True) -> pd.DataFrame:
    """按口径取数，直接产出以 sub_id 为索引、含各窗口"持续/修复时间（天）"的 DataFrame。"""
    rec_map = build_drawdown_time_map(
        sub_ids, caliber=caliber, db=db, stats_date=stats_date,
        period_end_before=period_end_before, windows=windows, years=years,
        valid_only=valid_only, latest_per_sub_id=latest_per_sub_id)
    if not rec_map:
        return pd.DataFrame()
    rows = []
    for sub_id, per_window in rec_map.items():
        rec = {'sub_id': sub_id}
        for window, dates in per_window.items():
            dur, rec_days = compute_drawdown_time_metrics(
                dates.get('start'), dates.get('end'), dates.get('fix'))
            rec[duration_column_name(window)] = dur
            rec[recovery_column_name(window)] = rec_days
        rows.append(rec)
    return pd.DataFrame(rows).set_index('sub_id')


# ============================================================
# 7. 自检入口
# ============================================================

if __name__ == '__main__':
    # 纯函数自检（不连库）
    assert days_between('2024-01-01', '2024-01-11') == 10
    assert max_drawdown_duration_days('2024-01-01', '2024-01-11') == 10
    assert max_drawdown_recovery_days('2024-01-11', '2024-02-10') == 30
    assert max_drawdown_duration_days(None, '2024-01-11') is None
    assert max_drawdown_recovery_days('2024-01-11', None) is None
    assert max_drawdown_recovery_days('2024-01-11', '2024-01-01') is None
    print('max_drawdown_time_utils 自检通过')
    print('持续时间列名示例：', duration_column_name('month'))
    print('修复时间列名示例：', recovery_column_name('period'))
    print('统计周期日期列示例：', resolve_date_columns('month'))
    print('投资周期日期列示例：', resolve_date_columns('period'))
