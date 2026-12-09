#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
basic_info_fields_runtime - basic_info_fields 权威运行时接入层

职责：
  通过固定文件路径加载 `2、业务数据导出/基础产品信息/basic_info_fields.py`，
  为 scripts/ 下的共享模块提供稳定、可复用的专题能力接入壳层。
"""

from __future__ import annotations

import importlib.util
import os
import sys
from types import ModuleType
from typing import Any


_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BASIC_INFO_FIELDS_FILE = os.path.join(
    _THIS_DIR,
    "basic_info_fields.py",
)
_MODULE_NAME = "_basic_info_fields_authority"


def load_basic_info_fields_module() -> ModuleType:
    """加载并缓存 basic_info_fields 权威模块。"""
    existing = sys.modules.get(_MODULE_NAME)
    if existing is not None:
        return existing

    spec = importlib.util.spec_from_file_location(_MODULE_NAME, _BASIC_INFO_FIELDS_FILE)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法加载 basic_info_fields: {_BASIC_INFO_FIELDS_FILE}")

    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(_MODULE_NAME, module)
    spec.loader.exec_module(module)
    return module


def resolve_field_alias(user_input: str) -> str:
    module = load_basic_info_fields_module()
    return module.resolve_field_alias(user_input)


def get_ambiguous_candidates(user_input: str):
    module = load_basic_info_fields_module()
    return module.get_ambiguous_candidates(user_input)


def build_filter_sql_conditions(field_filters: dict):
    module = load_basic_info_fields_module()
    return module.build_filter_sql_conditions(field_filters)


def apply_field_filters_dataframe(df: Any, field_filters: dict):
    module = load_basic_info_fields_module()
    return module.apply_field_filters_dataframe(df, field_filters)
