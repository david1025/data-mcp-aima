# -*- coding: utf-8 -*-
"""
shelf_data - _exec_shelf_data 业务适配器（v2.4 架构迁移）

业务适配器独立存放于 scripts/batch/adapters/（规范：任务代码分离策略）。
本模块仅包含「货架数据」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

迁移说明：本文件由 task_router.py 抽取生成（2026-08-03，v2.4 架构重构），
函数体与迁移前完全一致，仅改变了物理存放位置。
"""

import datetime
from typing import Dict
from task_router import (
    TaskResult, parse_date_info, resolve_output_dir, make_timestamp, scan_excel_stats, _find_latest_file, _locate_and_move, _load_local_module,
)
from product_org_scope_utils import extract_bank_names, resolve_primary_org_ids, resolve_org_scope_text


def _exec_shelf_data(task: Dict, logger=None) -> TaskResult:
    """货架数据适配器（任务 15-17）

    货架数据有三个不同的导出脚本，根据任务内容关键词分流：
      - 任务16：指定货架分类 -> export_shelf_data
      - 任务17：招商银行一级货架 -> export_shelf_order_cmb.main
    （v3.0 迁移：top10 专项统计已从标准功能中移除）
    """
    content = task.get('任务内容', '')

    # v1.5.0：指定产品范围（可选）——任务级 sub_id 白名单（直接给定或清单文件匹配）
    sub_id_whitelist = None
    from specified_product_utils import (
        SUB_ID_WHITELIST_KEY, extract_list_path, resolve_sub_id_whitelist,
    )
    if task.get(SUB_ID_WHITELIST_KEY):
        sub_id_whitelist = resolve_sub_id_whitelist(task)
    elif extract_list_path(content):
        import mydb_module as _mm
        _scope_db = _mm.CMyDb(dbname='lh_dc_wealth_investment')
        _scope_db.connect_db()
        try:
            sub_id_whitelist = resolve_sub_id_whitelist(task, _scope_db, dimension='sub')
        finally:
            try:
                _scope_db.condb.close()
            except Exception:
                pass
    if logger and sub_id_whitelist:
        logger.info(f'[货架数据] 指定产品白名单: {len(sub_id_whitelist)} 个子产品')

    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    timestamp = make_timestamp()

    if '招商银行' in content and ('一级货架' in content or '二级货架' in content):
        # 任务17/33：招商银行货架顺序
        # v2.1.28 修复：模块路径为 2、业务数据导出/货架数据/export_shelf_order_cmb.py
        # v2.1.29 修复：main 接受 non_interactive=False，不是 interactive=False
        # v2.1.29 修复：从任务内容解析 target_date（模块内 DEFAULT_TARGET_DATE=None）
        mod = _load_local_module('export_shelf_order_cmb')
        if logger:
            logger.info('[货架数据] 分流到 export_shelf_order_cmb')

        # 解析任务内容中的日期（如"2026年7月26日"）
        _date_info = parse_date_info(content)
        _target_date = _date_info.get('date') or datetime.now().strftime('%Y-%m-%d')
        # 覆写模块内 DEFAULT_TARGET_DATE（None 会导致 strptime 失败）
        mod.DEFAULT_TARGET_DATE = _target_date
        if logger:
            logger.info(f'  解析目标日期: {_target_date}（源=任务内容）')

        result_path = mod.main(
            non_interactive=True,
            sub_id_whitelist=sub_id_whitelist,
            bank_name='招商银行',
        )
        export_file = _locate_and_move(result_path, output_dir)

    else:
        # 任务16/32：指定货架分类（银行机构必须由任务内容/确认项明确）
        # v2.1.28 修复：模块路径为 2、业务数据导出/货架数据/export_shelf_data.py
        mod = _load_local_module('export_shelf_data')
        if logger:
            logger.info('[货架数据] 分流到 export_shelf_data')

        # v2.2：机构范围不得由代码默认——先从任务内容提取银行，再从确认项兜底
        _bank_names = extract_bank_names(content)
        if len(_bank_names) > 1:
            raise ValueError(
                f'货架数据一次只能指定一家银行，检测到多家: {_bank_names}，请拆分任务'
            )

        _scope_db = None
        try:
            if not _bank_names:
                try:
                    from confirmation_status import get_records
                    _rec = get_records().get('机构范围')
                    _scope_text = str(_rec.value).strip() if (_rec and _rec.value) else ''
                except Exception:
                    _scope_text = ''
                if not _scope_text:
                    raise ValueError(
                        '货架数据机构范围未指定：请在任务内容中写明目标银行，'
                        '或在确认项「机构范围」中给出（代码不提供默认机构）'
                    )
                import mydb_module as _mm
                _scope_db = _mm.CMyDb(dbname='lh_dc_wealth_investment')
                _scope_db.connect_db()
                _scope_ids, _, _scope_label = resolve_org_scope_text(_scope_db, _scope_text)
                if len(_scope_ids) != 1:
                    raise ValueError(
                        f'货架数据一次只能指定一家银行，确认项解析到 {len(_scope_ids)} 家，请收窄范围'
                    )
                _org_id, _bank_name = _scope_ids[0], _scope_label
            else:
                _bank_name = _bank_names[0]
                import mydb_module as _mm
                _scope_db = _mm.CMyDb(dbname='lh_dc_wealth_investment')
                _scope_db.connect_db()
                _org_ids = resolve_primary_org_ids(_scope_db, _bank_name)
                if len(_org_ids) != 1:
                    raise ValueError(
                        f'货架数据目标银行未唯一匹配: {_bank_name!r} -> {_org_ids}'
                    )
                _org_id = _org_ids[0]
        finally:
            if _scope_db is not None:
                try:
                    _scope_db.condb.close()
                except Exception:
                    pass

        if logger:
            logger.info(f'[货架数据] 机构范围: {_bank_name}（org_id={_org_id}）')

        # 该模块需要解析销售渠道和货架位置
        # v2.1.28 修复：main 接受 interactive 参数，不是 non_interactive
        if hasattr(mod, 'main'):
            result_path = mod.main(
                export_name=f'货架数据_{timestamp}',
                interactive=False,
                sub_id_whitelist=sub_id_whitelist,
                org_id=_org_id,
                bank_name=_bank_name,
            )
            export_file = _locate_and_move(result_path, output_dir)
        else:
            raise RuntimeError('export_shelf_data 模块无 main 入口，需手工适配')

    row_count, sheet_count = scan_excel_stats(export_file)
    check_file = _find_latest_file(output_dir, '.md')

    return TaskResult(
        export_file=export_file,
        check_file=check_file,
        product_count=row_count,
        row_count=row_count,
        sheet_count=sheet_count,
    )
