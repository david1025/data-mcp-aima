# -*- coding: utf-8 -*-
"""
daily_series - _exec_daily_series 业务适配器（逐日序列展示主题，v1.0）

任务分类「逐日序列展示」：把**指定字段**在日期序列（逐日宽表）形式下展示导出。

业务适配器独立存放于 scripts/batch/adapters/（规范《新任务开发规范》：任务代码分离策略）。
本模块仅包含「逐日序列展示」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/机构解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

业务口径（用户 2026-09-17 裁定与补充）：
  1. 展示形式：每个产品一行；展示区间内每一天一列（逐日宽表），逐日列按「日期分块」排列
     （同一天的各细分列相邻，便于两行表头横向合并）。
  2. 取值口径：当日精确匹配 + 向左（前向）填充最近非空值；允许引用展示区间之前的历史值
     （由「历史前值回溯范围」决定，对应共享模块 TRACE_MODES；分年份表倒序回溯）。
  3. 成立日截断基准：母产品规模用「母产品实际成立日期」，子产品级指标
     （子产品规模/万份收益/七日年化/固定费率）用「子产品实际成立日期」；
     先剔除「数据日期 < 成立日期」的底层记录（不参与前向填充），再逐日填充。
  4. 顶部备注：因部分产品在展示区间内成立，对应首日无数据（合法留空）。

两段式检查报告（共享报告生成器 v1.3 的 extra_reports 机制）：
  第 1 段 = 基础信息块 → 既有规则引擎与既有样式（data_check_analyzer.run_data_check）；
  第 2 段 = 日期序列（逐日宽表）→ R096/R097/R098（daily_series_export_utils.run_daily_series_checks）；
  两段合并为一份 Markdown 主报告，附表由 check_appendix_generator 一并纳入第二段规则。

共享能力（不重复实现，直接调用）：
  scripts/daily_series_export_utils.py（v1.3.0）：
    build_daily_grid / resolve_establishment_field / resolve_cutoff_spec /
    build_cutoff_map / build_daily_matrix / build_daily_wide / write_daily_sheet /
    run_daily_series_checks / TRACE_MODES / GRANULARITIES / FILL_MODES / EARLIEST_YEAR

输出（每个目标指标一份 Excel，避免不同维度/取值口径混表）：
  声明页 → 导出概览 → 数据底稿（两行表头：第一行日期横向合并，第二行指标名）。
"""

import datetime
import os
from typing import Any, Dict, List, Optional, Tuple

from task_router import (
    TaskResult, parse_org_scope, parse_date_info, resolve_org_ids,
    resolve_output_dir, make_timestamp, build_export_filename,
    build_check_filename, scan_excel_stats, find_check_file,
    _resolve_export_name, _load_local_module, _locate_and_move,
    safe_parse_field_filters,
)

_DS_MODULE = 'daily_series_export_utils'

_DB_NAME = 'lh_dc_wealth_investment'
_BALANCE_TABLE_TPL = 'lh_dc_wealth_product_balance_{year}'
_SUB_BALANCE_TABLE_TPL = 'lh_dc_wealth_product_sub_balance_{year}'
_NET_WORTH_TABLE_TPL = 'lh_dc_wealth_product_net_worth_history_{year}'
_FEE_TABLE = 'lh_dc_wealth_commision_charge'
_PURCHASE_TABLE = 'lh_dc_wealth_purchase'

_MAIN_SHEET = '数据底稿'
_DISCLAIMER_SHEET = '声明页'
_OVERVIEW_SHEET = '导出概览'

_BATCH = 500
_INSTITUTION_CUSTOMER_TYPES = (2, 3, 8)
_FEE_VALUE_FIELDS = ('fixed_management_fee', 'sales_fee', 'custody_fee')

_FIRST_DAY_NOTE = '因部分产品成立日期在展示区间内，所以对应的首日没有相关数据。'
_CUTOFF_NOTE_TMPL = ('本表数据自{ref_field}开始展示；已剔除「数据日期 < {ref_field}」的底层记录，'
                     '不参与前向填充。')
_END_CUTOFF_NOTE_TMPL = ('本表数据截至{end_field}为止；已剔除「数据日期 > {end_field}」的底层记录，'
                         '并将{end_field}之后的逐日列一律置空（产品到期后不再有逐日数据）。')
_NO_FILL_NOTE = ('单位净值 / 累计净值 / 万份收益 / 七日年化收益率为**当日披露值**，'
                 '不做前向填充（空值即空值）；本表其余指标的空值沿用最近一次有效值。')
# 规模表附加备注（§6.2，强制）：母产品规模说明 + 测算口径提示
_SCALE_BASIS_NOTE = ('本表子产品统计的是母产品规模，所以数据从母产品实际成立日期开始；'
                     '对于部分新增产品，会出现实际成立日期之前的数据。')
_SOURCE_FILTER_ESTIMATED = 'asset_amount_source != 6'


def _estimated_reminder() -> str:
    """测算口径提示文案（与《存续规模导出底层逻辑》§7 同源：export_balance.ESTIMATED_REMINDER）。"""
    try:
        import export_balance as eb
        return getattr(eb, 'ESTIMATED_REMINDER', '部分存续结果为联信智评测算结果，请注意，与真实情况存在差异')
    except Exception:
        return '部分存续结果为联信智评测算结果，请注意，与真实情况存在差异'

# ============================================================
# 目标指标字段（关键词 -> 指标类型 -> 取值口径）
# ============================================================
_KEYWORD_INDICATORS: Tuple[Tuple[str, str], ...] = (
    ('母产品规模', 'balance_product'),
    ('子产品规模', 'balance_sub'),
    ('单位净值', 'net_worth'),
    ('累计净值', 'accumulated_net'),
    ('万份收益', 'revenue_per_10k'),
    ('七日年化', 'yield_7d'),
    ('固定费率', 'fixed_fee'),
    ('管理费', 'fixed_fee'),
)

