# -*- coding: utf-8 -*-
"""
field_mapping - 净值指标补充计算：字段映射模块

职责：
  1. 建立「Index_Calculator_module 计算结果（结果B，英文列名）」
     与「系统导出结果（结果A，中文列名）」之间的字段映射关系。
  2. 处理两者列名存在细微差异的情况：
       - 结果B 收益率已 ×100，风险类指标为小数（结果A 需 ×100）
       - 结果B 的 _below_benchmark_lower 为 0/1，结果A 为"是/否"文本
       - 部分指标基名存在同义词（如 deviation/dev、info_ratio/information_ratio 等）
  3. 提供精确匹配 + 归一化模糊匹配两级查找，未匹配列进入"未匹配清单"。

使用方式：
    from field_mapping import (
        PERIOD_CN_MAP, METRIC_CN_MAP, METRIC_MULTIPLIER,
        build_b_to_a_mapping, find_b_field_for_a_column,
    )
"""

import re
from typing import Dict, List, Optional, Tuple

# ============================================================
# 一、周期（时间窗口）映射：结果B字段前缀 -> 结果A中文窗口
# ============================================================
# 依据《净值计算指标导出底层逻辑》§13.3 时间窗口与列名前缀对照表
PERIOD_CN_MAP = {
    'seven_day': '近7日',
    'month': '近1月',
    'quarter': '近3月',
    'half': '近半年',
    'one_year': '近1年',
    'two_year': '近2年',
    'three_year': '近3年',
    'this_month': '本月以来',
    'this_quarter': '本季以来',
    'this_year': '今年以来',
    'establishment': '成立以来',
}
# 反向映射：中文窗口 -> 结果B字段前缀（多个中文可能对应同一前缀，取第一个命中）
CN_PERIOD_MAP = {}
for _period, _cn in PERIOD_CN_MAP.items():
    CN_PERIOD_MAP.setdefault(_cn, _period)

# ============================================================
# 二、指标基名映射：结果B指标基名 -> 结果A中文指标名
# ============================================================
METRIC_CN_MAP = {
    'accumulated_return': '累计收益率',
    'annualized_simple_return': '年化收益率',
    'annualized_compound_return': '年化收益率',
    'annualized_simple_daily_return': '年化日收益率',
    'annualized_compound_daily_return': '年化日收益率',
    'before_fixed_fee_accumulated_return': '固定费前累计收益率',
    'before_fixed_fee_annualized_simple_return': '固定费前年化收益率',
    'before_fixed_fee_annualized_compound_return': '固定费前年化收益率',
    'max_drawdown': '最大回撤',
    'volatility_seven_day_basis': '波动率',
    'downward_volatility_seven_day_basis': '下行波动率',
    'skewness_seven_day_basis': '偏度',
    'kurtosis_seven_day_basis': '峰度',
    'sharpe_seven_day_basis': '夏普比率',
    'sortino_seven_day_basis': '索提诺比率',
    'calmar_seven_day_basis': '卡玛比率',
    'beta_seven_day_basis': 'Beta',
    'jensen_seven_day_basis': 'Jensen',
    'alpha_seven_day_basis': 'Jensen',
    'tracking_error_seven_day_basis': '跟踪误差',
    'information_ratio_seven_day_basis': '信息比率',
    'net_value_under_one_ratio': '破净率',
    'accumulated_net_value_under_one_ratio': '累计破净率',
    'positive_return': '正收益占比',
    'annualized_simple_mean_excess_return': '年化平均超额收益率',
    'excess_return': '超额收益率',
    'annualized_mean_excess_return': '年化平均超额收益率',
}
# 反向映射：中文指标名 -> 候选结果B基名列表
# 细微差异处理：一个中文指标可能对应多个英文基名（如"Jensen"可能为 jensen_seven_day_basis 或 alpha_seven_day_basis）
CN_METRIC_CANDIDATES = {
    '累计收益率': ['accumulated_return'],
    '年化收益率': ['annualized_simple_return', 'annualized_compound_return'],
    '年化日收益率': ['annualized_simple_daily_return', 'annualized_compound_daily_return'],
    '固定费前累计收益率': ['before_fixed_fee_accumulated_return'],
    '固定费前年化收益率': ['before_fixed_fee_annualized_simple_return',
                      'before_fixed_fee_annualized_compound_return'],
    '最大回撤': ['max_drawdown'],
    '波动率': ['volatility_seven_day_basis'],
    '下行波动率': ['downward_volatility_seven_day_basis'],
    '偏度': ['skewness_seven_day_basis'],
    '峰度': ['kurtosis_seven_day_basis'],
    '夏普比率': ['sharpe_seven_day_basis'],
    '索提诺比率': ['sortino_seven_day_basis'],
    '卡玛比率': ['calmar_seven_day_basis'],
    'Beta': ['beta_seven_day_basis'],
    'Jensen': ['jensen_seven_day_basis', 'alpha_seven_day_basis'],
    '跟踪误差': ['tracking_error_seven_day_basis'],
    '信息比率': ['information_ratio_seven_day_basis'],
    '破净率': ['net_value_under_one_ratio'],
    '累计破净率': ['accumulated_net_value_under_one_ratio'],
    '正收益占比': ['positive_return'],
    '超额收益率': ['excess_return'],
    '年化平均超额收益率': ['annualized_simple_mean_excess_return', 'annualized_mean_excess_return'],
}

