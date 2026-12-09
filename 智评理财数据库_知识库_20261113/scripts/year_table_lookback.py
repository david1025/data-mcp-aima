#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
year_table_lookback - 分年份表追溯方式通用模块（v1.0）

版本: v1.2.0
创建日期: 2026-07-26
最后更新: 2026-09-14

本模块提供分年份表查询的通用工具：
  1. 倒序查询 + 找到就停（query_year_table_reverse）
  2. 追溯方式确认（confirm_year_table_lookback）
  3. 倒序年份列表生成（build_years_desc）
  4. 批量"每分组取最新一条"SQL 构造器（build_latest_per_key_sql，v1.2 新增）
     —— 强制使用窗口函数 ROW_NUMBER() OVER，禁止 correlated 子查询

适用主题（已核对数据库字典，2026-07-26）：
  - 存续规模（balance）
  - 净值数据（net_value）
  - 现金管理类（cash_mgmt）
  - 净值指标计算（net_value_metric）

不适用主题（数据表不是年份分表）：
  - 固定费率信息、成立情况、到期表现、底层资产、
  - 货架数据、发行信息、申赎情况
"""

from typing import List, Dict, Optional, Tuple, Any
from datetime import datetime, timedelta


# ============================================================
# 追溯方式常量（v1.0）
# ============================================================

YEAR_LOOKBACK_EARLIEST = 'earliest'       # 追溯到最久（2019）
YEAR_LOOKBACK_YEAR = 'year'               # 追溯到指定年份
YEAR_LOOKBACK_PERIOD = 'period'           # 追溯到指定期间
YEAR_LOOKBACK_CUSTOM = 'custom'           # 用户自行输入

YEAR_LOOKBACK_MODES = [
    YEAR_LOOKBACK_EARLIEST,
    YEAR_LOOKBACK_YEAR,
    YEAR_LOOKBACK_PERIOD,
    YEAR_LOOKBACK_CUSTOM,
]

# 默认起始年份（指标计算数据库、其他数据库均从 2019 开始）
DEFAULT_START_YEAR = 2019
DEFAULT_END_YEAR = 2027


# ============================================================
# 倒序年份列表生成
# ============================================================

def build_years_desc(target_date, trace_mode, trace_param=None,
                      start_year=DEFAULT_START_YEAR):
    """生成倒序年份列表

    Args:
        target_date: 统计日期（str 或 datetime）
        trace_mode: 追溯方式（earliest/year/period/custom）
        trace_param: 追溯参数（年份或年数）
        start_year: 起始年份（默认 2019）

    Returns:
        倒序年份列表（从当前年倒序到起始年）

    Examples:
        >>> build_years_desc('2026-07-11', 'earliest')
        [2026, 2025, 2024, 2023, 2022, 2021, 2020, 2019]

        >>> build_years_desc('2026-07-11', 'year', 2023)
        [2026, 2025, 2024, 2023]

        >>> build_years_desc('2026-07-11', 'period', 2)
        [2026, 2025]
    """
    if isinstance(target_date, str):
        target_year = int(target_date[:4])
    else:
        target_year = target_date.year

    if trace_mode == YEAR_LOOKBACK_EARLIEST:
        return list(range(target_year, start_year - 1, -1))

    elif trace_mode == YEAR_LOOKBACK_YEAR:
        if not trace_param:
            raise ValueError('追溯到指定年份：必须提供 trace_param')
        if not isinstance(trace_param, int):
            raise TypeError('trace_param 必须是整数年份')
        # v2.1.7 修复：不抛异常，改为自动截断到 [start_year, target_year] 范围
        # - 如果 trace_param < start_year：截断到 start_year（最早年份）
        # - 如果 trace_param > target_year：截断到 target_year（统计日期所在年）
        end_year = max(start_year, min(trace_param, target_year))
        return list(range(target_year, end_year - 1, -1))

    elif trace_mode == YEAR_LOOKBACK_PERIOD:
        if not trace_param:
            raise ValueError('追溯到指定期间：必须提供 trace_param（年数）')
        if not isinstance(trace_param, int):
            raise TypeError('trace_param 必须是整数年数')
        if trace_param < 1:
            raise ValueError('追溯期间必须 >= 1 年')
        # 限制最低年份为 start_year（防止追溯超出数据库范围）
        end_year = max(start_year, target_year - trace_param + 1)
        return list(range(target_year, end_year - 1, -1))

    elif trace_mode == YEAR_LOOKBACK_CUSTOM:
        # 用户自定义：需提供 trace_param 为列表
        if not trace_param or not isinstance(trace_param, list):
            raise ValueError('用户自定义：trace_param 必须是年份列表')
        return sorted(set(trace_param), reverse=True)

    else:
        raise ValueError(f'不支持的追溯方式: {trace_mode}')


# ============================================================
# 倒序查询 + 找到就停
# ============================================================

def query_year_table_reverse(
    years_desc,
    table_template,
    db_connector,
    target_date,
    where_extra='',
    order_by='calculate_date DESC',
    limit=1,
    year_param='year',
):
    """倒序查询分年份表 + 找到就停

    Args:
        years_desc: 倒序年份列表（由 build_years_desc 生成）
        table_template: 表名模板（如 'lh_dc_wealth_product_balance_{year}'）
        db_connector: 数据库连接对象，需有 execute(sql) 方法
        target_date: 统计日期
        where_extra: 额外的 WHERE 条件（如 'product_code = "A001"'）
        order_by: 排序字段（默认按 calculate_date DESC，指标计算数据库）
                  如查询其他数据库可传入 'asset_date DESC'（存续规模）或自定义
        limit: 每张表查询的记录数（默认 1）
        year_param: 表名中年份占位符名称（默认 {year}）

    Returns:
        (record, found_year) 元组
        - record: 找到的记录（字典或元组），未找到返回 None
        - found_year: 找到的年份（int），未找到返回 None

    Examples:
        >>> result = query_year_table_reverse(
        ...     years_desc=[2026, 2025, 2024],
        ...     table_template='lh_dc_wealth_product_balance_{year}',
        ...     db_connector=db,
        ...     target_date='2026-07-11',
        ...     where_extra='product_code = "A001"',
        ...     order_by='asset_date DESC',  # 存续规模表的字段
        ... )
    """
    if not years_desc:
        return None, None

    for year in years_desc:
        table_name = table_template.replace('{' + year_param + '}', str(year))

        # 构建 SQL
        where_clause = f'valid = 1 AND {order_by.split()[0]} <= \'{target_date}\''
        if where_extra:
            where_clause = f'{where_extra} AND {where_clause}'

        sql = f"""
        SELECT * FROM {table_name}
        WHERE {where_clause}
        ORDER BY {order_by}
        LIMIT {limit}
        """

        result = db_connector.execute(sql)
        if result:
            # 找到即返回（核心优化：找到就停）
            if isinstance(result, list) and len(result) > 0:
                return result[0], year
            return result, year

    return None, None


# ============================================================
# 批量"每分组取最新一条"SQL 构造器（v1.2 新增，性能强制）
# ============================================================

def build_latest_per_key_sql(
    table_name,
    key_cols,
    order_cols,
    select_cols='*',
    where='',
    table_alias='t',
    rn_alias='rn',
    out_alias='ranked',
):
    """构建"每个分组键取最新一条"的窗口函数 SQL（通用，v1.2 新增）

    性能规范（强制）：
      分年份表（如 lh_dc_wealth_product_net_worth_history_{年份}，千万级行）批量取
      "每产品最新一条"时，**禁止**相关子查询写法：
        t.date = (SELECT MAX(n2.date) FROM 同表 n2 WHERE n2.key = t.key ...)
      —— 该写法对每一候选行回表求 MAX，退化为逐行扫描（实测单批 500 约 50s）。
      应使用本构造器：内层 ROW_NUMBER() OVER (PARTITION BY 分组键 ORDER BY 日期 DESC)，
      外层取 rn = 1（单次扫描 + 索引有序，实测单批 500 约 1.5s，结果集等价）。

    Args:
        table_name: 表名（年份分表请传具体年份表名，如 'xxx_2026'）
        key_cols: 分组键（列表，如 ['sub_id']；或逗号分隔字符串）
        order_cols: 排序表达式（列表，带方向，如 ['net_worth_date DESC', 'id DESC']）
        select_cols: 输出列（默认 '*'；内层与外层一致）
        where: 内层附加条件（不含 WHERE 关键字；引用别名请用 table_alias）
        table_alias: 表别名（默认 't'）
        rn_alias: 行号列别名（默认 'rn'）
        out_alias: 外层子查询别名（默认 'ranked'）

    Returns:
        str: 可直接执行的 SQL 文本

    Raises:
        ValueError: key_cols / order_cols 为空
    """
    key_list = ([key_cols] if isinstance(key_cols, str) else list(key_cols or []))
    order_list = ([order_cols] if isinstance(order_cols, str) else list(order_cols or []))
    key_list = [str(c).strip() for c in key_list if str(c).strip()]
    order_list = [str(c).strip() for c in order_list if str(c).strip()]
    if not key_list:
        raise ValueError('build_latest_per_key_sql: key_cols 不能为空')
    if not order_list:
        raise ValueError('build_latest_per_key_sql: order_cols 不能为空')

    where_clause = f'\n    WHERE {where}' if where else ''
    return f"""
