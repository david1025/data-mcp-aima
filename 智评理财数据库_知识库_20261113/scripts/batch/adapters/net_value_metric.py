# -*- coding: utf-8 -*-
"""
net_value_metric - _exec_net_value_metric 业务适配器（v2.4 架构迁移）

业务适配器独立存放于 scripts/batch/adapters/（规范：任务代码分离策略）。
本模块仅包含「指标计算」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

[修复 v1.1] 正式导出管线对齐：
  - 原实现调用 export_net_value_metric(org_ids=..., calibers=..., non_interactive=..., output_path=...)
    与底层函数签名不符（底层无这些参数且无 **kwargs），运行必然 TypeError；且底层只返回数据字典、
    不写 Excel / 不生成概览 / 不生成检查报告，导致无法走正式流程。
  - 现改为：解析 field_filters(开放类型/最短持有期限等产品盘口径) → mysql_query_basic_info 圈定 sub_ids
    → 复用底层 export_net_value_metric(sub_ids=..., db_connector) 取指标 → 合并基础信息+指标+测算规模
    → 统一走 export_unified_excel(概览+固定样式+规范36检查) → 生成 _概览.md / _检查.md / _检查附表.xlsx。
  - 新增时间口径「今年以来(this_year)」支持。

[修复 v1.2] 混合范围收益率表选择（现金管理类必须走复利）：
  - 原实现 _apply_yield_table_type 在混合范围（现金管理类 + 其他）下把 mixed 折叠为
    **单利**，导致现金管理类产品被按单利表取数，与《净值计算指标导出底层逻辑》§3.3 不符。
  - 现改为 _plan_yield_queries 规划取数批次：全部现金管理类→复利表；全部非现金→单利表；
    混合范围→按 investment_type 拆分 sub_ids，分别查复利/单利两张表再合并，
    保证「现金管理类必须走复利」，且各批次的取值与统计日期同源于各自表。
  - _apply_yield_table_type 保留为兼容入口（返回规划后全部查询指标键）。

[新增 v2.7] 最大回撤时间列（2026-09-23）：
  - 任务内容提及最大回撤开始/结束/修复日期时，并入代码指标键交由引擎取数
    （数据源 lh_dc_wealth_max_drawdown_time_{年份}），列名经 net_value_metric_utils v2.6.1
    规范化为「{窗口}最大回撤开始/结束/修复日期」；
  - 提及「最大回撤持续时间/修复时间（天）」时，由共享模块 max_drawdown_time_utils
    在三日期之上现算「{窗口}最大回撤持续时间（天）/修复时间（天）」；
  - 向后兼容：未提及以上关键词时，导出行为与既有完全一致。
"""

import datetime
import os
from typing import Dict

import pandas as pd
from task_router import (
    TaskResult, parse_org_scope, parse_date_info, resolve_org_ids, resolve_output_dir,
    make_timestamp, build_export_filename, scan_excel_stats, _resolve_export_name, _load_local_module,
)


# v2.6.1 新增：全市场取数分批阈值。
#   底层 export_net_value_metric 会把 sub_ids 全部内联为 IN (...) 且按年 UNION，
#   全市场（十几万 sub_id）下单条 SQL 极大、取数极慢；改为按此阈值分批取数再合并。
_SUB_ID_CHUNK_SIZE = 2000


def _chunked(seq, size):
    """把序列按固定长度切块（用于把巨大 sub_id 列表拆成小批 SQL）。"""
    if not size or size <= 0:
        yield list(seq)
        return
    seq = list(seq)
    for i in range(0, len(seq), size):
        yield seq[i:i + size]


def _fetch_metric_frames(export_fn, base_kwargs, calls, chunk_size=_SUB_ID_CHUNK_SIZE):
    """按批次 + 按 sub_id 分块调用底层指标导出，返回拼接后的 DataFrame 列表。

    v2.6.1：避免把十几万 sub_id 一次性内联进单条 SQL（全市场取数极慢）。
    每块结果按子产品ID 各自聚合，最终由调用方 concat + merge，结果与单次取数等价。
    """
    frames = []
    for call_metrics, call_sub_ids in calls:
        if not call_metrics or not call_sub_ids:
            continue
        for chunk in _chunked(call_sub_ids, chunk_size):
            metric_result = export_fn(metrics=call_metrics, sub_ids=chunk, **base_kwargs)
            frame = _rows_to_dataframe(metric_result.get('data') or [],
                                       metric_result.get('column_labels') or {})
            if frame is not None and not frame.empty:
                frames.append(frame)
    return frames


