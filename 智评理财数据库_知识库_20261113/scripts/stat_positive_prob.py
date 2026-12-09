#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
stat_positive_prob - 净值计算指标衍生字段：收益率>0 概率统计

版本: v1.1.0
创建日期: 2026-09-09
最后更新: 2026-10-09（版本元数据对齐）

职责：
  承接「收益率为正概率」类衍生统计字段的通用计算。衍生字段定义为：
    概率 = 同一子产品 收益率>0 的数量 ÷ 全部非空收益率数量
  支持全部时间窗口口径（近7日 / 近1月 / 近3月 / 近6月 / 近1年 / 近2年 / 近3年 /
  本月以来 / 本季以来 / 今年以来 / 成立以来）+ 投资周期口径，由注册表驱动、可持续扩展。

设计要点：
  1. 注册表驱动：每个时间窗口口径在此处登记，新增窗口只需添加一条注册项，无需改调用方。
  2. 与净价值指标计算共享口径：时间窗口中文标签复用 net_value_metric_utils.TIME_WINDOW_PREFIX，
     避免两套窗口命名漂移。
  3. 成立时间不足判定为衍生字段的伴生规则：成立日 + 周期 >= 统计日期 即视为「尚未完整走完该周期」，
     显示提示文本（与数据库"满周期才写入收益率"行为一致）。
  4. 纯函数设计：概率计算、日期加月、不足判定均与数据库解耦，便于单元测试与复用。

接口速览：
  POSITIVE_PROB_WINDOWS            # 注册表（含窗口/中文标签/字段后缀/月天阈值/不足提示）
  prob_positive(values)            # 收益率>0 概率 = 正收益数 / 非空收益数
  add_months(d, months)            # 日期加整数自然月（跨年/月末边界处理）
  add_days(d, days)                # 日期加整数自然天（与加自然月不等价）
  confirm_date_caliber(...)        # 强制用户选择日期口径（自然月 / 自然天）
  is_establishment_insufficient(...)  # 成立时间不足判定（双口径，边界 >=）
  classify_positive_prob(val, est_date, today, window, caliber)  # 概率/不足/提示
  fetch_positive_prob_window_series(...)   # 拉取某窗口收益率序列（valid=1）
  fetch_positive_prob_window_records(...)  # 拉取某窗口收益记录（含统计日期）
  latest_stat_date(records)        # 某窗口样本的最新统计日期
  build_positive_prob_map(...)     # 组装某窗口全部子产品概率结果
  build_positive_prob_columns(...) # 批量多窗口概率列
  prob_column_name / sample_column_name / stat_date_column_name  # 列名生成
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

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

# 复用净价值指标计算的时间窗口中文标签常量，保证窗口命名一致
try:
    from net_value_metric_utils import TIME_WINDOW_PREFIX
except Exception:  # pragma: no cover - 防御式降级
    TIME_WINDOW_PREFIX = {}

__version__ = '1.1.0'  # v1.1.0 增加 valid=1 强制过滤 + 最新统计日期（fetch_*_records / latest_stat_date / stat_date_column_name）


# ============================================================
# 注册表：收益率为正概率统计的时间窗口口径
# ------------------------------------------------------------
# 字段前缀与 net_value_metric_utils.TIME_WINDOW_PREFIX 完全对齐。
# 每个窗口登记：
#   window        数据库字段前缀（含 'period_' 表示投资周期类）
#   cn            窗口中文标签（近7日 / 近1月 / ... / 成立以来）
#   month_threshold 成立时间不足判定所需月数（None 表示不按成立时间判定，如成立以来/投资周期）
#   insufficient_text 成立时间不足时的提示文本（%s 占位由调用方填充周期描述）
#   field_suffix  收益率字段后缀（用于拼装数据库字段名，如 annualized_simple_return）
# ============================================================

# 衍生字段隶属专题（用于文档/概览说明）
DERIVED_TOPIC = '净值计算指标衍生字段'
DERIVED_METRIC_LABEL_PREFIX = '年化收益率>0概率'


