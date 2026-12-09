#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
stat_table_format - 统计表格式规范

版本: v1.0
创建日期: 2026-08-26

职责：
  承接「统计表格式规范」——统一统计表列名/行名样式、备注偏移、行间距，
  并提供多统计表的三种布局方式（分不同 sheet / 同一 sheet 横向铺开 / 同一 sheet 纵向铺开）。

核心规则（与知识库导出样式对齐）：
  - 表头行：蓝底 #4472C4 + 白字加粗（与 query_engine.export_unified_excel 一致）；
  - 列名（表头）统一格式；首行外的行名统一格式；正文保持统一行间距与单元格样式；
  - 备注偏移：若统计表上方存在备注说明，表格需从备注下方第四行开始展示
    （即备注占位行后空 3 行，表头位于备注末行之下第 4 行）；
  - 多表布局：强制用户三选一（分置不同 sheet / 同 sheet 横向间隔 3 空列 /
    同 sheet 纵向间隔 3 空行）。

接口速览：
  compute_table_header_row(remark_line_count, block_start=1)
  apply_table_style(...) / style_header_row(...) / style_row_labels(...)
  write_stat_tables(tables, layout, output_path, sheet_name)
  confirm_table_layout(non_interactive, default)
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Union

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

__version__ = '1.0.0'


# ============================================================
# 布局常量（强制用户三选一）
# ============================================================

LAYOUT_SEPARATE_SHEETS = 'separate_sheets'  # 选项一：分置于不同 sheet 页
LAYOUT_HORIZONTAL = 'horizontal'            # 选项二：同一 sheet 横向铺开
LAYOUT_VERTICAL = 'vertical'                # 选项三：同一 sheet 纵向铺开

LAYOUT_OPTIONS = [
    {'key': '1', 'layout': LAYOUT_SEPARATE_SHEETS, 'description': '分置不同 sheet 页'},
    {'key': '2', 'layout': LAYOUT_HORIZONTAL, 'description': '同一 sheet 横向铺开，表间间隔 3 个空白列'},
    {'key': '3', 'layout': LAYOUT_VERTICAL, 'description': '同一 sheet 纵向铺开，表间间隔 3 个空白行'},
]

# 表间间隔
BLANK_COLUMNS_BETWEEN_TABLES = 3  # 横向铺开：表与表之间间隔的空列数
BLANK_ROWS_BETWEEN_TABLES = 3     # 纵向铺开：表与表之间间隔的空行数
BLANK_ROWS_AFTER_REMARK = 3       # 备注占位行之后的空行数（表头位于备注下方第 4 行）

# 供外部/文档引用的"备注下方第四行"偏移量
TABLE_REMARK_OFFSET = 4

# 统计模块（口径描述区块 + 表格内容）不可分割
#   横向排列：模块间间隔 3 个空白列；纵向排列：模块间间隔 3 个空白行
STATS_MODULE_BLANK_COLUMNS = BLANK_COLUMNS_BETWEEN_TABLES
STATS_MODULE_BLANK_ROWS = BLANK_ROWS_BETWEEN_TABLES

# 汇总行标识与样式（需求：所有统计表强制加汇总行，清晰标识且与常规行视觉区分）
SUMMARY_LABEL = '合计'
SUMMARY_ROW_FONT = Font(bold=True, color='000000', size=11)
SUMMARY_ROW_FILL = PatternFill('solid', fgColor='DCE6F1')  # 浅蓝，与表头 #4472C4 同色系


# ============================================================
# 固定样式（与导出规范统一）
# ============================================================

HEADER_BG = '4472C4'
HEADER_FONT = Font(bold=True, color='FFFFFF', size=11)
HEADER_FILL = PatternFill('solid', fgColor=HEADER_BG)
HEADER_ALIGN = Alignment(horizontal='center', vertical='center')

ROW_LABEL_FONT = Font(bold=True, color='000000', size=11)
BODY_FONT = Font(color='000000', size=11)
BODY_ALIGN = Alignment(horizontal='left', vertical='center')
NUM_ALIGN = Alignment(horizontal='right', vertical='center')

