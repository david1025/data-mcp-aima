#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
check_report_generator - Markdown 主报告生成器

版本: v1.6
创建日期: 2026-07-18
最后更新: 2026-09-26

功能：
  按第四部分 v2.0 §7.1-7.2 模板生成 Markdown 主报告，包含：
    - 报告头部信息 + 摘要
    - 一、数据合规性检查
    - 二、字段质量分析
    - 三、异常数据检查
    - 四、检查结论与建议
    - 附录：检查规则清单

依据：第四部分_已有数据验证与数据检查分析 v2.0 §7.1、§7.2、§9.5

变更历史：
  - v1.5 (2026-09-22)：导出概览「独立模式」推导统计日期的列白名单补齐各业务主题
    统计日期列（新增 净值统计日期 / 规模统计日期 / 货架统计日期 / 费率日期），
    与 data_check_analyzer 的 overview_config 自动推导口径保持一致。
  - v1.4 (2026-09-21)：略（历史变更见各次提交）。
"""

import os
from datetime import datetime
from typing import Dict, List, Optional

import pandas as pd

from scripts.check_rules.base_rule import CheckReport, CheckResult
# 豁免名单管理机制 v1.0：报告豁免提示语
try:
    from scripts.check_exemption import build_exemption_note
except ImportError:
    from check_exemption import build_exemption_note
# 改进：复用 export_overview 中的中文解释映射表（DRY 原则）
from export_overview import (
    FIELD_LABELS, _label_date_method, _label_survival_type, _label_org_scope,
)

__version__ = '1.6'


# ============================================================
# 主报告生成函数
# ============================================================

def generate_markdown_report(
    check_report: CheckReport,
    output_path: str,
    mode: str = "auto",
) -> str:
    """生成 Markdown 主报告

    Args:
        check_report: 检查报告对象
        output_path: 输出文件路径
        mode: 检查模式（"auto" / "standalone"）

    Returns:
        报告文件路径
    """
    # 确保目录存在
    os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)

    lines: List[str] = []
    df = check_report.summary.get('df')

    # -------- 报告头部 --------
    lines.extend(_build_header(check_report, mode))

    # -------- 报告摘要 --------
    lines.extend(_build_summary(check_report, df))

    # -------- 改进 #2：导出概览（报告摘要后） --------
    lines.extend(_build_export_overview_section(check_report, df))

    # 章节序号自动递增（修复：隐藏章节后序号不跳号）
    # 优化 12：扩展机制支持二级标题序号跟随一级标题
    # _section_counter[0] = 一级标题计数器
    # _section_counter[1:] = 各章节的二级标题计数器（每次 _next_section 追加一个 0）
    _section_counter = [0]

    def _next_section(title: str) -> str:
        """生成下一个带序号的一级标题"""
        _section_counter[0] += 1
        _section_counter.append(0)  # 为新章节初始化二级标题计数器
        cn_nums = ['', '一', '二', '三', '四', '五', '六', '七', '八', '九', '十']
        num = cn_nums[_section_counter[0]] if _section_counter[0] < len(cn_nums) else str(_section_counter[0])
        return f'## {num}、{title}'

    def _next_subsection(title: str) -> str:
        """生成下一个带序号的二级标题（跟随一级标题序号）

        优化 12：二级标题序号跟随一级标题动态调整。
        当一级标题隐藏时（如收益率充足率），后续章节的二级标题序号自动调整。
        """
        # _section_counter[0] 是当前一级标题序号
        # _section_counter[-1] 是当前章节的二级标题计数器
        if len(_section_counter) < 2:
            _section_counter.append(0)
        _section_counter[-1] += 1
        return f'### {_section_counter[0]}.{_section_counter[-1]} {title}'

    # -------- 数据合规性检查 --------
    lines.extend(_build_compliance_section(check_report, _next_section, _next_subsection))

    # -------- 字段质量分析 --------
    lines.extend(_build_field_quality_section(check_report, df, _next_section, _next_subsection))

    # -------- 数据唯一性验证结果（§15 联动）--------
    lines.extend(_build_uniqueness_section(check_report, _next_section, _next_subsection))

    # -------- 异常数据检查 --------
    lines.extend(_build_anomaly_section(check_report, _next_section, _next_subsection))

    # -------- 任务专属检查段（两段式报告第二段，v1.3 新增：逐日序列 R096/R097） --------
    lines.extend(_build_task_specific_section(
        check_report, _next_section, _next_subsection
    ))

    # -------- 收益率充足率分析（可能返回空列表，序号不占用） --------
    lines.extend(_build_yield_sufficiency_section(check_report, _next_section, _next_subsection))

    # -------- 需调整的底层数据（规范40，独立章节，错误产品单独提示） --------
    lines.extend(_build_underlying_data_correction_section(
        check_report, _next_section, _next_subsection
    ))

    # -------- 数据完整性提醒（GLM 智能体数据完整性保障 v1.0） --------
    lines.extend(_build_integrity_reminder_section(
        check_report, _next_section, _next_subsection
    ))

    # -------- 检查结论与建议 --------
    lines.extend(_build_conclusion_section(check_report, _next_section, _next_subsection))

    # -------- 附录：检查规则清单 --------
    lines.extend(_build_appendix_section(check_report))

    # 写入文件
    content = '\n'.join(lines)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(content)

    return output_path


# ============================================================
# 各章节构建函数
# ============================================================

def _build_header(check_report: CheckReport, mode: str) -> List[str]:
    """构建报告头部"""
    mode_label = '自动执行' if mode == 'auto' else '独立检查'
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    lines = [
        '# 数据检查分析报告',
        '',
        f'> **报告版本**：v1.0',
        f'> **生成时间**：{now}',
    ]
    # 报告版本信息之后必须展示任务计时三字段（与导出概览"三、核心信息"格式一致）
    try:
        from task_timing import get_current as _get_task_timing
        _timing = _get_task_timing()
        lines.append(f'> **任务开始时间**：{_timing["任务开始时间"]}')
        lines.append(f'> **任务结束时间**：{_timing["任务结束时间"]}')
        lines.append(f'> **任务用时**：{_timing["任务用时"]}')
    except Exception:
        pass
    lines.extend([
        f'> **检查模式**：{mode_label}',
        f'> **数据文件**：{check_report.data_file_path}',
        f'> **数据要求说明来源**：{_get_requirement_source(check_report)}',
        '',
        '---',
        '',
    ])
    return lines


def _get_requirement_source(check_report: CheckReport) -> str:
    """获取数据要求说明来源描述"""
    spec = check_report.summary.get('requirement_spec_source', '')
    if not spec:
        return '未提供'
    return spec


def _build_summary(check_report: CheckReport, df) -> List[str]:
    """构建报告摘要"""
    if df is None:
        return ['## 报告摘要', '', '- 数据文件未加载', '']

    total_rows = len(df)
    total_cols = len(df.columns)

    # 合规性统计
    compliance_results = check_report.compliance_results
    compliance_passed = sum(1 for r in compliance_results if r.passed)
    compliance_total = len(compliance_results)

    # 字段完整性
    field_quality = check_report.field_quality_results
    complete_fields = field_quality.get('complete_fields', 0)
    total_fields = field_quality.get('total_fields', total_cols)

    # 异常统计（融合合规 + 异常两类结果 + 任务专属检查段，与检查结论口径保持一致）
    _all_for_summary = (list(check_report.compliance_results)
                        + list(check_report.anomaly_results))
    for _extra in getattr(check_report, 'extra_reports', None) or []:
        _all_for_summary = (_all_for_summary + list(_extra.compliance_results)
                            + list(_extra.anomaly_results))
    failed_results = [r for r in _all_for_summary if not r.passed]
    anomaly_types = len(failed_results)
    affected_products = set()
    total_records = 0
    for r in failed_results:
        for a in r.anomalies:
            pid = a.sub_product_id or a.product_id
            if pid:
                affected_products.add(pid)
            total_records += 1

    conclusion = check_report.conclusion
    conclusion_emoji = {'合格': '✅', '不合格': '❌',
                        '有条件合格': '⚠️'}.get(conclusion, '')

    return [
        '## 报告摘要',
        '',
        f'- **数据文件规模**：{total_rows}行 × {total_cols}列',
        f'- **合规性检查**：{compliance_passed}/{compliance_total} 项通过',
        f'- **字段质量**：{complete_fields}/{total_fields} 字段完整',
        f'- **异常统计**：共 {anomaly_types} 类异常，'
        f'涉及 {len(affected_products)} 个产品，{total_records} 条记录',
        f'- **检查结论**：{conclusion_emoji} {conclusion}',
        '',
        '---',
        '',
    ]


# ============================================================
# 改进 #2：导出概览（报告摘要后）
# ============================================================

def _build_export_overview_section(check_report: CheckReport, df) -> List[str]:
    """构建导出概览章节（改进 #1：对齐 Excel 概览 sheet 内容质量）

    自动模式：从 check_report.summary 中的 overview_config / overview_extra_info 取
    独立模式：从 df 推导概览

    内容对齐 Excel 导出概览 sheet 的 21 项 + 补充数据分布分析
    """
    lines = ['## 导出概览', '']

    summary = check_report.summary or {}
    overview_config = summary.get('overview_config') or {}
    overview_extra = summary.get('overview_extra_info') or {}

    # ============================================================
    # 模块 A：基础元信息（对齐 Excel 概览 sheet 模块 A）
    # ============================================================
    lines.append('### 基础信息')
    lines.append('')
    lines.append('| 项目 | 内容 |')
    lines.append('|------|------|')

    if overview_config:
        # 自动模式：从 overview_config 取，并添加中文解释（复用 export_overview 的映射函数）
        lines.append(f'| 产品维度 | {overview_config.get("product_dimension", "-")} |')
        lines.append(f'| 统计日期 | {overview_config.get("target_date", "-")} |')
        # 指标日期方式：复用 export_overview 的中文解释函数
        date_method = overview_config.get("date_method", "")
        lines.append(f'| 指标日期方式 | {_label_date_method(date_method)} |')
        # 存续类型：复用 export_overview 的中文解释函数
        survival_type = overview_config.get("survival_type", "")
        lines.append(f'| 存续类型 | {_label_survival_type(survival_type)} |')
        if overview_config.get('survival_date_range'):
            lines.append(f'| 存续区间 | {overview_config.get("survival_date_range")} |')
        # 机构范围：复用 export_overview 的中文解释函数
        org_scope = overview_config.get("org_scope", "")
        issuer_types = overview_config.get("issuer_types") or overview_extra.get("issuer_types")
        lines.append(f'| 机构范围 | {_label_org_scope(org_scope, issuer_types)} |')
        lines.append(f'| 追溯起始 | {overview_config.get("lookback_start_date", "-")} |')
    else:
        # 独立模式：从 df 推导，并应用中文解释
        lines.append(f'| 产品维度 | sub（子产品，从数据推导） |')
        # 推导统计日期（含各业务主题统计日期列；货架主题为「货架统计日期」）
        if df is not None:
            for date_col in ['收益率统计日期', '净值统计日期', '规模统计日期',
                             '货架统计日期', '费率日期', '统计日期', '产品实际成立日期']:
                if date_col in df.columns:
                    dates = pd.to_datetime(df[date_col], errors='coerce').dropna()
                    if len(dates) > 0:
                        lines.append(f'| 统计日期 | {dates.max().strftime("%Y-%m-%d")}（从{date_col}推导） |')
                        break
            else:
                lines.append(f'| 统计日期 | -（从数据推导失败） |')
        else:
            lines.append(f'| 统计日期 | - |')
        # 默认值 + 中文解释
        lines.append(f'| 指标日期方式 | {_label_date_method("exact_date")}（默认） |')
        lines.append(f'| 存续类型 | {_label_survival_type("point")}（默认） |')
        # 推导机构范围
        if df is not None:
            org_scope = ''
            issuer_types = None
            if '发行机构' in df.columns:
                issuers = df['发行机构'].dropna().unique().tolist()
                if issuers:
                    org_scope = ', '.join(issuers)
            if '发行机构类型' in df.columns:
                issuer_types = df['发行机构类型'].dropna().unique().tolist()
            lines.append(f'| 机构范围 | {_label_org_scope(org_scope, issuer_types)}（从数据推导） |')
        else:
            lines.append(f'| 机构范围 | {_label_org_scope("", None)} |')
        lines.append(f'| 追溯起始 | 2019-01-01（默认） |')

    # 数据规模（从 df 取，对齐 Excel 的产品数量/数据行数/字段数量）
    if df is not None:
        total_rows = len(df)
        total_cols = len(df.columns)
        lines.append(f'| 产品数量 | {total_rows} |')
        lines.append(f'| 数据行数 | {total_rows} |')
        lines.append(f'| 字段数量 | {total_cols} |')

    # 文件路径信息（对齐 Excel 的 4 项路径）
    data_file = check_report.data_file_path or '-'
    lines.append(f'| 数据文件路径 | {data_file} |')
    lines.append(f'| 数据文件名称 | {os.path.basename(data_file) if data_file != "-" else "-"} |')

    lines.append('')

    # ============================================================
    # 模块 B：导出范围与数据源（对齐 Excel 概览 sheet 模块 B）
    # ============================================================
    if overview_extra:
        lines.append('### 导出范围与数据源')
        lines.append('')
        lines.append('| 项目 | 内容 |')
        lines.append('|------|------|')
        for k, v in overview_extra.items():
            if isinstance(v, (dict, list)):
                # 列表转字符串展示
                if isinstance(v, list):
                    v_str = ', '.join(str(x) for x in v)
                else:
                    v_str = str(v)[:200] + '...' if len(str(v)) > 200 else str(v)
                lines.append(f'| {k} | {v_str} |')
            else:
                # 对 metric_date_method 添加中文解释
                if k == 'metric_date_method' and v:
                    v_str = str(v)
                    if 'latest_before' in v_str and '（' not in v_str:
                        v = v_str.replace('latest_before', 'latest_before（取≤统计日期的最新一条指标数据）')
                    elif 'exact_date' in v_str and '（' not in v_str:
                        v = v_str.replace('exact_date', 'exact_date（取统计日期当天的精确指标数据）')
                lines.append(f'| {k} | {v} |')
        lines.append('')

    # ============================================================
    # 模块 C：系统信息（对齐 Excel 概览 sheet 模块 C）
    # ============================================================
    lines.append('### 系统信息')
    lines.append('')
    lines.append('| 项目 | 内容 |')
    lines.append('|------|------|')
    lines.append(f'| 生成时间 | {summary.get("generated_at", "-")} |')
    if df is not None:
        # 字段列表
        field_list = ', '.join(str(c) for c in df.columns)
        lines.append(f'| 字段列表 | {field_list} |')
    lines.append('')

    # ============================================================
    # 模块 D：数据分布分析（增强，Excel 概览 sheet 无此部分）
    # ============================================================
    if df is not None and len(df) > 0:
        lines.append('### 数据分布分析')
        lines.append('')

        # 发行机构分布
        if '发行机构' in df.columns:
            issuer_dist = df['发行机构'].value_counts()
            lines.append(f'**发行机构分布**（{len(issuer_dist)} 家）：')
            lines.append('')
            lines.append('| 发行机构 | 产品数 | 占比 |')
            lines.append('|---------|--------|------|')
            total = len(df)
            for issuer, count in issuer_dist.items():
                ratio = round(count / total * 100, 2)
                lines.append(f'| {issuer} | {count} | {ratio}% |')
            sum_count = issuer_dist.sum()
            sum_ratio = round(sum_count / total * 100, 2)
            lines.append(f'| **合计** | **{sum_count}** | **{sum_ratio}%** |')
            lines.append('')

        # 发行机构类型分布
        if '发行机构类型' in df.columns:
            type_dist = df['发行机构类型'].value_counts()
            if len(type_dist) > 0:
                lines.append(f'**发行机构类型分布**（{len(type_dist)} 种）：')
                lines.append('')
                lines.append('| 类型 | 产品数 | 占比 |')
                lines.append('|------|--------|------|')
                total = len(df)
                for t, count in type_dist.items():
                    ratio = round(count / total * 100, 2)
                    lines.append(f'| {t} | {count} | {ratio}% |')
                lines.append('')

        # 投资性质分布
        if '投资性质' in df.columns:
            inv_dist = df['投资性质'].value_counts()
            if len(inv_dist) > 0:
                lines.append(f'**投资性质分布**（{len(inv_dist)} 种）：')
                lines.append('')
                lines.append('| 投资性质 | 产品数 | 占比 |')
                lines.append('|---------|--------|------|')
                total = len(df)
                for t, count in inv_dist.items():
                    ratio = round(count / total * 100, 2)
                    lines.append(f'| {t} | {count} | {ratio}% |')
                lines.append('')

        # 募集方式分布
        if '募集方式' in df.columns:
            raise_dist = df['募集方式'].value_counts()
            if len(raise_dist) > 0:
                lines.append(f'**募集方式分布**：')
                lines.append('')
                lines.append('| 募集方式 | 产品数 | 占比 |')
                lines.append('|---------|--------|------|')
                total = len(df)
                for t, count in raise_dist.items():
                    ratio = round(count / total * 100, 2)
                    lines.append(f'| {t} | {count} | {ratio}% |')
                lines.append('')

        # 风险等级分布
        if '风险等级' in df.columns:
            risk_dist = df['风险等级'].value_counts()
            if len(risk_dist) > 0:
                lines.append(f'**风险等级分布**（{len(risk_dist)} 级）：')
                lines.append('')
                lines.append('| 风险等级 | 产品数 | 占比 |')
                lines.append('|---------|--------|------|')
                total = len(df)
                for t, count in risk_dist.items():
                    ratio = round(count / total * 100, 2)
                    lines.append(f'| {t} | {count} | {ratio}% |')
                lines.append('')

        # 产品成立日期范围
        if '产品实际成立日期' in df.columns:
            dates = pd.to_datetime(df['产品实际成立日期'], errors='coerce').dropna()
            if len(dates) > 0:
                lines.append('**产品成立日期分布**：')
                lines.append('')
                lines.append(f'- 最早成立日期：{dates.min().strftime("%Y-%m-%d")}')
                lines.append(f'- 最晚成立日期：{dates.max().strftime("%Y-%m-%d")}')
                lines.append(f'- 成立年限跨度：{(dates.max() - dates.min()).days / 365.25:.1f} 年')
                lines.append('')

    if not overview_config and df is not None:
        lines.append(f'> 说明：独立检查模式，概览信息基于历史导出数据推导。')
        lines.append('')

    lines.extend(['---', ''])
    return lines


# ============================================================
# v1.3：任务专属检查段（两段式报告第二段）
# ============================================================
# 场景：「指定字段在日期序列形式下展示」（逐日宽表）——
#   第 1 段：产品数据（基础信息块）沿用既有规则引擎与既有报告样式（compliance/anomaly 段）；
#   第 2 段：逐日序列块使用本次新增规则 R096（数据日期早于产品实际成立日期）/
#            R097（逐日宽表首日空值与序列连续性），由 extra_reports 注入。
# ============================================================

def _build_task_specific_section(check_report: CheckReport,
                                 next_section=None, next_subsection=None) -> List[str]:
    """构建「任务专属检查段」（两段式报告第二段）。

    数据来源：`check_report.extra_reports`（默认空 → 返回 []，对既有报告零影响）。
    """
    extra_reports = list(getattr(check_report, 'extra_reports', None) or [])
    if not extra_reports:
        return []

    lines: List[str] = []
    lines.append('')
    if next_section:
        lines.append(next_section('任务专属检查段（日期序列宽表）'))
    else:
        lines.append('## 任务专属检查段（日期序列宽表）')
    lines.append('')

    for ri, extra in enumerate(extra_reports, start=1):
        ds = dict((extra.summary or {}).get('date_series') or {})
        title = (extra.summary or {}).get('stage_title') or f'第 {ri} 段'
        if next_subsection:
            lines.append(next_subsection(title))
        else:
            lines.append(f'### {title}')
        lines.append('')

        if ds:
            lines.append('**逐日序列口径**')
            lines.append('')
            lines.append('| 项目 | 取值 |')
            lines.append('|---|---|')
            lines.append(f"| 日期范围 | {ds.get('grid_start', '-')} ~ {ds.get('grid_end', '-')}"
                         f"（{ds.get('grid_days', '-')} 列） |")
            lines.append(f"| 粒度 | {ds.get('granularity_label', ds.get('granularity', '-'))} |")
            lines.append(f"| 空值填充规则 | {ds.get('fill_mode_label', ds.get('fill_mode', '-'))} |")
            lines.append(f"| 成立日截断基准 | {ds.get('cutoff_field', '-')}"
                         f"（{ds.get('cutoff_dimension_label', '-')}） |")
            lines.append(f"| 历史前值回溯 | {ds.get('trace_mode_label', ds.get('trace_mode', '-'))} |")
            lines.append(f"| 逐日列数 | {ds.get('daily_columns', '-')} |")
            lines.append('')

        results = list(extra.compliance_results) + list(extra.anomaly_results)
        if not results:
            lines.append('本段无检查结果。')
            lines.append('')
            continue

        lines.append('**检查维度总表**')
        lines.append('')
        lines.append('| 规则ID | 规则名称 | 严重等级 | 类别 | 结论 | 异常数 | 检查说明 |')
        lines.append('|---|---|---|---|---|---|---|')
        for r in results:
            _sm = dict(getattr(r, 'summary', {}) or {})
            if getattr(r, 'is_skipped', None) or _sm.get('not_applicable'):
                verdict = '⚪ 不适用'
            elif r.passed:
                verdict = '✅ 通过'
            else:
                verdict = '❌ 未通过'
            sm = _sm
            note = sm.get('message') or ''
            if not note and sm.get('daily_prefixes') is not None:
                if sm.get('end_field') is not None:
                    # R098 存续右边界（到期日后仍有值）：以「到期日基准 / 已核行数」表述，
                    # 与 R097 的成立日口径区分（2026-09-21 修正：原通用模板只认 R097 的
                    # summary 键，R098 的 end_field/checked_rows 未映射 → 渲染为 None）
                    note = (f"日期前缀 {sm.get('daily_prefixes')} 组 / "
                            f"到期日基准 {sm.get('end_field')} / "
                            f"已核行数 {sm.get('checked_rows')} / "
                            f"越界行数 {sm.get('anomaly_count', 0)}")
                else:
                    note = (f"日期前缀 {sm.get('daily_prefixes')} 组 / 逐日列 {sm.get('daily_columns')} 列 / "
                            f"基准 {sm.get('base_field')} / 首日为空 {sm.get('first_day_empty_rows')} 行 / "
                            f"全空 {sm.get('all_null_rows')} 行")
            lines.append(f"| {getattr(r, 'rule_id', '')} | {getattr(r, 'rule_name', '')} | "
                         f"{getattr(r, 'severity', '')} | {getattr(r, 'category', '')} | {verdict} | "
                         f"{getattr(r, 'anomaly_count', 0)} | {note} |")
        lines.append('')

        failed = [r for r in results if not r.passed and getattr(r, 'anomalies', None)]
        if failed:
            lines.append('**异常明细**')
            lines.append('')
            lines.append('| 规则ID | 子产品ID | 登记编码 | 发行机构销售代码 | 发行机构 | 异常字段 | 原始值 | 预期值 | 异常原因 |')
            lines.append('|---|---|---|---|---|---|---|---|---|')
            for r in failed:
                for a in r.anomalies:
                    lines.append(
                        f"| {a.rule_id} | {a.sub_product_id} | {a.register_code} | {a.sales_code} | "
                        f"{a.issuer} | {a.anomaly_field} | {a.original_value} | {a.expected_value} | "
                        f"{str(a.anomaly_reason).replace('|', '/')} |"
                    )
            lines.append('')
        else:
            lines.append('本段无异常。')
            lines.append('')

    return lines


# ============================================================
# 改进 #5：收益率充足率分析
# ============================================================

def _build_yield_sufficiency_section(check_report: CheckReport, next_section=None, next_subsection=None) -> List[str]:
    """构建收益率充足率分析章节（改进 #5）

    从 R018 检查结果中提取充足率与缺失率，汇总展示
    """
    # 从 anomaly_results 中找 R018 结果
    r018_result = None
    for r in check_report.anomaly_results:
        if r.rule_id == 'R018':
            r018_result = r
            break
    # 也从 compliance_results 找
    if not r018_result:
        for r in check_report.compliance_results:
            if r.rule_id == 'R018':
                r018_result = r
                break

    # 隐藏条件 a：找不到 R018 结果，返回空列表（不显示"未启用"提示）
    if not r018_result:
        return []

    summary = r018_result.summary or {}

    # v2.2 修复：R018 被跳过（summary 含 skip_reason）时，显示可见的"跳过说明"章节，
    #   而不是静默隐藏——避免用户误以为"充足率已检查且通过"（任务46 根因：缺统计日期时
    #   原逻辑整章隐藏，附录却显示"✅ 通过"，用户无法感知检查未执行）
    skip_reason = summary.get('skip_reason')
    if skip_reason:
        title = next_section('收益率充足率分析') if next_section else '## 四、收益率充足率分析'
        lines = [title, '']
        lines.append(f'> ⚠️ **R018 收益率计算充足率检查未执行**：{skip_reason}')
        lines.append('')
        lines.extend(['---', ''])
        return lines

    # 隐藏条件 c：无实际检查内容（public_count=0 且 checked_metrics_count=0），返回空列表
    # 覆盖场景：无统计日期、无公募产品、无成立日期字段、未匹配到收益率字段等
    public_count = summary.get('public_count', 0)
    checked_metrics_count = summary.get('checked_metrics_count', 0)
    if public_count == 0 and checked_metrics_count == 0:
        return []

    title = next_section('收益率充足率分析') if next_section else '## 四、收益率充足率分析'
    lines = [title, '']

    metric_stats = summary.get('metric_stats', [])
    private_count = summary.get('private_count', 0)
    high_missing_threshold = summary.get('high_missing_threshold', 0.005)
    high_missing_indicators = summary.get('high_missing_indicators', [])

    # 汇总表
    sub_title = next_subsection('充足率汇总表') if next_subsection else '### 4.1 充足率汇总表'
    lines.append(sub_title)
    lines.append('')
    lines.append(f'- **公募产品总数（A）**：{public_count}')
    if private_count > 0:
        lines.append(f'- **私募产品数（已豁免）**：{private_count}')
    lines.append(f'- **醒目提示阈值**：缺失率 > {high_missing_threshold * 100}%')
    lines.append('')

    lines.append('| 指标 | 字段 | B（满足条件数） | C（有效结果数） | 充足率(C/B) | 缺失率(1-C/B) | 醒目提示 |')
    lines.append('|------|------|---------------|---------------|------------|--------------|---------|')

    for stat in metric_stats:
        metric = stat.get('metric', '-')
        field = stat.get('field', '-')
        b = stat.get('b_count', 0)
        c = stat.get('c_count', 0)
        suff = stat.get('sufficiency_rate', 0)
        miss = stat.get('missing_rate', 0)
        high = stat.get('high_missing', False)
        flag = '⚠️ 醒目' if high else '✅'
        if stat.get('field_missing'):
            lines.append(f'| {metric} | (字段不存在) | - | - | - | - | 跳过 |')
        elif b == 0:
            note = stat.get('note', '无满足硬性条件的产品')
            lines.append(f'| {metric} | {field} | 0 | 0 | - | - | {note} |')
        else:
            miss_pct = f'{miss * 100:.2f}%'
            lines.append(f'| {metric} | {field} | {b} | {c} | {suff}% | {miss_pct} | {flag} |')
    lines.append('')

    # 高缺失率指标清单
    if high_missing_indicators:
        sub_title = next_subsection('高缺失率指标清单') if next_subsection else '### 4.2 高缺失率指标清单'
        lines.append(sub_title)
        lines.append('')
        lines.append(f'> 以下指标缺失率 > {high_missing_threshold * 100}%，建议核查基础库数据：')
        lines.append('')
        lines.append('| 指标 | 字段 | 缺失率 | 完整产品清单 |')
        lines.append('|------|------|--------|-------------|')
        for ind in high_missing_indicators:
            lines.append(f'| {ind["metric"]} | {ind["field"]} | {ind["missing_rate"] * 100:.2f}% | 详见附表 sheet "异常_R018_收益率计算充足率检查" |')
        lines.append('')

    # 说明
    sub_title = next_subsection('统计说明') if next_subsection else '### 4.3 统计说明'
    lines.append(sub_title)
    lines.append('')
    lines.append('- **A（公募产品总数）**：本次检查范围内所有公募产品数量')
    lines.append('- **B（满足硬性条件数）**：公募产品中，成立天数满足指标计算硬性条件的产品数')
    lines.append('  - 近7日年化收益率：统计日期 - 产品成立日期 > 7 天')
    lines.append('  - 近1月年化收益率：统计日期 - 产品成立日期 > 30 天')
    lines.append('  - 近3月年化收益率：统计日期 - 产品成立日期 > 90 天')
    lines.append('  - 本月以来年化收益率：统计日期 - 本月初 > 1 天')
    lines.append('  - 本季以来年化收益率：统计日期 - 本季初 > 1 天')
    lines.append('  - 今年以来年化收益率：统计日期 - 今年初 > 1 天')
    lines.append('  - 成立以来年化收益率：统计日期 - 产品实际成立日期 > 2 天')
    lines.append('- **C（有效结果数）**：B 中字段值非空（有效数值）的产品数')
    lines.append('- **充足率**：C / B，应接近 100%')
    lines.append('- **缺失率**：1 - C / B，缺失率 > 0.5% 触发醒目提示')
    lines.append('- **计算口径限定（v2.6.0）**：仅计算口径收益率指标参与检查，披露/展示 7 日年化收益率等不参与')
    lines.append('- **动态适配**：仅检查数据中实际存在的收益率字段，未导出的字段不检查')
    lines.append(f'- **检查指标数**：{summary.get("checked_metrics_count", 0)} / {summary.get("total_metrics_count", 5)}（实际检查 / 总配置）')
    lines.append('')

    lines.extend(['---', ''])
    return lines


def _build_compliance_section(check_report: CheckReport, next_section=None, next_subsection=None) -> List[str]:
    """构建数据合规性检查章节"""
    title = next_section('数据合规性检查') if next_section else '## 一、数据合规性检查'
    lines = [title, '']

    compliance_results = check_report.compliance_results
    if not compliance_results:
        lines.extend(['无合规性检查结果。', ''])
        return lines

    # 检查维度总表
    sub_title = next_subsection('检查维度总表') if next_subsection else '### 1.1 检查维度总表'
    lines.append(sub_title)
    lines.append('')
    lines.append('| 检查项 | 预期值 | 实际值 | 合规数 | 不合规数 | 合规率 | 状态 |')
    lines.append('|--------|--------|--------|--------|---------|--------|------|')

    for r in compliance_results:
        summary = r.summary
        expected = summary.get('expected_issuers') or summary.get('expected_types') or '-'
        actual = summary.get('actual_issuers') or summary.get('actual_types') or '-'
        if isinstance(expected, list):
            expected = '、'.join(expected)
        if isinstance(actual, list):
            actual = '、'.join(actual)
        total = summary.get('total_products', 0)
        compliant = summary.get('compliant_products', 0)
        non_compliant = total - compliant
        rate = summary.get('compliant_rate', 100)
        status = '✅' if r.passed else '⚠️'
        lines.append(f'| {r.rule_name} | {expected} | {actual} | '
                     f'{compliant} | {non_compliant} | {rate}% | {status} |')
    lines.append('')

    # 不合规数据详细清单
    sub_title = next_subsection('不合规数据详细清单') if next_subsection else '### 1.2 不合规数据详细清单'
    lines.append(sub_title)
    lines.append('')
    has_anomalies = False
    for r in compliance_results:
        if r.passed:
            continue
        has_anomalies = True
        # 必须**显式**列出不合规产品
        # 1. 当 passed=False 但 anomalies 为空——告警（数据缺失）
        # 2. 当 passed=False 且 anomalies 非空——详细列出（产品ID/子产品ID/登记编码/不合规原因）
        lines.append(f'**{r.rule_name}（{r.rule_id}）**：')
        lines.append('')
        # 报告摘要（合规数/不合规数/合规率）
        summary = r.summary
        total = summary.get('total_products', 0)
        compliant = summary.get('compliant_products', 0)
        non_compliant = total - compliant
        if non_compliant > 0:
            lines.append(f'> 不合规产品数：**{non_compliant}** 个（共 {total} 个产品）')
            lines.append('')
        if not r.anomalies:
            # 状态不合规但无 anomalies--优先显示异常信息（如有）
            error_msg = summary.get('error', '')
            if error_msg:
                lines.append(f'⚠️ **规则执行异常**：`{error_msg}`')
                lines.append('')
                lines.append('**说明**：该规则在执行过程中抛出异常，请检查规则代码或数据格式。')
                lines.append('')
            else:
                # 状态不合规但无 anomalies--告警
                lines.append('⚠️ **数据缺失告警**：此规则状态不合规，但 `r.anomalies` 列表为空。')
                lines.append('')
                lines.append('**可能原因**：')
            lines.append('1. 检查规则（R015/R014/R024 等）执行时未填充 anomalies 字段')
            lines.append('2. 数据源 df 为空（请检查 product_scope.survival_type 与 df 匹配）')
            lines.append('3. 检查引擎未正确处理 product_scope 配置')
            lines.append('')
            lines.append('**建议处理**：')
            lines.append('- 检查 R015 等规则函数的 `result.anomalies = anomalies` 赋值')
            lines.append('- 检查 R015 跳过的 `skip_reason` 字段（maturity_product_data/no_filter 等）')
            lines.append('- 重新生成检查报告，确认 anomalies 列表正确填充')
            lines.append('')
        else:
            # 异常情况列表统一标准字段（序号、子产品ID、登记编码、发行机构销售代码、
            # 异常字段、原始值、预期值、异常原因、严重等级）
            lines.append('| 序号 | 子产品ID | 登记编码 | 发行机构销售代码 | '
                         '异常字段 | 原始值 | 预期值 | 异常原因 | 严重等级 |')
            lines.append('|------|---------|---------|----------------|'
                         '---------|--------|--------|---------|---------|')
            for i, a in enumerate(r.anomalies[:10], 1):
                severity_cn = {'critical': '严重', 'medium': '中等',
                               'minor': '轻微'}.get(a.severity, a.severity)
                lines.append(f'| {i} | {a.sub_product_id} | '
                             f'{a.register_code} | {a.sales_code} | {a.anomaly_field} | '
                             f'{a.original_value} | {a.expected_value} | '
                             f'{a.anomaly_reason} | {severity_cn} |')
            # 改进 #4：异常产品展示默认限 10 条，完整清单在附表
            if len(r.anomalies) > 10:
                lines.append(f'| ... | 共 {len(r.anomalies)} 条，此处展示前 10 条，'
                             f'完整清单详见附表 | | | | | | | |')
        lines.append('')

    if not has_anomalies:
        lines.append('✅ 所有合规性检查项均通过。')
        lines.append('')

    lines.extend(['---', ''])
    return lines


def _build_field_quality_section(check_report: CheckReport, df, next_section=None, next_subsection=None) -> List[str]:
    """构建字段质量分析章节"""
    title = next_section('字段质量分析') if next_section else '## 二、字段质量分析'
    lines = [title, '']

    if df is None:
        lines.extend(['数据文件未加载，无法进行字段质量分析。', ''])
        return lines

    field_quality = check_report.field_quality_results
    field_stats = field_quality.get('field_stats', [])

    # 字段质量分析总表
    sub_title = next_subsection('字段质量分析总表') if next_subsection else '### 2.1 字段质量分析总表'
    lines.append(sub_title)
    lines.append('')
    lines.append('| 字段名 | 字段类型 | 去重值数 | 填充数 | 填充率 | 状态 |')
    lines.append('|--------|---------|---------|--------|--------|------|')
    for stat in field_stats:
        status = '✅' if stat.get('fill_rate', 0) >= 95 else '⚠️'
        lines.append(f'| {stat["name"]} | {stat["type"]} | {stat["unique_count"]} | '
                     f'{stat["non_null"]} | {stat["fill_rate"]}% | {status} |')
    lines.append('')

    # 数值型字段详细统计表
    numeric_stats = field_quality.get('numeric_stats', [])
    if numeric_stats:
        sub_title = next_subsection('数值型字段详细统计表') if next_subsection else '### 2.2 数值型字段详细统计表'
        lines.append(sub_title)
        lines.append('')
        lines.append('| 字段名 | 最大值 | 最小值 | 众数 | 均值 | 中位数 | '
                     '标准差 | 25%分位 | 75%分位 |')
        lines.append('|--------|--------|--------|------|------|--------|'
                     '--------|---------|---------|')
        for stat in numeric_stats:
            lines.append(f'| {stat["name"]} | {stat["max"]} | {stat["min"]} | '
                         f'{stat["mode"]} | {stat["mean"]} | {stat["median"]} | '
                         f'{stat["std"]} | {stat["q25"]} | {stat["q75"]} |')
        lines.append('')

    # 字符串型字段详细统计表
    string_stats = field_quality.get('string_stats', [])
    if string_stats:
        sub_title = next_subsection('字符串型字段详细统计表') if next_subsection else '### 2.3 字符串型字段详细统计表'
        lines.append(sub_title)
        lines.append('')
        lines.append('| 字段名 | 平均长度 | 最大长度 | 最小长度 |')
        lines.append('|--------|---------|---------|---------|')
        for stat in string_stats:
            lines.append(f'| {stat["name"]} | {stat["avg_len"]} | '
                         f'{stat["max_len"]} | {stat["min_len"]} |')
        lines.append('')

    # 去重值清单（低基数字段）
    low_cardinality = field_quality.get('low_cardinality_fields', [])
    if low_cardinality:
        sub_title = next_subsection('去重值清单（低基数字段，去重值数 ≤ 20）') if next_subsection else '### 2.4 去重值清单（低基数字段，去重值数 ≤ 20）'
        lines.append(sub_title)
        lines.append('')
        for field_info in low_cardinality:
            lines.append(f'**{field_info["name"]}**（{field_info["unique_count"]} 个去重值）：')
            lines.append('')
            lines.append('| 值 | 频次 | 占比 |')
            lines.append('|----|------|------|')
            # 改进 #2：合计行计算
            sum_count = 0
            sum_ratio = 0.0
            for val_info in field_info['values']:
                lines.append(f'| {val_info["value"]} | {val_info["count"]} | '
                             f'{val_info["ratio"]}% |')
                sum_count += val_info['count']
                sum_ratio += val_info['ratio']
            # 改进 #2：添加合计行
            lines.append(f'| **合计** | **{sum_count}** | **{round(sum_ratio, 2)}%** |')
            # 改进 #2：100% 验证 + 异常警报
            # 去重值清单的占比合计应 = 100%（空值已纳入为单独项）
            if abs(sum_ratio - 100.0) > 0.5:
                # 偏离 100% 超过 0.5%，触发警报
                lines.append('')
                lines.append(f'> ⚠️ **合计验证警报**：占比合计 {round(sum_ratio, 2)}% 偏离 100%，'
                             f'偏差 {round(sum_ratio - 100.0, 2)}%，请检查数据完整性！')
            else:
                lines.append(f'> ✅ 合计验证通过：占比合计 {round(sum_ratio, 2)}% ≈ 100%')
            lines.append('')

    # 高基数数值字段分箱统计（收益率等特殊字段）
    high_cardinality_bins = field_quality.get('high_cardinality_bins', [])
    if high_cardinality_bins:
        sub_title = next_subsection('高基数数值字段分箱统计（去重值数 > 20）') if next_subsection else '### 2.5 高基数数值字段分箱统计（去重值数 > 20）'
        lines.append(sub_title)
        lines.append('')
        lines.append('> 针对收益率等高频次特殊字段，逐值频次统计无意义，改为按数值范围分箱统计。')
        lines.append('')
        for field_info in high_cardinality_bins:
            method_label = {'equal_width': '等距分箱', 'deciles': '分位数分箱(deciles)'}.get(
                field_info.get('bin_method', ''), field_info.get('bin_method', ''))
            lines.append(f'**{field_info["name"]}**（{field_info["unique_count"]} 个去重值，'
                         f'范围 [{field_info["min"]}, {field_info["max"]}]，'
                         f'{method_label} {field_info.get("n_bins", 10)} 箱）：')
            lines.append('')
            lines.append('| 数值范围 | 频次 | 占比 |')
            lines.append('|---------|------|------|')
            # 改进 #2：合计行计算
            sum_count = 0
            sum_ratio = 0.0
            for bin_info in field_info['bins']:
                lines.append(f'| {bin_info["range"]} | {bin_info["count"]} | '
                             f'{bin_info["ratio"]}% |')
                sum_count += bin_info['count']
                sum_ratio += bin_info['ratio']
            # 改进 #2：添加合计行
            # 分箱统计的占比合计 ≈ 填充率（空值已剔除，不参与分箱）
            lines.append(f'| **合计** | **{sum_count}** | **{round(sum_ratio, 2)}%** |')
            lines.append('')
            # 改进 #2：合计验证（分箱统计的合计应 = 非空数值数，占比合计 ≈ 填充率）
            # 查找该字段的填充率
            field_stat = next((s for s in field_stats if s['name'] == field_info['name']), None)
            if field_stat:
                fill_rate = field_stat.get('fill_rate', 0)
                non_null = field_stat.get('non_null', 0)
                lines.append(f'> 📊 合计验证：频次合计 {sum_count} = 非空数值数 {non_null}，'
                             f'占比合计 {round(sum_ratio, 2)}% ≈ 填充率 {fill_rate}%'
                             f'（空值已剔除，不参与分箱）')
                # 异常警报：频次合计 ≠ 非空数值数
                if sum_count != non_null:
                    lines.append('')
                    lines.append(f'> ⚠️ **合计验证警报**：频次合计 {sum_count} ≠ 非空数值数 {non_null}，'
                                 f'偏差 {sum_count - non_null} 条，请检查分箱逻辑！')
            lines.append('')

    # v2.3.1 新增：指标块说明（《净值计算指标导出底层逻辑》§17.5，GLM 问题六沉淀项）
    lines.extend(_build_metric_block_section(check_report, df, next_subsection=next_subsection))

    lines.extend(['---', ''])
    return lines


# ============================================================
# v2.3.1 新增：指标块说明（GLM 问题六 / Deepseek 问题二沉淀项）
# ============================================================

def _build_metric_block_section(check_report: CheckReport, df, next_subsection=None) -> List[str]:
    """构建"指标块说明"章节（指标计算主题检查报告标准章节）

    依据《净值计算指标导出底层逻辑》§17.5：按"基础信息 + 指标块 + 测算规模"结构
    分组呈现字段质量，每个指标块说明包含统计日期列、是否×100、时间窗口清单及各窗口覆盖率。

    数据来源：
      1. check_report.summary['metric_blocks']（任务脚本通过 run_data_check(..., metric_blocks=[...]) 传入）
      2. 未传入时从 df 列名自动推导（_auto_derive_metric_blocks）

    Args:
        check_report: 检查报告对象
        df: 数据 DataFrame
        next_subsection: 二级标题生成器

    Returns:
        Markdown 行列表（无指标块时返回空列表）
    """
    summary = check_report.summary or {}
    blocks = summary.get('metric_blocks') or []
    if not blocks:
        blocks = _auto_derive_metric_blocks(df)

    if not blocks:
        return []

    lines = []
    sub_title = next_subsection('指标块说明') if next_subsection else '### 2.6 指标块说明'
    lines.append(sub_title)
    lines.append('')
    lines.append('> 按《净值计算指标导出底层逻辑》§17.5：按指标块分组呈现字段质量，'
                 '便于快速定位"某指标块整体缺失"问题。')
    lines.append('')

    # 指标块总表
    lines.append('| 指标块 | 统计日期列 | 是否×100 | 时间窗口 | 来源表 |')
    lines.append('|--------|-----------|---------|---------|--------|')
    for b in blocks:
        name = b.get('name', '-')
        stat_col = b.get('stat_date_col', '-')
        need_x100 = b.get('need_x100')
        if need_x100 is True:
            x100_cn = '是'
        elif need_x100 is False:
            x100_cn = '否（库值已×100）'
        else:
            x100_cn = '—'
        windows = b.get('windows') or []
        windows_cn = '、'.join(windows) if windows else '-'
        source = b.get('source_tables', '-')
        lines.append(f'| {name} | {stat_col} | {x100_cn} | {windows_cn} | {source} |')
    lines.append('')

    # 每个指标块的各窗口覆盖率
    if df is not None and len(df) > 0:
        total = len(df)
        for b in blocks:
            name = b.get('name', '-')
            windows = b.get('windows') or []
            if not windows:
                continue
            lines.append(f'**{name}块**（总行数 {total}）：')
            lines.append('')
            lines.append('| 时间窗口 | 非空数 | 覆盖率 |')
            lines.append('|---------|--------|--------|')
            for w in windows:
                col = _find_metric_window_col(df, w, name)
                if col:
                    non_null = int(df[col].notna().sum())
                    rate = f'{non_null / total * 100:.1f}%' if total else '-'
                    lines.append(f'| {w} | {non_null} | {rate} |')
                else:
                    lines.append(f'| {w} | — | —（无该列） |')
            lines.append('')

    lines.extend(['---', ''])
    return lines


def _find_metric_window_col(df, window_cn: str, block_name: str) -> Optional[str]:
    """查找指标块某时间窗口对应的数据列名（v2.6.1 修复）

    兼容两类列名：
      1. 精确匹配：`{窗口}{块名}` 与 `{窗口}{块名}（%）`
         （如最大回撤块列名"近1月最大回撤（%）"）
      2. 模糊匹配：以窗口前缀开头且包含块名的列
         （如收益率块列名"近1月年化收益率（%）"——块名为"收益率"，
          实际列名带"年化"，精确拼接 `{窗口}收益率（%）` 无法命中）

    修复背景：`_auto_derive_metric_blocks` 对收益率列名做了"年化"归一化
    （stem 去掉"年化"得到窗口前缀），但覆盖率统计处仍按 `{窗口}{块名}（%）`
    精确拼接，导致收益率块所有窗口显示"无该列"。本函数统一列查找口径。

    Args:
        df: 数据 DataFrame
        window_cn: 时间窗口中文名（如"近1月"）
        block_name: 指标块名（如"收益率"、"最大回撤"）

    Returns:
        命中列名；未命中返回 None
    """
    for c in (f'{window_cn}{block_name}', f'{window_cn}{block_name}（%）'):
        if c in df.columns:
            return c
    for c in df.columns:
        if (c.startswith(window_cn) and block_name in c
                and not c.endswith('统计日期')):
            return c
    return None


# 指标块后缀 → (默认统计日期列, 是否×100, 来源表说明)
_METRIC_BLOCK_DEFAULTS = {
    '收益率': ('收益率统计日期', False, 'annualized_{compound,simple}_return + this_month_supplement_return'),
    '最大回撤': ('最大回撤统计日期', True, 'max_drawdown + this_month_supplement_risk'),
    '波动率': ('波动率统计日期', True, 'volatility_seven_day_basis + seven_day_supplement + this_month_supplement_risk'),
    '下行波动率': ('下行波动率统计日期', True, 'downward_volatility_seven_day_basis + seven_day_supplement + this_month_supplement_risk'),
    '夏普比率': ('夏普比率统计日期', False, 'sharpe_seven_day_basis + seven_day_supplement + this_month_supplement_risk_adjust_return'),
    '测算规模': ('测算存续规模统计日期', None, 'product_sub_balance（source ≠ 6）'),
}

_WINDOW_CN_ORDER = [
    '近7日', '近1月', '近3月', '近半年', '近1年', '近2年', '近3年',
    '本月以来', '本季以来', '本年以来', '成立以来',
]


def _auto_derive_metric_blocks(df) -> List[Dict]:
    """从数据列名自动推导指标块（v2.3.1 新增）

    识别规则：按指标块后缀（长后缀优先，避免"下行波动率"被"波动率"抢先匹配）
    匹配列名（排除"统计日期"列），提取时间窗口前缀并按标准顺序排序。

    Args:
        df: 数据 DataFrame

    Returns:
        指标块元数据列表
    """
    if df is None:
        return []

    blocks = []
    used_cols = set()
    # 长后缀优先：'下行波动率' 必须先于 '波动率' 匹配
    suffixes = sorted(_METRIC_BLOCK_DEFAULTS.keys(), key=len, reverse=True)

    for suffix in suffixes:
        matched = []
        for c in df.columns:
            # v1.1 健壮性修复：列名可能为非字符串（如无名列 NaN/日期），跳过以免 .endswith 报错
            if not isinstance(c, str):
                continue
            stem = c[:-3] if c.endswith('（%）') else c
            if stem.endswith(suffix) and not c.endswith('统计日期') and c not in used_cols:
                matched.append(c)
        if not matched:
            continue
        windows = []
        for col in matched:
            stem = col[:-3] if col.endswith('（%）') else col
            w = stem[: -len(suffix)]
            # 收益率列名形如"近7日年化收益率（%）"，窗口前缀带"年化"，归一化为"近7日"
            if suffix == '收益率' and w.endswith('年化'):
                w = w[: -len('年化')]
            if w and w not in windows:
                windows.append(w)
        windows.sort(key=lambda w: _WINDOW_CN_ORDER.index(w) if w in _WINDOW_CN_ORDER else 99)

        stat_col, need_x100, source = _METRIC_BLOCK_DEFAULTS.get(suffix, (f'{suffix}统计日期', None, '-'))
        blocks.append({
            'name': suffix,
            'stat_date_col': stat_col,
            'need_x100': need_x100,
            'windows': windows,
            'source_tables': source,
        })
        used_cols.update(matched)

    return blocks


def _build_uniqueness_section(check_report: CheckReport, next_section=None, next_subsection=None) -> List[str]:
    """构建数据唯一性验证结果章节（§15 联动）

    自动展示 §15.1/§15.2 唯一性检查结果
    触发规则：R_UNQ_NET_DIMENSION（产品维度）、R_UNQ_NET_COMPOSITE（复合维度）、R012（用户自定义字段组合）
    """
    title = next_section('数据唯一性验证结果') if next_section else '## 三、数据唯一性验证结果'
    lines = [title, '']
    lines.append('> **§15 联动**：本章节展示净值数据导出的唯一性检查结果，包括 §15.1 产品维度、§15.2 复合维度、以及 R012 用户自定义字段组合检查。')
    lines.append('')

    # 收集所有唯一性相关规则的结果
    uniqueness_rules = [
        'R012', 'R_UNQ_NET_DIMENSION', 'R_UNQ_NET_COMPOSITE',
    ]
    uniqueness_results = [
        r for r in check_report.anomaly_results
        if r.rule_id in uniqueness_rules
    ]

    if not uniqueness_results:
        # 没有唯一性规则的结果（可能不是净值数据）
        lines.append('📋 本次检查不涉及净值数据唯一性规则。')
        lines.append('')
        lines.extend(['---', ''])
        return lines

    # §15.1 产品维度唯一性
    dim_results = [r for r in uniqueness_results if r.rule_id == 'R_UNQ_NET_DIMENSION']
    lines.append('### 3.1 §15.1 产品维度唯一性')
    lines.append('')
    if dim_results:
        for r in dim_results:
            dim = r.summary.get('dimension', 'sub')
            dim_field = r.summary.get('dimension_field', '子产品ID')
            total = r.summary.get('total_checked', 0)
            anomalies = r.summary.get('anomaly_count', 0)
            status = '✅ 通过' if r.passed else '❌ 未通过'
            lines.append(f'- **维度选择**: {dim}（{dim_field}）')
            lines.append(f'- **检查记录数**: {total}')
            lines.append(f'- **违反记录数**: {anomalies}')
            lines.append(f'- **结果**: {status}')
            if not r.passed and anomalies > 0:
                lines.append(f'- **建议**: 检查导出逻辑，§15.1 算法应保证每个 {dim_field} 仅 1 条最新记录')
    else:
        lines.append('📋 本次检查未触发 §15.1 规则（可能不是单条最新净值快照导出）。')
    lines.append('')

    # §15.2 复合维度唯一性
    comp_results = [r for r in uniqueness_results if r.rule_id == 'R_UNQ_NET_COMPOSITE']
    lines.append('### 3.2 §15.2 复合维度唯一性')
    lines.append('')
    if comp_results:
        for r in comp_results:
            dim = r.summary.get('dimension', 'sub')
            dim_field = r.summary.get('dimension_field', '子产品ID')
            date_field = r.summary.get('date_field', '净值日期')
            total = r.summary.get('total_checked', 0)
            anomalies = r.summary.get('anomaly_count', 0)
            status = '✅ 通过' if r.passed else '❌ 未通过'
            lines.append(f'- **复合维度**: [{dim_field}, {date_field}]')
            lines.append(f'- **检查记录数**: {total}')
            lines.append(f'- **违反记录数**: {anomalies}')
            lines.append(f'- **结果**: {status}')
            if not r.passed and anomalies > 0:
                lines.append(f'- **建议**: 检查导出逻辑，§15.2 算法应保证 ({dim_field}, {date_field}) 组合唯一')
    else:
        lines.append('📋 本次检查未触发 §15.2 规则（可能不是区间多条净值导出）。')
    lines.append('')

    # R012 用户自定义字段组合
    r012_results = [r for r in uniqueness_results if r.rule_id == 'R012']
    if r012_results:
        lines.append('### 3.3 R012 用户自定义字段组合唯一性')
        lines.append('')
        for r in r012_results:
            key_cols = r.summary.get('key_columns', [])
            duplicates = r.summary.get('duplicate_count', 0)
            groups = r.summary.get('duplicate_groups', 0)
            status = '✅ 通过' if r.passed else '❌ 未通过'
            lines.append(f'- **唯一性字段组合**: {key_cols}')
            lines.append(f'- **重复记录数**: {duplicates}')
            lines.append(f'- **重复组数**: {groups}')
            lines.append(f'- **结果**: {status}')
        lines.append('')

    # 综合结论（以 R012 用户自定义字段组合为最终判定依据）
    #   修改原因：§15.1/§15.2 为净值导出算法的参考性检查，
    #   实际业务唯一性应以用户确认的 R012 字段组合为准。
    #   当 R012 通过时，即使 §15.1/§15.2 未通过，综合结论也为通过。
    r012_passed = True
    if r012_results:
        r012_passed = all(r.passed for r in r012_results)
    elif not uniqueness_results:
        r012_passed = True  # 无任何唯一性结果时默认通过
    # 当无 R012 结果但有 §15.1/§15.2 结果时，回退到原逻辑（兼容旧场景）
    elif not r012_results and uniqueness_results:
        r012_passed = all(r.passed for r in uniqueness_results)

    # 收集未通过的参考性检查（§15.1/§15.2）
    ref_failed = [
        r for r in uniqueness_results
        if r.rule_id in ('R_UNQ_NET_DIMENSION', 'R_UNQ_NET_COMPOSITE') and not r.passed
    ]

    lines.append('### 3.4 综合结论')
    lines.append('')
    if r012_passed:
        if ref_failed:
            # R012 通过但存在参考性检查未通过
            ref_names = []
            for r in ref_failed:
                if r.rule_id == 'R_UNQ_NET_DIMENSION':
                    ref_names.append('§15.1 产品维度')
                elif r.rule_id == 'R_UNQ_NET_COMPOSITE':
                    ref_names.append('§15.2 复合维度')
            lines.append(
                f'✅ **整体通过**（R012 用户自定义字段组合唯一性已通过）。'
                f'参考性检查 { "、".join(ref_names) } 存在违规，但不影响整体结论。'
            )
        else:
            lines.append('✅ **所有唯一性规则通过**，数据在产品维度/复合维度/用户自定义字段组合下均保证唯一。')
    else:
        lines.append('❌ **存在唯一性违规**（R012 用户自定义字段组合未通过），请检查上述违规记录，必要时重新导出。')
    lines.append('')

    lines.extend(['---', ''])
    return lines


def _build_anomaly_section(check_report: CheckReport, next_section=None, next_subsection=None) -> List[str]:
    """构建异常数据检查章节"""
    title = next_section('异常数据检查') if next_section else '## 四、异常数据检查'
    lines = [title, '']

    anomaly_results = [r for r in check_report.anomaly_results if not r.passed]
    # 过滤掉 is_skipped=True 的"不适用"规则（避免进入异常汇总表）
    anomaly_results = [r for r in anomaly_results if not getattr(r, 'is_skipped', False)]

    # 豁免名单应用情况（豁免名单管理机制 v1.0）：
    # 无论检查结果是否通过，只要应用了豁免名单，均需明确提示（需求 3/4）
    exempted_rules = [
        r for r in check_report.anomaly_results
        if (r.summary or {}).get('exempted_applied')
    ]

    # 全部通过（含豁免后通过）时：若应用过豁免名单，仍展示豁免应用情况小节
    if not anomaly_results and not exempted_rules:
        lines.extend(['✅ 所有异常检查规则均通过，未发现异常数据。', ''])
        lines.extend(['---', ''])
        return lines

    # 异常汇总表
    sub_title = next_subsection('异常汇总表') if next_subsection else '### 3.1 异常汇总表'
    lines.append(sub_title)
    lines.append('')
    lines.append('| 异常类型 | 规则ID | 严重等级 | 涉及产品数 | '
                 '涉及记录数 | 异常说明 |')
    lines.append('|---------|--------|---------|-----------|'
                 '-----------|---------|')
    for r in anomaly_results:
        severity_cn = {'critical': '严重', 'medium': '中等',
                       'minor': '轻微'}.get(r.severity, r.severity)
        lines.append(f'| {r.rule_name} | {r.rule_id} | {severity_cn} | '
                     f'{r.affected_product_count} | {r.anomaly_count} | '
                     f'{r.summary.get("anomaly_count", r.anomaly_count)} 条异常 |')
    lines.append('')

    # 豁免名单应用情况（豁免名单管理机制 v1.0）
    # 无论检查结果是否通过，只要应用了豁免名单，均在此明确提示（需求 3/4）
    exempted_rules = [
        r for r in check_report.anomaly_results
        if (r.summary or {}).get('exempted_applied')
    ]
    if exempted_rules:
        sub_title = next_subsection('豁免名单应用情况') if next_subsection else '### 3.2 豁免名单应用情况'
        lines.append(sub_title)
        lines.append('')
        lines.append('> 以下规则在检查时应用了豁免名单，异常数据已按豁免名单剔除后重新判定。')
        lines.append('')
        lines.append('| 规则ID | 规则名称 | 豁免产品数 | 被豁免异常记录数 | 剩余异常数 | 判定结果 |')
        lines.append('|--------|---------|-----------|-----------------|-----------|---------|')
        for r in exempted_rules:
            summary = r.summary or {}
            x = summary.get('exempted_count', 0)
            recs = summary.get('exempted_records', 0)
            rem = summary.get('remaining_count', r.anomaly_count)
            status = '✅ 通过（豁免后）' if r.passed else '❌ 未通过'
            lines.append(f'| {r.rule_id} | {r.rule_name} | {x} | {recs} | {rem} | {status} |')
        lines.append('')
        # 需求 3：明确提示"排除了X个豁免名单中的产品后得到此结果"
        for r in exempted_rules:
            note = build_exemption_note(r)
            if note:
                lines.append(f'> **{r.rule_id} {r.rule_name}**：{note}')
                lines.append('')

    # 各类异常详细清单
    sub_title = next_subsection('各类异常详细清单') if next_subsection else '### 3.3 各类异常详细清单'
    lines.append(sub_title)
    lines.append('')
    if not anomaly_results:
        lines.append('✅ 排除豁免名单中的产品后，无剩余异常数据。')
        lines.append('')
    for r in anomaly_results:
        lines.append(f'**{r.rule_id} {r.rule_name}**：')
        lines.append('')
        lines.append('| 序号 | 子产品ID | 登记编码 | 发行机构销售代码 | '
                     '异常字段 | 原始值 | 预期值 | 异常原因 | 严重等级 |')
        lines.append('|------|---------|---------|----------------|'
                     '---------|--------|--------|---------|---------|')
        for i, a in enumerate(r.anomalies[:10], 1):
            severity_cn = {'critical': '严重', 'medium': '中等',
                           'minor': '轻微'}.get(a.severity, a.severity)
            lines.append(f'| {i} | {a.sub_product_id} | '
                         f'{a.register_code} | {a.sales_code} | {a.anomaly_field} | '
                         f'{a.original_value} | {a.expected_value} | '
                         f'{a.anomaly_reason} | {severity_cn} |')
        # 改进 #4：异常产品展示限 10 条，完整清单在附表
        if len(r.anomalies) > 10:
            lines.append(f'| ... | 共 {len(r.anomalies)} 条，'
                         f'此处展示前 10 条，详见附表 | | | | | | | |')
        lines.append('')

    # 异常分布统计
    sub_title = next_subsection('异常分布统计') if next_subsection else '### 3.3 异常分布统计'
    # 异常分布统计表头与字典初始化须覆盖所有合法 severity（包括 'low'）
    # 否则当 AnomalyRecord.severity='low'（如 shelf_and_distributor_rules 中的低优先级规则）
    # 命中时，category_stats[cat]['low'] 未初始化，导致 KeyError: 'low'，整个报告生成失败
    ALL_SEVERITIES = ('critical', 'medium', 'minor', 'low')
    lines.append(sub_title)
    lines.append('')
    lines.append('| 异常类别 | critical | medium | minor | low | 合计 |')
    lines.append('|---------|---------|--------|-------|-----|------|')
    category_stats: Dict[str, Dict] = {}
    for r in anomaly_results:
        cat = r.category
        if cat not in category_stats:
            category_stats[cat] = {s: 0 for s in ALL_SEVERITIES}  # 完整初始化所有 severity
        # 防御：未识别的 severity 不参与统计，避免再次出现 KeyError
        if r.severity in ALL_SEVERITIES:
            category_stats[cat][r.severity] += r.anomaly_count
        else:
            # 未知 severity：归入 'minor' 兜底，或记录到日志
            category_stats[cat]['minor'] += r.anomaly_count
    for cat, counts in category_stats.items():
        total = sum(counts.values())
        lines.append(f'| {cat} | {counts["critical"]} | {counts["medium"]} | '
                     f'{counts["minor"]} | {counts["low"]} | {total} |')
    if not category_stats:
        lines.append('| - | 0 | 0 | 0 | 0 | 0 |')
    lines.append('')

    lines.extend(['---', ''])
    return lines


def _build_underlying_data_correction_section(
    check_report: CheckReport,
    next_section=None,
    next_subsection=None,
) -> List[str]:
    """构建"需调整的底层数据"独立章节（规范40）

    用途：
      突出显示需要人工调整底层数据库的产品（与检查异常区分）。
      导出数据已按规则自动修正，但底层数据库仍需人工调整以保持一致。
    """
    title = next_section('需调整的底层数据') if next_section else '## 五、需调整的底层数据'
    lines = [title, '']
    lines.append('> **本章节专门列出需要人工调整底层数据库的产品清单**。')
    lines.append('> 导出数据已按规则自动修正（详见 §三 异常数据检查），但底层数据库（MySQL/ES）')
    lines.append('> 仍需按以下清单调整，以确保数据源与导出结果一致。')
    lines.append('')

    corrections = getattr(check_report, 'corrections', []) or []
    if not corrections:
        # v2.3.1 修复：无修正项时仍保留 5.1/5.2 模板分节结构（Deepseek 任务44 问题二偏差2）
        # v2.6.2 修复：子章节编号跟随一级标题（next_subsection 动态编号，避免"六"章节下出现 5.x）
        sub1 = next_subsection('修正清单总览') if next_subsection else '### 5.1 修正清单总览'
        lines.append(sub1)
        lines.append('')
        lines.append('| 规则ID | 规则名称 | 涉及产品数 | 修正字段 | 建议修正值 |')
        lines.append('|--------|---------|-----------|---------|-----------|')
        lines.append('| - | - | - | - | - |')
        lines.append('')
        sub2 = next_subsection('需调整的产品详细清单（前 10 条）') if next_subsection else '### 5.2 需调整的产品详细清单（前 10 条）'
        lines.append(sub2)
        lines.append('')
        lines.append('✅ **无底层数据需要调整**。所有数据均符合 R025/R026 等业务约束。')
        lines.append('')
        lines.extend(['---', ''])
        return lines

    # 按规则分组
    by_rule: Dict[str, List[Dict]] = {}
    for c in corrections:
        by_rule.setdefault(c.get('rule_id', 'R???'), []).append(c)

    # 修正清单概览
    sub1 = next_subsection('修正清单总览') if next_subsection else '### 5.1 修正清单总览'
    lines.append(sub1)
    lines.append('')
    lines.append('| 规则ID | 规则名称 | 涉及产品数 | 修正字段 | 建议修正值 |')
    lines.append('|--------|---------|-----------|---------|-----------|')
    # 从 RULE_REGISTRY 动态获取规则名称，避免硬编码
    from scripts.check_rules import RULE_REGISTRY
    rule_names = {}
    field_corrections = {}
    for rid in ('R025', 'R026', 'R075'):
        meta = RULE_REGISTRY.get(rid, {})
        rule_names[rid] = meta.get('name', rid)
    # 修正字段映射（RULE_REGISTRY 不含修正字段信息，需单独维护）
    field_corrections = {
        'R025': {'field': '实际募集情况披露说明', 'value': '未找到成立公告'},
        'R026': {'field': '募集方式', 'value': '按登记编码调整（含A->私募；不含A->公募）'},
        'R075': {'field': '费率日期', 'value': '建议核查（费率日期晚于产品到期日期）'},
    }
    for rule_id in sorted(by_rule.keys()):
        items = by_rule[rule_id]
        meta = field_corrections.get(rule_id, {'field': '-', 'value': '-'})
        lines.append(f'| {rule_id} | {rule_names.get(rule_id, "-")} '
                     f'| {len(items)} | {meta["field"]} | {meta["value"]} |')
    lines.append('')

    # 各规则详细清单
    # 详细清单仅展示前 10 条（避免 Markdown 文档过大），完整清单见附表/Excel 修正清单
    sub2 = next_subsection('需调整的产品详细清单（前 10 条）') if next_subsection else '### 5.2 需调整的产品详细清单（前 10 条）'
    lines.append(sub2)
    lines.append('')
    lines.append('> **为避免 Markdown 文档过大，每个规则仅展示前 10 条记录。完整清单见下方"修正清单文件"（或附表 Excel）。**')
    lines.append('')
    PREVIEW_LIMIT = 10  # 每规则最多展示条数
    for rule_id in sorted(by_rule.keys()):
        items = by_rule[rule_id]
        total_count = len(items)
        display_items = items[:PREVIEW_LIMIT]
        lines.append(f'#### {rule_id} {rule_names.get(rule_id, "")}（共 {total_count} 个产品）')
        lines.append('')
        # 异常情况列表统一标准字段（序号、子产品ID、登记编码、发行机构销售代码、
        # 异常字段、原始值、预期值、异常原因、严重等级）
        lines.append('| 序号 | 子产品ID | 登记编码 | 发行机构销售代码 | '
                     '异常字段 | 原始值 | 预期值 | 异常原因 | 严重等级 |')
        lines.append('|------|---------|---------|----------------|'
                     '---------|--------|--------|---------|---------|')
        for i, c in enumerate(display_items, 1):
            severity_cn = {'critical': '严重', 'medium': '中等',
                           'minor': '轻微'}.get(str(c.get('severity', '')).lower(), c.get('severity', ''))
            lines.append(
                f'| {i} | {c.get("sub_product_id", "")} '
                f'| {c.get("register_code", "")} | {c.get("sales_code", "")} '
                f'| {c.get("field_name", c.get("error_field", ""))} | {c.get("original_value", "")} '
                f'| {c.get("corrected_value", "")} | {c.get("correction_reason", "")} '
                f'| {severity_cn} |'
            )
        # 超过 10 条时显示省略行
        if total_count > PREVIEW_LIMIT:
            lines.append(f'| ... | 共 {total_count} 条，此处展示前 {PREVIEW_LIMIT} 条，'
                        f'完整清单见下方"修正清单文件"（或附表 Excel） | | | | | | | |')
        lines.append('')

    # 修正清单Excel文件提示
    if check_report.correction_list_path:
        sub3 = next_subsection('修正清单文件') if next_subsection else '### 5.3 修正清单文件'
        lines.append(sub3)
        lines.append('')
        lines.append(f'完整修正清单已保存到 Excel 文件，便于批量调整底层数据库：')
        lines.append('')
        lines.append(f'  📄 `{check_report.correction_list_path}`')
        lines.append('')

    lines.extend(['---', ''])
    return lines


def _build_conclusion_section(check_report: CheckReport, next_section=None, next_subsection=None) -> List[str]:
    """构建检查结论与建议章节"""
    title = next_section('检查结论与建议') if next_section else '## 五、检查结论与建议'
    lines = [title, '']

    conclusion = check_report.conclusion
    conclusion_emoji = {'合格': '✅', '不合格': '❌',
                        '有条件合格': '⚠️'}.get(conclusion, '')

    sub_title = next_subsection(f'总体结论：{conclusion_emoji} {conclusion}') if next_subsection else f'### 5.1 总体结论：{conclusion_emoji} {conclusion}'
    lines.append(sub_title)
    lines.append('')
    lines.append('| 结论 | 判定条件 |')
    lines.append('|------|---------|')
    lines.append('| **合格** | 无"严重"级异常，"中等"级异常已确认可接受 |')
    lines.append('| **不合格** | 存在未处理的"严重"级异常 |')
    lines.append('| **有条件合格** | 存在"中等"级异常待确认 |')
    lines.append('')

    # 严重/中等/轻微/低异常清单：统一融合 合规 + 异常 两类结果，避免合规失败漏判
    _severity_results = ([r for r in check_report.compliance_results if not r.passed]
                         + [r for r in check_report.anomaly_results if not r.passed])

    # 严重异常清单
    critical_results = [r for r in _severity_results if r.severity == 'critical']
    sub_title = next_subsection('严重异常清单（必须修正项）') if next_subsection else '### 5.2 严重异常清单（必须修正项）'
    lines.append(sub_title)
    lines.append('')
    if critical_results:
        for r in critical_results:
            lines.append(f'- **{r.rule_id} {r.rule_name}**：{r.anomaly_count} 条异常')
        lines.append('')
    else:
        lines.extend(['✅ 无严重异常。', ''])

    # 中等异常清单
    medium_results = [r for r in _severity_results if r.severity == 'medium']
    sub_title = next_subsection('中等异常清单（需确认项）') if next_subsection else '### 5.3 中等异常清单（需确认项）'
    lines.append(sub_title)
    lines.append('')
    if medium_results:
        for r in medium_results:
            lines.append(f'- **{r.rule_id} {r.rule_name}**：{r.anomaly_count} 条异常')
        lines.append('')
    else:
        lines.extend(['✅ 无中等异常。', ''])

    # 轻微异常清单（提示项，非阻断）
    minor_results = [r for r in _severity_results if r.severity == 'minor']
    sub_title = next_subsection('轻微异常清单（提示项）') if next_subsection else '### 5.4 轻微异常清单（提示项）'
    lines.append(sub_title)
    lines.append('')
    if minor_results:
        for r in minor_results:
            lines.append(f'- **{r.rule_id} {r.rule_name}**：{r.anomaly_count} 条异常')
        lines.append('')
    else:
        lines.extend(['✅ 无轻微异常。', ''])

    # 低优先级异常清单（信息项）
    low_results = [r for r in _severity_results if r.severity == 'low']
    sub_title = next_subsection('低优先级异常清单（信息项）') if next_subsection else '### 5.5 低优先级异常清单（信息项）'
    lines.append(sub_title)
    lines.append('')
    if low_results:
        for r in low_results:
            lines.append(f'- **{r.rule_id} {r.rule_name}**：{r.anomaly_count} 条异常')
        lines.append('')
    else:
        lines.extend(['✅ 无低优先级异常。', ''])

    # 修正建议
    sub_title = next_subsection('修正建议') if next_subsection else '### 5.6 修正建议'
    lines.append(sub_title)
    lines.append('')
    lines.append('| 异常类型 | 反馈目标 | 修正建议 |')
    lines.append('|---------|---------|---------|')
    suggestions = _generate_suggestions(check_report)
    for s in suggestions:
        lines.append(f'| {s[0]} | {s[1]} | {s[2]} |')
    lines.append('')

    lines.extend(['---', ''])
    return lines


def _generate_suggestions(check_report: CheckReport) -> List[tuple]:
    """根据异常类型生成修正建议"""
    suggestions = []
    seen_rules = set()
    for r in (list(check_report.compliance_results)
              + list(check_report.anomaly_results)):
        if r.passed or r.rule_id in seen_rules:
            continue
        seen_rules.add(r.rule_id)
        if r.rule_id == 'R001':
            suggestions.append((
                '最短持有期限异常', '第二部分 -> 数据提取逻辑',
                '检查 min_holding_period 字段处理逻辑（规范22整数化）'))
        elif r.rule_id == 'R005':
            suggestions.append((
                '字典字段未中文化', '第二部分 -> scripts/field_maps.py',
                '补充字典翻译逻辑（规范6 dict_label）'))
        elif r.rule_id in ('R006', 'R007'):
            suggestions.append((
                '默认字段缺失/主键为空', '第二部分 -> 导出查询逻辑',
                '检查默认字段查询与主键非空处理'))
        elif r.rule_id == 'R008':
            suggestions.append((
                '字段名未中文化', '第二部分 -> scripts/field_maps.py',
                '补充缺失的中英文映射常量'))
        elif r.rule_id == 'R009':
            suggestions.append((
                '费率字段未过滤', '第二部分 -> scripts/query_engine.py',
                '检查 filter_allowed_fields() 过滤逻辑'))
        elif r.rule_id == 'R010':
            suggestions.append((
                'ES单位未归一化', '第二部分 -> scripts/query_engine.py',
                '检查 normalize_es_to_mysql_unit() 归一化逻辑'))
        elif r.rule_id.startswith('R013') or r.rule_id.startswith('R014'):
            suggestions.append((
                '产品范围不合规', '第二部分 -> 导出查询条件',
                '检查发行机构/投资性质过滤条件'))
        else:
            suggestions.append((
                r.rule_name, '第二部分', '人工排查异常原因'))
    return suggestions


# ============================================================
# 数据完整性提醒模块（GLM 智能体数据完整性保障 v1.0）
# ============================================================

def _build_integrity_reminder_section(
    check_report: CheckReport,
    next_section=None,
    next_subsection=None,
) -> List[str]:
    """构建数据完整性提醒章节（GLM 智能体保障）

    v1.0 新增：在检查报告中明确提示可能存在的数据缺失风险及检查方法。
    数据来源：check_report.summary['integrity_check']（由 run_integrity_checks 注入）

    （2026-08-08，任务48 复盘）：移除"数据缺失风险提示（通用提醒）"子章节。
    原 _build_integrity_generic_reminders() 无条件展示其他历史任务（GLM 任务38 /
    Minimax 任务39）的排查内容表，与当前任务无关且易误导；数据提取规范 §F.2 仅要求
    校验通过提示"全部通过"、校验失败列出具体失败项，未要求展示历史案例表。

    章节结构：
      1. 完整性校验概览（通过/问题数）
      2. 各校验项结果
      3. 完整性问题清单（按严重等级排序）
    """
    summary = check_report.summary or {}
    integrity_data = summary.get('integrity_check')

    # 若未注入完整性校验结果，仅提示校验未执行（v2.7.0：不再展示历史任务排查内容）
    if not integrity_data:
        if next_section:
            title = next_section('数据完整性提醒')
        else:
            title = '## 数据完整性提醒'
        lines = [
            title,
            '',
            '未注入完整性校验结果（run_integrity_checks 未执行），本节不展示完整性提醒。',
            '',
        ]
        return lines

    total_checks = integrity_data.get('total_checks', 0)
    passed_checks = integrity_data.get('passed_checks', 0)
    total_issues = integrity_data.get('total_issues', 0)
    critical_issues = integrity_data.get('critical_issues', 0)
    passed = integrity_data.get('passed', True)
    issues = integrity_data.get('issues', [])
    check_details = integrity_data.get('check_details', [])

    if next_section:
        title = next_section('数据完整性提醒')
    else:
        title = '## 数据完整性提醒'
    lines = [title, '']

    # 概览 emoji
    overview_emoji = '✅' if passed else ('❌' if critical_issues > 0 else '⚠️')
    if next_subsection:
        sub_title = next_subsection(f'完整性校验概览：{overview_emoji} {passed_checks}/{total_checks} 项通过')
    else:
        sub_title = f'### 完整性校验概览：{overview_emoji} {passed_checks}/{total_checks} 项通过'
    lines.append(sub_title)
    lines.append('')

    if total_issues == 0:
        lines.extend([
            '所有完整性校验项均通过，未发现数据缺失风险。',
            '',
        ])
    else:
        lines.append(f'- **校验项**：{total_checks} 项（通过 {passed_checks} 项）')
        lines.append(f'- **发现问题**：{total_issues} 项（critical {critical_issues} 项）')
        lines.append('')

        # 各校验项明细
        if check_details:
            if next_subsection:
                sub_title = next_subsection('各校验项结果')
            else:
                sub_title = '### 各校验项结果'
            lines.append(sub_title)
            lines.append('')
            lines.append('| 校验项 | 结果 | 问题数 | 概要 |')
            lines.append('|--------|------|--------|------|')
            for d in check_details:
                status = '✅ 通过' if d.get('passed') else '❌ 未通过'
                lines.append(
                    f'| {d.get("check_name", "-")} | {status} | '
                    f'{d.get("issue_count", 0)} | {d.get("summary", "-")} |'
                )
            lines.append('')

        # 问题清单（按严重等级排序）
        if issues:
            if next_subsection:
                sub_title = next_subsection('完整性问题清单')
            else:
                sub_title = '### 完整性问题清单'
            lines.append(sub_title)
            lines.append('')
            # 按严重等级排序
            severity_order = {'critical': 0, 'medium': 1, 'minor': 2}
            sorted_issues = sorted(
                issues,
                key=lambda x: severity_order.get(x.get('严重等级', ''), 3),
            )
            lines.append('| 代码 | 等级 | 类别 | 涉及字段 | 问题描述 | 受影响记录 |')
            lines.append('|------|------|------|----------|----------|-----------|')
            for issue in sorted_issues:
                severity = issue.get('严重等级', '-')
                severity_icon = {'critical': '🔴', 'medium': '🟡', 'minor': '⚪'}.get(severity, '')
                lines.append(
                    f'| {issue.get("问题代码", "-")} | {severity_icon} {severity} | '
                    f'{issue.get("类别", "-")} | {issue.get("涉及字段", "-")} | '
                    f'{issue.get("问题描述", "-")} | {issue.get("受影响记录数", 0)} |'
                )
            lines.append('')

    # （2026-08-08，任务48 复盘）：移除"数据缺失风险提示（通用提醒）"子章节
    # （历史任务排查内容，见 _build_integrity_reminder_section 文档说明），章节直接收尾。
    lines.extend(['---', ''])
    return lines


def _build_appendix_section(check_report: CheckReport) -> List[str]:
    """构建附录：检查规则清单

    附录展示规则注册表 RULE_REGISTRY 中的"全部规则"，按状态分类：
      - ✅ 通过：规则执行了，无异常
      - ❌ 未通过：规则执行了，有异常
      - ⚪ 不适用：规则注册表中有，但本次未执行（字段不匹配/任务类型不适用），"说明"列给出原因
    """
    from scripts.check_rules import RULE_REGISTRY, list_rules

    lines = ['## 附录：检查规则清单', '']
    lines.append('| 规则ID | 规则名称 | 严重等级 | 类别 | 状态 | 异常数 | 说明 |')
    lines.append('|--------|---------|---------|------|------|--------|------|')

    # 从已执行的 check_report 中建立 rule_id -> CheckResult 的映射
    # v1.3：并入 extra_reports（两段式报告第二段，如逐日序列 R096/R097），
    #   否则正文有 R096/R097 结果而附录显示"不适用"，形成自相矛盾。
    all_results = (check_report.compliance_results +
                   check_report.anomaly_results)
    for _extra in getattr(check_report, 'extra_reports', None) or []:
        all_results = all_results + list(_extra.compliance_results) + list(_extra.anomaly_results)
    result_map = {}
    for r in all_results:
        if r.rule_id not in result_map:  # 去重
            result_map[r.rule_id] = r

    # 从规则注册表拿全部规则（含本次未执行的）
    all_rules = list_rules()

    # 统计各状态
    stats = {'passed': 0, 'failed': 0, 'not_applicable': 0}

    for rule_meta in all_rules:
        rule_id = rule_meta['rule_id']
        rule_name = rule_meta['name']
        severity = rule_meta['severity']
        category = rule_meta['category']
        severity_cn = {'critical': '严重', 'medium': '中等',
                       'minor': '轻微'}.get(severity, severity)
        note = '—'
        if rule_id in result_map:
            r = result_map[rule_id]
            # 识别 is_skipped=True 标记的"不适用"规则
            if getattr(r, 'is_skipped', False):
                status = '⚪ 不适用'
                stats['not_applicable'] += 1
                anomaly_count = 0
                # v2.5.0：展示"不适用"原因（如 R072 未导出投资周期类指标）
                note = (r.summary or {}).get('message', '') or '字段不匹配/任务类型不适用'
            elif r.passed:
                status = '✅ 通过'
                stats['passed'] += 1
                anomaly_count = r.anomaly_count
                # 豁免名单管理机制 v1.0：豁免后通过的规则标注豁免数量（需求 4）
                if (r.summary or {}).get('exempted_applied'):
                    x = (r.summary or {}).get('exempted_count', 0)
                    status = f'✅ 通过（豁免{x}个产品后）'
                    note = build_exemption_note(r) or f'豁免名单应用，排除了{x}个豁免产品'
            else:
                status = '❌ 未通过'
                stats['failed'] += 1
                anomaly_count = r.anomaly_count
                # 豁免名单管理机制 v1.0：应用豁免后仍异常的规则标注豁免数量（需求 4）
                if (r.summary or {}).get('exempted_applied'):
                    x = (r.summary or {}).get('exempted_count', 0)
                    status = f'❌ 未通过（已豁免{x}个产品）'
                    note = build_exemption_note(r) or f'豁免名单应用，排除了{x}个豁免产品'
        else:
            # 规则注册表中有，但本次未执行 → 不适用
            status = '⚪ 不适用'
            stats['not_applicable'] += 1
            anomaly_count = 0
            note = '规则注册表中有，但本次未执行'
        lines.append(f'| {rule_id} | {rule_name} | {severity_cn} | '
                     f'{category} | {status} | {anomaly_count} | {note} |')

    lines.append('')
    # 附录底部汇总
    total = len(all_rules)
    lines.append(f'**附录汇总**：共 {total} 条规则，其中 ✅ 通过 {stats["passed"]} 条，'
                 f'❌ 未通过 {stats["failed"]} 条，⚪ 不适用 {stats["not_applicable"]} 条。')
    lines.append('')
    return lines