@dataclass(frozen=True)
class PositiveProbWindow:
    """收益率为正概率统计的一个时间窗口口径定义。"""
    window: str                 # 字段前缀（如 'half' / 'one_year' / 'period'）
    cn: str                     # 窗口中文标签（如 近6月 / 近1年 / 投资周期）
    field_suffix: str           # 收益率字段后缀（如 'annualized_simple_return'）
    month_threshold: Optional[int] = None  # 成立不足判定（自然月口径）所需月数；None=不按成立时间判定
    day_threshold: Optional[int] = None    # 成立不足判定（自然天口径）所需天数；None=不按成立时间判定
    insufficient_text: str = ''            # 成立时间不足提示文本


# 成立时间不足判定支持两种日期口径（用户必须明确选择其一）：
#   - 自然月：成立日 + month_threshold 个自然月；如 近6月=+6月、近1年=+12月。
#   - 自然天：成立日 + day_threshold 个自然天（365 天/年、30 天/月 的整季近似）；
#             如 近6月≈180天、近1年≈365天。注意：180 天 ≠ 加 6 个自然月（月长不同）。
# 投资周期（period）与成立以来（establishment）不按成立时间判定（month/day 均 None）。
POSITIVE_PROB_WINDOWS: Dict[str, PositiveProbWindow] = {
    'seven_day': PositiveProbWindow('seven_day', '近7日', 'annualized_simple_return', month_threshold=0, day_threshold=7, insufficient_text='成立时间不足近7日'),
    'month': PositiveProbWindow('month', '近1月', 'annualized_simple_return', month_threshold=1, day_threshold=30, insufficient_text='成立时间不足1个月'),
    'quarter': PositiveProbWindow('quarter', '近3月', 'annualized_simple_return', month_threshold=3, day_threshold=90, insufficient_text='成立时间不足3个月'),
    'half': PositiveProbWindow('half', '近6月', 'annualized_simple_return', month_threshold=6, day_threshold=180, insufficient_text='成立时间不足6个月'),
    'one_year': PositiveProbWindow('one_year', '近1年', 'annualized_simple_return', month_threshold=12, day_threshold=365, insufficient_text='成立时间不足1年'),
    'two_year': PositiveProbWindow('two_year', '近2年', 'annualized_simple_return', month_threshold=24, day_threshold=730, insufficient_text='成立时间不足2年'),
    'three_year': PositiveProbWindow('three_year', '近3年', 'annualized_simple_return', month_threshold=36, day_threshold=1095, insufficient_text='成立时间不足3年'),
    'this_month': PositiveProbWindow('this_month', '本月以来', 'annualized_simple_return', month_threshold=0, day_threshold=30, insufficient_text='成立时间不足1个月'),
    'this_quarter': PositiveProbWindow('this_quarter', '本季以来', 'annualized_simple_return', month_threshold=0, day_threshold=90, insufficient_text='成立时间不足本季'),
    'this_year': PositiveProbWindow('this_year', '今年以来', 'annualized_simple_return', month_threshold=0, day_threshold=365, insufficient_text='成立时间不足今年以来'),
    'establishment': PositiveProbWindow('establishment', '成立以来', 'annualized_simple_return', month_threshold=None, day_threshold=None, insufficient_text=''),
    'period': PositiveProbWindow('period', '投资周期', 'annualized_simple_return', month_threshold=None, day_threshold=None, insufficient_text='成立时间不足1个投资周期'),
}

# 默认参与统计的窗口顺序（用于概览/列顺序）
DEFAULT_POSITIVE_PROB_WINDOWS = ['half', 'one_year', 'period']

# 概率列名模板（含（%）后缀，与统计侧列名规范一致）
PROB_COLUMN_TEMPLATE = '{cn}年化收益率>0概率（%）'
SAMPLE_COLUMN_TEMPLATE = '{cn}年化正收益样本/有效样本'
STAT_DATE_COLUMN_TEMPLATE = '{cn}年化收益率统计日期'

# 无数据时的占位文本
NO_DATA_TEXT = '无数据'


def _window_cn(window: str) -> str:
    """获取窗口的中文标签；不在注册表时回退到 net_value_metric_utils.TIME_WINDOW_PREFIX 或原文。"""
    w = POSITIVE_PROB_WINDOWS.get(window)
    if w:
        return w.cn
    return TIME_WINDOW_PREFIX.get(window, window)


def prob_column_name(window: str) -> str:
    """生成概率列名（如：近6月年化收益率>0概率（%））。"""
    return PROB_COLUMN_TEMPLATE.format(cn=_window_cn(window))


