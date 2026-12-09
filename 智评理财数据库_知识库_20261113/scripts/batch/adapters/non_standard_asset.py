# -*- coding: utf-8 -*-
"""
non_standard_asset - _exec_non_standard_asset 业务适配器（非标资产投资管理主题）

业务适配器独立存放于 scripts/batch/adapters/（规范《新任务开发规范》：任务代码分离策略）。
本模块仅包含「非标资产投资管理」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

表路由（规范 §4.1.3 / §4.2.3）：
  - 选项一（特定时点查询）→ lh_dc_wealth_asset_details_non_scale（主要数据源）
  - 选项二（时间段变动查询）→ lh_dc_wealth_asset_details_non（优先数据源）
"""

import datetime
import os
from typing import Dict

from task_router import (
    TaskResult, parse_org_scope, parse_date_info, resolve_org_ids,
    resolve_output_dir, make_timestamp, build_export_filename,
    build_check_filename, scan_excel_stats, find_check_file,
    _resolve_export_name, _load_local_module, safe_parse_field_filters,
)


def _read_confirmed(records, name, default=''):
    """读取用户确认项值"""
    rec = records.get(name)
    if rec and getattr(rec, 'value', None):
        return str(rec.value).strip()
    return default


def _build_non_biao_sort_config(task) -> Dict:
    """构造非标资产 sort_config（v1.4 推荐默认排序）。

    规则：
      - 用户确认的排序值为空，或等于推荐默认（登记编码→销售代码→非标统计日期→非标资产序号，均升序）
        → 返回 None，交由 export 主函数默认四键排序；
      - 用户改选其他/自定义 → 尝试按确认值构建 sort_config 覆盖；构建失败则降级为 None（主函数默认）。
    """
    user_sort = _read_confirmed(getattr(task, 'confirm', None) or {}, '基础排序方式', '')
    if not user_sort:
        return None
    from confirmation_checklist import build_sort_config, SORT_OPT_NON_BIAO_DEFAULT
    if user_sort == SORT_OPT_NON_BIAO_DEFAULT:
        return None
    if user_sort == '用户自行输入':
        # 自定义排序：由上层解析具体输入，此处不强行构造，回退主函数默认
        return None
    try:
        return build_sort_config(user_sort)
    except Exception:
        return None


def _resolve_export(records) -> str:
    """解析非标资产导出类型（选项一 vs 选项二）→ point / change

    规范 §5.1：导出前强制用户确认导出类型。
      - 选项一：特定时点非标资产查询 → point（调用 non_scale 表）
      - 选项二：时间段内非标资产变动查询 → change（调用 non 表）
    """
    val = _read_confirmed(records, '非标资产导出类型', '')
    if ('时间段' in val) or ('变动' in val) or val.startswith('选项二'):
        return 'change'
    return 'point'


def _resolve_change_types(content: str) -> list:
    """解析非标资产变更类型过滤。

    语义：
      - 内容明确要求**包含"存续"**变动类型（如"新增、减少以及存续"/"含存续"/"及存续"）
        → 返回 None（不限制，包含 增加(1)/减少(2)/存续(3) 全部）；
      - 内容提及"新增/增加"或"减少"且**未要求存续** → 仅保留 增加/减少 [1,2]，排除存续；
      - 其余 → None（不限制）。
    """
    if not content:
        return None
    include_cunxu = any(k in content for k in ('以及存续', '还有存续', '含存续', '及存续', '存续记录', '存续变动'))
    if include_cunxu:
        return None
    has_increase = any(k in content for k in ('新增', '增加'))
    has_decrease = '减少' in content
    if has_increase or has_decrease:
        return [1, 2]  # 增加 + 减少（排除存续）
    return None


# 非标唯一性标识选项 → 导出列名映射（v1.2 统一标准，用户确认 2026-08-24）
#   选项1：登记编码+变更日期+非标序号
#   选项2：登记编码+发行机构销售代码+变更日期+非标序号（子产品维度）
# 按导出类型映射：change 模式直接用「变更日期/序号」；point 模式无这两列，
#   等价映射 变更日期→统计日期、非标序号→项目名称（_scale 表产品+项目粒度）。
_NON_UNIQUENESS_TOKEN_MAP_COMMON = {
    '登记编码': '登记编码',
    '发行机构销售代码': '发行机构销售代码',
}
_NON_UNIQUENESS_TOKEN_MAP_BY_MODE = {
    'change': {'变更日期': '变更日期', '非标序号': '序号', '序号': '序号'},
    'point': {'变更日期': '统计日期', '非标序号': '项目名称'},
}


