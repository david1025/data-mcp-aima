# -*- coding: utf-8 -*-
"""
balance - _exec_balance 业务适配器（v2.4 架构迁移）

业务适配器独立存放于 scripts/batch/adapters/（规范：任务代码分离策略）。
本模块仅包含「规模数据」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

迁移说明：本文件由 task_router.py 抽取生成（2026-08-03，v2.4 架构重构），
函数体与迁移前完全一致，仅改变了物理存放位置。
"""

import datetime
import os
from typing import Dict, Optional
from task_router import (
    TaskResult, parse_org_scope, parse_date_info, resolve_org_ids, resolve_output_dir, make_timestamp, build_export_filename, build_check_filename, scan_excel_stats, find_check_file, _resolve_export_name, _load_local_module, parse_field_filters,
)
from data_extraction_utils import dedupe_sub_product_by_main_flag


def resolve_cash_balance_dimension(scale_dimension_value: str,
                                   scale_caliber_value: str,
                                   content: str = '') -> Optional[str]:
    """现金管理类「存续规模」是否导出及维度（条件项，向后兼容）。

    规则（《现金管理类导出底层逻辑.md》§5.1 / 2026-09-14 回归口径）：
      - 规模为**条件项**：仅当任务确实涉及规模数据时才导出规模——判定依据为用户是否
        确认「规模口径」（规模确认项，条件触发），或任务内容含"规模"字样；
      - 未涉及规模时返回 None（跳过存续规模字段），如"仅导出基本信息 + 近7日年化收益率"
        的现金管理任务。

    Args:
        scale_dimension_value: 「规模维度」确认值（含"母产品"→product，否则 sub）
        scale_caliber_value: 「规模口径」确认值（空表示用户未确认规模口径）
        content: 任务内容（用于兼容历史"内容含规模"场景）

    Returns:
        'product' / 'sub' / None（None 表示本任务不导出存续规模）
    """
    if not scale_caliber_value and '规模' not in (content or ''):
        return None
    return 'product' if '母产品' in (scale_dimension_value or '') else 'sub'


