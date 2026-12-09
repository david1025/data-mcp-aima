#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_shelf_order_cmb - 指定银行货架顺序导出（v2.0 重构版；v2.3 起机构必填）

版本: v2.2.0
创建日期: 2026-07-25
重构日期: 2026-07-25

本版本针对 v1.0 测试发现的6类问题进行系统性重构：
  1. 导出路径：使用 path_manager 规范37/38/39，默认 智评理财数据库/exports/{项目名}/
  2. 用户确认：集成 export_confirmation.confirm_before_export() 完整7步确认
  3. 字段顺序：完整35字段（基础库21 + 货架数据14），符合用户要求
  4. 数据完整性：复用 export_shelf_data 的跨库关联（子产品+母产品+机构+分类+货架体系）
  5. 概览文件：使用 export_overview.generate_shelf_export_overview() 生成共享概览
  6. 检查报告：使用 data_check_analyzer.run_data_check() 标准检查引擎

运行方式：
  python export_shelf_order_cmb.py                          # 交互式（默认）
  python export_shelf_order_cmb.py --non-interactive        # 非交互式（用于测试）
"""

import importlib.util
import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import mydb_module as mm
import my_log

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
import kb_path
from path_manager import (
    get_default_export_root,
    resolve_export_path,
    sanitize_folder_name,
)
from export_confirmation import confirm_before_export, log_confirm_audit
from export_overview import generate_shelf_export_overview
from export_sheet_constants import MAIN_DATA_SHEET_NAME
from check_report_runtime import generate_shelf_check_report_bundle
from data_extraction_utils import (
    extract_yield_range,
    apply_yes_no_columns,
    apply_dict_labels_batch,
    yes_no,
)
from field_value_maps import FIELD_VALUE_MAPS, apply_local_value_map

# 复用 export_shelf_data 的核心函数
from export_shelf_data import (
    enrich_shelf_label_source,
    enrich_base_library_info,
    build_export_df,
)
from shelf_data_utils import (
    resolve_shelf_order_source,
    validate_order_number,
    classify_yield_type,
    apply_conditional_yield_range,
    SHELF_LABEL_DATA_TABLE,
    apply_default_sort_and_uniqueness_check,
    SHELF_DETAIL_SORT_CONFIG,
    SHELF_DETAIL_UNIQUE_FIELDS,
)

__version__ = '2.2.0'

# ============================================================
# 默认配置
# ============================================================

# v2.3：目标银行不得在代码内默认，必须由调用方按用户提示词/确认项显式传入
TARGET_BANK_NAME = None
# v2.1.7：不硬编码日期，使用 None 表示当前日期
DEFAULT_TARGET_DATE = None
DEFAULT_SPIDER_ORDER = 2
APP_DB_KEY = 'lh_dc_wealth_investment'
BASE_DB_KEY = 'lh_dc_wealth_investment'


def clean_previous_export_files(project_dir, export_name=None, logger=None):
    """清理项目目录下之前生成的导出结果文件和检查报告文件（v2.1.3 新增）

    防止新旧文件混淆。每次执行导出前必须调用此函数清理目标项目目录。

    清理范围（v2.1.4 加强 — 彻底清理项目目录下所有由本系统生成的文件）：
      - {export_name}_导出_*.xlsx         （导出结果 Excel）
      - {export_name}_导出_*_概览.md       （概览 MD）
      - {export_name}_检查_*.md           （汇总检查报告）
      - {export_name}_检查附表_*.xlsx     （检查附表）
      - {export_name}_检查附表_*_*.xlsx   （拆分附表 _1.xlsx, _2.xlsx）
      - {export_name}_检查报告_*.md       （旧版检查报告，兼容）
      - {export_name}_修正清单_*.xlsx     （修正清单）
      - {export_name}_*.md / *.xlsx        （项目名下历史文件兜底）
      - 分sheet页检查报告/ 子目录         （分项检查报告子目录）
      - 检查报告/ 子目录                  （旧版检查报告子目录，兼容清理）

    安全保护（v2.1.4 加强）：
      - 仅删除以 export_name 命名前缀的项目文件
      - 必须传 export_name 才能启用项目名前缀清理（否则只清理通用文件）
      - 任何删除操作都有 try/except 保护
      - 不会误删用户手动放入的项目目录文件

    Args:
        project_dir: 项目目录路径
        export_name: 导出项目名称（v2.1.4 新增），用于精确匹配项目文件
        logger: 日志对象
    """
    import glob

    if not project_dir or not os.path.isdir(project_dir):
        return 0

    deleted = 0
    try:
        # 1. 删除主目录下的旧文件
        # v2.1.4 加强：基于 export_name 精确匹配（防止误删其他文件）
        if export_name:
            # 安全模式：仅删除 export_name 开头的项目文件
            patterns = [
                os.path.join(project_dir, f'{export_name}_导出_*.xlsx'),
                os.path.join(project_dir, f'{export_name}_导出_*_概览.md'),
                os.path.join(project_dir, f'{export_name}_概览.md'),
                os.path.join(project_dir, f'{export_name}_检查_*.md'),
                os.path.join(project_dir, f'{export_name}_检查报告_*.md'),
                os.path.join(project_dir, f'{export_name}_检查附表_*.xlsx'),
                os.path.join(project_dir, f'{export_name}_检查附表_*_*.xlsx'),  # 拆分附表
                os.path.join(project_dir, f'{export_name}_修正清单_*.xlsx'),
                # 兜底：项目名下所有 .md 和 .xlsx
                os.path.join(project_dir, f'{export_name}_*.md'),
                os.path.join(project_dir, f'{export_name}_*.xlsx'),
            ]
        else:
            # 兼容旧版：使用通配符
            patterns = [
                os.path.join(project_dir, '*_导出_*.xlsx'),
                os.path.join(project_dir, '*_导出_*_概览.md'),
                os.path.join(project_dir, '*_概览.md'),
                os.path.join(project_dir, '*_检查_*.md'),
                os.path.join(project_dir, '*_检查报告_*.md'),
                os.path.join(project_dir, '*_检查附表_*.xlsx'),
                os.path.join(project_dir, '*_修正清单_*.xlsx'),
            ]
        for pattern in patterns:
            for f in glob.glob(pattern):
                try:
                    os.remove(f)
                    deleted += 1
                    if logger:
                        logger.info(f'  [清理] 删除旧文件: {os.path.basename(f)}')
                except Exception as e:
                    if logger:
                        logger.warn(f'  [清理] 删除失败 {f}: {e}')

        # 2. 删除分sheet页检查报告子目录（如果存在）
        sheet_subdir = os.path.join(project_dir, '分sheet页检查报告')
        if os.path.isdir(sheet_subdir):
            try:
                import shutil
                shutil.rmtree(sheet_subdir)
                if logger:
                    logger.info(f'  [清理] 删除子目录: 分sheet页检查报告/')
            except Exception as e:
                if logger:
                    logger.warn(f'  [清理] 删除子目录失败: {e}')

        # 3. 兼容清理：删除旧版"检查报告"子目录
        old_check_dir = os.path.join(project_dir, '检查报告')
        if os.path.isdir(old_check_dir):
            try:
                import shutil
                shutil.rmtree(old_check_dir)
                if logger:
                    logger.info(f'  [清理] 删除旧版子目录: 检查报告/')
            except Exception as e:
                if logger:
                    logger.warn(f'  [清理] 删除旧版子目录失败: {e}')

    except Exception as e:
        if logger:
            logger.warn(f'[清理] 整体清理异常: {e}')

    if deleted > 0 and logger:
        logger.info(f'[清理] 共清理 {deleted} 个旧文件')
    return deleted


def resolve_bank_org_id(base_db, bank_name, logger=None):
    """通过 org_name 精确匹配查询银行 org_id"""
    aliases = [bank_name]
    if not bank_name.endswith('股份有限公司'):
        aliases.append(f'{bank_name}股份有限公司')
    for alias in aliases:
        sql = (
            f"SELECT id, org_name FROM lh_dc_wealth_org "
            f"WHERE org_name = '{alias}' AND valid = 1 LIMIT 1"
        )
        if logger:
            logger.info(f'[银行解析] 精确匹配: {alias}')
        r = base_db.read_data(sql)
        if r:
            return r[0]['id'], r[0]['org_name']
    if logger:
        logger.warn(f'[银行解析] 未找到银行: {bank_name}')
    return None, None


def query_cmb_shelf_data(app_db, org_id, target_date, spider_order, logger=None):
    """查询指定银行在目标日期第二次采集的货架数据

    数据源：每日货架详情表（resolve_shelf_order_source()）
    使用 prefer_second 模式去重，保留第二次采集数据
    """
    from datetime import timedelta
    _next_date = (datetime.strptime(target_date, '%Y-%m-%d') + timedelta(days=1)).strftime('%Y-%m-%d')

    where_clause = (
        f"valid = 1 "
        f"AND org_id = {org_id} "
        f"AND data_capture_time >= '{target_date} 00:00:00' "
        f"AND data_capture_time < '{_next_date} 00:00:00' "
        f"AND spider_order = {spider_order}"
    )

    cols = (
        'id, org_id, sale_agency, product_code, app_product_id, product_name, sale_code, '
        'shelf_label, order_number, sale_status, sale_status_std, '
        'shelf_yield, shelf_yield_type, issuer_agency, num_of_purchase, '
        'data_capture_time, spider_order, '
        'create_time, update_time'
    )

    # 使用 resolve_shelf_order_source() 确保数据源正确
    source_table = resolve_shelf_order_source()
    sql = (
        f'SELECT {cols} FROM {source_table} '
        f'WHERE {where_clause} '
        f'ORDER BY shelf_label, CAST(order_number AS UNSIGNED) ASC '
        f'LIMIT 200000'
    )

    if logger:
        logger.info(f'[货架数据] 查询 org_id={org_id}, date={target_date}, spider_order={spider_order}')
        logger.info(f'  数据源表: {source_table}（每日货架详情表，由 resolve_shelf_order_source() 路由）')

    r = app_db.read_data(sql)
    df = pd.DataFrame(r) if r else pd.DataFrame()

    if logger:
        logger.info(f'  货架数据查询结果: {len(df)} 行')

    return df

def write_excel_with_overview(out_df, export_dir, export_name, timestamp,
                                org_id, bank_name, target_date, spider_order):
    """导出 Excel（含概览Sheet）"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment

    xlsx_path = resolve_export_path(export_name, f'{export_name}_导出_{timestamp}.xlsx')
    os.makedirs(os.path.dirname(xlsx_path), exist_ok=True)

    # v2.1.5 修复：如果 xlsx_path 已存在，先删除（避免历史文件残留）
    if os.path.exists(xlsx_path):
        try:
            os.remove(xlsx_path)
        except PermissionError:
            pass

    wb = Workbook()
    df_summary = pd.DataFrame([{
        '银行': bank_name,
        '货架统计日期': target_date,
        '采集频次': f'第{spider_order}次',
        '记录数': len(out_df),
        '字段数': len(out_df.columns),
    }])
    generate_shelf_export_overview(
        wb=wb,
        output_path=xlsx_path,
        export_name=export_name,
        df_summary=df_summary,
        org_scope=f'{bank_name}（org_id={org_id}）',
        stats_date=target_date,
        data_source=f'每日货架详情表（{resolve_shelf_order_source()}）',
        base_join_desc='子产品表+母产品表+机构表+分类表+货架体系表',
        sheet_count=1,
        total_records=len(out_df),
        filter_rule=f'机构={bank_name}，第{spider_order}次采集',
        export_scope='指定机构指定采集频次的货架顺序明细',
        extra_info={
            '采集频次': f'第{spider_order}次',
            '导出字段数': len(out_df.columns),
            '货架顺序字段': '货架顺序（来源：order_number，已从产品排序更名）',
            '数据源路由': 'resolve_shelf_order_source()',
        },
    )

    # 数据Sheet（v2.1.5 修复：删除所有非概览的 sheet 防止累积）
    # 之前用'create_sheet'仍可能出现57364行，怀疑是 openpyxl 内部缓存问题
    # 改为：先列出所有非概览的 sheet，全部删除，再创建新 sheet
    for _sn in list(wb.sheetnames):
        if _sn != '导出概览':
            del wb[_sn]
    ws_data = wb.create_sheet(MAIN_DATA_SHEET_NAME)
    headers = list(out_df.columns)
    for j, h in enumerate(headers, start=1):
        cell = ws_data.cell(row=1, column=j, value=h)
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='2F5496')
        cell.alignment = Alignment(horizontal='center', vertical='center')

    date_cols = {'货架统计日期', '产品实际成立日期', '产品实际结束日期'}
    for i, row in out_df.iterrows():
        for j, col in enumerate(headers, start=1):
            val = row[col]
            cell = ws_data.cell(row=i + 2, column=j, value=val if pd.notna(val) else None)
            if col == '货架顺序' and val is not None and not pd.isna(val):
                cell.number_format = '0'
            if col in date_cols and val is not None and not pd.isna(val):
                cell.number_format = 'yyyy-mm-dd'
    # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
    from disclaimer_sheet import add_disclaimer_sheet
    add_disclaimer_sheet(wb)
    wb.save(xlsx_path)
    return xlsx_path, wb


