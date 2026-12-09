# -*- coding: utf-8 -*-
"""
replace_engine - 净值指标补充计算：数据替换 + 审计日志模块

职责：
  1. 基于用户确认的匹配明细（match_df），将结果A中对应单元格替换为结果B新值。
  2. 保留结果A原有格式：在结果A副本上直接修改单元格（openpyxl），不重建文件。
  3. 生成数据替换审计日志（MD 概览 + CSV 明细），记录替换前后数值对比。

安全约束：
  - 只对用户确认过的 (子产品ID, 结果A列名) 执行替换；
  - 原始结果A文件永不被修改，输出为独立修正文件；
  - 每次替换均写入审计日志（含时间戳、前后值、来源表/字段）。
"""

import csv
import os
import shutil
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import pandas as pd

from export_sheet_constants import find_main_data_sheet

# ============================================================
# 结果A 布局常量（见《净值计算指标导出底层逻辑》§17.2）
# ============================================================
HEADER_ROW = 4  # 表头在第 4 行（1-based）
SUB_ID_HEADER = '子产品ID'


def _find_header_row(ws, candidates=(HEADER_ROW,)) -> Optional[int]:
    """定位表头行（依次尝试候选行，验证包含子产品ID列名）"""
    for row in candidates:
        for cell in ws[row]:
            if cell.value == SUB_ID_HEADER:
                return row
    # 兜底：扫描前 10 行
    for row in range(1, min(ws.max_row, 10) + 1):
        for cell in ws[row]:
            if cell.value == SUB_ID_HEADER:
                return row
    return None


def _build_header_index(ws, header_row: int) -> Dict[str, int]:
    """构建 {列名: 列索引(1-based)}"""
    index = {}
    for cell in ws[header_row]:
        if cell.value is not None:
            index[str(cell.value)] = cell.column
    return index


def _find_data_rows(ws, header_row: int, sub_id_col_idx: int) -> Dict[str, int]:
    """构建 {子产品ID(str): 数据行号(1-based)}"""
    mapping = {}
    for row in range(header_row + 1, ws.max_row + 1):
        cell = ws.cell(row=row, column=sub_id_col_idx)
        if cell.value is None:
            continue
        sub_id = str(cell.value).strip()
        if sub_id and sub_id not in mapping:
            mapping[sub_id] = row
    return mapping


