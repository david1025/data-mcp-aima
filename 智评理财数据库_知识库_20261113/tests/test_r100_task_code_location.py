#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_r100_task_code_location - 规范 37.1 强制门禁测试

验证任务专属单次代码未违规存入 scripts/ 或仓库根目录。
任务专属代码必须存入对应任务的导出结果同级目录（output_dir）。

规范 37.1 定义（数据提取规范.md）：
  任务专属单次代码包括：run_task*、_tmp_*、_diag*、diagnose*、_smoke_*、
  任务级重建/修复脚本、任务专属测试代码等。
  这些代码必须存入 exports/{项目名称}/ 或 6、批量测试/测试数据/<主题>/<任务N、任务名称>/，
  严禁存入 scripts/（仅存放全场景通用共性代码）。

版本: v1.0
创建日期: 2026-08-02
"""

import os
import re
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(REPO_ROOT, 'scripts')

# 任务专属代码文件名模式（规范 37.1）
# 匹配前缀：run_task、_tmp、_diag、diagnose、_smoke
TASK_CODE_PATTERNS = [
    re.compile(r'^run_task', re.IGNORECASE),
    re.compile(r'^_tmp', re.IGNORECASE),
    re.compile(r'^_diag', re.IGNORECASE),
    re.compile(r'^diagnose', re.IGNORECASE),
    re.compile(r'^_smoke', re.IGNORECASE),
]


def _is_task_specific_code(filename: str) -> bool:
    """判断文件名是否匹配任务专属代码模式"""
    if not filename.endswith('.py'):
        return False
    name_without_ext = os.path.splitext(filename)[0]
    return any(p.search(name_without_ext) for p in TASK_CODE_PATTERNS)


def test_no_task_code_in_scripts_dir():
    """规范 37.1：scripts/ 目录中不得存在任务专属单次代码

    scripts/ 仅存放全场景通用共性代码，任务专属代码应存入
    对应任务的 output_dir（exports/{项目名称}/ 或 6、批量测试/测试数据/.../）。
    """
    if not os.path.isdir(SCRIPTS_DIR):
        pytest.skip('scripts/ 目录不存在')

    violations = []
    for filename in os.listdir(SCRIPTS_DIR):
        filepath = os.path.join(SCRIPTS_DIR, filename)
        if not os.path.isfile(filepath):
            continue
        if _is_task_specific_code(filename):
            violations.append(filepath)

    assert not violations, (
        f'规范 37.1 违规：以下任务专属代码文件存入了 scripts/ 目录（应存入 output_dir）：\n'
        + '\n'.join(f'  - {v}' for v in violations)
    )


def test_no_task_code_in_repo_root():
    """规范 37.1：仓库根目录中不得存在任务专属单次代码

    仓库根目录仅存放导航文档（README.md 等）和顶层目录结构，
    任务专属代码应存入对应任务的 output_dir。
    """
    violations = []
    for filename in os.listdir(REPO_ROOT):
        filepath = os.path.join(REPO_ROOT, filename)
        if not os.path.isfile(filepath):
            continue
        if _is_task_specific_code(filename):
            violations.append(filepath)

    assert not violations, (
        f'规范 37.1 违规：以下任务专属代码文件存入了仓库根目录（应存入 output_dir）：\n'
        + '\n'.join(f'  - {v}' for v in violations)
    )


def test_no_task_code_in_tests_root():
    """规范 37.1：tests/ 根目录中不得存在任务专属单次代码

    tests/ 根目录仅存放通用契约测试和清理测试，
    任务专属测试代码应存入对应任务的 output_dir。
    """
    tests_dir = os.path.join(REPO_ROOT, 'tests')
    if not os.path.isdir(tests_dir):
        pytest.skip('tests/ 目录不存在')

    violations = []
    for filename in os.listdir(tests_dir):
        filepath = os.path.join(tests_dir, filename)
        if not os.path.isfile(filepath):
            continue
        if _is_task_specific_code(filename):
            violations.append(filepath)

    assert not violations, (
        f'规范 37.1 违规：以下任务专属代码文件存入了 tests/ 根目录（应存入 output_dir）：\n'
        + '\n'.join(f'  - {v}' for v in violations)
    )


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
