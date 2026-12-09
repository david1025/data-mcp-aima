# -*- coding: utf-8 -*-
"""
floating_fee - _exec_floating_fee 业务适配器（浮动费率主题）

业务适配器独立存放于 scripts/batch/adapters/（任务代码分离策略）。
本模块仅包含「浮动费率」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

主题定位：浮动费率（浮动管理费率 / 超额业绩报酬），数据源
lh_dc_wealth_floating_commision_charge。默认不导出 rate_max / after_collection_yield_min /
after_collection_yield_remarks（须用户主动确认才导出）。
"""

import datetime
import os
from typing import Dict
from task_router import (
    TaskResult, parse_org_scope, parse_date_info, resolve_org_ids, resolve_output_dir,
    make_timestamp, build_export_filename, scan_excel_stats, _resolve_export_name,
    _load_local_module,
)
from export_sheet_constants import MAIN_DATA_SHEET_NAME


FEE_SCOPE_ITEM = '费率导出内容'
FEE_OUTPUT_MODE_ITEM = '多口径输出方式'
FEE_COMPARE_MODE_ITEM = '调整前后变化展示方式'
FEE_LABELS = {'disclosure': '说明书费率', 'adjustment': '实际执行费率'}


def _read_confirm_value(item_name):
    """读取确认项原始取值文本（未注册返回空串）。"""
    try:
        from confirmation_status import get_records
        rec = get_records().get(item_name)
    except Exception:
        return ''
    return str(getattr(rec, 'value', '') or '') if rec is not None else ''


def _resolve_fee_plan(content):
    """把「费率导出内容」多选 + 两项条件追问解析为导出计划。

    返回 fee_types / compare / display_mode / output_mode（口径同固定费率）。
    无确认记录时回退任务内容关键词，保持既有默认口径（默认实际执行费率）。
    """
    scope_text = _read_confirm_value(FEE_SCOPE_ITEM)
    if scope_text:
        disclosure = '说明书' in scope_text
        change = ('调整前和调整后' in scope_text or '调整前后' in scope_text)
        adjustment = ('实际执行' in scope_text) or change
        compare = change
    else:
        disclosure = (
            '说明书费率' in content or '说明书列示' in content or '说明书列举' in content
        )
        adjustment = not disclosure
        compare = any(kw in content for kw in (
            '调整前和调整后', '调整前后', '调整前后对比', '费率调整情况', '费率变动情况',
        ))

    if not disclosure and not adjustment:
        raise ValueError('费率导出内容冲突：至少选择「说明书费率」或「实际执行费率」之一。')

    output_text = _read_confirm_value(FEE_OUTPUT_MODE_ITEM)
    output_mode = 'split' if ('两张' in output_text or '分开' in output_text) else 'merge'

    compare_text = _read_confirm_value(FEE_COMPARE_MODE_ITEM)
    if not compare_text:
        compare_text = content if compare else ''
    display_mode = 'two_row' if ('多行' in compare_text and '同一行' not in compare_text) \
        else 'merge_one_row'

    fee_types = [fee for fee, on in
                 (('disclosure', disclosure), ('adjustment', adjustment)) if on]
    return {
        'fee_types': fee_types,
        'compare': compare,
        'display_mode': display_mode,
        'output_mode': output_mode,
    }


def _with_suffix(path, label):
    """在文件名（扩展名前）追加口径后缀，用于双口径分表导出。"""
    root, ext = os.path.splitext(path)
    return f'{root}_{label}{ext}'