_INDICATOR_SPECS: Dict[str, Dict[str, Any]] = {
    'balance_product': {
        'tag': '规模',
        'table_tpl': _BALANCE_TABLE_TPL,
        'date_field': 'asset_date',
        'key_field': 'product_code',
        'basic_key_col': '登记编码',
        'dimension': 'product',
        'value_field': 'exchanged_asset_amount',
        'value_scale': 1.0 / 10000.0,
        'columns': [('母产品规模（万元）', 'value')],
        'source_filter': 'asset_amount_source != 6',
        'priority_source_col': 'asset_amount_source',
        'priority_attr': 'PRODUCT_BALANCE_PRIORITY_ORDER',
    },
    'balance_sub': {
        'tag': '子产品规模',
        'table_tpl': _SUB_BALANCE_TABLE_TPL,
        'date_field': 'asset_date',
        'key_field': 'sub_id',
        'basic_key_col': '子产品ID',
        'dimension': 'sub',
        'value_field': 'exchanged_asset_amount',
        'value_scale': 1.0 / 10000.0,
        'columns': [('子产品规模（万元）', 'value')],
        'source_filter': 'asset_amount_source != 6',
        'priority_source_col': 'asset_amount_source',
        'priority_attr': 'SUB_BALANCE_PRIORITY_ORDER',
    },
    'revenue_per_10k': {
        'tag': '万份收益',
        'table_tpl': _NET_WORTH_TABLE_TPL,
        'date_field': 'net_worth_date',
        'key_field': 'sub_id',
        'basic_key_col': '子产品ID',
        'dimension': 'sub',
        'value_field': 'revenue_per_10k_share',
        'value_scale': 1.0,
        'columns': [('万份收益', 'value')],
        'source_filter': "revenue_per_10k_share IS NOT NULL AND net_worth_date != '0000-00-00'",
        'priority_source_col': None,
        'priority_attr': None,
    },
    'net_worth': {
        'tag': '单位净值',
        'table_tpl': _NET_WORTH_TABLE_TPL,
        'date_field': 'net_worth_date',
        'key_field': 'sub_id',
        'basic_key_col': '子产品ID',
        'dimension': 'sub',
        'value_field': 'net_worth',
        'value_scale': 1.0,
        'columns': [('单位净值', 'value')],
        'source_filter': "is_initial = 0 AND net_worth IS NOT NULL AND net_worth_date != '0000-00-00'",
        'priority_source_col': None,
        'priority_attr': None,
    },
    'accumulated_net': {
        'tag': '累计净值',
        'table_tpl': _NET_WORTH_TABLE_TPL,
        'date_field': 'net_worth_date',
        'key_field': 'sub_id',
        'basic_key_col': '子产品ID',
        'dimension': 'sub',
        'value_field': 'accumulated_net',
        'value_scale': 1.0,
        'columns': [('累计净值', 'value')],
        'source_filter': "is_initial = 0 AND accumulated_net IS NOT NULL AND net_worth_date != '0000-00-00'",
        'priority_source_col': None,
        'priority_attr': None,
    },
    'yield_7d': {
        'tag': '七日年化',
        'table_tpl': _NET_WORTH_TABLE_TPL,
        'date_field': 'net_worth_date',
        'key_field': 'sub_id',
        'basic_key_col': '子产品ID',
        'dimension': 'sub',
        'value_field': 'yield_7d',
        'value_scale': 1.0,
        'columns': [('七日年化收益率（%）', 'value')],
        'source_filter': "yield_7d IS NOT NULL AND net_worth_date != '0000-00-00'",
        'priority_source_col': None,
        'priority_attr': None,
    },
    'fixed_fee': {
        'tag': '固定费率',
        'table_tpl': None,
        'date_field': 'fee_date',
        'key_field': 'sub_id',
        'basic_key_col': '子产品ID',
        'dimension': 'sub',
        'value_field': None,
        'value_scale': 1.0,
        'columns': [
            ('固定管理费（%）', 'fixed_management_fee'),
            ('销售费（%）', 'sales_fee'),
            ('托管费（%）', 'custody_fee'),
            ('固定费率合计（%）', 'total'),
        ],
        'source_filter': 'source_type = 2 AND fee_date IS NOT NULL',
        'priority_source_col': None,
        'priority_attr': None,
    },
}


def _chunked(seq, size: int = _BATCH):
    values = list(seq)
    for i in range(0, len(values), size):
        yield values[i:i + size]


def _sql_in(values) -> str:
    return ','.join("'" + str(v).replace("'", "''") + "'" for v in values)


def _read_confirmed(records, names, default: str = '') -> str:
    for name in names:
        rec = (records or {}).get(name)
        if rec is not None and getattr(rec, 'value', None):
            return str(rec.value).strip()
    return default


def _resolve_indicators(content: str, confirmed: str = '') -> List[str]:
    text = f'{confirmed} {content or ""}'
    if not text.strip():
        return []
    kinds: List[str] = []
    for keyword, kind in _KEYWORD_INDICATORS:
        if keyword in text and kind not in kinds:
            kinds.append(kind)
    if 'balance_product' in kinds and 'balance_sub' in kinds:
        if '母产品规模' not in text:
            kinds.remove('balance_product')
        elif '子产品规模' not in text:
            kinds.remove('balance_sub')
    if not kinds and '规模' in text:
        kinds.append('balance_product')
    return kinds


def _resolve_display_range(content: str, date_info: Dict[str, Optional[str]],
                           confirmed: str = '') -> Tuple[str, str]:
    import re
    text = f'{confirmed} {content or ""}'
    matches = re.findall(r'(\d{4}-\d{2}-\d{2})', text)
    today = datetime.date.today().strftime('%Y-%m-%d')
    start = date_info.get('start')
    end = date_info.get('end') or date_info.get('date')
    if len(matches) >= 2:
        return matches[0], matches[1]
    if len(matches) == 1:
        only = matches[0]
        start = start or f'{only[:4]}-01-01'
        end = end or only
        return start, max(end, only)
    if start and end:
        return start, end
    if end:
        return f'{end[:4]}-01-01', end
    if start:
        return start, today
    return f'{today[:4]}-01-01', today