def _exec_net_value_metric(task: Dict, logger=None) -> TaskResult:
    """指标计算适配器（任务 25-27）"""
    content = task.get('任务内容', '')
    org_name, org_type = parse_org_scope(content)
    date_info = parse_date_info(content)
    target_date = date_info.get('date') or datetime.datetime.now().strftime('%Y-%m-%d')

    import mydb_module as mm
    db = mm.CMyDb(dbname='lh_dc_wealth_investment')
    db.connect_db()
    try:
        # 指定产品范围（可选）：任务级 sub_id 白名单（直接给定或清单文件匹配）优先于机构圈定
        from specified_product_utils import resolve_specified_scope
        _specified = resolve_specified_scope(task, db, dimension='sub')
        if _specified is not None:
            org_ids = _specified.org_ids
            if not org_ids:
                raise ValueError('指定产品清单无法解析匹配份额的发行机构 ID')
        else:
            org_ids = resolve_org_ids(org_name, org_type, db=db)
            if not org_ids:
                raise ValueError(f'未找到匹配机构: {org_name or org_type}')
    except Exception:
        try:
            db.condb.close()
        except Exception:
            pass
        raise
    sub_id_whitelist = _specified.sub_ids if _specified is not None else None

    # 读取用户确认项（机构范围 / 业务字段筛选 / 存续模式 / 统计日期 / 指标口径等）
    from confirmation_status import get_records as _get_conf_records
    _records = _get_conf_records()

    def _get_value(name, default=''):
        rec = _records.get(name)
        if rec and getattr(rec, 'value', None):
            return str(rec.value).strip()
        return default

    # 存续产品模式 → survival_type
    _surv_value = _get_value('存续产品模式', '①统计日期存续')
    if '最新日期存续' in _surv_value or _surv_value.startswith('②'):
        survival_type = 'point_today'
    elif '统计区间存续' in _surv_value or _surv_value.startswith('③'):
        survival_type = 'range'
    elif '不限定日期但需要成立' in _surv_value or _surv_value.startswith('④'):
        survival_type = 'no_date_founded'
    elif '不限定日期但需要已经成立' in _surv_value or _surv_value.startswith('⑤'):
        survival_type = 'no_date_established'
    elif '日期和状态不限制' in _surv_value or _surv_value.startswith('⑥'):
        survival_type = 'no_filter'
    else:
        survival_type = 'point'

    # 业务字段筛选（产品范围，如 开放类型=最短持有期型、最短持有期限=7天）
    field_filters = _build_field_filters(content)

    # 指标范围
    metrics, calibers = _parse_metrics_calibers(content)

    # 最大回撤时间列（v2.7）：把回撤三日期 / 持续-修复天数并入指标键
    _dd_dates, _dd_durations = _parse_drawdown_time_request(content)
    _dd_bases = set(_dd_dates)
    if _dd_durations:
        # 天数须由三日期派生，即使未显式请求也一并取数，派生后再剔除
        _dd_bases |= set(_DRAWDOWN_DATE_BASES)
    for _w in calibers:
        for _b in sorted(_dd_bases):
            _key = f'{_w}_{_b}'
            if _key not in metrics:
                metrics.append(_key)

    # v2.8 配对导出（用户确认 2026-09-23）：请求回撤"持续/修复时间（天）"时，
    #   必须同时导出对应窗口的「最大回撤值」，并展示其统计日期（配对不拆散）。
    if _dd_durations:
        for _w in calibers:
            _key = f'{_w}_max_drawdown'
            if _key not in metrics:
                metrics.append(_key)

    # 收益率口径
    _yield_value = _get_value('净值指标收益率口径', '②计算收益率')
    from net_value_metric_utils import YIELD_CALIBER_DISCLOSED, YIELD_CALIBER_CALCULATED
    yield_caliber = YIELD_CALIBER_CALCULATED
    if '披露' in _yield_value or _yield_value.startswith('①'):
        yield_caliber = YIELD_CALIBER_DISCLOSED

    # 统计方式 / 追溯
    _stats_value = _get_value('净值指标统计方式', '①时点统计')
    stats_mode = 'point' if ('时点' in _stats_value or _stats_value.startswith('①')) else 'interval'
    _trace_value = _get_value('历史追溯范围', '①追溯到最久')
    trace_range = 'earliest'
    if '指定年份' in _trace_value or _trace_value.startswith('②'):
        trace_range = 'year'
    elif '指定期限' in _trace_value or _trace_value.startswith('③'):
        trace_range = 'period'

    # 业绩比较基准
    include_benchmark = '业绩比较基准' in content

    if logger:
        logger.info(
            f'[指标计算] 机构: {org_name or org_type}, 日期: {target_date}, survival={survival_type}, '
            f'指标: {metrics}, 口径: {calibers}, field_filters: {field_filters}, stats_mode={stats_mode}'
        )

    # 1) 圈定产品范围（sub_ids）—— 用 mysql_query_basic_info 应用 survival + field_filters
    from query_engine import mysql_query_basic_info
    from basic_info_fields import DEFAULT_BASIC_FIELDS_ORDER
    _scope_kwargs = dict(
        db=db, target_org_ids=org_ids, target_date=target_date,
        fields_cn=DEFAULT_BASIC_FIELDS_ORDER, survival_type=survival_type,
        product_dimension='sub', enable_dedupe=False, field_filters=field_filters,
    )
    # 仅在指定产品白名单存在时附加 target_sub_ids，保持无白名单时的既有调用签名
    if sub_id_whitelist:
        _scope_kwargs['target_sub_ids'] = sub_id_whitelist
    scope_df = mysql_query_basic_info(**_scope_kwargs)
    if scope_df is None or scope_df.empty:
        if logger:
            logger.warn('[指标计算] 产品范围为空')
        return TaskResult()

    # 1.1) 产品标签筛选（任务级扩展，v2.7）
    #   按标签文字（字典优先 + 模糊匹配）圈定产品范围，再进入取数。
    from product_tag_utils import get_tag_task_spec, match_scope_by_tag, enrich_product_tags
    _tag_spec = get_tag_task_spec(task)
    if _tag_spec['enabled'] and _tag_spec['filter_text'] and _tag_spec['filter_dimension']:
        scope_df, _tag_info = match_scope_by_tag(
            scope_df, db, _tag_spec['filter_text'],
            dimension=_tag_spec['filter_dimension'],
        )
        if logger:
            logger.info(
                f"[指标计算-产品标签] 标签筛选 '{_tag_spec['filter_text']}'"
                f"（维度={_tag_spec['filter_dimension']}）→ 命中标签 {_tag_info.get('matched_labels')}，"
                f"范围行数={len(scope_df)}"
            )
        if scope_df is None or scope_df.empty:
            if logger:
                logger.warn('[指标计算-产品标签] 标签筛选后产品范围为空')
            return TaskResult()

    sub_ids = scope_df['子产品ID'].dropna().unique().tolist()
    # v2.6.0：规划取数批次——全部现金管理类→复利表；全部非现金→单利表；
    #   混合范围→按产品投资性质分别查复利/单利两张表再合并（现金管理类必须走复利）
    calls, _label_map = _plan_yield_queries(metrics, sub_ids, db)
    if logger:
        logger.info(f'[指标计算] 产品范围 sub_ids={len(sub_ids)}')
        for _idx, (_call_metrics, _call_sub_ids) in enumerate(calls, start=1):
            logger.info(f'[指标计算] 取数批次{_idx}: sub_ids={len(_call_sub_ids)}，'
                        f'metrics={_call_metrics}')

    # 2) 取指标（复用底层 export_net_value_metric，透传 db_connector；混合范围分批取数）
    # 底层函数需要 db_connector.execute(sql, params) 接口
    class _Connector:
        def execute(self, sql, params=None):
            cur = db.condb.cursor()
            cur.execute(sql, params or ())
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
            cur.close()
            return [dict(zip(cols, r)) for r in rows]

    export_mod = _load_local_module('export_net_value_metric')
    # v2.6.1：按 sub_id 分块取数（全市场避免单条巨大 IN 导致取数极慢）
    _base_kwargs = dict(
        yield_caliber=yield_caliber,
        stats_mode=stats_mode,
        calculate_date_option='latest',   # 用户确认：时点·最新（统计日前最近一条）
        trace_range=trace_range,
        target_date=target_date,
        include_benchmark=include_benchmark,
        benchmark_parts=None,
        basic_info_fields=DEFAULT_BASIC_FIELDS_ORDER,
        per_family_stat_date=True,   # v2.8：按取数分组产出分族统计日期列
        db_connector=_Connector(),
        logger=logger,
    )
    frames = _fetch_metric_frames(export_mod.export_net_value_metric, _base_kwargs, calls)

    # 3) 组装 DataFrame（基础信息 = scope_df + 指标列 + 测算规模列）
    if frames:
        metric_df = pd.concat(frames, ignore_index=True)
        metric_df = metric_df.loc[:, ~metric_df.columns.duplicated()]
    else:
        metric_df = pd.DataFrame()
    result_df = scope_df.copy()
    if not metric_df.empty and '子产品ID' in metric_df.columns and '子产品ID' in result_df.columns:
        result_df = result_df.merge(metric_df, on='子产品ID', how='left')

    # 3.0a) 子产品维度去重（§14 强制，v2.7）：同一 (登记编码, 发行机构销售代码)
    #   仅保留主份额记录（子产品主标识/main_flag DESC → 取第一条），避免多 sub_id 重复行。
    from data_extraction_utils import dedupe_sub_product_by_main_flag
    _rows_before = len(result_df)
    result_df = dedupe_sub_product_by_main_flag(
        result_df, logger=logger, task_category='指标计算', product_dimension='sub',
    )
    if logger and len(result_df) != _rows_before:
        logger.info(f'[指标计算] §14 子产品去重：{_rows_before} → {len(result_df)} 行')

    # 3.0b) 最终交付列收敛（v2.7）：剔除引擎键列 + 统计日期列中文化 + 统计日期列序
    result_df = _finalize_metric_columns(result_df, metrics, logger=logger)

    # 3.0c) 最大回撤时间列（v2.7）：派生「持续/修复时间（天）」，剔除仅为派生而取的日期列
    if _dd_dates or _dd_durations:
        result_df = _apply_drawdown_time_columns(
            result_df, metrics, _dd_dates, _dd_durations, logger=logger)

    # 3.0d) 列展示顺序强制（v2.8）：基本信息 → 收益率块 → 最大回撤块（值→开始→结束→修复→持续→修复天数）→ 其余
    _dur_labels_by_window = {}
    if _dd_durations:
        from max_drawdown_time_utils import duration_column_name, recovery_column_name
        for _w in calibers:
            _dur_labels_by_window[_w] = [duration_column_name(_w), recovery_column_name(_w)]
    result_df = _reorder_metric_columns(
        result_df, metrics, list(scope_df.columns), _dur_labels_by_window, logger=logger)

    # 3.1) 产品标签列补充（任务级扩展，v2.7）——按**本次涉及维度**选择性追加
    #   规则：按子产品标签筛选 → 导出「子产品标签」列；按母产品标签筛选 → 导出「母产品标签」列；都涉及则都导出。
    #   列位置（用户口径 2026-09-22）：标签列**紧接基本信息模块之后**，再排「收益率统计日期」与各指标。
    if _tag_spec['enabled'] and _tag_spec['export_dimensions']:
        result_df = enrich_product_tags(
            result_df, db,
            include_product_tag=('product' in _tag_spec['export_dimensions']),
            include_sale_tag=('sale' in _tag_spec['export_dimensions']),
            after_cols=list(scope_df.columns),
        )
        if logger:
            logger.info(
                f"[指标计算-产品标签] 已追加标签列（紧接基本信息块）维度={_tag_spec['export_dimensions']}"
            )

    # 测算存续规模（子级）已在底层指标 SQL 中随 LEFT JOIN 提供（如缺失则由 scope 满足）
    if logger:
        logger.info(f'[指标计算] 组装结果行数 = {len(result_df)}, 列 = {list(result_df.columns)}')

    # 4) 统一导出（概览 + 固定样式 + 规范36 检查 = 概览sheet/MD + 检查报告/附表）
    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    timestamp = make_timestamp()
    export_filename = build_export_filename(task, timestamp)
    export_path = os.path.join(output_dir, export_filename)
    os.makedirs(output_dir, exist_ok=True)
    db.condb.close()

    _do_export(result_df, export_path, task, target_date, survival_type,
               org_name, org_type, db, logger, metrics, calibers)

    export_file = export_path if os.path.exists(export_path) else None
    row_count, sheet_count = scan_excel_stats(export_file) if export_file else (0, 0)
    return TaskResult(
        export_file=export_file,
        check_file=None,  # 由 _do_export 自动生成，按命名查找
        product_count=len(result_df),
        row_count=row_count,
        sheet_count=sheet_count,
    )


