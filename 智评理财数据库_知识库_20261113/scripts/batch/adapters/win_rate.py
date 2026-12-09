# -*- coding: utf-8 -*-
"""
win_rate - _exec_win_rate 业务适配器（「胜率计算」主题 v2.0.0）

业务定位：按「观测口径 × 比较对象 × 比较方式 × 统计周期」计算单产品胜率。
  - 胜率口径（多选）：每日年化 / 近7日年化 / 持有 N 天年化；
  - 胜率比较对象（多选）：与 0 / 与基准下限 / 与基准上限 / 用户自定义阈值；
  - 胜率比较方式（单选）：严格大于 / 大于等于；
  - 胜率统计周期（多选，10 项）：近7日…近3年 / 本季以来 / 今年以来 / 成立以来（= 统计区间）；
  - 条件项：持有天数（口径③）、基准缺失处理（对象②③）、自定义阈值（对象④）、导出布局（多选时）。

本模块仅做参数解析与委托；胜率算法与取数统一在 scripts/win_rate_utils.py，
导出管线统一在 scripts/export_win_rate.py。
"""

import datetime
import os
import re
from typing import Dict, List

from task_router import (
    TaskResult,
    parse_org_scope,
    parse_date_info,
    resolve_org_ids,
    resolve_output_dir,
    make_timestamp,
    build_export_filename,
    build_check_filename,
    scan_excel_stats,
    find_check_file,
)

# 任务内容中的周期关键词 → 统计周期键
_CONTENT_PERIOD_PATTERNS = (
    ('seven_day', ('近7日', '近七日', '7日')),
    ('month', ('近1个月', '近1月', '近一个月', '近一月', '30天')),
    ('quarter', ('近3个月', '近3月', '近三个月', '近三月', '90天')),
    ('half', ('近半年', '近6个月', '近6月', '180天')),
    ('one_year', ('近1年', '近一年', '近12个月', '365天')),
    ('two_year', ('近2年', '近两年')),
    ('three_year', ('近3年', '近三年')),
    ('this_quarter', ('本季以来', '本季度以来')),
    ('this_year', ('今年以来', '年初以来')),
    ('establishment', ('成立以来',)),
)


def _get_conf_value(name: str, default: str = '') -> str:
    """从确认项注册表读取用户确认值。"""
    try:
        from confirmation_status import get_records
        rec = get_records().get(name)
        if rec and getattr(rec, 'value', None):
            return str(rec.value).strip()
    except Exception:
        pass
    return default


def _split_multi(value: str) -> List[str]:
    return [x.strip() for x in re.split(r'[；;、,，\n]+', str(value or '')) if x.strip()]


def parse_periods_from_content(content: str) -> List[str]:
    """从任务内容中抽取统计周期（需求已写明周期时复用）。"""
    text = str(content or '')
    if '全部周期' in text or '所有周期' in text or '全部统计周期' in text:
        return list(dict.fromkeys(k for k, _ in _CONTENT_PERIOD_PATTERNS))
    found = []
    for key, keywords in _CONTENT_PERIOD_PATTERNS:
        if any(kw in text for kw in keywords):
            found.append(key)
    return found


def parse_hold_days_from_content(content: str) -> str:
    """从任务内容中解析「持有 N 天」的天数。"""
    text = str(content or '')
    match = re.search(r'持有\s*(\d+)\s*天', text)
    if match:
        return match.group(1)
    match = re.search(r'每\s*(\d+)\s*天', text)
    if match:
        return match.group(1)
    return ''