def _parse_uniqueness_fields(records, export_type: str, available_cols) -> list:
    """读取用户确认的唯一性字段组合，映射到导出列名（v1.2 统一标准）

    优先级：
      1. 用户确认的「唯一性检查字段组合」值（如"登记编码+变更日期+非标序号"）
      2. 按导出类型回退默认：
         - point：登记编码 + 项目名称（_scale 表产品+项目粒度）
         - change：登记编码 + 变更日期 + 序号（业务主键对齐）

    仅保留 available_cols 中实际存在的列，避免检查引擎因列缺失报错。
    按导出类型进行等价映射（见模块注释），保证两模式唯一性口径一致。
    """
    mode_map = _NON_UNIQUENESS_TOKEN_MAP_BY_MODE.get(export_type, {})
    val = _read_confirmed(records, '唯一性检查字段组合', '')
    if val:
        tokens = [t.strip() for t in val.replace('＋', '+').split('+') if t.strip()]
        fields = []
        for t in tokens:
            mapped = mode_map.get(t) or _NON_UNIQUENESS_TOKEN_MAP_COMMON.get(t)
            if mapped is None and t in available_cols:
                mapped = t
            if mapped and mapped in available_cols and mapped not in fields:
                fields.append(mapped)
        if fields:
            return fields
    # 回退默认
    if export_type == 'change':
        default = ['登记编码', '变更日期', '序号']
    else:
        default = ['登记编码', '项目名称']
    return [f for f in default if f in available_cols] or ['登记编码']


