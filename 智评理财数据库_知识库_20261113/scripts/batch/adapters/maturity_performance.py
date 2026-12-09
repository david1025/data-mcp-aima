# -*- coding: utf-8 -*-
"""
maturity_performance - _exec_maturity_performance 业务适配器（v2.4 架构迁移）

业务适配器独立存放于 scripts/batch/adapters/（规范：任务代码分离策略）。
本模块仅包含「到期表现」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

迁移说明：本文件由 task_router.py 抽取生成（2026-08-03，v2.4 架构重构），
函数体与迁移前完全一致，仅改变了物理存放位置。
"""

import os
import re
from typing import Dict, List, Optional, Tuple
from task_router import (
    TaskResult, parse_org_scope, parse_date_info, resolve_org_ids, resolve_output_dir, make_timestamp, build_export_filename, scan_excel_stats, find_check_file, _resolve_export_name, parse_field_filters, _load_local_module,
    ORG_TYPE_KEYWORDS, BANK_CLASSIFICATION_DICT, BANK_CLASSIFICATION_LABEL_TO_VALUE,
)
from export_sheet_constants import MAIN_DATA_SHEET_NAME

# v2.7（2026-11-11）：机构范围一律由「机构范围」确认项 / 用户提示词 / 任务显式 org_id 决定，
#   代码不再默认限定理财子公司（原 SQL 硬编码 bank_classification IN (1,2,3,4,5)）。
WEALTH_COMPANY_BANK_CLASSIFICATIONS = [1, 2, 3, 4, 5]

_SCOPE_ALL_KEYWORDS = ('全市场', '全部发行人', '所有发行人', '全部机构', '所有机构', '不限机构')
_SCOPE_OPTION_PREFIXES = ('①', '②', '③', '④', '⑤', '⑥')
_SCOPE_LABEL_PREFIXES = (
    '指定机构名称', '指定机构', '机构名称', '按机构分类筛选',
    '指定org_id列表', '指定org_id', '机构范围', '按机构类型筛选',
)


def _normalize_scope_text(value: str) -> str:
    """把确认项取值归一化为可判定的机构范围文本（去序号/前缀/括号说明）。"""
    text = str(value or '').strip()
    for p in _SCOPE_OPTION_PREFIXES:
        if text.startswith(p):
            text = text[len(p):].strip()
    for p in _SCOPE_LABEL_PREFIXES:
        if text.startswith(p):
            text = text[len(p):].strip(' ：:，,')
    text = re.sub(r'[（(].*?[)）]', '', text).strip()
    for p in ('全部', '所有', '仅', '限定为', '限定'):
        text = text.replace(p, '')
    return text.strip(' ：:，,')


def _codes_from_org_type(org_type: str) -> List[int]:
    """机构类型词 -> bank_classification 编码列表（理财公司=1-5）。"""
    labels = ORG_TYPE_KEYWORDS.get(org_type)
    if labels is None:
        return list(WEALTH_COMPANY_BANK_CLASSIFICATIONS)
    codes = [BANK_CLASSIFICATION_LABEL_TO_VALUE[l] for l in labels
             if l in BANK_CLASSIFICATION_LABEL_TO_VALUE]
    return codes