# ============================================================
# 收益率表选择（v2.6.0：混合范围按产品类型分表取数）
# ============================================================
# 规则（《净值计算指标导出底层逻辑》§3.3）：现金管理类产品（investment_type=5）
#   走复利收益率表，其他产品走单利收益率表；混合范围须"分别查询两张表再合并结果"。
# 背景：v2.5.0 曾把 mixed 折叠为单利（现金管理类被按单利取数，与规范不符）；
#   v2.6.0 改为按产品投资性质拆分 sub_ids，分批复用底层 export_net_value_metric 取数，
#   从而保证"现金管理类必须走复利"，且各批次日期/取值同源于各自表，不会串味。

_YIELD_BASES = {
    'annualized_simple_return', 'annualized_compound_return',
    'before_fixed_fee_annualized_simple_return',
    'before_fixed_fee_annualized_compound_return',
}
_YIELD_KIND_COMPOUND = 'compound'
_YIELD_KIND_SIMPLE = 'simple'


def _yield_window_base(metric):
    """拆分收益率类指标为 (时间窗口, 基础指标名)；非收益率类返回 (None, None)。"""
    from net_value_metric_utils import extract_time_window
    window = extract_time_window(metric)
    if window is None:
        return None, None
    base = metric[len(window) + 1:]
    if base not in _YIELD_BASES:
        return None, None
    return window, base