_THIN = Side(style='thin', color='BFBFBF')
TABLE_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


# ============================================================
# 统计表结构
# ============================================================

@dataclass
class StatTable:
    """单张统计表

    字段说明:
      title: 表名（sheet 名或标注）；
      df: 表数据（首行为列名，后续行为行名+数值）；
      remark: 表上方备注（字符串或行列表），可为空；
      caption: 表题（可选，默认取 title）。
    """

    title: str
    df: pd.DataFrame
    remark: Optional[Union[str, List[str]]] = None
    caption: Optional[str] = None

    def remark_lines(self) -> List[str]:
        """将备注归一化为行列表（空备注返回 []）"""
        if not self.remark:
            return []
        if isinstance(self.remark, str):
            return [ln for ln in self.remark.splitlines() if ln.strip()]
        return [ln for ln in self.remark if str(ln).strip()]

    @property
    def display_title(self) -> str:
        return self.caption or self.title


def sanitize_sheet_name(name: str) -> str:
    """清洗 sheet 名（≤31 字符，禁止非法字符 [ ] : * ? / \\）"""
    for ch in r'[]:*?/\\':
        name = name.replace(ch, '_')
    return (name.strip() or '统计表')[:31]


# ============================================================
# 备注偏移计算
# ============================================================

def compute_table_header_row(remark_line_count: int, block_start: int = 1) -> int:
    """计算表头起始行

    规则：统计模块 = 备注（口径描述）+ 表格，二者紧挨不可分割。
    若表上方存在备注（占据 remark_line_count 行），表头紧接备注末行之后（无空行间隔）开始展示，
    即表头行号 = block_start + remark_line_count。

    参数:
      remark_line_count: 备注行数（无备注传 0）；
      block_start: 表块起始行（1 为基准）。

    返回:
      int: 表头所在行号（备注紧邻表头，无空行间隔）。
    """
    if remark_line_count < 0:
        raise ValueError(f'备注行数不能为负: {remark_line_count}')
    return block_start + remark_line_count


# ============================================================
# 样式应用
# ============================================================

def style_header_row(ws, header_row: int, n_cols: int, start_col: int = 1) -> None:
    """统一表头行样式（蓝底白字加粗 + 居中）

    start_col: 表块起始列（横向铺开时第二张及以后为偏移列号），
               使表头样式作用于 [start_col, start_col+n_cols) 而非固定从 1 开始。
    """
    for col in range(start_col, start_col + n_cols):
        cell = ws.cell(row=header_row, column=col)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = HEADER_ALIGN
        cell.border = TABLE_BORDER


def style_row_labels(ws, start_row: int, end_row: int, label_col: int = 1) -> None:
    """统一行名样式（首行除外，加粗左对齐）"""
    for row in range(start_row, end_row + 1):
        cell = ws.cell(row=row, column=label_col)
        cell.font = ROW_LABEL_FONT
        cell.alignment = BODY_ALIGN
        cell.border = TABLE_BORDER


def style_body(ws, start_row: int, end_row: int, n_cols: int,
               label_col: int = 1) -> None:
    """统一正文单元格样式（首行外所有行名+数据保持统一行间距与格式）

    label_col: 表块起始列（也是行名列），列循环作用于 [label_col, label_col+n_cols)。
    """
    for row in range(start_row, end_row + 1):
        for col in range(label_col, label_col + n_cols):
            cell = ws.cell(row=row, column=col)
            cell.font = BODY_FONT
            cell.border = TABLE_BORDER
            if col == label_col:
                cell.alignment = BODY_ALIGN
            else:
                cell.alignment = NUM_ALIGN


def style_summary_row(ws, row: int, n_cols: int, label_col: int = 1) -> None:
    """统一汇总行样式（加粗 + 浅蓝底 + 边框），与常规数据行视觉区分

    label_col: 表块起始列（也是行名列），列循环作用于 [label_col, label_col+n_cols)。
    """
    for col in range(label_col, label_col + n_cols):
        cell = ws.cell(row=row, column=col)
        cell.font = SUMMARY_ROW_FONT
        cell.fill = SUMMARY_ROW_FILL
        cell.border = TABLE_BORDER
        cell.alignment = BODY_ALIGN if col == label_col else NUM_ALIGN