def _resolve_granularity(content: str, confirmed: str = '') -> str:
    dsu = _load_local_module(_DS_MODULE)
    text = f'{confirmed} {content or ""}'
    if '交易日' in text:
        return 'trading'
    if '自然日' in text or '逐日' in text:
        return 'calendar'
    return dsu.DEFAULT_GRANULARITY


def _resolve_fill_mode(content: str, confirmed: str = '') -> str:
    dsu = _load_local_module(_DS_MODULE)
    text = f'{confirmed} {content or ""}'
    if '不填充' in text or '仅当日' in text or '精确匹配' in text:
        return 'none'
    if '填充' in text:
        return 'ffill'
    return dsu.DEFAULT_FILL_MODE


def _cutoff_is_explicit(confirmed: str) -> bool:
    """判断成立日截断是否为用户「显式指定」单一维度（母产品 / 子产品）。

    返回 False 表示：未指定 / 选「按数据维度自动选择」/ 「不截断」——
    此时逐表 metric_dimension 应跟随该表指标维度（底层逻辑 §5.2）。
    """
    text = f'{confirmed or ""}'
    if '不截断' in text:
        return False
    if '自动' in text or '按数据维度' in text:
        return False
    return ('母产品实际成立日期' in text or '母产品维度' in text
            or '子产品实际成立日期' in text or '子产品维度' in text)


def _resolve_cutoff(content: str, confirmed: str, indicators: List[str]) -> Tuple[str, bool]:
    dsu = _load_local_module(_DS_MODULE)
    text = f'{confirmed} {content or ""}'
    if '不截断' in text:
        return dsu.DEFAULT_CUTOFF_DIMENSION, False
    # 选项①「按数据维度自动选择」文案同时含「母产品实际成立日期」「子产品实际成立日期」，
    # 必须先于单字段命中判断，否则会被误判为 product（底层逻辑 §5.2：基准跟随指标维度）。
    if '自动' in text or '按数据维度' in text:
        if indicators:
            return _INDICATOR_SPECS.get(indicators[0], {}).get(
                'dimension', dsu.DEFAULT_CUTOFF_DIMENSION), True
        return dsu.DEFAULT_CUTOFF_DIMENSION, True
    if '母产品实际成立日期' in text or '母产品维度' in text:
        return 'product', True
    if '子产品实际成立日期' in text or '子产品维度' in text:
        return 'sub', True
    if indicators:
        return _INDICATOR_SPECS.get(indicators[0], {}).get(
            'dimension', dsu.DEFAULT_CUTOFF_DIMENSION), True
    return dsu.DEFAULT_CUTOFF_DIMENSION, True


def _resolve_trace_mode(content: str, confirmed: str = '') -> str:
    dsu = _load_local_module(_DS_MODULE)
    text = f'{confirmed} {content or ""}'
    if '不回溯' in text:
        return 'none'
    if '上一年' in text or '去年' in text:
        return 'prev_year'
    return dsu.DEFAULT_TRACE_MODE


def _resolve_institution_sales(content: str, confirmed: str = '') -> bool:
    text = f'{confirmed} {content or ""}'
    return '面向机构销售' in text


def _display_years(start_date: str, end_date: str) -> List[int]:
    return list(range(int(str(end_date)[:4]), int(str(start_date)[:4]) - 1, -1))


def _history_years(start_date: str, trace_mode: str) -> List[int]:
    dsu = _load_local_module(_DS_MODULE)
    start_year = int(str(start_date)[:4])
    if trace_mode == 'none':
        return []
    if trace_mode == 'prev_year':
        prev = start_year - 1
        return [prev] if prev >= dsu.EARLIEST_YEAR else []
    return list(range(start_year - 1, dsu.EARLIEST_YEAR - 1, -1))


def _fetch_observed_dates(db, start_date: str, end_date: str) -> List[str]:
    dates = set()
    year = str(end_date)[:4]
    for tpl, col in ((_NET_WORTH_TABLE_TPL, 'net_worth_date'),
                     (_BALANCE_TABLE_TPL, 'asset_date'),
                     (_SUB_BALANCE_TABLE_TPL, 'asset_date')):
        table = tpl.format(year=year)
        try:
            rows = db.read_data(
                f"SELECT DISTINCT {col} AS d FROM {table} "
                f"WHERE valid = 1 AND {col} >= '{start_date}' AND {col} <= '{end_date}'"
            ) or []
        except Exception:
            rows = []
        for r in rows:
            value = str((r or {}).get('d') or '')[:10]
            if value and value != '0000-00-00':
                dates.add(value)
    return sorted(dates)


