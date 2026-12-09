#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
targeted_reexport - 定向重导/选择性导出机制（精细化管理优化 v4.0）

版本: v1.0.1
创建日期: 2026-08-17
最后更新: 2026-09-15
  v1.0.1（2026-09-15）：`merge_patch()` 兼容 pandas ≥3.0 —— 原导出底稿以 `dtype=str`
    读入，pandas ≥3.0 下为严格 `str`（Arrow 字符串）dtype，写入数值补丁会抛
    `TypeError: Invalid value ... for dtype 'str'`；对"基底字符串列 + 数值补丁"的列
    放宽为 object（恢复 pandas 2.x 既有混合承载行为），其余列 dtype 不变。

核心职责（精细化管理优化，解决"检查未通过需整体重新导出"的时间与 token 浪费）：
  1. 问题定位：解析检查附表，定位受影响产品（子产品ID/产品ID/登记编码）与受影响字段（列）
  2. 影响范围分析：按覆盖率与规则类别将问题分类为 共性列 / 特定产品 / 范围问题 三类
  3. 定向重导计划：生成最小重导范围（仅受影响产品/字段），识别可复用（重叠）产品
  4. 定向覆盖合并：以原导出为基底，仅用重导结果覆盖受影响行/字段，未涉及数据原样保留
  5. Step 10 联动：检查未通过时按"定位→分析→计划→定向重导→合并"闭环执行

三种问题处理机制（对应需求）：
  - 共性列数据问题（common_column）：某列存在系统性共性问题 → 仅重导该列（受影响产品 + 受影响字段）
  - 特定产品数据问题（specific_product）：部分产品数据异常 → 按产品ID/子产品ID 定向重导
  - 产品范围问题（scope_rebuild）：产品范围界定有误 → 重叠产品直接复用已有导出结果，仅补差重导

数据来源：
  - 检查附表（{export_name}_检查附表_{timestamp}.xlsx，sheet 名 异常_{规则ID}_... / 合规性_...）
  - 原导出文件（{export_name}_导出_{timestamp}.xlsx，主汇总表 sheet）

输出：
  - {export_name}_定向重导计划_{timestamp}.md（计划书）
  - {export_name}_定向重导_{timestamp}.xlsx（合并后最终文件，可选）

设计约束：
  - 纯数据定位/计划/合并能力不依赖数据库连接，可独立导入与测试
  - 主题相关查询通过 query_fn 回调注入（默认提供基础信息主题参考实现）
  - 与业务主题无关：本模块不感知主题 SQL（任务代码分离策略）

依赖：
  - pandas / openpyxl
  - scripts/kb_path.py（统一引导）
