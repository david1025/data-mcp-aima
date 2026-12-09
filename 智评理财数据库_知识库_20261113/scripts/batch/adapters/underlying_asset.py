# -*- coding: utf-8 -*-
"""
underlying_asset - _exec_underlying_asset 业务适配器（v2.4 架构迁移）

业务适配器独立存放于 scripts/batch/adapters/（规范：任务代码分离策略）。
本模块仅包含「底层资产」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

迁移说明：本文件由 task_router.py 抽取生成（2026-08-03，v2.4 架构重构），
函数体与迁移前完全一致，仅改变了物理存放位置。

v3.3 变更（2026-09-17，底层资产产品维度下沉 + 导出范围路由修复）：
  1. 新增读取强制确认项「产品维度」：支持子产品维度（默认）/ 母产品维度。
     母产品维度按《数据提取规范》规范 47 取代表性子产品（主份额优先 → 其次初始份额
     → sub_id 最小），唯一键与排序取自 A0 运行时注册表
     THEME_DEFAULT_UNIQUENESS_FIELDS / THEME_DEFAULT_SORT_CONFIG 的
     底层资产·product 分支（登记编码 + 底层资产统计日期 + 底层资产序号）。
     此前适配器硬编码 product_dimension='sub'，用户确认的「产品维度」在该主题不生效。
  2. 修复导出范围路由：'top10'（底层资产详情）改用详情表（+ "投资方式"列合并），
     此前恒取分布表（prop），导致详情导出直接抛「底层资产分布表为空」而无法出数。
  3. 修复 datetime 导入缺陷：文件为 `import datetime` 却调用 `datetime.now()`，
     只要有产出即抛 `AttributeError: module 'datetime' has no attribute 'now'`，
     使本主题的 dispatch 路径实际不可用；改为 `from datetime import datetime`。
"""

from datetime import datetime
import os
from typing import Dict
from task_router import (
    TaskResult, parse_org_scope, parse_date_info, resolve_org_ids, resolve_output_dir, make_timestamp, build_check_filename, scan_excel_stats, find_check_file, _resolve_export_name, _find_latest_file, safe_parse_field_filters, _load_local_module,
)
from export_sheet_constants import find_main_data_sheet


