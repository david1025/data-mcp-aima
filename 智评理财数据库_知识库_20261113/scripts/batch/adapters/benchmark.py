# -*- coding: utf-8 -*-
"""
benchmark - _exec_benchmark 业务适配器（业绩比较基准 v1.0）

业务适配器独立存放于 scripts/batch/adapters/（规范：任务代码分离策略，v2.4 架构迁移）。
本模块仅包含「业绩比较基准」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁/概览/检查等）统一引用
task_router 与权威主题模块 export_benchmark.py（含 _check_gate 内嵌门禁）。

实现路线：委托权威主题模块 export_benchmark_summary()（基准汇总表核心入口）。
export_benchmark_summary 已内置：
  - 强制字段校验（benchmark_form / official_benchmark_form + 汇总表必备字段）
  - 字典中文转义（translate_benchmark_forms + 本地监管码值映射兜底）
  - 固定导出样式（表头 #4472C4 蓝底白字 + 日期/整数格式）
  - 导出概览（Excel 内嵌 sheet + 独立 MD 文件） + 法律声明页
  - 规范 36 自动数据检查（检查报告 MD + 检查附表 xlsx）
仅做"解析参数 → 委托 → 回填 TaskResult"，不写业务 SQL，符合 v2.4 任务代码分离规范。
"""

import datetime
import os
from typing import Dict

from task_router import (
    TaskResult,
    parse_org_scope,
    parse_date_info,
    resolve_org_ids,
    resolve_output_dir,
    make_timestamp,
    build_export_filename,
    build_check_filename,
    scan_excel_stats,
    find_check_file,
    _resolve_export_name,
    _load_local_module,
)


def _get_conf_value(name: str, default: str = '') -> str:
    """从确认项注册表读取已确认值（未确认用默认）。"""
    try:
        from confirmation_status import get_records
        rec = get_records().get(name)
        if rec and getattr(rec, 'value', None):
            return str(rec.value).strip()
    except Exception:
        pass
    return default


def _build_basic_info_enricher(sub_ids, stat_date, logger=None):
    """构建“融合基础信息 21 中文字段”的落盘前钩子（字段范围=基础信息+特定信息）。

    以 sub_id 白名单经 query_engine.mysql_query_basic_info（范围下沉）取基础信息 21 字段，
    再与业绩比较基准交付列按 子产品ID 合并；重复列（子产品ID/产品实际成立日期）以基础信息为准。
    合并后列顺序：基础信息 21 中文字段 + 基准专有字段。
    """
    import query_engine as _qe
    from basic_info_fields import DEFAULT_BASIC_FIELDS_ORDER

    def _enrich(deliver_df):
        if deliver_df is None or deliver_df.empty:
            return deliver_df
        import mydb_module as _mm
        _db2 = _mm.CMyDb(dbname='lh_dc_wealth_investment')
        _db2.connect_db()
        try:
            _rows = _db2.read_data('SELECT id FROM lh_dc_wealth_org WHERE valid = 1')
            _org_ids = [int(r['id']) for r in _rows] if _rows else []
            _basic = _qe.mysql_query_basic_info(
                _db2, target_org_ids=_org_ids, target_date=stat_date or '',
                fields_cn=list(DEFAULT_BASIC_FIELDS_ORDER),
                logger=logger, survival_type='no_filter', product_dimension='sub',
                target_sub_ids=list(sub_ids), enable_dedupe=False,
            )
        finally:
            try:
                _db2.condb.close()
            except Exception:
                pass
        if _basic is None or _basic.empty:
            return deliver_df
        _dup = [c for c in ('产品实际成立日期',) if c in deliver_df.columns]
        _bm = deliver_df.drop(columns=_dup)
        _merged = _basic.merge(_bm, on='子产品ID', how='right')
        _base_cols = [c for c in _basic.columns if c in _merged.columns]
        _bm_cols = [c for c in _bm.columns if c in _merged.columns and c not in _base_cols]
        if logger:
            logger.info(f'[业绩比较基准] 合并基础信息 21 字段：输出 {len(_base_cols) + len(_bm_cols)} 列，{len(_merged)} 行')
        return _merged[_base_cols + _bm_cols].reset_index(drop=True)

    return _enrich


