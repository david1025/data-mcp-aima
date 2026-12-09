# -*- coding: utf-8 -*-
"""
establishment - _exec_establishment 业务适配器（v2.4 架构迁移）

业务适配器独立存放于 scripts/batch/adapters/（规范：任务代码分离策略）。
本模块仅包含「成立情况」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

迁移说明：本文件由 task_router.py 抽取生成（2026-08-03，v2.4 架构重构），
函数体与迁移前完全一致，仅改变了物理存放位置。
"""

from typing import Dict
from task_router import (
    TaskResult, parse_org_scope, parse_date_info, resolve_org_ids, resolve_output_dir, make_timestamp, build_export_filename, build_check_filename, scan_excel_stats, find_check_file, safe_parse_field_filters, parse_field_filters, _load_local_module,
)
from data_extraction_utils import dedupe_sub_product_by_main_flag


def _exec_establishment(task: Dict, logger=None) -> TaskResult:
    """成立情况适配器（任务 5-7）"""
    import mydb_module as mm
    export_establishment_situation = _load_local_module(
        'export_establishment_situation'
    ).export_establishment_situation

    content = task.get('任务内容', '')
    org_name, org_type = parse_org_scope(content)
    date_info = parse_date_info(content)

    # 区间成立
    start_date = date_info.get('start')
    end_date = date_info.get('end') or date_info.get('date')
    if not start_date:
        start_date = end_date

    db = mm.CMyDb(dbname='lh_dc_wealth_investment')
    db.connect_db()
    try:
        org_ids = resolve_org_ids(org_name, org_type, db=db)
        if not org_ids:
            raise ValueError(f'未找到匹配机构: org_name={org_name}, org_type={org_type}')
    finally:
        try:
            db.condb.close()
        except Exception:
            pass

    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    timestamp = make_timestamp()
    export_filename = build_export_filename(task, timestamp)
    export_path = os.path.join(output_dir, export_filename)

    if logger:
        logger.info(f'[成立情况] 机构: {org_name or org_type}, 区间: {start_date}~{end_date}')

    # 判断维度：含"母产品募集规模和子产品募集规模" -> 混合维度
    dimension = 'sub'
    if '母产品募集规模' in content and '子产品募集规模' in content:
        dimension = 'both'

    # v2.1.18 新增：解析业务字段值筛选条件（投资性质/风险等级/募集方式等）
    #   与 _exec_basic_info 保持一致，调用 parse_field_filters 解析
    #   parse_field_filters 返回 (filters, ambiguous_list) 元组
    field_filters, _ambiguous_list = safe_parse_field_filters(content)
    if field_filters and logger:
        logger.info(f'  [field_filters] 成立情况筛选条件: {field_filters}')

    result = export_establishment_situation(
        start_date=start_date,
        end_date=end_date,
        establish_type='range',
        product_dimension=dimension,
        org_ids=org_ids,
        non_interactive=True,
        output_path=export_path,
        field_filters=field_filters,
        logger=logger,
    )

    row_count = result.get('row_count', 0)
    sheet_count = 1
    if os.path.exists(export_path):
        row_count, sheet_count = scan_excel_stats(export_path)

    # v2.1.10 升级：自动生成概览 + 检查报告（与基础信息任务对齐）
    #   旧实现：只生成导出文件，缺概览/检查报告
    #   新实现：调用 query_engine.export_unified_excel，统一生成概览+检查报告
    #   v2.1.x 修复：原调用参数名与 export_unified_excel 签名不匹配导致静默失败
    #     - data_file -> output_path（并补充 df_summary/es_results/df_basic_raw）
    #     - task_overview_config -> overview_config
    #     - 移除不存在的 non_interactive 参数
    #     - 返回值为字符串路径（非字典），改用 find_check_file 定位检查报告
    #     - 移除 TaskResult 中不存在的 correction_file 参数
    check_file = None
    try:
        from query_engine import export_unified_excel
        import pandas as pd
        # 读取已导出的 Excel 回 DataFrame，用于统一导出（含概览+检查报告）
        df_establish = pd.read_excel(export_path, sheet_name='成立情况') if os.path.exists(export_path) else pd.DataFrame()
        # v2.1.23 新增：子产品维度 main_flag 去重兜底（export_establishment_situation 已有去重，此处为防御性二次校验）
        df_establish = dedupe_sub_product_by_main_flag(df_establish, logger=logger, task_category='成立情况')
        org_label = org_name or org_type or '所有发行机构'
        # P2-17 修复：从确认记录读取存续模式，取代硬编码 'range'
        #   参照 _exec_basic_info 的实现（约 630-669 行），读取确认项"存续产品模式"
        #   模式 key -> survival_type 映射与 _exec_basic_info 保持一致
        from confirmation_status import get_records
        from confirmation_inference import SURVIVAL_MODES
        _records = get_records()
        _survival_mode_key = '3'  # 兜底：成立情况默认统计区间存续
        _survival_record = _records.get('存续产品模式')
        if _survival_record and _survival_record.value:
            _value_str = _survival_record.value.strip()
            # v2.1.17 修复：识别 value 中含"不限定/不限/不要求/全部"等模糊表述
            if any(kw in _value_str for kw in ['不限定', '不限', '不要求', '全部']):
                # 模式 6 触发：含"状态"/"不限制"/"全部都不限"
                if ('状态' in _value_str or '日期和状态' in _value_str
                    or '不限制' in _value_str or '全部都不限' in _value_str
                    or _value_str in ['全部', '全部不限制']):
                    _survival_mode_key = '6'
                elif '已经成立' in _value_str or '已成立' in _value_str:
                    _survival_mode_key = '5'
                else:
                    _survival_mode_key = '4'
            elif _value_str and _value_str[0].isdigit():
                # value 形如 "3（统计区间存续）：..." -> 取首字符作为 key
                _key_candidate = _value_str[0]
                if _key_candidate in SURVIVAL_MODES:
                    _survival_mode_key = _key_candidate
        _survival_type_map = {
            '1': 'point',
            '2': 'point_today',
            '3': 'range',
            '4': 'no_date_founded',
            '5': 'no_date_established',
            '6': 'no_filter',
        }
        survival_type = _survival_type_map.get(_survival_mode_key, 'range')
        overview_config = {
            'export_source': 'establishment',
            'product_dimension': dimension,
            'org_scope': org_label,
            'issuer_types': [org_type] if org_type else None,
            'issuers': [org_name] if org_name else None,
            'survival_date_range': (start_date, end_date),
            'start_date': start_date,
            'end_date': end_date,
            'lookback_start_date': '2019-01-01',
            'survival_type': survival_type,
            'establish_type': 'range',
        }
        check_requirement_spec = {
            'product_scope': {
                'product_dimension': dimension,
                # v2.1.17 修复：补 'dimension' key（R006 等检查规则读的是 'dimension' 而非 'product_dimension'）
                'dimension': dimension,
                # v2.1.17 修复：补 'export_source'（R006 据此判断是否剔除发行信息专属字段）
                'export_source': 'establishment',
                'survival_type': survival_type,
                'establish_type': 'range',
                'start_date': start_date,
                'end_date': end_date,
                'target_date': end_date,
                'survival_date_range': (start_date, end_date),
                'issuer_types': [org_type] if org_type else None,
                'issuers': [org_name] if org_name else None,
            },
            'uniqueness_fields': ['登记编码', '发行机构销售代码'],
            'uniqueness_dimension': 'sub',
            'uniqueness_composite_enabled': True,
            'uniqueness_date_type': '',
            'overview_config': overview_config,
            'overview_extra_info': {
                'start_date': start_date,
                'end_date': end_date,
                'establish_type': 'range',
            },
        }
        result_path = export_unified_excel(
            df_summary=df_establish,
            es_results={},
            df_basic_raw=df_establish,
            output_path=export_path,
            overview_config=overview_config,
            check_requirement_spec=check_requirement_spec,
            logger=logger,
            task_context=task,
        )
        if result_path:
            row_count, sheet_count = scan_excel_stats(result_path)
        check_filename = build_check_filename(task, timestamp)
        check_file = find_check_file(output_dir, check_filename)
        if logger:
            logger.info(f'  [v2.1.10 升级] 自动生成检查报告: {check_file}')
    except Exception as e:
        if logger:
            logger.warn(f'  [v2.1.10] 自动生成概览/检查报告失败: {e}（不影响主任务）')
        # 兼容旧行为：fallback 到 build_check_filename
        check_filename = build_check_filename(task, timestamp)
        check_file = find_check_file(output_dir, check_filename)

    return TaskResult(
        export_file=export_path if os.path.exists(export_path) else None,
        check_file=check_file,
        product_count=row_count,
        row_count=row_count,
        sheet_count=sheet_count,
    )
