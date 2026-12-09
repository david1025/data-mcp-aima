#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
benchmark_utils - 业绩比较基准主题共享工具模块（v1.7）

版本: v1.7
创建日期: 2026-08-13
最后更新: 2026-09-10
修订历史:
  v1.0 (2026-08-13): 首版，实现业绩比较基准业务主题的全部通用工具
  v1.1 (2026-08-13): 修复日期筛选规则——benchmark_end_date 为空（NULL）表示基准仍在
      生效，时点/区间过滤改为 benchmark_end_date IS NULL OR benchmark_end_date >= 边界
      （实证：汇总表 53 万+ 条记录结束日期为空，原严格比较漏掉绝大多数生效中基准）
  v1.2 (2026-08-13): 强制字段缺失兜底——benchmark_form / official_benchmark_form 为
      强制导出字段，字典表未命中时回退保留原始值（实证：lh_dc_wealth_constant_dict
      无 dict_type='official_benchmark_form' 条目，原转义后监管类型列全空；
      现回退显示监管代码数字 1~6）
  v1.3 (2026-08-13): 监管码值本地映射——用户提供 official_benchmark_form 码值映射
      YJBJJZXS_JIANGUAN（1数值型/2利率型/3指数型/4条件型/5不设置/6未披露），
      字典表未命中时先按本地映射转中文，仍无映射再回退原始值
  v1.4 (2026-08-14): 需求主题归属判定——新增 infer_benchmark_requirement_scope()：
      需求提到"业绩比较基准"但未涉及"净值指标计算"相关内容 → 默认产品层面的
      业绩比较基准数据，进入业绩比较基准业务主题；需求同时提到两者 → 需确认
      两个内容（①是否导出产品级业绩比较基准内容，②按净值计算指标业务主题
      是否导出业绩比较基准的表现）。规则口径与《业绩比较基准导出底层逻辑.md》
      §1.1、《净值计算指标导出底层逻辑.md》§6 保持一致
  v1.5 (2026-08-20): 检查规则支撑——新增 BENCHMARK_FORM_NO_BOUND_TYPES 与
      benchmark_form_requires_empty_bounds()（业绩比较基准类型中下限/中枢/上限
      应为空值的类型集合与共享判定入口，R076 检查依据，用户 2026-08-20 定义）；
      query_benchmark_summary() 新增 include_actual_start_date 参数
      （LEFT JOIN lh_dc_wealth_sub_product 联查子产品实际成立日期，
      R077 检查前置数据）
  v1.6 (2026-09-10)【K4 修复】：将《业绩比较基准导出底层逻辑.md》§统计底稿口径
      规则 4"每产品取哪条基准须定型"落成共享代码——新增
      select_effective_benchmark_per_product() 与 benchmark_is_effective_at()：
      统计底稿按"每产品一条生效基准"口径唯一化（可选统计时点过滤，再按
      benchmark_start_date DESC, id DESC 取首条），杜绝脚本自行发明生效口径
  v1.7 (2026-09-10)【K9′ 中枢兜底】：新增 compute_benchmark_middle() / fill_benchmark_middle()
      与 BENCHMARK_MIDDLE_TOLERANCE——业绩比较基准中枢一律有值 = （上限 + 下限）/ 2；
      基准类型本身无上下限（BENCHMARK_FORM_NO_BOUND_TYPES）时中枢法定为空（例外）

本模块提供"业绩比较基准"业务主题的通用工具函数：
  1. 统计时间类型日期筛选（时点 / 区间）
  2. 强制字段校验（benchmark_form + official_benchmark_form）
  3. 字典中文转义（benchmark_form / official_benchmark_form / open_ended_type）
  4. 指数型业绩比较基准公式解析（serial_number 有序拼接、index_id × weight_value 求和）
  5. 浮动调整值还原（benchmark_floating 存储值已×100，使用时需还原计算）
  6. weight_value 空值默认 100
  7. 需求主题归属判定（业绩比较基准 vs 净值指标计算，v1.4 新增）
  8. 每产品"生效"基准唯一化（统计底稿口径，v1.6 新增）

数据源（基础数据库 lh_dc_wealth_investment）：
  - lh_dc_wealth_benchmark_summary     业绩比较基准汇总表（核心，常规查询仅用此表）
  - lh_dc_wealth_benchmark_numeric     数值型业绩比较基准历史数据表（用户明确指定时启用）
  - lh_dc_wealth_benchmark_index       指数型业绩比较基准历史数据表（结构化公式解析时启用）
  - lh_dc_wealth_benchmark_floating    指数型业绩比较基准浮动部分表（配合上下限浮动调整）
  - lh_dc_wealth_constant_dict         系统字典表（dict_type='benchmark_form' / 'official_benchmark_form'）
