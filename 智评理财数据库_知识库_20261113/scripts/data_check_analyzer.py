#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
data_check_analyzer - 数据检查分析主引擎

版本: v1.2
创建日期: 2026-07-18
最后更新: 2026-09-26

功能：
  1. 编排输入解析 -> 规则执行 -> 结果汇总 -> 报告生成
  2. 支持双重应用场景：
     - 自动执行模式（导出后衔接）
     - 独立检查模式（CLI手动触发）
  3. 提供 CLI 入口与 Python API

依据：第四部分_已有数据验证与数据检查分析 v2.0 §9.3、§9.7

变更历史：
  - v1.1 (2026-09-22)：overview_config 自动推导的统计日期列白名单补齐各业务主题
    统计日期列（新增 净值统计日期 / 规模统计日期 / 货架统计日期 / 费率日期），
    使检查报告「导出概览」块在缺 overview_config 时也能取到正确的统计日期。
  - v1.0 (2026-07-18)：初版。
"""

import importlib.util
import sys
import os
import json
import argparse
from datetime import datetime
from typing import Union, List, Dict, Optional

# 统一路径模板（知识库_文档版本管理规范 v1.1 §6.4）
_SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts')
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401  统一 sys.path 模板
import path_manager

import pandas as pd

from export_sheet_constants import find_main_data_sheet

from scripts.check_rules import load_all_rules, filter_rules, RULE_REGISTRY
from scripts.check_rules.base_rule import (
    CheckContext, CheckReport, CheckResult,
)
from check_report_generator import generate_markdown_report
from check_appendix_generator import generate_appendix
# GLM 智能体数据完整性保障 v1.0：完整性校验机制
from data_integrity_checker import run_integrity_checks, summarize_integrity_results
# 豁免名单管理机制 v1.0：按需加载豁免名单并应用到检查结果
from check_exemption import apply_exemptions_to_results

__version__ = '1.2'


# ============================================================
# 底层强制：数据排序（规范 35：登记编码升序 -> 发行机构销售代码升序）
# ============================================================

def _apply_default_sort(df: pd.DataFrame) -> pd.DataFrame:
    """底层强制排序：登记编码升序 -> 发行机构销售代码升序

    规范 35：检查报告中的数据必须按确认的顺序排列
    - 第一排序键：登记编码（升序）
    - 第二排序键：发行机构销售代码（升序）

    如果列不存在，跳过排序（保持原顺序）。
    """
    if df is None or df.empty:
        return df

    sort_cols = []
    for col in ['登记编码', '发行机构销售代码']:
        if col in df.columns:
            sort_cols.append(col)

    if sort_cols:
        df = df.sort_values(by=sort_cols, ascending=True).reset_index(drop=True)

    return df


# ============================================================
# 底层强制：Excel 元数据读取（解耦硬编码 header_row）
# ============================================================

def _detect_header_row_from_metadata(file_path: str) -> int:
    """从 Excel 文件元数据中检测主汇总表的表头起始行

    关键改进：解决检查端 `header=3` 与导出端硬编码耦合的问题
    - 优先从 openpyxl 读取 workbook.properties.title 中的 header_row 标记
    - 兜底：返回默认 3（保持向后兼容）

    返回值是 0-indexed（pandas 的 header 参数）
    """
    default_header = 3
    try:
        from openpyxl import load_workbook
        wb = load_workbook(file_path, read_only=True, data_only=True)
        title_meta = wb.properties.title or ''
        # title 格式："header_row=4;protocol_version=v4.0;generated_at=..."
        if 'header_row=' in title_meta:
            for part in title_meta.split(';'):
                part = part.strip()
                if part.startswith('header_row='):
                    # Excel 的 header_row 是 1-indexed（人类视角），pandas 需要 0-indexed
                    header_1indexed = int(part.split('=')[1].strip())
                    return header_1indexed - 1
    except Exception:
        pass
    return default_header


# 数据底稿表头行的识别关键词（固定/浮动费率等主题的底稿无"生成时间/说明/空"三行前导，
# 表头在第 1 行；仅凭元数据兜底 header=3 会错位，故按内容再校正一次）。
_HEADER_KEYWORDS = ('登记编码', '子产品ID', '产品ID')


def _refine_header_row(file_path: str, sheet_name: str, header_row: int) -> int:
    """按内容校正表头行：元数据缺失时，扫描前若干行找真正的表头行。

    若传入的 header_row 处即为表头（含"登记编码"等必备列），原样返回；
    否则在前 10 行内查找第一个像表头的行；找不到则保持原值。
    """
    try:
        raw = pd.read_excel(file_path, sheet_name=sheet_name, header=None, nrows=10)
    except Exception:
        return header_row

    def _is_header(values) -> bool:
        cells = [str(v) for v in values]
        return ('登记编码' in cells) and any(k in cells for k in ('子产品ID', '产品ID'))

    if 0 <= header_row < len(raw) and _is_header(raw.iloc[header_row].values):
        return header_row
    for i in range(min(10, len(raw))):
        if _is_header(raw.iloc[i].values):
            return i
    return header_row


# ============================================================
# 底层强制：overview_config 自动推导（确保检查报告始终有中文解释）
# ============================================================

def _ensure_overview_config(overview_config: dict, df) -> dict:
    """确保 overview_config 非空：如果为空，从 df 自动推导

    底层强制执行：即使调用方未传 overview_config，
    也能从数据本身推导出基本配置，确保检查报告始终有中文解释。
    """
    if overview_config and isinstance(overview_config, dict) and len(overview_config) > 0:
        return overview_config

    # 从 df 自动推导
    if df is None or len(df) == 0:
        return {}

    config = {
        'product_dimension': 'sub',
        'date_method': 'exact_date',
        'survival_type': 'point',
        'lookback_start_date': '2019-01-01',
    }

    # 推导统计日期（含各业务主题统计日期列；货架主题为「货架统计日期」）
    for date_col in ['收益率统计日期', '净值统计日期', '规模统计日期',
                     '货架统计日期', '费率日期', '统计日期', '产品实际成立日期']:
        if date_col in df.columns:
            dates = pd.to_datetime(df[date_col], errors='coerce').dropna()
            if len(dates) > 0:
                config['target_date'] = dates.max().strftime('%Y-%m-%d')
                break
    if 'target_date' not in config:
        from datetime import date
        config['target_date'] = date.today().strftime('%Y-%m-%d')

    # 推导机构范围
    if '发行机构类型' in df.columns:
        types = df['发行机构类型'].dropna().unique().tolist()
        if types:
            config['issuer_types'] = types
    if '发行机构' in df.columns:
        issuers = df['发行机构'].dropna().unique().tolist()
        if issuers:
            config['org_scope'] = ', '.join(issuers)

    return config


# ============================================================
# 主检查引擎
# ============================================================

def _rule_applicable(applicable_fields, df_columns) -> bool:
    """判断规则是否适用于当前数据列（v2.3.1 新增）

    匹配规则：
      1. 精确匹配：applicable_fields 中任一字段名完整出现在 df.columns 中 → 适用
      2. 子串匹配：applicable_fields 中任一字段名是某数据列名的子串 → 适用
         （指标计算导出列名带时间窗口前缀，如"近7日最大回撤"包含基础名"最大回撤"）

    子串匹配只可能让更多规则进入执行，不会让本应执行的规则被跳过；
    对精确匹配语义的规则（applicable_fields 本身就是完整列名）无影响。
    """
    for f in applicable_fields:
        if f in df_columns:
            return True
        # v1.1 健壮性修复：列名可能含非字符串（如无名列 NaN/float），子串匹配仅针对字符串列名，
        #   避免 `f in c` 对 float 列名抛 TypeError（argument of type 'float' is not iterable）。
        if any(f in c for c in df_columns if isinstance(c, str)):
            return True
    return False


def run_data_check(
    data_file_path: str,
    requirement_spec: Union[str, dict, None] = None,
    output_dir: str = None,
    mode: str = "auto",
    enabled_rules: list = None,
    disabled_rules: list = None,
    sheet_name: str = None,
    project_name: str = None,
    df: pd.DataFrame = None,
    generate_report: bool = True,
    **kwargs,
) -> CheckReport:
    """数据检查分析主入口

    Args:
        data_file_path: 待检查数据文件路径（Excel/CSV）；提供 df 时仅作报告口径用途
        requirement_spec: 数据要求说明
            - dict: 结构化配置（JSON schema）
            - str: 文件路径（JSON/MD）或文字描述
            - None: 使用默认空上下文
        output_dir: 输出目录（None=与数据文件同目录）
        mode: 检查模式（"auto"=导出后自动 / "standalone"=独立检查）
        enabled_rules: 启用规则ID白名单（None=全部启用）
        disabled_rules: 禁用规则ID黑名单（None=不禁用）
        sheet_name: Excel文件指定sheet名（None=自动选择）
        project_name: 可选项目名称；提供后将结果输出到规范化的检查报告目录
        df: v1.3 新增（2026-09-17）——直接对内存 DataFrame 检查，跳过文件读取。
            用于「逐日序列宽表」两段式报告：第 1 段只喂基础信息块列（既有规则 + 既有样式），
            第 2 段只喂逐日列（R096/R097）。默认 None → 完全沿用原文件读取行为（向后兼容）。
        generate_report: v1.3 新增——False 时只跑规则并返回 CheckReport，不落盘主报告/附表。
            用于把第二段作为「任务专属检查段」接入主报告（extra_reports）。

    Returns:
        CheckReport: 检查报告对象（含主报告路径、附表路径、检查结果摘要）
    """
    # Step 1: 加载数据文件（df 显式提供时跳过文件读取）
    if df is None:
        df = _load_data_file(data_file_path, sheet_name)
    else:
        df = df.copy()
    if df is None:
        raise FileNotFoundError(f'数据文件加载失败: {data_file_path}')

    # Step 1.5: 底层强制排序（规范 35：登记编码升序 -> 发行机构销售代码升序）
    # 确保检查报告中的数据按确认的顺序排列
    df = _apply_default_sort(df)

    # Step 2: 解析数据要求说明
    context, spec_source = _parse_requirement_spec(requirement_spec, df)

    # R080 源侧检查兜底（2026-09-10）：未走 export_unified_excel 的直接调用场景，
    #   从本线程 SQL 采集中补齐 source_sqls（采集器由 mydb_module 提供，仅在采集到 SQL 时注入）
    if not getattr(context, 'source_sqls', None):
        try:
            import mydb_module as _mm_sql_capture
            _captured = _mm_sql_capture.get_captured_sqls()
            if _captured:
                context.source_sqls = _captured
        except Exception:
            pass

    # Step 3: 加载规则注册表
    load_all_rules()
    rules_to_run = filter_rules(enabled_rules, disabled_rules)

    # Step 4: 逐条执行规则
    all_results: List[CheckResult] = []
    df_columns = set(df.columns)
    for rule_meta in rules_to_run:
        # v2.1.7 修复：适用性检查——applicable_fields 全部不在 df.columns 中 → 标记'不适用'
        # 解决基础信息任务场景下 R061/R063 等规则 100% 误判'未通过'的问题
        # v2.3.1 增强：支持子串匹配——窗口化列名（如"近7日最大回撤"）包含基础名（如"最大回撤"），
        # 使 R070/R071 等在指标计算导出（列名带时间窗口前缀）中真正执行
        applicable = rule_meta.get('applicable_fields') or []
        if applicable and not _rule_applicable(applicable, df_columns):
            # 规则适用字段在当前 df 中完全不存在 → 标记为不适用
            skipped_result = CheckResult(
                rule_id=rule_meta['rule_id'],
                rule_name=rule_meta['name'],
                severity=rule_meta['severity'],
                category=rule_meta['category'],
                passed=True,  # 不适用 = passed（不阻断）
                summary={
                    'message': f'当前导出数据不含 {applicable[0]} 等相关字段，不适用本检查',
                    'not_applicable': True,
                    'reason': 'applicable_fields 全部不在 df.columns 中',
                    'applicable_fields': applicable,
                },
            )
            skipped_result.is_skipped = True  # 标记"不适用"（用于附录三态区分）
            all_results.append(skipped_result)
            continue
        try:
            result = rule_meta['func'](df, context)
            all_results.append(result)
        except Exception as e:
            # v2.1.17 修复：规则执行异常时输出日志，避免异常被静默吞掉
            #   根因：原代码仅将 error 放入 summary，未输出日志，导致排查困难
            import logging as _logging
            _logging.getLogger('data_check').error(
                '规则 %s 执行异常: %s', rule_meta['rule_id'], e, exc_info=True
            )
            # 规则执行异常，记录但不中断
            error_result = CheckResult(
                rule_id=rule_meta['rule_id'],
                rule_name=rule_meta['name'],
                severity=rule_meta['severity'],
                category=rule_meta['category'],
                passed=False,
                summary={'error': str(e)},
            )
            all_results.append(error_result)

    # Step 4.5: 豁免名单应用（豁免名单管理机制 v1.0）
    #   按需加载（需求 5）：仅当规则未通过且存在异常记录时，才加载对应规则的豁免名单
    #   判定逻辑（需求 3）：排除豁免产品后剩余异常为 0 → 判定该规则检查通过
    #   豁免信息（exempted_count/exempted_export_products 等）写入 result.summary，
    #   供主报告与附表输出豁免产品数量及名单（需求 4）
    try:
        _exemption_applied_rules = apply_exemptions_to_results(all_results, df)
    except Exception as _e:
        # 豁免名单机制异常不应阻断整体检查流程
        if logger := kwargs.get('logger'):
            logger.warn(f'豁免名单应用失败（不影响检查报告）: {_e}')

    # 收集豁免键（供规范40底层数据修正联动：豁免产品不进入修正清单）
    _exempted_keys_by_rule: Dict[str, Dict] = {}
    for _r in all_results:
        if not (_r.summary or {}).get('exempted_applied'):
            continue
        _keys = {'register_codes': set(), 'sub_ids': set()}
        for _rec in _r.summary.get('exempted_export_products') or []:
            _rc = str(_rec.get('登记编码', '')).strip()
            _sid = str(_rec.get('子产品ID', '')).strip()
            if _rc:
                _keys['register_codes'].add(_rc)
            if _sid:
                _keys['sub_ids'].add(_sid)
        _exempted_keys_by_rule[_r.rule_id] = _keys

    # Step 5: 汇总检查结果
    compliance_results = [r for r in all_results if r.category == 'compliance']
    anomaly_results = [r for r in all_results if r.category != 'compliance']
    field_quality = _compute_field_quality(df)

    check_report = CheckReport(
        data_file_path=data_file_path,
        mode=mode,
        compliance_results=compliance_results,
        field_quality_results=field_quality,
        anomaly_results=anomaly_results,
        summary={
            'df': df,
            'requirement_spec_source': spec_source,
            'total_rules': len(rules_to_run),
            'rules_passed': sum(1 for r in all_results if r.passed),
            'rules_failed': sum(1 for r in all_results if not r.passed),
            'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            # v2.1.7 新增：记录"实际执行的规则ID集合"（用于附录区分"不适用"vs"通过"）
            # 不适用 = 规则注册表中有但未执行（字段不匹配等）
            # 通过 = 规则执行了且无异常
            # 未通过 = 规则执行了且有异常
            'executed_rule_ids': [r.rule_id for r in all_results],
            'planned_rule_ids': [rm['rule_id'] for rm in rules_to_run],
            # 底层强制：透传 overview_config 与 overview_extra_info 至检查报告
            # 如果调用方未传，自动从 df 推导（确保检查报告始终有中文解释）
            'overview_config': _ensure_overview_config(
                kwargs.get('overview_config') or (
                    requirement_spec.get('overview_config', {})
                    if isinstance(requirement_spec, dict) else {}
                ),
                df,
            ),
            'overview_extra_info': kwargs.get('overview_extra_info') or (
                requirement_spec.get('overview_extra_info', {})
                if isinstance(requirement_spec, dict) else {}
            ),
            # v2.3.1 新增：指标块说明配置（指标计算主题检查报告按指标块分组呈现）
            # 任务脚本通过 run_data_check(..., metric_blocks=[...]) 或
            # requirement_spec['metric_blocks'] 传入；未传入时由报告生成器从列名自动推导
            'metric_blocks': kwargs.get('metric_blocks') or (
                requirement_spec.get('metric_blocks', [])
                if isinstance(requirement_spec, dict) else []
            ),
        },
    )

    # GLM 智能体数据完整性保障 v1.0：注入完整性校验结果
    # 在 check_report 构建后、报告生成前，运行完整性校验并注入 summary
    try:
        _integrity_context = {}
        if isinstance(requirement_spec, dict):
            _ps = requirement_spec.get('product_scope', {}) or {}
            _extra = requirement_spec.get('overview_extra_info', {}) or {}
            _ov = requirement_spec.get('overview_config', {}) or {}
            # v1.4（到期表现专用校验）：透传业务主题与到期含义，供 data_integrity_checker
            #   按主题路由——到期表现走"到期日 ∈ [A,B]（两端包含）"校验，避免旧存续口径
            #   （结束日期 > 区间起点）把区间起点当天正常到期误报为 DI-SURVIVAL-001。
            _business_theme = (
                _ps.get('business_theme') or _ps.get('task_category')
                or _extra.get('业务主题') or _ov.get('business_theme')
                or _ov.get('task_category') or ''
            )
            _maturity_caliber = (
                _ps.get('maturity_caliber') or _ps.get('caliber')
                or _ov.get('maturity_caliber') or _ov.get('caliber')
                or _extra.get('到期含义') or ''
            )
            _integrity_context = {
                'target_date': _ps.get('target_date', ''),
                'survival_type': _ps.get('survival_type', 'point'),
                # v1.1（多统计日期区间）：透传区间范围与多日期列表，
                # 供存续过滤校验按区间语义判定（结束>A1 而非 >A4）。
                'survival_date_range': _ps.get('survival_date_range'),
                'multi_point_dates': _ps.get('multi_point_dates'),
                'dimension': _ps.get('dimension', 'sub'),
                # v1.5（2026-09-14）：透传主题自定义复合唯一键，供去重键校验按
                #   该主题唯一性键判定（如底层资产=[子产品ID, 底层资产序号]），
                #   避免默认 (登记编码, 销售代码) 对明细类主题恒定误报 DI-DEDUP-001。
                'uniqueness_fields': (
                    requirement_spec.get('uniqueness_fields')
                    if isinstance(requirement_spec, dict) else None
                ),
                # v1.4：业务主题 + 到期含义（到期表现专用校验路由）
                'business_theme': _business_theme,
                'maturity_caliber': _maturity_caliber,
            }
        _integrity_results = run_integrity_checks(
            df=df,
            context=_integrity_context,
            excel_path=data_file_path if isinstance(data_file_path, str) else None,
        )
        check_report.summary['integrity_check'] = summarize_integrity_results(_integrity_results)
    except Exception as _e:
        if logger := kwargs.get('logger'):
            logger.warn(f'完整性校验注入失败（不影响检查报告）: {_e}')

    # 规范 40：底层数据自动修正（导出时按指定方式填充）
    # 由 kwargs.auto_correct 控制（默认 True，auto/standalone 模式均默认启用）
    # 原因：R025/R026 是底层数据矛盾，导出和独立检查都需要识别和修正
    if 'auto_correct' in kwargs:
        auto_correct = kwargs['auto_correct']
    else:
        # 两种模式均默认启用，避免用户遗漏底层数据矛盾
        auto_correct = True
    if auto_correct:
        try:
            from data_corrector import (
                correct_underlying_data, save_correction_list, print_correction_summary,
            )
            # 自动修正（豁免名单联动：豁免产品不进入修正清单）
            # v1.2 新增 R024：活期型产品最短持有期限（天）空值回填为 1
            df_corrected, corrections, corr_summary = correct_underlying_data(
                df, rules=['R024', 'R025', 'R026'], exemptions=_exempted_keys_by_rule
            )
            check_report.corrections = corrections
            # 打印修正摘要
            print_correction_summary(corrections, corr_summary)
        except Exception as e:
            if logger := kwargs.get('logger'):
                logger.warn(f'规范40：底层数据自动修正失败: {e}')
            corrections = []
    else:
        corrections = []

    # Step 6: 生成主报告与附表
    if project_name is not None:
        custom_root = os.path.abspath(output_dir) if output_dir else None
        output_dir = os.path.dirname(path_manager.resolve_check_path(
            project_name,
            '',
            custom_root=custom_root,
        ))
    else:
        output_dir = output_dir or os.path.dirname(data_file_path) or '.'
    # v2.1.27 新增：支持调用方传入时间戳（与导出文件同一时间戳），默认当前时间
    #   问题 5 修复：检查文件名时间戳应复用导出时间戳，避免 `_导出_ts_检查_ts2` 时间戳不一致
    timestamp = kwargs.get('timestamp') or datetime.now().strftime('%Y%m%d_%H%M%S')
    base_name = os.path.splitext(os.path.basename(data_file_path))[0]

    # 改进 #1：支持自定义报告/附表文件名基础（从 kwargs 取）
    report_filename_base = kwargs.get('report_filename_base')
    appendix_filename_base = kwargs.get('appendix_filename_base')

    if report_filename_base:
        # v2.1.26 修复：智能判断是否已含"_检查"后缀，避免重复
        #   原 bug：传入 "..._检查" → 生成 "..._检查_检查_yyyy.md"（两个"检查"）
        if report_filename_base.endswith('_检查'):
            report_path = os.path.join(
                output_dir, f'{report_filename_base}_{timestamp}.md'
            )
        else:
            report_path = os.path.join(
                output_dir, f'{report_filename_base}_检查_{timestamp}.md'
            )
    else:
        report_path = os.path.join(
            output_dir, f'{base_name}_检查_{timestamp}.md'
        )

    if appendix_filename_base:
        # v2.1.26 修复：智能判断是否已含"_检查附表"后缀
        if appendix_filename_base.endswith('_检查附表'):
            appendix_path = os.path.join(
                output_dir, f'{appendix_filename_base}_{timestamp}.xlsx'
            )
        else:
            appendix_path = os.path.join(
                output_dir, f'{appendix_filename_base}_检查附表_{timestamp}.xlsx'
            )
    else:
        appendix_path = os.path.join(
            output_dir, f'{base_name}_检查附表_{timestamp}.xlsx'
        )

    # v1.3：任务专属检查段（两段式报告第二段，如逐日序列 R096/R097）注入
    _extra_reports = list(kwargs.get('extra_reports') or [])
    if _extra_reports:
        check_report.extra_reports = _extra_reports

    if not generate_report:
        # 只跑规则不落盘：调用方将本 CheckReport 作为 extra_reports 接入主报告
        return check_report

    # 生成 Markdown 主报告
    generate_markdown_report(check_report, report_path, mode)
    check_report.report_path = report_path

    # 生成 Excel/CSV 附表
    appendix_paths = generate_appendix(check_report, appendix_path)
    check_report.appendix_paths = appendix_paths

    # 规范 40：保存修正清单到独立 Excel 文件
    if corrections:
        try:
            from data_corrector import save_correction_list
            corr_list_path = os.path.join(
                output_dir, f'{base_name}_修正清单_{timestamp}.xlsx'
            )
            saved_path = save_correction_list(corrections, corr_list_path)
            check_report.correction_list_path = saved_path
            appendix_paths.append(saved_path)
        except Exception as e:
            if kwargs.get('logger'):
                kwargs['logger'].warn(f'修正清单保存失败: {e}')

    # §7.5 生成文件路径提示规范：必须在对话/终端输出中明确提示所有生成文件的完整绝对路径
    print_generated_files(check_report)

    return check_report


# ============================================================
# 生成文件路径提示（§7.5 规范）
# ============================================================

def print_generated_files(check_report: CheckReport) -> None:
    """在终端/对话中输出所有生成文件的完整绝对路径（§7.5 规范）

    提示内容包括：
      1. 输出目录（完整绝对路径）
      2. 文件清单（逐个列出主报告 + 附表 + 拆分附表）
      3. 文件分类标注
    """
    # 收集所有生成文件并转为绝对路径
    all_files = []
    if check_report.report_path:
        all_files.append(('主报告', os.path.abspath(check_report.report_path)))
    for p in check_report.appendix_paths:
        # v2.1.4 修复：基于文件名后缀 _N 判断是否拆分附表
        #   单文件：xxx_检查附表_20260725.xlsx（无 _N 后缀）
        #   拆分：  xxx_检查附表_20260725_1.xlsx（有 _N 后缀）
        basename = os.path.basename(p)
        # 提取 .xlsx 前的数字后缀
        stem = basename.replace('.xlsx', '')
        parts = stem.rsplit('_', 1)
        if len(parts) == 2 and parts[1].isdigit():
            label = '拆分附表'
        else:
            label = '附表'
        all_files.append((label, os.path.abspath(p)))

    if not all_files:
        return

    # 推导输出目录（取第一个文件所在目录）
    output_dir = os.path.dirname(all_files[0][1])

    print()
    print('=' * 70)
    print(f'📂 生成文件所在目录：{output_dir}')
    print('=' * 70)
    print('本次生成的文件清单：')
    for label, path in all_files:
        filename = os.path.basename(path)
        print(f'  [{label}] {filename}')
    print(f'  完整路径：')
    for label, path in all_files:
        print(f'  [{label}] {path}')
    print('=' * 70)


# ============================================================
# 数据文件加载
# ============================================================

def _find_data_sheet(xl: 'pd.ExcelFile') -> str:
    """v2.1.6 新增：智能识别数据 sheet，跳过概览/汇总类 sheet

    跳过规则（按优先级）：
      1. 名字含"概览/导出概览/导出概览页" → 跳过
      2. 名字含"汇总/统计" 且行数 < 100 → 跳过
      3. 列数 < 5 → 跳过（数据 sheet 通常列数较多）
      4. 行数 < 10 → 跳过

    Returns:
        第一个符合数据特征的 sheet 名
    """
    # 概览/汇总类 sheet 名前缀
    OVERVIEW_KEYWORDS = ['概览', '汇总', '统计', '说明', '配置', '元数据', 'overview', 'summary']

    candidates = []
    for sheet in xl.sheet_names:
        # 读取少量行判定
        try:
            df = pd.read_excel(xl, sheet_name=sheet, nrows=10)
        except Exception:
            continue

        n_rows = len(df)
        n_cols = len(df.columns)

        # 规则 1：名字是概览类
        name_lower = sheet.lower()
        is_overview = any(kw in name_lower for kw in OVERVIEW_KEYWORDS)

        # 规则 2：行数 < 10（数据 sheet 通常很多行）
        if n_rows < 10:
            continue

        # 规则 3：列数 < 5
        if n_cols < 5:
            continue

        candidates.append((sheet, n_rows, n_cols, is_overview))

    if not candidates:
        return xl.sheet_names[0]

    # 优先选行数最多、列数最多的 sheet
    candidates.sort(key=lambda x: (x[3], -x[1], -x[2]))  # 非概览优先，行数多优先
    return candidates[0][0]


def _load_data_file(
    file_path: str, sheet_name: Optional[str] = None
) -> Optional[pd.DataFrame]:
    """加载数据文件（Excel/CSV）

    Excel 文件处理说明：
      - 统一导出（export_unified_excel）生成的数据底稿 sheet 结构为：
        第1行=生成时间，第2行=说明，第3行=空，第4行=表头，第5行起=数据
      - 因此读取主数据 sheet（数据底稿）时需指定 header=3（0-indexed）
    """
    if not os.path.exists(file_path):
        return None

    ext = os.path.splitext(file_path)[1].lower()

    if ext == '.xlsx':
        xl = pd.ExcelFile(file_path)
        # 确定目标 sheet
        if sheet_name and sheet_name in xl.sheet_names:
            target_sheet = sheet_name
        else:
            # 优先匹配统一主数据 sheet 名（数据底稿），兼容历史旧名（主汇总表/评价结果/查询结果）
            _main = find_main_data_sheet(xl.sheet_names)
            if _main is not None:
                target_sheet = _main
            else:
                # v2.1.6 修复：智能跳过"概览/汇总"类 sheet，找到真正的数据 sheet
                #   背景：任务34的xlsx第一个 sheet 是"导出概览"（元数据），不是数据表
                #   旧的 'target_sheet = xl.sheet_names[0]' 会把概览当数据，导致 R004/R019 等
                #   把元数据中的字符串（如"目标银行"）误判为"日期/数值"字段
                target_sheet = _find_data_sheet(xl)

        # v2.1.33 修复：所有 sheet 都从元数据读取 header_row（不仅是主汇总表）
        #   旧逻辑：非主汇总表 sheet 用 header=0 → 把"生成时间：xxx"当表头 → Unnamed 列
        #   新逻辑：所有 sheet 统一从 workbook.properties.title 读 header_row
        #   兜底：若元数据缺失或读取失败，使用默认 3
        header_row = _detect_header_row_from_metadata(file_path)
        header_row = _refine_header_row(file_path, target_sheet, header_row)
        try:
            return pd.read_excel(file_path, sheet_name=target_sheet, header=header_row)
        except ValueError:
            return pd.read_excel(file_path, sheet_name=target_sheet, header=3)

    elif ext == '.csv':
        # 尝试多种编码
        for encoding in ['utf-8', 'gbk', 'gb18030', 'utf-8-sig']:
            try:
                return pd.read_csv(file_path, encoding=encoding)
            except UnicodeDecodeError:
                continue
        # 最后尝试默认
        return pd.read_csv(file_path)

    return None


# ============================================================
# 数据要求说明解析
# ============================================================

def _parse_requirement_spec(
    spec: Union[str, dict, None], df: pd.DataFrame
) -> tuple:
    """解析数据要求说明为 CheckContext

    Returns:
        (CheckContext, spec_source_description)
    """
    if spec is None:
        return CheckContext(df=df), '未提供（使用默认空上下文）'

    if isinstance(spec, dict):
        # v2.1.6 修复：把 spec 顶层的 export_source / task_category 注入到 product_scope
        #   原因：R012/R016 等规则通过 context.product_scope.get('export_source') 判断场景
        #         但很多调用方（如 export_shelf_l1_top10）把 export_source 放在 spec 顶层
        _product_scope = dict(spec.get('product_scope', {}))
        if 'export_source' in spec and 'export_source' not in _product_scope:
            _product_scope['export_source'] = spec['export_source']
        if 'task_category' in spec and 'task_category' not in _product_scope:
            _product_scope['task_category'] = spec['task_category']
        if 'task_no' in spec and 'task_no' not in _product_scope:
            _product_scope['task_no'] = spec['task_no']
        # R080：把顶层 source_sqls（导出链路实际执行过的 SQL）注入 product_scope
        if 'source_sqls' in spec and 'source_sqls' not in _product_scope:
            _product_scope['source_sqls'] = spec['source_sqls']
        # 结构化配置
        context = CheckContext(
            product_scope=_product_scope,
            field_constraints=spec.get('field_constraints', {}),
            export_spec=spec.get('export_spec', {}),
            source_sqls=spec.get('source_sqls', []),
            df=df,
            # §15 联动字段（v1.5）
            uniqueness_fields=spec.get('uniqueness_fields', ['登记编码', '发行机构销售代码']),
            uniqueness_dimension=spec.get('uniqueness_dimension', 'sub'),
            uniqueness_composite_enabled=spec.get('uniqueness_composite_enabled', True),
            uniqueness_date_type=spec.get('uniqueness_date_type', '净值日期'),
        )
        return context, '结构化配置（dict）'

    if isinstance(spec, str):
        # 文件路径或文字描述
        if os.path.exists(spec):
            ext = os.path.splitext(spec)[1].lower()
            if ext == '.json':
                with open(spec, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                # v2.1.6 修复：同样把顶层字段注入 product_scope
                _product_scope = dict(config.get('product_scope', {}))
                if 'export_source' in config and 'export_source' not in _product_scope:
                    _product_scope['export_source'] = config['export_source']
                if 'task_category' in config and 'task_category' not in _product_scope:
                    _product_scope['task_category'] = config['task_category']
                if 'task_no' in config and 'task_no' not in _product_scope:
                    _product_scope['task_no'] = config['task_no']
                # R080：同上，把顶层 source_sqls 注入 product_scope
                if 'source_sqls' in config and 'source_sqls' not in _product_scope:
                    _product_scope['source_sqls'] = config['source_sqls']
                context = CheckContext(
                    product_scope=_product_scope,
                    field_constraints=config.get('field_constraints', {}),
                    export_spec=config.get('export_spec', {}),
                    source_sqls=config.get('source_sqls', []),
                    df=df,
                    # §15 联动字段（v1.5）
                    uniqueness_fields=config.get('uniqueness_fields', ['登记编码', '发行机构销售代码']),
                    uniqueness_dimension=config.get('uniqueness_dimension', 'sub'),
                    uniqueness_composite_enabled=config.get('uniqueness_composite_enabled', True),
                    uniqueness_date_type=config.get('uniqueness_date_type', '净值日期'),
                )
                return context, f'JSON配置文件（{spec}）'
            else:
                # Markdown/文本文件，简单解析（实际应用中可由AI解析）
                with open(spec, 'r', encoding='utf-8') as f:
                    content = f.read()
                context = _parse_text_requirement(content, df)
                return context, f'文档文件（{spec}）'
        else:
            # 文字描述（实际应用中可由AI解析为结构化）
            context = _parse_text_requirement(spec, df)
            return context, '文字描述'

    return CheckContext(df=df), '未识别的格式'


def _parse_text_requirement(text: str, df: pd.DataFrame) -> CheckContext:
    """从文字描述中解析数据要求说明（基础实现）

    实际应用中可由AI增强解析能力，此处提供基础的关键字匹配。
    """
    context = CheckContext(df=df)
    product_scope = {}
    field_constraints = {}

    # 简单关键字匹配（可扩展）
    if '招银理财' in text:
        product_scope['issuers'] = ['招银理财']
    if '光大理财' in text:
        product_scope.setdefault('issuers', []).append('光大理财')
    if '工银理财' in text:
        product_scope.setdefault('issuers', []).append('工银理财')

    if '固定收益' in text:
        product_scope['investment_types'] = ['固定收益类']
    if '权益类' in text:
        product_scope.setdefault('investment_types', []).append('权益类')

    if '子产品' in text:
        product_scope['dimension'] = 'sub'
    elif '母产品' in text:
        product_scope['dimension'] = 'product'

    context.product_scope = product_scope
    context.field_constraints = field_constraints
    return context


# ============================================================
# 字段质量分析
# ============================================================

def _compute_field_quality(df: pd.DataFrame) -> Dict:
    """计算字段质量分析结果"""
    total_rows = len(df)
    field_stats = []
    numeric_stats = []
    string_stats = []
    date_stats = []
    low_cardinality_fields = []
    high_cardinality_bins = []  # 高基数数值字段的分箱统计（收益率等特殊字段）

    # 改进 #6：最短持有期不属于分箱统计，转为去重值统计
    # v2.1.4 修复：兼容新旧字段名"最短持有期限（天）"和"最短持有期限"
    NO_BIN_COLUMNS = {'最短持有期限（天）', '最短持有期限'}

    # 优化 10：排除高基数ID/名称字段的去重值统计（即使 unique_count <= 20 也不展示）
    # 这些字段是产品标识/名称，逐值频次统计无业务意义
    EXCLUDE_DEDUP_STATS_FIELDS = {
        '产品ID', '子产品ID', '母产品名称', '子产品名称',
        'App产品ID', 'App产品名称',
    }

    for col in df.columns:
        # 改进 #5：空值纳入去重值统计
        s_for_unique = df[col].apply(
            lambda x: '__NULL__' if (pd.isna(x) or str(x).strip() == '') else x
        )
        unique_count = int(s_for_unique.nunique())  # 含 __NULL__ 在内
        unique_non_null = int(df[col].dropna().astype(str).replace('', None).dropna().nunique())

        non_null = df[col].apply(
            lambda x: pd.notna(x) and str(x).strip() != ''
        ).sum()
        fill_rate = round(non_null / total_rows * 100, 2) if total_rows > 0 else 0

        # 判断字段类型
        col_type = _infer_field_type(df[col])

        stat = {
            'name': str(col),
            'type': col_type,
            'unique_count': unique_count,
            'unique_non_null': unique_non_null,
            'null_unique_included': True,
            'non_null': int(non_null),
            'fill_rate': fill_rate,
        }
        field_stats.append(stat)

        # 数值型字段统计
        if col_type in ('integer', 'float'):
            # 规范（禁止空值填充）：严格按非空值统计，不填充任何默认值
            # 排除 NaN / None / 空字符串 / 'nan' 字符串
            non_null_mask = df[col].apply(
                lambda x: pd.notna(x) and str(x).strip() != '' and str(x).lower() != 'nan'
            )
            numeric_vals = pd.to_numeric(df[col][non_null_mask], errors='coerce').dropna()
            if len(numeric_vals) > 0:
                # 规范（禁止空值填充）：收益率类字段的 0 值视为"未计算占位符"
                # 数据库中 0E-16 等极小值是"未计算"的隐性空值，不应参与众数统计
                # 仅对收益率字段（含"收益率"关键字）排除 0 值后计算众数
                # 其他数值字段（如最短持有期限）的 0 是合法值，保留
                mode_vals = numeric_vals.mode()
                if (len(mode_vals) > 0 and mode_vals.iloc[0] == 0
                        and '收益率' in str(col)):
                    # 收益率字段：0 值视为隐性空值，排除后重算众数
                    non_zero = numeric_vals[numeric_vals != 0]
                    if len(non_zero) > 0:
                        mode_vals = non_zero.mode()
                numeric_stats.append({
                    'name': str(col),
                    'max': _format_num(numeric_vals.max()),
                    'min': _format_num(numeric_vals.min()),
                    'mode': _format_num(mode_vals.iloc[0]) if len(mode_vals) > 0 else '-',
                    'mean': _format_num(numeric_vals.mean()),
                    'median': _format_num(numeric_vals.median()),
                    'std': _format_num(numeric_vals.std()),
                    'q25': _format_num(numeric_vals.quantile(0.25)),
                    'q75': _format_num(numeric_vals.quantile(0.75)),
                })

        # 字符串型字段统计
        elif col_type == 'string':
            str_lens = df[col].dropna().astype(str).str.len()
            if len(str_lens) > 0:
                string_stats.append({
                    'name': str(col),
                    'avg_len': round(float(str_lens.mean()), 2),
                    'max_len': int(str_lens.max()),
                    'min_len': int(str_lens.min()),
                })

        # 改进 #9：日期型字段双重统计（基础统计 + 10 分位分箱）
        elif col_type == 'date':
            date_vals = pd.to_datetime(df[col], errors='coerce').dropna()
            if len(date_vals) > 0:
                date_entry = {
                    'name': str(col),
                    'min': date_vals.min().strftime('%Y-%m-%d'),
                    'max': date_vals.max().strftime('%Y-%m-%d'),
                    'count': int(len(date_vals)),
                }
                if date_vals.nunique() > 1:
                    try:
                        quantiles = [i / 10 for i in range(0, 11)]
                        q_vals = date_vals.quantile(quantiles)
                        date_entry['deciles'] = [
                            {
                                'percentile': int(q * 100),
                                'value': q_vals.iloc[i].strftime('%Y-%m-%d'),
                            }
                            for i, q in enumerate(quantiles)
                        ]
                        date_entry['bin_method'] = 'deciles'
                    except Exception:
                        pass
                date_stats.append(date_entry)

        # 低基数字段（含空值后的去重值 ≤ 20）记录全部值频次
        # 优化 10：排除高基数ID/名称字段（即使 unique_count <= 20 也不展示）
        if str(col) in EXCLUDE_DEDUP_STATS_FIELDS:
            continue
        if 0 < unique_count <= 20:
            value_counts = s_for_unique.value_counts()
            values = []
            for val, count in value_counts.items():
                ratio = round(count / total_rows * 100, 2) if total_rows > 0 else 0
                display_val = '(空值)' if val == '__NULL__' else str(val)
                values.append({'value': display_val, 'count': int(count), 'ratio': ratio})
            low_cardinality_fields.append({
                'name': str(col),
                'unique_count': unique_count,
                'values': values,
            })

        # 改进 #8 + #6：高基数数值字段分箱 → 改为 10 分位数分箱
        # 改进 #6：最短持有期移出分箱统计（已纳入去重值统计）
        if (unique_count > 20 and col_type in ('integer', 'float')
                and str(col) not in NO_BIN_COLUMNS):
            binned_stats = _compute_numeric_bins(df[col], col, total_rows)
            if binned_stats:
                high_cardinality_bins.append(binned_stats)

    complete_fields = sum(1 for s in field_stats if s['fill_rate'] >= 95)

    return {
        'total_fields': len(field_stats),
        'complete_fields': complete_fields,
        'field_stats': field_stats,
        'numeric_stats': numeric_stats,
        'string_stats': string_stats,
        'date_stats': date_stats,
        'low_cardinality_fields': low_cardinality_fields,
        'high_cardinality_bins': high_cardinality_bins,
    }


def _compute_numeric_bins(series, col_name, total_rows, n_quantiles=10):
    """对高基数数值字段进行分箱统计（改进 #8：分位数分箱 deciles）

    改进 #8：将等距分箱改为分位数分箱（10 分位）
    分位数分箱的好处：每个箱内样本数相近，避免极值导致的空箱

    Args:
        series: 字段数据（pandas Series）
        col_name: 字段名
        total_rows: 总行数
        n_quantiles: 分位数（默认10 = deciles）

    Returns:
        dict: {
            'name': 字段名,
            'unique_count': 去重值数,
            'bin_method': 'deciles',
            'bins': [{'percentile': P, 'range': '[lo, hi]', 'count': N, 'ratio': %}, ...],
            'min': 最小值,
            'max': 最大值,
        }
    """
    numeric_vals = pd.to_numeric(series, errors='coerce').dropna()
    if len(numeric_vals) == 0:
        return None

    unique_count = int(numeric_vals.nunique())
    val_min = float(numeric_vals.min())
    val_max = float(numeric_vals.max())

    if val_min == val_max:
        return None

    # 分位数分箱（deciles）：按数据的分位点切分
    try:
        bins = pd.qcut(numeric_vals, q=n_quantiles, duplicates='drop')
        bin_counts = bins.value_counts().sort_index()
    except Exception:
        try:
            bins = pd.cut(numeric_vals, bins=n_quantiles, include_lowest=True)
            bin_counts = bins.value_counts().sort_index()
        except Exception:
            return None

    bins_list = []
    for i, (interval, count) in enumerate(bin_counts.items()):
        ratio = round(count / total_rows * 100, 2) if total_rows > 0 else 0
        bins_list.append({
            'percentile': f'P{i * 10}-P{(i + 1) * 10}',
            'range': str(interval),
            'count': int(count),
            'ratio': ratio,
        })

    return {
        'name': str(col_name),
        'unique_count': unique_count,
        'bin_method': 'deciles',
        'n_bins': len(bins_list),
        'bins': bins_list,
        'min': round(val_min, 4),
        'max': round(val_max, 4),
    }


def _infer_field_type(series: pd.Series) -> str:
    """推断字段类型

    修复4：将"收益率计算方式"等业务分类字段排除在数值类型检查之外
    - "收益率计算方式"的值是"复利"/"单利"，虽可能被误判为数值，但实际是分类字段
    - 类似地，"是否初始份额"/"是否多份额"等布尔字段也应排除
    """
    # 修复4：明确排除的业务分类字段（不应被视为数值类型）
    EXCLUDE_NUMERIC_FIELDS = {
        '收益率计算方式',  # 值为"复利"/"单利"，是分类字段
        '是否初始份额',     # 值为"是"/"否"，是布尔字段
        '是否多份额',       # 值为"是"/"否"，是布尔字段
        '子产品主标识',     # 值为"是"/"否"，是布尔字段
    }
    if series.name in EXCLUDE_NUMERIC_FIELDS:
        return 'string'

    if pd.api.types.is_integer_dtype(series):
        return 'integer'
    if pd.api.types.is_float_dtype(series):
        return 'float'
    if pd.api.types.is_datetime64_any_dtype(series):
        return 'date'
    # 尝试转为数值
    try:
        numeric = pd.to_numeric(series.dropna(), errors='coerce')
        if len(numeric) > 0 and numeric.notna().sum() / len(numeric) > 0.8:
            if (numeric == numeric.astype(int)).all():
                return 'integer'
            return 'float'
    except Exception:
        pass
    return 'string'


def _format_num(val) -> str:
    """格式化数值（保留两位小数）"""
    if pd.isna(val):
        return '-'
    try:
        return f'{float(val):.2f}'
    except (ValueError, TypeError):
        return str(val)


# ============================================================
# CLI 入口
# ============================================================

def main():
    """CLI 入口"""
    parser = argparse.ArgumentParser(
        description='数据检查分析引擎（第四部分 v2.0）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  # 自动执行模式（导出后衔接）
  python data_check_analyzer.py --data-file exports/招银理财.xlsx \\
      --mode auto --requirement-config exports/导出配置.json

  # 独立检查模式（文档形式要求说明）
  python data_check_analyzer.py --data-file exports/历史导出.xlsx \\
      --mode standalone --requirement-doc 数据要求说明.md

  # 独立检查模式（文字描述要求）
  python data_check_analyzer.py --data-file exports/历史导出.xlsx \\
      --mode standalone --requirement-text "检查招银理财固定收益类产品"

  # 指定启用的规则
  python data_check_analyzer.py --data-file exports/历史导出.xlsx \\
      --mode standalone --requirement-doc 数据要求说明.md \\
      --enabled-rules R001,R002,R006,R007
        """
    )
    parser.add_argument('--data-file', required=True,
                        help='待检查数据文件路径（Excel/CSV）')
    parser.add_argument('--mode', default='standalone',
                        choices=['auto', 'standalone'],
                        help='检查模式（auto=导出后自动 / standalone=独立检查）')
    parser.add_argument('--requirement-config',
                        help='数据要求说明 JSON 配置文件路径')
    parser.add_argument('--requirement-doc',
                        help='数据要求说明 Markdown/文本文档路径')
    parser.add_argument('--requirement-text',
                        help='数据要求说明文字描述')
    parser.add_argument('--output-dir',
                        help='输出目录（默认与数据文件同目录）')
    parser.add_argument('--sheet-name',
                        help='Excel文件指定sheet名')
    parser.add_argument('--enabled-rules',
                        help='启用规则ID白名单（逗号分隔，如 R001,R002）')
    parser.add_argument('--disabled-rules',
                        help='禁用规则ID黑名单（逗号分隔）')
    parser.add_argument('--version', action='version',
                        version=f'data_check_analyzer v{__version__}')

    args = parser.parse_args()

    # 解析 requirement_spec
    if args.requirement_config:
        requirement_spec = args.requirement_config
    elif args.requirement_doc:
        requirement_spec = args.requirement_doc
    elif args.requirement_text:
        requirement_spec = args.requirement_text
    else:
        requirement_spec = None

    # 解析规则列表
    enabled_rules = args.enabled_rules.split(',') if args.enabled_rules else None
    disabled_rules = args.disabled_rules.split(',') if args.disabled_rules else None

    # 执行检查
    print('=' * 70)
    print('  数据检查分析引擎（第四部分 v2.0）')
    print('=' * 70)
    print(f'  数据文件: {args.data_file}')
    print(f'  检查模式: {args.mode}')
    print(f'  输出目录: {args.output_dir or "（与数据文件同目录）"}')
    print()

    check_report = run_data_check(
        data_file_path=args.data_file,
        requirement_spec=requirement_spec,
        output_dir=args.output_dir,
        mode=args.mode,
        enabled_rules=enabled_rules,
        disabled_rules=disabled_rules,
        sheet_name=args.sheet_name,
    )

    # 输出结果
    print(f'  检查结论: {check_report.conclusion}')
    print(f'  执行规则: {check_report.summary["total_rules"]} 条')
    print(f'  通过: {check_report.summary["rules_passed"]} 条')
    print(f'  失败: {check_report.summary["rules_failed"]} 条')
    print()
    print(f'  主报告: {check_report.report_path}')
    print(f'  附表: ')
    for p in check_report.appendix_paths:
        print(f'    - {p}')
    print()
    print('=' * 70)


if __name__ == '__main__':
    main()
