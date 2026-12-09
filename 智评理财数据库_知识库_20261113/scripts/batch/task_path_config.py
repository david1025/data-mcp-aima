#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
task_path_config - 智能体任务执行路径配置机制

版本: v1.0
创建日期: 2026-08-04

背景：
  智能体导出任务存在两种执行路径，历史任务中两种路径混用导致
  结果一致性与执行效率不可控。本模块提供标准路径定义、推荐逻辑
  与配置机制，在共享代码层统一收口。

两种执行路径定义：

  路径1（PATH_FULL_THEN_FILTER）：全量导出后筛选
    全量导出产品 → 按产品导出不同主题数据 → 数据拼接 → 按限制条件筛选保存
    - 适用：限制条件宽松/需数据复用/需迭代筛选/全市场导出
    - 优势：数据完整，可多次筛选无需重新查询
    - 劣势：内存/IO 开销大，严格筛选时效率低

  路径2（PATH_LIMIT_THEN_EXPORT）：先限制后导出（标准推荐路径）
    先限制产品范围 → 按限制后产品导出不同主题数据 → 数据拼接成结果
    - 适用：限制条件严格（指定机构/风险等级）/大数据量/一次性使用
    - 优势：效率高，内存占用低，查询即结果
    - 劣势：条件变更需重新查询

标准路径（底层逻辑文档规定）：
  - 默认采用路径2（先限制后导出），保证效率
  - 仅在明确需要数据复用或全市场导出时采用路径1
  - 多主题任务必须采用路径2（先确定产品范围再分主题导出）