"""

import pandas as pd
from typing import List, Optional, Dict, Tuple, Union

__version__ = '1.7.0'

# ============================================================
# 常量定义
# ============================================================

# 基础数据库名
DB_NAME = 'lh_dc_wealth_investment'

# 统计时间类型
STATS_TYPE_POINT = 'point'          # 时点类型
STATS_TYPE_INTERVAL = 'interval'    # 区间类型

# 字典类型（lh_dc_wealth_constant_dict.dict_type）
DICT_TYPE_BENCHMARK_FORM = 'benchmark_form'
DICT_TYPE_OFFICIAL_BENCHMARK_FORM = 'official_benchmark_form'

# 业绩比较基准类型：下限/中枢/上限应为空值的类型集合（v1.5 新增，R076 检查依据）
# 用户 2026-08-20 定义：业绩比较基准类型为下列类型时，业绩比较基准下限（%）、
# 中枢（%）、上限（%）均应为空值；若存在非空值，属于底层数据错误，需提交检查。
BENCHMARK_FORM_NO_BOUND_TYPES = frozenset({
    '单一利率型', '范围利率型',
    '单一债券指数型', '单一股票指数型',
    '范围债券指数型', '范围股票指数型',
    '不设置', '未披露',
})


def benchmark_form_requires_empty_bounds(form_label: str) -> bool:
    """判断业绩比较基准类型（中文标签）是否要求下限/中枢/上限为空值。

    共享判定入口（v1.5 新增，R076 检查依据）：检查规则与导出侧共用本函数，
    避免多处维护类型集合漂移。

    Args:
        form_label: 业绩比较基准类型中文标签（如"单一利率型"、"不设置"）

    Returns:
        bool: True=该类型要求下限/中枢/上限均为空值
    """
    return form_label in BENCHMARK_FORM_NO_BOUND_TYPES


# ============================================================
# 业绩比较基准中枢兜底（规范 40.8，v1.7 新增）
#
# 口径：业绩比较基准中枢**一律要有值**，计算口径 = （上限 + 下限）/ 2；
#   例外：基准类型本身无上下限（BENCHMARK_FORM_NO_BOUND_TYPES，R076 已规定其上下限应为空）
#   → 中枢无源可算，**法定为空**（不判异常）。
# ============================================================

# 中枢与均值比较的容差（浮点）
BENCHMARK_MIDDLE_TOLERANCE = 1e-6


def _to_number(value):
    """数值归一化：可数值化返回 float，否则返回 None。"""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    try:
        if pd.isna(value):
            return None
    except (ValueError, TypeError):
        pass
    if isinstance(value, str) and value.strip() == '':
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def compute_benchmark_middle(min_value, max_value):
    """按（上限 + 下限）/ 2 计算业绩比较基准中枢。

    Args:
        min_value: 业绩比较基准下限（数值/可数值化字符串）
        max_value: 业绩比较基准上限

    Returns:
        float: (下限 + 上限) / 2；任一边缺失/不可数值化 → None（无源可算）
    """
    lo = _to_number(min_value)
    hi = _to_number(max_value)
    if lo is None or hi is None:
        return None
    return (lo + hi) / 2.0


def fill_benchmark_middle(df, min_col=None, max_col=None, middle_col=None):
    """填充业绩比较基准中枢：有上下限时 = (下限+上限)/2；两限皆空保持空。

    仅在有上下限、但中枢为空（或原值与均值不符）时回填均值；无上下限的行不动
    （法定为空）。不修改入参，返回新 DataFrame 与统计信息。

    Args:
        df: 业绩比较基准 DataFrame
        min_col / max_col / middle_col: 列名（None 时按中英文候选探测）

    Returns:
        (out_df, info)：info = {'filled': n, 'skipped_no_bounds': m, 'no_columns': bool}
    """
    info = {'filled': 0, 'skipped_no_bounds': 0, 'no_columns': False}
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return df, info

    def _pick(explicit, candidates):
        if explicit and explicit in df.columns:
            return explicit
        for c in candidates:
            if c in df.columns:
                return c
        return None

    c_min = _pick(min_col, ['业绩比较基准下限（%）', 'benchmark_min', '业绩比较基准下限'])
    c_max = _pick(max_col, ['业绩比较基准上限（%）', 'benchmark_max', '业绩比较基准上限'])
    c_mid = _pick(middle_col, ['业绩比较基准中枢（%）', 'benchmark_middle', '业绩比较基准中枢'])
    if c_min is None or c_max is None or c_mid is None:
        info['no_columns'] = True
        return df, info

    out = df.copy()
    for idx, row in out.iterrows():
        mid = compute_benchmark_middle(row.get(c_min), row.get(c_max))
        if mid is None:
            info['skipped_no_bounds'] += 1
            continue
        cur = _to_number(row.get(c_mid))
        if cur is None or abs(cur - mid) > BENCHMARK_MIDDLE_TOLERANCE:
            out.at[idx, c_mid] = mid
            info['filled'] += 1
    return out, info

# 指数型 is_range 字段：1=下限，2=上限
IS_RANGE_LOWER = 1
IS_RANGE_UPPER = 2

# weight_value 空值默认值（百分比口径，如 100 代表 100%）
WEIGHT_DEFAULT = 100.0

# 浮动调整值存储比例：存储值已×100（如 2.0 代表 2%），还原为小数时 ÷100
FLOATING_SCALE = 100.0

# 数据导出强制字段（统一规范）：所有业绩比较基准数据导出必须包含
MANDATORY_EXPORT_FIELDS = ['benchmark_form', 'official_benchmark_form']

# 汇总表导出必备字段（v1.1 新增）：业绩比较基准生效起止日期 + 下限/中枢/上限/公式
SUMMARY_MANDATORY_FIELDS = [
    'benchmark_start_date', 'benchmark_end_date',
    'benchmark_min', 'benchmark_middle', 'benchmark_max', 'conclusion',
]

# 汇总表表结构字段顺序（来源：基础数据库_字典.md lh_dc_wealth_benchmark_summary）
# 导出时按此顺序排列（新增列如字典转义标签列追加在末尾）
SUMMARY_TABLE_COLUMN_ORDER = [
    'id', 'sub_id', 'benchmark_start_date', 'benchmark_end_date',
    'benchmark_form', 'official_benchmark_form',
    'benchmark_min', 'benchmark_middle', 'benchmark_max',
    'conclusion', 'benchmark_id', 'valid', 'create_time', 'update_time',
]


# ============================================================
# 日期筛选规则（按统计时间类型严格执行）
# ============================================================

def build_benchmark_date_filter(stat_type: str,
                                stat_date: Optional[str] = None,
                                period_start: Optional[str] = None,
                                period_end: Optional[str] = None) -> str:
    """根据统计时间类型构建业绩比较基准汇总表的日期筛选条件。

    筛选规则（严格按统计时间类型执行）：
      - 时点类型：benchmark_start_date ≤ 统计日期
                  AND（benchmark_end_date IS NULL OR benchmark_end_date ≥ 统计日期）
      - 区间类型：benchmark_start_date ≤ 统计周期结束日期
                  AND（benchmark_end_date IS NULL OR benchmark_end_date ≥ 统计周期开始日期）
      - 备注：benchmark_end_date 为空（NULL）表示该业绩比较基准仍在生效（无结束日期），
        视为覆盖统计日期/统计周期（2026-08-13 实证：汇总表 valid=1 记录中 53 万+ 条
        结束日期为空，严格比较会漏掉绝大多数生效中基准）

    Args:
        stat_type: 统计时间类型（STATS_TYPE_POINT / STATS_TYPE_INTERVAL）
        stat_date: 统计日期（时点类型必填）
        period_start: 统计周期开始日期（区间类型必填）
        period_end: 统计周期结束日期（区间类型必填）

    Returns:
        str: 以 "AND " 开头的日期筛选条件，可直接拼接进 WHERE 子句

    Raises:
        ValueError: 参数缺失或统计时间类型不支持
    """
    if stat_type == STATS_TYPE_POINT:
        if not stat_date:
            raise ValueError('时点类型统计必须提供 stat_date（统计日期）')
        return (
            f"AND benchmark_start_date <= '{stat_date}' "
            f"AND (benchmark_end_date IS NULL OR benchmark_end_date >= '{stat_date}')"
        )
    elif stat_type == STATS_TYPE_INTERVAL:
        if not period_start or not period_end:
            raise ValueError('区间类型统计必须提供 period_start 与 period_end（统计周期起止日期）')
        return (
            f"AND benchmark_start_date <= '{period_end}' "
            f"AND (benchmark_end_date IS NULL OR benchmark_end_date >= '{period_start}')"
        )
    raise ValueError(f'不支持的统计时间类型: {stat_type}，仅支持 {STATS_TYPE_POINT}/{STATS_TYPE_INTERVAL}')


# ============================================================
# 每产品"生效"基准唯一化（v1.6 新增，K4：统计底稿口径落地）
#
# 《业绩比较基准导出底层逻辑.md》§统计底稿口径 规则 4：统计底稿若每个产品仅保留
# 一条基准，默认口径为"最新生效"（valid=1 且按 benchmark_start_date DESC, id DESC
# 取首条），不得由脚本自行发明口径。本节即该口径的**唯一共享实现**：
#   - 空 as_of_date → "最新生效"（不限定统计时点）；
#   - 给 as_of_date → "统计时点生效"（先收敛到该时点仍生效的区间，再取最新一条）。
# ============================================================

# 生效口径标识
BENCHMARK_PICK_LATEST_EFFECTIVE = 'latest_effective'   # 最新生效（不限定统计时点）
BENCHMARK_PICK_AS_OF_EFFECTIVE = 'as_of_effective'     # 统计时点生效

# 汇总表默认列名（英文口径；中文交付列由调用方传参覆盖）
BENCHMARK_SUB_ID_COL = 'sub_id'
BENCHMARK_START_COL = 'benchmark_start_date'
BENCHMARK_END_COL = 'benchmark_end_date'
BENCHMARK_ID_COL = 'id'

# 每产品唯一化时的内部临时列
_EFF_START_TMP = '__eff_start_ts'
_EFF_ID_TMP = '__eff_id_num'


def _to_ts(value):
    """日期值归一化（兼容字符串/date/datetime/NaT），不可解析返回 pd.NaT。"""
    if value is None:
        return pd.NaT
    try:
        return pd.to_datetime(value, errors='coerce')
    except (ValueError, TypeError):
        return pd.NaT


def benchmark_is_effective_at(start_value, end_value, as_of_date) -> bool:
    """判断单条业绩比较基准在统计时点是否"生效"。

    生效 = 生效日期 ≤ 统计日期 且（结束日期为空 或 结束日期 ≥ 统计日期）。
    结束日期为空（NULL）表示该基准仍在生效，视为覆盖统计日期
    （与 build_benchmark_date_filter 空结束日期语义一致）。

    Args:
        start_value: 业绩比较基准生效日期
        end_value: 业绩比较基准结束日期（可为空）
        as_of_date: 统计日期（YYYY-MM-DD）

    Returns:
        bool: True=该基准在统计时点生效；参数不可解析返回 False
    """
    as_of_ts = _to_ts(as_of_date)
    if pd.isna(as_of_ts):
        return False
    start_ts = _to_ts(start_value)
    if pd.isna(start_ts) or start_ts > as_of_ts:
        return False
    end_ts = _to_ts(end_value)
    if pd.isna(end_ts):
        return True
    return end_ts >= as_of_ts


def select_effective_benchmark_per_product(
        df: pd.DataFrame,
        as_of_date: Optional[str] = None,
        sub_id_col: str = BENCHMARK_SUB_ID_COL,
        start_col: str = BENCHMARK_START_COL,
        end_col: str = BENCHMARK_END_COL,
        id_col: str = BENCHMARK_ID_COL) -> pd.DataFrame:
    """每产品唯一化"生效"业绩比较基准（K4：把文档规则 4 落成共享口径）。

    判定逻辑：
      1. 可选按统计时点过滤生效区间：as_of_date 非空时，仅保留
         benchmark_start_date ≤ as_of_date 且（benchmark_end_date 为空 或
         benchmark_end_date ≥ as_of_date）的记录；
      2. 按 (benchmark_start_date 倒序, id 倒序) 排序（空值排最后）；
      3. 按 sub_id 去重保留首条 → 每个 sub_id 恰好一条"生效"基准。

    空 as_of_date 即"最新生效"口径（不限定统计时点）；给 as_of_date 即
    "统计时点生效"口径。两种口径下排序与去重规则一致，仅第 1 步是否收敛生效区间不同。

    Args:
        df: 业绩比较基准汇总表 DataFrame（应含 sub_id / benchmark_start_date /
            benchmark_end_date / id；后续两列缺失时按可用列降级排序）
        as_of_date: 统计日期（YYYY-MM-DD）；None = 不按时点过滤（取最新生效）
        sub_id_col / start_col / end_col / id_col: 列名（默认汇总表英文列名；
            中文交付列由调用方传入，如 '子产品ID' / '业绩比较基准生效日期' 等）

    Returns:
        DataFrame: 每个 sub_id 一条生效基准（保留原列，index 已重置）

    Raises:
        ValueError: df 缺少 sub_id 列（无法按产品唯一化）
    """
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return df.copy() if isinstance(df, pd.DataFrame) else pd.DataFrame()
    if sub_id_col not in df.columns:
        raise ValueError(
            f'select_effective_benchmark_per_product 缺少子产品列：{sub_id_col}'
        )

    work = df.copy()

    # 1. 统计时点生效过滤（可选的生效区间收敛）
    if as_of_date:
        as_of_ts = _to_ts(as_of_date)
        if pd.notna(as_of_ts) and start_col in work.columns:
            start_ts = work[start_col].apply(_to_ts)
            keep = start_ts <= as_of_ts
            if end_col in work.columns:
                end_ts = work[end_col].apply(_to_ts)
                keep = keep & (end_ts.isna() | (end_ts >= as_of_ts))
            work = work[keep]
        if work.empty:
            return work.reset_index(drop=True)

    # 2. 按生效口径排序：start DESC, id DESC（空值排最后）
    sort_cols, ascending = [], []
    if start_col in work.columns:
        work[_EFF_START_TMP] = work[start_col].apply(_to_ts)
        sort_cols.append(_EFF_START_TMP)
        ascending.append(False)
    if id_col in work.columns:
        work[_EFF_ID_TMP] = pd.to_numeric(work[id_col], errors='coerce')
        sort_cols.append(_EFF_ID_TMP)
        ascending.append(False)
    if sort_cols:
        work = work.sort_values(sort_cols, ascending=ascending, na_position='last')

    # 3. 按 sub_id 去重取首条（=最新生效）
    work = work.drop_duplicates(subset=[sub_id_col], keep='first')
    work = work.drop(columns=[c for c in (_EFF_START_TMP, _EFF_ID_TMP)
                              if c in work.columns])
    return work.reset_index(drop=True)


# ============================================================
# 数据查询
# ============================================================

def _read_df(db, sql: str) -> pd.DataFrame:
    """执行 SQL 并将结果转换为 DataFrame（空结果返回空 DataFrame）。"""
    result = db.read_data(sql)
    return pd.DataFrame(result) if result else pd.DataFrame()


def query_benchmark_summary(db, stat_type: Optional[str] = None,
                            stat_date: Optional[str] = None,
                            period_start: Optional[str] = None,
                            period_end: Optional[str] = None,
                            extra_where: Optional[str] = None,
                            valid_only: bool = True,
                            columns: Optional[List[str]] = None,
                            include_actual_start_date: bool = False) -> pd.DataFrame:
    """查询业绩比较基准汇总表（常规业务场景的核心查询入口）。

    汇总表按时间维度展示不同时期各类产品的业绩比较基准完整信息，
    常规业务场景下业绩比较基准的查询操作仅需使用此表即可。

    Args:
        db: CMyDb 数据库连接
        stat_type: 统计时间类型（None 则不应用日期筛选，返回全量）
        stat_date: 统计日期（时点类型）
        period_start / period_end: 统计周期起止日期（区间类型）
        extra_where: 附加筛选条件（不含 AND，如 "sub_id IN (...)"）
        valid_only: 是否仅查有效记录（valid = 1）
        columns: 需查询的字段列表（None = 全字段）
        include_actual_start_date: 是否 LEFT JOIN lh_dc_wealth_sub_product
            联查子产品实际成立日期（actual_start_date，R077 检查前置数据，
            v1.5 新增）。开启时自动在查询结果中追加 actual_start_date 列。

    Returns:
        DataFrame: 汇总表查询结果
    """
    from_clause = 'FROM lh_dc_wealth_benchmark_summary'
    if include_actual_start_date:
        base_cols = list(columns) if columns else ['*']
        if '*' not in base_cols and 'actual_start_date' not in base_cols:
            base_cols = base_cols + ['actual_start_date']
        # LEFT JOIN 联查子产品实际成立日期（业绩比较基准生效日期合理性检查 R077）
        from_clause = (
            'FROM lh_dc_wealth_benchmark_summary AS b '
            'LEFT JOIN lh_dc_wealth_sub_product AS s ON s.sub_id = b.sub_id'
        )
        if '*' in base_cols:
            cols = 'b.*, s.`actual_start_date` AS `actual_start_date`'
        else:
            # v1.4 修复：指定列清单 + 联查时统一带别名前缀，避免 sub_id 等重名字段歧义(1052)
            parts = []
            for c in base_cols:
                if c == 'actual_start_date':
                    parts.append('s.`actual_start_date` AS `actual_start_date`')
                else:
                    parts.append(f'b.`{c}` AS `{c}`')
            cols = ', '.join(parts)
    else:
        cols = ', '.join(f'`{c}`' for c in columns) if columns else '*'

    sql = f'SELECT {cols} {from_clause} WHERE 1 = 1'
    if stat_type is not None:
        sql += ' ' + build_benchmark_date_filter(stat_type, stat_date, period_start, period_end)
    if valid_only:
        valid_ref = 'b.valid' if include_actual_start_date else 'valid'
        sql += f' AND {valid_ref} = 1'
    if extra_where:
        sql += f' AND ({extra_where})'
    return _read_df(db, sql)


def query_benchmark_numeric(db, sub_ids: Optional[List[str]] = None,
                            execution_date: Optional[str] = None,
                            valid_only: bool = True,
                            columns: Optional[List[str]] = None) -> pd.DataFrame:
    """查询数值型业绩比较基准历史数据表。

    使用条件：仅当用户明确指定需要单独查询数值型业绩比较基准的详细结果时启用。
    数据内容：提供数值型业绩比较基准特有的详细字段信息，
    包括但不限于持有期限、购买金额等专属属性。

    Args:
        db: CMyDb 数据库连接
        sub_ids: 子产品 ID 列表（None = 全部）
        execution_date: 执行日期（精确匹配）
        valid_only: 是否仅查有效记录（valid = 1）
        columns: 需查询的字段列表（None = 全字段）

    Returns:
        DataFrame: 数值型业绩比较基准明细
    """
    cols = ', '.join(f'`{c}`' for c in columns) if columns else '*'
    sql = f'SELECT {cols} FROM lh_dc_wealth_benchmark_numeric WHERE 1 = 1'
    if sub_ids:
        ids = ','.join(f"'{s}'" for s in sub_ids)
        sql += f' AND sub_id IN ({ids})'
    if execution_date:
        sql += f" AND execution_date = '{execution_date}'"
    if valid_only:
        sql += ' AND valid = 1'
    return _read_df(db, sql)


def query_index_benchmark(db, sub_ids: Optional[List[str]] = None,
                          execution_date: Optional[str] = None,
                          valid_only: bool = True,
                          index_name_map: Optional[Dict] = None) -> pd.DataFrame:
    """查询并解析指数型业绩比较基准（结构化公式解析查询）。

    使用范围：仅用于指数型业绩比较基准的结构化公式解析查询
    （例如明确需要查询涉及的指数构成时），常规查询无需启用。

    返回 DataFrame，每条子产品记录包含：
      - 指数构成公式_下限 / 指数构成公式_上限（按 serial_number 有序拼接）
      - 权重合计_下限 / 权重合计_上限（index_id × weight_value 求和，weight_value 为空默认 100）
      - 浮动下限（%）/ 浮动上限（%）（benchmark_floating 上下限浮动调整值，存储值已×100）

    Args:
        db: CMyDb 数据库连接
        sub_ids: 子产品 ID 列表（None = 全部）
        execution_date: 执行日期（精确匹配）
        valid_only: 是否仅查有效记录（valid = 1）
        index_name_map: 指数名称映射 {index_id: 指数名称}（None 时用 "指数{index_id}" 占位）

    Returns:
        DataFrame: 指数型业绩比较基准解析结果
    """
    cols = ['sub_id', 'execution_date', 'serial_number', 'index_id',
            'weight_value', 'float_value', 'is_range']
    sql = f'SELECT {", ".join(f"`{c}`" for c in cols)} FROM lh_dc_wealth_benchmark_index WHERE 1 = 1'
    if sub_ids:
        ids = ','.join(f"'{s}'" for s in sub_ids)
        sql += f' AND sub_id IN ({ids})'
    if execution_date:
        sql += f" AND execution_date = '{execution_date}'"
    if valid_only:
        sql += ' AND valid = 1'
    index_df = _read_df(db, sql)

    sql_f = ('SELECT sub_id, benchmark_floating_lower_limit, benchmark_floating_upper_limit '
             'FROM lh_dc_wealth_benchmark_floating WHERE 1 = 1')
    if sub_ids:
        ids = ','.join(f"'{s}'" for s in sub_ids)
        sql_f += f' AND sub_id IN ({ids})'
    if valid_only:
        sql_f += ' AND valid = 1'
    floating_df = _read_df(db, sql_f)

    if index_df.empty and floating_df.empty:
        return pd.DataFrame()

    records = []
    all_sub_ids = sorted(set(index_df['sub_id'].tolist()) | set(floating_df['sub_id'].tolist()))
    for sub_id in all_sub_ids:
        sub_index = index_df[index_df['sub_id'] == sub_id]
        formulas = build_index_formula(sub_index.to_dict('records'), index_name_map)
        rec = {
            'sub_id': sub_id,
            '指数构成公式_下限': formulas.get(IS_RANGE_LOWER, ''),
            '指数构成公式_上限': formulas.get(IS_RANGE_UPPER, ''),
            '权重合计_下限': sum_index_weights(sub_index.to_dict('records'), IS_RANGE_LOWER),
            '权重合计_上限': sum_index_weights(sub_index.to_dict('records'), IS_RANGE_UPPER),
            '浮动下限（%）': None,
            '浮动上限（%）': None,
        }
        sub_floating = floating_df[floating_df['sub_id'] == sub_id]
        if len(sub_floating):
            row = sub_floating.iloc[0]
            rec['浮动下限（%）'] = row.get('benchmark_floating_lower_limit')
            rec['浮动上限（%）'] = row.get('benchmark_floating_upper_limit')
        records.append(rec)
    return pd.DataFrame(records)


# ============================================================
# 数据导出统一规范
# ============================================================

def ensure_mandatory_export_fields(df: pd.DataFrame) -> bool:
    """校验导出数据是否包含强制字段 benchmark_form 与 official_benchmark_form。

    统一规范：所有业绩比较基准数据导出时，必须包含
    benchmark_form 与 official_benchmark_form 两个字段。

    Raises:
        ValueError: 缺少强制字段时抛出
    """
    missing = [f for f in MANDATORY_EXPORT_FIELDS if f not in df.columns]
    if missing:
        raise ValueError(
            f'业绩比较基准导出缺少强制字段: {missing}'
            f'（必须包含 {MANDATORY_EXPORT_FIELDS}）'
        )
    return True


def ensure_summary_mandatory_fields(df: pd.DataFrame) -> bool:
    """校验汇总表导出是否包含业绩比较基准生效起止日期与下限/中枢/上限/公式。

    统一规范（v1.1 新增）：lh_dc_wealth_benchmark_summary 导出时，
    必须包含业绩比较基准生效日期（benchmark_start_date）、结束日期
    （benchmark_end_date），以及业绩比较基准下限（benchmark_min）、
    中枢（benchmark_middle）、上限（benchmark_max）、公式（conclusion）。

    Raises:
        ValueError: 缺少必备字段时抛出
    """
    missing = [f for f in SUMMARY_MANDATORY_FIELDS if f not in df.columns]
    if missing:
        raise ValueError(
            f'业绩比较基准汇总表导出缺少必备字段: {missing}'
            f'（必须包含 {SUMMARY_MANDATORY_FIELDS}：生效起止日期/下限/中枢/上限/公式）'
        )
    return True


def reorder_summary_columns(df: pd.DataFrame,
                            columns: Optional[List[str]] = None) -> pd.DataFrame:
    """将汇总表导出列按表结构顺序重排。

    统一规范（v1.1 新增）：lh_dc_wealth_benchmark_summary 导出的字段
    需按表结构顺序排列（见 SUMMARY_TABLE_COLUMN_ORDER）；
    表结构中未包含的列（如字典转义标签列）追加在末尾，保持原相对顺序。

    Args:
        df: 汇总表导出 DataFrame
        columns: 期望顺序（None = SUMMARY_TABLE_COLUMN_ORDER）

    Returns:
        DataFrame: 按表结构顺序重排后的 DataFrame
    """
    order = columns or SUMMARY_TABLE_COLUMN_ORDER
    ordered = [c for c in order if c in df.columns]
    extra = [c for c in df.columns if c not in order]
    return df[ordered + extra]


# 业绩比较基准类型-监管（official_benchmark_form）码值本地映射（v1.3 新增）
# 来源：用户 2026-08-13 提供。lh_dc_wealth_constant_dict 字典表尚无
# dict_type='official_benchmark_form' 条目，转义时先查字典表，未命中用本映射兜底。
YJBJJZXS_JIANGUAN = {
    1: '数值型',
    2: '利率型',
    3: '指数型',
    4: '条件型',
    5: '不设置',
    6: '未披露',
}


def translate_benchmark_forms(df: pd.DataFrame, db, include_official: bool = True,
                              use_log=None) -> pd.DataFrame:
    """对 benchmark_form / official_benchmark_form 进行字典中文转义。

    转义要求（统一规范）：上述两个字段的值必须根据系统字典表
    lh_dc_wealth_constant_dict 做中文转义处理，确保导出结果可读性：
      - benchmark_form           → 筛选 dict_type='benchmark_form'
      - official_benchmark_form  → 筛选 dict_type='official_benchmark_form'

    返回的 DataFrame 保留原始值列，并新增中文标签列：
      - benchmark_form_label（业绩比较基准类型）
      - official_benchmark_form_label（业绩比较基准类型-监管）

    缺失兜底（v1.2 新增，v1.3 增强）：两个字段均为强制导出字段，字典表
    未命中时不得置空——先按本地码值映射转中文，仍无映射再回退保留原始值
    （官方监管码值映射 YJBJJZXS_JIANGUAN：1数值型/2利率型/3指数型/4条件型/
    5不设置/6未披露，用户 2026-08-13 提供）。

    Args:
        df: 包含 benchmark_form / official_benchmark_form 列的 DataFrame
        db: CMyDb 数据库连接（用于查询字典表）
        include_official: 是否同时转义 official_benchmark_form
        use_log: 日志对象（可选）

    Returns:
        DataFrame: 新增中文标签列的 DataFrame
    """
    # 延迟导入：data_extraction_utils 依赖 mydb_module，避免测试环境强依赖
    from data_extraction_utils import apply_dict_labels

    if 'benchmark_form' in df.columns:
        df = apply_dict_labels(df, db, DICT_TYPE_BENCHMARK_FORM, 'benchmark_form',
                               target_col='benchmark_form_label', use_log=use_log)
        df = _fill_missing_form_labels(df, 'benchmark_form', 'benchmark_form_label')
    if include_official and 'official_benchmark_form' in df.columns:
        df = apply_dict_labels(df, db, DICT_TYPE_OFFICIAL_BENCHMARK_FORM,
                               'official_benchmark_form',
                               target_col='official_benchmark_form_label', use_log=use_log)
        df = _fill_missing_form_labels(
            df, 'official_benchmark_form', 'official_benchmark_form_label',
            local_map=YJBJJZXS_JIANGUAN)
    return df


def _fill_missing_form_labels(df: pd.DataFrame, source_col: str, label_col: str,
                              local_map: dict = None) -> pd.DataFrame:
    """强制字段字典未命中时兜底转义。

    兜底顺序：本地码值映射转中文（local_map，如监管类型）→ 仍无映射回退
    保留原始值。原始值为空（NaN）时保持缺失，不做填充。

    Args:
        df: 输入 DataFrame
        source_col: 原始值列（如 official_benchmark_form）
        label_col: 中文标签列（如 official_benchmark_form_label）
        local_map: 本地码值映射 {码值: 中文标签}，可为 None

    Returns:
        DataFrame: 标签列缺失值按兜底规则填充后的 DataFrame
    """
    if label_col in df.columns and source_col in df.columns:
        df[label_col] = df[label_col].fillna(
            df[source_col].map(lambda v: _local_form_label(v, local_map)))
    return df


def _local_form_label(value, local_map: dict):
    """本地映射兜底：码值 -> 中文标签；无映射回退原始值；空值保持缺失。"""
    if value is None:
        return value
    try:
        if isinstance(value, float) and pd.isna(value):
            return value
        key = int(float(value))
        if local_map and key in local_map:
            return local_map[key]
        return str(value)
    except (TypeError, ValueError):
        return str(value)


def translate_open_ended_type(df: pd.DataFrame) -> pd.DataFrame:
    """将 open_ended_type 转义为中文（1:开放期，2:封闭期）。

    Args:
        df: 包含 open_ended_type 列的 DataFrame

    Returns:
        DataFrame: 新增 open_ended_type_label 中文标签列
    """
    from field_value_maps import FIELD_VALUE_MAPS, apply_local_value_map
    return apply_local_value_map(df, 'open_ended_type',
                                 FIELD_VALUE_MAPS['open_ended_type'],
                                 target_col='open_ended_type_label')


# ============================================================
# 指数型业绩比较基准公式解析
# ============================================================

def default_weight(value) -> float:
    """weight_value 归一化：该字段为空值时系统默认取值为 100。

    Args:
        value: weight_value 原始值（存储时已×100，如 50 代表 50%）

    Returns:
        float: 权重值；空值时返回 WEIGHT_DEFAULT（100）
    """
    if value is None:
        return WEIGHT_DEFAULT
    try:
        fv = float(value)
    except (TypeError, ValueError):
        return WEIGHT_DEFAULT
    if pd.isna(fv):
        return WEIGHT_DEFAULT
    return fv


def group_index_rows(index_rows: List[Dict]) -> Dict[int, List[Dict]]:
    """将指数构成行按 is_range（1=下限，2=上限）分组，并按 serial_number 升序排序。

    Args:
        index_rows: lh_dc_wealth_benchmark_index 表的行（dict 列表）

    Returns:
        dict: {is_range: [行, ...]}，每组内按序号（serial_number）升序
    """
    groups: Dict[int, List[Dict]] = {}
    for row in index_rows:
        is_range = int(row.get('is_range') or 0)
        groups.setdefault(is_range, []).append(row)
    for rows in groups.values():
        rows.sort(key=lambda r: int(r.get('serial_number') or 0))
    return groups


def _resolve_index_name(row: Dict, index_name_map: Optional[Dict] = None) -> str:
    """解析指数名称：优先使用 index_name_map（index_id → 指数名称），否则用占位名。"""
    index_id = row.get('index_id')
    if index_name_map and index_id in index_name_map:
        return str(index_name_map[index_id])
    return f'指数{index_id}'


def build_index_formula(index_rows: List[Dict],
                        index_name_map: Optional[Dict] = None) -> Dict[int, str]:
    """按序号对指数构成结果进行有序拼接，构建指数型业绩比较基准公式。

    拼接规则：
      - 同一 is_range（下限/上限）分组内按 serial_number 升序拼接
      - 每项格式为 "指数名称×权重%"，项之间用 " + " 连接
      - 权重取 weight_value（存储时已×100），为空时默认 100

    示例：{1: '沪深300指数×80%', 2: '沪深300指数×80% + 中债综合指数×20%'}

    Args:
        index_rows: lh_dc_wealth_benchmark_index 表的行（dict 列表）
        index_name_map: 指数名称映射 {index_id: 指数名称}（可选）

    Returns:
        dict: {is_range: 公式字符串}
    """
    groups = group_index_rows(index_rows)
    formulas: Dict[int, str] = {}
    for is_range, rows in groups.items():
        if not rows:
            continue
        parts = []
        for r in rows:
            name = _resolve_index_name(r, index_name_map)
            weight = default_weight(r.get('weight_value'))
            parts.append(f'{name}×{weight:g}%')
        formulas[is_range] = ' + '.join(parts)
    return formulas


def sum_index_weights(index_rows: List[Dict], group: int = IS_RANGE_LOWER) -> float:
    """计算指定上下限分组内各指数权重之和（百分比口径）。

    对应计算规则：按照 index_id × weight_value 的方式进行求和运算，
    其中 weight_value 为空时默认取 100。

    Args:
        index_rows: lh_dc_wealth_benchmark_index 表的行（dict 列表）
        group: 分组（IS_RANGE_LOWER=1 下限 / IS_RANGE_UPPER=2 上限）

    Returns:
        float: 权重合计（百分比口径）
    """
    groups = group_index_rows(index_rows)
    rows = groups.get(group, [])
    return float(sum(default_weight(r.get('weight_value')) for r in rows))


# ============================================================
# 浮动调整值处理（lh_dc_wealth_benchmark_floating）
# ============================================================

def restore_floating_value(value) -> Optional[float]:
    """还原浮动调整值：存储值已×100（如 2.0 代表 2%），还原为小数（0.02）。

    用于以小数口径参与计算的场景；若下游以百分比口径直接使用，
    请使用 apply_floating_to_bound() 直接相加。

    Args:
        value: benchmark_floating 中的浮动值（存储时已×100）

    Returns:
        float | None: 还原后的小数值；输入为空时返回 None
    """
    if value is None:
        return None
    try:
        fv = float(value)
    except (TypeError, ValueError):
        return None
    if pd.isna(fv):
        return None
    return fv / FLOATING_SCALE


def apply_floating_to_bound(bound_value, floating_value) -> Optional[float]:
    """将浮动调整值加到对应的业绩比较基准上下限。

    注意：浮动调整值存储时已×100（如 2.0 代表 2%），与上下限
    （benchmark_min / benchmark_max 等，"数据带%"）口径一致，直接相加。

    Args:
        bound_value: 业绩比较基准上下限值（百分比口径）
        floating_value: 浮动调整值（存储值，百分比口径）

    Returns:
        float | None: 调整后的上下限；两者均为空时返回 None
    """
    def _is_empty(v):
        if v is None:
            return True
        try:
            return bool(pd.isna(float(v)))
        except (TypeError, ValueError):
            return False

    if _is_empty(bound_value):
        return None if _is_empty(floating_value) else float(floating_value)
    if _is_empty(floating_value):
        return float(bound_value)
    return float(bound_value) + float(floating_value)


def format_floating_percent(value, decimals: int = 4) -> str:
    """将浮动调整值格式化为可读的百分比字符串。

    存储值即百分比口径（如 2.0 → "2.0%"），仅做显示格式化，不做数值换算。

    Args:
        value: 浮动调整值（存储值，百分比口径）
        decimals: 保留小数位数

    Returns:
        str: 格式化后的百分比字符串；输入为空时返回空字符串
    """
    if value is None:
        return ''
    try:
        fv = float(value)
    except (TypeError, ValueError):
        return ''
    if pd.isna(fv):
        return ''
    text = f'{fv:.{decimals}f}'.rstrip('0').rstrip('.')
    return f'{text}%'


# ============================================================
# 需求主题归属判定（v1.4 新增）
# ============================================================
# 规则（2026-08-14 用户确认，权威落点见《业绩比较基准导出底层逻辑.md》§1.1、
# 《净值计算指标导出底层逻辑.md》§6）：
#   1. 需求提到"业绩比较基准"但**未涉及"净值指标计算"相关内容**
#      → 默认用户选择的是**产品层面的业绩比较基准数据**，
#        进入**业绩比较基准业务主题**（产品级业绩比较基准导出）。
#   2. 需求同时提到"业绩比较基准"与"净值指标计算"相关内容
#      → 必须确认两个内容：
#        ① 是否需要导出**产品级业绩比较基准内容**（即进入业绩比较基准业务主题）；
#        ② 根据**净值计算指标业务主题**，是否需要导出**业绩比较基准的表现**。

# 净值指标计算业务主题内容关键词（用于判定需求是否涉及"净值指标计算"相关内容）
# 命中任一关键词即视为需求包含净值指标计算相关内容（走"双主题确认"分支）
NET_VALUE_METRIC_CONTENT_KEYWORDS: Tuple[str, ...] = (
    '净值指标计算',          # 直接点名业务主题
    '净值计算指标',          # 别名
    '指标计算',              # 任务分类
    '年化收益率',            # 收益率类指标
    '最大回撤',              # 风险类指标
    '波动率',                # 风险类指标
    '夏普',                  # 风险调整收益类
    '卡玛',                  # 风险调整收益类
    '偏离度',                # 基准偏离度（净值指标联动口径）
    '固定费前收益率',        # 收益率类
    '跟踪误差',              # 跟踪与误差类
    '信息比率',              # 跟踪与误差类
    '投资周期',              # 投资周期类
)

# 业务主题归属枚举
SCOPE_BENCHMARK_TOPIC = 'benchmark_topic'   # 仅业绩比较基准 → 业绩比较基准业务主题
SCOPE_BOTH = 'both'                          # 同时涉及 → 双主题确认
SCOPE_NONE = 'none'                          # 未提到业绩比较基准


def infer_benchmark_requirement_scope(content: str = '') -> Dict:
    """根据用户需求内容判定业绩比较基准相关需求的业务主题归属（v1.4 新增）。

    需求主题归属判定规则：
      1. 需求提到"业绩比较基准"但未涉及"净值指标计算"相关内容
         → 默认用户选择的是**产品层面的业绩比较基准数据**，进入**业绩比较基准
           业务主题**（产品级业绩比较基准导出，走 export_benchmark_summary）。
      2. 需求同时提到"业绩比较基准"与"净值指标计算"相关内容
         → 必须确认两个内容：
           ① 是否需要导出产品级业绩比较基准内容（即进入业绩比较基准业务主题）；
           ② 根据净值计算指标业务主题，是否需要导出业绩比较基准的表现
              （基准值/是否超过（是/否）/偏离度，即净值指标联动口径）。

    Args:
        content: 用户需求内容（任务内容/需求描述，可含母/子产品、机构、
                 日期、指标口径等自然语言表述）

    Returns:
        Dict:
          - mentions_benchmark: bool 需求是否提到"业绩比较基准"
          - mentions_net_value_metric: bool 需求是否涉及"净值指标计算"相关内容
          - scope: str 业务主题归属
              'benchmark_topic'：仅业绩比较基准 → 业绩比较基准业务主题（产品层面数据）
              'both'：同时涉及 → 双主题，需按两项确认
              'none'：未提到业绩比较基准（本判定不适用）
          - default_product_level: bool 默认是否取产品层面业绩比较基准数据
              （仅 benchmark_topic 分支为 True）
          - confirmations_needed: list 需要确认的内容描述列表
              （both 分支为两项；其余分支为空）
    """
    content = content or ''
    mentions_benchmark = '业绩比较基准' in content
    mentions_net_value_metric = any(kw in content for kw in NET_VALUE_METRIC_CONTENT_KEYWORDS)

    if not mentions_benchmark:
        return {
            'mentions_benchmark': False,
            'mentions_net_value_metric': mentions_net_value_metric,
            'scope': SCOPE_NONE,
            'default_product_level': False,
            'confirmations_needed': [],
        }
    if mentions_net_value_metric:
        return {
            'mentions_benchmark': True,
            'mentions_net_value_metric': True,
            'scope': SCOPE_BOTH,
            'default_product_level': False,
            'confirmations_needed': [
                '是否需要导出产品级业绩比较基准内容（即进入业绩比较基准业务主题）',
                '根据净值计算指标业务主题，是否需要导出业绩比较基准的表现',
            ],
        }
    return {
        'mentions_benchmark': True,
        'mentions_net_value_metric': False,
        'scope': SCOPE_BENCHMARK_TOPIC,
        'default_product_level': True,
        'confirmations_needed': [],
    }