def sample_column_name(window: str) -> str:
    """生成样本列名（如：近6月年化正收益样本/有效样本）。"""
    return SAMPLE_COLUMN_TEMPLATE.format(cn=_window_cn(window))


def stat_date_column_name(window: str) -> str:
    """生成统计日期列名（如：近6月年化收益率统计日期）。

    该列标识对应概率列所用样本的最新计算日期，须置于概率列之前
    （依据《净值计算指标导出底层逻辑》统计日期伴生列约定）。
    """
    return STAT_DATE_COLUMN_TEMPLATE.format(cn=_window_cn(window))


# ============================================================
# 1. 收益率>0 概率计算（纯函数）
# ============================================================

def prob_positive(values) -> Tuple[Optional[float], int, int]:
    """计算收益率>0 的概率。

    概率 = 同一子产品 收益率>0 的数量 ÷ 全部非空收益率数量。
    仅剔除 None / NaN 等空值，不剔除数值 0（0 视为非正收益但不计入正收益）。

    参数:
      values: 可迭代的收益率序列（可为 None / 字符串 / 数值）。

    返回:
      (概率 0~1 或 None, 正收益数, 有效样本数)
      - 无有效样本时返回 (None, 0, 0)。
    """
    if values is None:
        return None, 0, 0
    try:
        s = pd.Series(list(values))
    except Exception:
        return None, 0, 0
    s = pd.to_numeric(s, errors='coerce').dropna()
    if len(s) == 0:
        return None, 0, 0
    pos = int((s > 0).sum())
    return pos / len(s), pos, int(len(s))


# ============================================================
# 2. 日期口径选择（强制用户二选一：自然月 / 自然天）
# ============================================================

DATE_CALIBER_MONTH = 'month'     # 自然月：成立日 + N 个自然月（月长随实际月份变化）
DATE_CALIBER_DAY = 'day'         # 自然天：成立日 + N 个自然天（365/年、30/月 近似）

DATE_CALIBER_LABEL = {
    DATE_CALIBER_MONTH: '按自然月（如 近6月=+6个月、近1年=+12个月）',
    DATE_CALIBER_DAY: '按自然天（如 近6月≈180天、近1年≈365天）',
}

DATE_CALIBER_OPTIONS = [
    {'key': '1', 'caliber': DATE_CALIBER_MONTH,
     'description': '按自然月计算：成立日 + 周期整月数（月长随实际月份变化，跨年进位、月末短月自动裁剪）'},
    {'key': '2', 'caliber': DATE_CALIBER_DAY,
     'description': '按自然天计算：成立日 + 周期天数（365天/年、30天/月近似；注意 180天 ≠ 加 6 个自然月）'},
]


@dataclass(frozen=True)
class DateCaliber:
    """日期口径选择结果（用户确认后生成）。"""
    caliber: str                 # DATE_CALIBER_MONTH / DATE_CALIBER_DAY
    description: str = ''


def confirm_date_caliber(default: str = DATE_CALIBER_MONTH,
                         non_interactive: bool = False,
                         logger=None) -> DateCaliber:
    """强制日期口径选择：用户必须明确选择「按自然月」或「按自然天」。

    在 TRAE 环境中，主 Agent 必须将两种口径完整展示给用户，由用户明确选择之一，
    不得自行推断默认。此机制用于「成立时间不足判定」——因为 180 天 ≠ 加 6 个自然月。

    参数:
      default: 默认口径（仅 non_interactive=True 时生效；交互模式仍须用户选择）
      non_interactive: 非交互模式，True 时不读取 input，直接返回 default
      logger: 日志记录器

    返回:
      DateCaliber: 用户确认的日期口径
    """
    if non_interactive:
        description = DATE_CALIBER_LABEL.get(default, default)
        return DateCaliber(caliber=default, description=description)
    if logger:
        logger.info('【日期口径确认】成长期限判定请明确选择计数方式（a/b）：')
        for opt in DATE_CALIBER_OPTIONS:
            logger.info('  %s) %s', opt['key'], opt['description'])
        logger.info('请用户选择：按自然月（1） or 按自然天（2）?')
    # 交互：由主 Agent 通过 AskUserQuestion 交由用户选择；此处返回默认仅作代值。
    description = DATE_CALIBER_LABEL.get(default, default)
    return DateCaliber(caliber=default, description=description)


# ============================================================
# 3. 日期加月（纯函数，整数自然月）
# ============================================================

