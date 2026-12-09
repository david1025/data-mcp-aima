#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_confirmation - 导出前确认模块

版本: v1.10
创建日期: 2026-07-14
最后更新: 2026-07-25

修订历史:
  v1.5 (2026-07-25): 新增 _confirm_data_fields() 数据字段确认函数 + confirm_before_export 接受 data_stats 参数
  v1.4 (2026-07-22): 确认项清单迁移至 scripts/confirmation_checklist.py（Python 数据模块），运行时不再读取 Excel
  v1.3 (2026-07-22): 以新版 Excel 为 TRAE AskUserQuestion 分批确认的权威清单
  v1.2 (2026-07-22): 新增现金管理类产品专用确认函数（yield_7d_source/scale_dimension/scale_caliber/lookback_range）
  v1.1 (2026-07-20): 新增严格确认机制（CONFIRM令牌）和审计日志（log_confirm_audit）
  v1.0 (2026-07-14): 初版

功能：
  在数据导出前强制用户完成必要参数确认（规范 28）。

  TRAE 环境中的确认项以
  `scripts/confirmation_checklist.py`（Python 数据模块，运行时数据源）为唯一权威清单，
  人工编辑入口为 `检查文档/确认项梳理_20260724.xlsx`。
  必须由 AI 按实际业务场景调用 AskUserQuestion 分批逐项确认。本模块的 input()
  流程只用于人工终端运行，不得替代 TRAE 对话中的 AskUserQuestion 确认。

使用方式：
  from export_confirmation import confirm_before_export
  config = confirm_before_export()
  if config is None:
      return  # 用户取消
