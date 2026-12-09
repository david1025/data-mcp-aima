#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_net_value_metric - 净值计算指标导出模块（v1.0）

版本: v2.3.0
创建日期: 2026-07-26
更新日期: 2026-09-16（基础指标改为按真实数据源分组取数 + 多源结果按子产品ID 聚合）

本模块提供净值计算指标主题的完整导出功能：
  1. 收益率口径选择
  2. 统计方式选择（基础/投资周期）
  3. 追溯范围选择
  4. 业绩比较基准联动导出
  5. 展示顺序拼接
  6. 数据导出（Excel）
"""

import importlib.util
import os
import sys
import argparse
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Any

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parents[0]
_KB_PATH_FILE = _PROJECT_ROOT / 'scripts' / 'kb_path.py'
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

# 日期派生工具（v2.1.7）
# v2.1.7 修复：删除未使用的导入
# - get_target_year, get_year_start, derive_default_dates: 未使用
from year_table_lookback import (
    get_month_start,
    get_month_end,
)

from net_value_metric_utils import (
    # 常量
    SCENARIO_BASIC_NAV,
    SCENARIO_YIELD,
    SCENARIO_RISK,
    SCENARIO_RISK_ADJUST,
    SCENARIO_TRACK,
    SCENARIO_PERIOD,
    YIELD_CALIBER_DISCLOSED,
    YIELD_CALIBER_CALCULATED,
    YIELD_CALIBER_CUSTOM,
    STATS_MODE_POINT,
    STATS_MODE_INTERVAL,
    STATS_POINT_EXACT,
    STATS_POINT_LATEST,
    TRACE_EARLIEST,
    TRACE_YEAR,
    TRACE_PERIOD,
    TRACE_CUSTOM,
    PERIOD_OVERLAP_ANY,
    PERIOD_OVERLAP_START,
    PERIOD_OVERLAP_END,
    BENCHMARK_LOWER,
    BENCHMARK_MEDIAN,
    BENCHMARK_UPPER,
    BENCHMARK_PARTS,
    BASIC_NAV_METRICS,
    YIELD_METRICS,
    RISK_METRICS,
    RISK_ADJUST_METRICS,
    TRACK_METRICS,
    PERIOD_METRICS,
    PERIOD_REQUIRED_FIELDS,
    METRICS_NEED_X100,
    ALL_METRICS,
    # 函数
    get_metric_category,
    extract_base_metric,
    extract_time_window,
    convert_metric_to_pct,
    get_metric_label,
    build_basic_metric_sql,
    build_interval_metric_sql,
    build_period_metric_sql_point,
    build_period_metric_sql_interval,
    build_trace_range_filter,
    build_metric_sql_list,
    validate_benchmark_linkage,
    get_benchmark_fields,
    get_benchmark_value,
    build_display_order,
    validate_period_fields,
    validate_unit_label,
    validate_benchmark_part_linkage,
    validate_scenario_fields_match,
    get_scenario_metrics,
)


# ============================================================
# 1. 主导出函数
# ============================================================

def export_net_value_metric(
    metrics: List[str],
    yield_caliber: str = YIELD_CALIBER_CALCULATED,
    stats_mode: str = STATS_MODE_POINT,
    calculate_date_option: str = STATS_POINT_LATEST,
    trace_range: str = TRACE_EARLIEST,
    trace_param: Optional[int] = None,
    target_date: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    intersect_mode: str = PERIOD_OVERLAP_ANY,
    include_benchmark: bool = False,
    benchmark_parts: Optional[List[str]] = None,
    basic_info_fields: Optional[List[str]] = None,
    sub_ids: Optional[List[str]] = None,
    per_family_stat_date: bool = False,
    latest_nonnull: bool = True,
    db_connector=None,
    logger=None,
) -> Dict:
    """净值计算指标导出主函数（v1.0）

    Args:
        metrics: 选中的指标列表（如 ['month_annualized_compound_return', 'month_max_drawdown']）
        yield_caliber: 收益率口径（disclosed/calculated/custom）
        stats_mode: 统计方式（point/interval）
        calculate_date_option: 时点统计选项（exact/latest）
        trace_range: 追溯范围（earliest/year/period/custom）
        trace_param: 追溯参数（年份或年数）
        target_date: 统计日期
        start_date: 区间起始日期
        end_date: 区间结束日期
        intersect_mode: 投资周期区间交集方式（overlap_any/overlap_start/overlap_end）
        include_benchmark: 是否导出业绩比较基准
        benchmark_parts: 业绩比较基准部分（['lower', 'median', 'upper']）
        basic_info_fields: 基础信息字段
        sub_ids: 子产品ID列表，用于产品维度筛选（None 表示不筛选）
        db_connector: 数据库连接对象
        logger: 日志对象

    Returns:
        {
            'metrics': 选中的指标列表,
            'field_order': 字段顺序,
            'data': 导出数据,
            'sql_list': SQL 列表,
            'column_labels': 列名映射,
            'benchmark_exported': 是否导出基准,
        }
    """
    if target_date is None:
        target_date = datetime.now().strftime('%Y-%m-%d')
    if start_date is None:
        start_date = get_month_start(target_date)
    if end_date is None:
        end_date = get_month_end(target_date)

    if logger:
        logger.info(f'净值计算指标导出: 指标数={len(metrics)}, 口径={yield_caliber}')
        logger.info(f'  统计方式: {stats_mode}, 目标日期: {target_date}')

    # 1. 验证输入
    valid, errors = _validate_export_request(
        metrics=metrics,
        yield_caliber=yield_caliber,
        stats_mode=stats_mode,
        calculate_date_option=calculate_date_option,
        trace_range=trace_range,
        trace_param=trace_param,
        intersect_mode=intersect_mode,
        include_benchmark=include_benchmark,
        benchmark_parts=benchmark_parts,
    )
    if not valid:
        raise ValueError(f'导出请求验证失败: {errors}')

    # 2. 构建 SQL 列表
    sql_list = _build_sql_list(
        metrics=metrics,
        stats_mode=stats_mode,
        calculate_date_option=calculate_date_option,
        trace_range=trace_range,
        trace_param=trace_param,
        target_date=target_date,
        start_date=start_date,
        end_date=end_date,
        intersect_mode=intersect_mode,
        sub_ids=sub_ids,
        per_family_stat_date=per_family_stat_date,
        latest_nonnull=latest_nonnull,
    )

    # 3. 查询数据（实际生产时调用 db_connector）
    data_records = []
    if db_connector:
        for sql_info in sql_list:
            records = db_connector.execute(sql_info['sql'], sql_info.get('params', ()))
            data_records.extend(records)

    # 3.5 多数据源结果按子产品ID 聚合（v2.3.0：基础指标可能来自多张表）
    data_records = _aggregate_records_by_sub(data_records)

    # 4. 单位转换
    for record in data_records:
        for metric in metrics:
            if metric in record:
                record[metric] = convert_metric_to_pct(record[metric], metric)

    # 5. 构建展示顺序
    field_order = build_display_order(
        metrics=metrics,
        benchmark_parts=benchmark_parts if include_benchmark else None,
        basic_info_fields=basic_info_fields,
    )

    # 6. 添加业绩比较基准列（如果需要）
    if include_benchmark and benchmark_parts:
        for record in data_records:
            for metric in metrics:
                for part in benchmark_parts:
                    benchmark_value = record.get(f'benchmark_{part}')
                    metric_value = record.get(metric)
                    exceeded, deviation = get_benchmark_value(benchmark_value, metric_value)
                    record[f'是否超过业绩比较基准{part}'] = (
                        '是' if exceeded is True else '否' if exceeded is False else None
                    )
                    record[f'与业绩比较基准{part}的偏离度'] = deviation

    # 7. 列名映射
    column_labels = _build_column_labels(metrics, benchmark_parts)

    return {
        'metrics': metrics,
        'field_order': field_order,
        'data': data_records,
        'sql_list': sql_list,
        'column_labels': column_labels,
        'benchmark_exported': include_benchmark,
    }


def _validate_export_request(metrics, yield_caliber, stats_mode,
                              calculate_date_option, trace_range, trace_param,
                              intersect_mode, include_benchmark, benchmark_parts):
    """验证导出请求

    Returns:
        (是否合法, 错误信息列表)
    """
    errors = []

    # 1. 指标验证
    if not metrics:
        errors.append('指标列表不能为空')

    # 2. 收益率口径验证
    if yield_caliber not in (YIELD_CALIBER_DISCLOSED, YIELD_CALIBER_CALCULATED, YIELD_CALIBER_CUSTOM):
        errors.append(f'无效的收益率口径: {yield_caliber}')

    # 3. 统计方式验证
    if stats_mode not in (STATS_MODE_POINT, STATS_MODE_INTERVAL):
        errors.append(f'无效的统计方式: {stats_mode}')

    if stats_mode == STATS_MODE_POINT:
        if calculate_date_option not in (STATS_POINT_EXACT, STATS_POINT_LATEST):
            errors.append(f'无效的统计日期选项: {calculate_date_option}')
        if trace_range not in (TRACE_EARLIEST, TRACE_YEAR, TRACE_PERIOD, TRACE_CUSTOM):
            errors.append(f'无效的追溯范围: {trace_range}')
        if trace_range == TRACE_YEAR and trace_param is None:
            errors.append('追溯到指定年份：必须提供 trace_param')

    # 4. 投资周期区间交集方式
    if stats_mode == STATS_MODE_INTERVAL:
        if intersect_mode not in (PERIOD_OVERLAP_ANY, PERIOD_OVERLAP_START, PERIOD_OVERLAP_END):
            errors.append(f'无效的区间交集方式: {intersect_mode}')

    # 5. 业绩比较基准验证
    if include_benchmark:
        if not benchmark_parts:
            errors.append('导出业绩比较基准时必须指定部分')
        else:
            for part in benchmark_parts:
                if part not in BENCHMARK_PARTS:
                    errors.append(f'无效的业绩比较基准部分: {part}')

    return len(errors) == 0, errors


def _build_sql_list(metrics, stats_mode, calculate_date_option,
                     trace_range, trace_param, target_date,
                     start_date, end_date, intersect_mode,
                     sub_ids=None, per_family_stat_date=False,
                     latest_nonnull=True):
    """构建 SQL 列表

    v2.3.0（2026-09-16）：基础指标改由 net_value_metric_utils.build_metric_sql_list
      按「真实数据源」分组生成 SQL（按年分表 UNION ALL + 指标→表/列映射 +
      时点·最新按 sub_id 取最新一条）。原先"基础指标统一走收益率表"的实现
      既命中不存在的范围命名表（1064 错误），也无法取到最大回撤等非收益类指标。
    v2.7.0（2026-09-23）：新增 `per_family_stat_date`——透传给 build_metric_sql_list，
      按 SQL 分组保留各表统计日期列（`{anchor}_calculate_date`），供「指标计算」主题
      分族中文化（收益率统计日期 / 最大回撤统计日期）。默认 False，向后兼容。

    Args:
        sub_ids: 子产品ID列表，用于产品维度筛选（None 表示不筛选）
        per_family_stat_date: 是否按取数分组产出分族统计日期列

    Returns:
        SQL 信息列表
    """
    sql_list = []

    # 区分投资周期类指标和基础指标
    period_metrics = [m for m in metrics if 'open_period' in m]
    basic_metrics = [m for m in metrics if 'open_period' not in m]

    # 1. 基础指标 SQL（按真实数据源分组）
    if basic_metrics:
        sql_list.extend(build_metric_sql_list(
            metrics=basic_metrics,
            stats_mode=stats_mode,
            stats_date_option=calculate_date_option,
            trace_range=trace_range,
            trace_param=trace_param,
            target_date=target_date,
            start_date=start_date,
            end_date=end_date,
            sub_ids=sub_ids,
            per_family_stat_date=per_family_stat_date,
            latest_nonnull=latest_nonnull,
        ))

    # 2. 投资周期类指标 SQL
    for period_metric in period_metrics:
        table_name = period_metric  # 指标名就是表名
        if stats_mode == STATS_MODE_POINT:
            sql = build_period_metric_sql_point(target_date, table_name, sub_ids=sub_ids)
            sql_list.append({'sql': sql, 'type': 'period_point', 'table': table_name})
        else:
            sql = build_period_metric_sql_interval(
                start_date, end_date, intersect_mode, table_name, sub_ids=sub_ids
            )
            sql_list.append({'sql': sql, 'type': 'period_interval', 'table': table_name})

    return sql_list


def _aggregate_records_by_sub(records):
    """按子产品ID聚合多数据源记录（每个 sub 合并为一行）。

    v2.3.0（2026-09-16）：基础指标可能来自多张按年分表/补充表（每条 SQL 一组），
    同一 sub 会得到多行（各行只带自己那组指标列）。此处按 `子产品ID` 合并，
    非空取值优先保留；`calculate_date` 取各组中最大者。

    Args:
        records: 记录字典列表（含 '子产品ID'，可含 'calculate_date'）

    Returns:
        每个子产品一行的记录列表
    """
    if not records:
        return []
    order = []
    merged = {}
    for rec in records:
        key = rec.get('子产品ID')
        if key is None:
            key = rec.get('sub_id')
        if key is None:
            # 无产品键的记录（异常形态）原样保留在末尾
            order.append(('__raw__', len(order)))
            merged[order[-1]] = dict(rec)
            continue
        if key not in merged:
            merged[key] = {}
            order.append(key)
        target = merged[key]
        for col, val in rec.items():
            if val is None:
                continue
            if col == 'calculate_date':
                old = target.get(col)
                target[col] = val if old is None else max(str(old), str(val))
            elif target.get(col) is None:
                target[col] = val
    return [merged[k] for k in order]


def _build_column_labels(metrics, benchmark_parts=None):
    """构建列名映射"""
    labels = {}

    for metric in metrics:
        labels[metric] = get_metric_label(metric)

    if benchmark_parts:
        for part in benchmark_parts:
            part_name = {'lower': '下限', 'median': '中枢', 'upper': '上限'}[part]
            labels[f'benchmark_{part}'] = f'业绩比较基准{part_name}值'
            labels[f'是否超过业绩比较基准{part}'] = f'是否超过业绩比较基准{part_name}'
            labels[f'与业绩比较基准{part}的偏离度'] = f'与业绩比较基准{part_name}的偏离度'

    return labels


# ============================================================
# 2. 场景分类
# ============================================================

def get_scenario_from_metrics(metrics):
    """根据指标列表自动识别场景

    Args:
        metrics: 指标列表

    Returns:
        场景类型
    """
    categories = set()
    for metric in metrics:
        cat = get_metric_category(metric)
        if cat:
            categories.add(cat)

    # 投资周期类特殊
    if any('open_period' in m for m in metrics):
        return SCENARIO_PERIOD

    if len(categories) == 1:
        return categories.pop()
    return None


__version__ = '2.3.0'


# ============================================================
# 9. CLI 入口（v2.1.7 新增 — 与其他业务主题保持一致）
# ============================================================

def main(non_interactive: bool = False, logger=None):
    """主函数（CLI 入口）

    与其他业务主题保持一致的入口函数：
    - 非交互模式：使用默认配置，跳过用户确认
    - 交互模式：通过 auto_batch_confirm 自动处理确认项

    注意：本模块主要提供函数供其他业务脚本调用，
    main() 用于直接命令行运行时的入口占位。
    实际的数据导出主流程在 net_value_metric_utils.build_trace_range_filter() 中。

    Args:
        non_interactive: 是否非交互模式
        logger: 日志对象
    """
    if logger is None:
        try:
            from my_log import MyLogger
            logger = MyLogger(name=f'net_value_metric_{datetime.now().strftime("%Y%m%d_%H%M%S")}')
        except Exception:
            import logging
            logger = logging.getLogger('net_value_metric')
            if not logger.handlers:
                logging.basicConfig(level=logging.INFO)

    logger.info(f'净值计算指标导出模块 v{__version__}')
    logger.info('本模块主要提供函数供其他业务脚本调用')

    if not non_interactive:
        logger.info('提示：实际导出流程请使用 net_value_metric_utils.build_trace_range_filter()')
    return None


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='净值计算指标导出（CLI 占位）')
    parser.add_argument('--non-interactive', action='store_true',
                        help='非交互模式（使用默认配置）')
    args = parser.parse_args()
    main(non_interactive=args.non_interactive)
