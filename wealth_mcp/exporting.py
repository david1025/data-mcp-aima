"""CSV 与 Excel。大结果不进入 MCP 回包。"""

import csv
import io
import math
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

XLSX_DATA_ROWS = 1_048_575
FORMULA_PREFIX = ("=", "+", "-", "@")


def spreadsheet_safe(value):
    if isinstance(value, str) and (value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(FORMULA_PREFIX)):
        if not re.fullmatch(r"-?\d+(?:\.\d+)?", value):
            return "'" + value
    return value


def _cell(value):
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if value is None:
        return ""
    return value


def write_csv(path: Path, columns: list[str], rows: list[list], notes: list[tuple[str, str]], extra_sheets: list[dict] | None = None) -> None:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["项目", "内容"])
    for key, value in notes:
        writer.writerow([spreadsheet_safe(key), spreadsheet_safe(value)])
    writer.writerow([])
    writer.writerow([spreadsheet_safe(column) for column in columns])
    for row in rows:
        writer.writerow([spreadsheet_safe(_cell(value)) for value in row])
    for sheet in extra_sheets or []:
        writer.writerow([])
        writer.writerow([spreadsheet_safe(sheet.get("name") or "关联明细")])
        if sheet.get("note"):
            writer.writerow([spreadsheet_safe(sheet["note"])])
        writer.writerow([spreadsheet_safe(column) for column in sheet.get("columns") or []])
        for row in sheet.get("rows") or []:
            writer.writerow([spreadsheet_safe(_cell(value)) for value in row])
    path.write_bytes("\ufeff".encode() + buffer.getvalue().encode("utf-8"))


def _excel_number_keeps(value: Decimal) -> bool:
    number = float(value)
    if not math.isfinite(number):
        return False
    original = format(value.normalize(), "f")
    recovered = format(Decimal(str(number)).normalize(), "f")
    return original == recovered


def _excel_cell(sheet, value):
    if isinstance(value, str):
        if len(value) > 32767 or ILLEGAL_CHARACTERS_RE.search(value):
            raise ValueError("结果包含 Excel 无法完整表示的字段值，请下载 CSV")
        cell = WriteOnlyCell(sheet, value=value)
        cell.data_type = "s"
        return cell
    if isinstance(value, Decimal):
        if not _excel_number_keeps(value):
            cell = WriteOnlyCell(sheet, value=format(value, "f"))
            cell.data_type = "s"
            return cell
        cell = WriteOnlyCell(sheet, value=float(value))
        places = max(0, -value.as_tuple().exponent)
        cell.number_format = "0" if places == 0 else "0." + ("0" * places)
        return cell
    if isinstance(value, datetime):
        cell = WriteOnlyCell(sheet, value=value)
        cell.number_format = "YYYY-MM-DD"
        return cell
    if isinstance(value, date):
        cell = WriteOnlyCell(sheet, value=value)
        cell.number_format = "YYYY-MM-DD"
        return cell
    if type(value) is int and not isinstance(value, bool) and abs(value) >= 10**15:
        return WriteOnlyCell(sheet, value=str(value))
    return value


def _sheet_title(name: str) -> str:
    cleaned = re.sub(r"[\[\]:*?/\\]", " ", name).strip() or "关联明细"
    return cleaned[:31]


def _text_decimal_columns(columns: list[str], rows: list[list]) -> list[str]:
    found = []
    seen = set()
    for row in rows:
        for name, value in zip(columns, row):
            if name in seen or not isinstance(value, Decimal) or _excel_number_keeps(value):
                continue
            seen.add(name)
            found.append(str(name))
    return found


def write_xlsx(path: Path, columns: list[str], rows: list[list], notes: list[tuple[str, str]],
               extra_sheets: list[dict] | None = None, *, main_sheet: str | None = None) -> None:
    notes = list(notes)
    text_columns = _text_decimal_columns(columns, rows)
    for extra in extra_sheets or []:
        text_columns.extend(
            f"{extra.get('name') or '关联明细'}.{name}"
            for name in _text_decimal_columns(extra.get("columns") or [], extra.get("rows") or [])
        )
    if text_columns:
        notes.append((
            "数值表示",
            "超出 Excel 数值精度的字段按原值文本保存，可与 CSV 对照，不能直接参与 Excel 数值汇总。涉及列：" + "、".join(text_columns),
        ))
    book = Workbook(write_only=True)
    notes_sheet = book.create_sheet("说明")
    notes_sheet.append(["项目", "内容"])
    for key, value in notes:
        notes_sheet.append([key, value])

    def cells(sheet, row):
        return [_excel_cell(sheet, value) for value in row]

    sheet_number = 1
    sheet = book.create_sheet(_sheet_title(main_sheet) if main_sheet else f"结果 {sheet_number}")
    sheet.append(cells(sheet, columns))
    for index, row in enumerate(rows):
        if index and index % XLSX_DATA_ROWS == 0:
            sheet = book.create_sheet(f"结果 {sheet_number + 1}")
            sheet_number += 1
            sheet.append(cells(sheet, columns))
        sheet.append(cells(sheet, row))
    for extra in extra_sheets or []:
        extra_sheet = book.create_sheet(_sheet_title(str(extra.get("name") or "关联明细")))
        if extra.get("note"):
            extra_sheet.append([extra["note"]])
        extra_columns = extra.get("columns") or []
        extra_sheet.append(cells(extra_sheet, extra_columns))
        for row in extra.get("rows") or []:
            extra_sheet.append(cells(extra_sheet, row))
    book.save(path)