def _exec_benchmark(task: Dict, logger=None) -> TaskResult:
    """业绩比较基准导出适配器（汇总表常规导出入口）

    委托 export_benchmark_summary() 完成：
      - 按统计时间类型（时点/区间）严格筛选基准生效区间；
      - 兼容"机构范围"过滤（org_ids 下沉到 extra_where）；
      - 完整基准字段 + 字典转义 + 固定样式 + 导出概览 + 规范 36 检查。
    """
    content = task.get('任务内容', '')
    export_benchmark = _load_local_module('export_benchmark')
    export_benchmark_summary = export_benchmark.export_benchmark_summary
    import benchmark_utils as bu

    # 1) 统计时间类型（时点/区间），读确认项回退时点
    _stat_type_value = _get_conf_value('统计时间类型', '时点')
    _stv = _stat_type_value
    if ('全历史' in _stv) or ('全部' in _stv) or ('不筛选' in _stv):
        stat_type = None
    elif '区间' in _stv:
        stat_type = bu.STATS_TYPE_INTERVAL
    else:
        stat_type = bu.STATS_TYPE_POINT

    # 2) 日期解析
    date_info = parse_date_info(content)
    stat_date = date_info.get('date')
    period_start = task.get('统计周期开始') or date_info.get('start')
    period_end = task.get('统计周期结束') or date_info.get('end')
    if stat_type == bu.STATS_TYPE_POINT and not stat_date:
        stat_date = datetime.date.today().strftime('%Y-%m-%d')

    # 3) 机构范围 -> org_ids（下沉到 extra_where，避免全量后过滤）
    org_name, org_type = parse_org_scope(content)
    import mydb_module as mm
    _db = mm.CMyDb(dbname='lh_dc_wealth_investment')
    _db.connect_db()
    try:
        org_ids = resolve_org_ids(org_name, org_type, db=_db)
    finally:
        try:
            _db.condb.close()
        except Exception:
            pass

    extra_where = None
    if org_ids:
        # 用 b.sub_id 前缀避免查询引擎 LEFT JOIN 子产品表 s 后 sub_id 歧义
        id_list = ','.join(str(int(i)) for i in org_ids if i)
        extra_where = (
            f"b.sub_id IN (SELECT s2.sub_id FROM lh_dc_wealth_sub_product s2 "
            f"WHERE s2.valid=1 AND (s2.is_test_sub_product IS NULL OR s2.is_test_sub_product = 0) "
            f"AND s2.org_id IN ({id_list}))"
        )

    # 3.1) sub_id 白名单范围下沉（可选）：把指定子产品集合下沉到 SQL，
    #      避免全量加载后 Python 层过滤（范围下沉规范 §I）。
    _sub_whitelist = [str(s).strip() for s in (task.get('sub_id白名单') or []) if str(s).strip()]
    if _sub_whitelist:
        _chunk = 3000
        _parts = []
        for _i in range(0, len(_sub_whitelist), _chunk):
            _ids = ','.join("'" + s + "'" for s in _sub_whitelist[_i:_i + _chunk])
            _parts.append(f'b.sub_id IN ({_ids})')
        _sub_cond = '(' + ' OR '.join(_parts) + ')'
        extra_where = f'{extra_where} AND {_sub_cond}' if extra_where else _sub_cond
        if logger:
            logger.info(f'[业绩比较基准] 应用 sub_id 白名单：{len(_sub_whitelist)} 个子产品，{len(_parts)} 块')

    # 3.2) 可选：字段范围=基础信息+特定信息 时，挂接基础信息 21 中文字段合并钩子
    pre_write_enrich = None
    if task.get('enrich_basic_info'):
        pre_write_enrich = _build_basic_info_enricher(_sub_whitelist, stat_date, logger)

    # 4) 输出路径（规范 37/38）
    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    timestamp = make_timestamp()
    export_name = _resolve_export_name(task)
    export_path = os.path.join(output_dir, build_export_filename(task, timestamp))
    os.makedirs(output_dir, exist_ok=True)

    if logger:
        logger.info(f'[业绩比较基准] 开始导出: {export_name}, stat_type={stat_type}, '
                    f'org_ids={org_ids}, extra_where={bool(extra_where)}')

    # 5) 委托权威主题模块（内嵌门禁 + 固定样式 + 概览 + 规范 36 检查）
    df = export_benchmark_summary(
        stat_type=stat_type,
        stat_date=stat_date,
        period_start=period_start,
        period_end=period_end,
        extra_where=extra_where,
        output_path=export_path,
        use_log=logger,
        pre_write_enrich=pre_write_enrich,
    )

    # 6) 回填 TaskResult
    row_count, sheet_count = scan_excel_stats(export_path) if os.path.exists(export_path) else (0, 0)
    check_filename = build_check_filename(task, timestamp)
    check_file = find_check_file(output_dir, check_filename)

    return TaskResult(
        export_file=export_path if os.path.exists(export_path) else None,
        check_file=check_file,
        product_count=int(len(df)) if df is not None else 0,
        row_count=row_count,
        sheet_count=sheet_count,
    )