def _exec_floating_fee(task: Dict, logger=None) -> TaskResult:
    """浮动费率适配器。"""
    import mydb_module as mm

    _mod = _load_local_module('export_floating_fee_info')
    export_floating_fee_info = _mod.export_floating_fee_info
    is_floating_fee_optional_requested = getattr(
        _mod, 'is_floating_fee_optional_requested', lambda: False)
    is_floating_fee_benchmark_requested = getattr(
        _mod, 'is_floating_fee_benchmark_requested', lambda: False)

    content = task.get('任务内容', '')
    org_name, org_type = parse_org_scope(content)
    date_info = parse_date_info(content)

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
        if not org_ids:
            raise ValueError(f'未找到匹配机构: org_name={org_name}, org_type={org_type}')
    finally:
        try:
            db.condb.close()
        except Exception:
            pass
    sub_id_whitelist = _specified.sub_ids if _specified is not None else None

    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    timestamp = make_timestamp()
    export_filename = build_export_filename(task, timestamp)
    export_path = os.path.join(output_dir, export_filename)

    # 时间范围
    time_range = 'point'
    target_date = date_info.get('date')
    start_date = None
    end_date = None
    if date_info.get('type') == 'since':
        time_range = 'range'
        start_date = date_info.get('start')
        end_date = datetime.now().strftime('%Y-%m-%d')
    elif date_info.get('type') == 'range':
        time_range = 'range'
        start_date = date_info.get('start')
        end_date = date_info.get('end')

    # 费率口径：单项多选（说明书 / 实际执行 / 调整前后实际执行）+ 条件追问
    plan = _resolve_fee_plan(content)
    fee_types = plan['fee_types']
    wants_compare = plan['compare']
    display_mode = plan['display_mode']

    # 投资性质二级过滤（与固定费率主题一致）
    secondary_classifications = None
    sec_kw_map = {
        '固收增强类': ['固收增强类'], '纯固收类': ['纯固收类'], '其他固收类': ['其他固收类'],
        '偏债混合类': ['偏债混合类'], '其他混合类': ['其他混合类'], '平衡混合类': ['平衡混合类'],
        '权益类二级': ['权益类'], '现金管理类二级': ['现金管理类'],
        '商品及金融衍生品类二级': ['商品及金融衍生品类'],
        '偏股混合类': ['偏股混合类'], '灵活配置类': ['灵活配置类'],
    }
    for kw, sec_list in sec_kw_map.items():
        if kw in content:
            secondary_classifications = sec_list
            break

    if logger:
        logger.info(f'[浮动费率] 费率口径: {",".join(FEE_LABELS[t] for t in fee_types)}；'
                    f'比较: {wants_compare}；输出方式: {plan["output_mode"]}')

    dedup_by_main_flag = not any(
        kw in content for kw in ['不去重', '保留所有子产品', '所有份额', '保留全部']
    )

    # 可选字段（默认不导出）：仅认用户主动确认=是（source='user'）
    include_optional_fields = is_floating_fee_optional_requested()
    # 同步导出产品级业绩比较基准（默认不导出）：仅认用户主动确认=是（source='user'）
    include_benchmark = is_floating_fee_benchmark_requested()

    overview_config = {
        'org_scope': org_name or org_type or '',
        'issuer_types': [org_type] if org_type else None,
    }

    # 唯一性字段（用户 2026-09-24 确认）：登记编码、发行机构销售代码、浮动费率日期、浮动费率序号、浮动费率来源
    #   与源表业务主键口径一致（sub_id/serial_number/floating_charge_date/floating_commision_source 映射到中文列）
    uniqueness_fields = ['登记编码', '发行机构销售代码', '浮动费率日期', '浮动费率序号', '浮动费率来源']

    requirement_spec = {
        'product_scope': {'dimension': 'sub', 'task_category': '浮动费率'},
        'uniqueness_fields': uniqueness_fields,
        'uniqueness_dimension': 'sub',
        'uniqueness_composite_enabled': True,
        'uniqueness_date_type': '浮动费率日期',
    }

    export_name = _resolve_export_name(task)
    multi_source = len(fee_types) > 1
    merge_output = multi_source and plan['output_mode'] == 'merge'

    def _run_check(path, base):
        if not path or not os.path.exists(path):
            return None
        try:
            from data_check_analyzer import run_data_check
            report = run_data_check(
                data_file_path=path,
                sheet_name=MAIN_DATA_SHEET_NAME,
                mode='auto',
                output_dir=output_dir,
                report_filename_base=base,
                appendix_filename_base=f'{base}附表',
                requirement_spec=requirement_spec,
                timestamp=timestamp,
            )
            return report.report_path if report else None
        except Exception as e:
            if logger:
                logger.warn(f'  [浮动费率] 检查报告生成失败: {e}')
            return None

    variants = []
    for ft in fee_types:
        compare = wants_compare and ft == 'adjustment'
        if merge_output:
            path = _with_suffix(export_path, f'_tmp_{FEE_LABELS[ft]}')
        elif multi_source:
            path = _with_suffix(export_path, FEE_LABELS[ft])
        else:
            path = export_path

        result = export_floating_fee_info(
            fee_type=ft,
            time_range=time_range,
            target_date=target_date,
            start_date=start_date,
            end_date=end_date,
            org_ids=org_ids,
            non_interactive=True,
            output_path=path,
            logger=logger,
            display_mode=display_mode,
            dedup_by_main_flag=dedup_by_main_flag,
            include_optional_fields=include_optional_fields,
            include_benchmark=include_benchmark,
            # 首次调整过滤：仅在明确要求调整前后对比且为区间模式时生效
            filter_first_adjustment=compare and time_range == 'range',
            include_adjustment_compare=compare,  # 2026-09-26：默认不做调整前后对比
            secondary_classifications=secondary_classifications,
            task=task,
            overview_config=overview_config,
            target_sub_ids=sub_id_whitelist,
        )
        variants.append({
            'fee_type': ft,
            'path': path,
            'compare': compare,
            'result': result,
            'overview_md': result.get('overview_md_path'),
            'check_file': None,
        })

    if merge_output:
        try:
            from task_router import merge_fee_export_files
            merge_fee_export_files(
                [v['path'] for v in variants], export_path, task=task,
                overview_config=overview_config, target_date=target_date,
                time_range=time_range, product_dimension='sub', logger=logger)
        finally:
            for v in variants:
                for p in (v['path'], v.get('overview_md')):
                    try:
                        if p and os.path.exists(p):
                            os.remove(p)
                    except OSError:
                        pass
        check_file = _run_check(export_path, f'{export_name}_检查')
        return TaskResult(
            export_file=export_path if os.path.exists(export_path) else None,
            check_file=check_file,
            product_count=sum(int(v['result'].get('product_count') or 0) for v in variants),
            row_count=sum(int(v['result'].get('row_count') or 0) for v in variants),
            sheet_count=scan_excel_stats(export_path)[1],
        )

    # 单口径 / 分表：各自生成检查报告
    for v in variants:
        base = (f'{export_name}_检查' if not multi_source
                else f'{export_name}_{FEE_LABELS[v["fee_type"]]}_检查')
        v['check_file'] = _run_check(v['path'], base)

    total_sheets = sum(scan_excel_stats(v['path'])[1] for v in variants)
    total_rows = sum(int(v['result'].get('row_count') or 0) for v in variants)

    primary = variants[0]
    return TaskResult(
        export_file=primary['path'] if os.path.exists(primary['path']) else None,
        check_file=primary['check_file'],
        product_count=sum(int(v['result'].get('product_count') or 0) for v in variants),
        row_count=total_rows,
        sheet_count=total_sheets,
        extra_export_files=[
            v['path'] for v in variants[1:] if os.path.exists(v['path'])
        ],
    )