def generate_overview_md(export_name, timestamp, xlsx_path, org_id, bank_name,
                          target_date, spider_order, out_df, df_raw):
    """生成独立概览MD文件（规范33）"""
    overview_md_path = xlsx_path.replace('.xlsx', '_概览.md')

    df_summary = pd.DataFrame([{
        '银行': bank_name,
        '货架统计日期': target_date,
        '采集频次': f'第{spider_order}次',
        '记录数': len(out_df),
        '字段数': len(out_df.columns),
    }])

    extra_info = {
        '采集频次': f'第{spider_order}次',
        '查询原始行数': len(df_raw),
        '导出字段数': len(out_df.columns),
        '货架顺序字段': '货架顺序（来源：order_number，已从产品排序更名）',
        '数据源路由': 'resolve_shelf_order_source()',
        '基础库关联': '子产品表+母产品表+机构表+分类表+货架体系表',
    }

    try:
        overview, md_path = generate_shelf_export_overview(
            wb=None,
            output_path=xlsx_path,
            export_name=export_name,
            df_summary=df_summary,
            org_scope=f'{bank_name}（org_id={org_id}）',
            stats_date=target_date,
            data_source=f'每日货架详情表（{resolve_shelf_order_source()}）',
            base_join_desc='子产品表+母产品表+机构表+分类表+货架体系表',
            sheet_count=1,
            total_records=len(out_df),
            filter_rule=f'机构={bank_name}，第{spider_order}次采集',
            export_scope='指定机构指定采集频次的货架顺序明细',
            extra_info=extra_info,
        )
        return md_path
    except Exception as e:
        # 兜底：手动生成概览MD
        with open(overview_md_path, 'w', encoding='utf-8') as f:
            f.write(f'# {export_name} - 导出概览\n\n')
            f.write(f'**生成时间**: {timestamp}\n\n')
            f.write(f'**输出结果路径**: `{xlsx_path}`\n\n')
            f.write('---\n\n## 核心信息\n\n')
            f.write(f'| 项目 | 值 |\n|------|----|\n')
            f.write(f'| 导出名称 | {export_name} |\n')
            f.write(f'| 机构范围 | {bank_name}（org_id={org_id}） |\n')
            f.write(f'| 统计日期 | {target_date} |\n')
            f.write(f'| 输出结果路径 | {xlsx_path} |\n')
            f.write(f'| 概览结果路径 | {overview_md_path} |\n')
            f.write(f'| 采集频次 | 第{spider_order}次 |\n')
            f.write(f'| 数据来源 | 每日货架详情表（{resolve_shelf_order_source()}） |\n')
            f.write(f'| 产品维度 | 子产品维度 |\n')
            f.write(f'| 总记录数 | {len(out_df)} |\n')
            f.write(f'| 导出字段数 | {len(out_df.columns)} |\n')
            f.write(f'| 基础库关联 | 子产品表+母产品表+机构表+分类表+货架体系表 |\n\n')
            f.write('## 导出字段清单\n\n')
            f.write('| 序号 | 字段名 |\n|------|--------|\n')
            for i, col in enumerate(out_df.columns, start=1):
                mark = '⭐' if col == '货架顺序' else ''
                f.write(f'| {i} | {col} {mark} |\n')
        return overview_md_path


