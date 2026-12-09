#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_task_initializer - 导出任务初始化模块

版本: v1.3
创建日期: 2026-07-18
最后更新: 2026-07-22

核心原则（规范 36）：
  新建导出任务时，除非用户明确指定需要参考历史样例或外部样例，
  系统应自动忽略所有历史样例数据，仅读取并执行底层逻辑文件中的处理规则。

  目的：
    1. 减少 token 消耗（不读取历史示例文件）
    2. 消除历史项目数据对当前导出任务的潜在干扰
    3. 确保导出逻辑的一致性（统一走底层逻辑文件）

底层逻辑文件清单（新建任务唯一允许依赖的文件）：
  - scripts/query_engine.py           - 统一查询引擎
  - scripts/data_extraction_utils.py  - 13 项数据提取规范工具
  - scripts/export_confirmation.py    - 导出前确认模块
  - scripts/confirmation_checklist.py - 确认项清单数据模块（运行时数据源）
  - scripts/export_overview.py        - 导出概览生成模块
  - scripts/base_db_field_registry.py - 基础数据库字段注册表
  - scripts/es_client.py              - ES 客户端
  - scripts/field_maps.py             - ES 字段映射
  - scripts/kb_path.py                - 统一路径模板

使用方式：
  from export_task_initializer import init_export_task

  task = init_export_task(
      org_scope='工银理财',
      target_date='2026-07-10',
      product_dimension='product',
  )
  config = task['config']
  # ... 执行查询和导出
"""

__version__ = '1.3.0'

import os
from datetime import datetime
from typing import Dict, List, Optional

from confirmation_checklist import clear_confirmed_registry


# ============================================================
# 底层逻辑文件清单（新建任务唯一允许依赖的文件）
# ============================================================

UNDERLYING_LOGIC_FILES = [
    'scripts/query_engine.py',
    'scripts/data_extraction_utils.py',
    'scripts/export_confirmation.py',
    'scripts/export_overview.py',
    'scripts/base_db_field_registry.py',
    'scripts/es_client.py',
    'scripts/field_maps.py',
    'scripts/kb_path.py',
    'scripts/confirmation_checklist.py',
]

# 历史样例目录（默认忽略）
HISTORICAL_EXAMPLE_DIRS = [
    'examples/',
]

# TRAE 对话层必须读取此清单，并按场景用 AskUserQuestion 分批确认。
CONFIRMATION_CHECKLIST_FILE = 'scripts/confirmation_checklist.py'
ASK_USER_QUESTION_MAX_BATCH_SIZE = 10


# ============================================================
# 任务初始化
# ============================================================

def mark_confirmation_completed(task: Dict) -> Dict:
    """确认完成后更新 confirmation_protocol 状态为 confirmed。

    在 TRAE AskUserQuestion 确认流程或 confirm_before_export() 完成后调用。
    """
    if 'confirmation_protocol' in task:
        task['confirmation_protocol']['status'] = 'confirmed'
    return task


def init_export_task(
    org_scope: str,
    target_date: str,
    product_dimension: str = 'sub',
    survival_type: str = 'point',
    survival_date_range: Optional[tuple] = None,
    include_fee: bool = False,
    reference_historical: bool = False,
    extra_config: Dict = None,
):
    """初始化导出任务

    核心原则（规范 36）：
      - 默认不参考历史样例（reference_historical=False）
      - 仅使用底层逻辑文件中的处理规则
      - 生成标准化的任务配置

    Args:
        org_scope: 机构范围描述（如 '工银理财'）
        target_date: 统计日期（YYYY-MM-DD）
        product_dimension: 产品维度（'sub' 或 'product'）
        survival_type: 存续类型（'point' 或 'range'）
        survival_date_range: 区间存续时的 (A, B) 元组
        include_fee: 是否包含费率字段
        reference_historical: 是否参考历史样例（默认 False）
        extra_config: 额外配置字典

    Returns:
        任务配置字典，包含：
          - config: 标准导出配置（用于 confirm_before_export / get_default_config）
          - underlying_logic_files: 底层逻辑文件清单
          - reference_historical: 是否参考历史样例
          - task_created_at: 任务创建时间
    """
    # 清空确认注册表（确保每次新任务独立确认）
    clear_confirmed_registry()

    # 构建标准配置
    config = {
        'product_dimension': product_dimension,
        'target_date': target_date,
        'survival_confirmed': True,
        'survival_type': survival_type,
        'survival_date_range': survival_date_range,
        'lookback_mode': 'earliest',
        'lookback_start_date': '2019-01-01',
        'org_scope_confirmed': True,
        'field_scope_confirmed': '基础信息+特定信息',
        'org_scope': org_scope,
        'include_fee': include_fee,
    }

    # 合并额外配置
    if extra_config:
        config.update(extra_config)

    task = {
        'config': config,
        'underlying_logic_files': UNDERLYING_LOGIC_FILES,
        'confirmation_protocol': {
            'checklist_file': CONFIRMATION_CHECKLIST_FILE,
            'tool': 'AskUserQuestion',
            'max_batch_size': ASK_USER_QUESTION_MAX_BATCH_SIZE,
            'requires_final_confirmation': True,
            'status': 'pending',
        },
        'reference_historical': reference_historical,
        'task_created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }

    # 规范 36 提示
    if not reference_historical:
        print(f'[任务初始化] 规范 36：已忽略历史样例，仅使用底层逻辑文件')
        print(f'  底层逻辑文件: {len(UNDERLYING_LOGIC_FILES)} 个')
    else:
        print(f'[任务初始化] 规范 36：用户已指定参考历史样例')

    print(f'  机构范围: {org_scope}')
    print(f'  统计日期: {target_date}')
    print(f'  产品维度: {product_dimension}')
    print(f'  存续类型: {survival_type}')

    return task


# ============================================================
# 获取维度字段顺序（便捷接口）
# ============================================================

def get_task_fields(task):
    """从任务配置获取字段顺序

    根据 product_dimension 返回对应的字段顺序列表
    """
    dimension = task['config'].get('product_dimension', 'sub')

    # 延迟导入，避免循环依赖
    from query_engine import get_dimension_fields_order, filter_fields_by_dimension

    fields = get_dimension_fields_order(dimension)
    return filter_fields_by_dimension(fields, dimension)


if __name__ == '__main__':
    # 演示
    print('=' * 60)
    print('export_task_initializer - 导出任务初始化模块')
    print('=' * 60)
    print()
    print('底层逻辑文件清单：')
    for f in UNDERLYING_LOGIC_FILES:
        print(f'  - {f}')
    print()
    print('使用示例：')
    print('  from export_task_initializer import init_export_task')
    print('  task = init_export_task(')
    print("      org_scope='工银理财',")
    print("      target_date='2026-07-10',")
    print("      product_dimension='product',")
    print('  )')
    print('  config = task["config"]')
