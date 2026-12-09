# -*- coding: utf-8 -*-
"""specified_product - _exec_specified_product 业务适配器（指定产品导出主题）

业务适配器独立存放于 scripts/batch/adapters/（任务代码分离策略）。
本模块仅包含「指定产品导出」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

主题定位：用户给定产品清单 → 最大范围匹配 → 补充「基础信息」21 字段导出；
不施加成立日期限制、不剔除募集失败；成立/存续类规则置为不适用。
设计依据：2、业务数据导出/指定产品导出/指定产品导出底层逻辑.md
"""

import datetime
import os
from typing import Dict

from task_router import (
    TaskResult, resolve_output_dir, make_timestamp,
    build_export_filename_with_seq_date, build_check_filename_with_seq_date,
    scan_excel_stats, find_check_file, _load_local_module,
)


def _resolve_dimension() -> str:
    """从确认项读取「输出产品维度」（无默认，须用户主动选择）。"""
    from confirmation_status import get_records
    rec = get_records().get('输出产品维度')
    if not rec or not rec.value:
        raise ValueError('未确认「输出产品维度」：须用户主动选择母产品维度/子份额维度')
    val = str(rec.value)
    return 'product' if '母产品' in val else 'sub'


def _build_overview_config(dimension: str, target_date: str) -> Dict:
    """Describe the actual unrestricted scope used by this adapter."""
    return {
        'product_dimension': dimension,
        'target_date': target_date,
        'date_method': 'not_applicable',
        'survival_type': 'no_filter',
        'org_scope': '用户指定清单',
    }


def _exec_specified_product(task: Dict, logger=None) -> TaskResult:
    """指定产品导出适配器。"""
    import mydb_module as mm
    from query_engine import mysql_query_basic_info, export_unified_excel, DEFAULT_BASIC_FIELDS_ORDER

    spu = _load_local_module('specified_product_utils')

    dimension = _resolve_dimension()
    list_path = spu.extract_list_path(task.get('任务内容', ''))
    if not list_path:
        raise ValueError('未在任务内容中找到产品清单文件路径（.xlsx/.xls/.csv）')

    df_in = spu.load_product_list(list_path)

    db = mm.CMyDb(dbname='lh_dc_wealth_investment')
    db.connect_db()
    try:
        sale_org_ids_by_name = {}
        if '销售机构' in df_in.columns and len(df_in):
            for _name in df_in['销售机构'].dropna().unique():
                _nm = spu.strip_cell(_name)
                if _nm and _nm not in sale_org_ids_by_name:
                    sale_org_ids_by_name[_nm] = spu.resolve_sale_org_ids(db, _nm)

        res = spu.match_products(df_in, db, dimension=dimension,
                                 sale_org_ids_by_name=sale_org_ids_by_name)
        spu.ensure_actionable_matches(res)
        org_ids = spu.resolve_org_ids_for_sub_ids(db, res.sub_ids)
        if not org_ids:
            raise ValueError('指定产品导出无法解析匹配份额的发行机构 ID')

        target_date = datetime.datetime.now().strftime('%Y-%m-%d')
        df = mysql_query_basic_info(
            db=db,
            target_org_ids=org_ids,
            target_date=target_date,
            fields_cn=list(DEFAULT_BASIC_FIELDS_ORDER),
            logger=logger,
            survival_type='no_filter',
            product_dimension=dimension,
            target_sub_ids=res.sub_ids,
        )
    finally:
        try:
            db.condb.close()
        except Exception:
            pass

    df_out, _missing_fields = spu.build_output(df_in, res, df, dimension)
    reminder = spu.build_reminder(res, df_out)
    if _missing_fields:
        reminder['unmatched'] = list(reminder['unmatched']) + _missing_fields

    from confirmation_status import get_records
    _recs = get_records()
    _sort_rec = _recs.get('基础排序方式')
    _uq_rec = _recs.get('唯一性检查字段组合')
    sort_config = spu.resolve_sort_config(_sort_rec.value if _sort_rec else '')
    uniqueness_fields = spu.resolve_uniqueness_fields(
        _uq_rec.value if _uq_rec else '', list(df_out.columns))

    check_spec = spu.build_check_requirement_spec(reminder, dimension, target_date,
                                                  uniqueness_fields)

    if logger:
        logger.info('[指定产品导出] 提醒：匹配失败 %d / 多义 %d / 重复 %d / 募集失败 %d'
                    % (len(reminder['unmatched']), len(reminder['ambiguous']),
                       len(reminder['duplicates']), len(reminder['raising_failed'])))
        logger.info(f'[指定产品导出] 排序={sort_config} 唯一性字段={uniqueness_fields}')

    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    timestamp = make_timestamp()
    export_filename = build_export_filename_with_seq_date(task, target_date, timestamp)
    export_path = os.path.join(output_dir, export_filename)

    overview_config = _build_overview_config(dimension, target_date)
    overview_extra_info = {
        '任务主题': task.get('任务主题', '指定产品导出'),
        '任务内容': task.get('任务内容', ''),
        '匹配提醒': (f"匹配失败 {len(reminder['unmatched'])} / 多义 {len(reminder['ambiguous'])} / "
                 f"重复 {len(reminder['duplicates'])} / 募集失败 {len(reminder['raising_failed'])}"),
    }

    result_path = export_unified_excel(
        df_summary=df_out,
        es_results={},
        df_basic_raw=df_out,
        output_path=export_path,
        logger=logger,
        task_context=task,
        sort_config=sort_config,
        overview_config=overview_config,
        overview_extra_info=overview_extra_info,
        check_requirement_spec=check_spec,
        disabled_rules=spu.SPECIFIED_PRODUCT_DISABLED_RULES,
    )

    row_count, sheet_count = scan_excel_stats(result_path)
    check_filename = build_check_filename_with_seq_date(task, target_date, timestamp)
    check_file = find_check_file(output_dir, check_filename)

    return TaskResult(
        export_file=result_path,
        check_file=check_file,
        product_count=len(df),
        row_count=row_count,
        sheet_count=sheet_count,
    )
