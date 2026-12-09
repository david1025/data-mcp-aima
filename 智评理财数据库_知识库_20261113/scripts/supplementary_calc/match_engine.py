# -*- coding: utf-8 -*-
"""
match_engine - 净值指标补充计算：结果A / 结果B 匹配模块

职责：
  1. 读取系统导出结果（结果A，Excel 主汇总表，表头在第 4 行）。
  2. 按子产品 ID 将结果A行与线下计算结果（结果B，各计算表 DataFrame）关联。
  3. 对结果A每个指标列，从结果B对应表取出（转换后）值，生成逐字段匹配明细。
  4. 导出「字段匹配结果 Excel」供人工核对，作为数据替换前的确认依据。

匹配口径：
  - 收益率类指标：现金管理类产品 -> 复利表（annualized_compound_return_table），
    其他产品 -> 单利表（annualized_simple_return_table）。
  - 统计日期：结果A各指标块统计日期列 与 结果B calculate_date 精确匹配。
  - 单位：结果B 风险类指标（最大回撤/波动率等）为小数，结果A 为百分比，替换时 ×100；
    收益率类已 ×100，直接使用。
  - "是否超过业绩比较基准"：结果B 的 _below_benchmark_lower 为 0/1（产品低于下限），
    结果A 为"是/否"文本，语义相反（0 -> 是，1 -> 否）。
"""

import os
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from export_sheet_constants import find_main_data_sheet

from field_mapping import (
    AColumnPattern,
    build_b_to_a_mapping,
    find_b_field_for_a_column,
    get_metric_multiplier,
    parse_a_column,
    summarize_mapping,
)

# ============================================================
# 基础信息列（结果A 前 21 列，不参与指标匹配）
# ============================================================
BASIC_INFO_COLS = [
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码', '母产品名称', '子产品名称',
    '发行机构', '发行机构类型', '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明', '风险等级', '投资性质', '投资性质二级', '开放类型', '募集币种',
    '最短持有期限（天）', '是否初始份额', '是否多份额', '子产品主标识',
]
SUB_ID_COL = '子产品ID'
INVESTMENT_TYPE_COL = '投资性质'
CASH_MGMT_TYPE = '现金管理类'


# ============================================================
# 结果A 读取
# ============================================================

def load_result_a(excel_path: str) -> Tuple[pd.DataFrame, str]:
    """读取结果A（Excel），返回 (DataFrame, sheet名)

    结果A 布局约定（见《净值计算指标导出底层逻辑》§17.2）：
      第 1-2 行留空，第 3 行顶部提示，第 4 行表头，第 5 行起数据。
    """
    if not os.path.exists(excel_path):
        raise FileNotFoundError(f'结果A文件不存在: {excel_path}')
    xl = pd.ExcelFile(excel_path)
    sheet_name = find_main_data_sheet(xl.sheet_names) or xl.sheet_names[0]
    df = pd.read_excel(excel_path, sheet_name=sheet_name, header=3)
    # 清理完全空白的行/列
    df = df.dropna(how='all').dropna(axis=1, how='all')
    return df, sheet_name


def find_sub_id_column(df: pd.DataFrame) -> str:
    """定位子产品ID列（兼容不同命名）"""
    for cand in ('子产品ID', 'sub_id', 'sub_product_id', 'sub_productid'):
        if cand in df.columns:
            return cand
    raise ValueError(
        f'结果A中未找到子产品ID列，实际列: {list(df.columns)[:30]}'
    )


def identify_metric_columns(df: pd.DataFrame) -> List[str]:
    """识别结果A中参与指标匹配的列（排除基础信息列）"""
    metric_cols = []
    for col in df.columns:
        if col in BASIC_INFO_COLS or col in ('子产品主标识',):
            continue
        if col in ('子产品ID', '产品ID'):
            continue
        pattern = parse_a_column(str(col))
        if pattern.suffix_type in ('value', 'benchmark_value', 'below', 'deviation', 'stat_date'):
            metric_cols.append(col)
    return metric_cols


# ============================================================
# 结果B 取值
# ============================================================

def _table_name_for_base(base: str) -> str:
    """由结果B指标基名推导计算表名"""
    return f'{base}_table'