def _variant_metric(window, base, kind):
    """把收益率基础指标名落到指定变体（compound / simple）。"""
    if kind == _YIELD_KIND_COMPOUND:
        return f'{window}_{base.replace("simple", "compound")}'
    return f'{window}_{base.replace("compound", "simple")}'


def _split_sub_ids_by_cash(sub_ids, db):
    """按 investment_type 把 sub_ids 拆成（现金管理类, 非现金管理类）。

    投资性质不在 lh_dc_wealth_sub_product，需 JOIN lh_cal_wealth_classification；
    查询失败或投资性质缺失时一律归入非现金管理类（单利），与既有 silent 兜底一致。
    """
    from net_value_metric_utils import _CASH_MGMT_INVESTMENT_TYPE
    cash_ids, other_ids = [], []
    if not sub_ids:
        return cash_ids, other_ids

    id_list = "', '".join(str(sid).replace("'", "''") for sid in sub_ids)
    sql = (
        "SELECT s.sub_id AS sub_id, c.investment_type AS investment_type "
        "FROM lh_dc_wealth_sub_product s "
        "INNER JOIN lh_cal_wealth_classification c "
        "  ON s.product_id = c.product_id AND c.valid = 1 "
        f"WHERE s.sub_id IN ('{id_list}') AND s.valid = 1"
    )
    try:
        rows = db.read_data(sql) if hasattr(db, 'read_data') else []
    except Exception:
        rows = []
    cash_set = set()
    for row in rows or []:
        try:
            sid = row.get('sub_id') if isinstance(row, dict) else row[0]
            itype = row.get('investment_type') if isinstance(row, dict) else row[1]
            if int(itype) == int(_CASH_MGMT_INVESTMENT_TYPE):
                cash_set.add(str(sid))
        except (TypeError, ValueError, KeyError, IndexError):
            continue
    for sid in sub_ids:
        (cash_ids if str(sid) in cash_set else other_ids).append(sid)
    return cash_ids, other_ids


def _classify_yield_metrics(metrics):
    """把指标拆成（收益率类 [(canonical, window, base)]，非收益率类 [metric]），均去重保序。"""
    yield_items, others = [], []
    seen_yield, seen_other = set(), set()
    for metric in metrics:
        window, base = _yield_window_base(metric)
        if window is None:
            if metric not in seen_other:
                seen_other.add(metric)
                others.append(metric)
        elif metric not in seen_yield:
            seen_yield.add(metric)
            yield_items.append((metric, window, base))
    return yield_items, others


def _plan_for_table_type(metrics, table_type, cash_ids, other_ids):
    """纯函数：按收益率表类型产出「取数批次」与「查询键 -> 中文列名」映射。

    Returns:
        (calls, label_map)
          calls = [(query_metrics, call_sub_ids), ...]
          label_map = {查询指标键: 中文列名}（收益率变体统一映射到原指标的中文列名）

    规则：全部现金管理类→复利表；全部非现金管理类→单利表；
          混合→复利批次（现金类 sub_ids）+ 单利批次（非现金类 sub_ids），两张表分别取数再合并。
    """
    from net_value_metric_utils import (
        get_metric_label, YIELD_TABLE_COMPOUND, YIELD_TABLE_SIMPLE,
    )

    yield_items, others = _classify_yield_metrics(metrics)
    label_map = {m: get_metric_label(m) for m in metrics}
    if not yield_items:
        return [(list(metrics), list(cash_ids) + list(other_ids))], label_map

    if table_type == YIELD_TABLE_COMPOUND:
        query = list(others)
        for canonical, window, base in yield_items:
            key = _variant_metric(window, base, _YIELD_KIND_COMPOUND)
            query.append(key)
            label_map[key] = get_metric_label(canonical)
        return [(query, list(cash_ids) + list(other_ids))], label_map

    if table_type == YIELD_TABLE_SIMPLE:
        query = list(others)
        for canonical, window, base in yield_items:
            key = _variant_metric(window, base, _YIELD_KIND_SIMPLE)
            query.append(key)
            label_map[key] = get_metric_label(canonical)
        return [(query, list(cash_ids) + list(other_ids))], label_map

    calls = []
    for kind, ids in ((_YIELD_KIND_COMPOUND, list(cash_ids)),
                      (_YIELD_KIND_SIMPLE, list(other_ids))):
        if not ids:
            continue
        query = list(others)
        for canonical, window, base in yield_items:
            key = _variant_metric(window, base, kind)
            query.append(key)
            label_map[key] = get_metric_label(canonical)
        calls.append((query, ids))
    return calls, label_map