# ============================================================
# 三、指标单位（×100）规则
# ============================================================
# 结果B中已 ×100 的指标（收益率/累计收益率等），替换时不再转换；
# 结果B为小数、结果A为百分比（%）的指标，替换时 ×100。
# 依据《净值计算指标导出底层逻辑》§7.1 单位处理表
METRICS_ALREADY_X100 = {
    'accumulated_return', 'annualized_simple_return', 'annualized_compound_return',
    'annualized_simple_daily_return', 'annualized_compound_daily_return',
    'before_fixed_fee_accumulated_return', 'before_fixed_fee_annualized_simple_return',
    'before_fixed_fee_annualized_compound_return',
    'annualized_simple_mean_excess_return', 'annualized_mean_excess_return', 'excess_return',
}
METRICS_NEED_X100 = {
    'max_drawdown', 'volatility_seven_day_basis', 'downward_volatility_seven_day_basis',
    'jensen_seven_day_basis', 'alpha_seven_day_basis', 'tracking_error_seven_day_basis',
}
# 比率类指标（不 ×100）：sharpe / sortino / calmar / beta / information_ratio / skewness / kurtosis /
#                          net_value_under_one_ratio / positive_return

# 结果B -> 结果A 的乘数（默认 1，需要 ×100 的为 100）
METRIC_MULTIPLIER = {m: 100 for m in METRICS_NEED_X100}


def get_metric_multiplier(base_metric: str) -> float:
    """返回结果B指标基名对应的乘数（结果B -> 结果A）"""
    if base_metric in METRICS_NEED_X100:
        return 100
    return 1


# ============================================================
# 四、结果A列名模式解析
# ============================================================
# 结果A列名结构（依据《净值计算指标导出底层逻辑》§13 字段命名规范）：
#   - 主值:      {窗口}{指标}{单位}                    如 近1月年化收益率（%）
#   - 统计日期:  {指标}统计日期                         如 收益率统计日期
#   - 基准值:    {窗口}业绩比较基准{下限/上限/中枢}{指标}{单位}   如 近1月业绩比较基准下限年化收益率（%）
#   - 是否超过:  {窗口}{指标}是否超过业绩比较基准{下限/上限/中枢} 如 近1月年化收益率是否超过业绩比较基准下限
#   - 偏离度:    {窗口}与业绩比较基准{下限/上限/中枢}偏离度{单位} 如 近1月与业绩比较基准下限偏离度（%）

