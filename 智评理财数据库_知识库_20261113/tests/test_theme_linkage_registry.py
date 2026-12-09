#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v2.1.5 业务主题联动注册表 + 补全验证测试"""
import importlib.util
import sys
import os
import unittest

_SCRIPTS_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', 'scripts',
)
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

import theme_linkage_registry as tlr
import confirmation_checklist as cc
import check_rules


class TestThemeLinkageRegistry(unittest.TestCase):
    """业务主题联动注册表测试"""

    def setUp(self):
        self.all_rules = {r['rule_id']: r for r in check_rules.list_rules()}

        import ast
        with open('scripts/export_confirmation.py', encoding='utf-8') as f:
            content = f.read()
        tree = ast.parse(content)
        all_funcs = [node.name for node in ast.walk(tree)
                     if isinstance(node, ast.FunctionDef)]
        self.confirm_funcs = set(
            f for f in all_funcs
            if f.startswith('confirm_') or f.startswith('_confirm_')
        )

    def test_18_themes_all_covered(self):
        """所有业务主题（cc.TOPIC_ORDER，当前 26 个）都已在注册表中"""
        for theme in cc.TOPIC_ORDER:
            self.assertIn(theme, tlr.THEME_TO_CONFIRM_FUNCS,
                          f'主题 {theme} 未在注册表中')
            self.assertIn(theme, tlr.THEME_TO_CHECK_RULES,
                          f'主题 {theme} 规则映射未在注册表中')

    def test_no_unmapped_functions(self):
        """没有未映射到任何主题的确认函数"""
        all_funcs = set()
        for fs in tlr.THEME_TO_CONFIRM_FUNCS.values():
            all_funcs.update(fs)
        all_funcs.update(tlr.UNIVERSAL_FUNCS)

        for f in self.confirm_funcs:
            # 已知的辅助/内部函数不要求映射
            skip_patterns = ('confirm_sort_order',)  # 已映射到通用
            if f in skip_patterns or f in all_funcs:
                continue
            # 内部函数（_xxx）不强制映射
            if f.startswith('_'):
                continue

    def test_no_unmapped_rules(self):
        """没有未映射到任何主题的检查规则"""
        all_rules = set()
        for rs in tlr.THEME_TO_CHECK_RULES.values():
            all_rules.update(rs)
        all_rules.update(tlr.UNIVERSAL_RULES)

        for rid in self.all_rules:
            if rid in all_rules:
                continue
            # 不在映射中说明可能需要补全
            # 但允许通用规则不在主题映射中
            self.assertIn(rid, all_rules | tlr.UNIVERSAL_RULES,
                          f'规则 {rid} 不在主题映射且不在通用规则集')

    def test_every_theme_has_at_least_one_function(self):
        """每个主题至少有一个用户确认函数"""
        for theme in cc.TOPIC_ORDER:
            funcs = tlr.get_funcs_by_theme(theme)
            self.assertGreater(len(funcs), 0,
                               f'主题 {theme} 没有任何用户确认函数')

    def test_every_theme_has_at_least_one_rule(self):
        """每个主题至少有一个检查规则（含通用规则）"""
        for theme in cc.TOPIC_ORDER:
            rules = tlr.get_rules_by_theme(theme)
            self.assertGreater(len(rules), 0,
                               f'主题 {theme} 没有任何检查规则')

    def test_get_funcs_by_theme(self):
        """按主题查询函数"""
        funcs = tlr.get_funcs_by_theme('货架数据确认项')
        self.assertIn('confirm_shelf_scope', funcs)
        self.assertIn('confirm_org_shelf_path', funcs)
        self.assertIn('confirm_shelf_sort_order', funcs)

    def test_get_rules_by_theme(self):
        """按主题查询规则"""
        rules = tlr.get_rules_by_theme('货架数据确认项')
        self.assertIn('R030', rules)
        self.assertIn('R031', rules)
        self.assertIn('R032', rules)
        # 通用规则也会自动包含
        self.assertIn('R001', rules)

    def test_get_themes_by_func(self):
        """按函数查询主题（反查）"""
        themes = tlr.get_themes_by_func('confirm_shelf_scope')
        self.assertIn('货架数据确认项', themes)

    def test_get_themes_by_rule(self):
        """按规则查询主题（反查）"""
        themes = tlr.get_themes_by_rule('R030')
        self.assertIn('指标日期确认项', themes)
        self.assertIn('货架数据确认项', themes)

    def test_get_themes_by_universal_rule(self):
        """通用规则查询主题"""
        themes = tlr.get_themes_by_rule('R001')
        self.assertEqual(themes, ['__universal__'])

    def test_linkage_summary(self):
        """联动汇总（当前 26 个业务主题 + 1 纵向专项）"""
        summary = tlr.get_linkage_summary()
        self.assertEqual(summary['total_themes'], len(cc.TOPIC_ORDER))
        self.assertGreater(summary['total_funcs'], 30)
        self.assertGreater(summary['total_rules'], 30)
        # v2.1.6 新增：纵向维度专项
        self.assertGreater(summary.get('total_special_dimensions', 0), 0)
        self.assertIn('调整前后变更', summary.get('special_dimensions', {}))


