#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
base_rule - 数据检查规则基类与核心数据结构

版本: v1.3
创建日期: 2026-07-18
最后更新: 2026-10-09（版本元数据对齐）

功能：
  定义数据检查分析的核心数据结构，供规则函数与引擎使用：
    - AnomalyRecord: 单条异常记录
    - CheckResult: 单条规则检查结果
    - CheckContext: 检查上下文（统一的数据要求说明）
    - CheckReport: 检查报告（汇总）

依据：第四部分_已有数据验证与数据检查分析 v2.0 §9.4.1
"""

from dataclasses import dataclass, field
from typing import Any, List, Dict, Optional


__version__ = '1.3.0'


@dataclass
class AnomalyRecord:
    """单条异常记录（对应附表中的一行）

    属性对应§7.3.2 附表统一列结构
    """
    product_id: str = ''          # 产品ID
    sub_product_id: str = ''      # 子产品ID
    register_code: str = ''       # 登记编码
    sales_code: str = ''          # 发行机构销售代码（v2.1.42 新增：定位产品上下文）
    issuer: str = ''              # 发行机构
    product_name: str = ''        # 母产品名称
    sub_product_name: str = ''    # 子产品名称
    anomaly_field: str = ''       # 异常字段
    original_value: Any = None    # 原始值
    expected_value: str = ''      # 预期值/约束
    anomaly_reason: str = ''      # 异常原因
    rule_id: str = ''             # 规则ID
    severity: str = 'medium'      # 严重等级：critical/medium/minor
    # v1.2 新增：规则级扩展字段（用于记录级复合豁免键等）
    #   非标资产记录级豁免需要（登记编码+销售代码+变更日期+非标序号）全命中，
    #   由规则函数写入 extra={'变更日期': ..., '非标序号': ...}，供 check_exemption
    #   做记录级严格匹配；不参与 AnomalyRecord.to_dict() 的统一列输出。
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转为字典（便于写入 Excel/CSV）"""
        return {
            '产品ID': self.product_id,
            '子产品ID': self.sub_product_id,
            '登记编码': self.register_code,
            '发行机构销售代码': self.sales_code,
            '发行机构': self.issuer,
            '母产品名称': self.product_name,
            '子产品名称': self.sub_product_name,
            '异常字段': self.anomaly_field,
            '原始值': self.original_value,
            '预期值': self.expected_value,
            '异常原因': self.anomaly_reason,
            '异常规则': self.rule_id,
            '严重等级': self.severity,
        }


@dataclass
class CheckResult:
    """单条规则检查结果"""
    rule_id: str = ''
    rule_name: str = ''
    severity: str = 'medium'
    category: str = ''
    passed: bool = True
    anomalies: List[AnomalyRecord] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    # v2.1.7 新增：规则是否被标记为"不适用"（例如 applicable_fields 全部不在 df.columns 中）
    # 默认为 None（保持向后兼容），具体由 run_data_check / check_report_generator 判定
    is_skipped: Optional[bool] = None

    @property
    def anomaly_count(self) -> int:
        return len(self.anomalies)

    @property
    def affected_product_count(self) -> int:
        """涉及产品数（按子产品ID去重）"""
        ids = {a.sub_product_id or a.product_id for a in self.anomalies}
        return len(ids)