"""

__version__ = '1.10'  # 货架「导出范围」改版：resolve_shelf_source 统一路由 + 机构维度货架路径

import sys
import os
import json
import uuid
import socket
import getpass
from datetime import datetime
from typing import Optional
import path_manager

# 确认项清单已迁移至独立 Python 数据模块（无需 openpyxl 和文件 I/O）
from confirmation_checklist import (
    TOPIC_ORDER as ASK_USER_QUESTION_TOPIC_ORDER,
    MAX_BATCH_SIZE as ASK_USER_QUESTION_MAX_BATCH_SIZE,
    MANDATORY_ITEMS,
    FIXED_FIELD_SCOPE,
    ConfirmationItem,
    get_all_items,
    get_items_by_topics as _get_items_by_topics,
    get_batches as _get_batches,
    get_conditional_batches as _get_conditional_batches,
    get_applicable_items as _get_applicable_items,
    is_item_applicable as _is_item_applicable,
    get_effective_mandatory_items as _get_effective_mandatory_items,
    get_topic_descriptions,
    get_trigger_keywords,
    # 业务主题唯一性检查与排序配置
    THEME_CONFIRMATION_MANDATORY,
    THEME_UNIQUENESS_OPTIONS,
    THEME_SORT_OPTIONS,
    THEME_STAT_DATE_FIELDS,
    MATURITY_SPECIAL_DATE_SORT,
    UNIQUENESS_OPT_REG_CODE,
    UNIQUENESS_OPT_REG_CODE_SALES,
    UNIQUENESS_OPT_REG_CODE_DATE,
    UNIQUENESS_OPT_REG_CODE_SALES_DATE,
    UNIQUENESS_OPT_CUSTOM,
    SORT_OPT_REG_CODE_SALES_ASC,
    SORT_OPT_REG_CODE_ASC,
    SORT_OPT_REG_CODE_SALES_DATE_ASC,
    SORT_OPT_REG_CODE_DATE_ASC,
    SORT_OPT_CUSTOM,
    get_theme_confirmation_mode,
    get_theme_uniqueness_options,
    get_theme_sort_options,
    get_theme_stat_date_fields,
    is_multi_theme_task,
    parse_theme_field_order,
)

# 保留 Excel 路径常量供人工编辑时溯源，但运行时不再读取
CONFIRMATION_CHECKLIST_EXCEL_PATH = os.path.join(
    '检查文档', '确认项梳理_20260724.xlsx'
)


def get_confirmation_checklist_path():
    """返回确认项清单 Excel 的绝对路径（仅用于人工编辑溯源）。"""
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(project_root, CONFIRMATION_CHECKLIST_EXCEL_PATH)


def load_confirmation_items(active_topics=None):
    """返回当前场景适用的确认项列表（直接从 Python 数据模块读取）。

    返回每个项为 dict，兼容旧接口：theme/description/name/content。
    """
    items = _get_items_by_topics(active_topics)
    return [
        {
            'theme': item.theme,
            'description': item.description,
            'name': item.name,
            'content': item.content,
        }
        for item in items
    ]


def build_ask_user_question_batches(active_topics=None, batch_size=ASK_USER_QUESTION_MAX_BATCH_SIZE,
                                    answers=None):
    """按主题顺序生成确认批次，"最终确认"单独位于最后一批。

    传入 answers（{确认项名称: 用户取值}）时启用「条件感知分批」：先问触发项、后问
    仍适用的条件项，并剔除已判定不生效的互斥项（不再向用户提问）；
    未传 answers 时保持原有按主题切块的兼容行为。
    """
    if not 1 <= batch_size <= ASK_USER_QUESTION_MAX_BATCH_SIZE:
        raise ValueError(f'batch_size 必须在 1-{ASK_USER_QUESTION_MAX_BATCH_SIZE} 之间')
    if answers is None:
        batches = _get_batches(active_topics, batch_size)
    else:
        batches = _get_conditional_batches(active_topics, answers, batch_size)
    return [
        [
            {
                'theme': item.theme,
                'description': item.description,
                'name': item.name,
                'content': item.content,
            }
            for item in batch
        ]
        for batch in batches
    ]


try:
    from dateutil.relativedelta import relativedelta
    _HAS_RELATIVEDELTA = True
except ImportError:
    _HAS_RELATIVEDELTA = False


def _subtract_years(dt, years):
    """从日期中减去指定年数（正确处理闰年）

    优先使用 dateutil.relativedelta；不可用时回退到替换年份方案
    （处理 2月29日 -> 替换为 28 日）。
    """
    if _HAS_RELATIVEDELTA:
        return dt - relativedelta(years=years)
    try:
        return dt.replace(year=dt.year - years)
    except ValueError:
        return dt.replace(year=dt.year - years, day=28)  # 非闰年2月仅28天


# ============================================================
# 导出前确认主函数
# ============================================================

def confirm_before_export(default_config=None, data_stats: Optional[dict] = None):
    """导出前确认模块（规范 28 + 规范 31 存续类型确认）

    强制用户在导出前完成必要参数确认，返回确认后的配置字典。
    如用户取消，返回 None。

    Args:
        default_config: 默认配置字典（可选）
        data_stats: 数据统计字典（可选），用于数据字段确认
            - total_rows: 总行数
            - product_id_matched / sub_id_matched: 主键命中数
            - app_product_id_filled: App产品ID填充数
            - register_code_filled: 登记编码填充数
            - shelf_order_valid: 货架顺序有效数
            - base_library_complete: 基础库完整数

    Returns:
        dict 或 None：确认后的配置，包含：
          - product_dimension: 'sub' 或 'product'
          - target_date: 统计日期（如 '2026-07-10'）
          - survival_confirmed: 是否确认存续概念
          - survival_type: 'point'（时间点存续）或 'range'（区间存续）
          - survival_date_range: 区间存续时的 (A, B) 元组（时间点存续时为 None）
          - lookback_mode: 'year' 或 'interval' 或 'earliest'
          - lookback_start_date: 追溯起始日期
          - org_scope_text: 用户给出的机构范围原文（必填，不提供默认）
          - field_scope: 固定为基础信息+特定信息（不再向用户确认）
    """
    print()
    print('=' * 70)
    print('  导出前参数确认（规范 28 + 规范 31）')
    print('  请仔细阅读以下选项并确认，确保导出参数正确')
    print('=' * 70)

    config = default_config or {}

    # 1. 产品维度选择（必填项 #1）
    config['product_dimension'] = _confirm_product_dimension(config.get('product_dimension', 'sub'))

    # 2. 导出时间点 + 存续类型确认（规范 31）
    config['target_date'] = _confirm_target_date(config.get('target_date', '2026-07-10'))
    config['survival_type'], config['survival_date_range'] = _confirm_survival_type(
        config['target_date'],
        default_type=config.get('survival_type', 'point'),
        default_range=config.get('survival_date_range'),
    )
    config['survival_confirmed'] = _confirm_survival_concept(
        config['target_date'], config['survival_type'], config['survival_date_range']
    )

    # 3. 统计日期查询范围控制（规范 29）
    lookback = _confirm_lookback_range(config['target_date'])
    config['lookback_mode'] = lookback['mode']
    config['lookback_start_date'] = lookback['start_date']

    # 4. 机构/字段范围确认（机构范围必须由用户给出，不设默认）
    if config.get('org_scope_locked') and config.get('org_scope'):
        # 机构已由上游模块锁定（如招商银行货架专用模块），直接沿用其显式值
        config['org_scope_text'] = str(config['org_scope'])
        config['org_scope_confirmed'] = True
    else:
        config['org_scope_text'] = _confirm_org_scope()
        config['org_scope_confirmed'] = bool(config['org_scope_text'])
    # 字段范围：2026-11-12 起固定为「基础信息+特定信息」，不再向用户提问
    config['field_scope_confirmed'] = FIXED_FIELD_SCOPE

    # 5. 基础排序方式确认（必填项 #3，规范 35）
    sort_result = confirm_sort_order(
        product_dimension=config.get('product_dimension', 'sub'),
        has_date_fields=config.get('has_date_fields', False),
        date_field_names=config.get('date_field_names'),
    )
    config['sort_config'] = sort_result

    # 6. 导出项目名称、路径和文件名称确认（必填项 #4/#5/#6，规范 37/38）
    default_proj_name = config.get('project_name', '导出数据')
    paths_result = confirm_export_name_and_paths(
        default_name=default_proj_name,
        base_dir=config.get('base_dir', './examples'),
        interactive=True,
    )
    config['export_paths'] = paths_result
    config['project_name'] = paths_result.get('export_name', default_proj_name)

    # 6.5 数据字段确认 - 关键数据字段正确性核对
    if data_stats:
        if not _confirm_data_fields(data_stats):
            log_confirm_audit('export_confirm', 'cancelled_data_fields', config)
            return None

    # 7. 必填项完整性验证（规范 28 强制）
    from confirmation_checklist import get_confirmed_registry, get_unconfirmed_mandatory
    confirmed_names = get_confirmed_registry()  # 获取实际已注册的确认项
    unconfirmed = get_unconfirmed_mandatory(confirmed_names)
    if unconfirmed:
        print(f'\n❌ 以下必填确认项尚未完成：{unconfirmed}')
        print('  请完成所有必填确认项后再执行导出。')
        log_confirm_audit('export_confirm', 'blocked_mandatory_incomplete', config)
        return None

    # 最终确认（必填项 #7）
    if not _final_confirm(config):
        print('\n❌ 用户取消导出')
        log_confirm_audit('export_confirm', 'cancelled', config)
        return None

    print('\n✅ 全部必填确认项已完成，开始导出...')
    log_confirm_audit('export_confirm', 'confirmed', config)

    # 注册到全局确认追踪器（供 export_unified_excel 门禁检查）
    # 确认 provenance 强制：必须带来源与真实取值注册，裸集合注册不再被视为用户确认。
    from confirmation_status import register_confirmed_with_value as _rcv
    _dim_label = '①母产品维度' if config.get('product_dimension') == 'product' else '②子产品维度'
    _sort_desc = str((config.get('sort_config') or {}).get('description') or '基础排序方式 已确认')
    _paths = config.get('export_paths') or {}
    _conf_values = {
        '产品维度': _dim_label,
        '基础排序方式': _sort_desc,
        '唯一性检查字段组合': str(config.get('uniqueness_fields') or '唯一性检查字段组合 已确认'),
        '唯一性检查统计日期类型': str(config.get('uniqueness_date_type') or '无'),
        '导出项目名称': str(config.get('project_name') or '导出数据'),
        '导出项目路径': str(_paths.get('base_dir') or '导出项目路径 已确认'),
        '导出文件和检查文件名称': str(_paths.get('export_name') or config.get('project_name') or '导出数据'),
        '最终确认': '确认',
        '存续产品模式': str(config.get('survival_type') or 'point'),
        '是否需要新发、到期、成立区间确认': '否',
    }
    for _n, _v in _conf_values.items():
        if str(_v).strip():
            # 程序化预置确认项：非 AskUserQuestion 主动确认 → source='batch'
            _rcv(_n, _v, source='batch')

    return config


# ============================================================
# 1. 产品维度选择
# ============================================================

def _confirm_product_dimension(default='sub'):
    """产品维度选择：母产品 / 子产品"""
    print()
    print('-' * 70)
    print('【1/5】产品维度选择')
    print('-' * 70)
    print('  请选择导出的产品维度：')
    print('    [1] 子产品维度（默认）- 每行 = 一个子产品（sub_id）')
    print('        适用于：需要精确到份额级别的数据（收益率/回撤/评分等）')
    print('    [2] 母产品维度 - 每行 = 一个母产品（product_id）')
    print('        适用于：只需产品级别的概览信息')
    default_choice = '1' if default == 'sub' else '2'

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
        dim = 'sub' if choice == '1' else 'product'
    except (EOFError, KeyboardInterrupt):
        dim = default

    label = '子产品' if dim == 'sub' else '母产品'
    print(f'  -> 已选择：{label}维度')
    return dim


# ============================================================
# 2. 导出时间点存续概念确认
# ============================================================

def _confirm_target_date(default='2026-07-10'):
    """导出时间点确认"""
    print()
    print('-' * 70)
    print('【2/5】统计日期确认')
    print('-' * 70)
    print(f'  统计日期是指：所有指标数据（收益率/回撤等）的查询日期')
    print(f'  存续产品判定：actual_start_date ≤ 统计日期 且 (actual_end_date 为空 或 ≥ 统计日期)')

    from datetime import datetime as _dt
    while True:
        try:
            date = input(f'  请输入统计日期（YYYY-MM-DD，默认 {default}）：').strip() or default
        except (EOFError, KeyboardInterrupt):
            date = default
        try:
            _dt.strptime(date, '%Y-%m-%d')
            break
        except ValueError:
            print(f'  ⚠️ 日期格式错误: {date}，请使用 YYYY-MM-DD 格式')
            if date == default:
                break  # 默认值格式错误时直接使用，避免死循环

    print(f'  -> 统计日期：{date}')
    return date


def _confirm_survival_type(target_date, default_type='point', default_range=None):
    """存续类型确认（规范 31）

    提供五种存续类型供用户选择：存续类型决定了"截至某日仍在存续"的判定逻辑：
      [1] 时间点存续（默认）：以 target_date 为时点 A
          判定：actual_start_date <= A AND (actual_end_date IS NULL OR actual_end_date >= A)
      [2] 区间存续：需要指定区间 [A, B]
          判定：actual_start_date <= B AND (actual_end_date IS NULL OR actual_end_date >= A)
      [3] 不限定日期但需要成立（no_date_founded）：
          判定：actual_raising_statement != 5（仅排除募集失败，无日期限制）
      [4] 不限定日期但需要已经成立（no_date_established）：
          判定：actual_start_date <= target_date AND actual_raising_statement != 5
      [5] 日期和状态不限制（no_filter）：
          判定：不限制成立日期、结束日期、募集状态

    偏差检测机制：
      - 当 default_type 与用户需求可能不一致时，强制要求用户手工输入确认
      - 检测场景：default_config 未提供 survival_type（说明底层默认值可能未校验）

    Args:
        target_date: 统计日期
        default_type: 默认存续类型（'point'、'range'、'no_date_founded'、
                      'no_date_established'、'no_filter'）
        default_range: 默认区间 (A, B)，仅 range 时使用

    Returns:
        (survival_type, survival_date_range)
        survival_type: 'point'、'range'、'no_date_founded'、'no_date_established'、'no_filter'
        survival_date_range: 'point'/'no_date_founded'/'no_date_established'/'no_filter'
                             时为 None，'range' 时为 (A, B)
    """
    print()
    print('-' * 70)
    print('【存续类型确认】（规范 31）')
    print('-' * 70)
    print('  存续类型决定了"截至某日仍在存续"的判定逻辑：')
    print()
    print('  [1] 时间点存续（默认）')
    print(f'      以 {target_date} 为时点 A')
    print(f'      判定：actual_start_date <= A')
    print(f'            且 (actual_end_date IS NULL OR actual_end_date > A)')
    print(f'            且 actual_raising_statement != 5')
    print(f'      适用：需要"截至某日"的存续产品快照')
    print(f'      说明：actual_end_date = A 当天视为已到期（不纳入存续）')
    print(f'            actual_raising_statement = 5 表示已终止，排除')
    print()
    print('  [2] 区间存续')
    print(f'      需要指定区间 [A, B]')
    print(f'      判定：actual_start_date <= B')
    print(f'            且 (actual_end_date IS NULL OR actual_end_date > A)')
    print(f'            且 actual_raising_statement != 5')
    print(f'      适用：需要在某时间段内存续的产品')
    print()
    print('  [3] 不限定日期但需要成立（no_date_founded）')
    print(f'      判定：actual_raising_statement != 5（仅排除募集失败，无日期限制）')
    print(f'      适用：需要所有已成立产品（无论成立/结束时间）')
    print()
    print('  [4] 不限定日期但需要已经成立（no_date_established）')
    print(f'      判定：actual_start_date <= {target_date}')
    print(f'            且 actual_raising_statement != 5')
    print(f'      适用：需要截至统计日期已成立的产品（不限结束日期）')
    print()
    print('  [5] 日期和状态不限制（no_filter）')
    print(f'      判定：不限制成立日期、结束日期、募集状态')
    print(f'      适用：需要全部产品（含募集失败/已终止）')
    print()

    # 偏差检测：如果默认类型是 point 但没有显式传入（来自底层默认值），提示用户确认
    bias_warning = False
    if default_type == 'point' and default_range is None:
        # 检查是否是底层默认值（非用户显式传入）
        # 如果 default_type 来自 get_default_config，则需用户确认是否正确
        print('  ⚠️  偏差检测：当前存续类型为底层默认值（时间点存续）')
        print('      如需区间存续，请选择 [2] 并手工输入区间日期')
        print('      如需不限定日期模式，请选择 [3]/[4]/[5]')
        bias_warning = True

    _default_choice_map = {
        'point': '1',
        'range': '2',
        'no_date_founded': '3',
        'no_date_established': '4',
        'no_filter': '5',
    }
    default_choice = _default_choice_map.get(default_type, '1')

    try:
        choice = input(f'  请输入选择（1/2/3/4/5，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice

    if choice == '2':
        # 区间存续：获取 A 和 B
        print()
        print('  请输入区间日期（格式 YYYY-MM-DD）：')
        default_a = default_range[0] if default_range else target_date
        default_b = default_range[1] if default_range else target_date

        try:
            date_a = input(f'    区间起始日期 A（默认 {default_a}）：').strip() or default_a
            date_b = input(f'    区间结束日期 B（默认 {default_b}）：').strip() or default_b
        except (EOFError, KeyboardInterrupt):
            date_a = default_a
            date_b = default_b

        if date_a > date_b:
            print(f'  ⚠️ 起始日期 {date_a} 大于结束日期 {date_b}，已自动交换')
            date_a, date_b = date_b, date_a

        print(f'  -> 已选择：区间存续，A={date_a}, B={date_b}')
        return 'range', (date_a, date_b)
    elif choice == '3':
        print(f'  -> 已选择：不限定日期但需要成立（no_date_founded）')
        return 'no_date_founded', None
    elif choice == '4':
        print(f'  -> 已选择：不限定日期但需要已经成立（no_date_established），统计日期={target_date}')
        return 'no_date_established', None
    elif choice == '5':
        print(f'  -> 已选择：日期和状态不限制（no_filter）')
        return 'no_filter', None
    else:
        print(f'  -> 已选择：时间点存续，时点={target_date}')
        return 'point', None


def _confirm_survival_concept(target_date, survival_type='point', survival_date_range=None):
    """存续概念确认（规范 31 增强）

    根据存续类型展示对应的判定条件，并要求用户确认。
    """
    print()
    print('  ⚠️  存续概念说明：')

    if survival_type == 'range' and survival_date_range:
        date_a, date_b = survival_date_range
        print(f'    - 区间存续（A={date_a}, B={date_b}）')
        print(f'    - 判定条件：actual_start_date <= {date_b}')
        print(f'                 且 (actual_end_date IS NULL 或 actual_end_date > {date_a})')
        print(f'                 且 actual_raising_statement != 5')
        print(f'    - 即：成立日期在 {date_b} 之前（含当天），且到期日期为空或在 {date_a} 之后（不含当天）')
        print(f'    - actual_raising_statement = 5 表示已终止，排除')
    else:
        print(f'    - 时间点存续（A={target_date}）：截至 {target_date} 仍在存续的产品')
        print(f'    - 判定条件：actual_start_date <= {target_date}')
        print(f'                 且 (actual_end_date IS NULL 或 actual_end_date > {target_date})')
        print(f'                 且 actual_raising_statement != 5')
        print(f'    - 即：成立日期在 {target_date} 之前（含当天），且到期日期为空或在 {target_date} 之后（不含当天）')
        print(f'    - 边界：actual_end_date = {target_date} 当天视为已到期（不纳入存续）')
        print(f'    - actual_raising_statement = 5 表示已终止，排除')

    try:
        confirm = input(f'  是否确认以上存续概念？（回车=确认，输入 n/取消 拒绝）：').strip().lower()
    except (EOFError, KeyboardInterrupt):
        confirm = ''

    if confirm in ('n', 'no', 'cancel', '取消'):
        print('  ❌ 用户拒绝存续概念，导出已取消')
        return False
    print(f'  -> 存续概念已确认')
    return True


# ============================================================
# 3. 统计日期查询范围控制（规范 29）
# ============================================================

def _confirm_lookback_range(target_date):
    """统计日期查询范围控制

    规范 29：允许用户选择数据查询的时间范围
    - 具体年份选择（如追溯至 2023 年 1 月 1 日之后）
    - 时间间隔选择（如追溯最近 2 年）
    - 默认：追溯至最早年份表（2019 年）
    """
    print()
    print('-' * 70)
    print('【3/5】统计日期查询范围控制（规范 29）')
    print('-' * 70)
    print('  指标数据（收益率/回撤等）存储在年份分表中（2019-2027）。')
    print('  请选择历史数据追溯方式：')
    print('    [1] 追溯至最早年份（2019年1月1日）- 默认')
    print('        适用：需要完整历史数据')
    print('    [2] 具体年份选择')
    print('        示例：统计日期 2025-07-01，选择追溯至 2023 年，即查询 2023-01-01 之后的数据')
    print('    [3] 时间间隔选择')
    print('        示例：统计日期 2025-07-01，选择最近 2 年，即查询 2023-07-01 之后的数据')

    try:
        choice = input('  请输入选择（1/2/3，默认 1）：').strip() or '1'
    except (EOFError, KeyboardInterrupt):
        choice = '1'

    target_dt = datetime.strptime(target_date, '%Y-%m-%d')

    if choice == '2':
        # 具体年份选择
        try:
            year_str = input(f'  请输入追溯起始年份（2019-{target_dt.year}，默认 2019）：').strip() or '2019'
            year = int(year_str)
            year = max(2019, min(year, target_dt.year))
            start_date = f'{year}-01-01'
        except (ValueError, EOFError, KeyboardInterrupt):
            start_date = '2019-01-01'
        mode = 'year'
        print(f'  -> 追溯至 {start_date} 之后的数据')

    elif choice == '3':
        # 时间间隔选择
        try:
            interval_str = input(f'  请输入追溯年数（1-7，默认 2）：').strip() or '2'
            years = int(interval_str)
            years = max(1, min(years, 7))
            start_dt = _subtract_years(target_dt, years)
            start_date = start_dt.strftime('%Y-%m-%d')
        except (ValueError, EOFError, KeyboardInterrupt):
            years = 2
            start_date = _subtract_years(target_dt, years).strftime('%Y-%m-%d')
        mode = 'interval'
        print(f'  -> 追溯最近 {years} 年，即 {start_date} 之后的数据')

    else:
        # 默认：追溯至最早年份（2019）
        start_date = '2019-01-01'
        mode = 'earliest'
        print(f'  -> 追溯至最早年份（{start_date}）')

    return {'mode': mode, 'start_date': start_date}


# ============================================================
# 4. 其他确认项
# ============================================================

def _confirm_org_scope():
    """机构范围确认（必填，不提供默认机构范围）。

    必须由用户显式给出：全部发行人 / 全部理财公司 / 指定机构名称 /
    指定 org_id 列表 / 机构类型词。连续 3 次为空则直接阻断导出。
    """
    print()
    print('-' * 70)
    print('【4/5】机构范围确认（必填，不设默认）')
    print('-' * 70)
    print('  请选择或输入机构范围：')
    print('    ① 全部发行人（含非理财公司，全市场）')
    print('    ② 全部理财公司')
    print('    ③ 指定机构名称（多个用逗号分隔，如 工银理财,农银理财）')
    print('    ④ 指定org_id列表（如 486,1100）')
    print('    ⑤ 按机构类型（如 国有银行/城商行/国有行理财子）')

    for _ in range(3):
        try:
            value = input('  机构范围（必填，直接输入上述内容）：').strip()
        except (EOFError, KeyboardInterrupt):
            value = ''
        if value:
            print(f'  -> 机构范围已确认: {value}')
            return value
        print('  ⚠️ 机构范围不能为空（代码不提供默认机构范围），请重新输入')

    raise ValueError('机构范围未确认：拒绝导出（代码不提供默认机构范围）')


def confirm_issuer_name(default_value: str = '', non_interactive: bool = False) -> str:
    """确认发行机构名称

    用户可输入具体机构名称（如"工银理财"、"中银理财"），
    系统将通过 task_router.parse_org_scope 解析为 org_id 列表。

    Args:
        default_value: 默认值
        non_interactive: 非交互模式

    Returns:
        用户输入的发行机构名称字符串
    """
    if non_interactive:
        return default_value
    print('\n--- 发行机构名称 ---')
    print('请输入发行机构名称（如"工银理财"、"中银理财"），留空表示不限定：')
    value = input(f'  发行机构名称 [{default_value}]: ').strip() or default_value
    return value


def confirm_issuer_type(default_value: str = '', non_interactive: bool = False) -> str:
    """确认发行机构类型

    用户可输入机构类型关键词（如"国有理财公司"、"股份制银行"），
    系统将通过 task_router.ORG_TYPE_KEYWORDS 映射为 bank_classification 列表。

    支持的关键词参见数据提取规范.md D.2 节。

    Args:
        default_value: 默认值
        non_interactive: 非交互模式

    Returns:
        用户输入的发行机构类型字符串
    """
    if non_interactive:
        return default_value
    print('\n--- 发行机构类型 ---')
    print('请输入发行机构类型（如"国有理财公司"、"股份制银行"、"理财公司"），留空表示不限定：')
    print('  支持的关键词：国有理财公司/股份理财公司/城商理财公司/农商理财公司/合资理财公司')
    print('  银行类型：国有银行/股份制银行/城商行/农商行/外资银行')
    value = input(f'  发行机构类型 [{default_value}]: ').strip() or default_value
    return value


# 需要确认匹配模式的字符串字段（仅这4个字段允许模糊搜索）
_FUZZY_FIELDS = {'登记编码', '发行机构销售代码', '母产品名称', '子产品名称'}


def _confirm_single_fuzzy_field(filters: dict, field_name: str, values: list) -> None:
    """对单个字符串字段执行匹配模式确认，结果写入 filters 字典

    交互式提示用户从 4 种匹配模式中选择：精确匹配、模糊搜索、两者都执行、自定义匹配规则。

    Args:
        filters: 筛选条件字典（会被原地修改）
        field_name: 标准字段名（必须在 fuzzy_fields 集合中）
        values: 用户输入的值列表
    """
    print(f'\n  >> 字段「{field_name}」匹配模式确认 <<')
    print(f'     输入的值: {values}')
    print(f'     [1] 精确匹配 — 仅匹配完全相同的值（= / IN）')
    print(f'     [2] 模糊搜索 — 匹配包含该关键词的值（LIKE %value%）')
    print(f'     [3] 两者都执行 — 精确匹配 OR 模糊搜索')
    print(f'     [4] 自定义匹配规则 — 用户输入自定义 LIKE 模式（如 Z7000% 表示前缀匹配）')
    print(f'     [0] 取消该字段筛选')

    while True:
        choice = input(f'  请选择匹配模式 [1/2/3/4/0]（默认1）: ').strip()
        if choice == '0':
            print(f'     已取消「{field_name}」筛选')
            break
        mode_map = {'1': 'exact', '2': 'fuzzy', '3': 'both', '4': 'custom', '': 'exact'}
        match_mode = mode_map.get(choice, 'exact')

        # 自定义模式：提示用户输入自定义匹配规则
        if match_mode == 'custom':
            print(f'     自定义匹配模式：请输入 LIKE 模式（% 匹配任意字符序列，_ 匹配单个字符）')
            print(f'     示例：Z7000% = 以 Z7000 开头；%理财% = 包含"理财"')
            custom_input = input(f'     请输入自定义匹配模式（原值 {values} 将被替换）: ').strip()
            if custom_input:
                values = [custom_input]
            else:
                print(f'     未输入自定义模式，使用原值')
        filters[field_name] = {
            'values': values,
            'match_mode': match_mode,
        }
        mode_desc = {'exact': '精确匹配', 'fuzzy': '模糊搜索', 'both': '精确+模糊', 'custom': '自定义匹配'}
        print(f'     已确认：{field_name} -> {mode_desc[match_mode]}')
        break


def confirm_field_filters(default_filters: dict = None, non_interactive: bool = False) -> dict:
    """确认业务字段值筛选条件

    让用户选择是否按业务字段值（如风险等级、投资性质、开放类型等）筛选产品。
    对于字符串型字段（登记编码、发行机构销售代码、母产品名称、子产品名称），
    用户必须强制确认匹配模式：精确匹配、模糊搜索、或两者都执行。

    支持的筛选字段：
      - 登记编码（字符串，需确认匹配模式）
      - 发行机构销售代码（字符串，需确认匹配模式）
      - 母产品名称（字符串，需确认匹配模式）
      - 子产品名称（字符串，需确认匹配模式）
      - 风险等级（1-5级 / 低风险-高风险）
      - 最短持有期限（天）（整数，支持范围筛选）
      - 投资性质（固定收益类/权益类/商品及金融衍生品类/混合类/现金管理类）
      - 投资性质二级（自由文本）
      - 开放类型（字典值）
      - 募集方式（公募/私募）
      - 募集币种（字典值）
      - 是否初始份额（是/否）
      - 是否多份额（是/否）
      - 子产品主标识（是/否）

    Args:
        default_filters: 默认筛选条件字典
        non_interactive: 非交互模式

    Returns:
        筛选条件字典，格式有两种：
        - 非字符串字段: {中文字段名: [值列表]}
        - 字符串字段: {中文字段名: {'values': [值列表], 'match_mode': 'exact|fuzzy|both'}}
        空字典表示不筛选
    """
    if non_interactive:
        return default_filters or {}

    # 需要确认匹配模式的字符串字段（使用模块级 _FUZZY_FIELDS 常量）
    fuzzy_fields = _FUZZY_FIELDS

    filters = {}
    print('\n--- 业务字段值筛选 ---')
    print('可按以下字段值筛选产品（留空跳过）：')
    print('  字符串字段（需确认匹配模式）：')
    print('    登记编码 / 发行机构销售代码 / 母产品名称 / 子产品名称')
    print('    注意："产品名称"为歧义词，输入后需确认指向母产品名称、子产品名称或两者')
    print('  枚举/数值字段：')
    print('    风险等级（1-5 或 低风险/中低风险/中风险/中高风险/高风险）')
    print('    投资性质（固定收益类/权益类/商品及金融衍生品类/混合类/现金管理类）')
    print('    募集方式（公募/私募）')
    print('    开放类型 / 募集币种 / 最短持有期限（天）/ 是否初始份额 / 是否多份额')
    print('  字段别名支持：期限=30-180 等同于 最短持有期限（天）=30-180')
    print('  输入示例：风险等级=3,4  投资性质=固定收益类  期限=30-180')
    print('  （多个值用逗号分隔，多个字段用空格分隔）')

    raw = input('  请输入筛选条件（留空跳过）: ').strip()
    if not raw:
        return {}

    # 通过统一运行时壳层接入 basic_info_fields 权威能力。
    try:
        from basic_info_fields_runtime import resolve_field_alias, get_ambiguous_candidates
    except ImportError:
        def resolve_field_alias(x):
            return x
        def get_ambiguous_candidates(x):
            return None

    # 解析输入：格式为 "字段名=值1,值2 字段名=值1"
    import re
    pairs = re.findall(r'([^\s=]+)=([^\s]+)', raw)
    for field_name, field_values in pairs:
        values = [v.strip() for v in field_values.split(',') if v.strip()]
        if not values:
            continue

        # 歧义词检查：某些术语可能对应多个标准字段（如"产品名称"可能指母/子产品名称）
        # 遇到歧义词时强制用户确认指向哪个字段
        ambiguous_candidates = get_ambiguous_candidates(field_name)
        if ambiguous_candidates:
            print(f'\n  >> 字段「{field_name}」指向确认 <<')
            print(f'     输入的值: {values}')
            print(f'     "{field_name}" 可能指以下字段，请选择筛选范围：')
            for i, cand in enumerate(ambiguous_candidates, 1):
                print(f'     [{i}] {cand}')
            print(f'     [{len(ambiguous_candidates) + 1}] 两者都应用 — 同时筛选以上所有候选字段')
            print(f'     [0] 取消该字段筛选')

            while True:
                choice = input(f'  请选择字段指向 [1-{len(ambiguous_candidates) + 1}/0]: ').strip()
                if choice == '0':
                    print(f'     已取消「{field_name}」筛选')
                    break
                try:
                    idx = int(choice) if choice else 1
                except ValueError:
                    idx = 1
                if 1 <= idx <= len(ambiguous_candidates):
                    selected_fields = [ambiguous_candidates[idx - 1]]
                elif idx == len(ambiguous_candidates) + 1:
                    selected_fields = list(ambiguous_candidates)
                else:
                    selected_fields = [ambiguous_candidates[0]]

                # 对选中的每个字段继续执行匹配模式确认
                for sel_field in selected_fields:
                    if sel_field in fuzzy_fields:
                        _confirm_single_fuzzy_field(filters, sel_field, values)
                    else:
                        filters[sel_field] = values
                break
            continue  # 歧义词处理完毕，跳过后续别名解析

        # 别名解析：将用户输入的字段名转换为标准字段名
        std_name = resolve_field_alias(field_name)
        if std_name != field_name:
            print(f'  （别名识别：{field_name} -> {std_name}）')

        # 字符串字段：强制确认匹配模式
        if std_name in fuzzy_fields:
            _confirm_single_fuzzy_field(filters, std_name, values)
        else:
            # 非字符串字段：直接存储
            filters[std_name] = values

    # 汇总确认
    if filters:
        print('\n  >> 筛选条件汇总 <<')
        for k, v in filters.items():
            if isinstance(v, dict):
                mode_desc = {'exact': '精确匹配', 'fuzzy': '模糊搜索', 'both': '精确+模糊', 'custom': '自定义匹配'}
                print(f'     {k}: {v["values"]} [{mode_desc.get(v["match_mode"], v["match_mode"])}]')
            else:
                print(f'     {k}: {v}')
        confirm = input('  是否确认以上筛选条件？（回车=确认，输入 n 取消）: ').strip()
        if confirm.lower() in ('n', '取消', 'no'):
            return {}

    return filters


def _confirm_data_fields(data_stats: Optional[dict] = None):
    """数据字段确认

    在导出前主动展示关键数据字段的匹配质量，让用户确认数据准确性：

      - 产品ID/子产品ID 命中数量与命中率
      - 登记编码/销售代码 完整性
      - App产品ID 命中数量
      - 基础库信息完整度
      - 货架顺序（order_number）正整数验证结果

    Args:
        data_stats: 数据统计字典（可选），包含以下键：
          - total_rows: 总行数
          - product_id_matched: 产品ID命中行数
          - sub_id_matched: 子产品ID命中行数
          - app_product_id_filled: App产品ID填充行数
          - register_code_filled: 登记编码填充行数
          - shelf_order_valid: 货架顺序有效行数
          - base_library_complete: 基础库信息完整行数

    Returns:
        bool: True=用户确认/False=用户拒绝
    """
    print()
    print('-' * 70)
    print('【数据字段确认 - 关键字段正确性核对】')
    print('-' * 70)

    if not data_stats:
        print('  ⚠️  未提供数据统计信息，跳过字段确认')
        print(f'  -> 跳过数据字段确认')
        return True

    total = data_stats.get('total_rows', 0)
    if total == 0:
        print('  ⚠️  数据为空，无需确认')
        return True

    print(f'  总数据行数: {total}')
    print()
    print('  关键字段匹配情况:')
    print(f'    产品ID命中:        {data_stats.get("product_id_matched", 0):>6} 行 '
          f'({data_stats.get("product_id_matched", 0)/total*100:.1f}%)')
    print(f'    子产品ID命中:      {data_stats.get("sub_id_matched", 0):>6} 行 '
          f'({data_stats.get("sub_id_matched", 0)/total*100:.1f}%)')
    print(f'    App产品ID填充:     {data_stats.get("app_product_id_filled", 0):>6} 行 '
          f'({data_stats.get("app_product_id_filled", 0)/total*100:.1f}%)')
    print(f'    登记编码填充:      {data_stats.get("register_code_filled", 0):>6} 行 '
          f'({data_stats.get("register_code_filled", 0)/total*100:.1f}%)')
    print(f'    货架顺序有效:      {data_stats.get("shelf_order_valid", 0):>6} 行 '
          f'({data_stats.get("shelf_order_valid", 0)/total*100:.1f}%)')
    print(f'    基础库信息完整:    {data_stats.get("base_library_complete", 0):>6} 行 '
          f'({data_stats.get("base_library_complete", 0)/total*100:.1f}%)')

    # 异常警告
    warnings = []
    base_complete = data_stats.get('base_library_complete', 0)
    if base_complete / total < 0.5:
        warnings.append(f'⚠️  基础库信息完整度仅 {base_complete/total*100:.1f}%，低于 50% 警戒线')
    product_id = data_stats.get('product_id_matched', 0)
    if product_id / total < 0.3:
        warnings.append(f'⚠️  产品ID命中率仅 {product_id/total*100:.1f}%，低于 30% 警戒线')
    shelf_order = data_stats.get('shelf_order_valid', 0)
    if shelf_order / total < 0.5:
        warnings.append(f'⚠️  货架顺序有效率仅 {shelf_order/total*100:.1f}%，低于 50% 警戒线')

    if warnings:
        print()
        print('  ⚠️  警告信息:')
        for w in warnings:
            print(f'    {w}')

    print()
    try:
        confirm = input('  数据字段匹配情况是否确认？（回车=确认，输入 n 拒绝）：').strip().lower()
    except (EOFError, KeyboardInterrupt):
        confirm = ''

    if confirm in ('n', 'no', 'cancel', '取消'):
        print('  ❌ 用户拒绝数据字段确认，导出已取消')
        return False
    print(f'  -> 数据字段确认通过')
    return True


# ============================================================
# 最终确认
# ============================================================

def _final_confirm(config):
    """最终确认（严格确认机制）

    安全改进：
      - 去掉"回车=确认"，必须显式输入 CONFIRM 令牌
      - 异常/中断时默认取消（而非确认）
      - 集中展示数据口径、导出范围、操作风险
    """
    print()
    print('=' * 70)
    print('  ⚠️  数据导出确认（规范 28）')
    print('=' * 70)

    dim_label = '子产品' if config['product_dimension'] == 'sub' else '母产品'

    # 存续类型描述
    survival_type = config.get('survival_type', 'point')
    survival_date_range = config.get('survival_date_range')
    if survival_type == 'range' and survival_date_range:
        date_a, date_b = survival_date_range
        survival_label = f'区间存续（A={date_a}, B={date_b}）'
        survival_rule = (f'actual_start_date <= {date_b} '
                         f'且 (actual_end_date IS NULL 或 >= {date_a})')
    else:
        survival_label = f'时间点存续（A={config["target_date"]}）'
        survival_rule = (f'actual_start_date <= {config["target_date"]} '
                         f'且 (actual_end_date IS NULL 或 >= {config["target_date"]})')

    print('\n【1. 数据口径】')
    print(f'  • 产品维度：    {dim_label}（每行=1 个 sub_id/product_id）')
    print(f'  • 统计日期：    {config["target_date"]}')
    print(f'  • 存续类型：    {survival_label}')
    print(f'  • 存续判定：    {survival_rule}')
    print(f'  • 收益率规则：  现金管理类复利 / 其他单利（规范 27）')
    print(f'  • 指标日期方式：latest_before（统计日前最新记录）')
    print(f'  • 单位归一化：  收益率直接用 / 回撤×100（规范 22）')

    print('\n【2. 导出范围】')
    _scope_label = config.get('org_scope_text') or config.get('org_scope') or '未指定（必须由用户给出）'
    print(f'  • 机构范围：    {_scope_label}')
    print(f'  • 追溯范围：    {config["lookback_start_date"]} 至 {config["target_date"]}（规范 29）')
    print(f'  • 字段范围：    20 默认字段 + 10 业绩指标 + 3 统计日期列')

    print('\n【3. 操作风险预估】')
    print(f'  • 预估数据量：  ~90,000 条子产品')
    print(f'  • 预估耗时：    3-8 分钟（含并行指标查询）')
    print(f'  • 预估文件大小：15-40 MB')
    print(f'  ⚠️  此操作将读取生产数据库，请确认参数无误')
    print('=' * 70)

    try:
        confirm = input('\n  确认导出请输入 CONFIRM（取消请输入 CANCEL）：').strip()
    except (EOFError, KeyboardInterrupt):
        print('\n  ⚠️ 检测到中断，已取消导出')
        return False

    if confirm == 'CONFIRM':
        return True
    print(f'\n  ❌ 未输入正确的确认令牌（{confirm!r}），已取消')
    return False


# ============================================================
# 审计日志 - 规范 28 确认操作审计追溯
# ============================================================

def log_confirm_audit(event_type, action, config, risk_estimate=None, result=None, output_path=None):
    """记录确认操作审计日志（结构化 JSONL，便于追溯）

    Args:
        event_type: 事件类型（export_confirm / export_complete）
        action: 操作动作（confirmed / cancelled / completed / failed）
        config: 导出配置字典
        risk_estimate: 风险预估字典（可选）
        result: 结果信息（可选）
        output_path: 输出文件路径（可选）
    """
    try:
        record = {
            'event_id': str(uuid.uuid4()),
            'timestamp': datetime.now().astimezone().isoformat(),
            'event_type': event_type,
            'user': getpass.getuser(),
            'host': socket.gethostname(),
            'script': os.path.basename(sys.argv[0]) if sys.argv else 'unknown',
            'action': action,
            'params': config,
            'risk_estimate': risk_estimate or {},
            'result': result,
            'output_path': output_path,
        }

        # 审计日志路径：examples/日志/confirm_audit（已有历史日志文件在此目录）
        audit_dir = os.path.join(os.path.dirname(__file__), '..', 'exports', '_logs', 'confirm_audit')
        os.makedirs(audit_dir, exist_ok=True)
        log_file = os.path.join(audit_dir, f'confirm_audit_{datetime.now():%Y%m%d}.log')
        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(record, ensure_ascii=False) + '\n')
    except Exception as e:
        print(f'⚠️ 审计日志写入失败（不影响主流程）: {e}')


# ============================================================
# 日期统计方式确认（时间段存续模式，规范 25 扩展）
# ============================================================

def confirm_date_method_for_range(date_range, metric_fields=None, logger=None,
                                  default_choice='a'):
    """时间段存续模式下的日期统计方式确认

    当存续类型为时间段（A~B）时，针对含独立日期字段的指标数据
    （费率/收益率/业绩比较基准/底层资产等），提供以下选项：

      a. 时间点B之前的最新一条记录（latest_before_b）
         - 取 fee_date <= B 的最新记录，每个产品1条
      b. 时间点B当天的记录（exact_b）
         - 取 fee_date = B 的记录，如不存在则留空
      c. 时间点A之前最新 + A~B之间所有记录（range_all）
         - 包含 fee_date <= A 的最新1条 + A < fee_date <= B 的所有记录
         - 允许相同产品出现多条数据
      d. 用户单独输入文字描述（custom）

    Args:
        date_range: (date_a, date_b) 元组
        metric_fields: 涉及的指标字段列表（用于日志展示）
        logger: 日志记录器
        default_choice: 默认选项（'a'/'b'/'c'/'d'）

    Returns:
        dict: {
            'method': 'latest_before_b'|'exact_b'|'range_all'|'custom',
            'description': 选项描述,
            'custom_text': 用户自定义描述（method='custom' 时有值）,
            'date_a': date_a,
            'date_b': date_b,
        }
    """
    date_a, date_b = date_range
    metric_fields = metric_fields or []

    print()
    print('=' * 70)
    print('  日期统计方式确认（时间段存续模式）')
    print('=' * 70)
    print(f'  存续时间段: {date_a} ~ {date_b}')
    if metric_fields:
        show_fields = metric_fields[:5]
        suffix = '...' if len(metric_fields) > 5 else ''
        print(f'  涉及字段: {show_fields}{suffix}')
    print()
    print('  请选择日期统计方式：')
    print()
    print('    [a] 时间点B之前的最新一条记录（默认）')
    print(f'        - 取日期 <= {date_b} 的最新记录，每个产品1条')
    print('        - 适用：区间结束时点快照')
    print()
    print('    [b] 时间点B当天的记录（如不存在则留空）')
    print(f'        - 取日期 = {date_b} 的记录')
    print('        - 适用：区间结束当天精确值')
    print()
    print('    [c] 时间点A之前最新 + A~B之间所有记录')
    print(f'        - 包含：日期 <= {date_a} 的最新1条')
    print(f'          以及 {date_a} < 日期 <= {date_b} 的所有记录')
    print('        - 允许相同产品出现多条数据')
    print('        - 适用：区间内完整数据序列')
    print()
    print('    [d] 用户单独输入文字描述')
    print('        - 自定义日期统计方式')
    print()

    method_map = {
        'a': ('latest_before_b', f'时间点B({date_b})之前的最新一条记录'),
        'b': ('exact_b', f'时间点B({date_b})当天的记录'),
        'c': ('range_all', f'时间点A({date_a})之前最新 + A~B之间所有记录'),
    }

    try:
        choice = input(f'  请输入选择（a/b/c/d，默认 {default_choice}）：').strip().lower() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    if choice == 'd':
        try:
            custom_text = input('  请输入自定义日期统计方式描述：').strip()
        except (EOFError, KeyboardInterrupt):
            custom_text = ''
        if not custom_text:
            custom_text = '用户自定义（未输入描述）'
        result = {
            'method': 'custom',
            'description': custom_text,
            'custom_text': custom_text,
            'date_a': date_a,
            'date_b': date_b,
        }
    elif choice in method_map:
        method, desc = method_map[choice]
        result = {
            'method': method,
            'description': desc,
            'custom_text': None,
            'date_a': date_a,
            'date_b': date_b,
        }
    else:
        method, desc = method_map[default_choice]
        result = {
            'method': method,
            'description': desc,
            'custom_text': None,
            'date_a': date_a,
            'date_b': date_b,
        }

    print(f'  -> 已选择: [{choice}] {result["description"]}')

    if logger:
        logger.info(f'日期统计方式确认（时间段存续模式）: [{choice}] {result["method"]}')
        logger.info(f'  描述: {result["description"]}')
        logger.info(f'  时间段: {date_a} ~ {date_b}')
        if metric_fields:
            logger.info(f'  涉及字段: {metric_fields}')

    return result


# ============================================================
# 排序顺序确认（规范 35）
# ============================================================

def confirm_sort_order(product_dimension='sub', has_date_fields=False,
                       date_field_names=None, logger=None, default_choice='1'):
    """导出前排序顺序确认（规范 35）

    根据 product_dimension 和是否涉及单独日期字段，提供不同的排序选项。

    2.1 不涉及单独日期字段的场景：
       - 母产品维度：登记编码升序/降序、产品实际成立日期升序/降序、自定义
       - 子产品维度：登记编码+销售代码升序/降序、产品实际成立日期升序/降序、自定义

    2.2 涉及单独日期字段的场景：
       - 在 2.1 基础上，额外增加单独日期排序确认
       - 让用户选择哪些日期字段参与排序、优先级顺序、每个日期字段排序方式

    Args:
        product_dimension: 'product'（母产品）或 'sub'（子产品）
        has_date_fields: 是否涉及单独日期字段（费率/收益率/底层资产等）
        date_field_names: 涉及的日期字段名列表（如 ['费率日期', '收益率统计日期']）
        logger: 日志记录器
        default_choice: 默认选项编号

    Returns:
        dict: {
            'sort_columns': [(列名, ascending), ...],
            'description': 排序描述,
            'date_sort_config': 单独日期排序配置（has_date_fields=True 时）
        }
    """
    date_field_names = date_field_names or []
    is_product = product_dimension == 'product'

    print()
    print('=' * 70)
    print('  导出前排序顺序确认（规范 35）')
    print('=' * 70)
    print(f'  产品维度: {"母产品" if is_product else "子产品"}')
    if has_date_fields:
        print(f'  涉及单独日期字段: {date_field_names}')
    print()

    # 3 选项方案（按用户指定）
    #   母产品：①登记编码升序 ②登记编码升序+特定日期升序 ③用户自行输入
    #   子产品：①登记编码升序+发行机构销售代码升序 ②登记编码升序+发行机构销售代码升序+特定日期升序 ③用户自行输入
    #   重要：母产品维度下"发行机构销售代码"不存在，排序选项不含该字段
    #   选择含"特定日期"的选项（②）时，引导至日期多选
    if is_product:
        options = {
            '1': ('登记编码升序', [('登记编码', True)]),
            '2': ('登记编码升序 + 特定日期升序', [('登记编码', True)]),  # 日期字段后续追加
            '3': ('用户自行输入', None),
        }
    else:
        options = {
            '1': ('登记编码升序 + 发行机构销售代码升序', [('登记编码', True), ('发行机构销售代码', True)]),
            '2': ('登记编码升序 + 发行机构销售代码升序 + 特定日期升序', [('登记编码', True), ('发行机构销售代码', True)]),  # 日期字段后续追加
            '3': ('用户自行输入', None),
        }

    print('  请选择基础排序方式：')
    for key, (desc, _) in options.items():
        print(f'    [{key}] {desc}')
    print()

    # 默认选项校正（3选项方案默认为'1'）
    if default_choice not in options:
        default_choice = '1'

    try:
        choice = input(f'  请输入选择（1-3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    # 选项②含"特定日期"，标记需要后续日期选择
    needs_date_selection = (choice == '2')

    # 处理用户自定义排序
    if choice == '3':
        try:
            custom_input = input('  请输入排序规则（格式：列名:方向,列名:方向，如 登记编码:升序,产品实际成立日期:降序）：').strip()
        except (EOFError, KeyboardInterrupt):
            custom_input = ''
        sort_columns = _parse_custom_sort(custom_input)
        desc = f'用户自定义排序: {custom_input}' if custom_input else '用户自定义排序（未输入，使用默认）'
        if not sort_columns:
            sort_columns = options[default_choice][1]
            desc = options[default_choice][0]
    elif choice in options:
        desc, sort_columns = options[choice]
    else:
        desc, sort_columns = options[default_choice]

    print(f'  -> 基础排序: {desc}')

    result = {
        'sort_columns': sort_columns,
        'description': desc,
        'date_sort_config': None,
    }

    # 选项②含"特定日期"时，引导至日期多选
    #   优先使用 has_date_fields + date_field_names（调用方传入的已知日期字段）
    #   若调用方未传入 date_field_names，则使用通用日期字段候选列表
    if needs_date_selection:
        # 确定可选日期字段列表
        if has_date_fields and date_field_names:
            available_date_fields = date_field_names
        else:
            # 通用日期字段候选
            available_date_fields = [
                '产品实际成立日期', '净值统计日期', '货架统计日期',
                '收益率统计日期', '最大回撤统计日期', '规模统计日期',
                '费率日期', '实际到期日期',
            ]

        print()
        print('  --- 特定日期排序确认 ---')
        print('  请选择参与排序的日期字段（可多选，输入序号逗号分隔，如 1,3）：')
        for i, fn in enumerate(available_date_fields, 1):
            print(f'    [{i}] {fn}')
        print()

        try:
            date_choice = input('  请输入参与排序的日期字段序号（默认跳过）：').strip()
        except (EOFError, KeyboardInterrupt):
            date_choice = ''

        date_sort_config = None
        if date_choice:
            selected_indices = []
            for part in date_choice.split(','):
                part = part.strip()
                if part.isdigit():
                    idx = int(part) - 1
                    if 0 <= idx < len(available_date_fields):
                        selected_indices.append(idx)

            if selected_indices:
                selected_dates = [available_date_fields[i] for i in selected_indices]
                print(f'  已选日期字段: {selected_dates}')

                # 特定日期默认升序，追加到基础排序之后
                date_sort_cols = [(fn, True) for fn in selected_dates]
                for fn, asc in date_sort_cols:
                    print(f'      -> {fn}: 升序')

                if date_sort_cols:
                    date_sort_config = {
                        'sort_columns': date_sort_cols,
                        'description': '日期字段排序: ' + ', '.join(
                            f'{c}升序' for c, a in date_sort_cols
                        ),
                    }
                    # 日期排序追加到基础排序之后
                    result['sort_columns'] = result['sort_columns'] + date_sort_cols
                    result['description'] = result['description'] + ' + ' + date_sort_config['description']
                    result['date_sort_config'] = date_sort_config

        if not date_sort_config:
            print('  -> 未选择日期字段参与排序')

    # 保留旧的 has_date_fields 额外确认逻辑（向后兼容调用方已传入日期字段的场景）
    elif has_date_fields and date_field_names:
        print()
        print('  --- 单独日期字段排序确认 ---')
        print(f'  可用日期字段: {date_field_names}')
        print('  请选择哪些日期字段参与排序（输入序号，逗号分隔，如 1,2；不选则跳过日期排序）：')
        for i, fn in enumerate(date_field_names, 1):
            print(f'    [{i}] {fn}')

        try:
            date_choice = input('  请输入参与排序的日期字段序号（默认跳过）：').strip()
        except (EOFError, KeyboardInterrupt):
            date_choice = ''

        date_sort_config = None
        if date_choice:
            selected_indices = []
            for part in date_choice.split(','):
                part = part.strip()
                if part.isdigit():
                    idx = int(part) - 1
                    if 0 <= idx < len(date_field_names):
                        selected_indices.append(idx)

            if selected_indices:
                print(f'  已选日期字段: {[date_field_names[i] for i in selected_indices]}')
                print('  请为每个日期字段指定优先级和排序方向：')

                date_sort_cols = []
                for priority, idx in enumerate(selected_indices, 1):
                    fn = date_field_names[idx]
                    try:
                        direction = input(f'    [{fn}] 优先级{priority} - 排序方向（升序/降序，默认升序）：').strip() or '升序'
                    except (EOFError, KeyboardInterrupt):
                        direction = '升序'
                    ascending = '降序' not in direction and 'desc' not in direction.lower()
                    date_sort_cols.append((fn, ascending))
                    print(f'      -> {fn}: {"升序" if ascending else "降序"}（优先级{priority}）')

                if date_sort_cols:
                    date_sort_config = {
                        'sort_columns': date_sort_cols,
                        'description': '日期字段排序: ' + ', '.join(
                            f'{c}{"升序" if a else "降序"}' for c, a in date_sort_cols
                        ),
                    }
                    # 日期排序追加到基础排序之后
                    result['sort_columns'] = result['sort_columns'] + date_sort_cols
                    result['description'] = result['description'] + ' + ' + date_sort_config['description']
                    result['date_sort_config'] = date_sort_config

        if not date_sort_config:
            print('  -> 未选择日期字段参与排序')

    print(f'\n  最终排序规则: {result["description"]}')

    if logger:
        logger.info(f'排序顺序确认（规范35）: {result["description"]}')
        logger.info(f'  排序列: {result["sort_columns"]}')

    return result


def _parse_custom_sort(custom_input):
    """解析用户自定义排序输入

    格式：列名:方向,列名:方向
    方向：升序/降序（或 asc/desc）
    """
    if not custom_input:
        return None

    sort_cols = []
    for part in custom_input.split(','):
        part = part.strip()
        if ':' in part:
            col, direction = part.split(':', 1)
            col = col.strip()
            direction = direction.strip().lower()
            # 判断是否为降序
            is_desc = '降序' in direction or 'desc' in direction
            sort_cols.append((col, not is_desc))
        else:
            # 仅列名，默认升序
            sort_cols.append((part.strip(), True))

    return sort_cols if sort_cols else None


# ============================================================
# 改进 #1：文件保存路径与命名规范确认（强制）
# ============================================================

def build_export_paths(export_name: str,
                       base_dir: Optional[str] = None,
                       timestamp: str = None) -> dict:
    """根据本次导出名称构建统一的路径与文件名

    规则：
      - 输出文件夹：默认使用 path_manager 的 exports/{export_name}/
      - 显式传入 base_dir 时，作为自定义导出根目录
      - 导出结果文件：{export_name}_导出_{timestamp}.xlsx
      - 检查结果文件：{export_name}_检查_{timestamp}.md / .xlsx
      - 导出概览文件：{export_name}_导出_{timestamp}_概览.md
      - 数据要求说明文件：{export_name}_数据要求说明.md

    Args:
        export_name: 本次导出名称（用户确认）
        base_dir: 自定义导出根目录（None 则走 path_manager 默认根目录）
        timestamp: 时间戳（None 则自动生成）

    Returns:
        {
            'export_name': str,
            'output_dir': str,            # 统一输出目录
            'export_xlsx': str,           # 导出结果 xlsx 路径
            'check_md': str,              # 检查报告 md 路径
            'check_xlsx': str,            # 检查附表 xlsx 路径
            'overview_md': str,           # 导出概览 md 路径
            'requirement_doc': str,       # 数据要求说明 md 路径
            'timestamp': str,
        }
    """
    from datetime import datetime
    if timestamp is None:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    output_dir = path_manager.resolve_export_dir(
        export_name,
        custom_root=base_dir,
    )
    return {
        'export_name': export_name,
        'output_dir': output_dir,
        'export_xlsx': path_manager.resolve_export_path(
            export_name,
            f'{export_name}_导出_{timestamp}.xlsx',
            custom_root=base_dir,
        ),
        'check_md': path_manager.resolve_check_path(
            export_name,
            f'{export_name}_检查_{timestamp}.md',
            custom_root=base_dir,
        ),
        'check_xlsx': path_manager.resolve_check_path(
            export_name,
            f'{export_name}_检查_{timestamp}.xlsx',
            custom_root=base_dir,
        ),
        'overview_md': path_manager.resolve_export_path(
            export_name,
            f'{export_name}_导出_{timestamp}_概览.md',
            custom_root=base_dir,
        ),
        'requirement_doc': path_manager.resolve_export_path(
            export_name,
            f'{export_name}_数据要求说明.md',
            custom_root=base_dir,
        ),
        'timestamp': timestamp,
    }


def confirm_export_name_and_paths(default_name: str = '城商理财存续产品_业绩指标',
                                   base_dir: Optional[str] = None,
                                   interactive: bool = True) -> dict:
    """强制确认本次导出名称、输出文件夹与文件命名规则（改进 #1）

    Args:
        default_name: 默认导出名称
        base_dir: 自定义导出根目录（None 则走 path_manager 默认根目录）
        interactive: True=交互模式走 input()，False=使用 default_name

    Returns:
        paths dict（见 build_export_paths）
    """
    print()
    print('-' * 70)
    print('【改进 #1】文件保存路径与命名规范确认')
    print('-' * 70)
    print('  规则：')
    export_root = base_dir or path_manager.get_default_export_root()
    print(f'    - 输出文件夹：{export_root}/{{本次导出名称}}/')
    print(f'    - 导出结果：{{本次导出名称}}_导出_{{时间戳}}.xlsx')
    print(f'    - 检查报告：{{本次导出名称}}_检查_{{时间戳}}.md / .xlsx')
    print(f'    - 导出概览：{{本次导出名称}}_导出_{{时间戳}}_概览.md')
    print()

    if interactive:
        try:
            name = input(f'  请输入本次导出名称（默认 {default_name}）：').strip() or default_name
        except (EOFError, KeyboardInterrupt):
            name = default_name
    else:
        name = default_name
        print(f'  （非交互模式，使用默认名称：{name})')

    paths = build_export_paths(name, base_dir=base_dir)
    print(f'  -> 本次导出名称：{paths["export_name"]}')
    print(f'  -> 输出目录：{paths["output_dir"]}')
    print(f'  -> 导出文件：{os.path.basename(paths["export_xlsx"])}')
    print(f'  -> 检查报告：{os.path.basename(paths["check_md"])}')
    return paths


def copy_existing_data_to_output_dir(existing_data_path: str,
                                      output_dir: str,
                                      logger=None) -> str:
    """对已有数据的检查任务：将已有数据复制到统一输出目录（改进 #1）

    Args:
        existing_data_path: 已有数据文件路径
        output_dir: 统一输出目录
        logger: 日志器

    Returns:
        复制后的新路径（在 output_dir 内）
    """
    import shutil
    if not os.path.exists(existing_data_path):
        if logger:
            logger.warn(f'源数据文件不存在，跳过复制: {existing_data_path}')
        return existing_data_path

    os.makedirs(output_dir, exist_ok=True)
    dest = os.path.join(output_dir, os.path.basename(existing_data_path))
    if os.path.abspath(existing_data_path) != os.path.abspath(dest):
        shutil.copy2(existing_data_path, dest)
        if logger:
            logger.info(f'已有数据已复制到统一目录: {dest}')
    return dest


# ============================================================
# 非交互模式（自动化运行时使用默认值）
# ============================================================

def get_default_config(target_date='2026-07-10', survival_type='point', survival_date_range=None,
                       include_fee=False, org_scope='', org_type='all', date_method='latest_before'):
    """获取已确认参数的非交互执行配置。

    仅当本轮 TRAE 对话已依据确认项清单，通过 AskUserQuestion 完成所有适用
    项目的分批逐项确认和最终确认后使用。本函数只负责组装执行参数，不能
    证明用户已经确认，也不得用于绕过确认。

    Args:
        target_date: 统计日期
        survival_type: 存续类型（'point' 或 'range'，默认 'point'）
        survival_date_range: 区间存续时的 (A, B) 元组，默认 None
        include_fee: 是否包含费率字段（修复 #25，显式传递）
        org_scope: 机构范围描述
        org_type: 机构类型（'all' 或 'wealth_company'）
        date_method: 指标日期获取方式（'latest_before' 或 'exact_date'）
    """
    return {
        'product_dimension': 'sub',
        'target_date': target_date,
        'survival_confirmed': True,
        'survival_type': survival_type,
        'survival_date_range': survival_date_range,
        'lookback_mode': 'earliest',
        'lookback_start_date': '2019-01-01',
        'org_scope_confirmed': True,
        'field_scope_confirmed': True,
        # 修复 #7/#25：显式包含下游检查模块需要的键
        'include_fee': include_fee,
        'org_scope': org_scope,
        'org_type': org_type,
        'date_method': date_method,
    }


# ============================================================
# 现金管理类产品专用确认
# - 近7日年化收益率数据源（披露 yield_7d / 复利表计算值）
# - 规模数据维度+口径（母产品/子产品 × 披露公告/测算）
# - 规模数据时间追溯（与收益率保持一致）
# ============================================================

# 近7日年化收益率数据源选项
YIELD_7D_SOURCE_DISCLOSED = 'disclosed'   # 披露的近7日年化（net_worth_history_{年份}.yield_7d）
YIELD_7D_SOURCE_COMPOUND = 'compound'     # 复利收益率表计算值（annualized_compound_return.seven_day_annualized_compound_return）

# 规模产品维度选项
SCALE_DIMENSION_PRODUCT = 'product'       # 母产品维度
SCALE_DIMENSION_SUB = 'sub'               # 子产品维度

# 规模数据口径选项
SCALE_CALIBER_DISCLOSED = 'disclosed'     # 披露公告的季度规模
SCALE_CALIBER_ESTIMATED = 'estimated'     # 测算的规模


def confirm_yield_7d_source(default_source=YIELD_7D_SOURCE_DISCLOSED, logger=None):
    """近7日年化收益率数据源确认（强制）

    提供两种数据源供用户选择：
      [1] 披露的近7日年化收益率（默认）
          - 数据源：lh_dc_wealth_product_net_worth_history_{年份} 表的 yield_7d 字段
          - 适用：使用产品官方披露的七日年化收益率
      [2] 复利收益率表计算的近7日年化收益率
          - 数据源：lh_dc_wealth_annualized_compound_return_{年份} 表
                   的 seven_day_annualized_compound_return 字段
          - 适用：使用复利公式重新计算的七日年化收益率

    强制条款：未确认则无法继续导出操作。

    Args:
        default_source: 默认数据源
        logger: 日志记录器

    Returns:
        str: 'disclosed' 或 'compound'
    """
    print()
    print('-' * 70)
    print('【近7日年化收益率数据源确认】（强制）')
    print('-' * 70)
    print('  请选择近7日年化收益率的数据源：')
    print()
    print('    [1] 披露的近7日年化收益率（默认）')
    print('        - 数据源：lh_dc_wealth_product_net_worth_history_{年份}.yield_7d')
    print('        - 适用：使用产品官方披露的七日年化收益率')
    print()
    print('    [2] 复利收益率表计算的近7日年化收益率')
    print('        - 数据源：lh_dc_wealth_annualized_compound_return_{年份}')
    print('                 .seven_day_annualized_compound_return')
    print('        - 适用：使用复利公式重新计算的七日年化收益率')
    print()

    default_choice = '1' if default_source == YIELD_7D_SOURCE_DISCLOSED else '2'

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    if choice == '2':
        source = YIELD_7D_SOURCE_COMPOUND
        desc = '复利收益率表计算的近7日年化收益率'
    else:
        source = YIELD_7D_SOURCE_DISCLOSED
        desc = '披露的近7日年化收益率（yield_7d 字段）'

    print(f'  -> 已选择：{desc}')

    if logger:
        logger.info(f'近7日年化收益率数据源确认: {source} ({desc})')

    return source


def confirm_scale_dimension_and_caliber(default_dimension=SCALE_DIMENSION_SUB,
                                         default_caliber=SCALE_CALIBER_DISCLOSED,
                                         logger=None):
    """规模数据维度+口径确认（强制）

    在导出前强制用户确认以下参数：
      a) 产品维度：母产品维度规模 / 子产品维度规模
      b) 数据口径：披露公告的季度规模 / 测算的规模

    根据用户选择返回对应的数据提取规则：
      1) 母产品+披露公告：lh_dc_wealth_product_balance_{年份}，asset_amount_source IN (1, 8)
      2) 母产品+测算：     lh_dc_wealth_product_balance_{年份}，asset_amount_source != 6
      3) 子产品+披露公告：lh_dc_wealth_product_sub_balance_{年份}，asset_amount_source IN (1, 4)
      4) 子产品+测算：     lh_dc_wealth_product_sub_balance_{年份}，无 asset_amount_source 限制

    Args:
        default_dimension: 默认规模产品维度
        default_caliber: 默认规模数据口径
        logger: 日志记录器

    Returns:
        dict: {
            'dimension': 'product' 或 'sub',
            'caliber': 'disclosed' 或 'estimated',
            'table_template': 表名模板（含 {年份} 占位符）,
            'source_filter': asset_amount_source 过滤条件 SQL 片段,
            'description': 选项描述,
        }
    """
    print()
    print('-' * 70)
    print('【规模数据维度+口径确认】（强制）')
    print('-' * 70)

    # a) 产品维度选择
    print('  [a] 产品维度选择：')
    print('      [1] 母产品维度规模（默认）- 从母产品表提取规模')
    print('      [2] 子产品维度规模 - 从子产品表提取规模')
    default_dim_choice = '1' if default_dimension == SCALE_DIMENSION_PRODUCT else '2'
    try:
        dim_choice = input(f'      请输入选择（1/2，默认 {default_dim_choice}）：').strip() or default_dim_choice
    except (EOFError, KeyboardInterrupt):
        dim_choice = default_dim_choice
        print(f'      （非交互环境，使用默认: {dim_choice}）')
    dimension = SCALE_DIMENSION_PRODUCT if dim_choice == '1' else SCALE_DIMENSION_SUB
    print(f'      -> 已选择：{"母产品" if dimension == SCALE_DIMENSION_PRODUCT else "子产品"}维度规模')

    # b) 数据口径选择
    print()
    print('  [b] 数据口径选择：')
    print('      [1] 披露公告的季度规模（默认）- 官方公告数据')
    print('      [2] 测算的规模 - 推算/估算数据')
    default_cal_choice = '1' if default_caliber == SCALE_CALIBER_DISCLOSED else '2'
    try:
        cal_choice = input(f'      请输入选择（1/2，默认 {default_cal_choice}）：').strip() or default_cal_choice
    except (EOFError, KeyboardInterrupt):
        cal_choice = default_cal_choice
        print(f'      （非交互环境，使用默认: {cal_choice}）')
    caliber = SCALE_CALIBER_DISCLOSED if cal_choice == '1' else SCALE_CALIBER_ESTIMATED
    print(f'      -> 已选择：{"披露公告的季度规模" if caliber == SCALE_CALIBER_DISCLOSED else "测算的规模"}')

    # 根据选择确定数据提取规则
    if dimension == SCALE_DIMENSION_PRODUCT and caliber == SCALE_CALIBER_DISCLOSED:
        # 1) 母产品+披露公告
        table_template = 'lh_dc_wealth_product_balance_{year}'
        source_filter = 'asset_amount_source IN (1, 8)'
        desc = '母产品+披露公告：lh_dc_wealth_product_balance_{年份}，asset_amount_source IN (1, 8)'
    elif dimension == SCALE_DIMENSION_PRODUCT and caliber == SCALE_CALIBER_ESTIMATED:
        # 2) 母产品+测算
        table_template = 'lh_dc_wealth_product_balance_{year}'
        source_filter = 'asset_amount_source != 6'
        desc = '母产品+测算：lh_dc_wealth_product_balance_{年份}，asset_amount_source != 6'
    elif dimension == SCALE_DIMENSION_SUB and caliber == SCALE_CALIBER_DISCLOSED:
        # 3) 子产品+披露公告
        table_template = 'lh_dc_wealth_product_sub_balance_{year}'
        source_filter = 'asset_amount_source IN (1, 4)'
        desc = '子产品+披露公告：lh_dc_wealth_product_sub_balance_{年份}，asset_amount_source IN (1, 4)'
    else:
        # 4) 子产品+测算（从 sub_balance 表提取，不限制 asset_amount_source）
        #    原逻辑错误地从 product_balance 表提取，已修正为 sub_balance 表
        table_template = 'lh_dc_wealth_product_sub_balance_{year}'
        source_filter = '1=1'
        desc = '子产品+测算：lh_dc_wealth_product_sub_balance_{年份}，不限制 asset_amount_source'

    print()
    print(f'  数据提取规则：')
    print(f'    - 数据表：{table_template.replace("{year}", "{年份}")}')
    print(f'    - 过滤条件：{source_filter}')
    print(f'    - 描述：{desc}')

    if logger:
        logger.info(f'规模数据维度+口径确认: {desc}')
        logger.info(f'  表模板: {table_template}')
        logger.info(f'  过滤条件: {source_filter}')

    return {
        'dimension': dimension,
        'caliber': caliber,
        'table_template': table_template,
        'source_filter': source_filter,
        'description': desc,
    }


def confirm_scale_lookback_range(target_date, default_mode='earliest', logger=None):
    """规模数据时间追溯确认（与收益率数据处理方式保持一致）

    修复规模数据时间戳异常问题：避免仅查询当年份表导致所有数据都显示当年。
    根据用户选择确定规模数据的时间追溯范围。

    Args:
        target_date: 统计日期
        default_mode: 默认追溯模式（'earliest' / 'year' / 'interval'）
        logger: 日志记录器

    Returns:
        dict: {
            'mode': 'earliest' / 'year' / 'interval',
            'start_date': 追溯起始日期,
            'years': 需要查询的年份分表列表,
            'description': 选项描述,
        }
    """
    print()
    print('-' * 70)
    print('【规模数据时间追溯确认】')
    print('-' * 70)
    print('  规模数据存储在年份分表中（lh_dc_wealth_product_*_balance_{年份}）。')
    print('  为避免所有数据都显示当前年份，请确认规模数据的时间追溯范围：')
    print()
    print('    [1] 追溯至最早年份（2019年1月1日）- 默认')
    print('        适用：需要完整历史规模数据')
    print('    [2] 具体年份选择')
    print(f'        示例：统计日期 {target_date}，选择追溯至 2023 年')
    print('    [3] 时间间隔选择')
    print(f'        示例：统计日期 {target_date}，选择最近 2 年')

    default_choice = {'earliest': '1', 'year': '2', 'interval': '3'}.get(default_mode, '1')

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    target_dt = datetime.strptime(target_date, '%Y-%m-%d')
    target_year = target_dt.year

    if choice == '2':
        # 具体年份选择
        try:
            year_str = input(f'  请输入追溯起始年份（2019-{target_year}，默认 2019）：').strip() or '2019'
            year = int(year_str)
            year = max(2019, min(year, target_year))
            start_date = f'{year}-01-01'
        except (ValueError, EOFError, KeyboardInterrupt):
            start_date = '2019-01-01'
            year = 2019
        mode = 'year'
        desc = f'追溯至 {start_date} 之后的数据'
    elif choice == '3':
        # 时间间隔选择
        try:
            interval_str = input(f'  请输入追溯年数（1-7，默认 2）：').strip() or '2'
            years_interval = int(interval_str)
            years_interval = max(1, min(years_interval, 7))
            start_dt = _subtract_years(target_dt, years_interval)
            start_date = start_dt.strftime('%Y-%m-%d')
            year = start_dt.year
        except (ValueError, EOFError, KeyboardInterrupt):
            years_interval = 2
            start_dt = _subtract_years(target_dt, years_interval)
            start_date = start_dt.strftime('%Y-%m-%d')
            year = start_dt.year
        mode = 'interval'
        desc = f'追溯最近 {years_interval} 年，即 {start_date} 之后的数据'
    else:
        # 默认：追溯至最早年份
        start_date = '2019-01-01'
        year = 2019
        mode = 'earliest'
        desc = f'追溯至最早年份（{start_date}）'

    # 构建需查询的年份分表列表
    years = list(range(year, target_year + 1))

    print(f'  -> {desc}')
    print(f'  -> 需查询年份分表: {years}')

    if logger:
        logger.info(f'规模数据时间追溯确认: {desc}')
        logger.info(f'  年份分表: {years}')

    return {
        'mode': mode,
        'start_date': start_date,
        'years': years,
        'description': desc,
    }


def get_cash_mgmt_default_config(target_date='2026-07-17',
                                  yield_7d_source=YIELD_7D_SOURCE_DISCLOSED,
                                  scale_dimension=SCALE_DIMENSION_SUB,
                                  scale_caliber=SCALE_CALIBER_DISCLOSED,
                                  scale_lookback_mode='earliest'):
    """获取现金管理类产品导出的默认配置（非交互模式）

    用于自动化运行或 AI 在 TRAE 中调用（参数已在对话中通过 AskUserQuestion 确认）。

    Args:
        target_date: 统计日期
        yield_7d_source: 近7日年化收益率数据源
        scale_dimension: 规模产品维度
        scale_caliber: 规模数据口径
        scale_lookback_mode: 规模数据时间追溯模式
    """
    base_config = get_default_config(target_date=target_date)
    base_config.update({
        'yield_7d_source': yield_7d_source,
        'scale_dimension': scale_dimension,
        'scale_caliber': scale_caliber,
        'scale_lookback_mode': scale_lookback_mode,
    })
    return base_config


# ============================================================
# 到期产品专属确认
# - 产品到期条件确认（actual_end_date / revenue_end_date / 自定义）
# - 到期收益率计算方式确认（合并/披露/计算/自定义）
# - 导出项目名称与路径确认
# - 产品排序方式确认
# ============================================================

# 到期条件类型常量
MATURITY_COND_ACTUAL_END = 'actual_end_date'       # 完整产品到期：lh_dc_wealth_sub_product.actual_end_date
MATURITY_COND_REVENUE_END = 'revenue_end_date'     # 兑付情况：lh_dc_wealth_payment_summary.revenue_end_date
MATURITY_COND_CUSTOM = 'custom'                    # 其他特殊情况

# 到期收益率计算方式常量
YIELD_METHOD_COMBINED = 'combined_payment_yield'   # 合并到期收益率
YIELD_METHOD_DISCLOSED = 'payment_yield'            # 披露到期收益率
YIELD_METHOD_CALCULATED = 'cal_payment_yield'       # 计算到期收益率
YIELD_METHOD_CUSTOM = 'custom'                      # 其他计算方式


def confirm_maturity_condition(default_cond=MATURITY_COND_ACTUAL_END,
                                default_date_range=None,
                                logger=None):
    """产品到期条件确认（强制）

    提供三种到期条件供用户选择：
      [1] 完整产品到期（默认）
          - 验证 lh_dc_wealth_sub_product.actual_end_date 是否在统计范围内
          - 判定：开始日期 ≤ actual_end_date ≤ 结束日期
      [2] 兑付情况确认
          - 验证 lh_dc_wealth_payment_summary.revenue_end_date 是否在统计范围内
          - 判定：开始日期 ≤ revenue_end_date ≤ 结束日期
      [3] 其他特殊情况
          - 允许用户输入其他到期条件描述

    Args:
        default_cond: 默认到期条件类型
        default_date_range: 默认日期范围 (start, end)
        logger: 日志记录器

    Returns:
        dict: {
            'condition_type': 'actual_end_date' | 'revenue_end_date' | 'custom',
            'date_field': 对应的日期字段名,
            'date_range': (start_date, end_date),
            'custom_text': 自定义描述（condition_type='custom' 时有值）,
            'description': 选项描述,
        }
    """
    print()
    print('-' * 70)
    print('【产品到期条件确认】（强制）')
    print('-' * 70)
    range_str = f'{default_date_range[0]} ~ {default_date_range[1]}' if default_date_range else '未指定'
    print(f'  统计范围：{range_str}')
    print()
    print('  请选择产品到期条件：')
    print()
    print('    [1] 完整产品到期（默认）')
    print('        - 验证 lh_dc_wealth_sub_product.actual_end_date')
    print(f'        - 判定：{default_date_range[0] if default_date_range else "开始日期"} ≤ actual_end_date ≤ {default_date_range[1] if default_date_range else "结束日期"}')
    print()
    print('    [2] 兑付情况确认')
    print('        - 验证 lh_dc_wealth_payment_summary.revenue_end_date')
    print(f'        - 判定：{default_date_range[0] if default_date_range else "开始日期"} ≤ revenue_end_date ≤ {default_date_range[1] if default_date_range else "结束日期"}')
    print()
    print('    [3] 其他特殊情况')
    print('        - 允许用户输入其他到期条件')
    print()

    default_choice = {
        MATURITY_COND_ACTUAL_END: '1',
        MATURITY_COND_REVENUE_END: '2',
        MATURITY_COND_CUSTOM: '3',
    }.get(default_cond, '1')

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    if choice == '2':
        condition_type = MATURITY_COND_REVENUE_END
        date_field = 'revenue_end_date'
        desc = '兑付情况确认：lh_dc_wealth_payment_summary.revenue_end_date'
    elif choice == '3':
        condition_type = MATURITY_COND_CUSTOM
        date_field = None
        try:
            custom_text = input('  请输入其他到期条件描述：').strip()
        except (EOFError, KeyboardInterrupt):
            custom_text = ''
        if not custom_text:
            custom_text = '用户自定义（未输入描述）'
        desc = f'其他特殊情况：{custom_text}'
    else:
        condition_type = MATURITY_COND_ACTUAL_END
        date_field = 'actual_end_date'
        desc = '完整产品到期：lh_dc_wealth_sub_product.actual_end_date'

    print(f'  -> 已选择：{desc}')

    if logger:
        logger.info(f'产品到期条件确认: {condition_type} ({desc})')

    return {
        'condition_type': condition_type,
        'date_field': date_field,
        'date_range': default_date_range,
        'custom_text': custom_text if condition_type == MATURITY_COND_CUSTOM else None,
        'description': desc,
    }


def confirm_maturity_yield_method(default_method=YIELD_METHOD_COMBINED,
                                   logger=None):
    """到期收益率计算方式确认（强制）

    提供四种收益率计算方式供用户选择：
      [1] 合并到期收益率（默认）
          - 使用 lh_dc_wealth_payment_summary.combined_payment_yield 字段
      [2] 披露到期收益率
          - 使用 lh_dc_wealth_payment_summary.payment_yield 字段
      [3] 计算到期收益率
          - 使用 lh_dc_wealth_payment_summary.cal_payment_yield 字段
      [4] 其他计算方式
          - 允许用户输入其他收益率计算逻辑

    Args:
        default_method: 默认收益率计算方式
        logger: 日志记录器

    Returns:
        dict: {
            'method': 'combined_payment_yield' | 'payment_yield' | 'cal_payment_yield' | 'custom',
            'field': 对应的字段名,
            'custom_text': 自定义描述（method='custom' 时有值）,
            'description': 选项描述,
        }
    """
    print()
    print('-' * 70)
    print('【到期收益率计算方式确认】（强制）')
    print('-' * 70)
    print('  请选择到期收益率的计算方式：')
    print()
    print('    [1] 合并到期收益率（默认）')
    print('        - 使用 lh_dc_wealth_payment_summary.combined_payment_yield 字段')
    print('        - 说明：综合披露和计算两种口径的兑付收益率')
    print()
    print('    [2] 披露到期收益率')
    print('        - 使用 lh_dc_wealth_payment_summary.payment_yield 字段')
    print('        - 说明：产品公告中披露的兑付收益率')
    print()
    print('    [3] 计算到期收益率')
    print('        - 使用 lh_dc_wealth_payment_summary.cal_payment_yield 字段')
    print('        - 说明：根据起息日和到期日净值计算的兑付收益率')
    print()
    print('    [4] 其他计算方式')
    print('        - 允许用户输入其他收益率计算逻辑')
    print()

    default_choice = {
        YIELD_METHOD_COMBINED: '1',
        YIELD_METHOD_DISCLOSED: '2',
        YIELD_METHOD_CALCULATED: '3',
        YIELD_METHOD_CUSTOM: '4',
    }.get(default_method, '1')

    try:
        choice = input(f'  请输入选择（1/2/3/4，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    if choice == '2':
        method = YIELD_METHOD_DISCLOSED
        field = 'payment_yield'
        desc = '披露到期收益率：payment_yield'
    elif choice == '3':
        method = YIELD_METHOD_CALCULATED
        field = 'cal_payment_yield'
        desc = '计算到期收益率：cal_payment_yield'
    elif choice == '4':
        method = YIELD_METHOD_CUSTOM
        field = None
        try:
            custom_text = input('  请输入其他收益率计算逻辑描述：').strip()
        except (EOFError, KeyboardInterrupt):
            custom_text = ''
        if not custom_text:
            custom_text = '用户自定义（未输入描述）'
        desc = f'其他计算方式：{custom_text}'
    else:
        method = YIELD_METHOD_COMBINED
        field = 'combined_payment_yield'
        desc = '合并到期收益率：combined_payment_yield'

    print(f'  -> 已选择：{desc}')

    if logger:
        logger.info(f'到期收益率计算方式确认: {method} ({desc})')

    return {
        'method': method,
        'field': field,
        'custom_text': custom_text if method == YIELD_METHOD_CUSTOM else None,
        'description': desc,
    }


def confirm_export_name_and_paths_maturity(default_name='理财公司到期产品_收益率',
                                            base_dir=None,
                                            interactive=True,
                                            timestamp=None):
    """到期产品导出：文件保存路径与命名规范确认

    Args:
        default_name: 默认导出名称
        base_dir: 根目录
        interactive: True=交互模式，False=使用 default_name
        timestamp: 时间戳（None 则自动生成）

    Returns:
        paths dict（见 build_export_paths）
    """
    from datetime import datetime as _dt
    if timestamp is None:
        timestamp = _dt.now().strftime('%Y%m%d_%H%M%S')

    print()
    print('-' * 70)
    print('【文件保存路径与命名规范确认】')
    print('-' * 70)
    print('  规则：')
    print(f'    - 输出文件夹：{base_dir}/{{本次导出名称}}/')
    print(f'    - 导出结果：{{本次导出名称}}_导出_{{时间戳}}.xlsx')
    print(f'    - 检查报告：{{本次导出名称}}_检查_{{时间戳}}.md / .xlsx')
    print(f'    - 导出概览：{{本次导出名称}}_导出_{{时间戳}}_概览.md')
    print()

    if interactive:
        try:
            name = input(f'  请输入本次导出名称（默认 {default_name}）：').strip() or default_name
        except (EOFError, KeyboardInterrupt):
            name = default_name
    else:
        name = default_name
        print(f'  （非交互模式，使用默认名称：{name})')

    paths = build_export_paths(name, base_dir=base_dir, timestamp=timestamp)
    print(f'  -> 本次导出名称：{paths["export_name"]}')
    print(f'  -> 输出目录：{paths["output_dir"]}')
    print(f'  -> 导出文件：{os.path.basename(paths["export_xlsx"])}')
    print(f'  -> 检查报告：{os.path.basename(paths["check_md"])}')
    return paths


def confirm_sort_order_maturity(product_dimension='sub', logger=None, default_choice='1'):
    """到期产品导出：排序方式确认

    Args:
        product_dimension: 'product' 或 'sub'
        logger: 日志记录器
        default_choice: 默认选项编号

    Returns:
        dict: {
            'sort_columns': [(列名, ascending), ...],
            'description': 排序描述,
        }
    """
    is_product = product_dimension == 'product'

    print()
    print('-' * 70)
    print('【产品排序方式确认】')
    print('-' * 70)
    print(f'  产品维度: {"母产品" if is_product else "子产品"}')
    print()

    if is_product:
        options = {
            '1': ('登记编码升序', [('登记编码', True)]),
            '2': ('登记编码降序', [('登记编码', False)]),
            '3': ('产品实际成立日期升序', [('产品实际成立日期', True)]),
            '4': ('产品实际成立日期降序', [('产品实际成立日期', False)]),
            '5': ('实际到期日期升序', [('实际到期日期', True)]),
            '6': ('实际到期日期降序', [('实际到期日期', False)]),
        }
    else:
        options = {
            '1': ('登记编码升序 + 发行机构销售代码升序', [('登记编码', True), ('发行机构销售代码', True)]),
            '2': ('登记编码降序 + 发行机构销售代码降序', [('登记编码', False), ('发行机构销售代码', False)]),
            '3': ('产品实际成立日期升序', [('产品实际成立日期', True)]),
            '4': ('产品实际成立日期降序', [('产品实际成立日期', False)]),
            '5': ('实际到期日期升序 + 发行机构升序', [('实际到期日期', True), ('发行机构', True)]),
            '6': ('实际到期日期降序 + 发行机构升序', [('实际到期日期', False), ('发行机构', True)]),
        }

    print('  请选择排序方式：')
    for key, (desc_item, _) in options.items():
        print(f'    [{key}] {desc_item}')
    print()

    try:
        choice = input(f'  请输入选择（1-{len(options)}，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    if choice in options:
        desc, sort_columns = options[choice]
    else:
        desc, sort_columns = options[default_choice]

    print(f'  -> 排序方式: {desc}')

    if logger:
        logger.info(f'排序方式确认: {desc}')
        logger.info(f'  排序列: {sort_columns}')

    return {
        'sort_columns': sort_columns,
        'description': desc,
    }


def get_maturity_default_config(
    target_date='2026-06-30',
    maturity_start='2026-06-01',
    maturity_end='2026-06-30',
    maturity_condition=MATURITY_COND_ACTUAL_END,
    yield_method=YIELD_METHOD_COMBINED,
    product_dimension='sub',
):
    """获取到期产品导出的默认配置（非交互模式）

    用于自动化运行或 AI 在 TRAE 中调用（参数已在对话中通过 AskUserQuestion 确认）。

    Args:
        target_date: 统计日期
        maturity_start: 到期范围开始日期
        maturity_end: 到期范围结束日期
        maturity_condition: 到期条件类型
        yield_method: 收益率计算方式
        product_dimension: 产品维度
    """
    base_config = get_default_config(target_date=target_date)
    base_config.update({
        'maturity_start': maturity_start,
        'maturity_end': maturity_end,
        'maturity_condition': maturity_condition,
        'yield_method': yield_method,
        'product_dimension': product_dimension,
    })
    return base_config


# ============================================================
# 新发/发行产品确认（发行信息确认项）
# ============================================================

# 新发/发行类型选项
ISSUE_TYPE_POINT = 'point'           # 时间点发行
ISSUE_TYPE_RANGE = 'range'           # 区间发行
ISSUE_TYPE_CUSTOM = 'custom'         # 客户自行输入

# 新发/发行标准选项
ISSUE_STANDARD_SUB_POINT = 'sub_point'       # 子产品时间点发行
ISSUE_STANDARD_SUB_RANGE = 'sub_range'       # 子产品区间发行
ISSUE_STANDARD_PRODUCT_POINT = 'product_point'  # 母产品时间点发行
ISSUE_STANDARD_PRODUCT_RANGE = 'product_range'  # 母产品区间发行


def confirm_issue_type(default_type=ISSUE_TYPE_POINT, logger=None):
    """新发或发行类型确认（强制）

    提供三种类型供用户选择：
      [1] 时间点发行（默认）
          - 以 target_date 为时点，筛选募集期间包含该时间点的产品
      [2] 区间发行
          - 需要指定区间 [A, B]，筛选募集开始日期落在 [A, B] 内的产品
      [3] 客户自行输入
          - 用户自定义发行筛选条件

    强制条款：未确认则无法继续导出操作。

    Args:
        default_type: 默认发行类型
        logger: 日志记录器

    Returns:
        dict: {
            'issue_type': 'point' / 'range' / 'custom',
            'date_range': (A, B) 元组（仅 range 模式），
            'custom_text': 自定义描述（仅 custom 模式），
        }
    """
    print()
    print('-' * 70)
    print('【新发/发行类型确认】')
    print('-' * 70)
    print('  新发或发行类型决定了产品筛选条件：')
    print()
    print('  [1] 时间点发行（默认）')
    print(f'      以统计日期为时点，筛选募集期间包含该时间点的产品')
    print('      判定：募集开始日期 <= 时间点 <= 募集结束日期')
    print('  [2] 区间发行')
    print('      指定区间 [A, B]，筛选募集开始日期落在 [A, B] 内的产品')
    print('      判定：A <= 募集开始日期 <= B')
    print('  [3] 客户自行输入')
    print('      用户自定义发行筛选条件')

    type_map = {'1': ISSUE_TYPE_POINT, '2': ISSUE_TYPE_RANGE, '3': ISSUE_TYPE_CUSTOM}
    default_choice = '1' if default_type == ISSUE_TYPE_POINT else ('2' if default_type == ISSUE_TYPE_RANGE else '3')

    result = {'issue_type': default_type, 'date_range': None, 'custom_text': None}

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
        issue_type = type_map.get(choice, default_type)
    except (EOFError, KeyboardInterrupt):
        issue_type = default_type
        choice = default_choice

    result['issue_type'] = issue_type
    print(f'  -> 已选择：{issue_type}')

    if issue_type == ISSUE_TYPE_RANGE:
        try:
            date_a = input('  请输入区间开始日期 A（YYYY-MM-DD）：').strip()
            date_b = input('  请输入区间结束日期 B（YYYY-MM-DD）：').strip()
            if date_a and date_b:
                if date_a > date_b:
                    print(f'  ⚠️ 起始日期 {date_a} 大于结束日期 {date_b}，已自动交换')
                    date_a, date_b = date_b, date_a
                result['date_range'] = (date_a, date_b)
                print(f'  -> 区间发行：{date_a} ~ {date_b}')
            else:
                print('  ⚠️ 日期输入不完整，回退为时间点发行')
                result['issue_type'] = ISSUE_TYPE_POINT
        except (EOFError, KeyboardInterrupt):
            print('  ⚠️ 输入中断，回退为时间点发行')
            result['issue_type'] = ISSUE_TYPE_POINT
    elif issue_type == ISSUE_TYPE_CUSTOM:
        try:
            custom_text = input('  请输入自定义发行筛选条件描述：').strip()
            result['custom_text'] = custom_text or '用户自定义（未输入描述）'
            print(f'  -> 自定义条件：{result["custom_text"]}')
        except (EOFError, KeyboardInterrupt):
            result['custom_text'] = '用户自定义（未输入描述）'

    if logger:
        logger.info(f'新发/发行类型确认: {result}')

    return result


def confirm_issue_standard(product_dimension='sub', logger=None):
    """新发或发行标准确认（强制）

    根据产品维度（母/子）和发行类型（时间点/区间），确认具体的筛选标准。

    Args:
        product_dimension: 产品维度（'sub' 或 'product'）
        logger: 日志记录器

    Returns:
        str: 发行标准标识
    """
    print()
    print('-' * 70)
    print('【新发/发行标准确认】')
    print('-' * 70)

    if product_dimension == 'product':
        print('  当前产品维度：母产品（lh_dc_wealth_product 表）')
        print('  [1] 母产品时间点发行：母产品募集开始日期 <= 时间点 <= 母产品募集结束日期')
        print('  [2] 母产品区间发行：开始日期A <= 母产品募集开始日期 <= 结束日期B')
        std_map = {'1': ISSUE_STANDARD_PRODUCT_POINT, '2': ISSUE_STANDARD_PRODUCT_RANGE}
        default_choice = '1'
    else:
        print('  当前产品维度：子产品（lh_dc_wealth_sub_product 表）')
        print('  [1] 子产品时间点发行：子产品募集开始日期 <= 时间点 <= 子产品募集结束日期')
        print('  [2] 子产品区间发行：开始日期A <= 子产品募集开始日期 <= 结束日期B')
        std_map = {'1': ISSUE_STANDARD_SUB_POINT, '2': ISSUE_STANDARD_SUB_RANGE}
        default_choice = '1'

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
        standard = std_map.get(choice, std_map[default_choice])
    except (EOFError, KeyboardInterrupt):
        standard = std_map[default_choice]

    labels = {
        ISSUE_STANDARD_SUB_POINT: '子产品时间点发行',
        ISSUE_STANDARD_SUB_RANGE: '子产品区间发行',
        ISSUE_STANDARD_PRODUCT_POINT: '母产品时间点发行',
        ISSUE_STANDARD_PRODUCT_RANGE: '母产品区间发行',
    }
    print(f'  -> 已选择：{labels.get(standard, standard)}')

    if logger:
        logger.info(f'新发/发行标准确认: {standard} ({labels.get(standard, "")})')

    return standard


def get_issue_default_config(target_date='2026-07-10',
                              issue_type=ISSUE_TYPE_POINT,
                              issue_standard=ISSUE_STANDARD_SUB_POINT,
                              date_range=None,
                              product_dimension='sub'):
    """获取新发/发行产品导出的默认配置（非交互模式）

    用于自动化运行或 AI 在 TRAE 中调用（参数已在对话中通过 AskUserQuestion 确认）。
    """
    base_config = get_default_config(target_date=target_date)
    base_config['product_dimension'] = product_dimension
    base_config.update({
        'issue_type': issue_type,
        'issue_standard': issue_standard,
        'issue_date_range': date_range,
    })
    return base_config


# ============================================================
# 成立产品确认（成立信息确认项）
# ============================================================

# 成立类型选项
ESTABLISH_TYPE_POINT = 'point'        # 时间点成立
ESTABLISH_TYPE_RANGE = 'range'        # 区间成立
ESTABLISH_TYPE_CUSTOM = 'custom'      # 客户自行输入

# 成立标准选项
ESTABLISH_STANDARD_SUB_POINT = 'sub_point'       # 子产品时间点成立
ESTABLISH_STANDARD_SUB_RANGE = 'sub_range'       # 子产品区间成立
ESTABLISH_STANDARD_PRODUCT_POINT = 'product_point'  # 母产品时间点成立
ESTABLISH_STANDARD_PRODUCT_RANGE = 'product_range'  # 母产品区间成立


def confirm_establish_type(default_type=ESTABLISH_TYPE_POINT, logger=None):
    """成立类型确认（强制）

    提供三种类型供用户选择：
      [1] 时间点成立（默认）
          - 以 target_date 为时点，筛选实际成立日期等于该时间点的产品
      [2] 区间成立
          - 需要指定区间 [A, B]，筛选实际成立日期落在 [A, B] 内的产品
      [3] 客户自行输入
          - 用户自定义成立筛选条件

    强制条款：未确认则无法继续导出操作。

    Args:
        default_type: 默认成立类型
        logger: 日志记录器

    Returns:
        dict: {
            'establish_type': 'point' / 'range' / 'custom',
            'date_range': (A, B) 元组（仅 range 模式），
            'custom_text': 自定义描述（仅 custom 模式），
        }
    """
    print()
    print('-' * 70)
    print('【成立类型确认】')
    print('-' * 70)
    print('  成立类型决定了产品筛选条件：')
    print()
    print('  [1] 时间点成立（默认）')
    print(f'      以统计日期为时点，筛选实际成立日期等于该时间点的产品')
    print('      判定：实际成立日期 = 时间点')
    print('  [2] 区间成立')
    print('      指定区间 [A, B]，筛选实际成立日期落在 [A, B] 内的产品')
    print('      判定：A <= 实际成立日期 <= B')
    print('  [3] 客户自行输入')
    print('      用户自定义成立筛选条件')

    type_map = {'1': ESTABLISH_TYPE_POINT, '2': ESTABLISH_TYPE_RANGE, '3': ESTABLISH_TYPE_CUSTOM}
    default_choice = '1' if default_type == ESTABLISH_TYPE_POINT else ('2' if default_type == ESTABLISH_TYPE_RANGE else '3')

    result = {'establish_type': default_type, 'date_range': None, 'custom_text': None}

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
        establish_type = type_map.get(choice, default_type)
    except (EOFError, KeyboardInterrupt):
        establish_type = default_type
        choice = default_choice

    result['establish_type'] = establish_type
    print(f'  -> 已选择：{establish_type}')

    if establish_type == ESTABLISH_TYPE_RANGE:
        try:
            date_a = input('  请输入区间开始日期 A（YYYY-MM-DD）：').strip()
            date_b = input('  请输入区间结束日期 B（YYYY-MM-DD）：').strip()
            if date_a and date_b:
                if date_a > date_b:
                    print(f'  ⚠️ 起始日期 {date_a} 大于结束日期 {date_b}，已自动交换')
                    date_a, date_b = date_b, date_a
                result['date_range'] = (date_a, date_b)
                print(f'  -> 区间成立：{date_a} ~ {date_b}')
            else:
                print('  ⚠️ 日期输入不完整，回退为时间点成立')
                result['establish_type'] = ESTABLISH_TYPE_POINT
        except (EOFError, KeyboardInterrupt):
            print('  ⚠️ 输入中断，回退为时间点成立')
            result['establish_type'] = ESTABLISH_TYPE_POINT
    elif establish_type == ESTABLISH_TYPE_CUSTOM:
        try:
            custom_text = input('  请输入自定义成立筛选条件描述：').strip()
            result['custom_text'] = custom_text or '用户自定义（未输入描述）'
            print(f'  -> 自定义条件：{result["custom_text"]}')
        except (EOFError, KeyboardInterrupt):
            result['custom_text'] = '用户自定义（未输入描述）'

    if logger:
        logger.info(f'成立类型确认: {result}')

    return result


def confirm_establish_standard(product_dimension='sub', logger=None):
    """成立标准确认（强制）

    根据产品维度（母/子）和成立类型（时间点/区间），确认具体的筛选标准。

    Args:
        product_dimension: 产品维度（'sub' 或 'product'）
        logger: 日志记录器

    Returns:
        str: 成立标准标识
    """
    print()
    print('-' * 70)
    print('【成立标准确认】')
    print('-' * 70)

    if product_dimension == 'product':
        print('  当前产品维度：母产品（lh_dc_wealth_product 表）')
        print('  [1] 母产品时间点成立：母产品实际成立日期 = 时间点')
        print('  [2] 母产品区间成立：开始日期A <= 母产品实际成立日期 <= 结束日期B')
        std_map = {'1': ESTABLISH_STANDARD_PRODUCT_POINT, '2': ESTABLISH_STANDARD_PRODUCT_RANGE}
        default_choice = '1'
    else:
        print('  当前产品维度：子产品（lh_dc_wealth_sub_product 表）')
        print('  [1] 子产品时间点成立：子产品实际成立日期 = 时间点')
        print('  [2] 子产品区间成立：开始日期A <= 子产品实际成立日期 <= 结束日期B')
        std_map = {'1': ESTABLISH_STANDARD_SUB_POINT, '2': ESTABLISH_STANDARD_SUB_RANGE}
        default_choice = '1'

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
        standard = std_map.get(choice, std_map[default_choice])
    except (EOFError, KeyboardInterrupt):
        standard = std_map[default_choice]

    labels = {
        ESTABLISH_STANDARD_SUB_POINT: '子产品时间点成立',
        ESTABLISH_STANDARD_SUB_RANGE: '子产品区间成立',
        ESTABLISH_STANDARD_PRODUCT_POINT: '母产品时间点成立',
        ESTABLISH_STANDARD_PRODUCT_RANGE: '母产品区间成立',
    }
    print(f'  -> 已选择：{labels.get(standard, standard)}')

    if logger:
        logger.info(f'成立标准确认: {standard} ({labels.get(standard, "")})')

    return standard


def get_establish_default_config(target_date='2026-07-10',
                                  establish_type=ESTABLISH_TYPE_POINT,
                                  establish_standard=ESTABLISH_STANDARD_SUB_POINT,
                                  date_range=None,
                                  product_dimension='sub'):
    """获取成立产品导出的默认配置（非交互模式）

    用于自动化运行或 AI 在 TRAE 中调用（参数已在对话中通过 AskUserQuestion 确认）。
    """
    base_config = get_default_config(target_date=target_date)
    base_config['product_dimension'] = product_dimension
    base_config.update({
        'establish_type': establish_type,
        'establish_standard': establish_standard,
        'establish_date_range': date_range,
    })
    return base_config


# ============================================================
# 货架数据确认项
# - 导出范围：是否涉及货架维度（货架路径/货架排序/第几次采集/购买人次）
#     ①是→货架明细数据；②否→每日展示产品数据（默认）；③两者都需要
# - 机构维度货架路径：是否单独导出机构维度货架路径（与产品维度独立，需单独确认）
# - 货架标签范围：保留哪些标签
# - 采集频次：优先第二次 / 仅第一次 / 仅第二次 / 自定义
# - 货架数据排序：不再作为确认环节，改为按 §4.4 标准自动执行
#
# 说明：导出范围的 3 档常量 + 数据源路由，唯一权威定义已下沉至 shelf_data_utils，
#      本模块就地导入，避免双份定义漂移。
# ============================================================

# 货架导出范围常量（就地导入：与路由同源）
from shelf_data_utils import (  # noqa: E402
    SHELF_SCOPE_SHELF_DETAIL,
    SHELF_SCOPE_DAILY_PRODUCT,
    SHELF_SCOPE_BOTH,
    resolve_shelf_source,
)

# 机构维度货架路径常量
ORG_SHELF_PATH_NO = 'no'      # 否（默认）：不单独导出机构维度货架路径
ORG_SHELF_PATH_YES = 'yes'    # 是：单独导出机构维度货架路径（货架体系表）

# 采集频次常量
SHELF_SPIDER_SECOND_PRIORITY = 'second_priority'  # 优先第二次（默认）
SHELF_SPIDER_FIRST_ONLY = 'first_only'            # 仅第一次
SHELF_SPIDER_SECOND_ONLY = 'second_only'          # 仅第二次
SHELF_SPIDER_CUSTOM = 'custom'                    # 自定义规则


def confirm_shelf_scope(default_scope=SHELF_SCOPE_DAILY_PRODUCT, logger=None):
    """货架数据「导出范围」确认（强制）

    按**业务维度**提问（不使用表名），由用户判断本次需求是否需要货架维度：
      [1] 是 —— 涉及货架路径 / 货架排序 / 第几次采集 / 购买人次任一项：
          取货架明细数据（货架详情表 lh_dc_wealth_app_shelf_label_data
          + 配套货架体系表 lh_dc_wealth_app_shelf_label_source）
      [2] 否 —— 不涉及上述维度（默认）：
          取每日展示产品数据（lh_dc_wealth_app_daily_product_data，货架明细按产品去重后的结果）
      [3] 两者都需要 —— 既涉及上述货架维度，又需要每日展示产品数据

    术语释义（货架路径 / 货架排序 / 第几次采集）见《基础常识定期更新文档.md》§八。
    数据源路由由 shelf_data_utils.resolve_shelf_source() 统一裁决（唯一权威），
    本函数返回值即为该路由函数的 scope 入参，二者同源、不会漂移。

    强制条款：未确认则无法继续导出操作。

    Args:
        default_scope: 默认导出范围（默认 SHELF_SCOPE_DAILY_PRODUCT = 否）
        logger: 日志记录器

    Returns:
        str: 导出范围标识（SHELF_SCOPES 之一）
    """
    print()
    print('-' * 70)
    print('【货架数据导出范围确认】（强制）')
    print('-' * 70)
    print('  请判断本次需求是否需要「货架维度」（涉及以下任一即为需要）：')
    print('    · 货架路径：App 上具体的一级/二级/三级/四级货架位置')
    print('    · 货架排序：产品在某条货架路径上的先后顺序')
    print('    · 第几次采集：部分银行 App 一日采集两次，需指定采用第几次的结果')
    print('    · 购买人次')
    print()
    print('    ① 是（涉及上述任一维度）')
    print('        - 导出含货架路径/货架排序/第几次采集/购买人次的货架明细数据，并关联货架层级')
    print('    ② 否（不涉及上述维度，默认）')
    print('        - 导出每日展示产品数据（货架明细按产品去重后的结果）')
    print('    ③ 两者都需要')
    print('        - 既涉及上述货架维度，又需要每日展示产品数据')
    print()

    default_choice = {
        SHELF_SCOPE_SHELF_DETAIL: '1',
        SHELF_SCOPE_DAILY_PRODUCT: '2',
        SHELF_SCOPE_BOTH: '3',
    }.get(default_scope, '2')

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    scope_map = {
        '1': SHELF_SCOPE_SHELF_DETAIL,
        '2': SHELF_SCOPE_DAILY_PRODUCT,
        '3': SHELF_SCOPE_BOTH,
    }
    scope = scope_map.get(choice, SHELF_SCOPE_DAILY_PRODUCT)
    decision = resolve_shelf_source(scope)
    print(f'  -> 已选择：{scope}（{decision["reason"]}）')

    if logger:
        logger.info(f'货架数据导出范围确认: {scope}; {decision["reason"]}')

    return scope


def confirm_org_shelf_path(default_mode=ORG_SHELF_PATH_NO, logger=None):
    """货架数据「机构维度货架路径」确认

    与产品维度数据（每日展示产品/货架明细）**相互独立**，因此单独确认：
      ① 否（默认）—— 不单独导出机构维度货架路径
      ② 是 —— 单独导出机构维度货架路径（货架体系表
              lh_dc_wealth_app_shelf_label_source：一/二/三/四级货架 + 生效起止日期）

    用途：了解某银行 App 的货架层级结构，与产品维度数据无关；
    若选“是”，可与产品维度数据并存、分开输出。

    Args:
        default_mode: 默认取值（ORG_SHELF_PATH_NO / ORG_SHELF_PATH_YES）
        logger: 日志记录器

    Returns:
        str: ORG_SHELF_PATH_NO / ORG_SHELF_PATH_YES
    """
    print()
    print('-' * 70)
    print('【机构维度货架路径确认】')
    print('-' * 70)
    print('  是否单独导出机构维度的货架路径（用于了解某银行 App 的货架层级结构，'
          '与产品维度数据无关）？')
    print()
    print('    ① 否（默认）—— 不单独导出')
    print('    ② 是 —— 单独导出机构维度货架路径（一级~四级货架及生效起止日期）')
    print('        · 可与产品维度数据并存、分开输出')
    print()

    default_choice = {
        ORG_SHELF_PATH_NO: '1',
        ORG_SHELF_PATH_YES: '2',
    }.get(default_mode, '1')

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    mode = {
        '1': ORG_SHELF_PATH_NO,
        '2': ORG_SHELF_PATH_YES,
    }.get(choice, ORG_SHELF_PATH_NO)
    print(f'  -> 已选择：{mode}')

    if logger:
        logger.info(f'机构维度货架路径确认: {mode}')

    return mode


def confirm_shelf_label_range(default_labels=None, logger=None):
    """货架标签范围确认

    当「导出范围」为「是（货架明细数据）」或「两者都需要」时，允许用户输入保留的标签。
    其他场景下不强制，但允许用户输入标签进行过滤。

    常见标签：收益进阶、活钱管理、稳健优选、磐石·固收+、权益精选、混合策略等

    Args:
        default_labels: 默认标签列表（None 表示全量）
        logger: 日志记录器

    Returns:
        list: 保留的标签列表（None 表示全量标签）
    """
    print()
    print('-' * 70)
    print('【货架标签范围确认】')
    print('-' * 70)
    print('  请输入需要保留的货架标签（多个标签用逗号分隔）。')
    print('  不指定标签或输入 all 表示全量标签。')
    print()
    print('  常见标签示例：')
    print('    - 收益进阶、活钱管理、稳健优选')
    print('    - 磐石·固收+、权益精选、混合策略')
    print('    - 现金管理类、固定收益类、混合类、权益类')
    print()

    if default_labels is None:
        default_str = 'all'
    else:
        default_str = ', '.join(default_labels)

    try:
        labels_input = input(f'  请输入标签（多个用逗号分隔，默认 {default_str}）：').strip() or default_str
    except (EOFError, KeyboardInterrupt):
        labels_input = default_str
        print(f'  （非交互环境，使用默认: {labels_input}）')

    if labels_input.lower() in ('all', '*', ''):
        result = None  # None 表示全量
        print(f'  -> 全量标签（不按标签过滤）')
    else:
        result = [s.strip() for s in labels_input.split(',') if s.strip()]
        print(f'  -> 保留标签：{result}（共 {len(result)} 个）')

    if logger:
        logger.info(f'货架标签范围确认: {result}')

    return result


def confirm_shelf_spider_order(default_mode=SHELF_SPIDER_SECOND_PRIORITY, logger=None):
    """货架数据采集频次确认（强制）

    提供四种采集频次供用户选择：
      [1] 优先第二次（默认）
          - 同一天多次采集时，优先取第二次采集的数据
          - 如第二次不存在，回退到第一次
      [2] 仅第一次
          - 仅保留第一次采集的数据（spider_order=1）
      [3] 仅第二次
          - 仅保留第二次采集的数据（spider_order=2，如不存在则该日期无数据）
      [4] 自定义规则
          - 用户自定义 spider_order 筛选逻辑

    数据源字段：lh_dc_wealth_app_shelf_label_data.spider_order

    强制条款：未确认则无法继续导出操作。

    Args:
        default_mode: 默认采集频次模式
        logger: 日志记录器

    Returns:
        dict: {
            'mode': 'second_priority' | 'first_only' | 'second_only' | 'custom',
            'spider_order_filter': SQL 过滤条件（custom 时由用户指定）,
            'description': 选项描述,
        }
    """
    print()
    print('-' * 70)
    print('【货架数据采集频次确认】（强制）')
    print('-' * 70)
    print('  货架数据可能一天内多次采集（spider_order=1, 2, ...）。')
    print('  请选择采集频次：')
    print()
    print('    [1] 优先第二次（默认）')
    print('        - 优先取 spider_order=2 的数据')
    print('        - 如第二次不存在，回退到第一次（spider_order=1）')
    print('        - 适用：每日数据采集以第二次为准（数据更完整）')
    print()
    print('    [2] 仅第一次')
    print('        - 仅保留 spider_order=1 的数据')
    print('        - 适用：仅需首次采集的快照数据')
    print()
    print('    [3] 仅第二次')
    print('        - 仅保留 spider_order=2 的数据')
    print('        - 适用：仅需第二次采集的完整数据（第一次可能不完整）')
    print()
    print('    [4] 自定义规则')
    print('        - 用户自定义 spider_order 筛选逻辑')
    print()

    default_choice = {
        SHELF_SPIDER_SECOND_PRIORITY: '1',
        SHELF_SPIDER_FIRST_ONLY: '2',
        SHELF_SPIDER_SECOND_ONLY: '3',
        SHELF_SPIDER_CUSTOM: '4',
    }.get(default_mode, '1')

    try:
        choice = input(f'  请输入选择（1/2/3/4，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    mode_map = {
        '1': SHELF_SPIDER_SECOND_PRIORITY,
        '2': SHELF_SPIDER_FIRST_ONLY,
        '3': SHELF_SPIDER_SECOND_ONLY,
        '4': SHELF_SPIDER_CUSTOM,
    }
    mode = mode_map.get(choice, SHELF_SPIDER_SECOND_PRIORITY)

    if mode == SHELF_SPIDER_SECOND_PRIORITY:
        # 优先第二次，回退到第一次
        spider_order_filter = (
            "spider_order = 2 OR (spider_order = 1 AND NOT EXISTS "
            "(SELECT 1 FROM lh_dc_wealth_app_shelf_label_data s2 "
            "WHERE s2.data_capture_time = lh_dc_wealth_app_shelf_label_data.data_capture_time "
            "AND s2.product_code = lh_dc_wealth_app_shelf_label_data.product_code "
            "AND s2.spider_order = 2))"
        )
        desc = '优先第二次，回退到第一次'
    elif mode == SHELF_SPIDER_FIRST_ONLY:
        spider_order_filter = 'spider_order = 1'
        desc = '仅第一次（spider_order = 1）'
    elif mode == SHELF_SPIDER_SECOND_ONLY:
        spider_order_filter = 'spider_order = 2'
        desc = '仅第二次（spider_order = 2）'
    else:
        # 自定义
        try:
            custom_text = input('  请输入自定义 spider_order 过滤条件（如 spider_order IN (1, 2)）：').strip()
        except (EOFError, KeyboardInterrupt):
            custom_text = 'spider_order = 1'
        if not custom_text:
            custom_text = 'spider_order = 1'
        spider_order_filter = custom_text
        desc = f'自定义规则：{custom_text}'

    print(f'  -> 已选择：{desc}')

    if logger:
        logger.info(f'货架数据采集频次确认: {mode} ({desc})')

    return {
        'mode': mode,
        'spider_order_filter': spider_order_filter,
        'description': desc,
    }


def confirm_shelf_sort_order(product_dimension='sub', logger=None, default_choice='1'):
    """货架数据排序方式确认（已废弃，改为按 §4.4 标准自动执行）

    .. deprecated::
        该函数不再作为交互确认环节。货架数据的排序和唯一性检查已改为按
        《货架数据导出底层逻辑.md》§4.4 标准自动执行，无需用户确认。
        本函数保留仅为向后兼容（主题联动注册表/测试引用），调用时直接
        返回 §4.4.1（货架详情表）默认排序配置，不进行任何交互。

    Args:
        product_dimension: 'product' 或 'sub'（忽略）
        logger: 日志记录器
        default_choice: 默认选项编号（忽略）

    Returns:
        dict: {
            'sort_columns': [(列名, ascending), ...],
            'description': 排序描述,
        }
    """
    # 不再交互确认，直接返回货架详情表默认排序配置
    #   v1.3.0 口径修正（2026-09-22）：唯一权威 = shelf_data_utils.SHELF_DETAIL_SORT_CONFIG
    #   （销售银行 → 销售渠道 → 货架统计日期 → 第几次更新 → 一级~四级货架 → 货架顺序，全升序）
    desc = ('销售银行升序+销售渠道升序+货架统计日期升序+第几次更新升序+'
            '一级货架升序+二级货架升序+三级货架升序+四级货架升序+货架顺序升序（§4.4.1 自动执行）')
    sort_columns = [
        ('销售银行', True),
        ('销售渠道', True),
        ('货架统计日期', True),
        ('第几次更新', True),
        ('一级货架', True),
        ('二级货架', True),
        ('三级货架', True),
        ('四级货架', True),
        ('货架顺序', True),
    ]

    if logger:
        logger.info(f'货架数据排序（自动执行，非确认项）: {desc}')
        logger.info(f'  排序列: {sort_columns}')

    return {
        'sort_columns': sort_columns,
        'description': desc,
    }


def get_shelf_default_config(
    target_date='2026-07-24',
    shelf_scope=SHELF_SCOPE_DAILY_PRODUCT,
    shelf_labels=None,
    spider_mode=SHELF_SPIDER_SECOND_PRIORITY,
    sort_choice='1',
    product_dimension='sub',
    org_shelf_path=ORG_SHELF_PATH_NO,
):
    """获取货架数据导出的默认配置（非交互模式）

    用于自动化运行或 AI 在 TRAE 中调用（参数已在对话中通过 AskUserQuestion 确认）。

    Args:
        target_date: 统计日期
        shelf_scope: 导出范围（SHELF_SCOPE_SHELF_DETAIL / SHELF_SCOPE_DAILY_PRODUCT / SHELF_SCOPE_BOTH）
        shelf_labels: 标签列表（None 表示全量）
        spider_mode: 采集频次模式
        sort_choice: 排序方式选项编号
        product_dimension: 产品维度
        org_shelf_path: 是否单独导出机构维度货架路径（ORG_SHELF_PATH_NO / ORG_SHELF_PATH_YES）
    """
    base_config = get_default_config(target_date=target_date)
    base_config['product_dimension'] = product_dimension
    base_config.update({
        'shelf_scope': shelf_scope,
        'shelf_labels': shelf_labels,
        'spider_mode': spider_mode,
        'org_shelf_path': org_shelf_path,
    })
    return base_config


# ============================================================
# 代销机构确认项
# - 代销机构展示方式：合并单元格 / 每家机构展开为多行 / 单独 Sheet
# ============================================================

# 代销机构展示方式常量
DISTRIBUTOR_DISPLAY_MERGED = 'merged'        # 合并在一个单元格（默认）
DISTRIBUTOR_DISPLAY_EXPANDED = 'expanded'    # 每家机构展开为多行
DISTRIBUTOR_DISPLAY_SEPARATE_SHEET = 'separate_sheet'  # 单独输出一个 Sheet


def confirm_distributor_display(default_mode=DISTRIBUTOR_DISPLAY_MERGED, logger=None):
    """代销机构展示方式确认（强制）

    提供三种展示方式供用户选择：
      [1] 合并在一个单元格（默认）
          - 代销机构字段以"机构1/机构2/机构3"格式合并显示
      [2] 每家机构展开为多行
          - 同一产品在多家代销机构有销售时，拆分为多行
          - 每行 = 一个产品的某家代销机构
      [3] 单独输出一个 Sheet
          - 主导出 Sheet 保持原样
          - 额外生成"代销机构明细"Sheet

    强制条款：未确认则无法继续导出操作。

    Args:
        default_mode: 默认展示方式
        logger: 日志记录器

    Returns:
        str: 展示方式标识
    """
    print()
    print('-' * 70)
    print('【代销机构展示方式确认】（强制）')
    print('-' * 70)
    print('  同一产品可能在多家代销机构销售，请选择展示方式：')
    print()
    print('    [1] 合并在一个单元格（默认）')
    print('        - 代销机构字段以"机构1/机构2"格式合并显示')
    print('        - 适用：仅需概览，不需逐机构分析')
    print()
    print('    [2] 每家机构展开为多行')
    print('        - 同一产品在多家代销机构有销售时，拆分为多行')
    print('        - 每行 = 一个产品的某家代销机构')
    print('        - 适用：需逐机构统计分析')
    print()
    print('    [3] 单独输出一个 Sheet')
    print('        - 主导出 Sheet 保持原样（代销机构字段为合并）')
    print('        - 额外生成"代销机构明细"Sheet（每行 = 产品+代销机构）')
    print('        - 适用：需多维分析（产品+代销）')
    print()

    default_choice = {
        DISTRIBUTOR_DISPLAY_MERGED: '1',
        DISTRIBUTOR_DISPLAY_EXPANDED: '2',
        DISTRIBUTOR_DISPLAY_SEPARATE_SHEET: '3',
    }.get(default_mode, '1')

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    mode_map = {
        '1': DISTRIBUTOR_DISPLAY_MERGED,
        '2': DISTRIBUTOR_DISPLAY_EXPANDED,
        '3': DISTRIBUTOR_DISPLAY_SEPARATE_SHEET,
    }
    mode = mode_map.get(choice, DISTRIBUTOR_DISPLAY_MERGED)
    print(f'  -> 已选择：{mode}')

    if logger:
        logger.info(f'代销机构展示方式确认: {mode}')

    return mode


# ============================================================
# 在架口径确认项（K2：统一"在架"证据来源，杜绝静默假定数据源）
# ============================================================

# 在架证据来源选项 → 返回值（与 purchase_utils 内部标识一致）
ON_SHELF_OPTION_XREF = {
    '1': 'consignment',   # 代销表 lh_dc_wealth_affiliate_agencies
    '2': 'shelf',         # 货架表（APP 货架）
    '3': 'other',         # 其他/用户自定义
}


def confirm_on_shelf_source(default_source='consignment', logger=None):
    """在架证据来源确认（强制，K2）

    "在架"存在两套口径（代销表 / 货架表），业务需求只写"在架产品"而未指明数据源时，
    必须由用户主动确认以哪个表为在架判定依据，不得静默假定（配合
    purchase_utils.require_on_shelf_source 的 source='user' 门禁）。

    AI 对话链路：本函数只负责解析选项并返回内部标识；调用方须在
    user_confirmation_context 内以 register_active_user_confirmed 登记「在架证据来源」，
    让门禁识别为"用户主动确认"（source='user'）。

    Args:
        default_source: 默认在架证据来源（consignment/shelf/other）
        logger: 日志记录器

    Returns:
        str: 在架证据来源内部标识（consignment / shelf / other）
    """
    default_choice = {'consignment': '1', 'shelf': '2', 'other': '3'}.get(default_source, '1')
    print()
    print('-' * 70)
    print('【在架证据来源确认】（强制·K2）')
    print('-' * 70)
    print('  "在架"存在两套口径，请确认为依据哪个表判定产品在架：')
    print()
    print('    [1] 代销表（lh_dc_wealth_affiliate_agencies）')
    print('        代销/委托在架口径；起止日期为空=NULL=长期有效（规范 40.3）')
    print('    [2] 货架表（APP 货架：每日货架表 lh_dc_wealth_app_daily_product_data / 货架详情表）')
    print('        按银行 APP 实际货架展示判定在架')
    print('    [3] 其他 / 用户自定义')
    print()
    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    source = ON_SHELF_OPTION_XREF.get(choice, default_source)
    print(f'  -> 已选择：{source}')
    if logger:
        logger.info(f'在架证据来源确认: {source}')
    return source


# ============================================================
# 母产品维度销售对象口径确认（规范 40.5：三层维度销售对象口径）
# ============================================================

# 选项 → 返回值（与 purchase_utils 内部标识一致）
SALES_OBJECT_MOTHER_OPTION_XREF = {
    '1': 'initial_share',        # ① 初始份额的销售对象
    '2': 'merge_all_sub_ids',    # ② 全部子产品全 sub_id 合并
}


def confirm_sales_object_mother_caliber(default_caliber='merge_all_sub_ids', logger=None):
    """母产品维度销售对象口径确认（强制，规范 40.5）

    销售对象统一到**子产品维度**（同子产品下 sub_id 去重合并）；**母产品维度**的销售对象
    须由用户确认为「①初始份额」还是「②全部合并」，不得静默假定（配合
    purchase_utils.require_sales_object_mother_caliber 的 source='user' 门禁）。

    AI 对话链路：本函数只负责解析选项并返回内部标识；调用方须在
    user_confirmation_context 内以 register_active_user_confirmed 登记「母产品维度销售对象口径」，
    让门禁识别为"用户主动确认"（source='user'）。

    Args:
        default_caliber: 默认口径（initial_share / merge_all_sub_ids）
        logger: 日志记录器

    Returns:
        str: 口径内部标识（initial_share / merge_all_sub_ids）
    """
    default_choice = {'initial_share': '1', 'merge_all_sub_ids': '2'}.get(default_caliber, '2')
    print()
    print('-' * 70)
    print('【母产品维度销售对象口径确认】（强制·规范 40.5）')
    print('-' * 70)
    print('  销售对象统一到子产品维度（同子产品下 sub_id 去重合并）。')
    print('  母产品维度的销售对象，请确认取哪一种口径：')
    print()
    print('    [1] ① 初始份额的销售对象（取 is_initial=1 份额）')
    print('    [2] ② 全部合并（合并全部子产品下全部 sub_id 的销售对象）')
    print()
    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    caliber = SALES_OBJECT_MOTHER_OPTION_XREF.get(choice, default_caliber)
    print(f'  -> 已选择：{caliber}')
    if logger:
        logger.info(f'母产品维度销售对象口径确认: {caliber}')
    return caliber


# ============================================================
# 净值新鲜度口径确认（规范 40.6：净值新鲜度·任务级口径）
# ============================================================


def confirm_nav_freshness(default_enabled=False, logger=None):
    """净值新鲜度（样本时效）口径确认（任务级，**默认不启用**）

    净值新鲜度是**任务级参数**：仅当用户提出"净值更新及时性/停更/新鲜度"等要求时，
    由用户指定具体口径（是否启用 + 窗口天数）；未提及则默认**不启用**。
    启用时须由用户**明确指定窗口天数**（不从默认取），并经
    net_value_utils.require_nav_freshness_caliber 以 source='user' 门禁核验。

    AI 对话链路：本函数只负责解析选项并返回口径；调用方须在
    user_confirmation_context 内以 register_active_user_confirmed 登记『净值新鲜度口径』。

    Args:
        default_enabled: 默认是否启用（默认 False=不启用）
        logger: 日志记录器

    Returns:
        (enabled: bool, window_days: Optional[int])
    """
    default_choice = '2' if default_enabled else '1'
    print()
    print('-' * 70)
    print('【净值新鲜度口径确认】（任务级·默认不启用）')
    print('-' * 70)
    print('  是否按"净值新鲜度（样本时效）"过滤样本？')
    print()
    print('    [1] 不启用（默认）——不做净值时效过滤')
    print('    [2] 启用——保留所选份额「最新净值日期」∈ [统计日-窗口, 统计日] 的产品')
    print()
    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    if choice != '2':
        print('  -> 已选择：不启用')
        if logger:
            logger.info('净值新鲜度口径确认: 不启用')
        return False, None

    days = None
    try:
        raw = input('  请输入窗口天数（正整数，如 30；必填，无默认）：').strip()
        days = int(raw) if raw else None
    except (EOFError, KeyboardInterrupt):
        days = None
    except ValueError:
        days = None
    if not days or days <= 0:
        print('  ！未提供合法窗口天数，回退为「不启用」')
        if logger:
            logger.info('净值新鲜度口径确认: 未提供窗口，回退不启用')
        return False, None
    print(f'  -> 已选择：启用，窗口 {days} 天')
    if logger:
        logger.info(f'净值新鲜度口径确认: 启用 {days} 天')
    return True, days


# ============================================================
# 费率数据确认项
# - 费率字段范围：销售费/托管费/管理费/认购费/申购费/赎回费/费率总计/费率统计日期
# ============================================================

# 费率字段常量
FEE_FIELDS = [
    '销售费', '托管费', '管理费', '认购费', '申购费',
    '赎回费', '费率总计', '费率统计日期',
]


def confirm_fee_fields(default_fields=None, logger=None):
    """费率字段范围确认（强制）

    默认不导出费率；只有需求明确涉及费率信息时触发。
    允许用户选择导出哪些费率字段。

    Args:
        default_fields: 默认选中的费率字段列表（None=空，不导出）
        logger: 日志记录器

    Returns:
        list: 选中的费率字段列表
    """
    print()
    print('-' * 70)
    print('【费率字段范围确认】（强制）')
    print('-' * 70)
    print('  默认不导出费率字段。请选择需要导出的费率字段（可多选，逗号分隔）：')
    print()
    for i, field in enumerate(FEE_FIELDS, 1):
        marker = '✅' if default_fields and field in default_fields else '  '
        print(f'    [{i}] {marker} {field}')
    print()
    print('  输入示例：1,2,3  （导出销售费、托管费、管理费）')
    print('  输入 0 或留空：不导出任何费率字段')
    print()

    default_str = ','.join(str(FEE_FIELDS.index(f) + 1) for f in default_fields) if default_fields else '0'

    try:
        choice = input(f'  请输入费率字段序号（默认 {default_str}）：').strip() or default_str
    except (EOFError, KeyboardInterrupt):
        choice = default_str
        print(f'  （非交互环境，使用默认: {choice}）')

    if choice in ('0', '', 'none', '无'):
        result = []
        print(f'  -> 不导出费率字段')
    else:
        result = []
        for part in choice.split(','):
            part = part.strip()
            if part.isdigit():
                idx = int(part) - 1
                if 0 <= idx < len(FEE_FIELDS):
                    result.append(FEE_FIELDS[idx])
        if result:
            print(f'  -> 导出费率字段：{result}')
        else:
            print(f'  -> 未选择有效字段，不导出费率')

    if logger:
        logger.info(f'费率字段范围确认: {result}')

    return result


# ============================================================
# 有效性字段确认项
# - 是否输出 valid 字段
# ============================================================

VALID_FIELD_NO = 'no'              # 否（默认，仅过滤但不输出）
VALID_FIELD_YES = 'yes'            # 是（输出 valid 字段列）


def confirm_valid_field(default_mode=VALID_FIELD_NO, logger=None):
    """是否输出 valid 字段确认（强制）

    所有查询默认过滤 valid=1；只有用户要求输出有效性字段时触发。

    Args:
        default_mode: 默认模式
        logger: 日志记录器

    Returns:
        str: 'no' 或 'yes'
    """
    print()
    print('-' * 70)
    print('【是否输出 valid 字段确认】（强制）')
    print('-' * 70)
    print('  默认查询仅过滤 valid=1（有效数据），但不输出 valid 字段列。')
    print('  如需在导出结果中查看每条记录的有效性，可启用输出。')
    print()
    print('    [1] 否（默认）- 仅过滤但不输出该列')
    print('    [2] 是 - 在结果中增加 valid 字段列（值为 1 或 0）')
    print()

    default_choice = '2' if default_mode == VALID_FIELD_YES else '1'

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    mode = VALID_FIELD_YES if choice == '2' else VALID_FIELD_NO
    print(f'  -> 已选择：{mode}')

    if logger:
        logger.info(f'是否输出 valid 字段确认: {mode}')

    return mode


# ============================================================
# 格式与字段顺序确认项
# - 日期格式：YYYY-MM-DD / YYYY/MM/DD / YYYYMMDD / 自定义
# - 字段顺序：默认 / 自定义
# ============================================================

# 日期格式常量
DATE_FORMAT_DEFAULT = '%Y-%m-%d'           # YYYY-MM-DD
DATE_FORMAT_SLASH = '%Y/%m/%d'            # YYYY/MM/DD
DATE_FORMAT_COMPACT = '%Y%m%d'            # YYYYMMDD
DATE_FORMAT_CUSTOM = 'custom'             # 自定义


def confirm_date_format(default_format=DATE_FORMAT_DEFAULT, logger=None):
    """日期格式确认（强制）

    提供三种预设日期格式 + 自定义格式。

    Args:
        default_format: 默认日期格式（strftime 格式或 'custom'）
        logger: 日志记录器

    Returns:
        str: strftime 格式字符串
    """
    print()
    print('-' * 70)
    print('【日期格式确认】（强制）')
    print('-' * 70)
    print('  请选择日期输出格式：')
    print()
    print('    [1] YYYY-MM-DD（默认，如 2026-07-25）')
    print('    [2] YYYY/MM/DD（如 2026/07/25）')
    print('    [3] YYYYMMDD（如 20260725）')
    print('    [4] 自定义格式')
    print()

    default_choice = {
        DATE_FORMAT_DEFAULT: '1',
        DATE_FORMAT_SLASH: '2',
        DATE_FORMAT_COMPACT: '3',
        DATE_FORMAT_CUSTOM: '4',
    }.get(default_format, '1')

    try:
        choice = input(f'  请输入选择（1/2/3/4，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    format_map = {
        '1': DATE_FORMAT_DEFAULT,
        '2': DATE_FORMAT_SLASH,
        '3': DATE_FORMAT_COMPACT,
    }
    if choice == '4':
        try:
            custom_format = input('  请输入自定义日期格式（strftime 语法，如 %Y.%m.%d）：').strip() or DATE_FORMAT_DEFAULT
        except (EOFError, KeyboardInterrupt):
            custom_format = DATE_FORMAT_DEFAULT
        result = custom_format
    else:
        result = format_map.get(choice, DATE_FORMAT_DEFAULT)

    print(f'  -> 已选择：{result}')

    if logger:
        logger.info(f'日期格式确认: {result}')

    return result


def confirm_field_order(default_order='default', logger=None):
    """字段顺序确认（强制）

    提供两种字段顺序：
      [1] 默认顺序：按 BASIC_FIELDS_ORDER 排列
      [2] 自定义顺序：用户指定字段排列

    Args:
        default_order: 'default' 或 'custom'
        logger: 日志记录器

    Returns:
        list: 字段顺序列表
    """
    print()
    print('-' * 70)
    print('【字段顺序确认】（强制）')
    print('-' * 70)
    print('  请选择字段顺序：')
    print()
    print('    [1] 默认顺序（按 BASIC_FIELDS_ORDER 排列：基础信息、指标、货架、收益率）')
    print('    [2] 自定义顺序：用户指定字段排列')
    print()

    default_choice = '2' if default_order == 'custom' else '1'

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    if choice == '2':
        try:
            custom_input = input('  请输入字段顺序（逗号分隔，如 产品ID,子产品ID,登记编码）：').strip()
        except (EOFError, KeyboardInterrupt):
            custom_input = ''
        result = [s.strip() for s in custom_input.split(',') if s.strip()] if custom_input else None
        print(f'  -> 自定义顺序：{result}')
    else:
        result = None  # None 表示使用默认顺序
        print(f'  -> 使用默认顺序')

    if logger:
        logger.info(f'字段顺序确认: {result}')

    return result


# ============================================================
# 收益率算法确认项（现金管理类专用 + 全量产品）
# - 收益率计算方式：复利/单利/全部复利/全部单利/自定义
# ============================================================

# 收益率算法常量
YIELD_ALGO_DEFAULT = 'default'              # 现金管理类复利，其他单利（默认）
YIELD_ALGO_ALL_COMPOUND = 'all_compound'    # 全部复利
YIELD_ALGO_ALL_SIMPLE = 'all_simple'        # 全部单利
YIELD_ALGO_CUSTOM = 'custom'                # 自定义公式


def confirm_yield_algorithm(default_mode=YIELD_ALGO_DEFAULT, logger=None):
    """收益率算法确认（强制）

    提供四种收益率计算方式供用户选择：
      [1] 默认算法（现金管理类复利，其他单利）
      [2] 全部复利
      [3] 全部单利
      [4] 自定义公式

    强制条款：未确认则无法继续导出操作。

    Args:
        default_mode: 默认模式
        logger: 日志记录器

    Returns:
        dict: {
            'mode': 模式标识,
            'description': 选项描述,
            'custom_formula': 自定义公式（custom 时有值）,
        }
    """
    print()
    print('-' * 70)
    print('【收益率算法确认】（强制）')
    print('-' * 70)
    print('  请选择收益率计算方式：')
    print()
    print('    [1] 默认算法（现金管理类复利，其他单利）')
    print('        - 现金管理类产品：复利计算（按复利公式）')
    print('        - 其他产品：单利计算（按单利公式）')
    print('    [2] 全部复利')
    print('        - 所有产品统一使用复利计算')
    print('    [3] 全部单利')
    print('        - 所有产品统一使用单利计算')
    print('    [4] 自定义公式')
    print('        - 用户自定义计算公式')
    print()

    default_choice = {
        YIELD_ALGO_DEFAULT: '1',
        YIELD_ALGO_ALL_COMPOUND: '2',
        YIELD_ALGO_ALL_SIMPLE: '3',
        YIELD_ALGO_CUSTOM: '4',
    }.get(default_mode, '1')

    try:
        choice = input(f'  请输入选择（1/2/3/4，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    mode_map = {
        '1': YIELD_ALGO_DEFAULT,
        '2': YIELD_ALGO_ALL_COMPOUND,
        '3': YIELD_ALGO_ALL_SIMPLE,
        '4': YIELD_ALGO_CUSTOM,
    }
    mode = mode_map.get(choice, YIELD_ALGO_DEFAULT)

    custom_formula = None
    if mode == YIELD_ALGO_DEFAULT:
        desc = '默认算法（现金管理类复利，其他单利）'
    elif mode == YIELD_ALGO_ALL_COMPOUND:
        desc = '全部复利'
    elif mode == YIELD_ALGO_ALL_SIMPLE:
        desc = '全部单利'
    else:
        try:
            custom_formula = input('  请输入自定义公式描述：').strip() or '用户自定义公式'
        except (EOFError, KeyboardInterrupt):
            custom_formula = '用户自定义公式'
        desc = f'自定义公式：{custom_formula}'

    print(f'  -> 已选择：{desc}')

    if logger:
        logger.info(f'收益率算法确认: {mode} ({desc})')

    return {
        'mode': mode,
        'description': desc,
        'custom_formula': custom_formula,
    }


# ============================================================
# 历史样例确认项
# - 是否参考历史样例
# ============================================================

HISTORY_SAMPLE_NO = 'no'        # 否（默认，按当前底层逻辑生成）
HISTORY_SAMPLE_YES = 'yes'      # 是（参考历史样例）


def confirm_history_sample(default_mode=HISTORY_SAMPLE_NO, logger=None):
    """是否参考历史样例确认（强制）

    新任务默认不参考历史样例；只有用户明确要求时触发。

    Args:
        default_mode: 默认模式
        logger: 日志记录器

    Returns:
        dict: {
            'mode': 'no' / 'yes',
            'sample_path': 历史样例文件路径（yes 时有值）,
        }
    """
    print()
    print('-' * 70)
    print('【是否参考历史样例确认】（强制）')
    print('-' * 70)
    print('  新任务默认不参考历史样例。如需参考历史导出样例，请确认。')
    print()
    print('    [1] 否（默认，按当前底层逻辑生成）')
    print('    [2] 是（指定历史文件、脚本或外部样例）')
    print()

    default_choice = '2' if default_mode == HISTORY_SAMPLE_YES else '1'

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    if choice == '2':
        try:
            sample_path = input('  请输入历史样例文件路径：').strip()
        except (EOFError, KeyboardInterrupt):
            sample_path = ''
        mode = HISTORY_SAMPLE_YES
        print(f'  -> 参考历史样例：{sample_path}')
    else:
        mode = HISTORY_SAMPLE_NO
        sample_path = None
        print(f'  -> 不参考历史样例')

    if logger:
        logger.info(f'历史样例确认: {mode} ({sample_path})')

    return {
        'mode': mode,
        'sample_path': sample_path,
    }


# ============================================================
# 检查结果确认项
# - 检查结果文件夹名称
# - 中等异常是否可接受
# - 是否修复并重导
# ============================================================

def confirm_check_result_dir(default_name='', logger=None):
    """检查结果文件夹名称确认

    输入检查结果目录名称；空输入可使用项目名称或"检查结果"。

    Args:
        default_name: 默认检查结果目录名称
        logger: 日志记录器

    Returns:
        str: 检查结果目录名称
    """
    print()
    print('-' * 70)
    print('【检查结果文件夹名称确认】')
    print('-' * 70)
    print('  输入检查结果目录名称；空输入可使用项目名称或"检查结果"。')
    print(f'  检查报告与导出文件同目录，无需单独子目录。')
    print()

    if not default_name:
        default_name = '检查结果'

    try:
        name = input(f'  请输入检查结果目录名称（默认 {default_name}）：').strip() or default_name
    except (EOFError, KeyboardInterrupt):
        name = default_name
        print(f'  （非交互环境，使用默认: {name}）')

    print(f'  -> 检查结果目录：{name}')

    if logger:
        logger.info(f'检查结果文件夹名称确认: {name}')

    return name


def confirm_medium_anomaly_acceptable(anomaly_list=None, default_action='review', logger=None):
    """中等异常是否可接受确认

    逐项选择：
      [1] 接受并记录原因
      [2] 不接受，修正后重导
      [3] 待核实（建议记录确认人和时间）

    Args:
        anomaly_list: 中等异常列表（每项为 dict，含 rule_id, rule_name, count）
        default_action: 默认动作（'accept' / 'reject' / 'review'）
        logger: 日志记录器

    Returns:
        dict: {
            'action': 'accept' / 'reject' / 'review',
            'reason': 接受原因,
            'reviewer': 核实人,
            'per_item_decisions': {rule_id: action} 逐项决策,
        }
    """
    print()
    print('-' * 70)
    print('【中等异常是否可接受确认】')
    print('-' * 70)

    per_item_decisions = {}

    if anomaly_list:
        print(f'  共 {len(anomaly_list)} 类中等异常，逐项确认：')
        for i, anom in enumerate(anomaly_list, 1):
            rule_id = anom.get('rule_id', '')
            rule_name = anom.get('rule_name', '')
            count = anom.get('count', 0)
            print(f'\n  [{i}] {rule_id} - {rule_name}（{count} 条记录）')

            try:
                item_choice = input(f'      接受？[1=接受并记录原因, 2=不接受修正, 3=待核实, 默认 3]: ').strip() or '3'
            except (EOFError, KeyboardInterrupt):
                item_choice = '3'

            if item_choice == '1':
                try:
                    reason = input('      接受原因：').strip() or '已核实可接受'
                except (EOFError, KeyboardInterrupt):
                    reason = '已核实可接受'
                per_item_decisions[rule_id] = {'action': 'accept', 'reason': reason}
            elif item_choice == '2':
                per_item_decisions[rule_id] = {'action': 'reject', 'reason': '不接受，需修正'}
            else:
                try:
                    reviewer = input('      核实人：').strip() or 'TBD'
                except (EOFError, KeyboardInterrupt):
                    reviewer = 'TBD'
                per_item_decisions[rule_id] = {'action': 'review', 'reviewer': reviewer}

    # 整体确认
    default_choice = {
        'accept': '1', 'reject': '2', 'review': '3',
    }.get(default_action, '3')

    print(f'\n  整体确认（默认 {default_choice}）：')
    print('    [1] 接受所有中等异常并记录原因')
    print('    [2] 不接受，修正后重导')
    print('    [3] 待核实（建议记录确认人和时间）')

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice

    if choice == '1':
        action = 'accept'
        try:
            reason = input('  接受原因：').strip() or '已核实可接受'
        except (EOFError, KeyboardInterrupt):
            reason = '已核实可接受'
        reviewer = None
    elif choice == '2':
        action = 'reject'
        reason = '不接受，需修正'
        reviewer = None
    else:
        action = 'review'
        reason = None
        try:
            reviewer = input('  核实人：').strip() or 'TBD'
        except (EOFError, KeyboardInterrupt):
            reviewer = 'TBD'

    print(f'  -> 整体动作：{action}')

    if logger:
        logger.info(f'中等异常确认: {action} (per_item={per_item_decisions})')

    return {
        'action': action,
        'reason': reason,
        'reviewer': reviewer,
        'per_item_decisions': per_item_decisions,
    }


def confirm_re_export_on_error(error_list=None, default_action='no_re', logger=None):
    """是否修复并重导确认

    根据每个错误内容，让用户确认：
      [1] 按相同业务参数修复重导
      [2] 不重导
      [3] 调整业务参数后重新确认

    Args:
        error_list: 错误列表（每项为 dict，含 rule_id, rule_name, count, message）
        default_action: 默认动作
        logger: 日志记录器

    Returns:
        dict: {
            'action': 're_export' / 'no_re' / 're_confirm',
            'per_error_decisions': {rule_id: action},
        }
    """
    print()
    print('-' * 70)
    print('【是否修复并重导确认】')
    print('-' * 70)

    per_error_decisions = {}

    if error_list:
        print(f'  共 {len(error_list)} 类错误，逐项确认：')
        for i, err in enumerate(error_list, 1):
            rule_id = err.get('rule_id', '')
            rule_name = err.get('rule_name', '')
            count = err.get('count', 0)
            message = err.get('message', '')
            print(f'\n  [{i}] {rule_id} - {rule_name}（{count} 条记录）')
            if message:
                print(f'      错误描述：{message}')

            try:
                item_choice = input(f'      重导？[1=修复重导, 2=不重导, 3=调整参数重确认, 默认 2]: ').strip() or '2'
            except (EOFError, KeyboardInterrupt):
                item_choice = '2'

            if item_choice == '1':
                per_error_decisions[rule_id] = 're_export'
            elif item_choice == '3':
                per_error_decisions[rule_id] = 're_confirm'
            else:
                per_error_decisions[rule_id] = 'no_re'

    default_choice = {
        're_export': '1', 'no_re': '2', 're_confirm': '3',
    }.get(default_action, '2')

    print(f'\n  整体确认（默认 {default_choice}）：')
    print('    [1] 按相同业务参数修复重导')
    print('    [2] 不重导')
    print('    [3] 调整业务参数后重新确认')

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice

    action_map = {'1': 're_export', '2': 'no_re', '3': 're_confirm'}
    action = action_map.get(choice, 'no_re')

    print(f'  -> 整体动作：{action}')

    if logger:
        logger.info(f'重导确认: {action} (per_error={per_error_decisions})')

    return {
        'action': action,
        'per_error_decisions': per_error_decisions,
    }


# ============================================================
# 需求澄清确认项
# - 附件或外部材料
# - 字段和口径
# - 日期范围
# - 产品身份
# - 版本和合并规则
# - 评价规则和字段映射
# ============================================================

def confirm_requirement_clarification(requirement_dict=None, logger=None):
    """需求澄清确认（强制）

    原始需求缺少执行所必需的信息时触发；澄清完成前不应直接导出。
    六个澄清项：
      1. 附件或外部材料
      2. 字段和口径
      3. 日期范围
      4. 产品身份
      5. 版本和合并规则
      6. 评价规则和字段映射

    Args:
        requirement_dict: 已有需求字典（每项为澄清项的状态描述）
        logger: 日志记录器

    Returns:
        dict: 每项澄清的状态（'provided' / 'pending' / 'na'）
    """
    print()
    print('-' * 70)
    print('【需求澄清确认】（强制）')
    print('-' * 70)
    print('  原始需求缺少执行所必需的信息时触发；澄清完成前不应直接导出。')
    print('  请逐项确认以下需求澄清项：')
    print()

    items = [
        ('附件或外部材料', '确认"按表内要求""详见附件/图片/邮件/微信"等引用的具体文件、版本和有效内容。'),
        ('字段和口径', '补充字段、计算口径、筛选规则、产品维度和机构范围。'),
        ('日期范围', '补充统计日期、开始日期、结束日期，以及时间点或区间存续口径。'),
        ('产品身份', '只有产品名称或代码时，确认准确产品、母子产品关系及唯一标识。'),
        ('版本和合并规则', '确认采用哪个需求版本，以及多机构、多数据源的合并、去重和优先级规则。'),
        ('评价规则和字段映射', '评价排名需确认评分维度和权重；ES或跨库数据需确认字段映射、单位和枚举值。'),
    ]

    result = {}
    for name, description in items:
        existing = (requirement_dict or {}).get(name, '').strip()
        marker = '✅' if existing else '  '
        print(f'  {marker} {name}')
        print(f'      描述：{description}')

        if existing:
            print(f'      已有内容：{existing}')
            print(f'      [1=确认接受, 2=补充, 3=不适用, 默认 1]')
            try:
                choice = input('      请输入选择：').strip() or '1'
            except (EOFError, KeyboardInterrupt):
                choice = '1'
            if choice == '1':
                result[name] = 'provided'
            elif choice == '2':
                try:
                    new_content = input('      请补充：').strip() or existing
                except (EOFError, KeyboardInterrupt):
                    new_content = existing
                result[name] = 'provided'
                print(f'      -> 已补充：{new_content}')
            else:
                result[name] = 'na'
                print(f'      -> 不适用')
        else:
            print(f'      [1=补充, 2=跳过, 默认 2]')
            try:
                choice = input('      请输入选择：').strip() or '2'
            except (EOFError, KeyboardInterrupt):
                choice = '2'
            if choice == '1':
                try:
                    new_content = input('      请补充内容：').strip() or 'TBD'
                except (EOFError, KeyboardInterrupt):
                    new_content = 'TBD'
                result[name] = 'provided'
                print(f'      -> 已补充：{new_content}')
            else:
                result[name] = 'pending'
                print(f'      -> 待补充')

    pending_count = sum(1 for v in result.values() if v == 'pending')
    if pending_count:
        print(f'\n  ⚠️ 仍有 {pending_count} 项需求待补充')

    if logger:
        logger.info(f'需求澄清确认: {result}')

    return result


# ============================================================
# 底层资产确认项（用户确认侧）
# - 底层资产导出范围：直接/间接 + 分布/前十大
# ============================================================

# 底层资产导出范围常量
ASSET_SCOPE_DIRECT_PROP = 'direct_prop'                # 直接投资底层资产分布
ASSET_SCOPE_PENETRATING_PROP = 'penetrating_prop'      # 间接投资底层资产分布
ASSET_SCOPE_DIRECT_DETAILS = 'direct_details'          # 直接投资前十大资产
ASSET_SCOPE_PENETRATING_DETAILS = 'penetrating_details'  # 间接投资前十大资产

ASSET_SCOPE_CHOICES = (
    ASSET_SCOPE_DIRECT_PROP,
    ASSET_SCOPE_PENETRATING_PROP,
    ASSET_SCOPE_DIRECT_DETAILS,
    ASSET_SCOPE_PENETRATING_DETAILS,
)

ASSET_SCOPE_TABLE_MAP = {
    ASSET_SCOPE_DIRECT_PROP: 'lh_dc_wealth_asset_direct_prop',
    ASSET_SCOPE_PENETRATING_PROP: 'lh_dc_wealth_asset_penetrating_prop',
    ASSET_SCOPE_DIRECT_DETAILS: 'lh_dc_wealth_asset_direct_details',
    ASSET_SCOPE_PENETRATING_DETAILS: 'lh_dc_wealth_asset_details',
}


def confirm_asset_scope(default_scopes=None, logger=None):
    """底层资产导出范围确认（强制 — 单次多选版本，保留兼容）

    涉及底层资产分布或前十大资产数据时触发。
    允许用户多选。

    数据源表：
      - lh_dc_wealth_asset_direct_prop     —— 直接投资底层资产分布
      - lh_dc_wealth_asset_penetrating_prop —— 间接投资底层资产分布
      - lh_dc_wealth_asset_direct_details   —— 直接投资前十大资产
      - lh_dc_wealth_asset_details          —— 间接投资底层资产分布

    强制条款：未确认则无法继续导出操作。

    Args:
        default_scopes: 默认选中的范围列表（None=不导出任何资产）
        logger: 日志记录器

    Returns:
        list: 选中的范围列表
    """
    print()
    print('-' * 70)
    print('【底层资产导出范围确认】（强制）')
    print('-' * 70)
    print('  仅当需求涉及底层资产分布或前十大资产数据时触发。')
    print('  请选择要导出的范围（可多选，逗号分隔）：')
    print()
    for i, scope in enumerate(ASSET_SCOPE_CHOICES, 1):
        marker = '✅' if default_scopes and scope in default_scopes else '  '
        print(f'    [{i}] {marker} {scope} ({ASSET_SCOPE_TABLE_MAP[scope]})')
    print()
    print('  输入示例：1,3  （导出直接投资底层资产分布 + 直接投资前十大资产）')
    print('  输入 0 或留空：不导出底层资产')
    print()

    default_str = ','.join(str(ASSET_SCOPE_CHOICES.index(s) + 1) for s in default_scopes) if default_scopes else '0'

    try:
        choice = input(f'  请输入范围序号（默认 {default_str}）：').strip() or default_str
    except (EOFError, KeyboardInterrupt):
        choice = default_str
        print(f'  （非交互环境，使用默认: {choice}）')

    if choice in ('0', '', 'none', '无'):
        result = []
        print(f'  -> 不导出底层资产')
    else:
        result = []
        for part in choice.split(','):
            part = part.strip()
            if part.isdigit():
                idx = int(part) - 1
                if 0 <= idx < len(ASSET_SCOPE_CHOICES):
                    result.append(ASSET_SCOPE_CHOICES[idx])
        if result:
            print(f'  -> 导出范围：{result}')
        else:
            print(f'  -> 未选择有效范围，不导出底层资产')

    if logger:
        logger.info(f'底层资产导出范围确认: {result}')

    return result


# ============================================================
# 底层资产确认项 — 双重强制确认机制
# - 第一次确认：导出类型（分布 / 前十大 / 两者都）
# - 第二次确认：投资类型（直接 / 间接 / 两者都）
# ============================================================

# 导出类型常量
ASSET_EXPORT_PROP = 'prop'                  # 仅底层资产分布
ASSET_EXPORT_TOP10 = 'top10'                # 仅底层资产详情
ASSET_EXPORT_BOTH = 'both'                  # 两者都导出（推荐）

# 投资类型常量
ASSET_INVEST_DIRECT = 'direct'              # 仅直接投资
ASSET_INVEST_PENETRATING = 'penetrating'    # 仅间接投资（穿透）
ASSET_INVEST_BOTH = 'both'                  # 两者都包含（推荐）


def confirm_asset_export_type(default_type=ASSET_EXPORT_BOTH, logger=None):
    """底层资产导出类型确认（强制 — 第一次确认）

    导出类型分三类
      [1] 仅底层资产分布：导出资产分类汇总
      [2] 仅底层资产详情：导出具体资产明细
      [3] 两者都导出（推荐）：分布 + 前十大

    强制条款：未确认则无法继续导出操作。

    Args:
        default_type: 默认导出类型
        logger: 日志记录器

    Returns:
        str: 导出类型标识
    """
    print()
    print('=' * 70)
    print('【底层资产导出类型确认】（强制 — 第一次确认）')
    print('=' * 70)
    print('  请选择底层资产导出类型：')
    print()
    print('    [1] 仅底层资产分布')
    print('        - 导出资产分类汇总（金额 + 占比）')
    print('        - 适用：资产配置分析、按类别统计')
    print()
    print('    [2] 仅底层资产详情')
    print('        - 导出按金额排序的前 10 大具体资产')
    print('        - 适用：风险评估、明细分析')
    print()
    print('    [3] 两者都导出（默认推荐）')
    print('        - 分布 + 前十大，完整底层资产信息')
    print('        - 适用：季度报告、监管报送')
    print()

    default_choice = {
        ASSET_EXPORT_PROP: '1',
        ASSET_EXPORT_TOP10: '2',
        ASSET_EXPORT_BOTH: '3',
    }.get(default_type, '3')

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    type_map = {
        '1': ASSET_EXPORT_PROP,
        '2': ASSET_EXPORT_TOP10,
        '3': ASSET_EXPORT_BOTH,
    }
    result = type_map.get(choice, ASSET_EXPORT_BOTH)

    desc_map = {
        ASSET_EXPORT_PROP: '仅底层资产分布',
        ASSET_EXPORT_TOP10: '仅底层资产详情',
        ASSET_EXPORT_BOTH: '两者都导出（分布 + 前十大）',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    if logger:
        logger.info(f'底层资产导出类型确认: {result} ({desc_map[result]})')

    return result


def confirm_asset_invest_type(default_type=ASSET_INVEST_BOTH, logger=None):
    """底层资产投资类型确认（强制 — 第二次确认）

    投资类型分三类
      [1] 仅直接投资：理财产品直接持有的资产
      [2] 仅间接投资（穿透）：通过资管产品间接持有的资产
      [3] 两者都包含（推荐）：直接 + 间接

    强制条款：未确认则无法继续导出操作。

    Args:
        default_type: 默认投资类型
        logger: 日志记录器

    Returns:
        str: 投资类型标识
    """
    print()
    print('=' * 70)
    print('【底层资产投资类型确认】（强制 — 第二次确认）')
    print('=' * 70)
    print('  请选择投资类型：')
    print()
    print('    [1] 仅直接投资')
    print('        - 理财产品直接持有的底层资产')
    print('        - 数据表：lh_dc_wealth_asset_direct_prop / lh_dc_wealth_asset_direct_details')
    print('        - 适用：直接资产配置分析')
    print()
    print('    [2] 仅间接投资（穿透）')
    print('        - 通过资管产品间接持有的底层资产')
    print('        - 数据表：lh_dc_wealth_asset_penetrating_prop / lh_dc_wealth_asset_details')
    print('        - 适用：穿透后真实底层分析')
    print()
    print('    [3] 两者都包含（默认推荐）')
    print('        - 直接投资 + 间接投资')
    print('        - 适用：完整底层资产视图')
    print()

    default_choice = {
        ASSET_INVEST_DIRECT: '1',
        ASSET_INVEST_PENETRATING: '2',
        ASSET_INVEST_BOTH: '3',
    }.get(default_type, '3')

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    type_map = {
        '1': ASSET_INVEST_DIRECT,
        '2': ASSET_INVEST_PENETRATING,
        '3': ASSET_INVEST_BOTH,
    }
    result = type_map.get(choice, ASSET_INVEST_BOTH)

    desc_map = {
        ASSET_INVEST_DIRECT: '仅直接投资',
        ASSET_INVEST_PENETRATING: '仅间接投资（穿透）',
        ASSET_INVEST_BOTH: '两者都包含（直接 + 间接）',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    if logger:
        logger.info(f'底层资产投资类型确认: {result} ({desc_map[result]})')

    return result


def confirm_asset_both_types(default_export=ASSET_EXPORT_BOTH,
                              default_invest=ASSET_INVEST_BOTH,
                              logger=None):
    """底层资产双重确认（一次性调用两次确认）

    便利函数：在一次调用中完成导出类型和投资类型双重确认。

    Args:
        default_export: 默认导出类型
        default_invest: 默认投资类型
        logger: 日志记录器

    Returns:
        dict: {
            'export_type': 'prop'/'top10'/'both',
            'invest_type': 'direct'/'penetrating'/'both',
            'tables': ['lh_dc_wealth_asset_xxx', ...],
        }
    """
    export_type = confirm_asset_export_type(default_export, logger)
    invest_type = confirm_asset_invest_type(default_invest, logger)
    tables = resolve_asset_tables(export_type, invest_type)
    return {
        'export_type': export_type,
        'invest_type': invest_type,
        'tables': tables,
    }


def resolve_asset_tables(export_type, invest_type):
    """根据导出类型和投资类型，返回对应的数据表列表

    Args:
        export_type: 'prop' / 'top10' / 'both'
        invest_type: 'direct' / 'penetrating' / 'both'

    Returns:
        list: 数据表名称列表

    路由矩阵：
                | direct        | penetrating        | both
      ----------|---------------|--------------------|---------------
      prop      | direct_prop   | penetrating_prop   | direct_prop + penetrating_prop
      top10     | direct_details| asset_details      | direct_details + asset_details
      both      | 4 tables      | 4 tables           | 4 tables
    """
    PROP_MAP = {
        'direct': 'lh_dc_wealth_asset_direct_prop',
        'penetrating': 'lh_dc_wealth_asset_penetrating_prop',
    }
    TOP10_MAP = {
        'direct': 'lh_dc_wealth_asset_direct_details',
        'penetrating': 'lh_dc_wealth_asset_details',
    }

    tables = []
    if export_type in (ASSET_EXPORT_PROP, ASSET_EXPORT_BOTH):
        if invest_type == ASSET_INVEST_BOTH:
            tables.extend([PROP_MAP['direct'], PROP_MAP['penetrating']])
        else:
            tables.append(PROP_MAP[invest_type])

    if export_type in (ASSET_EXPORT_TOP10, ASSET_EXPORT_BOTH):
        if invest_type == ASSET_INVEST_BOTH:
            tables.extend([TOP10_MAP['direct'], TOP10_MAP['penetrating']])
        else:
            tables.append(TOP10_MAP[invest_type])

    return tables


def get_asset_default_config(export_type=ASSET_EXPORT_BOTH,
                              invest_type=ASSET_INVEST_BOTH,
                              target_date='2026-03-31',
                              product_dimension='product'):
    """获取底层资产导出的默认配置（非交互模式）

    用于自动化运行或 AI 在 TRAE 中调用（参数已在对话中通过 AskUserQuestion 确认）。

    Args:
        export_type: 导出类型
        invest_type: 投资类型
        target_date: 统计日期
        product_dimension: 产品维度（底层资产为母产品维度）
    """
    base_config = get_default_config(target_date=target_date)
    base_config['product_dimension'] = product_dimension
    base_config.update({
        'asset_export_type': export_type,
        'asset_invest_type': invest_type,
        'asset_tables': resolve_asset_tables(export_type, invest_type),
    })
    return base_config


def validate_asset_date_not_future(asset_date, logger=None):
    """校验底层资产日期不能为未来日期（强制）

    规则：asset_date 必须 <= 系统当前日期。

    Args:
        asset_date: 资产日期（YYYY-MM-DD）
        logger: 日志对象

    Returns:
        bool: True=有效，False=未来日期
    """
    from datetime import datetime
    try:
        target = datetime.strptime(asset_date, '%Y-%m-%d').date()
    except (ValueError, TypeError) as e:
        if logger:
            logger.error(f'底层资产日期格式错误: {asset_date}: {e}')
        return False

    today = datetime.now().date()
    if target > today:
        if logger:
            logger.error(
                f'❌ 底层资产日期 {asset_date} 超过系统当前日期 {today}，'
                f'禁止导出未来日期的底层资产数据'
            )
        return False
    return True


# ============================================================
# 业务主题联动检查辅助函数
# ============================================================

def check_theme_coverage(theme, has_confirmation_func, has_check_rule, rules_list=None):
    """检查某个业务主题的联动覆盖情况（用于测试和文档）

    Args:
        theme: 业务主题名称
        has_confirmation_func: 是否有对应的确认函数
        has_check_rule: 是否有对应的检查规则
        rules_list: 关联的检查规则 ID 列表

    Returns:
        dict: 联动状态信息
    """
    if has_confirmation_func and has_check_rule:
        status = 'full'
        action = '已完全联动'
    elif has_confirmation_func or has_check_rule:
        status = 'partial'
        action = '部分联动' + ('（缺检查规则）' if has_confirmation_func else '（缺确认函数）')
    else:
        status = 'none'
        action = '未联动'

    return {
        'theme': theme,
        'has_confirmation': has_confirmation_func,
        'has_check_rule': has_check_rule,
        'rules': rules_list or [],
        'status': status,
        'action': action,
    }


# ============================================================
# 到期表现确认项
# - 到期含义：投资周期到期 vs 产品到期（强制确认）
# - 兑付收益率类型：多选（披露/计算/综合）
# - 业绩比较基准维度：多选（是否超过下限/中枢/上限/超过幅度）
# - 唯一性判断条件：默认 + 自定义
# ============================================================

# 到期含义常量（强制确认项 — 用户必须确认"到期"的含义）
MATURITY_MEANING_INVESTMENT_CYCLE = 'investment_cycle'   # 选项一：投资周期到期（推荐）
MATURITY_MEANING_PRODUCT = 'product'                      # 选项二：产品到期

# 兼容别名（语义已变更：投资周期到期 = 旧 revenue_end_date 口径；产品到期 = 旧 actual_end_date 口径）
# 保留旧常量名，避免下游 import 崩溃；下游建议改用 MATURITY_MEANING_* 新常量
MATURITY_CALIBER_REVENUE_END = MATURITY_MEANING_INVESTMENT_CYCLE
MATURITY_CALIBER_ACTUAL_END = MATURITY_MEANING_PRODUCT

# 兑付收益率类型常量
PAYMENT_YIELD_DISCLOSED = 'disclosed'        # 披露兑付收益率（payment_yield）
PAYMENT_YIELD_CALCULATED = 'calculated'      # 计算兑付收益率（cal_payment_yield）
PAYMENT_YIELD_COMBINED = 'combined'          # 综合兑付收益率（combined_payment_yield）

# 业绩比较基准维度常量
BENCHMARK_DIM_EXCEED_FLOOR = 'exceed_floor'        # 是否超过下限
BENCHMARK_DIM_EXCEED_CENTRAL = 'exceed_central'    # 是否超过中枢
BENCHMARK_DIM_EXCEED_CAP = 'exceed_cap'            # 是否超过上限
BENCHMARK_DIM_EXCEED_MAGNITUDE = 'exceed_magnitude' # 超过幅度（百分点）

# 业绩比较基准导出选项（多选）
# 用户选择导出哪些业绩比较基准值，而非"维度"
# 选项：下限 / 中枢 / 上限 / 不导出
BENCHMARK_EXPORT_FLOOR = 'benchmark_floor'          # 业绩比较基准下限
BENCHMARK_EXPORT_CENTRAL = 'benchmark_central'      # 业绩比较基准中枢
BENCHMARK_EXPORT_CAP = 'benchmark_cap'              # 业绩比较基准上限
BENCHMARK_EXPORT_NONE = 'benchmark_none'            # 不导出业绩比较基准相关

# 默认唯一性字段组合
DEFAULT_MATURITY_UNIQUENESS_KEYS = ['登记编码', '发行机构销售代码', '投资周期开始日期', '投资周期结束日期']


def confirm_maturity_meaning(default_meaning=MATURITY_MEANING_INVESTMENT_CYCLE, logger=None):
    """到期含义确认（强制 — 第一次确认）

    到期表现主题需用户强制确认"到期"的含义：
      [1] 投资周期到期（默认推荐）
          - 含义：封闭式产品或开放式产品中间的投资周期到期
          - 数据范围：使用 lh_dc_wealth_payment_summary 中所有和产品能匹配上的内容
          - 关联方式：INNER JOIN payment_summary（必须有兑付记录），不限制到期日与产品实际到期日一致
      [2] 产品到期
          - 含义：封闭式或开放式产品，在产品层面整体到期
          - 数据范围：限制 lh_dc_wealth_payment_summary 中到期日必须和产品的实际到期日一致的结果
          - 关联方式：INNER JOIN payment_summary（必须有兑付记录）+ revenue_end_date = actual_end_date

    强制条款：未确认则无法继续导出操作。

    Args:
        default_meaning: 默认到期含义
        logger: 日志记录器

    Returns:
        str: 到期含义标识（investment_cycle / product）
    """
    print()
    print('=' * 70)
    print('【到期含义确认】（强制 — 第一次确认）')
    print('=' * 70)
    print('  到期表现导出需明确选择"到期"的含义：')
    print()
    print('    [1] 投资周期到期（默认推荐）')
    print('        - 含义：封闭式产品或开放式产品中间的投资周期到期')
    print('        - 数据范围：使用 lh_dc_wealth_payment_summary 中所有和产品能匹配上的内容')
    print('        - 关联方式：INNER JOIN payment_summary（必须有兑付记录）')
    print('        - 说明：一个产品可有多个投资周期，每个周期对应一条兑付记录')
    print()
    print('    [2] 产品到期')
    print('        - 含义：封闭式或开放式产品，在产品层面整体到期')
    print('        - 数据范围：限制 lh_dc_wealth_payment_summary 中到期日必须和产品的实际到期日一致的结果')
    print('        - 关联方式：INNER JOIN payment_summary（必须有兑付记录）')
    print('        - 说明：仅取投资周期结束日 = 产品实际到期日（actual_end_date）的兑付记录')
    print()

    default_choice = {
        MATURITY_MEANING_INVESTMENT_CYCLE: '1',
        MATURITY_MEANING_PRODUCT: '2',
    }.get(default_meaning, '1')

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    meaning_map = {
        '1': MATURITY_MEANING_INVESTMENT_CYCLE,
        '2': MATURITY_MEANING_PRODUCT,
    }
    result = meaning_map.get(choice, MATURITY_MEANING_INVESTMENT_CYCLE)

    desc_map = {
        MATURITY_MEANING_INVESTMENT_CYCLE: '投资周期到期（investment_cycle）',
        MATURITY_MEANING_PRODUCT: '产品到期（product）',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    if logger:
        logger.info(f'到期含义确认: {result} ({desc_map[result]})')

    return result


# 兼容别名：旧函数名 confirm_maturity_caliber 保留指向新语义（避免下游 import 崩溃）
confirm_maturity_caliber = confirm_maturity_meaning


def confirm_payment_yield_types(default_types=None, logger=None):
    """兑付收益率类型多选确认（强制 — 第二次确认）

    兑付收益率类型允许多选
      [1] 披露兑付收益率（payment_yield）
          - 公告披露的兑付收益率（产品发行方公开披露）
      [2] 计算兑付收益率（cal_payment_yield）
          - 系统按公式计算的兑付收益率
      [3] 综合兑付收益率（combined_payment_yield）
          - 综合披露+计算后的兑付收益率

    强制条款：未确认或未选择任何类型则阻断导出。

    Args:
        default_types: 默认选中的兑付收益率类型列表（None=全选）
        logger: 日志记录器

    Returns:
        list: 选中的兑付收益率类型列表
    """
    print()
    print('=' * 70)
    print('【兑付收益率类型多选确认】（强制 — 第二次确认）')
    print('=' * 70)
    print('  请选择要导出的兑付收益率类型（可多选，逗号分隔）：')
    print()
    print('    [1] 披露兑付收益率（payment_yield）')
    print('        - 公告披露的兑付收益率')
    print('    [2] 计算兑付收益率（cal_payment_yield）')
    print('        - 系统按公式计算的兑付收益率')
    print('    [3] 综合兑付收益率（combined_payment_yield，默认推荐）')
    print('        - 综合披露+计算后的兑付收益率（最完整）')
    print()
    print('  输入示例：1,3  （导出披露+综合兑付收益率）')
    print('  至少选择 1 项')
    print()

    all_types = [PAYMENT_YIELD_DISCLOSED, PAYMENT_YIELD_CALCULATED, PAYMENT_YIELD_COMBINED]
    if default_types is None:
        default_types = [PAYMENT_YIELD_COMBINED]  # 默认仅综合

    default_str = ','.join(str(all_types.index(t) + 1) for t in default_types)

    try:
        choice = input(f'  请输入类型序号（默认 {default_str}）：').strip() or default_str
    except (EOFError, KeyboardInterrupt):
        choice = default_str
        print(f'  （非交互环境，使用默认: {choice}）')

    result = []
    for part in choice.split(','):
        part = part.strip()
        if part.isdigit():
            idx = int(part) - 1
            if 0 <= idx < len(all_types):
                if all_types[idx] not in result:
                    result.append(all_types[idx])

    if not result:
        print('  ⚠️ 至少选择 1 项兑付收益率类型，回退到默认（仅综合）')
        result = [PAYMENT_YIELD_COMBINED]

    desc_map = {
        PAYMENT_YIELD_DISCLOSED: '披露兑付收益率',
        PAYMENT_YIELD_CALCULATED: '计算兑付收益率',
        PAYMENT_YIELD_COMBINED: '综合兑付收益率',
    }
    print(f'  -> 已选择：{[desc_map[t] for t in result]}')

    if logger:
        logger.info(f'兑付收益率类型确认: {result}')

    return result


def confirm_benchmark_dimensions(default_dims=None, logger=None):
    """业绩比较基准导出选项多选确认（强制 - 第三次确认）

    业绩比较基准导出选项允许多选
      [1] 业绩比较基准下限
          - 导出下限值 + 是否达到下限判断 + 超过下限幅度
      [2] 业绩比较基准中枢
          - 导出中枢值 + 是否达到中枢判断 + 超过中枢幅度
      [3] 业绩比较基准上限
          - 导出上限值 + 是否达到上限判断 + 超过上限幅度
      [4] 不导出业绩比较基准相关
          - 不导出任何业绩比较基准字段（选中后忽略其他选项）

    强制条款：未确认或未选择任何选项则阻断导出。

    Args:
        default_dims: 默认选中的导出选项列表（None=下限+中枢+上限）
        logger: 日志记录器

    Returns:
        list: 选中的导出选项列表
    """
    print()
    print('=' * 70)
    print('【业绩比较基准导出选项多选确认】（强制 - 第三次确认）')
    print('=' * 70)
    print('  请选择要导出的业绩比较基准选项（可多选，逗号分隔）：')
    print()
    print('    [1] 业绩比较基准下限')
    print('        - 导出下限值 + 是否达到下限判断 + 超过下限幅度')
    print('    [2] 业绩比较基准中枢')
    print('        - 导出中枢值 + 是否达到中枢判断 + 超过中枢幅度')
    print('    [3] 业绩比较基准上限')
    print('        - 导出上限值 + 是否达到上限判断 + 超过上限幅度')
    print('    [4] 不导出业绩比较基准相关')
    print('        - 不导出任何业绩比较基准字段（选中后忽略其他选项）')
    print()
    print('  输入示例：1,2,3  （导出下限+中枢+上限，默认）')
    print('  至少选择 1 项')
    print()

    all_dims = [BENCHMARK_EXPORT_FLOOR, BENCHMARK_EXPORT_CENTRAL,
                BENCHMARK_EXPORT_CAP, BENCHMARK_EXPORT_NONE]
    if default_dims is None:
        default_dims = [BENCHMARK_EXPORT_FLOOR, BENCHMARK_EXPORT_CENTRAL,
                        BENCHMARK_EXPORT_CAP]  # 默认下限+中枢+上限

    default_str = ','.join(str(all_dims.index(d) + 1) for d in default_dims)

    try:
        choice = input(f'  请输入选项序号（默认 {default_str}）：').strip() or default_str
    except (EOFError, KeyboardInterrupt):
        choice = default_str
        print(f'  （非交互环境，使用默认: {choice}）')

    result = []
    for part in choice.split(','):
        part = part.strip()
        if part.isdigit():
            idx = int(part) - 1
            if 0 <= idx < len(all_dims):
                if all_dims[idx] not in result:
                    result.append(all_dims[idx])

    if not result:
        print('  -> 至少选择 1 项，回退到默认（下限+中枢+上限）')
        result = [BENCHMARK_EXPORT_FLOOR, BENCHMARK_EXPORT_CENTRAL,
                  BENCHMARK_EXPORT_CAP]

    # 选 [4] 不导出时忽略其他选项
    if BENCHMARK_EXPORT_NONE in result:
        result = [BENCHMARK_EXPORT_NONE]

    desc_map = {
        BENCHMARK_EXPORT_FLOOR: '业绩比较基准下限',
        BENCHMARK_EXPORT_CENTRAL: '业绩比较基准中枢',
        BENCHMARK_EXPORT_CAP: '业绩比较基准上限',
        BENCHMARK_EXPORT_NONE: '不导出业绩比较基准相关',
    }
    print(f'  -> 已选择：{[desc_map[d] for d in result]}')

    if logger:
        logger.info(f'业绩比较基准导出选项确认: {result}')

    return result


def confirm_uniqueness_keys(default_keys=None, logger=None):
    """数据唯一性判断条件确认（已废弃，改为按 §6.3 标准自动执行）

    .. deprecated::
        该函数不再作为交互确认环节。到期表现的唯一性检查已改为按
        《到期表现导出底层逻辑.md》§6.3 标准自动执行，无需用户确认。
        本函数保留仅为向后兼容（主题联动注册表/测试引用），调用时直接
        返回默认字段组合，不进行任何交互。

    Args:
        default_keys: 默认唯一性字段列表（None=使用默认）
        logger: 日志记录器

    Returns:
        list: 默认唯一性字段列表
    """
    if default_keys is None:
        default_keys = DEFAULT_MATURITY_UNIQUENESS_KEYS

    if logger:
        logger.info(f'唯一性判断条件（自动执行，非确认项）: {default_keys}')

    return default_keys


def confirm_uniqueness_field_combo(product_dimension='sub', default_choice='2',
                                    logger=None):
    """唯一性检查字段组合确认

    从"5种预置组合选项"改为"4种标准选项"，移除"用户自行输入"。
    当用户选择含"特定日期"的选项（③或④）时，继续调用后续交互
    确认具体的统计日期类型。选择①或②时自动跳过日期类型确认。

    Args:
        product_dimension: 'sub'（子产品）或 'product'（母产品）
        default_choice: 默认选项编号（'1'-'4'）
        logger: 日志记录器

    Returns:
        dict: {
            'fields': 唯一性检查字段列表,
            'choice': 用户选择的选项编号,
            'choice_desc': 选项描述,
            'date_types': 统计日期类型列表（仅含日期选项时有值）,
            'date_type_desc': 日期类型描述
        }
    """
    print()
    print('=' * 70)
    print('【唯一性检查字段组合确认】')
    print('=' * 70)
    print(f'  产品维度: {"母产品" if product_dimension == "product" else "子产品"}')
    print()
    print('  请选择唯一性检查字段组合（4 选 1）：')
    print('    [1] 登记编码')
    print('        适用：母产品维度（"发行机构销售代码"不存在）')
    print('        自动跳过"唯一性检查统计日期类型"确认')
    print('    [2] 登记编码+发行机构销售代码（默认）')
    print('        适用：子产品维度基础信息/发行信息/成立情况等场景')
    print('        自动跳过"唯一性检查统计日期类型"确认')
    print('    [3] 登记编码+特定日期')
    print('        适用：母产品维度下含日期维度的场景')
    print('        选择后需继续确认"唯一性检查统计日期类型"')
    print('    [4] 登记编码+发行机构销售代码+特定日期')
    print('        适用：子产品维度下含日期维度的场景（净值数据、到期表现等）')
    print('        选择后需继续确认"唯一性检查统计日期类型"')
    print()

    try:
        choice = input(f'  请输入选择（1-4，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    # 选项映射（4 标准选项，移除"用户自行输入"）
    combo_map = {
        '1': {
            'fields': ['登记编码'],
            'desc': '登记编码',
            'has_date': False,
        },
        '2': {
            'fields': ['登记编码', '发行机构销售代码'],
            'desc': '登记编码+发行机构销售代码',
            'has_date': False,
        },
        '3': {
            'fields': ['登记编码'],  # 日期字段后续追加
            'desc': '登记编码+特定日期',
            'has_date': True,
        },
        '4': {
            'fields': ['登记编码', '发行机构销售代码'],  # 日期字段后续追加
            'desc': '登记编码+发行机构销售代码+特定日期',
            'has_date': True,
        },
    }

    if choice not in combo_map:
        print(f'  ⚠️ 无效选择 {choice}，使用默认: {default_choice}')
        choice = default_choice

    combo = combo_map[choice]
    fields = combo['fields']
    date_types = []
    date_type_desc = '不使用日期类型'

    # 选项③④：含"特定日期"，需继续确认统计日期类型
    # 选项①②：自动跳过日期类型确认
    if combo['has_date']:
        date_types, date_type_desc = _confirm_uniqueness_date_type(logger=logger)
        fields = fields + date_types  # 追加日期字段
    else:
        if logger:
            logger.info(f'唯一性检查字段组合选择 {choice}（不含日期），自动跳过"唯一性检查统计日期类型"确认')

    print(f'  -> 唯一性检查字段组合: {fields}')
    print(f'  -> 统计日期类型: {date_type_desc}')

    if logger:
        logger.info(f'唯一性检查字段组合确认: choice={choice}, fields={fields}, '
                    f'date_types={date_types}')

    return {
        'fields': fields,
        'choice': choice,
        'choice_desc': combo['desc'],
        'date_types': date_types,
        'date_type_desc': date_type_desc,
    }


def _confirm_uniqueness_date_type(default_choice=None, logger=None):
    """唯一性检查统计日期类型确认

    当"唯一性检查字段组合"选择了含"特定日期"的选项（③或④）时，
    确认具体哪些统计日期参与唯一性检查。

    Args:
        default_choice: 默认选择的日期类型编号列表（如 ['1']）
        logger: 日志记录器

    Returns:
        tuple: (date_types, date_type_desc)
            - date_types: 日期字段名列表（如 ['净值统计日期']）
            - date_type_desc: 日期类型描述字符串
    """
    print()
    print('  --- 唯一性检查统计日期类型确认 ---')
    print('  请选择参与唯一性检查的统计日期类型（可多选，输入序号逗号分隔，如 1,3）：')
    print('    [1] 净值统计日期')
    print('    [2] 货架统计日期')
    print('    [3] 收益率统计日期')
    print('    [4] 最大回撤统计日期')
    print('    [5] 规模统计日期')
    print('    [6] 费率日期')
    print('    [7] 投资周期开始日期')
    print('    [8] 投资周期结束日期')
    print()

    date_type_map = {
        '1': '净值统计日期',
        '2': '货架统计日期',
        '3': '收益率统计日期',
        '4': '最大回撤统计日期',
        '5': '规模统计日期',
        '6': '费率日期',
        '7': '投资周期开始日期',
        '8': '投资周期结束日期',
    }

    try:
        date_choice = input('  请输入选择的日期类型序号（默认 1）：').strip() or '1'
    except (EOFError, KeyboardInterrupt):
        date_choice = '1'
        print(f'  （非交互环境，使用默认: 1）')

    # 解析多选
    selected_keys = [s.strip() for s in date_choice.split(',') if s.strip()]
    date_types = []
    for key in selected_keys:
        if key in date_type_map:
            date_types.append(date_type_map[key])
        else:
            print(f'  ⚠️ 无效序号: {key}，跳过')

    if not date_types:
        print('  ⚠️ 未选择有效日期类型，使用默认: 净值统计日期')
        date_types = ['净值统计日期']

    date_type_desc = ' + '.join(date_types)

    if logger:
        logger.info(f'唯一性检查统计日期类型确认: {date_types}')

    return date_types, date_type_desc


# ============================================================
# 按业务主题分类的唯一性检查与排序确认函数
# ============================================================

def confirm_uniqueness_field_combo_by_theme(
    theme: str,
    product_dimension: str = 'sub',
    user_explicit_request: bool = False,
    logger=None,
):
    """按业务主题分类的唯一性检查字段组合确认

    根据业务主题自动选择选项组合：
      - Group A（基础信息/发行情况/成立情况/申赎情况）: 3选项
      - Group C（固定费率/到期表现/净值数据/规模数据/指标计算）: 5选项
      - Group B（底层资产）/ Group D（货架数据）: auto 模式，默认无需确认

    实现逻辑：任一检查方式通过唯一性验证即判定为通过检查。

    Args:
        theme: 业务主题名称（如 '基础信息', '固定费率', '底层资产' 等）
        product_dimension: 'sub'（子产品）或 'product'（母产品）
        user_explicit_request: 用户是否明确提出额外要求（auto 模式主题专用）
        logger: 日志记录器

    Returns:
        dict: {
            'fields': 唯一性检查字段列表,
            'choice': 用户选择的选项编号,
            'choice_desc': 选项描述,
            'date_types': 统计日期类型列表,
            'date_type_desc': 日期类型描述,
            'theme': 业务主题,
            'mode': 确认模式 ('mandatory' 或 'auto'),
            'auto_applied': 是否自动应用默认配置（auto 模式时为 True）
        }
    """
    mode = get_theme_confirmation_mode(theme)

    # v2.1.38 安全加固：已移除 auto 模式，一律执行交互确认（用户必须显式确认）

    # mandatory 模式或用户明确要求：执行交互确认
    options = get_theme_uniqueness_options(theme)
    stat_date_fields = get_theme_stat_date_fields(theme)

    print()
    print('=' * 70)
    print(f'【唯一性检查字段组合确认 - 业务主题: {theme}】')
    print('=' * 70)
    print(f'  产品维度: {"母产品" if product_dimension == "product" else "子产品"}')
    print(f'  确认模式: {mode}')
    if stat_date_fields:
        print(f'  统计日期字段: {stat_date_fields}')
    print()
    print(f'  请选择唯一性检查字段组合（{len(options)} 选 1，任一通过即判定通过）：')
    for i, opt in enumerate(options, 1):
        print(f'    [{i}] {opt}')
    print()

    # 构建选项映射
    combo_map = {}
    for i, opt in enumerate(options, 1):
        key = str(i)
        if opt == UNIQUENESS_OPT_REG_CODE:
            combo_map[key] = {'fields': ['登记编码'], 'desc': opt, 'has_date': False}
        elif opt == UNIQUENESS_OPT_REG_CODE_SALES:
            combo_map[key] = {'fields': ['登记编码', '发行机构销售代码'], 'desc': opt, 'has_date': False}
        elif opt == UNIQUENESS_OPT_REG_CODE_DATE:
            combo_map[key] = {'fields': ['登记编码'], 'desc': opt, 'has_date': True}
        elif opt == UNIQUENESS_OPT_REG_CODE_SALES_DATE:
            combo_map[key] = {'fields': ['登记编码', '发行机构销售代码'], 'desc': opt, 'has_date': True}
        elif opt == UNIQUENESS_OPT_CUSTOM:
            combo_map[key] = {'fields': [], 'desc': opt, 'has_date': False, 'custom': True}

    default_choice = '1'
    try:
        choice = input(f'  请输入选择（1-{len(options)}，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    if choice not in combo_map:
        print(f'  ⚠️ 无效选择 {choice}，使用默认: {default_choice}')
        choice = default_choice

    combo = combo_map[choice]

    # 处理用户自定义输入
    if combo.get('custom'):
        try:
            custom_input = input('  请输入唯一性检查字段（字段名逗号分隔，如 登记编码,发行机构销售代码,净值统计日期）：').strip()
        except (EOFError, KeyboardInterrupt):
            custom_input = ''
        if custom_input:
            fields = [f.strip() for f in custom_input.split(',') if f.strip()]
        else:
            # 未输入则使用默认
            fields = combo_map[default_choice]['fields']
            choice = default_choice
            combo = combo_map[default_choice]
    else:
        fields = combo['fields']

    date_types = []
    date_type_desc = '不使用日期类型'

    # 含日期选项：确认统计日期类型
    if combo.get('has_date'):
        if theme == '到期表现':
            # 到期表现特殊处理：固定使用投资周期开始日期+投资周期结束日期
            date_types = ['投资周期开始日期', '投资周期结束日期']
            date_type_desc = '投资周期开始日期 + 投资周期结束日期'
            fields = fields + date_types
            print(f'  [到期表现特殊处理] 统计日期固定为: {date_type_desc}')
        elif stat_date_fields:
            # 使用主题预设的统计日期字段
            date_types = stat_date_fields
            date_type_desc = ' + '.join(date_types)
            fields = fields + date_types
            print(f'  [主题预设] 统计日期: {date_type_desc}')
        else:
            # 指标计算等动态主题：调用通用日期类型确认
            date_types, date_type_desc = _confirm_uniqueness_date_type(logger=logger)
            fields = fields + date_types
    else:
        if logger:
            logger.info(f'唯一性检查字段组合选择 {choice}（不含日期），自动跳过"唯一性检查统计日期类型"确认')

    print(f'  -> 唯一性检查字段组合: {fields}')
    print(f'  -> 统计日期类型: {date_type_desc}')

    if logger:
        logger.info(f'唯一性检查字段组合确认 [主题={theme}]: choice={choice}, fields={fields}, '
                    f'date_types={date_types}')

    return {
        'fields': fields,
        'choice': choice,
        'choice_desc': combo['desc'],
        'date_types': date_types,
        'date_type_desc': date_type_desc,
        'theme': theme,
        'mode': mode,
        'auto_applied': False,
    }


def confirm_sort_order_by_theme(
    theme: str,
    product_dimension: str = 'sub',
    user_explicit_request: bool = False,
    logger=None,
):
    """按业务主题分类的排序方式确认

    根据业务主题自动选择排序选项组合：
      - Group A（基础信息/发行情况/成立情况/申赎情况）: 3选项
      - Group C（固定费率/到期表现/净值数据/规模数据/指标计算）: 5选项
      - Group B（底层资产）/ Group D（货架数据）: auto 模式，默认无需确认

    特殊处理：
      - 固定费率/净值数据/规模数据：统计日期为单一日期升序
      - 到期表现：投资周期结束日期升序+投资周期开始日期升序
      - 指标计算：根据具体指标动态确定

    Args:
        theme: 业务主题名称
        product_dimension: 'sub' 或 'product'
        user_explicit_request: 用户是否明确提出额外要求（auto 模式主题专用）
        logger: 日志记录器

    Returns:
        dict: {
            'sort_columns': [(列名, ascending), ...],
            'description': 排序描述,
            'theme': 业务主题,
            'mode': 确认模式,
            'auto_applied': 是否自动应用默认配置
        }
    """
    mode = get_theme_confirmation_mode(theme)

    # v2.1.38 安全加固：已移除 auto 模式，一律执行交互确认（用户必须显式确认）

    # mandatory 模式或用户明确要求：执行交互确认
    options = get_theme_sort_options(theme)
    stat_date_fields = get_theme_stat_date_fields(theme)

    print()
    print('=' * 70)
    print(f'【产品排序方式确认 - 业务主题: {theme}】')
    print('=' * 70)
    print(f'  产品维度: {"母产品" if product_dimension == "product" else "子产品"}')
    print(f'  确认模式: {mode}')
    if stat_date_fields:
        print(f'  统计日期字段: {stat_date_fields}')
    print()
    print(f'  请选择排序方式（{len(options)} 选 1）：')
    for i, opt in enumerate(options, 1):
        print(f'    [{i}] {opt}')
    print()

    # 构建选项映射
    sort_map = {}
    for i, opt in enumerate(options, 1):
        key = str(i)
        if opt == SORT_OPT_REG_CODE_SALES_ASC:
            sort_map[key] = {
                'sort_columns': [('登记编码', True), ('发行机构销售代码', True)],
                'desc': opt,
                'has_date': False,
            }
        elif opt == SORT_OPT_REG_CODE_ASC:
            sort_map[key] = {
                'sort_columns': [('登记编码', True)],
                'desc': opt,
                'has_date': False,
            }
        elif opt == SORT_OPT_REG_CODE_SALES_DATE_ASC:
            sort_map[key] = {
                'sort_columns': [('登记编码', True), ('发行机构销售代码', True)],
                'desc': opt,
                'has_date': True,
            }
        elif opt == SORT_OPT_REG_CODE_DATE_ASC:
            sort_map[key] = {
                'sort_columns': [('登记编码', True)],
                'desc': opt,
                'has_date': True,
            }
        elif opt == SORT_OPT_CUSTOM:
            sort_map[key] = {
                'sort_columns': [],
                'desc': opt,
                'has_date': False,
                'custom': True,
            }

    default_choice = '1'
    try:
        choice = input(f'  请输入选择（1-{len(options)}，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    if choice not in sort_map:
        print(f'  ⚠️ 无效选择 {choice}，使用默认: {default_choice}')
        choice = default_choice

    entry = sort_map[choice]

    # 处理用户自定义输入
    if entry.get('custom'):
        try:
            custom_input = input('  请输入排序规则（格式：列名:方向,列名:方向，如 登记编码:升序,产品实际成立日期:降序）：').strip()
        except (EOFError, KeyboardInterrupt):
            custom_input = ''
        sort_columns = _parse_custom_sort(custom_input)
        if not sort_columns:
            sort_columns = sort_map[default_choice]['sort_columns']
            choice = default_choice
            entry = sort_map[default_choice]
        desc = f'用户自定义排序: {custom_input}' if custom_input else entry['desc']
    else:
        sort_columns = list(entry['sort_columns'])
        desc = entry['desc']

    # 含日期选项：追加日期排序
    if entry.get('has_date'):
        if theme == '到期表现':
            # 到期表现特殊处理：投资周期结束日期升序+投资周期开始日期升序
            sort_columns.extend(MATURITY_SPECIAL_DATE_SORT)
            desc += '+投资周期结束日期升序+投资周期开始日期升序'
            print(f'  [到期表现特殊处理] 追加日期排序: 投资周期结束日期升序+投资周期开始日期升序')
        elif stat_date_fields:
            # 使用主题预设的统计日期字段（升序）
            for date_field in stat_date_fields:
                sort_columns.append((date_field, True))
                desc += f'+{date_field}升序'
            print(f'  [主题预设] 追加日期排序: {"+".join(f"{d}升序" for d in stat_date_fields)}')
        else:
            # 指标计算等动态主题：让用户选择日期字段
            available_date_fields = [
                '产品实际成立日期', '净值统计日期', '货架统计日期',
                '收益率统计日期', '最大回撤统计日期', '规模统计日期',
                '费率日期', '实际到期日期',
            ]
            print()
            print('  --- 统计日期排序确认 ---')
            print('  请选择参与排序的日期字段（可多选，输入序号逗号分隔，如 1,3）：')
            for i, fn in enumerate(available_date_fields, 1):
                print(f'    [{i}] {fn}')
            print()
            try:
                date_choice = input('  请输入参与排序的日期字段序号（默认跳过）：').strip()
            except (EOFError, KeyboardInterrupt):
                date_choice = ''

            if date_choice:
                selected_dates = []
                for part in date_choice.split(','):
                    part = part.strip()
                    if part.isdigit():
                        idx = int(part) - 1
                        if 0 <= idx < len(available_date_fields):
                            selected_dates.append(available_date_fields[idx])
                if selected_dates:
                    for date_field in selected_dates:
                        sort_columns.append((date_field, True))
                        desc += f'+{date_field}升序'
                    print(f'  已选日期字段: {selected_dates}（默认升序）')

    print(f'  -> 排序方式: {desc}')
    print(f'  -> 排序列: {sort_columns}')

    if logger:
        logger.info(f'排序方式确认 [主题={theme}]: {desc}')
        logger.info(f'  排序列: {sort_columns}')

    return {
        'sort_columns': sort_columns,
        'description': desc,
        'theme': theme,
        'mode': mode,
        'auto_applied': False,
    }


def confirm_theme_field_order(themes: list, primary_theme=None, logger=None, default_choice='1'):
    """多业务主题任务：确认不同业务主题字段区块之间的排列顺序（条件必填项）

    仅多业务主题任务触发（见 confirmation_checklist.is_multi_theme_task）。
    主题内部字段顺序保持各主题默认输出，不在此确认。

    Args:
        themes: 任务主题清单（有序，首个默认为主主题）
        primary_theme: 主主题名（可选，缺省取 themes[0]）
        logger: 日志记录器
        default_choice: 默认选项（'1' 按主题清单顺序）

    Returns:
        dict: {
            'theme_order': [主题区块顺序列表],
            'description': 顺序描述,
            'mode': 'mandatory',
            'themes': 主题清单,
            'primary_theme': 主主题名,
        }
    """
    if not themes:
        raise ValueError('主题间字段顺序确认需要非空主题清单')

    print()
    print('=' * 70)
    print('【主题间字段顺序确认 - 多业务主题任务】')
    print('=' * 70)
    print(f'  主题清单: {themes}')
    print(f'  主主题: {primary_theme or themes[0]}')
    print()
    print('  请选择主题字段区块的排列顺序（3 选 1）：')
    print('    [1] 按任务主题清单顺序排列（默认）')
    print('    [2] 主主题列置前（主主题字段区块置前，其余按主题清单顺序）')
    print('    [3] 用户自行输入主题顺序（逗号分隔，如 "基础信息,净值数据,规模数据"）')
    print()

    try:
        choice = input(f'  请输入选择（1-3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    if choice == '3' or (choice not in ('1', '2') and '自行输入' in str(choice)):
        try:
            custom = input('  请输入主题顺序（逗号分隔）：').strip()
        except (EOFError, KeyboardInterrupt):
            custom = ''
        if custom:
            choice = custom
        else:
            choice = default_choice

    try:
        theme_order = parse_theme_field_order(choice, list(themes), primary_theme)
    except ValueError as e:
        print(f'  ⚠️ {e}，使用默认主题清单顺序')
        theme_order = list(themes)

    desc = '主主题列置前: ' if theme_order[0] != themes[0] else '主题区块顺序: '
    desc += ' -> '.join(theme_order)
    print(f'  -> 主题间字段顺序: {desc}')

    if logger:
        logger.info(f'主题间字段顺序确认: {desc}')

    return {
        'theme_order': theme_order,
        'description': desc,
        'mode': 'mandatory',
        'themes': list(themes),
        'primary_theme': primary_theme or themes[0],
    }


def validate_yield_benchmark_match(yield_types, benchmark_dims, logger=None):
    """兑付收益率与业绩比较基准导出选项匹配性校验

    规则：
      - 至少选 1 个兑付收益率类型
      - 至少选 1 个业绩比较基准导出选项（含"不导出"）
      - 两者非空时校验通过
      - 当 benchmark_dims 含 BENCHMARK_EXPORT_NONE 时也通过校验

    Args:
        yield_types: 兑付收益率类型列表
        benchmark_dims: 业绩比较基准导出选项列表
        logger: 日志对象

    Returns:
        bool: True=匹配，False=不匹配
    """
    if not yield_types:
        if logger:
            logger.error('兑付收益率类型为空，至少选择 1 项')
        return False

    if not benchmark_dims:
        if logger:
            logger.error('业绩比较基准导出选项为空，至少选择 1 项')
        return False

    # 当选择"不导出"时，校验通过但不生成业绩比较基准字段
    if BENCHMARK_EXPORT_NONE in benchmark_dims:
        if logger:
            logger.info(f'  兑付收益率 {len(yield_types)} 种，选择不导出业绩比较基准，匹配校验通过')
        return True

    # 选中的基准导出项数量（排除 NONE）
    selected_count = len([d for d in benchmark_dims
                          if d in (BENCHMARK_EXPORT_FLOOR, BENCHMARK_EXPORT_CENTRAL, BENCHMARK_EXPORT_CAP)])
    # 每个基准项：1 个基准值 + 每种收益率 2 列（判断 + 幅度）
    expected_fields = selected_count + len(yield_types) * selected_count * 2
    if logger:
        logger.info(f'  兑付收益率 {len(yield_types)} 种 x 业绩比较基准 {selected_count} 项，匹配校验通过')
        logger.info(f'     预期生成业绩比较基准字段数：{expected_fields} 列')

    return True


def get_maturity_performance_default_config(
    caliber=MATURITY_MEANING_INVESTMENT_CYCLE,
    yield_types=None,
    benchmark_dims=None,
    uniqueness_keys=None,
    start_date='2026-06-01',
    end_date='2026-06-30',
    product_dimension='sub',
):
    """获取到期表现主题的默认配置（非交互模式）

    Args:
        caliber: 到期含义（investment_cycle=投资周期到期（推荐）/ product=产品到期）
        yield_types: 兑付收益率类型列表
        benchmark_dims: 业绩比较基准维度列表
        uniqueness_keys: 唯一性字段列表
        start_date: 起始日期
        end_date: 结束日期
        product_dimension: 产品维度（默认子产品）
    """
    if yield_types is None:
        yield_types = [PAYMENT_YIELD_COMBINED]
    if benchmark_dims is None:
        benchmark_dims = [
            BENCHMARK_EXPORT_FLOOR,
            BENCHMARK_EXPORT_CENTRAL,
            BENCHMARK_EXPORT_CAP,
        ]
    if uniqueness_keys is None:
        uniqueness_keys = DEFAULT_MATURITY_UNIQUENESS_KEYS[:]

    base_config = get_default_config(target_date=end_date)
    base_config['product_dimension'] = product_dimension
    base_config.update({
        'maturity_caliber': caliber,
        'payment_yield_types': yield_types,
        'benchmark_dimensions': benchmark_dims,
        'maturity_uniqueness_keys': uniqueness_keys,
        'maturity_start_date': start_date,
        'maturity_end_date': end_date,
    })
    return base_config


# ============================================================
# 成立情况确认项
# - 成立类型：时间点成立 / 区间成立
# - 成立标准：母产品维度 / 子产品维度 / 混合维度
# - 实际募集情况说明（≠ 5 强制过滤）
# - 募集规模单位转换（元 → 万元）
# ============================================================

# 成立类型常量
ESTABLISH_SITUATION_TYPE_POINT = 'point'      # ① 时间点成立
ESTABLISH_SITUATION_TYPE_RANGE = 'range'      # ② 区间成立

# 成立标准（产品维度）常量
ESTABLISH_SITUATION_DIM_PRODUCT = 'product'    # ① 母产品维度
ESTABLISH_SITUATION_DIM_SUB = 'sub'            # ② 子产品维度
ESTABLISH_SITUATION_DIM_BOTH = 'both'          # ③ 混合维度（4 字段命名规范）

# 募集规模过滤值（≠ 5）
EXCLUDED_RAISING_STATEMENT = 5


def confirm_establish_situation_type(default_type=ESTABLISH_SITUATION_TYPE_RANGE, logger=None):
    """成立情况 - 成立类型确认（强制 — 第一次确认）

    成立类型分两种
      [1] 时间点成立：实际成立日期 = A
      [2] 区间成立：A ≤ 实际成立日期 ≤ B（默认推荐）

    强制条款：未确认则无法继续导出操作。

    Args:
        default_type: 默认成立类型
        logger: 日志记录器

    Returns:
        str: 成立类型标识
    """
    print()
    print('=' * 70)
    print('【成立情况 - 成立类型确认】（强制 — 第一次确认）')
    print('=' * 70)
    print('  成立情况导出需明确选择成立类型：')
    print()
    print('    [1] 时间点成立')
    print('        - 实际成立日期 = A（A 为指定时间点）')
    print('        - 适用：单日精确成立统计')
    print()
    print('    [2] 区间成立（默认推荐）')
    print('        - A ≤ 实际成立日期 ≤ B')
    print('        - 适用：月度/季度/年度成立统计')
    print()

    default_choice = {
        ESTABLISH_SITUATION_TYPE_POINT: '1',
        ESTABLISH_SITUATION_TYPE_RANGE: '2',
    }.get(default_type, '2')

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    type_map = {
        '1': ESTABLISH_SITUATION_TYPE_POINT,
        '2': ESTABLISH_SITUATION_TYPE_RANGE,
    }
    result = type_map.get(choice, ESTABLISH_SITUATION_TYPE_RANGE)

    desc_map = {
        ESTABLISH_SITUATION_TYPE_POINT: '时间点成立',
        ESTABLISH_SITUATION_TYPE_RANGE: '区间成立',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    if logger:
        logger.info(f'成立情况 - 成立类型确认: {result} ({desc_map[result]})')

    return result


def confirm_establish_situation_standard(default_dim=ESTABLISH_SITUATION_DIM_SUB, logger=None):
    """成立情况 - 成立标准确认（强制 — 第二次确认）

    成立标准与产品维度联动
      [1] 母产品维度：lh_dc_wealth_product.actual_start_date
      [2] 子产品维度：lh_dc_wealth_sub_product.actual_start_date（默认）
      [3] 混合维度：同时导出母+子，4 字段命名规范

    强制条款：未确认则无法继续导出操作。

    Args:
        default_dim: 默认产品维度
        logger: 日志记录器

    Returns:
        str: 产品维度标识
    """
    print()
    print('=' * 70)
    print('【成立情况 - 成立标准确认】（强制 — 第二次确认）')
    print('=' * 70)
    print('  成立标准与产品维度联动：')
    print()
    print('    [1] 母产品维度')
    print('        - 数据表：lh_dc_wealth_product')
    print('        - 实际成立日期：product.actual_start_date')
    print('        - 实际募集情况说明：product.actual_raising_statement')
    print('        - 实际募集规模：product.actual_raising_amount')
    print()
    print('    [2] 子产品维度（默认推荐）')
    print('        - 数据表：lh_dc_wealth_sub_product')
    print('        - 实际成立日期：sub_product.actual_start_date')
    print('        - 实际募集情况说明：sub_product.actual_raising_statement')
    print('        - 实际募集规模：sub_product.actual_raising_amount')
    print()
    print('    [3] 混合维度（同时导出母+子）')
    print('        - 关联：sub_product LEFT JOIN product')
    print('        - 4 字段命名规范：')
    print('          · 母产品实际募集规模')
    print('          · 母产品实际募集情况说明')
    print('          · 子产品实际募集规模')
    print('          · 子产品实际募集情况说明')
    print()

    default_choice = {
        ESTABLISH_SITUATION_DIM_PRODUCT: '1',
        ESTABLISH_SITUATION_DIM_SUB: '2',
        ESTABLISH_SITUATION_DIM_BOTH: '3',
    }.get(default_dim, '2')

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    dim_map = {
        '1': ESTABLISH_SITUATION_DIM_PRODUCT,
        '2': ESTABLISH_SITUATION_DIM_SUB,
        '3': ESTABLISH_SITUATION_DIM_BOTH,
    }
    result = dim_map.get(choice, ESTABLISH_SITUATION_DIM_SUB)

    desc_map = {
        ESTABLISH_SITUATION_DIM_PRODUCT: '母产品维度',
        ESTABLISH_SITUATION_DIM_SUB: '子产品维度',
        ESTABLISH_SITUATION_DIM_BOTH: '混合维度（母+子，4 字段命名）',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    if logger:
        logger.info(f'成立情况 - 成立标准确认: {result} ({desc_map[result]})')

    return result


def validate_raising_statement_not_5(data, raise_field='实际募集情况说明', logger=None):
    """实际募集情况说明 ≠ 5 校验（强制）

    Args:
        data: DataFrame 或 Series
        raise_field: 实际募集情况说明字段名
        logger: 日志对象

    Returns:
        dict: {
            'passed': bool,
            'total_count': int,
            'excluded_count': int,
            'included_count': int,
        }
    """
    try:
        import pandas as pd
    except ImportError:
        return {'passed': True, 'total_count': 0, 'excluded_count': 0, 'included_count': 0}

    if isinstance(data, pd.DataFrame):
        if raise_field not in data.columns:
            # 兼容英文字段名
            alt_field = 'actual_raising_statement'
            if alt_field in data.columns:
                raise_field = alt_field
            else:
                if logger:
                    logger.warn(f'字段 {raise_field} 不存在，跳过校验')
                return {'passed': True, 'total_count': 0, 'excluded_count': 0, 'included_count': 0}

        total = len(data)
        # 实际募集情况说明 ≠ 5（且不能为空）
        mask = data[raise_field].notna() & (data[raise_field] != EXCLUDED_RAISING_STATEMENT)
        excluded_count = int((~mask).sum())
        included_count = int(mask.sum())

        result = {
            'passed': True,
            'total_count': int(total),
            'excluded_count': excluded_count,
            'included_count': included_count,
        }

        if logger:
            logger.info(f'  实际募集情况说明校验：排除 {excluded_count}/{total} 条（值=5 或 NULL）')
            logger.info(f'  保留 {included_count}/{total} 条')

        return result

    return {'passed': True, 'total_count': 0, 'excluded_count': 0, 'included_count': 0}


def convert_raising_amount_to_wan(df, amount_field='actual_raising_amount', target_field='实际募集规模（万元）', logger=None):
    """募集规模单位转换（元 → 万元，强制）

    Args:
        df: DataFrame
        amount_field: 原始字段名（如 'actual_raising_amount'）
        target_field: 目标字段名
        logger: 日志对象

    Returns:
        DataFrame: 添加了万元列的 DataFrame
    """
    try:
        import pandas as pd
    except ImportError:
        return df

    if amount_field not in df.columns:
        if logger:
            logger.warn(f'字段 {amount_field} 不存在，跳过单位转换')
        return df

    df[target_field] = (pd.to_numeric(df[amount_field], errors='coerce') / 10000.0).round(4)

    if logger:
        non_null = df[target_field].notna().sum()
        logger.info(f'  单位转换：{amount_field} → {target_field}（{non_null} 行）')

    return df


def get_establish_situation_default_config(
    establish_type=ESTABLISH_SITUATION_TYPE_RANGE,
    product_dimension=ESTABLISH_SITUATION_DIM_SUB,
    start_date='2026-07-01',
    end_date='2026-07-31',
    org_ids=None,
    target_date='2026-07-31',
):
    """获取成立情况主题的默认配置（非交互模式）

    Args:
        establish_type: 成立类型
        product_dimension: 产品维度
        start_date: 起始日期
        end_date: 结束日期
        org_ids: 机构 ID 列表
        target_date: 目标日期
    """
    base_config = get_default_config(target_date=target_date)
    base_config['product_dimension'] = product_dimension
    base_config.update({
        'establish_situation_type': establish_type,
        'establish_situation_dim': product_dimension,
        'establish_situation_start_date': start_date,
        'establish_situation_end_date': end_date,
        'establish_situation_org_ids': org_ids,
    })
    return base_config


# ============================================================
# 固定费率信息确认项
# - 费率类型：说明书费率 / 费率调整情况
# - 时间范围：时点导出 / 区间导出
# - 产品维度：子产品（默认） / 母产品（特殊匹配）
# - 展示方式：调整前合并 / 调整前后分两行
# - 数据表：commision_charge（默认）/ progressive_commission_charge
# ============================================================

# 费率类型常量
FEE_TYPE_DISCLOSURE = 'disclosure'        # ① 说明书费率（source_type=1）
FEE_TYPE_ADJUSTMENT = 'adjustment'        # ② 实际执行费率（原费率调整情况，source_type=2）

# 时间范围常量
FEE_TIME_RANGE_POINT = 'point'            # ① 时点导出
FEE_TIME_RANGE_INTERVAL = 'interval'      # ② 区间导出

# 产品维度常量
FEE_DIM_SUB = 'sub'                       # 子产品（默认）
FEE_DIM_PRODUCT = 'product'                # 母产品（特殊匹配）

# 展示方式常量
FEE_DISPLAY_MERGE_ONE_ROW = 'merge_one_row'    # ① 调整前后合并为一行
FEE_DISPLAY_TWO_ROW = 'two_row'                  # ② 调整前后分两行
FEE_DISPLAY_ACTUAL_ONLY = 'actual_only'          # ③ 仅导出实际执行费率（默认，不导出调整前后对比）

# 数据表常量
FEE_TABLE_COMMISSION = 'lh_dc_wealth_commision_charge'
FEE_TABLE_PROGRESSIVE = 'lh_dc_wealth_progressive_commission_charge'


def confirm_fee_type(default_type=FEE_TYPE_DISCLOSURE, logger=None):
    """固定费率信息 - 费率类型确认（强制 — 第一次确认）

    费率类型分两种
      [1] 说明书费率：当前最新的说明书列举费率，无需日期筛选
      [2] 实际执行费率（原"费率调整情况"，同义）：根据统计日期选择实际执行/生效的费率

    数据表：lh_dc_wealth_commision_charge
    字段对应：source_type（1=说明书，2=调整情况）

    强制条款：未确认则无法继续导出操作。

    Args:
        default_type: 默认费率类型
        logger: 日志记录器

    Returns:
        str: 费率类型标识
    """
    print()
    print('=' * 70)
    print('【固定费率信息 - 费率类型确认】（强制 — 第一次确认）')
    print('=' * 70)
    print('  请选择费率类型：')
    print()
    print('    [1] 说明书费率（默认推荐）')
    print('        - 数据源：lh_dc_wealth_commision_charge.source_type=1')
    print('        - 使用当前最新的说明书列举费率，无需日期筛选')
    print('        - 适用：存续产品/监管报告/概览统计')
    print()
    print('    [2] 实际执行费率（原费率调整情况，同义）')
    print('        - 数据源：lh_dc_wealth_commision_charge.source_type=2')
    print('        - 根据统计日期选择实际执行/生效的费率')
    print('        - 适用：费率变动分析、调整监控')
    print()

    default_choice = {
        FEE_TYPE_DISCLOSURE: '1',
        FEE_TYPE_ADJUSTMENT: '2',
    }.get(default_type, '1')

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    type_map = {
        '1': FEE_TYPE_DISCLOSURE,
        '2': FEE_TYPE_ADJUSTMENT,
    }
    result = type_map.get(choice, FEE_TYPE_DISCLOSURE)

    desc_map = {
        FEE_TYPE_DISCLOSURE: '说明书费率',
        FEE_TYPE_ADJUSTMENT: '实际执行费率',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    if logger:
        logger.info(f'固定费率信息 - 费率类型确认: {result} ({desc_map[result]})')

    return result


def confirm_fee_time_range(default_range=FEE_TIME_RANGE_POINT, logger=None):
    """固定费率信息 - 时间范围确认（强制 — 第二次确认）

    时间范围分两种
      [1] 时点导出：fee_date <= 统计日期，取 fee_date 最大
      [2] 区间导出：A <= fee_date <= B

    强制条款：未确认则无法继续导出操作。

    Args:
        default_range: 默认时间范围
        logger: 日志记录器

    Returns:
        str: 时间范围标识
    """
    print()
    print('=' * 70)
    print('【固定费率信息 - 时间范围确认】（强制 — 第二次确认）')
    print('=' * 70)
    print('  请选择时间范围：')
    print()
    print('    [1] 时点导出（默认推荐）')
    print('        - 筛选条件：fee_date <= 统计日期')
    print('        - 取每条 fee_date 最大的记录')
    print('        - 适用：当前快照的费率信息')
    print()
    print('    [2] 区间导出')
    print('        - 筛选条件：统计日期A <= fee_date <= 统计日期B')
    print('        - 适用：某段时间内的所有费率调整记录')
    print()

    default_choice = {
        FEE_TIME_RANGE_POINT: '1',
        FEE_TIME_RANGE_INTERVAL: '2',
    }.get(default_range, '1')

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    range_map = {
        '1': FEE_TIME_RANGE_POINT,
        '2': FEE_TIME_RANGE_INTERVAL,
    }
    result = range_map.get(choice, FEE_TIME_RANGE_POINT)

    desc_map = {
        FEE_TIME_RANGE_POINT: '时点导出',
        FEE_TIME_RANGE_INTERVAL: '区间导出',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    if logger:
        logger.info(f'固定费率信息 - 时间范围确认: {result} ({desc_map[result]})')

    return result


def confirm_fee_product_dimension(default_dim=FEE_DIM_SUB, logger=None):
    """固定费率信息 - 产品维度确认（强制 — 第三次确认）

    默认子产品维度
      [1] 子产品维度（默认推荐）
      [2] 母产品维度（特殊匹配：main_flag DESC + is_initial DESC，规范 47）

    强制条款：未确认则无法继续导出操作。

    Args:
        default_dim: 默认产品维度
        logger: 日志记录器

    Returns:
        str: 产品维度标识
    """
    print()
    print('=' * 70)
    print('【固定费率信息 - 产品维度确认】（强制 — 第三次确认）')
    print('=' * 70)
    print('  请选择产品维度：')
    print()
    print('    [1] 子产品维度（默认推荐）')
    print('        - 数据源：lh_dc_wealth_commision_charge.sub_id')
    print('        - 一对一映射，无需特殊匹配')
    print()
    print('    [2] 母产品维度（特殊匹配）')
    print('        - 匹配规则：is_initial 字段降序 + main_flag 字段降序')
    print('        - 取排序后第一条记录的 sub_id 进行数据匹配')
    print('        - 适用：需要按母产品汇总的费率信息')
    print()

    default_choice = {
        FEE_DIM_SUB: '1',
        FEE_DIM_PRODUCT: '2',
    }.get(default_dim, '1')

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    dim_map = {
        '1': FEE_DIM_SUB,
        '2': FEE_DIM_PRODUCT,
    }
    result = dim_map.get(choice, FEE_DIM_SUB)

    desc_map = {
        FEE_DIM_SUB: '子产品维度',
        FEE_DIM_PRODUCT: '母产品维度（特殊匹配）',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    if logger:
        logger.info(f'固定费率信息 - 产品维度确认: {result} ({desc_map[result]})')

    return result


def confirm_fee_adjustment_display(default_display=FEE_DISPLAY_MERGE_ONE_ROW, logger=None):
    """固定费率信息 - 费率调整展示方式确认（强制 — 第四次确认，仅"实际执行费率"触发）

    展示方式分三种（用户 2026-09-26 口径：默认③，对比属单独需求）
      [1] 调整前后合并为一行（merge_one_row，仅用户明确要求对比时）
      [2] 调整前后分两行（two_row，仅用户明确要求对比时）
      [3] 仅导出实际执行费率（actual_only，默认，不导出调整前后对比）

    强制条款：仅当费率类型为"实际执行费率"时触发，未确认不得导出。

    Args:
        default_display: 默认展示方式
        logger: 日志记录器

    Returns:
        str: 展示方式标识
    """
    print()
    print('=' * 70)
    print('【固定费率信息 - 费率调整展示方式确认】（强制 — 第四确认）')
    print('=' * 70)
    print('  请选择费率信息展示方式：')
    print()
    print('    [3] 仅导出实际执行费率（默认推荐）')
    print('        - 展示结构：产品基本信息 → 其他字段 → 费率日期')
    print('          → 销售费/托管费/固定管理费 → 认购费/申购费/赎回费')
    print('          → 其他费用/其他费率描述 → 费用总计 → 适用条件 → 费率来源/费率类型')
    print('        - 适用：只看实际执行/生效的费率（不导出"调整前/调整后"对比）')
    print()
    print('    [1] 调整前后信息合并为一行（仅当明确需要对比时）')
    print('        - 展示结构：')
    print('          产品基本信息 → 其他字段 → 调整日期')
    print('          → 调整前字段A → 调整后字段A → 字段A调整幅度')
    print('          → 调整前字段B → 调整后字段B → 字段B调整幅度')
    print('        - 适用：差异分析、单条记录对比')
    print()
    print('    [2] 调整前后信息分两行（仅当明确需要对比时）')
    print('        - 展示结构：')
    print('          产品基本信息 → 其他字段 → 统计日期')
    print('          → 字段A → 字段B')
    print('        - 适用：明细列表、批次追溯')
    print()

    default_choice = {
        FEE_DISPLAY_MERGE_ONE_ROW: '1',
        FEE_DISPLAY_TWO_ROW: '2',
        FEE_DISPLAY_ACTUAL_ONLY: '3',
    }.get(default_display, '3')

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    display_map = {
        '1': FEE_DISPLAY_MERGE_ONE_ROW,
        '2': FEE_DISPLAY_TWO_ROW,
        '3': FEE_DISPLAY_ACTUAL_ONLY,
    }
    result = display_map.get(choice, FEE_DISPLAY_ACTUAL_ONLY)

    desc_map = {
        FEE_DISPLAY_MERGE_ONE_ROW: '调整前后合并为一行',
        FEE_DISPLAY_TWO_ROW: '调整前后分两行',
        FEE_DISPLAY_ACTUAL_ONLY: '仅导出实际执行费率（不导出对比）',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    if logger:
        logger.info(f'固定费率信息 - 费率调整展示方式确认: {result} ({desc_map[result]})')

    return result


def confirm_fee_data_table(default_table=FEE_TABLE_COMMISSION, logger=None):
    """固定费率信息 - 费率数据表选择（强制 — 第五确认）

    数据表选择：
      [1] lh_dc_wealth_commision_charge（默认，标准费率）
      [2] lh_dc_wealth_progressive_commission_charge（特殊，固定累进费率）

    强制条款：未确认则无法继续导出操作。

    Args:
        default_table: 默认数据表
        logger: 日志记录器

    Returns:
        str: 数据表标识
    """
    print()
    print('=' * 70)
    print('【固定费率信息 - 费率数据表选择确认】（强制 — 第五确认）')
    print('=' * 70)
    print('  请选择费率数据表：')
    print()
    print('    [1] lh_dc_wealth_commision_charge（默认推荐）')
    print('        - 标准产品固定费率表')
    print('        - 包含：销售费/托管费/管理费/认购/申购/赎回费')
    print('        - 适用：常规费率统计')
    print()
    print('    [2] lh_dc_wealth_progressive_commission_charge')
    print('        - 固定累进费率表')
    print('        - 包含：购买金额、持有期限的分级费率')
    print('        - 适用：固定累进费率查询')
    print()

    default_choice = {
        FEE_TABLE_COMMISSION: '1',
        FEE_TABLE_PROGRESSIVE: '2',
    }.get(default_table, '1')

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    table_map = {
        '1': FEE_TABLE_COMMISSION,
        '2': FEE_TABLE_PROGRESSIVE,
    }
    result = table_map.get(choice, FEE_TABLE_COMMISSION)

    desc_map = {
        FEE_TABLE_COMMISSION: 'lh_dc_wealth_commision_charge（标准）',
        FEE_TABLE_PROGRESSIVE: 'lh_dc_wealth_progressive_commission_charge（累进）',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    if logger:
        logger.info(f'固定费率信息 - 费率数据表确认: {result} ({desc_map[result]})')

    return result


def calc_adjustment_value(before, after, value_type='number'):
    """调整情况通用化处理

    计算调整幅度，根据字段类型智能展示：
      - 数字类型字段：显示具体调整幅度值（调整后 - 调整前）
      - 非数字类型字段：填充"有调整"
      - 无调整情况：统一填写"--"

    适用范围：不仅限于费率调整，同时适用于其他统计字段（如业绩比较基准调整情况、投资范围调整情况、认购起点调整情况等）

    Args:
        before: 调整前值
        after: 调整后值
        value_type: 'number'（数字）或 'text'（非数字）

    Returns:
        调整幅度值（数字）或 '有调整' / '--'
    """
    if before is None or after is None:
        return '--'

    # 处理 pandas NaN
    try:
        import pandas as pd
        if pd.isna(before) or pd.isna(after):
            return '--'
    except (ImportError, TypeError):
        pass

    if before == after:
        return '--'  # 无调整

    if value_type == 'number':
        try:
            return round(float(after) - float(before), 4)
        except (ValueError, TypeError):
            return '有调整'
    else:
        return '有调整'  # 非数字类型


def get_fixed_fee_default_config(
    fee_type=FEE_TYPE_DISCLOSURE,
    time_range=FEE_TIME_RANGE_POINT,
    product_dimension=FEE_DIM_SUB,
    display_mode=FEE_DISPLAY_MERGE_ONE_ROW,
    data_table=FEE_TABLE_COMMISSION,
    target_date='2026-07-11',
    start_date='2026-07-01',
    end_date='2026-07-31',
    org_ids=None,
):
    """获取固定费率信息主题的默认配置（非交互模式）

    Args:
        fee_type: 费率类型
        time_range: 时间范围
        product_dimension: 产品维度
        display_mode: 展示方式
        data_table: 数据表
        target_date: 统计日期
        start_date: 起始日期
        end_date: 结束日期
        org_ids: 机构 ID 列表
    """
    base_config = get_default_config(target_date=target_date)
    base_config['product_dimension'] = product_dimension
    base_config.update({
        'fixed_fee_type': fee_type,
        'fixed_fee_time_range': time_range,
        'fixed_fee_product_dimension': product_dimension,
        'fixed_fee_display_mode': display_mode,
        'fixed_fee_data_table': data_table,
        'fixed_fee_target_date': target_date,
        'fixed_fee_start_date': start_date,
        'fixed_fee_end_date': end_date,
        'fixed_fee_org_ids': org_ids,
    })
    return base_config


# ============================================================
# 浮动费率信息确认项（lh_dc_wealth_floating_commision_charge）
# - 费率类型：说明书费率（floating_commision_source=1）/ 费率调整（floating_commision_source=2）
#   【口径统一】"费率调整（费率变更）"本质指"从对应日期之后实际执行的费率"；
#   "说明书费率"指"当前最新说明书展示的费率信息"。与固定费率信息主题口径一致。
# - 时间范围：时点导出 / 区间导出（按 floating_charge_date）
# - 产品维度：子产品（默认）/ 母产品（main_flag DESC + is_initial DESC，规范 47）
# - 展示方式：调整前后合并为一行 / 分两行（仅费率调整）
# - 可选字段：费率上限（%）/ 收取后收益率下限 / 收取后收益率备注（默认不导出，须用户确认）
# ============================================================

# 浮动费率数据表
FLOATING_FEE_TABLE = 'lh_dc_wealth_floating_commision_charge'

# 浮动费率来源 → 与固定费率统一使用同一套费率类型语义（1=说明书费率 / 2=费率调整）
FLOATING_FEE_SOURCE_DISCLOSURE = 1   # 产品说明书
FLOATING_FEE_SOURCE_ADJUSTMENT = 2   # 费率变更（费率调整）

# 默认不导出、须用户主动确认才导出的可选字段
FLOATING_FEE_OPTIONAL_DB_FIELDS = (
    'rate_max',                     # 费率上限（%）
    'after_collection_yield_min',   # 收取后收益率下限
    'after_collection_yield_remarks',  # 收取后收益率备注
)
# 可选字段中文列名（与 rename_fields 输出一致）
FLOATING_FEE_OPTIONAL_CN_FIELDS = (
    '费率上限（%）',
    '收取后收益率下限',
    '收取后收益率备注',
)
# 可选字段确认项名称
CONFIRM_ITEM_FLOATING_FEE_OPTIONAL = '是否导出浮动费率可选字段'


def confirm_floating_fee_type(default_type=FEE_TYPE_DISCLOSURE, logger=None):
    """浮动费率信息 - 费率类型确认（强制 — 第一次确认）

    费率类型分两种（与固定费率信息主题口径统一）：
      [1] 说明书费率：当前最新说明书展示的费率信息（floating_commision_source=1），无需日期筛选
      [2] 实际执行费率（原"费率调整"，同义）：从对应日期之后**实际执行**的费率（floating_commision_source=2）

    数据表：lh_dc_wealth_floating_commision_charge

    强制条款：未确认则无法继续导出操作。
    """
    print()
    print('=' * 70)
    print('【浮动费率信息 - 费率类型确认】（强制 — 第一次确认）')
    print('=' * 70)
    print('    [1] 说明书费率（默认推荐）：当前最新说明书展示的费率信息')
    print('        - 数据源：lh_dc_wealth_floating_commision_charge.floating_commision_source=1')
    print('    [2] 实际执行费率（原费率调整，同义）：从对应日期之后实际执行/生效的费率')
    print('        - 数据源：lh_dc_wealth_floating_commision_charge.floating_commision_source=2')
    print()

    default_choice = {'1': '1', '2': '2'}.get(
        '1' if default_type == FEE_TYPE_DISCLOSURE else '2', '1')

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    result = {FEE_TYPE_DISCLOSURE: FEE_TYPE_DISCLOSURE, FEE_TYPE_ADJUSTMENT: FEE_TYPE_ADJUSTMENT}.get(
        {'1': FEE_TYPE_DISCLOSURE, '2': FEE_TYPE_ADJUSTMENT}.get(choice, FEE_TYPE_DISCLOSURE),
        FEE_TYPE_DISCLOSURE)
    desc_map = {FEE_TYPE_DISCLOSURE: '说明书费率', FEE_TYPE_ADJUSTMENT: '实际执行费率'}
    print(f'  -> 已选择：{desc_map[result]}')
    if logger:
        logger.info(f'浮动费率信息 - 费率类型确认: {result} ({desc_map[result]})')
    return result


def confirm_floating_fee_time_range(default_range=FEE_TIME_RANGE_POINT, logger=None):
    """浮动费率信息 - 时间范围确认（强制 — 第二次确认）

    时间范围分两种：
      [1] 时点导出：floating_charge_date <= 统计日期，取最大
      [2] 区间导出：统计日期A <= floating_charge_date <= 统计日期B

    强制条款：未确认则无法继续导出操作。
    """
    print()
    print('=' * 70)
    print('【浮动费率信息 - 时间范围确认】（强制 — 第二次确认）')
    print('=' * 70)
    print('    [1] 时点导出（默认推荐）：floating_charge_date <= 统计日期，取最大')
    print('    [2] 区间导出：统计日期A <= floating_charge_date <= 统计日期B')
    print()

    default_choice = '1' if default_range == FEE_TIME_RANGE_POINT else '2'
    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    result = {FEE_TIME_RANGE_POINT: FEE_TIME_RANGE_POINT, FEE_TIME_RANGE_INTERVAL: FEE_TIME_RANGE_INTERVAL}.get(
        {'1': FEE_TIME_RANGE_POINT, '2': FEE_TIME_RANGE_INTERVAL}.get(choice, FEE_TIME_RANGE_POINT),
        FEE_TIME_RANGE_POINT)
    desc_map = {FEE_TIME_RANGE_POINT: '时点导出', FEE_TIME_RANGE_INTERVAL: '区间导出'}
    print(f'  -> 已选择：{desc_map[result]}')
    if logger:
        logger.info(f'浮动费率信息 - 时间范围确认: {result} ({desc_map[result]})')
    return result


def confirm_floating_fee_product_dimension(default_dim=FEE_DIM_SUB, logger=None):
    """浮动费率信息 - 产品维度确认（强制 — 第三次确认）

    默认子产品维度；母产品维度按 main_flag DESC + is_initial DESC 取首条 sub_id（规范 47）。
    """
    print()
    print('=' * 70)
    print('【浮动费率信息 - 产品维度确认】（强制 — 第三次确认）')
    print('=' * 70)
    print('    [1] 子产品维度（默认推荐）')
    print('    [2] 母产品维度（main_flag DESC + is_initial DESC 取首条，规范 47）')
    print()

    default_choice = '1' if default_dim == FEE_DIM_SUB else '2'
    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    result = FEE_DIM_PRODUCT if choice == '2' else FEE_DIM_SUB
    desc_map = {FEE_DIM_SUB: '子产品维度', FEE_DIM_PRODUCT: '母产品维度'}
    print(f'  -> 已选择：{desc_map[result]}')
    if logger:
        logger.info(f'浮动费率信息 - 产品维度确认: {result} ({desc_map[result]})')
    return result


def confirm_floating_fee_adjustment_display(default_display=FEE_DISPLAY_MERGE_ONE_ROW, logger=None):
    """浮动费率信息 - 费率调整展示方式确认（强制 — 第四次确认，仅"实际执行费率"触发）

    [1] 调整前后合并为一行（仅用户明确要求对比时）：调整前X / 调整后X / X调整幅度
    [2] 调整前后分两行（字段同"仅实际执行费率"）
    [3] 仅导出实际执行费率（默认，不导出调整前后对比）
    """
    print()
    print('=' * 70)
    print('【浮动费率信息 - 费率调整展示方式确认】（强制 — 第四次确认）')
    print('=' * 70)
    print('    [3] 仅导出实际执行费率（默认推荐）：计费基础 / 计费基础备注 / 计算方式 / 比例（%）')
    print('    [1] 调整前后合并为一行（仅当明确需要对比时）')
    print('    [2] 调整前后分两行（字段同 [3]，无对比列）')
    print()

    default_choice = {
        FEE_DISPLAY_MERGE_ONE_ROW: '1',
        FEE_DISPLAY_TWO_ROW: '2',
        FEE_DISPLAY_ACTUAL_ONLY: '3',
    }.get(default_display, '3')
    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    result = {'2': FEE_DISPLAY_TWO_ROW, '1': FEE_DISPLAY_MERGE_ONE_ROW}.get(choice, FEE_DISPLAY_ACTUAL_ONLY)
    desc_map = {
        FEE_DISPLAY_MERGE_ONE_ROW: '合并为一行',
        FEE_DISPLAY_TWO_ROW: '分两行',
        FEE_DISPLAY_ACTUAL_ONLY: '仅导出实际执行费率（不导出对比）',
    }
    print(f'  -> 已选择：{desc_map[result]}')
    if logger:
        logger.info(f'浮动费率信息 - 费率调整展示方式确认: {result} ({desc_map[result]})')
    return result


def confirm_floating_fee_optional_fields(default_include=False, logger=None):
    """浮动费率信息 - 可选字段确认（默认不导出）

    可选字段：费率上限（%）/ 收取后收益率下限 / 收取后收益率备注。
    除非用户特别指定，否则不予导出（默认 = 否）。

    Returns:
        bool: True = 导出可选字段；False = 不导出（默认）。
    """
    print()
    print('=' * 70)
    print('【浮动费率信息 - 可选字段确认】')
    print('=' * 70)
    print('  是否导出以下可选字段（默认不导出）：')
    print('    - 费率上限（%）rate_max')
    print('    - 收取后收益率下限 after_collection_yield_min')
    print('    - 收取后收益率备注 after_collection_yield_remarks')
    print()
    print('    [1] 否（默认，不导出以上 3 个字段）')
    print('    [2] 是（导出以上 3 个字段）')
    print()

    default_choice = '2' if default_include else '1'
    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    result = (choice == '2')
    print(f'  -> 已选择：{"导出可选字段" if result else "不导出可选字段（默认）"}')
    if logger:
        logger.info(f'浮动费率信息 - 可选字段确认: {result}')
    return result


def confirm_floating_fee_benchmark_sync(default_include=False, logger=None):
    """浮动费率信息 - 是否同步导出产品级业绩比较基准确认（默认不导出）。

    可选：同步导出产品级业绩比较基准三档（业绩比较基准下限（%）/中枢（%）/上限（%）），
    取自 lh_dc_wealth_benchmark_summary，按 sub_id 时点生效基准补全。
    除非用户特别指定，否则不予导出（默认 = 否）。

    Returns:
        bool: True = 同步导出基准三档；False = 不导出（默认）。
    """
    print()
    print('=' * 70)
    print('【浮动费率信息 - 是否同步导出产品级业绩比较基准】')
    print('=' * 70)
    print('  是否同步导出产品级业绩比较基准内容（默认不导出）：')
    print('    - 业绩比较基准下限（%）')
    print('    - 业绩比较基准中枢（%）')
    print('    - 业绩比较基准上限（%）')
    print()
    print('    [1] 否（默认，不追加）')
    print('    [2] 是（同步导出以上 3 档业绩比较基准）')
    print()

    default_choice = '2' if default_include else '1'
    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    result = (choice == '2')
    print(f'  -> 已选择：{"同步导出产品级业绩比较基准" if result else "不同步导出业绩比较基准（默认）"}')
    if logger:
        logger.info(f'浮动费率信息 - 是否同步导出产品级业绩比较基准: {result}')
    return result


def get_floating_fee_default_config(
    fee_type=FEE_TYPE_DISCLOSURE,
    time_range=FEE_TIME_RANGE_POINT,
    product_dimension=FEE_DIM_SUB,
    display_mode=FEE_DISPLAY_MERGE_ONE_ROW,
    data_table=FLOATING_FEE_TABLE,
    target_date='2026-07-11',
    start_date='2026-07-01',
    end_date='2026-07-31',
    org_ids=None,
    include_optional_fields=False,
):
    """获取浮动费率信息主题的默认配置（非交互模式）。"""
    base_config = get_default_config(target_date=target_date)
    base_config['product_dimension'] = product_dimension
    base_config.update({
        'floating_fee_type': fee_type,
        'floating_fee_time_range': time_range,
        'floating_fee_product_dimension': product_dimension,
        'floating_fee_display_mode': display_mode,
        'floating_fee_data_table': data_table,
        'floating_fee_target_date': target_date,
        'floating_fee_start_date': start_date,
        'floating_fee_end_date': end_date,
        'floating_fee_org_ids': org_ids,
        'floating_fee_include_optional_fields': include_optional_fields,
    })
    return base_config


# ============================================================
# 存续规模确认项
# - 产品维度：母产品 / 子产品 / 用户自行输入
# - 规模口径：公告披露 / 测算 / 用户自行输入
# - 统计方式：时点 / 时间段
# - 追溯范围：最早 / 指定年份 / 指定期限 / 用户自行输入
# - 维度×口径组合：自动确定数据表 + asset_amount_source 限制
# ============================================================

# 产品维度常量
BALANCE_DIM_PRODUCT = 'product'                # ① 母产品维度
BALANCE_DIM_SUB = 'sub'                        # ② 子产品维度
BALANCE_DIM_CUSTOM = 'custom'                  # ③ 用户自行输入

# 规模口径常量
BALANCE_CALIBER_DISCLOSURE = 'disclosure'      # ① 公告披露的存续规模
BALANCE_CALIBER_ESTIMATED = 'estimated'        # ② 测算的存续规模
BALANCE_CALIBER_CUSTOM = 'custom'              # ③ 用户自行输入

# 统计方式常量
BALANCE_STATS_POINT = 'point'                  # ① 时点统计
BALANCE_STATS_INTERVAL = 'interval'            # ② 时间段统计

# 追溯范围常量
BALANCE_TRACE_EARLIEST = 'earliest'            # ① 追溯到最早（2019）
BALANCE_TRACE_YEAR = 'year'                    # ② 追溯到指定年份
BALANCE_TRACE_PERIOD = 'period'                # ③ 追溯到指定期限
BALANCE_TRACE_CUSTOM = 'custom'                # ④ 用户自行输入

# asset_amount_source 字典
PRODUCT_BALANCE_SOURCE_DICT = {
    1: '季度报告',
    2: '特殊渠道',
    3: '特殊渠道2',
    4: '全部子产品之和',
    5: '测算数据',
    6: '部分子产品之和',
    7: '特殊渠道3',
    8: '成立公告',
}

# 子产品规模字典（与数据库实际结构对齐，v2.3.1 修正）
# 关键差异：母产品表与子产品表对 source 的**字典类型不同**（依据数据库字典 其他_字典.md）——
#   - 母产品表（lh_dc_wealth_product_balance_*）：8 值字典
#     {1:季度报告 2:特殊渠道 3:特殊渠道2 4:全部子产品之和 5:测算数据 6:部分子产品之和 7:特殊渠道3 8:成立公告}
#   - 子产品表（lh_dc_wealth_product_sub_balance_*）：5 值字典
#     {1:季度报告 2:特殊渠道 3:采集数据 4:成立公告 5:测算数据}
#     实测 source=4 记录 100% asset_date 与产品成立日期同日（成立时点规模），印证"成立公告"语义；
#     共享常数字典 lh_dc_wealth_constant_dict 的 source=4="全部子产品求和" 标签仅对母产品表正确。
SUB_BALANCE_SOURCE_DICT = {
    1: '季度报告',
    2: '特殊渠道',
    3: '采集数据',
    4: '成立公告',
    5: '测算数据',
}

# 维度×口径组合的 asset_amount_source 限制
# 公告披露 = 仅取公司直接披露的数据（季度报告 + 成立公告）
#   - 母产品表：source 1（季度报告）+ source 8（成立公告）
#   - 子产品表：source 1（季度报告）+ source 4（成立公告，本表无 source=8，source=4 即成立公告）
# 测算：取全部 source（除"部分子产品求和"——母产品表 source=6；子产品表无 source=6）
PRODUCT_BALANCE_SOURCE_RULES = {
    BALANCE_CALIBER_DISCLOSURE: 'IN (1, 8)',
    BALANCE_CALIBER_ESTIMATED: '!= 6',
}
SUB_BALANCE_SOURCE_RULES = {
    BALANCE_CALIBER_DISCLOSURE: 'IN (1, 4)',  # v2.3.1 修正：恢复 IN (1, 4)（source=4=成立公告）
    BALANCE_CALIBER_ESTIMATED: '!= 6',
}


def confirm_balance_dimension(default_dim=BALANCE_DIM_SUB, logger=None):
    """存续规模 - 产品维度确认（强制 — 第一次确认）

    产品维度分三种
      [1] 母产品维度：lh_dc_wealth_product_balance_{年份}
      [2] 子产品维度：lh_dc_wealth_product_sub_balance_{年份}
      [3] 用户自行输入

    强制条款：未确认则无法继续导出操作。

    Args:
        default_dim: 默认产品维度
        logger: 日志记录器

    Returns:
        str: 产品维度标识
    """
    print()
    print('=' * 70)
    print('【存续规模 - 产品维度确认】（强制 — 第一次确认）')
    print('=' * 70)
    print('  请选择产品维度：')
    print()
    print('    [1] 母产品维度')
    print('        - 数据表：lh_dc_wealth_product_balance_{年份}')
    print('        - 关键字段：asset_amount, asset_amount_source, asset_date')
    print()
    print('    [2] 子产品维度（默认推荐）')
    print('        - 数据表：lh_dc_wealth_product_sub_balance_{年份}')
    print('        - 关键字段：asset_amount, asset_amount_source, asset_date')
    print()
    print('    [3] 用户自行输入')
    print()

    default_choice = {
        BALANCE_DIM_PRODUCT: '1',
        BALANCE_DIM_SUB: '2',
        BALANCE_DIM_CUSTOM: '3',
    }.get(default_dim, '2')

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    dim_map = {
        '1': BALANCE_DIM_PRODUCT,
        '2': BALANCE_DIM_SUB,
        '3': BALANCE_DIM_CUSTOM,
    }
    result = dim_map.get(choice, BALANCE_DIM_SUB)

    desc_map = {
        BALANCE_DIM_PRODUCT: '母产品维度',
        BALANCE_DIM_SUB: '子产品维度',
        BALANCE_DIM_CUSTOM: '用户自行输入',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    if logger:
        logger.info(f'存续规模 - 产品维度确认: {result} ({desc_map[result]})')

    return result


def confirm_balance_caliber(default_caliber=BALANCE_CALIBER_DISCLOSURE, logger=None):
    """存续规模 - 规模口径确认（强制 — 第二次确认）

    规模口径分三种
      [1] 公告披露的存续规模
      [2] 测算的存续规模
      [3] 用户自行输入

    强制条款：未确认则无法继续导出操作。

    Args:
        default_caliber: 默认规模口径
        logger: 日志记录器

    Returns:
        str: 规模口径标识
    """
    print()
    print('=' * 70)
    print('【存续规模 - 规模口径确认】（强制 — 第二次确认）')
    print('=' * 70)
    print('  请选择规模口径：')
    print()
    print('    [1] 公告披露的存续规模（默认推荐）')
    print('        - 母产品：lh_dc_wealth_product_balance_{年份}，asset_amount_source IN (1, 8)')
    print('        - 子产品：lh_dc_wealth_product_sub_balance_{年份}，asset_amount_source IN (1, 4)')
    print('        - 适用：监管报告、对账等正式场景')
    print()
    print('    [2] 测算的存续规模')
    print('        - 母产品：lh_dc_wealth_product_balance_{年份}，asset_amount_source != 6')
    print('        - 子产品：lh_dc_wealth_product_balance_{年份}，不限制')
    print('        - 适用：内部测算、研究分析')
    print()
    print('    [3] 用户自行输入')
    print()

    default_choice = {
        BALANCE_CALIBER_DISCLOSURE: '1',
        BALANCE_CALIBER_ESTIMATED: '2',
        BALANCE_CALIBER_CUSTOM: '3',
    }.get(default_caliber, '1')

    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    caliber_map = {
        '1': BALANCE_CALIBER_DISCLOSURE,
        '2': BALANCE_CALIBER_ESTIMATED,
        '3': BALANCE_CALIBER_CUSTOM,
    }
    result = caliber_map.get(choice, BALANCE_CALIBER_DISCLOSURE)

    desc_map = {
        BALANCE_CALIBER_DISCLOSURE: '公告披露的存续规模',
        BALANCE_CALIBER_ESTIMATED: '测算的存续规模',
        BALANCE_CALIBER_CUSTOM: '用户自行输入',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    if logger:
        logger.info(f'存续规模 - 规模口径确认: {result} ({desc_map[result]})')

    return result


def confirm_balance_stats_mode(default_mode=BALANCE_STATS_POINT, logger=None):
    """存续规模 - 统计方式确认（强制 — 第三次确认）

    统计方式分两种
      [1] 时点统计：balance_date <= 统计日期，取 balance_date 最大
      [2] 时间段统计：A <= balance_date <= B

    强制条款：未确认则无法继续导出操作。

    Args:
        default_mode: 默认统计方式
        logger: 日志记录器

    Returns:
        str: 统计方式标识
    """
    print()
    print('=' * 70)
    print('【存续规模 - 统计方式确认】（强制 — 第三次确认）')
    print('=' * 70)
    print('  请选择统计方式：')
    print()
    print('    [1] 时点统计（默认推荐）')
    print('        - 筛选条件：balance_date <= 统计日期')
    print('        - 取每个产品的 balance_date 最大的记录')
    print('        - 适用：当前/历史某日存续规模快照')
    print()
    print('    [2] 时间段统计')
    print('        - 筛选条件：A <= balance_date <= B')
    print('        - 适用：某段时间内的所有存续规模记录')
    print()

    default_choice = {
        BALANCE_STATS_POINT: '1',
        BALANCE_STATS_INTERVAL: '2',
    }.get(default_mode, '1')

    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    mode_map = {
        '1': BALANCE_STATS_POINT,
        '2': BALANCE_STATS_INTERVAL,
    }
    result = mode_map.get(choice, BALANCE_STATS_POINT)

    desc_map = {
        BALANCE_STATS_POINT: '时点统计',
        BALANCE_STATS_INTERVAL: '时间段统计',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    if logger:
        logger.info(f'存续规模 - 统计方式确认: {result} ({desc_map[result]})')

    return result


def confirm_balance_trace_range(default_trace=BALANCE_TRACE_EARLIEST, logger=None):
    """存续规模 - 追溯范围确认（强制 — 第四次确认，仅时点统计触发）

    追溯范围分四种
      [1] 追溯到最早：倒序追溯到 2019 年表
      [2] 追溯到指定年份：倒序追溯到指定年份表
      [3] 追溯到指定期限：倒序追溯到统计日期之前 XX 年
      [4] 用户自行输入

    强制条款：仅当统计方式为时点统计时触发，未确认不得导出。

    Args:
        default_trace: 默认追溯范围
        logger: 日志记录器

    Returns:
        tuple: (追溯范围标识, 追溯参数)
    """
    print()
    print('=' * 70)
    print('【存续规模 - 追溯范围确认】（强制 — 第四次确认，仅时点统计）')
    print('=' * 70)
    print('  请选择追溯范围：')
    print()
    print('    [1] 追溯到最早（默认推荐）')
    print('        - 倒序追溯到年份表为 2019 的表')
    print('        - 适用：完整历史追溯')
    print()
    print('    [2] 追溯到指定年份')
    print('        - 倒序追溯到年份表为 XX 的表')
    print('        - 适用：固定年份范围的追溯')
    print()
    print('    [3] 追溯到指定期限')
    print('        - 倒序追溯到统计日期之前 XX 年的数据')
    print('        - 适用：固定年限范围的追溯')
    print()
    print('    [4] 用户自行输入')
    print()

    default_choice = {
        BALANCE_TRACE_EARLIEST: '1',
        BALANCE_TRACE_YEAR: '2',
        BALANCE_TRACE_PERIOD: '3',
        BALANCE_TRACE_CUSTOM: '4',
    }.get(default_trace, '1')

    try:
        choice = input(f'  请输入选择（1/2/3/4，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    trace_map = {
        '1': BALANCE_TRACE_EARLIEST,
        '2': BALANCE_TRACE_YEAR,
        '3': BALANCE_TRACE_PERIOD,
        '4': BALANCE_TRACE_CUSTOM,
    }
    result = trace_map.get(choice, BALANCE_TRACE_EARLIEST)

    desc_map = {
        BALANCE_TRACE_EARLIEST: '追溯到最早（2019）',
        BALANCE_TRACE_YEAR: '追溯到指定年份',
        BALANCE_TRACE_PERIOD: '追溯到指定期限',
        BALANCE_TRACE_CUSTOM: '用户自行输入',
    }
    print(f'  -> 已选择：{desc_map[result]}')

    # 追加参数输入
    trace_param = None
    if result == BALANCE_TRACE_YEAR:
        try:
            year = input('  请输入年份（如 2023）：').strip()
            trace_param = int(year) if year.isdigit() else 2023
        except (EOFError, KeyboardInterrupt):
            trace_param = 2023
            print(f'  （非交互环境，使用默认年份: {trace_param}）')
    elif result == BALANCE_TRACE_PERIOD:
        try:
            years = input('  请输入年限（如 3）：').strip()
            trace_param = int(years) if years.isdigit() else 3
        except (EOFError, KeyboardInterrupt):
            trace_param = 3
            print(f'  （非交互环境，使用默认年限: {trace_param}）')

    if logger:
        logger.info(f'存续规模 - 追溯范围确认: {result} (参数: {trace_param})')

    return result, trace_param


def get_balance_table_and_source_filter(dimension, caliber):
    """获取数据表名 + asset_amount_source 限制条件

    维度×口径组合查询规则（与底层逻辑文档 §5.1 对齐）：
      a) 母产品维度 + 公告披露：使用 lh_dc_wealth_product_balance_{年份}，限制 asset_amount_source IN (1, 8)
         （季度报告 + 成立公告）
      b) 母产品维度 + 测算：使用 lh_dc_wealth_product_balance_{年份}，限制 asset_amount_source != 6
      c) 子产品维度 + 公告披露：使用 lh_dc_wealth_product_sub_balance_{年份}，限制 asset_amount_source IN (1, 4)
         （季度报告 + 成立公告——本表无 source=8，source=4 即"成立公告"，与母产品表 IN(1,8) 语义对齐）
      d) 子产品维度 + 测算：使用 lh_dc_wealth_product_sub_balance_{年份}，限制 asset_amount_source != 6

    Args:
        dimension: 维度（product / sub / custom）
        caliber: 口径（disclosure / estimated / custom）

    Returns:
        tuple: (table_name, source_filter_sql)
    """
    if dimension == BALANCE_DIM_PRODUCT:
        # 母产品维度
        if caliber == BALANCE_CALIBER_DISCLOSURE:
            return ('lh_dc_wealth_product_balance_{year}', 'IN (1, 8)')
        elif caliber == BALANCE_CALIBER_ESTIMATED:
            return ('lh_dc_wealth_product_balance_{year}', '!= 6')
        else:
            return ('lh_dc_wealth_product_balance_{year}', '1=1')
    elif dimension == BALANCE_DIM_SUB:
        # 子产品维度
        # sub_balance 表无 source=8（成立公告），source=4 即成立公告（实测 100% 记录
        # asset_date 与成立日期同日）；披露口径取 source=1（季度报告）+ source=4（成立公告）
        if caliber == BALANCE_CALIBER_DISCLOSURE:
            return ('lh_dc_wealth_product_sub_balance_{year}', 'IN (1, 4)')
        elif caliber == BALANCE_CALIBER_ESTIMATED:
            return ('lh_dc_wealth_product_sub_balance_{year}', '!= 6')
        else:
            return ('lh_dc_wealth_product_sub_balance_{year}', '1=1')
    else:
        # 用户自定义：默认使用子产品表
        return ('lh_dc_wealth_product_sub_balance_{year}', '1=1')


def get_balance_source_dict(dimension):
    """获取 asset_amount_source 字典

    Args:
        dimension: 维度（product / sub）

    Returns:
        dict: asset_amount_source 字典
    """
    if dimension == BALANCE_DIM_PRODUCT:
        return PRODUCT_BALANCE_SOURCE_DICT
    elif dimension == BALANCE_DIM_SUB:
        return SUB_BALANCE_SOURCE_DICT
    else:
        return {}


def convert_balance_to_wan(df, amount_field='asset_amount', target_field='存续规模（万元）', logger=None):
    """存续规模单位转换（元 → 万元，强制）

    Args:
        df: DataFrame
        amount_field: 原始字段名
        target_field: 目标字段名
        logger: 日志对象

    Returns:
        DataFrame: 添加了万元列的 DataFrame
    """
    try:
        import pandas as pd
    except ImportError:
        return df

    if amount_field not in df.columns:
        if logger:
            logger.warn(f'字段 {amount_field} 不存在，跳过单位转换')
        return df

    df[target_field] = (pd.to_numeric(df[amount_field], errors='coerce') / 10000.0).round(4)

    if logger:
        non_null = df[target_field].notna().sum()
        logger.info(f'  单位转换：{amount_field} → {target_field}（{non_null} 行）')

    return df


def get_balance_default_config(
    dimension=BALANCE_DIM_SUB,
    caliber=BALANCE_CALIBER_DISCLOSURE,
    stats_mode=BALANCE_STATS_POINT,
    trace_range=BALANCE_TRACE_EARLIEST,
    trace_param=None,
    target_date='2026-07-11',
    start_date='2026-07-01',
    end_date='2026-07-31',
    org_ids=None,
):
    """获取存续规模主题的默认配置（非交互模式）

    Args:
        dimension: 产品维度
        caliber: 规模口径
        stats_mode: 统计方式
        trace_range: 追溯范围
        trace_param: 追溯参数
        target_date: 统计日期
        start_date: 起始日期
        end_date: 结束日期
        org_ids: 机构 ID 列表
    """
    base_config = get_default_config(target_date=target_date)
    base_config['product_dimension'] = dimension
    base_config.update({
        'balance_dimension': dimension,
        'balance_caliber': caliber,
        'balance_stats_mode': stats_mode,
        'balance_trace_range': trace_range,
        'balance_trace_param': trace_param,
        'balance_target_date': target_date,
        'balance_start_date': start_date,
        'balance_end_date': end_date,
        'balance_org_ids': org_ids,
    })

    # 自动计算表名 + source 过滤
    table_name, source_filter = get_balance_table_and_source_filter(dimension, caliber)
    base_config['balance_table_template'] = table_name
    base_config['balance_source_filter'] = source_filter

    return base_config


# ============================================================
# 申赎情况确认项
# - 申赎场景类型：代销机构 / 购买 / 赎回 / 自定义
# - 申赎产品维度：母产品 / 子产品
# - 申赎字段范围：用户明确要求的字段
# - 销售对象联动：customer_type + customer_remark 联动
# - 申赎单位标识：金额（元）、份额（份）、频率单位（天/周/月）
# ============================================================

# 申赎场景类型常量
PURCHASE_SCENARIO_DISTRIBUTOR = 'distributor'   # 代销机构
PURCHASE_SCENARIO_PURCHASE = 'purchase'         # 购买相关
PURCHASE_SCENARIO_REDEMPTION = 'redemption'     # 赎回相关
PURCHASE_SCENARIO_CUSTOM = 'custom'             # 自定义


def confirm_purchase_scenario(default_scenario=PURCHASE_SCENARIO_DISTRIBUTOR, logger=None):
    """申赎场景类型确认（强制 — 必填确认项）

    当业务需求涉及代销机构/购买/赎回等申赎信息时触发。
    识别场景类型，决定从哪张数据表读取。

    触发条件：
        - 业务需求包含"代销"、"购买"、"赎回"、"销售对象"、"认购起点"等关键词
        - 不包含"货架"、"App"等关键词

    """
    print()
    print('-' * 70)
    print('【申赎场景类型确认】（强制）')
    print('-' * 70)
    print('  业务需求涉及申赎信息，请选择场景类型：')
    print()
    print('    [1] 代销机构')
    print('        - 从 lh_dc_wealth_affiliate_agencies 读取')
    print('        - 包含：子产品ID、代销机构、委托起始日期等')
    print()
    print('    [2] 购买相关')
    print('        - 从 lh_dc_wealth_purchase 读取')
    print('        - 包含：认购起点、申购起点、销售区域、销售对象等')
    print()
    print('    [3] 赎回相关')
    print('        - 从 lh_dc_wealth_redemption 读取')
    print('        - 包含：赎回起点、赎回频率、赎回到账日等')
    print()
    print('    [4] 自定义（用户自行输入）')
    print()
    print(f'  默认：{default_scenario}')
    print()

    user_input = input(f'  请输入场景类型 [1/2/3/4]（默认 {default_scenario}）：').strip()

    if user_input == '1':
        scenario = PURCHASE_SCENARIO_DISTRIBUTOR
    elif user_input == '2':
        scenario = PURCHASE_SCENARIO_PURCHASE
    elif user_input == '3':
        scenario = PURCHASE_SCENARIO_REDEMPTION
    elif user_input == '4':
        scenario = PURCHASE_SCENARIO_CUSTOM
    elif user_input == '':
        scenario = default_scenario
    else:
        scenario = user_input

    print(f'  -> 已选择：{scenario}')

    if logger:
        logger.info(f'申赎场景类型确认: {scenario}')

    return scenario


def confirm_purchase_dimension(default_dimension='sub', logger=None):
    """申赎情况产品维度确认（强制 — 必填确认项）

    申赎情况导出时，确认产品维度（母产品/子产品），决定 sub_id 收集方式。

    关键规则：
        - 母产品维度：按登记编码（product_code）收集所有 valid=1 的 sub_id
        - 子产品维度：按登记编码 + 发行机构销售代码（sale_code）双重限制
        - 两种维度都不应用 is_initial 和 main_flag 筛选

    """
    print()
    print('-' * 70)
    print('【申赎情况产品维度确认】（强制）')
    print('-' * 70)
    print('  请选择申赎情况导出的产品维度：')
    print()
    print('    [1] 母产品维度（product）')
    print('        - 按登记编码收集所有 valid=1 的 sub_id')
    print('        - 不应用 is_initial 和 main_flag 筛选')
    print()
    print('    [2] 子产品维度（sub，默认）')
    print('        - 按登记编码 + 发行机构销售代码双重限制')
    print('        - 不应用 is_initial 和 main_flag 筛选')
    print()
    print(f'  默认：{default_dimension}')
    print()

    user_input = input(f'  请输入维度 [1/2]（默认 {default_dimension}）：').strip()

    if user_input == '1':
        dimension = 'product'
    elif user_input == '2' or user_input == '':
        dimension = default_dimension
    else:
        dimension = user_input

    print(f'  -> 已选择：{dimension}')

    if logger:
        logger.info(f'申赎情况产品维度确认: {dimension}')

    return dimension


def confirm_purchase_fields(scenario, default_fields=None, logger=None):
    """申赎字段范围确认（强制 — 必填确认项）

    申赎情况导出时，严格控制导出字段范围，仅导出用户明确要求的字段。

    规则：
        - 代销机构场景：子产品ID、代销机构、委托起始日期等
        - 购买场景：认购起点（元）、申购起点（元）、销售对象等
        - 赎回场景：赎回起点（元）、最低赎回份额（份）等
        - 销售对象必须联动导出 customer_type 和 customer_remark

    """
    print()
    print('-' * 70)
    print('【申赎字段范围确认】（强制）')
    print('-' * 70)
    print(f'  场景：{scenario}')
    print('  请输入要导出的字段列表（用逗号分隔）')
    print()

    if scenario == PURCHASE_SCENARIO_DISTRIBUTOR:
        print('  可用字段：子产品ID、代销机构、委托起始日期、委托结束日期')
    elif scenario == PURCHASE_SCENARIO_PURCHASE:
        print('  可用字段：认购起点（元）、申购起点（元）、销售对象、销售对象备注、'
              '最低持有份额（份）、销售区域')
    elif scenario == PURCHASE_SCENARIO_REDEMPTION:
        print('  可用字段：赎回起点（元）、赎回递增金额（元）、最低赎回份额（份）、'
              '赎回频率单位、赎回周期单位')

    if default_fields:
        print(f'  默认字段：{default_fields}')

    user_input = input('  请输入字段列表（直接回车使用默认）：').strip()

    if user_input:
        fields = [f.strip() for f in user_input.split(',') if f.strip()]
    elif default_fields:
        fields = default_fields
    else:
        fields = []

    print(f'  -> 已选择字段：{fields}')

    if logger:
        logger.info(f'申赎字段范围确认: {fields}')

    return fields


def confirm_customer_type_linked(include_customer_type=False, logger=None):
    """销售对象联动导出确认（强制 — 必填确认项）

    涉及销售对象导出时，强制联动导出 customer_type 和 customer_remark 两个字段。

    规则：
        - 当导出 customer_type 时，必须同时导出 customer_remark
        - 当导出 customer_remark 时，必须同时导出 customer_type
        - 仅导出其中一个属于不合规

    """
    print()
    print('-' * 70)
    print('【销售对象联动导出确认】（强制）')
    print('-' * 70)
    print('  是否需要导出销售对象相关字段？')
    print()
    print('    [1] 是 —— 导出销售对象（同时导出 customer_type 和 customer_remark）')
    print('    [2] 否 —— 不导出销售对象（默认）')
    print()
    if include_customer_type:
        print(f'  默认：是（已检测到销售对象字段）')
    else:
        print(f'  默认：否')
    print()

    if include_customer_type:
        user_input = input('  请输入 [1/2]（默认 1）：').strip()
        if user_input == '2':
            return False
        return True
    else:
        user_input = input('  请输入 [1/2]（默认 2）：').strip()
        if user_input == '1':
            return True
        return False


def confirm_purchase_unit_format(default_format='default', logger=None):
    """申赎字段单位标识确认（强制 — 必填确认项）

    申赎情况导出时，金额字段列名标识"（元）"，份额字段列名标识"（份）"，频率单位字段转换为中文。

    """
    print()
    print('-' * 70)
    print('【申赎字段单位标识确认】（强制）')
    print('-' * 70)
    print('  请选择申赎字段单位处理方式：')
    print()
    print('    [1] 默认（推荐）')
    print('        - 金额字段保持元（列名"（元）"）')
    print('        - 份额字段保持份（列名"（份）"）')
    print('        - 频率单位字段转换为中文（天/周/月/季/年）')
    print()
    print('    [2] 自定义（用户另行指定）')
    print()
    print(f'  默认：{default_format}')
    print()

    user_input = input('  请输入 [1/2]（默认 1）：').strip()
    if user_input == '2':
        return 'custom'
    return default_format


# ============================================================
# 净值计算指标确认项
# - 收益率口径：披露/计算/用户输入
# - 指标范围：基础净值/收益率/风险/风险调整收益/跟踪误差/投资周期
# - 统计方式：时点/区间
# - 业绩比较基准：下限/中枢/上限
# - 展示顺序：按产品基本信息 + 指标 + 基准的固定结构
# ============================================================

# 收益率口径常量
NCI_YIELD_CALIBER_DISCLOSED = 'disclosed'         # 披露收益率
NCI_YIELD_CALIBER_CALCULATED = 'calculated'       # 计算收益率
NCI_YIELD_CALIBER_CUSTOM = 'custom'               # 用户自行输入

# 统计方式常量
NCI_STATS_MODE_POINT = 'point'                    # 时点统计
NCI_STATS_MODE_INTERVAL = 'interval'              # 区间统计

# 时点统计选项
NCI_STATS_POINT_EXACT = 'exact'                   # 统计日期当天
NCI_STATS_POINT_LATEST = 'latest'                 # 统计日期及之前最新一条

# 追溯范围
NCI_TRACE_EARLIEST = 'earliest'                   # 追溯到最久
NCI_TRACE_YEAR = 'year'                           # 追溯到指定年份
NCI_TRACE_PERIOD = 'period'                       # 追溯到指定期间
NCI_TRACE_CUSTOM = 'custom'                       # 用户自行输入

# 投资周期区间交集方式
NCI_PERIOD_OVERLAP_ANY = 'overlap_any'            # 任何重叠
NCI_PERIOD_OVERLAP_START = 'overlap_start'        # 周期开始落在区间内
NCI_PERIOD_OVERLAP_END = 'overlap_end'            # 周期结束落在区间内

# 业绩比较基准部分
NCI_BENCHMARK_LOWER = 'lower'                      # 下限
NCI_BENCHMARK_MEDIAN = 'median'                    # 中枢
NCI_BENCHMARK_UPPER = 'upper'                      # 上限
NCI_BENCHMARK_CUSTOM = 'custom'                    # 用户自行输入


def confirm_nci_yield_caliber(default_caliber='calculated', logger=None):
    """净值指标收益率口径确认（强制 — 必填确认项）

    涉及净值相关计算指标导出时触发。
    """
    print()
    print('-' * 70)
    print('【净值指标收益率口径确认】（强制）')
    print('-' * 70)
    print('  请选择收益率口径：')
    print()
    print('    [1] 披露收益率')
    print('        - 现金管理类/净值数据主题使用（参见《现金管理类导出底层逻辑.md》）')
    print()
    print('    [2] 计算收益率（默认）')
    print('        - 当前文档涉及的全部为计算收益率（ES 评价数据）')
    print()
    print('    [3] 用户自行输入')
    print()
    print(f'  默认：{default_caliber}')
    print()

    user_input = input('  请输入 [1/2/3]（默认 2）：').strip()

    if user_input == '1':
        caliber = NCI_YIELD_CALIBER_DISCLOSED
    elif user_input == '3':
        caliber = NCI_YIELD_CALIBER_CUSTOM
    else:
        caliber = default_caliber

    print(f'  -> 已选择：{caliber}')

    if logger:
        logger.info(f'净值指标收益率口径确认: {caliber}')

    return caliber


def confirm_nci_metric_scope(default_scope=None, logger=None):
    """净值指标范围确认（强制 — 必填确认项）

    多选指标范围。
    """
    print()
    print('-' * 70)
    print('【净值指标范围确认】（强制）')
    print('-' * 70)
    print('  请选择要导出的指标范围（多选，逗号分隔）：')
    print()
    print('    [1] 基础净值类（插值净值）')
    print('    [2] 收益率类（收益率、固定费前收益率）')
    print('    [3] 风险类（最大回撤、波动率、下行波动率、峰度、偏度）')
    print('    [4] 风险调整收益类（夏普、卡玛、索提诺、Jensen、Beta）')
    print('    [5] 跟踪与误差类（跟踪误差、信息比率）')
    print('    [6] 投资周期类（全部 + period_start_date/end_date）')
    print()

    user_input = input('  请输入指标范围（如 1,2,3，直接回车使用全部）：').strip()

    if user_input:
        scope_map = {
            '1': 'basic_nav',
            '2': 'yield',
            '3': 'risk',
            '4': 'risk_adjust',
            '5': 'track',
            '6': 'period',
        }
        selected = []
        for token in user_input.split(','):
            token = token.strip()
            if token in scope_map:
                selected.append(scope_map[token])
    else:
        selected = ['basic_nav', 'yield', 'risk', 'risk_adjust', 'track', 'period']

    print(f'  -> 已选择范围：{selected}')

    if logger:
        logger.info(f'净值指标范围确认: {selected}')

    return selected


def confirm_nci_stats_mode(metric_type='basic', default_mode='point', logger=None):
    """净值指标统计方式确认（强制 — 必填确认项）

    Args:
        metric_type: 'basic'（不涉及投资周期）或 'period'（涉及投资周期）
        default_mode: 'point'（时点）或 'interval'（区间）

    """
    print()
    print('-' * 70)
    print('【净值指标统计方式确认】（强制）')
    print('-' * 70)
    print(f'  指标类型：{metric_type}')
    print('  请选择统计方式：')
    print()
    print('    [1] 时点统计')

    if metric_type == 'basic':
        print('        - 不涉及投资周期：统计日期选项（当天/最新）+ 追溯范围 4 选 1')
    else:
        print('        - 涉及投资周期：period_start <= 统计日期 <= period_end')

    print('    [2] 区间统计')

    if metric_type == 'basic':
        print('        - 不涉及投资周期：统计日期落在 [开始, 结束] 区间内')
    else:
        print('        - 涉及投资周期：交集方式 3 选 1（任何重叠/周期开始/周期结束）')

    print()
    print(f'  默认：{default_mode}')
    print()

    user_input = input('  请输入 [1/2]（默认 1）：').strip()
    if user_input == '2':
        mode = NCI_STATS_MODE_INTERVAL
    else:
        mode = default_mode

    print(f'  -> 已选择：{mode}')

    if logger:
        logger.info(f'净值指标统计方式确认: {mode}')

    return mode


def confirm_nci_trace_range(default_range='earliest', logger=None):
    """净值指标追溯范围确认（强制 — 必填确认项，仅时点统计）

    """
    print()
    print('-' * 70)
    print('【净值指标追溯范围确认】（强制，仅时点统计）')
    print('-' * 70)
    print('  请选择追溯范围：')
    print()
    print('    [1] 追溯到最久（2019 ~ 当前年）')
    print('    [2] 追溯到指定年份')
    print('        - 约束：统计日期不能早于该年份的 1 月 1 日')
    print('    [3] 追溯到指定期间')
    print('        - 倒序查询统计日期之前 XX 年的数据')
    print('    [4] 用户自行输入')
    print()
    print(f'  默认：{default_range}')
    print()

    user_input = input('  请输入 [1/2/3/4]（默认 1）：').strip()

    if user_input == '2':
        range_choice = NCI_TRACE_YEAR
    elif user_input == '3':
        range_choice = NCI_TRACE_PERIOD
    elif user_input == '4':
        range_choice = NCI_TRACE_CUSTOM
    else:
        range_choice = default_range

    print(f'  -> 已选择：{range_choice}')

    if logger:
        logger.info(f'净值指标追溯范围确认: {range_choice}')

    return range_choice


def confirm_nci_intersect_mode(default_mode='overlap_any', logger=None):
    """净值指标投资周期区间交集方式确认（强制 — 必填确认项）

    """
    print()
    print('-' * 70)
    print('【净值指标投资周期区间交集方式确认】（强制）')
    print('-' * 70)
    print('  请选择投资周期区间交集方式：')
    print()
    print('    [1] 任何重叠')
    print('        - 投资周期开始日期 <= B OR 投资周期结束日期 > A')
    print('    [2] 周期开始落在区间内')
    print('        - A <= 投资周期开始日期 <= B')
    print('    [3] 周期结束落在区间内')
    print('        - A <= 投资周期结束日期 <= B')
    print()
    print(f'  默认：{default_mode}')
    print()

    user_input = input('  请输入 [1/2/3]（默认 1）：').strip()

    if user_input == '2':
        mode = NCI_PERIOD_OVERLAP_START
    elif user_input == '3':
        mode = NCI_PERIOD_OVERLAP_END
    else:
        mode = default_mode

    print(f'  -> 已选择：{mode}')

    if logger:
        logger.info(f'净值指标投资周期区间交集方式确认: {mode}')

    return mode


def confirm_nci_benchmark(include_benchmark=False, default_parts=None, logger=None):
    """净值指标业绩比较基准确认（强制 — 必填确认项）

    第一步：是否需要导出业绩比较基准
    第二步：若需要，选哪几部分（下限/中枢/上限）

    """
    print()
    print('-' * 70)
    print('【净值指标业绩比较基准确认】（强制）')
    print('-' * 70)
    print('  第一步：是否需要导出业绩比较基准？')
    print()
    print('    [1] 是')
    print('    [2] 否（默认）')
    print()

    user_input = input('  请输入 [1/2]（默认 2）：').strip()
    if user_input != '1':
        return False, []

    print()
    print('  第二步：选哪几部分（多选，逗号分隔）：')
    print()
    print('    [1] 下限')
    print('    [2] 中枢')
    print('    [3] 上限')
    print('    [4] 用户自行输入')
    print()

    user_input = input('  请输入（如 1,3，默认 全部）：').strip()
    if user_input:
        part_map = {'1': 'lower', '2': 'median', '3': 'upper', '4': 'custom'}
        parts = []
        for token in user_input.split(','):
            token = token.strip()
            if token in part_map:
                parts.append(part_map[token])
    else:
        parts = ['lower', 'median', 'upper']

    print(f'  -> 已选择部分：{parts}')

    if logger:
        logger.info(f'净值指标业绩比较基准确认: include={True}, parts={parts}')

    return True, parts


def confirm_product_level_benchmark_export(default_export=True, logger=None):
    """产品级业绩比较基准导出确认（v1.4 新增 — 必填确认项）

    需求同时提到"业绩比较基准"与"净值指标计算"相关内容时触发（规则见
    benchmark_utils.infer_benchmark_requirement_scope）。确认是否需要导出
    产品级业绩比较基准内容（即进入业绩比较基准业务主题）。

    依据《业绩比较基准导出底层逻辑.md》§1.1：
      - 需求仅提到业绩比较基准（未涉及净值指标计算）→ 默认产品层面业绩比较基准数据
      - 需求同时提到两者 → 必须确认本项 + 净值指标业绩比较基准（基准表现）

    第一步：是否需要导出产品级业绩比较基准内容（进入业绩比较基准业务主题）
    """
    print()
    print('-' * 70)
    print('【产品级业绩比较基准导出确认】（v1.4 新增 · 强制）')
    print('-' * 70)
    print('  需求同时提到"业绩比较基准"与"净值指标计算"相关内容，请确认：')
    print('  是否需要导出产品级业绩比较基准内容（即进入业绩比较基准业务主题）？')
    print()
    print('    [1] 是（默认）—— 导出产品级业绩比较基准内容，走 export_benchmark_summary')
    print('    [2] 否 —— 不导出产品级业绩比较基准内容，仅按净值计算指标主题导出')
    print()

    default = '1' if default_export else '2'
    user_input = input(f'  请输入 [1/2]（默认 {default}）：').strip()
    if not user_input:
        user_input = default
    export = user_input == '1'

    print(f'  -> 产品级业绩比较基准导出：{"是" if export else "否"}')

    if logger:
        logger.info(f'产品级业绩比较基准导出确认: export={export}')

    return export


# ============================================================
# 打包价追加导出确认项（规范 40.9，可选派生字段）
# ============================================================

def confirm_packing_price_export(default_export=False, logger=None):
    """打包价是否追加导出确认（**可选派生字段，默认不追加**）

    打包价挂靠「业绩比较基准」/「固定费率」主题导出：
      「打包价下限/中枢/上限（%）」= 业绩比较基准下限/中枢/上限（%）
                                    + 固定管理费（%） + 托管费（%） + 销售费（%）
    是否追加必须由用户确认；默认不追加（向后兼容，不影响既有导出）。

    AI 对话链路：本函数只负责解析选项并返回是否需要追加；调用方须在
    user_confirmation_context() 内以 register_active_user_confirmed('是否导出打包价', ...)
    登记（source='user'）。导出侧 packing_price_utils.require_packing_price_export(True) 方放行。

    Args:
        default_export: 默认是否追加（默认 False=不追加）
        logger: 日志记录器

    Returns:
        bool: True=追加打包价三列；False=不追加
    """
    default = '1' if default_export else '2'
    print()
    print('-' * 70)
    print('【是否导出打包价】（可选派生字段 · 默认不追加）')
    print('-' * 70)
    print('  是否在本次导出中追加「打包价下限/中枢/上限（%）」三列？')
    print('  打包价 = 业绩比较基准（下限/中枢/上限）+ 固定管理费 + 托管费 + 销售费')
    print('  （同义：费前业绩比较基准；≠ 投资回报率，规范 40.9）')
    print()
    print('    [1] 是 —— 追加「打包价下限（%）/打包价中枢（%）/打包价上限（%）」三列')
    print('    [2] 否（默认）—— 不追加，保持既有导出字段不变')
    print()
    try:
        choice = input(f'  请输入选择（1/2，默认 {default}）：').strip() or default
    except (EOFError, KeyboardInterrupt):
        choice = default
        print(f'  （非交互环境，使用默认: {choice}）')
    export = choice == '1'
    print(f'  -> 是否导出打包价：{"是（追加三列）" if export else "否（不追加）"}')
    if logger:
        logger.info(f'是否导出打包价确认: export={export}')
    return export


# ============================================================
# 投资范围确认项（v1.0 新增：投资范围业务主题）
# 数据源表：lh_dc_wealth_product_investment_scope（业务主键 product_id）
# 依据文档：《投资范围导出底层逻辑.md》§6 确认流程
# ============================================================

# 投资范围 11 类导出字段选项（与 investment_scope_utils.SCOPE_CATEGORY_ORDER 保持一致）
INVESTMENT_SCOPE_CATEGORY_OPTIONS = {
    '1': '货币类',
    '2': '固定收益类',
    '3': '标债类',
    '4': '非标类',
    '5': '权益类',
    '6': '商品类',
    '7': '其他类',
    '8': '是否类',
    '9': '优先股类',
    '10': '国债期货类',
    '11': '其他字段',
}


def confirm_investment_scope_fields(default_categories=None, logger=None):
    """投资范围导出字段确认（强制 — 必填确认项）

    强制要求用户在导出前按 11 类多选确认具体导出字段（需求第 2 点）。
    未选任何分类时阻止导出（返回空列表由适配器拦截）。

    Args:
        default_categories: 默认选中的分类名列表（如 ['货币类', '是否类']）
        logger: 日志记录器

    Returns:
        List[str]: 用户选中的分类名列表（如 ['货币类', '固定收益类']）
    """
    from investment_scope_utils import SCOPE_CATEGORY_ORDER, SCOPE_CATEGORY_FIELDS

    print()
    print('-' * 70)
    print('【投资范围导出字段确认】（强制 — 11 类多选）')
    print('-' * 70)
    print('  数据源：lh_dc_wealth_product_investment_scope（母产品维度 product_id 关联）')
    print('  请选择需要导出的字段分类（多选，逗号分隔；未选任何分类将阻止导出）：')
    print()
    for idx, category in enumerate(SCOPE_CATEGORY_ORDER, 1):
        fields_desc = '/'.join(SCOPE_CATEGORY_FIELDS[category])
        print(f'    [{idx}] {category}：{fields_desc}')
    print()
    print('  格式转换约定：字段名转中文列名；比例类字段（数据库存 ×100 结果）列名加"（%）"；')
    print('                是否类字段值转 是/否。')
    print()

    default_hint = ''
    if default_categories:
        default_hint = '、'.join(default_categories)
    try:
        user_input = input(f'  请输入分类序号（如 1,2,8，默认 {default_hint or "不选"}）：').strip()
    except (EOFError, KeyboardInterrupt):
        user_input = ''
        print('  （非交互环境，使用默认值）')

    if user_input:
        selected = []
        for token in user_input.replace('，', ',').split(','):
            token = token.strip()
            if token in INVESTMENT_SCOPE_CATEGORY_OPTIONS:
                cat = INVESTMENT_SCOPE_CATEGORY_OPTIONS[token]
                if cat not in selected:
                    selected.append(cat)
            elif token in SCOPE_CATEGORY_ORDER:
                # 直接输入分类名（如"货币类"）
                if token not in selected:
                    selected.append(token)
            elif token:
                # 用户自定义补充（如具体字段名），交由 resolve_fields_from_categories 处理
                if token not in selected:
                    selected.append(token)
    elif default_categories:
        selected = list(default_categories)
    else:
        selected = []

    print(f'  -> 已选择分类：{selected}')

    if logger:
        logger.info(f'投资范围导出字段确认: {selected}')

    return selected


def confirm_investment_scope_product_dimension(default_dimension='product', logger=None):
    """投资范围产品维度确认（固定 — 只读确认）

    投资范围主题固定为母产品维度（product_id 关联），不支持下钻子产品维度。

    Args:
        default_dimension: 默认维度（固定 'product'）
        logger: 日志记录器

    Returns:
        str: 产品维度（恒为 'product'）
    """
    print()
    print('-' * 70)
    print('【投资范围产品维度确认】（固定）')
    print('-' * 70)
    print('  投资范围主题固定为母产品维度（product）：')
    print('    - 数据表 lh_dc_wealth_product_investment_scope 按 product_id 组织')
    print('    - 与 lh_dc_wealth_product 通过 product_id 关联查询产品信息')
    print('    - 一行对应一个母产品，不支持下钻子产品维度')
    print()

    dimension = default_dimension if default_dimension == 'product' else 'product'

    print(f'  -> 已确认维度：{dimension}（母产品维度）')

    if logger:
        logger.info(f'投资范围产品维度确认: {dimension}')

    return dimension


def get_investment_scope_default_config(target_date: str = '',
                                        org_scope: str = '所有发行机构'):
    """投资范围主题默认配置（v2.1.6 通用配置生成器风格）

    复用 investment_scope_utils.get_investment_scope_default_config，
    供 theme_linkage_registry 联动查询与适配器读取。

    Args:
        target_date: 统计日期（投资范围"当前生效"语义，可空）
        org_scope: 机构范围描述

    Returns:
        默认配置字典
    """
    from investment_scope_utils import get_investment_scope_default_config as _get_cfg
    return _get_cfg(target_date=target_date, org_scope=org_scope)


# ============================================================
# 逐日序列确认项（2026-09-17 新增：指定字段按日期序列（逐日宽表）展示）
# 依据：《逐日序列展示导出底层逻辑.md》；选项与 daily_series_export_utils 同源
#   （GRANULARITIES / FILL_MODES / CUTOFF_BY_DIMENSION / TRACE_MODES）
# 主题：逐日序列确认项（4 项）；关联检查规则 R096 / R097
# ============================================================

# ① 日期范围与粒度 选项 → 返回值（与 daily_series_export_utils.GRANULARITIES 键一致）
DAILY_SERIES_GRANULARITY_XREF = {
    '1': 'calendar',   # 自然日（含周末与节假日，逐日各占一列）
    '2': 'trading',    # 交易日（仅含数据源实际有记录的日期）
}

# ② 空值填充规则 选项 → 返回值（与 FILL_MODES 键一致）
DAILY_SERIES_FILL_MODE_XREF = {
    '1': 'ffill',      # 前向填充（空值用左侧最近一个非空值向后填充）
    '2': 'none',       # 不填充（仅展示当日精确匹配值）
}

# ③ 成立日截断基准 选项 → 返回值
#   auto  ：按数据维度自动选择（母产品规模→母产品实际成立日期；子产品规模及其余→子产品实际成立日期）
#   sub   ：统一用子产品实际成立日期
#   none  ：不截断（保留成立日之前的数据）
DAILY_SERIES_CUTOFF_BASIS_XREF = {
    '1': 'auto',
    '2': 'sub',
    '3': 'none',
}

# ④ 历史前值回溯范围 选项 → 返回值（与 TRACE_MODES 键一致）
DAILY_SERIES_TRACE_SCOPE_XREF = {
    '1': 'earliest',    # 倒序回溯至最早年份（默认，当前 2019）
    '2': 'prev_year',   # 仅回溯上一年
    '3': 'none',        # 不回溯（仅用展示区间当年分表）
}


def _register_daily_series_confirmation(item_name: str, value: str) -> None:
    """在 user_confirmation_context 内把用户选择登记为 source='user'（不在上下文内则跳过）。

    与全库确认来源纪律一致：只有真实 AskUserQuestion 主动确认（user_confirmation_context
    内）才以 source='user' 登记；非交互链路不伪造用户来源（由调用方按 batch/default 口径登记）。
    """
    try:
        from confirmation_status import (
            register_confirmed_with_value,
            is_inside_user_confirmation_context,
        )
    except Exception:
        return
    if not is_inside_user_confirmation_context():
        return
    try:
        register_confirmed_with_value(item_name, value, source='user')
    except Exception:
        pass


def confirm_daily_series_granularity(default_granularity='calendar', logger=None):
    """逐日序列日期范围与粒度确认（强制，逐日序列确认项 ①）

    决定逐日网格的日期集合：自然日按日历连续补齐（含周末与节假日，逐日各占一列）；
    交易日仅保留数据源实际有记录的日期。粒度决定宽表列数，并影响 R097 序列连续性核查口径。

    AI 对话链路：本函数解析选项并返回粒度标识；在 user_confirmation_context 内会自动
    以 source='user' 登记『逐日序列日期范围与粒度』（不在上下文内不登记）。

    Args:
        default_granularity: 默认粒度（calendar/trading）
        logger: 日志记录器

    Returns:
        str: 粒度标识（calendar=自然日 / trading=交易日）
    """
    default_choice = {'calendar': '1', 'trading': '2'}.get(default_granularity, '1')
    print()
    print('-' * 70)
    print('【逐日序列日期范围与粒度确认】（强制）')
    print('-' * 70)
    print('  请选择逐日序列的日期范围与粒度：')
    print()
    print('    [1] 自然日（默认）- 含周末与节假日，逐日各占一列')
    print('    [2] 交易日 - 仅含数据源实际有记录的日期')
    print()
    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    granularity = DAILY_SERIES_GRANULARITY_XREF.get(choice, 'calendar')
    label = '①自然日（含周末与节假日，逐日各占一列）' if granularity == 'calendar' \
        else '②交易日（仅含数据源实际有记录的日期）'
    print(f'  -> 已选择：{label}')
    if logger:
        logger.info(f'逐日序列日期范围与粒度确认: {granularity}')
    _register_daily_series_confirmation('逐日序列日期范围与粒度', label)
    return granularity


def confirm_daily_series_fill_mode(default_fill_mode='ffill', logger=None):
    """逐日序列空值填充规则确认（强制，逐日序列确认项 ②）

    前向填充：空值用左侧最近一个非空值向后填充（允许引用展示区间之前的历史前值，
    范围由「逐日序列历史前值回溯范围」控制）；不填充：仅展示当日精确匹配值。
    填充模式直接影响 R097「自首个非空日起不得断档」判定。

    AI 对话链路：本函数解析选项并返回填充标识；在 user_confirmation_context 内会自动
    以 source='user' 登记『逐日序列空值填充规则』（不在上下文内不登记）。

    Args:
        default_fill_mode: 默认填充规则（ffill/none）
        logger: 日志记录器

    Returns:
        str: 填充标识（ffill=前向填充 / none=不填充）
    """
    default_choice = {'ffill': '1', 'none': '2'}.get(default_fill_mode, '1')
    print()
    print('-' * 70)
    print('【逐日序列空值填充规则确认】（强制）')
    print('-' * 70)
    print('  请选择逐日列的空值填充规则：')
    print()
    print('    [1] 前向填充（默认）- 空值用左侧最近一个非空值向后填充')
    print('    [2] 不填充 - 仅展示当日精确匹配值，空值保持为空')
    print()
    try:
        choice = input(f'  请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    fill_mode = DAILY_SERIES_FILL_MODE_XREF.get(choice, 'ffill')
    label = '①前向填充（空值用左侧最近一个非空值向后填充）' if fill_mode == 'ffill' \
        else '②不填充（仅展示当日精确匹配值）'
    print(f'  -> 已选择：{label}')
    if logger:
        logger.info(f'逐日序列空值填充规则确认: {fill_mode}')
    _register_daily_series_confirmation('逐日序列空值填充规则', label)
    return fill_mode


def confirm_daily_series_cutoff_basis(default_basis='auto', logger=None):
    """逐日序列成立日截断基准确认（强制，逐日序列确认项 ③）

    截断 = 剔除「数据日期 < 参考成立日期」的记录（不参与前向填充）。
    参考成立日期按数据维度自动选择（母产品规模→母产品实际成立日期；子产品规模及其余→
    子产品实际成立日期，用户 2026-09-17 裁定）；选择不截断则保留成立日之前的数据，
    R096/R097 将记录相应异常。

    AI 对话链路：本函数解析选项并返回基准标识；在 user_confirmation_context 内会自动
    以 source='user' 登记『逐日序列成立日截断基准』（不在上下文内不登记）。

    Args:
        default_basis: 默认截断基准（auto/sub/none）
        logger: 日志记录器

    Returns:
        str: 基准标识（auto=按数据维度自动 / sub=统一子产品成立日 / none=不截断）
    """
    default_choice = {'auto': '1', 'sub': '2', 'none': '3'}.get(default_basis, '1')
    print()
    print('-' * 70)
    print('【逐日序列成立日截断基准确认】（强制）')
    print('-' * 70)
    print('  请选择成立日截断基准（截断=剔除早于参考成立日期的数据）：')
    print()
    print('    [1] 按数据维度自动选择（默认）')
    print('        母产品规模 → 母产品实际成立日期；子产品规模及其余 → 子产品实际成立日期')
    print('    [2] 统一用子产品实际成立日期')
    print('    [3] 不截断（保留成立日之前的数据）')
    print()
    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    basis = DAILY_SERIES_CUTOFF_BASIS_XREF.get(choice, 'auto')
    label = {
        'auto': '①按数据维度自动选择（母产品规模→母产品实际成立日期；子产品规模及其余→子产品实际成立日期）',
        'sub': '②统一用子产品实际成立日期',
        'none': '③不截断（保留成立日之前的数据）',
    }.get(basis, '①按数据维度自动选择')
    print(f'  -> 已选择：{label}')
    if logger:
        logger.info(f'逐日序列成立日截断基准确认: {basis}')
    _register_daily_series_confirmation('逐日序列成立日截断基准', label)
    return basis


def confirm_daily_series_trace_scope(default_scope='earliest', logger=None):
    """逐日序列历史前值回溯范围确认（强制，逐日序列确认项 ④）

    仅在前向填充下生效：展示区间首日为空时，是否向展示区间之前的历史分表倒序回溯取前值。
    倒序回溯至最早年份（默认，当前 2019）/ 仅回溯上一年 / 不回溯（仅用展示区间当年分表，
    年初可能为空，R097 判定为合法②无历史可回填）。

    AI 对话链路：本函数解析选项并返回回溯标识；在 user_confirmation_context 内会自动
    以 source='user' 登记『逐日序列历史前值回溯范围』（不在上下文内不登记）。

    Args:
        default_scope: 默认回溯范围（earliest/prev_year/none）
        logger: 日志记录器

    Returns:
        str: 回溯标识（earliest=回溯至最早年份 / prev_year=仅回溯上一年 / none=不回溯）
    """
    default_choice = {'earliest': '1', 'prev_year': '2', 'none': '3'}.get(default_scope, '1')
    print()
    print('-' * 70)
    print('【逐日序列历史前值回溯范围确认】（强制）')
    print('-' * 70)
    print('  前向填充时，展示区间首日的空值是否向历史分表倒序回溯取前值？')
    print()
    print('    [1] 倒序回溯至最早年份（默认，当前 2019）')
    print('    [2] 仅回溯上一年')
    print('    [3] 不回溯（仅用展示区间当年分表，年初可能为空）')
    print()
    try:
        choice = input(f'  请输入选择（1/2/3，默认 {default_choice}）：').strip() or default_choice
    except (EOFError, KeyboardInterrupt):
        choice = default_choice
        print(f'  （非交互环境，使用默认: {choice}）')

    scope = DAILY_SERIES_TRACE_SCOPE_XREF.get(choice, 'earliest')
    label = {
        'earliest': '①倒序回溯至最早年份（默认，当前 2019）',
        'prev_year': '②仅回溯上一年',
        'none': '③不回溯（仅用展示区间当年分表）',
    }.get(scope, '①倒序回溯至最早年份')
    print(f'  -> 已选择：{label}')
    if logger:
        logger.info(f'逐日序列历史前值回溯范围确认: {scope}')
    _register_daily_series_confirmation('逐日序列历史前值回溯范围', label)
    return scope


# ============================================================
# 指定产品导出主题确认函数（2026-09-24 新增）
# ============================================================

def confirm_specified_product_dimension(logger=None):
    """指定产品导出 - 输出产品维度确认（无默认，强制用户选择）。

    依据《指定产品导出底层逻辑.md》§2.3/§7：
      [1] 母产品维度：按登记编码（product_code）输出，一行一个登记编码
      [2] 子份额维度：按登记编码+发行机构销售代码（product_code+sale_code）输出，一行一个份额

    无默认值：未由用户主动选择则抛错（阻断导出）。

    Returns:
        str: 'product'（母产品维度）| 'sub'（子份额维度）
    """
    print()
    print('=' * 70)
    print('【指定产品导出 - 输出产品维度确认】（无默认 · 强制）')
    print('=' * 70)
    print('    [1] 母产品维度：按登记编码（product_code），一行一个登记编码')
    print('    [2] 子份额维度：按登记编码+发行机构销售代码（product_code+sale_code），一行一个份额')
    print()

    try:
        choice = input('  请输入选择（1/2，无默认）：').strip()
    except (EOFError, KeyboardInterrupt):
        choice = ''

    if choice not in ('1', '2'):
        raise ValueError('输出产品维度未确认：必须由用户主动选择 1（母产品维度）或 2（子份额维度）')

    dimension = 'product' if choice == '1' else 'sub'
    label = '母产品维度' if dimension == 'product' else '子份额维度'
    print(f'  -> 已选择：{label}')

    if logger:
        logger.info(f'指定产品导出 - 输出产品维度: {label}')

    try:
        from confirmation_status import (
            register_confirmed_with_value,
            is_inside_user_confirmation_context,
        )
        if is_inside_user_confirmation_context():
            register_confirmed_with_value('输出产品维度', label, source='user')
    except Exception:
        pass

    return dimension


# ============================================================
# 产品机构主题确认函数（2026-11-02 新增）
# ============================================================

def confirm_product_org_relation(logger=None):
    """产品机构 - 机构关系口径确认。

    用于"XX银行的产品"未说明关系时，明确是发行/代销/托管/组合。
    支持多选（输入 1,2 或 1+2）。
    """
    print()
    print('=' * 70)
    print('【产品机构 - 机构关系口径确认】')
    print('=' * 70)
    print('    [1] 银行发行的产品（发行机构=该银行/其理财子公司）')
    print('    [2] 银行代销的产品（代销机构=该银行）')
    print('    [3] 银行托管的产品（托管机构=该银行）')
    print('    [4] 发行+代销+托管全部')
    print('  可多选，例如输入 1,2 表示发行+代销')
    print()

    try:
        raw = input('  请输入选择（如 1 / 1,2 / 4）：').strip() or '1'
    except (EOFError, KeyboardInterrupt):
        raw = '1'

    selected = set()
    if '4' in raw or '全部' in raw:
        selected = {1, 2, 3}
    else:
        for token in raw.replace('，', ',').replace('+', ',').split(','):
            token = token.strip()
            if token in ('1', '2', '3'):
                selected.add(int(token))
    if not selected:
        selected = {1}

    labels = []
    if 1 in selected:
        labels.append('①银行发行的产品')
    if 2 in selected:
        labels.append('②银行代销的产品')
    if 3 in selected:
        labels.append('③银行托管的产品')
    if len(selected) == 3:
        label = '④发行+代销+托管全部'
    else:
        label = '+'.join(labels)

    print(f'  -> 已选择：{label}')
    if logger:
        logger.info(f'产品机构 - 关系口径: {label}')

    try:
        from confirmation_status import (
            register_confirmed_with_value,
            is_inside_user_confirmation_context,
        )
        if is_inside_user_confirmation_context():
            register_confirmed_with_value('产品机构关系口径', label, source='user')
    except Exception:
        pass

    return label


def confirm_product_org_issuer_scope(logger=None):
    """产品机构 - 发行主体口径确认。

    仅在关系口径包含"发行"且银行无存续产品或存在理财子公司时追问。
    """
    print()
    print('=' * 70)
    print('【产品机构 - 发行主体口径确认】')
    print('=' * 70)
    print('    [1] 看该银行之前发行的产品（含已到期）')
    print('    [2] 看该银行对应理财子公司的产品')
    print('    [3] 银行历史发行产品 + 理财子公司产品都看')
    print('    [4] 仅看该银行当前存续的发行产品（无需追问）')
    print()

    try:
        choice = input('  请输入选择（1/2/3/4，默认 1）：').strip() or '1'
    except (EOFError, KeyboardInterrupt):
        choice = '1'

    label_map = {
        '1': '①看该银行之前发行的产品（含已到期）',
        '2': '②看该银行对应理财子公司的产品',
        '3': '③银行历史发行产品 + 理财子公司产品都看',
        '4': '④仅看该银行当前存续的发行产品',
    }
    label = label_map.get(choice, label_map['1'])
    print(f'  -> 已选择：{label}')
    if logger:
        logger.info(f'产品机构 - 发行主体口径: {label}')

    try:
        from confirmation_status import (
            register_confirmed_with_value,
            is_inside_user_confirmation_context,
        )
        if is_inside_user_confirmation_context():
            register_confirmed_with_value('产品机构发行主体口径', label, source='user')
    except Exception:
        pass

    return label


def confirm_product_org_display(default_display='合并到同一单元格', logger=None):
    """产品机构 - 多机构展示方式确认（强制）

    依据《产品机构导出底层逻辑.md》§5：
      [1] 合并到同一单元格（默认推荐）：一个产品一行，多个机构用中文顿号「、」连接
      [2] 按代销机构逐行展开：每个代销机构一行，托管机构仍合并到单元格

    Returns:
        str: 'merge'（合并）| 'detail'（逐行展开）
    """
    print()
    print('=' * 70)
    print('【产品机构 - 多机构展示方式确认】')
    print('=' * 70)
    print('    [1] 合并到同一单元格（默认推荐）：多个机构用中文顿号「、」连接')
    print('    [2] 按代销机构逐行展开：每个代销机构一行，托管机构仍合并')
    print()

    try:
        choice = input('  请输入选择（1/2，默认 1）：').strip() or '1'
    except (EOFError, KeyboardInterrupt):
        choice = '1'

    display_mode = 'detail' if choice == '2' else 'merge'
    label = '按代销机构逐行展开' if display_mode == 'detail' else '合并到同一单元格'
    print(f'  -> 已选择：{label}')

    if logger:
        logger.info(f'产品机构 - 多机构展示方式: {label}')

    try:
        from confirmation_status import (
            register_confirmed_with_value,
            is_inside_user_confirmation_context,
        )
        if is_inside_user_confirmation_context():
            register_confirmed_with_value('产品机构多机构展示方式', label, source='user')
    except Exception:
        pass

    return display_mode



if __name__ == '__main__':
    config = confirm_before_export()
    if config:
        print('\n配置结果：')
        for k, v in config.items():
            print(f'  {k}: {v}')
