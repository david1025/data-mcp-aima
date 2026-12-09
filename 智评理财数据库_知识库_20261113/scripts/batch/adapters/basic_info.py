# -*- coding: utf-8 -*-
"""
basic_info - _exec_basic_info 业务适配器（v2.4 架构迁移）

业务适配器独立存放于 scripts/batch/adapters/（规范：任务代码分离策略）。
本模块仅包含「基础信息」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

迁移说明：本文件由 task_router.py 抽取生成（2026-08-03，v2.4 架构重构），
函数体与迁移前完全一致，仅改变了物理存放位置。
"""

import datetime
import os
from typing import Dict
from task_router import (
    TaskResult, parse_org_scope, parse_date_info, resolve_org_ids, resolve_output_dir, make_timestamp, build_export_filename_with_seq_date, build_check_filename_with_seq_date, scan_excel_stats, find_check_file, parse_field_filters, apply_ambiguous_resolutions, confirm_ambiguous_word,
)
from data_extraction_utils import dedupe_sub_product_by_main_flag


def _need_product_series(task: Dict) -> bool:
    """是否需要在基础信息导出中追加产品系列字段（v2.6）

    触发条件：task 经分类别名归一注入 __need_product_series__（任务分类=「产品系列」）。
    """
    return bool(task.get('__need_product_series__'))


def _need_product_tag(task: Dict) -> bool:
    """是否需要在基础信息导出中追加产品标签字段（v2.7）

    触发条件：task 经分类别名归一注入 __need_product_tag__（任务分类=「产品标签」）。
    """
    return bool(task.get('__need_product_tag__'))


