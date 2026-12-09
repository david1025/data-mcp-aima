#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_summary - 共享汇总 Sheet 写入骨架

最小职责：
1. 统一筛选需要交付的业务 sheet
2. 写入标题区、分节区和基础汇总区
3. 保持调用方负责具体业务统计
"""

from __future__ import annotations

from typing import Iterable, Mapping, Sequence

from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet

try:
    from .kb_path import setup_path
except ImportError:
    from kb_path import setup_path

setup_path()

DEFAULT_EXCLUDED_SHEET_NAMES = frozenset({"导出概览", "检查报告"})
DEFAULT_COLUMN_WIDTHS = {
    "A": 20,
    "B": 20,
    "C": 20,
    "D": 20,
    "E": 20,
    "F": 20,
    "G": 20,
    "H": 20,
}

__all__ = [
    "DEFAULT_EXCLUDED_SHEET_NAMES",
    "select_delivery_sheet_names",
    "generate_shelf_summary_sheet",
]


def select_delivery_sheet_names(
    all_sheets: Mapping[str, object],
    excluded_sheet_names: Iterable[str] | None = None,
) -> list[str]:
    """返回参与交付的业务 sheet 名称，保持原始顺序。"""
    excluded = set(DEFAULT_EXCLUDED_SHEET_NAMES)
    excluded.update(excluded_sheet_names or [])
    return [name for name in all_sheets.keys() if name not in excluded]


def _write_title_rows(ws: Worksheet, title_rows: Sequence[object]) -> int:
    """写入标题与元信息行，返回下一段起始行。"""
    title_font = Font(bold=True, size=14)
    meta_font = Font(italic=True, color="808080")

    for row_index, value in enumerate(title_rows, start=1):
        cell = ws.cell(row=row_index, column=1, value=value)
        if row_index == 1:
            cell.font = title_font
        elif row_index == 2:
            cell.font = meta_font

    return len(title_rows) + 2


def _write_section_header(ws: Worksheet, row: int, title: object) -> int:
    cell = ws.cell(row=row, column=1, value=title)
    cell.font = Font(bold=True, color="FFFFFF")
    cell.fill = PatternFill(fill_type="solid", fgColor="5B9BD5")
    cell.alignment = Alignment(horizontal="left")
    return row + 1


def _write_table(
    ws: Worksheet,
    row: int,
    headers: Sequence[object],
    rows: Sequence[Sequence[object]],
) -> int:
    for column_index, header in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=column_index, value=header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(fill_type="solid", fgColor="4472C4")
        cell.alignment = Alignment(horizontal="center")
    row += 1

    for data_row in rows:
        for column_index, value in enumerate(data_row, start=1):
            cell = ws.cell(row=row, column=column_index, value=value)
            if isinstance(value, float):
                cell.number_format = "0.00"
        row += 1

    return row + 1


def _write_section_block(
    ws: Worksheet,
    row: int,
    *,
    title: object,
    headers: Sequence[object],
    rows: Sequence[Sequence[object]],
) -> int:
    row = _write_section_header(ws, row, title)
    return _write_table(ws, row, headers, rows)


def generate_shelf_summary_sheet(
    *,
    ws: Worksheet,
    title_rows: Sequence[object],
    section_blocks: Sequence[Mapping[str, object]],
    base_summary_block: Mapping[str, object],
    column_widths: Mapping[str, float] | None = None,
) -> Worksheet:
    """按统一骨架写入货架类汇总 Sheet。"""
    row = _write_title_rows(ws, title_rows)

    for block in section_blocks:
        row = _write_section_block(
            ws,
            row,
            title=block["title"],
            headers=block["headers"],
            rows=block["rows"],
        )

    _write_section_block(
        ws,
        row,
        title=base_summary_block["title"],
        headers=base_summary_block["headers"],
        rows=base_summary_block["rows"],
    )

    for column_letter, width in (column_widths or DEFAULT_COLUMN_WIDTHS).items():
        ws.column_dimensions[column_letter].width = width

    return ws
