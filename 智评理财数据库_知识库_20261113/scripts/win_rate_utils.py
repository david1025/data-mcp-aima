#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
win_rate_utils - 「胜率计算」主题共享工具（v2.0.0）

口径（用户确认 2026-11-10）：
  胜率（%）= 统计区间内「观测值 满足比较条件」的观测数 ÷ 区间内有效观测数 × 100

三个正交维度：
  1. 观测口径（可多选）
     ①daily      每日年化收益率      → lh_dc_wealth_annualized_daily_return_{年}.ann_{simple|compound}_daily_return
     ②seven_day  近7日年化收益率     → lh_dc_wealth_annualized_{simple|compound}_return_{年}.seven_day_annualized_*
     ③hold       持有 M 天年化收益率 → 同上表 {window}_annualized_*（M=7/30/90/180/365/730/1095 为库内现成窗口；
                                    非标准天数用 lh_dc_wealth_daily_growth_{年} 现算，产品与基准同口径重算）
  2. 比较对象（可多选）：与 0 / 与基准下限 / 与基准上限 / 用户自定义阈值
     —— 基准直接取指标库同表同前缀的 *_benchmark_lower / *_benchmark_upper（已按期限折算且年化），
        与指标计算的收益率天然一致，禁止再做 ÷365×M 二次折算。
  3. 比较方式（单选）：严格大于（>）/ 大于等于（≥）
  统计周期（可多选，共 10 项）= 统计区间：
     近7日/近1月/近3月/近半年/近1年/近2年/近3年/本季以来/今年以来/成立以来

边界与空值：
  - 分母只含「观测值非空」的观测；比较对象为基准时，按「基准缺失处理」再决定是否剔除；
  - 分母为 0 时胜率返回 None（不写 0）；
  - 应有观测数 = 统计区间内该指标表的记录行数（以数据库实际为准）。

口径② 与口径③(M=7) **选项不合并**；仅当两者同时命中同一窗口时去重。
注意：二者数值**并非恒等**——2026-11-11 实测（固定 200 样本、近1月窗口），现金管理类（复利）
40/40 产品逐日完全一致；非现金管理类（单利）158 个可比产品中 34 个最大差 >0.01pp、16 个 >0.1pp
（最大 3.81pp，中位最大差 0.0015pp）。口径②取库内 seven_day_annualized_* 字段，
口径③(M=7) 用 daily_growth 近 7 行现算，二者是不同算法路径，**不得据此互相校验**。
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from net_value_metric_utils import (
    SUB_PRODUCT_TABLE,
    YIELD_TABLE_COMPOUND,
    YIELD_TABLE_SIMPLE,
)

__version__ = '2.0.0'

# ============================================================
# 业务常量
# ============================================================

# 统计周期（= 统计区间），10 项
WIN_RATE_PERIODS: Dict[str, str] = {
    'seven_day': '近7日',
    'month': '近1月',
    'quarter': '近3月',
    'half': '近半年',
    'one_year': '近1年',
    'two_year': '近2年',
    'three_year': '近3年',
    'this_quarter': '本季以来',
    'this_year': '今年以来',
    'establishment': '成立以来',
}

# 统计周期对应的自然日长度（仅前 7 项；this_* / establishment 用日期边界）
PERIOD_DAYS: Dict[str, int] = {
    'seven_day': 7,
    'month': 30,
    'quarter': 90,
    'half': 180,
    'one_year': 365,
    'two_year': 730,
    'three_year': 1095,
}

# 观测口径
OBS_DAILY = 'daily'
OBS_SEVEN_DAY = 'seven_day'
OBS_HOLD = 'hold'

OBS_LABELS = {
    OBS_DAILY: '每日年化',
    OBS_SEVEN_DAY: '七日年化',
    OBS_HOLD: '持有{n}天年化',
}

# 比较对象
TARGET_ZERO = 'zero'
TARGET_BENCH_LOWER = 'bench_lower'
TARGET_BENCH_UPPER = 'bench_upper'
TARGET_CUSTOM = 'custom'

TARGET_LABELS = {
    TARGET_ZERO: '大于零',
    TARGET_BENCH_LOWER: '基准下限',
    TARGET_BENCH_UPPER: '基准上限',
    TARGET_CUSTOM: '自定义阈值',
}