def _exec_balance(task: Dict, logger=None) -> TaskResult:
    """规模数据适配器（任务 21-23）

    任务21/23：存续规模/披露规模 -> export_balance
    任务22：现金管理类净值和规模 -> cash_mgmt_utils
    """
    content = task.get('任务内容', '')
    # v2.6：任务分类别名归一后，显式用「现金管理类」分类的任务通过标记进入现金分支
    #   （内容无"现金管理类"字样时，依靠 __raw_category_hint__ 判定，避免误走存续规模）
    if '现金管理类' in content or task.get('__raw_category_hint__') == '现金管理类':
        # 任务22/39：现金管理类
        cash_mgmt_utils = _load_local_module('cash_mgmt_utils')
        if logger:
            logger.info('[规模数据] 分流到现金管理类')

        output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
        timestamp = make_timestamp()
        # 问题 5 修复：export_name 取完整任务主题（不截断括号）
        export_name = _resolve_export_name(task)
        export_filename = build_export_filename(task, timestamp)
        export_path = os.path.join(output_dir, export_filename)

        # v2.1.39 修复：解析机构范围 -> org_ids
        #   原实现不传 org_ids，导致导出全市场现金管理类产品（漏掉"城商理财公司"等机构过滤）
        org_name, org_type = parse_org_scope(content)
        import mydb_module as mm
        _db = mm.CMyDb(dbname='lh_dc_wealth_investment')
        _db.connect_db()
        try:
            # 指定产品范围（可选）：任务级 sub_id 白名单优先于机构圈定
            from specified_product_utils import resolve_specified_scope
            _specified_cash = resolve_specified_scope(task, _db, dimension='sub')
            if _specified_cash is not None:
                org_ids = _specified_cash.org_ids or resolve_org_ids(org_name, org_type, db=_db)
            else:
                org_ids = resolve_org_ids(org_name, org_type, db=_db)
            if not org_ids:
                raise ValueError(f'未找到匹配机构: org_name={org_name}, org_type={org_type}')
        finally:
            try:
                _db.condb.close()
            except Exception:
                pass
        sub_id_whitelist = _specified_cash.sub_ids if _specified_cash is not None else None

        # v2.1.39 修复：读取用户确认项（近7日年化数据源 / 规模维度 / 规模口径 / 追溯范围 / 存续模式）
        from confirmation_status import get_records as _get_conf_records
        _records = _get_conf_records()

        def _get_value(name, default=''):
            rec = _records.get(name)
            if rec and getattr(rec, 'value', None):
                return str(rec.value).strip()
            return default

        _yield_value = _get_value('近7日年化收益率数据源', '①披露值yield_7d')
        yield_source = 'disclosed' if ('披露' in _yield_value or _yield_value.startswith('①')) else 'compound'

        _scale_dim_value = _get_value('规模维度', '②子产品规模')
        _scale_cal_value = _get_value('规模口径', '')
        balance_caliber = 'disclosure' if ('披露' in _scale_cal_value or _scale_cal_value.startswith('①')) else 'estimated'
        # 规模为条件项（《现金管理类导出底层逻辑.md》§5.1）：未确认规模口径且内容未涉规模时
        #   不导出存续规模（balance_dimension=None），避免"仅基本信息 + 近7日年化"任务被强加规模字段。
        balance_dimension = resolve_cash_balance_dimension(
            _scale_dim_value, _scale_cal_value, content,
        )

        _trace_value = _get_value('追溯范围', '①追溯到最早（2019）')
        balance_trace_range = 'earliest'
        if '指定年份' in _trace_value or _trace_value.startswith('②'):
            balance_trace_range = 'year'
        elif '指定期限' in _trace_value or _trace_value.startswith('③'):
            balance_trace_range = 'period'

        # 存续产品模式 -> survival_type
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

        _date_info = parse_date_info(content)
        target_date = _date_info.get('date') or datetime.date.today().strftime('%Y-%m-%d')

        if logger:
            logger.info(
                f'[规模数据-现金管理] 机构: {org_name or org_type}, org_ids={org_ids[:5]}..., '
                f'统计日期: {target_date}, yield_source={yield_source}, '
                f'规模: 维度={balance_dimension}, 口径={balance_caliber}, 追溯={balance_trace_range}, '
                f'存续模式={survival_type}'
            )

        # 调用现金管理类工具（返回合并 DataFrame：基础信息 + 万份收益 + 7日年化 + 规模）
        if hasattr(cash_mgmt_utils, 'export_cash_mgmt'):
            df_result = cash_mgmt_utils.export_cash_mgmt(
                statistics_date=target_date,
                org_ids=org_ids,
                yield_source=yield_source,
                survival_type=survival_type,
                balance_dimension=balance_dimension,
                balance_caliber=balance_caliber,
                balance_trace_range=balance_trace_range,
                sub_id_whitelist=sub_id_whitelist,
                logger=logger,
            )
        else:
            raise RuntimeError('cash_mgmt_utils 模块需实现 export_cash_mgmt 入口')

        if df_result is None or df_result.empty:
            if logger:
                logger.warn('[规模数据-现金管理] 查询结果为空')
            return TaskResult()

        # 统一导出管线（规范 33 概览 + 规范 36 检查 + 固定样式 + 主汇总表）
        from query_engine import export_unified_excel
        overview_config = {
            'export_source': 'cash_mgmt',
            'product_dimension': 'sub',
            'target_date': target_date,
            'survival_type': survival_type,
            'date_method': 'latest_before',   # 用户确认：统计日前最近一条
            'org_scope': org_name or org_type or '所有发行机构',
            'issuer_types': [org_type] if org_type else None,
            'issuers': [org_name] if org_name else None,
            'yield_7d_source': yield_source,
            'scale_dimension': balance_dimension,
            'scale_caliber': balance_caliber,
            'scale_trace_range': balance_trace_range,
            'lookback_start_date': '2019-01-01',
        }
        check_requirement_spec = {
            'product_scope': {
                'dimension': 'sub',
                'export_source': 'cash_mgmt',
                'target_date': target_date,
                'survival_type': survival_type,
                'date_method': 'latest_before',
                'issuer_types': [org_type] if org_type else None,
                'issuers': [org_name] if org_name else None,
            },
            'uniqueness_fields': ['登记编码', '发行机构销售代码'],
            'uniqueness_dimension': 'sub',
            'uniqueness_composite_enabled': True,
            'uniqueness_date_type': '',
            'overview_config': overview_config,
            'overview_extra_info': {
                '任务主题': task.get('任务主题', '现金管理类产品的净值和规模查询'),
                '任务内容': task.get('任务内容', ''),
                '统计日期': target_date,
                '业务主题': '现金管理类',
            },
        }
        result_path = export_unified_excel(
            df_summary=df_result,
            es_results={},
            df_basic_raw=df_result,
            output_path=export_path,
            logger=logger,
            sort_config={
                'sort_columns': [('登记编码', True), ('发行机构销售代码', True)],
                'description': '登记编码 + 销售代码升序',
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

    # ============================================================
    # 任务 21/23/38/40/41：存续规模 / 披露规模
    # v2.2.1 深度修复：委托主题权威函数 export_balance()
    #   - 原内联实现绕过知识库统一导出管线（pd.ExcelWriter 直写 Excel），导致
    #     「无导出概览 sheet / 字典未转义 / 是否字段未转中文 / 多余字段 /
    #      无固定样式（蓝底白字、金额 0.00）/ 无 header_row 元数据」6 类缺陷
    #   - export_balance() 为存续规模主题权威入口（内嵌门禁 + 统一导出管线），
    #     已内置：字典转义、布尔转义（是/否）、冗余字段清理、固定样式、
    #     导出概览 sheet+MD、header_row 元数据、规范 36 数据检查
    # ============================================================
    _balance_mod = _load_local_module('export_balance')
    _do_export_balance = _balance_mod.export_balance
    _BALANCE_DIM_PRODUCT = _balance_mod.BALANCE_DIM_PRODUCT
    _BALANCE_CALIBER_DISCLOSURE = _balance_mod.BALANCE_CALIBER_DISCLOSURE
    _BALANCE_CALIBER_ESTIMATED = _balance_mod.BALANCE_CALIBER_ESTIMATED
    _BALANCE_STATS_POINT = _balance_mod.BALANCE_STATS_POINT
    _BALANCE_TRACE_EARLIEST = _balance_mod.BALANCE_TRACE_EARLIEST
    _BALANCE_TRACE_YEAR = _balance_mod.BALANCE_TRACE_YEAR
    _BALANCE_TRACE_PERIOD = _balance_mod.BALANCE_TRACE_PERIOD

    # 1) 读取用户确认（门禁必填项）
    from confirmation_status import get_records as _get_records
    _records = _get_records()

    def _get_value(name, default=''):
        rec = _records.get(name)
        if rec and getattr(rec, 'value', None):
            return str(rec.value).strip()
        return default

    def _get_value_any(names, default=''):
        """按名称候选顺序读取确认值（兼容历史名）。

        v2.7 修复：确认项清单实际注册名为「规模口径」「统计方式」，
        而本适配器历史读取「规模统计口径」「存续规模统计方式」（列表已不存在的旧名），
        导致用户选择的规模口径（如『测算』）被静默忽略、回退公告披露。此处优先取新名，
        缺失时回退旧名（兼容脚本/历史批量预置），再回退默认值。
        """
        for _n in names:
            rec = _records.get(_n)
            if rec and getattr(rec, 'value', None):
                return str(rec.value).strip()
        return default

    # Step A: 产品维度（规范 3.1 Step A）
    _dim_value = _get_value('产品维度', '②子产品维度')
    if '母产品' in _dim_value or _dim_value.startswith('①'):
        user_dimension = _BALANCE_DIM_PRODUCT
    else:
        user_dimension = 'sub'

    # Step B: 规模口径（规范 3.1 Step B）
    _caliber_value = _get_value_any(
        ['规模口径', '规模统计口径'], '①公告披露的存续规模')
    if '公告' in _caliber_value or _caliber_value.startswith('①'):
        user_caliber = _BALANCE_CALIBER_DISCLOSURE
    else:
        user_caliber = _BALANCE_CALIBER_ESTIMATED

    # Step C: 统计方式（规范 3.1 Step C）
    _stats_value = _get_value_any(
        ['统计方式', '存续规模统计方式'], '①时点统计')
    user_stats_mode = _BALANCE_STATS_POINT if '时点' in _stats_value else 'interval'

    # Step D: 追溯范围（规范 3.1 Step D，仅时点触发）
    user_trace = _BALANCE_TRACE_EARLIEST
    if user_stats_mode == _BALANCE_STATS_POINT:
        _trace_value = _get_value('追溯范围', '①追溯到最早（2019）')
        if '指定年份' in _trace_value or _trace_value.startswith('②'):
            user_trace = _BALANCE_TRACE_YEAR
        elif '指定期限' in _trace_value or _trace_value.startswith('③'):
            user_trace = _BALANCE_TRACE_PERIOD
        else:
            user_trace = _BALANCE_TRACE_EARLIEST

    # 存续产品模式 → survival_type（SURVIVAL_MODES 六种）
    _surv_value = _get_value('存续产品模式', '①统计日期存续')
    if '最新日期存续' in _surv_value or _surv_value.startswith('②'):
        user_survival = 'point_today'
    elif '统计区间存续' in _surv_value or _surv_value.startswith('③'):
        user_survival = 'range'
    elif '不限定日期但需要成立' in _surv_value or _surv_value.startswith('④'):
        user_survival = 'no_date_founded'
    elif '不限定日期但需要已经成立' in _surv_value or _surv_value.startswith('⑤'):
        user_survival = 'no_date_established'
    elif '日期和状态不限制' in _surv_value or _surv_value.startswith('⑥'):
        user_survival = 'no_filter'
    else:
        user_survival = 'point'

    # 统计日期（确认值优先，其次任务内容解析）
    date_info = parse_date_info(content)
    target_date = (
        _get_value('统计日期', '')
        or date_info.get('date')
        or datetime.date.today().strftime('%Y-%m-%d')
    )

    if logger:
        logger.info(
            f'[规模数据] 规范 3.1 4 步确认: 维度={user_dimension}, '
            f'口径={user_caliber}, 统计方式={user_stats_mode}, 追溯={user_trace}, '
            f'存续模式={user_survival}, 统计日期={target_date}'
        )

    # 2) 解析机构范围 → org_ids
    org_name, org_type = parse_org_scope(content)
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
        if not org_ids:
            raise ValueError(f'未找到匹配机构: org_name={org_name}, org_type={org_type}')
    finally:
        try:
            db.condb.close()
        except Exception:
            pass
    sub_id_whitelist = _specified.sub_ids if _specified is not None else None

    # 2.1) 业务字段值筛选（field_filters）范围下沉（规范 40.2 / §I）
    #      v2.7 修复：原实现未透传 field_filters，导致"投资性质/投资性质二级/风险等级"
    #      等业务字段筛选在存续规模导出中整体失效（如"固收增强类"筛选不生效）。
    field_filters = None
    try:
        _pf = parse_field_filters(content)
        _filters, _ambiguous = _pf if isinstance(_pf, tuple) else (_pf, [])
        field_filters = _filters or None
        if _ambiguous and logger:
            logger.warn(f'  [field_filters] 存在未解析的歧义词筛选，已跳过: {_ambiguous}')
        if field_filters and logger:
            logger.info(f'  [field_filters] 解析到筛选条件: {field_filters}')
    except Exception as _e:
        if logger:
            logger.warn(f'  [field_filters] 解析失败，跳过业务字段筛选: {_e}')

    # 3) 输出路径（规范 37：产物与任务专属代码同目录）
    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    timestamp = make_timestamp()
    export_name = _resolve_export_name(task)
    export_filename = build_export_filename(task, timestamp)
    export_path = os.path.join(output_dir, export_filename)
    os.makedirs(output_dir, exist_ok=True)

    # 4) 委托权威函数（内嵌门禁 + 统一导出管线 + 概览 sheet/MD + 规范 36 检查）
    #    v2.3：透传 task 上下文，使导出概览能回填任务基础字段（任务主题/内容等）
    _result = _do_export_balance(
        dimension=user_dimension,
        caliber=user_caliber,
        stats_mode=user_stats_mode,
        trace_range=user_trace,
        target_date=target_date,
        start_date=date_info.get('start_date'),
        end_date=date_info.get('end_date'),
        survival_type=user_survival,
        org_ids=org_ids,
        output_path=export_path,
        logger=logger,
        task=task,
        sub_id_whitelist=sub_id_whitelist,
        field_filters=field_filters,
    )

    # 5) 返回统一结果
    export_file = export_path if os.path.exists(export_path) else None
    row_count, sheet_count = scan_excel_stats(export_file) if export_file else (0, 0)
    return TaskResult(
        export_file=export_file,
        check_file=_result.get('check_report_path') if _result else None,
        product_count=(_result.get('row_count', row_count) if _result else row_count),
        row_count=row_count,
        sheet_count=sheet_count,
    )