def apply_table_style(ws, header_row: int, n_cols: int,
                      body_rows: int, label_col: int = 1,
                      summary_rows: Optional[List[int]] = None) -> None:
    """综合应用统计表样式（表头 + 行名 + 正文 + 汇总行）

    参数:
      summary_rows: 汇总行对应的绝对行号列表（若为 None，则按 label_col == SUMMARY_LABEL 自动识别）。
                    汇总行以加粗 + 浅蓝底 + 边框呈现，与常规数据行明确区分。
    """
    style_header_row(ws, header_row, n_cols, start_col=label_col)
    if body_rows > 0:
        body_start = header_row + 1
        body_end = header_row + body_rows
        style_row_labels(ws, body_start, body_end, label_col=label_col)
        style_body(ws, body_start, body_end, n_cols, label_col=label_col)
        # 汇总行：后置覆盖样式，确保加粗 + 浅蓝底生效
        if summary_rows:
            for r in summary_rows:
                style_summary_row(ws, r, n_cols, label_col=label_col)


def _write_remark(ws, lines: List[str], start_row: int, start_col: int) -> int:
    """写入备注行，返回备注占用行数（供后续表头偏移计算）"""
    for i, line in enumerate(lines):
        cell = ws.cell(row=start_row + i, column=start_col, value=line)
        cell.font = Font(italic=True, color='595959', size=10)
    return len(lines)


def _write_single_table(ws, table: StatTable, block_start_row: int,
                        start_col: int, forced_header_row: Optional[int] = None,
                        align_header: bool = False) -> tuple:
    """在指定起点写入单张统计表

    参数:
      ws: 目标工作表；
      table: 统计表；
      block_start_row: 表块起始行；
      start_col: 起始列；
      forced_header_row: 强制指定表头行（横向铺开时用于列对齐）；
      align_header: 是否按 forced_header_row 对齐表头。

    返回:
      tuple: (header_row, last_written_row)
    """
    remark_lines = table.remark_lines()
    df = table.df
    n_cols = len(df.columns)
    # 计算表头行
    if align_header and forced_header_row is not None:
        header_row = forced_header_row
    else:
        header_row = compute_table_header_row(len(remark_lines), block_start_row)

    # 写备注（起于表块起始行）
    _write_remark(ws, remark_lines, block_start_row, start_col)

    # 写表头
    for j, col in enumerate(df.columns):
        ws.cell(row=header_row, column=start_col + j, value=col)

    # 写正文（行名 + 数值）
    summary_rows = []
    for i, (_, row_data) in enumerate(df.iterrows()):
        r = header_row + 1 + i
        ws.cell(row=r, column=start_col, value=row_data.iloc[0])
        for j in range(1, n_cols):
            ws.cell(row=r, column=start_col + j, value=row_data.iloc[j])
        # 汇总行（首列标识 == SUMMARY_LABEL）单独记录，后续覆盖为加粗 + 浅蓝底样式
        if str(row_data.iloc[0]).strip() == SUMMARY_LABEL:
            summary_rows.append(r)

    apply_table_style(ws, header_row, n_cols, body_rows=len(df),
                      label_col=start_col, summary_rows=summary_rows)
    last_written = header_row + len(df)
    return header_row, last_written


# ============================================================
# 多表布局写入
# ============================================================

def _write_separate_sheets(wb, tables: List[StatTable]) -> None:
    """选项一：分置于不同 sheet 页"""
    for idx, table in enumerate(tables):
        ws = wb.create_sheet(sanitize_sheet_name(table.display_title))
        _write_single_table(ws, table, block_start_row=1, start_col=1)


