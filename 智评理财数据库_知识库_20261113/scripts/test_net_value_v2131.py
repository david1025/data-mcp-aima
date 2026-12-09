#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""v2.1.31 净值导出确认环节优化单元测试

测试内容：
  1. 净值日期类型与时间点指标日期获取方式合并
  2. 字段范围固定口径（不再作为确认项）
  3. 重复确认问题修复验证
  4. 导出概览补充任务原始输入信息

版本: v1.0
创建日期: 2026-07-30
"""

import os
import sys
import inspect
import importlib.util
from datetime import datetime

# 统一引导
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_ROOT = os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = os.path.join(_KB_ROOT, 'scripts')
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

_LOCAL_MODULE_FILES = {
    'export_net_value': ('scripts', 'export_net_value.py'),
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


export_net_value = _load_local_module('export_net_value')

import kb_path  # noqa: E402
import path_manager


# ============================================================
# 测试1：净值日期类型与时间点指标日期获取方式合并
# ============================================================

def test_net_value_date_type_removed():
    """测试1.1: '净值日期类型' 关键词触发已移除"""
    from confirmation_inference import KEYWORD_SPECIFIC_KEYWORDS

    net_value_keywords = KEYWORD_SPECIFIC_KEYWORDS.get('净值', None)
    assert net_value_keywords is not None, 'FAIL: 净值关键词应存在'
    assert '净值日期类型' not in net_value_keywords, \
        'FAIL: 净值日期类型应从关键词触发中移除'
    assert len(net_value_keywords) == 0, \
        'FAIL: 净值关键词触发集合应为空（已合并到时间点指标日期获取方式）'
    print('PASS: 净值日期类型关键词触发已移除')


def test_time_point_date_method_still_mandatory():
    """测试1.2: '时间点指标日期获取方式' 仍为净值任务必填项"""
    from confirmation_checklist import CATEGORY_SPECIFIC_MANDATORY

    net_value_mandatory = CATEGORY_SPECIFIC_MANDATORY.get('净值数据', set())
    assert '时间点指标日期获取方式' in net_value_mandatory, \
        'FAIL: 时间点指标日期获取方式应为净值任务必填项'
    assert '净值日期类型' not in net_value_mandatory, \
        'FAIL: 净值日期类型不应为净值任务必填项'
    print('PASS: 时间点指标日期获取方式为唯一必填项')


def test_net_value_date_type_default_removed():
    """测试1.3: '净值日期类型' 默认值已移除"""
    from confirmation_inference import get_default_value_for

    result = get_default_value_for('净值日期类型')
    assert result == 'auto', \
        f'FAIL: 净值日期类型默认值应为 auto（已移除），实际: {result}'
    print('PASS: 净值日期类型默认值已移除')


def test_time_point_date_method_default_exists():
    """测试1.4: '时间点指标日期获取方式' 默认值存在"""
    from confirmation_inference import get_default_value_for

    result = get_default_value_for('时间点指标日期获取方式')
    assert 'latest_before' in result, \
        f'FAIL: 时间点指标日期获取方式默认值应为 latest_before，实际: {result}'
    print('PASS: 时间点指标日期获取方式默认值存在')


# ============================================================
# 测试2：字段范围固定口径（2026-11-12 起不再作为确认项）
# ============================================================

def test_field_scope_fixed_no_confirmation():
    """测试2：字段范围固定为「基础信息+特定信息」，不再出现在确认项清单中"""
    from confirmation_checklist import MANDATORY_ITEMS, FIXED_FIELD_SCOPE, get_all_items

    assert FIXED_FIELD_SCOPE == '基础信息+特定信息', \
        f'FAIL: 固定字段范围口径不正确，实际: {FIXED_FIELD_SCOPE}'
    assert '字段范围' not in MANDATORY_ITEMS, 'FAIL: 字段范围不应再是必填确认项'
    assert '字段范围' not in {i.name for i in get_all_items()}, \
        'FAIL: 字段范围不应再出现在确认项清单中'
    print('PASS: 字段范围已固定为基础信息+特定信息，且不再作为确认项')


# ============================================================
# 测试3：重复确认问题修复验证
# ============================================================

def test_uniqueness_date_type_auto_skip():
    """测试3.1: 唯一性检查统计日期类型自动跳过机制"""
    import export_confirmation
    source = inspect.getsource(export_confirmation.confirm_uniqueness_field_combo)

    assert 'has_date' in source, 'FAIL: 应有 has_date 控制逻辑'
    assert '自动跳过' in source, 'FAIL: 应有自动跳过逻辑'
    assert "'1': {" in source, 'FAIL: 应有选项1'
    assert "'2': {" in source, 'FAIL: 应有选项2'
    assert "'3': {" in source, 'FAIL: 应有选项3'
    assert "'4': {" in source, 'FAIL: 应有选项4'
    assert "'5':" not in source, 'FAIL: 不应有选项5'
    print('PASS: 唯一性检查统计日期类型自动跳过机制正确')


def test_interval_confirmation_merged():
    """测试3.2: 独立区间筛选与是否需要新发/到期/成立区间确认已合并"""
    from confirmation_checklist import MANDATORY_ITEMS

    assert '是否需要新发、到期、成立区间确认' in MANDATORY_ITEMS, \
        'FAIL: 应有统一的区间确认项'
    assert '独立区间筛选' not in MANDATORY_ITEMS, \
        'FAIL: 不应有独立的区间筛选项'
    assert '新发区间确认' not in MANDATORY_ITEMS, \
        'FAIL: 不应有独立的新发区间确认项'
    assert '到期区间确认' not in MANDATORY_ITEMS, \
        'FAIL: 不应有独立的到期区间确认项'
    print('PASS: 区间确认已合并为单一确认项')


def test_raising_filter_removed():
    """测试3.3: 募集情况说明过滤已合并到存续产品模式"""
    from confirmation_checklist import MANDATORY_ITEMS

    assert '募集情况说明过滤' not in MANDATORY_ITEMS, \
        'FAIL: 募集情况说明过滤应已从必填项中移除'
    assert '存续产品模式' in MANDATORY_ITEMS, \
        'FAIL: 存续产品模式应为必填项（已包含募集情况过滤逻辑）'
    print('PASS: 募集情况说明过滤已合并到存续产品模式')


def test_product_name_ambiguity_not_mandatory():
    """测试3.4: 产品名称歧义不是强制确认步骤"""
    from confirmation_checklist import MANDATORY_ITEMS

    assert '产品名称歧义' not in MANDATORY_ITEMS, \
        'FAIL: 产品名称歧义不应为必填项'
    assert '匹配的产品名称字段' not in MANDATORY_ITEMS, \
        'FAIL: 匹配的产品名称字段不应为必填项'
    print('PASS: 产品名称歧义不是强制确认步骤')


# ============================================================
# 测试4：导出概览补充任务原始输入信息
# ============================================================

def test_build_user_requirement_with_raw_params():
    """测试4.1: build_user_requirement 提取任务原始输入参数"""
    from export_overview import build_user_requirement

    task = {
        '序号': 18,
        '任务分类': '净值数据',
        '任务主题': '指定机构类型的产品净值查询',
        '任务内容': '查询国有理财公司2026年6月30日的存续产品净值',
        '导出文件路径': '/tmp/test',
        '机构类型': '国有理财公司',
        '统计日期': '2026-06-30',
    }

    result = build_user_requirement(task=task)

    assert result['任务序号'] == '18', 'FAIL: 任务序号应正确'
    assert result['任务分类'] == '净值数据', 'FAIL: 任务分类应正确'
    assert result['提交方式'] == '批量任务表', 'FAIL: 批量任务表场景应自动设置'
    assert result['提交时间'], 'FAIL: 提交时间应有值'
    assert '原始输入参数' in result, 'FAIL: 应包含原始输入参数字段'
    assert '机构类型=国有理财公司' in result['原始输入参数'], \
        'FAIL: 原始输入参数应包含机构类型'
    assert '统计日期=2026-06-30' in result['原始输入参数'], \
        'FAIL: 原始输入参数应包含统计日期'
    print('PASS: build_user_requirement 正确提取任务原始输入参数')


def test_build_user_requirement_with_options():
    """测试4.2: build_user_requirement 支持显式传入选项设置"""
    from export_overview import build_user_requirement

    user_requirement = {
        '需求描述': '测试需求',
        '选项设置': 'product_dimension=sub; field_scope=基础信息+净值',
        '提交方式': 'AskUserQuestion',
    }

    result = build_user_requirement(user_requirement=user_requirement)

    assert result['选项设置'] == 'product_dimension=sub; field_scope=基础信息+净值', \
        'FAIL: 选项设置应正确传入'
    assert result['提交方式'] == 'AskUserQuestion', \
        'FAIL: 提交方式应正确传入'
    print('PASS: build_user_requirement 支持显式传入选项设置')


def test_generate_overview_extracts_options_from_config():
    """测试4.3: generate_overview 从 config 字典提取选项设置"""
    from export_overview import generate_overview, build_user_requirement
    import pandas as pd

    # 模拟 config 字典
    config = {
        'org_scope': '国有理财公司',
        'target_date': '2026-06-30',
        'survival_type': 'point',
        'date_method': 'latest_before',
        'product_dimension': 'sub',
        'field_scope': '基础信息+净值',
        'lookback_mode': 'to_2019',
    }

    # 模拟 task 字典
    task = {
        '序号': 18,
        '任务分类': '净值数据',
        '任务主题': '净值查询',
        '任务内容': '查询净值',
        '导出文件路径': '/tmp/test',
    }

    df_summary = pd.DataFrame({'产品ID': [1, 2], '登记编码': ['A', 'B']})

    overview = generate_overview(
        config=config,
        df_summary=df_summary,
        output_path='/tmp/test.xlsx',
        overview_md_path='/tmp/test.md',
        task=task,
    )

    user_req = overview.get('_user_requirement', {})
    assert '选项设置' in user_req, 'FAIL: 概览应包含选项设置'
    assert 'survival_type=point' in user_req['选项设置'], \
        'FAIL: 选项设置应包含 survival_type'
    assert 'date_method=latest_before' in user_req['选项设置'], \
        'FAIL: 选项设置应包含 date_method'
    print('PASS: generate_overview 从 config 提取选项设置')


# ============================================================
# 测试5：export_net_value_snapshot 支持 field_scope 参数
# ============================================================

def test_export_net_value_snapshot_has_field_scope_param():
    """测试5.1: export_net_value_snapshot 支持 field_scope 参数"""
    import export_net_value
    sig = inspect.signature(export_net_value.export_net_value_snapshot)
    assert 'field_scope' in sig.parameters, \
        'FAIL: export_net_value_snapshot 应接受 field_scope 参数'
    assert sig.parameters['field_scope'].default == '基础信息+净值', \
        'FAIL: field_scope 默认值应为基础信息+净值'
    print('PASS: export_net_value_snapshot 支持 field_scope 参数')


# ============================================================
# 主函数
# ============================================================

def main():
    print('v2.1.31 净值导出确认环节优化单元测试\n')
    print('=' * 60 + '\n')

    tests = [
        # 测试1：净值日期类型与时间点指标日期获取方式合并
        test_net_value_date_type_removed,
        test_time_point_date_method_still_mandatory,
        test_net_value_date_type_default_removed,
        test_time_point_date_method_default_exists,
        # 测试2：字段范围固定口径
        test_field_scope_fixed_no_confirmation,
        # 测试3：重复确认问题修复验证
        test_uniqueness_date_type_auto_skip,
        test_interval_confirmation_merged,
        test_raising_filter_removed,
        test_product_name_ambiguity_not_mandatory,
        # 测试4：导出概览补充任务原始输入信息
        test_build_user_requirement_with_raw_params,
        test_build_user_requirement_with_options,
        test_generate_overview_extracts_options_from_config,
        # 测试5：export_net_value_snapshot 支持 field_scope 参数
        test_export_net_value_snapshot_has_field_scope_param,
    ]

    passed = 0
    failed = 0
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f'FAIL: {e}\n')
            failed += 1

    print('=' * 60)
    print(f'总计: {passed} 通过, {failed} 失败')
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