def _plan_yield_queries(metrics, sub_ids, db):
    """按产品投资性质规划取数批次（现金管理类走复利表、其他走单利表）。

    与 resolve_yield_table_type_for_products 口径一致：
      全部现金管理类→compound；全部非现金→simple；混合→按 investment_type 拆分。
    """
    from net_value_metric_utils import (
        resolve_yield_table_type_for_products,
        YIELD_TABLE_COMPOUND, YIELD_TABLE_SIMPLE,
    )
    try:
        table_type = resolve_yield_table_type_for_products(sub_ids, db=db)
    except Exception:
        table_type = None

    if table_type == YIELD_TABLE_COMPOUND:
        return _plan_for_table_type(metrics, YIELD_TABLE_COMPOUND, list(sub_ids), [])
    if table_type == YIELD_TABLE_SIMPLE:
        return _plan_for_table_type(metrics, YIELD_TABLE_SIMPLE, [], list(sub_ids))

    cash_ids, other_ids = _split_sub_ids_by_cash(sub_ids, db)
    if not cash_ids:
        return _plan_for_table_type(metrics, YIELD_TABLE_SIMPLE, [], list(sub_ids))
    if not other_ids:
        return _plan_for_table_type(metrics, YIELD_TABLE_COMPOUND, list(sub_ids), [])
    return _plan_for_table_type(metrics, 'mixed', cash_ids, other_ids)


def _apply_yield_table_type(metrics, sub_ids, db):
    """[已弃用，保留兼容] 返回规划后全部取数批次的查询指标键（去重保序）。

    v2.6.0 起取数由 _plan_yield_queries 规划（混合范围按产品类型分表），本函数仅作兼容入口：
    全部现金管理类→复利键；全部非现金→单利键；混合→复利+单利键并集。
    """
    calls, _ = _plan_yield_queries(metrics, sub_ids, db)
    keys = []
    for call_metrics, _ids in calls:
        keys.extend(call_metrics)
    seen = set()
    return [m for m in keys if not (m in seen or seen.add(m))]


def _build_field_filters(content: str) -> dict:
    """从任务内容/确认项构建业务字段筛选。默认支持 开放类型=最短持有期型、最短持有期限(天)。"""
    filters = {}
    # 开放类型=最短持有期型 → open_type=2
    if '最短持有期型' in content or '最短持有期类型' in content or '最短持有期类' in content:
        filters['开放类型'] = [2]
    # 最短持有期限=7天
    import re
    m = re.search(r'最短持有期限(?:为|=|是)?\s*(\d+)\s*天', content)
    if m:
        filters['最短持有期限（天）'] = [int(m.group(1))]
    elif '最短持有期限' in content:
        m2 = re.search(r'最短持有期限(?:为|=|是)?\s*(\d+)', content)
        if m2:
            filters['最短持有期限（天）'] = [int(m2.group(1))]
    return filters


def _parse_metrics_calibers(content: str):
    """解析指标范围与时间口径，返回可被引擎识别的代码指标键。

    v2.5.0（2026-09-16）修复：原实现返回 ['return', 'max_drawdown'] —— 'return'
    并非引擎登记的指标键，且 metric 缺少时间窗口前缀，取数必然失败。
    现按「基础指标 × 时间窗口」生成代码指标键（如 'this_month_max_drawdown'），
    与 net_value_metric_utils.MAIN_METRIC_TABLE / SUPPLEMENT_METRIC_TABLE 口径一致。

    Returns:
        (metrics, calibers)：metrics 为代码指标键列表；calibers 为命中的时间窗口列表
    """
    # 基础指标关键词（长词优先，避免“下行波动率”被“波动率”抢占）
    base_keywords = [
        ('下行波动率', 'downward_volatility_seven_day_basis'),
        ('最大回撤', 'max_drawdown'),
        ('波动率', 'volatility_seven_day_basis'),
        ('固定费前收益率', 'before_fixed_fee_annualized_simple_return'),
        ('累计收益率', 'accumulated_return'),
        ('夏普', 'sharpe'),
        ('卡玛', 'calmar'),
        ('索提诺', 'sortino'),
        ('Jensen', 'jensen_seven_day_basis'),
        ('Beta', 'beta_seven_day_basis'),
        ('跟踪误差', 'tracking_error_seven_day_basis'),
        ('信息比率', 'information_ratio_seven_day_basis'),
        ('峰度', 'kurtosis'),
        ('偏度', 'skewness'),
        ('插值净值', 'interpolate_accumulated_net_value'),
        ('收益率', 'annualized_simple_return'),
    ]
    window_keywords = [
        ('近7日', 'seven_day'), ('近7天', 'seven_day'),
        ('近1月', 'month'), ('近一个月', 'month'), ('近1个月', 'month'), ('近一月', 'month'),
        ('近3月', 'quarter'), ('近三个月', 'quarter'), ('近3个月', 'quarter'),
        ('近6月', 'half'), ('近半年', 'half'), ('近六个月', 'half'),
        ('近1年', 'one_year'), ('近一年', 'one_year'),
        ('近2年', 'two_year'), ('近两年', 'two_year'),
        ('近3年', 'three_year'), ('近三年', 'three_year'),
        ('本月以来', 'this_month'), ('本月', 'this_month'),
        ('本季以来', 'this_quarter'), ('本季', 'this_quarter'),
        ('本年以来', 'this_year'), ('今年以来', 'this_year'), ('今年', 'this_year'),
        ('成立以来', 'establishment'),
    ]

    bases = [base for kw, base in base_keywords if kw in content]
    # 去重且保序
    seen = set()
    bases = [b for b in bases if not (b in seen or seen.add(b))]

    windows = [w for kw, w in window_keywords if kw in content]
    seen_w = set()
    windows = [w for w in windows if not (w in seen_w or seen_w.add(w))]

    if not windows:
        windows = ['month', 'quarter', 'establishment']

    if not bases:
        bases = ['annualized_simple_return', 'max_drawdown']

    metrics = []
    for base in bases:
        if base == 'interpolate_accumulated_net_value':
            metrics.append(base)
            continue
        for window in windows:
            metrics.append(f'{window}_{base}')
    return metrics, windows