def apply_replacements(
    result_a_path: str,
    match_df: pd.DataFrame,
    output_dir: str,
    timestamp: str,
) -> Tuple[str, str, str]:
    """执行数据替换，输出修正后的结果A + 审计日志

    Args:
        result_a_path: 原始结果A Excel 路径
        match_df: 用户确认后的匹配明细（仅含确认替换的行；
                  每行含 子产品ID / 结果A列名 / 结果A旧值 / 结果B新值 / 备注）
        output_dir: 输出目录
        timestamp: 时间戳字符串（YYYYMMDDHHMMSS）

    Returns:
        (修正文件路径, 审计日志MD路径, 审计日志CSV路径)
    """
    os.makedirs(output_dir, exist_ok=True)
    base_name = os.path.splitext(os.path.basename(result_a_path))[0]
    corrected_path = os.path.join(output_dir, f'{base_name}_修正_{timestamp}.xlsx')
    audit_md_path = os.path.join(output_dir, f'净值指标补充计算_替换审计_{timestamp}.md')
    audit_csv_path = os.path.join(output_dir, f'净值指标补充计算_替换审计_{timestamp}.csv')

    # 1) 复制原始文件（保持格式）
    shutil.copy2(result_a_path, corrected_path)

    import openpyxl
    wb = openpyxl.load_workbook(corrected_path)
    sheet_name = find_main_data_sheet(wb.sheetnames) or wb.sheetnames[0]
    ws = wb[sheet_name]

    header_row = _find_header_row(ws)
    if header_row is None:
        wb.close()
        raise ValueError(f'结果A中未找到表头行（{SUB_ID_HEADER}），无法执行替换: {result_a_path}')
    header_index = _build_header_index(ws, header_row)
    sub_id_col_idx = header_index.get(SUB_ID_HEADER)
    if sub_id_col_idx is None:
        wb.close()
        raise ValueError(f'结果A中未找到 {SUB_ID_HEADER} 列')
    data_rows = _find_data_rows(ws, header_row, sub_id_col_idx)

    # 2) 按 (子产品ID, 列名) 汇总替换值
    replacements: List[Dict] = []
    for _, rec in match_df.iterrows():
        sub_id = str(rec.get('子产品ID', '')).strip()
        a_col = rec.get('结果A列名')
        new_val = rec.get('结果B新值')
        old_val = rec.get('结果A旧值')
        note = rec.get('备注', '')
        if not sub_id or not a_col or a_col == '(整行)':
            continue
        # 跳过统计日期锚点与未匹配项
        if note == 'stat_date' or (rec.get('结果B字段名') is None):
            continue
        col_idx = header_index.get(str(a_col))
        if col_idx is None:
            continue
        row_idx = data_rows.get(sub_id)
        if row_idx is None:
            continue
        replacements.append({
            '子产品ID': sub_id,
            '结果A列名': a_col,
            '原值': old_val,
            '新值': new_val,
            '备注': note,
            '行号': row_idx,
            '列号': col_idx,
        })

    # 3) 写入单元格 + 记录审计
    applied = 0
    skipped = 0
    audit_records = []
    for rep in replacements:
        row_idx, col_idx = rep['行号'], rep['列号']
        cell = ws.cell(row=row_idx, column=col_idx)
        old_cell_value = cell.value
        new_val = rep['新值']
        if isinstance(new_val, float) and pd.isna(new_val):
            new_val = None
        cell.value = new_val
        applied += 1
        audit_records.append({
            '替换时间': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            '子产品ID': rep['子产品ID'],
            '结果A列名': rep['结果A列名'],
            '替换前值': old_cell_value,
            '替换后值': new_val,
            '备注': rep['备注'],
        })

    # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
    from disclaimer_sheet import add_disclaimer_sheet
    add_disclaimer_sheet(wb)

    wb.save(corrected_path)
    wb.close()

    # 4) 生成审计日志 CSV
    with open(audit_csv_path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(
            f, fieldnames=['替换时间', '子产品ID', '结果A列名', '替换前值', '替换后值', '备注']
        )
        writer.writeheader()
        writer.writerows(audit_records)

    # 5) 生成审计日志 MD
    _write_audit_md(audit_md_path, result_a_path, corrected_path, audit_records, applied)

    return corrected_path, audit_md_path, audit_csv_path


def extract_sub_products_excel(
    src_path: str,
    product_ids: list,
    output_dir: str,
    timestamp: str,
) -> str:
    """抽取指定子产品行，生成独立核验Excel

    从结果A（原始或修正版）中仅保留指定子产品的数据行，
    供人工核验补充计算重跑回填后的结果是否正确。

    实现方式：复制保留行（顶部提示 + 表头 + 目标子产品数据行）到新工作簿，
    保留列宽 / 单元格样式 / 合并单元格。
    不使用 openpyxl delete_rows（在大文件上删除不可靠，且为 O(n²) 性能问题）。

    Args:
        src_path: 结果A Excel 路径（原始结果A 或 修正后结果A）
        product_ids: 指定子产品 ID 列表
        output_dir: 输出目录
        timestamp: 时间戳（YYYYMMDDHHMMSS）

    Returns:
        核验Excel 路径
    """
    import openpyxl
    from copy import copy

    os.makedirs(output_dir, exist_ok=True)
    base_name = os.path.splitext(os.path.basename(src_path))[0]
    verify_path = os.path.join(output_dir, f'{base_name}_指定子产品_{timestamp}.xlsx')

    wb = openpyxl.load_workbook(src_path)
    sheet_name = find_main_data_sheet(wb.sheetnames) or wb.sheetnames[0]
    src_ws = wb[sheet_name]

    header_row = _find_header_row(src_ws)
    if header_row is None:
        wb.close()
        raise ValueError(f'结果A中未找到表头行（{SUB_ID_HEADER}），无法抽取子产品: {src_path}')
    header_index = _build_header_index(src_ws, header_row)
    sub_id_col_idx = header_index.get(SUB_ID_HEADER)
    if sub_id_col_idx is None:
        wb.close()
        raise ValueError(f'结果A中未找到 {SUB_ID_HEADER} 列')

    target = {str(pid).strip() for pid in product_ids}
    # 保留行：顶部提示 + 表头行 + 目标子产品数据行
    keep_rows = list(range(1, header_row + 1))
    matched = 0
    for r in range(header_row + 1, src_ws.max_row + 1):
        cell = src_ws.cell(row=r, column=sub_id_col_idx)
        if cell.value is not None and str(cell.value).strip() in target:
            keep_rows.append(r)
            matched += 1
    if matched == 0:
        wb.close()
        raise ValueError(f'结果A中未找到指定子产品（共 {len(target)} 个目标ID）的数据行: {src_path}')

    # 新工作簿：复制列宽
    dst_wb = openpyxl.Workbook()
    dst_ws = dst_wb.active
    dst_ws.title = sheet_name
    for col, dim in src_ws.column_dimensions.items():
        if dim.width is not None:
            dst_ws.column_dimensions[col].width = dim.width

    # 原行号 -> 新行号（保留行按原顺序连续编号）
    row_map = {r: i for i, r in enumerate(keep_rows, start=1)}

    # 复制单元格值 + 样式（组件级复制，跨工作簿安全：openpyxl 按组件哈希自动去重）
    for src_row, dst_row in row_map.items():
        for c in range(1, src_ws.max_column + 1):
            sc = src_ws.cell(row=src_row, column=c)
            dc = dst_ws.cell(row=dst_row, column=c)
            dc.value = sc.value
            if sc.has_style:
                dc.font = copy(sc.font)
                dc.border = copy(sc.border)
                dc.fill = copy(sc.fill)
                dc.alignment = copy(sc.alignment)
                dc.number_format = sc.number_format
                dc.protection = copy(sc.protection)

    # 复制合并单元格（仅复制完全位于保留行内的区域，行号重映射）
    for mr in src_ws.merged_cells.ranges:
        if mr.min_row in row_map and mr.max_row in row_map:
            dst_ws.merge_cells(
                start_row=row_map[mr.min_row], start_column=mr.min_col,
                end_row=row_map[mr.max_row], end_column=mr.max_col,
            )

    # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
    from disclaimer_sheet import add_disclaimer_sheet
    add_disclaimer_sheet(dst_wb)

    dst_wb.save(verify_path)
    dst_wb.close()
    wb.close()
    return verify_path


def _write_audit_md(
    audit_md_path: str,
    src_path: str,
    dst_path: str,
    audit_records: List[Dict],
    applied: int,
) -> None:
    """生成审计日志 MD"""
    lines = [
        '# 净值指标补充计算 - 数据替换审计日志',
        '',
        f'- 生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
        f'- 原始结果A: {os.path.basename(src_path)}',
        f'- 修正结果文件: {os.path.basename(dst_path)}',
        f'- 本次替换字段数: {applied}',
        '',
        '## 替换前后数值对比',
        '',
        '| 序号 | 子产品ID | 结果A列名 | 替换前值 | 替换后值 | 备注 |',
        '|------|----------|----------|----------|----------|------|',
    ]
    for i, rec in enumerate(audit_records, 1):
        lines.append(
            f"| {i} | {rec['子产品ID']} | {rec['结果A列名']} | "
            f"{rec['替换前值']} | {rec['替换后值']} | {rec['备注']} |"
        )
    with open(audit_md_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