@dataclass
class CheckContext:
    """检查上下文（统一的数据要求说明）

    由数据要求说明（JSON配置 / MD文档 / 文字描述）解析而来
    """
    product_scope: Dict = field(default_factory=dict)
    # product_scope 结构：
    #   issuuers: list         预期发行机构列表
    #   investment_types: list 预期投资性质列表
    #   survival_type: str     point / range
    #   target_date: str       统计日期 YYYY-MM-DD
    #   dimension: str         product / sub

    field_constraints: Dict = field(default_factory=dict)
    # field_constraints 结构：
    #   required_fields: list  必须存在的字段名
    #   field_types: dict      字段类型约束
    #   field_ranges: dict     字段值域约束 {min, max}
    #   field_formats: dict    字段格式约束

    export_spec: Dict = field(default_factory=dict)
    # export_spec 结构：
    #   default_fields_version: str
    #   fee_included: bool
    #   es_included: bool

    uniqueness_fields: List = field(default_factory=list)
    # uniqueness_fields: 用户通过互动确认项确认的唯一性检查字段组合
    # 由导出流程在确认阶段写入，R012 规则读取此字段执行检查
    # 默认空列表 -> R012 回退到 [登记编码, 发行机构销售代码]

    # §15 联动字段：v1.5 新增
    uniqueness_dimension: str = 'sub'  # §15.1/§15.2: 'sub' or 'product'
    # uniqueness_dimension: 用户通过互动确认项 UNIQUENESS_PRODUCT_DIMENSION 选择的维度
    # 写入时机：导出流程确认阶段
    # 读取规则：R_UNQ_NET_DIMENSION、R_UNQ_NET_COMPOSITE
    # 默认 'sub'（子产品）

    uniqueness_date_type: str = '净值日期'  # §15.2/§15.3
    # uniqueness_date_type: 用户通过互动确认项 UNIQUENESS_DATE_TYPE 选择的日期类型
    # 读取规则：R_UNQ_NET_COMPOSITE
    # 默认 '净值日期'

    uniqueness_composite_enabled: bool = True  # §15.2
    # uniqueness_composite_enabled: 用户通过互动确认项 UNIQUENESS_COMPOSITE_KEYS 控制
    # True=启用复合维度去重，False=不过滤

    source_sqls: List[str] = field(default_factory=list)
    # source_sqls: 导出链路实际执行过的 SQL 语句，供 R080 做 valid=1 源侧检查；
    # 由 requirement_spec 顶层 source_sqls 注入

    df: Any = None  # 待检查 DataFrame


@dataclass
class CheckReport:
    """检查报告（汇总）"""
    data_file_path: str = ''
    mode: str = 'standalone'           # auto / standalone
    report_path: str = ''              # Markdown主报告路径
    appendix_paths: List[str] = field(default_factory=list)
    compliance_results: List[CheckResult] = field(default_factory=list)
    field_quality_results: Dict = field(default_factory=dict)
    anomaly_results: List[CheckResult] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    corrections: List[Dict] = field(default_factory=list)  # 底层数据修正清单
    correction_list_path: str = ''     # 修正清单Excel文件路径
    # v1.3 新增：任务专属检查段（"两段式报告"第二段，如逐日序列 R096/R097）。
    #   默认空列表 → 对既有报告零行为变化；非空时主报告新增一个专属检查段、
    #   附表与结论一并纳入，避免"正文有异常而附录显示不适用"的自相矛盾。
    extra_reports: List['CheckReport'] = field(default_factory=list)

    @property
    def _all_results(self) -> List['CheckResult']:
        """全部检查结果（合规 + 异常 + 任务专属检查段），用于结论 / 严重度统一聚合。

        一致性修复：此前结论仅遍历 anomaly_results，compliance_results
        （如 R013 发行机构类型、R015 存续状态、R016 维度唯一性）失败时
        不会进入结论，导致合规表显示未通过而结论却判为通过/有条件合格。
        v1.3：并入 extra_reports（两段式报告第二段），使结论覆盖任务专属检查段。
        """
        results = list(self.compliance_results) + list(self.anomaly_results)
        for extra in self.extra_reports or []:
            results.extend(list(extra.compliance_results) + list(extra.anomaly_results))
        return results

    @property
    def total_anomaly_count(self) -> int:
        """总异常记录数"""
        return sum(r.anomaly_count for r in self._all_results)

    @property
    def critical_count(self) -> int:
        """critical级别规则数（未通过）"""
        return sum(1 for r in self._all_results
                   if r.severity == 'critical' and not r.passed)

    @property
    def conclusion(self) -> str:
        """检查结论（对齐§8.1 异常分级判定规则）

        判定同时覆盖 compliance_results 与 anomaly_results，
        任一"严重"级未通过判"不合格"，任一"中等"级未通过判"有条件合格"。

        Returns:
            '合格' / '不合格' / '有条件合格'
        """
        has_critical = any(
            not r.passed and r.severity == 'critical'
            for r in self._all_results
        )
        has_medium = any(
            not r.passed and r.severity == 'medium'
            for r in self._all_results
        )
        if has_critical:
            return '不合格'
        if has_medium:
            return '有条件合格'
        return '合格'