# ============================================================
# 最大回撤时间列（v2.7 新增，2026-09-23）
# ------------------------------------------------------------
# 依据《净值计算指标导出底层逻辑.md》§2.3：
#   - 回撤发生时间（开始/结束/修复日期）来自最大回撤时间表 lh_dc_wealth_max_drawdown_time_{年份}；
#   - 回撤持续时间/修复时间（天）为三日期派生的衍生字段（不落库，由 max_drawdown_time_utils 现算）。
# 本段把二者接入「指标计算」主题导出：日期作为代码指标键交给引擎取数，
# 天数在合并后由共享模块派生（向后兼容：未提及这些关键词时行为与既有完全一致）。
# ============================================================

_DRAWDOWN_DATE_KEYWORDS = {
    'max_drawdown_start_date': (
        '最大回撤开始日期', '回撤开始日期', '最大回撤开始时间', '回撤开始时间',
        '最大回撤发生日期', '回撤发生日期', '最大回撤发生时间', '回撤发生时间',
        '发生时间', '发生日期',
    ),
    'max_drawdown_end_date': (
        '最大回撤结束日期', '回撤结束日期', '最大回撤结束时间', '回撤结束时间',
    ),
    'max_drawdown_fix_date': (
        '最大回撤修复日期', '回撤修复日期',
    ),
}
_DRAWDOWN_DURATION_KEYWORDS = (
    '最大回撤持续时间', '回撤持续时间', '持续时间（天）', '持续时间(天)',
)
_DRAWDOWN_RECOVERY_KEYWORDS = (
    '最大回撤修复时间', '回撤修复时间', '修复时间（天）', '修复时间(天)',
)
# 三日期基础指标（用于取数与列名定位）
_DRAWDOWN_DATE_BASES = (
    'max_drawdown_start_date', 'max_drawdown_end_date', 'max_drawdown_fix_date',
)


def _parse_drawdown_time_request(content: str):
    """解析任务内容中的最大回撤时间列请求。

    Returns:
        (requested_dates, want_durations)：
          - requested_dates: 用户显式请求的日期基础指标名集合
            （max_drawdown_start_date / _end_date / _fix_date）
          - want_durations: 是否请求「持续/修复时间（天）」衍生列
    """
    requested = set()
    for base, kws in _DRAWDOWN_DATE_KEYWORDS.items():
        if any(kw in content for kw in kws):
            requested.add(base)
    want_durations = any(kw in content for kw in _DRAWDOWN_DURATION_KEYWORDS) \
        or any(kw in content for kw in _DRAWDOWN_RECOVERY_KEYWORDS)
    return requested, want_durations


def _apply_drawdown_time_columns(df, metrics, requested_dates, want_durations, logger=None):
    """合并后处理最大回撤时间列：派生「持续/修复时间（天）」并剔除未显式请求的日期列。

    - 天数由 max_drawdown_time_utils.add_drawdown_time_columns 统一现算（口径唯一）；
    - 仅为派生天数而取、但用户未显式请求的日期列会被剔除，避免多出未确认字段。
    """
    import pandas as pd
    try:
        from net_value_metric_utils import (
            extract_time_window, get_metric_label, DRAWDOWN_TIME_DATE_METRICS,
        )
        from max_drawdown_time_utils import (
            add_drawdown_time_columns, duration_column_name, recovery_column_name,
        )
    except Exception as e:  # pragma: no cover - 防御式降级
        if logger:
            logger.warn(f'[指标计算] 最大回撤时间列模块加载失败: {e}')
        return df

    windows = []
    for m in (metrics or []):
        w = extract_time_window(m)
        base = m[len(w) + 1:] if w else m
        if base in DRAWDOWN_TIME_DATE_METRICS and w and w not in windows:
            windows.append(w)
    if not windows:
        return df

    date_columns = {
        w: {
            'start': get_metric_label(f'{w}_max_drawdown_start_date'),
            'end': get_metric_label(f'{w}_max_drawdown_end_date'),
            'fix': get_metric_label(f'{w}_max_drawdown_fix_date'),
        }
        for w in windows
    }

    if want_durations:
        df = add_drawdown_time_columns(df, windows=windows, date_columns=date_columns)
        # 天数为整数量纲（自然日）：转 Python int（缺失 None），配合导出引擎「（天）」列整数格式展示
        for w in windows:
            for col in (duration_column_name(w), recovery_column_name(w)):
                if col in df.columns:
                    _s = pd.to_numeric(df[col], errors='coerce').round()
                    df[col] = _s.apply(lambda v: None if pd.isna(v) else int(v))

    # 剔除"仅为派生天数而取、用户未显式请求"的日期列
    for w in windows:
        for kind, base in (
            ('start', 'max_drawdown_start_date'),
            ('end', 'max_drawdown_end_date'),
            ('fix', 'max_drawdown_fix_date'),
        ):
            if base not in requested_dates:
                col = date_columns[w][kind]
                if col in df.columns:
                    df = df.drop(columns=[col])

    if logger:
        logger.info(
            f'[指标计算] 最大回撤时间列：窗口={windows}，显式日期={sorted(requested_dates)}，'
            f'持续/修复天数={"是" if want_durations else "否"}'
        )
    return df


