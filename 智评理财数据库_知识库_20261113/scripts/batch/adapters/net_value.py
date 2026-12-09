# -*- coding: utf-8 -*-
"""
net_value - _exec_net_value 业务适配器（v2.4 架构迁移）

业务适配器独立存放于 scripts/batch/adapters/（规范：任务代码分离策略）。
本模块仅包含「净值数据」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

迁移说明：本文件由 task_router.py 抽取生成（2026-08-03，v2.4 架构重构），
函数体与迁移前完全一致，仅改变了物理存放位置。
"""

import datetime
import os
from typing import Dict
from task_router import (
    TaskResult, parse_org_scope, parse_date_info, resolve_org_ids, resolve_output_dir, make_timestamp, scan_excel_stats, _find_latest_file, _load_local_module, _resolve_export_name,
)


def _exec_net_value(task: Dict, logger=None) -> TaskResult:
    """净值数据适配器（任务 18-20）"""
    export_net_value_snapshot = _load_local_module('export_net_value').export_net_value_snapshot
    import mydb_module as mm

    content = task.get('任务内容', '')
    org_name, org_type = parse_org_scope(content)
    date_info = parse_date_info(content)
    target_date = date_info.get('date') or datetime.datetime.now().strftime('%Y-%m-%d')

    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    timestamp = make_timestamp()
    # 2026-09-19 修复：遵循用户确认的"导出文件和检查文件名称/导出项目名称"，不再按任务主题截断
    #   （原实现按主题固定长度截断会截断中文括号，且使净值导出走交互式项目名确认，
    #    覆盖用户确认并多套一层文件夹）
    export_name = _resolve_export_name(task)

    if logger:
        logger.info(f'[净值数据] 机构: {org_name or org_type}, 日期: {target_date}')

    # 区间场景（任务20）：城商理财公司 2026年4-6月 每日净值
    if date_info.get('type') == 'range':
        # 期间净值需要调用历史查询接口，这里用 statistics_date 作为区间结束
        target_date = date_info.get('end')

    # v2.1.17 修复：净值模块只接受 org_id，不接受 org_name
    #   原代码传 org_name=...，导致 TypeError
    #   修复：用 resolve_org_ids 把 org_type 解析为 org_id 列表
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
    finally:
        try:
            db.condb.close()
        except Exception:
            pass
    sub_id_whitelist = _specified.sub_ids if _specified is not None else None

    # v2.1.18 修复：区间场景（任务 37）传 date_start/date_end/history_mode
    is_range = date_info.get('type') == 'range'
    date_start = date_info.get('start') if is_range else None
    date_end = date_info.get('end') if is_range else None

    # v2.1.18 修复：读取用户确认的"唯一性检查字段组合"
    #   修复 R012 误报：用户确认 3 字段时（登记编码+销售代码+净值日期），
    #   之前 export_net_value.py 未透传到 overview_extra_info，
    #   导致 R012 读取不到，回退到默认 2 字段，误报"重复记录"
    #   修复：解析用户确认项，转换为 R012 期望的字段列表
    from confirmation_status import get_records
    _records = get_records()
    _confirmed = _records.get('唯一性检查字段组合')
    _confirmed_value = _confirmed.value if _confirmed and hasattr(_confirmed, 'value') else None

    # 字段名映射：用户确认文本 -> DataFrame 列名
    #   支持短/长版别名（如"销售代码"或"发行机构销售代码"都映射到"发行机构销售代码"）
    _UNIQ_FIELD_MAP = {
        '\u767b\u8bb0\u7f16\u7801': '\u767b\u8bb0\u7f16\u7801',
        '\u53d1\u884c\u673a\u6784\u9500\u552e\u4ee3\u7801': '\u53d1\u884c\u673a\u6784\u9500\u552e\u4ee3\u7801',
        '\u9500\u552e\u4ee3\u7801': '\u53d1\u884c\u673a\u6784\u9500\u552e\u4ee3\u7801',  # 短版别名
        '\u4ea7\u54c1ID': '\u4ea7\u54c1ID',
        '\u5b50\u4ea7\u54c1ID': '\u5b50\u4ea7\u54c1ID',
        '\u51c0\u503c\u65e5\u671f': '\u51c0\u503c\u65e5\u671f',
        '\u5b50\u4ea7\u54c1\u4e3b\u6807\u8bc6': '\u5b50\u4ea7\u54c1\u4e3b\u6807\u8bc6',
    }
    _user_uniqueness_fields = []
    if _confirmed_value:
        for k in _UNIQ_FIELD_MAP:
            if k in _confirmed_value:
                _user_uniqueness_fields.append(_UNIQ_FIELD_MAP[k])
    if logger and _user_uniqueness_fields:
        logger.info(f'[净值数据] 用户确认唯一性字段: {_user_uniqueness_fields}')

    # 2026-09-19 新增：份额级口径（main_flag=1 全部子产品）——由确认项"子产品粒度"驱动
    #   默认（未登记/②母产品代表）保持旧行为：每母产品取 1 条主子产品
    _gran = _records.get('子产品粒度')
    _gran_val = str(_gran.value) if _gran and getattr(_gran, 'value', None) else ''
    main_flag_only = ('份额级' in _gran_val) or _gran_val.startswith('①')
    if logger:
        logger.info(f'[净值数据] 子产品粒度: {_gran_val or "（默认：母产品代表）"} -> main_flag_only={main_flag_only}')

    result_path = export_net_value_snapshot(
        org_type=None,  # v2.1.18 修复：不传 org_type（避免 fallback = 5 合资）
        org_id=None,  # v2.1.18 修复：不传单 org_id（避免只取第一个）
        org_ids=org_ids,  # v2.1.18 修复：传全部机构 ID 列表（如城商理财公司=8个）
        statistics_date=target_date,
        date_start=date_start,
        date_end=date_end,
        history_mode=is_range,  # v2.1.18 修复：区间模式
        uniqueness_fields=_user_uniqueness_fields if _user_uniqueness_fields else None,  # v2.1.18 修复
        export_name=export_name,
        output_dir=output_dir,
        logger=logger,
        # v2.1.31：字段范围默认为"基础信息+净值"（完整数据）
        #   用户可通过确认项覆盖；批量测试默认使用完整数据
        field_scope='基础信息+净值',
        # 2026-09-19 修复：批量适配器不把 export_name 作为一级子文件夹，
        #   避免交互式"项目名称确认"覆盖用户确认、并少套一层文件夹
        use_project_name=False,
        # 2026-09-19 新增：份额级口径（main_flag=1 全部子产品），与指标计算主题对齐
        main_flag_only=main_flag_only,
        # v1.5.0 新增：指定产品 sub_id 白名单（范围下沉）
        sub_id_whitelist=sub_id_whitelist,
    )

    if not result_path:
        return TaskResult()

    # 可能输出到 path_manager 管理的目录，需定位
    export_file = result_path if os.path.exists(result_path) else _find_latest_file(output_dir, '.xlsx')
    row_count, sheet_count = scan_excel_stats(export_file)
    check_file = _find_latest_file(os.path.dirname(export_file) if export_file else output_dir, '.md')

    return TaskResult(
        export_file=export_file,
        check_file=check_file,
        product_count=row_count,
        row_count=row_count,
        sheet_count=sheet_count,
    )
