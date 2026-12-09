# -*- coding: utf-8 -*-
"""
product_org - _exec_product_org 业务适配器（「产品机构」主题，v1.0.0）

主题定位：同一产品的「发行机构 / 代销机构 / 托管机构」三类信息整合导出。
  - 发行机构：复用基础信息主题成熟口径（子产品 org_id → lh_dc_wealth_org）；
  - 代销机构：复用申赎情况主题成熟口径（lh_dc_wealth_affiliate_agencies，valid=1）；
  - 托管机构：lh_dc_wealth_product_org_relation（org_role=12、rel_type=1、valid=1）。

本模块仅包含主题执行逻辑；通用功能（参数解析/输出路径/文件名/门禁）统一引用
task_router；机构查询与归并规则统一引用 scripts/product_org_utils.py。
"""

import datetime
import os
from typing import Dict

from task_router import (
    TaskResult, parse_org_scope, parse_date_info,
    resolve_output_dir, make_timestamp, build_export_filename,
    build_check_filename, scan_excel_stats, find_check_file,
)
from product_org_utils import (
    DIM_PRODUCT, DISPLAY_MERGE, DISPLAY_DETAIL,
    normalize_dimension, normalize_display_mode,
    fetch_product_org_base, query_distributor_rows, query_custodian_rows,
    build_product_org_dataframe, collect_scope_ids,
)
from product_org_scope_utils import (
    resolve_product_org_scope, describe_scope, extract_bank_names,
)


def _get_confirmed_value(records, name: str, default: str = '') -> str:
    """从 confirmation_status 读取用户确认值。"""
    rec = records.get(name) if records else None
    value = str(getattr(rec, 'value', '') or '') if rec is not None else ''
    return value.strip() or default


def _resolve_survival_type(records) -> str:
    """把「存续产品模式」确认值归一为 mysql_query_basic_info 的 survival_type。"""
    value = _get_confirmed_value(records, '存续产品模式', '①统计日期存续')
    if '最新日期存续' in value or value.startswith('②'):
        return 'point_today'
    if '统计区间存续' in value or value.startswith('③'):
        return 'range'
    if '不限定日期但需要成立' in value or value.startswith('④'):
        return 'no_date_founded'
    if '不限定日期但需要已经成立' in value or value.startswith('⑤'):
        return 'no_date_established'
    if '日期和状态不限制' in value or value.startswith('⑥'):
        return 'no_filter'
    return 'point'