def add_months(d, months: int) -> datetime.date:
    """日期加整数个自然月，自动处理跨年与月末边界（如 01-31 + 1月 → 02-28/02-29）。

    注意：这是「加自然月」，不是「加固定天数」。例如 180 天 ≠ 加 6 个自然月（月长不同）。

    参数:
      d: datetime.date / datetime.datetime / 可解析为日期的对象
      months: 加月数（可为负）

    返回:
      datetime.date
    """
    if isinstance(d, datetime.datetime):
        d = d.date()
    elif not isinstance(d, datetime.date):
        d = pd.to_datetime(d).date()
    y = d.year + (d.month - 1 + months) // 12
    m = (d.month - 1 + months) % 12 + 1
    day = min(d.day, [31, 29 if y % 4 == 0 and (y % 100 != 0 or y % 400 == 0) else 28,
                      31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1])
    return datetime.date(y, m, day)


def add_days(d, days: int) -> datetime.date:
    """日期加整数个自然天（timedelta），不做月数换算。

    注意：这是「加自然天」，与「加自然月」不等价。例如 180 天 ≠ 加 6 个自然月。

    参数:
      d: datetime.date / datetime.datetime / 可解析为日期的对象
      days: 加天数（可为负）

    返回:
      datetime.date
    """
    if isinstance(d, datetime.datetime):
        d = d.date()
    elif not isinstance(d, datetime.date):
        d = pd.to_datetime(d).date()
    return d + datetime.timedelta(days=days)


# ============================================================
# 4. 成立时间不足判定（支持自然月/自然天双口径）
# ============================================================

def is_establishment_insufficient(est_date, today, window: str,
                                  caliber: str = DATE_CALIBER_MONTH) -> bool:
    """判断某窗口下是否「成立时间不足」。

    规则：成立日 + 周期 >= 统计日期 视为不足（尚未完整走完该周期）。
    与数据库"满周期才写入收益率字段"行为对齐（本次修复：原为严格 >，改为 >=）。

    口径（用户须通过 confirm_date_caliber 明确选择）：
      - DATE_CALIBER_MONTH：成立日 + month_threshold 个自然月；
      - DATE_CALIBER_DAY：成立日 + day_threshold 个自然天。

    参数:
      est_date: 成立日期（None/NaT 视为不足）
      today: 统计日期
      window: 窗口字段前缀（决定 threshold）
      caliber: 日期口径（DATE_CALIBER_MONTH / DATE_CALIBER_DAY，默认自然月）

    返回:
      bool
    """
    w = POSITIVE_PROB_WINDOWS.get(window)
    if w is None:
        return False
    if caliber == DATE_CALIBER_DAY:
        if w.day_threshold is None:
            return False
        threshold = w.day_threshold
    else:
        if w.month_threshold is None:
            return False
        threshold = w.month_threshold
    if est_date is None or pd.isna(est_date):
        return True
    est = pd.to_datetime(est_date).date()
    if caliber == DATE_CALIBER_DAY:
        return add_days(est, threshold) >= today
    return add_months(est, threshold) >= today


def insufficient_text(window: str, est=None) -> str:
    """获取窗口成立时间不足的提示文本。

    优先取注册表 insufficient_text；若含未填充周期描述 %s 则由调用方补充。
    对 month_threshold=None 的窗口（如成立以来）不返回不足文本（返回空串）。
    """
    w = POSITIVE_PROB_WINDOWS.get(window)
    if w is None or not w.insufficient_text:
        return ''
    return w.insufficient_text


# ============================================================
# 4. 单子产品单窗口 >0 概率（含成立不足判定）
# ============================================================

def classify_positive_prob(values, est_date, today, window: str,
                           caliber: str = DATE_CALIBER_MONTH) -> Tuple[Any, str]:
    """判断并返回某子产品某窗口的>0概率展示值及样本串。

    优先级：
      1) 成立时间不足 → 返回提示文本；
      2) 无有效样本（但成立时间已足够）→ 返回「无数据」；
      3) 正常 → 返回 0-100 的两位小数概率。

    参数:
      values: 收益率序列
      est_date: 成立日期
      today: 统计日期
      window: 窗口字段前缀
      caliber: 日期口径（DATE_CALIBER_MONTH / DATE_CALIBER_DAY，默认自然月）

    返回:
      (概率展示值, 样本展示串)
        - 概率展示值：数值（0~100）或提示文本；样本串：如 '10/50' 或 ''
    """
    p, pos, n = prob_positive(values)
    if is_establishment_insufficient(est_date, today, window, caliber=caliber):
        text = insufficient_text(window)
        return text if text else NO_DATA_TEXT, ''
    if p is None:
        return NO_DATA_TEXT, ''
    return round(p * 100, 2), '%d/%d' % (pos, n)


