#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_overview - 导出概览生成模块

版本: v2.6.1
创建日期: 2026-07-18
最后更新: 2026-09-25

修订历史:
  v2.6.1 (2026-09-25): 新增 not_applicable 指标日期标签，供无独立指标日期的指定产品基础信息导出使用
  v2.6 (2026-08-28): generate_shelf_export_overview() 新增 date_method 参数
    - 指标日期方式（latest_before/exact_date）可由调用方显式传入，未指定时保持 exact_date 默认
    - 概览"指标日期方式"字段按传入 date_method 输出对应中文解释
  v2.5 (2026-08-13): 用户原始需求"所有主题全覆盖"（root-cause 修复）
    - 新增进程级"当前任务需求描述"注册表兜底（confirmation_status.register_task_requirement/
      get_task_requirement），task/user_requirement 均未提供时自动拉取，保证所有业务主题
      （含货架等未透传 user_requirement/task 的包装器）概览都记录用户原始提示词
    - generate_shelf_export_overview() 新增 user_requirement / task 透传参数
  v2.2 (2026-08-03): 新增任务计时三字段（任务开始时间/任务结束时间/任务用时）
    - generate_overview() 从 task_timing.get_current() 注入三个时间字段到概览
    - generate_overview_md() 核心信息章节新增三个时间字段
    - 时间格式：开始/结束 YYYY-MM-DD HH:MM:SS；用时剔除用户确认等待时间
  v2.1 (2026-08-02): 确认记录兜底（DeepSeek 问题 1 共享层）
    - build_confirmation_log() 新增优先级 3：confirmation_log / confirmation_records 均未传入时，
      自动从 confirmation_status.get_records() 拉取，覆盖全部确认项（含最终确认）
    - 修复"调用方未传确认记录时概览确认记录为空"问题（固定费率等主题场景）
  v2.0 (2026-07-29): 新增"用户原始需求"和"需求确认记录"模块
    - generate_overview() 新增 user_requirement / confirmation_log 参数
    - generate_overview_md() 新增两个独立章节展示
    - add_overview_sheet() 新增两个分区展示
    - generate_and_save_overview() 新增 task / confirmation_records 透传参数
  v1.2 (2026-07-22): 新增现金管理类产品导出专用字段解释（yield_7d_source/scale_dimension/scale_caliber/scale_lookback_mode）
  v1.1 (2026-07-20): 新增字段中文解释注册表机制（register_label + 未知枚举值自动报警）
  v1.0 (2026-07-18): 初版

功能：
  1. 生成导出概览数据（包含机构范围、统计日期、存续定义、维度等）
  2. 将概览作为独立 sheet 添加到 Excel 输出
  3. 生成独立的 MD 概览文档
  4. v2.0 新增：记录用户原始需求和需求确认过程

概览内容（规范 33 v2.0）：
  - 【用户原始需求】用户提交的完整需求描述、背景信息及特殊要求
  - 【需求确认记录】AI 通过 AskUserQuestion 与用户的完整交互过程
  - 机构范围、统计日期、存续定义、维度
  - 产品数量、字段数量
  - 输出结果路径、输出结果名称
  - 概览结果路径、概览结果名称
  - 可扩展：其他有参考价值的导出信息