# 比较方式
COMPARE_GT = 'gt'
COMPARE_GE = 'ge'
COMPARE_LABELS = {COMPARE_GT: '严格大于', COMPARE_GE: '大于等于'}

# 基准缺失处理（仅比较对象含基准时生效）
MISSING_DROP = 'drop'          # 剔除出分母（推荐）
MISSING_AS_FAIL = 'as_fail'    # 纳入分母，判为不达标
MISSING_AS_PASS = 'as_pass'    # 纳入分母，判为达标
MISSING_LABELS = {
    MISSING_DROP: '剔除出分母',
    MISSING_AS_FAIL: '纳入分母并判为不达标',
    MISSING_AS_PASS: '纳入分母并判为达标',
}

# 导出布局
LAYOUT_SINGLE_SHEET = 'single_sheet'    # ①一个表多列
LAYOUT_MULTI_SHEET = 'multi_sheet'      # ②一个 Excel 多个 Sheet
LAYOUT_MULTI_FILE = 'multi_file'        # ③多个 Excel

LAYOUT_LABELS = {
    LAYOUT_SINGLE_SHEET: '一个表多列',
    LAYOUT_MULTI_SHEET: '一个Excel多个Sheet',
    LAYOUT_MULTI_FILE: '多个Excel',
}

# 库内现成持有窗口（天数 → 字段前缀）
HOLD_DAYS_TO_WINDOW: Dict[int, str] = {
    7: 'seven_day',
    30: 'month',
    90: 'quarter',
    180: 'half',
    365: 'one_year',
    730: 'two_year',
    1095: 'three_year',
}

DAILY_RETURN_TABLE = 'lh_dc_wealth_annualized_daily_return_{year}'
YIELD_TABLE_PREFIX = {
    YIELD_TABLE_COMPOUND: 'lh_dc_wealth_annualized_compound_return_{year}',
    YIELD_TABLE_SIMPLE: 'lh_dc_wealth_annualized_simple_return_{year}',
}
DAILY_GROWTH_TABLE = 'lh_dc_wealth_daily_growth_{year}'
CLASSIFICATION_TABLE = 'lh_cal_wealth_classification'

INVESTMENT_TYPE_CASH_MGMT = 5
OBSERVATION_START_DATE = '2019-01-01'

# 每组胜率输出的固定列后缀（顺序即列序）
STAT_SUFFIXES = (
    '胜率（%）', '达标观测数', '有效观测数', '有值观测数',
    '应有观测数', '填充率（%）', '基准缺失观测数',
)


# ============================================================
# 归一化
# ============================================================

def normalize_periods(values: Optional[Iterable[str]]) -> List[str]:
    """把用户选择/中文标签归一为统计周期键列表。"""
    if not values:
        return list(WIN_RATE_PERIODS)
    label_to_key = {v: k for k, v in WIN_RATE_PERIODS.items()}
    label_to_key.update({
        '近1个月': 'month', '近3个月': 'quarter', '近6月': 'half', '近6个月': 'half',
        '近2年': 'two_year', '近3年': 'three_year',
        '本季度以来': 'this_quarter', '年初以来': 'this_year',
    })
    result: List[str] = []
    for raw in values:
        text = str(raw).strip()
        if not text:
            continue
        key = text if text in WIN_RATE_PERIODS else label_to_key.get(text)
        if key is None:
            raise ValueError(
                f'不支持的统计周期: {text!r}（可选：{"、".join(WIN_RATE_PERIODS.values())}）')
        if key not in result:
            result.append(key)
    order = {k: i for i, k in enumerate(WIN_RATE_PERIODS)}
    return sorted(result, key=lambda k: order[k])


def normalize_observation_calibers(values: Optional[Iterable[str]]) -> List[str]:
    """把「胜率口径」答案归一为观测口径列表（可多选）。"""
    if not values:
        raise ValueError('胜率口径未确认：至少选择一项（每日年化/七日年化/持有N天年化）')
    result: List[str] = []
    for raw in values:
        text = str(raw).strip()
        if not text:
            continue
        if text in (OBS_DAILY, OBS_SEVEN_DAY, OBS_HOLD):
            key = text
        elif '每日' in text or text.startswith('①'):
            key = OBS_DAILY
        elif '7日' in text or '七日' in text or text.startswith('②'):
            key = OBS_SEVEN_DAY
        elif '持有' in text or text.startswith('③'):
            key = OBS_HOLD
        else:
            raise ValueError(f'无法识别的胜率口径: {text!r}')
        if key not in result:
            result.append(key)
    if not result:
        raise ValueError('胜率口径未确认：至少选择一项')
    return result


