#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
version_compat - Python / pandas 版本动态适配模块

版本: v1.0
创建日期: 2026-08-04

背景：
  pandas 3.0+ 将默认字符串列 dtype 从 'object' 改为 'str'，
  导致历史代码中 `df[col].dtype == 'object'` 判定失效，
  进而使按 main_flag 去重、JSON 数值转换等分支逻辑误入歧途。

核心能力（DeepSeek 智能体 Python 版本动态适配）：
  1. 版本检测：get_pandas_version() / is_pandas_3_plus()
  2. dtype 兼容判定：is_string_like_dtype(series)
     —— 统一识别 pandas <3.0 'object' 与 pandas 3.0+ 'str' / 'string' 字符串列
  3. 分支逻辑入口：as_string_view(series)
     —— 为不同 pandas 版本提供一致的字符串视图，便于 .map / .str 访问器

设计约束：
  - 零外部依赖（仅 pandas / 标准库）
  - 可被任意 scripts/ 模块直接导入，不依赖 kb_path
  - 纯函数，无副作用，可独立单元测试

使用示例：
    from version_compat import is_string_like_dtype
    if is_string_like_dtype(df[main_flag_col]):
        df['_sort'] = df[main_flag_col].map({'是': 1, '否': 0}).fillna(0)
    else:
        df['_sort'] = pd.to_numeric(df[main_flag_col], errors='coerce').fillna(0)
"""

__version__ = '1.0.0'

from typing import Tuple

import pandas as pd


# ============================================================
# 版本检测
# ============================================================

def get_pandas_version() -> Tuple[int, int, int]:
    """获取 pandas 主版本号 (major, minor, patch)

    Returns:
        如 (3, 0, 1) / (2, 2, 3) / (1, 5, 3)
    """
    parts = pd.__version__.split('.')
    nums = []
    for p in parts[:3]:
        # 处理 '0rc1' / '0dev' 等后缀
        digits = ''
        for ch in p:
            if ch.isdigit():
                digits += ch
            else:
                break
        nums.append(int(digits) if digits else 0)
    while len(nums) < 3:
        nums.append(0)
    return (nums[0], nums[1], nums[2])


def is_pandas_3_plus() -> bool:
    """是否 pandas >= 3.0（字符串列 dtype 改为 'str' 的版本分水岭）"""
    major, _, _ = get_pandas_version()
    return major >= 3


# ============================================================
# dtype 兼容判定
# ============================================================

# pandas 3.0+ 字符串类 dtype 名称集合
_PANDAS_3_STRING_DTYPES = {'str', 'string'}

# pandas <3.0 字符串类 dtype 名称集合
_PANDAS_2_STRING_DTYPES = {'object'}


def is_string_like_dtype(series: pd.Series) -> bool:
    """判断 Series 是否为字符串类 dtype（跨 pandas 版本兼容）

    pandas <3.0：字符串列 dtype == 'object'
    pandas 3.0+：字符串列 dtype 为 'str' / 'string'
                 （'object' 仍可能存在但不再代表默认字符串列）

    本函数统一识别两版字符串列，作为 `series.dtype == 'object'` 的
    跨版本安全替换。

    Args:
        series: pandas Series

    Returns:
        True 若该列为字符串类（'object' / 'str' / 'string'）
    """
    if series is None:
        return False
    try:
        dtype_name = str(series.dtype)
    except Exception:
        return False

    # pandas.api.types.is_string_dtype 在两版均能识别 'object' / 'string'
    # 但对 'str'（pandas 3.0+ 默认）需补充判断
    try:
        if pd.api.types.is_string_dtype(series):
            return True
    except Exception:
        pass

    # 补充：pandas 3.0+ 'str' dtype（is_string_dtype 在部分 3.0.x 早期版本可能不识别）
    if dtype_name in _PANDAS_3_STRING_DTYPES:
        return True

    # pandas <3.0 'object' 列（is_string_dtype 已覆盖，此处兜底）
    if dtype_name in _PANDAS_2_STRING_DTYPES:
        return True

    return False


def as_string_view(series: pd.Series) -> pd.Series:
    """将 Series 转为统一的字符串视图（跨版本一致）

    用于 .map({'是': 1, '否': 0}) 等字符串操作前的统一前置转换。
    pandas 3.0+ 的 'str' dtype 对 .map 支持与 'object' 一致，
    但部分第三方代码假设 'object'，本函数提供兼容入口。

    Args:
        series: 原始 Series（任意 dtype）

    Returns:
        字符串型 Series（astype(str)）
    """
    if series is None:
        return series
    try:
        return series.astype(str)
    except Exception:
        return series


# ============================================================
# 便捷别名（便于历史代码 drop-in 替换）
# ============================================================

# 替换 `df[col].dtype == 'object'` 的语义等价函数
def is_object_like_string_dtype(series: pd.Series) -> bool:
    """is_string_like_dtype 的语义别名（兼容历史命名习惯）

    用法：
        # 旧代码：
        if df[col].dtype == 'object':
            ...
        # 新代码：
        from version_compat import is_object_like_string_dtype
        if is_object_like_string_dtype(df[col]):
            ...
    """
    return is_string_like_dtype(series)