def _exec_product_org(task: Dict, logger=None) -> TaskResult:
    """「产品机构」主题适配器。"""
    import mydb_module as mm
    from confirmation_status import get_records
    from query_engine import export_unified_excel
    from export_sheet_constants import MAIN_DATA_SHEET_NAME  # noqa: F401（保持主题适配器统一引用）

    content = task.get('任务内容', '')
    parsed_name, parsed_type = parse_org_scope(content)
    date_info = parse_date_info(content)
    records = get_records()

    # parse_org_scope 对"XX银行的产品"会返回 (None, '银行')；
    # 这里优先用产品机构专用解析器提取具体银行名（支持"兴业银行和中信银行"）。
    bank_names = extract_bank_names(content)
    org_names = bank_names or ([parsed_name] if parsed_name else [])
    org_type = None if org_names else parsed_type
    org_label = '、'.join(org_names) if org_names else (org_type or '全市场')

    # ============================================================
    # 1. 读取用户确认值
    # ============================================================
    dimension = normalize_dimension(
        _get_confirmed_value(records, '产品维度', '①子产品维度')
    )
    display_mode = normalize_display_mode(
        _get_confirmed_value(records, '产品机构多机构展示方式', '①合并到同一单元格')
    )
    relation_value = _get_confirmed_value(records, '产品机构关系口径', '')
    issuer_scope_value = _get_confirmed_value(records, '产品机构发行主体口径', '')
    survival_type = _resolve_survival_type(records)
    target_date = (
        _get_confirmed_value(records, '统计日期', '')
        or date_info.get('date')
        or datetime.date.today().strftime('%Y-%m-%d')
    )
    if survival_type == 'point_today':
        target_date = datetime.date.today().strftime('%Y-%m-%d')

    date_range = None
    if survival_type == 'range':
        start = date_info.get('start')
        end = date_info.get('end') or target_date
        if start:
            date_range = (start, end)

    if logger:
        logger.info(
            f'[产品机构] 机构={org_label}, 统计日期={target_date}, '
            f'维度={dimension}, 展示方式={display_mode}, 存续模式={survival_type}, '
            f'关系口径={relation_value or "未确认"}, 发行主体={issuer_scope_value or "未确认"}'
        )

    # ============================================================
    # 2. 机构范围 / 关系口径 / 指定产品范围
    # ============================================================
    db = mm.CMyDb(dbname='lh_dc_wealth_investment')
    db.connect_db()
    try:
        from specified_product_utils import resolve_specified_scope
        specified = resolve_specified_scope(task, db, dimension='sub')
        target_sub_ids = specified.sub_ids if specified is not None else None

        scope = resolve_product_org_scope(
            db=db,
            org_name=None,
            org_type=org_type,
            relation_value=relation_value,
            issuer_scope_value=issuer_scope_value,
            target_date=target_date,
            content=content,
            org_names=org_names,
        )
        if not scope.get('primary_org_ids') and not target_sub_ids:
            raise ValueError(f'未找到匹配机构: org_names={org_names}, org_type={org_type}')
        if logger:
            logger.info(f'[产品机构] 查询范围：{describe_scope(scope)}')

        # ============================================================
        # 3. 按关系口径查询底稿，再补充代销/托管机构
        # ============================================================
        raw_df = fetch_product_org_base(
            db=db,
            scope=scope,
            target_date=target_date,
            target_sub_ids=target_sub_ids,
            survival_type=survival_type,
            date_range=date_range,
            logger=logger,
        )
        if raw_df is None or raw_df.empty:
            if logger:
                logger.warn('[产品机构] 关系范围查询结果为空')
            return TaskResult()

        sub_ids, product_ids = collect_scope_ids(raw_df)
        distributor_map = query_distributor_rows(db, sub_ids, logger=logger)
        custodian_map = query_custodian_rows(db, product_ids, logger=logger)

        df_result = build_product_org_dataframe(
            df_basic=raw_df,
            raw_df=raw_df,
            distributor_map=distributor_map,
            custodian_map=custodian_map,
            dimension=dimension,
            display_mode=display_mode,
            logger=logger,
        )
    finally:
        try:
            db.condb.close()
        except Exception:
            pass

    if df_result is None or df_result.empty:
        if logger:
            logger.warn('[产品机构] 构建结果为空')
        return TaskResult()

    # ============================================================
    # 4. 统一导出管线（法律声明 + 概览 + 检查报告 + 固定样式）
    # ============================================================
    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    timestamp = make_timestamp()
    export_path = os.path.join(output_dir, build_export_filename(task, timestamp))

    uniqueness_fields = (
        ['登记编码'] if dimension == DIM_PRODUCT
        else ['登记编码', '发行机构销售代码']
    )
    # 明细展开模式下，同一份额会因多个代销机构产生多行；
    # 唯一性键必须补入代销机构维度，否则 R012 会把正常的展开行误判为重复。
    if display_mode == DISPLAY_DETAIL:
        uniqueness_fields = uniqueness_fields + [
            '代销机构ID', '销售代码', '委托起始日期', '委托结束日期',
        ]
    sort_columns = [('登记编码', True)]
    if dimension != DIM_PRODUCT:
        sort_columns.append(('发行机构销售代码', True))
    if display_mode == DISPLAY_DETAIL:
        sort_columns.append(('代销机构ID', True))

    overview_config = {
        'export_source': 'product_org',
        'product_dimension': dimension,
        'target_date': target_date,
        'survival_type': survival_type,
        'org_scope': org_label,
        'issuer_types': [org_type] if org_type else None,
        'issuers': org_names or None,
        'multi_org_display': display_mode,
        'relation_roles': sorted(scope.get('roles') or []),
        'issuer_scope': scope.get('issuer_scope', ''),
        'scope_description': describe_scope(scope),
        'wealth_subsidiary_ids': scope.get('subsidiary_ids') or [],
    }
    check_requirement_spec = {
        'product_scope': {
            'dimension': dimension,
            'export_source': 'product_org',
            'target_date': target_date,
            'survival_type': survival_type,
            'issuer_types': [org_type] if org_type else None,
            'issuers': org_names or None,
            'relation_roles': sorted(scope.get('roles') or []),
            'issuer_scope': scope.get('issuer_scope', ''),
        },
        'uniqueness_fields': uniqueness_fields,
        'uniqueness_dimension': dimension,
        'uniqueness_composite_enabled': True,
        'uniqueness_date_type': '',
        'overview_config': overview_config,
        'overview_extra_info': {
            '任务主题': task.get('任务主题', ''),
            '任务内容': task.get('任务内容', ''),
            '统计日期': target_date,
            '业务主题': '产品机构',
        },
    }

    result_path = export_unified_excel(
        df_summary=df_result,
        es_results={},
        df_basic_raw=df_result,
        output_path=export_path,
        logger=logger,
        sort_config={
            'sort_columns': sort_columns,
            'description': '登记编码升序（子产品维度追加发行机构销售代码升序）',
        },
        task_context=task,
        overview_config=overview_config,
        check_requirement_spec=check_requirement_spec,
    )

    export_file = result_path if result_path and os.path.exists(result_path) else export_path
    row_count, sheet_count = scan_excel_stats(export_file)
    check_filename = build_check_filename(task, timestamp)
    check_file = find_check_file(output_dir, check_filename)

    product_count = (
        int(df_result['产品ID'].nunique())
        if '产品ID' in df_result.columns else len(df_result)
    )

    return TaskResult(
        export_file=export_file,
        check_file=check_file,
        product_count=product_count,
        row_count=row_count,
        sheet_count=sheet_count,
    )
