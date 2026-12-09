#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_basic_info - 基础产品信息导出模块（v1.0.0）

版本: v1.0.0
创建日期: 2026-07-27

职责：
    基础产品信息的查询与导出入口。
    封装 mysql_query_basic_info + export_unified_excel 的完整导出流程。

模块化设计：
    - 字段定义：basic_info_fields.py（本目录）
    - 查询引擎：scripts/query_engine.py::mysql_query_basic_info（保留原位置，被多模块复用）
    - 导出引擎：scripts/query_engine.py::export_unified_excel（通用导出，所有主题共用）
    - 确认流程：scripts/export_confirmation.py::confirm_before_export（通用确认）
    - 路径管理：scripts/path_manager.py（规范 37/38/39）

引用机制：
    本模块为基础信息主题的**独立 CLI 导出入口**。
    注意：`task_router.py` 的基础信息适配器（`adapters/basic_info.py`）实际走
    `query_engine` 通用链路（`mysql_query_basic_info` + `export_unified_excel`），
    **不经由本模块**；本模块仅供命令行/独立调用使用。
"""

__version__ = '1.0.0'

import importlib.util
import os
import sys
import argparse
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parents[0]
_KB_PATH_FILE = _PROJECT_ROOT / 'scripts' / 'kb_path.py'
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

import pandas as pd

# 字段定义（本目录模块）
from basic_info_fields import (
    DEFAULT_BASIC_FIELDS_ORDER,
    DEFAULT_BASIC_FIELDS_CN,
    PRODUCT_DIMENSION_FIELDS_ORDER,
    DIMENSION_FIELD_RULES,
    get_dimension_fields_order,
    filter_fields_by_dimension,
)

# 查询引擎（scripts/ 下共享模块）
from query_engine import (
    mysql_query_basic_info,
    export_unified_excel,
    filter_allowed_fields,
)


def query_basic_info(
    db,
    org_ids: List[int],
    target_date: str,
    fields_cn: Optional[List[str]] = None,
    logger=None,
    survival_type: str = 'point',
    date_range: Optional[Tuple[str, str]] = None,
    product_dimension: str = 'sub',
    include_fee: bool = False,
    enable_dedupe: bool = True,
    return_id_sets: bool = False,
    new_issue_date_field: str = 'actual_start_date',
):
    """查询基础产品信息

    封装 mysql_query_basic_info，提供默认字段列表。

    Args:
        db: 数据库连接对象
        org_ids: 机构 ID 列表
        target_date: 统计日期（YYYY-MM-DD）
        fields_cn: 导出字段列表（默认为 DEFAULT_BASIC_FIELDS_ORDER）
        logger: 日志对象
        survival_type: 存续模式（point/point_today/range/no_date_founded/no_date_established/no_filter/new_issue）
        date_range: 存续区间（range 模式需要）
        product_dimension: 产品维度（sub/product）
        include_fee: 是否包含费率字段
        enable_dedupe: 是否去重
        return_id_sets: 是否返回 4 ID 集合
        new_issue_date_field: 新发模式日期字段

    Returns:
        DataFrame 或 (DataFrame, id_sets) 元组
    """
    if fields_cn is None:
        fields_cn = get_dimension_fields_order(product_dimension)

    return mysql_query_basic_info(
        db=db,
        target_org_ids=org_ids,
        target_date=target_date,
        fields_cn=fields_cn,
        logger=logger,
        include_fee=include_fee,
        survival_type=survival_type,
        date_range=date_range,
        product_dimension=product_dimension,
        enable_dedupe=enable_dedupe,
        return_id_sets=return_id_sets,
        new_issue_date_field=new_issue_date_field,
    )


def export_basic_info(
    db,
    org_ids: List[int],
    target_date: str,
    export_name: str,
    output_dir: str,
    fields_cn: Optional[List[str]] = None,
    survival_type: str = 'point',
    date_range: Optional[Tuple[str, str]] = None,
    product_dimension: str = 'sub',
    overview_config: Optional[dict] = None,
    check_requirement_spec: Optional[dict] = None,
    logger=None,
    non_interactive: bool = True,
):
    """基础产品信息导出入口

    完整流程：查询基本信息 -> 导出 Excel（含概览 sheet） -> 自动检查报告

    Args:
        db: 数据库连接对象
        org_ids: 机构 ID 列表
        target_date: 统计日期
        export_name: 导出项目名称
        output_dir: 输出目录
        fields_cn: 导出字段列表
        survival_type: 存续模式
        date_range: 存续区间
        product_dimension: 产品维度
        overview_config: 概览配置
        check_requirement_spec: 检查规则配置
        logger: 日志对象
        non_interactive: 是否非交互模式

    Returns:
        导出文件路径
    """
    if fields_cn is None:
        fields_cn = get_dimension_fields_order(product_dimension)

    # Step 1: 查询基本信息
    if logger:
        logger.info(f'[基础产品信息] 查询数据：org_ids={org_ids}, date={target_date}, survival={survival_type}')
    df = query_basic_info(
        db=db,
        org_ids=org_ids,
        target_date=target_date,
        fields_cn=fields_cn,
        logger=logger,
        survival_type=survival_type,
        date_range=date_range,
        product_dimension=product_dimension,
    )
    if logger:
        logger.info(f'[基础产品信息] 查询到 {len(df)} 条记录')

    # Step 2: 导出 Excel（含概览 + 自动检查）
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_path = os.path.join(output_dir, f'{export_name}_导出_{timestamp}.xlsx')
    os.makedirs(output_dir, exist_ok=True)

    result_path = export_unified_excel(
        df_summary=df,
        es_results={},
        df_basic_raw=df,
        output_path=output_path,
        overview_config=overview_config,
        check_requirement_spec=check_requirement_spec,
        logger=logger,
    )

    if logger:
        logger.info(f'[基础产品信息] 导出完成：{result_path}')

    return result_path


def main(non_interactive: bool = False, logger=None):
    """CLI 入口"""
    if logger is None:
        try:
            from my_log import MyLogger
            logger = MyLogger(name=f'basic_info_{datetime.now().strftime("%Y%m%d_%H%M%S")}')
        except Exception:
            import logging
            logger = logging.getLogger('basic_info')
            if not logger.handlers:
                logging.basicConfig(level=logging.INFO)

    logger.info(f'基础产品信息导出模块 v{__version__}')
    logger.info('本模块为基本信息导出的独立入口，封装了查询和导出流程。')
    logger.info('实际批量导出请通过 task_router._exec_basic_info 调用。')
    return None


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='基础产品信息导出')
    parser.add_argument('--non-interactive', action='store_true',
                        help='非交互模式（使用默认配置）')
    args = parser.parse_args()
    main(non_interactive=args.non_interactive)
