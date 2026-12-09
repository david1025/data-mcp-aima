# -*- coding: utf-8 -*-
"""
fixed_fee - _exec_fixed_fee 业务适配器（v2.4 架构迁移）

业务适配器独立存放于 scripts/batch/adapters/（规范：任务代码分离策略）。
本模块仅包含「固定费率」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

迁移说明：本文件由 task_router.py 抽取生成（2026-08-03，v2.4 架构重构），
函数体与迁移前完全一致，仅改变了物理存放位置。

v2.4.1（2026-11-02）：
  1. 多机构同一任务：`parse_org_names` 解析内容中全部具体机构名，org_ids 取并集，
     同一张表导出（如"工银理财和农银理财"），不再拆成两个任务。
  2. 「调整前和调整后的实际执行费率 + 同一行展示」：时点导出同样过滤"调整前全部为空"
     的首次调整记录（原仅区间导出过滤）。
"""

import datetime
import os
from typing import Dict
from task_router import (
    TaskResult, parse_org_scope, parse_org_names, parse_date_info, resolve_org_ids, resolve_output_dir, make_timestamp, build_export_filename, scan_excel_stats, find_check_file, _resolve_export_name, _load_local_module,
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

    返回:
        {
          'fee_types': ['disclosure', 'adjustment'] 的子集（disclosure 在前）,
          'compare': bool,           # 是否生成调整前/调整后/调整幅度
          'display_mode': str,       # merge_one_row / two_row
          'output_mode': str,        # merge（合并一张表）/ split（分开两张表）
        }

    无确认记录时回退任务内容关键词，保持 v2.1.22 默认口径（默认实际执行费率）。
    """
    scope_text = _read_confirm_value(FEE_SCOPE_ITEM)
    if scope_text:
        disclosure = '说明书' in scope_text
        change = ('调整前和调整后' in scope_text or '调整前后' in scope_text)
        # ③ 的文案包含"实际执行"，因此实际执行口径 = ②或③
        adjustment = ('实际执行' in scope_text) or change
        compare = change
    else:
        disclosure = ('说明书费率' in content or '说明书列举' in content)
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


def _resolve_org_ids_for_scope(org_names, org_name, org_type, db):
    """机构范围 -> org_id 列表（v2.4.1）。

    具体机构名优先**精确匹配** org_abbreviation/org_name（避免"工银理财"连带命中
    "高盛工银理财"等同名机构），精确无命中时回退模糊匹配；
    多机构时逐个解析并取并集；机构类型口径保持原行为。
    """
    if len(org_names) > 1:
        ids = []
        for name in org_names:
            got = resolve_org_ids(name, None, db=db, exact_name=True) \
                or resolve_org_ids(name, None, db=db)
            for oid in got:
                if oid not in ids:
                    ids.append(oid)
        return ids
    if org_name and not org_type:
        got = resolve_org_ids(org_name, None, db=db, exact_name=True)
        if got:
            return got
    return resolve_org_ids(org_name, org_type, db=db)



def _exec_fixed_fee(task: Dict, logger=None) -> TaskResult:
    """固定费率适配器（任务 10-12）"""
    import mydb_module as mm
    export_fixed_fee_info = _load_local_module(
        'export_fixed_fee_info'
    ).export_fixed_fee_info

    content = task.get('任务内容', '')
    org_names = parse_org_names(content)
    org_name, org_type = parse_org_scope(content)
    if len(org_names) > 1:
        # v2.4.1（2026-11-02）：多机构同一任务 —— 机构范围取全部命中机构并集，
        #   同一张表导出（如"工银理财和农银理财"），不再拆成两个任务/两份文件。
        org_name = '、'.join(org_names)
        org_type = None
    date_info = parse_date_info(content)

    db = mm.CMyDb(dbname='lh_dc_wealth_investment')
    db.connect_db()
    try:
        # 指定产品范围（可选）：任务级 sub_id 白名单优先于机构圈定
        from specified_product_utils import resolve_specified_scope
        _specified = resolve_specified_scope(task, db, dimension='sub')
        if _specified is not None:
            org_ids = _specified.org_ids or _resolve_org_ids_for_scope(org_names, org_name, org_type, db)
        else:
            org_ids = _resolve_org_ids_for_scope(org_names, org_name, org_type, db)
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

    # 判断费率类型与时间范围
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

    # 费率数据表：程序自动判定（用户明确要求"固定累进费率"时才用累进表）
    data_table = (
        'lh_dc_wealth_progressive_commission_charge'
        if '固定累进' in content else 'lh_dc_wealth_commision_charge'
    )

    # v2.1.30 新增：投资性质二级过滤（如"固收增强类"）
    #   业务背景：任务27"固收增强类产品费率调整前后对比查询"
    #     关键词"固收增强类"映射到底层 lh_cal_wealth_classification.lh_secondary_classification1
    #   依据：底层投资性质二级字典（值示例：纯固收类/固收增强类/其他固收类/偏债混合类/其他混合类/平衡混合类/灵活配置类/偏股混合类/权益类/现金管理类/商品及金融衍生品类）
    secondary_classifications = None
    sec_kw_map = {
        '固收增强类': ['固收增强类'],
        '纯固收类': ['纯固收类'],
        '其他固收类': ['其他固收类'],
        '偏债混合类': ['偏债混合类'],
        '其他混合类': ['其他混合类'],
        '平衡混合类': ['平衡混合类'],
        '权益类二级': ['权益类'],
        '现金管理类二级': ['现金管理类'],
        '商品及金融衍生品类二级': ['商品及金融衍生品类'],
        '偏股混合类': ['偏股混合类'],
        '灵活配置类': ['灵活配置类'],
    }
    for kw, sec_list in sec_kw_map.items():
        if kw in content:
            secondary_classifications = sec_list
            if logger:
                logger.info(f'  v2.1.30 识别关键词"{kw}"→ 投资性质二级过滤: {sec_list}')
            break

    if logger:
        logger.info(f'[固定费率] 机构: {org_name or org_type}, 日期: {target_date}, 范围: {time_range}')
        logger.info(f'  费率口径: {",".join(FEE_LABELS[t] for t in fee_types)}；'
                    f'比较: {wants_compare}；输出方式: {plan["output_mode"]}；数据表: {data_table}')

    # v2.1.22 新增：子产品主标识去重开关
    #   默认启用去重（解决子产品主标识同时出现1和0的重复数据问题）
    #   当任务内容含"不去重"/"保留所有子产品"/"所有份额"关键词时关闭去重
    dedup_by_main_flag = not any(
        kw in content for kw in ['不去重', '保留所有子产品', '所有份额', '保留全部']
    )

    # v2.1.22 新增：构建概览配置
    overview_config = {
        'org_scope': org_name or org_type or '',
        'issuer_types': [org_type] if org_type else None,
    }

    export_name = _resolve_export_name(task)
    multi_source = len(fee_types) > 1
    merge_output = multi_source and plan['output_mode'] == 'merge'

    def _requirement_spec(uniqueness_fields, date_field):
        return {
            'product_scope': {'dimension': 'sub', 'task_category': '固定费率'},
            'uniqueness_fields': uniqueness_fields,
            'uniqueness_dimension': 'sub',
            'uniqueness_composite_enabled': True,
            'uniqueness_date_type': date_field,
        }

    def _run_check(path, base, spec):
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
                requirement_spec=spec,
                timestamp=timestamp,
            )
            return report.report_path if report else None
        except Exception as e:
            if logger:
                logger.warn(f'  [固定费率] 检查报告生成失败: {e}')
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

        result = export_fixed_fee_info(
            fee_type=ft,
            time_range=time_range,
            target_date=target_date,
            start_date=start_date,
            end_date=end_date,
            data_table=data_table,
            org_ids=org_ids,
            non_interactive=True,
            output_path=path,
            logger=logger,
            display_mode=display_mode,
            dedup_by_main_flag=dedup_by_main_flag,
            filter_first_adjustment=compare,  # v2.4.1：合并一行时点也过滤"调整前全空"（原仅区间）
            include_adjustment_compare=compare,  # 2026-09-26：默认不做调整前后对比
            secondary_classifications=secondary_classifications,  # v2.1.30 新增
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
        date_field = ('调整日期' if wants_compare and display_mode == 'merge_one_row'
                      else '统计日期' if wants_compare else '费率日期')
        unified = ['登记编码', '发行机构销售代码', '费率类型', date_field]
        check_file = _run_check(export_path, f'{export_name}_检查',
                                _requirement_spec(unified, date_field))
        return TaskResult(
            export_file=export_path if os.path.exists(export_path) else None,
            check_file=check_file,
            product_count=sum(int(v['result'].get('product_count') or 0) for v in variants),
            row_count=sum(int(v['result'].get('row_count') or 0) for v in variants),
            sheet_count=scan_excel_stats(export_path)[1],
        )

    # 单口径 / 分表：各自生成检查报告
    for v in variants:
        ft, compare = v['fee_type'], v['compare']
        if ft == 'adjustment' and compare and display_mode == 'merge_one_row':
            uniqueness_fields = ['登记编码', '发行机构销售代码', '调整日期']
        elif ft == 'adjustment' and compare and display_mode == 'two_row':
            uniqueness_fields = ['登记编码', '发行机构销售代码', '统计日期']
        else:
            uniqueness_fields = ['登记编码', '发行机构销售代码', '费率日期']
        date_field = ('调整日期' if '调整日期' in uniqueness_fields
                      else '统计日期' if '统计日期' in uniqueness_fields else '费率日期')
        base = (f'{export_name}_检查' if not multi_source
                else f'{export_name}_{FEE_LABELS[ft]}_检查')
        v['check_file'] = _run_check(
            v['path'], base, _requirement_spec(uniqueness_fields, date_field))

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