def _yield_base_priority(investment_type: str) -> List[str]:
    """收益率表选择：现金管理类 -> 复利表，其他 -> 单利表"""
    if investment_type == CASH_MGMT_TYPE:
        return ['annualized_compound_return', 'annualized_simple_return']
    return ['annualized_simple_return', 'annualized_compound_return']


def _match_row_by_calculate_date(
    table_df: pd.DataFrame,
    stat_date,
) -> Optional[pd.Series]:
    """在结果B表中按 calculate_date 精确匹配一行"""
    if table_df is None or table_df.empty or 'calculate_date' not in table_df.columns:
        return None
    if stat_date is None or (isinstance(stat_date, float) and np.isnan(stat_date)):
        return None
    target = pd.Timestamp(stat_date)
    calc = pd.to_datetime(table_df['calculate_date'], errors='coerce')
    mask = calc == target
    if mask.any():
        return table_df.loc[mask].iloc[0]
    # 兜底：取 target 之前最近一行
    before = table_df.loc[calc <= target]
    if not before.empty:
        return before.loc[before['calculate_date'].idxmax()]
    return None


def _convert_below_value(product_val, benchmark_val) -> Optional[str]:
    """计算"是否超过业绩比较基准XX"（严格大于 -> 是）"""
    if product_val is None or benchmark_val is None:
        return None
    return '是' if product_val > benchmark_val else '否'


def _convert_deviation(product_val, benchmark_val) -> Optional[float]:
    """计算与业绩比较基准XX的偏离度（产品值 - 基准值）"""
    if product_val is None or benchmark_val is None:
        return None
    return product_val - benchmark_val


def resolve_b_value(
    a_column: str,
    pattern: AColumnPattern,
    result_b_tables: Dict[str, pd.DataFrame],
    investment_type: Optional[str],
    stat_date,
    all_b_fields: Dict[str, List[str]],
    inherit_bases: Optional[List[str]] = None,
) -> Tuple[Optional[object], Optional[str], Optional[str], str]:
    """为单个结果A列解析结果B取值

    Args:
        a_column: 结果A列名
        pattern: 解析后的结果A列模式
        result_b_tables: 结果B各计算表 {表名: DataFrame}
        investment_type: 产品投资性质（用于收益率表选择）
        stat_date: 该指标块的统计日期
        all_b_fields: 各表字段名集合 {表名: [字段]}
        inherit_bases: 继承的指标基名候选（偏离度列名不含指标名时由上下文提供）

    Returns:
        (value, b_field, table_name, note)
        - value: 转换后的值（结果A口径）
        - b_field: 命中的结果B字段名
        - table_name: 命中的结果B表名
        - note: 备注（如"×100"、"计算得到"、"未匹配"等）
    """
    # 统计日期列：直接返回结果A中的值（不替换）
    if pattern.suffix_type == 'stat_date':
        return None, 'calculate_date', None, 'stat_date'

    # 确定候选基名顺序（收益率按产品类型优先；偏离度用上下文继承）
    valid = pattern.base_candidates
    if pattern.suffix_type == 'deviation' and inherit_bases:
        valid = inherit_bases
    elif pattern.metric_cn == '年化收益率' and pattern.base_candidates:
        priority = _yield_base_priority(investment_type or '')
        # 过滤出在结果A指标候选内的基名，保持优先级
        filtered = [b for b in priority if b in pattern.base_candidates]
        if filtered:
            valid = filtered

    # 逐个基名尝试：找到对应表并定位字段
    for base in valid:
        table_name = _table_name_for_base(base)
        table_df = result_b_tables.get(table_name)
        if table_df is None:
            continue
        fields = all_b_fields.get(table_name, list(table_df.columns))
        # 偏离度等上下文列使用 valid 作为候选基名覆盖
        b_field, match_type = find_b_field_for_a_column(
            a_column, fields, base_override=valid if pattern.suffix_type == 'deviation' else None,
        )
        if b_field is None:
            continue

        row = _match_row_by_calculate_date(table_df, stat_date)
        if row is None:
            return None, b_field, table_name, '结果B中未找到对应统计日期的数据'

        multiplier = get_metric_multiplier(base)
        raw_value = row.get(b_field)

        # 是否超过 / 偏离度：需要产品主值与基准值
        if pattern.suffix_type in ('below', 'deviation'):
            part_en = {'下限': 'benchmark_lower', '上限': 'benchmark_upper', '中枢': 'benchmark_middle'}[
                pattern.benchmark_part or '下限']
            product_field = f'{pattern.period}_{base}'
            benchmark_field = f'{pattern.period}_{base}_{part_en}'
            product_val = row.get(product_field)
            benchmark_val = row.get(benchmark_field)
            if pattern.suffix_type == 'below':
                # "是否超过"为无量纲比较，不受 ×100 影响
                value = _convert_below_value(product_val, benchmark_val)
                return value, b_field, table_name, '按 产品值>基准值 计算'
            # 偏离度结果A为百分比口径，需应用指标乘数（如最大回撤 ×100）
            value = _convert_deviation(product_val, benchmark_val)
            if value is not None and multiplier != 1:
                value = round(value * multiplier, 10)
            note = '按 产品值-基准值 计算' + ('（×100）' if multiplier == 100 else '')
            return value, b_field, table_name, note

        # 主值 / 基准值：按乘数转换
        if raw_value is None or (isinstance(raw_value, float) and np.isnan(raw_value)):
            return None, b_field, table_name, '结果B中该字段为空'
        try:
            converted = float(raw_value) * multiplier
        except (TypeError, ValueError):
            return raw_value, b_field, table_name, '非数值，原样返回'
        note = '×100' if multiplier == 100 else ''
        return converted, b_field, table_name, note

    return None, None, None, '未匹配到结果B字段'


