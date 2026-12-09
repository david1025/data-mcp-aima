#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
check_report_runtime - 共享检查报告运行时（统一走标准数据检查流程）

版本: v1.1
创建日期: 2026-08-01
最后更新: 2026-09-22

职责：
1. 选择需要检查的业务 sheet（默认排除「导出概览 / 检查报告 / 声明页」等非数据 sheet）。
2. 单业务 sheet：直接走标准统一检查流程（与 query_engine.export_unified_excel 同口径），
   产出 `{export_name}_检查_{timestamp}.md`（全量标准报告）
   + `{export_name}_检查附表_{timestamp}.xlsx`；不再另写"最小合并骨架"，
   避免覆盖/稀释标准报告。
3. 多业务 sheet：逐 sheet 产出标准报告（放 `分sheet页检查报告/` 子目录）
   + 顶层汇总骨架。
4. 保证检查上下文携带 overview_config（缺省时由 product_scope 派生），
   避免检查报告「导出概览」块退化为按数据列推导出错误的统计日期/机构范围。

变更历史：
  - v1.1 (2026-09-22)：统一标准检查流程（单 sheet 走标准报告与标准命名）；
    默认排除「声明页」；新增 overview_config 透传/派生；
    多 sheet 分项报告子目录名对齐文档 `分sheet页检查报告`。
  - v1.0 (2026-08-01)：初版（C-005B 多 Sheet 检查报告流程层）。
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Iterable, Mapping, Sequence

__version__ = '1.1'


try:
    from .kb_path import setup_path
    from .data_check_analyzer import run_data_check
except ImportError:
    from kb_path import setup_path

    setup_path()
    from data_check_analyzer import run_data_check
else:
    setup_path()


DEFAULT_EXCLUDED_SHEETS = frozenset({"导出概览", "检查报告", "声明页", "声明 "})


def _select_customer_sheets(
    all_sheets: Mapping[str, object],
    excluded_sheet_names: Iterable[str] | None = None,
) -> list[str]:
    """返回参与检查的业务 sheet，保持原有顺序。"""
    excluded = set(DEFAULT_EXCLUDED_SHEETS)
    excluded.update(excluded_sheet_names or [])
    return [name for name in all_sheets.keys() if name not in excluded]


def _resolve_check_output_dir(
    export_dir: str,
    sheet_names: Sequence[str],
) -> str:
    """多 sheet 输出到子目录，单 sheet 直接复用导出目录。"""
    if len(sheet_names) <= 1:
        return export_dir

    detail_dir = os.path.join(export_dir, "分sheet页检查报告")
    os.makedirs(detail_dir, exist_ok=True)
    return detail_dir


def _log_info(logger, message: str) -> None:
    if logger:
        logger.info(message)


def _log_warn(logger, message: str) -> None:
    if not logger:
        return
    warn = getattr(logger, "warn", None) or getattr(logger, "warning", None)
    if warn:
        warn(message)


def _run_sheet_checks(
    *,
    xlsx_path: str,
    export_name: str,
    sheet_names: Sequence[str],
    output_dir: str,
    requirement_spec=None,
    timestamp=None,
    logger=None,
    run_check=run_data_check,
):
    """逐 sheet 执行检查，失败 sheet 仅记录日志，不中断整体流程。"""
    check_reports = []
    for sheet_name in sheet_names:
        try:
            report = run_check(
                data_file_path=xlsx_path,
                sheet_name=sheet_name,
                mode="auto",
                project_name=None,
                output_dir=output_dir,
                report_filename_base=f"{export_name}_{sheet_name}",
                appendix_filename_base=f"{export_name}_{sheet_name}",
                requirement_spec=requirement_spec,
                timestamp=timestamp,
            )
            check_reports.append((sheet_name, report))
            _log_info(
                logger,
                f"  {sheet_name} 检查完成: "
                f"通过={_get_metric(report, 'rules_passed')} 条, "
                f"失败={_get_metric(report, 'rules_failed')} 条, "
                f"结论={getattr(report, 'conclusion', '-')}",
            )
        except Exception as exc:
            _log_warn(logger, f"  {sheet_name} 检查失败: {exc}")
    return check_reports