def _exec_underlying_asset(task: Dict, logger=None) -> TaskResult:
    """底层资产适配器（任务 8-9）"""
    import mydb_module as mm
    _asset_mod = _load_local_module('export_underlying_asset_v2')
    export_underlying_asset = _asset_mod.export_underlying_asset
    dedupe_asset_rows_by_dimension = _asset_mod.dedupe_asset_rows_by_dimension
    _merge_with_invest_type = _asset_mod._merge_with_invest_type

    content = task.get('任务内容', '')
    org_name, org_type = parse_org_scope(content)
    date_info = parse_date_info(content)
    target_date = date_info.get('date') or datetime.now().strftime('%Y-%m-%d')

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

    # 判断导出类型：前十大资产 vs 分布
    # v2.1.18 业务变更：用户决定"前十大资产"是一个概念，实际导出全部底层资产详情
    #   （serial_number 不限定 ≤10，因为部分产品（如汇华理财的货币基金产品）实际
    #    有 11+ 个底层资产记录，全市场分析需要保留完整详情）
    #   兼容旧逻辑：仍以"前十大"作为表名标签，但 SQL 不再 LIMIT 10
    export_type = 'both'
    if '前十大资产' in content:
        export_type = 'top10'  # 表名标签，但 SQL 不限制 serial_number ≤ 10
    elif '分布' in content:
        export_type = 'prop'

    # v2.1.20 新增：从确认项读取投资方式和展示方式
    from confirmation_status import get_records as _get_confirm_records
    _records = _get_confirm_records()

    # v3.3 新增：从确认项读取产品维度
    #   「产品维度」是通用必填确认项；此前适配器忽略该确认、恒按子产品维度出数，
    #   导致用户选「母产品维度」时口径不生效（确认与实现脱节）。
    product_dimension = 'sub'
    _dim_record = _records.get('产品维度')
    if _dim_record and _dim_record.value:
        _dv = str(_dim_record.value).strip().lower()
        if '母产品' in _dv or 'product' in _dv:
            product_dimension = 'product'

    _invest_type_record = _records.get('投资方式选择')
    invest_type = 'both'  # 默认：两者都要
    if _invest_type_record and _invest_type_record.value:
        _iv = _invest_type_record.value.strip()
        if '直接' in _iv and '间接' not in _iv and '两者' not in _iv:
            invest_type = 'direct'
        elif '间接' in _iv and '直接' not in _iv and '两者' not in _iv:
            invest_type = 'penetrating'
        else:
            invest_type = 'both'

    # 二次确认：当投资方式=both 时读取展示方式
    merge_mode = 'merge'  # 默认：合并展示
    if invest_type == 'both':
        _merge_record = _records.get('投资方式展示方式')
        if _merge_record and _merge_record.value:
            _mv = _merge_record.value.strip()
            if 'B' in _mv or '分表' in _mv:
                merge_mode = 'separate'
            else:
                merge_mode = 'merge'

    if logger:
        logger.info(
            f'[底层资产] 机构: {org_name or org_type}, 日期: {target_date}, '
            f'类型: {export_type}, 投资方式: {invest_type}, 展示: {merge_mode}, '
            f'产品维度: {product_dimension}'
            f' (v2.1.18 业务变更：导出全部底层资产详情，不限制 top10)'
        )

    # v2.1.25 新增：解析业务字段筛选（投资性质等）
    field_filters, _ambiguous = safe_parse_field_filters(content)
    if field_filters and logger:
        logger.info(f'  [field_filters] 底层资产筛选条件: {field_filters}')

    # v2.6 修复：底层资产默认时间点存续（产品池：实际成立日 ≤ 统计日期，且未到期、实际募集情况说明 ≠ 5）
    #   此前 overview_config 硬编码 survival_type='no_filter'，与实际使用的 'point' 不一致。
    #   'point' 为正确口径——按统计日期快照筛选存续产品，仅排除募集失败（=5），
    #   '未找到成立公告'（=4）等仍保留（产品已成立但公告数据暂未获取）。
    survival_type = 'point'

    # 2026-09-14 性能优化（免 Excel 往返）：
    #   旧实现 = export_underlying_asset 先落盘"原始 Excel"→ 再读回 Excel → 统一重写；
    #   而该"原始 Excel"随后会被 export_unified_excel 以同名覆盖，属纯浪费
    #   （实测：原始写盘 ~3min + 原始序号格式回写 ~4min + 读回 ~9min）。
    #   现改为 output_dir=None（不落盘原始文件），直接取内存 dataframes 合并后统一写出。
    result = export_underlying_asset(
        org_ids=org_ids,
        target_date=target_date,
        export_type=export_type,
        invest_type=invest_type,
        non_interactive=True,
        output_dir=None,
        logger=logger,
        merge_mode=merge_mode,
        field_filters=field_filters if field_filters else None,
        survival_type=survival_type,
        product_dimension=product_dimension,
        sub_id_whitelist=sub_id_whitelist,
    )

    rows_total = result.get('rows_total', 0)
    tables = result.get('tables_processed', 0)

    # 内存合并（免写盘/读回）：按「导出范围」选取分布表 / 详情表，追加"投资方式"列
    # v3.3 修复：'top10'（底层资产详情）此前恒取分布表（prop），选中集合为空 →
    #   直接抛「底层资产分布表为空」，导致底层资产详情导出完全不可用。
    _all_dfs = result.get('dataframes') or []
    if export_type == 'top10':
        _picked, _content_label = [(tn, df) for tn, df in _all_dfs if 'details' in tn], '底层资产详情'
    elif export_type == 'prop':
        _picked, _content_label = [(tn, df) for tn, df in _all_dfs if 'prop' in tn], '底层资产分布'
    else:
        _picked = [(tn, df) for tn, df in _all_dfs if 'prop' in tn]
        _content_label = '底层资产分布'
        if not _picked:
            _picked, _content_label = _all_dfs, '底层资产'
    df_asset = _merge_with_invest_type(
        _picked, logger=logger, product_dimension=product_dimension)
    if df_asset is None or len(df_asset) == 0:
        raise ValueError(f'{_content_label}表为空：无法生成标准导出产物')

    # 统一产物路径（命名与旧口径一致：底层资产_{统计日期}_导出_{时间戳}.xlsx）
    export_file = os.path.join(
        output_dir,
        f'底层资产_{target_date}_导出_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx',
    )
    row_count, sheet_count = (0, 0)

    # v2.1.19 升级：调用 export_unified_excel 统一生成概览 sheet + 概览.md + 检查报告
    #   原 bug：仅调 run_data_check 生成检查报告，缺少"导出概览"sheet 和 概览.md
    #   新实现：参照 _exec_establishment 模式，读取导出 df 后调用 export_unified_excel
    #   同时传 check_requirement_spec 配置底层资产场景的唯一性检查
    check_file = None
    if export_file:
        try:
            from query_engine import export_unified_excel
            import pandas as pd
            # 2026-09-14：删除"备份原始文件"与"读回 Excel"两步——
            #   原始文件已不再落盘（output_dir=None）；df 由 build_merged_prop 直接给出。
            # 合并后二次兜底去重（"投资方式"存在时纳入去重键，避免直接/间接同行互相覆盖）
            # v3.3：去重口径改由 dedupe_asset_rows_by_dimension 统一处理（支持母产品维度）
            _extra_dedup_keys = ['底层资产序号', '底层资产统计日期']
            if '投资方式' in df_asset.columns and '投资方式' not in _extra_dedup_keys:
                _extra_dedup_keys.append('投资方式')
            df_asset = dedupe_asset_rows_by_dimension(
                df_asset, extra_dedup_keys=_extra_dedup_keys,
                product_dimension=product_dimension, logger=logger,
            )
            org_label = org_name or org_type or '所有发行机构'
            overview_config = {
                'export_source': 'underlying_asset',
                'product_dimension': product_dimension,
                'org_scope': org_label,
                'issuer_types': [org_type] if org_type else None,
                'issuers': [org_name] if org_name else None,
                'target_date': target_date,
                'survival_type': survival_type,
                'export_type': export_type,
                'export_scope_label': _content_label,
            }
            # v2.1.19 修复：底层资产场景唯一性配置
            #   原 bug：未传 check_requirement_spec，检查引擎用默认规则（子产品ID唯一），
            #         但底层资产每个子产品有多条资产记录，子产品ID天然不唯一 -> 误报 6513 条
            # v2.1.27 修复（2026-09-14）：合并展示（含"投资方式"列）时，
            #   直接/间接行会共享 (子产品ID, 底层资产序号) → 唯一键须追加"投资方式"，
            #   否则 R012 唯一性检查会把保留的穿透行误判为重复。
            # v3.3：唯一键与排序改为按产品维度取 A0 运行时注册表默认口径
            #   （confirmation_checklist.THEME_DEFAULT_UNIQUENESS_FIELDS /
            #    THEME_DEFAULT_SORT_CONFIG 的「底层资产」分支），
            #   母产品维度 = 登记编码+底层资产统计日期+底层资产序号；
            #   子产品维度 = 登记编码+发行机构销售代码+底层资产统计日期+底层资产序号。
            from confirmation_checklist import (
                THEME_DEFAULT_SORT_CONFIG,
                THEME_DEFAULT_UNIQUENESS_FIELDS,
            )
            _uniq_fields = list(
                (THEME_DEFAULT_UNIQUENESS_FIELDS.get('底层资产') or {}).get(product_dimension) or []
            )
            if '投资方式' in df_asset.columns and '投资方式' not in _uniq_fields:
                _uniq_fields.append('投资方式')
            _sort_columns = list(
                (THEME_DEFAULT_SORT_CONFIG.get('底层资产') or {}).get(product_dimension) or []
            )
            sort_config = {
                'sort_columns': _sort_columns,
                'description': ' + '.join(f'{c}{"升序" if a else "降序"}' for c, a in _sort_columns),
            }
            check_requirement_spec = {
                'product_scope': {
                    'product_dimension': product_dimension,
                    'dimension': product_dimension,
                    'export_source': 'underlying_asset',
                    'target_date': target_date,
                    'issuer_types': [org_type] if org_type else None,
                    'issuers': [org_name] if org_name else None,
                },
                'uniqueness_fields': _uniq_fields,
                'uniqueness_dimension': product_dimension,
                'uniqueness_composite_enabled': True,
                'uniqueness_date_type': '',
                'overview_config': overview_config,
                'overview_extra_info': {
                    'target_date': target_date,
                    'export_type': export_type,
                    'product_dimension': product_dimension,
                    'export_scope_label': _content_label,
                },
            }
            result_path = export_unified_excel(
                df_summary=df_asset,
                es_results={},
                df_basic_raw=df_asset,
                output_path=export_file,
                overview_config=overview_config,
                sort_config=sort_config,
                check_requirement_spec=check_requirement_spec,
                logger=logger,
                task_context=task,
            )
            # 2026-09-14：不再"备份/回滚原始文件"（原始文件已不落盘），仅做产物完整性校验；
            #   "底层资产序号"整数格式已由 export_unified_excel 依 INTEGER_COL_NAMES
            #   在写盘时直接设置，故删除事后"load_workbook 全表 · 逐格设格式 · save"的回写
            #   （该回写在大表下耗时数分钟，且纯属冗余）。
            if result_path and os.path.exists(result_path):
                try:
                    import openpyxl as _opx
                    _wb_verify = _opx.load_workbook(result_path, read_only=True)
                    _main_sheet = find_main_data_sheet(_wb_verify.sheetnames)
                    _ncols_verify = (_wb_verify[_main_sheet].max_column or 0) if _main_sheet else 0
                    _wb_verify.close()
                    if not _main_sheet or _ncols_verify <= 1:
                        if logger:
                            logger.warn(f'  [产物校验] 数据底稿缺失或列数异常（sheet={_main_sheet}, cols={_ncols_verify}）')
                    elif logger:
                        logger.info(f'  [产物校验] 数据底稿正常：{_main_sheet}，{_ncols_verify} 列')
                except Exception as _ve:
                    if logger:
                        logger.warn(f'  [产物校验] 文件校验失败: {_ve}')
                row_count, sheet_count = scan_excel_stats(result_path)
            check_filename = build_check_filename(task, make_timestamp())
            check_file = find_check_file(output_dir, check_filename)
            if logger:
                logger.info(f'  [v2.1.19 升级] 自动生成概览+检查报告: {check_file}')
        except Exception as e:
            if logger:
                logger.warn(f'  [v2.1.19] 概览/检查报告生成失败: {e}（fallback 到 run_data_check）')
            # fallback：原 run_data_check 逻辑
            try:
                from data_check_analyzer import run_data_check
                export_name = _resolve_export_name(task)
                check_report = run_data_check(
                    data_file_path=export_file,
                    mode='auto',
                    output_dir=os.path.dirname(export_file),
                    report_filename_base=f'{export_name}_检查',
                    appendix_filename_base=f'{export_name}_检查附表',
                    timestamp=make_timestamp(),
                )
                check_file = check_report.report_path if check_report else None
            except Exception as e2:
                if logger:
                    logger.warn(f'  [底层资产] 检查报告生成也失败: {e2}')

    return TaskResult(
        export_file=export_file,
        check_file=check_file,
        product_count=rows_total,
        row_count=row_count,
        sheet_count=sheet_count,
    )
