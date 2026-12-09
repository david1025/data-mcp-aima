#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
net_value_metric_utils - 净值计算指标主题工具模块（v2.6.1）

版本: v2.6.1
创建日期: 2026-07-26
更新日期: 2026-09-23（v2.6.1：最大回撤时间类指标补规范中文列名——新增 `DRAWDOWN_TIME_DATE_METRICS`（`{窗口}_max_drawdown_start_date/_end_date/_fix_date` → 最大回撤开始/结束/修复日期），`get_metric_label` / `get_metric_stat_date_label` 接入；修复原英文列名外泄，支撑「指标计算」主题导出回撤发生/修复日期。历史：v2.5.1 / 2026-09-22 `build_display_order` 统计日期列改用中文名）

本模块提供净值计算指标主题的通用工具函数：
  1. 指标常量定义（指标名、单位、是否×100）
  2. 单位转换（风险类指标×100）
  3. 收益率口径选择
  4. 统计方式选择（基础/投资周期）
  5. 追溯范围选择
  6. 业绩比较基准联动导出
  7. 展示顺序拼接
  8. 投资周期类指标字段完整性校验

数据源（指标计算数据库_字典.md）：
  - 收益率（复利）：lh_dc_wealth_annualized_compound_return_{年份}（现金管理类默认）
  - 收益率（单利）：lh_dc_wealth_annualized_simple_return_{年份}（其他产品默认）
  - 固定费前收益率（复利）：lh_dc_wealth_bff_annualized_compound_return_{年份}
  - 固定费前收益率（单利）：lh_dc_wealth_bff_annualized_simple_return_{年份}
  - 风险指标：lh_dc_wealth_max_drawdown_{年份}（最大回撤）等
  - 插值净值：lh_dc_wealth_interpolate_value_{年份}
  - 本月以来补充表：lh_dc_wealth_this_month_supplement_{suffix}_{年份}
  - 近7日补充表：lh_dc_wealth_seven_day_supplement_{年份}
  - 投资周期：lh_dc_wealth_open_period_index（3 张合并表）

v2.2.0 收益率表选择规则：
  除非用户单独指定，现金管理类产品（investment_type=5）使用复利收益率表，
  其他产品使用单利收益率表。详见 resolve_yield_table_name() 和
  resolve_yield_table_type_for_products() 函数。
