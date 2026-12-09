# -*- coding: utf-8 -*-
"""
investment_scope - _exec_investment_scope 业务适配器（v1.0）

「投资范围」业务主题适配器，独立存放于 scripts/batch/adapters/（规范：任务代码分离策略）。
本模块仅包含「投资范围」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

设计依据：《投资范围导出底层逻辑.md》
  1. 数据关联与触发：与母产品维度 product_id 关联查询
     （lh_dc_wealth_product_investment_scope JOIN lh_dc_wealth_product）；
     用户选择"投资范围"任务分类时经 TASK_CATEGORY_MAP 路由到本适配器。
  2. 导出字段确认：强制用户按 11 类多选导出字段（确认项"投资范围导出字段"）。
  3. 数据格式转换：字段名 -> 中文列名；比例类列名加"（%）"；是否类值转 是/否。
  4. 数据选择规则：product_id 匹配多条时按 execute_date 倒序取第一条，空值排最后。
"""

import datetime
import os
from typing import Dict

from task_router import (
    TaskResult, parse_org_scope, parse_date_info, resolve_org_ids,
    resolve_output_dir, make_timestamp, build_export_filename,
    build_check_filename, scan_excel_stats, find_check_file, _resolve_export_name,
)
from investment_scope_utils import resolve_fields_from_categories


