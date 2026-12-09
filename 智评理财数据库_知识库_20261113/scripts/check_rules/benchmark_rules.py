#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
benchmark_rules - 业绩比较基准主题检查规则

版本: v1.3.0
创建日期: 2026-08-20
最后更新: 2026-09-11

规则清单：
  R076 业绩比较基准类型与上下限空值约束检查
       （业绩比较基准类型为 单一利率型/范围利率型/单一债券指数型/单一股票指数型/
         范围债券指数型/范围股票指数型/不设置/未披露 时，业绩比较基准
         下限（%）/中枢（%）/上限（%）均应为空值；存在非空值 → 底层数据错误）
  R077 业绩比较基准生效日期合理性检查
       （业绩比较基准生效日期应晚于或等于子产品的实际成立日期，早于为底层数据错误）
  R085 业绩比较基准每产品唯一生效检查
       （同一子产品至多一条"仍在生效"（结束日期为空）的业绩比较基准；
         多条即未按"每产品一条生效基准"口径收口 → 异常，K4）
  R089 业绩比较基准中枢兜底检查（v1.2 新增）
       （中枢一律有值 =（上限+下限）/2；有上下限但中枢为空或与均值不符 → 异常；
         无上下限（R076 法定为空类型）时中枢法定为空，不判异常，规范 40.8）
  R090 打包价计算一致性检查（v1.3 新增）
       （打包价 = 业绩比较基准（下限/中枢/上限）+ 固定管理费 + 托管费 + 销售费；
         打包价各档应与公式一致（容差内），不一致或基准无源时打包价非空 → 异常，
         规范 40.9）

依据：
  - 业绩比较基准导出底层逻辑.md §统一章节：数据检查与报告（R076/R077）
  - 业绩比较基准导出底层逻辑.md §统计底稿口径 规则 4（每产品取哪条基准须定型，R085）
  - benchmark_utils.BENCHMARK_FORM_NO_BOUND_TYPES（用户 2026-08-20 定义）
  - benchmark_utils.select_effective_benchmark_per_product（v1.6，生效口径共享实现）
  - packing_price_utils.compute_packing_price（打包价口径共享实现，规范 40.9）
  - lh_dc_wealth_benchmark_summary / lh_dc_wealth_sub_product 表字典