"""

__version__ = '2.6.1'

import os
from datetime import datetime
from typing import Dict, List, Optional, Any

import pandas as pd

from export_sheet_constants import OVERVIEW_SHEET_NAME


# ============================================================
# 概览数据生成
# ============================================================

# 字段中文解释注册表（统一管理，Excel 概览 sheet 和检查报告共用）
# 关键改进：从"闭式硬编码字典"升级为"可注册扩展 + 未知值自动报警"
# - 新增枚举值时：调 register_label() 即可，底层会自动应用
# - 未知枚举值时：返回友好提示 + 自动写入"待补充清单"文件，便于迭代

# 未知枚举值报警的输出文件路径（每次启动会清空重建）
PENDING_LABELS_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'exports', '_pending_field_labels.md'
)

FIELD_LABELS = {
    'date_method': {
        'latest_before': 'latest_before（取≤统计日期的最新一条指标数据）',
        'exact_date': 'exact_date（取统计日期当天的精确指标数据）',
        'not_applicable': 'not_applicable（基础信息无独立指标日期）',
    },
    'survival_type': {
        # v2.1.7 升级：6 种存续产品模式（与确认项'存续产品模式'对应）
        'point': 'point（时间点存续：截至统计日期仍在存续的产品）',
        'point_today': 'point_today（最新日期存续：截至当前日期仍在存续的产品）',
        'range': 'range（区间存续：在指定时间段内存续的产品）',
        'no_date_founded': 'no_date_founded（不限定日期但需要成立：已成立、未募集失败）',
        'no_date_established': 'no_date_established（不限定日期但需要已经成立：实际成立日 ≤ 统计日期）',
        'no_filter': 'no_filter（日期和状态不限制：所有产品）',
        # v2.1.8 新增：第 7 种模式（新发产品）
        # v2.1.14 修订（v2.1.17 修正）：描述更新为反映实际筛选字段
        #   v2.1.17：基础信息模块和发行信息主题均默认 first_raising_start_date（募集开始日期）
        #   用户可通过"新发日期字段"确认项覆盖
        'new_issue': 'new_issue（新发产品：筛选字段值 ∈ [A, B]，默认募集开始日期，不考虑是否已结束或募集失败）',
    },
    # v1.2 新增：现金管理类产品导出专用字段
    'yield_7d_source': {
        'disclosed': 'disclosed（披露的近7日年化收益率：net_worth_history_{年份}.yield_7d）',
        'compound': 'compound（复利收益率表计算：annualized_compound_return.seven_day_annualized_compound_return）',
    },
    'scale_dimension': {
        'product': 'product（母产品维度规模）',
        'sub': 'sub（子产品维度规模）',
    },
    'scale_caliber': {
        'disclosed': 'disclosed（披露公告的季度规模）',
        'estimated': 'estimated（测算的规模）',
    },
    'scale_lookback_mode': {
        'earliest': 'earliest（追溯至最早年份 2019-01-01）',
        'year': 'year（具体年份选择）',
        'interval': 'interval（时间间隔选择）',
    },
}

# 当前会话已报警的未知枚举值（避免重复报警）
_already_warned_unknown = set()


def register_label(field_name: str, value: str, label: str) -> None:
    """注册新的字段中文解释

    使用示例：
        register_label('date_method', 'cross_period', 'cross_period（跨期查询）')
        register_label('survival_type', 'evergreen', 'evergreen（永续存续：产品不设到期日）')

    Args:
        field_name: 字段名（如 'date_method' / 'survival_type'）
        value: 字段值（如 'cross_period'）
        label: 中文解释
    """
    if field_name not in FIELD_LABELS:
        FIELD_LABELS[field_name] = {}
    FIELD_LABELS[field_name][value] = label


def _report_unknown_label(field_name: str, value: str, fallback_label: str) -> str:
    """报告未知枚举值到待补充清单文件

    当遇到 FIELD_LABELS 中未定义的枚举值时，自动写入待补充清单，
    供开发者下次迭代时补充。
    """
    key = f'{field_name}:{value}'
    if key in _already_warned_unknown:
        return fallback_label

    _already_warned_unknown.add(key)

    # 输出到待补充清单
    try:
        os.makedirs(os.path.dirname(PENDING_LABELS_FILE), exist_ok=True)
        with open(PENDING_LABELS_FILE, 'a', encoding='utf-8') as f:
            f.write(f'- `{field_name}`: 未知值 `{value}`\n')
            f.write(f'  - 当前显示：`{fallback_label}`\n')
            f.write(f'  - 建议补充：调 `register_label("{field_name}", "{value}", "{value}（...中文解释）")`\n\n')
    except Exception:
        pass  # 静默失败，不影响主流程

    return fallback_label


def _label_date_method(method: str) -> str:
    """指标日期方式中文解释（自动适配未知枚举值）"""
    if not method:
        return '未指定'
    label = FIELD_LABELS['date_method'].get(method)
    if label:
        return label
    # 未知枚举值：自动报警 + 兜底
    fallback = f'{method}（未知方式，建议在 FIELD_LABELS["date_method"] 中补充）'
    return _report_unknown_label('date_method', method, fallback)


def _label_survival_type(stype: str) -> str:
    """存续类型中文解释（自动适配未知枚举值）"""
    if not stype:
        return '未指定'
    label = FIELD_LABELS['survival_type'].get(stype)
    if label:
        return label
    # 未知枚举值：自动报警 + 兜底
    fallback = f'{stype}（未知类型，建议在 FIELD_LABELS["survival_type"] 中补充）'
    return _report_unknown_label('survival_type', stype, fallback)


def _label_org_scope(org_scope: str, issuer_types: list = None) -> str:
    """机构范围中文解释"""
    parts = []
    if org_scope:
        parts.append(str(org_scope))
    if issuer_types:
        if isinstance(issuer_types, list):
            parts.append(f'发行机构类型：{", ".join(str(t) for t in issuer_types)}')
        else:
            parts.append(f'发行机构类型：{issuer_types}')
    if not parts:
        return '未指定（全部机构）'
    return '；'.join(parts)


# ============================================================
# v2.0 新增：用户原始需求与需求确认记录构建
# ============================================================

def build_user_requirement(
    task: Optional[Dict] = None,
    user_requirement: Optional[Dict] = None,
) -> Dict[str, Any]:
    """构建"用户原始需求"模块数据

    数据来源优先级：
      1. 显式传入的 user_requirement 字典（AI 直接提供）
      2. 从 task 字典推导（批量执行模式）

    Args:
        task: 任务字典（来自 TaskManager），包含序号/任务分类/任务主题/任务内容/导出文件路径
        user_requirement: 显式传入的用户需求字典，可包含：
            - '需求描述'：用户提交的完整需求文字
            - '背景信息'：相关背景信息
            - '特殊要求'：特殊要求列表
            - '提交时间'：需求提交时间戳
            - '提交方式'：'AskUserQuestion' / '批量任务表' / '命令行参数'

    Returns:
        结构化的用户原始需求字典，包含以下键：
            - '任务序号' / '任务分类' / '任务主题' / '任务内容' / '导出文件路径'
            - '需求描述' / '背景信息' / '特殊要求' / '提交时间' / '提交方式'
            - v2.1.31 新增：'原始输入参数' / '选项设置'（完整记录任务原始输入）
    """
    result = {
        '任务序号': '',
        '任务分类': '',
        '任务主题': '',
        '任务内容': '',
        '导出文件路径': '',
        '需求描述': '',
        '背景信息': '',
        '特殊要求': '',
        '提交时间': '',
        '提交方式': '',
        # v2.1.31 新增：任务原始输入参数和选项设置
        '原始输入参数': '',
        '选项设置': '',
    }

    # 从 task 字典填充
    if task:
        result['任务序号'] = str(task.get('序号', ''))
        result['任务分类'] = task.get('任务分类', '')
        result['任务主题'] = task.get('任务主题', '')
        result['任务内容'] = task.get('任务内容', '')
        result['导出文件路径'] = task.get('导出文件路径', '')
        # 若未显式提供需求描述，则用任务内容作为需求描述
        if not result['需求描述']:
            result['需求描述'] = result['任务内容']
        # 批量任务表场景
        if not result['提交方式']:
            result['提交方式'] = '批量任务表'

        # v2.1.31 新增：提取任务原始输入参数（task 字典中所有非空字段）
        raw_params = {}
        for key, val in task.items():
            if val and key not in ('序号', '任务分类', '任务主题', '任务内容', '导出文件路径'):
                raw_params[key] = val
        if raw_params:
            result['原始输入参数'] = '；'.join([f'{k}={v}' for k, v in raw_params.items()])

    # 显式传入的 user_requirement 覆盖
    if user_requirement:
        for key, val in user_requirement.items():
            # v2.3 修复：'原始需求' 是历史遗留别名键（export_balance 等调用方使用），
            #   规范键名为 '需求描述'。若不映射，该键会被静默丢弃，导致用户提示词
            #   不出现在概览中。统一映射到规范键名，保证所有调用方的需求文字都能入档。
            _canonical_key = '需求描述' if key == '原始需求' else key
            if _canonical_key in result:
                result[_canonical_key] = val
        # 若显式提供了需求描述，覆盖 task 推导值
        if user_requirement.get('需求描述'):
            result['需求描述'] = user_requirement['需求描述']
        # 兼容别名：显式提供"原始需求"时同样覆盖 task 推导值
        elif user_requirement.get('原始需求'):
            result['需求描述'] = user_requirement['原始需求']
        # v2.1.31：显式传入的选项设置覆盖
        if user_requirement.get('选项设置'):
            result['选项设置'] = user_requirement['选项设置']
        if user_requirement.get('原始输入参数'):
            result['原始输入参数'] = user_requirement['原始输入参数']

    # v2.5 根源兜底（root-cause 修复）：任何来源（task / user_requirement）均未提供
    #   需求文字时，从进程级"当前任务需求描述"注册表拉取（confirmation_status 单例）。
    #   保证所有业务主题（含货架等未透传 user_requirement/task 的包装器）的概览
    #   都能记录用户原始提示词，而非直接落入 v2.4 缺失告警。
    if not result['需求描述']:
        try:
            from confirmation_status import get_task_requirement
            result['需求描述'] = get_task_requirement()
        except Exception:
            result['需求描述'] = ''

    # v2.4 强制提示词可见：需求描述为空时不得静默缺失
    #   背景：2026-08-12 用户反馈"所有导出概览必须填写提示词，否则无法确认对应何种导出"。
    #   任何来源（task / user_requirement / v2.5 注册表）均未提供需求文字时，
    #   写入醒目占位提示，避免概览 sheet 静默缺少"用户原始需求"内容。
    if not result['需求描述']:
        result['需求描述'] = '（未记录提示词：请补充本次导出对应的用户需求描述，以便确认导出场景）'
        result['背景信息'] = result['背景信息'] or '提示词缺失告警：本导出概览未记录用户输入的提示词内容'

    # 兜底：提交时间
    if not result['提交时间']:
        result['提交时间'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # 兜底：提交方式
    if not result['提交方式']:
        result['提交方式'] = 'AskUserQuestion'

    return result


def build_confirmation_log(
    confirmation_records: Optional[Dict[str, Any]] = None,
    confirmation_log: Optional[List[Dict]] = None,
    task_no: Optional[int] = None,
) -> List[Dict[str, str]]:
    """构建"需求确认记录"模块数据

    数据来源优先级：
      1. 显式传入的 confirmation_log 列表（AI 直接提供完整的问答记录）
      2. 从 confirmation_records（confirmation_status.get_records() 返回值）推导
      3. v2.2 兜底：两者均未传入时，自动从 confirmation_status.get_records() 拉取，
         保证所有导出主题的概览"需求确认记录"覆盖全部确认项（含最终确认）

    Args:
        confirmation_records: 确认项注册记录表（item_name -> ConfirmationRecord）
            通常来自 confirmation_status.get_records()
        confirmation_log: 显式传入的确认问答记录列表，每项可包含：
            - '序号'：问答序号
            - '主题'：确认项主题
            - '问题'：AI 提出的确认问题
            - '回答'：用户的具体回答
            - '来源'：'user' / 'default' / 'batch'
            - '时间戳'：确认时间
        task_no: 关联任务序号（用于从 confirmation_records 中筛选当前任务的记录）

    Returns:
        确认问答记录列表，每项包含：
            - '序号' / '主题' / '确认项' / '问题' / '回答' / '来源' / '时间戳'
    """
    # 优先级 1：显式传入的 confirmation_log
    if confirmation_log:
        result = []
        for i, item in enumerate(confirmation_log, 1):
            result.append({
                '序号': str(item.get('序号', i)),
                '主题': item.get('主题', ''),
                '确认项': item.get('确认项', item.get('name', '')),
                '问题': item.get('问题', item.get('question', '')),
                '回答': item.get('回答', item.get('answer', item.get('value', ''))),
                '来源': item.get('来源', item.get('source', 'user')),
                '时间戳': item.get('时间戳', item.get('timestamp', '')),
            })
        return result

    # 优先级 2（v2.2 兜底）：均未显式提供时，自动从 confirmation_status 注册表拉取，
    #   确保所有走 generate_and_save_overview 的主题（即使调用方未传确认记录）概览
    #   也能覆盖全部确认项（含最终确认）。显式传入时该兜底不生效。
    if not confirmation_log and not confirmation_records:
        try:
            from confirmation_status import get_records as _get_conf_records
            confirmation_records = _get_conf_records()
        except Exception:
            confirmation_records = None

    # 优先级 3：从 confirmation_records 推导
    if confirmation_records:
        result = []
        # 按 task_no 筛选（若提供）
        for i, (item_name, rec) in enumerate(confirmation_records.items(), 1):
            # 若指定了 task_no，只保留该任务的记录
            if task_no is not None:
                rec_task_no = getattr(rec, 'task_no', None)
                if rec_task_no is not None and rec_task_no != task_no:
                    continue
            result.append({
                '序号': str(i),
                '主题': '',
                '确认项': item_name,
                '问题': '',  # 从 records 无法还原原始问题
                '回答': getattr(rec, 'value', '') or '',
                '来源': getattr(rec, 'source', 'user'),
                '时间戳': getattr(rec, 'timestamp', ''),
            })
        return result

    # 无数据
    return []


# ============================================================
# 概览数据生成
# ============================================================

def generate_overview(
    config: Dict,
    df_summary: pd.DataFrame,
    output_path: str,
    overview_md_path: str = None,
    extra_info: Dict = None,
    user_requirement: Dict = None,
    confirmation_log: List[Dict] = None,
    task: Dict = None,
    confirmation_records: Dict = None,
):
    """生成导出概览数据字典

    Args:
        config: 导出配置字典（来自 confirm_before_export 或 get_default_config）
        df_summary: 主汇总表 DataFrame
        output_path: Excel 输出文件路径
        overview_md_path: MD 概览文档路径（None 则自动推导）
        extra_info: 额外信息字典（可扩展）
        user_requirement: v2.0 新增 - 用户原始需求字典（见 build_user_requirement）
        confirmation_log: v2.0 新增 - 需求确认记录列表（见 build_confirmation_log）
        task: v2.0 新增 - 任务字典（用于推导 user_requirement，当 user_requirement 未提供时）
        confirmation_records: v2.0 新增 - 确认项注册记录表（用于推导 confirmation_log，
            当 confirmation_log 未提供时。通常来自 confirmation_status.get_records()）

    Returns:
        概览数据字典（含 v2.0 新增的 _user_requirement 和 _confirmation_log 内部字段）
    """
    # 存续定义描述（v2.1.7 升级：支持 6 种存续产品模式）
    survival_type = config.get('survival_type', 'point')
    survival_date_range = config.get('survival_date_range')
    target_date = config.get('target_date', '')
    date_method = config.get('date_method', 'exact_date')

    if survival_type == 'range' and survival_date_range:
        # 模式 3：统计区间存续
        date_a, date_b = survival_date_range
        survival_def = (
            f'统计区间存续（A={date_a}, B={date_b}）：'
            f'actual_start_date <= {date_b} '
            f'且 (actual_end_date IS NULL OR actual_end_date > {date_a}) '
            f'AND 实际募集情况说明 ≠ 5'
        )
    elif survival_type == 'point_today':
        # 模式 2：最新日期存续
        from datetime import date as _date
        today = _date.today().strftime('%Y-%m-%d')
        survival_def = (
            f'最新日期存续（A={today}，当前日期）：'
            f'actual_start_date <= {today} '
            f'且 (actual_end_date IS NULL OR actual_end_date > {today}) '
            f'AND 实际募集情况说明 ≠ 5'
        )
    elif survival_type == 'no_date_founded':
        # 模式 4：不限定日期但需要成立
        survival_def = (
            f'不限定日期但需要成立：仅过滤 实际募集情况说明 ≠ 5 '
            f'（不限定实际成立日期、不限定实际结束日期）'
        )
    elif survival_type == 'no_date_established':
        # 模式 5：不限定日期但需要已经成立
        anchor = target_date if target_date else '统计日期'
        survival_def = (
            f'不限定日期但需要已经成立（A={anchor}）：'
            f'actual_start_date <= {anchor} '
            f'AND 实际募集情况说明 ≠ 5'
            f'（不限定实际结束日期）'
        )
    elif survival_type == 'no_filter':
        # 模式 6：日期和状态不限制
        survival_def = (
            f'日期和状态不限制：不过滤任何日期字段和实际募集情况说明，'
            f'导出所有产品（含募集失败、已结束、未来成立等）'
        )
    else:
        # 模式 1（默认）：统计日期存续
        survival_def = (
            f'统计日期存续（A={target_date}）：'
            f'actual_start_date <= {target_date} '
            f'且 (actual_end_date IS NULL OR actual_end_date > {target_date}）'
            f'（actual_end_date = {target_date} 当天视为已到期，不存续）'
            f'AND 实际募集情况说明 ≠ 5'
        )

    # 维度描述
    dimension = config.get('product_dimension', 'sub')
    dimension_label = '母产品（每行=1个product_id）' if dimension == 'product' else '子产品（每行=1个sub_id）'

    # MD 概览路径推导
    if overview_md_path is None:
        base = os.path.splitext(output_path)[0]
        overview_md_path = base + '_概览.md'

    # 产品数量：按维度去重后的产品数
    # - 母产品维度：按"登记编码"去重计数
    # - 子产品维度：按"登记编码"+"发行机构销售代码"去重计数
    # - 兜底：若对应列不存在，则用 DataFrame 行数
    if dimension == 'product':
        if '登记编码' in df_summary.columns:
            product_count = df_summary['登记编码'].nunique()
        else:
            product_count = len(df_summary)
    else:  # sub
        # 子产品维度需要同时有"登记编码"和"发行机构销售代码"才能正确去重
        # 若缺少"发行机构销售代码"，则退化为按"登记编码"去重（即母产品数）
        if '登记编码' in df_summary.columns and '发行机构销售代码' in df_summary.columns:
            product_count = df_summary.drop_duplicates(subset=['登记编码', '发行机构销售代码']).shape[0]
        elif '登记编码' in df_summary.columns:
            # 仅有登记编码，按登记编码去重（注意：这是母产品数，非子产品数）
            product_count = df_summary['登记编码'].nunique()
        else:
            product_count = len(df_summary)

    # 数据行数：拼接后最终结果的行数（可能与产品数量不同，如 range_all 模式下会大于产品数量）
    data_row_count = len(df_summary)

    # 机构范围中文解释
    org_scope_raw = config.get('org_scope', '')
    issuer_types = config.get('issuer_types') or (extra_info or {}).get('issuer_types')
    org_scope_label = _label_org_scope(org_scope_raw, issuer_types)

    # v2.0 新增：构建用户原始需求模块
    user_req = build_user_requirement(
        task=task,
        user_requirement=user_requirement,
    )

    # v2.1.31 新增：从 config 字典提取选项设置，补充到 user_req
    #   确保概览完整记录用户操作意图（所有任务相关的原始输入参数和选项设置）
    if config and not user_req.get('选项设置'):
        option_keys = [
            'product_dimension', 'field_scope', 'field_scope_confirmed',
            'survival_type', 'date_method', 'lookback_mode',
            'uniqueness_dimension', 'uniqueness_composite_enabled',
            'uniqueness_date_type', 'sort_config',
        ]
        options = []
        for key in option_keys:
            if key in config and config[key]:
                val = config[key]
                # 排序配置转字符串
                if isinstance(val, dict):
                    val = val.get('description', str(val))
                options.append(f'{key}={val}')
        if options:
            user_req['选项设置'] = '；'.join(options)

    # v2.0 新增：构建需求确认记录模块
    task_no = task.get('序号') if task else None
    conf_log = build_confirmation_log(
        confirmation_records=confirmation_records,
        confirmation_log=confirmation_log,
        task_no=task_no,
    )

    # 基础概览信息
    overview = {
        '机构范围': org_scope_label,
        '统计日期': target_date,
        '存续定义': survival_def,
        '存续类型': _label_survival_type(survival_type),
        '指标日期方式': _label_date_method(date_method),
        '维度': dimension_label,
        '产品数量': product_count,
        '数据行数': data_row_count,
        '字段数量': len(df_summary.columns),
        '输出结果路径': os.path.abspath(output_path),
        '输出结果名称': os.path.basename(output_path),
        '概览结果路径': os.path.abspath(overview_md_path),
        '概览结果名称': os.path.basename(overview_md_path),
    }

    # 可扩展：额外信息
    if extra_info:
        overview.update(extra_info)

    # 自动补充的参考信息
    overview['生成时间'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    overview['字段列表'] = '、'.join(df_summary.columns.tolist())

    # v2.2 新增：任务计时三字段（任务开始时间/任务结束时间/任务用时）
    # 数据源：task_timing 共享模块（dispatch 入口标记开始，导出管线收尾标记结束并回填）
    try:
        from task_timing import get_current as _get_task_timing
        _timing = _get_task_timing()
        overview['任务开始时间'] = _timing['任务开始时间']
        overview['任务结束时间'] = _timing['任务结束时间']
        overview['任务用时'] = _timing['任务用时']
    except Exception:
        pass

    # v2.0 新增：内部字段（以下划线开头，不直接展示在核心信息表格中）
    overview['_user_requirement'] = user_req
    overview['_confirmation_log'] = conf_log

    return overview


# ============================================================
# Excel 概览 Sheet
# ============================================================

def add_overview_sheet(wb, overview: Dict, sheet_name=OVERVIEW_SHEET_NAME):
    """向 Excel Workbook 添加概览 sheet

    v2.0 新增：在核心信息表格之前插入"用户原始需求"和"需求确认记录"两个分区
    v2.1 修复（Minimax 问题1/3）：同名 sheet 已存在时先删除再创建，
      避免 openpyxl 自动重命名为"导出概览1"导致双 sheet 并存

    Args:
        wb: openpyxl Workbook 对象
        overview: 概览数据字典
        sheet_name: sheet 名称（默认 '导出概览'）
    """
    from openpyxl.styles import Font, PatternFill, Alignment

    # v2.1 修复（Minimax 问题1/3）：同名 sheet 已存在则先删除，避免 openpyxl 自动加后缀"1"
    if sheet_name in wb.sheetnames:
        del wb[sheet_name]

    ws = wb.create_sheet(sheet_name, 0)  # 插入到第一个位置

    # 样式定义
    title_font = Font(bold=True, size=14, color='FFFFFF')
    title_fill = PatternFill('solid', fgColor='4472C4')
    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill('solid', fgColor='4472C4')
    section_font = Font(bold=True, size=12, color='FFFFFF')
    section_fill = PatternFill('solid', fgColor='5B9BD5')
    key_font = Font(bold=True)
    key_fill = PatternFill('solid', fgColor='D9E1F2')
    sub_key_fill = PatternFill('solid', fgColor='E7E6E6')
    wrap_alignment = Alignment(wrap_text=True, vertical='top')

    # 标题
    ws['A1'] = '导出概览'
    ws['A1'].font = title_font
    ws['A1'].fill = title_fill
    ws['A1'].alignment = Alignment(horizontal='center')
    ws.merge_cells('A1:B1')

    row_num = 3

    # ============================================================
    # v2.0 新增：用户原始需求分区
    # ============================================================
    user_req = overview.get('_user_requirement')
    if user_req:
        ws.cell(row=row_num, column=1, value='一、用户原始需求').font = section_font
        ws.cell(row=row_num, column=1).fill = section_fill
        ws.cell(row=row_num, column=1).alignment = Alignment(horizontal='left')
        ws.merge_cells(start_row=row_num, start_column=1, end_row=row_num, end_column=2)
        row_num += 1

        # 表头
        ws.cell(row=row_num, column=1, value='项目').font = header_font
        ws.cell(row=row_num, column=1).fill = header_fill
        ws.cell(row=row_num, column=2, value='内容').font = header_font
        ws.cell(row=row_num, column=2).fill = header_fill
        row_num += 1

        # 用户原始需求字段顺序（v2.1.31 新增：原始输入参数、选项设置）
        user_req_fields = [
            '任务序号', '任务分类', '任务主题', '任务内容',
            '导出文件路径', '需求描述', '背景信息', '特殊要求',
            '提交时间', '提交方式',
            '原始输入参数', '选项设置',
        ]
        for field in user_req_fields:
            if field in user_req and user_req[field]:
                cell_key = ws.cell(row=row_num, column=1, value=field)
                cell_key.font = key_font
                cell_key.fill = key_fill
                val_cell = ws.cell(row=row_num, column=2, value=str(user_req[field]))
                val_cell.alignment = wrap_alignment
                row_num += 1

        row_num += 1  # 空行分隔

    # ============================================================
    # v2.0 新增：需求确认记录分区
    # ============================================================
    conf_log = overview.get('_confirmation_log')
    if conf_log:
        ws.cell(row=row_num, column=1, value='二、需求确认记录').font = section_font
        ws.cell(row=row_num, column=1).fill = section_fill
        ws.cell(row=row_num, column=1).alignment = Alignment(horizontal='left')
        ws.merge_cells(start_row=row_num, start_column=1, end_row=row_num, end_column=2)
        row_num += 1

        # 说明
        ws.cell(row=row_num, column=1, value='说明').font = key_font
        ws.cell(row=row_num, column=1).fill = sub_key_fill
        note = (
            f'共 {len(conf_log)} 条确认记录。'
            f'来源标记：👤 user=用户主动确认（AskUserQuestion）；🔧 default=采用默认值；'
            f'📦 batch=批量任务表预置/脚本预置（非用户主动确认）。'
        )
        val_cell = ws.cell(row=row_num, column=2, value=note)
        val_cell.alignment = wrap_alignment
        row_num += 1

        # 逐条记录
        for rec in conf_log:
            # 确认项名称
            cell_key = ws.cell(row=row_num, column=1, value=f"确认项 #{rec.get('序号', '')}")
            cell_key.font = key_font
            cell_key.fill = key_fill

            # 构建回答内容
            source_emoji = {'user': '👤', 'default': '🔧', 'batch': '📦'}.get(rec.get('来源', 'user'), '·')
            answer_parts = []
            if rec.get('主题'):
                answer_parts.append(f"【主题】{rec['主题']}")
            if rec.get('确认项'):
                answer_parts.append(f"【确认项】{rec['确认项']}")
            if rec.get('问题'):
                answer_parts.append(f"【AI 提问】{rec['问题']}")
            if rec.get('回答'):
                answer_parts.append(f"【用户回答】{rec['回答']}")
            answer_parts.append(f"【来源】{source_emoji} {rec.get('来源', 'user')}"
                                f"（{'用户主动确认' if rec.get('来源') == 'user' else '非用户主动确认'}）")
            if rec.get('时间戳'):
                answer_parts.append(f"【时间】{rec['时间戳']}")
            answer_text = '\n'.join(answer_parts)

            val_cell = ws.cell(row=row_num, column=2, value=answer_text)
            val_cell.alignment = wrap_alignment
            row_num += 1

        row_num += 1  # 空行分隔

    # ============================================================
    # 核心信息分区
    # ============================================================
    section_title = '三、核心信息' if (user_req or conf_log) else '核心信息'
    ws.cell(row=row_num, column=1, value=section_title).font = section_font
    ws.cell(row=row_num, column=1).fill = section_fill
    ws.cell(row=row_num, column=1).alignment = Alignment(horizontal='left')
    ws.merge_cells(start_row=row_num, start_column=1, end_row=row_num, end_column=2)
    row_num += 1

    # 表头
    ws.cell(row=row_num, column=1, value='项目').font = header_font
    ws.cell(row=row_num, column=1).fill = header_fill
    ws.cell(row=row_num, column=2, value='内容').font = header_font
    ws.cell(row=row_num, column=2).fill = header_fill
    row_num += 1

    # 核心字段（排除以 _ 开头的内部字段和生成时间、字段列表）
    internal_keys = {'_user_requirement', '_confirmation_log', '生成时间', '字段列表'}
    for key, value in overview.items():
        if key.startswith('_') or key in internal_keys:
            continue
        cell_key = ws.cell(row=row_num, column=1, value=key)
        cell_key.font = key_font
        cell_key.fill = key_fill
        val_cell = ws.cell(row=row_num, column=2, value=str(value))
        val_cell.alignment = wrap_alignment
        row_num += 1

    row_num += 1  # 空行分隔

    # ============================================================
    # 字段列表分区
    # ============================================================
    if '字段列表' in overview:
        ws.cell(row=row_num, column=1, value='四、字段列表').font = section_font
        ws.cell(row=row_num, column=1).fill = section_fill
        ws.cell(row=row_num, column=1).alignment = Alignment(horizontal='left')
        ws.merge_cells(start_row=row_num, start_column=1, end_row=row_num, end_column=2)
        row_num += 1

        fields = overview['字段列表'].split('、')
        for i, f in enumerate(fields, 1):
            ws.cell(row=row_num, column=1, value=f'{i}.').font = key_font
            ws.cell(row=row_num, column=1).fill = key_fill
            val_cell = ws.cell(row=row_num, column=2, value=f)
            val_cell.alignment = wrap_alignment
            row_num += 1

    # 列宽
    ws.column_dimensions['A'].width = 20
    ws.column_dimensions['B'].width = 80

    return ws


# ============================================================
# MD 概览文档
# ============================================================

def generate_overview_md(overview: Dict, md_path: str):
    """生成独立的 MD 概览文档

    v2.0 新增：在核心信息之前插入"用户原始需求"和"需求确认记录"两个章节

    Args:
        overview: 概览数据字典
        md_path: MD 文件输出路径

    Returns:
        MD 文件路径
    """
    os.makedirs(os.path.dirname(md_path), exist_ok=True)

    lines = []
    lines.append(f'# 导出概览')
    lines.append(f'')
    lines.append(f'> 生成时间：{overview.get("生成时间", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))}')
    lines.append(f'')
    lines.append(f'---')
    lines.append(f'')

    # ============================================================
    # v2.0 新增：用户原始需求章节
    # ============================================================
    user_req = overview.get('_user_requirement')
    if user_req:
        lines.append(f'## 一、用户原始需求')
        lines.append(f'')
        lines.append(f'> 本模块完整记录用户在提出需求时提交的全部具体内容，包括需求描述、背景信息及特殊要求。')
        lines.append(f'')
        lines.append(f'| 项目 | 内容 |')
        lines.append(f'|------|------|')

        user_req_fields = [
            '任务序号', '任务分类', '任务主题', '任务内容',
            '导出文件路径', '需求描述', '背景信息', '特殊要求',
            '提交时间', '提交方式',
            '原始输入参数', '选项设置',
        ]
        for field in user_req_fields:
            if field in user_req and user_req[field]:
                lines.append(f'| {field} | {user_req[field]} |')

        lines.append(f'')
        lines.append(f'---')
        lines.append(f'')

    # ============================================================
    # v2.0 新增：需求确认记录章节
    # ============================================================
    conf_log = overview.get('_confirmation_log')
    if conf_log:
        lines.append(f'## 二、需求确认记录')
        lines.append(f'')
        lines.append(f'> 本模块详细记录 AI 通过 AskUserQuestion 功能与用户进行需求确认的完整交互过程，')
        lines.append(f'> 包括 AI 提出的所有确认问题、用户针对每个问题的具体回答内容、重要确认节点的时间戳。')
        lines.append(f'>')
        lines.append(f'> 来源标记：👤 user = 用户主动确认（AskUserQuestion）；🔧 default = 采用默认值；')
        lines.append(f'> 📦 batch = 批量任务表预置 / 脚本预置（非用户主动确认）。')
        lines.append(f'')
        lines.append(f'**共 {len(conf_log)} 条确认记录**')
        lines.append(f'')

        for rec in conf_log:
            seq = rec.get('序号', '')
            source_emoji = {'user': '👤', 'default': '🔧', 'batch': '📦'}.get(rec.get('来源', 'user'), '·')
            lines.append(f'### 确认项 #{seq}：{rec.get("确认项", "")}')
            lines.append(f'')

            if rec.get('主题'):
                lines.append(f'- **主题**：{rec["主题"]}')
            if rec.get('确认项'):
                lines.append(f'- **确认项名称**：{rec["确认项"]}')
            if rec.get('问题'):
                lines.append(f'- **AI 提问**：')
                lines.append(f'  > {rec["问题"]}')
            if rec.get('回答'):
                lines.append(f'- **用户回答**：{rec["回答"]}')
            lines.append(f'- **来源**：{source_emoji} {rec.get("来源", "user")}'
                         f'（{"用户主动确认" if rec.get("来源") == "user" else "非用户主动确认"}）')
            if rec.get('时间戳'):
                lines.append(f'- **时间戳**：{rec["时间戳"]}')
            lines.append(f'')

        lines.append(f'---')
        lines.append(f'')

    # ============================================================
    # 核心信息章节
    # ============================================================
    section_title = '三、核心信息' if (user_req or conf_log) else '核心信息'
    lines.append(f'## {section_title}')
    lines.append(f'')
    lines.append(f'| 项目 | 内容 |')
    lines.append(f'|------|------|')

    # 按固定顺序展示核心字段
    core_fields = [
        '机构范围', '统计日期', '存续定义', '维度',
        '产品数量', '数据行数', '字段数量',
        '输出结果路径', '输出结果名称',
        '概览结果路径', '概览结果名称',
        # v2.2 新增：任务计时三字段（与 Excel 概览 sheet"三、核心信息"一致）
        '任务开始时间', '任务结束时间', '任务用时',
    ]
    for field in core_fields:
        if field in overview:
            lines.append(f'| {field} | {overview[field]} |')

    lines.append(f'')
    lines.append(f'---')
    lines.append(f'')

    # 扩展信息
    internal_keys = {'_user_requirement', '_confirmation_log', '生成时间', '字段列表'}
    extra_fields = [k for k in overview.keys()
                    if k not in core_fields and k not in internal_keys and not k.startswith('_')]
    if extra_fields:
        lines.append(f'## 四、补充信息')
        lines.append(f'')
        lines.append(f'| 项目 | 内容 |')
        lines.append(f'|------|------|')
        for field in extra_fields:
            lines.append(f'| {field} | {overview[field]} |')
        lines.append(f'')

    # 字段列表（单独展示，因为内容较长）
    if '字段列表' in overview:
        section_num = '五' if extra_fields else '四'
        lines.append(f'---')
        lines.append(f'')
        lines.append(f'## {section_num}、字段列表')
        lines.append(f'')
        fields = overview['字段列表'].split('、')
        for i, f in enumerate(fields, 1):
            lines.append(f'{i}. {f}')
        lines.append(f'')

    with open(md_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    return md_path


# ============================================================
# 货架数据专用概览入口（C-002）
# ============================================================

def generate_shelf_export_overview(
    output_path: str,
    export_name: str,
    df_summary: pd.DataFrame,
    org_scope: str,
    stats_date: str,
    data_source: str,
    base_join_desc: str,
    sheet_count: int,
    wb=None,
    total_records: Optional[int] = None,
    date_range: Optional[str] = None,
    filter_rule: Optional[str] = None,
    export_scope: Optional[str] = None,
    extra_info: Optional[Dict] = None,
    user_requirement: Optional[Dict] = None,
    task: Optional[Dict] = None,
    date_method: str = 'exact_date',
):
    """生成货架数据导出概览，并写入 Excel/MD。

    该入口用于 C-002 统一货架类脚本的概览产物，强制补齐共享字段：
    - 机构范围
    - 统计日期
    - 输出结果路径
    - 概览结果路径

    同时保留调用方传入的业务补充信息，避免覆盖共享字段。

    v2.5 新增参数：
      - user_requirement: 用户原始需求字典（透传给 generate_overview，记录"用户原始需求"）
      - task: 任务字典（透传给 generate_overview，用于推导 user_requirement；
        未提供 user_requirement 时使用。即使两者都缺，也会走 v2.5 进程级注册表兜底）
    """
    config = {
        'org_scope': org_scope,
        'target_date': stats_date,
        'product_dimension': 'sub',
        'date_method': date_method,
        'survival_type': 'no_filter',
    }

    md_path = os.path.splitext(os.path.abspath(output_path))[0] + '_概览.md'

    protected_keys = {'机构范围', '统计日期', '输出结果路径', '概览结果路径'}

    business_info = {
        '导出名称': export_name,
        '数据来源': data_source,
        '基础库关联': base_join_desc,
        'sheet页数量': sheet_count,
    }
    if total_records is not None:
        business_info['总记录数'] = total_records
    if date_range:
        business_info['日期范围'] = date_range
    if filter_rule:
        business_info['筛选规则'] = filter_rule
    if export_scope:
        business_info['导出范围'] = export_scope
    if extra_info:
        for key, value in extra_info.items():
            if key not in protected_keys:
                business_info[key] = value

    overview = generate_overview(
        config=config,
        df_summary=df_summary,
        output_path=output_path,
        overview_md_path=md_path,
        extra_info=business_info,
        user_requirement=user_requirement,
        task=task,
    )

    if wb is not None:
        if OVERVIEW_SHEET_NAME in wb.sheetnames:
            del wb[OVERVIEW_SHEET_NAME]
        add_overview_sheet(wb, overview)

    generate_overview_md(overview, md_path)
    return overview, md_path


# ============================================================
# 一键生成（Excel sheet + MD 文档）
# ============================================================

def generate_and_save_overview(
    config: Dict,
    df_summary: pd.DataFrame,
    output_path: str,
    wb=None,
    extra_info: Dict = None,
    user_requirement: Dict = None,
    confirmation_log: List[Dict] = None,
    task: Dict = None,
    confirmation_records: Dict = None,
):
    """一键生成概览：生成数据 + 添加 Excel sheet + 写 MD 文档

    v2.0 新增参数：
      - user_requirement: 用户原始需求字典
      - confirmation_log: 需求确认记录列表
      - task: 任务字典（用于推导 user_requirement）
      - confirmation_records: 确认项注册记录表（用于推导 confirmation_log）

    Args:
        config: 导出配置字典
        df_summary: 主汇总表 DataFrame
        output_path: Excel 输出文件路径
        wb: openpyxl Workbook 对象（如提供，则添加概览 sheet）
        extra_info: 额外信息字典
        user_requirement: v2.0 新增 - 用户原始需求字典（见 build_user_requirement）
        confirmation_log: v2.0 新增 - 需求确认记录列表（见 build_confirmation_log）
        task: v2.0 新增 - 任务字典
        confirmation_records: v2.0 新增 - 确认项注册记录表

    Returns:
        (overview_dict, md_path)
    """
    # v2.1 修复（Minimax 问题3）：df_summary 形状校验
    #   防止调用方传入错误的 DataFrame（如从概览 sheet 读回的 2 列结构）
    #   导致字段列表坍缩为"项目、内容"2 条
    if df_summary is None or not isinstance(df_summary, pd.DataFrame):
        import warnings
        warnings.warn(
            'generate_and_save_overview: df_summary 为空或非 DataFrame，'
            '字段列表将为空，请检查调用方是否传入了正确的主汇总表'
        )
    elif len(df_summary.columns) <= 2 and not df_summary.empty:
        # 正常主汇总表至少含产品ID/登记编码等 >2 列；仅 2 列疑似从概览 sheet 读回
        import warnings
        warnings.warn(
            f'generate_and_save_overview: df_summary 仅 {len(df_summary.columns)} 列 '
            f'({list(df_summary.columns)})，疑似从概览 sheet 读回而非主汇总表，'
            f'字段列表将不完整。请检查 sheet_name 参数是否指向主汇总表'
        )

    # 生成概览数据
    overview = generate_overview(
        config=config,
        df_summary=df_summary,
        output_path=output_path,
        extra_info=extra_info,
        user_requirement=user_requirement,
        confirmation_log=confirmation_log,
        task=task,
        confirmation_records=confirmation_records,
    )

    md_path = overview['概览结果路径']

    # 添加 Excel 概览 sheet
    if wb is not None:
        add_overview_sheet(wb, overview)

    # 写 MD 文档
    generate_overview_md(overview, md_path)

    return overview, md_path