def _query_year_series(db, spec: Dict[str, Any], key_values: List[str],
                       start_date: str, end_date: str, trace_mode: str, logger=None):
    """按年份分表查询逐日序列底表长表（展示区间取全量，展示区间之前取每键最新一条）。

    trace_mode 决定回溯年份数（共享模块 TRACE_MODES）：earliest 倒序回溯至 EARLIEST_YEAR、
    prev_year 仅回溯上一年、none 不回溯；某年回溯命中后即从待查键中剔除（提前终止）。
    """
    import pandas as pd

    key_field = spec['key_field']
    date_field = spec['date_field']
    table_tpl = spec['table_tpl']
    value_field = spec['value_field']
    source_filter = spec.get('source_filter') or '1 = 1'
    # 规模类指标同日多条需按 source 优先级去重（§4.4），故 SELECT 必须带出优先级来源列，
    # 否则下游 deduplicate_by_source_priority 因缺列直接 KeyError（原实现缺陷）。
    prio_col = spec.get('priority_source_col')
    select_cols = f'{key_field}, {date_field}, {value_field}'
    if prio_col and prio_col not in (key_field, date_field, value_field):
        select_cols += f', {prio_col}'

    frames: List[Any] = []
    keys = [str(k) for k in key_values if str(k) not in ('', 'nan', 'None')]

    for year in _display_years(start_date, end_date):
        table = table_tpl.format(year=year)
        for batch in _chunked(keys):
            sql = (
                f"SELECT {select_cols} FROM {table} "
                f"WHERE valid = 1 AND {source_filter} "
                f"AND {date_field} >= '{start_date}' AND {date_field} <= '{end_date}' "
                f"AND {key_field} IN ({_sql_in(batch)})"
            )
            rows = db.read_data(sql) or []
            if rows:
                frames.append(pd.DataFrame(rows))

    remaining = list(keys)
    for year in _history_years(start_date, trace_mode):
        if not remaining:
            break
        table = table_tpl.format(year=year)
        found = set()
        for batch in _chunked(remaining):
            sql = (
                f"SELECT {select_cols} FROM ("
                f"  SELECT {select_cols}, ROW_NUMBER() OVER ("
                f"      PARTITION BY {key_field} ORDER BY {date_field} DESC, id DESC) AS rn "
                f"  FROM {table} WHERE valid = 1 AND {source_filter} "
                f"    AND {date_field} < '{start_date}' "
                f"    AND {key_field} IN ({_sql_in(batch)})) t WHERE t.rn = 1"
            )
            rows = db.read_data(sql) or []
            if rows:
                frames.append(pd.DataFrame(rows))
                found |= {str(r.get(key_field)) for r in rows}
        if found:
            remaining = [k for k in remaining if k not in found]

    if not frames:
        return pd.DataFrame(columns=[key_field, date_field, value_field])
    long_df = pd.concat(frames, ignore_index=True).drop_duplicates()
    if logger:
        logger.info(
            f'  [逐日序列] {spec["tag"]}：原始记录 {len(long_df)} 条'
            f'（{long_df[key_field].nunique()} 个键）；展示年份 {_display_years(start_date, end_date)}，'
            f'回溯年份 {_history_years(start_date, trace_mode)}'
        )
    return long_df


def _query_fee_series(db, sub_ids: List[str], end_date: str, logger=None):
    """固定费率表（lh_dc_wealth_commision_charge）不分年份，取 fee_date <= 展示截止日的调整记录。"""
    import pandas as pd

    frames: List[Any] = []
    for batch in _chunked(sub_ids):
        sql = (
            f"SELECT sub_id, fee_date, fixed_management_fee, sales_fee, custody_fee "
            f"FROM {_FEE_TABLE} WHERE valid = 1 AND source_type = 2 AND fee_date IS NOT NULL "
            f"AND fee_date <= '{end_date}' AND sub_id IN ({_sql_in(batch)})"
        )
        rows = db.read_data(sql) or []
        if rows:
            frames.append(pd.DataFrame(rows))
    if not frames:
        return pd.DataFrame(columns=['sub_id', 'fee_date'] + list(_FEE_VALUE_FIELDS))
    long_df = pd.concat(frames, ignore_index=True).drop_duplicates()
    if logger:
        logger.info(
            f'  [逐日序列] {_INDICATOR_SPECS["fixed_fee"]["tag"]}：费率调整记录 {len(long_df)} 条'
            f'（{long_df["sub_id"].nunique()} 个子产品）'
        )
    return long_df


def _query_mother_end_dates(db, product_codes: List[str], logger=None) -> Dict[str, Any]:
    """取「母产品实际结束日期」（`lh_dc_wealth_product.actual_end_date`）。

    仅**母产品维度**（母产品规模）需要：底稿的 21 默认字段不含母产品结束日期（派生字段
    只含「母产品实际成立日期」），故此处按 `登记编码` 单独取一次，供到期日右截断使用
    （口径②，与成立日基准同维度）。
    """
    out: Dict[str, Any] = {}
    codes = [str(c) for c in (product_codes or []) if str(c) not in ('', 'nan', 'None')]
    if not codes:
        return out
    for batch in _chunked(codes):
        sql = (
            f"SELECT product_code, actual_end_date FROM lh_dc_wealth_product "
            f"WHERE product_code IN ({_sql_in(batch)})"
        )
        for r in (db.read_data(sql) or []):
            code = r.get('product_code')
            val = r.get('actual_end_date')
            if code is None or val is None:
                continue
            out[str(code)] = val
    if logger:
        logger.info(f'  [逐日序列] 母产品实际结束日期：{len(out)} 条（{len(codes)} 个登记编码）')
    return out


def _build_end_cutoffs(db, dsu, df_basic, key_col: str, end_field: str,
                       spec: Dict[str, Any], product_codes: List[str],
                       logger=None):
    """构造到期日右截断映射 {key: 到期日}（口径②，**强制启用**，无确认项开关）。

    **优先用底稿列**（候选列序列 `('母产品实际结束日期', '产品实际结束日期')`，按序优先、
    该列为空则回落下一列）；仅当底稿**完全缺**到期日列时，才按 登记编码 连库单独取
    母产品实际结束日期作 fallback（`_query_mother_end_dates`）。
    未取到日期的 key 不入表 → 不做右截断（存续期产品属正常）。
    """
    import pandas as pd

    if not dsu.END_CUTOFF_ENABLED:
        return None
    end_cands = ('母产品实际结束日期', '产品实际结束日期')
    if any(c in df_basic.columns for c in end_cands):
        end_map = dsu.build_end_cutoff_map(df_basic, key_col, end_cands)
    elif spec['dimension'] == 'product':
        end_map = {}
        for k, v in _query_mother_end_dates(db, product_codes, logger=logger).items():
            if pd.isna(v):
                continue
            end_map[k] = pd.Timestamp(v)
    else:
        end_map = {}
        if logger:
            logger.info(f'  [逐日序列] {spec["tag"]}：底稿缺少「{end_field}」列，本次不做到期日截断')
    if logger:
        logger.info(f'  [逐日序列] {spec["tag"]}：到期日截断基准 {end_field}（{len(end_map)} 个键）')
    return end_map or None