def build_check_report_bundle(*, xlsx_path, export_dir, export_name, timestamp,
                              all_sheets, target_date, spider_order, logger=None):
    """构建指定银行货架顺序导出的检查报告包并委托共享运行时执行。"""
    requirement_spec = {
        'product_scope': {
            'task_category': '货架数据',
            'export_source': 'shelf_order_cmb',
            'product_dimension': 'sub',
            'dimension': 'sub',
            'target_date': target_date,
            'survival_type': 'no_filter',
            'date_method': 'exact_date',
            'org_scope': TARGET_BANK_NAME,
            'lookback_start_date': '2019-01-01',
        },
        'uniqueness_fields': [
            '货架统计日期', '第几次更新',
            '一级货架', '二级货架', '三级货架', '四级货架', '货架顺序',
        ],
        'uniqueness_dimension': 'shelf',
        'uniqueness_composite_enabled': True,
        'uniqueness_date_type': '货架统计日期',
    }
    basic_info_rows = [
        ('导出名称', export_name),
        ('目标银行', TARGET_BANK_NAME),
        ('统计日期', str(target_date)),
        ('采集频次', f'第{spider_order}次'),
        ('数据来源', f'每日货架详情表（{resolve_shelf_order_source()}）'),
        ('基础库关联', '子产品表+母产品表+机构表+分类表+货架体系表'),
        ('检查范围', '1 个业务 sheet（排除导出概览）'),
        ('专题范围', f'{TARGET_BANK_NAME}货架顺序明细'),
    ]
    return generate_shelf_check_report_bundle(
        xlsx_path=xlsx_path,
        export_dir=export_dir,
        export_name=export_name,
        timestamp=timestamp,
        all_sheets=all_sheets,
        basic_info_rows=basic_info_rows,
        requirement_spec=requirement_spec,
        logger=logger,
    )


