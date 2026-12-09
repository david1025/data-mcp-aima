# -*- coding: utf-8 -*-
"""
issue_info - _exec_issue_info 业务适配器（v2.4 架构迁移）

业务适配器独立存放于 scripts/batch/adapters/（规范：任务代码分离策略）。
本模块仅包含「发行情况」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

迁移说明：本文件由 task_router.py 抽取生成（2026-08-03，v2.4 架构重构），
函数体与迁移前完全一致，仅改变了物理存放位置。
"""

import datetime
from typing import Dict
from task_router import (
    TaskResult, parse_org_scope, parse_date_info, resolve_org_ids, resolve_output_dir, make_timestamp, build_export_filename_with_seq_date, build_check_filename_with_seq_date, scan_excel_stats, find_check_file, safe_parse_field_filters, parse_field_filters,
)
from data_extraction_utils import dedupe_sub_product_by_main_flag


def _exec_issue_info(task: Dict, logger=None) -> TaskResult:
    """发行情况适配器（任务 13-15）

    依据 [发行信息导出底层逻辑 § 5.2](../2、业务数据导出/发行信息/发行信息导出底层逻辑.md)：
      - 业务语义：新发产品，按募集开始日期（first_raising_start_date）筛选区间 A~B
      - 复用 mysql_query_basic_info（已包含募集开始/结束日期，v2.1.13 升级）
      - survival_type='new_issue' + new_issue_date_field='first_raising_start_date'
      - 子产品维度（sub），输出字段遵循 §3.1（21+2=23 字段）

    确认项：
      - 「存续产品模式」默认 6（不限定日期和状态）
      - 「新发日期字段」默认 ① first_raising_start_date
      - 「募集情况说明过滤」默认 ①过滤募集失败（!= 5）
    """
    import mydb_module as mm
    from query_engine import mysql_query_basic_info, export_unified_excel, DEFAULT_BASIC_FIELDS_ORDER

    content = task.get('任务内容', '')
    org_name, org_type = parse_org_scope(content)
    date_info = parse_date_info(content)
    target_date = date_info.get('date') or datetime.now().strftime('%Y-%m-%d')

    # 机构 ID 解析
    db = mm.CMyDb(dbname='lh_dc_wealth_investment')
    db.connect_db()
    try:
        org_ids = resolve_org_ids(org_name, org_type, db=db)
        if not org_ids:
            raise ValueError(f'未找到匹配机构: org_name={org_name}, org_type={org_type}')

        if logger:
            logger.info(
                f'[发行情况] 机构: {org_name or org_type}, org_ids={org_ids[:5]}..., '
                f'日期={target_date}'
            )

        # 区间 [A, B] 从任务内容解析；缺省回退到 target_date 月初/月末
        start = date_info.get('start') or f'{target_date[:7]}-01'
        end = target_date
        if date_info.get('type') == 'range' and date_info.get('end'):
            end = date_info['end']

        # 从"新发日期字段"确认项读取（默认 first_raising_start_date）
        issue_date_field = 'first_raising_start_date'
        try:
            from confirmation_status import get_records
            _recs = get_records()
            _rec = _recs.get('新发日期字段')
            if _rec and _rec.value:
                _v = _rec.value.strip()
                if _v.startswith('②'):
                    issue_date_field = 'actual_start_date'
                elif _v.startswith('③'):
                    issue_date_field = 'first_raising_end_date'
        except Exception:
            pass

        # 存续产品模式从确认项读取（默认 6 = no_filter）
        survival_type = 'no_filter'
        try:
            from confirmation_status import get_records
            _recs = get_records()
            _rec = _recs.get('存续产品模式')
            if _rec and _rec.value:
                _v = _rec.value.strip()
                if _v.startswith('①'):
                    survival_type = 'point'
                elif _v.startswith('②'):
                    survival_type = 'point_today'
                elif _v.startswith('③'):
                    survival_type = 'range'
                elif _v.startswith('④'):
                    survival_type = 'no_date_founded'
                elif _v.startswith('⑤'):
                    survival_type = 'no_date_established'
                # ⑥ / 其它：保持 no_filter
        except Exception:
            pass

        date_range = (start, end)

        # v2.1.14 关键：解耦"区间筛选"和"存续状态过滤"
        #   v2.1.16 改名：确认项 "独立区间筛选" -> "是否需要新发、到期、成立区间确认"
        #   行为矩阵：
        #   ┌────────────────────────┬─────────────────────────────┬──────────────────────┐
        #   │ survival_type           │ 是否需要新发、到期、成立区间确认 │ 实际 SQL 行为        │
        #   ├────────────────────────┼─────────────────────────────┼──────────────────────┤
        #   │ new_issue（旧版）        │ (任意)                      │ 内置区间条件         │
        #   │ 其它（1-6）             │ ①启用                       │ survival + 独立区间   │
        #   │ 其它（1-6）             │ ②不启用                     │ 仅 survival          │
        #   └────────────────────────┴─────────────────────────────┴──────────────────────┘
        new_issue_date_range = None
        # v2.1.14：从"是否需要新发、到期、成立区间确认"确认项读取（默认①启用）
        enable_independent_range = True
        try:
            from confirmation_status import get_records
            _recs = get_records()
            _rec = _recs.get('是否需要新发、到期、成立区间确认')
            if _rec and _rec.value and _rec.value.strip().startswith('②'):
                enable_independent_range = False
        except Exception:
            pass

        if survival_type == 'new_issue':
            # 旧版：survival_cond 内部已经处理 date_range，不需额外传
            pass
        elif enable_independent_range:
            # v2.1.14：把"6月新发"作为独立 new_issue_date_range 传入
            new_issue_date_range = date_range
            if logger:
                logger.info(
                    f'[发行情况] survival={survival_type}（存续条件） + '
                    f'独立 new_issue_date_range={new_issue_date_range}（区间条件）'
                )
        else:
            if logger:
                logger.info(
                    f'[发行情况] survival={survival_type}（仅存续条件，用户禁用独立区间）'
                )

        if logger:
            logger.info(
                f'[发行情况] date_field={issue_date_field}, '
                f'区间 {start} ~ {end}, 存续模式={survival_type}'
            )

        # 业务字段值筛选（v2.1.14：使用 safe_parse_field_filters 防止 tuple 错误）
        field_filters, _ambiguous_list = safe_parse_field_filters(content)
        if field_filters and logger:
            logger.info(f'  [field_filters] {field_filters}')

        # 查询基本信息（复用 mysql_query_basic_info，字段列表 23 字段含募集开始/结束日期）
        df_basic = mysql_query_basic_info(
            db=db,
            target_org_ids=org_ids,
            target_date=target_date,
            fields_cn=list(DEFAULT_BASIC_FIELDS_ORDER),
            logger=logger,
            survival_type=survival_type,
            date_range=date_range,
            product_dimension='sub',
            new_issue_date_field=issue_date_field,
            new_issue_date_range=new_issue_date_range,  # v2.1.14：新发/到期/成立区间确认
            field_filters=field_filters,
        )

        if df_basic is None or df_basic.empty:
            if logger:
                logger.warn('[发行情况] 查询结果为空')
            return TaskResult()

        # v2.1.23 新增：子产品维度 main_flag 去重兜底
        # v2.1.24 修订：从确认项读取产品维度，母产品维度仅按登记编码去重
        _dim_for_dedup = 'sub'  # 默认子产品维度
        try:
            from confirmation_status import get_records as _get_rec
            _dim_rec = _get_rec().get('产品维度')
            if _dim_rec and _dim_rec.value:
                _dim_val = str(_dim_rec.value).strip()
                if '母产品' in _dim_val or 'product' in _dim_val.lower():
                    _dim_for_dedup = 'product'
        except Exception:
            pass
        df_basic = dedupe_sub_product_by_main_flag(
            df_basic, logger=logger, task_category='发行情况',
            product_dimension=_dim_for_dedup,
        )

        # v2.1.16 新增：产品名称 OR 匹配 post-filter
        #   任务15 用户选"子产品 OR 母产品名称（任一匹配）"——field_filters 不支持 OR 语义，
        #   SQL 层只能 AND。这里在 DataFrame 上补一段 post-filter，让母产品名称含"X"的产品
        #   即使子产品名称不含也被保留。
        name_filter_field = None  # 'sub' / 'parent' / 'sub_or_parent' / None
        try:
            from confirmation_status import get_records
            _recs = get_records()
            _rec = _recs.get('匹配的产品名称字段')
            if _rec and _rec.value:
                _v = _rec.value.strip()
                if _v.startswith('①'):
                    name_filter_field = 'sub'
                elif _v.startswith('②'):
                    name_filter_field = 'parent'
                elif _v.startswith('③'):
                    name_filter_field = 'sub_or_parent'
        except Exception:
            pass

        if name_filter_field == 'sub_or_parent':
            # 提取所有"产品名称含 X"中的关键字 X（从 ambiguous_list 中提取）
            # 或者直接从 field_filters 中找
            keywords = []
            # 优先从 ambiguous_list 找
            _ambig_list = []
            try:
                _pr = parse_field_filters(content)
                if isinstance(_pr, tuple) and len(_pr) == 2:
                    _, _ambig_list = _pr
            except Exception:
                pass
            for amb in _ambig_list:
                if isinstance(amb, dict) and amb.get('value'):
                    keywords.append(str(amb['value']))
            # 否则从 field_filters 中"子产品名称"或"母产品名称"模糊值找
            if not keywords and field_filters:
                for cn, spec in field_filters.items():
                    if cn in ('子产品名称', '母产品名称') and isinstance(spec, dict):
                        if spec.get('match_mode') == 'fuzzy':
                            for v in spec.get('values', []):
                                keywords.append(str(v))
            if keywords:
                if logger:
                    logger.info(
                        f'  [v2.1.16 OR post-filter] keywords={keywords}, '
                        f'字段=子产品 OR 母产品'
                    )
                # 子产品 OR 母产品任一含 X（无 pandas 依赖）
                def _row_match(row):
                    for kw in keywords:
                        # 子产品名称
                        v_sub = str(row.get('子产品名称', '') or '')
                        if kw in v_sub:
                            return True
                        # 母产品名称
                        v_par = str(row.get('母产品名称', '') or '')
                        if kw in v_par:
                            return True
                    return False

                keep_mask = df_basic.apply(_row_match, axis=1)
                original_count = len(df_basic)
                df_basic = df_basic[keep_mask].reset_index(drop=True)
                if logger:
                    logger.info(
                        f'  [v2.1.16 OR post-filter] {original_count} -> {len(df_basic)} 行'
                    )
                # 同步移除 field_filters 里可能错误的子产品/母产品精确匹配
                if field_filters:
                    for cn in ('子产品名称', '母产品名称'):
                        if cn in field_filters:
                            del field_filters[cn]
        elif name_filter_field == 'sub':
            # 用户只选子产品，但 field_filters 已经有"子产品名称含 X"，
            # SQL 已经处理，无需 post-filter
            if logger:
                logger.info('  [name_filter] 子产品名称（SQL 层已处理）')
        elif name_filter_field == 'parent':
            # 用户只选母产品，但母产品名称是跨表字段，
            # SQL 不支持——需要 DataFrame 后过滤
            # 实际上 mysql_query_basic_info 已经会通过 cross_table_params 处理
            if logger:
                logger.info('  [name_filter] 母产品名称（跨表，DataFrame 后过滤）')

        if df_basic.empty:
            if logger:
                logger.warn('[发行情况] 经名称 post-filter 后为空')
            return TaskResult()

        # 输出路径
        output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
        timestamp = make_timestamp()
        export_filename = build_export_filename_with_seq_date(task, target_date, timestamp)
        export_path = os.path.join(output_dir, export_filename)

        sort_config = {
            'sort_columns': [('登记编码', True), ('发行机构销售代码', True)],
            'description': '登记编码 + 销售代码升序',
        }

        overview_config = {
            'product_dimension': 'sub',
            'target_date': target_date,
            'survival_type': survival_type,
            'date_method': 'range',
            'survival_date_range': date_range,
            'org_scope': '所有发行机构' if org_name is None and org_type is None else (org_name or org_type),
            'issuer_types': [org_type] if org_type else None,
            'issuers': [org_name] if org_name else None,
            'lookback_start_date': '2019-01-01',
            'export_source': 'issue_info',
            'new_issue_date_field': issue_date_field,
        }

        check_requirement_spec = {
            'product_scope': {
                'dimension': 'sub',
                'target_date': target_date,
                'survival_type': survival_type,
                'date_method': 'range',
                'survival_date_range': date_range,
                'issuer_types': [org_type] if org_type else None,
                'issuers': [org_name] if org_name else None,
                'new_issue_date_field': issue_date_field,
            },
            'uniqueness_fields': ['登记编码', '发行机构销售代码'],
            'uniqueness_dimension': 'sub',
            'uniqueness_composite_enabled': True,
            'uniqueness_date_type': '',
            'overview_config': overview_config,
            'overview_extra_info': {
                '任务主题': task.get('任务主题', '发行情况查询'),
                '任务内容': task.get('任务内容', ''),
                '统计日期': target_date,
                '业务主题': '发行情况',
            },
        }

        result_path = export_unified_excel(
            df_summary=df_basic,
            es_results={},
            df_basic_raw=df_basic,
            output_path=export_path,
            logger=logger,
            sort_config=sort_config,
            task_context=task,
            overview_config=overview_config,
            check_requirement_spec=check_requirement_spec,
        )

        row_count, sheet_count = scan_excel_stats(result_path)
        check_filename = build_check_filename_with_seq_date(task, target_date, timestamp)
        check_file = find_check_file(output_dir, check_filename)

        return TaskResult(
            export_file=result_path,
            check_file=check_file,
            product_count=len(df_basic),
            row_count=row_count,
            sheet_count=sheet_count,
        )
    finally:
        try:
            db.condb.close()
        except Exception:
            pass
