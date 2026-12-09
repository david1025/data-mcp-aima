#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""test_confirmation_conditional_batching - 确认项「条件依赖 / 互斥与分批」单元测试

覆盖场景（详见《互动项_纵向索引.md》§7）：
  1. is_item_applicable：前置选择的答案导致后续条件项不适用（互斥）
  2. get_applicable_items：不生效条件项被剔除 + 维度联动去重
  3. get_conditional_batches：触发项先于条件从属项、条件项后置且按答案过滤
  4. get_effective_mandatory_items：门禁豁免因互斥而跳过项
  5. 回归：get_batches 保持既有行为（向后兼容）
  6. 一致性：CONDITIONAL_ITEMS 的从属项/触发项名称均真实注册

运行方式：
  python -m pytest tests/test_confirmation_conditional_batching.py -v
"""
import unittest

from scripts import confirmation_checklist as cc


class TestFeeScopeConfirmations(unittest.TestCase):
    """费率口径多选（2026-11-02）→ 导出计划的映射。"""

    @classmethod
    def setUpClass(cls):
        import os
        import sys
        kb_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        scripts = os.path.join(kb_root, 'scripts')
        batch = os.path.join(scripts, 'batch')
        for path in (scripts, batch, os.path.join(batch, 'adapters')):
            if path not in sys.path:
                sys.path.insert(0, path)
        from adapters import fixed_fee as fixed_mod
        from adapters import floating_fee as floating_mod
        cls.fixed = fixed_mod
        cls.floating = floating_mod

    def _with_answers(self, mod, answers):
        original = mod._read_confirm_value
        mod._read_confirm_value = lambda name: answers.get(name, '')
        self.addCleanup(setattr, mod, '_read_confirm_value', original)

    def test_disclosure_and_actual_merge(self):
        for mod in (self.fixed, self.floating):
            self._with_answers(mod, {
                '费率导出内容': '①说明书费率；②实际执行费率',
                '多口径输出方式': '①合并为一张表',
            })
            plan = mod._resolve_fee_plan('')
            self.assertEqual(plan['fee_types'], ['disclosure', 'adjustment'])
            self.assertFalse(plan['compare'])
            self.assertEqual(plan['output_mode'], 'merge')

    def test_disclosure_and_compare_split(self):
        for mod in (self.fixed, self.floating):
            self._with_answers(mod, {
                '费率导出内容': '①说明书费率；③调整前和调整后的实际执行费率',
                '多口径输出方式': '②分开成两张表',
                '调整前后变化展示方式': '②分成多行展示',
            })
            plan = mod._resolve_fee_plan('')
            self.assertEqual(plan['fee_types'], ['disclosure', 'adjustment'])
            self.assertTrue(plan['compare'])
            self.assertEqual(plan['output_mode'], 'split')
            self.assertEqual(plan['display_mode'], 'two_row')

    def test_compare_only(self):
        for mod in (self.fixed, self.floating):
            self._with_answers(mod, {
                '费率导出内容': '③调整前和调整后的实际执行费率',
                '调整前后变化展示方式': '①同一行展示',
            })
            plan = mod._resolve_fee_plan('')
            self.assertEqual(plan['fee_types'], ['adjustment'])
            self.assertTrue(plan['compare'])
            self.assertEqual(plan['display_mode'], 'merge_one_row')

    def test_actual_and_compare_dedupe_to_one_source(self):
        for mod in (self.fixed, self.floating):
            self._with_answers(mod, {
                '费率导出内容': '②实际执行费率；③调整前和调整后的实际执行费率',
            })
            self.assertEqual(mod._resolve_fee_plan('')['fee_types'], ['adjustment'])

    def test_no_confirmation_falls_back_to_content(self):
        for mod in (self.fixed, self.floating):
            self._with_answers(mod, {})
            self.assertEqual(mod._resolve_fee_plan('导出说明书费率')['fee_types'],
                             ['disclosure'])
            self.assertEqual(mod._resolve_fee_plan('导出费率')['fee_types'],
                             ['adjustment'])


class TestConditionalApplicability(unittest.TestCase):
    def test_sales_object_caliber_mutex_on_sub_dimension(self):
        """截图场景：选子产品维度 → 母产品维度销售对象口径不适用"""
        self.assertFalse(cc.is_item_applicable(
            '母产品维度销售对象口径', '申赎情况确认项',
            {'申赎情况产品维度': '②子产品维度（按登记编码+发行机构销售代码双重限制）'}))
        self.assertTrue(cc.is_item_applicable(
            '母产品维度销售对象口径', '申赎情况确认项',
            {'申赎情况产品维度': '①母产品维度（按登记编码收集所有 valid=1 的 sub_id）'}))

    def test_sales_object_caliber_skip_when_not_exporting(self):
        """不导出销售对象 → 母产品维度销售对象口径不适用"""
        self.assertFalse(cc.is_item_applicable(
            '母产品维度销售对象口径', '申赎情况确认项',
            {'销售对象联动导出': '②不导出销售对象'}))

    def test_unanswered_trigger_keeps_applicable(self):
        """触发项未确认 → 保守保留（不改变既有行为）"""
        self.assertTrue(cc.is_item_applicable('母产品维度销售对象口径', '申赎情况确认项', {}))
        self.assertTrue(cc.is_item_applicable('唯一性检查统计日期类型', '通用确认项', {}))

    def test_uniqueness_date_type_gated_by_field_combo(self):
        self.assertFalse(cc.is_item_applicable(
            '唯一性检查统计日期类型', '通用确认项',
            {'唯一性检查字段组合': '①登记编码+发行机构销售代码'}))
        self.assertTrue(cc.is_item_applicable(
            '唯一性检查统计日期类型', '通用确认项',
            {'唯一性检查字段组合': '③登记编码+发行机构销售代码+统计日期'}))

    def test_asset_display_type_gated_by_invest_type(self):
        self.assertTrue(cc.is_item_applicable(
            '投资方式展示方式', '底层资产确认项', {'投资方式选择': '③两者都要（直接+间接）'}))
        self.assertFalse(cc.is_item_applicable(
            '投资方式展示方式', '底层资产确认项', {'投资方式选择': '①直接投资'}))

    def test_multi_date_field_order_gated_by_output_mode(self):
        self.assertTrue(cc.is_item_applicable(
            '多统计日期字段顺序方案', '多统计日期确认项',
            {'多统计日期输出方式': '④单Sheet页横向扩展'}))
        self.assertFalse(cc.is_item_applicable(
            '多统计日期字段顺序方案', '多统计日期确认项',
            {'多统计日期输出方式': '③单Sheet页纵向扩展'}))

    def test_non_standard_two_level_time_gating(self):
        point = {'非标资产导出类型': '①选项一：特定时点非标资产查询（时间点）'}
        change = {'非标资产导出类型': '②选项二：时间段内非标资产变动查询（时间区间）'}
        self.assertTrue(cc.is_item_applicable('非标资产统计日期', '非标资产确认项', point))
        self.assertFalse(cc.is_item_applicable('非标资产变动起始日期', '非标资产确认项', point))
        self.assertFalse(cc.is_item_applicable('非标资产变动结束日期', '非标资产确认项', point))
        self.assertFalse(cc.is_item_applicable('非标资产统计日期', '非标资产确认项', change))
        self.assertTrue(cc.is_item_applicable('非标资产变动起始日期', '非标资产确认项', change))
        self.assertTrue(cc.is_item_applicable('非标资产变动结束日期', '非标资产确认项', change))

    def test_fee_followups_gated_by_multi_selection(self):
        for theme in ('固定费率信息确认项', '浮动费率信息确认项'):
            only_disclosure = {'费率导出内容': '①说明书费率'}
            self.assertFalse(cc.is_item_applicable(
                '多口径输出方式', theme, only_disclosure))
            self.assertFalse(cc.is_item_applicable(
                '调整前后变化展示方式', theme, only_disclosure))
            both = {'费率导出内容': '①说明书费率；②实际执行费率'}
            self.assertTrue(cc.is_item_applicable('多口径输出方式', theme, both))
            self.assertFalse(cc.is_item_applicable(
                '调整前后变化展示方式', theme, both))
            compare_only = {'费率导出内容': '③调整前和调整后的实际执行费率'}
            self.assertFalse(cc.is_item_applicable(
                '多口径输出方式', theme, compare_only))
            self.assertTrue(cc.is_item_applicable(
                '调整前后变化展示方式', theme, compare_only))

    def test_lookback_gated_by_stat_mode(self):
        self.assertFalse(cc.is_item_applicable(
            '追溯范围', '存续规模确认项', {'统计方式': '②时间段统计'}))
        self.assertTrue(cc.is_item_applicable(
            '追溯范围', '存续规模确认项', {'统计方式': '①时点统计'}))

    def test_daily_series_trace_gated_by_fill_mode(self):
        self.assertFalse(cc.is_item_applicable(
            '逐日序列历史前值回溯范围', '逐日序列确认项', {'逐日序列空值填充规则': '②不填充'}))
        self.assertTrue(cc.is_item_applicable(
            '逐日序列历史前值回溯范围', '逐日序列确认项', {'逐日序列空值填充规则': '①前向填充'}))

    def test_net_value_unique_date_type_gated_by_composite(self):
        self.assertFalse(cc.is_item_applicable(
            '唯一性检查日期类型', '净值数据确认项', {'唯一性复合维度': '②禁用'}))
        self.assertTrue(cc.is_item_applicable(
            '唯一性检查日期类型', '净值数据确认项', {'唯一性复合维度': '①启用（推荐）'}))

    def test_independent_date_sort_gated(self):
        self.assertFalse(cc.is_item_applicable(
            '独立日期字段参与排序的顺序', '指标日期确认项',
            {'独立日期字段是否参与排序': '①否'}))
        self.assertTrue(cc.is_item_applicable(
            '独立日期字段参与排序的顺序', '指标日期确认项',
            {'独立日期字段是否参与排序': '①是'}))


class TestApplicableItemsAndDedup(unittest.TestCase):
    def test_inapplicable_item_removed(self):
        items = cc.get_applicable_items(
            ['申赎情况确认项'],
            {'申赎情况产品维度': '②子产品维度'})
        names = [i.name for i in items]
        self.assertNotIn('母产品维度销售对象口径', names)

    def test_dimension_dedup_keeps_canonical_only(self):
        items = cc.get_applicable_items(
            ['申赎情况确认项', '规模确认项', '非标资产确认项'])
        names = [i.name for i in items]
        self.assertEqual(names.count('产品维度'), 1)
        self.assertNotIn('申赎情况产品维度', names)
        self.assertNotIn('规模维度', names)
        self.assertNotIn('非标资产产品维度', names)

    def test_specified_product_dimension_not_deduped(self):
        """指定产品导出「输出产品维度」为强制无默认项，不参与去重"""
        items = cc.get_applicable_items(['指定产品导出确认项'])
        names = [i.name for i in items]
        self.assertIn('输出产品维度', names)


class TestConditionalBatches(unittest.TestCase):
    def test_dependents_after_triggers_and_filtered(self):
        """截图场景：通用「产品维度」=子产品维度 → 母产品维度销售对象口径不再提问"""
        topics = ['申赎情况确认项']
        answers = {'产品维度': '①子产品维度（默认，一行对应一个 sub_id）'}
        batches = cc.get_conditional_batches(topics, answers)
        flat = [i.name for b in batches for i in b]
        self.assertNotIn('母产品维度销售对象口径', flat)
        self.assertIn('产品维度', flat)

    def test_trigger_precedes_dependent(self):
        topics = ['申赎情况确认项']
        answers = {'产品维度': '②母产品维度'}
        batches = cc.get_conditional_batches(topics, answers)
        pos = {}
        for bi, batch in enumerate(batches):
            for it in batch:
                pos.setdefault(it.name, bi)
        self.assertIn('母产品维度销售对象口径', pos)
        self.assertLess(pos['产品维度'], pos['母产品维度销售对象口径'])

    def test_final_confirm_last(self):
        batches = cc.get_conditional_batches(['申赎情况确认项'], {})
        self.assertEqual([i.name for i in batches[-1]], ['最终确认'])


class TestEffectiveMandatory(unittest.TestCase):
    def test_gate_exempts_inapplicable(self):
        task = {'任务分类': '申赎情况'}
        without = cc.get_effective_mandatory_items(task)
        with_answers = cc.get_effective_mandatory_items(
            task, answers={'唯一性检查字段组合': '②登记编码'})
        self.assertIn('唯一性检查统计日期类型', without)
        self.assertNotIn('唯一性检查统计日期类型', with_answers)

    def test_gate_after_sub_dimension_no_block(self):
        task = {'任务分类': '申赎情况'}
        eff = cc.get_effective_mandatory_items(
            task, answers={'唯一性检查字段组合': '①登记编码+发行机构销售代码'})
        self.assertNotIn('唯一性检查统计日期类型', eff)


class TestBackwardCompat(unittest.TestCase):
    def test_get_batches_unchanged(self):
        """get_batches 保持既有行为：仍包含互斥项（未传 answers）"""
        batches = cc.get_batches(['申赎情况确认项'])
        flat = [i.name for b in batches for i in b]
        self.assertIn('母产品维度销售对象口径', flat)

    def test_conditional_items_are_subset_of_base_when_no_answers(self):
        """无 answers 时，条件分批的项目集合 = get_batches 集合 − 维度联动去重项"""
        topics = ['申赎情况确认项', '规模确认项']
        base = {i.name for b in cc.get_batches(topics) for i in b}
        cond = {i.name for b in cc.get_conditional_batches(topics, {}) for i in b}
        self.assertTrue(cond.issubset(base))
        self.assertNotIn('申赎情况产品维度', cond)
        self.assertNotIn('规模维度', cond)


class TestConditionalRegistryConsistency(unittest.TestCase):
    def test_rule_names_registered(self):
        all_names = {i.name for i in cc.get_all_items()}
        for rule in cc.CONDITIONAL_ITEMS:
            self.assertIn(rule.name, all_names, f'条件从属项未注册: {rule.name}')
            triggers = ((rule.depends_on,) if isinstance(rule.depends_on, str)
                        else tuple(rule.depends_on))
            for trigger in triggers:
                self.assertIn(trigger, all_names, f'触发项未注册: {trigger}')

    def test_rules_have_condition(self):
        for rule in cc.CONDITIONAL_ITEMS:
            self.assertTrue(
                rule.applies_when_contains or rule.applies_unless_contains
                or rule.applies_when_contains_all or rule.any_selected,
                f'规则缺少生效条件: {rule.name}')


if __name__ == '__main__':
    unittest.main()
