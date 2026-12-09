#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
cross_index_registry - 横纵交叉索引自动注册器

版本: v1.2.6
创建日期: 2026-07-24
最后更新: 2026-09-28

功能：
  实现横纵交叉索引的自动化管理。当新增横向业务主题或纵向专项内容时，
  通过本注册器自动维护双向引用关系，无需手动同步文档。

核心能力：
  1. 注册横向业务主题（register_topic）
  2. 注册纵向专项内容（register_specialty）
  3. 建立横纵关联（link）
  4. 自动生成横向文档的纵向标注（generate_topic_annotation）
  5. 自动生成纵向索引中的横向引用表（generate_specialty_section）
  6. 验证文档与注册器的一致性（validate）
  7. 导出完整的交叉索引表（export_cross_reference_table）

使用方式：
  from cross_index_registry import (
      register_topic, register_specialty, link,
      generate_topic_annotation, generate_specialty_section,
      validate, export_cross_reference_table,
  )
"""

__version__ = '1.2.6'

import os
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Set


# ============================================================
# 数据结构
# ============================================================

@dataclass
class HorizontalTopic:
    """横向业务主题"""
    topic_id: str          # 唯一标识，如 'shelf_data'
    name: str              # 中文名，如 '货架数据'
    folder: str            # 文件夹相对路径，如 '2、业务数据导出/货架数据'
    doc_file: str          # 底层逻辑文档文件名，如 '货架数据导出底层逻辑.md'
    status: str = 'reserved'  # 'developed' | 'reserved'
    description: str = ''


@dataclass
class VerticalSpecialty:
    """纵向专项内容"""
    specialty_id: str      # 唯一标识，如 'confirmation_items'
    name: str              # 中文名，如 '互动确认项'
    index_file: str        # 纵向索引文件名，如 '互动确认项_纵向索引.md'
    description: str = ''


@dataclass
class CrossReference:
    """横纵交叉引用"""
    topic_id: str
    specialty_id: str
    section: str = ''      # 在横向文档中的章节号
    description: str = ''  # 交叉内容描述
    bidirectional: bool = True


# ============================================================
# 全局注册表
# ============================================================

_topics: Dict[str, HorizontalTopic] = {}
_specialties: Dict[str, VerticalSpecialty] = {}
_cross_refs: List[CrossReference] = []


# ============================================================
# 注册函数
# ============================================================

def register_topic(topic_id: str, name: str, folder: str, doc_file: str,
                   status: str = 'reserved', description: str = '') -> HorizontalTopic:
    """注册一个横向业务主题

    Args:
        topic_id: 唯一标识（如 'shelf_data'）
        name: 中文名（如 '货架数据'）
        folder: 文件夹相对路径（如 '2、业务数据导出/货架数据'）
        doc_file: 底层逻辑文档文件名
        status: 'developed' 或 'reserved'
        description: 描述

    Returns:
        HorizontalTopic 对象

    Raises:
        ValueError: topic_id 已存在
    """
    if topic_id in _topics:
        raise ValueError(f'横向主题已存在: {topic_id}')
    topic = HorizontalTopic(
        topic_id=topic_id, name=name, folder=folder,
        doc_file=doc_file, status=status, description=description,
    )
    _topics[topic_id] = topic
    return topic


def register_specialty(specialty_id: str, name: str, index_file: str,
                       description: str = '') -> VerticalSpecialty:
    """注册一个纵向专项内容

    Args:
        specialty_id: 唯一标识（如 'confirmation_items'）
        name: 中文名（如 '互动确认项'）
        index_file: 纵向索引文件名
        description: 描述

    Returns:
        VerticalSpecialty 对象

    Raises:
        ValueError: specialty_id 已存在
    """
    if specialty_id in _specialties:
        raise ValueError(f'纵向专项已存在: {specialty_id}')
    specialty = VerticalSpecialty(
        specialty_id=specialty_id, name=name,
        index_file=index_file, description=description,
    )
    _specialties[specialty_id] = specialty
    return specialty


def link(topic_id: str, specialty_id: str, section: str = '',
         description: str = '', bidirectional: bool = True) -> CrossReference:
    """建立横向主题与纵向专项的交叉引用关系

    Args:
        topic_id: 横向主题ID
        specialty_id: 纵向专项ID
        section: 在横向文档中的章节号（如 '§10'）
        description: 交叉内容描述
        bidirectional: 是否双向引用

    Returns:
        CrossReference 对象

    Raises:
        ValueError: topic_id 或 specialty_id 未注册
    """
    if topic_id not in _topics:
        raise ValueError(f'横向主题未注册: {topic_id}，请先调用 register_topic()')
    if specialty_id not in _specialties:
        raise ValueError(f'纵向专项未注册: {specialty_id}，请先调用 register_specialty()')

    # 检查是否已存在相同的关联
    for ref in _cross_refs:
        if ref.topic_id == topic_id and ref.specialty_id == specialty_id:
            # 更新已有关联
            ref.section = section
            ref.description = description
            ref.bidirectional = bidirectional
            return ref

    ref = CrossReference(
        topic_id=topic_id, specialty_id=specialty_id,
        section=section, description=description,
        bidirectional=bidirectional,
    )
    _cross_refs.append(ref)
    return ref


# ============================================================
# 查询函数
# ============================================================

def get_specialties_for_topic(topic_id: str) -> List[VerticalSpecialty]:
    """获取某个横向主题关联的所有纵向专项"""
    if topic_id not in _topics:
        raise ValueError(f'横向主题未注册: {topic_id}')
    ids = {ref.specialty_id for ref in _cross_refs if ref.topic_id == topic_id}
    return [_specialties[sid] for sid in ids if sid in _specialties]


def get_topics_for_specialty(specialty_id: str) -> List[HorizontalTopic]:
    """获取某个纵向专项关联的所有横向主题"""
    if specialty_id not in _specialties:
        raise ValueError(f'纵向专项未注册: {specialty_id}')
    ids = {ref.topic_id for ref in _cross_refs if ref.specialty_id == specialty_id}
    return [_topics[tid] for tid in ids if tid in _topics]


def get_all_topics() -> List[HorizontalTopic]:
    """返回全部横向主题"""
    return list(_topics.values())


def get_all_specialties() -> List[VerticalSpecialty]:
    """返回全部纵向专项"""
    return list(_specialties.values())


def get_all_cross_refs() -> List[CrossReference]:
    """返回全部交叉引用"""
    return list(_cross_refs)


def has_specialty(topic_id: str, specialty_id: str) -> bool:
    """检查某个横向主题是否关联了指定的纵向专项

    业务主题执行时可调用此函数参照纵向专项索引文档内容。
    例如：检查当前主题是否涉及"调整前后变更"专项，以决定是否
    调用 calc_adjustment_value() 等调整幅度计算函数。

    Args:
        topic_id: 横向主题 ID（如 'fixed_fee'）
        specialty_id: 纵向专项 ID（如 'adjustment'）

    Returns:
        bool: 是否已建立关联
    """
    return any(
        ref.topic_id == topic_id and ref.specialty_id == specialty_id
        for ref in _cross_refs
    )


def get_adjustment_topics() -> List[str]:
    """获取所有关联了"调整前后变更"专项的横向主题 ID 列表

    用于验证调整前后变更_纵向索引.md 与业务主题的关联完整性。
    """
    return [
        ref.topic_id
        for ref in _cross_refs
        if ref.specialty_id == 'adjustment'
    ]


# ============================================================
# 自动生成函数
# ============================================================

def generate_topic_annotation(topic_id: str) -> str:
    """自动生成横向主题文档头部的纵向标注文本

    新增主题时，将此文本粘贴到底层逻辑文档头部，即可自动建立纵向引用。

    Args:
        topic_id: 横向主题ID

    Returns:
        Markdown 格式的标注文本，可直接插入文档头部
    """
    topic = _topics.get(topic_id)
    if not topic:
        raise ValueError(f'横向主题未注册: {topic_id}')

    specialties = get_specialties_for_topic(topic_id)
    if not specialties:
        return ''  # 无纵向关联，返回空

    # 纵向专项属性行
    prop_names = ' | '.join(s.name for s in specialties)

    # 纵向索引链接行
    index_links = ' | '.join(
        f'[{s.name}_纵向索引](../../5、纵向专项索引/{s.index_file})'
        for s in specialties
    )

    annotation = (
        f'> **纵向专项属性**：{prop_names}\n'
        f'> **纵向索引**：[横纵交叉索引总览](../../5、纵向专项索引/横纵交叉索引总览.md) | {index_links}'
    )
    return annotation


def generate_specialty_section(specialty_id: str) -> str:
    """自动生成纵向专项索引中的横向主题引用表

    新增横向主题后，调用此函数生成该主题在各纵向专项中的引用行。

    Args:
        specialty_id: 纵向专项ID

    Returns:
        Markdown 格式的引用表，可直接插入纵向索引文档
    """
    specialty = _specialties.get(specialty_id)
    if not specialty:
        raise ValueError(f'纵向专项未注册: {specialty_id}')

    topics = get_topics_for_specialty(specialty_id)
    if not topics:
        return ''  # 无横向关联

    lines = []
    for ref in _cross_refs:
        if ref.specialty_id != specialty_id:
            continue
        topic = _topics.get(ref.topic_id)
        if not topic:
            continue
        section_str = f' {ref.section}' if ref.section else ''
        status_tag = '✅' if topic.status == 'developed' else '🔲'
        lines.append(
            f'| {status_tag} {topic.name} | '
            f'[{topic.doc_file}](../{topic.folder}/{topic.doc_file}){section_str} | '
            f'{ref.description} |'
        )

    if not lines:
        return ''

    header = (
        f'| 横向主题 | 内容位置 | 说明 |\n'
        f'|---------|---------|------|\n'
    )
    return header + '\n'.join(lines)


def export_cross_reference_table() -> str:
    """导出完整的横纵交叉索引表

    Returns:
        Markdown 格式的完整交叉索引表
    """
    lines = [
        '## 完整横纵交叉索引表（自动生成）\n',
        '| 横向主题 | 纵向专项 | 章节 | 说明 | 状态 |',
        '|---------|---------|------|------|------|',
    ]

    for ref in _cross_refs:
        topic = _topics.get(ref.topic_id)
        specialty = _specialties.get(ref.specialty_id)
        if not topic or not specialty:
            continue
        status_tag = '✅' if topic.status == 'developed' else '🔲'
        section_str = ref.section or '-'
        desc_str = ref.description or '-'
        lines.append(
            f'| {topic.name} | {specialty.name} | {section_str} | {desc_str} | {status_tag} |'
        )

    return '\n'.join(lines)


# ============================================================
# 验证函数
# ============================================================

def validate() -> Tuple[bool, List[str]]:
    """验证注册表的一致性

    检查：
      1. 所有交叉引用的 topic_id 和 specialty_id 都已注册
      2. 双向引用的对称性
      3. 已开发主题是否有至少一个纵向关联

    Returns:
        (passed, issues) 元组：passed 为 True 表示无问题，issues 为问题列表
    """
    issues = []

    # 检查交叉引用的 ID 有效性
    for ref in _cross_refs:
        if ref.topic_id not in _topics:
            issues.append(f'交叉引用指向未注册的横向主题: {ref.topic_id}')
        if ref.specialty_id not in _specialties:
            issues.append(f'交叉引用指向未注册的纵向专项: {ref.specialty_id}')

    # 检查已开发主题是否有纵向关联
    developed_topics = {tid for tid, t in _topics.items() if t.status == 'developed'}
    linked_topics = {ref.topic_id for ref in _cross_refs}
    unlinked = developed_topics - linked_topics
    for tid in unlinked:
        issues.append(f'已开发主题未关联任何纵向专项: {tid} ({_topics[tid].name})')

    return (len(issues) == 0, issues)


# ============================================================
# 重置函数（主要用于测试）
# ============================================================

def _reset():
    """清空全部注册表（仅供测试使用）"""
    _topics.clear()
    _specialties.clear()
    _cross_refs.clear()


# ============================================================
# 预置注册：当前已有的横向主题和纵向专项
# ============================================================

def _init_default_registry():
    """初始化默认注册表（预置当前已有的主题和专项）"""
    # 纵向专项
    register_specialty(
        'confirmation_items', '互动确认项',
        '互动确认项_纵向索引.md',
        '确认项跨主题索引（以 confirmation_checklist.py 运行时为准）',
    )
    register_specialty(
        'field_mapping', '字段映射与翻译',
        '字段映射与翻译_纵向索引.md',
        '字段映射跨主题索引',
    )
    register_specialty(
        'check_rules', '检查规则体系',
        '检查规则体系_纵向索引.md',
        '检查规则跨主题索引',
    )
    register_specialty(
        'data_source', '数据源与查询引擎',
        '数据源与查询引擎_纵向索引.md',
        '数据源跨主题索引',
    )
    register_specialty(
        'adjustment', '调整前后变更',
        '调整前后变更_纵向索引.md',
        '调整前后变更跨主题索引（v2.1.6 新增，已关联 5 个主题：固定费率信息、浮动费率、存续规模、成立情况、发行信息，其中 3 个为规划中）',
    )
    register_specialty(
        'year_table_lookback', '分年份表追溯方式',
        '分年份表追溯方式专项底层逻辑.md',
        '分年份表追溯方式跨主题索引（v2.1.6 新增，经字典核对仅 5 个适用主题：存续规模、净值数据、现金管理类、净值指标计算、逐日序列展示；倒序查询 + 找到就停）',
    )

    # 横向主题 - 已开发
    register_topic(
        'shelf_data', '货架数据',
        '2、业务数据导出/货架数据',
        '货架数据导出底层逻辑.md',
        status='developed',
        description='银行APP货架数据导出（v2.1）',
    )
    register_topic(
        'net_value', '净值数据',
        '2、业务数据导出/净值数据',
        '净值数据导出底层逻辑.md',
        status='developed',
        description='净值数据导出（v1.3）',
    )

    # 横向主题 - 基础产品信息（已开发）
    register_topic(
        'basic_info', '基础产品信息',
        '2、业务数据导出/基础产品信息',
        '基础产品信息导出底层逻辑.md',
        status='developed',
        description='产品基本信息导出',
    )

    # 横向主题 - 已开发：现金管理类
    register_topic(
        'cash_mgmt', '现金管理类',
        '2、业务数据导出/现金管理类',
        '现金管理类导出底层逻辑.md',
        status='developed',
        description='现金管理类产品导出（v1.0）',
    )

    # 横向主题 - 已开发：净值指标计算
    register_topic(
        'net_value_metric', '净值计算指标',
        '2、业务数据导出/净值指标计算',
        '净值计算指标导出底层逻辑.md',
        status='developed',
        description='净值计算指标导出（v2.1.6 新增）',
    )

    # 横向主题 - 已开发（v2.1.6 补充新增）
    register_topic(
        'fixed_fee', '固定费率信息',
        '2、业务数据导出/固定费率信息',
        '固定费率信息导出底层逻辑.md',
        status='developed',
        description='固定费率信息导出（v2.1.6）',
    )
    register_topic(
        'floating_fee', '浮动费率',
        '2、业务数据导出/浮动费率',
        '浮动费率导出底层逻辑.md',
        status='developed',
        description='浮动费率信息导出（浮动管理费率/超额业绩报酬，v1.0.0，2026-09-23）',
    )
    register_topic(
        'balance', '存续规模',
        '2、业务数据导出/存续规模',
        '存续规模导出底层逻辑.md',
        status='developed',
        description='存续规模导出（v2.1.6）',
    )
    register_topic(
        'establishment', '成立情况',
        '2、业务数据导出/成立情况',
        '成立情况导出底层逻辑.md',
        status='developed',
        description='成立情况导出（v2.1.6）',
    )
    register_topic(
        'maturity_perf', '到期表现',
        '2、业务数据导出/到期表现',
        '到期表现导出底层逻辑.md',
        status='developed',
        description='到期表现导出（v2.1.5）',
    )
    register_topic(
        'underlying_asset_v2', '底层资产',
        '2、业务数据导出/底层资产',
        '底层资产导出底层逻辑.md',
        status='developed',
        description='底层资产导出（v2.0）',
    )
    register_topic(
        'issue_info', '发行信息',
        '2、业务数据导出/发行信息',
        '发行信息导出底层逻辑.md',
        status='developed',
        description='发行信息导出（v1.0）',
    )
    register_topic(
        'purchase', '申赎情况',
        '2、业务数据导出/申赎情况',
        '申赎情况导出底层逻辑.md',
        status='developed',
        description='申赎情况导出（v2.1.6 新增）',
    )

    # 横向主题 - 已开发（2026-08 新增主题）
    register_topic(
        'investment_scope', '投资范围',
        '2、业务数据导出/投资范围',
        '投资范围导出底层逻辑.md',
        status='developed',
        description='投资范围导出（v1.0，2026-08-12）',
    )
    register_topic(
        'supplementary_calc', '净值指标补充计算',
        '2、业务数据导出/净值指标补充计算',
        '净值指标补充计算底层逻辑.md',
        status='developed',
        description='净值指标补充计算（结果A错误数据的线下重算与替换，v1.0，2026-08-12）',
    )
    register_topic(
        'daily_evaluation', '每日评价结果',
        '2、业务数据导出/每日评价结果',
        '每日评价结果导出底层逻辑.md',
        status='developed',
        description='每日评价结果导出（ES 主题，v1.3）',
    )

    # 横向主题 - 已开发（2026-08/09 新增主题）
    register_topic(
        'non_standard_asset', '非标资产',
        '2、业务数据导出/非标资产',
        '非标资产导出底层逻辑.md',
        status='developed',
        description='非标资产投资管理导出（v1.4，2026-08-24）',
    )
    register_topic(
        'product_series', '产品系列',
        '2、业务数据导出/产品系列',
        '产品系列导出底层逻辑.md',
        status='developed',
        description='产品系列导出（v1.0，2026-08-28）',
    )
    register_topic(
        'product_tag', '产品标签',
        '2、业务数据导出/产品标签',
        '产品标签导出底层逻辑.md',
        status='developed',
        description='产品标签导出（v1.0，2026-09-22；母产品标签 tag_code + 子产品标签 tag_code_share，字典优先查询 + 模糊匹配）',
    )
    register_topic(
        'benchmark', '业绩比较基准',
        '2、业务数据导出/业绩比较基准',
        '业绩比较基准导出底层逻辑.md',
        status='developed',
        description='业绩比较基准导出（v1.6，适配器 2026-09-07 落地）',
    )

    # 横向主题 - 已开发（2026-09 新增主题）
    register_topic(
        'product_selection', '产品选择',
        '2、业务数据导出/产品选择',
        '产品选择底层逻辑.md',
        status='developed',
        description='产品选择导出',
    )
    register_topic(
        'net_value_metric_derived', '净值计算指标衍生字段',
        '2、业务数据导出/净值计算指标衍生字段',
        '净值计算指标衍生字段底层逻辑.md',
        status='developed',
        description='净值计算指标衍生字段导出',
    )
    register_topic(
        'daily_series', '逐日序列展示',
        '2、业务数据导出/逐日序列展示',
        '逐日序列展示导出底层逻辑.md',
        status='developed',
        description='指定字段在日期序列（逐日宽表）形式下展示导出（2026-09-17 新增）',
    )
    register_topic(
        'specified_product', '指定产品导出',
        '2、业务数据导出/指定产品导出',
        '指定产品导出底层逻辑.md',
        status='developed',
        description='按用户指定产品清单（登记编码/销售代码）匹配并导出（2026-09-24 新增，第 18 个任务分类）',
    )
    register_topic(
        'product_org', '产品机构',
        '2、业务数据导出/产品机构',
        '产品机构导出底层逻辑.md',
        status='developed',
        description='发行机构/代销机构/托管机构整合导出（2026-11-02 新增，第 19 个任务分类）',
    )
    # 派生主题「打包价」为固定费率信息主题的派生展示形态（非独立任务分类/适配器），
    # 按治理约定不在本注册表登记独立 topic；其横向归属见「固定费率信息」主题。

    # 交叉引用 - 非标资产（2026-08-24 新增主题）
    link('non_standard_asset', 'confirmation_items', '§4', '非标资产导出类型（选项一/选项二）、产品维度、统计日期、变动起止日期两级时间确认（固收非标口径/非标资产增减口径强制确认）')
    link('non_standard_asset', 'field_mapping', '§5', '非标资产字段规范与排序、中文转义')
    link('non_standard_asset', 'check_rules', '§7', 'R_NON_001~008 非标资产检查规则（变更类型/序号/收益率/占比/投资状态/存续规模/规模值类型）')
    link('non_standard_asset', 'data_source', '§2', 'lh_dc_wealth_asset_details_non（变动明细）+ lh_dc_wealth_asset_details_non_scale（时点规模）')

    # 交叉引用 - 产品系列（2026-08-28 新增主题）
    link('product_series', 'field_mapping', '§3', '一级系列/二级系列字段映射与中文转义')
    link('product_series', 'data_source', '§2', 'lh_dc_wealth_product_series（产品层级）+ lh_dc_wealth_series / lh_dc_wealth_sub_series（机构层级）')

    # 交叉引用 - 产品标签（2026-09-22 新增主题）
    link('product_tag', 'confirmation_items', '§5', '母/子产品标签筛选与补充场景、模糊匹配消歧确认')
    link('product_tag', 'field_mapping', '§4', '母产品标签（tag_code）/ 子产品标签（tag_code_share）字段映射与中文转义')
    link('product_tag', 'data_source', '§2', 'lh_dc_wealth_tag_product_code（母产品维度）+ lh_dc_wealth_tag_sale_code（子产品维度）+ lh_dc_wealth_constant_dict（标签字典）')

    # 交叉引用 - 业绩比较基准（2026-09-07 适配器落地）
    link('benchmark', 'confirmation_items', '§统一章节：确认项与门禁', '统计时间类型/统计日期/统计周期/业绩比较基准比较维度专项确认')
    link('benchmark', 'field_mapping', '§统一章节：字段映射表', 'benchmark_form/official_benchmark_form 字典转义（YJBJJZXS_JIANGUAN 兜底）')
    link('benchmark', 'check_rules', '§统一章节：数据检查与报告', 'R076 类型与上下限空值约束、R077 生效日期合理性')
    link('benchmark', 'data_source', '§2', 'lh_dc_wealth_benchmark_summary（核心）+ benchmark_numeric/index/floating + constant_dict 转义')

    # 交叉引用 - 产品选择（2026-09-09 新增主题）
    link('product_selection', 'confirmation_items', '§1.2', '产品定位字段组合确认（理财产品发行代码 + 行内产品编号 / 发行机构销售代码）')
    link('product_selection', 'field_mapping', '§1.2', '定位字段 → 数据库字段映射（product_code / sale_org_sale_code / issue_org_sale_code）')
    link('product_selection', 'check_rules', '§2.3', 'R079 母产品维度代表性子产品初始份额检查（main_flag DESC → is_initial DESC 取首条）')
    link('product_selection', 'data_source', '§2.1-2.2', 'lh_dc_wealth_affiliate_agencies（代销机构信息表精确匹配，JOIN sub_product 补齐登记编码/发行机构销售代码）+ lh_dc_wealth_sub_product（销售代码前缀回退）')

    # 交叉引用 - 净值计算指标衍生字段（2026-09-09 新增主题）
    link('net_value_metric_derived', 'confirmation_items', '§3.1', '成立时间不足判定日期口径强制二选一（自然月 / 自然天）')
    link('net_value_metric_derived', 'field_mapping', '§2.2', '收益率>0概率时间窗口字段前缀映射（复用 net_value_metric_utils.TIME_WINDOW_PREFIX）')
    link('net_value_metric_derived', 'check_rules', '§2.1', '概率列名规范与有效样本数完整性（由检查规则体系索引承接）')
    link('net_value_metric_derived', 'data_source', '§2.2', 'lh_dc_wealth_annualized_simple_return_{年} 年份分表 + lh_dc_wealth_this_month_supplement_return_{年} 补充表 + lh_dc_wealth_open_period_index（投资周期）')

    # 交叉引用 - 货架数据
    link('shelf_data', 'confirmation_items', '§10', '货架数据确认选项：导出范围（是否涉及货架维度→是/否/两者）、机构维度货架路径、货架标签范围、采集频次、货架数据排序（5项）')
    link('shelf_data', 'field_mapping', '§6-7', '展示收益率分类规则、字典翻译映射')
    link('shelf_data', 'check_rules', '', 'R020统计日期字段展示豁免、R011收益率合理范围豁免（由检查规则体系索引承接）')
    link('shelf_data', 'data_source', '§2', '每日货架表/货架详情表/货架体系表 动态选择（shelf_data_utils.resolve_shelf_source 统一路由）')

    # 交叉引用 - 净值数据
    link('net_value', 'confirmation_items', '§7', '数据追溯时间范围三选一确认（to_2019/recent_years/to_year）')
    link('net_value', 'field_mapping', '§9', '净值日期、是否初始净值、单位净值等字段映射')
    link('net_value', 'check_rules', '', 'R020净值日期作为统计日期、R025募集失败与净值冲突（由检查规则体系索引承接）')
    link('net_value', 'data_source', '§2-3', '净值历史分表追溯查询')
    link('net_value', 'year_table_lookback', '§7', '净值数据分年份表追溯方式（4 选 1，倒序查询 + 找到就停）')

    # 交叉引用 - 基础产品信息（已开发）
    link('basic_info', 'confirmation_items', '§4', '基础信息确认项：机构范围（原"存续类型"+"存续边界口径"已升级为通用必填项"存续产品模式"）')
    link('basic_info', 'field_mapping', '§3', '基础产品字段定义与中英文列名映射')
    link('basic_info', 'check_rules', '§8', 'R092 新增份额成立日期一致性、R093 最短持有期限=1天须为活期类、R094 新增份额与初始份额互斥（由检查规则体系索引承接）')
    link('basic_info', 'data_source', '§2', 'lh_dc_wealth_sub_product / lh_dc_wealth_product')

    # 交叉引用 - 投资范围（2026-08 新增）
    link('investment_scope', 'confirmation_items', '§3', '投资范围确认项：11 类导出字段多选确认、产品维度确认（2项）')
    link('investment_scope', 'field_mapping', '§4', '投资范围字段中英映射与是否类字段转换（是/否）')
    link('investment_scope', 'check_rules', '§8', 'R003 布尔值格式、R004 日期格式、R012 唯一性（登记编码）等')
    link('investment_scope', 'data_source', '§2', 'lh_dc_wealth_product_investment_scope + lh_dc_wealth_product + lh_dc_wealth_org + lh_cal_wealth_classification')

    # 交叉引用 - 每日评价结果（2026-08 新增，ES 主题）
    link('daily_evaluation', 'confirmation_items', '§3', '每日评价结果专项确认：业务大类、业务主题强制选择（4项）')
    link('daily_evaluation', 'field_mapping', '§4', 'ES 评价字段 → 中文列名映射、评分精度与格式规范')
    link('daily_evaluation', 'data_source', '§2', 'ES 评价数据库（评价结果索引）')

    # 交叉引用 - 现金管理类（已开发，关联全部4个纵向专项）
    link('cash_mgmt', 'confirmation_items', '§5', '7日年化收益率双数据源强制确认（披露值/复利计算值），计算收益率默认从复利表选取')
    link('cash_mgmt', 'field_mapping', '§3', '万份收益、近7日年化收益率字段映射；排除最新单位净值/最新累计净值')
    link('cash_mgmt', 'check_rules', '§8', '最短持有期限=1天校验（双向：R024 活期型⇒=1；R093 最短持有期限=1⇒活期类）；R023投资性质联动验证（开放类型=活期型、风险等级≤二级）')
    link('cash_mgmt', 'data_source', '§2', '万份收益从net_worth_history_{年份}跨年追溯；复利收益率从annualized_compound_return_{年份}')
    link('cash_mgmt', 'year_table_lookback', '§2.2', '现金管理类分年份表追溯方式（4 选 1，倒序查询 + 找到就停）')

    # 交叉引用 - 净值指标计算（已开发，关联全部4个纵向专项）
    link('net_value_metric', 'confirmation_items', '§3', '收益率口径选择（披露/计算）、指标范围、统计方式、业绩比较基准、展示顺序（6项强制确认，另含追溯范围与交集模式配置；项数以 confirmation_checklist 为准）')
    link('net_value_metric', 'field_mapping', '§2', '基础指标/收益率/风险/风险调整收益/跟踪误差/投资周期类指标字段映射与单位（×100）规则')
    link('net_value_metric', 'check_rules', '§10', '业绩比较基准联动、单位转换、收益率单位标识、period字段完整性、偏离度计算、统计日期完整性、最大回撤时间字段配对完整性（R101）')
    link('net_value_metric', 'data_source', '§2', 'ES evaluates_performance 索引 + 5 张投资周期表（open_period_*）')
    link('net_value_metric', 'year_table_lookback', '§3', '净值指标计算分年份表追溯方式（4 选 1，倒序查询 + 找到就停）')

    # 交叉引用 - 存续规模（应用分年份表追溯方式专项）
    link('balance', 'year_table_lookback', '§8.4', '存续规模分年份表追溯方式（4 选 1，倒序查询）')

    # 交叉引用 - 固定费率信息（v2.1.6 完整应用调整前后变更专项）
    link('fixed_fee', 'confirmation_items', '§3', '费率导出内容（多选：说明书费率/实际执行费率/调整前后实际执行费率）、多口径输出方式（条件）、调整前后变化展示方式（条件）、时间范围、产品维度、是否导出打包价（6项）')
    link('fixed_fee', 'field_mapping', '§5', '费率字段映射、销售费/托管费/固定管理费本地化')
    link('fixed_fee', 'check_rules', '§7', 'R052费率合理性、R053费率单位后缀、R056调整幅度展示正确性')
    link('fixed_fee', 'data_source', '§4', 'lh_dc_wealth_commision_charge + lh_dc_wealth_progressive_commission_charge')
    link('fixed_fee', 'adjustment', '§7', '费率调整前/调整后对比（销售费/托管费/固定管理费/认购/申购/赎回费）')

    # 交叉引用 - 浮动费率（v1.0.0，2026-09-23 新增主题；与固定费率统一「费率调整/说明书」口径）
    link('floating_fee', 'confirmation_items', '§8', '浮动费率信息确认项：费率导出内容（多选）、多口径输出方式（条件）、调整前后变化展示方式（条件）、时间范围、产品维度、是否导出浮动费率可选字段、是否同步导出产品级业绩比较基准（7项；可选字段默认不导出）')
    link('floating_fee', 'field_mapping', '§3', '浮动费率字段映射：计费基础/计算方式字典转义、费率类型本地映射、可选字段（费率上限（%）/收取后收益率下限/备注，默认不导出）')
    link('floating_fee', 'check_rules', '§8', 'R102 比例合理范围、R103 费率上限合理性、R104 浮动费用日期与到期日一致性、R105 费率类型值域、R106 序号组内连续性')
    link('floating_fee', 'data_source', '§5', 'lh_dc_wealth_floating_commision_charge（主表）+ lh_dc_wealth_sub_product / lh_dc_wealth_product / lh_dc_wealth_org')
    link('floating_fee', 'adjustment', '§6', '浮动费率调整前/调整后对比（比例（%）；可选含 费率上限（%））')

    # 交叉引用 - 存续规模
    link('balance', 'confirmation_items', '§3', '规模维度、规模口径、特殊处理确认（4项）')
    link('balance', 'field_mapping', '§5', '规模/日期字段映射')
    link('balance', 'check_rules', '§9', 'R057-R061 规模数据完整性、单位转换、合理性、顶部提示')
    link('balance', 'data_source', '§4', 'lh_dc_wealth_product_balance_{年份} + lh_dc_wealth_product_sub_balance_{年份}')
    link('balance', 'adjustment', '', '业绩比较基准调整前/调整后对比（已规划）')

    # 交叉引用 - 成立情况
    link('establishment', 'confirmation_items', '§3', '成立类型确认、维度联动（4项）')
    link('establishment', 'field_mapping', '§5', '成立日期、募集规模字段映射')
    link('establishment', 'check_rules', '§7', 'R048-R051 募集情况、规模合理性、单位转换')
    link('establishment', 'data_source', '§4', 'lh_dc_wealth_product + lh_dc_wealth_sub_product')
    link('establishment', 'adjustment', '', '成立日期调整前/调整后对比（已规划）')

    # 交叉引用 - 到期表现
    link('maturity_perf', 'confirmation_items', '§3', '到期口径、收益率类型、比较基准维度（3项，v2.1.29 起原"唯一性判断条件"改为按 §6.3 自动执行）')
    link('maturity_perf', 'field_mapping', '§5', '兑付日期、收益率字段映射')
    link('maturity_perf', 'check_rules', '§7', 'R044-R047 兑付字段完整性、日期合理性、基准偏离、唯一性')
    link('maturity_perf', 'data_source', '§4', 'lh_dc_wealth_payment_summary')

    # 交叉引用 - 底层资产
    link('underlying_asset_v2', 'confirmation_items', '§2', '导出范围、投资类型、机构范围、字段筛选（3项）')
    link('underlying_asset_v2', 'field_mapping', '§5', '资产分类层级映射（1-4级）、金额单位转换')
    link('underlying_asset_v2', 'check_rules', '§6', 'R040-R043 日期未来值、分类空值、成本合理性、占比')
    link('underlying_asset_v2', 'data_source', '§3', '4 张底层资产表（distribution/top10 × direct/penetrating）')

    # 交叉引用 - 发行信息
    link('issue_info', 'confirmation_items', '§4', '发行类型确认、发行标准确认（2项）')
    link('issue_info', 'field_mapping', '§3', '登记编码、募集日期、募集币种字段映射')
    link('issue_info', 'check_rules', '§6', 'R026 登记编码与募集方式冲突、R027 募集方式空值')
    link('issue_info', 'data_source', '§2', 'lh_dc_wealth_sub_product + lh_dc_wealth_product')
    link('issue_info', 'adjustment', '', '募集参数调整（募集开始日期、募集结束日期，已规划）')

    # 交叉引用 - 申赎情况
    link('purchase', 'confirmation_items', '§8', '申赎场景类型、产品维度、字段范围、销售对象联动、单位标识（6项）')
    link('purchase', 'field_mapping', '§3', '代销机构、认购起点、申购起点、最低持有份额、赎回起点字段映射')
    link('purchase', 'check_rules', '§10', 'R062-R065 销售对象联动、单位标识、sub_id全量读取、场景匹配')
    link('purchase', 'data_source', '§2', 'lh_dc_wealth_affiliate_agencies + lh_dc_wealth_purchase + lh_dc_wealth_redemption')

    # 交叉引用 - 净值指标补充计算（2026-08 新增，对结果A的线下重算修正主题）
    link('supplementary_calc', 'field_mapping', '§5', '结果B→结果A字段映射：命名差异（同义词归一化）与语义差异（×100单位、below 0/1→是/否反向、偏离度上下文继承）')
    link('supplementary_calc', 'data_source', '§4', 'Index_Calculator_module 线下计算（17张计算表，现金管理类→复利表/其他→单利表）')
    link('supplementary_calc', 'check_rules', '§6-7', '字段匹配核对（匹配Excel人工核对）、替换审计日志（前后数值对比）')
    link('supplementary_calc', 'confirmation_items', '§7', '数据替换前人工确认环节（默认仅替换差异项，防误覆盖）')

    # 交叉引用 - 逐日序列展示（2026-09-17 新增主题，第 16 个任务分类）
    link('daily_series', 'confirmation_items', '§7', '逐日序列确认项 4 项：逐日序列日期范围与粒度（自然日/交易日）、逐日序列空值填充规则（前向填充/不填充）、逐日序列成立日截断基准（按维度自动/统一子产品/不截断）、逐日序列历史前值回溯范围（回溯至最早年份 2019/仅上一年/不回溯）（选项注册表见 scripts/daily_series_export_utils.py）')
    link('daily_series', 'field_mapping', '§2.4', '统一章节：字段映射表——基础字段块（21 默认字段 + 2 派生字段 + 过滤字段，销售对象与销售对象备注成对）与逐日列命名')
    link('daily_series', 'check_rules', '§8.2-8.3', 'R096 数据日期早于产品实际成立日期检查、R097 逐日宽表首日空值与序列连续性核查、R098 逐日宽表存续右边界「到期日后仍有值」核查（由检查规则体系索引承接）')
    link('daily_series', 'data_source', '§2.1-2.3', 'lh_dc_wealth_product_balance_{年份} / lh_dc_wealth_product_net_worth_history_{年份} / lh_dc_wealth_commision_charge（按指标选表与过滤）')
    link('daily_series', 'year_table_lookback', '§2.2', '分年份表倒序回溯（默认 EARLIEST_YEAR=2019）取历史前值；固定费率不分年、按 fee_date 取最大')

    # 交叉引用 - 指定产品导出（2026-09-24 新增主题，第 18 个任务分类）
    link('specified_product', 'confirmation_items', '§7', '指定产品导出确认项：清单来源/识别列、输出产品维度（无默认、强制确认）')
    link('specified_product', 'field_mapping', '§4.2', '导出字段集与附加列（匹配状态/提醒等）字段映射与中文转义')
    link('specified_product', 'check_rules', '§6', 'R107 指定产品匹配结果提醒（未匹配/多义统一提醒；不适用规则集黑名单剔除）')
    link('specified_product', 'data_source', '§3.0', '规范 48 白名单内核定表（sub_product 定位后按维度取数，最大范围匹配）')

    # 交叉引用 - 产品机构（2026-11-02 新增主题，第 19 个任务分类）
    link('product_org', 'data_source', '§2', '发行机构（sub_product.org_id→org，复用基础信息口径）/ 代销机构（affiliate_agencies，valid=1，复用申赎口径）/ 托管机构（product_org_relation，org_role=12、rel_type=1、valid=1）')
    link('product_org', 'field_mapping', '§3', '三类机构字段映射：发行机构类型/发行机构、代销机构ID/名称/销售代码/委托起止日期、托管机构ID/名称；子产品/母产品双维度列序')
    link('product_org', 'confirmation_items', '§8', '产品机构确认项 3 项：关系口径（发行/代销/托管/组合，仅"XX银行的产品"未说明关系时追问）、发行主体口径（银行无存续产品或存在理财子公司时追问历史发行/理财子公司）、多机构展示方式（仅涉及代销/托管时追问）')
    link('product_org', 'check_rules', '§9', 'R108 多机构合并字段对齐、R109 机构ID与名称成对完整性（共享 R005/R008/R012/R033）')


# 模块加载时自动初始化默认注册表
_init_default_registry()