def resolve_maturity_org_scope(task: Dict, confirmed_scope: str,
                               prompt_org_name: Optional[str],
                               prompt_org_type: Optional[str],
                               db) -> Tuple[Optional[List[int]], Optional[List[int]], str]:
    """解析到期表现的机构范围。

    优先级：任务显式「机构范围org_ids」> 确认项「机构范围」> 用户提示词。
    三者均未给出时直接抛错（强制确认，无默认）。

    Returns:
        (org_ids, bank_classifications, scope_label)
        - 全市场：org_ids=None, bank_classifications=None
        - 按机构类型：org_ids=None, bank_classifications=[编码...]
        - 指定机构：org_ids=[...], bank_classifications=None
    """
    explicit_org_ids = task.get('机构范围org_ids')
    if explicit_org_ids:
        ids = [int(x) for x in explicit_org_ids]
        return ids, None, f'指定机构（org_id 列表，{len(ids)} 家）'

    scope_text = str(confirmed_scope or '').strip()

    if scope_text:
        # 1) 全市场 / 全部发行人
        if scope_text in ('全部', '不限') or any(k in scope_text for k in _SCOPE_ALL_KEYWORDS):
            return None, None, '全部发行人（含非理财公司）'

        normalized = _normalize_scope_text(scope_text)
        if not normalized:
            raise ValueError(f'机构范围确认项取值无法识别: {scope_text!r}')

        # 2) 指定 org_id 列表
        if normalized and re.fullmatch(r'[\d,，、\s]+', normalized):
            ids = [int(x) for x in re.findall(r'\d+', normalized)]
            if ids:
                return ids, None, f'指定机构（org_id 列表，{len(ids)} 家）'

        # 3) 机构类型（含"理财公司"→1-5；"国有银行"→6 等）
        if normalized in ORG_TYPE_KEYWORDS:
            codes = _codes_from_org_type(normalized)
            if codes:
                labels = '、'.join(BANK_CLASSIFICATION_DICT.get(c, str(c)) for c in codes)
                return None, codes, f'{normalized}（{labels}）'

        # 4) 其余视为具体机构名（先精确、再模糊，避免"工银理财"带入"高盛工银理财"）
        name = normalized or scope_text
        ids = resolve_org_ids(name, None, db=db, exact_name=True)
        if not ids:
            ids = resolve_org_ids(name, None, db=db)
        if not ids:
            raise ValueError(f'机构范围确认项未匹配到机构: {scope_text!r}')
        return ids, None, f'指定机构：{name}（{len(ids)} 家）'

    # 确认项为空：退回用户提示词（仍属用户给定范围）；两者都无 → 阻断
    if prompt_org_name or prompt_org_type:
        ids = resolve_org_ids(prompt_org_name, prompt_org_type, db=db)
        if not ids:
            raise ValueError(
                f'机构范围未匹配到机构: org_name={prompt_org_name}, org_type={prompt_org_type}')
        if prompt_org_name:
            return ids, None, f'指定机构：{prompt_org_name}（{len(ids)} 家）'
        codes = _codes_from_org_type(prompt_org_type)
        return None if codes else ids, codes or None, f'{prompt_org_type}'

    raise ValueError(
        '机构范围未确认：到期表现导出必须由确认项「机构范围」或用户提示词明确机构范围'
        '（全部发行人/全部理财公司/指定机构/指定org_id列表），代码不提供默认范围'
    )