BENCHMARK_PARTS_CN = ('下限', '上限', '中枢')


class AColumnPattern:
    """解析后的结果A列模式"""

    __slots__ = ('raw', 'window_cn', 'period', 'metric_cn', 'base_candidates',
                 'suffix_type', 'benchmark_part', 'multiplier')

    def __init__(self, raw: str):
        self.raw = raw
        self.window_cn: Optional[str] = None
        self.period: Optional[str] = None
        self.metric_cn: Optional[str] = None
        self.base_candidates: List[str] = []
        self.suffix_type: str = ''  # value / benchmark_value / below / deviation / stat_date
        self.benchmark_part: Optional[str] = None  # 下限/上限/中枢
        self.multiplier: float = 1.0
        self._parse()

    def _parse(self) -> None:
        raw = self.raw
        # 1) 统计日期列（不含窗口）
        m = re.match(r'^(.+?)统计日期$', raw)
        if m:
            self.suffix_type = 'stat_date'
            self.metric_cn = m.group(1)
            return
        # 2) 偏离度列：{窗口}与业绩比较基准{部件}偏离度{单位}
        #    注意：偏离度列名不含指标名（如"近1月与业绩比较基准下限偏离度（%）"），
        #    需由调用方通过上下文（同指标块的前序列）补充指标基名。
        m = re.match(r'^(?P<window>.+?)与业绩比较基准(?P<part>下限|上限|中枢)偏离度(?P<unit>（%）)?$', raw)
        if m:
            self.suffix_type = 'deviation'
            self.benchmark_part = m.group('part')
            self._resolve_window(m.group('window'))
            return
        # 3) 是否超过列：{窗口}{指标}是否超过业绩比较基准{部件}
        m = re.match(r'^(?P<prefix>.+?)是否超过业绩比较基准(?P<part>下限|上限|中枢)$', raw)
        if m:
            self.suffix_type = 'below'
            self.benchmark_part = m.group('part')
            self._resolve_window_metric(m.group('prefix'))
            return
        # 4) 基准值列：{窗口}业绩比较基准{部件}{指标}{单位}
        m = re.match(r'^(?P<window>.+?)业绩比较基准(?P<part>下限|上限|中枢)(?P<metric>.+?)(?P<unit>（%）)?$', raw)
        if m:
            self.suffix_type = 'benchmark_value'
            self.benchmark_part = m.group('part')
            self.window_cn = m.group('window')
            self.metric_cn = m.group('metric')
            self._resolve_window(self.window_cn)
            self._resolve_metric(self.metric_cn)
            return
        # 5) 主值列：{窗口}{指标}{单位}
        for unit in ('（%）', ''):
            for period, cn in PERIOD_CN_MAP.items():
                if raw.startswith(cn) and raw.endswith(unit):
                    metric_cn = raw[len(cn):len(raw) - len(unit)] if unit else raw[len(cn):]
                    if metric_cn:
                        self.suffix_type = 'value'
                        self.window_cn = cn
                        self.metric_cn = metric_cn
                        self._resolve_window(cn)
                        self._resolve_metric(metric_cn)
                        return
        # 6) 未识别
        self.suffix_type = 'unknown'

    def _resolve_window(self, window_cn: str) -> None:
        self.period = CN_PERIOD_MAP.get(window_cn)
        if self.period is None:
            # 兼容"近1个月/近3个月"等变体
            for period, cn in PERIOD_CN_MAP.items():
                if cn in window_cn or window_cn in cn:
                    self.period = period
                    break

    def _resolve_metric(self, metric_cn: str) -> None:
        self.base_candidates = CN_METRIC_CANDIDATES.get(metric_cn, [])
        # 单位后缀决定乘数（若列名带（%）且基名需要×100 则由 base 决定）
        if metric_cn.endswith('（%）'):
            self.metric_cn = metric_cn[:-3]
            self.base_candidates = CN_METRIC_CANDIDATES.get(self.metric_cn, [])

    def _resolve_window_metric(self, prefix: str) -> None:
        """从 {窗口}{指标} 前缀中拆分窗口与指标"""
        # 按窗口中文长度从长到短尝试前缀匹配
        for period, cn in sorted(PERIOD_CN_MAP.items(), key=lambda kv: len(kv[1]), reverse=True):
            if prefix.startswith(cn):
                self.window_cn = cn
                self.period = period
                metric_cn = prefix[len(cn):]
                self.metric_cn = metric_cn
                self._resolve_metric(metric_cn)
                return
        # 未识别窗口：整体作为指标名处理
        self.metric_cn = prefix
        self._resolve_metric(prefix)