def _exec_basic_info(task: Dict, logger=None) -> TaskResult:
    """基础信息适配器（任务 1-12）

    复用 query_engine.mysql_query_basic_info + export_unified_excel

    v2.1.11 升级：
      - 任务 1-12（从原 1-4 扩展）覆盖 12 种基础信息查询场景
      - 任务主题不参与参数解析——只读 task.get('任务内容')
      - 移除"新发"分支（v2.1.11 起，'新发'走新适配器 _exec_issue_info）
    """
    import mydb_module as mm
    import my_log
    from query_engine import mysql_query_basic_info, export_unified_excel, DEFAULT_BASIC_FIELDS_ORDER

    content = task.get('任务内容', '')
    # v2.1.11 修复：任务主题不参与参数解析（用户确认）
    #   只读 task.get('任务内容')，忽略 task.get('任务主题')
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
            logger.info(f'[基础信息] 机构: {org_name or org_type}, org_ids={org_ids[:5]}..., 日期={target_date}')

        # v2.1.7 重构：从确认项"存续产品模式"读取用户确认的 6 种存续模式
        # 取代原"判断存续类型"硬编码（只能 point / range 两种）。
        # 模式对照：
        #   1. 统计日期存续    → point (actual_start_date <= target_date AND (end IS NULL OR end > target_date))
        #   2. 最新日期存续    → point_today (同 1 但 target_date = CURRENT_DATE)
        #   3. 统计区间存续    → range (start..end)
        #   4. 不限定日期但需要成立 → no_date_founded (仅 实际募集情况说明 != 5)
        #   5. 不限定日期但需要已经成立 → no_date_established (actual_start_date <= target_date AND != 5)
        #   6. 日期和状态不限制 → no_filter
        from confirmation_status import get_records
        from confirmation_inference import SURVIVAL_MODES
        # v2.1.7 修复：使用 get_records() 拿带 value 的字典（get_confirmed_registry 只返回名称 set）
        records = get_records()
        # 读存续模式（key 在 value 起始位置：'1（统计日期存续）...'）
        survival_mode_key = '1'  # 兜底
        survival_record = records.get('存续产品模式')
        if survival_record and survival_record.value:
            value_str = survival_record.value.strip()
            # v2.1.17 修复：识别 value 中含"不限定/不限/不要求/全部"等模糊表述
            #   - "不限定（不限定结束日期）"→ 模糊判断为模式 4
            #   - "不限日期但要求成立"→ 模式 4
            #   - "不限定日期和状态"→ 模式 6
            #   - "不限定结束日期" + "要求成立"→ 模式 4
            if any(kw in value_str for kw in ['不限定', '不限', '不要求', '全部']):
                # 进一步判断是模式 4、5 还是 6
                # 模式 6 触发：含"状态"/"不限制"/"全部都不限"
                if ('状态' in value_str or '日期和状态' in value_str
                    or '不限制' in value_str or '全部都不限' in value_str
                    or value_str in ['全部', '全部不限制']):
                    survival_mode_key = '6'
                elif '已经成立' in value_str or '已成立' in value_str:
                    survival_mode_key = '5'
                else:
                    # 默认："不限定"+"要求成立"→ 模式 4
                    survival_mode_key = '4'
            elif value_str and value_str[0].isdigit():
                # value 形如 "1（统计日期存续）：..." → 取首字符作为 key
                key_candidate = value_str[0]
                if key_candidate in SURVIVAL_MODES:
                    survival_mode_key = key_candidate

        survival_type = 'point'
        date_range = None
        if survival_mode_key == '1':
            # 统计日期存续：使用 point 模式
            survival_type = 'point'
        elif survival_mode_key == '2':
            # 最新日期存续：使用 point 模式，target_date 用今天
            survival_type = 'point_today'
        elif survival_mode_key == '3':
            # 统计区间存续
            if date_info.get('type') == 'range' and date_info.get('start'):
                survival_type = 'range'
                date_range = (date_info['start'], date_info['end'])
            else:
                # 内容无明确区间，回退到 point
                survival_type = 'point'
        elif survival_mode_key == '4':
            # 不限定日期但需要成立（仅 实际募集情况说明 != 5）
            survival_type = 'no_date_founded'
        elif survival_mode_key == '5':
            # 不限定日期但需要已经成立
            survival_type = 'no_date_established'
        elif survival_mode_key == '6':
            # 日期和状态不限制
            survival_type = 'no_filter'

        # v2.1.11 移除："新发"逻辑已迁移到 _exec_issue_info
        #   旧实现：在 _exec_basic_info 内通过 if '新发' in content 触发
        #   新实现：'发行情况' 分类任务路由到 _exec_issue_info（强制 new_issue 模式 + first_raising_start_date）
        #   此处不再有"新发"分支判断

        # v2.1.11：解析业务字段值筛选条件
        # v2.1.12 升级：parse_field_filters 返回 (filters, ambiguous_list) 元组
        parse_result = parse_field_filters(content)
        if isinstance(parse_result, tuple) and len(parse_result) == 2:
            field_filters, ambiguous_list = parse_result
        else:
            # 兼容旧返回（仅 filters 字典）
            field_filters = parse_result
            ambiguous_list = []
        if field_filters and logger:
            logger.info(f'  [field_filters] 解析到筛选条件: {field_filters}')
        # v2.1.12 升级：歧义词强制用户确认（4 项筛选逻辑）
        #   流程：parse_field_filters 识别到歧义词 → 阻断 → 调 confirm_ambiguous_word 让用户选 → 写入 filter
        #   4 项：母 / 子 / AND / OR + 取消
        if ambiguous_list:
            for amb in ambiguous_list:
                if logger:
                    logger.warn(f'  [歧义词] 任务内容含歧义词: {amb["raw"]}={amb["value"]}, '
                               f'候选字段: {amb["candidates"]}')
                # v2.1.12 关键修复：从 confirmation_status 读取用户已确认的选择
                try:
                    from confirmation_status import get_records
                    _recs = get_records()
                    amb_key = f'歧义词_{amb["raw"]}_{amb["value"]}_筛选逻辑'
                    _rec = _recs.get(amb_key)
                    if _rec and _rec.value:
                        user_choice = _rec.value.strip()[0] if _rec.value.strip() and _rec.value.strip()[0] in '01234' else None
                        if user_choice:
                            if logger:
                                logger.info(f'  [confirm_ambiguous_word] 用户已确认: [{user_choice}]')
                            field_filters = apply_ambiguous_resolutions(
                                field_filters, [amb], {0: user_choice},
                                task_no=task.get('序号'), logger=logger
                            )
                        else:
                            if logger:
                                logger.warn(f'  [confirm_ambiguous_word] 无法解析用户选择: {_rec.value}')
                    else:
                        # v2.1.12 彻底修复：用户未确认歧义词时**阻断执行**，不返回全量数据
                        if logger:
                            logger.error(f'  [confirm_ambiguous_word] 用户未确认歧义词「{amb["raw"]}={amb["value"]}」'
                                        f'--已阻断执行，避免返回全量数据')
                        raise ValueError(
                            f'歧义词「{amb["raw"]}={amb["value"]}」未确认筛选逻辑--'
                            f'请通过 confirm_ambiguous_word 注册用户选择（1/2/3/4/0）'
                        )
                except ImportError:
                    if logger:
                        logger.error(f'  [confirm_ambiguous_word] 无法导入 confirmation_status--已阻断执行')
                    raise ValueError('无法导入 confirmation_status 模块')

        if field_filters and logger:
            logger.info(f'  [field_filters] 最终筛选条件: {field_filters}')

        # v2.1.24 修订：从确认项读取产品维度，母产品维度仅按登记编码去重
        # 2026-09-14：产品维度同时决定是否追加子产品维度附加派生字段「是否为新增份额」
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

        # 查询基本信息
        df_basic = mysql_query_basic_info(
            db=db,
            target_org_ids=org_ids,
            target_date=target_date,
            fields_cn=list(DEFAULT_BASIC_FIELDS_ORDER),
            logger=logger,
            survival_type=survival_type,
            date_range=date_range,
            product_dimension='sub',  # 基础信息查询恒为子产品行；母产品维度在下方按登记编码去重
            new_issue_date_field='first_raising_start_date',  # v2.1.17：默认募集开始日期（new_issue 走 _exec_issue_info）
            field_filters=field_filters,  # v2.1.11：业务字段值筛选
            include_new_share_flag=(_dim_for_dedup == 'sub'),  # 仅子产品维度追加「是否为新增份额」
        )

        if df_basic is None or df_basic.empty:
            if logger:
                logger.warn('[基础信息] 查询结果为空')
            return TaskResult()

        # v2.1.23 新增：子产品维度 main_flag 去重兜底（mysql_query_basic_info 已有去重，此处为防御性二次校验）
        df_basic = dedupe_sub_product_by_main_flag(
            df_basic, logger=logger, task_category='基础信息',
            product_dimension=_dim_for_dedup,
        )

        # v2.6：产品系列字段扩展接入（一级系列/二级系列）
        #   触发：任务分类别名归一为「产品系列」（__need_product_series__）。
        #   系列列经 enrich_product_series 追加到基础信息字段
        #   **之后**，不插入字段之间，保持基础信息默认字段顺序（基础产品信息底层逻辑 §3.1）。
        if _need_product_series(task):
            try:
                from product_series_utils import enrich_product_series
                if '产品ID' in df_basic.columns:
                    df_basic = enrich_product_series(
                        df_basic, db, product_id_col='产品ID', include_level2=True,
                    )
                    if logger:
                        _l1 = df_basic['一级系列'].notna().sum() if '一级系列' in df_basic.columns else 0
                        _l2 = df_basic['二级系列'].notna().sum() if '二级系列' in df_basic.columns else 0
                        logger.info(f'[基础信息-产品系列] 已追加 一级系列/二级系列；非空数: 一级 {_l1} / 二级 {_l2}')
                else:
                    if logger:
                        logger.warn('[基础信息-产品系列] df 缺「产品ID」列，跳过系列字段追加')
            except Exception as e:
                if logger:
                    logger.warn(f'[基础信息-产品系列] enrich_product_series 失败（不影响主数据导出）: {e}')

        # v2.7：产品标签字段扩展接入（母产品标签/子产品标签）
        #   触发：任务分类别名归一为「产品标签」（__need_product_tag__）。
        #   标签列经 enrich_product_tags 追加到已有字段
        #   **之后**，保持基础信息默认字段顺序；母产品标签在前、子产品标签在后。
        if _need_product_tag(task):
            try:
                from product_tag_utils import enrich_product_tags, get_tag_task_spec
                if '登记编码' in df_basic.columns:
                    _tag_spec = get_tag_task_spec(task)
                    _tag_cols = _tag_spec['export_dimensions'] or ['product', 'sale']
                    df_basic = enrich_product_tags(
                        df_basic, db,
                        product_code_col='登记编码',
                        sale_code_col='发行机构销售代码',
                        include_product_tag=('product' in _tag_cols),
                        include_sale_tag=('sale' in _tag_cols),
                    )
                    if logger:
                        _pt = df_basic['母产品标签'].notna().sum() if '母产品标签' in df_basic.columns else 0
                        _st = df_basic['子产品标签'].notna().sum() if '子产品标签' in df_basic.columns else 0
                        logger.info(f'[基础信息-产品标签] 已追加标签列 维度={_tag_cols}；非空数: 母 {_pt} / 子 {_st}')
                else:
                    if logger:
                        logger.warn('[基础信息-产品标签] df 缺「登记编码」列，跳过标签字段追加')
            except Exception as e:
                if logger:
                    logger.warn(f'[基础信息-产品标签] enrich_product_tags 失败（不影响主数据导出）: {e}')

        # 输出路径
        output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
        timestamp = make_timestamp()
        # 用户确认：文件名包含任务序号和日期
        # 格式：任务1_存续产品基本信息_20260630_导出_<HHMMSS>.xlsx
        export_filename = build_export_filename_with_seq_date(task, target_date, timestamp)
        export_path = os.path.join(output_dir, export_filename)

        # 排序配置：登记编码 + 销售代码升序（用户确认）
        sort_config = {
            'sort_columns': [('登记编码', True), ('发行机构销售代码', True)],
            'description': '登记编码 + 销售代码升序',
        }

        # v2.1.7 修复：构造 overview_config 和 check_requirement_spec 时透传 target_date
        # 否则 _auto_derive_overview_config 会用 date.today() 作为 fallback，导致检查报告
        # 中的"统计日期"被错误地填为执行日期（2026-07-27）而非任务确认的统计日期（2026-06-30）
        overview_config = {
            'product_dimension': 'sub',
            'target_date': target_date,             # ← 用户确认的统计日期
            'survival_type': survival_type,
            'date_method': 'exact_date',
            'survival_date_range': date_range,
            'org_scope': '所有发行机构' if org_name is None and org_type is None else (org_name or org_type),
            'issuer_types': [org_type] if org_type else None,
            'issuers': [org_name] if org_name else None,
            'lookback_start_date': '2019-01-01',
        }

        check_requirement_spec = {
            'product_scope': {
                'dimension': 'sub',
                'target_date': target_date,
                'survival_type': survival_type,
                'date_method': 'exact_date',
                'survival_date_range': date_range,
                'issuer_types': [org_type] if org_type else None,
                'issuers': [org_name] if org_name else None,
            },
            'uniqueness_fields': ['登记编码', '发行机构销售代码'],
            'uniqueness_dimension': 'sub',
            'uniqueness_composite_enabled': True,
            'uniqueness_date_type': '',
            'overview_config': overview_config,
            'overview_extra_info': {
                '任务主题': task.get('任务主题', '存续产品基本信息'),
                '任务内容': task.get('任务内容', ''),
                '统计日期': target_date,
            },
        }

        # 导出（export_unified_excel 内置规范36自动检查）
        # 注意：基础信息任务只查 MySQL，不需要 ES 客户端，避免触发 es_client.get_es_client() 的版本兼容 bug
        # v2.1.7：确认项注册已由 dispatch 入口的 pre_execute_confirmation_check 统一处理
        # v2.1.7 修复：不传 project_name 参数，避免 path_manager 触发"全市场"等名称的子目录逻辑
        #       导致输出文件落到错误路径（任务表已通过 export_path 指定了具体路径）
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
        # 检查文件名与导出文件名同前缀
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