def _write_horizontal(wb, tables: List[StatTable], sheet_name: str) -> None:
    """选项二：同一 sheet 横向铺开，表间间隔 3 个空白列

    统计模块 = 备注（口径描述）+ 表格，模块内备注紧贴表头（无空行），
    不同模块之间横向间隔 3 个空白列。
    """
    ws = wb.create_sheet(sanitize_sheet_name(sheet_name))
    # 所有表对齐同一表头行（取各表按自身备注计算出的表头行的最大值）
    header_rows = [compute_table_header_row(len(t.remark_lines()), 1) for t in tables]
    global_header_row = max(header_rows) if header_rows else 1
    col_cursor = 1
    for table in tables:
        n_cols = len(table.df.columns)
        # 备注底对齐到表头上方，保证"备注紧贴表格"（模块内无空行）
        remark_block_start = max(global_header_row - len(table.remark_lines()), 1)
        _write_single_table(ws, table, block_start_row=remark_block_start,
                            start_col=col_cursor,
                            forced_header_row=global_header_row, align_header=True)
        col_cursor += n_cols + BLANK_COLUMNS_BETWEEN_TABLES


def _write_vertical(wb, tables: List[StatTable], sheet_name: str) -> None:
    """选项三：同一 sheet 纵向铺开，表间间隔 3 个空白行

    统计模块 = 备注（口径描述）+ 表格，模块内备注紧贴表头（header = block_start + 备注行数，无空行）。
    不同模块之间纵向间隔 3 个空白行：next_block = last_data_row + BLANK_ROWS_BETWEEN_TABLES + 1。
    """
    ws = wb.create_sheet(sanitize_sheet_name(sheet_name))
    row_cursor = 1
    for table in tables:
        _, last_written = _write_single_table(
            ws, table, block_start_row=row_cursor, start_col=1,
        )
        row_cursor = last_written + BLANK_ROWS_BETWEEN_TABLES + 1


# ============================================================
# 统计表呈现统一化（v1.1：列宽自适应 + 数字格式，避免表头截断/科学计数法）
# ============================================================

def _disp_len(v) -> int:
    """按显示宽度估算字符串宽度：CJK/全角字符按 2，其余按 1。"""
    s = '' if v is None else str(v).replace('\n', '')
    return sum(2 if ord(ch) > 0x2E7F else 1 for ch in s)


def _is_blue_header(cell) -> bool:
    """判定单元格是否为表头蓝底（#4472C4）。"""
    try:
        rgb = cell.fill.start_color.rgb
        return bool(rgb) and '4472C4' in str(rgb)
    except Exception:
        return False


def _is_remark_cell(cell) -> bool:
    """判定单元格是否为口径描述备注行（斜体灰字），列宽计算应排除。"""
    try:
        return bool(cell.font and cell.font.italic)
    except Exception:
        return False


# 统计表数字格式（v1.2）：计数列整数，其余统计结果一律千分位符。
# 千分位符（含负数带圆括号、零值显示为 '-'）：
#   `_ * #,##0.00_ ;_ * -#,##0.00_ ;_ * "-"??_ ;_ @_`
NUM_FMT_THOUSAND = '_ * #,##0.00_ ;_ * -#,##0.00_ ;_ * "-"??_ ;_ @_'

# 计数列判定关键字（命中 → 整数）
_COUNT_KEYWORD = ('数量', '计数', '个数')

# 数值结果列判定关键字（命中 → 千分位符）。用于区分「统计结果列」与「维度/文本标签列」。
_NUMERIC_RESULT_KEYWORDS = (
    '万元', '亿元', '金额', '规模', '（元）', '占比', '比例', '变化', '增幅', '幅度', '收益率', '年化',
    '净值', '费率', '均值', '中位数', '标准差', '方差', '极差', '分位', '回撤', '波动',
    '评分', '值', '利率', '基点',
)


# 金额/规模形式字段判定关键字（用于通用导出汇总表/数据底稿：仅金额、规模类 → 千分位）
_AMOUNT_KEYWORDS = ('万元', '亿元', '金额', '规模', '（元）', '元计')