def enrich_shelf_label_source_batch(df, db, org_id, logger=None):
    """批量关联货架体系表（支持多个 shelf_label，避免逐个查询）

    关联条件：
      - org_id 相同
      - shelf_label = shelf_label_mark
      - 日期区间匹配
    """
    if df is None or df.empty:
        return df

    # 一次性查询该机构所有货架体系记录
    # v2.1.5 修复：增加 app_name 字段查询（用于区分"招商银行"和"招商企业银行"）
    sql = (
        f"SELECT org_id, shelf_label_mark, shelf_label_source, "
        f"start_time, end_time, status, "
        f"l1shelf, l2shelf, l3shelf, l4shelf, note_text, app_name "
        f"FROM lh_dc_wealth_app_shelf_label_source "
        f"WHERE valid = 1 AND org_id = {org_id}"
    )
    if logger:
        logger.info(f'[货架体系] 批量查询 org_id={org_id}')
    r = db.read_data(sql)
    df_source = pd.DataFrame(r) if r else pd.DataFrame()

    if df_source.empty:
        if logger:
            logger.warn('[货架体系] 未查询到货架体系数据，跳过关联')
        return df

    if logger:
        logger.info(f'  货架体系记录: {len(df_source)} 行')

    # 字段加 src_ 前缀
    rename_map = {c: f'src_{c}' for c in df_source.columns
                  if c not in ('org_id', 'shelf_label_mark')}
    df_source = df_source.rename(columns=rename_map)

    # 关联
    df = df.merge(
        df_source,
        left_on=['org_id', 'shelf_label'],
        right_on=['org_id', 'shelf_label_mark'],
        how='left',
    )

    # 日期区间过滤
    if 'data_capture_time' in df.columns:
        cap_date = pd.to_datetime(df['data_capture_time'], errors='coerce').dt.strftime('%Y-%m-%d')
        mask = pd.Series(True, index=df.index)
        if 'src_start_time' in df.columns:
            mask &= df['src_start_time'].isna() | (df['src_start_time'] <= cap_date)
        if 'src_end_time' in df.columns:
            mask &= df['src_end_time'].isna() | (df['src_end_time'] >= cap_date)
        before_count = len(df)
        df = df[mask].copy()
        if logger:
            logger.info(f'  日期区间过滤: {before_count} -> {len(df)} 行')
        if 'id' in df.columns:
            df = df.drop_duplicates(subset=['id'], keep='first')

    if logger:
        logger.info(f'  货架体系关联后行数: {len(df)}')
    return df


