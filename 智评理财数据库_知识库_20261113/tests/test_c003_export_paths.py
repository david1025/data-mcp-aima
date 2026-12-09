#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""C-003: export_confirmation 与 path_manager 的路径契约最小测试。"""

import os
import sys
import unittest

_SCRIPTS_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', 'scripts',
)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import export_confirmation as ec
import path_manager


class TestC003ExportPathContracts(unittest.TestCase):
    """C-003: 路径权威收口前的最小 RED 契约。"""

    def test_build_export_paths_default_root_matches_path_manager(self):
        """默认根目录应与 path_manager 的 exports/ 口径一致。"""
        export_name = 'C003默认根目录'
        timestamp = '20260731_120000'

        paths = ec.build_export_paths(export_name, timestamp=timestamp)

        expected_output_dir = os.path.join(
            path_manager.get_default_export_root(), export_name,
        )
        self.assertEqual(paths['output_dir'], expected_output_dir)

    def test_build_export_paths_default_files_follow_path_manager_resolution(self):
        """默认文件路径应由 path_manager 的解析口径统一产生。"""
        export_name = 'C003路径分叉'
        timestamp = '20260731_120001'

        paths = ec.build_export_paths(export_name, timestamp=timestamp)

        self.assertEqual(
            paths['export_xlsx'],
            path_manager.resolve_export_path(
                export_name,
                f'{export_name}_导出_{timestamp}.xlsx',
            ),
        )
        self.assertEqual(
            paths['check_md'],
            path_manager.resolve_check_path(
                export_name,
                f'{export_name}_检查_{timestamp}.md',
            ),
        )
        self.assertEqual(
            paths['overview_md'],
            path_manager.resolve_export_path(
                export_name,
                f'{export_name}_导出_{timestamp}_概览.md',
            ),
        )
        self.assertEqual(
            paths['requirement_doc'],
            path_manager.resolve_export_path(
                export_name,
                f'{export_name}_数据要求说明.md',
            ),
        )

    def test_confirm_export_name_and_paths_non_interactive_keeps_compat_keys_but_forwards_to_path_manager(self):
        """旧接口保留返回键名，但默认路径口径应兼容转发到 path_manager。"""
        export_name = 'C003兼容转发'

        paths = ec.confirm_export_name_and_paths(
            default_name=export_name,
            interactive=False,
        )

        self.assertSetEqual(
            set(paths.keys()),
            {
                'export_name',
                'output_dir',
                'export_xlsx',
                'check_md',
                'check_xlsx',
                'overview_md',
                'requirement_doc',
                'timestamp',
            },
        )
        self.assertTrue(
            paths['output_dir'].startswith(path_manager.get_default_export_root()),
        )


if __name__ == '__main__':
    unittest.main()
