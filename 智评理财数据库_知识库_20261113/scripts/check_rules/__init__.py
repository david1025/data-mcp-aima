#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
check_rules - 数据检查规则注册表与加载机制

版本: v1.2.0
创建日期: 2026-07-18
最后更新: 2026-09-24

功能：
  1. 提供全局规则注册表 RULE_REGISTRY
  2. 提供 @register_check_rule 装饰器
  3. 启动时自动加载所有规则模块

依据：第四部分_已有数据验证与数据检查分析 v2.0 §5.3、§9.4.2
"""

from typing import Dict, Any, List, Optional, Callable

__version__ = '1.2.0'
__all__ = ['RULE_REGISTRY', 'register_check_rule', 'load_all_rules',
           'get_rule', 'list_rules', 'filter_rules']


# ============================================================
# 全局规则注册表
# ============================================================

RULE_REGISTRY: Dict[str, Dict[str, Any]] = {}


def register_check_rule(
    rule_id: str,
    name: str,
    description: str,
    severity: str,
    category: str,
    applicable_fields: Optional[List[str]] = None,
) -> Callable:
    """规则注册装饰器

    Args:
        rule_id: 规则唯一编号（如 'R001'）
        name: 规则名称（中文）
        description: 规则描述（含引用的规范编号）
        severity: 严重等级 'critical' / 'medium' / 'minor'
        category: 规则类别
            field_constraint / value_range / format
            / completeness / compliance / consistency
        applicable_fields: 适用字段列表

    Returns:
        装饰器函数

    示例：
        @register_check_rule(
            rule_id='R001',
            name='最短持有期限正整数检查',
            description='最短持有期限字段必须为正整数（规范22 v3.2）',
            severity='medium',
            category='field_constraint',
            applicable_fields=['最短持有期限']
        )
        def check_min_holding_period(df, context):
            ...
    """
    def decorator(func: Callable) -> Callable:
        if rule_id in RULE_REGISTRY:
            raise ValueError(f'规则ID重复: {rule_id} '
                             f'(已注册: {RULE_REGISTRY[rule_id]["name"]})')
        RULE_REGISTRY[rule_id] = {
            'rule_id': rule_id,
            'name': name,
            'description': description,
            'severity': severity,
            'category': category,
            'applicable_fields': applicable_fields or [],
            'func': func,
        }
        return func
    return decorator


# ============================================================
# 规则查询与过滤
# ============================================================

def get_rule(rule_id: str) -> Optional[Dict[str, Any]]:
    """获取单个规则元数据"""
    return RULE_REGISTRY.get(rule_id)


def list_rules() -> List[Dict[str, Any]]:
    """列出所有规则元数据（按 rule_id 排序）"""
    return [RULE_REGISTRY[k] for k in sorted(RULE_REGISTRY.keys())]


def filter_rules(
    enabled_rules: Optional[List[str]] = None,
    disabled_rules: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """按启用/禁用列表过滤规则

    Args:
        enabled_rules: 启用规则ID白名单（None=全部启用）
        disabled_rules: 禁用规则ID黑名单（None=不禁用）

    Returns:
        过滤后的规则元数据列表
    """
    result = []
    for rule_id in sorted(RULE_REGISTRY.keys()):
        if disabled_rules and rule_id in disabled_rules:
            continue
        if enabled_rules and rule_id not in enabled_rules:
            continue
        result.append(RULE_REGISTRY[rule_id])
    return result


# ============================================================
# 自动加载所有规则模块
# ============================================================

_LOADED = False

RULE_MODULE_NAMES = [
    'field_constraint_rules',
    'completeness_rules',
    'consistency_rules',
    'value_range_rules',
    'format_rules',
    'compliance_rules',
    'data_conflict_rules',  # R025-R026：数据冲突检查
    'yield_sufficiency_rule',  # v2.6.0 恢复启用：R018 收益率计算充足率（仅计算口径参与，披露/展示 7 日年化豁免）
    'additional_rules',  # P1-6 新增：R019-R022
    'business_logic_rules',  # R023-R024：投资性质/开放类型联动验证
    'maturity_consistency_rule',  # v4.10 新增：R028 兑付到期日与产品到期日一致性
    'raising_type_rule',  # v4.13 新增：R027 募集方式空值检查
    'issue_date_rules',  # v5.0 新增：R029 发行日期合理性检查（发行信息主题）
    'shelf_and_distributor_rules',  # v2.1.5 新增：R030-R065, R069-R075 货架与代销机构规则（2026-08-21 修正注释范围）
    'benchmark_rules',  # v1.3 新增：R076-R077 / R085 / R089-R090 业绩比较基准与打包价主题检查（类型与上下限空值约束 / 生效日期合理性 / 每产品唯一生效 / 中枢兜底 / 打包价计算一致性）
    'daily_evaluation_rules',  # v1.0 新增（2026-08-21）：R_DE_* 每日评价结果主题专项检查（击败比率值域/类型、列序）
    'non_standard_asset_rules',  # v1.0 新增（2026-08-24）：R_NON_* 非标资产投资管理主题专项检查
    'initial_share_rule',  # R079 新增：母产品维度代表性子产品初始份额检查（规范 47）
    'new_share_rule',  # 2026-09-14 新增：R092 新增份额成立日期一致性检查（子<母 属底层数据错误）
    'export_governance_rules',  # v1.2 新增（2026-09-10）：R080-R084 导出治理类检查（有效数据限制源侧检查 / 用户确认来源检查 / 统计日期与统计指标字段序检查 / 在架代销起止日期空值处理检查 / 在架证据来源统一门禁一致性检查）
    'temporal_consistency_rules',  # v1.0 新增（2026-09-17）：R096 数据日期早于产品实际成立日期检查 / R097 逐日宽表首日空值与序列连续性核查 / R098 逐日宽表存续右边界核查
    'floating_fee_rules',  # v1.0 新增（2026-09-23）：R102-R106 浮动费率主题专项检查（比例范围 / 费率上限合理性 / 浮动费用日期与到期日一致性 / 费率类型值域 / 序号组内连续性）
    'specified_product_rules',  # v1.0 新增（2026-09-24）：R107 指定产品匹配结果提醒（匹配失败/重复/募集失败 统一清单）
    'product_org_rules',  # v1.0 新增（2026-11-02）：R108 多机构合并字段对齐 / R109 机构ID与名称成对完整性
    'win_rate_rules',  # v2.0 新增（2026-11-10）：R110 值域与分母完备性 / R111 分子分母一致性 / R112 观测完备性(填充率) / R113 同口径跨对象一致性 / R114 列结构完整性
]


def load_all_rules(force: bool = False) -> None:
    """启动时自动加载所有规则模块，触发装饰器注册

    Args:
        force: 是否强制重新加载（默认仅加载一次）
    """
    global _LOADED
    if _LOADED and not force:
        return

    # 统一通过当前包路径加载，避免回退到顶层裸包名。
    for module_name in RULE_MODULE_NAMES:
        __import__(f'{__name__}.{module_name}')

    # R066-R068 编号说明（v5.0）
    # 这 3 个编号为预留，原规则已并入其他规则：
    # - R066（净值指标单位转换旧版本）→ 已并入 R070
    # - R067（净值指标列名规范化）→ 已并入 R070
    # - R068（净值指标排序旧版本）→ 已并入 R022
    # 保留这 3 个编号作为预留，避免未来新增规则占用

    _LOADED = True


# 模块导入时自动加载所有规则
load_all_rules()