def _get_metric(report, key: str, default: int = 0) -> int:
    summary = getattr(report, "summary", {}) or {}
    return summary.get(key, default)


def _write_merged_report(
    *,
    merged_report_path: str,
    export_name: str,
    basic_info_rows: Sequence[tuple[str, str]],
    check_reports,
    generated_at: str,
) -> None:
    """写出最小可用的合并 Markdown。"""
    os.makedirs(os.path.dirname(merged_report_path) or ".", exist_ok=True)

    with open(merged_report_path, "w", encoding="utf-8") as file_obj:
        file_obj.write(f"# {export_name} 数据检查报告\n\n")
        file_obj.write("## 基本信息\n\n")
        file_obj.write("| 项目 | 内容 |\n")
        file_obj.write("|------|------|\n")
        for label, value in basic_info_rows:
            file_obj.write(f"| {label} | {value} |\n")
        file_obj.write(f"| 生成时间 | {generated_at} |\n\n")

        file_obj.write("## 检查结果汇总\n\n")
        file_obj.write("| Sheet名称 | 通过规则数 | 失败规则数 | 检查结论 |\n")
        file_obj.write("|-----------|-----------|-----------|----------|\n")

        total_passed = 0
        total_failed = 0
        for sheet_name, report in check_reports:
            passed = _get_metric(report, "rules_passed")
            failed = _get_metric(report, "rules_failed")
            total_passed += passed
            total_failed += failed
            file_obj.write(
                f"| {sheet_name} | {passed} | {failed} | {getattr(report, 'conclusion', '-')} |\n"
            )

        file_obj.write(f"| **合计** | **{total_passed}** | **{total_failed}** | - |\n\n")
        file_obj.write("## 各Sheet详细检查结果\n\n")

        if not check_reports:
            file_obj.write("- 未生成可用的 sheet 检查结果。\n\n")
        else:
            for sheet_name, report in check_reports:
                file_obj.write(f"### {sheet_name}\n\n")
                file_obj.write(f"- 通过: {_get_metric(report, 'rules_passed')} 条\n")
                file_obj.write(f"- 失败: {_get_metric(report, 'rules_failed')} 条\n")
                file_obj.write(f"- 结论: {getattr(report, 'conclusion', '-')}\n")

                anomaly_results = getattr(report, "anomaly_results", []) or []
                failed_anomalies = [item for item in anomaly_results if not getattr(item, "passed", True)]
                if failed_anomalies:
                    file_obj.write("\n#### 失败规则详情\n\n")
                    for rule_result in failed_anomalies:
                        file_obj.write(
                            f"- {getattr(rule_result, 'rule_id', '-')} "
                            f"{getattr(rule_result, 'rule_name', '-')}\n"
                        )
                file_obj.write("\n")

        file_obj.write("---\n")
        file_obj.write("> 本报告由系统自动生成，请勿手动修改。\n")


def _build_overview_config_from_scope(product_scope) -> dict:
    """从 product_scope 派生 overview_config（仅取有值项，不臆造缺省值）。"""
    if not isinstance(product_scope, Mapping):
        return {}
    config = {}
    for key in ('target_date', 'survival_type', 'survival_date_range',
                'date_method', 'org_scope', 'issuer_types', 'lookback_start_date'):
        value = product_scope.get(key)
        if value not in (None, '', [], {}):
            config[key] = value
    dimension = product_scope.get('product_dimension') or product_scope.get('dimension')
    if dimension:
        config['product_dimension'] = dimension
    if 'survival_date_range' in config and 'target_date' not in config:
        date_range = config['survival_date_range']
        if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
            config['target_date'] = f'{date_range[0]} ~ {date_range[1]}'
    return config


def _merge_overview_config(*sources) -> dict:
    """按顺序合并多个 overview_config 来源（后者覆盖前者，忽略空值）。"""
    merged = {}
    for source in sources:
        if isinstance(source, Mapping):
            for key, value in source.items():
                if value not in (None, ''):
                    merged[key] = value
    return merged


