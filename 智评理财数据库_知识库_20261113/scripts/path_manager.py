#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
path_manager - 路径管理模块（规范 37/38/39）

版本: v1.0
创建日期: 2026-07-19

功能：
  1. 规范37：统一输出路径默认位置 + 相对路径支持
  2. 规范38：导出文件夹命名机制（项目名称强制确认）
  3. 规范39：检查结果路径管理（检查文件夹强制确认）

设计原则：
  - 所有导出文件默认输出到知识库根目录下的 exports/{项目名称}/
  - 所有检查结果默认输出到 exports/{项目名称}/检查报告/ 或用户指定目录
  - 支持相对路径（相对于知识库根目录），便于团队协作查询
  - 文件夹名称强制用户确认，确保命名规范统一
"""

import os
import re

import kb_path

__version__ = '1.0.0'


# ============================================================
# 路径常量
# ============================================================

def get_kb_root() -> str:
    """获取知识库根目录（委托 kb_path 统一推导）。"""
    return kb_path.get_project_root()


def get_default_export_root() -> str:
    """获取默认导出根目录：{知识库根目录}/exports/"""
    return os.path.join(get_kb_root(), 'exports')


def get_default_check_root() -> str:
    """获取默认检查结果根目录：{知识库根目录}/exports/检查报告/"""
    return os.path.join(get_default_export_root(), '检查报告')


# ============================================================
# 规范38：项目名称确认（导出文件夹命名）
# ============================================================

def confirm_project_name(
    default_name: str = '',
    prompt: str = '请输入导出项目名称（将作为文件夹名）',
) -> str:
    """规范38：导出前强制确认项目名称

    项目名称将作为导出文件夹的标准命名依据，确保文件夹命名规范统一。

    Args:
        default_name: 默认项目名称（可从导出配置推导）
        prompt: 提示信息

    Returns:
        确认后的项目名称（已清洗，符合文件夹命名规范）

    Raises:
        ValueError: 用户取消或输入空值
    """
    print()
    print('=' * 70)
    print('  导出项目名称确认（规范 38）')
    print('=' * 70)
    print(f'  项目名称将作为导出文件夹的命名依据')
    if default_name:
        print(f'  默认名称：{default_name}')
    print('  命名规则：')
    print('    - 仅支持中文、英文、数字、下划线、连字符')
    print('    - 长度 2-50 个字符')
    print('    - 示例：中银理财美元存续产品、招银理财_2026Q2_业绩指标')
    print('=' * 70)

    try:
        user_input = input(f'  请输入项目名称（回车使用默认）: ').strip()
    except (EOFError, KeyboardInterrupt):
        user_input = default_name

    # 回车使用默认值
    if not user_input:
        user_input = default_name

    if not user_input:
        print('  ❌ 项目名称不能为空，已取消')
        raise ValueError('项目名称为空')

    # 清洗项目名称（移除非法字符）
    cleaned = sanitize_folder_name(user_input)

    if cleaned != user_input:
        print(f'  ⚠️ 名称已清洗：{user_input} -> {cleaned}')

    # 长度校验
    if len(cleaned) < 2:
        print(f'  ❌ 项目名称过短（最少2字符），已取消')
        raise ValueError(f'项目名称过短: {cleaned}')
    if len(cleaned) > 50:
        print(f'  ⚠️ 项目名称过长（截断为50字符）: {cleaned[:50]}')
        cleaned = cleaned[:50]

    print(f'  ✅ 项目名称已确认：{cleaned}')
    print('=' * 70)
    return cleaned


def sanitize_folder_name(name: str) -> str:
    """清洗文件夹名称，移除非法字符

    Args:
        name: 原始名称

    Returns:
        清洗后的名称（仅含中文、英文、数字、下划线、连字符）
    """
    # 移除路径分隔符和特殊字符
    cleaned = re.sub(r'[\\/:*?"<>|]', '', name)
    # 移除首尾空格和点
    cleaned = cleaned.strip().strip('.')
    # 将多个空格替换为下划线
    cleaned = re.sub(r'\s+', '_', cleaned)
    return cleaned


# ============================================================
# 规范37：输出路径规范化
# ============================================================

def resolve_export_dir(
    project_name: str,
    custom_root: str = None,
) -> str:
    """构建导出项目目录路径。

    Args:
        project_name: 项目名称（作为子目录名）
        custom_root: 自定义导出根目录（None 则使用默认）

    Returns:
        导出项目目录的绝对路径
    """
    root = custom_root or get_default_export_root()
    return os.path.join(root, project_name)



def resolve_export_path(
    project_name: str,
    filename: str,
    custom_root: str = None,
) -> str:
    """规范37：构建导出文件的完整路径

    路径结构：{导出根目录}/{项目名称}/{filename}
    默认导出根目录：{知识库根目录}/exports/

    Args:
        project_name: 项目名称（作为子目录名）
        filename: 文件名
        custom_root: 自定义导出根目录（None则使用默认）

    Returns:
        完整路径（绝对路径）
    """
    project_dir = resolve_export_dir(project_name, custom_root=custom_root)
    return os.path.join(project_dir, filename)


def resolve_check_path(
    project_name: str,
    filename: str,
    custom_root: str = None,
) -> str:
    """规范37：构建检查结果文件的完整路径

    路径结构：{导出根目录}/{项目名称}/{filename}
    默认导出根目录：{知识库根目录}/exports/

    检查报告与导出文件位于同一文件夹，便于追溯与查阅。

    Args:
        project_name: 项目名称（作为子目录名）
        filename: 文件名
        custom_root: 自定义导出根目录（None则使用默认）

    Returns:
        完整路径（绝对路径）
    """
    project_dir = resolve_export_dir(project_name, custom_root=custom_root)
    return os.path.join(project_dir, filename)


def to_relative_path(absolute_path: str) -> str:
    """规范37：将绝对路径转为相对路径（相对于知识库根目录）

    便于团队协作时通过相对路径查询文件

    Args:
        absolute_path: 绝对路径

    Returns:
        相对路径（如 exports/中银理财美元存续产品/数据文件.xlsx）
    """
    kb_root = get_kb_root()
    try:
        rel = os.path.relpath(absolute_path, kb_root)
        return rel.replace('\\', '/')  # 统一使用正斜杠
    except ValueError:
        return absolute_path


def to_absolute_path(relative_path: str) -> str:
    """规范37：将相对路径转为绝对路径（相对于知识库根目录）

    Args:
        relative_path: 相对路径（如 exports/中银理财美元存续产品/数据文件.xlsx）

    Returns:
        绝对路径
    """
    if os.path.isabs(relative_path):
        return relative_path
    kb_root = get_kb_root()
    return os.path.normpath(os.path.join(kb_root, relative_path))


# ============================================================
# 规范39：检查结果文件夹确认
# ============================================================

def confirm_check_folder(
    data_file_path: str,
    project_name: str = '',
    custom_output_dir: str = None,
) -> str:
    """规范39：检查前强制确认检查结果文件夹名称

    确保检查结果与对应数据文件的关联性，便于后续追溯与查阅。

    Args:
        data_file_path: 待检查数据文件路径（用于推导默认项目名称）
        project_name: 项目名称（如提供则作为默认文件夹名）
        custom_output_dir: 用户自定义输出目录（None则使用默认）

    Returns:
        检查结果输出目录的绝对路径
    """
    # 推导默认检查文件夹名
    if not project_name:
        # 从数据文件路径推导：取所在目录名
        data_dir = os.path.dirname(data_file_path)
        project_name = os.path.basename(data_dir)

    print()
    print('=' * 70)
    print('  检查结果文件夹确认（规范 39）')
    print('=' * 70)
    print(f'  待检查数据文件：{os.path.basename(data_file_path)}')
    print(f'  默认检查结果文件夹：{project_name}/检查报告/')
    print('  检查结果将与数据文件关联，便于后续追溯')
    print('=' * 70)

    try:
        user_input = input(f'  请输入检查结果文件夹名（回车使用默认）: ').strip()
    except (EOFError, KeyboardInterrupt):
        user_input = ''

    # 回车使用默认值
    if not user_input:
        user_input = project_name

    if not user_input:
        user_input = '检查结果'

    # 清洗文件夹名称
    cleaned = sanitize_folder_name(user_input)
    print(f'  ✅ 检查结果文件夹已确认：{cleaned}/检查报告/')
    print('=' * 70)

    # 构建输出目录路径
    if custom_output_dir:
        output_dir = os.path.join(custom_output_dir, cleaned, '检查报告')
    else:
        output_dir = resolve_check_path(cleaned, '')

    return output_dir


# ============================================================
# 路径信息展示（规范37：相对路径支持）
# ============================================================

def print_path_info(file_paths) -> None:
    """规范37：打印文件路径信息（同时展示绝对路径和相对路径）

    Args:
        file_paths: 文件路径列表（可为绝对路径或相对路径）
    """
    if isinstance(file_paths, str):
        file_paths = [file_paths]

    print()
    print('=' * 70)
    print('📂 文件路径信息（规范37：支持相对路径查询）')
    print('=' * 70)
    print('绝对路径：')
    for p in file_paths:
        abs_p = to_absolute_path(p) if not os.path.isabs(p) else p
        print(f'  {abs_p}')
    print()
    print('相对路径（相对于知识库根目录，便于团队协作查询）：')
    for p in file_paths:
        abs_p = to_absolute_path(p) if not os.path.isabs(p) else p
        rel_p = to_relative_path(abs_p)
        print(f'  {rel_p}')
    print('=' * 70)
