#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
report_nav_fetcher - 单产品评价报告 - 份额净值/测算规模抓取
version: v1.0

用途:
  - 按 **份额 sub_id** 抓取成立以来的单位净值 / 累计净值序列（净值曲线）；
  - 抓取**测算规模**（最新统计日期）。

  复用 net_value_utils.query_net_value_history 与 cash_mgmt_utils.query_cash_mgmt_balance，
  不改动其逻辑。（信息比率不参与）
"""

__version__ = '1.0.0'

import datetime as _dt

from net_value_utils import query_net_value_history
from cash_mgmt_utils import query_cash_mgmt_balance


def _today():
    return _dt.date.today().strftime('%Y-%m-%d')


def fetch_share_nav_history(db, sub_id, date_start=None, date_end=None, logger=None) -> dict:
    """抓取份额成立以来的净值序列。

    Args:
        db: CMyDb 连接
        sub_id: 市场份额
        date_start: 起始日期（默认用 end_date 往前推宽限期）
        date_end: 结束日期（默认今天）
        logger: 日志

    Returns:
        dict: {
            'available': bool,
            'caliber': str,
            'dates': list[str],
            'unit_nav': list[float],
            'accumulated_nav': list[float],
            'scope': {'start','end','window':'since_inception'},
        }
    """
    date_end = date_end or _today()
    if date_start is None:
        # 成立以来：给一个足够早的起始（净值库最早约 2019）
        date_start = '2019-01-01'

    if logger:
        logger.info(f'[评价报告] 份额净值历史抓取: sub_id={sub_id}, {date_start} ~ {date_end}')

    df = query_net_value_history(db, [sub_id], date_start, date_end, logger=logger)
    if df is None or df.empty:
        return {
            'available': False,
            'caliber': f'份额净值口径：sub_id={sub_id}（暂无净值数据）',
            'dates': [], 'unit_nav': [], 'accumulated_nav': [],
            'scope': {'start': None, 'end': None, 'window': 'since_inception'},
        }

    # 按日期排序；同一日期优先保留 is_initial=0（披露净值）
    df = df.copy()
    df['net_worth_date'] = df['net_worth_date'].astype(str)
    df['is_initial'] = pd_to_int(df.get('is_initial'))
    df = df.sort_values(['net_worth_date', 'is_initial'], ascending=[True, True])
    df = df.drop_duplicates(subset=['net_worth_date'], keep='first')

    dates = [str(v)[:10] for v in df['net_worth_date']]
    unit_nav = [to_float(v) for v in df.get('net_worth')]
    accum_nav = [to_float(v) for v in df.get('accumulated_net')]

    return {
        'available': True,
        'caliber': f'份额净值口径：sub_id={sub_id}（对应登记编码的该份额）',
        'dates': dates,
        'unit_nav': unit_nav,
        'accumulated_nav': accum_nav,
        'scope': {'start': dates[0], 'end': dates[-1], 'window': 'since_inception'},
    }


def fetch_latest_scale(db, sub_id, statistics_date=None, logger=None) -> dict:
    """抓取份额最新测算规模（子产品维度）。

    Args:
        db: CMyDb 连接
        sub_id: 市场份额
        statistics_date: 统计日期（默认今天）
        logger: 日志

    Returns:
        dict: {scale_type:'测算规模', scale_amount(万元), scale_unit, scale_currency,
               scale_date, scale_source}
    """
    statistics_date = statistics_date or _today()
    try:
        df = query_cash_mgmt_balance(
            db, [sub_id], statistics_date=statistics_date,
            dimension='sub', caliber='estimated', trace='earliest',
            logger=logger,
        )
    except Exception as e:
        if logger:
            logger.warn(f'[评价报告] 测算规模抓取失败: {e}')
        df = None

    if df is None or df.empty:
        return {
            'scale_type': '测算规模', 'scale_amount': None, 'scale_unit': '万元',
            'scale_currency': '人民币', 'scale_date': None, 'scale_source': None,
        }

    row = df.iloc[0]
    sd = row.get('存续规模统计日期')
    return {
        'scale_type': '测算规模',
        'scale_amount': to_float(row.get('存续规模（万元）')),
        'scale_unit': '万元',
        'scale_currency': '人民币',
        'scale_date': str(sd)[:10] if sd is not None else None,
        'scale_source': row.get('存续规模来源'),
    }


# 小工具
def to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def pd_to_int(series):
    import pandas as pd
    if series is None:
        return pd.Series([], dtype='float64')
    return pd.to_numeric(series, errors='coerce')