def _rows_to_dataframe(records, column_labels):
    import pandas as pd
    if not records:
        return pd.DataFrame()
    df = pd.DataFrame(records)
    rename = {}
    for k, v in (column_labels or {}).items():
        if isinstance(v, str) and k in df.columns:
            rename[k] = v
    if rename:
        df = df.rename(columns=rename)
    return df


def _finalize_metric_columns(df, metrics, logger=None):
    """最终交付列收敛（v2.8）。

    引擎取数 SQL 会带出内部键列与英文统计日期列，最终交付前须收敛：
      1. 剔除引擎内部键列 `product_id` / `product_code` / `sale_code`；
      2. **分族统计日期列中文化**：`{anchor}_calculate_date` → 按该取数分组所属
         指标族命名（`get_metric_stat_date_label`）——收益率表→「收益率统计日期」、
         最大回撤表/回撤时间表→「最大回撤统计日期」，同名合并取首个非空；
         无分族列时，退化为原逻辑（`calculate_date` → 首个指标族名）。
    列序整理由 `_reorder_metric_columns()` 统一负责（v2.8）。
    """
    if df is None or getattr(df, 'empty', True):
        return df

    # 1) 剔除引擎内部键列
    drop_cols = [c for c in ('product_id', 'product_code', 'sale_code') if c in df.columns]
    if drop_cols:
        df = df.drop(columns=drop_cols)
        if logger:
            logger.info(f'[指标计算] 列收敛：剔除引擎键列 {drop_cols}')

    # 2) 统计日期列中文化（v2.9：支持逐指标日期列，日期不一致时各指标独立成列）
    try:
        from net_value_metric_utils import (
            get_metric_stat_date_label, get_metric_label,
        )
        # 逐指标日期列：{metric}_calculate_date → metric
        metric_date_cols = {}
        for c in df.columns:
            cs = str(c)
            if cs.endswith('_calculate_date'):
                prefix = cs[:-len('_calculate_date')]
                if prefix:
                    metric_date_cols[prefix] = c

        # 按"指标族标签"分组；同组内逐行日期完全一致 → 共用一列；否则各指标独立日期列
        date_label_by_metric = {}
        rename = {}
        drop_cols = []
        groups = {}
        for metric, col in metric_date_cols.items():
            try:
                groups.setdefault(get_metric_stat_date_label(metric), []).append((metric, col))
            except Exception:
                pass
        for family_label, items in groups.items():
            if len(items) == 1:
                metric, col = items[0]
                rename[col] = family_label
                date_label_by_metric[metric] = family_label
                continue
            # 多指标同族：判断各日期列是否逐行一致
            same = True
            base = df[items[0][1]]
            for _m, _c in items[1:]:
                other = df[_c]
                both = base.notna() & other.notna()
                if (base[both] != other[both]).any():
                    same = False
                    break
            if same:
                # 共用一列（取首个非空）
                shared = df[items[0][1]]
                for _m, _c in items[1:]:
                    shared = shared.where(shared.notna(), df[_c])
                rename[items[0][1]] = family_label
                df = df.copy()
                df[items[0][1]] = shared
                for _m, _c in items[1:]:
                    drop_cols.append(_c)
                for _m, _c in items:
                    date_label_by_metric[_m] = family_label
            else:
                # 日期不一致：逐指标独立日期列（列名 = 指标中文名 + 统计日期）
                for _m, _c in items:
                    try:
                        lbl = get_metric_label(_m).replace('（%）', '') + '统计日期'
                    except Exception:
                        lbl = family_label
                    rename[_c] = lbl
                    date_label_by_metric[_m] = lbl

        if not rename:
            # 退化：引擎仅产出单一 calculate_date 列时，按首个非投资周期指标族命名
            stat_label = None
            for m in (metrics or []):
                if 'open_period' in m:
                    continue
                stat_label = get_metric_stat_date_label(m)
                break
            if stat_label:
                rename = {c: stat_label for c in df.columns if str(c) == 'calculate_date'}
                for m in (metrics or []):
                    if 'open_period' not in m:
                        date_label_by_metric[m] = stat_label
        if rename:
            df = df.rename(columns=rename)
            if logger:
                logger.info(f'[指标计算] 列收敛：统计日期列 → {sorted(set(rename.values()))}')
        if drop_cols:
            df = df.drop(columns=[c for c in drop_cols if c in df.columns])
        if 'calculate_date' in df.columns and metric_date_cols:
            df = df.drop(columns=['calculate_date'])

        # 同名统计日期列合并（取首个非空）
        dup = [c for c in set(df.columns) if list(df.columns).count(c) > 1]
        for c in dup:
            sub = df.loc[:, df.columns == c]
            coalesced = sub.bfill(axis=1).iloc[:, 0]
            keep = df.loc[:, df.columns != c].copy()
            keep[c] = coalesced
            df = keep
            if logger:
                logger.info(f'[指标计算] 列收敛：合并重复统计日期列 → {c}')
        df.attrs['date_label_by_metric'] = date_label_by_metric
    except Exception as e:
        if logger:
            logger.warn(f'[指标计算] 统计日期列中文化失败: {e}')
    return df


