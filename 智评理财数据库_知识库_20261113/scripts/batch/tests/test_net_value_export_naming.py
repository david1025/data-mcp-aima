# -*- coding: utf-8 -*-
"""测试净值导出命名/健壮性修复（v5.1）

背景：
  - scripts/batch/adapters/net_value.py 缺 `import os`，导出成功后调用 os.path 抛
    `NameError: name 'os' is not defined`（文件其实已正常产出，仅末端展示崩溃）；
  - 原实现用 `任务主题[:15] + 时间戳` 作为 export_name，经 export_net_value_snapshot
    走交互式「项目名称确认」（规范38），覆盖用户确认的项目名/文件名，并在日期文件夹下
    多套一层文件夹。

修复：
  - 补 `import os`；export_name 改用 `_resolve_export_name(task)`（遵循用户确认的
    「导出文件和检查文件名称/导出项目名称」）；
  - export_net_value_snapshot 新增 `use_project_name` 参数（默认 True 保持旧行为），
    批量适配器传 False，直接落到 output_dir，不再嵌套、不再交互式确认。

本测试以源码级断言锁定上述契约（与仓库既有 source 断言风格一致，
避免在单测中触发真实 DB 取数）。
"""
import os
import unittest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BATCH_DIR = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.dirname(_BATCH_DIR)

_NET_VALUE_ADAPTER = os.path.join(_SCRIPTS_DIR, 'batch', 'adapters', 'net_value.py')
_EXPORT_NET_VALUE = os.path.join(_SCRIPTS_DIR, 'export_net_value.py')


def _read(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


class TestNetValueExportNaming(unittest.TestCase):

    def test_201_adapter_imports_os(self):
        src = _read(_NET_VALUE_ADAPTER)
        self.assertIn('import os', src)
        self.assertIn('os.path.exists', src)

    def test_202_adapter_uses_confirmed_export_name(self):
        src = _read(_NET_VALUE_ADAPTER)
        self.assertIn('_resolve_export_name(task)', src)
        self.assertNotIn('[:15]', src, '净值导出不应再按任务主题截断命名')

    def test_203_adapter_disables_project_folder(self):
        src = _read(_NET_VALUE_ADAPTER)
        self.assertIn('use_project_name=False', src)

    def test_204_snapshot_has_backward_compatible_param(self):
        src = _read(_EXPORT_NET_VALUE)
        self.assertIn('use_project_name=True', src)
        self.assertIn('project_name=export_name if use_project_name else None', src)

    def test_205_snapshot_has_main_flag_only_param(self):
        src = _read(_EXPORT_NET_VALUE)
        self.assertIn('main_flag_only=False', src)
        self.assertIn('main_flag_only', src)

    def test_206_adapter_passes_main_flag_only(self):
        src = _read(_NET_VALUE_ADAPTER)
        self.assertIn('main_flag_only=main_flag_only', src)
        self.assertIn('子产品粒度', src)

    def test_207_utils_has_net_value_counts(self):
        src = _read(os.path.join(_SCRIPTS_DIR, 'net_value_utils.py'))
        self.assertIn('def query_net_value_counts(', src)
        self.assertIn('nv_count', src)
        self.assertIn('rev_count', src)

    def test_208_snapshot_attaches_count_fields(self):
        src = _read(_EXPORT_NET_VALUE)
        self.assertIn('query_net_value_counts', src)
        self.assertIn("'净值数量'", src)
        self.assertIn("'万份收益数量'", src)


if __name__ == '__main__':
    unittest.main(verbosity=2)