def _collect_data_stats(df_raw, df_enriched, out_df):
    """收集数据字段统计信息（用于用户确认）

    Args:
        df_raw: 原始查询数据（含 app_product_id, order_number）
        df_enriched: 基础库关联后数据（含 sub_sub_id, product_id 等）
        out_df: 最终导出 DataFrame

    Returns:
        Dict: 字段统计字典
    """
    total = len(out_df) if out_df is not None else 0
    stats = {
        'total_rows': total,
        'product_id_matched': 0,
        'sub_id_matched': 0,
        'app_product_id_filled': 0,
        'register_code_filled': 0,
        'shelf_order_valid': 0,
        'base_library_complete': 0,
    }

    if total == 0:
        return stats

    # 产品ID 命中
    if '产品ID' in out_df.columns:
        stats['product_id_matched'] = int(out_df['产品ID'].notna().sum() - (out_df['产品ID'].astype(str) == '').sum())

    # 子产品ID 命中
    if '子产品ID' in out_df.columns:
        stats['sub_id_matched'] = int(out_df['子产品ID'].notna().sum() - (out_df['子产品ID'].astype(str) == '').sum())

    # App产品ID 填充
    if 'App产品ID' in out_df.columns:
        stats['app_product_id_filled'] = int(out_df['App产品ID'].notna().sum() - (out_df['App产品ID'].astype(str) == '').sum())
    elif 'app_product_id' in (df_enriched.columns if df_enriched is not None else []):
        stats['app_product_id_filled'] = int(df_enriched['app_product_id'].notna().sum())

    # 登记编码填充
    if '登记编码' in out_df.columns:
        stats['register_code_filled'] = int(out_df['登记编码'].notna().sum() - (out_df['登记编码'].astype(str) == '').sum())

    # 货架顺序有效（正整数）
    if '货架顺序' in out_df.columns:
        so = out_df['货架顺序']
        valid = so.apply(lambda x: pd.notna(x) and isinstance(x, (int, float)) and x > 0)
        stats['shelf_order_valid'] = int(valid.sum())
    elif 'order_number' in (df_enriched.columns if df_enriched is not None else []):
        # 验证后是正整数
        from shelf_data_utils import validate_order_number
        validated = validate_order_number(df_enriched['order_number'])
        stats['shelf_order_valid'] = int(validated.notna().sum())

    # 基础库信息完整（产品ID/子产品ID/登记编码/母产品名称 全有值）
    if all(c in out_df.columns for c in ['产品ID', '子产品ID', '登记编码', '母产品名称']):
        complete_mask = (
            out_df['产品ID'].notna() & (out_df['产品ID'].astype(str) != '') &
            out_df['子产品ID'].notna() & (out_df['子产品ID'].astype(str) != '') &
            out_df['登记编码'].notna() & (out_df['登记编码'].astype(str) != '') &
            out_df['母产品名称'].notna() & (out_df['母产品名称'].astype(str) != '')
        )
        stats['base_library_complete'] = int(complete_mask.sum())

    return stats