def _exec_non_standard_asset(task: Dict, logger=None) -> TaskResult:
    """非标资产投资管理适配器（选项一/选项二）"""
    import mydb_module as mm
    export_non_standard_asset = _load_local_module(
        'export_non_standard_asset'
    ).export_non_standard_asset
    NON_EXPORT_POINT = _load_local_module('export_non_standard_asset').NON_EXPORT_POINT

    content = task.get('任务内容', '')

    # 1) 读取用户确认（门禁必填项）
    from confirmation_status import get_records as _get_records
    _records = _get_records()

    export_type = _resolve_export(_records)
    date_info = parse_date_info(content)

    # 统计日期 / 时间段（确认值优先，其次任务内容解析，最后默认）
    # v1.2：从「非标资产统计日期」确认值解析日期口径（latest_before / exact_date）
    target_date_raw = _read_confirmed(_records, '非标资产统计日期', '') \
        or _read_confirmed(_records, '统计日期', '') \
        or date_info.get('date') \
        or datetime.now().strftime('%Y-%m-%d')
    target_date = target_date_raw
    date_mode = 'exact_date'
    if isinstance(target_date_raw, str):
        _tl = target_date_raw.strip()
        if any(k in _tl for k in ('最新一条', 'latest_before', '及之前')):
            date_mode = 'latest_before'
        # 剥离口径描述词，仅保留日期值（若含 YYYY-MM-DD）
        import re as _re
        _m = _re.search(r'\d{4}-\d{2}-\d{2}', _tl)
        if _m:
            target_date = _m.group(0)
    start_date = (
        _read_confirmed(_records, '非标资产变动起始日期', '')
        or _read_confirmed(_records, '变动起始日期', '')
        or date_info.get('start')
        or ''
    )
    end_date = (
        _read_confirmed(_records, '非标资产变动结束日期', '')
        or _read_confirmed(_records, '变动结束日期', '')
        or date_info.get('end')
        or target_date
    )

    if logger:
        logger.info(
            f'[非标资产] 导出类型: {export_type}, 统计日期: {target_date}, '
            f'变动区间: {start_date} ~ {end_date}'
        )

    # v1.3：解析投资性质二级筛选（纯固收类），并从确认项读取「是否导出非强制字段」
    pure_classification = None
    try:
        field_filters, _amb = safe_parse_field_filters(content)
        if '投资性质二级' in field_filters:
            vals = field_filters['投资性质二级']
            pure_classification = vals[0] if isinstance(vals, list) else str(vals)
        elif '投资性质' in field_filters:
            pure_classification = None  # 主分类不用于二级筛选
    except Exception as e:
        if logger:
            logger.warn(f'[非标资产] 投资性质筛选解析失败: {e}')
    _non_forced_val = _read_confirmed(_records, '是否导出非强制字段', '否').strip()
    include_non_forced_fields = _non_forced_val.startswith(('②是', '是')) and not _non_forced_val.startswith(('①否', '否'))
    if logger:
        logger.info(
            f'[非标资产] 投资性质二级筛选: {pure_classification!r}, '
            f'导出非强制字段: {include_non_forced_fields}'
        )

    # 2) 解析机构范围 → org_ids
    org_name, org_type = parse_org_scope(content)
    _db = mm.CMyDb(dbname='lh_dc_wealth_investment')
    _db.connect_db()
    try:
        org_ids = resolve_org_ids(org_name, org_type, db=_db)
        # 全市场（无机构限定）时 org_ids 为空列表，导出全市场
        if not org_ids and not (not org_name and not org_type):
            raise ValueError(f'未找到匹配机构: org_name={org_name}, org_type={org_type}')
    finally:
        try:
            _db.condb.close()
        except Exception:
            pass

    # 3) 输出路径（规范 37：产物与任务专属代码同目录）
    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    os.makedirs(output_dir, exist_ok=True)
    timestamp = make_timestamp()
    export_name = _resolve_export_name(task)
    export_filename = build_export_filename(task, timestamp)
    export_path = os.path.join(output_dir, export_filename)

    # 4) 调用权威导出函数（返回 DataFrame，不写文件；v1.3 产品全集架构）
    result = export_non_standard_asset(
        org_ids=org_ids if org_ids else None,
        export_type=export_type,
        target_date=target_date,
        start_date=start_date,
        end_date=end_date,
        date_mode=date_mode,
        pure_classification=pure_classification,
        change_types=_resolve_change_types(content),
        include_non_forced_fields=include_non_forced_fields,
        non_interactive=True,
        output_dir=None,
        logger=logger,
    )

    dataframes = result.get('dataframes', [])
    if not dataframes:
        if logger:
            logger.warn('[非标资产] 查询结果为空')
        return TaskResult(export_file=None, check_file=None, product_count=0, row_count=0, sheet_count=0)

    df = dataframes[0]
    table_name = result.get('table_name', '')

    # 5) 统一导出管线（规范 33 概览 + 规范 36 检查 + 固定样式 + 主汇总表 + 法律声明）
    from query_engine import export_unified_excel
    org_label = org_name or org_type or '所有发行机构'
    overview_config = {
        'export_source': 'non_standard_asset',
        'product_dimension': '母产品',
        'org_scope': org_label,
        'issuer_types': [org_type] if org_type else None,
        'issuers': [org_name] if org_name else None,
        'target_date': target_date,
        'export_type': export_type,
        'start_date': start_date,
        'end_date': end_date,
        'survival_type': 'point' if export_type != 'change' else 'range',
        'product_universe': True,  # v1.3 产品全集（不可丢产品）
    }

    # v1.4 产品全集 + 非标明细展开；唯一性 = 产品标识(登记编码) + 非标统计日期 + 非标资产序号
    #   （序号按产品内生成，需含产品标识避免跨产品重复）
    dimension = 'product'
    uniqueness_fields = ['登记编码', '非标统计日期', '非标资产序号']
    # change 模式（区间存续）：R015 需 survival_type='range' + date_range=(起,止)，
    #   否则会用无效的 target_date（'不适用'）判定存续窗口，造成误报。
    is_range = (export_type != 'point')
    check_requirement_spec = {
        'product_scope': {
            'product_dimension': dimension,
            'dimension': dimension,
            'export_source': 'non_standard_asset',
            'task_category': '非标资产',
            'target_date': end_date if is_range else target_date,
            'survival_type': 'range' if is_range else 'point',
            'survival_date_range': (start_date, end_date) if is_range else None,
            'issuer_types': [org_type] if org_type else None,
            'issuers': [org_name] if org_name else None,
            'product_universe': True,
        },
        'uniqueness_fields': uniqueness_fields,
        'uniqueness_dimension': dimension,
        'uniqueness_composite_enabled': True,
        'uniqueness_date_type': '',
        'overview_config': overview_config,
        'overview_extra_info': {
            'target_date': target_date,
            'export_type': export_type,
            'start_date': start_date,
            'end_date': end_date,
            'source_table': table_name,
            'uniqueness_fields': uniqueness_fields,
            'pure_classification': pure_classification,
        },
    }

    result_path = export_unified_excel(
        df_summary=df,
        es_results={},
        df_basic_raw=df,
        output_path=export_path,
        overview_config=overview_config,
        check_requirement_spec=check_requirement_spec,
        logger=logger,
        # v1.4：排序作为"推荐默认"（登记编码→发行机构销售代码→非标统计日期→非标资产序号，均升序）。
        #   用户若在确认环节改选其他/自定义，则由适配器构建 sort_config 覆盖；否则交给主函数默认四键排序。
        sort_config=_build_non_biao_sort_config(task),
        task_context=task,
    )

    export_file = result_path if result_path and os.path.exists(result_path) else export_path
    row_count, sheet_count = scan_excel_stats(export_file)
    check_filename = build_check_filename(task, timestamp)
    check_file = find_check_file(output_dir, check_filename)

    return TaskResult(
        export_file=export_file,
        check_file=check_file,
        product_count=len(df),
        row_count=row_count,
        sheet_count=sheet_count,
    )
