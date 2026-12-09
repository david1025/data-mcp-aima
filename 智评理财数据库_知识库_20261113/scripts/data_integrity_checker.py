#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
data_integrity_checker - 数据完整性校验机制（GLM 智能体保障）

版本: v1.5.0
创建日期: 2026-08-04

v1.5.0 修复（2026-09-14，底层资产 DI-DEDUP-001 恒误报复盘）：
  1. verify_dedup_keys 新增 unique_fields 参数：支持按"主题自定义复合唯一键"校验
     唯一性（由导出侧适配器 check_requirement_spec.uniqueness_fields 提供，
     data_check_analyzer 透传进完整性上下文）。
     根因：底层资产主题每条子产品含多条资产明细（唯一键=[子产品ID, 底层资产序号]），
     而本校验硬编码子产品维度 (登记编码, 发行机构销售代码)，必然判为重复 →
     正确导出被恒定误报 critical（实例：国有理财公司底层资产 85957 条误报）。
  2. run_integrity_checks 读取 context['uniqueness_fields'] / ['dedup_fields'] 并透传；
     未提供时维持原默认键行为（向后兼容）。

v1.4.0 修复（2026-09-11，到期表现主题"区间起点当天到期"误报复盘）：
  1. 新增「到期表现主题专用」的到期日区间校验 verify_maturity_expiry_range（DI-EXPIRY-001），
     按"到期含义"判定，替代该主题下的旧"存续过滤校验"：
       - 到期含义=产品到期（product）      → 校验「产品实际结束日期」∈ [A, B]（两端包含）；
       - 到期含义=投资周期到期（investment_cycle） → 校验「投资周期结束日期」∈ [A, B]（两端包含）。
     根因：到期表现是"已到期产品"主题，旧 verify_survival_filter 的 range 语义要求
     "结束日期 > 区间起点"，会把"恰好落在区间起点当天到期"的正常记录误报为 critical
     （实例：2 条 2026-08-01 到期记录被 DI-SURVIVAL-001 误报）。到期含义由 export 侧
     强制确认项「到期含义」提供，经检查上下文 maturity_caliber 传入。
  2. run_integrity_checks 按业务主题（business_theme/task_category='到期表现'）路由：
     到期表现 → 到期日区间校验 + 募集失败校验；其余主题维持原存续过滤校验（向后兼容）。
  3. 募集失败核查（DI-SURVIVAL-002）抽为 _collect_raising_failure_issues 复用，
     verify_survival_filter 行为不变；到期表现以独立校验项「募集失败校验」保留该数据质量项。

v1.3.0 修复（2026-08-10，理财公司存续产品基础信息与固定费率导出复盘）：
  1. 移除 verify_raising_consistency 募集情况一致性校验（DI-CONSISTENCY-001）。
     根因："未成立"（actual_raising_statement=1）只是募集情况说明的状态标签，
     未成立产品存在成立日期/规模记录属于正常数据形态，不构成底层数据矛盾。
     原校验将"未成立 + 有日期/规模"判定为矛盾属逻辑误判，已整体移除。
     存续过滤范畴维持 v1.1.0 结论："未成立"不属于存续过滤排除项
     （存续判定仅排除募集失败=5），由 verify_survival_filter 的 DI-SURVIVAL-002 覆盖。

v1.2.0 修复（2026-08-08，任务48 复盘）：
  1. 移除 DI-DEDUP-002 假设性告警（"若按登记编码单字段去重将丢失子产品"）。
     根因：多份额产品在子产品维度下"同登记编码含多个销售代码"为正常形态，
     该告警对正确导出的数据恒误报（任务48 正确导出被提示 54935 条"额外子产品"）；
     而真正误用单字段去重时每个登记编码仅剩 1 行，触发条件反而为 0（逻辑反置，
     无法检测历史 bug）。实际去重正确性由 DI-DEDUP-001（(登记编码,销售代码) 重复）
     与检查规则 R012 唯一性检查覆盖。

v1.1.0 修复（2026-08-04，任务41 复盘）：
  1. "未成立"不再作为存续过滤校验结果：存续过滤（point/range）仅要求排除
     募集失败（actual_raising_statement=5），"未成立"（=1）不属于存续过滤
     范畴（底层逻辑 §8.5 / 数据提取规范 §F.3）。原 DI-SURVIVAL-003 已移除。
  2. 新增 verify_raising_consistency 募集情况一致性校验（DI-CONSISTENCY-001）：
     "未成立"产品若存在成立日期或规模记录，判定为底层数据矛盾（数据一致性
     问题，minor），措辞与存续过滤解耦。
     【v1.3.0 移除】该判定逻辑误判，"未成立"与其他状态不构成矛盾，整体移除。

背景：
  GLM 智能体导出任务出现数据缺失/完整性问题：
    - 79% 已到期产品被包含（未应用存续过滤）
    - 募集失败产品被包含（未过滤 actual_raising_statement=5）
    - 子产品丢失（去重键错误，子产品维度按 product_code 单字段去重）
    - 字段命名错误（sub_name 代替 sub_product_name；元/万元混用）
    - 检查报告表头错位（未写 header_row 元数据）