def _exec_maturity_performance(task: Dict, logger=None) -> TaskResult:
    """到期表现适配器（任务 13-14）"""
    import mydb_module as mm
    export_maturity_performance = _load_local_module(
        'export_maturity_performance'
    ).export_maturity_performance

    content = task.get('任务内容', '')
    org_name, org_type = parse_org_scope(content)
    date_info = parse_date_info(content)
    # v2.1.17 修复：到期表现模块支持业务字段值筛选（如"投资性质=权益类"）
    #   parse_field_filters 返回 (filters, ambiguous_list) 元组，仅取 filters
    _field_filters_result = parse_field_filters(content)
    if isinstance(_field_filters_result, tuple):
        field_filters = _field_filters_result[0] or {}
    else:
        field_filters = _field_filters_result or {}

    start_date = date_info.get('start')
    end_date = date_info.get('end') or date_info.get('date')
    if not start_date:
        start_date = end_date

    db = mm.CMyDb(dbname='lh_dc_wealth_investment')
    db.connect_db()
    try:
        # v2.7（2026-11-11）：机构范围改由「机构范围」确认项 / 用户提示词 / 任务显式 org_id 决定，
        #   三者都未给出时阻断导出（不再默认限定理财子公司）。
        try:
            from confirmation_status import get_records as _get_org_records
            _org_rec = _get_org_records().get('机构范围')
            _org_confirmed = str(_org_rec.value).strip() if (_org_rec and _org_rec.value) else ''
        except Exception:
            _org_confirmed = ''
        org_ids, bank_classifications, org_scope_label = resolve_maturity_org_scope(
            task, _org_confirmed, org_name, org_type, db,
        )
        # 概览/检查共用的机构类型标签（与真实取数范围一致）
        _issuer_type_labels = (
            [BANK_CLASSIFICATION_DICT[c] for c in bank_classifications if c in BANK_CLASSIFICATION_DICT]
            if bank_classifications else ([org_type] if org_type else None)
        )
    finally:
        try:
            db.condb.close()
        except Exception:
            pass

    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    timestamp = make_timestamp()
    export_filename = build_export_filename(task, timestamp)
    export_path = os.path.join(output_dir, export_filename)

    # 业绩比较基准导出选项（v2.1.17 修复：必须从"业绩比较基准方向"确认项读取）
    #   原代码硬编码为 [FLOOR, CENTRAL, CAP]，忽略用户选择→导致选了下限却导出全部 3 项
    #   修复逻辑：
    #     1) 从 confirmation_status 读取"业绩比较基准方向"确认项
    #     2) 按用户选择构建 benchmark_dims 列表
    #     3) 兼容"不导出"场景
    from export_confirmation import (
        BENCHMARK_EXPORT_FLOOR, BENCHMARK_EXPORT_CENTRAL,
        BENCHMARK_EXPORT_CAP, BENCHMARK_EXPORT_NONE,
        MATURITY_MEANING_INVESTMENT_CYCLE, MATURITY_MEANING_PRODUCT,
        PAYMENT_YIELD_DISCLOSED, PAYMENT_YIELD_CALCULATED,
        PAYMENT_YIELD_COMBINED,
    )
    # v2.1.17 修复：必须按顺序匹配（全部优先于单项）
    #   原 dict.items() 顺序不固定，导致"全部（下限+中枢+上限）"被"下限"子串先匹配
    #   修复：用 list of (key, value) 显式顺序，组合项放前面
    _BENCHMARK_LABEL_TO_DIM_ORDERED = [
        ('全部', [BENCHMARK_EXPORT_FLOOR, BENCHMARK_EXPORT_CENTRAL, BENCHMARK_EXPORT_CAP]),
        ('下限+中枢+上限', [BENCHMARK_EXPORT_FLOOR, BENCHMARK_EXPORT_CENTRAL, BENCHMARK_EXPORT_CAP]),
        ('默认', [BENCHMARK_EXPORT_FLOOR, BENCHMARK_EXPORT_CENTRAL, BENCHMARK_EXPORT_CAP]),
        ('不导出', BENCHMARK_EXPORT_NONE),
        ('下限', BENCHMARK_EXPORT_FLOOR),
        ('中枢', BENCHMARK_EXPORT_CENTRAL),
        ('上限', BENCHMARK_EXPORT_CAP),
    ]
    benchmark_dims = None
    try:
        from confirmation_status import get_records
        _recs = get_records()
        _bench_rec = _recs.get('业绩比较基准方向')
        if _bench_rec and _bench_rec.value:
            _bench_val = str(_bench_rec.value).strip()
            # 尝试整行精确匹配
            for k, v in _BENCHMARK_LABEL_TO_DIM_ORDERED:
                if k == _bench_val:
                    _mapped = v
                    break
            else:
                _mapped = None
            if _mapped is None:
                # 容错：按顺序搜索子串（组合优先 → 单项次之）
                for k, v in _BENCHMARK_LABEL_TO_DIM_ORDERED:
                    if k in _bench_val:
                        _mapped = v
                        break
            if isinstance(_mapped, list):
                benchmark_dims = list(_mapped)
            elif _mapped is not None:
                benchmark_dims = [_mapped]
    except Exception:
        pass
    if benchmark_dims is None:
        # 未确认时：兼容"不导出" 文本判断
        if '不导出业绩比较基准' in content or '无业绩比较基准' in content:
            benchmark_dims = [BENCHMARK_EXPORT_NONE]
        else:
            benchmark_dims = [BENCHMARK_EXPORT_FLOOR, BENCHMARK_EXPORT_CENTRAL, BENCHMARK_EXPORT_CAP]
    if logger:
        logger.info(f'  [到期表现] 业绩比较基准导出选项: {benchmark_dims}')

    # v1.5（兑付收益率类型贯通，2026-10-28）：读取强制确认项「兑付收益率类型」并透传
    #   修复：适配器此前未透传 yield_types，恒按导出默认值（综合口径）取数，
    #   即使用户选择"披露/计算"也不生效。未确认（取不到记录）时保持 None，
    #   由 export_maturity_performance 的默认值兜底 → 向后兼容。
    yield_types = None
    try:
        from confirmation_status import get_records as _get_yield_records
        _y_rec = _get_yield_records().get('兑付收益率类型')
        _y_val = str(_y_rec.value).strip() if (_y_rec and _y_rec.value) else ''
        if _y_val:
            _picked = []
            if '披露' in _y_val:
                _picked.append(PAYMENT_YIELD_DISCLOSED)
            if '计算' in _y_val:
                _picked.append(PAYMENT_YIELD_CALCULATED)
            if '综合' in _y_val:
                _picked.append(PAYMENT_YIELD_COMBINED)
            yield_types = _picked or None
    except Exception:
        yield_types = None
    if logger:
        logger.info(f'  [到期表现] 兑付收益率类型: {yield_types or ["combined（导出默认）"]}')

    # v1.4（到期含义贯通）：读取强制确认项「到期含义」，贯通至导出与检查
    #   修复：适配器此前未读取「到期含义」，导出恒按默认"投资周期到期"，
    #   即使用户选择"产品到期"也不生效；检查侧亦无法按到期含义判定到期日字段。
    _maturity_caliber = MATURITY_MEANING_INVESTMENT_CYCLE
    try:
        from confirmation_status import get_records as _get_records
        _m_rec = _get_records().get('到期含义')
        _m_val = str(_m_rec.value).strip() if (_m_rec and _m_rec.value) else ''
        if '投资周期' in _m_val or 'investment_cycle' in _m_val or 'revenue_end_date' in _m_val:
            _maturity_caliber = MATURITY_MEANING_INVESTMENT_CYCLE
        elif '产品到期' in _m_val or 'product' in _m_val or 'actual_end_date' in _m_val:
            _maturity_caliber = MATURITY_MEANING_PRODUCT
    except Exception:
        pass
    if logger:
        logger.info(f'  [到期表现] 到期含义: {_maturity_caliber}')

    if logger:
        logger.info(f'[到期表现] 机构范围: {org_scope_label}, 区间: {start_date}~{end_date}')

    result = export_maturity_performance(
        start_date=start_date,
        end_date=end_date,
        org_ids=org_ids,
        bank_classifications=bank_classifications,
        caliber=_maturity_caliber,
        yield_types=yield_types,
        benchmark_dims=benchmark_dims,
        non_interactive=True,
        output_path=export_path,
        logger=logger,
        field_filters=field_filters or None,
    )

    row_count = result.get('row_count', 0)
    row_count, sheet_count = scan_excel_stats(export_path)

    # v2.1.17 修复：补全导出的概览生成
    #   原代码只生成检查报告，缺少 export_overview 中的 Excel sheet + MD 概览文档
    #   后果：导出文件中没有"概览"sheet，也没有独立的 _概览.md 文件
    #   修复：调用 generate_and_save_overview() 自动生成（用正确签名）
    overview_md = None
    if export_path and os.path.exists(export_path):
        try:
            import pandas as pd
            from openpyxl import load_workbook
            from export_overview import generate_and_save_overview
            from datetime import datetime as _dt
            _now = _dt.now()
            df_summary = pd.read_excel(export_path, sheet_name=MAIN_DATA_SHEET_NAME)
            from confirmation_status import get_records
            _recs = get_records()
            # v2.7：概览机构范围与真实取数范围保持一致（不再固定写"所有发行机构"）
            _config = {
                'product_dimension': 'sub',
                'target_date': end_date,
                'survival_type': 'no_date_established',  # 模式 5
                'date_method': 'exact_date',
                'survival_date_range': [start_date, end_date],
                'org_scope': org_scope_label,
                'issuer_types': _issuer_type_labels,
                'issuers': [org_name] if org_name else None,
                'bank_classifications': bank_classifications,
                'lookback_start_date': '2019-01-01',
                # v1.4：业务主题 + 到期含义（供检查侧按主题路由到期日区间校验）
                'task_category': '到期表现',
                'maturity_caliber': _maturity_caliber,
                'caliber': _maturity_caliber,
            }
            _confirmation_log = []
            for _k, _r in _recs.items():
                _confirmation_log.append({
                    'name': _k,
                    'value': str(_r.value) if _r.value else '',
                    'source': _r.source or 'user',
                })
            wb = load_workbook(export_path)
            overview, _md_path = generate_and_save_overview(
                config=_config,
                df_summary=df_summary,
                output_path=export_path,
                wb=wb,
                user_requirement={
                    '项目名称': task.get('任务主题', ''),
                    '任务分类': task.get('任务分类', ''),
                    '任务内容': task.get('任务内容', ''),
                    '提交时间': _now.strftime('%Y-%m-%d %H:%M:%S'),
                    '提交方式': '批量任务表',
                },
                confirmation_log=_confirmation_log,
                task=task,
            )
            # 法律声明（规范 R）：概览会插到第 0 位，需将声明页重新置顶
            from disclaimer_sheet import add_disclaimer_sheet
            add_disclaimer_sheet(wb)
            wb.save(export_path)
            if _md_path and os.path.exists(_md_path):
                overview_md = _md_path
                if logger:
                    logger.info(f'  [到期表现] 概览生成: {_md_path}')
        except Exception as e:
            if logger:
                logger.warn(f'  [到期表现] 概览生成失败: {e}')

    # v2.1.x：补充检查报告生成（原 find_check_file 因无报告生成必返回 None）
    check_file = None
    if export_path and os.path.exists(export_path):
        try:
            from data_check_analyzer import run_data_check
            export_name = _resolve_export_name(task)
            # v1.4：透传业务主题 + 到期含义 → 检查侧按主题路由到"到期日区间校验"
            #   （到期日/投资周期结束日期 ∈ [A,B]，两端包含），不再套用旧"存续过滤校验"
            #   （结束日期 > 区间起点，会把区间起点当天正常到期误报为 critical）。
            _check_scope = {
                'dimension': 'sub',
                'export_source': 'maturity_performance',
                'task_category': '到期表现',
                'maturity_caliber': _maturity_caliber,
                'target_date': end_date,
                'survival_type': 'no_date_established',
                'date_method': 'exact_date',
                'survival_date_range': [start_date, end_date],
                'issuer_types': _issuer_type_labels,
                'issuers': [org_name] if org_name else None,
                'bank_classifications': bank_classifications,
            }
            _check_spec = {
                'product_scope': _check_scope,
                'uniqueness_fields': [
                    '登记编码', '发行机构销售代码', '投资周期开始日期', '投资周期结束日期',
                ],
                'uniqueness_dimension': 'sub',
                'uniqueness_composite_enabled': True,
                'uniqueness_date_type': '',
                # 复用概览阶段已构建的 _config（含业务主题/到期含义）；概览失败时兜底最小配置
                'overview_config': locals().get('_config') or {
                    'task_category': '到期表现',
                    'maturity_caliber': _maturity_caliber,
                    'survival_date_range': [start_date, end_date],
                    'target_date': end_date,
                },
                'overview_extra_info': {
                    '业务主题': '到期表现',
                    '到期含义': _maturity_caliber,
                    '统计日期': end_date,
                    '任务主题': task.get('任务主题', ''),
                    '任务内容': content,
                },
            }
            check_report = run_data_check(
                data_file_path=export_path,
                sheet_name=MAIN_DATA_SHEET_NAME,
                mode='auto',
                output_dir=output_dir,
                requirement_spec=_check_spec,
                report_filename_base=f'{export_name}_检查',
                appendix_filename_base=f'{export_name}_检查附表',
                timestamp=timestamp,
            )
            check_file = check_report.report_path if check_report else None
        except Exception as e:
            if logger:
                logger.warn(f'  [到期表现] 检查报告生成失败: {e}')

    return TaskResult(
        export_file=export_path if os.path.exists(export_path) else None,
        check_file=check_file,
        product_count=row_count,
        row_count=row_count,
        sheet_count=sheet_count,
        overview_md=overview_md,
    )
