#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
generate_cross_index - 横纵交叉索引自动生成脚本

版本: v1.0.0
创建日期: 2026-07-24

功能：
  根据 cross_index_registry 注册表，自动生成/更新横纵交叉索引文档片段。
  AI 新增主题后，运行此脚本即可自动更新所有索引文档。

使用方式：
  python generate_cross_index.py                    # 验证 + 打印生成内容
  python generate_cross_index.py --update           # 验证 + 更新文档文件
  python generate_cross_index.py --register-topic   # 注册新主题（交互式）
"""

import importlib.util
import os
import sys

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
    validate, export_cross_reference_table,
    generate_topic_annotation, generate_specialty_section,
    get_all_topics, get_all_specialties, get_all_cross_refs,
    get_specialties_for_topic,
)


def cmd_validate():
    """验证注册表一致性"""
    print('=' * 60)
    print('横纵交叉索引一致性验证')
    print('=' * 60)

    passed, issues = validate()
    if passed:
        print('✅ 验证通过，无一致性问题')
    else:
        print(f'❌ 发现 {len(issues)} 个问题：')
        for i, issue in enumerate(issues, 1):
            print(f'  {i}. {issue}')

    print()
    print(f'横向主题: {len(get_all_topics())} 个')
    print(f'纵向专项: {len(get_all_specialties())} 个')
    print(f'交叉引用: {len(get_all_cross_refs())} 条')

    return passed


def cmd_print_annotations():
    """打印所有主题的纵向标注"""
    print()
    print('=' * 60)
    print('各横向主题的纵向标注（粘贴到文档头部）')
    print('=' * 60)

    for topic in get_all_topics():
        if topic.status != 'developed':
            continue
        print(f'\n--- {topic.name} ({topic.topic_id}) ---')
        annotation = generate_topic_annotation(topic.topic_id)
        if annotation:
            print(annotation)
        else:
            print('（无纵向关联）')


def cmd_print_sections():
    """打印所有纵向专项的引用表"""
    print()
    print('=' * 60)
    print('各纵向专项的横向引用表（粘贴到纵向索引文档）')
    print('=' * 60)

    for spec in get_all_specialties():
        print(f'\n--- {spec.name} ({spec.specialty_id}) ---')
        section = generate_specialty_section(spec.specialty_id)
        if section:
            print(section)
        else:
            print('（无横向关联）')


def cmd_print_table():
    """打印完整交叉索引表"""
    print()
    print('=' * 60)
    print('完整横纵交叉索引表')
    print('=' * 60)
    print()
    print(export_cross_reference_table())


def cmd_register_topic_interactive():
    """交互式注册新主题"""
    print()
    print('=' * 60)
    print('注册新横向业务主题')
    print('=' * 60)

    from cross_index_registry import register_topic, link, get_all_specialties

    topic_id = input('主题ID（如 performance_data）: ').strip()
    name = input('中文名（如 业绩表现数据）: ').strip()
    folder = input(f'文件夹路径（如 2、业务数据导出/{name}）: ').strip()
    doc_file = input(f'文档文件名（如 {name}导出底层逻辑.md）: ').strip()
    status = input('状态（developed/reserved，默认 reserved）: ').strip() or 'reserved'
    description = input('描述: ').strip()

    topic = register_topic(topic_id, name, folder, doc_file, status, description)
    print(f'\n✅ 已注册主题: {topic.name}')

    print('\n可用纵向专项:')
    for spec in get_all_specialties():
        print(f'  - {spec.specialty_id}: {spec.name}')

    print('\n关联纵向专项（输入ID，多个用逗号分隔，留空跳过）:')
    spec_input = input().strip()
    if spec_input:
        spec_ids = [s.strip() for s in spec_input.split(',')]
        for sid in spec_ids:
            section = input(f'  {sid} 的章节号（如 §6）: ').strip()
            desc = input(f'  {sid} 的描述: ').strip()
            link(topic_id, sid, section, desc)
            print(f'  ✅ 已关联: {sid}')

    # 生成标注
    annotation = generate_topic_annotation(topic_id)
    if annotation:
        print(f'\n--- 纵向标注（粘贴到 {doc_file} 头部）---')
        print(annotation)

    # 验证
    passed, issues = validate()
    if passed:
        print('\n✅ 一致性验证通过')
    else:
        print(f'\n⚠️ 验证发现问题: {issues}')


def main():
    import argparse
    parser = argparse.ArgumentParser(description='横纵交叉索引自动生成工具')
    parser.add_argument('--update', action='store_true', help='更新文档文件（未实现，当前仅打印）')
    parser.add_argument('--register-topic', action='store_true', help='交互式注册新主题')
    parser.add_argument('--table-only', action='store_true', help='仅打印交叉索引表')

    args = parser.parse_args()

    if args.register_topic:
        cmd_register_topic_interactive()
        return

    # 默认：验证 + 打印
    passed = cmd_validate()

    if args.table_only:
        cmd_print_table()
    else:
        cmd_print_annotations()
        cmd_print_sections()
        cmd_print_table()

    print()
    print('=' * 60)
    if passed:
        print('✅ 全部完成，注册表一致')
    else:
        print('⚠️ 请修复上述一致性问题')
    print('=' * 60)


if __name__ == '__main__':
    main()
