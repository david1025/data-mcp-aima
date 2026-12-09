#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
kb_path - 统一 sys.path 模板（所有知识库脚本的统一入口）

版本: v1.1.0
创建日期: 2026-07-02
最后更新: 2026-07-02

使用方法（每个脚本顶部 3 行即可）：

    from kb_path import setup_path
    setup_path()

或者更简洁：

    import kb_path  # 自动设置

特性：
  1. 不依赖绝对路径（项目移位置不影响）
  2. 自动推导 scripts/、智评理财数据库/、E:/AI/knowledge 三个根目录
  3. 每个脚本独立调用，不污染全局 sys.path

适用规范：知识库_文档版本管理规范 v1.0（规范 20）
"""

import os
import sys

__version__ = '1.1.0'
__all__ = [
    'setup_path',
    'get_kb_root',
    'get_ai_knowledge_root',
    'get_project_root',
    'get_scripts_dir',
]


def _get_current_file_dir() -> str:
    """获取当前文件所在目录（兼容直接运行和导入）"""
    # __file__ 可能不存在（直接 exec），用 fallback
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:
        return os.getcwd()


def get_scripts_dir() -> str:
    """获取 scripts 目录（支持 `from scripts import kb_path` 的统一入口）"""
    return os.path.dirname(os.path.abspath(__file__))


def get_ai_knowledge_root() -> str:
    """获取 E:/AI/knowledge 根目录（存放 mydb_module.py、field_maps.py、es_query_examples.py）"""
    return r'E:\AI\knowledge'


def get_ai_knowledge_subdirs() -> list:
    """
    获取 E:/AI/knowledge 下所有需要的子目录：
      - 参考内容/理财基础数据库/（mydb_module.py、my_log.py、Param_Data.py）
      - 参考内容/理财ES数据库/（field_maps.py、es_query_examples.py）
    """
    return [
        r'E:\AI\knowledge\参考内容\理财基础数据库',
        r'E:\AI\knowledge\参考内容\理财ES数据库',
    ]


def get_kb_root() -> str:
    """
    获取知识库根目录 e:/AI/knowledge/cyd_knowledge

    通过本文件位置推导：
      - 本文件 = scripts/_path_utils.py
      - 上级目录 = scripts/
      - 再上级 = 智评理财数据库/
      - 再上级 = 数据库架构/
      - 再上级 = 职业经验/
      - 再上级 = career/
      - 再上级 = cyd_knowledge/
    """
    return get_project_root()


def get_project_root() -> str:
    """
    获取项目根目录 = 智评理财数据库/

    通过本文件位置推导：
      - 本文件 = scripts/_path_utils.py
      - 上级目录 = scripts/.. = 智评理财数据库/
    """
    return os.path.dirname(get_scripts_dir())


def setup_path(verbose: bool = False) -> None:
    """
    设置知识库统一 sys.path

    优先级（高 -> 低，确保本地项目目录优先于外部参考目录）：
      1. 项目根目录 = 智评理财数据库/
      2. 项目 scripts 目录（es_client、field_maps、base_db_field_registry 等）
      3. E:/AI/knowledge/参考内容/理财ES数据库/（es_query_examples 等补充）
      4. E:/AI/knowledge/参考内容/理财基础数据库/（mydb_module、my_log、Param_Data）

    说明（v1.1 修订）：
      field_maps.py 已复制到 scripts/ 目录进行持久化整合（规范：底层架构自包含），
      通过本函数确保 scripts_dir 优先级高于外部 理财ES数据库 目录，
      使 import field_maps 加载本地副本而非外部文件。
    """
    ai_subdirs = get_ai_knowledge_subdirs()
    scripts_dir = get_scripts_dir()
    project_dir = get_project_root()      # 智评理财数据库/

    # 期望优先级顺序（高 -> 低）
    paths = [project_dir, scripts_dir] + list(ai_subdirs)

    # 先移除已存在的同名条目，避免重复及优先级错乱
    # （调用方可能已 insert scripts_dir，导致下方 not in 检查跳过，反而让外部目录抢占优先级）
    for p in paths:
        while p in sys.path:
            sys.path.remove(p)

    # 按逆序 insert(0)，使 paths[0] 最终位于 sys.path[0]（最高优先级）
    for p in reversed(paths):
        if p and os.path.exists(p):
            sys.path.insert(0, p)

    if verbose:
        print(f'[kb_path] 智评理财数据库根目录: {project_dir}')
        print(f'[kb_path] scripts 目录: {scripts_dir}')
        for sd in ai_subdirs:
            print(f'[kb_path] 知识库子目录: {sd}')


# 自动执行（import 即生效）
setup_path()