# 指标族分块顺序（列展示：基础净值 → 收益率 → 风险 → 风险调整收益 → 跟踪与误差 → 投资周期 → 其他）
_METRIC_BLOCK_DRAWDOWN_SUB = {
    'max_drawdown_start_date': 1,
    'max_drawdown_end_date': 2,
    'max_drawdown_fix_date': 3,
}


def _metric_block_key(metric):
    """指标键 → 分块排序键（块序, 块内序）。"""
    from net_value_metric_utils import (
        extract_base_metric, BASIC_NAV_METRICS, YIELD_METRICS, RISK_METRICS,
        RISK_ADJUST_METRICS, TRACK_METRICS, PERIOD_METRICS, DRAWDOWN_TIME_DATE_METRICS,
    )
    base = extract_base_metric(metric)
    if 'open_period' in metric or base in PERIOD_METRICS:
        return (5, 0)
    if base in BASIC_NAV_METRICS:
        return (0, 0)
    if base in YIELD_METRICS:
        return (1, 0)
    if base == 'max_drawdown':
        return (2, 0)
    if base in DRAWDOWN_TIME_DATE_METRICS:
        return (2, _METRIC_BLOCK_DRAWDOWN_SUB.get(base, 4))
    if base in RISK_METRICS:
        return (2, 6)
    if base in RISK_ADJUST_METRICS:
        return (3, 0)
    if base in TRACK_METRICS:
        return (4, 0)
    return (6, 0)


def _reorder_metric_columns(df, metrics, basic_cols, dur_labels_by_window=None, logger=None):
    """按《净值计算指标导出底层逻辑》§5.3 强制列展示顺序（v2.8）。

    顺序 = 基本信息块 → [各指标族：统计日期列 → 指标结果列]（族序：收益率 → 风险 → …）
            → 最大回撤块内：最大回撤值 → 开始日期 → 结束日期 → 修复日期 → 持续/修复天数
            → 其余列（标签列等）置尾。
    """
    if df is None or getattr(df, 'empty', True):
        return df
    try:
        from net_value_metric_utils import (
            get_metric_label, get_metric_stat_date_label, extract_base_metric, PERIOD_METRICS,
        )
    except Exception:
        return df

    idx = {m: i for i, m in enumerate(metrics or [])}
    # v2.9：逐指标统计日期列（日期一致时共用、不一致时各指标独立成列）
    _date_label_by_metric = {}
    try:
        _date_label_by_metric = dict(getattr(df, 'attrs', {}).get('date_label_by_metric') or {})
    except Exception:
        _date_label_by_metric = {}

    def _date_label(m):
        return _date_label_by_metric.get(m) or get_metric_stat_date_label(m)

    # 相同统计日期的指标相邻（族序优先，族内按日期分组，保持原顺序）
    _date_order = {}
    for i, m in enumerate(metrics or []):
        _date_order.setdefault(_date_label(m), i)
    ordered = sorted(
        metrics or [],
        key=lambda m: (_metric_block_key(m), _date_order.get(_date_label(m), 999), idx.get(m, 0)),
    )

    wanted = []

    def _add(lbl):
        if lbl in df.columns and lbl not in wanted:
            wanted.append(lbl)

    for m in ordered:
        base = extract_base_metric(m)
        if 'open_period' in m or base in PERIOD_METRICS:
            for lbl in ('period_start_date', 'period_end_date', get_metric_label(m)):
                _add(lbl)
            continue
        _add(_date_label(m))
        _add(get_metric_label(m))
        if base == 'max_drawdown_fix_date':
            window = m[:-len('_max_drawdown_fix_date')]
            for d in (dur_labels_by_window or {}).get(window, []):
                _add(d)

    head = list(dict.fromkeys([c for c in (basic_cols or []) if c in df.columns] + wanted))
    tail = [c for c in df.columns if c not in head]
    if logger:
        logger.info(f'[指标计算] 列展示顺序重排：基本信息{len(basic_cols or [])}列 + 指标{len(wanted)}列 + 其余{len(tail)}列')
    return df.loc[:, head + tail]


def _do_export(result_df, export_path, task, target_date, survival_type,
               org_name, org_type, db, logger, metrics, calibers):
    """写入统一导出（概览 + 固定样式 + 规范36 检查）。"""
    from query_engine import export_unified_excel

    overview_config = {
        'export_source': 'net_value_metric',
        'product_dimension': 'sub',
        'target_date': target_date,
        'survival_type': survival_type,
        'date_method': 'latest_before',
        'org_scope': org_name or org_type or '所有发行机构',
        'issuer_types': [org_type] if org_type else None,
        'issuers': [org_name] if org_name else None,
        'metric_names': metrics,
        'calibers': calibers,
    }
    check_requirement_spec = {
        'product_scope': {
            'dimension': 'sub',
            'export_source': 'net_value_metric',
            'target_date': target_date,
            'survival_type': survival_type,
            'date_method': 'latest_before',
            'issuer_types': [org_type] if org_type else None,
            'issuers': [org_name] if org_name else None,
        },
        'uniqueness_fields': ['登记编码', '发行机构销售代码'],
        'uniqueness_dimension': 'sub',
        'overview_config': overview_config,
        'overview_extra_info': {
            '任务主题': task.get('任务主题', '指标计算'),
            '任务内容': task.get('任务内容', ''),
            '统计日期': target_date,
            '业务主题': '指标计算',
        },
    }
    export_unified_excel(
        df_summary=result_df, es_results={}, df_basic_raw=result_df,
        output_path=export_path, logger=logger,
        sort_config={
            'sort_columns': [('登记编码', True), ('发行机构销售代码', True)],
            'description': '登记编码 + 销售代码升序',
        },
        task_context=task,
        overview_config=overview_config,
        check_requirement_spec=check_requirement_spec,
    )