def normalize_targets(values: Optional[Iterable[str]]) -> List[str]:
    """把「胜率比较对象」答案归一为比较对象列表（可多选）。"""
    if not values:
        raise ValueError('胜率比较对象未确认：至少选择一项（零/基准下限/基准上限/自定义阈值）')
    result: List[str] = []
    for raw in values:
        text = str(raw).strip()
        if not text:
            continue
        if text in (TARGET_ZERO, TARGET_BENCH_LOWER, TARGET_BENCH_UPPER, TARGET_CUSTOM):
            key = text
        elif '下限' in text:
            key = TARGET_BENCH_LOWER
        elif '上限' in text:
            key = TARGET_BENCH_UPPER
        elif '零' in text or '0' == text or text.startswith('①'):
            key = TARGET_ZERO
        elif '自定义' in text or '自行输入' in text or text.startswith('④'):
            key = TARGET_CUSTOM
        else:
            raise ValueError(f'无法识别的胜率比较对象: {text!r}')
        if key not in result:
            result.append(key)
    if not result:
        raise ValueError('胜率比较对象未确认：至少选择一项')
    return result


def normalize_compare(value: Optional[str]) -> str:
    """把「胜率比较方式」答案归一为比较方式常量。"""
    text = str(value or '').strip()
    if not text:
        raise ValueError('胜率比较方式未确认：必须明确「严格大于 / 大于等于」')
    if text in (COMPARE_GT, COMPARE_GE):
        return text
    if '大于等于' in text or '≥' in text or '>=' in text or text.startswith('②'):
        return COMPARE_GE
    if '严格大于' in text or '大于' in text or text.startswith('①'):
        return COMPARE_GT
    raise ValueError(f'无法识别的胜率比较方式: {text!r}')


def normalize_hold_days(value) -> int:
    """把「持有天数」答案归一为正整数天数。"""
    text = str(value or '').strip()
    if not text:
        raise ValueError('口径选择「持有 N 天年化收益率」时必须确认持有天数')
    digits = ''.join(ch for ch in text if ch.isdigit())
    if not digits:
        raise ValueError(f'无法识别的持有天数: {text!r}')
    days = int(digits)
    if days <= 0:
        raise ValueError(f'持有天数必须为正整数: {text!r}')
    return days


def normalize_layout(value: Optional[str]) -> str:
    """把「导出布局」答案归一为布局常量。"""
    text = str(value or '').strip()
    if not text:
        return LAYOUT_MULTI_SHEET
    if text in LAYOUT_LABELS:
        return text
    if '多列' in text or text.startswith('①'):
        return LAYOUT_SINGLE_SHEET
    if '多sheet' in text.lower() or '多个sheet' in text.lower() or '多Sheet' in text or text.startswith('②'):
        return LAYOUT_MULTI_SHEET
    if '多个excel' in text.lower() or '多个Excel' in text or text.startswith('③'):
        return LAYOUT_MULTI_FILE
    raise ValueError(f'无法识别的导出布局: {text!r}')


def normalize_missing_policy(value: Optional[str]) -> str:
    """把「基准缺失处理」答案归一为缺失策略常量。"""
    text = str(value or '').strip()
    if not text or text in MISSING_LABELS:
        return MISSING_DROP if not text else text
    if '剔除' in text or text.startswith('①'):
        return MISSING_DROP
    if '不达标' in text or text.startswith('②'):
        return MISSING_AS_FAIL
    if '达标' in text or text.startswith('③'):
        return MISSING_AS_PASS
    return MISSING_DROP


# ============================================================
# 观测口径 → 取数规格
# ============================================================