# ============================================================
# 匹配主流程
# ============================================================

def _values_equal(v1, v2, tolerance: int = 6) -> bool:
    """数值比较（容差）：空值均视为相等"""
    if v1 is None or v2 is None:
        return v1 is None and v2 is None
    if isinstance(v1, float) and np.isnan(v1):
        return isinstance(v2, float) and np.isnan(v2) or v2 is None
    if isinstance(v2, float) and np.isnan(v2):
        return False
    try:
        return round(float(v1), tolerance) == round(float(v2), tolerance)
    except (TypeError, ValueError):
        return str(v1) == str(v2)


def _find_stat_date_col(metric_col: str, stat_date_cols: Dict[str, str]) -> Optional[str]:
    """为指标列寻找所属指标块的统计日期列（最长族名匹配）

    统计日期列族名（如"收益率"）与指标列指标名（如"年化收益率"）不完全一致，
    采用"指标列名包含统计日期族名"的最长匹配。
    """
    if not stat_date_cols:
        return None
    best = None
    best_len = -1
    for family, col in stat_date_cols.items():
        if family and family in str(metric_col) and len(family) > best_len:
            best = col
            best_len = len(family)
    return best


def build_match_frame(
    result_a_df: pd.DataFrame,
    result_b: Dict[str, Dict[str, Optional[pd.DataFrame]]],
    product_ids: List[str],
) -> pd.DataFrame:
    """构建逐产品逐字段的匹配明细 DataFrame

    Args:
        result_a_df: 结果A DataFrame（load_result_a 返回）
        result_b: 线下计算结果 {product_id: {表名: DataFrame}}
        product_ids: 本次需要补充计算的子产品 ID 列表

    Returns:
        匹配明细 DataFrame，每行 = (子产品ID, 结果A列, 结果A旧值, 结果B字段, 结果B新值, 是否一致, 备注)
    """
    from calculator_runner import collect_all_b_fields

    all_b_fields = collect_all_b_fields(result_b)
    sub_id_col = find_sub_id_column(result_a_df)
    metric_cols = identify_metric_columns(result_a_df)

    # 定位各指标块的统计日期列（如 收益率统计日期 / 最大回撤统计日期）
    stat_date_cols: Dict[str, str] = {}  # 族名 -> 统计日期列名
    for col in metric_cols:
        pattern = parse_a_column(str(col))
        if pattern.suffix_type == 'stat_date':
            stat_date_cols.setdefault(pattern.metric_cn, col)

    # 子产品ID -> 结果A行
    a_rows_by_sub = {}
    for idx, row in result_a_df.iterrows():
        sub_id = row.get(sub_id_col)
        if sub_id is not None and not (isinstance(sub_id, float) and np.isnan(sub_id)):
            a_rows_by_sub.setdefault(str(sub_id), row)

    records = []
    # 偏离度列上下文：{周期: 前序指标列提供的基名候选}
    last_bases_by_period: Dict[str, List[str]] = {}
    # 前序统计日期列（供偏离度等无族名列继承）
    last_stat_date_col: Optional[str] = None
    for pid in product_ids:
        pid_str = str(pid)
        row = a_rows_by_sub.get(pid_str)
        if row is None:
            records.append({
                '子产品ID': pid_str, '结果A列名': '(整行)', '结果A旧值': None,
                '结果B字段名': None, '结果B新值': None, '是否一致': None,
                '备注': '结果A中未找到该子产品ID',
            })
            continue
        investment_type = row.get(INVESTMENT_TYPE_COL)
        if investment_type is not None:
            investment_type = str(investment_type)
        b_tables = result_b.get(pid_str, {})
        if not b_tables:
            records.append({
                '子产品ID': pid_str, '结果A列名': '(整行)', '结果A旧值': None,
                '结果B字段名': None, '结果B新值': None, '是否一致': None,
                '备注': '结果B中无该产品的计算结果',
            })
            continue

        for a_col in metric_cols:
            pattern = parse_a_column(str(a_col))
            # 统计日期列：作为指标块的匹配锚点，不产生替换项
            if pattern.suffix_type == 'stat_date':
                last_stat_date_col = a_col
                records.append({
                    '子产品ID': pid_str, '结果A列名': a_col, '结果A旧值': row.get(a_col),
                    '结果B字段名': 'calculate_date', '结果B新值': row.get(a_col),
                    '是否一致': True, '备注': '统计日期（匹配锚点，不替换）',
                })
                continue
            # 定位该指标块的统计日期（族名最长匹配；偏离度等无族名列继承前序统计日期）
            stat_date_col = _find_stat_date_col(a_col, stat_date_cols) or last_stat_date_col
            stat_date = row.get(stat_date_col) if stat_date_col else None
            # 偏离度列名不含指标名，需继承同周期前序指标列（主值/基准值/是否超过）的基名候选
            inherit_bases = None
            if pattern.suffix_type == 'deviation':
                inherit_bases = last_bases_by_period.get(pattern.period)
            old_value = row.get(a_col)
            new_value, b_field, table_name, note = resolve_b_value(
                a_col, pattern, b_tables, investment_type, stat_date, all_b_fields,
                inherit_bases=inherit_bases,
            )
            # 记录上下文：主值/基准值/是否超过列提供基名候选（供后续偏离度列继承）
            if pattern.base_candidates:
                last_bases_by_period[pattern.period] = pattern.base_candidates
            records.append({
                '子产品ID': pid_str,
                '结果A列名': a_col,
                '结果A旧值': old_value,
                '结果B字段名': b_field,
                '结果B新值': new_value,
                '是否一致': _values_equal(old_value, new_value),
                '备注': note,
            })

    return pd.DataFrame(records)


