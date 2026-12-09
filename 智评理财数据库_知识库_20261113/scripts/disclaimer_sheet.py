# -*- coding: utf-8 -*-
"""
法律声明 sheet 共享模块
======================
所有业务数据导出生成的 Excel 文件，**第一个 sheet 必须是法律声明页**
（样式与内容以 scripts/声明页.xlsx 为唯一权威来源）。

对外 API：
- add_disclaimer_sheet(wb, template_path=None) -> Worksheet
    将「声明」sheet 插入目标工作簿的第一个位置。
    若已存在同名 sheet，先删除再重建（幂等，可在多次保存流程中重复调用）。
- save_workbook_with_disclaimer(wb, path, template_path=None) -> None
    插入法律声明后保存工作簿（保留原 PermissionError 提示）。
- add_disclaimer_to_file(path, template_path=None) -> None
    对已落盘的 Excel 文件重开、插入法律声明到第一个位置并重新保存
    （适用于 pandas ExcelWriter 直写等无法在写入前拦截的场景）。

实现要点：
- 运行时读取 声明页.xlsx 模板，跨工作簿逐组件复制单元格样式
  （font/border/fill/alignment/number_format/protection），
  避免 cell._style 直接赋值破坏共享样式表索引（openpyxl 兼容性问题）。
- 同步复制合并单元格、列宽、行高，保证与模板逐像素一致。
- 模板文件缺失时，回退到内置的声明内容与样式（与模板一致），
  保证任何环境下导出文件都带法律声明。
"""
import os

from copy import copy

# 统一 sheet 名称常量（与全库导出规范一致：声明页 / 导出概览 / 数据底稿）
# 详见 scripts/export_sheet_constants.py
from export_sheet_constants import (
    DISCLAIMER_SHEET_NAME,
    TEMPLATE_DISCLAIMER_SHEET_NAME as _TEMPLATE_SHEET_NAME,
)

# 模板文件路径（相对本模块所在目录）
_DEFAULT_TEMPLATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '声明页.xlsx')

# ============================================================
# 模板内容兜底（模板文件缺失时使用，与 声明页.xlsx 一致）
# ============================================================
_DISCLAIMER_TITLE = '法律声明'
_DISCLAIMER_TEXT = (
    '1.\t本报表为付费订阅资料，未经联信智评数字科技有限公司（本公司）同意，任何人不得将本报表（包括报表内的任何一部分数据）以任何形式提供给本公司指定接收客户以外的第三人，否则本公司有权追究其法律责任。\n'
    '2.\t本报表仅供本公司指定客户使用。本公司不因接收人收到本报表而视其为客户。\n'
    '3.\t本报表信息均获取自本公司认为准确、可靠的来源，但本公司不对该等信息的完整性和准确性附带任何形式的保证。本报表提供的所有数据信息均已在相关平台公开，本公司以客观中立的身份对数据信息进行收集整理，并对所有信息无任何倾向性说明。\n'
    '4.\t本报表仅供客户参考使用，所提供的数据不能构成参阅方作出某种决策的操作建议，本公司不对任何人因使用所提供数据而产生的后果承担责任。\n'
    '5.\t本报表不得视为联信智评对客户的任何担保承诺，对于报告导致的任何直接的或者间接的投资盈亏等后果，联信智评不承担任何责任。\n'
    '6.\t本报表版权归本公司所有，任何机构和个人未经本公司书面许可不得以任何形式翻版、复制、刊登、发表、篡改或引用等。\n'
    '7.\t本公司对所提供的数据拥有最终解释权，本公司未授权任何单位或个人对相关数据作任何解释或说明。'
)


def _template_path(template_path=None) -> str:
    """解析模板文件路径：显式传入 > 默认路径（模块同目录）"""
    return template_path or _DEFAULT_TEMPLATE_PATH