"""

import re
from typing import List, Dict, Optional, Set, Tuple, Any

# 倒序追溯通用模块（分年份表追溯方式专项 v1.0）
# v2.1.7 修复：删除未使用的导入
# - build_years_desc, query_year_table_reverse: 本模块用 build_trace_range_filter 直接生成 SQL，不通过 Python 循环
# - get_table_name_for_year, is_year_table_theme: 净值指标数据库的表结构特殊（69 张表，每张表结构不同），不适合统一处理
# - get_month_start, get_month_end, get_year_start, derive_default_dates: 未使用
from year_table_lookback import (
    YEAR_LOOKBACK_EARLIEST,
    YEAR_LOOKBACK_YEAR,
    YEAR_LOOKBACK_PERIOD,
    YEAR_LOOKBACK_CUSTOM,
    get_target_year,
)

# 追溯方式常量与通用模块保持完全一致
TRACE_EARLIEST = YEAR_LOOKBACK_EARLIEST          # 'earliest'
TRACE_YEAR = YEAR_LOOKBACK_YEAR                  # 'year'
TRACE_PERIOD = YEAR_LOOKBACK_PERIOD              # 'period'
TRACE_CUSTOM = YEAR_LOOKBACK_CUSTOM              # 'custom'


# ============================================================
# 时间窗口常量（基于数据库字段命名规范）
# ============================================================

# 时间窗口与数据库字段前缀映射
# v2.3.0 修订：列名规范为"近半年"/"本年以来"（与用户需求表述一致）
TIME_WINDOW_PREFIX = {
    'seven_day': '近7日',
    'month': '近1月',
    'quarter': '近3月',
    'half': '近半年',
    'one_year': '近1年',
    'two_year': '近2年',
    'three_year': '近3年',
    'this_month': '本月以来',
    'this_quarter': '本季以来',
    'this_year': '本年以来',
    'establishment': '成立以来',
}

TIME_WINDOWS = list(TIME_WINDOW_PREFIX.keys())


# ============================================================
# 指标分类常量
# ============================================================

SCENARIO_BASIC_NAV = 'basic_nav'                # 基础净值类
SCENARIO_YIELD = 'yield'                        # 收益率类
SCENARIO_RISK = 'risk'                          # 风险类
SCENARIO_RISK_ADJUST = 'risk_adjust'            # 风险调整收益类
SCENARIO_TRACK = 'track'                        # 跟踪与误差类
SCENARIO_PERIOD = 'period'                      # 投资周期类


# ============================================================
# 收益率口径常量
# ============================================================

YIELD_CALIBER_DISCLOSED = 'disclosed'           # 披露收益率
YIELD_CALIBER_CALCULATED = 'calculated'         # 计算收益率
YIELD_CALIBER_CUSTOM = 'custom'                 # 用户自行输入


# ============================================================
# 统计方式常量
# ============================================================

STATS_MODE_POINT = 'point'                      # 时点统计
STATS_MODE_INTERVAL = 'interval'                # 区间统计

STATS_POINT_EXACT = 'exact'                     # 统计日期当天
STATS_POINT_LATEST = 'latest'                   # 统计日期及之前最新一条

# TRACE_EARLIEST/YEAR/PERIOD/CUSTOM 已从 year_table_lookback 导入（v2.1.7）

PERIOD_OVERLAP_ANY = 'overlap_any'              # 任何重叠
PERIOD_OVERLAP_START = 'overlap_start'          # 周期开始落在区间内
PERIOD_OVERLAP_END = 'overlap_end'              # 周期结束落在区间内


# ============================================================
# 业绩比较基准常量
# ============================================================

BENCHMARK_LOWER = 'lower'                        # 下限
BENCHMARK_MEDIAN = 'median'                      # 中枢
BENCHMARK_UPPER = 'upper'                        # 上限
BENCHMARK_CUSTOM = 'custom'                      # 用户自行输入

BENCHMARK_PARTS = [BENCHMARK_LOWER, BENCHMARK_MEDIAN, BENCHMARK_UPPER]


# ============================================================
# 基础指标常量定义
# ============================================================
# 基础指标名：数据库字段名去掉时间窗口前缀后剩余的部分
# 例如：month_max_drawdown -> 基础指标 max_drawdown

# 基础净值类（不需要×100）
BASIC_NAV_METRICS = {
    'interpolate_accumulated_net_value': '插值累计净值',
}

# 收益率类（已×100）
# v2.3.0 修订：列名规范为"年化收益率"（不再细分"复利/单利"——下层通过表选择区分）
YIELD_METRICS = {
    'annualized_compound_return': '年化收益率',
    'annualized_simple_return': '年化收益率',
    'accumulated_return': '累计收益率',
    'before_fixed_fee_annualized_compound_return': '固定费前年化收益率',
    'before_fixed_fee_annualized_simple_return': '固定费前年化收益率',
    'before_fixed_fee_accumulated_return': '固定费前累计收益率',
}

# 风险类（value='RATIO_NEED_X100' 表示需要×100）
RISK_METRICS = {
    'max_drawdown': ('最大回撤', 'RATIO_NEED_X100'),
    'volatility_seven_day_basis': ('波动率', 'RATIO_NEED_X100'),
    'downward_volatility_seven_day_basis': ('下行波动率', 'RATIO_NEED_X100'),
    'kurtosis': ('峰度', 'RATIO'),
    'skewness': ('偏度', 'RATIO'),
}

# 风险调整收益类
RISK_ADJUST_METRICS = {
    'sharpe': ('夏普比率', 'RATIO'),
    'calmar': ('卡玛比率', 'RATIO'),
    'sortino': ('索提诺比率', 'RATIO'),
    'jensen_seven_day_basis': ('Jensen', 'RATIO_NEED_X100'),
    'beta_seven_day_basis': ('Beta', 'RATIO'),
}

# 跟踪与误差类
TRACK_METRICS = {
    'tracking_error_seven_day_basis': ('跟踪误差', 'RATIO_NEED_X100'),
    'information_ratio_seven_day_basis': ('信息比率', 'RATIO'),
}

# 投资周期类指标（基于指标计算数据库_字典.md）
# 实际是 3 张主表（合并表）：
PERIOD_METRICS = {
    'lh_dc_wealth_open_period_index': {
        'name': '投资周期收益与风险指标',
        'metrics': [
            'period_accumulated_return',
            'period_annualized_simple_return',
            'period_annualized_compound_return',
            'period_max_drawdown',
            'period_volatility_seven_day_basis',
            'period_downward_volatility_seven_day_basis',
            'period_sharpe_seven_day_basis',
            'period_calmar_seven_day_basis',
            'period_sortino_seven_day_basis',
        ],
    },
    'lh_dc_wealth_open_period_before_fixed_fee_return': {
        'name': '投资周期固定费前收益指标',
        'metrics': [
            'period_bffacc_return',
            'period_bffann_simple_return',
            'period_bffann_compound_return',
        ],
    },
    'lh_dc_wealth_open_period_information_ratio': {
        'name': '投资周期信息比率指标',
        'metrics': [
            'period_beta_seven_day_basis',
            'period_alpha_seven_day_basis',
            'period_tracking_error_seven_day_basis',
            'period_info_ratio_seven_day_basis',
        ],
    },
    'lh_dc_wealth_open_period_index2': {
        'name': '投资周期指标计算表2',
        'metrics': [],
    },
}

# 投资周期类指标的通用必需字段
PERIOD_REQUIRED_FIELDS = ['period_start_date', 'period_end_date']

# 所有指标汇总（基础指标名）
ALL_METRICS = {
    **BASIC_NAV_METRICS,
    **YIELD_METRICS,
    **{k: v[0] for k, v in RISK_METRICS.items()},
    **{k: v[0] for k, v in RISK_ADJUST_METRICS.items()},
    **{k: v[0] for k, v in TRACK_METRICS.items()},
}

# 需要×100 的指标集合（基于数据库字段特性）
METRICS_NEED_X100 = {
    metric
    for metric, (_, category) in {
        **RISK_METRICS,
        **RISK_ADJUST_METRICS,
        **TRACK_METRICS,
    }.items()
    if category == 'RATIO_NEED_X100'
}

# 列名需带"（%）"后缀的指标集合（v2.5.0 新增）
# 口径：收益率类（库值已×100）+ 需要×100 的指标（RATIO_NEED_X100），
# 即"数据为百分比口径"的指标列名必须带"（%）"；夏普/卡玛/索提诺/Beta/信息比率/峰度/偏度等比率指标不带。
METRICS_WITH_PERCENT_SUFFIX = set(YIELD_METRICS.keys()) | METRICS_NEED_X100


# ============================================================
# 近7日 / 本月以来补充表（v2.3.1 新增）
# ============================================================
# 依据《指标计算数据库_字典.md》逐表 DESCRIBE 实证：
#   - 近7日波动率/下行波动率/夏普/索提诺/卡玛 必须从 lh_dc_wealth_seven_day_supplement_{年份} 取数
#   - 本月以来风险/风险调整收益/收益率 必须从 lh_dc_wealth_this_month_supplement_*_{年份} 取数
#   - 补充表字段名与主表不一致（如 seven_day_down_vol vs downward_volatility_seven_day_basis），
#     需通过 SUPPLEMENT_FIELD_BASE_MAP 映射为标准基础指标名后复用单位转换与列名生成

SEVEN_DAY_SUPPLEMENT_TABLE = 'lh_dc_wealth_seven_day_supplement_{year}'

SEVEN_DAY_SUPPLEMENT_METRICS = {
    'seven_day_volatility': ('波动率', 'RATIO_NEED_X100'),
    'seven_day_down_vol': ('下行波动率', 'RATIO_NEED_X100'),
    'seven_day_sharpe': ('夏普比率', 'RATIO'),
    'seven_day_sortino': ('索提诺比率', 'RATIO'),
    'seven_day_calmar': ('卡玛比率', 'RATIO'),
}

THIS_MONTH_SUPPLEMENT_TABLE = 'lh_dc_wealth_this_month_supplement_{suffix}_{year}'

THIS_MONTH_SUPPLEMENT_METRICS = {
    # lh_dc_wealth_this_month_supplement_return_{年份}：本月以来收益率
    'return': {
        'this_month_accumulated_return': ('累计收益率', 'RATIO'),
        'this_month_ann_simple_return': ('年化收益率', 'RATIO'),
        'this_month_ann_compound_return': ('年化收益率', 'RATIO'),
    },
    # lh_dc_wealth_this_month_supplement_before_fixed_fee_return_{年份}：本月以来固定费前收益率
    'before_fixed_fee_return': {
        'this_month_bffacc_return': ('固定费前累计收益率', 'RATIO'),
        'this_month_bffann_simple_return': ('固定费前年化收益率', 'RATIO'),
        'this_month_bffann_compound_return': ('固定费前年化收益率', 'RATIO'),
    },
    # lh_dc_wealth_this_month_supplement_risk_{年份}：本月以来风险类
    'risk': {
        'this_month_max_drawdown': ('最大回撤', 'RATIO_NEED_X100'),
        'this_month_volatility': ('波动率', 'RATIO_NEED_X100'),
        'this_month_down_vol': ('下行波动率', 'RATIO_NEED_X100'),
    },
    # lh_dc_wealth_this_month_supplement_risk_adjust_return_{年份}：本月以来风险调整收益
    'risk_adjust_return': {
        'this_month_sharpe': ('夏普比率', 'RATIO'),
        'this_month_sortino': ('索提诺比率', 'RATIO'),
        'this_month_calmar': ('卡玛比率', 'RATIO'),
    },
}

# 补充表字段 → 标准基础指标名映射（v2.3.1 新增）
SUPPLEMENT_FIELD_BASE_MAP = {
    'seven_day_volatility': 'volatility_seven_day_basis',
    'seven_day_down_vol': 'downward_volatility_seven_day_basis',
    'seven_day_sharpe': 'sharpe',
    'seven_day_sortino': 'sortino',
    'seven_day_calmar': 'calmar',
    'this_month_max_drawdown': 'max_drawdown',
    'this_month_volatility': 'volatility_seven_day_basis',
    'this_month_down_vol': 'downward_volatility_seven_day_basis',
    'this_month_ann_simple_return': 'annualized_simple_return',
    'this_month_ann_compound_return': 'annualized_compound_return',
    'this_month_accumulated_return': 'accumulated_return',
    'this_month_bffacc_return': 'before_fixed_fee_accumulated_return',
    'this_month_bffann_simple_return': 'before_fixed_fee_annualized_simple_return',
    'this_month_bffann_compound_return': 'before_fixed_fee_annualized_compound_return',
    'this_month_sharpe': 'sharpe',
    'this_month_sortino': 'sortino',
    'this_month_calmar': 'calmar',
}

# 主表短字段名 → 标准基础指标名映射（v2.3.1 新增）
# 实际数据库字段省略表后缀（如波动率表 lh_dc_wealth_volatility_seven_day_basis 的字段为
# `month_volatility` 而非 `month_volatility_seven_day_basis`），需映射后才能复用单位转换与列名生成。
DB_SHORT_FIELD_BASE_MAP = {
    'volatility': 'volatility_seven_day_basis',
    'down_vol': 'downward_volatility_seven_day_basis',
    'downward_volatility': 'downward_volatility_seven_day_basis',
    'sharpe': 'sharpe',
    'jensen': 'jensen_seven_day_basis',
    'beta': 'beta_seven_day_basis',
    'tracking_error': 'tracking_error_seven_day_basis',
    'information_ratio': 'information_ratio_seven_day_basis',
}


def map_base_metric(metric):
    """将数据库字段名（带或不带时间窗口）映射为标准基础指标名（v2.3.1 新增）

    处理两类命名不一致：
      1. 补充表字段名与主表不一致（SUPPLEMENT_FIELD_BASE_MAP），
         如 'seven_day_down_vol' → 'downward_volatility_seven_day_basis'
      2. 主表实际字段名省略表后缀（DB_SHORT_FIELD_BASE_MAP），
         如 'month_volatility' → 'volatility_seven_day_basis'

    Args:
        metric: 数据库字段名（如 'month_volatility'、'seven_day_volatility'、'month_max_drawdown'）

    Returns:
        标准基础指标名（如 'volatility_seven_day_basis'、'max_drawdown'）
    """
    if metric in SUPPLEMENT_FIELD_BASE_MAP:
        return SUPPLEMENT_FIELD_BASE_MAP[metric]
    base = extract_base_metric(metric)
    return DB_SHORT_FIELD_BASE_MAP.get(base, base)


# ============================================================
# 1. 场景识别
# ============================================================

def extract_base_metric(metric):
    """从带时间窗口的指标名提取基础指标名

    Args:
        metric: 指标名（如 'month_max_drawdown'）

    Returns:
        基础指标名（如 'max_drawdown'）
    """
    for window in TIME_WINDOWS:
        prefix = f'{window}_'
        if metric.startswith(prefix):
            return metric[len(prefix):]
    return metric


def extract_time_window(metric):
    """从带时间窗口的指标名提取时间窗口

    Args:
        metric: 指标名（如 'month_max_drawdown'）

    Returns:
        时间窗口（如 'month'）或 None
    """
    for window in TIME_WINDOWS:
        prefix = f'{window}_'
        if metric.startswith(prefix):
            return window
    return None


def get_metric_category(metric):
    """根据指标名获取分类

    Args:
        metric: 指标名

    Returns:
        场景类型
    """
    base_metric = extract_base_metric(metric)

    if base_metric in BASIC_NAV_METRICS:
        return SCENARIO_BASIC_NAV
    if base_metric in YIELD_METRICS:
        return SCENARIO_YIELD
    if base_metric in RISK_METRICS:
        return SCENARIO_RISK
    if base_metric in RISK_ADJUST_METRICS:
        return SCENARIO_RISK_ADJUST
    if base_metric in TRACK_METRICS:
        return SCENARIO_TRACK
    return None


# ============================================================
# 2. 单位转换
# ============================================================

def convert_metric_to_pct(value, metric_name):
    """指标单位转换

    Args:
        value: 数据库存储值
        metric_name: 指标名（带或不带时间窗口，支持主表短字段名与补充表字段名）

    Returns:
        转换后的值（已 ×100 的百分比）

    规则：
        - 收益率类（已×100）→ 不再×100
        - 风险类需要×100 指标（最大回撤、波动率、下行波动率、Jensen、跟踪误差）→ ×100
        - 其他指标（夏普、卡玛、索提诺、Beta、信息比率、峰度、偏度）→ 不×100
        - 基础净值类 → 不×100

    v2.3.1 修订：通过 map_base_metric() 归一化字段名（如 'month_volatility' → 'volatility_seven_day_basis'、
    'seven_day_volatility' → 'volatility_seven_day_basis'），确保实际数据库字段名也能正确识别是否×100。
    """
    if value is None:
        return None

    base_metric = map_base_metric(metric_name)

    if base_metric in METRICS_NEED_X100:
        try:
            return round(float(value) * 100, 4)
        except (ValueError, TypeError):
            return value
    return value


def get_metric_label(metric_name, with_window=True):
    """获取指标的中文列名（含单位标识）

    v2.5.0 修订：数据为百分比口径的指标列名带"（%）"后缀——
      收益率类（库值已×100，如"month_annualized_simple_return"）对应列名为"近1个月年化收益率（%）"；
      需×100 的风险类（最大回撤/波动率/下行波动率/Jensen/跟踪误差）同样带"（%）"；
      夏普/卡玛/索提诺/Beta/信息比率/峰度/偏度等比率指标不带"（%）"。

    v2.3.1 修订：通过 map_base_metric() 归一化字段名，支持主表短字段名（如 'month_volatility'）
    与补充表字段名（如 'seven_day_volatility'）直接生成标准中文列名。

    Args:
        metric_name: 指标名（带或不带时间窗口）
        with_window: 是否包含时间窗口

    Returns:
        中文列名（v2.5.0：百分比口径指标带"（%）"后缀，如"近1个月年化收益率（%）"）
    """
    base_metric = map_base_metric(metric_name)
    time_window = extract_time_window(metric_name) if with_window else None

    label = None
    if base_metric in BASIC_NAV_METRICS:
        label = BASIC_NAV_METRICS[base_metric]
    elif base_metric in YIELD_METRICS:
        # 收益率库值已 ×100，列名带"（%）"（v2.5.0）
        label = YIELD_METRICS[base_metric]
    elif base_metric in RISK_METRICS:
        cn_name, _ = RISK_METRICS[base_metric]
        label = cn_name
    elif base_metric in RISK_ADJUST_METRICS:
        cn_name, _ = RISK_ADJUST_METRICS[base_metric]
        label = cn_name
    elif base_metric in TRACK_METRICS:
        cn_name, _ = TRACK_METRICS[base_metric]
        label = cn_name
    elif base_metric in DRAWDOWN_TIME_DATE_METRICS:
        # v2.6.1：最大回撤时间类（开始/结束/修复日期）规范中文列名
        label = DRAWDOWN_TIME_DATE_METRICS[base_metric]
    else:
        label = base_metric

    # v2.5.0：数据为百分比口径（收益率库值已×100、风险类×100）的指标列名带"（%）"后缀；
    # 夏普/卡玛/索提诺/Beta/信息比率/峰度/偏度 等比率指标不加。
    if base_metric in METRICS_WITH_PERCENT_SUFFIX:
        label = f'{label}（%）'

    if time_window:
        cn_window = TIME_WINDOW_PREFIX.get(time_window, time_window)
        return f'{cn_window}{label}'
    return label


def get_metric_stat_date_label(metric_name):
    """获取指标块统计日期的中文列名（v2.3.0 新增）

    例如：
      - 'month_annualized_simple_return' → '收益率统计日期'
      - 'month_max_drawdown'              → '最大回撤统计日期'
      - 'month_volatility'                → '波动率统计日期'
      - 'month_downward_volatility'       → '下行波动率统计日期'
      - 'month_sharpe'                    → '夏普比率统计日期'

    Args:
        metric_name: 指标名（带或不带时间窗口均可）

    Returns:
        统计日期列名（如 '收益率统计日期'）
    """
    # 收益率类指标块用'收益率'简称（不叫'年化收益率'），与其他指标块命名风格一致
    # v2.5.0：get_metric_label 对百分比口径指标带"（%）"，统计日期列名必须剥离（§13.2：统计日期列不带"（%）"）
    base_metric = extract_base_metric(metric_name)
    if base_metric in YIELD_METRICS:
        block_name = '收益率'
    elif base_metric in DRAWDOWN_TIME_DATE_METRICS:
        # v2.6.1：回撤三日期与最大回撤值同属「最大回撤」指标块（共用同一统计日期列）
        block_name = '最大回撤'
    else:
        block_name = get_metric_label(base_metric, with_window=False)
        if block_name.endswith('（%）'):
            block_name = block_name[:-3]
    return f'{block_name}统计日期'


def map_supplement_field(field):
    """将补充表字段映射为标准基础指标名（v2.3.1 新增）

    补充表字段名与主表不一致（如 'seven_day_down_vol' / 'this_month_down_vol'），
    映射为标准基础指标名（如 'downward_volatility_seven_day_basis'）后，
    即可复用 convert_metric_to_pct() / get_metric_label()。

    v2.3.1 修订：等价于 map_base_metric()（补充表字段优先经 SUPPLEMENT_FIELD_BASE_MAP 映射，
    其余走主表短字段名映射），此处保留为兼容入口。

    Args:
        field: 补充表字段名（如 'seven_day_volatility'）

    Returns:
        标准基础指标名（映射失败时回退为 extract_base_metric 结果）
    """
    return map_base_metric(field)


def convert_supplement_metric_to_pct(value, field):
    """补充表指标单位转换（v2.3.1 新增）

    通过 SUPPLEMENT_FIELD_BASE_MAP 映射后调用 convert_metric_to_pct()，
    确保近7日/本月以来补充表指标与主表指标的单位转换口径一致。

    Args:
        value: 数据库存储值
        field: 补充表字段名（如 'seven_day_volatility'、'this_month_max_drawdown'）

    Returns:
        转换后的值（需要×100 的指标已 ×100）
    """
    return convert_metric_to_pct(value, map_supplement_field(field))


def get_supplement_metric_label(field, window_cn=None):
    """补充表指标中文列名（v2.3.1 新增）

    通过 SUPPLEMENT_FIELD_BASE_MAP 映射后调用 get_metric_label()，
    列名遵循 §13 字段命名规范（v2.5.0：百分比口径指标带"（%）"后缀）。

    Args:
        field: 补充表字段名（如 'seven_day_volatility'）
        window_cn: 时间窗口中文前缀（如 '近7日'、'本月以来'），None 时不加前缀

    Returns:
        中文列名（如 '近7日波动率（%）'）
    """
    label = get_metric_label(map_supplement_field(field), with_window=False)
    return f'{window_cn}{label}' if window_cn else label


# ============================================================
# 3. SQL 构建
# ============================================================

# 基础信息表名（子产品基本信息表，提供 product_id/product_code/sale_code 等产品维度字段）
SUB_PRODUCT_TABLE = 'lh_dc_wealth_sub_product'

# ============================================================
# 收益率表选择常量（v2.2.0 新增）
# ============================================================
# 规则：除非用户单独指定，现金管理类产品使用复利收益率表，其他产品使用单利收益率表
# 依据：现金管理类产品（investment_type=5）按业务惯例使用复利收益率；
#       其他产品（固定收益类/权益类/混合类/商品及金融衍生品类）使用单利收益率

# 收益率表类型
YIELD_TABLE_COMPOUND = 'compound'  # 复利收益率表（现金管理类默认）
YIELD_TABLE_SIMPLE = 'simple'      # 单利收益率表（其他产品默认）
YIELD_TABLE_AUTO = 'auto'          # 自动选择（根据产品类型）

# 收益率表名前缀模板（{year} 替换为年份，如 2026）
# v2.5.0 修复（库结构漂移，2026-09-16）：
#   指标计算库为**按年分表**（lh_dc_wealth_*_2019 ~ lh_dc_wealth_*_2027），
#   原模板 'lh_dc_wealth_..._2019-{year}' 生成的范围命名表在库中并不存在
#   （2026-09-16 实测 SHOW TABLES 确认），导致生成的 SQL 命中 `..._2019-2026`
#   触发 1064 语法错误，指标计算主题无法取数。
YIELD_TABLE_PREFIX = {
    YIELD_TABLE_COMPOUND: 'lh_dc_wealth_annualized_compound_return_{year}',
    YIELD_TABLE_SIMPLE: 'lh_dc_wealth_annualized_simple_return_{year}',
}

# 固定费前收益率表名前缀模板
BFF_YIELD_TABLE_PREFIX = {
    YIELD_TABLE_COMPOUND: 'lh_dc_wealth_bff_annualized_compound_return_{year}',
    YIELD_TABLE_SIMPLE: 'lh_dc_wealth_bff_annualized_simple_return_{year}',
}

# 现金管理类投资性质代码（与 cash_mgmt_utils.CASH_MGMT_INVESTMENT_TYPE 保持一致）
_CASH_MGMT_INVESTMENT_TYPE = 5


# ============================================================
# 指标 → 数据源映射（按年分表 + 本月以来/近7日补充表）
# ============================================================
# v2.5.0 新增（2026-09-16）：把「代码指标键」映射到真实库表与真实列名。
#   依据 2026-09-16 对指标计算库 information_schema 的实测：
#     1. 库表为按年分表（_2019 ~ _2027），不存在范围命名表；
#     2. 列名带时间窗口前缀（如 `month_sharpe`、`this_year_max_drawdown`）；
#     3. 部分指标的库表列名与代码基础指标名不一致，需显式映射：
#        jensen→alpha、information_ratio→info_ratio、volatility（表名含
#        seven_day_basis 后缀但列名为 `{窗口}_volatility`）等；
#     4. 本月以来/近7日窗口不在主表，须落补充表（见 § 近7日/本月以来补充表）。

METRIC_TABLE_YEAR_MIN = 2019
METRIC_TABLE_YEAR_MAX = 2027

# ============================================================
# 最大回撤时间表（v2.6.0 新增，2026-09-22）
# ------------------------------------------------------------
# 最大回撤发生时间（开始/结束/修复日期）不入最大回撤主表，而落"最大回撤时间表"：
#   - 统计周期口径：lh_dc_wealth_max_drawdown_time_{年份}（sub_id + calculate_date，
#     每个时间窗口一组 {窗口}_max_drawdown_start_date / _end_date / _fix_date）；
#   - 投资周期口径：lh_dc_wealth_open_period_max_drawdown（sub_id + period_start_date +
#     period_end_date，表内单组 period_max_drawdown_start_date / _end_date / _fix_date）。
# 由「开始/结束/修复」三日期派生的"回撤持续时间（天）""回撤修复时间（天）"属衍生字段，
# 不落库，统一由 scripts/max_drawdown_time_utils.py 计算（双口径 + 纯函数 + 取数）。
MAX_DRAWDOWN_TIME_TABLE_TEMPLATE = 'lh_dc_wealth_max_drawdown_time_{year}'
PERIOD_MAX_DRAWDOWN_TIME_TABLE = 'lh_dc_wealth_open_period_max_drawdown'
DRAWDOWN_TIME_DATE_SUFFIXES = {
    'start': 'max_drawdown_start_date',
    'end': 'max_drawdown_end_date',
    'fix': 'max_drawdown_fix_date',
}

# 最大回撤时间类指标 → 规范中文列名（v2.6.1 新增，2026-09-23）
#   - 数据源：最大回撤时间表 lh_dc_wealth_max_drawdown_time_{年份}（统计周期口径）
#   - 基础指标名 = 窗口前缀去掉后的 `max_drawdown_start_date/_end_date/_fix_date`
#   - 列名示例：this_year_max_drawdown_start_date → 本年以来最大回撤开始日期
#   此前 `get_metric_label` 无对应映射，导致英文列名外泄（违反字段命名规范）。
DRAWDOWN_TIME_DATE_METRICS = {
    'max_drawdown_start_date': '最大回撤开始日期',
    'max_drawdown_end_date': '最大回撤结束日期',
    'max_drawdown_fix_date': '最大回撤修复日期',
}

# 主表（按年分表）：代码基础指标 -> (表名模板, 数据库列名基)
MAIN_METRIC_TABLE = {
    'annualized_simple_return': (
        'lh_dc_wealth_annualized_simple_return_{year}', 'annualized_simple_return'),
    'annualized_compound_return': (
        'lh_dc_wealth_annualized_compound_return_{year}', 'annualized_compound_return'),
    'accumulated_return': (
        'lh_dc_wealth_accumulated_return_{year}', 'accumulated_return'),
    'before_fixed_fee_annualized_simple_return': (
        'lh_dc_wealth_bff_annualized_simple_return_{year}', 'bffann_simple_return'),
    'before_fixed_fee_annualized_compound_return': (
        'lh_dc_wealth_bff_annualized_compound_return_{year}', 'bffann_compound_return'),
    'before_fixed_fee_accumulated_return': (
        'lh_dc_wealth_bff_accumulated_return_{year}', 'bffacc_return'),
    'interpolate_accumulated_net_value': (
        'lh_dc_wealth_interpolate_value_{year}', 'interpolate_accumulated_net_value'),
    'max_drawdown': ('lh_dc_wealth_max_drawdown_{year}', 'max_drawdown'),
    # 最大回撤发生时间（v2.6.0 新增）：落"最大回撤时间表"，按 {窗口}+基 解析真实列名，
    # 如 month → lh_dc_wealth_max_drawdown_time_{year}.month_max_drawdown_start_date
    'max_drawdown_start_date': (
        MAX_DRAWDOWN_TIME_TABLE_TEMPLATE, 'max_drawdown_start_date'),
    'max_drawdown_end_date': (
        MAX_DRAWDOWN_TIME_TABLE_TEMPLATE, 'max_drawdown_end_date'),
    'max_drawdown_fix_date': (
        MAX_DRAWDOWN_TIME_TABLE_TEMPLATE, 'max_drawdown_fix_date'),
    'volatility_seven_day_basis': (
        'lh_dc_wealth_volatility_seven_day_basis_{year}', 'volatility'),
    'downward_volatility_seven_day_basis': (
        'lh_dc_wealth_downward_volatility_seven_day_basis_{year}', 'downward_volatility'),
    'kurtosis': ('lh_dc_wealth_kurtosis1_{year}', 'kurtosis'),
    'skewness': ('lh_dc_wealth_skewness1_{year}', 'skewness'),
    'sharpe': ('lh_dc_wealth_sharpe_seven_day_basis_{year}', 'sharpe'),
    'calmar': ('lh_dc_wealth_calmar1_{year}', 'calmar'),
    'sortino': ('lh_dc_wealth_sortino_seven_day_basis_{year}', 'sortino'),
    'jensen_seven_day_basis': ('lh_dc_wealth_jensen_seven_day_basis1_{year}', 'alpha'),
    'beta_seven_day_basis': ('lh_dc_wealth_beta_seven_day_basis1_{year}', 'beta'),
    'tracking_error_seven_day_basis': (
        'lh_dc_wealth_tracking_error_seven_day_basis1_{year}', 'tracking_error'),
    'information_ratio_seven_day_basis': (
        'lh_dc_wealth_information_ratio_seven_day_basis1_{year}', 'info_ratio'),
}


def _build_supplement_metric_table():
    """构造补充表指标映射：代码指标键 -> (表名模板, 数据库列名, suffix)。

    代码指标键 = '{时间窗口}_{标准基础指标名}'，与 ALL_METRICS 命名口径一致，
    如 'this_month_max_drawdown'、'seven_day_volatility_seven_day_basis'。
    """
    mapping = {}
    for suffix, fields in THIS_MONTH_SUPPLEMENT_METRICS.items():
        for field in fields:
            base = SUPPLEMENT_FIELD_BASE_MAP.get(field)
            if base:
                mapping[f'this_month_{base}'] = (THIS_MONTH_SUPPLEMENT_TABLE, field, suffix)
    for field in SEVEN_DAY_SUPPLEMENT_METRICS:
        base = SUPPLEMENT_FIELD_BASE_MAP.get(field)
        if base:
            mapping[f'seven_day_{base}'] = (SEVEN_DAY_SUPPLEMENT_TABLE, field, None)
    return mapping


SUPPLEMENT_METRIC_TABLE = _build_supplement_metric_table()


def resolve_metric_table_template(metric):
    """解析指标的数据源：(表名模板, 数据库列名, suffix)。

    Args:
        metric: 代码指标键（可带时间窗口），如 'month_max_drawdown'、
            'this_month_max_drawdown'、'interpolate_accumulated_net_value'

    Returns:
        (table_template, column, suffix)：
          - table_template 含 {year}（补充表还含 {suffix}）
          - suffix 为 None 表示主表

    Raises:
        ValueError: 指标未登记，或该指标不支持所带时间窗口。
    """
    if metric in SUPPLEMENT_METRIC_TABLE:
        template, column, suffix = SUPPLEMENT_METRIC_TABLE[metric]
        return template, column, suffix

    base = extract_base_metric(metric)
    window = extract_time_window(metric)
    spec = MAIN_METRIC_TABLE.get(base)
    if spec is None:
        raise ValueError(
            f'未登记的指标: {metric!r}（基础指标 {base!r} 无按年分表映射，'
            f'可用基础指标见 MAIN_METRIC_TABLE）')
    template, col_base = spec
    if window is None:
        if base in BASIC_NAV_METRICS:
            return template, col_base, None
        raise ValueError(f'指标 {metric!r} 缺少时间窗口前缀，无法定位列名')
    return template, f'{window}_{col_base}', None


def resolve_metric_table_name(metric, year):
    """返回指标在指定年份的真实表名与列名。

    Returns:
        (table_name, column)
    """
    template, column, suffix = resolve_metric_table_template(metric)
    if suffix is not None:
        return template.format(suffix=suffix, year=year), column
    return template.format(year=year), column


def resolve_metric_years(stats_mode=STATS_MODE_POINT,
                         trace_range=TRACE_EARLIEST,
                         target_date=None,
                         trace_param=None,
                         start_date=None,
                         end_date=None,
                         stats_date_option=STATS_POINT_LATEST):
    """解析需要查询的年份列表（升序，已按库年份边界裁剪）。

    规则：
      - 区间统计：start_date 年 ~ end_date 年
      - 时点·仅当天（exact）：target_date 年
      - 时点·最新（latest）：
          追溯到最早/自定义 → 2019 ~ target_date 年
          追溯到指定年份    → trace_param ~ target_date 年
          追溯到指定期限    → (target_date 年 - N + 1) ~ target_date 年
    """
    def _year_of(value, label):
        try:
            return int(str(value)[:4])
        except (TypeError, ValueError):
            raise ValueError(f'{label} 不是有效日期: {value!r}')

    if stats_mode == STATS_MODE_INTERVAL:
        lo = _year_of(start_date, 'start_date')
        hi = _year_of(end_date, 'end_date')
    else:
        target_year = _year_of(target_date, 'target_date')
        if stats_date_option == STATS_POINT_EXACT:
            lo = hi = target_year
        else:
            hi = target_year
            if trace_range == TRACE_YEAR:
                if not trace_param:
                    raise ValueError('追溯到指定年份：必须提供 trace_param')
                if str(target_date) < f'{int(trace_param)}-01-01':
                    raise ValueError(f'统计日期 {target_date} 早于 {trace_param} 年 1 月 1 日')
                lo = int(trace_param)
            elif trace_range == TRACE_PERIOD:
                if not trace_param:
                    raise ValueError('追溯到指定期间：必须提供 trace_param（年数）')
                lo = target_year - int(trace_param) + 1
            elif trace_range in (TRACE_EARLIEST, TRACE_CUSTOM):
                lo = METRIC_TABLE_YEAR_MIN
            else:
                raise ValueError(f'不支持的追溯方式: {trace_range}')

    lo = max(lo, METRIC_TABLE_YEAR_MIN)
    hi = min(hi, METRIC_TABLE_YEAR_MAX)
    if hi < lo:
        raise ValueError(f'年份区间无有效年份：{lo} ~ {hi}')
    return list(range(lo, hi + 1))


def _nonnull_expr(col_expr):
    """返回"该指标值非空"的 SQL 布尔表达式（v2.7.0）。

    口径（用户 2026-11-11 确认 E1=②）：`IS NOT NULL` 且排除空字符串。
    数值列 CAST 为 CHAR 后与 '' 比较，兼容数值/字符串两类列。
    """
    return f"({col_expr} IS NOT NULL AND CAST({col_expr} AS CHAR) <> '')"


def build_metric_sql_list(metrics,
                          stats_mode=STATS_MODE_POINT,
                          stats_date_option=STATS_POINT_LATEST,
                          trace_range=TRACE_EARLIEST,
                          trace_param=None,
                          target_date=None,
                          start_date=None,
                          end_date=None,
                          sub_ids=None,
                          per_family_stat_date=False,
                          latest_nonnull=True):
    """按「真实数据源」分组构建指标取数 SQL 列表（v2.5.0 新增，生产取数路径）。

    设计要点：
      1. 每个指标先经 resolve_metric_table_template 定位其真实按年分表与列名；
      2. 同表的指标合并为一条 SQL，避免多次往返；
      3. 多年度以 UNION ALL 覆盖（按年分表），时点·最新按 sub_id 取
         calculate_date 最大的一条（ROW_NUMBER）；
      4. 结果统一输出 `子产品ID`（= sub_id）+ product_id/product_code/sale_code
         + 各指标列（列名 = 代码指标键，便于列名映射与单位转换）。

    Args:
        metrics: 代码指标键列表（如 ['this_month_annualized_simple_return',
            'this_month_max_drawdown']）
        stats_mode: 'point' / 'interval'
        stats_date_option: 'exact' / 'latest'
        trace_range / trace_param: 追溯范围（时点统计）
        target_date / start_date / end_date: 统计日期 / 区间
        sub_ids: 子产品ID 白名单

    Returns:
        [{'sql': ..., 'type': ..., 'metrics': [...], 'table_template': ..., 'years': [...]}, ...]
    """
    if not metrics:
        raise ValueError('metrics 不能为空')

    groups = {}
    for metric in metrics:
        template, column, suffix = resolve_metric_table_template(metric)
        groups.setdefault((template, suffix), []).append((metric, column))

    years = resolve_metric_years(
        stats_mode=stats_mode, trace_range=trace_range, target_date=target_date,
        trace_param=trace_param, start_date=start_date, end_date=end_date,
        stats_date_option=stats_date_option,
    )
    sub_filter = _build_sub_id_filter(sub_ids)

    sql_list = []
    for (template, suffix), pairs in groups.items():
        # v2.6.1：分族统计日期列（per_family_stat_date）——按 SQL 分组追加
        #   `{anchor}_calculate_date`（anchor = 该组首个指标键），使「收益率块」
        #   「最大回撤块」各自保留本表统计日期，供适配器分族中文化（规范 §5.3）。
        anchor_cd = f'{pairs[0][0]}_calculate_date' if per_family_stat_date else None
        inner_extra = f", t.calculate_date AS `{anchor_cd}`" if anchor_cd else ''
        outer_extra = f", x.`{anchor_cd}` AS `{anchor_cd}`" if anchor_cd else ''
        branches = []
        for year in years:
            table = template.format(suffix=suffix, year=year) if suffix is not None \
                else template.format(year=year)
            cols = ', '.join(f"t.`{col}` AS `{metric}`" for metric, col in pairs)
            if stats_mode == STATS_MODE_INTERVAL:
                cond = (f"t.calculate_date >= '{start_date}' "
                        f"AND t.calculate_date <= '{end_date}'")
            elif stats_date_option == STATS_POINT_EXACT:
                cond = f"t.calculate_date = '{target_date}'"
            else:
                cond = f"t.calculate_date <= '{target_date}'"
            branches.append(
                f"SELECT t.sub_id AS sub_id, t.calculate_date AS calculate_date{inner_extra}, {cols} "
                f"FROM {table} t WHERE t.valid = 1 AND {cond}{sub_filter}"
            )
        union_sql = ' UNION ALL '.join(branches)
        metric_sel = ', '.join(f"x.`{metric}`" for metric, _ in pairs)

        if stats_mode == STATS_MODE_POINT and stats_date_option != STATS_POINT_EXACT:
            if latest_nonnull:
                # v2.7.0（用户 2026-11-11 确认 E1=② / E2 / E3）：
                #   「最近一条非空值」——每个指标列各自取"统计日及之前该列最近一条非空
                #   （IS NOT NULL 且非空字符串）记录"，并逐指标产出日期列
                #   `{metric}_calculate_date`；回退范围仍由 trace_range/追溯范围确认项限定。
                #   实现：逐指标 ROW_NUMBER（非空优先、日期倒序）+ 条件聚合回单行。
                rank_cols = []
                agg_cols = []
                for metric, col in pairs:
                    nn = _nonnull_expr(f"v.`{metric}`")
                    rank_cols.append(
                        f"ROW_NUMBER() OVER (PARTITION BY v.sub_id "
                        f"ORDER BY CASE WHEN {nn} THEN v.calculate_date END DESC) AS `_rn_{metric}`"
                    )
                    agg_cols.append(
                        f"MAX(CASE WHEN u.`_rn_{metric}` = 1 THEN u.`{metric}` END) AS `{metric}`"
                    )
                    agg_cols.append(
                        f"MAX(CASE WHEN u.`_rn_{metric}` = 1 THEN u.calculate_date END) "
                        f"AS `{metric}_calculate_date`"
                    )
                sql = (
                    "SELECT s.product_id AS product_id, s.product_code AS product_code, "
                    "s.sale_code AS sale_code, x.sub_id AS `子产品ID`, "
                    f"x.calculate_date AS calculate_date, {metric_sel}, "
                    + ', '.join(f"x.`{m}_calculate_date` AS `{m}_calculate_date`"
                                for m, _ in pairs) + " "
                    "FROM (SELECT u.sub_id AS sub_id, MAX(u.calculate_date) AS calculate_date, "
                    + ', '.join(agg_cols) + " "
                    "      FROM (SELECT v.*, " + ', '.join(rank_cols) + " "
                    f"            FROM ({union_sql}) v) u "
                    "      GROUP BY u.sub_id) x "
                    f"LEFT JOIN {SUB_PRODUCT_TABLE} s ON x.sub_id = s.sub_id"
                )
                kind = 'basic_point'
            else:
                sql = (
                    "SELECT s.product_id AS product_id, s.product_code AS product_code, "
                    "s.sale_code AS sale_code, x.sub_id AS `子产品ID`, "
                    f"x.calculate_date AS calculate_date{outer_extra}, {metric_sel} "
                    "FROM (SELECT u.*, ROW_NUMBER() OVER (PARTITION BY u.sub_id "
                    "          ORDER BY u.calculate_date DESC) AS _rn "
                    f"      FROM ({union_sql}) u) x "
                    f"LEFT JOIN {SUB_PRODUCT_TABLE} s ON x.sub_id = s.sub_id "
                    "WHERE x._rn = 1"
                )
                kind = 'basic_point'
        else:
            kind = 'basic_interval' if stats_mode == STATS_MODE_INTERVAL else 'basic_point_exact'
            sql = (
                "SELECT s.product_id AS product_id, s.product_code AS product_code, "
                "s.sale_code AS sale_code, x.sub_id AS `子产品ID`, "
                f"x.calculate_date AS calculate_date{outer_extra}, {metric_sel} "
                f"FROM ({union_sql}) x "
                f"LEFT JOIN {SUB_PRODUCT_TABLE} s ON x.sub_id = s.sub_id"
            )

        sql_list.append({
            'sql': sql,
            'type': kind,
            'metrics': [metric for metric, _ in pairs],
            'table_template': template,
            'years': years,
        })
    return sql_list


def resolve_yield_table_name(yield_table_type, year, is_before_fixed_fee=False):
    """根据收益率表类型和年份解析实际表名

    Args:
        yield_table_type: 收益率表类型（'compound'/'simple'/'auto'）
        year: 年份（如 2026）
        is_before_fixed_fee: 是否为固定费前收益率表（默认 False）

    Returns:
        实际表名（如 'lh_dc_wealth_annualized_simple_return_2026'）

    Raises:
        ValueError: 当 yield_table_type='auto' 时无法自动解析（需调用方先确定类型）
    """
    if yield_table_type == YIELD_TABLE_AUTO:
        # auto 模式下默认使用单利表（非现金管理类产品占多数）
        # 调用方应通过 resolve_yield_table_type_for_products() 先确定具体类型
        yield_table_type = YIELD_TABLE_SIMPLE

    prefix_map = BFF_YIELD_TABLE_PREFIX if is_before_fixed_fee else YIELD_TABLE_PREFIX
    template = prefix_map.get(yield_table_type)
    if template is None:
        raise ValueError(f'不支持的收益率表类型: {yield_table_type}')
    return template.format(year=year)


def resolve_yield_table_type_for_products(sub_ids, db=None):
    """根据产品列表确定应使用的收益率表类型

    检查 sub_ids 对应产品的 investment_type，返回合适的收益率表类型：
      - 全部为现金管理类（investment_type=5）→ 'compound'
      - 全部为非现金管理类 → 'simple'
      - 混合 → 'mixed'（调用方需分别查询两张表再合并）

    Args:
        sub_ids: 子产品ID列表（None 或空表示无法确定，返回 'simple'）
        db: 数据库连接（None 时新建临时连接）

    Returns:
        'compound' / 'simple' / 'mixed'
    """
    if not sub_ids:
        # 无产品列表时默认使用单利表
        return YIELD_TABLE_SIMPLE

    import mydb_module as mm
    own_db = False
    if db is None:
        db = mm.CMyDb(dbname='lh_dc_wealth_investment')
        db.connect_db()
        own_db = True

    try:
        escaped = [str(sid).replace("'", "''") for sid in sub_ids]
        id_list = "', '".join(escaped)
        # v2.5.0 修复（2026-09-16）：
        #   1. 连接层无 query_all，统一走 read_data（兼容其它包装器时回退）；
        #   2. 投资性质 investment_type 不在 lh_dc_wealth_sub_product，
        #      需 JOIN 分类表 lh_cal_wealth_classification（product_id 关联）。
        sql = (
            "SELECT DISTINCT c.investment_type AS investment_type "
            f"FROM {SUB_PRODUCT_TABLE} s "
            "INNER JOIN lh_cal_wealth_classification c "
            "  ON s.product_id = c.product_id AND c.valid = 1 "
            f"WHERE s.sub_id IN ('{id_list}') AND s.valid = 1"
        )
        if hasattr(db, 'read_data'):
            rows = db.read_data(sql)
        elif hasattr(db, 'query_all'):
            rows = db.query_all(sql)
        else:
            rows = []
        types = set()
        for row in rows or []:
            try:
                value = row.get('investment_type') if isinstance(row, dict) else None
                if value is None and not isinstance(row, dict):
                    value = row[0]
                types.add(int(value))
            except (ValueError, TypeError, IndexError, KeyError):
                pass

        has_cash = _CASH_MGMT_INVESTMENT_TYPE in types
        has_non_cash = bool(types - {_CASH_MGMT_INVESTMENT_TYPE})

        if has_cash and has_non_cash:
            return 'mixed'
        elif has_cash:
            return YIELD_TABLE_COMPOUND
        else:
            return YIELD_TABLE_SIMPLE
    finally:
        if own_db:
            try:
                db.close_db()
            except Exception:
                pass


def _build_sub_id_filter(sub_ids, alias='t'):
    """构建 sub_id 筛选条件 SQL 片段

    Args:
        sub_ids: 子产品ID列表，None 或空列表表示不筛选
        alias: 指标表别名（默认 't'）

    Returns:
        SQL 片段（如 " AND t.sub_id IN ('a', 'b')"），或空字符串
    """
    if not sub_ids:
        return ''
    # 转义单引号，防止 SQL 注入
    escaped = [str(sid).replace("'", "''") for sid in sub_ids]
    id_list = "', '".join(escaped)
    return f" AND {alias}.sub_id IN ('{id_list}')"


def build_basic_metric_sql(stats_date, stats_date_option='exact',
                            table_name=None,
                            time_windows=None,
                            sub_ids=None,
                            yield_table_type=YIELD_TABLE_AUTO):
    """构建基础指标 SQL（不涉及投资周期）

    Args:
        calculate_date: 计算日期
        calculate_date_option: 'exact'（当天）或 'latest'（最新）
        table_name: 表名（None 时按 yield_table_type 动态拼接）
        time_windows: 时间窗口列表
        sub_ids: 子产品ID列表，用于产品维度筛选（None 表示不筛选）
        yield_table_type: 收益率表类型（'compound'/'simple'/'auto'，默认 'auto'）
            v2.2.0 新增：现金管理类用复利表，其他用单利表

    Returns:
        SQL 语句

    v2.1.8 修复：
        - SELECT 显式包含 product_id/product_code/sale_code（来自基础信息表 JOIN）
        - LEFT JOIN lh_dc_wealth_sub_product 获取产品维度字段
        - 支持 sub_ids 产品维度筛选
    v2.2.0 新增：
        - yield_table_type 参数，支持按产品类型选择复利/单利收益率表
    """
    time_windows = time_windows or TIME_WINDOWS

    # v2.2.0：收益率表选择（按产品类型：现金管理类→复利，其他→单利）
    if table_name is None:
        target_year = get_target_year(stats_date)
        table_name = resolve_yield_table_name(yield_table_type, target_year)

    sub_id_filter = _build_sub_id_filter(sub_ids)

    if stats_date_option == STATS_POINT_EXACT:
        return f"""
        SELECT s.product_id, s.product_code, s.sale_code, t.*
        FROM {table_name} t
        LEFT JOIN {SUB_PRODUCT_TABLE} s ON t.sub_id = s.sub_id
        WHERE t.calculate_date = '{stats_date}'
          AND t.valid = 1{sub_id_filter}
        """
    else:
        # 计算日期及之前最新一条
        # v2.4.0：内层取 MAX 与外层取值均强制 valid = 1（否则会把 valid=0 的无效指标当最新值）
        return f"""
        SELECT s.product_id, s.product_code, s.sale_code, t.*
        FROM {table_name} t
        LEFT JOIN {SUB_PRODUCT_TABLE} s ON t.sub_id = s.sub_id
        WHERE t.calculate_date <= '{stats_date}'
          AND t.valid = 1{sub_id_filter}
          AND t.calculate_date = (
            SELECT MAX(calculate_date) FROM {table_name}
            WHERE calculate_date <= '{stats_date}'
              AND valid = 1
          )
        """


def build_interval_metric_sql(start_date, end_date,
                                table_name=None,
                                sub_ids=None,
                                yield_table_type=YIELD_TABLE_AUTO):
    """构建区间指标 SQL（按年分表 UNION ALL）

    Args:
        start_date: 区间起始日期
        end_date: 区间结束日期
        table_name: 表名（None 时按 yield_table_type 动态拼接）
        sub_ids: 子产品ID列表，用于产品维度筛选（None 表示不筛选）
        yield_table_type: 收益率表类型（'compound'/'simple'/'auto'，默认 'auto'）
            v2.2.0 新增：现金管理类用复利表，其他用单利表

    v2.5.0（2026-09-16）：库为按年分表（_2019 ~ _2027），区间跨年时
        对区间内每个年份分表生成一条 UNION ALL 分支（各分支自带 JOIN 与
        valid=1 过滤），取代原"只查单表"实现（跨年区间会漏数）。
    """
    # v2.2.0：收益率表选择（按产品类型：现金管理类→复利，其他→单利）
    if table_name is None:
        yield_table_type = (YIELD_TABLE_SIMPLE if yield_table_type == YIELD_TABLE_AUTO
                            else yield_table_type)
        table_template = YIELD_TABLE_PREFIX[yield_table_type]
        years = resolve_metric_years(
            stats_mode=STATS_MODE_INTERVAL, start_date=start_date, end_date=end_date)
    else:
        table_template = table_name
        years = [get_target_year(end_date)]

    sub_id_filter = _build_sub_id_filter(sub_ids)
    branches = []
    for year in years:
        tbl = (table_template.format(year=year) if '{year}' in table_template
               else table_template)
        branches.append(f"""
    SELECT s.product_id, s.product_code, s.sale_code, t.*
    FROM {tbl} t
    LEFT JOIN {SUB_PRODUCT_TABLE} s ON t.sub_id = s.sub_id
    WHERE t.calculate_date >= '{start_date}'
      AND t.calculate_date <= '{end_date}'
      AND t.valid = 1{sub_id_filter}""")
    return '\n    UNION ALL'.join(branches)


def build_period_metric_sql_point(target_date, table_name, sub_ids=None):
    """构建投资周期时点 SQL

    投资周期类指标的 WHERE 条件：
    period_start_date <= 统计日期 <= period_end_date

    Args:
        target_date: 统计日期
        table_name: 投资周期表名
        sub_ids: 子产品ID列表，用于产品维度筛选（None 表示不筛选）
    """
    sub_id_filter = _build_sub_id_filter(sub_ids)
    return f"""
    SELECT s.product_id, s.product_code, s.sale_code, t.*
    FROM {table_name} t
    LEFT JOIN {SUB_PRODUCT_TABLE} s ON t.sub_id = s.sub_id
    WHERE t.period_start_date <= '{target_date}'
      AND t.period_end_date >= '{target_date}'
      AND t.valid = 1{sub_id_filter}
    """


def build_period_metric_sql_interval(start_date, end_date,
                                      intersect_mode,
                                      table_name,
                                      sub_ids=None):
    """构建投资周期区间 SQL

    Args:
        start_date: 区间起始日期
        end_date: 区间结束日期
        intersect_mode: 交集方式
            - 'overlap_any': 任何重叠
            - 'overlap_start': 周期开始落在区间内
            - 'overlap_end': 周期结束落在区间内
        table_name: 投资周期表名
        sub_ids: 子产品ID列表，用于产品维度筛选（None 表示不筛选）
    """
    if intersect_mode == PERIOD_OVERLAP_ANY:
        where = f"""t.period_start_date <= '{end_date}'
                    AND t.period_end_date > '{start_date}'"""
    elif intersect_mode == PERIOD_OVERLAP_START:
        where = f"""t.period_start_date >= '{start_date}'
                    AND t.period_start_date <= '{end_date}'"""
    elif intersect_mode == PERIOD_OVERLAP_END:
        where = f"""t.period_end_date >= '{start_date}'
                    AND t.period_end_date <= '{end_date}'"""
    else:
        raise ValueError(f'不支持的交集方式: {intersect_mode}')

    sub_id_filter = _build_sub_id_filter(sub_ids)
    return f"""
    SELECT s.product_id, s.product_code, s.sale_code, t.*
    FROM {table_name} t
    LEFT JOIN {SUB_PRODUCT_TABLE} s ON t.sub_id = s.sub_id
    WHERE {where}
      AND t.valid = 1{sub_id_filter}
    """


# ============================================================
# 4. 追溯范围 SQL
# ============================================================

def build_trace_range_filter(trace_range, target_date, trace_param=None,
                                table_name=None,
                                start_year=2019,
                                sub_ids=None,
                                yield_table_type=YIELD_TABLE_AUTO):
    """构建追溯范围 SQL（按年分表 UNION ALL）

    基于指标计算数据库的按年分表（_2019 ~ _2027）实现追溯。

    Args:
        trace_range: 追溯方式（earliest/year/period/custom）
        target_date: 统计日期
        trace_param: 追溯参数（年份或年数）
        table_name: 表名（None 时按 yield_table_type 动态拼接；含 {year} 占位符时
            按年份展开，否则视为单一具体表）
        start_year: 系统允许追溯的最早年份（默认 2019）
        sub_ids: 子产品ID列表，用于产品维度筛选（None 表示不筛选）
        yield_table_type: 收益率表类型（'compound'/'simple'/'auto'，默认 'auto'）
            v2.2.0 新增：现金管理类用复利表，其他用单利表

    Returns:
        单条 SQL（多年度以 UNION ALL 拼接），保持既有调用契约。

    v2.5.0（2026-09-16）：库为按年分表，不存在范围命名表（原模板
        '..._2019-{year}' 会触发 1064 语法错误）。现按追溯范围推导年份集合，
        对每个年份分表生成 UNION ALL 分支（各分支自带 JOIN 与 valid=1 过滤）。
        本函数仅负责"取回区间内全部记录"，"每 sub 取最新一条"由
        build_metric_sql_list 的生产路径负责。
    """
    # v2.2.0：收益率表选择（按产品类型：现金管理类→复利，其他→单利）
    if table_name is None:
        yield_table_type = (YIELD_TABLE_SIMPLE if yield_table_type == YIELD_TABLE_AUTO
                            else yield_table_type)
        table_template = YIELD_TABLE_PREFIX[yield_table_type]
        years = resolve_metric_years(
            stats_mode=STATS_MODE_POINT, trace_range=trace_range,
            target_date=target_date, trace_param=trace_param)
        years = [y for y in years if y >= int(start_year)]
    else:
        table_template = table_name
        years = [get_target_year(target_date)]

    sub_id_filter = _build_sub_id_filter(sub_ids)
    branches = []
    for year in years:
        tbl = (table_template.format(year=year) if '{year}' in table_template
               else table_template)
        extra_cond = ''
        if trace_range == TRACE_PERIOD:
            extra_cond = (f"\n          AND t.calculate_date >= "
                          f"DATE_SUB('{target_date}', INTERVAL {int(trace_param)} YEAR)")
        branches.append(f"""
        SELECT s.product_id, s.product_code, s.sale_code, t.*
        FROM {tbl} t
        LEFT JOIN {SUB_PRODUCT_TABLE} s ON t.sub_id = s.sub_id
        WHERE t.calculate_date <= '{target_date}'{extra_cond}
          AND t.valid = 1{sub_id_filter}""")
    return '\n        UNION ALL'.join(branches)


# ============================================================
# 5. 业绩比较基准
# ============================================================

def validate_benchmark_linkage(fields, benchmark_parts):
    """验证业绩比较基准联动导出"""
    if not benchmark_parts:
        return True, ''

    for part in benchmark_parts:
        if part not in BENCHMARK_PARTS and part != BENCHMARK_CUSTOM:
            return False, f'不支持的业绩比较基准部分: {part}'

    return True, ''


def get_benchmark_fields(metric_name, part):
    """获取业绩比较基准的导出字段名

    Args:
        metric_name: 基础指标名
        part: 业绩比较基准部分（lower/median/upper）

    Returns:
        (基准值字段, 是否超过字段, 偏离度字段) 三元组
    """
    # 业绩比较基准部分中文映射
    part_cn = {'lower': '下限', 'median': '中枢', 'upper': '上限'}.get(part, part)
    return (
        f'业绩比较基准{part_cn}值',
        f'是否超过业绩比较基准{part_cn}',
        f'与业绩比较基准{part_cn}的偏离度',
    )


def get_benchmark_value(benchmark, metric_value):
    """比较指标与业绩比较基准

    Returns:
        (是否超过, 偏离度)
    """
    if benchmark is None or metric_value is None:
        return None, None

    try:
        benchmark_float = float(benchmark)
        metric_float = float(metric_value)
    except (ValueError, TypeError):
        return None, None

    exceeded = metric_float > benchmark_float
    deviation = round(metric_float - benchmark_float, 4)

    return exceeded, deviation


# ============================================================
# 6. 展示顺序拼接
# ============================================================

def build_display_order(metrics, benchmark_parts=None,
                         basic_info_fields=None):
    """构建展示顺序"""
    order = []

    if basic_info_fields:
        order.extend(basic_info_fields)

    for metric in metrics:
        cn_label = get_metric_label(metric)

        if 'period_' in metric or metric in PERIOD_METRICS:
            order.append('period_start_date')
            order.append('period_end_date')
            order.append(cn_label)
        else:
            stat_date_label = get_metric_stat_date_label(metric)
            if stat_date_label not in order:
                order.append(stat_date_label)
            order.append(cn_label)

        if benchmark_parts:
            part_order = [BENCHMARK_LOWER, BENCHMARK_UPPER, BENCHMARK_MEDIAN]
            for part in part_order:
                if part in benchmark_parts:
                    value_field, exceed_field, deviation_field = get_benchmark_fields(cn_label, part)
                    order.append(value_field)
                    order.append(exceed_field)
                    order.append(deviation_field)

    return order


# ============================================================
# 7. 字段校验
# ============================================================

def validate_period_fields(fields):
    """验证投资周期类指标的 period 字段完整性"""
    has_period_start = 'period_start_date' in fields
    has_period_end = 'period_end_date' in fields

    if has_period_start and not has_period_end:
        return False, '导出 period_start_date 时必须同时导出 period_end_date'
    if has_period_end and not has_period_start:
        return False, '导出 period_end_date 时必须同时导出 period_start_date'

    return True, ''


def validate_unit_label(label, base_metric):
    """验证单位标签

    v2.5.0 修订：与 §13.4 列名规范对齐——数据为百分比口径的指标（收益率库值已×100、
    风险类需×100）列名必须带"（%）"后缀；其余比率指标（夏普/卡玛/索提诺/Beta/信息比率/峰度/偏度等）不得带。

    Args:
        label: 中文列名
        base_metric: 基础指标名（如 'max_drawdown'、'annualized_simple_return'）

    Returns:
        (bool, str): 是否合规 + 不合规原因
    """
    if base_metric in METRICS_WITH_PERCENT_SUFFIX:
        if not label.endswith('（%）'):
            return False, f'百分比口径指标 {base_metric} 列名必须带"（%）"标识（§13.4 v2.5.0）'
    else:
        if label.endswith('（%）'):
            return False, f'比率类指标 {base_metric} 列名不应包含"（%）"标识（§13.4）'

    return True, ''


def validate_benchmark_part_linkage(selected_parts, exported_fields):
    """验证业绩比较基准部分联动导出"""
    if not selected_parts:
        return True, ''

    part_cn_map = {'lower': '下限', 'median': '中枢', 'upper': '上限'}

    for part in selected_parts:
        if part in BENCHMARK_PARTS:
            part_cn = part_cn_map[part]
            value_field = f'业绩比较基准{part_cn}值'
            exceed_field = f'是否超过业绩比较基准{part_cn}'
            deviation_field = f'与业绩比较基准{part_cn}的偏离度'

            for field in [value_field, exceed_field, deviation_field]:
                if field not in exported_fields:
                    return False, f'业绩比较基准{part_cn}缺少字段：{field}'

    return True, ''


# ============================================================
# 8. 场景与字段匹配校验
# ============================================================

def validate_scenario_fields_match(scenario, fields):
    """验证导出字段与场景匹配性"""
    if scenario == SCENARIO_BASIC_NAV:
        invalid = [f for f in fields
                  if extract_base_metric(f) not in BASIC_NAV_METRICS
                  and f not in ['period_start_date', 'period_end_date']
                  and not f.startswith('产品')]
        if invalid:
            return False, f'基础净值类场景不应导出非基础净值字段: {invalid}'

    if scenario == SCENARIO_PERIOD:
        valid, msg = validate_period_fields(fields)
        if not valid:
            return False, msg

    return True, ''


# ============================================================
# 9. 场景与字段匹配性校验
# ============================================================

def get_scenario_metrics(scenario):
    """根据场景获取默认指标列表"""
    if scenario == SCENARIO_BASIC_NAV:
        return list(BASIC_NAV_METRICS.keys())
    elif scenario == SCENARIO_YIELD:
        return list(YIELD_METRICS.keys())
    elif scenario == SCENARIO_RISK:
        return [k for k, (_, cat) in RISK_METRICS.items() if cat == 'RATIO_NEED_X100']
    elif scenario == SCENARIO_RISK_ADJUST:
        return list(RISK_ADJUST_METRICS.keys())
    elif scenario == SCENARIO_TRACK:
        return list(TRACK_METRICS.keys())
    elif scenario == SCENARIO_PERIOD:
        return list(PERIOD_METRICS.keys())
    return []


__version__ = '2.6.1'
