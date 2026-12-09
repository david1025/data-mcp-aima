# -*- coding: utf-8 -*-
"""
导出 Excel sheet 名称统一常量（共享模块）
==========================================
所有业务主题导出的 Excel 文件，统一使用以下 sheet 名称与固定顺序：

  1. 声明页    —— 法律声明（第 0 位，必须最前）
  2. 导出概览  —— 本次任务概览（第 1 位）
  3. 数据底稿  —— 主数据底稿（第 2 位，为导出的核心数据）
  4. 其他参考/明细 sheet —— 追加在其后（如 ES_* / MySQL_原始）

后续任何新增导出模块都应使用本模块常量，禁止硬编码 sheet 名称字符串，
以保证所有导出文件结构一致，检查/合并/重导等下游模块可统一识别。
"""
from typing import List, Optional, Union

# 新统一 sheet 名称
DISCLAIMER_SHEET_NAME = '声明页'
OVERVIEW_SHEET_NAME = '导出概览'
MAIN_DATA_SHEET_NAME = '数据底稿'

# 底层逻辑文档中约定的一份「声明页」模板，其内部 sheet 名仍为『声明 』（含尾部空格），
# 用于运行时逐组件拷贝样式。这里保留旧名以兼容模板匹配。
TEMPLATE_DISCLAIMER_SHEET_NAME = '声明 '

# 历史/主题旧 sheet 名（向后兼容：老导出文件仍使用这些名称，读取端需能识别）
LEGACY_MAIN_DATA_SHEET_NAMES: tuple = ('主汇总表', '评价结果', '查询结果')

# 全部被识别为主数据底稿的 sheet 名（新统一名 + 历史旧名）
MAIN_DATA_SHEET_NAMES: tuple = (MAIN_DATA_SHEET_NAME,) + LEGACY_MAIN_DATA_SHEET_NAMES


def is_main_data_sheet(sheet_name: str) -> bool:
    """判断指定 sheet 名是否属于主数据底稿（含新名与历史旧名）。"""
    return sheet_name in MAIN_DATA_SHEET_NAMES


def find_main_data_sheet(sheet_names: Union[List[str], object]) -> Optional[str]:
    """在给定 sheet 名称集合中识别主数据底稿 sheet 名。

    优先返回新统一名称「数据底稿」；若文件为旧版本则回退到历史旧名，
    保证导出名变化后，下游读取端（检查/合并/重导/补充计算）无需改动即可兼容新旧文件。

    Args:
        sheet_names: 可迭代的 sheet 名称序列（如 openpyxl.workbook.sheetnames /
            pandas.ExcelFile.sheet_names）。

    Returns:
        匹配到的主数据 sheet 名；未匹配返回 None。
    """
    if sheet_names is None:
        return None
    names = list(sheet_names)
    for candidate in (MAIN_DATA_SHEET_NAME,) + LEGACY_MAIN_DATA_SHEET_NAMES:
        if candidate in names:
            return candidate
    return None
