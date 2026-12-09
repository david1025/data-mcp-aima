#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
temporal_consistency_rules - 时间口径一致性检查规则

版本: v1.2.0
创建日期: 2026-09-17
最后更新: 2026-09-17

功能：
  R096 数据日期早于产品实际成立日期检查（通用：净值日期 / 费率日期 / 规模统计日期）
  R097 逐日宽表首日空值与序列连续性核查（仅适用于「YYYY-MM-DD 前缀列」逐日宽表布局）

依据：
  - 用户 2026-09-17 指令「把上面的异常情况都纳入到检查清单里面」
    （异常情形：①数据日期早于产品实际成立日期；②逐日序列首个非空日早于成立日期；
     ③自成立日起逐日序列出现断档 = 前向填充未生效）
  - 《数据提取规范》规范 12（基础字段：产品实际成立日期 / 母产品实际成立日期）
  - 知识库既有口径：规模类数据以母产品实际成立日期为基准，其余以子产品实际成立日期为基准
    （与导出链路「首日空值核查」基准一致；用户 2026-09-17 确认）
  - 用户 2026-09-17 追加口径①：「万份收益、7日年化收益率不能进行向后填充，空值就是空值」
    → 该类表（**禁填充字段**）**不做序列连续性判定**——空档是真实披露缺失，不是填充缺陷
  - 用户 2026-09-17 追加口径②：「产品已到期，到期日之后不应再有逐日序列数据，应均为空值」
    → 连续性只判「非空→空→非空」的**内部断档**，**尾部连续空值不算断档**（到期后为空属正常）

边界说明（规则侧不适用，由导出链路覆盖）：
  「逐日列全空，但连库回溯 2019 年起存在该字段非空记录（应回填却未回填）」这一情形需要
  连库回溯，规则引擎仅持有 DataFrame（无 DB 句柄），故不在本模块判定范围内；
  由导出链路的「首日空值核查清单」（含连库回溯复核）覆盖并留痕。
