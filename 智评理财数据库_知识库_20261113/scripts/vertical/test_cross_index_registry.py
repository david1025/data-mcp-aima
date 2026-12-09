#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_cross_index_registry - 横纵交叉索引注册器单元测试

版本: v1.0.0
创建日期: 2026-07-24

覆盖场景：
  1. 默认注册表验证（预置主题和专项）
  2. 新增横向主题自动关联纵向专项
  3. 新增纵向专项自动关联横向主题
  4. 自动生成标注文本
  5. 自动生成引用表
  6. 一致性验证
  7. 边界条件与异常处理
"""

import importlib.util
import os
import sys
import unittest

# 统一引导
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_THIS_DIR)  # scripts/ 目录（统一代码根）
_SCRIPTS_DIR = _KB_ROOT
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

_LOCAL_MODULE_FILES = {
    'cross_index_registry': ('vertical', 'cross_index_registry.py'),
}


def _load_local_module(module_name: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing
    module_parts = _LOCAL_MODULE_FILES.get(module_name)
    if module_parts is None:
        raise ImportError(f'未登记本地模块: {module_name}')
    module_path = os.path.join(_KB_ROOT, *module_parts)
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载本地模块 {module_name}: {module_path}')
    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


cross_index_registry = _load_local_module('cross_index_registry')

from cross_index_registry import (
    register_topic, register_specialty, link,
    generate_topic_annotation, generate_specialty_section,
    export_cross_reference_table, validate,
    get_specialties_for_topic, get_topics_for_specialty,
    get_all_topics, get_all_specialties, get_all_cross_refs,
    _reset, _init_default_registry,
    HorizontalTopic, VerticalSpecialty, CrossReference,
)


class TestDefaultRegistry(unittest.TestCase):
    """测试默认注册表（预置内容）"""

    def setUp(self):
        _reset()
        _init_default_registry()

    def test_default_topics_count(self):
        """验证：默认注册 25 个横向主题（全部已开发，含 2026-08/09 新增的投资范围、每日评价结果、非标资产、产品系列、业绩比较基准、产品选择、净值计算指标衍生字段、逐日序列展示，2026-09-22 新增的产品标签，2026-09-23 新增的浮动费率，2026-09-24 新增的指定产品导出，及 2026-11-02 新增的产品机构）"""
        topics = get_all_topics()
        self.assertEqual(len(topics), 25)

    def test_default_specialties_count(self):
        """验证：默认注册 6 个纵向专项（v2.1.6 新增"分年份表追溯方式"）"""
        specialties = get_all_specialties()
        self.assertEqual(len(specialties), 6)

    def test_default_cross_refs_exist(self):
        """验证：默认存在交叉引用"""
        refs = get_all_cross_refs()
        self.assertGreater(len(refs), 8)  # 货架4+净值4+预留6×2=12

    def test_default_validation_passes(self):
        """验证：默认注册表一致性检查通过"""
        passed, issues = validate()
        self.assertTrue(passed, f'一致性检查失败: {issues}')

    def test_shelf_data_has_4_specialties(self):
        """验证：货架数据关联4个纵向专项"""
        specs = get_specialties_for_topic('shelf_data')
        self.assertEqual(len(specs), 4)

    def test_net_value_has_4_specialties(self):
        """验证：净值数据关联 5 个纵向专项（v2.1.6 新增分年份表追溯方式）"""
        specs = get_specialties_for_topic('net_value')
        self.assertEqual(len(specs), 5)

    def test_confirmation_items_has_topics(self):
        """验证：互动确认项关联多个横向主题"""
        topics = get_topics_for_specialty('confirmation_items')
        self.assertGreaterEqual(len(topics), 8)  # 全部主题都有确认项


class TestRegisterNewTopic(unittest.TestCase):
    """测试新增横向业务主题"""

    def setUp(self):
        _reset()
        _init_default_registry()

    def test_register_new_topic(self):
        """正常：注册新横向主题"""
        topic = register_topic(
            'new_theme', '新主题',
            '2、业务数据导出/新主题',
            '新主题导出底层逻辑.md',
            status='developed',
            description='测试新主题',
        )
        self.assertEqual(topic.topic_id, 'new_theme')
        self.assertEqual(topic.name, '新主题')
        self.assertIn('new_theme', [t.topic_id for t in get_all_topics()])

    def test_register_duplicate_topic_raises(self):
        """边界：重复注册抛出 ValueError"""
        with self.assertRaises(ValueError):
            register_topic('shelf_data', '货架数据', '', '')

    def test_new_topic_auto_link_to_specialty(self):
        """核心：新主题关联纵向专项后，纵向索引自动包含引用"""
        # 注册新主题
        register_topic(
            'new_theme', '新主题',
            '2、业务数据导出/新主题',
            '新主题导出底层逻辑.md',
            status='developed',
        )
        # 关联到互动确认项
        link('new_theme', 'confirmation_items', '§5', '新主题确认选项：3项')

        # 验证：纵向专项自动包含新主题
        topics = get_topics_for_specialty('confirmation_items')
        topic_ids = [t.topic_id for t in topics]
        self.assertIn('new_theme', topic_ids)

        # 验证：新主题自动包含纵向专项
        specs = get_specialties_for_topic('new_theme')
        spec_ids = [s.specialty_id for s in specs]
        self.assertIn('confirmation_items', spec_ids)

    def test_new_topic_auto_generate_annotation(self):
        """核心：新主题自动生成纵向标注文本"""
        register_topic(
            'new_theme', '新主题',
            '2、业务数据导出/新主题',
            '新主题导出底层逻辑.md',
            status='developed',
        )
        link('new_theme', 'confirmation_items', '§5', '新主题确认选项')
        link('new_theme', 'data_source', '§2', '新数据源')

        annotation = generate_topic_annotation('new_theme')
        self.assertIn('互动确认项', annotation)
        self.assertIn('数据源与查询引擎', annotation)
        self.assertIn('横纵交叉索引总览', annotation)
        self.assertIn('互动确认项_纵向索引.md', annotation)

    def test_new_topic_auto_generate_specialty_section(self):
        """核心：新主题自动出现在纵向索引的引用表中"""
        register_topic(
            'new_theme', '新主题',
            '2、业务数据导出/新主题',
            '新主题导出底层逻辑.md',
            status='developed',
        )
        link('new_theme', 'confirmation_items', '§5', '新主题确认选项：3项')

        section = generate_specialty_section('confirmation_items')
        self.assertIn('新主题', section)
        self.assertIn('新主题导出底层逻辑.md', section)
        self.assertIn('新主题确认选项：3项', section)

    def test_new_topic_validation_warns_if_no_link(self):
        """边界：已开发主题未关联纵向专项时验证告警"""
        register_topic(
            'orphan_theme', '孤儿主题',
            '2、业务数据导出/孤儿主题',
            '孤儿主题导出底层逻辑.md',
            status='developed',
        )
        passed, issues = validate()
        self.assertFalse(passed)
        self.assertTrue(any('orphan_theme' in i for i in issues))

    def test_reserved_topic_no_link_ok(self):
        """边界：预留主题未关联纵向专项不告警"""
        register_topic(
            'reserved_theme', '预留主题',
            '2、业务数据导出/预留主题',
            '预留主题导出底层逻辑.md',
            status='reserved',
        )
        passed, issues = validate()
        # 预留主题不要求关联
        self.assertTrue(passed, f'预留主题不应告警: {issues}')


class TestRegisterNewSpecialty(unittest.TestCase):
    """测试新增纵向专项内容"""

    def setUp(self):
        _reset()
        _init_default_registry()

    def test_register_new_specialty(self):
        """正常：注册新纵向专项"""
        spec = register_specialty(
            'new_specialty', '新专项',
            '新专项_纵向索引.md',
            '测试新专项',
        )
        self.assertEqual(spec.specialty_id, 'new_specialty')
        self.assertIn('new_specialty', [s.specialty_id for s in get_all_specialties()])

    def test_register_duplicate_specialty_raises(self):
        """边界：重复注册抛出 ValueError"""
        with self.assertRaises(ValueError):
            register_specialty('confirmation_items', '互动确认项', '')

    def test_new_specialty_auto_link_to_topic(self):
        """核心：新纵向专项关联横向主题后，横向标注自动更新"""
        register_specialty(
            'new_specialty', '新专项',
            '新专项_纵向索引.md',
        )
        link('shelf_data', 'new_specialty', '§12', '新专项在货架数据中的内容')

        # 验证：货架数据的纵向属性自动包含新专项
        specs = get_specialties_for_topic('shelf_data')
        spec_names = [s.name for s in specs]
        self.assertIn('新专项', spec_names)

        # 验证：标注文本自动包含新专项
        annotation = generate_topic_annotation('shelf_data')
        self.assertIn('新专项', annotation)

    def test_new_specialty_auto_generate_section(self):
        """核心：新纵向专项自动生成引用表"""
        register_specialty(
            'new_specialty', '新专项',
            '新专项_纵向索引.md',
        )
        link('shelf_data', 'new_specialty', '§12', '货架数据中的新专项内容')
        link('net_value', 'new_specialty', '§8', '净值数据中的新专项内容')

        section = generate_specialty_section('new_specialty')
        self.assertIn('货架数据', section)
        self.assertIn('净值数据', section)
        self.assertIn('货架数据导出底层逻辑.md', section)
        self.assertIn('净值数据导出底层逻辑.md', section)


class TestAutoGeneration(unittest.TestCase):
    """测试自动生成功能"""

    def setUp(self):
        _reset()
        _init_default_registry()

    def test_generate_shelf_data_annotation(self):
        """验证：货架数据标注文本包含4个纵向专项"""
        annotation = generate_topic_annotation('shelf_data')
        self.assertIn('互动确认项', annotation)
        self.assertIn('字段映射与翻译', annotation)
        self.assertIn('检查规则体系', annotation)
        self.assertIn('数据源与查询引擎', annotation)

    def test_generate_confirmation_items_section(self):
        """验证：互动确认项引用表包含全部主题"""
        section = generate_specialty_section('confirmation_items')
        self.assertIn('货架数据', section)
        self.assertIn('净值数据', section)

    def test_export_cross_reference_table(self):
        """验证：完整交叉索引表生成"""
        table = export_cross_reference_table()
        self.assertIn('货架数据', table)
        self.assertIn('净值数据', table)
        self.assertIn('互动确认项', table)
        self.assertIn('字段映射与翻译', table)
        self.assertIn('✅', table)  # 已开发标记

    def test_annotation_for_unlinked_topic(self):
        """边界：无纵向关联的主题返回空标注"""
        register_topic('lone', '孤立主题', '', '', status='reserved')
        annotation = generate_topic_annotation('lone')
        self.assertEqual(annotation, '')

    def test_section_for_unlinked_specialty(self):
        """边界：无横向关联的专项返回空引用表"""
        register_specialty('lone_spec', '孤立专项', '')
        section = generate_specialty_section('lone_spec')
        self.assertEqual(section, '')


class TestLinkUpdate(unittest.TestCase):
    """测试关联更新"""

    def setUp(self):
        _reset()
        _init_default_registry()

    def test_link_update_existing(self):
        """正常：重复 link 同一对会更新而非新增"""
        original_count = len(get_all_cross_refs())
        link('shelf_data', 'confirmation_items', '§99', '更新后的描述')
        new_count = len(get_all_cross_refs())
        self.assertEqual(original_count, new_count)  # 数量不变

        # 验证内容已更新
        specs = get_specialties_for_topic('shelf_data')
        refs = [r for r in get_all_cross_refs()
                if r.topic_id == 'shelf_data' and r.specialty_id == 'confirmation_items']
        self.assertEqual(refs[0].section, '§99')
        self.assertEqual(refs[0].description, '更新后的描述')

    def test_link_unregistered_topic_raises(self):
        """边界：关联未注册主题抛出 ValueError"""
        with self.assertRaises(ValueError):
            link('nonexistent', 'confirmation_items')

    def test_link_unregistered_specialty_raises(self):
        """边界：关联未注册专项抛出 ValueError"""
        with self.assertRaises(ValueError):
            link('shelf_data', 'nonexistent')


class TestEndToEndNewTopic(unittest.TestCase):
    """端到端测试：模拟新增主题的完整流程"""

    def setUp(self):
        _reset()
        _init_default_registry()

    def test_full_new_topic_workflow(self):
        """端到端：注册新主题 -> 关联专项 -> 生成标注 -> 生成引用 -> 验证"""
        # Step 1: 注册新主题
        register_topic(
            'performance_data', '业绩表现数据',
            '2、业务数据导出/业绩表现数据',
            '业绩表现数据导出底层逻辑.md',
            status='developed',
            description='产品业绩表现导出',
        )

        # Step 2: 关联纵向专项
        link('performance_data', 'confirmation_items', '§6', '业绩指标确认项：3项')
        link('performance_data', 'data_source', '§2', 'ES lh_dc_wealth_annualized_compound_return_2019-2027 索引')
        link('performance_data', 'check_rules', '§8', 'R019数值类型检查')

        # Step 3: 生成标注（用于粘贴到主题文档头部）
        annotation = generate_topic_annotation('performance_data')
        self.assertIn('互动确认项', annotation)
        self.assertIn('数据源与查询引擎', annotation)
        self.assertIn('检查规则体系', annotation)

        # Step 4: 生成纵向索引引用行（用于粘贴到纵向索引文档）
        section = generate_specialty_section('confirmation_items')
        self.assertIn('业绩表现数据', section)

        section_ds = generate_specialty_section('data_source')
        self.assertIn('业绩表现数据', section_ds)

        # Step 5: 验证一致性
        passed, issues = validate()
        self.assertTrue(passed, f'一致性检查失败: {issues}')

        # Step 6: 导出完整交叉表
        table = export_cross_reference_table()
        self.assertIn('业绩表现数据', table)


if __name__ == '__main__':
    unittest.main(verbosity=2)
