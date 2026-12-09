#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_win_rate - 「胜率计算」主题导出入口（v2.0.0）

口径见 win_rate_utils 模块头。本模块负责：
  1. 解析产品范围（子产品维度 / 母产品维度代表份额）；
  2. 判定现金管理类（复利）与其他产品（单利）；
  3. 按 观测口径 × 统计周期 取区间内全部日频观测（含空值行，用于填充率）；
  4. 按 比较对象 × 比较方式 × 基准缺失处理 汇总胜率；
  5. 按用户确认的「导出布局」输出（单表多列 / 单 Excel 多 Sheet / 多 Excel）。
"""

from __future__ import annotations

import os
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

import win_rate_utils as wru
from net_value_metric_utils import (
    SUB_PRODUCT_TABLE,
    YIELD_TABLE_COMPOUND,
    YIELD_TABLE_SIMPLE,
)

__version__ = '2.0.0'

INVESTMENT_TYPE_LABELS = {
    1: '固定收益类',
    2: '权益类',
    3: '商品及金融衍生品类',
    4: '混合类',
    5: '现金管理类',
}

BASE_COLUMNS = ['子产品ID', '产品ID', '登记编码', '发行机构销售代码', '投资性质']

STAT_SUFFIXES = wru.STAT_SUFFIXES


def _chunked_in(column: str, ids: Sequence[str], chunk_size: int = 3000) -> str:
    return wru._chunked_in(column, ids, chunk_size)


def query_sub_product_base(db, sub_ids: Optional[Sequence[str]] = None,
                           extra_where: Optional[str] = None) -> pd.DataFrame:
    """取子产品基础信息（子产品ID/产品ID/登记编码/销售代码/投资性质/份额标记）。"""
    conds = ['s.valid = 1', '(s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)']
    if sub_ids:
        cond = _chunked_in('s.sub_id', sub_ids)
        if cond:
            conds.append(cond)
    if extra_where:
        conds.append(f'({extra_where})')

    sql = (
        "SELECT s.sub_id AS 子产品ID, s.product_id AS 产品ID, "
        "       s.product_code AS 登记编码, s.sale_code AS 发行机构销售代码, "
        "       s.main_flag AS 子产品主标识, s.is_initial AS 是否初始份额, "
        "       c.investment_type AS 投资性质代码 "
        f"FROM {SUB_PRODUCT_TABLE} s "
        f"LEFT JOIN {wru.CLASSIFICATION_TABLE} c "
        "  ON s.product_id = c.product_id AND c.valid = 1 "
        f"WHERE {' AND '.join(conds)}"
    )
    rows = db.read_data(sql) or []
    if not rows:
        return pd.DataFrame(columns=BASE_COLUMNS + ['子产品主标识', '是否初始份额', '投资性质代码'])
    df = pd.DataFrame(rows)
    df['子产品ID'] = df['子产品ID'].astype(str)
    df['投资性质代码'] = pd.to_numeric(df['投资性质代码'], errors='coerce')
    df = df.drop_duplicates(subset=['子产品ID'], keep='first').reset_index(drop=True)
    df['投资性质'] = df['投资性质代码'].map(INVESTMENT_TYPE_LABELS).fillna('')
    return df


def _split_by_yield_type(base: pd.DataFrame) -> Dict[str, List[str]]:
    cash = base.loc[base['投资性质代码'] == wru.INVESTMENT_TYPE_CASH_MGMT, '子产品ID'].tolist()
    other = base.loc[base['投资性质代码'] != wru.INVESTMENT_TYPE_CASH_MGMT, '子产品ID'].tolist()
    return {YIELD_TABLE_COMPOUND: cash, YIELD_TABLE_SIMPLE: other}


def build_observation_index(
    db,
    specs: Sequence[Dict[str, object]],
    periods: Sequence[str],
    ids_by_type: Dict[str, List[str]],
    start_dates: Dict[str, object],
    stat_date: str,
    logger=None,
) -> Tuple[Dict[Tuple[str, str, str], pd.DataFrame], List[str], Dict[Tuple[str, str, str], int]]:
    """取数并按统计区间裁剪，返回 (观测索引, 口径标签列表, 应有观测数索引)。"""
    obs_index: Dict[Tuple[str, str, str], pd.DataFrame] = {}
    expected_index: Dict[Tuple[str, str, str], int] = {}
    caliber_tags: List[str] = []

    for spec in specs:
        tag = wru.caliber_output_tag(spec)
        if tag in caliber_tags:
            continue
        caliber_tags.append(tag)
        window_days = int(spec.get('hold_days') or 0)
        for yield_type, ids in ids_by_type.items():
            if not ids:
                continue
            for period in periods:
                bounds = wru.period_bounds(period, stat_date, {sid: start_dates.get(sid) for sid in ids})
                if not bounds:
                    continue
                sql_start = min(b[0] for b in bounds.values()).strftime('%Y-%m-%d')
                sql_end = pd.Timestamp(stat_date).strftime('%Y-%m-%d')
                if spec['caliber'] == wru.OBS_HOLD and not spec.get('window'):
                    df = wru.fetch_custom_hold_observations(
                        db, ids, int(spec['hold_days']), yield_type, sql_start, sql_end)
                else:
                    df = wru.fetch_observations(db, ids, spec, yield_type, sql_start, sql_end)
                if df is None or df.empty:
                    continue
                for sid, g in df.groupby('sub_id', sort=False):
                    begin, end = bounds.get(str(sid), (None, None))
                    if begin is None:
                        continue
                    g2 = g[(g['calculate_date'] >= begin) & (g['calculate_date'] <= end)]
                    if g2.empty:
                        continue
                    obs_index[(tag, period, str(sid))] = g2
                    expected_index[(tag, period, str(sid))] = wru.expected_observation_count(
                        len(g2), window_days, begin, start_dates.get(str(sid)))
                if logger:
                    logger.info(
                        f'[胜率计算] 取数完成：口径={tag}，周期={wru.WIN_RATE_PERIODS[period]}，'
                        f'表={yield_type}，行数={len(df)}'
                    )
    return obs_index, caliber_tags, expected_index


def _caliber_columns(columns: Sequence[str], tag: str) -> List[str]:
    return [c for c in columns if tag in str(c) and str(c).endswith(STAT_SUFFIXES)]


def _excel_cell(value):
    """把缺失值归一为 None（openpyxl 不接受 NaN/pd.NA）。"""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        return value
    return value


def _layout_multi_sheet(xlsx_path: str, df: pd.DataFrame, caliber_tags: Sequence[str]) -> None:
    """按口径追加拆分 Sheet，并保留全列「数据底稿」。

    拆分 Sheet 与标准底稿保持同一结构：第 1 行生成时间、第 2 行说明、第 3 行空行、
    第 4 行表头，使 stat_pipeline.load_data_draft（读 workbook.properties.title 的
    header_row=4）能正确读取，避免把首行数据误当表头。
    """
    from datetime import datetime

    from openpyxl import load_workbook
    from openpyxl.styles import Font, PatternFill

    wb = load_workbook(xlsx_path)
    base_cols = [c for c in df.columns if not any(c.endswith(s) for s in STAT_SUFFIXES)]
    for tag in caliber_tags:
        cols = base_cols + _caliber_columns(df.columns, tag)
        sheet_name = f'数据底稿_{tag}'
        if sheet_name in wb.sheetnames:
            del wb[sheet_name]
        ws = wb.create_sheet(sheet_name)
        ws['A1'] = f'生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'
        ws['A2'] = (f'数据底稿（{tag} 口径拆分）：共 {len(df)} 行 x {len(cols)} 列；'
                    f'全列结果见「数据底稿」Sheet')
        for j, col in enumerate(cols, start=1):
            cell = ws.cell(row=4, column=j, value=col)
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='4472C4')
        for row in df[cols].itertuples(index=False):
            ws.append([_excel_cell(v) for v in row])
    wb.save(xlsx_path)


def export_win_rate(
    db,
    stat_date: str,
    periods: Sequence[str],
    calibers: Sequence[str],
    targets: Sequence[str],
    compare: str,
    hold_days: Optional[int] = None,
    custom_threshold: Optional[float] = None,
    missing_policy: str = wru.MISSING_DROP,
    sub_ids: Optional[Sequence[str]] = None,
    product_dimension: str = 'sub',
    extra_where: Optional[str] = None,
    output_path: Optional[str] = None,
    layout: str = wru.LAYOUT_MULTI_SHEET,
    logger=None,
    task_context: Optional[dict] = None,
) -> pd.DataFrame:
    """计算并导出胜率（多口径 / 多比较对象 / 多统计周期）。"""
    period_keys = wru.normalize_periods(periods)
    caliber_keys = wru.normalize_observation_calibers(calibers)
    target_keys = wru.normalize_targets(targets)
    compare_key = wru.normalize_compare(compare)
    layout_key = wru.normalize_layout(layout)
    missing_key = wru.normalize_missing_policy(missing_policy)

    specs = wru.build_caliber_specs(caliber_keys, hold_days=hold_days)
    if wru.TARGET_CUSTOM in target_keys and custom_threshold is None:
        raise ValueError('比较对象含「用户自定义阈值」时，必须提供 custom_threshold')

    # 1) 产品范围
    base = query_sub_product_base(db, sub_ids=sub_ids, extra_where=extra_where)
    if base.empty:
        if logger:
            logger.warn('[胜率计算] 产品范围为空')
        return pd.DataFrame()

    if str(product_dimension).lower() in ('product', 'mother', '母产品'):
        from export_establishment_situation import dedupe_mother_product
        base = dedupe_mother_product(base)
        if logger:
            logger.info(f'[胜率计算] 母产品维度：去重后 {len(base)} 个代表份额')

    scope_ids = base['子产品ID'].tolist()
    ids_by_type = _split_by_yield_type(base)
    start_dates = wru.query_sub_product_start_dates(db, scope_ids)

    if logger:
        logger.info(
            f'[胜率计算] 产品数={len(scope_ids)}，口径={caliber_keys}，周期={period_keys}，'
            f'对象={target_keys}，比较方式={compare_key}，布局={layout_key}'
        )

    # 2) 取数
    obs_index, caliber_tags, expected_index = build_observation_index(
        db, specs, period_keys, ids_by_type, start_dates, stat_date, logger=logger
    )

    # 3) 汇总
    stat_df = wru.compute_win_rate_table(
        obs_by_spec=obs_index,
        universe=scope_ids,
        periods=period_keys,
        targets=target_keys,
        compare=compare_key,
        caliber_tags=caliber_tags,
        missing_policy=missing_key,
        custom_threshold=custom_threshold,
        expected_map=expected_index,
    )

    # 4) 合并基础信息
    df = base[BASE_COLUMNS].merge(stat_df, on='子产品ID', how='left')
    df['收益率统计日期'] = stat_date
    df['计息方式'] = base.set_index('子产品ID')['投资性质代码'].map(
        lambda x: '复利' if x == wru.INVESTMENT_TYPE_CASH_MGMT else '单利'
    ).reindex(df['子产品ID']).values

    # 5) 基础信息补齐（R006）
    basic_cols: List[str] = []
    try:
        from basic_info_fields import DEFAULT_BASIC_FIELDS_ORDER
        import query_engine as _qe
        org_rows = db.read_data('SELECT id FROM lh_dc_wealth_org WHERE valid = 1') or []
        org_ids = [int(r['id']) for r in org_rows if r.get('id') is not None]
        basic = _qe.mysql_query_basic_info(
            db, target_org_ids=org_ids, target_date=stat_date,
            fields_cn=list(DEFAULT_BASIC_FIELDS_ORDER),
            logger=logger, survival_type='no_filter', product_dimension='sub',
            target_sub_ids=list(scope_ids), enable_dedupe=False,
        )
        if basic is not None and not basic.empty:
            drop_cols = [c for c in df.columns if c in basic.columns and c != '子产品ID']
            df = basic.merge(df.drop(columns=drop_cols), on='子产品ID', how='right')
            basic_cols = [c for c in DEFAULT_BASIC_FIELDS_ORDER if c in df.columns]
    except Exception as exc:
        if logger:
            logger.warn(f'[胜率计算] 基础信息补齐失败（不影响胜率）：{exc}')

    # 6) 列序
    stat_cols: List[str] = []
    for period in period_keys:
        label = wru.WIN_RATE_PERIODS[period]
        for tag in caliber_tags:
            for target in target_keys:
                prefix = f'{label}{tag}{wru.TARGET_LABELS[target]}'
                stat_cols += [f'{prefix}{s}' for s in STAT_SUFFIXES]
    head = basic_cols if basic_cols else BASE_COLUMNS
    ordered = head + ['计息方式', '收益率统计日期'] + [c for c in stat_cols if c in df.columns]
    df = df[[c for c in ordered if c in df.columns]].reset_index(drop=True)

    # 7) 导出
    if output_path:
        overview_config = {
            'export_source': 'win_rate',
            'target_date': stat_date,
            'product_dimension': product_dimension,
            'win_rate_calibers': [wru.caliber_output_tag(s) for s in specs],
            'win_rate_periods': [wru.WIN_RATE_PERIODS[p] for p in period_keys],
            'win_rate_targets': [wru.TARGET_LABELS[t] for t in target_keys],
            'win_rate_compare': wru.COMPARE_LABELS[compare_key],
            'hold_days': hold_days if any(c == wru.OBS_HOLD for c in caliber_keys) else None,
            'missing_policy': wru.MISSING_LABELS[missing_key] if any(
                t in (wru.TARGET_BENCH_LOWER, wru.TARGET_BENCH_UPPER) for t in target_keys) else None,
            'custom_threshold': custom_threshold,
            'layout': wru.LAYOUT_LABELS[layout_key],
        }
        extra_info = {
            '业务主题': '胜率计算',
            '统计日期': stat_date,
            '胜率口径': '、'.join(overview_config['win_rate_calibers']),
            '统计周期': '、'.join(overview_config['win_rate_periods']),
            '比较对象': '、'.join(overview_config['win_rate_targets']),
            '比较方式': wru.COMPARE_LABELS[compare_key],
            '持有天数': overview_config['hold_days'],
            '基准缺失处理': overview_config['missing_policy'],
            '导出布局': wru.LAYOUT_LABELS[layout_key],
        }
        uniqueness = ['登记编码'] if str(product_dimension).lower() in ('product', 'mother', '母产品') \
            else ['登记编码', '发行机构销售代码']
        check_spec = {
            'product_scope': {
                'dimension': product_dimension,
                'export_source': 'win_rate',
                'target_date': stat_date,
            },
            'uniqueness_fields': uniqueness,
            'uniqueness_dimension': 'product' if len(uniqueness) == 1 else 'sub',
            'uniqueness_composite_enabled': True,
            'uniqueness_date_type': '',
            'overview_config': overview_config,
            'overview_extra_info': extra_info,
        }
        sort_config = {
            'sort_columns': (
                [('登记编码', True)] if len(uniqueness) == 1
                else [('登记编码', True), ('发行机构销售代码', True)]
            ),
            'description': '登记编码升序（子产品维度追加发行机构销售代码升序）',
        }

        from query_engine import export_unified_excel

        if layout_key == wru.LAYOUT_MULTI_FILE and len(caliber_tags) > 1:
            root, ext = os.path.splitext(output_path)
            for tag in caliber_tags:
                cols = [c for c in df.columns if not any(c.endswith(s) for s in STAT_SUFFIXES)] \
                    + _caliber_columns(df.columns, tag)
                export_unified_excel(
                    df_summary=df[cols], es_results={}, df_basic_raw=df[cols],
                    output_path=f'{root}_{tag}{ext}', logger=logger,
                    sort_config=sort_config, overview_config=overview_config,
                    check_requirement_spec=check_spec, task_context=task_context,
                )
        else:
            export_unified_excel(
                df_summary=df, es_results={}, df_basic_raw=df,
                output_path=output_path, logger=logger,
                sort_config=sort_config, overview_config=overview_config,
                check_requirement_spec=check_spec, task_context=task_context,
            )
            if layout_key == wru.LAYOUT_MULTI_SHEET and len(caliber_tags) > 1:
                if os.path.exists(output_path):
                    _layout_multi_sheet(output_path, df, caliber_tags)
                elif logger:
                    logger.warn(f'[胜率计算] 主文件未生成（导出可能被门禁拦截），跳过多 Sheet 拆分：{output_path}')

        if logger:
            logger.info(f'[胜率计算] 导出完成：{output_path}')

    return df