#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
field_value_maps - 字段值转换映射表（集中管理）

版本: v1.1.0
创建日期: 2026-07-18

功能：
  集中管理所有需要本地值转换的字段映射表。
  作为 lh_dc_wealth_constant_dict 字典表的补充，用于处理：
    1. 字典表中未注册的字段（如 source_type）
    2. 需要硬编码的枚举值转换

设计原则：
  - 优先使用 lh_dc_wealth_constant_dict 字典表（通过 apply_dict_labels_batch）
  - 字典表中缺失的字段，在此文件中集中维护
  - 所有映射的 key 统一为字符串类型（兼容 tinyint 读为 float 的情况，如 '2.0'）

使用方式：
  from field_value_maps import FIELD_VALUE_MAPS, apply_local_value_map

  # 方式1：直接使用映射表
  df['费率来源类型'] = df['source_type'].astype(str).map(FIELD_VALUE_MAPS['source_type'])

  # 方式2：使用工具函数（自动处理 2.0/2 兼容）
  df = apply_local_value_map(df, 'source_type', FIELD_VALUE_MAPS['source_type'], '费率来源类型')
"""

__version__ = '1.1.0'

# ============================================================
# 统一字段值转换映射表
# ============================================================
# 每个映射的 key 为字段名（与数据库字段名一致），value 为 {原始值字符串: 中文标签}
# 注意：原始值统一为字符串，工具函数会自动兼容 '2.0' 和 '2' 两种形式

FIELD_VALUE_MAPS = {
    # 费率来源类型（lh_dc_wealth_commision_charge.source_type）
    # 字典表 lh_dc_wealth_constant_dict 中未注册，在此集中维护
    'source_type': {
        '1': '产品说明书',
        '2': '费率调整',
    },

    # 浮动费率来源类型（lh_dc_wealth_floating_commision_charge.floating_commision_source）
    # 注意：值2的描述与 source_type 不同（"费率变更" vs "费率调整"）
    'floating_commision_source': {
        '1': '产品说明书',
        '2': '费率变更',
    },

    # 开放/封闭期类型（lh_dc_wealth_benchmark_numeric.open_ended_type 等）
    'open_ended_type': {
        '1': '开放期',
        '2': '封闭期',
    },

    # 变更原因（lh_dc_wealth_product_change.change_reason）
    # 字典表中已有，但作为兜底备用
    'change_reason': {
        '1': '产品迁移',
        '2': '发行机构重组',
        '9': '其它',
    },

    # 是否累进费率（lh_dc_wealth_commision_charge.is_progressive）
    # 注：is_ 开头字段也可通过 apply_yes_no_columns 转换，此处保留作为备选
    'is_progressive': {
        '1': '是',
        '0': '否',
    },

    # 销售状态-标准化（lh_dc_wealth_app_daily_product_data.sale_status_std）
    # 字段类型为 varchar(30)，存储值为 '1'/'2'/'3'
    # 用于 App 货架每日产品表的销售状态转义，确保导出数据以中文形式呈现
    'sale_status_std': {
        '1': '在售',
        '2': '不在售',
        '3': '无法确定',
    },

    # 采集频次（lh_dc_wealth_app_shelf_label_data.spider_order）
    # 注意：该字段未登记在外发版数据字典（APP数据库_字典.md）中，按业务约定维护
    # 1 = 当日第一次采集，2 = 当日第二次采集
    'spider_order': {
        '1': '第一次',
        '2': '第二次',
    },

    # 发行机构类型（lh_dc_wealth_org.bank_classification）
    # 作为 lh_dc_wealth_constant_dict 字典表的兜底备用（18条完整映射）
    # 依据：task_router.py BANK_CLASSIFICATION_DICT
    'bank_classification': {
        '1': '国有行理财子',
        '2': '股份行理财子',
        '3': '城商行理财子',
        '4': '农商行理财子',
        '5': '合资行理财子',
        '6': '国有银行',
        '7': '股份制银行',
        '8': '城商行',
        '9': '农商行',
        '10': '外资银行',
        '11': '农村合作联社',
        '12': '民营银行',
        '13': '其他银行',
        '14': '平台机构',
        '15': '证券公司',
        '16': '资管机构',
        '17': '其他非银机构',
        '18': '直销银行',
    },
}


# ============================================================
# 工具函数
# ============================================================

def apply_local_value_map(df, source_col, value_map, target_col=None):
    """使用本地映射表转换字段值

    自动处理 tinyint 被 pandas 读为 float 的情况（如 2.0 -> 2）。

    Args:
        df: 输入 DataFrame
        source_col: 源列名
        value_map: 映射字典 {'原始值': '中文标签'}
        target_col: 目标列名（None 则生成 {source_col}_label）

    Returns:
        添加了目标列的 DataFrame
    """
    if target_col is None:
        target_col = f'{source_col}_label'

    if source_col not in df.columns:
        df[target_col] = None
        return df

    # 构建兼容映射（同时包含 '2' 和 '2.0' 两种形式）
    new_map = {}
    for k, v in value_map.items():
        new_map[k] = v
        new_map[f'{k}.0'] = v

    df[target_col] = df[source_col].astype(str).map(new_map)
    return df


def apply_local_value_maps_batch(df, mappings):
    """批量应用本地映射表转换

    Args:
        df: 输入 DataFrame
        mappings: [(source_col, value_map, target_col), ...]
                  target_col 可为 None

    Returns:
        添加了多个目标列的 DataFrame
    """
    for source_col, value_map, target_col in mappings:
        df = apply_local_value_map(df, source_col, value_map, target_col)
    return df