def _exec_win_rate(task: Dict, logger=None) -> TaskResult:
    """「胜率计算」主题适配器。"""
    import mydb_module as mm
    from export_win_rate import export_win_rate
    import win_rate_utils as wru

    content = task.get('任务内容', '')
    date_info = parse_date_info(content)

    # 1) 统计日期
    stat_date = (
        _get_conf_value('统计日期', '')
        or date_info.get('date')
        or datetime.date.today().strftime('%Y-%m-%d')
    )

    # 2) 胜率口径（多选，强制）
    calibers = _split_multi(_get_conf_value('胜率口径', ''))
    if not calibers:
        raise ValueError(
            '胜率口径未确认：至少选择一项（每日年化/近7日年化/持有N天年化）'
        )
    caliber_keys = wru.normalize_observation_calibers(calibers)

    # 3) 比较对象（多选，强制）
    targets = _split_multi(_get_conf_value('胜率比较对象', ''))
    if not targets:
        raise ValueError('胜率比较对象未确认：至少选择一项（零/基准下限/基准上限/自定义阈值）')
    target_keys = wru.normalize_targets(targets)

    # 4) 比较方式（单选，强制）
    compare = wru.normalize_compare(_get_conf_value('胜率比较方式', ''))

    # 5) 统计周期（多选，强制；需求已写明时可复用）
    periods_value = _get_conf_value('胜率统计周期', '')
    if periods_value:
        period_keys = wru.normalize_periods(_split_multi(periods_value))
    else:
        content_periods = parse_periods_from_content(content)
        if not content_periods:
            raise ValueError(
                '胜率统计周期未确认：必须由用户确定（可选：近7日/近1月/近3月/近半年/'
                '近1年/近2年/近3年/本季以来/今年以来/成立以来）'
            )
        period_keys = wru.normalize_periods(content_periods)

    # 6) 条件项：持有天数（仅口径③）
    hold_days = None
    if wru.OBS_HOLD in caliber_keys:
        raw_days = _get_conf_value('胜率持有天数', '') or parse_hold_days_from_content(content)
        hold_days = wru.normalize_hold_days(raw_days)

    # 7) 条件项：自定义阈值（仅对象④）
    custom_threshold = None
    if wru.TARGET_CUSTOM in target_keys:
        raw = _get_conf_value('胜率自定义阈值', '').replace('%', '').strip()
        if not raw:
            raise ValueError('比较对象含「用户自定义阈值」时，必须确认「胜率自定义阈值」')
        custom_threshold = float(raw)

    # 8) 条件项：基准缺失处理（仅对象②③）
    missing_policy = wru.MISSING_DROP
    if any(t in (wru.TARGET_BENCH_LOWER, wru.TARGET_BENCH_UPPER) for t in target_keys):
        missing_policy = wru.normalize_missing_policy(_get_conf_value('胜率基准缺失处理', ''))

    # 9) 条件项：导出布局（口径或对象多选时追问；未确认时默认多 Sheet）
    layout_value = _get_conf_value('胜率导出布局', '')
    if len(caliber_keys) > 1 or len(target_keys) > 1:
        layout = wru.normalize_layout(layout_value)
    else:
        layout = wru.LAYOUT_SINGLE_SHEET

    # 10) 产品维度
    dimension_value = _get_conf_value('产品维度', '①子产品维度')
    product_dimension = 'product' if ('母产品' in dimension_value or dimension_value.startswith('②')) else 'sub'

    # 11) 机构范围 / 指定产品清单
    org_name, org_type = parse_org_scope(content)
    db = mm.CMyDb(dbname='lh_dc_wealth_investment')
    db.connect_db()
    try:
        from specified_product_utils import resolve_specified_scope
        specified = resolve_specified_scope(task, db, dimension='sub')
        target_sub_ids = specified.sub_ids if specified is not None else None
        if target_sub_ids:
            org_ids = specified.org_ids
            org_name, org_type = None, None
        else:
            org_ids = resolve_org_ids(org_name, org_type, db=db)

        extra_where = None
        if org_ids:
            id_list = ','.join(str(int(i)) for i in org_ids if i)
            extra_where = f's.org_id IN ({id_list})'

        if logger:
            logger.info(
                f'[胜率计算] 统计日期={stat_date}，口径={caliber_keys}，对象={target_keys}，'
                f'方式={compare}，周期={period_keys}，持有天数={hold_days}，'
                f'缺失处理={missing_policy}，布局={layout}，维度={product_dimension}'
            )

        # 12) 输出路径
        output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
        timestamp = make_timestamp()
        export_path = os.path.join(output_dir, build_export_filename(task, timestamp))
        os.makedirs(output_dir, exist_ok=True)

        # 13) 委托权威导出模块
        df = export_win_rate(
            db=db,
            stat_date=stat_date,
            periods=period_keys,
            calibers=caliber_keys,
            targets=target_keys,
            compare=compare,
            hold_days=hold_days,
            custom_threshold=custom_threshold,
            missing_policy=missing_policy,
            sub_ids=target_sub_ids,
            product_dimension=product_dimension,
            extra_where=extra_where,
            output_path=export_path,
            layout=layout,
            logger=logger,
            task_context=task,
        )
    finally:
        try:
            db.condb.close()
        except Exception:
            pass

    if df is None or df.empty:
        if logger:
            logger.warn('[胜率计算] 结果为空')
        return TaskResult()

    row_count, sheet_count = scan_excel_stats(export_path) if os.path.exists(export_path) else (0, 0)
    check_filename = build_check_filename(task, timestamp)
    check_file = find_check_file(output_dir, check_filename)

    return TaskResult(
        export_file=export_path if os.path.exists(export_path) else None,
        check_file=check_file,
        product_count=int(len(df)),
        row_count=row_count,
        sheet_count=sheet_count,
    )