def add_disclaimer_sheet(wb, template_path=None):
    """将「声明」sheet 插入目标工作簿的第一个位置（幂等）。

    Args:
        wb: openpyxl.Workbook 目标工作簿
        template_path: 声明页.xlsx 模板路径（None 使用 scripts/声明页.xlsx）

    Returns:
        openpyxl.Worksheet: 新插入的声明 sheet
    """
    from openpyxl import load_workbook

    # 幂等：已存在同名 sheet 时先移除，避免 openpyxl 自动加后缀"1"
    if DISCLAIMER_SHEET_NAME in wb.sheetnames:
        del wb[DISCLAIMER_SHEET_NAME]

    # 优先从模板复制（保证与声明页.xlsx 样式一致）
    tpl_path = _template_path(template_path)
    if os.path.exists(tpl_path):
        try:
            twb = load_workbook(tpl_path, read_only=False, data_only=False)
            try:
                # 目标输出名统一为「声明页」，模板内部 sheet 名仍为「声明 」（含尾部空格），
                # 同时兼容两种命名，保证模板样式可被逐组件复制。
                for cand in (DISCLAIMER_SHEET_NAME, _TEMPLATE_SHEET_NAME):
                    if cand in twb.sheetnames:
                        return _copy_from_template(wb, twb[cand])
            finally:
                twb.close()
        except Exception:
            pass  # 模板加载失败时回退到内置内容

    # 兜底：内置内容 + 与模板一致的样式
    return _build_fallback_sheet(wb)


def _copy_from_template(wb, src_ws):
    """从模板 sheet 复制内容与样式到新工作簿第一个位置。"""
    ws = wb.create_sheet(title=DISCLAIMER_SHEET_NAME, index=0)

    # 列宽 / 行高
    for col_letter, dim in src_ws.column_dimensions.items():
        if dim.width is not None:
            ws.column_dimensions[col_letter].width = dim.width
        ws.column_dimensions[col_letter].hidden = dim.hidden
    for row_num, dim in src_ws.row_dimensions.items():
        if dim.height is not None:
            ws.row_dimensions[row_num].height = dim.height
        ws.row_dimensions[row_num].hidden = dim.hidden

    # 单元格内容 + 样式（组件级复制，跨工作簿安全）
    # 无条件复制全部单元格样式：模板"默认"单元格显式为宋体 11，
    # 若仅复制 has_style 单元格，未设置样式的单元格会保留目标工作簿
    # 默认字体（Calibri），与模板不一致。
    for row in src_ws.iter_rows():
        for src_cell in row:
            dst_cell = ws.cell(row=src_cell.row, column=src_cell.column)
            if src_cell.value is not None:
                dst_cell.value = src_cell.value
            dst_cell.font = copy(src_cell.font)
            dst_cell.border = copy(src_cell.border)
            dst_cell.fill = copy(src_cell.fill)
            dst_cell.alignment = copy(src_cell.alignment)
            dst_cell.number_format = src_cell.number_format
            dst_cell.protection = copy(src_cell.protection)

    # 合并单元格
    # 注意：不使用 ws.merge_cells()——openpyxl 合并时会用 MergedCell 替换区域内
    # 单元格，导致 C5/P5/P7/C23/P23 等边缘单元格的边框样式丢失。
    # 声明页.xlsx 的边框是逐单元格绘制的（边缘单元格各自带 medium 边框），
    # 因此直接向 merged_cells 注册区域，保留全部单元格样式，与模板完全一致。
    from openpyxl.worksheet.cell_range import CellRange
    for rng in src_ws.merged_cells.ranges:
        ws.merged_cells.add(CellRange(str(rng)))

    return ws