def parse_a_column(raw: str) -> AColumnPattern:
    return AColumnPattern(raw)


# ============================================================
# 五、结果B字段归一化（细微差异处理核心）
# ============================================================
# 结果B列名与数据字典存在细微差异，常见差异：
#   - deviation / dev 混用（如 benchmark_lower_deviation vs benchmark_lower_dev）
#   - information_ratio / info_ratio
#   - alpha / jensen
# 归一化策略：小写 + 去下划线 + 同义词替换

_SYNONYM_RULES = [
    (r'deviation', 'dev'),
    (r'information_ratio', 'inforatio'),
    (r'info_ratio', 'inforatio'),
    (r'net_value_under_one_ratio', 'networthbreakrate'),
    (r'net_worth_break_rate', 'networthbreakrate'),
    (r'seven_day_basis', 'sevenbasis'),
    (r'se7endaybasis', 'sevenbasis'),
    (r'below_benchmark', 'below'),
    (r'benchmark', 'bmk'),
]


def normalize_b_field(field: str) -> str:
    """归一化结果B字段名，用于模糊匹配"""
    s = field.strip().lower()
    for pattern, repl in _SYNONYM_RULES:
        s = re.sub(pattern, repl, s)
    s = re.sub(r'[^a-z0-9]', '', s)
    return s


def find_b_field_for_a_column(
    a_column: str,
    b_fields: List[str],
    base_override: Optional[List[str]] = None,
) -> Tuple[Optional[str], str]:
    """为单个结果A列查找匹配的结果B字段

    Args:
        a_column: 结果A列名（中文）
        b_fields: 结果B字段名列表
        base_override: 指标基名候选覆盖（用于偏离度等列名不含指标名的场景），
            由调用方通过同指标块上下文推断。

    Returns:
        (b_field, match_type)：
          - b_field: 匹配到的结果B字段，未匹配为 None
          - match_type: 'exact'（精确） / 'normalized'（归一化模糊） / 'missing'
    """
    pattern = parse_a_column(a_column)

    # 统计日期列：结果B固定使用 calculate_date
    if pattern.suffix_type == 'stat_date':
        if 'calculate_date' in b_fields:
            return 'calculate_date', 'exact'
        return None, 'missing'

    if pattern.suffix_type in ('value', 'benchmark_value', 'below', 'deviation'):
        # 由 base_candidates 生成候选结果B字段名
        bases = base_override if base_override is not None else pattern.base_candidates
        candidates: List[str] = []
        if bases:
            for base in bases:
                if pattern.suffix_type == 'value':
                    candidates.append(f'{pattern.period}_{base}')
                elif pattern.suffix_type == 'benchmark_value':
                    part_en = {'下限': 'benchmark_lower', '上限': 'benchmark_upper', '中枢': 'benchmark_middle'}[pattern.benchmark_part]
                    candidates.append(f'{pattern.period}_{base}_{part_en}')
                elif pattern.suffix_type == 'below':
                    candidates.append(f'{pattern.period}_{base}_below_benchmark_lower')
                elif pattern.suffix_type == 'deviation':
                    part_en = {'下限': 'benchmark_lower', '上限': 'benchmark_upper', '中枢': 'benchmark_middle'}[pattern.benchmark_part]
                    candidates.append(f'{pattern.period}_{base}_{part_en}_deviation')

        # 1) 精确匹配
        for cand in candidates:
            if cand in b_fields:
                return cand, 'exact'
        # 2) 归一化模糊匹配
        normalized_b = {normalize_b_field(f): f for f in b_fields}
        for cand in candidates:
            norm_cand = normalize_b_field(cand)
            if norm_cand in normalized_b:
                return normalized_b[norm_cand], 'normalized'
        return None, 'missing'

    return None, 'unknown'