"""

from typing import List, Optional

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

# 逐日序列共享口径（成立日截断基准按数据维度选择）。
# 用户 2026-09-17 明确：使用母产品规模 → 母产品实际成立日期；
# 使用子产品规模（及其他子产品级指标）→ 子产品实际成立日期。
try:  # 运行环境经 kb_path 引导，scripts/ 在 sys.path 上
    from daily_series_export_utils import (
        CUTOFF_BY_DIMENSION,
        END_CUTOFF_BY_DIMENSION,
        dimension_from_daily_columns,
        is_no_fill_value,
        resolve_establishment_field,
    )
except Exception:  # pragma: no cover - 兜底，保证规则模块可独立导入
    CUTOFF_BY_DIMENSION = {'product': '母产品实际成立日期', 'sub': '产品实际成立日期'}
    END_CUTOFF_BY_DIMENSION = {'product': '母产品实际结束日期', 'sub': '产品实际结束日期'}
    NO_FILL_FIELD_KEYWORDS = ('万份收益', 'revenue_per_10k', '七日年化', '7日年化', 'yield_7d')

    def is_no_fill_value(value_col) -> bool:
        s = str(value_col)
        return any(k in s for k in NO_FILL_FIELD_KEYWORDS)

    def resolve_establishment_field(dimension: str = 'sub') -> str:
        return CUTOFF_BY_DIMENSION.get(dimension, CUTOFF_BY_DIMENSION['sub'])

    def dimension_from_daily_columns(daily_columns) -> str:
        joined = '|'.join(str(c) for c in daily_columns)
        if '母产品规模' in joined:
            return 'product'
        if '子产品规模' in joined:
            return 'sub'
        return 'sub'

__version__ = '1.2.0'

# 逐日宽表日期列前缀（YYYY-MM-DD）
_DAILY_PREFIX_LEN = 10


def _resolve_col(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    """按候选顺序返回第一个实际存在的列名（兼容中英文列名）。"""
    for c in candidates:
        if c in df.columns:
            return c
    return None


def _is_empty(v) -> bool:
    """判断单元格是否为空值（None / NaN / 空字符串 / NaT）。"""
    if v is None:
        return True
    if isinstance(v, float) and pd.isna(v):
        return True
    try:
        if pd.isna(v):
            return True
    except (ValueError, TypeError):
        pass
    if isinstance(v, str) and v.strip() == '':
        return True
    return False


def _to_date(val):
    """日期值归一化（兼容 datetime/date/字符串/NaT/None），不可解析返回 None。"""
    if _is_empty(val):
        return None
    try:
        ts = pd.to_datetime(val)
    except Exception:
        return None
    if pd.isna(ts):
        return None
    return ts.date()


def _build_anomaly(df: pd.DataFrame, idx, field: str, actual, expected: str,
                   reason: str, rule_id: str, severity: str) -> AnomalyRecord:
    """从 DataFrame 行构建异常记录（兼容中英文定位列）。"""
    row = df.loc[idx]
    return AnomalyRecord(
        product_id=str(row.get('产品ID', '') or ''),
        sales_code=str(row.get('发行机构销售代码', '') or ''),
        sub_product_id=str(row.get('子产品ID', '') or row.get('sub_id', '') or ''),
        register_code=str(row.get('登记编码', '') or ''),
        issuer=str(row.get('发行机构', '') or ''),
        product_name=str(row.get('母产品名称', '') or ''),
        sub_product_name=str(row.get('子产品名称', '') or ''),
        anomaly_field=field,
        original_value=actual,
        expected_value=expected,
        anomaly_reason=reason,
        rule_id=rule_id,
        severity=severity,
    )


def _daily_groups(df: pd.DataFrame) -> List[str]:
    """返回逐日宽表中出现的日期前缀（升序去重）。"""
    prefixes = set()
    for c in df.columns:
        s = str(c)
        if len(s) > _DAILY_PREFIX_LEN and s[:_DAILY_PREFIX_LEN].count('-') == 2:
            if s[_DAILY_PREFIX_LEN] not in ('-',):
                try:
                    pd.to_datetime(s[:_DAILY_PREFIX_LEN])
                except Exception:
                    continue
                prefixes.add(s[:_DAILY_PREFIX_LEN])
    return sorted(prefixes)


# ============================================================
# R096 数据日期早于产品实际成立日期检查
# ============================================================

_BY_DIMENSION = '__by_dimension__'

_DATE_SPECS = [
    # (展示字段名, 日期列候选, 基准成立日期列候选, 依据)
    # 基准候选中的 _BY_DIMENSION 表示"按数据维度解析"（母产品规模→母产品实际成立日期；
    # 其余→子产品实际成立日期），由 _resolve_base_col 依据 context 与列名线索决定。
    ('净值日期', ['净值日期', 'net_worth_date'],
     ['产品实际成立日期', 'actual_start_date'], '净值数据日期不得早于子产品实际成立日期'),
    ('费率日期', ['费率日期', 'fee_date'],
     ['产品实际成立日期', 'actual_start_date'], '费率数据日期不得早于子产品实际成立日期'),
    ('规模统计日期', ['规模统计日期', '规模日期', '统计日期', 'asset_date'],
     [_BY_DIMENSION], '规模数据日期不得早于对应维度的实际成立日期（母产品规模→母产品；子产品规模→子产品）'),
]


def _resolve_scale_dimension(df: pd.DataFrame, context: CheckContext) -> str:
    """解析规模数据的维度（product/sub）：context 优先，其次列名线索，默认 sub。"""
    ps = getattr(context, 'product_scope', None) or {}
    for key in ('metric_dimension', 'scale_dimension', 'dimension'):
        dim = ps.get(key)
        if dim in CUTOFF_BY_DIMENSION:
            return dim
    return dimension_from_daily_columns(list(df.columns))


def _resolve_base_col(df: pd.DataFrame, candidates, context: CheckContext) -> Optional[str]:
    """解析基准成立日期列；遇到 _BY_DIMENSION 标记时按数据维度展开。"""
    expanded: List[str] = []
    for c in candidates:
        if c == _BY_DIMENSION:
            dim = _resolve_scale_dimension(df, context)
            expanded.append(resolve_establishment_field(dim))
            for alt in CUTOFF_BY_DIMENSION.values():   # 兜底另一维度的成立日
                if alt not in expanded:
                    expanded.append(alt)
        else:
            expanded.append(c)
    return _resolve_col(df, expanded)


@register_check_rule(
    rule_id='R096',
    name='数据日期早于产品实际成立日期检查',
    description=(
        '净值日期/费率日期/规模统计日期不得早于对应成立日期：'
        '净值与费率对应子产品实际成立日期；'
        '规模按数据维度取——使用母产品规模则取母产品实际成立日期，'
        '使用子产品规模则取子产品实际成立日期（用户 2026-09-17 明确）；'
        '早于成立日期即属底层数据错误（成立前不应存在该口径数据），需提交检查'
    ),
    severity='medium',
    category='consistency',
    applicable_fields=[
        '净值日期', 'net_worth_date', '费率日期', 'fee_date',
        '规模统计日期', 'asset_date', '统计日期',
        '产品实际成立日期', '母产品实际成立日期', 'actual_start_date',
    ],
)
def check_date_before_establishment(df: pd.DataFrame, context: CheckContext) -> CheckResult:
    """数据日期早于产品实际成立日期检查（R096）

    判定口径：
      - 取 df 中实际存在的日期列（净值日期 / 费率日期 / 规模统计日期），
        与对应基准成立日期列比较（规模按维度解析：母产品规模→母产品实际成立日期；
        子产品规模→产品实际成立日期）；
      - 数据日期 < 成立日期 → 异常；
      - 日期或成立日期任一为空/不可解析 → 跳过该行该字段，不判异常。
    """
    result = CheckResult(
        rule_id='R096',
        rule_name='数据日期早于产品实际成立日期检查',
        severity='medium',
        category='consistency',
    )

    active = []
    for label, date_cands, base_cands, reason in _DATE_SPECS:
        c_date = _resolve_col(df, date_cands)
        c_base = _resolve_base_col(df, base_cands, context)
        if c_date and c_base:
            active.append((label, c_date, c_base, reason))

    if not active:
        result.passed = True
        result.summary = {
            'message': '未发现「日期列 + 成立日期列」组合，本规则不适用',
            'not_applicable': True,
        }
        return result

    anomalies: List[AnomalyRecord] = []
    checked = 0
    skipped = 0
    for idx, row in df.iterrows():
        for label, c_date, c_base, reason in active:
            d = _to_date(row.get(c_date))
            b = _to_date(row.get(c_base))
            if d is None or b is None:
                skipped += 1
                continue
            checked += 1
            if d < b:
                anomalies.append(_build_anomaly(
                    df, idx, c_date, row.get(c_date),
                    f'>= {b}',
                    f'{label} {d} 早于{c_base} {b}；{reason}（用户 2026-09-17 裁定：以实际成立日期为准）',
                    'R096', 'medium',
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_rows': int(len(df)),
        'checked_pairs': checked,
        'skipped_empty': skipped,
        'active_fields': [f'{lbl}:{cd}|{cb}' for lbl, cd, cb, _ in active],
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# R097 逐日宽表首日空值与序列连续性核查
# ============================================================

@register_check_rule(
    rule_id='R097',
    name='逐日宽表首日空值与序列连续性核查',
    description=(
        '逐日宽表（每个产品一行、每天一列，列名为「YYYY-MM-DD + 指标名」）应满足：'
        '①首个非空日不得早于对应成立日期（规模类按维度取基准：含「母产品规模」用母产品实际成立日期，'
        '子产品规模及其余用子产品实际成立日期）；②自首个非空日起逐日序列应连续，'
        '出现「非空→空→非空」的**内部断档**即前向填充未生效，属导出逻辑缺陷'
        '（**尾部连续空值不算断档**——产品到期后逐日列一律为空，属正常，见 R098；'
        '「万份收益 / 七日年化」等观察型指标空值即空值、刻意不填充，其所在表不做连续性判定）。'
        '全空行按底层无数据处理，不判异常（数量计入 summary）。'
        '存续右边界（到期日后仍有值）由 R098 单独核查。'
        '用户 2026-09-17 明确基准按规模维度选择'
    ),
    severity='medium',
    category='completeness',
    applicable_fields=['产品实际成立日期', '母产品实际成立日期'],
)
def check_daily_wide_first_day(df: pd.DataFrame, context: CheckContext) -> CheckResult:
    """逐日宽表首日空值与序列连续性核查（R097）

    判定口径：
      - 识别逐日宽表布局（列名前缀为 YYYY-MM-DD，且日期前缀 ≥2 个）；非该布局 → 不适用；
      - 基准成立日期：逐日列名含「规模」→ 母产品实际成立日期；否则 → 产品实际成立日期
        （均缺则该行跳过）；
      - 首个非空日 < 基准成立日期 → 异常；
      - 首个非空日起出现空档（非空→空）→ 异常（前向填充未生效）；
      - 全空行不判异常，计入 summary['all_null_rows']。
      - 注：「逐日列全空但连库回溯存在历史记录」需连库，规则侧不适用，
        由导出链路「首日空值核查清单」覆盖。
    """
    result = CheckResult(
        rule_id='R097',
        rule_name='逐日宽表首日空值与序列连续性核查',
        severity='medium',
        category='completeness',
    )

    prefixes = _daily_groups(df)
    if len(prefixes) < 2:
        result.passed = True
        result.summary = {
            'message': '未识别到逐日宽表布局（日期前缀列 < 2 组），本规则不适用',
            'not_applicable': True,
        }
        return result

    daily_cols = [c for c in df.columns
                  if str(c)[:_DAILY_PREFIX_LEN] in set(prefixes)]
    # 基准成立日期按数据维度选择（用户 2026-09-17）：
    #   含「母产品规模」→ 母产品实际成立日期；含「子产品规模」及其他 → 子产品实际成立日期
    dim = dimension_from_daily_columns(daily_cols)
    # 禁填充字段表（万份收益 / 七日年化：空值即空值，用户 2026-09-17 口径①）：
    #   刻意不填充 → 空档不属「前向填充未生效」，连续性判定不适用。
    no_fill_table = any(is_no_fill_value(str(c)[_DAILY_PREFIX_LEN:]) for c in daily_cols)
    base_field = resolve_establishment_field(dim)
    alternates = [v for v in CUTOFF_BY_DIMENSION.values() if v != base_field]
    c_base = _resolve_col(df, [base_field] + alternates)
    base_name = c_base or base_field

    if c_base is None:
        result.passed = True
        result.summary = {
            'message': '缺少产品实际成立日期列，本规则不适用',
            'not_applicable': True,
        }
        return result

    order = sorted(range(len(daily_cols)), key=lambda i: (str(daily_cols[i])[:_DAILY_PREFIX_LEN], str(daily_cols[i])))
    daily_sorted = [daily_cols[i] for i in order]
    vals = df[daily_sorted].notna().to_numpy()

    anomalies: List[AnomalyRecord] = []
    all_null_rows = 0
    first_day_empty = 0
    checked = 0

    for pos, idx in enumerate(df.index):
        row_flags = vals[pos]
        base = _to_date(df.at[idx, c_base])
        if base is None:
            continue
        checked += 1

        nz = row_flags.nonzero()[0]
        if len(nz) == 0:
            all_null_rows += 1
            continue
        first_idx = int(nz[0])
        if first_idx > 0:
            first_day_empty += 1
        first_date = _to_date(str(daily_sorted[first_idx])[:_DAILY_PREFIX_LEN])
        if first_date is not None and first_date < base:
            anomalies.append(_build_anomaly(
                df, idx, str(daily_sorted[first_idx])[:_DAILY_PREFIX_LEN], first_date,
                f'>= {base}',
                (f'首个非空日 {first_date} 早于{base_name} {base}；'
                 f'成立前不应存在逐日数据（用户 2026-09-17 裁定：以实际成立日期为准）'),
                'R097', 'medium',
            ))
        # 自首个非空日起应连续（前向填充生效）——2026-09-17 口径修订：
        #   ① 只判「非空→空→非空」的**内部断档**；**尾部连续空值不算断档**——
        #      产品到期后逐日列一律为空（用户口径②），尾部空值属正常，不得误报；
        #   ② 禁填充字段表（万份收益 / 七日年化：空值即空值，用户口径①）不做连续性判定。
        if not no_fill_table:
            last_idx = int(row_flags.nonzero()[0][-1])
            span = row_flags[first_idx:last_idx + 1]
            if not span.all():
                gap_pos = first_idx + int((~span).nonzero()[0][0])
                anomalies.append(_build_anomaly(
                    df, idx, str(daily_sorted[gap_pos])[:_DAILY_PREFIX_LEN], '空值',
                    '非空（应前向填充）',
                    (f'自首个非空日 {first_date} 起，{str(daily_sorted[gap_pos])[:_DAILY_PREFIX_LEN]} 出现空档'
                     f'（非空→空→非空），前向填充未生效'),
                    'R097', 'medium',
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'daily_prefixes': len(prefixes),
        'daily_columns': len(daily_sorted),
        'metric_dimension': dim,
        'no_fill_table': no_fill_table,
        'base_field': base_name,
        'checked_rows': checked,
        'first_day_empty_rows': first_day_empty,
        'all_null_rows': all_null_rows,
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# R098 逐日宽表存续右边界（到期日后仍有值）核查
# ============================================================

@register_check_rule(
    rule_id='R098',
    name='逐日宽表存续右边界（到期日后仍有值）核查',
    description=(
        '逐日宽表（每个产品一行、每天一列，列名为「YYYY-MM-DD + 指标名」）应满足：'
        '到期日之后不得存在任何逐日数据（产品已到期，其后各日应为空值）。'
        '到期日基准与成立日同维度（规范 40.7）：含「母产品规模」用母产品实际结束日期，'
        '其余用产品实际结束日期（子产品）；越界即填充/数据越过存续右边界，属导出逻辑缺陷。'
        '到期日为空（存续期产品）不判；缺到期日列整表不适用。'
        '用户 2026-09-17 口径②（与 R096「不得早于成立日」对称）'
    ),
    severity='medium',
    category='completeness',
    applicable_fields=['产品实际结束日期', '母产品实际结束日期'],
)
def check_daily_value_after_maturity(df: pd.DataFrame, context: CheckContext) -> CheckResult:
    """逐日宽表存续右边界核查（R098）：到期日之后不得存在逐日数据

    判定口径（用户 2026-09-17 口径②，与 R096「数据日期不得早于成立日」**对称**）：
      - 识别逐日宽表布局（列名前缀为 YYYY-MM-DD，且日期前缀 ≥2 组）；非该布局 → 不适用；
      - 到期日基准与成立日**同维度**（规范 40.7）：逐日列含「母产品规模」→ 母产品实际结束日期；
        其余 → 产品实际结束日期（子产品）；候选列 = 本维度基准 → 产品实际结束日期 → actual_end_date；
      - 某行「逐日列日期 > 到期日 且该列非空」→ 异常（填充 / 数据越过了存续右边界）；
      - 到期日为空（存续期产品）→ 该行不判；缺到期日列 → 整表不适用（not_applicable）。
    """
    result = CheckResult(
        rule_id='R098',
        rule_name='逐日宽表存续右边界（到期日后仍有值）核查',
        severity='medium',
        category='completeness',
    )

    prefixes = _daily_groups(df)
    if len(prefixes) < 2:
        result.passed = True
        result.summary = {
            'message': '未识别到逐日宽表布局（日期前缀列 < 2 组），本规则不适用',
            'not_applicable': True,
        }
        return result

    daily_cols = [c for c in df.columns
                  if str(c)[:_DAILY_PREFIX_LEN] in set(prefixes)]
    dim = dimension_from_daily_columns(daily_cols)
    end_field = END_CUTOFF_BY_DIMENSION.get(dim, '产品实际结束日期')
    c_end = _resolve_col(df, [end_field, '产品实际结束日期', 'actual_end_date'])
    if c_end is None:
        result.passed = True
        result.summary = {
            'message': '缺少产品实际结束日期列，本规则不适用',
            'not_applicable': True,
        }
        return result

    order = sorted(range(len(daily_cols)),
                   key=lambda i: (str(daily_cols[i])[:_DAILY_PREFIX_LEN], str(daily_cols[i])))
    daily_sorted = [daily_cols[i] for i in order]
    vals = df[daily_sorted].notna().to_numpy()
    col_dates = [pd.to_datetime(str(c)[:_DAILY_PREFIX_LEN], errors='coerce') for c in daily_sorted]

    anomalies: List[AnomalyRecord] = []
    checked = 0
    for pos, idx in enumerate(df.index):
        row_flags = vals[pos]
        end_dt = _to_date(df.at[idx, c_end])
        if end_dt is None:
            continue
        checked += 1
        over = [i for i in range(len(daily_sorted))
                if col_dates[i] is not None and col_dates[i].date() > end_dt and row_flags[i]]
        if over:
            anomalies.append(_build_anomaly(
                df, idx, str(daily_sorted[over[0]])[:_DAILY_PREFIX_LEN], '非空',
                f'<= {end_dt}（{c_end}）',
                (f'产品已到期（{c_end} {end_dt}），但其后仍有 {len(over)} 个逐日值；'
                 f'填充 / 数据不得越过存续右边界'),
                'R098', 'medium',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'daily_prefixes': len(prefixes),
        'metric_dimension': dim,
        'end_field': c_end,
        'checked_rows': checked,
        'anomaly_count': len(anomalies),
    }
    return result