def num_fmt_for_export(header) -> str:
    """通用导出（汇总表/数据底稿）金额与规模字段的千分位规则（v1.10）。

    命中金额/规模形式关键字（万元/亿元/金额/规模/（元）/元计）→ 千分位符
    `_ * #,##0.00_ ;_ * -#,##0.00_ ;_ * "-"??_ ;_ @_`；其余数值列 → '0.00'。

    供 export_unified_excel 等所有导出统一调用，实现「金额、规模形式字段默认千分位」。
    注意：统计结果表（统计分布）中收益率/回撤/净值等结果列仍按 §7.9 由 _num_fmt_from_header 统一千分位。
    """
    h = str(header or '')
    if any(k in h for k in _AMOUNT_KEYWORDS):
        return NUM_FMT_THOUSAND
    return '0.00'


def _num_fmt_from_header(header) -> str:
    """依据表头文本推导数字格式（v1.2 千分位符统一化）。

    判定优先级：
      1. 含「数量/计数/个数」→ 计数列：整数 `#,##0`；
      2. 命中数值结果关键字（规模/占比/变化/万元/亿元/幅度/收益率/净值/分位等）
         → 统计结果列：千分位符 `_ * #,##0.00_ ;_ * -#,##0.00_ ;_ * "-"??_ ;_ @_`；
      3. 其余（维度标签 / 文本列）→ General。
    """
    h = str(header or '')
    if any(k in h for k in _COUNT_KEYWORD):
        return '#,##0'
    if any(k in h for k in _NUMERIC_RESULT_KEYWORDS):
        return NUM_FMT_THOUSAND
    return 'General'


def apply_stat_table_formatting(ws) -> None:
    """统一统计表呈现规范（水平/垂直/分sheet 三种布局均适用）：

      - 列宽自适应：按表头+数据行的最大显示宽度（中文计 2 宽），
        排除口径描述备注行，避免表头截断/重叠；
      - 数字格式（v1.2）：计数列整数 `#,##0`；其余统计结果列一律千分位符
        `_ * #,##0.00_ ;_ * -#,##0.00_ ;_ * "-"??_ ;_ @_`；维度标签列 General（避免科学计数法）；
      - 对齐：维度标签列左对齐、数值列右对齐。
    """
    # 定位各列表头行（首个蓝底单元格所在行）
    header_row_by_col = {}
    for r in range(1, ws.max_row + 1):
        for c in range(1, ws.max_column + 1):
            cell = ws.cell(row=r, column=c)
            if _is_blue_header(cell) and cell.value is not None:
                header_row_by_col.setdefault(c, r)

    for c in range(1, ws.max_column + 1):
        # 列宽：非备注单元格的最大显示宽
        max_w = 8
        for r in range(1, ws.max_row + 1):
            cell = ws.cell(row=r, column=c)
            if cell.value is None or _is_remark_cell(cell):
                continue
            w = _disp_len(cell.value)
            if w > max_w:
                max_w = w
        ws.column_dimensions[get_column_letter(c)].width = min(max(max_w + 2, 8), 40)

        header_row = header_row_by_col.get(c)
        if header_row is None:
            continue
        fmt = _num_fmt_from_header(ws.cell(row=header_row, column=c).value)
        is_dim = fmt == 'General'  # 维度标签列（无数字语义）
        for r in range(header_row + 1, ws.max_row + 1):
            cell = ws.cell(row=r, column=c)
            if cell.value is None:
                continue
            cell.number_format = fmt
            cell.alignment = BODY_ALIGN if is_dim else NUM_ALIGN


def write_stat_tables(tables: List[StatTable], layout: str,
                      output_path: str, sheet_name: str = '统计分析') -> str:
    """将多张统计表按指定布局写入 Excel

    参数:
      tables: 统计表列表（StatTable）;
      layout: LAYOUT_SEPARATE_SHEETS / LAYOUT_HORIZONTAL / LAYOUT_VERTICAL；
      output_path: 输出 xlsx 路径；
      sheet_name: 单 sheet 布局时的工作表名。

    返回:
      str: 实际写入的文件绝对路径。

    异常:
      ValueError: 布局非法 / 输出路径不以 .xlsx 结尾。
    """
    if layout not in (LAYOUT_SEPARATE_SHEETS, LAYOUT_HORIZONTAL, LAYOUT_VERTICAL):
        raise ValueError(f'非法布局: {layout!r}')
    if not str(output_path).lower().endswith('.xlsx'):
        raise ValueError(f'输出路径必须为 .xlsx: {output_path}')

    wb = Workbook()
    wb.remove(wb.active)  # 移除默认 sheet，避免空表

    if layout == LAYOUT_SEPARATE_SHEETS:
        _write_separate_sheets(wb, tables)
    elif layout == LAYOUT_HORIZONTAL:
        _write_horizontal(wb, tables, sheet_name)
    else:
        _write_vertical(wb, tables, sheet_name)

    # 统一呈现：列宽自适应 + 数字格式（所有 sheet 均应用）
    for ws in wb.worksheets:
        apply_stat_table_formatting(ws)

    out_path = str(Path(output_path).resolve())
    wb.save(out_path)
    return out_path