# ============================================================
# 六、批量构建映射
# ============================================================

def build_b_to_a_mapping(
    a_columns: List[str],
    b_field_sets: Dict[str, List[str]],
) -> Dict[str, Dict]:
    """为结果A的全部列构建「结果A列 -> 结果B字段」映射

    Args:
        a_columns: 结果A的列名列表
        b_field_sets: 结果B各计算表的字段名集合，如
            {'annualized_simple_return_table': ['product_id', 'calculate_date', 'month_annualized_simple_return', ...]}

    Returns:
        {a_column: {'b_field': ..., 'table': ..., 'match_type': ...}}，
        未匹配的 b_field 为 None。
    """
    # 全部结果B字段（按表分组）+ 扁平列表
    all_b_fields = []
    for fields in b_field_sets.values():
        all_b_fields.extend(fields)
    all_b_fields = list(dict.fromkeys(all_b_fields))

    mapping = {}
    for a_col in a_columns:
        b_field, match_type = find_b_field_for_a_column(a_col, all_b_fields)
        table = None
        if b_field is not None:
            for tname, fields in b_field_sets.items():
                if b_field in fields:
                    table = tname
                    break
        mapping[a_col] = {
            'b_field': b_field,
            'table': table,
            'match_type': match_type,
        }
    return mapping


def summarize_mapping(mapping: Dict[str, Dict]) -> Dict[str, int]:
    """汇总映射结果：{'matched': n, 'missing': n, 'stat_date': n}"""
    summary = {'matched': 0, 'missing': 0, 'stat_date': 0}
    for col, info in mapping.items():
        if info['match_type'] == 'stat_date':
            summary['stat_date'] += 1
        elif info['b_field'] is not None:
            summary['matched'] += 1
        else:
            summary['missing'] += 1
    return summary


if __name__ == '__main__':
    # 自检演示
    demo_a_cols = [
        '近1月年化收益率（%）', '近1月业绩比较基准下限年化收益率（%）',
        '近1月年化收益率是否超过业绩比较基准下限', '近1月与业绩比较基准下限偏离度（%）',
        '成立以来年化收益率（%）', '收益率统计日期',
        '近1月最大回撤（%）', '近3月最大回撤（%）', '最大回撤统计日期',
    ]
    demo_b_fields = [
        'product_id', 'calculate_date', 'valid', 'create_time', 'update_time',
        'month_annualized_simple_return', 'month_annualized_simple_return_benchmark_lower',
        'month_annualized_simple_return_benchmark_upper',
        'month_annualized_simple_return_below_benchmark_lower',
        'month_annualized_simple_return_benchmark_lower_deviation',
        'month_annualized_simple_return_benchmark_upper_deviation',
        'establishment_annualized_simple_return',
        'establishment_annualized_simple_return_benchmark_lower',
        'quarter_max_drawdown', 'month_max_drawdown',
    ]
    for col in demo_a_cols:
        # 偏离度列名不含指标名，演示时通过上下文传入基名候选
        base_override = None
        if col == '近1月与业绩比较基准下限偏离度（%）':
            base_override = ['annualized_simple_return']  # 收益率块的偏离度
        bf, mt = find_b_field_for_a_column(col, demo_b_fields, base_override=base_override)
        print(f'{col:<42} -> {bf}  [{mt}]')
