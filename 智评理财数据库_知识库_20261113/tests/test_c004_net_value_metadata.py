#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import sys
import unittest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NET_VALUE_DIR = os.path.join(PROJECT_ROOT, '2、业务数据导出', '净值数据')
BASIC_INFO_DIR = os.path.join(PROJECT_ROOT, '2、业务数据导出', '基础产品信息')

for path in (PROJECT_ROOT, NET_VALUE_DIR, BASIC_INFO_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from scripts import kb_path  # noqa: F401,E402
import export_net_value  # noqa: E402
from basic_info_fields import DEFAULT_BASIC_FIELDS_ORDER, DEFAULT_BASIC_RENAME_MAP  # noqa: E402


class TestC004NetValueMetadataAuthority(unittest.TestCase):
    def test_base_info_fields_reuse_authority_constant(self):
        self.assertIs(export_net_value.BASE_INFO_FIELDS, DEFAULT_BASIC_FIELDS_ORDER)

    def test_base_rename_map_reuses_authority_constant(self):
        self.assertIs(export_net_value.RENAME_MAP_BASE, DEFAULT_BASIC_RENAME_MAP)

    def test_final_col_order_still_appends_net_value_fields(self):
        self.assertEqual(
            export_net_value.FINAL_COL_ORDER,
            list(DEFAULT_BASIC_FIELDS_ORDER) + export_net_value.NET_WORTH_FIELDS,
        )