def _dedupe_balance_priority(long_df, spec: Dict[str, Any]):
    """规模表同一 键+日期 多条记录按 source 优先级去重（共享实现，规范 47 同源口径）。"""
    if not spec.get('priority_source_col') or long_df is None or long_df.empty:
        return long_df
    try:
        import export_balance as eb
        priority = getattr(eb, spec['priority_attr'])
    except Exception:
        return long_df
    return eb.deduplicate_by_source_priority(
        long_df, id_col=spec['key_field'], date_col=spec['date_field'],
        source_col=spec['priority_source_col'], priority_order=priority,
    )


def _build_matrices(dsu, kind: str, spec: Dict[str, Any], long_df, key_field: str,
                    grid: List[str], fill_mode: str, cutoffs, end_cutoffs=None) -> Dict[str, Any]:
    """逐日矩阵：当日精确匹配 + 向左前向填充（含展示区间之前的历史前值）。

    `end_cutoffs` 为到期日右截断映射（口径②）；禁填充字段（单位/累计净值、万份收益 / 七日年化）
    由 `build_daily_matrix` 内部自动退化为不填充（口径①），此处无需分支。

    注：MySQL DECIMAL 经 pymysql 返回 `decimal.Decimal`，若不入矩阵前转 float，
    规模类的 `÷10000` 缩放会抛 `TypeError: Decimal * float`（原实现缺陷）。
    """
    import pandas as pd

    if kind == 'fixed_fee':
        matrices: Dict[str, Any] = {}
        for col in _FEE_VALUE_FIELDS:
            part = long_df[['sub_id', 'fee_date', col]].copy() if col in long_df.columns else None
            matrices[col] = dsu.build_daily_matrix(
                part, 'sub_id', 'fee_date', col, grid, cutoffs=cutoffs,
                end_cutoffs=end_cutoffs, fill_mode=fill_mode
            )
        matrices['total'] = (matrices['fixed_management_fee']
                             .add(matrices['sales_fee'])
                             .add(matrices['custody_fee']))
        return matrices

    matrix = dsu.build_daily_matrix(
        long_df, key_field, spec['date_field'], spec['value_field'], grid,
        cutoffs=cutoffs, end_cutoffs=end_cutoffs, fill_mode=fill_mode,
    )
    matrix = matrix.apply(pd.to_numeric, errors='coerce')
    if spec.get('value_scale') not in (None, 1.0):
        matrix = matrix * spec['value_scale']
    return {'value': matrix}


def _finalize_workbook(config: Dict[str, Any], df_basic, export_path: str, sheet_name: str,
                       note_rows: int, header_rows: int, task: Dict[str, Any],
                       confirmation_log, logger=None) -> Optional[str]:
    """补「声明页 + 导出概览」并把 sheet 顺序固定为 声明页 → 导出概览 → 数据底稿。"""
    try:
        from openpyxl import load_workbook
        from disclaimer_sheet import add_disclaimer_sheet
        from export_overview import generate_and_save_overview

        wb = load_workbook(export_path)
        wb.properties.title = (
            f'header_row={note_rows + header_rows};header_rows={header_rows};'
            f'note_rows={note_rows};protocol_version=v1.1;'
            f'generated_at={datetime.datetime.now():%Y-%m-%d %H:%M:%S}'
        )
        user_requirement = {
            '项目名称': task.get('任务主题', ''),
            '任务分类': task.get('任务分类', '逐日序列展示'),
            '任务内容': task.get('任务内容', ''),
            '提交时间': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            '提交方式': '批量任务表',
        }
        _overview, md_path = generate_and_save_overview(
            config=config,
            df_summary=df_basic,
            output_path=export_path,
            wb=wb,
            user_requirement=user_requirement,
            confirmation_log=confirmation_log,
            task=task,
        )
        add_disclaimer_sheet(wb)
        order = [_DISCLAIMER_SHEET, _OVERVIEW_SHEET, sheet_name]
        wb._sheets = [wb[n] for n in order if n in wb.sheetnames] + \
                     [s for s in wb._sheets if s.title not in order]
        wb.save(export_path)
        wb.close()
        return md_path
    except Exception as e:
        if logger:
            logger.warn(f'  [逐日序列] 声明页/导出概览生成失败: {e}')
        return None


def _run_two_part_check(df_basic, df_wide, data_file_path: str, grid: List[str],
                        check_requirement_spec: Dict[str, Any], dsu, *,
                        granularity: str, fill_mode: str, cutoff_dimension: str,
                        cutoff_enabled: bool, trace_mode: str, report_path: str,
                        appendix_path: str, logger=None) -> Optional[str]:
    """两段式检查报告：第 1 段基础信息块（既有规则引擎）+ 第 2 段日期序列（R096/R097）。"""
    try:
        from data_check_analyzer import run_data_check
        from check_report_generator import generate_markdown_report
        from check_appendix_generator import generate_appendix

        part1 = run_data_check(
            data_file_path=data_file_path,
            requirement_spec=check_requirement_spec,
            df=df_basic,
            generate_report=False,
            mode='auto',
            logger=logger,
        )
        part2 = dsu.run_daily_series_checks(
            df_wide, data_file_path, grid,
            requirement_spec=check_requirement_spec,
            granularity=granularity,
            fill_mode=fill_mode,
            cutoff_dimension=cutoff_dimension,
            cutoff_enabled=bool(cutoff_enabled),
            trace_mode=trace_mode,
            logger=logger,
        )
        part1.extra_reports = [part2]
        generate_markdown_report(part1, report_path, mode='auto')
        try:
            generate_appendix(part1, appendix_path)
        except Exception as _ae:
            if logger:
                logger.warn(f'  [逐日序列] 检查附表生成失败: {_ae}')
        return report_path
    except Exception as e:
        if logger:
            logger.warn(f'  [逐日序列] 两段式检查报告生成失败: {e}')
        return None