def build_caliber_specs(
    calibers: Sequence[str],
    hold_days: Optional[int] = None,
) -> List[Dict[str, object]]:
    """把观测口径列表展开为取数规格（含去重）。

    Returns:
        [{'caliber','window','hold_days','label','value_field','bench_lower_field','bench_upper_field','table'}]
        window 为 None 表示不走 annualized_return 表的现成窗口（daily / 自定义持有天数）。
    """
    specs: List[Dict[str, object]] = []
    seen = set()
    for caliber in calibers:
        if caliber == OBS_DAILY:
            specs.append({
                'caliber': OBS_DAILY, 'window': None, 'hold_days': None,
                'label': OBS_LABELS[OBS_DAILY],
            })
            continue
        if caliber == OBS_SEVEN_DAY:
            specs.append({
                'caliber': OBS_SEVEN_DAY, 'window': 'seven_day', 'hold_days': 7,
                'label': OBS_LABELS[OBS_SEVEN_DAY],
            })
            continue
        days = int(hold_days or 0)
        if days <= 0:
            raise ValueError('口径选择「持有 N 天年化收益率」时必须确认持有天数')
        window = HOLD_DAYS_TO_WINDOW.get(days)
        key = ('hold', days)
        if key in seen:
            continue
        seen.add(key)
        specs.append({
            'caliber': OBS_HOLD, 'window': window, 'hold_days': days,
            'label': OBS_LABELS[OBS_HOLD].format(n=days),
        })
    return specs


def caliber_output_tag(spec: Dict[str, object]) -> str:
    """口径输出标签（用于列名）；自定义持有天数把数字带出。"""
    if spec['caliber'] == OBS_HOLD:
        return f"持有{spec['hold_days']}天年化"
    return str(spec['label'])


def _yield_suffix(yield_type: str) -> str:
    return 'compound' if yield_type == YIELD_TABLE_COMPOUND else 'simple'


def resolve_fields(spec: Dict[str, object], yield_type: str) -> Dict[str, str]:
    """解析某口径在某收益率表类型下的表名模板与字段名。"""
    suffix = _yield_suffix(yield_type)
    caliber = spec['caliber']
    if caliber == OBS_DAILY:
        base = f'ann_{suffix}_daily_return'
        return {
            'table': DAILY_RETURN_TABLE,
            'value': base,
            'bench_lower': f'{base}_benchmark_lower',
            'bench_upper': f'{base}_benchmark_upper',
        }
    window = spec.get('window')
    if not window:
        raise ValueError('自定义持有天数不走 annualized_return 现成窗口字段')
    base = f'{window}_annualized_{suffix}_return'
    return {
        'table': YIELD_TABLE_PREFIX[yield_type],
        'value': base,
        'bench_lower': f'{base}_benchmark_lower',
        'bench_upper': f'{base}_benchmark_upper',
    }


def resolve_years(start_date: str, end_date: str) -> List[int]:
    """返回 [start_year, end_year] 的连续年份列表。"""
    return list(range(int(str(start_date)[:4]), int(str(end_date)[:4]) + 1))


def _chunked_in(column: str, ids: Sequence[str], chunk_size: int = 3000) -> str:
    ids = [str(i).strip() for i in ids if str(i).strip()]
    if not ids:
        return ''
    parts = []
    for start in range(0, len(ids), chunk_size):
        block = ids[start:start + chunk_size]
        quoted = "', '".join(s.replace("'", "''") for s in block)
        parts.append(f"{column} IN ('{quoted}')")
    return '(' + ' OR '.join(parts) + ')'


# ============================================================
# 统计区间
# ============================================================