核心能力（数据处理流程关键节点完整性校验）：
  1. verify_survival_filter       —— 存续过滤校验（到期/募集失败产品不应出现；适用非到期表现主题）
  1b. verify_maturity_expiry_range —— 到期日区间校验（到期表现主题专用，按到期含义判定 [A,B] 两端包含）
  1c. verify_raising_failure       —— 募集失败校验（到期表现主题保留的数据质量项）
  2. verify_dedup_keys            —— 去重键正确性校验（子产品维度需含销售代码）
  3. verify_field_naming          —— 字段命名规范校验（sub_product_name / 万元）
  4. verify_required_non_empty    —— 关键字段非空校验
  5. verify_header_metadata       —— Excel 表头元数据校验
  6. run_integrity_checks         —— 统一入口，返回 IntegrityCheckResult 列表

设计约束：
  - 纯函数，无副作用，不修改输入 DataFrame
  - 可独立导入与单元测试，不依赖数据库连接
  - 校验结果可注入检查报告（data_check_analyzer / check_report_generator）

依据：
  - AI导出任务执行流程指南 §8（存续模式定义）
  - 数据提取规范 §2/§2.1（去重键）、§4（子产品名称）、§7（布尔值是/否）、§F（完整性校验）
  - 通用导出文件要求模板 §2.2（字段命名）