def _tag_filename(base_filename: str, tag: str, marker: str) -> str:
    """把 {名}_导出_{ts}.xlsx 形态的文件名插入指标标签：{名}_{标签}_导出_{ts}.xlsx。"""
    stem, ext = os.path.splitext(base_filename)
    token = f'_{marker}_'
    if token in stem:
        head, tail = stem.rsplit(token, 1)
        return f'{head}_{tag}{token}{tail}{ext}'
    return f'{stem}_{tag}{ext}'


def _build_confirmation_log(records) -> List[Dict[str, Any]]:
    out = []
    for name, rec in (records or {}).items():
        out.append({
            'name': name,
            'value': str(getattr(rec, 'value', '') or ''),
            'source': getattr(rec, 'source', '') or 'default',
        })
    return out


def _exec_daily_series(task: Dict, logger=None) -> TaskResult:
    """逐日序列展示适配器

    触发条件：任务分类 = "逐日序列展示"。
    输出：每个目标指标一份 Excel（声明页 → 导出概览 → 数据底稿）与一份两段式检查报告。
    """
    import mydb_module as mm
    from scoped_query_builder import build_product_scope_sql
    from query_engine import mysql_query_basic_info
    from basic_info_fields import DEFAULT_BASIC_FIELDS_ORDER

    dsu = _load_local_module(_DS_MODULE)

    try:
        from confirmation_status import get_records as _get_records
        records = _get_records()
    except Exception:
        records = {}

    content = task.get('任务内容', '') or ''
    org_name, org_type = parse_org_scope(content)
    date_info = parse_date_info(content)

    start_date, end_date = _resolve_display_range(
        content, date_info,
        _read_confirmed(records, ('日期列范围', '展示区间起止', '展示区间', '日期范围',
                                  '逐日序列日期范围与粒度')),
    )

    indicators = _resolve_indicators(
        content, _read_confirmed(records, ('目标指标字段', '指标字段', '导出字段'))
    )
    if not indicators:
        raise ValueError(
            '未从任务内容解析出「目标指标字段」（如：规模/万份收益/七日年化/固定费率），无法导出逐日序列'
        )

    granularity = _resolve_granularity(
        content, _read_confirmed(records, ('日期粒度', '日期范围与粒度', '粒度',
                                          '逐日序列日期范围与粒度')))
    fill_mode = _resolve_fill_mode(
        content, _read_confirmed(records, ('空值填充规则', '填充规则', '日期取值与填充',
                                          '逐日序列空值填充规则')))
    cutoff_dimension, cutoff_enabled = _resolve_cutoff(
        content, _read_confirmed(records, ('成立日截断基准', '成立日截断口径',
                                           '逐日序列成立日截断基准')), indicators)
    _cutoff_confirmed_raw = _read_confirmed(
        records, ('成立日截断基准', '成立日截断口径', '逐日序列成立日截断基准'))
    trace_mode = _resolve_trace_mode(
        content, _read_confirmed(records, ('历史前值回溯范围', '回溯范围', '历史追溯范围',
                                          '逐日序列历史前值回溯范围')))
    institution_sales = _resolve_institution_sales(
        content, _read_confirmed(records, ('是否面向机构销售', '销售对象')))
    # 行维度（通用确认项「产品维度」）——行维度是全部后续口径的分叉点（底层逻辑 §3.1 决策流）
    _row_dim = dsu.resolve_row_dimension(
        _read_confirmed(records, ('产品维度', '行维度', '产品粒度'), '') or 'sub')
    _row_spec = dsu.row_dimension_spec(_row_dim)
    if logger:
        logger.info(f'  行维度 = {_row_spec["name"]}（唯一性键 {"+".join(_row_spec["key_cols"])}）')


    field_filters, _ambiguous = safe_parse_field_filters(content)
    investment_filters: Dict[str, Any] = {}
    if isinstance(field_filters, dict) and field_filters.get('投资性质'):
        values = field_filters['投资性质']
        investment_filters['投资性质'] = values if isinstance(values, list) else [values]

    if logger:
        logger.info(
            f'[逐日序列] 机构: {org_name or org_type}, 展示区间: {start_date} ~ {end_date}, '
            f'指标: {indicators}, 粒度: {granularity}, 填充: {fill_mode}, '
            f'截断基准: {cutoff_dimension}(enabled={cutoff_enabled}), 回溯: {trace_mode}, '
            f'面向机构销售: {institution_sales}, 投资性质: {investment_filters}'
        )

    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    timestamp = make_timestamp()
    export_name = _resolve_export_name(task)
    base_export = build_export_filename(task, timestamp)
    base_check = build_check_filename(task, timestamp)
    confirmation_log = _build_confirmation_log(records)
    multiple = len(indicators) > 1

    db = mm.CMyDb(dbname=_DB_NAME)
    db.connect_db()
    try:
        org_ids = resolve_org_ids(org_name, org_type, db=db)
        if not org_ids and (org_name or org_type):
            raise ValueError(f'未找到匹配机构: org_name={org_name}, org_type={org_type}')
        if logger:
            logger.info(f'[逐日序列] org_ids: {len(org_ids)} 个')

        # 指定产品范围（可选，v1.5.0 统一入口）：任务级 sub_id 白名单优先于机构圈定
        #   白名单仅为「范围向量」，与 survival_type / 日期条件相互独立 AND；
        #   为 None/空时严格保持既有机构/日期圈定行为（不新增任何过滤）。
        from specified_product_utils import resolve_specified_scope
        _specified = resolve_specified_scope(task, db, dimension=_row_dim)
        sub_id_whitelist = _specified.sub_ids if _specified is not None else None
        if sub_id_whitelist and logger:
            logger.info(f'[逐日序列] 指定产品 sub_id 白名单：{len(sub_id_whitelist)} 个')

        scope = build_product_scope_sql(
            org_ids=org_ids or None,
            survival_type='range',
            target_date=end_date,
            date_range=(start_date, end_date),
            field_filters=investment_filters or None,
            scope_type=_row_dim,
            sub_id_whitelist=sub_id_whitelist,
        )
        scope_rows = db.read_data(scope.sql) or []
        scope_sub_ids = {str(r.get('sub_id')) for r in scope_rows if r.get('sub_id')}
        if logger:
            logger.info(f'[逐日序列] 待查集合：{len(scope_sub_ids)} 个子产品')

        if institution_sales:
            purchase_rows = db.read_data(
                f"SELECT DISTINCT sub_id FROM {_PURCHASE_TABLE} WHERE valid = 1 "
                f"AND customer_type IN ({','.join(str(v) for v in _INSTITUTION_CUSTOMER_TYPES)})"
            ) or []
            sales_sub_ids = {str(r.get('sub_id')) for r in purchase_rows if r.get('sub_id')}
            scope_sub_ids = scope_sub_ids & sales_sub_ids
            if logger:
                logger.info(f'[逐日序列] 面向机构销售交集后：{len(scope_sub_ids)} 个子产品')

        if not scope_sub_ids:
            if logger:
                logger.warn('[逐日序列] 待查集合为空，终止导出')
            return TaskResult()

        df_basic = mysql_query_basic_info(
            db,
            target_org_ids=org_ids or None,
            target_date=end_date,
            fields_cn=list(DEFAULT_BASIC_FIELDS_ORDER),
            logger=logger,
            survival_type='range',
            date_range=(start_date, end_date),
            product_dimension=_row_spec['product_dimension'],
            target_sub_ids=sorted(scope_sub_ids),
            field_filters=investment_filters or None,
            include_fee=False,
            enable_dedupe=True,
            dedupe_key_cols=('product_code', 'sale_code'),
            include_new_share_flag=True,
            # 本主题专属：追加可选派生列「母产品实际结束日期」（到期日右截断 §5.6 / 规则 R098 用；
            # 全局派生能力、仅本主题输出，其余主题保持默认 False）
            include_prod_end_date=True,
        )
        if df_basic is None or df_basic.empty:
            if logger:
                logger.warn('[逐日序列] 基础信息查询结果为空，终止导出')
            return TaskResult()

        # 规范 40.2：涉及销售对象筛选时，结果集必须成对导出「销售对象」+「销售对象备注」
        try:
            df_basic = dsu.attach_sales_object_columns(db, df_basic, logger=logger)
        except Exception as _e:
            if logger:
                logger.warn(f'[逐日序列] 销售对象成对导出失败（不阻断导出）：{_e}')

        # 排序按所选行维度的唯一性键（规范 35：子产品=登记编码+销售代码；母产品=登记编码）
        _sort_cols = [c for c in _row_spec['key_cols'] if c in df_basic.columns] or ['登记编码']
        df_basic = df_basic.sort_values(by=_sort_cols, kind='mergesort').reset_index(drop=True)

        observed = None
        if granularity == 'trading':
            observed = _fetch_observed_dates(db, start_date, end_date)
            if not observed:
                if logger:
                    logger.warn('[逐日序列] 交易日粒度未取到可用日期，回退为自然日')
                granularity = 'calendar'
        grid = dsu.build_daily_grid(start_date, end_date, granularity, observed_dates=observed)
        if logger:
            logger.info(f'[逐日序列] 逐日网格：{grid[0]} ~ {grid[-1]}，共 {len(grid)} 列')

        sub_ids = [str(v) for v in df_basic['子产品ID'].tolist()] \
            if '子产品ID' in df_basic.columns else []
        product_codes = [str(v) for v in df_basic['登记编码'].tolist()] \
            if '登记编码' in df_basic.columns else []

        primary_export = None
        primary_check = None
        primary_rows = 0
        exported = 0

        for kind in indicators:
            spec = _INDICATOR_SPECS[kind]
            # 矩阵键列（B-②）：母产品级指标 → 「登记编码」；子产品级指标 → 「子产品ID」。
            # 行维度＝母产品且指标为子产品级时，底稿的「子产品ID」即**代表性子产品**
            # （mysql_query_basic_info 按规范 47 main_flag DESC → is_initial DESC → sub_id ASC
            #  每母产品取首条），故以其 sub_id 作矩阵键；底稿保留该列供 JOIN，不额外新增列。
            basic_key_col = dsu.resolve_matrix_key_col(spec['dimension'])
            if basic_key_col not in df_basic.columns:
                raise ValueError(
                    f'逐日序列导出缺少矩阵键列「{basic_key_col}」'
                    f'（行维度={_row_dim}，指标维度={spec["dimension"]}）：'
                    f'母产品维度下的子产品级指标需保留「子产品ID」（代表性子产品，规范 47）供 JOIN'
                )
            ref_field = dsu.resolve_establishment_field(spec['dimension'])
            end_field = dsu.resolve_maturity_field(spec['dimension'])

            cutoffs = dsu.build_cutoff_map(df_basic, basic_key_col, ref_field) \
                if cutoff_enabled else None
            if logger:
                logger.info(
                    f'  [逐日序列] {spec["tag"]}：成立日截断基准 {ref_field if cutoff_enabled else "不截断"}'
                    f'（{len(cutoffs) if cutoffs else 0} 个键）'
                )
            # 到期日右边界截断（口径②，强制启用；与成立日基准同维度）
            end_cutoffs = _build_end_cutoffs(
                db, dsu, df_basic, basic_key_col, end_field, spec, product_codes,
                logger=logger,
            )

            if kind == 'fixed_fee':
                long_df = _query_fee_series(db, sub_ids, end_date, logger=logger)
                key_field = 'sub_id'
            else:
                keys = product_codes if spec['key_field'] == 'product_code' else sub_ids
                long_df = _query_year_series(
                    db, spec, keys, start_date, end_date, trace_mode, logger=logger)
                long_df = _dedupe_balance_priority(long_df, spec)
                key_field = spec['key_field']

            matrices = _build_matrices(dsu, kind, spec, long_df, key_field, grid, fill_mode,
                                       cutoffs, end_cutoffs)
            df_wide = dsu.build_daily_wide(df_basic, matrices, basic_key_col, spec['columns'], grid)

            top_notes = []
            # 规模表附加备注（§6.2，强制）：① 测算口径提示（仅测算口径）② 母产品规模说明（仅母产品规模）
            if spec.get('dimension') == 'product':
                if _SOURCE_FILTER_ESTIMATED in str(spec.get('source_filter') or ''):
                    top_notes.append(f'{_estimated_reminder()}（本表口径=测算规模，asset_amount_source != 6）')
                top_notes.append(_SCALE_BASIS_NOTE)
            top_notes.append(
                _CUTOFF_NOTE_TMPL.format(ref_field=ref_field) if cutoff_enabled
                else '本表数据不做成立日截断（保留成立日之前的底层记录）。')
            top_notes.append(_END_CUTOFF_NOTE_TMPL.format(end_field=end_field))
            if dsu.is_no_fill_value(spec.get('value_field')) or \
                    any(dsu.is_no_fill_value(c[0]) for c in (spec.get('columns') or [])):
                top_notes.append(_NO_FILL_NOTE)
            top_notes.append(_FIRST_DAY_NOTE)

            export_filename = _tag_filename(base_export, spec['tag'], '导出') if multiple else base_export
            export_path = os.path.join(output_dir, export_filename)

            dsu.write_daily_sheet(df_wide, export_path, _MAIN_SHEET,
                                  top_notes=top_notes, two_row_header=True)

            cutoff_spec = dsu.resolve_cutoff_spec(spec['dimension'], cutoff_enabled)
            overview_config = {
                'export_source': 'daily_series',
                'product_dimension': _row_spec['product_dimension'],
                'target_date': end_date,
                'survival_type': 'range',
                'survival_date_range': (start_date, end_date),
                'date_method': '按日时点（当日精确匹配+前向填充）',
                'org_scope': org_name or org_type or '所有发行机构',
                'issuer_types': [org_type] if org_type else None,
                'issuers': [org_name] if org_name else None,
                'lookback_start_date': f'{dsu.EARLIEST_YEAR}-01-01',
                'date_granularity': dsu.GRANULARITIES.get(granularity, {}).get('name', granularity),
                'fill_mode': dsu.FILL_MODES.get(fill_mode, {}).get('name', fill_mode),
                'display_range': f'{start_date} ~ {end_date}',
                'trace_mode': dsu.TRACE_MODES.get(trace_mode, {}).get('name', trace_mode),
                'indicator': spec['tag'],
            }
            check_requirement_spec = {
                'product_scope': {
                    'product_dimension': _row_spec['product_dimension'],
                    'dimension': 'sub',
                    'export_source': 'daily_series',
                    'task_category': '逐日序列展示',
                    'target_date': end_date,
                    'survival_type': 'range',
                    'survival_date_range': (start_date, end_date),
                    'issuer_types': [org_type] if org_type else None,
                    'issuers': [org_name] if org_name else None,
                    # 成立日基准跟随本表指标维度；仅当用户显式指定单一维度时才沿用其取值
                    'metric_dimension': cutoff_dimension if _cutoff_is_explicit(_cutoff_confirmed_raw)
                    else spec['dimension'],
                },
                'uniqueness_fields': list(_row_spec['key_cols']),
                'uniqueness_dimension': _row_dim,
                'uniqueness_composite_enabled': len(_row_spec['key_cols']) > 1,
                'uniqueness_date_type': '',
                'overview_config': overview_config,
                'overview_extra_info': {
                    '任务主题': task.get('任务主题', ''),
                    '任务内容': task.get('任务内容', ''),
                    '业务主题': '逐日序列展示',
                    '指标': spec['tag'],
                    '展示区间': overview_config['display_range'],
                    '日期粒度': overview_config['date_granularity'],
                    '填充规则': overview_config['fill_mode'],
                    '成立日截断口径': cutoff_spec,
                    '回溯范围': overview_config['trace_mode'],
                    '明细行数': len(df_wide),
                },
            }

            _finalize_workbook(overview_config, df_basic, export_path, _MAIN_SHEET,
                               len(top_notes), 2, task, confirmation_log, logger=logger)

            if multiple:
                check_filename = _tag_filename(base_check, spec['tag'], '检查')
                appendix_filename = _tag_filename(
                    f'{export_name}_检查附表_{timestamp}.xlsx', spec['tag'], '检查附表')
            else:
                check_filename = base_check
                appendix_filename = f'{export_name}_检查附表_{timestamp}.xlsx'
            check_path = os.path.join(output_dir, check_filename)

            # 本表实际生效的成立日基准维度（供 R096/R097/R098 解析基准）：
            # 用户显式指定单一维度 → 沿用；否则跟随本表指标维度。
            _eff_cutoff_dim = (cutoff_dimension if _cutoff_is_explicit(_cutoff_confirmed_raw)
                               else spec['dimension'])

            _run_two_part_check(
                df_basic, df_wide, export_path, grid, check_requirement_spec, dsu,
                granularity=granularity, fill_mode=fill_mode,
                cutoff_dimension=_eff_cutoff_dim, cutoff_enabled=cutoff_enabled,
                trace_mode=trace_mode, report_path=check_path,
                appendix_path=os.path.join(output_dir, appendix_filename), logger=logger,
            )

            row_count, _sheet_count = scan_excel_stats(export_path)
            exported += 1
            if primary_export is None:
                primary_export = export_path
                primary_check = find_check_file(output_dir, check_filename) or check_path
                primary_rows = row_count

            if logger:
                logger.info(
                    f'  [逐日序列] {spec["tag"]} 导出完成：{export_path}'
                    f'（{len(df_wide)} 行 × {len(df_wide.columns)} 列，逐日列 {len(grid)} 天）'
                )

        if logger and multiple:
            logger.info(f'[逐日序列] 共导出 {exported} 份 Excel 与检查报告')

        return TaskResult(
            export_file=primary_export,
            check_file=primary_check,
            product_count=len(df_basic),
            row_count=primary_rows,
            sheet_count=3,
        )
    finally:
        try:
            db.condb.close()
        except Exception:
            pass