def period_bounds(period: str, stat_date: str, start_dates: Dict[str, object]) -> Dict[str, Tuple[pd.Timestamp, pd.Timestamp]]:
    """返回每个子产品在指定统计周期下的 [区间开始日, 区间结束日]。

    Args:
        period: 统计周期键
        stat_date: 统计日期
        start_dates: {sub_id: 成立日期}
    """
    end = pd.Timestamp(stat_date)
    if period in PERIOD_DAYS:
        begin = end - pd.Timedelta(days=PERIOD_DAYS[period] - 1)
        return {sid: (begin, end) for sid in start_dates}
    if period == 'this_quarter':
        begin = pd.Timestamp(year=end.year, month=((end.month - 1) // 3) * 3 + 1, day=1)
        return {sid: (begin, end) for sid in start_dates}
    if period == 'this_year':
        begin = pd.Timestamp(year=end.year, month=1, day=1)
        return {sid: (begin, end) for sid in start_dates}

    # 成立以来：按每个子产品的成立日期分别取值
    result = {}
    for sid, raw in start_dates.items():
        est = pd.to_datetime(raw, errors='coerce')
        if pd.isna(est):
            est = pd.Timestamp(OBSERVATION_START_DATE)
        begin = max(pd.Timestamp(est), pd.Timestamp(OBSERVATION_START_DATE))
        begin = min(begin, end)
        result[sid] = (begin, end)
    return result


def query_sub_product_start_dates(db, sub_ids: Sequence[str]) -> Dict[str, object]:
    """取每个子产品的成立日期（用于「成立以来」区间）。"""
    cond = _chunked_in('sub_id', sub_ids)
    if not cond:
        return {}
    sql = (
        "SELECT sub_id, actual_start_date, product_start_date "
        f"FROM {SUB_PRODUCT_TABLE} WHERE valid = 1 AND {cond}"
    )
    rows = db.read_data(sql) or []
    result: Dict[str, object] = {}
    for row in rows:
        sid = str(row.get('sub_id'))
        result[sid] = row.get('actual_start_date') or row.get('product_start_date')
    return result


# ============================================================
# 取数
# ============================================================

def fetch_observations(
    db,
    sub_ids: Sequence[str],
    spec: Dict[str, object],
    yield_type: str,
    start_date: str,
    end_date: str,
) -> pd.DataFrame:
    """取指定口径在某收益率表类型下的日频观测。

    Returns:
        DataFrame[sub_id, calculate_date, value, bench_lower, bench_upper]
        保留空值行（用于计算「应有观测数」与「基准缺失数」）。
    """
    fields = resolve_fields(spec, yield_type)
    cond = _chunked_in('sub_id', sub_ids)
    if not cond:
        return pd.DataFrame(columns=['sub_id', 'calculate_date', 'value', 'bench_lower', 'bench_upper'])
    branches = []
    for year in resolve_years(start_date, end_date):
        table = fields['table'].format(year=year)
        branches.append(
            f"SELECT sub_id, calculate_date, {fields['value']} AS value, "
            f"{fields['bench_lower']} AS bench_lower, {fields['bench_upper']} AS bench_upper "
            f"FROM {table} WHERE valid = 1 AND calculate_date >= '{start_date}' "
            f"AND calculate_date <= '{end_date}' AND {cond}"
        )
    rows = db.read_data(' UNION ALL '.join(branches)) or []
    if not rows:
        return pd.DataFrame(columns=['sub_id', 'calculate_date', 'value', 'bench_lower', 'bench_upper'])
    df = pd.DataFrame(rows)
    df['sub_id'] = df['sub_id'].astype(str)
    df['calculate_date'] = pd.to_datetime(df['calculate_date'], errors='coerce')
    for col in ('value', 'bench_lower', 'bench_upper'):
        df[col] = pd.to_numeric(df[col], errors='coerce')
    return df.dropna(subset=['calculate_date']).reset_index(drop=True)


def fetch_custom_hold_observations(
    db,
    sub_ids: Sequence[str],
    hold_days: int,
    yield_type: str,
    start_date: str,
    end_date: str,
) -> pd.DataFrame:
    """自定义持有天数：用每日增长率现算 M 天年化收益率（产品与基准同口径重算）。

    单利：累计 = Σ日增长率（%）；年化 = 累计 ÷ M × 365
    复利：累计 = Π(1+日增长率/100)-1（小数）；年化 = ((1+累计)^(365/M)-1)×100
    """
    cond = _chunked_in('sub_id', sub_ids)
    if not cond:
        return pd.DataFrame(columns=['sub_id', 'calculate_date', 'value', 'bench_lower', 'bench_upper'])
    lookback_start = (pd.Timestamp(start_date) - pd.Timedelta(days=hold_days)).strftime('%Y-%m-%d')
    branches = []
    for year in resolve_years(lookback_start, end_date):
        table = DAILY_GROWTH_TABLE.format(year=year)
        branches.append(
            f"SELECT sub_id, calculate_date, daily_growth AS g, "
            f"daily_growth_benchmark_lower AS gl, daily_growth_benchmark_upper AS gu "
            f"FROM {table} WHERE valid = 1 AND calculate_date >= '{lookback_start}' "
            f"AND calculate_date <= '{end_date}' AND {cond}"
        )
    rows = db.read_data(' UNION ALL '.join(branches)) or []
    if not rows:
        return pd.DataFrame(columns=['sub_id', 'calculate_date', 'value', 'bench_lower', 'bench_upper'])
    df = pd.DataFrame(rows)
    df['sub_id'] = df['sub_id'].astype(str)
    df['calculate_date'] = pd.to_datetime(df['calculate_date'], errors='coerce')
    for col in ('g', 'gl', 'gu'):
        df[col] = pd.to_numeric(df[col], errors='coerce')
    df = df.dropna(subset=['calculate_date']).sort_values(['sub_id', 'calculate_date'])

    compound = (yield_type == YIELD_TABLE_COMPOUND)
    out_frames = []
    for sid, group in df.groupby('sub_id', sort=False):
        group = group.set_index('calculate_date')
        rec = pd.DataFrame(index=group.index)
        for src, dst in (('g', 'value'), ('gl', 'bench_lower'), ('gu', 'bench_upper')):
            series = group[src]
            if compound:
                cum = (1 + series / 100).rolling(window=hold_days, min_periods=hold_days).apply(
                    np.prod, raw=True) - 1
                rec[dst] = ((1 + cum) ** (365.0 / hold_days) - 1) * 100
            else:
                cum = series.rolling(window=hold_days, min_periods=hold_days).sum()
                rec[dst] = cum / hold_days * 365
        rec['sub_id'] = sid
        out_frames.append(rec.reset_index().rename(columns={'index': 'calculate_date'}))
    result = pd.concat(out_frames, ignore_index=True)
    result = result[result['calculate_date'] >= pd.Timestamp(start_date)]
    return result[['sub_id', 'calculate_date', 'value', 'bench_lower', 'bench_upper']].reset_index(drop=True)


# ============================================================
# 纯函数：胜率计算
# ============================================================

def expected_observation_count(
    rows_in_interval: int,
    window_days: int,
    interval_start: pd.Timestamp,
    establishment: object,
) -> int:
    """计算应有观测数（扣除"预热期"）。

    预热期只在产品成立不久、区间起点早于"成立日+窗口"时发生：
        warmup = max(0, window_days − max(0, 区间开始日 − 成立日))
        expected = max(0, 区间内行数 − warmup)

    例：成立以来 180 天、7 日年化 → 区间开始日=成立日 → warmup=7 → 应有=173。
        近1年区间、产品已成立 2 年、365 天窗口 → warmup=0 → 应有=区间行数。
    """
    if rows_in_interval <= 0:
        return 0
    est = pd.to_datetime(establishment, errors='coerce')
    if pd.isna(est):
        est = pd.Timestamp(OBSERVATION_START_DATE)
    est = max(pd.Timestamp(est), pd.Timestamp(OBSERVATION_START_DATE))
    gap = (pd.Timestamp(interval_start) - est).days
    warmup = max(0, int(window_days) - max(0, gap))
    return max(0, int(rows_in_interval) - warmup)


def compute_win_rate(
    values: Sequence[float],
    thresholds: Optional[Sequence[float]] = None,
    compare: str = COMPARE_GT,
    missing_policy: str = MISSING_DROP,
    expected: Optional[int] = None,
) -> Dict[str, object]:
    """计算单产品单周期单口径单对象的胜率。

    Args:
        values: 观测值序列（%）。
        thresholds: 阈值序列（与 values 等长）；与 0 比较时传 None。
        compare: gt / ge。
        missing_policy: 基准缺失处理（阈值为空时生效）。
        expected: 应有观测数（已扣预热期）；None 时取观测条数。

    Returns:
        {'numerator','denominator','value_filled','expected','fill_rate','target_missing','win_rate'}
    """
    value_arr = np.asarray(list(values), dtype='float64')
    rows = int(value_arr.size)
    expected = rows if expected is None else int(expected)
    if rows == 0:
        return {'numerator': 0, 'denominator': 0, 'value_filled': 0, 'expected': expected,
                'fill_rate': None, 'target_missing': 0, 'win_rate': None}

    has_value = ~np.isnan(value_arr)
    value_filled = int(has_value.sum())
    if thresholds is None:
        target_missing = 0
        valid = has_value
    else:
        thr_arr = np.asarray(list(thresholds), dtype='float64')
        if thr_arr.size != value_arr.size:
            raise ValueError('thresholds 与 values 长度不一致')
        has_thr = ~np.isnan(thr_arr)
        target_missing = int((has_value & ~has_thr).sum())
        if missing_policy == MISSING_DROP:
            valid = has_value & has_thr
        else:
            valid = has_value

    if expected > 0:
        fill_rate = round(min(value_filled, expected) / expected * 100, 4)
    else:
        fill_rate = None
    denominator = int(valid.sum())
    if denominator == 0:
        return {'numerator': 0, 'denominator': 0, 'value_filled': value_filled,
                'expected': expected, 'fill_rate': fill_rate,
                'target_missing': target_missing, 'win_rate': None}

    if thresholds is None:
        base = value_arr[valid]
        passed = base > 0 if compare == COMPARE_GT else base >= 0
        numerator = int(passed.sum())
    else:
        base = value_arr[valid]
        thr = thr_arr[valid]
        if missing_policy == MISSING_DROP:
            passed = base > thr if compare == COMPARE_GT else base >= thr
        else:
            # 纳入分母：基准缺失的观测按策略直接判定
            miss = np.isnan(thr)
            if compare == COMPARE_GT:
                passed = np.where(miss, missing_policy == MISSING_AS_PASS, base > np.nan_to_num(thr))
            else:
                passed = np.where(miss, missing_policy == MISSING_AS_PASS, base >= np.nan_to_num(thr))
        numerator = int(np.asarray(passed).sum())

    return {
        'numerator': numerator,
        'denominator': denominator,
        'value_filled': value_filled,
        'expected': expected,
        'fill_rate': fill_rate,
        'target_missing': target_missing,
        'win_rate': round(numerator / denominator * 100, 4),
    }


def compute_win_rate_table(
    obs_by_spec: Dict[Tuple[str, str, str], pd.DataFrame],
    universe: Sequence[str],
    periods: Sequence[str],
    targets: Sequence[str],
    compare: str,
    caliber_tags: Sequence[str],
    missing_policy: str = MISSING_DROP,
    custom_threshold: Optional[float] = None,
    expected_map: Optional[Dict[Tuple[str, str, str], int]] = None,
) -> pd.DataFrame:
    """按 产品 × 口径 × 周期 × 对象 汇总胜率。

    Args:
        obs_by_spec: {(caliber_tag, period, sub_id): DataFrame[calculate_date,value,bench_lower,bench_upper]}
                     —— 由调用方按区间裁剪后传入。
        caliber_tags: 口径输出标签列表（决定列的排列顺序）。
        expected_map: {(caliber_tag, period, sub_id): 应有观测数}（已扣预热期）；缺省取观测条数。
    """
    expected_map = expected_map or {}
    rows: List[Dict[str, object]] = []
    for sid in universe:
        sid = str(sid)
        row: Dict[str, object] = {'子产品ID': sid}
        for period in periods:
            period_label = WIN_RATE_PERIODS[period]
            for caliber_tag in caliber_tags:
                for target in targets:
                    prefix = f'{period_label}{caliber_tag}{TARGET_LABELS[target]}'
                    g = obs_by_spec.get((caliber_tag, period, sid))
                    if g is None or g.empty:
                        for suffix in STAT_SUFFIXES:
                            row[f'{prefix}{suffix}'] = None if '率' in suffix else 0
                        continue
                    thresholds = None
                    if target == TARGET_BENCH_LOWER:
                        thresholds = g['bench_lower'].tolist()
                    elif target == TARGET_BENCH_UPPER:
                        thresholds = g['bench_upper'].tolist()
                    elif target == TARGET_CUSTOM:
                        thresholds = [custom_threshold] * len(g)
                    stat = compute_win_rate(
                        g['value'].tolist(), thresholds=thresholds,
                        compare=compare, missing_policy=missing_policy,
                        expected=expected_map.get((caliber_tag, period, sid)),
                    )
                    row[f'{prefix}胜率（%）'] = stat['win_rate']
                    row[f'{prefix}达标观测数'] = stat['numerator']
                    row[f'{prefix}有效观测数'] = stat['denominator']
                    row[f'{prefix}有值观测数'] = stat['value_filled']
                    row[f'{prefix}应有观测数'] = stat['expected']
                    row[f'{prefix}填充率（%）'] = stat['fill_rate']
                    row[f'{prefix}基准缺失观测数'] = stat['target_missing']
        rows.append(row)
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=['子产品ID'])