def _exec_investment_scope(task: Dict, logger=None) -> TaskResult:
    """投资范围适配器

    触发条件：任务分类 = "投资范围"。
    """
    from confirmation_status import get_records as _get_conf_records
    from export_investment_scope import query_investment_scope_data

    content = task.get('任务内容', '')
    org_name, org_type = parse_org_scope(content)
    date_info = parse_date_info(content)

    # ============================================================
    # 1. 读取用户确认值（强制门禁：投资范围导出字段必须确认）
    # ============================================================
    records = _get_conf_records()

    def _get_value(name, default=''):
        rec = records.get(name)
        if rec and getattr(rec, 'value', None):
            return str(rec.value).strip()
        return default

    # 1.1 导出字段确认（11 类多选 -> 字段列表）
    #     value 形如："货币类、固定收益类、是否类"（分类名，含自定义补充字段）
    _fields_value = _get_value('投资范围导出字段', '')
    selected_categories = []
    if _fields_value:
        selected_categories = [c.strip() for c in _fields_value.replace('、', ',').split(',') if c.strip()]
    selected_fields = resolve_fields_from_categories(selected_categories)
    if not selected_fields:
        raise ValueError('投资范围导出字段未确认或解析为空，请先通过 AskUserQuestion 确认导出字段（11 类多选）')

    # 1.2 产品维度（投资范围主题固定母产品维度，product_id 关联）
    _dim_value = _get_value('投资范围产品维度', _get_value('产品维度', '母产品维度'))
    if '子产品' in _dim_value and '母产品' not in _dim_value:
        product_dimension = 'sub'
        raise ValueError('投资范围主题数据表 lh_dc_wealth_product_investment_scope 按母产品维度 product_id 组织，'
                         '不支持子产品维度，请确认"产品维度"为母产品维度')
    product_dimension = 'product'

    # 1.3 存续产品模式 -> survival_type（SURVIVAL_MODES 六种）
    _surv_value = _get_value('存续产品模式', '①统计日期存续')
    if '最新日期存续' in _surv_value or _surv_value.startswith('②'):
        survival_type = 'point_today'
    elif '统计区间存续' in _surv_value or _surv_value.startswith('③'):
        survival_type = 'range'
    elif '不限定日期但需要成立' in _surv_value or _surv_value.startswith('④'):
        survival_type = 'no_date_founded'
    elif '不限定日期但需要已经成立' in _surv_value or _surv_value.startswith('⑤'):
        survival_type = 'no_date_established'
    elif '日期和状态不限制' in _surv_value or _surv_value.startswith('⑥'):
        survival_type = 'no_filter'
    else:
        survival_type = 'point'

    # 1.4 统计日期（确认值优先，其次任务内容解析）
    target_date = (
        _get_value('统计日期', '')
        or date_info.get('date')
        or datetime.date.today().strftime('%Y-%m-%d')
    )

    if logger:
        logger.info(
            f'[投资范围] 机构: {org_name or org_type}, 统计日期: {target_date}, '
            f'存续模式: {survival_type}, 产品维度: {product_dimension}, '
            f'选中分类: {selected_categories}, 选中字段数: {len(selected_fields)}'
        )

    # ============================================================
    # 2. 解析机构范围 -> org_ids
    # ============================================================
    import mydb_module as mm
    db = mm.CMyDb(dbname='lh_dc_wealth_investment')
    db.connect_db()
    try:
        # 指定产品范围（可选）：任务级 sub_id 白名单优先于机构圈定
        from specified_product_utils import resolve_specified_scope
        _specified = resolve_specified_scope(task, db, dimension='sub')
        if _specified is not None:
            org_ids = _specified.org_ids or resolve_org_ids(org_name, org_type, db=db)
        else:
            org_ids = resolve_org_ids(org_name, org_type, db=db)
        sub_id_whitelist = _specified.sub_ids if _specified is not None else None
        if not org_ids:
            raise ValueError(f'未找到匹配机构: org_name={org_name}, org_type={org_type}')
        if logger:
            logger.info(f'[投资范围] org_ids: {org_ids[:5]}...（共 {len(org_ids)} 个）')

        # 区间存续边界（模式 3）
        date_range = None
        if survival_type == 'range':
            a = date_info.get('start')
            b = date_info.get('end') or target_date
            if a:
                date_range = (a, b)

        # 3. 查询并处理数据（与母产品 product_id 关联 + execute_date 倒序取第一条）
        df_result = query_investment_scope_data(
            db=db,
            org_ids=org_ids,
            target_date=target_date,
            survival_type=survival_type,
            selected_fields=selected_fields,
            date_range=date_range,
            sub_id_whitelist=sub_id_whitelist,
            logger=logger,
        )
    finally:
        try:
            db.condb.close()
        except Exception:
            pass

    if df_result is None or df_result.empty:
        if logger:
            logger.warn('[投资范围] 查询结果为空')
        return TaskResult()

    # ============================================================
    # 4. 输出路径与统一导出管线（概览 + 检查 + 固定样式）
    # ============================================================
    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    timestamp = make_timestamp()
    export_path = os.path.join(output_dir, build_export_filename(task, timestamp))

    overview_config = {
        'export_source': 'investment_scope',
        'product_dimension': 'product',
        'target_date': target_date,
        'survival_type': survival_type,
        'date_method': 'latest_before',
        'org_scope': org_name or org_type or '所有发行机构',
        'issuer_types': [org_type] if org_type else None,
        'issuers': [org_name] if org_name else None,
        'selected_fields': len(selected_fields),
    }
    check_requirement_spec = {
        'product_scope': {
            'dimension': 'product',
            'export_source': 'investment_scope',
            'target_date': target_date,
            'survival_type': survival_type,
            'date_method': 'latest_before',
            'issuer_types': [org_type] if org_type else None,
            'issuers': [org_name] if org_name else None,
        },
        # 母产品维度：登记编码 唯一（每个母产品仅一条"当前生效"投资范围记录）
        'uniqueness_fields': ['登记编码'],
        'uniqueness_dimension': 'product',
        'uniqueness_composite_enabled': True,
        'uniqueness_date_type': '',
        'overview_config': overview_config,
        'overview_extra_info': {
            '任务主题': task.get('任务主题', ''),
            '任务内容': task.get('任务内容', ''),
            '统计日期': target_date,
            '业务主题': '投资范围',
        },
    }

    from query_engine import export_unified_excel
    result_path = export_unified_excel(
        df_summary=df_result,
        es_results={},
        df_basic_raw=df_result,
        output_path=export_path,
        logger=logger,
        sort_config={
            'sort_columns': [('登记编码', True)],
            'description': '登记编码升序',
        },
        task_context=task,
        overview_config=overview_config,
        check_requirement_spec=check_requirement_spec,
    )

    export_file = result_path if result_path and os.path.exists(result_path) else export_path
    row_count, sheet_count = scan_excel_stats(export_file)
    check_filename = build_check_filename(task, timestamp)
    check_file = find_check_file(output_dir, check_filename)

    return TaskResult(
        export_file=export_file,
        check_file=check_file,
        product_count=len(df_result),
        row_count=row_count,
        sheet_count=sheet_count,
    )