def save_match_excel(
    match_df: pd.DataFrame,
    output_dir: str,
    timestamp: str,
    product_ids: List[str],
) -> str:
    """导出字段匹配结果 Excel（供人工核对）"""
    os.makedirs(output_dir, exist_ok=True)
    file_path = os.path.join(output_dir, f'净值指标补充计算_字段匹配_{timestamp}.xlsx')
    with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
        # Sheet1：匹配汇总
        total = len(match_df) if not match_df.empty else 0
        matched = int(match_df['结果B字段名'].notna().sum()) if not match_df.empty else 0
        same = int(match_df['是否一致'].fillna(False).astype(bool).sum()) if not match_df.empty else 0
        diff = matched - same
        missing = total - matched
        summary = pd.DataFrame({
            '统计项': ['参与匹配的子产品ID数', '匹配字段项数', '一致项数', '差异项数', '未匹配项数'],
            '数值': [len(product_ids), matched, same, diff, missing],
        })
        summary.to_excel(writer, sheet_name='匹配汇总', index=False)
        # Sheet2：匹配明细
        if not match_df.empty:
            match_df.to_excel(writer, sheet_name='匹配明细', index=False)
        # Sheet3：未匹配字段清单
        unmapped = match_df[match_df['结果B字段名'].isna()] if not match_df.empty else match_df
        if not unmapped.empty:
            unmapped[['子产品ID', '结果A列名', '备注']].drop_duplicates().to_excel(
                writer, sheet_name='未匹配清单', index=False)
        # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
        from disclaimer_sheet import add_disclaimer_sheet
        add_disclaimer_sheet(writer.book)
    return file_path