def main(non_interactive=False, sub_id_whitelist=None, bank_name=None):  # v1.5.0 新增：指定产品 sub_id 白名单（货架粒度后置过滤）
    """主流程（v2.0 重构）

    v2.3：bank_name 必填，由调用方按用户提示词/确认项传入（代码不默认机构）。
    """
    if not bank_name:
        raise ValueError('机构范围未指定：必须显式传入 bank_name（代码不默认机构）')
    global TARGET_BANK_NAME
    TARGET_BANK_NAME = str(bank_name)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    logger = my_log.MyLogger(name=f'cmb_shelf_order_v{__version__}_{timestamp}')

    logger.info(f'{TARGET_BANK_NAME}货架顺序导出 v{__version__}（重构版）')

    # ============================================================
    # Step 1: 用户确认环节（规范28/31/35/38）
    # ============================================================
    if non_interactive:
        logger.info('[Step 1] 非交互模式，使用默认配置')
        config = {
            'product_dimension': 'sub',
            'target_date': DEFAULT_TARGET_DATE,
            'export_name': f'{TARGET_BANK_NAME}货架顺序_{DEFAULT_TARGET_DATE}第二次采集',
        }
    else:
        logger.info('[Step 1] 导出前确认（规范28/31/35/38）')
        config = confirm_before_export(default_config={
            'product_dimension': 'sub',
            'target_date': DEFAULT_TARGET_DATE,
            # 机构已由本模块显式锁定，确认流程不再重复询问
            'org_scope_locked': True,
            'org_scope': TARGET_BANK_NAME,
        })
        if config is None:
            logger.warn('用户取消确认，退出')
            return None

    export_name = sanitize_folder_name(
        config.get('export_name') or f'{TARGET_BANK_NAME}货架顺序_{DEFAULT_TARGET_DATE}第二次采集'
    )
    logger.info(f'  确认的项目名称: {export_name}')

    # ============================================================
    # Step 2: 路径管理（规范37/38/39，使用 path_manager）
    # ============================================================
    logger.info('[Step 2] 路径管理（规范37/38/39）')
    export_root = get_default_export_root()
    project_dir = os.path.join(export_root, export_name)
    # 规范 §8.1（v2.1.3 修复）：检查报告与导出文件**同目录**，
    # 多 Sheet 场景下分项报告才放到 "分sheet页检查报告/" 子目录
    check_dir = project_dir  # 汇总报告与导出文件同一文件夹
    sheet_check_subdir = os.path.join(project_dir, '分sheet页检查报告')
    os.makedirs(project_dir, exist_ok=True)
    os.makedirs(sheet_check_subdir, exist_ok=True)

    # v2.1.3 新增：清理旧文件（防止新旧文件混淆）
    # v2.1.4 加强：传 export_name 精确匹配项目文件（避免误删其他文件）
    clean_previous_export_files(project_dir, export_name=export_name, logger=logger)

    xlsx_path = resolve_export_path(export_name, f'{export_name}_导出_{timestamp}.xlsx')
    logger.info(f'  导出根目录: {export_root}')
    logger.info(f'  项目目录: {project_dir}')
    logger.info(f'  Excel: {xlsx_path}')

    # 审计日志
    audit_config = {
        'product_dimension': config.get('product_dimension', 'sub'),
        'target_date': config.get('target_date', DEFAULT_TARGET_DATE),
        'export_name': export_name,
        'export_xlsx_path': xlsx_path,
        'data_source': f'每日货架详情表（{resolve_shelf_order_source()}）',
    }
    log_confirm_audit('cmb_shelf_order_confirm', 'confirmed', audit_config)

    # ============================================================
    # Step 3: 连接数据库
    # ============================================================
    logger.info('[Step 3] 连接数据库')
    app_db = mm.CMyDb(dbname=APP_DB_KEY)
    app_db.connect_db()
    base_db = mm.CMyDb(dbname=BASE_DB_KEY)
    base_db.connect_db()

    try:
        # Step 4: 解析目标银行 org_id
        logger.info(f'[Step 4] 解析目标银行 org_id: {TARGET_BANK_NAME}')
        org_id, org_name = resolve_bank_org_id(base_db, TARGET_BANK_NAME, logger=logger)
        if org_id is None:
            logger.error(f'未找到银行: {TARGET_BANK_NAME}')
            return None
        logger.info(f'  {TARGET_BANK_NAME} org_id={org_id}, org_name={org_name}')

        # Step 5: 查询货架数据（第二次采集）
        logger.info('[Step 5] 查询货架数据（第二次采集，数据源=每日货架详情表）')
        df_raw = query_cmb_shelf_data(
            app_db, org_id, DEFAULT_TARGET_DATE, DEFAULT_SPIDER_ORDER, logger=logger
        )
        logger.info(f'  查询到 {len(df_raw)} 条第二次采集数据')

        if df_raw.empty:
            logger.warn(f'{TARGET_BANK_NAME}在 {DEFAULT_TARGET_DATE} 第二次采集无数据')
            out_df = pd.DataFrame()
        else:
            # Step 6: 关联货架体系表（批量，获取一级/二级/三级/四级货架）
            logger.info('[Step 6] 关联货架体系表（enrich_shelf_label_source_batch）')
            df_enriched = enrich_shelf_label_source_batch(df_raw, app_db, org_id, logger=logger)
            logger.info(f'  货架体系关联后: {len(df_enriched)} 行')

            # Step 7: 关联基础库（子产品+母产品+机构+分类）
            logger.info('[Step 7] 关联基础库（enrich_base_library_info）')
            df_enriched = enrich_base_library_info(df_enriched, base_db, logger=logger)
            logger.info(f'  基础库关联后: {len(df_enriched)} 行')

            # Step 7.5: 字典翻译（v2.1.1 修复）- 发行机构类型/实际募集情况说明等字段必须翻译
            logger.info('[Step 7.5] 字典翻译（apply_dict_translations）')
            from export_shelf_data import apply_dict_translations
            df_enriched = apply_dict_translations(df_enriched, base_db, logger=logger)
            label_cols = [c for c in df_enriched.columns if c.endswith('_label')]
            logger.info(f'  字典翻译完成，新增 {len(label_cols)} 个 _label 列')

            # Step 7.6: 收益率提取（v2.1.2 修复）- 展示收益率下限/上限必须根据规范提取
            # 规范：仅"收益"分类才提取上下限（其他分类置空），格式 0.00
            logger.info('[Step 7.6] 展示收益率下限/上限提取（extract_yields）')
            from export_shelf_data import extract_yields
            df_enriched = extract_yields(df_enriched, logger=logger)
            if '收益率下限' in df_enriched.columns and '收益率上限' in df_enriched.columns:
                valid_lower = df_enriched['收益率下限'].notna().sum()
                valid_upper = df_enriched['收益率上限'].notna().sum()
                logger.info(f'  收益率提取完成: 有效下限 {valid_lower} 行, 有效上限 {valid_upper} 行')

            # Step 8: 构建导出DataFrame（复用 build_export_df，42字段）
            logger.info('[Step 8] 构建导出DataFrame（build_export_df，42字段）')
            out_df = build_export_df(df_enriched, TARGET_BANK_NAME)
            logger.info(f'  导出字段数: {len(out_df.columns)}')
            logger.info(f'  字段列表: {list(out_df.columns)}')
            # 注意：build_export_df 内部已自动应用规范 §5.5（货架默认值填充）
            # 二/三/四级货架空值已自动填 "--"

            # v2.1.5 修复：按一级货架筛选（任务17/33 业务要求：只保留一级货架）
            #   一级货架 != 空 AND 二级货架为空/'全部'/'--' AND 三级货架为空 AND 四级货架为空
            #   使用 shelf_data_utils.filter_by_shelf_level 进行精确筛选
            from shelf_data_utils import (
                filter_by_shelf_level, SHELF_LEVEL_CN_COLUMNS, _is_shelf_value_filled
            )
            _before_filter = len(out_df)
            try:
                # 中文列名 -> 英文列名映射（filter_by_shelf_level 要求英文列名）
                _cn_to_en = {
                    '一级货架': 'l1shelf', '二级货架': 'l2shelf',
                    '三级货架': 'l3shelf', '四级货架': 'l4shelf',
                }
                _df_for_filter = out_df.rename(columns=_cn_to_en)
                out_df = filter_by_shelf_level(_df_for_filter, 'l1')
                # 把英文列名改回中文（保持导出格式一致）
                out_df = out_df.rename(columns={v: k for k, v in _cn_to_en.items()})
                # v2.1.5 修复：重置索引（关键！否则 iterrows 的 i 仍是原始索引 0-75339，
                #   导致 ws_data.cell(row=i+2, ...) 撑大到 57365 行）
                out_df = out_df.reset_index(drop=True)
                # v2.1.5 修复：过滤掉无产品ID/子产品ID的空行（基础库未关联的 App 产品）
                #   原因：lh_dc_wealth_app_shelf_label_data 中有 ~8 条记录没有 sub_id
                #         （基础库未关联），这些记录没有产品ID/登记编码/子产品ID
                #         在 R007/R012/R016/R027/R036 等检查中会被误报
                #   决策：直接过滤，不进入 xlsx（数据无效，无法用于业务分析）
                _before_empty = len(out_df)
                _has_pid = out_df['产品ID'].notna() & (out_df['产品ID'].astype(str).str.strip() != '')
                _has_sid = out_df['子产品ID'].notna() & (out_df['子产品ID'].astype(str).str.strip() != '')
                out_df = out_df[_has_pid | _has_sid].reset_index(drop=True)
                # v1.5.0：指定产品 sub_id 白名单——仅保留清单内产品的货架行
                if sub_id_whitelist:
                    _allow = {str(s) for s in sub_id_whitelist}
                    _before_wl = len(out_df)
                    out_df = out_df[out_df['子产品ID'].astype(str).isin(_allow)].reset_index(drop=True)
                    if logger:
                        logger.info(f'  [指定产品范围] 货架行白名单过滤: {_before_wl} -> {len(out_df)} 行')
                if logger:
                    logger.info(f'  v2.1.5 一级货架筛选: {_before_filter} -> {len(out_df)} 行 (index重置, 过滤{_before_empty - len(out_df)}行无主键空行)')
            except Exception as e:
                # 筛选失败时回退到原数据，并记录异常
                if logger:
                    logger.warn(f'  v2.1.5 一级货架筛选失败，回退到原数据: {e}')

            # Step 8.5: 货架详情表默认排序 + 唯一性检查（自动执行，不作为确认环节）
            #   口径（shelf_data_utils v1.4.0，唯一权威 = SHELF_DETAIL_SORT_CONFIG / _UNIQUE_FIELDS）：
            #     销售银行 → 销售渠道 → 货架统计日期 → 第几次更新 → 一级货架 → 二级货架 → 三级货架 → 四级货架 → 货架顺序（全升序）
            #   唯一性检查字段与排序字段一致；发现重复仅告警，不阻断导出。
            out_df = apply_default_sort_and_uniqueness_check(
                out_df,
                SHELF_DETAIL_SORT_CONFIG,
                SHELF_DETAIL_UNIQUE_FIELDS,
                logger=logger,
                table_label='货架详情表',
            )

            # 验证字段顺序符合要求
            required_fields = [
                '产品ID', '子产品ID', '货架顺序', '销售银行', '销售渠道',
                '货架统计日期', '第几次更新', '货架标签', '一级货架', '二级货架',
                '三级货架', '四级货架', '代销机构销售代码', 'App产品名称',
                '销售状态（原始）', '销售状态（标准）', '展示收益率类型',
                '展示收益率分类', '展示收益率下限（%）', '展示收益率上限（%）', '购买人次',
            ]
            missing = [f for f in required_fields if f not in out_df.columns]
            if missing:
                logger.warn(f'  缺失字段: {missing}')
            else:
                logger.info('  字段完整性验证通过 ✅')

            # v2.1.5 修复：一级货架筛选后可能为 0 行（如数据无符合条件的记录）
            #   此时跳过 Step 8.5 字段统计（避免 ZeroDivisionError）
            if len(out_df) == 0:
                logger.warn('  一级货架筛选后无数据（0 行），跳过字段统计和检查报告')
                _banner = '=' * 60
                print('\n' + _banner)
                print('导出完成！v' + __version__)
                print('  警告：一级货架筛选后无数据')
                return xlsx_path

            # Step 8.5: 数据字段确认（v2.1 新增）- 用户确认关键字段正确性
            data_stats = _collect_data_stats(df_raw, df_enriched, out_df)
            logger.info(f'  数据字段统计: {data_stats}')

            if not non_interactive:
                from export_confirmation import _confirm_data_fields
                if not _confirm_data_fields(data_stats):
                    logger.warn('用户拒绝数据字段确认，退出')
                    return None
            else:
                # 非交互模式：自动通过但记录统计
                logger.info('[非交互模式] 跳过数据字段交互确认，自动通过')
                logger.info(f'  关键字段命中率: '
                            f'基础库完整={data_stats["base_library_complete"]/data_stats["total_rows"]*100:.1f}%, '
                            f'产品ID={data_stats["product_id_matched"]/data_stats["total_rows"]*100:.1f}%, '
                            f'子产品ID={data_stats["sub_id_matched"]/data_stats["total_rows"]*100:.1f}%, '
                            f'App产品ID={data_stats["app_product_id_filled"]/data_stats["total_rows"]*100:.1f}%, '
                            f'货架顺序={data_stats["shelf_order_valid"]/data_stats["total_rows"]*100:.1f}%')

        # Step 9: 导出Excel（含概览Sheet）
        logger.info('[Step 9] 导出Excel（含概览Sheet）')
        xlsx_path, wb = write_excel_with_overview(
            out_df, project_dir, export_name, timestamp,
            org_id, TARGET_BANK_NAME, DEFAULT_TARGET_DATE, DEFAULT_SPIDER_ORDER
        )
        logger.info(f'  Excel已保存: {xlsx_path}')

        # Step 10: 生成独立概览MD文件（规范33）
        logger.info('[Step 10] 生成独立概览MD文件（规范33）')
        overview_md_path = generate_overview_md(
            export_name, timestamp, xlsx_path, org_id, TARGET_BANK_NAME,
            DEFAULT_TARGET_DATE, DEFAULT_SPIDER_ORDER, out_df, df_raw
        )
        logger.info(f'  概览MD已保存: {overview_md_path}')

        # Step 11: 生成检查报告（共享检查运行时）
        logger.info('[Step 11] 生成检查报告（check_report_runtime）')
        if not out_df.empty:
            all_sheets = {sheet_name: wb[sheet_name] for sheet_name in wb.sheetnames}
            check_bundle = build_check_report_bundle(
                xlsx_path=xlsx_path,
                export_dir=project_dir,
                export_name=export_name,
                timestamp=timestamp,
                all_sheets=all_sheets,
                target_date=DEFAULT_TARGET_DATE,
                spider_order=DEFAULT_SPIDER_ORDER,
                logger=logger,
            )
            report = check_bundle
            merged_report_path = check_bundle.get('merged_report_path')
            if merged_report_path:
                audit_config['check_report_path'] = merged_report_path
                logger.info(f'  检查报告生成完成: {merged_report_path}')
        else:
            logger.warn('  数据为空，跳过检查报告生成')
            report = None

        # 输出汇总
        print(f'\n{"="*60}')
        print(f'导出完成！v{__version__}')
        print(f'  Excel: {xlsx_path}')
        print(f'  概览: {overview_md_path}')
        if report:
            print(f'  检查报告: {report.get("merged_report_path")}')
        print(f'  总记录数: {len(out_df)}')
        print(f'  导出字段数: {len(out_df.columns)}')
        print(f'{"="*60}')

        return xlsx_path

    finally:
        try:
            app_db.close_db()
            base_db.close_db()
        except Exception:
            pass


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=f'指定银行货架顺序导出 v{__version__}（重构版；机构必填）')
    parser.add_argument('--non-interactive', action='store_true',
                        help='非交互模式（用于测试，使用默认配置）')
    parser.add_argument('--bank-name', required=True,
                        help='目标银行名称（必填，不设默认机构）')
    args = parser.parse_args()
    main(non_interactive=args.non_interactive, bank_name=args.bank_name)