"""

__version__ = '1.0.1'

import os
import re
import sys
import importlib.util
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

# ============================================================
# 统一引导：通过 kb_path 收敛 scripts/ 依赖
# ============================================================

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_THIS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

import pandas as pd

from export_sheet_constants import MAIN_DATA_SHEET_NAME, find_main_data_sheet

# ============================================================
# 常量定义
# ============================================================

# 附表统一列名（与 check_appendix_generator.APPENDIX_COLUMNS 对齐）
COL_SEQ = '序号'
COL_PRODUCT_ID = '产品ID'
COL_SUB_ID = '子产品ID'
COL_REGISTER = '登记编码'
COL_SALES_CODE = '发行机构销售代码'
COL_ISSUER = '发行机构'
COL_PRODUCT_NAME = '母产品名称'
COL_SUB_PRODUCT_NAME = '子产品名称'
COL_FIELD = '异常字段'
COL_ORIGINAL = '原始值'
COL_EXPECTED = '预期值'
COL_REASON = '异常原因'
COL_RULE = '异常规则'
COL_SEVERITY = '严重等级'

# 附表 sheet 前缀约定
SHEET_PREFIX_ANOMALY = '异常_'
SHEET_PREFIX_COMPLIANCE = '合规性_'
SHEET_PREFIX_EXEMPTION = '豁免_'

# 主数据 sheet 名（新统一名 + 历史旧名）
MAIN_SHEET_NAMES = (MAIN_DATA_SHEET_NAME, '主汇总表', '评价结果')

# 问题类型常量
ISSUE_COMMON_COLUMN = 'common_column'          # 共性列数据问题
ISSUE_SPECIFIC_PRODUCT = 'specific_product'    # 特定产品数据问题
ISSUE_SCOPE = 'scope_rebuild'                  # 产品范围问题

# 计划类型常量
PLAN_COLUMN_PATCH = 'column_patch'             # 列级定向补导
PLAN_PRODUCT_PATCH = 'product_patch'           # 产品级定向重导
PLAN_SCOPE_REBUILD = 'scope_rebuild'           # 范围重界定（重叠复用）

# 严重等级中文 → 英文
SEVERITY_CN_TO_EN = {'严重': 'critical', '中等': 'medium', '轻微': 'minor'}

# 关键标识字段（合并与跨主题对齐必备，定向重导时必须保留）
KEY_FIELDS = [
    COL_SUB_ID, COL_PRODUCT_ID, COL_REGISTER, COL_SALES_CODE,
    COL_ISSUER, COL_PRODUCT_NAME, COL_SUB_PRODUCT_NAME,
]


# ============================================================
# 数据结构
# ============================================================


@dataclass
class ProblemScope:
    """单个检查规则的问题定位结果

    由检查附表解析而来，聚合某规则下受影响的产品标识与异常字段。
    """
    rule_id: str = ''
    rule_name: str = ''
    severity: str = 'medium'                  # critical / medium / minor
    category: str = 'anomaly'                 # 'compliance' / 'anomaly'
    anomaly_count: int = 0                    # 异常记录数
    affected_sub_ids: Set[str] = field(default_factory=set)
    affected_product_ids: Set[str] = field(default_factory=set)
    affected_register_codes: Set[str] = field(default_factory=set)
    affected_fields: Set[str] = field(default_factory=set)   # 异常字段（列名）
    field_record_counts: Dict[str, int] = field(default_factory=dict)  # 字段 -> 异常记录数

    @property
    def is_compliance(self) -> bool:
        return self.category == 'compliance'

    @property
    def affected_product_count(self) -> int:
        """受影响产品数：优先按子产品ID去重，子产品ID为空时按产品ID/登记编码去重"""
        if self.affected_sub_ids:
            return len(self.affected_sub_ids)
        if self.affected_product_ids:
            return len(self.affected_product_ids)
        return len(self.affected_register_codes)

    def to_dict(self) -> Dict[str, Any]:
        return {
            'rule_id': self.rule_id,
            'rule_name': self.rule_name,
            'severity': self.severity,
            'category': self.category,
            'anomaly_count': self.anomaly_count,
            'affected_sub_count': len(self.affected_sub_ids),
            'affected_product_count': len(self.affected_product_ids),
            'affected_fields': sorted(self.affected_fields),
        }


@dataclass
class IssueAnalysis:
    """单个规则的影响范围分析结果"""
    scope: ProblemScope
    issue_type: str = ISSUE_SPECIFIC_PRODUCT    # common_column / specific_product / scope_rebuild
    affected_sub_count: int = 0                 # 受影响子产品数（去重）
    coverage_ratio: float = 0.0                 # 受影响产品占全量产品比例（0~1）
    dominant_field: str = ''                    # 共性列问题的主异常字段
    dominant_field_ratio: float = 0.0           # 主异常字段占该规则异常记录比例
    reexport_sub_ids: Set[str] = field(default_factory=set)   # 需重导子产品
    reuse_sub_ids: Set[str] = field(default_factory=set)      # 可复用（重叠）子产品
    reexport_fields: Set[str] = field(default_factory=set)    # 需重导字段
    reason: str = ''                            # 分类理由（供计划书展示）

    def to_dict(self) -> Dict[str, Any]:
        return {
            'rule_id': self.scope.rule_id,
            'rule_name': self.scope.rule_name,
            'issue_type': self.issue_type,
            'affected_sub_count': self.affected_sub_count,
            'coverage_ratio': round(self.coverage_ratio, 4),
            'dominant_field': self.dominant_field,
            'dominant_field_ratio': round(self.dominant_field_ratio, 4),
            'reexport_sub_count': len(self.reexport_sub_ids),
            'reuse_sub_count': len(self.reuse_sub_ids),
            'reexport_fields': sorted(self.reexport_fields),
            'reason': self.reason,
        }


@dataclass
class ReexportPlan:
    """定向重导计划（最小重导范围 + 可复用范围）"""
    plan_type: str = PLAN_PRODUCT_PATCH         # column_patch / product_patch / scope_rebuild
    reason: str = ''
    target_sub_ids: List[str] = field(default_factory=list)      # 需重导子产品
    target_fields: List[str] = field(default_factory=list)       # 需重导字段（列级补导）
    reuse_sub_ids: List[str] = field(default_factory=list)       # 复用（不重导）
    new_sub_ids: List[str] = field(default_factory=list)         # 范围问题：新增产品
    removed_sub_ids: List[str] = field(default_factory=list)     # 范围问题：移除产品
    rule_ids: List[str] = field(default_factory=list)            # 触发规则
    source_appendix: str = ''                   # 来源检查附表路径
    created_at: str = field(default_factory=lambda: datetime.now().strftime('%Y-%m-%d %H:%M:%S'))

    @property
    def target_count(self) -> int:
        return len(self.target_sub_ids)

    @property
    def reuse_count(self) -> int:
        return len(self.reuse_sub_ids)

    def to_dict(self) -> Dict[str, Any]:
        return {
            'plan_type': self.plan_type,
            'reason': self.reason,
            'target_sub_count': len(self.target_sub_ids),
            'target_fields': list(self.target_fields),
            'reuse_sub_count': len(self.reuse_sub_ids),
            'new_sub_count': len(self.new_sub_ids),
            'removed_sub_count': len(self.removed_sub_ids),
            'rule_ids': list(self.rule_ids),
            'created_at': self.created_at,
        }


# ============================================================
# 工具函数
# ============================================================


def _clean_str(val: Any) -> str:
    """将任意值转为去除首尾空白的字符串（空值返回 ''）"""
    if val is None:
        return ''
    try:
        if pd.isna(val):
            return ''
    except (TypeError, ValueError):
        pass
    s = str(val).strip()
    if s.lower() in ('nan', 'none', 'null', '<na>'):
        return ''
    return s


def _parse_severity(val: Any) -> str:
    """严重等级中英映射（'中等'→'medium'；未知保留原值）"""
    s = _clean_str(val)
    if not s:
        return 'medium'
    return SEVERITY_CN_TO_EN.get(s, s.lower())


def _parse_rule_from_sheet(sheet_name: str) -> Tuple[str, str]:
    """从附表 sheet 名解析规则ID与规则名

    - '异常_R011_收益率合理范围检查' → ('R011', '收益率合理范围检查')
    - '合规性_统计日期异常' → ('', '统计日期异常')
    """
    name = sheet_name or ''
    if name.startswith(SHEET_PREFIX_ANOMALY):
        rest = name[len(SHEET_PREFIX_ANOMALY):]
        # 规则ID形如 R011 / R057 / R_UNQ_*：先匹配 字母+数字，再匹配其余
        m = re.match(r'^([A-Za-z]+\d+|[A-Za-z]+)(?:_(.*))?$', rest)
        if m:
            rule_id = m.group(1)
            rule_name = m.group(2) or rule_id
            return rule_id, rule_name
        return rest, rest
    if name.startswith(SHEET_PREFIX_COMPLIANCE):
        return '', name[len(SHEET_PREFIX_COMPLIANCE):]
    return '', name


# ============================================================
# 一、问题定位（Problem Localization）
# ============================================================


def localize_problems_from_appendix(appendix_path: str) -> List[ProblemScope]:
    """从检查附表 Excel 定位问题产品与异常字段（问题定位机制核心）

    解析逻辑：
      - 遍历全部 sheet，识别 异常_{规则ID}_* / 合规性_* 两类问题 sheet（跳过 豁免_*）
      - 每行提取 子产品ID/产品ID/登记编码 与 异常字段/异常规则/严重等级
      - 按规则聚合为 ProblemScope（规则ID 优先取行的"异常规则"列，其次取 sheet 名解析）

    Args:
        appendix_path: 检查附表 Excel 绝对路径

    Returns:
        ProblemScope 列表（无异常时返回空列表）

    Raises:
        FileNotFoundError: 附表不存在
    """
    if not appendix_path or not os.path.exists(appendix_path):
        raise FileNotFoundError(f'检查附表不存在: {appendix_path}')

    xl = pd.ExcelFile(appendix_path)
    rule_map: Dict[str, ProblemScope] = {}

    for sheet_name in xl.sheet_names:
        sheet_name = str(sheet_name)
        # 跳过豁免名单 sheet（豁免产品不属于问题，不参与重导定位）
        if sheet_name.startswith(SHEET_PREFIX_EXEMPTION):
            continue
        is_compliance = sheet_name.startswith(SHEET_PREFIX_COMPLIANCE)
        is_anomaly = sheet_name.startswith(SHEET_PREFIX_ANOMALY)
        if not (is_compliance or is_anomaly):
            continue  # 其他 sheet（说明/概览等）跳过

        df = pd.read_excel(xl, sheet_name=sheet_name, dtype=str)
        if df is None or df.empty:
            continue

        sheet_rule_id, sheet_rule_name = _parse_rule_from_sheet(sheet_name)

        for _, row in df.iterrows():
            # 规则ID 优先取行的"异常规则"列，其次取 sheet 名解析
            rule_id = _clean_str(row.get(COL_RULE)) or sheet_rule_id
            if not rule_id:
                rule_id = 'UNKNOWN'
            rule_name = sheet_rule_name or rule_id

            scope = rule_map.setdefault(rule_id, ProblemScope(
                rule_id=rule_id,
                rule_name=rule_name,
                category='compliance' if is_compliance else 'anomaly',
            ))
            scope.anomaly_count += 1
            # 严重等级取该规则下最高等级
            sev = _parse_severity(row.get(COL_SEVERITY))
            sev_order = {'critical': 3, 'medium': 2, 'minor': 1}
            if sev_order.get(sev, 0) > sev_order.get(scope.severity, 0):
                scope.severity = sev

            sub_id = _clean_str(row.get(COL_SUB_ID))
            product_id = _clean_str(row.get(COL_PRODUCT_ID))
            register_code = _clean_str(row.get(COL_REGISTER))
            anomaly_field = _clean_str(row.get(COL_FIELD))

            if sub_id:
                scope.affected_sub_ids.add(sub_id)
            if product_id:
                scope.affected_product_ids.add(product_id)
            if register_code:
                scope.affected_register_codes.add(register_code)
            if anomaly_field:
                scope.affected_fields.add(anomaly_field)
                scope.field_record_counts[anomaly_field] = (
                    scope.field_record_counts.get(anomaly_field, 0) + 1
                )

    xl.close()
    return list(rule_map.values())


# ============================================================
# 二、影响范围分析（Impact Analysis）
# ============================================================


def classify_issue_type(
    scope: ProblemScope,
    total_product_count: int = 0,
    common_column_threshold: float = 0.5,
    single_field_min_ratio: float = 0.6,
) -> IssueAnalysis:
    """单规则影响范围分类（机制：共性列 / 特定产品 / 范围问题）

    分类规则：
      1. 范围问题（scope_rebuild）：合规性规则（发行机构/存续状态/维度/统计日期等
         范围界定类异常）→ 产品范围本身需要重界定，重叠产品直接复用原导出
      2. 共性列问题（common_column）：单字段异常占该规则记录比例 ≥ single_field_min_ratio
         且受影响产品覆盖全量比例 ≥ common_column_threshold → 该列存在系统性共性问题，
         仅重导该列（受影响产品 + 该字段）
      3. 特定产品问题（specific_product）：其余场景 → 按产品精确重导

    Args:
        scope: 问题定位结果
        total_product_count: 全量产品数（用于覆盖率计算；0=未知）
        common_column_threshold: 共性列判定覆盖率阈值（默认 0.5）
        single_field_min_ratio: 主异常字段占记录比例阈值（默认 0.6）

    Returns:
        IssueAnalysis（含 issue_type / 重导范围 / 复用范围 / 分类理由）
    """
    affected_count = scope.affected_product_count
    coverage = (affected_count / total_product_count) if total_product_count else 0.0

    # 主异常字段统计（按异常记录数口径）
    field_counts: Dict[str, int] = dict(scope.field_record_counts or {})
    if not field_counts and scope.affected_fields:
        # 降级：无记录数明细时按字段去重计数
        field_counts = {f: 1 for f in scope.affected_fields}
    dominant_field = ''
    dominant_ratio = 0.0
    total_field_records = sum(field_counts.values())
    if field_counts:
        dominant_field = max(field_counts, key=field_counts.get)
        dominant_ratio = (
            field_counts.get(dominant_field, 0) / max(total_field_records, 1)
        )

    analysis = IssueAnalysis(
        scope=scope,
        affected_sub_count=affected_count,
        coverage_ratio=coverage,
        dominant_field=dominant_field,
        dominant_field_ratio=dominant_ratio,
    )

    # 1. 范围问题：合规性规则 → 范围重界定，重叠产品复用
    if scope.is_compliance:
        analysis.issue_type = ISSUE_SCOPE
        analysis.reexport_sub_ids = set(scope.affected_sub_ids)
        analysis.reason = (
            f'合规性规则 [{scope.rule_id}] 反映产品范围界定问题'
            f'（{scope.rule_name}），需重界定产品范围；重叠产品直接复用原导出结果'
        )
        return analysis

    # 2. 共性列问题：单字段主导 + 高覆盖率 → 系统性列问题
    if (
        len(scope.affected_fields) == 1
        or dominant_ratio >= single_field_min_ratio
    ) and coverage >= common_column_threshold:
        analysis.issue_type = ISSUE_COMMON_COLUMN
        analysis.reexport_sub_ids = set(scope.affected_sub_ids)
        analysis.reexport_fields = {dominant_field} if dominant_field else set(scope.affected_fields)
        analysis.reason = (
            f'字段「{dominant_field or list(scope.affected_fields)}」异常覆盖 '
            f'{affected_count} 个产品（占比 {coverage:.1%} ≥ {common_column_threshold:.0%}），'
            f'判定为共性列问题，仅定向补导该列'
        )
        return analysis

    # 3. 特定产品问题：其余场景
    analysis.issue_type = ISSUE_SPECIFIC_PRODUCT
    analysis.reexport_sub_ids = set(scope.affected_sub_ids)
    analysis.reexport_fields = set(scope.affected_fields)
    analysis.reason = (
        f'受影响产品 {affected_count} 个（占比 {coverage:.1%}），'
        f'按产品级定向重导，不影响未涉及产品'
    )
    return analysis


def analyze_impact(
    scopes: List[ProblemScope],
    total_product_count: int = 0,
    common_column_threshold: float = 0.5,
    single_field_min_ratio: float = 0.6,
) -> List[IssueAnalysis]:
    """批量影响范围分析（对全部问题规则逐一分类）

    Args:
        scopes: 问题定位结果列表
        total_product_count: 全量产品数（用于覆盖率计算；0=未知）
        common_column_threshold: 共性列判定覆盖率阈值
        single_field_min_ratio: 主异常字段占记录比例阈值

    Returns:
        IssueAnalysis 列表
    """
    return [
        classify_issue_type(
            s, total_product_count=total_product_count,
            common_column_threshold=common_column_threshold,
            single_field_min_ratio=single_field_min_ratio,
        )
        for s in scopes
    ]


# ============================================================
# 三、定向重导计划（Re-export Plan）
# ============================================================


def build_reexport_plan(
    analyses: List[IssueAnalysis],
    original_sub_ids: Optional[List[str]] = None,
    corrected_sub_ids: Optional[List[str]] = None,
    appendix_path: str = '',
    target_sub_ids_override: Optional[List[str]] = None,
    target_fields_override: Optional[List[str]] = None,
) -> ReexportPlan:
    """生成定向重导计划（最小重导范围 + 可复用范围）

    三种计划类型：
      - column_patch（共性列）：仅重导受影响产品的受影响字段；其余产品/字段直接复用
      - product_patch（特定产品）：仅重导受影响产品；未涉及产品直接复用
      - scope_rebuild（范围问题）：重界定产品范围后，重叠产品复用原导出，仅补差重导
        （新增产品 new_sub_ids / 移除产品 removed_sub_ids）

    Args:
        analyses: 影响范围分析列表
        original_sub_ids: 原导出包含的全部子产品ID（用于范围重叠计算；可选）
        corrected_sub_ids: 重界定后的正确产品范围（范围问题场景由调用方按修正参数重推；
            可选，缺省时以受影响产品作为重导集合）
        appendix_path: 来源检查附表路径（记录到计划）
        target_sub_ids_override: 用户指定的重导子产品ID（特定产品机制：允许用户精确定位
            问题产品ID/子产品ID 进行定向重导；可选）
        target_fields_override: 用户指定的重导字段（共性列机制：允许用户指定目标列；可选）

    Returns:
        ReexportPlan
    """
    if not analyses:
        return ReexportPlan(plan_type=PLAN_PRODUCT_PATCH, reason='无问题规则，无需重导')

    has_scope_issue = any(a.issue_type == ISSUE_SCOPE for a in analyses)
    has_common_column = any(a.issue_type == ISSUE_COMMON_COLUMN for a in analyses)
    has_specific = any(a.issue_type == ISSUE_SPECIFIC_PRODUCT for a in analyses)

    all_target_sub_ids: Set[str] = set()
    all_reuse_sub_ids: Set[str] = set()
    all_reexport_fields: Set[str] = set()
    rule_ids: Set[str] = set()

    for a in analyses:
        rule_ids.add(a.scope.rule_id)
        all_target_sub_ids |= a.reexport_sub_ids
        all_reexport_fields |= a.reexport_fields
        all_reuse_sub_ids |= a.reuse_sub_ids

    original_set = set(_clean_str(s) for s in (original_sub_ids or []) if _clean_str(s))

    # 用户指定重导范围（精确选择机制）：覆盖自动判定
    if target_sub_ids_override:
        all_target_sub_ids = set(
            _clean_str(s) for s in target_sub_ids_override if _clean_str(s)
        )
    if target_fields_override:
        all_reexport_fields = set(
            _clean_str(f) for f in target_fields_override if _clean_str(f)
        )

    # 范围问题：重叠复用
    if has_scope_issue and corrected_sub_ids is not None:
        corrected_set = set(_clean_str(s) for s in corrected_sub_ids if _clean_str(s))
        # 重叠 = 原导出 ∩ 修正范围 → 直接复用
        overlap = corrected_set & original_set if original_set else set()
        # 新增 = 修正范围 − 原导出 → 需重导
        new_ids = corrected_set - original_set if original_set else set(corrected_set)
        # 移除 = 原导出 − 修正范围 → 从最终文件剔除
        removed_ids = original_set - corrected_set if original_set else set()
        # 受影响产品仍纳入重导（即使重叠，因为数据有问题）
        affected_ids = all_target_sub_ids
        plan = ReexportPlan(
            plan_type=PLAN_SCOPE_REBUILD,
            reason=(
                f'检测到 {len([a for a in analyses if a.issue_type == ISSUE_SCOPE])} 条'
                f'产品范围问题规则；修正后范围 {len(corrected_set)} 个产品，'
                f'重叠 {len(overlap)} 个直接复用，新增 {len(new_ids)} 个补导，'
                f'移除 {len(removed_ids)} 个'
            ),
            target_sub_ids=sorted(affected_ids | new_ids),
            target_fields=sorted(all_reexport_fields),
            reuse_sub_ids=sorted(overlap - affected_ids),
            new_sub_ids=sorted(new_ids),
            removed_sub_ids=sorted(removed_ids),
            rule_ids=sorted(rule_ids),
            source_appendix=appendix_path,
        )
        return plan

    # 共性列问题：列级定向补导
    if has_common_column and not has_specific:
        plan_type = PLAN_COLUMN_PATCH
        reason = (
            f'检测到 {len([a for a in analyses if a.issue_type == ISSUE_COMMON_COLUMN])} 条'
            f'共性列问题规则；仅定向补导受影响产品的 '
            f'{sorted(all_reexport_fields) if all_reexport_fields else "指定"} 字段'
        )
    else:
        # 特定产品（或混合）：产品级定向重导
        plan_type = PLAN_PRODUCT_PATCH
        reason = (
            f'检测到 {len(analyses)} 条问题规则；定向重导 {len(all_target_sub_ids)} 个受影响产品，'
            f'未涉及产品与字段直接复用原导出'
        )

    # 复用范围：原导出中未被重导覆盖的产品
    reuse = set()
    if original_set:
        reuse = original_set - all_target_sub_ids

    return ReexportPlan(
        plan_type=plan_type,
        reason=reason,
        target_sub_ids=sorted(all_target_sub_ids),
        target_fields=sorted(all_reexport_fields),
        reuse_sub_ids=sorted(reuse),
        rule_ids=sorted(rule_ids),
        source_appendix=appendix_path,
    )


# ============================================================
# 四、定向覆盖合并（Targeted Merge）
# ============================================================


def merge_patch(
    original_df: pd.DataFrame,
    patch_df: pd.DataFrame,
    key_col: str = COL_SUB_ID,
    patch_fields: Optional[List[str]] = None,
    keep_unmatched_patch_rows: bool = True,
    remove_keys: Optional[List[str]] = None,
) -> Tuple[pd.DataFrame, List[str]]:
    """按子产品ID定向覆盖合并（产品范围重叠复用 + 定向修复）

    规则：
      1. 以 original_df 为基底，保留全部原行
      2. patch 中命中 original key 的行 → 按 key 覆盖：
         - patch_fields 为 None → 整行覆盖（patch 的列替换 original 对应列）
         - patch_fields 指定 → 仅覆盖这些列，其余列保留 original 值
      3. patch 中新增产品（original 中无该 key）→ 追加（范围问题新增产品场景）
      4. remove_keys 指定的 key → 从结果中剔除（范围问题移除产品场景）
      5. 未涉及的 original 行 → 原样保留（重叠复用）

    Args:
        original_df: 原导出 DataFrame（基底）
        patch_df: 定向重导结果 DataFrame（仅受影响产品/字段）
        key_col: 行键列名（默认 子产品ID）
        patch_fields: 需覆盖的列（None=整行覆盖）
        keep_unmatched_patch_rows: patch 中未命中 original 的行是否追加（默认 True）
        remove_keys: 需从结果中剔除的 key 列表（范围问题移除产品；可选）

    Returns:
        (合并后 DataFrame, 告警列表)

    Raises:
        ValueError: 基底或补丁缺少行键列
    """
    warnings: List[str] = []
    if original_df is None or original_df.empty:
        raise ValueError('original_df 不能为空（基底缺失）')
    if patch_df is None or patch_df.empty:
        # 无补丁：直接返回基底（若需剔除则剔除）
        merged = original_df.copy()
        if remove_keys:
            remove_set = set(_clean_str(k) for k in remove_keys if _clean_str(k))
            merged = merged[~merged[key_col].astype(str).str.strip().isin(remove_set)]
            warnings.append(f'范围问题：剔除 {len(remove_set)} 个产品（无补丁数据）')
        return merged, warnings
    if key_col not in original_df.columns:
        raise ValueError(f'基底缺少行键列: {key_col}（可用列: {list(original_df.columns)}）')
    if key_col not in patch_df.columns:
        raise ValueError(f'补丁缺少行键列: {key_col}（可用列: {list(patch_df.columns)}）')

    base = original_df.copy()
    patch = patch_df.copy()

    # 行键统一转字符串（避免 int/str 类型不匹配）
    base[key_col] = base[key_col].astype(str).str.strip()
    patch[key_col] = patch[key_col].astype(str).str.strip()

    # 定向覆盖范围
    if patch_fields:
        patch_cols = [key_col] + [c for c in patch_fields if c in patch.columns and c != key_col]
        missing = [c for c in patch_fields if c not in patch.columns]
        if missing:
            warnings.append(f'补丁缺少字段，跳过覆盖: {missing}')
        patch = patch[patch_cols]
    else:
        patch_cols = list(patch.columns)

    # 命中键
    base_key_set = set(base[key_col].tolist())
    patch_key_set = set(patch[key_col].tolist())
    hit_keys = patch_key_set & base_key_set
    new_keys = patch_key_set - base_key_set

    if new_keys and not keep_unmatched_patch_rows:
        warnings.append(f'补丁含 {len(new_keys)} 个新增产品（基底无此键），按配置不追加')

    # pandas ≥3.0 兼容：基底字符串列放宽为 object
    # ------------------------------------------------------------
    # 原导出文件由 `_load_original_export()` 以 `dtype=str` 读入（底稿统一以文本承载，
    # 避免登记编码/销售代码等丢前导零与精度）；而定向重导的补丁来自重新查询，数值列
    # （收益率/存续规模等）为 int/float。pandas ≥3.0 下 `dtype=str` 得到的是**严格**
    # `str`（Arrow 字符串）dtype，向其中写入非字符串值会抛
    # `TypeError: Invalid value ... for dtype 'str'`（pandas 2.x 为 object dtype，
    # 可混合承载，故旧版本不报错）。
    # 处理：仅对"基底为字符串 dtype 且补丁为数值/非字符串 dtype"的列，把基底该列放宽为
    # object（恢复既有混合承载行为）；其余列 dtype 保持不变，不影响既有权衡。
    def _is_str_dtype(dtype) -> bool:
        return isinstance(dtype, pd.StringDtype) or str(dtype) in ('str', 'string')

    for col in patch_cols:
        if col == key_col or col not in base.columns or col not in patch.columns:
            continue
        if _is_str_dtype(base[col].dtype) and not _is_str_dtype(patch[col].dtype):
            base[col] = base[col].astype(object)

    # 逐行覆盖（命中行）
    base_index_map = {k: i for i, k in enumerate(base[key_col].tolist())}
    for _, prow in patch.iterrows():
        k = prow[key_col]
        if k not in base_index_map:
            if keep_unmatched_patch_rows:
                continue  # 新键稍后统一追加
            continue
        row_idx = base_index_map[k]
        for col in patch_cols:
            if col == key_col:
                continue
            base.at[row_idx, col] = prow[col]

    # 追加新增产品
    appended_rows: List[pd.Series] = []
    if keep_unmatched_patch_rows and new_keys:
        new_patch = patch[patch[key_col].isin(new_keys)]
        for _, prow in new_patch.iterrows():
            row = pd.Series(index=base.columns, dtype='object')
            for col in base.columns:
                row[col] = prow[col] if col in patch.columns else ''
            appended_rows.append(row)
        if appended_rows:
            base = pd.concat([base, pd.DataFrame(appended_rows)], ignore_index=True)
        warnings.append(f'追加 {len(appended_rows)} 个新增产品（范围补差）')

    # 剔除移除产品（范围问题）
    if remove_keys:
        remove_set = set(_clean_str(k) for k in remove_keys if _clean_str(k))
        base = base[~base[key_col].isin(remove_set)]
        warnings.append(f'范围问题：剔除 {len(remove_set)} 个产品')

    base = base.reset_index(drop=True)
    return base, warnings


# ============================================================
# 五、参考执行器（基础信息主题定向重导）
# ============================================================


def _resolve_org_ids_for_sub_ids(db, sub_ids: List[str]) -> List[int]:
    """从子产品表反查受影响产品的 org_id（定向重导无需依赖原始机构范围）

    Args:
        db: CMyDb 连接
        sub_ids: 子产品ID列表

    Returns:
        org_id 列表（去重，非空）
    """
    ids = [_clean_str(s) for s in sub_ids if _clean_str(s)]
    if not ids:
        return []
    org_ids: Set[int] = set()
    CHUNK = 5000
    try:
        for i in range(0, len(ids), CHUNK):
            batch = ids[i:i + CHUNK]
            placeholders = ','.join(['%s'] * len(batch))
            sql = (
                f'SELECT DISTINCT org_id FROM lh_dc_wealth_sub_product '
                f'WHERE sub_id IN ({placeholders}) AND valid = 1'
            )
            db.reCoon()
            db.cursor.execute(sql, batch)
            for row in db.cursor.fetchall():
                try:
                    org_ids.add(int(row.get('org_id', 0)))
                except (TypeError, ValueError):
                    continue
    except Exception:
        pass
    return sorted(org_ids)


def query_basic_info_subset(
    db,
    plan: ReexportPlan,
    query_params: Optional[Dict[str, Any]] = None,
    logger=None,
) -> pd.DataFrame:
    """参考执行器：基础信息主题定向重导查询

    仅查询受影响产品（target_sub_ids）+ 受影响字段（target_fields），
    不触碰未涉及产品（避免全量重导）。

    设计说明：
      - 本函数为"基础信息"主题的参考实现；其他主题可注入自定义 query_fn
        （签名与 run_targeted_reexport.query_fn 一致）以复用同一套定位/计划/合并框架
      - 关键标识字段（子产品ID/产品ID/登记编码/销售代码等）强制保留，保证合并对齐

    Args:
        db: CMyDb 连接
        plan: 定向重导计划（读取 target_sub_ids / target_fields）
        query_params: 覆盖查询参数（可选）
            - 'target_date': 统计日期（默认今天）
            - 'survival_type': 存续模式（默认 'no_filter'，定向重导不重过滤范围）
            - 'product_dimension': 产品维度（默认 'sub'）
            - 'org_ids': 机构ID（缺省时自动从受影响产品反查）
            - 'field_filters': 业务字段筛选（可选）
        logger: 日志对象

    Returns:
        定向重导结果 DataFrame（含关键标识字段 + 受影响字段）
    """
    qp = query_params or {}
    target_date = qp.get('target_date') or datetime.now().strftime('%Y-%m-%d')
    survival_type = qp.get('survival_type', 'no_filter')
    product_dimension = qp.get('product_dimension', 'sub')
    org_ids = qp.get('org_ids') or _resolve_org_ids_for_sub_ids(db, plan.target_sub_ids)

    if not org_ids:
        if logger:
            logger.warn('[定向重导] 无法解析受影响产品的 org_id，返回空结果')
        return pd.DataFrame()

    # 关键标识字段 + 受影响字段（去重保序）
    from query_engine import mysql_query_basic_info
    fields_cn: List[str] = []
    for f in KEY_FIELDS + list(plan.target_fields):
        if f not in fields_cn:
            fields_cn.append(f)

    if logger:
        logger.info(
            f'[定向重导] 基础信息子集查询：{len(plan.target_sub_ids)} 个产品，'
            f'{len(fields_cn)} 个字段，org_ids={org_ids[:5]}..., survival={survival_type}'
        )

    df = mysql_query_basic_info(
        db=db,
        target_org_ids=org_ids,
        target_date=target_date,
        fields_cn=fields_cn,
        logger=logger,
        survival_type=survival_type,
        product_dimension=product_dimension,
        target_sub_ids=plan.target_sub_ids,
        enable_dedupe=False,  # 定向重导：保留全部目标子产品，不做产品键去重
        field_filters=qp.get('field_filters'),
    )
    return df


# ============================================================
# 六、Step 10 联动主入口
# ============================================================


def run_targeted_reexport(
    appendix_path: str,
    original_export_path: str,
    output_dir: Optional[str] = None,
    query_fn: Optional[Callable] = None,
    query_params: Optional[Dict[str, Any]] = None,
    total_product_count: int = 0,
    original_sub_ids: Optional[List[str]] = None,
    corrected_sub_ids: Optional[List[str]] = None,
    target_sub_ids_override: Optional[List[str]] = None,
    target_fields_override: Optional[List[str]] = None,
    original_sheet: Optional[str] = None,
    patch_fields: Optional[List[str]] = None,
    remove_keys: Optional[List[str]] = None,
    save_merged: bool = True,
    logger=None,
) -> Dict[str, Any]:
    """定向重导闭环主入口（Step 10 联动）

    执行链路：问题定位 → 影响范围分析 → 定向重导计划 → 定向重导查询（可选） → 定向覆盖合并

    Args:
        appendix_path: 检查附表路径
        original_export_path: 原导出文件路径
        output_dir: 输出目录（None=与原导出同目录）
        query_fn: 定向重导查询函数（None=使用基础信息参考实现 query_basic_info_subset；
            签名：query_fn(db, plan, query_params, logger) -> pd.DataFrame）
        query_params: 查询参数（透传给 query_fn）
        total_product_count: 全量产品数（覆盖率计算；0=从原导出自动推导）
        original_sub_ids: 原导出全部子产品ID（复用范围计算；None=从原导出自动提取）
        corrected_sub_ids: 修正后的正确产品范围（范围问题场景；可选）
        target_sub_ids_override: 用户指定的重导子产品ID（特定产品精确选择；可选）
        target_fields_override: 用户指定的重导字段（共性列指定；可选）
        original_sheet: 原导出 sheet 名（默认自动选择主汇总表）
        patch_fields: 合并时仅覆盖的字段（None=整行覆盖）
        remove_keys: 需从结果剔除的 key（范围问题移除产品；可选）
        save_merged: 是否保存合并后文件（默认 True）
        logger: 日志对象

    Returns:
        结果字典：定位/分析/计划/合并统计/产物路径
    """
    from task_timing import mark_task_start, mark_task_end, get_current

    mark_task_start()
    result: Dict[str, Any] = {
        'appendix_path': appendix_path,
        'original_export_path': original_export_path,
        'scopes': [], 'analyses': [], 'plan': None,
        'merged_saved': False, 'merged_path': '', 'warnings': [],
    }

    try:
        # 1. 问题定位
        scopes = localize_problems_from_appendix(appendix_path)
        result['scopes'] = [s.to_dict() for s in scopes]
        if logger:
            logger.info(f'[定向重导] 问题定位：{len(scopes)} 条问题规则')

        if not scopes:
            result['plan'] = ReexportPlan(
                plan_type=PLAN_PRODUCT_PATCH, reason='检查附表无异常规则，无需定向重导'
            ).to_dict()
            result['message'] = '检查附表无异常规则，无需定向重导'
            mark_task_end()
            result['timing'] = get_current()
            return result

        # 2. 提取原导出产品集合（用于覆盖率与复用范围计算）
        if total_product_count == 0 or original_sub_ids is None:
            base_df = _load_original_df(original_export_path, original_sheet)
            if total_product_count == 0:
                total_product_count = len(base_df) if base_df is not None else 0
            if original_sub_ids is None and base_df is not None and COL_SUB_ID in base_df.columns:
                original_sub_ids = [
                    _clean_str(v) for v in base_df[COL_SUB_ID].tolist() if _clean_str(v)
                ]

        # 3. 影响范围分析
        analyses = analyze_impact(scopes, total_product_count=total_product_count)
        result['analyses'] = [a.to_dict() for a in analyses]
        if logger:
            for a in analyses:
                logger.info(f'  [{a.scope.rule_id}] {a.issue_type}（{a.reason}）')

        # 4. 定向重导计划
        plan = build_reexport_plan(
            analyses,
            original_sub_ids=original_sub_ids,
            corrected_sub_ids=corrected_sub_ids,
            appendix_path=appendix_path,
            target_sub_ids_override=target_sub_ids_override,
            target_fields_override=target_fields_override,
        )
        result['plan'] = plan.to_dict()
        if logger:
            logger.info(
                f'[定向重导] 计划：{plan.plan_type}，重导 {plan.target_count} 个产品，'
                f'复用 {plan.reuse_count} 个产品'
            )

        # 5. 定向重导查询（仅受影响产品/字段）
        patch_df = pd.DataFrame()
        if plan.target_sub_ids:
            if query_fn is None:
                # 默认参考实现：基础信息主题子集查询；DB 不可用时降级为计划+空补丁
                import mydb_module as mm
                db = None
                try:
                    db = mm.CMyDb(dbname='lh_dc_wealth_investment')
                    db.connect_db()
                    patch_df = query_basic_info_subset(db, plan, query_params, logger)
                except Exception as e:
                    result['warnings'].append(f'定向重导查询不可用（{e}），仅生成计划；'
                                              f'请通过 query_fn 注入主题定向查询函数')
                    if logger:
                        logger.warn(f'[定向重导] 默认查询降级: {e}')
                finally:
                    if db is not None:
                        try:
                            db.condb.close()
                        except Exception:
                            pass
            else:
                patch_df = query_fn(plan, query_params, logger)

        result['patch_rows'] = len(patch_df) if patch_df is not None else 0
        if logger:
            logger.info(f'[定向重导] 查询结果：{result["patch_rows"]} 行（目标 {plan.target_count} 个产品）')

        # 6. 定向覆盖合并
        # 合并覆盖字段选择：
        #   - column_patch（共性列）：仅覆盖受影响字段（plan.target_fields）
        #   - product_patch / scope_rebuild：覆盖补丁返回的全部列（整行替换受影响产品）
        #   - 调用方显式传入 patch_fields 时优先采用
        effective_patch_fields = patch_fields
        if effective_patch_fields is None and plan.plan_type == PLAN_COLUMN_PATCH:
            effective_patch_fields = list(plan.target_fields) or None
        merged_df, warnings = _merge_with_original(
            original_export_path, patch_df, original_sheet,
            patch_fields=effective_patch_fields,
            remove_keys=remove_keys,
        )
        result['warnings'] = warnings
        result['merged_rows'] = len(merged_df) if merged_df is not None else 0
        if logger:
            for w in warnings:
                logger.warn(f'[定向重导] {w}')

        # 7. 保存合并结果与计划书
        output_dir = output_dir or os.path.dirname(os.path.abspath(original_export_path)) or '.'
        os.makedirs(output_dir, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        base_name = os.path.splitext(os.path.basename(original_export_path))[0]

        plan_md_path = os.path.join(output_dir, f'{base_name}_定向重导计划_{timestamp}.md')
        _save_plan_report(plan, plan_md_path)
        result['plan_report_path'] = plan_md_path

        if save_merged and merged_df is not None and not merged_df.empty:
            merged_path = os.path.join(output_dir, f'{base_name}_定向重导_{timestamp}.xlsx')
            merged_df.to_excel(merged_path, sheet_name=MAIN_DATA_SHEET_NAME, index=False)
            result['merged_path'] = merged_path
            result['merged_saved'] = True
            if logger:
                logger.info(f'[定向重导] 合并文件已保存: {merged_path}')

        mark_task_end()
        result['timing'] = get_current()
        return result
    except Exception as e:
        mark_task_end()
        result['error'] = str(e)
        if logger:
            logger.error(f'[定向重导] 执行失败: {e}')
        raise


def _load_original_df(
    original_export_path: str,
    original_sheet: Optional[str] = None,
) -> Optional[pd.DataFrame]:
    """加载原导出文件主数据底稿（自动选择 sheet）

    Args:
        original_export_path: 原导出文件路径
        original_sheet: 指定 sheet 名（None=自动选择 数据底稿/主汇总表/评价结果 或首个数据 sheet）

    Returns:
        主数据 DataFrame（加载失败返回 None）
    """
    if not original_export_path or not os.path.exists(original_export_path):
        return None
    try:
        if original_sheet:
            return pd.read_excel(original_export_path, sheet_name=original_sheet, dtype=str)
        xl = pd.ExcelFile(original_export_path)
        _name = find_main_data_sheet(xl.sheet_names)
        if _name:
            df = pd.read_excel(xl, sheet_name=_name, dtype=str)
            xl.close()
            return df
        # 兜底：取第一个 sheet
        first = xl.sheet_names[0] if xl.sheet_names else None
        df = pd.read_excel(xl, sheet_name=first, dtype=str) if first else None
        xl.close()
        return df
    except Exception:
        return None


def _merge_with_original(
    original_export_path: str,
    patch_df: pd.DataFrame,
    original_sheet: Optional[str] = None,
    patch_fields: Optional[List[str]] = None,
    remove_keys: Optional[List[str]] = None,
) -> Tuple[Optional[pd.DataFrame], List[str]]:
    """加载原导出并与补丁定向覆盖合并"""
    base_df = _load_original_df(original_export_path, original_sheet)
    if base_df is None:
        return None, ['原导出加载失败，无法合并']
    return merge_patch(
        base_df,
        patch_df,
        key_col=COL_SUB_ID,
        patch_fields=patch_fields,
        keep_unmatched_patch_rows=True,
        remove_keys=remove_keys,
    )


# ============================================================
# 计划书生成
# ============================================================


def _save_plan_report(plan: ReexportPlan, output_path: str) -> str:
    """生成定向重导计划书 Markdown"""
    os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
    d = plan.to_dict()

    lines = [
        '# 定向重导计划书',
        '',
        f'> **生成时间**：{plan.created_at}',
        f'> **来源检查附表**：{plan.source_appendix or "-"}',
        '',
        '## 一、计划摘要',
        '',
        f'- **计划类型**：{d["plan_type"]}',
        f'- **触发规则**：{", ".join(d["rule_ids"]) or "-"}',
        f'- **重导产品数**：{d["target_sub_count"]}',
        f'- **复用产品数**：{d["reuse_sub_count"]}（重叠直接复用，不重复导出）',
        f'- **新增产品数**：{d["new_sub_count"]}（范围补差）',
        f'- **移除产品数**：{d["removed_sub_count"]}',
        f'- **重导字段**：{", ".join(d["target_fields"]) or "全部字段"}',
        '',
        '## 二、计划理由',
        '',
        plan.reason or '-',
        '',
        '## 三、机制说明',
        '',
        '| 计划类型 | 对应机制 | 说明 |',
        '|---|---|---|',
        '| column_patch | 共性列数据问题处理机制 | 仅定向补导受影响产品的受影响字段，其余列/产品原样保留 |',
        '| product_patch | 特定产品数据问题处理机制 | 按子产品ID/产品ID 精确重导受影响产品，未涉及产品直接复用 |',
        '| scope_rebuild | 产品范围问题处理机制 | 重界定产品范围，重叠产品直接复用已有导出结果，仅补差重导 |',
        '',
        '## 四、执行要求',
        '',
        '1. 重导查询仅覆盖受影响产品与字段，严禁触发全量导出。',
        '2. 合并以原导出为基底，仅覆盖受影响行/字段，未涉及数据原样保留。',
        '3. 合并后需对受影响规则定向复检（可复用原检查附表排除豁免后的剩余异常清单）。',
        '',
    ]
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    return output_path


# ============================================================
# CLI 入口
# ============================================================


def main(argv: Optional[List[str]] = None) -> int:
    """CLI 入口：python scripts/targeted_reexport.py --appendix <path> [--original <path>]

    示例：
      python scripts/targeted_reexport.py \\
          --appendix "exports/某主题/某主题_检查附表_20260817_141353.xlsx" \\
          --original "exports/某主题/某主题_导出_20260817_135801.xlsx" \\
          --plan-only
    """
    import argparse
    import logging

    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
    logger = logging.getLogger('targeted_reexport')

    parser = argparse.ArgumentParser(description='智评理财数据库定向重导工具')
    parser.add_argument('--appendix', required=True, help='检查附表 Excel 路径')
    parser.add_argument('--original', help='原导出文件路径（合并用；缺省仅输出定位/分析/计划）')
    parser.add_argument('--output-dir', help='输出目录（默认与原导出同目录）')
    parser.add_argument('--total-products', type=int, default=0, help='全量产品数（覆盖率计算）')
    parser.add_argument('--plan-only', action='store_true', help='仅生成计划书，不执行查询与合并')
    args = parser.parse_args(argv)

    if args.plan_only or not args.original:
        scopes = localize_problems_from_appendix(args.appendix)
        total = args.total_products  # 未知时传 0：覆盖率视为未知，不误判共性列
        analyses = analyze_impact(scopes, total_product_count=total)
        plan = build_reexport_plan(analyses, appendix_path=args.appendix)
        output_dir = args.output_dir or os.path.dirname(os.path.abspath(args.appendix)) or '.'
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        plan_path = os.path.join(output_dir, f'定向重导计划_{timestamp}.md')
        _save_plan_report(plan, plan_path)
        print(f'问题规则：{len(scopes)} 条')
        for a in analyses:
            print(f'  [{a.scope.rule_id}] {a.issue_type}：{a.reason}')
        print(f'计划类型：{plan.plan_type}，重导 {plan.target_count} 个产品，复用 {plan.reuse_count} 个')
        print(f'计划书已生成：{plan_path}')
        return 0

    result = run_targeted_reexport(
        appendix_path=args.appendix,
        original_export_path=args.original,
        output_dir=args.output_dir,
        total_product_count=args.total_products,
    )
    print(f'问题规则：{len(result["scopes"])} 条')
    print(f'计划类型：{result["plan"]["plan_type"]}，重导 {result["plan"]["target_sub_count"]} 个产品')
    if result.get('merged_path'):
        print(f'合并文件：{result["merged_path"]}')
    print(f'计划书：{result.get("plan_report_path")}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