# ============================================================
# 5. 按子产品列表拉取原始收益率序列（数据读取，与数据库解耦）
# ============================================================

def _in_list(values) -> str:
    """构造 SQL IN 列表（单引号转义，防止引号破坏）。"""
    return ",".join("'%s'" % str(v).replace("'", "''") for v in values)


def _fetch_rows(db, sql: str) -> List[Dict[str, Any]]:
    """执行 SQL 并返回行列表（dict 风格）。

    兼容两种连接对象约定：
      - 具有 cursor 属性（mydb_module.CMyDb）：使用 connect_db + cursor.execute + fetchall；
      - 具有 query_all 方法（net_value_metric_utils 约定）：直接调用 query_all。
    主要下游（CMyDb）使用 cursor 接口；query_all 为兼容扩展。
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


def fetch_positive_prob_window_series(sub_ids: List[str], window: str, today, db=None,
                                      yield_table_prefix: str = 'lh_dc_wealth_annualized_simple_return_',
                                      open_period_table: str = 'lh_dc_wealth_open_period_index',
                                      years: Optional[List[int]] = None,
                                      valid_only: bool = True) -> Dict[str, List[Any]]:
    """拉取各子产品在指定窗口下全部历史收益率序列（原始值，未做概率统计）。

    数据源：
      - 常规时间窗口：yield_table_prefix{年份} 表中 `{window}_{field_suffix}` 字段；
      - 投资周期（window='period'）：open_period_table 中 `period_{field_suffix}` 字段
        （period_end_date <= today 的已完成投资周期）。

    参数:
      sub_ids: 子产品ID列表
      window: 窗口字段前缀（'period' 走投资周期表，其余走收益率年份表）
      today: 统计日期
      db: 数据库连接（None 时返回空序列字典）
      yield_table_prefix: 收益率年份表前缀（默认单利表）
      open_period_table: 投资周期表名
      years: 参与追溯的年份列表（None 时自 2019 年至统计日期当年）
      valid_only: 是否仅取有效记录（valid=1，默认 True）。
                  **强制：投资周期等表存在 valid=0 无效数据，必须过滤，否则统计口径错误。**

    返回:
      {sub_id: [收益率原始值, ...]} （仅含非空记录；无记录子产品缺省为 []）
    """
    records = fetch_positive_prob_window_records(
        sub_ids, window, today, db=db, yield_table_prefix=yield_table_prefix,
        open_period_table=open_period_table, years=years, valid_only=valid_only)
    return {sid: [rec['value'] for rec in recs] for sid, recs in records.items()}


def fetch_positive_prob_window_records(sub_ids: List[str], window: str, today, db=None,
                                       yield_table_prefix: str = 'lh_dc_wealth_annualized_simple_return_',
                                       open_period_table: str = 'lh_dc_wealth_open_period_index',
                                       years: Optional[List[int]] = None,
                                       valid_only: bool = True) -> Dict[str, List[Dict[str, Any]]]:
    """拉取各子产品在指定窗口下的收益记录（含统计日期）。

    返回结构：{sub_id: [{'date': 统计日期, 'value': 收益率}, ...]}
      - 常规窗口 date 取 calculate_date；
      - 投资周期 date 取 period_end_date（已完成周期的结束日）。

    参数同 fetch_positive_prob_window_series。
    """
    if not sub_ids:
        return {}
    today_s = str(today)
    if years is None:
        years = list(range(2019, int(str(today)[:4]) + 1))

    wdef = POSITIVE_PROB_WINDOWS.get(window)
    if wdef is None:
        raise ValueError(f'不支持的收益率>0概率窗口: {window}')

    valid_filter = ' AND valid=1' if valid_only else ''
    raw: Dict[str, List[Dict[str, Any]]] = {}
    if window == 'period':
        field = f"period_{wdef.field_suffix}"
        sql = ("SELECT sub_id, period_end_date, %s FROM %s WHERE sub_id IN (%s) AND period_end_date <= '%s'%s"
               % (field, open_period_table, _in_list(sub_ids), today_s, valid_filter))
        for r in _fetch_rows(db, sql):
            raw.setdefault(r['sub_id'], []).append({'date': r.get('period_end_date'), 'value': r.get(field)})
    else:
        field = f"{window}_{wdef.field_suffix}"
        for yr in years:
            tbl = yield_table_prefix + str(yr)
            sql = ("SELECT sub_id, calculate_date, %s FROM %s WHERE sub_id IN (%s) AND calculate_date <= '%s'%s"
                   % (field, tbl, _in_list(sub_ids), today_s, valid_filter))
            for r in _fetch_rows(db, sql):
                raw.setdefault(r['sub_id'], []).append({'date': r.get('calculate_date'), 'value': r.get(field)})
    return raw


def latest_stat_date(records: List[Dict[str, Any]], only_non_null: bool = True) -> str:
    """从收益记录中取最新统计日期（YYYY-MM-DD 字符串）。

    参数:
      records: [{'date':..., 'value':...}, ...]（fetch_positive_prob_window_records 的单个子产品值）
      only_non_null: 是否仅统计非空收益率对应的记录（默认 True，与概率口径一致）

    返回:
      最新统计日期字符串；无有效记录时返回空串。
    """
    dates = []
    for rec in records or []:
        val = rec.get('value')
        if only_non_null and (val is None or pd.isna(val)):
            continue
        d = rec.get('date')
        if d is None or (not isinstance(d, str) and pd.isna(d)):
            continue
        dates.append(d)
    if not dates:
        return ''
    try:
        return pd.to_datetime(max(dates)).strftime('%Y-%m-%d')
    except Exception:
        return str(max(dates))


def build_positive_prob_map(sub_ids: List[str], window: str, today, db=None,
                            est_map: Optional[Dict[str, Any]] = None,
                            caliber: str = DATE_CALIBER_MONTH,
                            **fetch_kwargs) -> Dict[str, dict]:
    """组装某窗口下全部子产品的>0概率结果。

    参数:
      sub_ids: 子产品ID列表
      window: 窗口字段前缀
      today: 统计日期
      db: 数据库连接
      est_map: {sub_id: 成立日期}（供成立时间不足判定；缺省时按无成立日期处理）
      caliber: 日期口径（DATE_CALIBER_MONTH / DATE_CALIBER_DAY）
      fetch_kwargs: 透传给 fetch_positive_prob_window_series（如 yield_table_prefix 等）

    返回:
      {sub_id: {'prob': 概率或提示文本, 'sample': 样本串}}
    """
    raw = fetch_positive_prob_window_series(sub_ids, window, today, db=db, **fetch_kwargs)
    est_map = est_map or {}
    out = {}
    for sid in sub_ids:
        vals = raw.get(sid, [])
        est = est_map.get(sid)
        prob, sample = classify_positive_prob(vals, est, today, window, caliber=caliber)
        out[sid] = {'prob': prob, 'sample': sample}
    return out


# ============================================================
# 6. 批量生成统计列（为子产品宽表追加多窗口概率列）
# ============================================================

def build_positive_prob_columns(sub_ids: List[str], windows: List[str], today, db=None,
                                est_map: Optional[Dict[str, Any]] = None,
                                caliber: str = DATE_CALIBER_MONTH, **fetch_kwargs) -> Dict[str, dict]:
    """计算多个窗口的>0概率，返回 {窗口: {sub_id: {'prob','sample'}}}。

    参数:
      sub_ids: 子产品ID列表
      windows: 参与统计的窗口字段前缀列表（如 ['half','one_year','period']）
      today: 统计日期
      db: 数据库连接
      est_map: {sub_id: 成立日期}
      caliber: 日期口径（DATE_CALIBER_MONTH / DATE_CALIBER_DAY）
      fetch_kwargs: 透传给 fetch_positive_prob_window_series

    返回:
      {window: {sub_id: {'prob': 概率或提示, 'sample': 样本串}}}
    """
    result = {}
    for window in windows:
        result[window] = build_positive_prob_map(sub_ids, window, today, db=db, est_map=est_map,
                                                 caliber=caliber, **fetch_kwargs)
    return result