"""

__version__ = '1.3.0'

from typing import List, Optional
import datetime
import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

# 共享判定入口（单一数据源，避免与 benchmark_utils 双份维护漂移）
# 运行环境经 kb_path 统一引导，scripts/ 必在 sys.path 上，可安全直接导入。
from benchmark_utils import (
    BENCHMARK_FORM_NO_BOUND_TYPES,
    benchmark_form_requires_empty_bounds,
)


def _resolve_col(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    """按候选顺序返回第一个实际存在的列名（兼容中英文列名）。"""
    for c in candidates:
        if c in df.columns:
            return c
    return None


def _is_empty(v) -> bool:
    """判断单元格是否为"空值"（None / NaN / 空字符串 / NaT）。"""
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
    """日期值归一化（兼容 datetime/date/string/NaT/None），不可解析返回 None。"""
    if val is None:
        return None
    if (hasattr(val, '__class__') and val.__class__.__name__ == 'NaTType') or isinstance(val, pd.NaT.__class__):
        return None
    if isinstance(val, float) and pd.isna(val):
        return None
    if isinstance(val, str) and val.strip() in ('', 'NaT', 'nan', 'None'):
        return None
    if isinstance(val, str):
        try:
            return pd.to_datetime(val).date()
        except Exception:
            return None
    if isinstance(val, pd.Timestamp):
        try:
            if pd.isna(val):
                return None
        except (ValueError, TypeError):
            pass
        return val.date()
    if isinstance(val, datetime.datetime):
        return val.date()
    if isinstance(val, datetime.date):
        return val
    try:
        ts = pd.to_datetime(val)
        if pd.isna(ts):
            return None
        return ts.date()
    except Exception:
        return None


def _build_anomaly(df: pd.DataFrame, idx, field: str, actual, expected: str,
                   reason: str, rule_id: str, severity: str) -> AnomalyRecord:
    """从 DataFrame 行构建异常记录（兼容中英文定位列）。"""
    row = df.loc[idx]
    return AnomalyRecord(
        product_id=str(row.get('产品ID', '')),
        sales_code=str(row.get('发行机构销售代码', '') or ''),
        sub_product_id=str(row.get('子产品ID', '') or row.get('sub_id', '')),
        register_code=str(row.get('登记编码', '')),
        issuer=str(row.get('发行机构', '')),
        product_name=str(row.get('母产品名称', '')),
        sub_product_name=str(row.get('子产品名称', '')),
        anomaly_field=field,
        original_value=actual,
        expected_value=expected,
        anomaly_reason=reason,
        rule_id=rule_id,
        severity=severity,
    )


# ============================================================
# R076 业绩比较基准类型与上下限空值约束检查
# ============================================================

@register_check_rule(
    rule_id='R076',
    name='业绩比较基准类型与上下限空值约束检查',
    description=(
        '业绩比较基准类型为 单一利率型/范围利率型/单一债券指数型/单一股票指数型/'
        '范围债券指数型/范围股票指数型/不设置/未披露 时，业绩比较基准下限（%）/'
        '中枢（%）/上限（%）均应为空值；存在非空值属于底层数据错误，需提交检查'
    ),
    severity='medium',
    category='consistency',
    applicable_fields=[
        '业绩比较基准类型', 'benchmark_form_label',
        '业绩比较基准下限（%）', 'benchmark_min',
        '业绩比较基准中枢（%）', 'benchmark_middle',
        '业绩比较基准上限（%）', 'benchmark_max',
    ],
)
def check_benchmark_form_no_bound(df: pd.DataFrame, context: CheckContext) -> CheckResult:
    """业绩比较基准类型与上下限空值约束检查（R076）

    判定规则：
      - 业绩比较基准类型命中 BENCHMARK_FORM_NO_BOUND_TYPES 时，
        业绩比较基准下限/中枢/上限必须为空值
      - 任一上下限字段非空 → 底层数据错误，记为异常
    """
    result = CheckResult(
        rule_id='R076',
        rule_name='业绩比较基准类型与上下限空值约束检查',
        severity='medium',
        category='consistency',
    )

    type_col = _resolve_col(df, ['业绩比较基准类型', 'benchmark_form_label'])
    if type_col is None:
        result.passed = True
        result.summary = {'message': '导出结果不包含业绩比较基准类型字段，跳过检查'}
        return result

    bound_cols = {}
    for name, candidates in (
        ('下限', ['业绩比较基准下限（%）', 'benchmark_min', '业绩比较基准下限']),
        ('中枢', ['业绩比较基准中枢（%）', 'benchmark_middle', '业绩比较基准中枢']),
        ('上限', ['业绩比较基准上限（%）', 'benchmark_max', '业绩比较基准上限']),
    ):
        c = _resolve_col(df, candidates)
        if c is not None:
            bound_cols[name] = c
    if not bound_cols:
        result.passed = True
        result.summary = {'message': '导出结果不包含业绩比较基准下限/中枢/上限字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    for idx, row in df.iterrows():
        form_val = row.get(type_col)
        if _is_empty(form_val):
            continue
        form = str(form_val).strip()
        if not benchmark_form_requires_empty_bounds(form):
            continue
        # 命中"上下限应为空"的类型：逐一核对该类型下的非空上下限字段
        for name, col in bound_cols.items():
            val = row.get(col)
            if _is_empty(val):
                continue
            anomalies.append(_build_anomaly(
                df, idx, col, val,
                f'{type_col}={form} 时业绩比较基准{name}应为空值',
                (
                    f'业绩比较基准类型为 {form}，按规则业绩比较基准{name}应为空值，'
                    f'实际为非空值 {val}，属于底层数据错误，需提交检查'
                ),
                'R076', 'medium',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'anomaly_count': len(anomalies),
        'no_bound_types': sorted(BENCHMARK_FORM_NO_BOUND_TYPES),
        'bound_cols': list(bound_cols.values()),
    }
    return result


# ============================================================
# R077 业绩比较基准生效日期合理性检查
# ============================================================

@register_check_rule(
    rule_id='R077',
    name='业绩比较基准生效日期合理性检查',
    description=(
        '业绩比较基准生效日期（benchmark_start_date）应晚于或等于'
        '子产品的实际成立日期（actual_start_date）；早于成立日期 → 底层数据错误'
    ),
    severity='medium',
    category='consistency',
    applicable_fields=[
        '业绩比较基准生效日期', 'benchmark_start_date',
        '产品实际成立日期', '子产品实际成立日期', 'actual_start_date',
    ],
)
def check_benchmark_start_date_reasonable(df: pd.DataFrame, context: CheckContext) -> CheckResult:
    """业绩比较基准生效日期合理性检查（R077）

    判定规则：
      - 业绩比较基准生效日期 >= 子产品实际成立日期（正常，含相等）
      - 业绩比较基准生效日期 < 子产品实际成立日期 → 底层数据错误，记为异常
    """
    result = CheckResult(
        rule_id='R077',
        rule_name='业绩比较基准生效日期合理性检查',
        severity='medium',
        category='consistency',
    )

    start_col = _resolve_col(df, ['业绩比较基准生效日期', 'benchmark_start_date'])
    establish_col = _resolve_col(
        df, ['产品实际成立日期', '子产品实际成立日期', 'actual_start_date'])
    if start_col is None or establish_col is None:
        result.passed = True
        result.summary = {'message': '缺少业绩比较基准生效日期或子产品实际成立日期字段，跳过检查'}
        return result

    anomalies: List[AnomalyRecord] = []
    pass_count = 0
    skip_count = 0
    for idx, row in df.iterrows():
        start_d = _to_date(row.get(start_col))
        establish_d = _to_date(row.get(establish_col))
        # 任一为空 -> 跳过（生效日期或成立日期缺失无法比较）
        if start_d is None or establish_d is None:
            skip_count += 1
            continue
        if start_d >= establish_d:
            pass_count += 1
            continue
        anomalies.append(_build_anomaly(
            df, idx, f'{start_col} / {establish_col}',
            f'{start_d} / {establish_d}',
            f'{start_col} >= {establish_col}',
            (
                f'业绩比较基准生效日期 {start_d} 早于子产品实际成立日期 '
                f'{establish_d}，属于底层数据错误，需提交检查'
            ),
            'R077', 'medium',
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'pass_count': pass_count,
        'skip_count': skip_count,
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# R085 业绩比较基准每产品唯一生效检查（K4，v1.1 新增）
# ============================================================

@register_check_rule(
    rule_id='R085',
    name='业绩比较基准每产品唯一生效检查',
    description=(
        '同一子产品至多允许一条"仍在生效"（结束日期为空）的业绩比较基准；'
        '出现多条即未按"每产品一条生效基准"口径收口，违反《业绩比较基准导出底层逻辑.md》'
        '§统计底稿口径规则 4 → 底层口径错误（K4）'
    ),
    severity='medium',
    category='consistency',
    applicable_fields=[
        '子产品ID', 'sub_id', '业绩比较基准结束日期', 'benchmark_end_date',
    ],
)
def check_benchmark_effective_unique(df: pd.DataFrame, context: CheckContext) -> CheckResult:
    """业绩比较基准每产品唯一生效检查（R085）

    判定规则：
      - 按子产品（子产品ID / sub_id）分组，统计"仍在生效"（业绩比较基准结束日期为空）
        的基准条数；
      - 同一子产品出现 ≥2 条"仍在生效"基准 → 异常（未按"每产品一条生效基准"口径
        唯一化，需用 benchmark_utils.select_effective_benchmark_per_product 定型后重导）；
      - 多条历史区间（均已结束）属正常历史，不判异常；
      - 缺少子产品ID或结束日期字段 → 不适用（passed=True，跳过）。
    """
    result = CheckResult(
        rule_id='R085',
        rule_name='业绩比较基准每产品唯一生效检查',
        severity='medium',
        category='consistency',
    )

    sub_col = _resolve_col(df, ['子产品ID', 'sub_id'])
    end_col = _resolve_col(df, ['业绩比较基准结束日期', 'benchmark_end_date'])
    if sub_col is None or end_col is None:
        result.passed = True
        result.summary = {
            'message': '缺少子产品ID或业绩比较基准结束日期字段，跳过检查',
        }
        return result

    open_ended_index: dict = {}
    for idx, row in df.iterrows():
        sub = row.get(sub_col)
        if _is_empty(sub):
            continue
        # 结束日期非空（已有明确失效日）→ 非"仍在生效"，不计入唯一性口径
        if not _is_empty(row.get(end_col)):
            continue
        open_ended_index.setdefault(sub, []).append(idx)

    anomalies: List[AnomalyRecord] = []
    for sub, idxs in open_ended_index.items():
        if len(idxs) <= 1:
            continue
        anomalies.append(_build_anomaly(
            df, idxs[0], end_col, f'{len(idxs)} 条结束日期为空',
            '同一子产品至多 1 条"仍在生效"（结束日期为空）业绩比较基准',
            (
                f'子产品 {sub} 存在 {len(idxs)} 条"仍在生效"（结束日期为空）业绩比较基准，'
                f'未按"每产品一条生效基准"口径唯一化，需用 '
                f'benchmark_utils.select_effective_benchmark_per_product 定型后重新生成（K4）'
            ),
            'R085', 'medium',
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'open_ended_sub_count': len(open_ended_index),
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# R089 业绩比较基准中枢兜底检查（K9′，v1.2 新增）
# ============================================================

@register_check_rule(
    rule_id='R089',
    name='业绩比较基准中枢兜底检查',
    description=(
        '业绩比较基准中枢一律有值，口径 = （上限 + 下限）/ 2；有上下限但中枢为空'
        '或与均值不符 → 异常。基准类型本身无上下限（单一/范围指数型、未披露型等，'
        'R076 规定其上下限应为空）时中枢法定为空，不判异常（规范 40.8）'
    ),
    severity='medium',
    category='consistency',
    applicable_fields=['业绩比较基准下限（%）', 'benchmark_min',
                       '业绩比较基准中枢（%）', 'benchmark_middle',
                       '业绩比较基准上限（%）', 'benchmark_max'],
)
def check_benchmark_middle_filled(df: pd.DataFrame, context: CheckContext) -> CheckResult:
    """业绩比较基准中枢兜底检查（R089，规范 40.8）

    判定口径：
      - 有下限且有上限（均可数值化）→ 中枢须非空且 = (下限+上限)/2（容差内）；
        否则 → 异常；
      - 上下限任一为空（无源可算，含 R076 规定的"上下限应为空"类型）→ 跳过，不判异常；
      - 缺少下限/上限/中枢任一列 → 不适用（passed=True）。
    """
    from benchmark_utils import compute_benchmark_middle, BENCHMARK_MIDDLE_TOLERANCE

    result = CheckResult(
        rule_id='R089',
        rule_name='业绩比较基准中枢兜底检查',
        severity='medium',
        category='consistency',
    )

    c_min = _resolve_col(df, ['业绩比较基准下限（%）', 'benchmark_min', '业绩比较基准下限'])
    c_max = _resolve_col(df, ['业绩比较基准上限（%）', 'benchmark_max', '业绩比较基准上限'])
    c_mid = _resolve_col(df, ['业绩比较基准中枢（%）', 'benchmark_middle', '业绩比较基准中枢'])
    if c_min is None or c_max is None or c_mid is None:
        result.passed = True
        result.summary = {
            'message': '缺少业绩比较基准下限/上限/中枢列，本规则不适用',
            'not_applicable': True,
        }
        return result

    anomalies: List[AnomalyRecord] = []
    checked = 0
    skipped = 0
    for idx, row in df.iterrows():
        expected = compute_benchmark_middle(row.get(c_min), row.get(c_max))
        if expected is None:
            skipped += 1
            continue
        checked += 1
        cur_raw = row.get(c_mid)
        try:
            cur = None if _is_empty(cur_raw) else float(cur_raw)
        except (TypeError, ValueError):
            cur = None
        if cur is None:
            anomalies.append(_build_anomaly(
                df, idx, c_mid, cur_raw,
                f'{c_mid} = ({c_min}+{c_max})/2 = {expected}',
                (f'已披露业绩比较基准下限/上限（{row.get(c_min)}/{row.get(c_max)}），'
                 f'但业绩比较基准中枢为空，应按（上限+下限）/2 = {expected} 填充（规范 40.8）'),
                'R089', 'medium',
            ))
        elif abs(cur - expected) > BENCHMARK_MIDDLE_TOLERANCE:
            anomalies.append(_build_anomaly(
                df, idx, c_mid, cur,
                f'{expected}',
                (f'业绩比较基准中枢 {cur} 与（上限+下限）/2 = {expected} 不符（规范 40.8）'),
                'R089', 'medium',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'checked_with_bounds': checked,
        'skipped_no_bounds': skipped,
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# R090 打包价计算一致性检查（v1.3 新增，规范 40.9）
# ============================================================

@register_check_rule(
    rule_id='R090',
    name='打包价计算一致性检查',
    description=(
        '打包价（同义：费前业绩比较基准；≠ 投资回报率）= 业绩比较基准（下限/中枢/上限）+ 固定管理费 + '
        '托管费 + 销售费；打包价各档应与公式一致（容差内），不一致或基准无源时'
        '打包价非空 → 异常（规范 40.9）'
    ),
    severity='medium',
    category='consistency',
    applicable_fields=[
        '打包价下限（%）', '打包价中枢（%）', '打包价上限（%）',
        '业绩比较基准下限（%）', 'benchmark_min',
        '业绩比较基准中枢（%）', 'benchmark_middle',
        '业绩比较基准上限（%）', 'benchmark_max',
        '固定管理费（%）', 'fixed_management_fee',
        '托管费（%）', 'custody_fee',
        '销售费（%）', 'sales_fee',
    ],
)
def check_packing_price_consistency(df: pd.DataFrame, context: CheckContext) -> CheckResult:
    """打包价计算一致性检查（R090，规范 40.9）

    判定口径：
      - 四要素（业绩比较基准某档 + 固定管理费 + 托管费 + 销售费）均可数值化时：
        打包价该档须非空且 = 三费 + 基准（容差内），否则异常；
      - 基准该档无源（含 R076 法定为空的"无上下限"类型）→ 打包价该档应为空，
        若为非空值 → 异常（违反缺值语义）；
      - 缺少打包价任一档列，或缺少基准/三费列（无法核验）→ 不适用（passed=True）。

    实现复用共享口径 `packing_price_utils.compute_packing_price`，避免与导出侧双份维护。
    """
    from packing_price_utils import compute_packing_price, PACKING_PRICE_TOLERANCE

    result = CheckResult(
        rule_id='R090',
        rule_name='打包价计算一致性检查',
        severity='medium',
        category='consistency',
    )

    packing_cols = {}
    for bound, candidates in (
        ('下限', ['打包价下限（%）', '打包价下限']),
        ('中枢', ['打包价中枢（%）', '打包价中枢']),
        ('上限', ['打包价上限（%）', '打包价上限']),
    ):
        c = _resolve_col(df, candidates)
        if c is not None:
            packing_cols[bound] = c
    if not packing_cols:
        result.passed = True
        result.summary = {
            'message': '导出结果不包含打包价字段，本规则不适用',
            'not_applicable': True,
        }
        return result

    bench_cols = {}
    for bound, candidates in (
        ('下限', ['业绩比较基准下限（%）', 'benchmark_min', '业绩比较基准下限']),
        ('中枢', ['业绩比较基准中枢（%）', 'benchmark_middle', '业绩比较基准中枢']),
        ('上限', ['业绩比较基准上限（%）', 'benchmark_max', '业绩比较基准上限']),
    ):
        c = _resolve_col(df, candidates)
        if c is not None:
            bench_cols[bound] = c

    fee_cols = {}
    for name, candidates in (
        ('fixed_management_fee', ['固定管理费（%）', 'fixed_management_fee', '固定管理费']),
        ('custody_fee', ['托管费（%）', 'custody_fee', '托管费']),
        ('sales_fee', ['销售费（%）', 'sales_fee', '销售费']),
    ):
        c = _resolve_col(df, candidates)
        if c is not None:
            fee_cols[name] = c

    if not bench_cols or len(fee_cols) < 3:
        result.passed = True
        result.summary = {
            'message': '缺少业绩比较基准或固定管理费/托管费/销售费字段，无法核验打包价，本规则不适用',
            'not_applicable': True,
        }
        return result

    def _num(v):
        try:
            return None if _is_empty(v) else float(v)
        except (TypeError, ValueError):
            return None

    anomalies: List[AnomalyRecord] = []
    checked = 0
    skipped = 0
    for idx, row in df.iterrows():
        for bound, pack_col in packing_cols.items():
            bench_col = bench_cols.get(bound)
            bench_val = row.get(bench_col) if bench_col else None
            expected = compute_packing_price(
                bench_val,
                row.get(fee_cols['fixed_management_fee']),
                row.get(fee_cols['custody_fee']),
                row.get(fee_cols['sales_fee']),
            )
            cur = _num(row.get(pack_col))
            if expected is None:
                # 基准该档无源 → 打包价应为空
                if cur is not None:
                    anomalies.append(_build_anomaly(
                        df, idx, pack_col, cur,
                        f'{pack_col} 应为空',
                        (f'业绩比较基准{bound}无源（为空或不可数值化），'
                         f'打包价{bound}应无源为空，实际为非空值 {cur}，'
                         f'违反缺值语义（规范 40.9）'),
                        'R090', 'medium',
                    ))
                else:
                    skipped += 1
                continue
            checked += 1
            if cur is None:
                anomalies.append(_build_anomaly(
                    df, idx, pack_col, row.get(pack_col),
                    f'{expected}',
                    (f'打包价{bound}为空，应按 业绩比较基准{bound} + 固定管理费 + 托管费 + '
                     f'销售费 = {expected} 填充（规范 40.9）'),
                    'R090', 'medium',
                ))
            elif abs(cur - expected) > PACKING_PRICE_TOLERANCE:
                anomalies.append(_build_anomaly(
                    df, idx, pack_col, cur,
                    f'{expected}',
                    (f'打包价{bound} {cur} 与 业绩比较基准{bound} + 固定管理费 + 托管费 + '
                     f'销售费 = {expected} 不符（规范 40.9）'),
                    'R090', 'medium',
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'checked': checked,
        'skipped_no_source': skipped,
        'anomaly_count': len(anomalies),
    }
    return result