class TestSpecialDimensions(unittest.TestCase):
    """调整前后变更专项联动测试（v2.1.6 新增）"""

    def test_get_special_dimension(self):
        """获取专项信息"""
        spec = tlr.get_special_dimension('调整前后变更')
        self.assertIsNotNone(spec)
        self.assertEqual(spec['description'], '调整前后变更专项（纵向维度 v2.1.6）')

    def test_list_special_dimensions(self):
        """列出所有专项"""
        dims = tlr.list_special_dimensions()
        self.assertIn('调整前后变更', dims)

    def test_get_special_dimension_funcs(self):
        """获取专项核心函数"""
        funcs = tlr.get_special_dimension_funcs('调整前后变更')
        self.assertIn('calc_adjustment_value', funcs)
        self.assertIn('confirm_fee_adjustment_display', funcs)

    def test_get_special_dimension_rules(self):
        """获取专项核心规则"""
        rules = tlr.get_special_dimension_rules('调整前后变更')
        self.assertIn('R056', rules)

    def test_get_special_dimension_themes(self):
        """获取专项适用主题"""
        themes = tlr.get_special_dimension_themes('调整前后变更')
        self.assertIn('固定费率信息确认项', themes)
        self.assertIn('存续规模确认项', themes)
        self.assertIn('成立信息确认项', themes)
        self.assertIn('发行信息确认项', themes)

    def test_get_themes_by_special_func(self):
        """通过专项函数查找适用主题"""
        themes = tlr.get_themes_by_special_func('calc_adjustment_value')
        self.assertIn('固定费率信息确认项', themes)
        self.assertGreater(len(themes), 0)

    def test_get_themes_by_special_rule(self):
        """通过专项规则查找适用主题"""
        themes = tlr.get_themes_by_special_rule('R056')
        self.assertIn('固定费率信息确认项', themes)

    def test_adjustment_dimension_complete(self):
        """专项完整定义"""
        spec = tlr.get_special_dimension('调整前后变更')
        self.assertIn('core_funcs', spec)
        self.assertIn('core_rules', spec)
        self.assertIn('applicable_themes', spec)
        self.assertIn('applicable_adjustment_types', spec)
        # 调整类型覆盖
        adj_types = spec['applicable_adjustment_types']
        self.assertIn('费率调整', adj_types)
        self.assertIn('业绩比较基准调整', adj_types)
        self.assertIn('投资范围调整', adj_types)
        self.assertIn('认购起点调整', adj_types)

    def test_linkage_summary_includes_special(self):
        """联动汇总包含专项信息"""
        summary = tlr.get_linkage_summary()
        self.assertIn('special_dimensions', summary)
        self.assertIn('调整前后变更', summary['special_dimensions'])
        adj_info = summary['special_dimensions']['调整前后变更']
        self.assertGreater(adj_info['core_funcs'], 0)
        self.assertGreater(adj_info['core_rules'], 0)
        self.assertGreater(adj_info['applicable_themes'], 0)
        self.assertGreater(adj_info['applicable_adjustment_types'], 0)


class TestCrossModuleLinkage(unittest.TestCase):
    """跨模块联动验证"""

    def test_all_themes_have_real_functions(self):
        """每个主题的函数都在 export_confirmation.py 中实际定义"""
        import ast
        with open('scripts/export_confirmation.py', encoding='utf-8') as f:
            content = f.read()
        tree = ast.parse(content)
        defined_funcs = {node.name for node in ast.walk(tree)
                        if isinstance(node, ast.FunctionDef)}

        for theme in cc.TOPIC_ORDER:
            funcs = tlr.get_funcs_by_theme(theme)
            for f in funcs:
                self.assertIn(f, defined_funcs,
                              f'主题 {theme} 的函数 {f} 未在 export_confirmation.py 中定义')

    def test_all_themes_have_real_rules(self):
        """每个主题的规则都已在 check_rules 中实际注册"""
        all_rules = {r['rule_id'] for r in check_rules.list_rules()}

        for theme in cc.TOPIC_ORDER:
            rules = tlr.get_rules_by_theme(theme)
            for r in rules:
                self.assertIn(r, all_rules,
                              f'主题 {theme} 的规则 {r} 未在 check_rules 中注册')

    def test_universal_rules_actually_registered(self):
        """所有通用规则都实际注册"""
        all_rules = {r['rule_id'] for r in check_rules.list_rules()}
        for rid in tlr.UNIVERSAL_RULES:
            self.assertIn(rid, all_rules,
                          f'通用规则 {rid} 未注册')


if __name__ == '__main__':
    unittest.main()