def _ensure_overview_spec(requirement_spec, overview_config=None) -> dict:
    """保证检查上下文携带 overview_config。

    优先级：显式 overview_config 参数 > spec['overview_config'] > 由 spec['product_scope'] 派生。
    避免检查报告「导出概览」块因缺 overview_config 而退化为按数据列推导出错误的统计日期/机构范围。
    """
    spec = dict(requirement_spec) if isinstance(requirement_spec, Mapping) else {}
    merged = _merge_overview_config(
        _build_overview_config_from_scope(spec.get('product_scope')),
        spec.get('overview_config'),
        overview_config,
    )
    if merged:
        spec['overview_config'] = merged
    return spec


def _run_single_sheet_check(
    *,
    xlsx_path: str,
    export_name: str,
    sheet_name: str,
    output_dir: str,
    requirement_spec=None,
    timestamp=None,
    logger=None,
    run_check=run_data_check,
):
    """单业务 sheet：走标准统一检查流程（文件名口径与 export_unified_excel 一致）。"""
    try:
        report = run_check(
            data_file_path=xlsx_path,
            sheet_name=sheet_name,
            mode="auto",
            project_name=None,
            output_dir=output_dir,
            report_filename_base=export_name,
            appendix_filename_base=export_name,
            requirement_spec=requirement_spec,
            timestamp=timestamp,
        )
        _log_info(
            logger,
            f"  {sheet_name} 检查完成: "
            f"通过={_get_metric(report, 'rules_passed')} 条, "
            f"失败={_get_metric(report, 'rules_failed')} 条, "
            f"结论={getattr(report, 'conclusion', '-')}",
        )
        return report
    except Exception as exc:
        _log_warn(logger, f"  {sheet_name} 检查失败: {exc}")
        return None


def generate_shelf_check_report_bundle(
    *,
    xlsx_path: str,
    export_dir: str,
    export_name: str,
    timestamp: str,
    all_sheets: Mapping[str, object],
    basic_info_rows: Sequence[tuple[str, str]],
    excluded_sheet_names: Iterable[str] | None = None,
    requirement_spec=None,
    overview_config=None,
    logger=None,
    run_check=run_data_check,
):
    """生成货架类导出的统一检查报告包（统一走标准数据检查流程）。

    - 单业务 sheet：产出标准全量报告 `{export_name}_检查_{timestamp}.md`
      + 标准附表 `{export_name}_检查附表_{timestamp}.xlsx`（与 export_unified_excel 同口径），
      `merged_report_path` 即该标准报告路径；
    - 多业务 sheet：逐 sheet 产出标准报告（放 `分sheet页检查报告/` 子目录）
      + 顶层汇总骨架 `{export_name}_检查_{timestamp}.md`。
    """
    sheet_names = _select_customer_sheets(all_sheets, excluded_sheet_names)
    spec = _ensure_overview_spec(requirement_spec, overview_config)

    if len(sheet_names) == 1:
        sheet_name = sheet_names[0]
        report = _run_single_sheet_check(
            xlsx_path=xlsx_path,
            export_name=export_name,
            sheet_name=sheet_name,
            output_dir=export_dir,
            requirement_spec=spec,
            timestamp=timestamp,
            logger=logger,
            run_check=run_check,
        )
        merged_report_path = getattr(report, 'report_path', None) or os.path.join(
            export_dir, f'{export_name}_检查_{timestamp}.md'
        )
        return {
            'sheet_names': sheet_names,
            'detail_output_dir': export_dir,
            'merged_report_path': merged_report_path,
            'check_reports': [(sheet_name, report)] if report is not None else [],
        }

    detail_output_dir = _resolve_check_output_dir(export_dir, sheet_names)
    merged_report_path = os.path.join(export_dir, f'{export_name}_检查_{timestamp}.md')

    check_reports = _run_sheet_checks(
        xlsx_path=xlsx_path,
        export_name=export_name,
        sheet_names=sheet_names,
        output_dir=detail_output_dir,
        requirement_spec=spec,
        timestamp=timestamp,
        logger=logger,
        run_check=run_check,
    )

    _write_merged_report(
        merged_report_path=merged_report_path,
        export_name=export_name,
        basic_info_rows=basic_info_rows,
        check_reports=check_reports,
        generated_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    )

    return {
        'sheet_names': sheet_names,
        'detail_output_dir': detail_output_dir,
        'merged_report_path': merged_report_path,
        'check_reports': check_reports,
    }