SELECT {select_cols} FROM (
    SELECT {select_cols},
           ROW_NUMBER() OVER (
               PARTITION BY {', '.join(key_list)}
               ORDER BY {', '.join(order_list)}
           ) AS {rn_alias}
    FROM {table_name} {table_alias}{where_clause}
) {out_alias}
WHERE {out_alias}.{rn_alias} = 1
"""


# ============================================================
# 追溯方式确认（v1.0）
# ============================================================

def confirm_year_table_lookback(
    target_date,
    default_mode=YEAR_LOOKBACK_EARLIEST,
    applicable_theme=None,
    logger=None,
):
    """分年份表追溯方式确认（v1.0 通用函数）

    适用于所有分年份表业务主题（存续规模、净值数据、现金管理类、净值指标计算）。

    Args:
        target_date: 统计日期
        default_mode: 默认追溯方式
        applicable_theme: 适用业务主题（用于日志输出）
        logger: 日志对象

    Returns:
        {
            'mode': 追溯方式,
            'start_date': 追溯起始日期,
            'years_desc': 倒序年份列表,
            'description': 选项描述,
        }
    """
    if isinstance(target_date, str):
        target_dt = datetime.strptime(target_date[:10], '%Y-%m-%d')
    else:
        target_dt = target_date

    target_year = target_dt.year

    theme_info = f'（{applicable_theme}）' if applicable_theme else ''
    print()
    print('-' * 70)
    print(f'【分年份表追溯方式确认】{theme_info}')
    print('-' * 70)
    print('  请选择历史数据追溯方式：')
    print()
    print('    [1] 追溯到最久（2019 年） - 默认')
    print('        适用：需要完整历史数据')
    print('    [2] 追溯到指定年份')
    print('        约束：统计日期不能早于该年份的 1 月 1 日')
    print('    [3] 追溯到指定期间（如不超过 2 年）')
    print('    [4] 用户自行输入（自定义年份表列表）')
    print()
    print(f'  统计日期：{target_date}')
    print(f'  默认追溯方式：{default_mode}')
    print()

    user_input = input('  请输入 [1/2/3/4]（默认 1）：').strip()

    if user_input == '2':
        # 追溯到指定年份
        try:
            year_str = input(
                f'  请输入追溯起始年份（{DEFAULT_START_YEAR}-{target_year}，默认 2019）：'
            ).strip() or '2019'
            year = int(year_str)
            year = max(DEFAULT_START_YEAR, min(year, target_year))
        except (ValueError, TypeError):
            year = DEFAULT_START_YEAR

        start_date = f'{year}-01-01'
        mode = YEAR_LOOKBACK_YEAR
        trace_param = year
        years_desc = build_years_desc(target_date, mode, year)
        desc = f'追溯到 {year} 年（从 {year} 到 {target_year}）'

    elif user_input == '3':
        # 追溯到指定期间
        try:
            interval_str = input(
                f'  请输入追溯年数（1-7，默认 2）：'
            ).strip() or '2'
            years = int(interval_str)
            years = max(1, min(years, 7))
        except (ValueError, TypeError):
            years = 2

        start_date = (target_dt - timedelta(days=365 * years)).strftime('%Y-%m-%d')
        mode = YEAR_LOOKBACK_PERIOD
        trace_param = years
        years_desc = build_years_desc(target_date, mode, years)
        desc = f'追溯最近 {years} 年（{start_date} 之后的数据）'

    elif user_input == '4':
        # 用户自行输入
        try:
            year_list_str = input(
                f'  请输入年份列表（逗号分隔，{DEFAULT_START_YEAR}-{target_year}）：'
            ).strip()
            trace_param = [int(y.strip()) for y in year_list_str.split(',') if y.strip()]
        except (ValueError, TypeError):
            trace_param = list(range(DEFAULT_START_YEAR, target_year + 1))

        years_desc = build_years_desc(target_date, YEAR_LOOKBACK_CUSTOM, trace_param)
        start_date = f'{years_desc[-1]}-01-01'
        mode = YEAR_LOOKBACK_CUSTOM
        desc = f'用户自定义年份表：{years_desc}'

    else:
        # 默认：追溯到最久
        start_date = f'{DEFAULT_START_YEAR}-01-01'
        mode = YEAR_LOOKBACK_EARLIEST
        trace_param = None
        years_desc = build_years_desc(target_date, mode, None)
        desc = f'追溯到最久（{DEFAULT_START_YEAR} 年）'

    print(f'  -> {desc}')
    print(f'  -> 倒序查询年份列表：{years_desc}')

    if logger:
        logger.info(f'分年份表追溯方式确认{theme_info}: {desc}')
        logger.info(f'  倒序查询年份列表：{years_desc}')

    return {
        'mode': mode,
        'start_date': start_date,
        'years_desc': years_desc,
        'description': desc,
    }


# ============================================================
# 工具函数
# ============================================================

def get_table_name_for_year(table_template, year, year_param='year'):
    """获取指定年份的表名

    Args:
        table_template: 表名模板（如 'lh_dc_wealth_product_balance_{year}'）
        year: 年份（int 或 str）
        year_param: 年份占位符名称（默认 'year'）

    Returns:
        完整表名（如 'lh_dc_wealth_product_balance_2026'）
    """
    return table_template.replace('{' + year_param + '}', str(year))


def is_year_table_theme(theme_id):
    """判断业务主题是否涉及分年份表

    Args:
        theme_id: 业务主题 ID

    Returns:
        bool: 是否涉及分年份表
    """
    YEAR_TABLE_THEMES = {
        'balance',         # 存续规模
        'net_value',       # 净值数据
        'cash_mgmt',       # 现金管理类
        'net_value_metric',  # 净值指标计算
    }
    return theme_id in YEAR_TABLE_THEMES


# ============================================================
# 日期派生工具（v1.1 新增）
# ============================================================

def get_target_year(target_date: str) -> int:
    """从统计日期获取目标年份

    Args:
        target_date: 统计日期（YYYY-MM-DD 或 datetime）

    Returns:
        目标年份（int）
    """
    if isinstance(target_date, str):
        return int(target_date[:4])
    return target_date.year


def get_month_start(target_date: str) -> str:
    """从统计日期获取当月第一天（YYYY-MM-01）

    Args:
        target_date: 统计日期（YYYY-MM-DD）

    Returns:
        当月第一天（YYYY-MM-01）

    Example:
        >>> get_month_start('2026-07-11')
        '2026-07-01'
        >>> get_month_start('2026-12-31')
        '2026-12-01'
    """
    if isinstance(target_date, datetime):
        target_date = target_date.strftime('%Y-%m-%d')
    return target_date[:8] + '01'


def get_month_end(target_date: str) -> str:
    """从统计日期获取当月最后一天

    Args:
        target_date: 统计日期（YYYY-MM-DD）

    Returns:
        当月最后一天（YYYY-MM-DD）

    Example:
        >>> get_month_end('2026-07-11')
        '2026-07-31'
        >>> get_month_end('2026-02-15')
        '2026-02-28'
    """
    if isinstance(target_date, str):
        dt = datetime.strptime(target_date, '%Y-%m-%d')
    else:
        dt = target_date
    # 下个月第一天减 1 天 = 当月最后一天
    if dt.month == 12:
        next_month_first = dt.replace(year=dt.year + 1, month=1, day=1)
    else:
        next_month_first = dt.replace(month=dt.month + 1, day=1)
    last_day = next_month_first - timedelta(days=1)
    return last_day.strftime('%Y-%m-%d')


def get_year_start(target_date: str) -> str:
    """从统计日期获取当年第一天（YYYY-01-01）

    Args:
        target_date: 统计日期（YYYY-MM-DD）

    Returns:
        当年第一天（YYYY-01-01）
    """
    if isinstance(target_date, str):
        return target_date[:4] + '-01-01'
    return str(target_date.year) + '-01-01'


def derive_default_dates(target_date: str = None) -> Tuple[str, str, str]:
    """从统计日期派生默认起止日期

    Args:
        target_date: 统计日期（YYYY-MM-DD），None 时使用当前日期

    Returns:
        (target_date, start_date, end_date) 元组
        - target_date: 标准化统计日期
        - start_date: 当月第一天
        - end_date: 当月最后一天
    """
    if target_date is None:
        target_date = datetime.now().strftime('%Y-%m-%d')
    return target_date, get_month_start(target_date), get_month_end(target_date)


__version__ = '1.2.0'
