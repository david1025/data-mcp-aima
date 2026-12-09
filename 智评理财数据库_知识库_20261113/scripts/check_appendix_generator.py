#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
check_appendix_generator - Excel/CSV 附表生成器

版本: v1.0
创建日期: 2026-07-18
最后更新: 2026-07-18

功能：
  1. 将检查结果按异常类型分 Sheet 生成 Excel/CSV 附表
  2. 每个 Sheet 含完整产品基本信息 + 异常字段 + 原始值 + 预期值 + 异常原因
  3. 单文件 ≤ 50MB，超过则按严重等级 -> 规则类别 -> 规则ID 拆分

依据：第四部分_已有数据验证与数据检查分析 v2.0 §7.3、§9.6
"""

import os
from typing import List, Dict, Optional

import pandas as pd

from scripts.check_rules.base_rule import CheckReport, CheckResult, AnomalyRecord

__version__ = '1.0.0'


# 附表统一列结构（§7.3.2；v2.1.42 新增"发行机构销售代码"列；v2.2 "异常规则ID"→"异常规则"）
APPENDIX_COLUMNS = [
    '序号', '产品ID', '子产品ID', '登记编码', '发行机构销售代码', '发行机构',
    '母产品名称', '子产品名称', '异常字段', '原始值', '预期值',
    '异常原因', '异常规则', '严重等级',
]

# 严重等级中文映射
SEVERITY_CN = {'critical': '严重', 'medium': '中等', 'minor': '轻微'}

# 豁免产品名单附表列（豁免名单管理机制 v1.0，需求 4：完整字段）
EXEMPTION_SHEET_COLUMNS = ['产品ID', '子产品ID', '登记编码', '发行机构销售代码']


# ============================================================
# 主生成函数
# ============================================================

def generate_appendix(
    check_report: CheckReport,
    output_path: str,
    max_file_size_mb: int = 50,
) -> List[str]:
    """生成 Excel/CSV 附表

    Args:
        check_report: 检查报告对象
        output_path: 输出文件路径（基路径，拆分时自动加序号）
        max_file_size_mb: 单文件最大大小（MB），超过则拆分

    Returns:
        生成的文件路径列表（可能多个）
    """
    # 收集所有未通过的结果（合规性 + 异常检查 + 任务专属检查段）
    # v1.3（2026-09-17）：并入 extra_reports（两段式报告第二段，如逐日序列 R096/R097），
    #   避免"正文有异常而附表缺该规则 sheet"的不一致。
    all_results = (check_report.compliance_results +
                   check_report.anomaly_results)
    for _extra in getattr(check_report, 'extra_reports', None) or []:
        all_results = all_results + list(_extra.compliance_results) + list(_extra.anomaly_results)
    failed_results = [r for r in all_results if not r.passed and r.anomalies]

    # 豁免产品名单 sheet（豁免名单管理机制 v1.0，需求 4）：
    # 同步输出对应规则的豁免产品名单（仅包含当前导出数据中存在的豁免产品）
    exemption_sheets = _organize_exemption_sheets(check_report)

    if not failed_results and not exemption_sheets:
        # 无异常且无豁免应用，生成空附表（仅含说明sheet）
        return _generate_empty_appendix(output_path)

    # 按 Sheet 组织数据：{sheet_name: DataFrame}
    sheet_data = _organize_sheets(failed_results)
    sheet_data.update(exemption_sheets)

    # 估算大小并决定是否拆分
    estimated_size = _estimate_total_size(sheet_data)

    if estimated_size <= max_file_size_mb:
        # 单文件即可
        return [_write_excel(sheet_data, output_path)]
    else:
        # 按策略拆分
        return _split_and_write(sheet_data, output_path, max_file_size_mb)


# ============================================================
# 豁免产品名单 Sheet 组织（豁免名单管理机制 v1.0）
# ============================================================

def _organize_exemption_sheets(check_report: CheckReport) -> Dict[str, pd.DataFrame]:
    """收集豁免产品名单 Sheet（需求 4）

    仅包含当前导出数据中实际存在的豁免产品（由检查引擎写入
    result.summary['exempted_export_products']）。

    Sheet 命名规则：豁免_{规则ID}_{规则名简称}
    列结构：产品ID | 子产品ID | 登记编码 | 发行机构销售代码

    Args:
        check_report: 检查报告对象

    Returns:
        {sheet_name: DataFrame}
    """
    sheet_data: Dict[str, pd.DataFrame] = {}
    for r in check_report.anomaly_results:
        summary = r.summary or {}
        if not summary.get('exempted_applied'):
            continue
        products = summary.get('exempted_export_products') or []
        if not products:
            continue
        df = pd.DataFrame(products, columns=EXEMPTION_SHEET_COLUMNS)
        short_name = r.rule_name[:15]  # 截断避免Sheet名过长
        sheet_name = f'豁免_{r.rule_id}_{short_name}'[:31]
        sheet_data[sheet_name] = df
    return sheet_data


# ============================================================
# Sheet 组织
# ============================================================

def _organize_sheets(results: List[CheckResult]) -> Dict[str, pd.DataFrame]:
    """按异常类型分 Sheet 组织数据

    Sheet 命名规则（§7.3.1）：
      - 合规性异常：合规性_{检查项}异常
      - 规则异常：异常_{规则ID}_{规则名简称}
    """
    sheet_data: Dict[str, pd.DataFrame] = {}

    for r in results:
        if not r.anomalies:
            continue

        # 确定 Sheet 名
        if r.category == 'compliance':
            # 合规性异常
            if '发行机构' in r.rule_name:
                sheet_name = '合规性_发行机构异常'
            elif '投资性质' in r.rule_name:
                sheet_name = '合规性_投资性质异常'
            elif '存续' in r.rule_name:
                sheet_name = '合规性_存续状态异常'
            elif '维度' in r.rule_name:
                sheet_name = '合规性_维度异常'
            elif '统计日期' in r.rule_name or '日期' in r.rule_name:
                sheet_name = '合规性_统计日期异常'
            else:
                sheet_name = f'合规性_{r.rule_name}'
        else:
            # 规则异常
            short_name = r.rule_name[:15]  # 截断避免Sheet名过长
            sheet_name = f'异常_{r.rule_id}_{short_name}'

        # Excel Sheet 名最大 31 字符
        sheet_name = sheet_name[:31]

        # 构建DataFrame
        df = _anomalies_to_df(r.anomalies)

        # 若 Sheet 名已存在，追加
        if sheet_name in sheet_data:
            sheet_data[sheet_name] = pd.concat(
                [sheet_data[sheet_name], df], ignore_index=True
            )
        else:
            sheet_data[sheet_name] = df

    return sheet_data


def _anomalies_to_df(anomalies: List[AnomalyRecord]) -> pd.DataFrame:
    """将异常记录列表转为 DataFrame（按统一列结构）"""
    rows = []
    for i, a in enumerate(anomalies, 1):
        rows.append({
            '序号': i,
            '产品ID': a.product_id,
            '子产品ID': a.sub_product_id,
            '登记编码': a.register_code,
            '发行机构销售代码': a.sales_code,
            '发行机构': a.issuer,
            '母产品名称': a.product_name,
            '子产品名称': a.sub_product_name,
            '异常字段': a.anomaly_field,
            '原始值': a.original_value,
            '预期值': a.expected_value,
            '异常原因': a.anomaly_reason,
            '异常规则': a.rule_id,
            '严重等级': SEVERITY_CN.get(a.severity, a.severity),
        })
    return pd.DataFrame(rows, columns=APPENDIX_COLUMNS)


# ============================================================
# 文件大小估算与拆分
# ============================================================

def _estimate_total_size(sheet_data: Dict[str, pd.DataFrame]) -> float:
    """估算所有Sheet的总大小（MB）

    基于实测数据回归估算（更准确）
    实测附表（75000 行）= 8.67MB，按 0.05 MB / 1000 行 的基准
    """
    total_rows = 0
    for df in sheet_data.values():
        if df is None or df.empty:
            continue
        total_rows += len(df)

    # 实测回归：每 1000 行约 0.12 MB（保守系数，含 XML/格式开销）
    return (total_rows / 1000) * 0.12


def _split_and_write(
    sheet_data: Dict[str, pd.DataFrame],
    output_path: str,
    max_file_size_mb: int,
) -> List[str]:
    """按策略拆分写入多个文件

    拆分策略（严格 50M 阈值）：
      1. 严格按文件大小阈值拆分：单文件 ≤ 50MB 时保持单文件
      2. 超过 50MB 时按"严重等级 → 规则类别 → 规则ID"分多文件
      3. 严重等级优先是为了按业务重要性组织文件（便于用户优先查看严重异常）
    """
    base, ext = os.path.splitext(output_path)
    files_written: List[str] = []

    # 关键修复：先检查估算总大小
    estimated_size = _estimate_total_size(sheet_data)

    if estimated_size <= max_file_size_mb:
        # 单文件即可（不再按严重等级强制拆分）
        return [_write_excel(sheet_data, output_path)]

    # 超过 50MB：按严重等级分组
    critical_sheets: Dict[str, pd.DataFrame] = {}
    other_sheets: Dict[str, pd.DataFrame] = {}

    for name, df in sheet_data.items():
        # 判断该 Sheet 是否含 critical 记录
        has_critical = (df['严重等级'] == '严重').any()
        if has_critical:
            # 拆分 critical 与非 critical 行
            critical_rows = df[df['严重等级'] == '严重']
            other_rows = df[df['严重等级'] != '严重']
            critical_sheets[name + '_严重'] = critical_rows
            if not other_rows.empty:
                other_sheets[name] = other_rows
        else:
            other_sheets[name] = df

    # 写入 critical 文件
    if critical_sheets:
        path = f'{base}_1{ext}'
        files_written.append(_write_excel(critical_sheets, path))

    # 写入其他文件（按大小拆分）
    if other_sheets:
        _write_split_by_size(other_sheets, base, ext, max_file_size_mb,
                             files_written, start_idx=2)

    return files_written


def _write_split_by_size(
    sheets: Dict[str, pd.DataFrame],
    base: str,
    ext: str,
    max_size_mb: int,
    files_written: List[str],
    start_idx: int = 1,
) -> None:
    """按大小拆分写入"""
    current_sheets: Dict[str, pd.DataFrame] = {}
    current_size = 0
    idx = start_idx

    for name, df in sheets.items():
        sheet_size = len(df) * 500 / (1024 * 1024)
        if current_sheets and current_size + sheet_size > max_size_mb:
            # 写入当前批次
            path = f'{base}_{idx}{ext}'
            files_written.append(_write_excel(current_sheets, path))
            idx += 1
            current_sheets = {}
            current_size = 0
        current_sheets[name] = df
        current_size += sheet_size

    if current_sheets:
        path = f'{base}_{idx}{ext}'
        files_written.append(_write_excel(current_sheets, path))


# ============================================================
# Excel 写入
# ============================================================

def _write_excel(sheet_data: Dict[str, pd.DataFrame], output_path: str) -> str:
    """写入 Excel 文件"""
    os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)

    with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
        for sheet_name, df in sheet_data.items():
            # Sheet 名最大 31 字符且不能含特殊字符
            safe_name = sheet_name[:31].replace(':', '_').replace('/', '_')
            df.to_excel(writer, sheet_name=safe_name, index=False)

            # 设置列宽（豁免名单 sheet 为 4 列，其余为附表标准列）
            worksheet = writer.sheets[safe_name]
            for i, col in enumerate(df.columns, 1):
                # 安全计算最大长度（兼容空列/NaN）
                if col in df.columns and len(df) > 0:
                    try:
                        col_str = df[col].apply(
                            lambda v: '' if pd.isna(v) else str(v)
                        )
                        max_content_len = int(col_str.str.len().max()) if len(col_str) > 0 else 10
                    except Exception:
                        max_content_len = 10
                else:
                    max_content_len = 10
                max_len = max(max_content_len, len(str(col)))
                worksheet.column_dimensions[
                    worksheet.cell(row=1, column=i).column_letter
                ].width = min(max_len + 2, 50)

    return output_path


def _generate_empty_appendix(output_path: str) -> List[str]:
    """生成空附表（无异常时）"""
    os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)

    with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
        df = pd.DataFrame([{'说明': '本次检查未发现异常数据，无附表内容'}])
        df.to_excel(writer, sheet_name='说明', index=False)

    return [output_path]
