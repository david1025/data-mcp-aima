#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
template_new_database - 复用到其他数据库的模板

版本: v1.1.0
创建日期: 2026-07-03
最后更新: 2026-07-03
修订历史:
  v1.0 (2026-07-03): 初始版本

使用：
    1. 复制本文件到新数据库目录（如 `career/职业经验/数据库架构/基金数据库/scripts/`）
    2. 修改下面的 4 个核心配置
    3. 调整 `MYSQL_TABLES` 和 `ES_INDICES`
    4. 跑测试 → 跑端到端

    cp scripts/template_new_database.py <新数据库>/scripts/quick_export.py
    # 编辑 quick_export.py，修改配置
    python quick_export.py
"""

import argparse
import importlib.util
import os
import sys
from datetime import datetime

__version__ = '1.1.0'

# 统一通过 kb_path 建立模板脚本目录引导，保留 SCRIPTS_DIR 兼容变量。
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402,F401

# ============================================================
# 核心配置（按实际情况修改）
# ============================================================

DB_NAME = 'YOUR_DATABASE_NAME'  # ← 修改：MySQL 数据库名
TARGET_DATE = datetime.now().strftime('%Y-%m-%d')
TARGET_ORG_IDS = [1]  # ← 修改：机构 ID 列表

# 用户字段
USER_FIELDS_CN = [
    '产品名称', '产品状态', '风险等级', '产品实际成立日期',
]  # ← 修改：用户想要的中文字段

# MySQL 默认字段（与 query_engine.py 保持一致）
DEFAULT_BASIC_FIELDS_CN = [
    '子产品ID', '产品ID', '子产品名称', '母产品名称', '登记编码',
    '发行机构销售代码', '发行机构', '发行机构类型',
    '产品实际成立日期', '产品实际结束日期',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集方式', '募集币种',
    '最短持有期限', '是否初始份额', '子产品主标识',
    '是否多份额',
]  # ← 修改：保留 20 个默认字段

# ES 字段（按 category）
ES_FIELDS_BY_CATEGORY = {
    'main': ['产品名称', '产品状态', '风险等级'],
    'performance': ['年化收益率', '最大回撤', '夏普比率', '波动率'],
    'fee': [],  # 默认不导出费率
}  # ← 修改：ES 索引对应的字段

# ES 配置
ES_HOST = 'http://YOUR_ES_HOST:9200'  # ← 修改：ES 地址
ES_INDEX_PREFIX = 'YOUR_INDEX_PREFIX'  # ← 修改：ES 索引前缀

# 输出配置
OUTPUT_DIR = './exports'  # ← 修改：输出目录
OUTPUT_PREFIX = '导出文件名'  # ← 修改：文件名前缀

# 费率黑名单（必含）
FEE_RELATED_CN = {
    '费率日期', '销售费', '托管费', '固定管理费', '申购费', '赎回费', '其他费用',
    '费率总计', '销售服务费',
    # ... 添加你数据库的费率字段
}  # ← 修改：填写所有费率相关字段（中英文）


# ============================================================
# 主流程（无需修改）
# ============================================================

def main():
    print('=' * 60)
    print(f'智评理财数据库模板 - 导出 {DB_NAME} {TARGET_DATE} 数据')
    print('=' * 60)

    import mydb_module as mm
    import my_log
    from query_engine import (
        mysql_query_basic_info,
        es_query_all_categories,
        build_summary_table,
        export_unified_excel,
        filter_allowed_fields,
    )
    from es_client import get_es_client

    logger = my_log.MyLogger(name=f'export_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    try:
        db = mm.CMyDb(dbname=DB_NAME)
        es = get_es_client()

        # Step 1: MySQL 基础信息
        df_basic = mysql_query_basic_info(
            db=db,
            target_org_ids=TARGET_ORG_IDS,
            target_date=TARGET_DATE,
            fields_cn=USER_FIELDS_CN,
            logger=logger,
        )

        # Step 2: ES 查询
        es_results = es_query_all_categories(
            es_client=es,
            df_basic=df_basic,
            es_fields_by_category=ES_FIELDS_BY_CATEGORY,
            logger=logger,
        )

        # Step 3: 主汇总表
        df_summary = build_summary_table(df_basic, es_results, logger=logger)

        # Step 4: 导出
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        xlsx_path = os.path.join(OUTPUT_DIR, f'{OUTPUT_PREFIX}_{timestamp}.xlsx')

        export_unified_excel(
            df_summary=df_summary,
            es_results=es_results,
            df_basic_raw=df_basic,
            output_path=xlsx_path,
            logger=logger,
            # 模板必须传 overview_config（确保概览 sheet 和检查报告都有中文解释）
            overview_config={
                'product_dimension': 'sub',
                'target_date': TARGET_DATE,
                'date_method': 'exact_date',
                'survival_type': 'point',
                'org_scope': '',
            },
            overview_extra_info={
                'fields_scope': '默认字段（规范 12）',
                '数据源': 'MySQL + ES',
            },
        )

        print(f'\n✅ 导出成功: {xlsx_path}')
        print(f'   主表: {len(df_summary)} 行 × {len(df_summary.columns)} 列')

    except Exception as e:
        logger.error(f'导出失败: {e}')
        import traceback
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='智评理财数据库模板导出')
    parser.add_argument('--org-ids', nargs='+', type=int, default=TARGET_ORG_IDS)
    parser.add_argument('--target-date', default=None)
    parser.add_argument('--output-dir', default=OUTPUT_DIR)
    args = parser.parse_args()

    TARGET_ORG_IDS = args.org_ids
    if args.target_date:
        TARGET_DATE = args.target_date
    OUTPUT_DIR = args.output_dir

    main()