def _build_fallback_sheet(wb):
    """内置兜底：按声明页.xlsx 的样式与内容重建声明 sheet。"""
    from openpyxl.styles import Font, Border, Side, Alignment
    from openpyxl.worksheet.cell_range import CellRange

    ws = wb.create_sheet(title=DISCLAIMER_SHEET_NAME, index=0)

    medium = Side(style='medium')
    title_font = Font(name='黑体', size=24)
    body_font = Font(name='Times New Roman', size=14)
    blank_font = Font(name='宋体', size=11)

    def _no_border(cell):
        cell.font = blank_font
        cell.border = Border()

    # 行高（模板：3-33 行，除 4/23 为 19.5 外均为 18.75）
    for r in range(3, 34):
        ws.row_dimensions[r].height = 19.5 if r in (4, 23) else 18.75

    # 列宽（模板：A 列 8.875）
    ws.column_dimensions['A'].width = 8.875

    # 1) 逐单元格写入内容与边框（与模板一致：边框为逐单元格绘制）
    # 标题区 B5:P6
    ws['B5'].value = _DISCLAIMER_TITLE
    ws['B5'].font = title_font
    ws['B5'].alignment = Alignment(horizontal='center')
    ws['B5'].border = Border(left=medium, right=medium, top=medium)
    for col in range(3, 17):  # C5:O5 顶边框
        ws.cell(row=5, column=col).font = blank_font
        ws.cell(row=5, column=col).border = Border(top=medium)
    ws['P5'].font = blank_font
    ws['P5'].border = Border(right=medium, top=medium)
    for col in range(2, 17):  # 第 6 行：B6 左边框 / P6 右边框
        ws.cell(row=6, column=col).font = blank_font
        if col == 2:
            ws.cell(row=6, column=col).border = Border(left=medium)
        elif col == 16:
            ws.cell(row=6, column=col).border = Border(right=medium)
        else:
            ws.cell(row=6, column=col).border = Border()

    # 正文区 B7:P23
    ws['B7'].value = _DISCLAIMER_TEXT
    ws['B7'].font = body_font
    ws['B7'].alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)
    ws['B7'].border = Border(left=medium, right=medium, bottom=medium)
    for row in range(7, 23):
        if row != 7:  # B7 右边框已随正文单元格设置
            ws.cell(row=row, column=2).font = blank_font
            ws.cell(row=row, column=2).border = Border(left=medium)
        ws.cell(row=row, column=16).font = blank_font
        ws.cell(row=row, column=16).border = Border(right=medium)
    for col in range(2, 17):  # 第 23 行：B23 左+下 / C23:O23 下 / P23 右+下
        ws.cell(row=23, column=col).font = blank_font
        if col == 2:
            ws.cell(row=23, column=col).border = Border(left=medium, bottom=medium)
        elif col == 16:
            ws.cell(row=23, column=col).border = Border(right=medium, bottom=medium)
        else:
            ws.cell(row=23, column=col).border = Border(bottom=medium)

    # 顶部空白区（1-4 行）+ 右侧 Q/S 空白列 + 底部 24-33 空白行
    for r in range(1, 5):
        for c in range(1, 20):
            _no_border(ws.cell(row=r, column=c))
    for r in range(3, 34):
        for c in range(17, 20):
            ws.cell(row=r, column=c).font = body_font
    for r in range(24, 34):
        for c in range(2, 17):
            ws.cell(row=r, column=c).font = body_font

    # 2) 注册合并区域（不销毁边缘单元格样式）
    ws.merged_cells.add(CellRange('B5:P6'))
    ws.merged_cells.add(CellRange('B7:P23'))

    return ws


def save_workbook_with_disclaimer(wb, path, template_path=None) -> None:
    """插入法律声明后保存工作簿（保留原 PermissionError 提示）。"""
    add_disclaimer_sheet(wb, template_path=template_path)
    try:
        wb.save(path)
    except PermissionError:
        print(f'⚠️ 文件被占用，无法保存: {path}')
        print('  请关闭 Excel 后重试，或更改输出路径。')
        raise


def add_disclaimer_to_file(path, template_path=None) -> None:
    """对已落盘的 Excel 文件重开、插入法律声明到第一个位置并重新保存。"""
    from openpyxl import load_workbook
    wb = load_workbook(path)
    try:
        add_disclaimer_sheet(wb, template_path=template_path)
        try:
            wb.save(path)
        except PermissionError:
            print(f'⚠️ 文件被占用，无法保存: {path}')
            print('  请关闭 Excel 后重试，或更改输出路径。')
            raise
    finally:
        wb.close()