"""

__version__ = '1.5.0'

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import pandas as pd


# ============================================================
# 业务主题标识与到期含义（到期表现专用校验）
# ============================================================

# 到期表现业务主题（检查上下文 business_theme / task_category 命中即走专用校验）
THEME_MATURITY_PERFORMANCE = '到期表现'

# 到期含义（由 export 侧强制确认项「到期含义」提供，经上下文 maturity_caliber 传入）
MATURITY_CALIBER_PRODUCT = 'product'                     # 产品到期
MATURITY_CALIBER_INVESTMENT_CYCLE = 'investment_cycle'   # 投资周期到期（推荐）

# 到期含义 → 到期日判定字段候选（产品到期=产品实际结束日期；投资周期到期=投资周期结束日期）
_MATURITY_END_DATE_FIELD = {
    MATURITY_CALIBER_PRODUCT: ['产品实际结束日期', 'actual_end_date'],
    MATURITY_CALIBER_INVESTMENT_CYCLE: ['投资周期结束日期', 'revenue_end_date'],
}


# ============================================================
# 校验结果数据结构
# ============================================================

@dataclass
class IntegrityIssue:
    """单条完整性问题"""

    code: str               # 问题代码（如 DI-001）
    severity: str           # critical / medium / minor
    category: str           # survival / dedup / naming / non_empty / metadata
    field: str              # 涉及字段（空字符串表示全局）
    message: str            # 问题描述
    affected_count: int = 0 # 受影响记录数
    detail: str = ''        # 明细（示例值/期望值等）

    def to_dict(self) -> Dict[str, Any]:
        return {
            '问题代码': self.code,
            '严重等级': self.severity,
            '类别': self.category,
            '涉及字段': self.field,
            '问题描述': self.message,
            '受影响记录数': self.affected_count,
            '明细': self.detail,
        }


@dataclass
class IntegrityCheckResult:
    """单次完整性校验结果"""

    check_name: str                         # 校验项名称
    passed: bool                            # 是否通过
    issues: List[IntegrityIssue] = field(default_factory=list)
    summary: str = ''                       # 概要说明

    @property
    def issue_count(self) -> int:
        return len(self.issues)

    @property
    def critical_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == 'critical')


# ============================================================
# 1. 存续过滤校验
# ============================================================

def _collect_raising_failure_issues(df: pd.DataFrame) -> List[IntegrityIssue]:
    """募集失败产品核查（DI-SURVIVAL-002）—— 供存续过滤校验与到期表现校验复用。

    募集失败可能以中文"募集失败"或数字 5（actual_raising_statement=5）出现。
    "未成立"（=1）不属于本核查范畴（见模块说明 v1.3.0）。
    """
    issues: List[IntegrityIssue] = []
    if df is None or df.empty:
        return issues
    raising_col = None
    for c in ('实际募集情况说明', 'actual_raising_statement'):
        if c in df.columns:
            raising_col = c
            break
    if not raising_col:
        return issues
    raising_vals = df[raising_col].astype(str)
    failed_mask = raising_vals.isin(['募集失败', '5'])
    failed_count = int(failed_mask.sum())
    if failed_count > 0:
        issues.append(IntegrityIssue(
            code='DI-SURVIVAL-002',
            severity='critical',
            category='survival',
            field=raising_col,
            message=(
                f'发现 {failed_count} 条募集失败产品，'
                f'存续过滤未排除（actual_raising_statement=5）'
            ),
            affected_count=failed_count,
            detail='期望：actual_raising_statement != 5（募集失败）；实际：含募集失败产品',
        ))
    return issues


def verify_raising_failure(df: pd.DataFrame) -> IntegrityCheckResult:
    """募集失败产品校验（独立校验项，供到期表现主题保留该数据质量项，与日期存续判断解耦）。"""
    issues = _collect_raising_failure_issues(df)
    passed = len(issues) == 0
    return IntegrityCheckResult(
        check_name='募集失败校验',
        passed=passed,
        issues=issues,
        summary=('募集失败校验通过' if passed else f'发现 {len(issues)} 项募集失败问题'),
    )


def verify_maturity_expiry_range(
    df: pd.DataFrame,
    date_range: Optional[tuple] = None,
    maturity_caliber: Optional[str] = None,
) -> IntegrityCheckResult:
    """到期表现主题专用：到期日 / 投资周期结束日期必须落在统计区间内（两端包含）。

    规则（替代到期表现主题下的旧"存续过滤校验"，避免区间起点当天正常到期被误报）：
      - 到期含义=产品到期（product）            → 校验「产品实际结束日期」∈ [A, B]；
      - 到期含义=投资周期到期（investment_cycle） → 校验「投资周期结束日期」∈ [A, B]；
      - 两端包含（含 A、含 B）；空值不判异常（导出 LEFT JOIN 保留产品维度，
        未匹配兑付记录的产品其投资周期结束日期为空属正常形态）。

    Args:
        df: 待校验 DataFrame
        date_range: 统计区间 (A, B)；缺失时无法按区间校验，跳过（不误报）
        maturity_caliber: 到期含义（product / investment_cycle）；
                          缺失或非法 → DI-EXPIRY-003（medium），提示需确认到期含义

    Returns:
        IntegrityCheckResult（check_name='到期日区间校验'）
    """
    check_name = '到期日区间校验'

    if df is None or df.empty:
        return IntegrityCheckResult(
            check_name=check_name, passed=True, summary='数据为空，跳到到期日区间校验')

    if not date_range:
        return IntegrityCheckResult(
            check_name=check_name, passed=True,
            summary='缺少统计区间 date_range，无法按区间校验到期日，跳到到期日区间校验')

    issues: List[IntegrityIssue] = []

    # 到期含义强制：缺失/非法 → 无法确定判定字段
    if maturity_caliber not in _MATURITY_END_DATE_FIELD:
        issues.append(IntegrityIssue(
            code='DI-EXPIRY-003',
            severity='medium',
            category='survival',
            field='到期含义',
            message='未明确到期含义（产品到期 / 投资周期到期），无法确定到期日判定字段',
            affected_count=0,
            detail=(
                '期望：检查上下文提供 maturity_caliber ∈ {product, investment_cycle}'
                '（来自导出强制确认项「到期含义」）；实际：未提供或非法，到期日区间校验未执行'
            ),
        ))
        return IntegrityCheckResult(
            check_name=check_name, passed=False, issues=issues,
            summary='到期含义未明确，到期日区间校验未执行')

    field = None
    for c in _MATURITY_END_DATE_FIELD[maturity_caliber]:
        if c in df.columns:
            field = c
            break
    if field is None:
        return IntegrityCheckResult(
            check_name=check_name, passed=True,
            summary=(f'数据不含到期日字段'
                     f'（{_MATURITY_END_DATE_FIELD[maturity_caliber]}），本校验不适用'))

    a, b = date_range[0], date_range[1]
    dates = pd.to_datetime(df[field], errors='coerce')
    a_dt = pd.to_datetime(a, errors='coerce')
    b_dt = pd.to_datetime(b, errors='coerce')
    if pd.isna(a_dt) or pd.isna(b_dt):
        return IntegrityCheckResult(
            check_name=check_name, passed=True,
            summary=f'统计区间非法（[{a}, {b}]），跳到到期日区间校验')

    # 两端包含：超出 [A, B] 即异常；空值不判异常
    out_mask = dates.notna() & ((dates < a_dt) | (dates > b_dt))
    out_count = int(out_mask.sum())
    if out_count > 0:
        pct = out_count / len(df) * 100
        issues.append(IntegrityIssue(
            code='DI-EXPIRY-001',
            severity='critical',
            category='survival',
            field=field,
            message=(
                f'发现 {out_count} 条记录（{pct:.1f}%）的{field}不在统计区间内'
                f'（区间 [{a}, {b}]，两端包含，到期含义={maturity_caliber}）'
            ),
            affected_count=out_count,
            detail=f'期望：{field} 为空 OR {a} <= {field} <= {b}；实际：{out_count} 条超出区间',
        ))

    passed = len(issues) == 0
    return IntegrityCheckResult(
        check_name=check_name,
        passed=passed,
        issues=issues,
        summary=('到期日区间校验通过' if passed else f'发现 {len(issues)} 项到期日区间问题'),
    )


def verify_survival_filter(
    df: pd.DataFrame,
    target_date: str,
    survival_type: str = 'point',
    date_field_candidates: Optional[List[str]] = None,
    date_range: Optional[tuple] = None,
) -> IntegrityCheckResult:
    """校验存续过滤是否已正确应用

    GLM 问题 9/10 根因：待查产品 SQL 未应用 survival_type 过滤，导致
    79% 已到期产品 + 募集失败产品被包含。

    校验逻辑：
      - survival_type='point'/'range'：实际结束日期不应早于 target_date（允许空）
      - 募集失败产品（actual_raising_statement=5 / "募集失败"）不应出现

    v1.1（多统计日期区间支持）：
      - 当 survival_type='range' 且传入 date_range=(A1, A4) 时（对应"相同指标多个统计日期"
        的单Sheet纵向/横向输出方式），按区间语义校验：
          * 结束日期应 为空 或 > A1（DI-SURVIVAL-001，A1 为最小统计日期）
          * 成立日期应 <= A4（DI-SURVIVAL-004，A4 为最大统计日期，成立日期晚于 A4 视为不应纳入）
      - 仍校验募集失败（DI-SURVIVAL-002），募集情况说明应 != 5

    说明（v1.1.0 / v1.3.0）："未成立"（=1）**不属于存续过滤范畴**——存续判定
    （point/range）仅要求排除募集失败（=5），不要求排除未成立；未成立产品
    带成立日期/规模属于正常数据形态（v1.3.0 确认），不做任何异常提示。

    Args:
        df: 待校验 DataFrame
        target_date: 统计日期 YYYY-MM-DD
        survival_type: 存续类型 point / range / no_filter
        date_field_candidates: 结束日期字段候选（默认自动探测）
        date_range: 区间 (A, B)，仅 survival_type='range' 时生效（v1.1）

    Returns:
        IntegrityCheckResult
    """
    issues: List[IntegrityIssue] = []

    if df is None or df.empty:
        return IntegrityCheckResult(
            check_name='存续过滤校验',
            passed=True,
            summary='数据为空，跳过存续过滤校验',
        )

    if survival_type == 'no_filter':
        return IntegrityCheckResult(
            check_name='存续过滤校验',
            passed=True,
            summary='survival_type=no_filter，存续过滤不适用',
        )

    # v1.4 修复（问题：到期表现主题 97.6% 被误报"存续过滤未应用"）：
    #   存续过滤校验仅适用于 point / range 两种"存续"口径。
    #   其余口径（no_filter / no_date_founded / no_date_established 等）本身不施加
    #   "结束日期 > 统计日" 的存续过滤，套用本校验会把"到期/结束"类主题大面积误报。
    if survival_type not in ('point', 'range'):
        return IntegrityCheckResult(
            check_name='存续过滤校验',
            passed=True,
            summary=f'survival_type={survival_type} 非存续过滤口径，跳过存续过滤校验',
        )

    # v1.4 修复：区间口径必须提供区间起止 date_range，否则不得退化为单点口径
    #   （按 target_date=区间终点 判定会把"区间内正常结束"误报为"存续过滤未应用"）。
    if survival_type == 'range' and not date_range:
        return IntegrityCheckResult(
            check_name='存续过滤校验',
            passed=True,
            summary='区间存续（range）缺少区间起止 date_range，无法按区间起点校验，跳过存续过滤校验',
        )

    # 探测结束日期字段
    if date_field_candidates is None:
        date_field_candidates = [
            '产品实际结束日期', 'actual_end_date',
            '产品结束日期', 'end_date',
        ]
    end_date_col = None
    for c in date_field_candidates:
        if c in df.columns:
            end_date_col = c
            break

    # 校验 1：到期产品（结束日期早于基准日期）
    # v1.1：range 模式按区间最小日期 A1 判定（结束日期 > A1 才视为覆盖区间起点）
    is_range = (survival_type == 'range') and date_range is not None
    anchor_lo = None
    anchor_hi = None
    if is_range:
        anchor_lo, anchor_hi = date_range[0], date_range[1]
    if end_date_col:
        try:
            end_dates = pd.to_datetime(df[end_date_col], errors='coerce')
            if is_range:
                lo = pd.to_datetime(anchor_lo, errors='coerce')
                if lo is not None:
                    expired_mask = end_dates.notna() & (end_dates <= lo)
                    expired_count = int(expired_mask.sum())
                    if expired_count > 0:
                        pct = expired_count / len(df) * 100
                        issues.append(IntegrityIssue(
                            code='DI-SURVIVAL-001',
                            severity='critical',
                            category='survival',
                            field=end_date_col,
                            message=(
                                f'发现 {expired_count} 条记录（{pct:.1f}%）的'
                                f'结束日期早于或等于区间起点统计日期 {anchor_lo}'
                                f'（区间 [{anchor_lo}, {anchor_hi}]，survival_type={survival_type}）'
                            ),
                            affected_count=expired_count,
                            detail=(
                                f'期望：{end_date_col} 为空 OR > {anchor_lo}；'
                                f'实际：{expired_count} 条 <= {anchor_lo}'
                            ),
                        ))
            else:
                target = pd.to_datetime(target_date, errors='coerce')
                if target is not None:
                    expired_mask = end_dates.notna() & (end_dates < target)
                    expired_count = int(expired_mask.sum())
                    if expired_count > 0:
                        pct = expired_count / len(df) * 100
                        issues.append(IntegrityIssue(
                            code='DI-SURVIVAL-001',
                            severity='critical',
                            category='survival',
                            field=end_date_col,
                            message=(
                                f'发现 {expired_count} 条记录（{pct:.1f}%）的'
                                f'结束日期早于统计日期 {target_date}，'
                                f'存续过滤可能未应用（survival_type={survival_type}）'
                            ),
                            affected_count=expired_count,
                            detail=(
                                f'期望：{end_date_col} 为空 OR >= {target_date}；'
                                f'实际：{expired_count} 条 < {target_date}'
                            ),
                        ))
        except Exception:
            pass

    # 校验 1.5（v1.1）：区间模式下成立日期晚于区间终点 A4 的产品不应纳入
    if is_range:
        start_col_candidates = ['产品实际成立日期', 'actual_start_date', '产品成立日期']
        start_col = None
        for c in start_col_candidates:
            if c in df.columns:
                start_col = c
                break
        if start_col:
            try:
                start_dates = pd.to_datetime(df[start_col], errors='coerce')
                hi = pd.to_datetime(anchor_hi, errors='coerce')
                if hi is not None:
                    late_start_mask = start_dates.notna() & (start_dates > hi)
                    late_count = int(late_start_mask.sum())
                    if late_count > 0:
                        pct = late_count / len(df) * 100
                        issues.append(IntegrityIssue(
                            code='DI-SURVIVAL-004',
                            severity='critical',
                            category='survival',
                            field=start_col,
                            message=(
                                f'发现 {late_count} 条记录（{pct:.1f}%）的'
                                f'成立日期晚于区间终点统计日期 {anchor_hi}'
                                f'（区间 [{anchor_lo}, {anchor_hi}]，survival_type={survival_type}）'
                            ),
                            affected_count=late_count,
                            detail=(
                                f'期望：{start_col} <= {anchor_hi}；'
                                f'实际：{late_count} 条 > {anchor_hi}'
                            ),
                        ))
            except Exception:
                pass

    # 校验 2：募集失败产品（复用 _collect_raising_failure_issues，行为与 v1.3.0 一致）
    issues.extend(_collect_raising_failure_issues(df))

    passed = len(issues) == 0
    return IntegrityCheckResult(
        check_name='存续过滤校验',
        passed=passed,
        issues=issues,
        summary=(
            '存续过滤校验通过' if passed
            else f'发现 {len(issues)} 项存续过滤问题'
        ),
    )


# ============================================================
# 2. 去重键正确性校验
# ============================================================

def verify_dedup_keys(
    df: pd.DataFrame,
    dimension: str = 'sub',
    code_field_candidates: Optional[List[str]] = None,
    sale_field_candidates: Optional[List[str]] = None,
    unique_fields: Optional[List[str]] = None,
) -> IntegrityCheckResult:
    """校验去重键是否正确（GLM 问题 5/7 根因）

    GLM 问题：子产品维度按 product_code 单字段去重，导致同一母产品下
    多个销售代码的子产品仅保留 1 条。

    校验逻辑：
      - 主题自定义唯一键（unique_fields）优先：按导出侧确认项/适配器提供的
        复合唯一键校验唯一性（如底层资产=[子产品ID, 底层资产序号]、非标资产=
        [登记编码, 非标统计日期, 非标资产序号]）。
      - 子产品维度（默认）：同一 (登记编码, 发行机构销售代码) 不应重复
      - 母产品维度：同一登记编码不应重复
      - 若子产品维度出现同登记编码但不同销售代码被丢弃 → 告警

    v1.5（2026-09-14，底层资产 DI-DEDUP-001 误报复盘）：
      底层资产等"一条产品含多条明细"的主题，其唯一键是 [子产品ID, 底层资产序号]
      （由适配器 check_requirement_spec.uniqueness_fields 提供），
      而默认 (登记编码, 销售代码) 必然重复 → 恒定误报。现支持按主题唯一键校验。

    Args:
        df: 待校验 DataFrame
        dimension: 产品维度 sub / product
        code_field_candidates: 登记编码字段候选
        sale_field_candidates: 销售代码字段候选
        unique_fields: 主题自定义复合唯一键（可选，优先级最高）；
                       提供的字段需全部存在于 df，否则回落到默认逻辑

    Returns:
        IntegrityCheckResult
    """
    issues: List[IntegrityIssue] = []

    if df is None or df.empty:
        return IntegrityCheckResult(
            check_name='去重键校验',
            passed=True,
            summary='数据为空，跳过去重键校验',
        )

    if code_field_candidates is None:
        code_field_candidates = ['登记编码', 'product_code']
    if sale_field_candidates is None:
        sale_field_candidates = ['发行机构销售代码', 'sale_code']

    code_col = None
    for c in code_field_candidates:
        if c in df.columns:
            code_col = c
            break

    sale_col = None
    for c in sale_field_candidates:
        if c in df.columns:
            sale_col = c
            break

    # v1.5 优先：主题自定义复合唯一键（底层资产/非标资产等明细类主题）
    #   仅当 unique_fields 全部存在于 df 时启用；否则回落到默认键逻辑。
    if unique_fields:
        present = [c for c in unique_fields if c in df.columns]
        if present and len(present) == len(unique_fields):
            dup_count = int(df.duplicated(subset=present, keep=False).sum())
            if dup_count > 0:
                issues.append(IntegrityIssue(
                    code='DI-DEDUP-001',
                    severity='critical',
                    category='dedup',
                    field=' + '.join(present),
                    message=(
                        f'发现 {dup_count} 条 ({", ".join(present)}) 重复记录，'
                        f'去重可能未按该主题唯一性键执行'
                    ),
                    affected_count=dup_count,
                    detail=(
                        f'期望：按 ({", ".join(present)}) 唯一；实际：存在重复'
                    ),
                ))
            passed = len(issues) == 0
            return IntegrityCheckResult(
                check_name='去重键校验',
                passed=passed,
                issues=issues,
                summary=(
                    '去重键校验通过' if passed
                    else f'发现 {len(issues)} 项去重键问题'
                ),
            )

    if not code_col:
        return IntegrityCheckResult(
            check_name='去重键校验',
            passed=True,
            summary='缺少登记编码字段，跳过去重键校验',
        )

    # 子产品维度：检查 (登记编码, 销售代码) 唯一性
    if dimension == 'sub' and sale_col:
        dup_keys = [code_col, sale_col]
        dup_mask = df.duplicated(subset=dup_keys, keep=False)
        dup_count = int(dup_mask.sum())
        if dup_count > 0:
            # 进一步分析：是否同登记编码下不同销售代码被错误去重
            code_counts = df.groupby(code_col)[sale_col].nunique()
            multi_sale_codes = int((code_counts > 1).sum())
            issues.append(IntegrityIssue(
                code='DI-DEDUP-001',
                severity='critical',
                category='dedup',
                field=f'{code_col} + {sale_col}',
                message=(
                    f'子产品维度发现 {dup_count} 条 (登记编码, 销售代码) 重复记录，'
                    f'去重可能未按规范执行（{multi_sale_codes} 个登记编码含多销售代码）'
                ),
                affected_count=dup_count,
                detail=(
                    f'期望：子产品维度按 ({code_col}, {sale_col}) 去重；'
                    f'实际：存在重复'
                ),
            ))

    # 检查是否误用单字段去重（子产品维度但仅按登记编码去重）
    # v1.2.0（2026-08-08，任务48 复盘）：原假设性告警 DI-DEDUP-002 已移除。
    # 根因：多份额产品在子产品维度下"同登记编码含多个销售代码"为正常形态，
    # 该告警对正确导出的数据恒误报；而真正误用单字段去重时每个登记编码仅剩 1 行，
    # 触发条件反而为 0（逻辑反置，无法检测历史 bug）。实际去重正确性由
    # DI-DEDUP-001（(登记编码,销售代码) 重复检测）与检查规则 R012 唯一性检查覆盖。

    passed = len(issues) == 0
    return IntegrityCheckResult(
        check_name='去重键校验',
        passed=passed,
        issues=issues,
        summary=(
            '去重键校验通过' if passed
            else f'发现 {len(issues)} 项去重键问题'
        ),
    )


# ============================================================
# 3. 字段命名规范校验
# ============================================================

# 已知错误字段名 → 规范字段名映射（GLM 问题 3/4/5 根因）
_FIELD_NAMING_ISSUES = {
    # 问题 3：sub_name 应为 sub_product_name
    'sub_name': ('子产品名称', '应使用 sub_product_name 字段，非 sub_name（数据提取规范 §4）'),
    # 问题 4：main_flag 显示"主/副"应为"是/否"
    # （值校验在 verify_field_values 中处理）
}

# 存续规模字段命名冲突（GLM 问题 5：元/万元混用）
_AMOUNT_FIELD_CONFLICTS = {
    '存续规模（元）': '存续规模（万元）',
    '人民币计价规模（元）': '人民币计价规模（万元）',
    '母产品存续规模（元）': '母产品存续规模（万元）',
    '母产品人民币计价规模（元）': '母产品人民币计价规模（万元）',
    '子产品存续规模（元）': '子产品存续规模（万元）',
    '子产品人民币计价规模（元）': '子产品人民币计价规模（万元）',
}


def verify_field_naming(df: pd.DataFrame) -> IntegrityCheckResult:
    """校验字段命名规范（GLM 问题 3/5 根因）

    校验逻辑：
      - 不应出现 sub_name 字段（应使用 sub_product_name）
      - 存续规模字段不应使用"（元）"后缀（项目规范为"（万元）"）

    Args:
        df: 待校验 DataFrame

    Returns:
        IntegrityCheckResult
    """
    issues: List[IntegrityIssue] = []

    if df is None or df.empty:
        return IntegrityCheckResult(
            check_name='字段命名校验',
            passed=True,
            summary='数据为空，跳过字段命名校验',
        )

    columns = set(df.columns)

    # 校验 1：sub_name 字段不应出现
    for wrong_field, (correct_field, reason) in _FIELD_NAMING_ISSUES.items():
        if wrong_field in columns:
            issues.append(IntegrityIssue(
                code='DI-NAMING-001',
                severity='critical',
                category='naming',
                field=wrong_field,
                message=f'字段 {wrong_field} 不符合规范，{reason}',
                affected_count=int(df[wrong_field].notna().sum()),
                detail=f'期望字段名：{correct_field}',
            ))

    # 校验 2：存续规模字段不应使用"（元）"后缀
    for wrong_field, correct_field in _AMOUNT_FIELD_CONFLICTS.items():
        if wrong_field in columns:
            issues.append(IntegrityIssue(
                code='DI-NAMING-002',
                severity='medium',
                category='naming',
                field=wrong_field,
                message=(
                    f'存续规模字段 {wrong_field} 使用"（元）"后缀，'
                    f'项目规范要求"（万元）"后缀（通用导出文件要求模板 §2.2）'
                ),
                affected_count=int(df[wrong_field].notna().sum()),
                detail=f'期望字段名：{correct_field}（值需 ÷10000 换算）',
            ))

    # 校验 3：main_flag 字段值应为"是/否"而非"主/副"（GLM 问题 4）
    main_flag_candidates = ['子产品主标识', 'main_flag']
    for col in main_flag_candidates:
        if col in columns:
            vals = df[col].astype(str).unique()
            wrong_vals = [v for v in vals if v in ('主', '副')]
            if wrong_vals:
                issues.append(IntegrityIssue(
                    code='DI-NAMING-003',
                    severity='critical',
                    category='naming',
                    field=col,
                    message=(
                        f'字段 {col} 含"主/副"值 {wrong_vals}，'
                        f'规范要求"是/否"（数据提取规范 §7）'
                    ),
                    affected_count=int(df[col].astype(str).isin(['主', '副']).sum()),
                    detail='期望值：是/否（tinyint 0/1 转换）',
                ))
            break

    passed = len(issues) == 0
    return IntegrityCheckResult(
        check_name='字段命名校验',
        passed=passed,
        issues=issues,
        summary=(
            '字段命名校验通过' if passed
            else f'发现 {len(issues)} 项字段命名问题'
        ),
    )


# ============================================================
# 4. 关键字段非空校验
# ============================================================

# 关键字段（出现即应非空，空值表示数据完整性问题）
_CRITICAL_NON_EMPTY_FIELDS = [
    '产品ID', '子产品ID', '登记编码',
    '母产品名称', '发行机构',
    '产品实际成立日期',
]


def verify_required_non_empty(
    df: pd.DataFrame,
    required_fields: Optional[List[str]] = None,
) -> IntegrityCheckResult:
    """校验关键字段非空（GLM 数据缺失问题）

    Args:
        df: 待校验 DataFrame
        required_fields: 必填字段列表（默认使用 _CRITICAL_NON_EMPTY_FIELDS）

    Returns:
        IntegrityCheckResult
    """
    issues: List[IntegrityIssue] = []

    if df is None or df.empty:
        return IntegrityCheckResult(
            check_name='关键字段非空校验',
            passed=True,
            summary='数据为空，跳过非空校验',
        )

    if required_fields is None:
        required_fields = _CRITICAL_NON_EMPTY_FIELDS

    for field in required_fields:
        if field not in df.columns:
            continue
        empty_mask = df[field].isna() | (df[field].astype(str).str.strip() == '')
        empty_count = int(empty_mask.sum())
        if empty_count > 0:
            pct = empty_count / len(df) * 100
            severity = 'critical' if pct > 5 else 'medium'
            issues.append(IntegrityIssue(
                code='DI-NONEMPTY-001',
                severity=severity,
                category='non_empty',
                field=field,
                message=(
                    f'关键字段 {field} 有 {empty_count} 条空值（{pct:.1f}%），'
                    f'存在数据缺失风险'
                ),
                affected_count=empty_count,
                detail=f'期望：{field} 全部非空；实际：{empty_count} 条空值',
            ))

    passed = len(issues) == 0
    return IntegrityCheckResult(
        check_name='关键字段非空校验',
        passed=passed,
        issues=issues,
        summary=(
            '关键字段非空校验通过' if passed
            else f'发现 {len(issues)} 项非空问题'
        ),
    )


# ============================================================
# 5. Excel 表头元数据校验
# ============================================================

def verify_header_metadata(
    excel_path: Optional[str] = None,
    df: Optional[pd.DataFrame] = None,
    expected_header_row: int = 3,
) -> IntegrityCheckResult:
    """校验 Excel 表头元数据（GLM 问题 12 根因）

    GLM 问题 12：导出端未在 Excel 元数据写入 header_row 标记，
    导致检查端 default_header=3 与实际表头行不匹配，字段名识别为数据值。

    校验逻辑：
      - 若提供 excel_path：检查 workbook.properties.title 是否含 header_row 标记
      - 若提供 df：检查 df.columns 是否含明显的"数据值当字段名"特征

    Args:
        excel_path: Excel 文件路径（可选）
        df: 已读取的 DataFrame（可选）
        expected_header_row: 期望的表头行（0-indexed）

    Returns:
        IntegrityCheckResult
    """
    issues: List[IntegrityIssue] = []

    # 校验 Excel 元数据
    if excel_path:
        try:
            from openpyxl import load_workbook
            wb = load_workbook(excel_path, read_only=True, data_only=True)
            title_meta = wb.properties.title or ''
            has_header_marker = 'header_row' in title_meta.lower()
            if not has_header_marker:
                issues.append(IntegrityIssue(
                    code='DI-META-001',
                    severity='medium',
                    category='metadata',
                    field='workbook.properties.title',
                    message=(
                        f'Excel 元数据未写入 header_row 标记，'
                        f'检查端可能误判表头行（期望行 {expected_header_row}）'
                    ),
                    affected_count=1,
                    detail=(
                        f'期望：workbook.properties.title 含 "header_row={expected_header_row}"；'
                        f'实际：{title_meta or "(空)"}'
                    ),
                ))
            wb.close()
        except Exception as e:
            issues.append(IntegrityIssue(
                code='DI-META-002',
                severity='minor',
                category='metadata',
                field='excel_path',
                message=f'Excel 元数据校验失败：{e}',
                affected_count=1,
            ))

    # 校验 DataFrame 列名是否像数据值
    if df is not None and not df.empty:
        suspicious_cols = []
        for col in df.columns:
            col_str = str(col)
            # 数据值特征：32 位 hex（sub_id）、纯数字、长字符串
            if (len(col_str) == 32 and all(c in '0123456789abcdef' for c in col_str.lower())):
                suspicious_cols.append(col_str)
            elif col_str.isdigit() and len(col_str) >= 6:
                suspicious_cols.append(col_str)
        if suspicious_cols:
            issues.append(IntegrityIssue(
                code='DI-META-003',
                severity='critical',
                category='metadata',
                field='df.columns',
                message=(
                    f'DataFrame 列名疑似数据值（{len(suspicious_cols)} 个），'
                    f'表头行可能识别错误'
                ),
                affected_count=len(suspicious_cols),
                detail=f'可疑列名示例：{suspicious_cols[:3]}',
            ))

    passed = len(issues) == 0
    return IntegrityCheckResult(
        check_name='表头元数据校验',
        passed=passed,
        issues=issues,
        summary=(
            '表头元数据校验通过' if passed
            else f'发现 {len(issues)} 项元数据问题'
        ),
    )


# ============================================================
# 6. 统一入口
# ============================================================

def run_integrity_checks(
    df: pd.DataFrame,
    context: Optional[Dict[str, Any]] = None,
    excel_path: Optional[str] = None,
) -> List[IntegrityCheckResult]:
    """统一完整性校验入口（GLM 智能体数据完整性保障核心）

    在数据处理流程关键节点调用，返回完整性校验结果列表。
    可注入检查报告（data_check_analyzer）作为"数据完整性提醒"模块。

    Args:
        df: 待校验 DataFrame
        context: 校验上下文，支持字段：
            - target_date: 统计日期 YYYY-MM-DD
            - survival_type: 存续类型 point / range / no_filter
            - date_range / survival_date_range: 区间 (A, B)（到期表现专用校验）
            - business_theme / task_category: 业务主题（'到期表现' 时走专用到期日区间校验）
            - maturity_caliber: 到期含义 product（产品到期）/ investment_cycle（投资周期到期）
            - dimension: 产品维度 sub / product
            - uniqueness_fields / dedup_fields: 主题自定义复合唯一键（可选，
              如底层资产=[子产品ID, 底层资产序号]）；提供时按该校验唯一性，
              不再套用默认 (登记编码, 销售代码)
            - required_fields: 必填字段列表（可选）
            - expected_header_row: 期望表头行（可选）
        excel_path: Excel 文件路径（可选，用于元数据校验）

    Returns:
        List[IntegrityCheckResult]：各校验项结果

    使用示例：
        from data_integrity_checker import run_integrity_checks
        results = run_integrity_checks(
            df=df,
            context={
                'target_date': '2026-03-31',
                'survival_type': 'point',
                'dimension': 'sub',
            },
            excel_path=output_path,
        )
        for r in results:
            if not r.passed:
                print(f'[{r.check_name}] {r.summary}')
                for issue in r.issues:
                    print(f'  - [{issue.code}] {issue.message}')
    """
    if context is None:
        context = {}

    results: List[IntegrityCheckResult] = []

    # 1. 存续过滤校验 / 到期表现专用到期日区间校验
    # v1.4：按业务主题路由——到期表现是"已到期产品"主题，不适用旧"存续判断"
    #   （要求 结束日期 > 区间起点 会把"区间起点当天正常到期"误报为 critical），
    #   改按"到期含义"做"到期日 ∈ [A, B]（两端包含）"校验，并保留募集失败数据质量核查。
    target_date = context.get('target_date', '')
    survival_type = context.get('survival_type', 'point')
    date_range = context.get('date_range') or context.get('survival_date_range')
    business_theme = str(
        context.get('business_theme') or context.get('task_category') or ''
    ).strip()
    if business_theme == THEME_MATURITY_PERFORMANCE:
        if date_range:
            results.append(verify_maturity_expiry_range(
                df=df,
                date_range=date_range,
                maturity_caliber=(context.get('maturity_caliber')
                                  or context.get('caliber')),
            ))
        results.append(verify_raising_failure(df=df))
    elif target_date or date_range:
        results.append(verify_survival_filter(
            df=df,
            target_date=target_date,
            survival_type=survival_type,
            date_range=date_range,
        ))

    # 2. 去重键校验
    #   v1.5：优先使用主题自定义唯一键（uniqueness_fields / dedup_fields），
    #   避免底层资产等明细类主题被默认 (登记编码, 销售代码) 误判。
    dimension = context.get('dimension', 'sub')
    unique_fields = context.get('uniqueness_fields') or context.get('dedup_fields')
    results.append(verify_dedup_keys(df=df, dimension=dimension,
                                     unique_fields=unique_fields))

    # 3. 字段命名校验
    results.append(verify_field_naming(df=df))

    # 4. 关键字段非空校验
    required_fields = context.get('required_fields')
    results.append(verify_required_non_empty(df=df, required_fields=required_fields))

    # 5. 表头元数据校验
    expected_header_row = context.get('expected_header_row', 3)
    if excel_path or df is not None:
        results.append(verify_header_metadata(
            excel_path=excel_path,
            df=df,
            expected_header_row=expected_header_row,
        ))

    return results


def summarize_integrity_results(results: List[IntegrityCheckResult]) -> Dict[str, Any]:
    """汇总完整性校验结果（供检查报告注入）

    Args:
        results: run_integrity_checks 返回的结果列表

    Returns:
        汇总字典，包含：
            - total_checks: 校验项总数
            - passed_checks: 通过数
            - total_issues: 问题总数
            - critical_issues: critical 问题数
            - issues: 所有问题列表（to_dict）
            - passed: 是否全部通过
    """
    total_checks = len(results)
    passed_checks = sum(1 for r in results if r.passed)
    all_issues = [i for r in results for i in r.issues]
    total_issues = len(all_issues)
    critical_issues = sum(1 for i in all_issues if i.severity == 'critical')

    return {
        'total_checks': total_checks,
        'passed_checks': passed_checks,
        'total_issues': total_issues,
        'critical_issues': critical_issues,
        'issues': [i.to_dict() for i in all_issues],
        'passed': total_issues == 0,
        'check_details': [
            {
                'check_name': r.check_name,
                'passed': r.passed,
                'issue_count': r.issue_count,
                'summary': r.summary,
            }
            for r in results
        ],
    }