def merge_stat_tables_into(existing_path: str, tables: List[StatTable], layout: str,
                           sheet_name: str = '统计分布') -> str:
    """将统计表合并追加到已有导出工作簿（需求 4：统计结果与导出数据合并为单个 Excel）

    参数:
      existing_path: 已有导出工作簿路径（含标准 [声明页, 导出概览, 数据底稿] sheet）；
      tables: 统计表列表（StatTable）；
      layout: 多表布局（LAYOUT_SEPARATE_SHEETS / HORIZONTAL / VERTICAL）；
      sheet_name: 单 sheet 布局时的工作表名（默认 '统计分布'）。

    返回:
      str: 合并后的工作簿绝对路径（即 existing_path）。
    """
    from openpyxl import load_workbook

    if layout not in (LAYOUT_SEPARATE_SHEETS, LAYOUT_HORIZONTAL, LAYOUT_VERTICAL):
        raise ValueError(f'非法布局: {layout!r}')

    wb = load_workbook(existing_path)  # 保留原声明页/导出概览/数据底稿
    existing_sheets = set(wb.sheetnames)
    if layout == LAYOUT_SEPARATE_SHEETS:
        _write_separate_sheets(wb, tables)
    elif layout == LAYOUT_HORIZONTAL:
        _write_horizontal(wb, tables, sheet_name)
    else:
        _write_vertical(wb, tables, sheet_name)
    # 统一呈现：仅对本次新增的统计 sheet 应用，不触碰原有声明页/概览/数据底稿
    for ws in wb.worksheets:
        if ws.title not in existing_sheets:
            apply_stat_table_formatting(ws)
    wb.save(existing_path)
    return str(Path(existing_path).resolve())


# ============================================================
# 强制布局确认
# ============================================================

def confirm_table_layout(non_interactive: bool = False,
                         default: str = LAYOUT_SEPARATE_SHEETS,
                         logger=None) -> str:
    """强制多表布局选择

    在 TRAE 环境中，主 Agent 必须将 a/b/c 三种布局完整展示给用户，
    由用户明确选择以下之一：
      a) 分置于不同 sheet 页；
      b) 同一 sheet 横向铺开，表间间隔 3 个空白列；
      c) 同一 sheet 纵向铺开，表间间隔 3 个空白行。

    参数:
      non_interactive: 非交互模式；True 时读取 default 返回；
      default: 默认布局（LAYOUT_*）；
      logger: 日志记录器。

    返回:
      str: 用户确认的布局（LAYOUT_*）。
    """
    if logger:
        logger.info('【多统计表布局确认】请用户明确选择（a/b/c）：')
        for opt in LAYOUT_OPTIONS:
            logger.info(f'  [{opt["key"]}] {opt["description"]}')

    default_key = next((o['key'] for o in LAYOUT_OPTIONS if o['layout'] == default), '1')
    try:
        choice = input('  请输入布局选择（1/2/3，默认 ' + default_key + '）：').strip() or default_key
    except (EOFError, KeyboardInterrupt):
        choice = default_key

    mapped = {o['key']: o for o in LAYOUT_OPTIONS}
    opt = mapped.get(choice, mapped[default_key])
    layout = opt['layout']
    if logger:
        logger.info(f'布局确认完成: {layout}（{opt["description"]}）')
    return layout