依据：AI导出任务执行流程指南 §8（存续模式）、多业务主题任务拼接底层逻辑
"""

__version__ = '1.0.0'

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set


# ============================================================
# 路径类型定义
# ============================================================

class PathType(str, Enum):
    """任务执行路径类型"""

    PATH_1_FULL_THEN_FILTER = 'path_1_full_then_filter'
    """路径1：全量导出 → 主题导出 → 拼接 → 筛选保存"""

    PATH_2_LIMIT_THEN_EXPORT = 'path_2_limit_then_export'
    """路径2（标准）：限制产品范围 → 主题导出 → 拼接成结果"""

    @property
    def label(self) -> str:
        labels = {
            PathType.PATH_1_FULL_THEN_FILTER: '路径1（全量导出后筛选）',
            PathType.PATH_2_LIMIT_THEN_EXPORT: '路径2（先限制后导出）',
        }
        return labels.get(self, str(self))


# ============================================================
# 路径配置数据结构
# ============================================================

@dataclass
class TaskPathConfig:
    """任务执行路径配置

    封装路径选择、筛选条件、适用性判断等配置信息，
    供 task_router / batch_runner / merge_engine 共享消费。
    """

    path_type: PathType = PathType.PATH_2_LIMIT_THEN_EXPORT
    """采用的执行路径（默认路径2：先限制后导出）"""

    # ---- 筛选条件（路径2在查询前应用，路径1在拼接后应用）----
    org_ids: Optional[List[str]] = None
    """机构ID列表（None=全市场）"""

    issuer_types: Optional[List[str]] = None
    """发行机构类型列表（None=不限）"""

    risk_levels: Optional[List[str]] = None
    """风险等级列表（None=不限）"""

    investment_types: Optional[List[str]] = None
    """投资性质列表（None=不限）"""

    target_date: Optional[str] = None
    """统计日期 YYYY-MM-DD（None=不限）"""

    survival_type: str = 'point'
    """存续类型 point/range/no_filter"""

    # ---- 多主题相关 ----
    is_multi_theme: bool = False
    """是否多主题任务（多主题必须用路径2）"""

    theme_names: List[str] = field(default_factory=list)
    """多主题名称列表"""

    # ---- 路径选择理由 ----
    selection_reason: str = ''
    """路径选择理由（由 recommend_path 自动填充）"""

    def has_filters(self) -> bool:
        """是否存在筛选条件（决定路径2是否比路径1更高效）"""
        return any([
            self.org_ids is not None,
            self.issuer_types is not None,
            self.risk_levels is not None,
            self.investment_types is not None,
        ])

    def to_dict(self) -> Dict[str, Any]:
        return {
            'path_type': self.path_type.value,
            'path_label': self.path_type.label,
            'has_filters': self.has_filters(),
            'org_ids_count': len(self.org_ids) if self.org_ids else 0,
            'issuer_types': self.issuer_types,
            'risk_levels': self.risk_levels,
            'investment_types': self.investment_types,
            'target_date': self.target_date,
            'survival_type': self.survival_type,
            'is_multi_theme': self.is_multi_theme,
            'theme_names': list(self.theme_names),
            'selection_reason': self.selection_reason,
        }


# ============================================================
# 路径推荐逻辑
# ============================================================

# 各业务主题的默认路径配置（主题名与业务数据导出总览/交叉索引注册表对齐）
# 仅在以下场景采用路径1：全市场导出（无机构筛选）+ 需数据复用
_THEME_DEFAULT_PATH: Dict[str, PathType] = {
    '存续规模': PathType.PATH_2_LIMIT_THEN_EXPORT,
    '净值数据': PathType.PATH_2_LIMIT_THEN_EXPORT,
    '净值指标计算': PathType.PATH_2_LIMIT_THEN_EXPORT,
    '到期表现': PathType.PATH_2_LIMIT_THEN_EXPORT,
    '成立情况': PathType.PATH_2_LIMIT_THEN_EXPORT,
    '发行信息': PathType.PATH_2_LIMIT_THEN_EXPORT,
    '固定费率信息': PathType.PATH_2_LIMIT_THEN_EXPORT,
    '基础产品信息': PathType.PATH_2_LIMIT_THEN_EXPORT,
    '申赎情况': PathType.PATH_2_LIMIT_THEN_EXPORT,
    '底层资产': PathType.PATH_2_LIMIT_THEN_EXPORT,
    '现金管理类': PathType.PATH_2_LIMIT_THEN_EXPORT,
    '货架数据': PathType.PATH_2_LIMIT_THEN_EXPORT,
    '投资范围': PathType.PATH_2_LIMIT_THEN_EXPORT,
    '每日评价结果': PathType.PATH_2_LIMIT_THEN_EXPORT,
}

# 强制路径2的场景（不允许路径1）
_FORCE_PATH_2_SCENARIOS: Set[str] = {
    'multi_theme',           # 多主题任务必须路径2
    'strict_filter',         # 严格筛选（指定机构+风险等级）必须路径2
    'large_dataset',         # 大数据量（>10万产品）必须路径2
}

# 允许路径1的场景
_ALLOW_PATH_1_SCENARIOS: Set[str] = {
    'full_market',           # 全市场导出（无筛选）
    'data_reuse',            # 需数据复用（用户明确要求）
    'iterative_filter',      # 迭代筛选（用户明确要求多次筛选）
}


def recommend_path(
    task_category: str = '',
    org_ids: Optional[List[str]] = None,
    issuer_types: Optional[List[str]] = None,
    risk_levels: Optional[List[str]] = None,
    investment_types: Optional[List[str]] = None,
    is_multi_theme: bool = False,
    theme_names: Optional[List[str]] = None,
    estimated_product_count: int = 0,
    user_preference: Optional[str] = None,
) -> TaskPathConfig:
    """根据任务参数推荐执行路径

    推荐规则（优先级从高到低）：
      1. 用户明确指定（user_preference='path_1'/'path_2'）→ 直接采用
      2. 多主题任务 → 强制路径2（先确定产品范围再分主题导出）
      3. 全市场导出（无机构筛选）→ 路径1（无筛选意义，路径2无优势）
      4. 严格筛选（机构+风险等级/投资性质）→ 路径2（效率优势显著）
      5. 大数据量（>10万产品）→ 路径2（内存安全）
      6. 默认 → 路径2（标准推荐路径）

    Args:
        task_category: 任务分类（存续规模/净值数据/...）
        org_ids: 机构ID列表
        issuer_types: 发行机构类型
        risk_levels: 风险等级
        investment_types: 投资性质
        is_multi_theme: 是否多主题
        theme_names: 主题名称列表
        estimated_product_count: 预估产品数
        user_preference: 用户偏好 'path_1'/'path_2'/None

    Returns:
        TaskPathConfig
    """
    config = TaskPathConfig(
        org_ids=org_ids,
        issuer_types=issuer_types,
        risk_levels=risk_levels,
        investment_types=investment_types,
        is_multi_theme=is_multi_theme,
        theme_names=list(theme_names) if theme_names else [],
    )

    reasons: List[str] = []

    # 1. 用户明确指定
    if user_preference == 'path_1':
        config.path_type = PathType.PATH_1_FULL_THEN_FILTER
        reasons.append('用户明确指定路径1')
        config.selection_reason = '；'.join(reasons)
        return config
    if user_preference == 'path_2':
        config.path_type = PathType.PATH_2_LIMIT_THEN_EXPORT
        reasons.append('用户明确指定路径2')
        config.selection_reason = '；'.join(reasons)
        return config

    # 2. 多主题任务 → 强制路径2
    if is_multi_theme:
        config.path_type = PathType.PATH_2_LIMIT_THEN_EXPORT
        reasons.append(
            f'多主题任务（{len(theme_names) if theme_names else 0} 个主题）'
            f'必须采用路径2（先确定产品范围再分主题导出）'
        )
        config.selection_reason = '；'.join(reasons)
        return config

    # 3. 全市场导出（无机构筛选）→ 路径1
    has_org_filter = org_ids is not None or issuer_types is not None
    has_other_filter = risk_levels is not None or investment_types is not None
    if not has_org_filter and not has_other_filter:
        config.path_type = PathType.PATH_1_FULL_THEN_FILTER
        reasons.append('全市场导出（无筛选条件），路径2无效率优势，采用路径1保留数据完整性')
        config.selection_reason = '；'.join(reasons)
        return config

    # 4. 严格筛选 → 路径2
    if has_org_filter and has_other_filter:
        config.path_type = PathType.PATH_2_LIMIT_THEN_EXPORT
        reasons.append('严格筛选（机构+风险等级/投资性质），路径2效率优势显著')
        config.selection_reason = '；'.join(reasons)
        return config

    # 5. 大数据量 → 路径2
    if estimated_product_count > 100000:
        config.path_type = PathType.PATH_2_LIMIT_THEN_EXPORT
        reasons.append(f'大数据量（预估 {estimated_product_count} 产品 > 10万），路径2内存安全')
        config.selection_reason = '；'.join(reasons)
        return config

    # 6. 机构筛选但无其他筛选 → 路径2（默认推荐）
    if has_org_filter:
        config.path_type = PathType.PATH_2_LIMIT_THEN_EXPORT
        reasons.append('机构筛选场景，路径2减少不必要数据传输')
        config.selection_reason = '；'.join(reasons)
        return config

    # 7. 默认 → 路径2
    config.path_type = PathType.PATH_2_LIMIT_THEN_EXPORT
    reasons.append('默认采用标准推荐路径2（先限制后导出）')
    config.selection_reason = '；'.join(reasons)
    return config


# ============================================================
# 路径执行策略
# ============================================================

@dataclass
class PathExecutionStrategy:
    """路径执行策略（供 batch_runner / task_router 消费）

    描述在选定路径下，各阶段的执行顺序与筛选条件应用时机。
    """

    path_type: PathType

    # 阶段顺序（路径1: query→merge→filter→save；路径2: filter→query→merge→save）
    stages: List[str] = field(default_factory=list)

    # 筛选条件应用阶段
    filter_stage: str = ''
    """筛选条件应用阶段：'pre_query'(路径2) / 'post_merge'(路径1)"""

    # 产品范围确定阶段
    product_scope_stage: str = ''
    """产品范围确定阶段：'pre_query'(路径2) / 'post_query'(路径1)"""

    def __post_init__(self):
        if self.path_type == PathType.PATH_1_FULL_THEN_FILTER:
            self.stages = [
                'query_all_products',      # 全量查询产品
                'export_themes',            # 按产品导出各主题数据
                'merge',                    # 数据拼接
                'apply_filters',            # 应用筛选条件
                'save',                     # 保存结果
            ]
            self.filter_stage = 'post_merge'
            self.product_scope_stage = 'post_query'
        else:
            self.stages = [
                'resolve_product_scope',    # 解析筛选条件 → 确定产品范围
                'export_themes',            # 按限制后产品导出各主题数据
                'merge',                    # 数据拼接成结果
                'save',                     # 保存结果
            ]
            self.filter_stage = 'pre_query'
            self.product_scope_stage = 'pre_query'

    def to_dict(self) -> Dict[str, Any]:
        return {
            'path_type': self.path_type.value,
            'path_label': self.path_type.label,
            'stages': list(self.stages),
            'filter_stage': self.filter_stage,
            'product_scope_stage': self.product_scope_stage,
        }


def get_execution_strategy(path_type: PathType) -> PathExecutionStrategy:
    """获取路径执行策略"""
    return PathExecutionStrategy(path_type=path_type)


# ============================================================
# 路径适用性分析
# ============================================================

def analyze_path_applicability(
    task_category: str,
    config: TaskPathConfig,
) -> Dict[str, Any]:
    """分析路径适用性（供底层逻辑文档引用）

    Args:
        task_category: 任务分类
        config: 路径配置

    Returns:
        适用性分析字典：
            - recommended_path: 推荐路径
            - applicable_themes: 适用主题列表
            - path_1_scenarios: 路径1适用场景
            - path_2_scenarios: 路径2适用场景
            - differential_settings: 差异化配置
    """
    # 各主题的路径适用性
    theme_applicability = {
        '存续规模': {
            'path_1': '全市场存续规模导出（无机构筛选）',
            'path_2': '指定机构/风险等级的存续规模导出',
        },
        '净值数据': {
            'path_1': '全市场净值导出（需历史区间复用）',
            'path_2': '指定机构净值导出（区间统计）',
        },
        '到期表现': {
            'path_1': '全市场到期表现（需多次筛选统计区间）',
            'path_2': '指定机构到期表现',
        },
        '现金管理类': {
            'path_1': '不适用（现金管理类通常有机构筛选）',
            'path_2': '城商/股份等理财公司现金管理类产品',
        },
    }

    return {
        'recommended_path': config.path_type.label,
        'selection_reason': config.selection_reason,
        'applicable_themes': theme_applicability.get(task_category, {
            'path_1': '全市场导出或需数据复用场景',
            'path_2': '有筛选条件的导出场景',
        }),
        'path_1_scenarios': [
            '全市场导出（无机构/风险等级/投资性质筛选）',
            '需数据复用（用户明确要求保留全量数据供多次筛选）',
            '迭代筛选（用户需多次调整筛选条件对比结果）',
        ],
        'path_2_scenarios': [
            '指定机构导出（1家或多家理财公司）',
            '指定风险等级/投资性质导出',
            '多主题任务（必须先确定产品范围）',
            '大数据量导出（>10万产品，内存安全考虑）',
            '一次性使用场景（不需数据复用）',
        ],
        'differential_settings': {
            '存续规模': '路径2在待查产品SQL中加入机构/风险等级过滤；路径1在拼接后按列筛选',
            '净值数据': '路径2在sub_id查询前限制产品范围；路径1查询全量后按产品筛选',
            '多主题': '路径2为唯一允许路径（先确定产品范围再分主题导出+合并）',
        },
        'standard_path': PathType.PATH_2_LIMIT_THEN_EXPORT.label,
        'standard_path_reason': (
            '路径2（先限制后导出）为标准推荐路径：'
            '在保证结果准确性的前提下最大化执行效率，'
            '减少不必要的数据传输与内存占用。'
            '路径1仅在全市场导出或需数据复用时采用。'
        ),
    }


# ============================================================
# 结果一致性与效率评估
# ============================================================

def evaluate_path_consistency() -> Dict[str, Any]:
    """评估两种路径的结果一致性与执行效率

    Returns:
        评估字典：
            - result_consistency: 结果一致性分析
            - efficiency_comparison: 效率对比
            - differential_points: 差异点
    """
    return {
        'result_consistency': {
            'conclusion': '两种路径在筛选条件正确应用时结果一致',
            'premises': [
                '路径1的筛选条件必须在拼接后正确应用（不能遗漏）',
                '路径2的产品范围解析必须完整（不能丢失机构/风险等级匹配的产品）',
                '两种路径的去重逻辑必须一致（按相同去重键）',
            ],
            'risk_points': [
                '路径1风险：筛选条件在拼接后应用时，若遗漏某个条件则结果偏大',
                '路径2风险：产品范围解析时若机构名→org_id映射不全则结果偏小',
                '共用风险：去重键不一致导致产品数量差异',
            ],
        },
        'efficiency_comparison': {
            'path_1': {
                'query_cost': '高（全量查询所有产品）',
                'memory_cost': '高（全量数据驻留内存）',
                'filter_cost': '低（内存中筛选）',
                'reuse_cost': '低（可多次筛选无需重新查询）',
                'suitable': '小数据量/全市场/需复用',
            },
            'path_2': {
                'query_cost': '低（仅查询匹配产品）',
                'memory_cost': '低（仅匹配数据驻留内存）',
                'filter_cost': '零（查询时已过滤）',
                'reuse_cost': '高（条件变更需重新查询）',
                'suitable': '大数据量/严格筛选/一次性使用',
            },
            'crossover_point': '约 1-5 万产品（低于此路径1可接受，高于此路径2显著更优）',
        },
        'differential_points': [
            '查询范围：路径1查全量，路径2查匹配子集',
            '筛选时机：路径1拼接后筛选，路径2查询前过滤',
            '内存峰值：路径1 > 路径2（全量 vs 子集）',
            '结果一致性：前提满足时一致（见 result_consistency）',
        ],
    }
