#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_daily_evaluation - 每日评价结果导出脚本

版本: v1.6.1
最后更新: 2026-10-10（业务分类CLI说明随人工字段清单动态同步）
创建日期: 2026-08-11

用途:
    从 Elasticsearch 评价数据库导出当前最新评价结果。
    支持用户选取业务目录（如基础信息+评价评分+业绩指标），
    按 subId 拼接后输出为结构化 Excel。

核心流程:
    Step 1: 用户确认（产品状态、机构类型、选取的目录）
    Step 2: 调用 query_latest_daily_evaluation 并行拉取多目录数据
    Step 3: merge_categories 跨目录拼接
    Step 4: normalize_field_units 单位归一化（ES % / 100 → 小数）
    Step 5: rename_fields_to_cn 英文字段 → 中文字段
    Step 6: export_unified_excel 输出 Excel（含概览页）

使用示例:
    # 默认导出（基础信息+评分+业绩+预测）
    python export_daily_evaluation.py

    # 自定义目录
    python export_daily_evaluation.py --categories main,score,peer

    # 限定产品状态
    python export_daily_evaluation.py --product-status 存续

依据规范:
    - 数据提取规范 §E（ES 数据源）
    - ES评价数据库_字典 v1.1
    - 新任务开发规范 v1.2（任务代码分离）
"""

__version__ = '1.6.1'

import argparse
import os
import sys
from datetime import datetime

# kb_path 统一路径引导
try:
    import kb_path  # noqa: F401
except ImportError:
    _KB_PATH = os.path.join(os.path.dirname(__file__), 'kb_path.py')
    if os.path.exists(_KB_PATH):
        import importlib.util
        _spec = importlib.util.spec_from_file_location('kb_path', _KB_PATH)
        if _spec and _spec.loader:
            _mod = importlib.util.module_from_spec(_spec)
            sys.modules.setdefault('kb_path', _mod)
            _spec.loader.exec_module(_mod)

import pandas as pd

from export_sheet_constants import MAIN_DATA_SHEET_NAME

# 业务主题模块
from daily_evaluation_fields import (
    ALL_CATEGORIES, DEFAULT_CATEGORIES, CATEGORY_CN_NAME,
    is_score_field, is_beat_rate_cn_column,
    SCORE_FIELDS, SCORE_CATEGORY_MAP, SCORE_CATEGORY_CN,
    SCORE_SCOPE_ALL, OUTPUT_BASIC_ORDER, OUTPUT_ES_ANCHOR_ORDER,
    DATE_FIELDS_CN, MYSQL_BASIC_FIELDS, MAIN_ES_FIELDS,
    BUSINESS_CATEGORIES, BUSINESS_TOPICS,
    BUSINESS_SUB_CATEGORIES, AUXILIARY_SUB_CATEGORIES,
    SCORE_PAIR_OPTIONS, SCORE_PAIR_ORDER,
    MANDATORY_EXPORT_FIELDS, MANDATORY_EXPORT_CN,
    BASIC_INFO_CN_FIELDS, CN_TO_EN, FIELD_CN,
    FIELD_BUSINESS_CATEGORY,
    SCORE_PAIR_SUB_CATEGORIES,
    BusinessSelectionError, ScorePairSelectionError,
    require_business_selection, require_score_pair_selection,
    resolve_sub_categories,
    get_score_pair_fields, get_fields_by_sub_selection,
    get_sub_category_batches, match_sub_categories_by_keywords,
    get_fields_by_business,
    group_fields_by_index,
    get_business_sorted_es_fields,
    filter_records_by_business,
)
from daily_evaluation_utils import (
    query_daily_evaluation_primary,
    merge_with_mysql_primary,
    query_latest_daily_evaluation,
    merge_categories,
    normalize_field_units,
    apply_score_rounding,
    normalize_beat_rates,
    append_beat_rate_suffix,
    rename_fields_to_cn,
    get_categories_summary,
    DailyEvaluationError,
    ESQueryError,
)


# ============================================================
# 每日评价结果主题适用的检查规则（enabled_rules 白名单）
# ============================================================
# ES 评价数据为评分/快照结构，与 MySQL 主题默认字段集不同：
#   - 排除 R003（布尔格式：ES 评分列名含"是否"前缀但为 0-100 评分）
#   - 排除 R006（默认字段完整性：规范12 MySQL 默认字段，ES 主题不适用）
#   - 排除 R011（收益率范围：评分列名含"收益率"但为 0-100 评分）
#   - 排除 R012/R013/R014/R015/R018/R020/R021+（各 MySQL 主题专属/需日期列）
# 保留通用质量规则 + 评分值域/数值类型/唯一性等适用于快照数据的规则。
# v1.6 新增每日评价专项规则（§4.9 检查机制，用户确认 2026-08-21）：
#   - R_DE_BEAT_RATE_RANGE：击败比率（%）值域 0-100（含边界）
#   - R_DE_BEAT_RATE_TYPE ：击败比率列数值类型（非空值必须可转数值）
#   - R_DE_COLUMN_ORDER   ：导出列序（基础信息→同类类型→同类同期限→其他→评分→击败）
DAILY_EVALUATION_CHECK_RULES = [
    'R001',   # 最短持有期限（天）正整数检查
    'R002',   # 评分字段值域检查（0-100）
    'R004',   # 日期字段格式检查
    'R005',   # 字典字段中文化检查
    'R007',   # 主键非空检查
    'R008',   # 字段名中文化检查
    'R010',   # ES单位归一化检查
    'R016',   # 维度合规性检查
    'R017',   # 统计日期合规性检查
    'R019',   # 数值类型检查
    'R022',   # 导出前排序验证
    'R036',   # 必填字段完整性检查
    'R_UNQ_NET_DIMENSION',  # 子产品维度唯一性检查
    'R_UNQ_NET_COMPOSITE',  # 复合维度唯一性检查
    'R_DE_BEAT_RATE_RANGE',   # 击败比率（%）值域 0-100（含边界）
    'R_DE_BEAT_RATE_TYPE',    # 击败比率列数值类型（非空可转数值）
    'R_DE_COLUMN_ORDER',      # 导出列序验证（§4.2/§4.7.2）
]


# ============================================================
# 参数解析
# ============================================================

def parse_categories_arg(value):
    """解析 --categories 参数（逗号分隔的目录短名）"""
    if not value:
        return list(DEFAULT_CATEGORIES)
    cats = [c.strip() for c in value.split(',') if c.strip()]
    valid = []
    for c in cats:
        if c not in ALL_CATEGORIES:
            print(f'[WARN] 未知目录: {c}（有效: {ALL_CATEGORIES}），已忽略')
            continue
        valid.append(c)
    if not valid:
        valid = list(DEFAULT_CATEGORIES)
    if 'main' not in valid:
        valid = ['main'] + valid
    return valid


def parse_business_arg(values, business_list, label):
    """解析 --business-category / --business-topic 参数

    Args:
        values: 逗号分隔的取值字符串
        business_list: 合法取值列表（BUSINESS_CATEGORIES / BUSINESS_TOPICS）
        label: 参数名（用于 WARN 提示）

    Returns:
        list[str]: 清洗后的合法取值列表（未知项忽略 + WARN）
    """
    if not values:
        return []
    valid = []
    for v in values.split(','):
        v = v.strip()
        if not v:
            continue
        if v not in business_list:
            print(f'[WARN] 未知{label}: {v}（有效值见可用列表），已忽略')
            continue
        valid.append(v)
    return valid


# ============================================================
# 主流程
# ============================================================

def export_daily_evaluation(
    categories=None,
    product_status='存续',
    institution_type=None,
    output_dir='./exports/daily_evaluation',
    output_prefix='每日评价结果',
    max_results=None,
    target_date=None,
    auto_check=True,
    logger=None,
    user_requirement=None,
    task=None,
    confirmation_records=None,
    score_scope='all',
    org_name=None,
    org_type=None,
    survival_type='point',
    business_categories=None,
    business_topics=None,
    score_pairs=None,
    sub_categories=None,
    sub_category_fields=None,
    field_filters=None,
    sub_id_whitelist=None,  # v1.5.0 新增：指定产品 sub_id 白名单（范围下沉）
):
    """导出每日评价结果主流程（v1.4：MySQL 主链路 + ES 匹配 + 评分组合/业务小类选择）

    v1.2 核心变更（每日评价结果导出_二次问题分析报告 问题 1-6）：
      - 产品范围与基础信息以 **MySQL 基础库**为准（全市场存续产品全集，ES 未命中保留）
      - 基础信息含 产品实际成立日期/产品实际结束日期/实际募集情况说明
      - 固定列序：主键→基础信息→同类产品类型→同类同期限产品类型→评价数据
      - 日期字段解析为 datetime + yyyy-mm-dd 格式
      - 评分按用户选择的范围（全部/收益评价/风险评价/综合评价）裁剪
      - 无关字段（产品状态/规模/净值/回撤/胜率等）不再导出

    v1.3 核心变更（业务大类/业务主题强制选择与字段过滤，§4.6）：
      - business_categories / business_topics：业务分类（强制选择 ≥1，否则阻止导出）
      - filter_records_by_business：未关联业务大类字段剔除（强制导出项豁免）

    v1.4 核心变更（《每日评价结果导出底层逻辑.md》§4.7/§4.8）：
      - **评分组合强制选择**：score_pairs 必须从"收益评分+收益评分击败"/"风险评分+风险评分击败"/
        "综合评分+综合评分击败"三选≥1（§4.7.1），否则阻止导出；导出字段按固定顺序排列（§4.7.2）；
      - **辅助业务小类选择**：sub_categories 从其余 32 个业务小类分批选择（§4.8.1，可选）；
        sub_category_fields 支持"指定字段"选项（§4.8.2 选项二，系统推荐）；
      - 旧"业务大类/业务主题"参数保留兼容（business_categories/business_topics），
        未提供 score_pairs 时回退 v1.3 强制选择逻辑。

    Args:
        categories: 业务目录列表（v1.2 固定 main+score；v1.3 起仅"字段范围"语义）
        product_status: 产品状态过滤（v1.2 起由 MySQL 存续判定替代，保留参数兼容）
        institution_type: 机构类型过滤（兼容保留，建议使用 org_type）
        output_dir: 输出目录
        output_prefix: 文件名前缀
        max_results: 最大结果数（None=全量）
        target_date: 统计日期（YYYY-MM-DD；None=当天）
        auto_check: 导出后是否自动触发数据检查（规范 36）
        logger: 日志对象
        user_requirement: 用户原始需求字典（规范 33 概览）
        task: 任务字典（概览"用户原始需求"推导）
        confirmation_records: 确认项注册记录表（概览"需求确认记录"）
        score_scope: 评分结果范围（all/return/risk/comprehensive，问题 6）
        org_name: 机构名称（None=全市场，问题 2）
        org_type: 机构类型（None=全市场，问题 2）
        survival_type: 存续模式（默认 point 统计日期存续，规范 20）
        business_categories: 业务大类列表（v1.3 兼容，按当前 BUSINESS_CATEGORIES 生成；可选）
        business_topics: 业务主题列表（v1.3 兼容，旧主题名自动解析为业务小类；可选）
        score_pairs: 评分组合列表（v1.4 强制，三选≥1：收益/风险/综合"评分+评分击败"）
        sub_categories: 辅助业务小类列表（v1.4，可选，当前辅助清单之一，支持多选或不选）
        sub_category_fields: 业务小类指定字段（v1.4 §4.8.2 选项二）：
                             {业务小类: [ES 英文字段]}，仅导出指定字段
        field_filters: 业务字段值筛选（{中文字段名: [值列表]}），如
                       {'投资性质二级': ['纯固收类']}；None=不过滤（透传 MySQL 主链路）

    Returns:
        str: 导出文件路径，失败返回 None
    """
    if categories is None:
        categories = list(DEFAULT_CATEGORIES)
    # v1.3 修复：不再硬编码 main+score。
    #   - 查询索引/字段由"业务分类匹配的字段集合"推导（get_fields_by_business + group_fields_by_index）
    #   - categories 仅保留"字段范围"语义：含 main（基础信息目录）时豁免 MySQL 基础列的业务分类过滤

    log = logger or _default_logger()

    # v1.4：评分组合强制选择校验（§4.7.1）；未提供时兼容回退 v1.3 业务分类强制选择
    if score_pairs or not (business_categories or business_topics):
        try:
            score_pairs = require_score_pair_selection(score_pairs)
        except ScorePairSelectionError as e:
            log.error(f'[每日评价结果] 评分组合未选择，导出终止: {e}')
            return None
    else:
        # v1.3 兼容路径：旧任务仅提供业务大类/业务主题时沿用原强制选择
        try:
            business_categories, business_topics = require_business_selection(
                business_categories, business_topics
            )
        except BusinessSelectionError as e:
            log.error(f'[每日评价结果] 业务分类未选择，导出终止: {e}')
            return None
    log.info(
        f'[每日评价结果] 启动导出（v1.4 MySQL 主链路 + 评分组合/业务小类选择），'
        f'评分范围={score_scope}，评分组合={score_pairs or "无（v1.3 兼容）"}，'
        f'业务小类={sub_categories or []}，业务大类={business_categories or []}'
    )

    # v1.4：评分组合 + 业务小类 → 目标 ES 字段集合（正向提取，固定顺序）
    if score_pairs:
        matched_fields = get_fields_by_sub_selection(
            score_pairs, sub_categories=sub_categories,
            sub_category_fields=sub_category_fields,
        )
    else:
        # v1.3 兼容：业务大类/业务主题 → 目标 ES 字段集合
        matched_fields = get_fields_by_business(business_categories, business_topics)
    # 评分结果范围（score_scope）统一裁剪（v1.3 修复）：非 all 时仅保留对应业务大类字段
    #   return → 收益评价结果表；risk → 风险评价结果表；comprehensive → 综合评价结果表
    #   跨索引生效（score/prediction/performance/evaluates 一致裁剪），强制导出项豁免
    _scope_to_cat = {
        'return': '理财产品收益评价结果表',
        'risk': '理财产品风险评价结果表',
        'comprehensive': '理财产品综合评价结果表',
    }
    if score_scope in _scope_to_cat:
        _scope_cat = _scope_to_cat[score_scope]
        matched_fields = [
            f for f in matched_fields
            if f in MANDATORY_EXPORT_FIELDS or FIELD_BUSINESS_CATEGORY.get(f) == _scope_cat
        ]
    index_fields = group_fields_by_index(matched_fields)
    log.info(
        f'[每日评价结果] 评分组合/业务小类匹配 ES 字段 {len(matched_fields)} 个，'
        f'查询索引: {sorted(index_fields.keys())}'
    )

    # 基础信息豁免（v1.3 修复）：字段范围含 main（基础信息目录）时，
    #   MySQL 基础列不参与业务分类过滤（§4.6.2 豁免规则补充）
    basic_exempt = set(BASIC_INFO_CN_FIELDS) if ('main' in categories) else None

    # 统计日期默认当天
    if not target_date:
        target_date = datetime.now().strftime('%Y-%m-%d')
        log.info(f'[每日评价结果] 未指定统计日期，默认当天: {target_date}')

    # Step 1-2: MySQL 主链路查询 + 合并（问题 2/3/5/6）
    try:
        primary = query_daily_evaluation_primary(
            target_date=target_date,
            org_name=org_name,
            org_type=org_type,
            survival_type=survival_type,
            score_scope=score_scope,
            index_fields=index_fields,
            max_results=max_results,
            field_filters=field_filters,
            sub_id_whitelist=sub_id_whitelist,
            logger=log,
        )
    except DailyEvaluationError as e:
        log.error(f'[每日评价结果] 业务异常: {e}')
        return None
    except Exception as e:
        log.error(f'[每日评价结果] MySQL 主链路查询失败: {e}')
        return None

    df_basic = primary.get('df_basic')
    if df_basic is None or df_basic.empty:
        log.warn('[每日评价结果] 无命中数据，导出终止')
        return None

    merged = merge_with_mysql_primary(primary)
    log.info(f'[每日评价结果] 合并后记录数: {len(merged)}')

    # v1.4：有效业务小类集合（辅助选择 + 评分组合覆盖的评分类小类）用于字段过滤
    _effective_subs = set(sub_categories or [])
    for _p in (score_pairs or []):
        _effective_subs.update(SCORE_PAIR_SUB_CATEGORIES.get(_p, ()))

    # v1.4：业务分类字段过滤（§4.6.2，未关联业务大类/业务小类字段剔除，强制导出项 + 基础信息豁免）
    merged, dropped_fields = filter_records_by_business(
        merged, business_categories, business_topics, exempt_cn=basic_exempt,
        sub_categories=_effective_subs,
    )
    if dropped_fields:
        log.info(f'[每日评价结果] v1.4 字段过滤剔除 {len(dropped_fields)} 个未关联字段: {dropped_fields}')

    # 统计 ES 命中率（锚点/评分）
    total = len(merged)
    with_anchor = sum(1 for r in merged if r.get('peerProductType'))
    with_score = sum(1 for r in merged if any(r.get(f) is not None for f in SCORE_FIELDS))
    log.info(f'[每日评价结果] ES 锚点命中: {with_anchor}/{total}；评分命中: {with_score}/{total}')

    # Step 3: 评分精度 round(2)（问题 5a）
    apply_score_rounding(merged)

    # 2026-09-26：击败比率归一化（round2 + 0-100 值域校验，**不再 ×100**）
    #   ES 端击败比率本身就是 0-100 百分数（用户 2026-09-26 确认 + 连库抽样）；
    #   校验在 apply_score_rounding 之后（击败比率英文名不以 score 结尾，不受其影响）
    normalize_beat_rates(merged, logger=log)

    # Step 4: 字段重命名（ES 锚点/评分中文化；MySQL 中文列原样保留）
    renamed = rename_fields_to_cn(merged)

    # v1.6：击败比率中文字段名追加"（%）"后缀（配合 0-100 值域）
    renamed = append_beat_rate_suffix(renamed)

    # Step 5: 构造 DataFrame
    df = pd.DataFrame(renamed)

    # Step 5.5: 固定列序（问题 1）+ 日期格式（问题 4）
    # v1.4：评分组合字段按 §4.7.2 固定顺序优先排列，其余业务小类字段按业务大类分组
    df = _reorder_columns(
        df, score_scope, business_categories,
        score_pair_fields_order=get_score_pair_fields(score_pairs) if score_pairs else None,
    )
    df = _parse_date_fields(df)

    # Step 6: 导出 Excel（固定样式 + 标准概览）
    os.makedirs(output_dir, exist_ok=True)
    # v1.6 时间戳格式与其他导出任务一致：14 位纯数字 YYYYMMDDHHMMSS（task_router.make_timestamp）
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    # v1.6 文件命名规范（与其他导出任务完全一致）：
    #   导出：{项目名称}_导出_{YYYYMMDDHHMMSS}.xlsx；检查：{项目名称}_检查_{YYYYMMDDHHMMSS}.md
    #   （不再携带 categories/状态-xxx/评分-xxx 等中间后缀，见 §9.4 输出规范）
    file_name = f'{output_prefix}_导出_{timestamp}.xlsx'
    out_path = os.path.join(output_dir, file_name)

    summary = get_categories_summary(categories)
    _wb = _write_main_sheet(df, out_path)
    if _wb is None:
        log.error('[每日评价结果] 主数据 Sheet 写入失败，导出终止')
        return None

    # 规范 33：标准导出概览（用户原始需求 + 需求确认记录 + 核心信息 + 任务计时 + 字段列表）
    try:
        from export_overview import generate_and_save_overview
        _config = {
            'org_scope': org_name or org_type or '全市场（MySQL 基础库）',
            'target_date': target_date or '',
            'product_dimension': 'sub',
            'date_method': 'exact_date',
            'survival_type': survival_type,
            'field_scope': f'每日评价结果：{"、".join(CATEGORY_CN_NAME.get(c, c) for c in categories)}',
        }
        _score_scope_label = (
            SCORE_CATEGORY_CN.get(score_scope, SCORE_SCOPE_ALL)
            if score_scope != 'all' else SCORE_SCOPE_ALL
        )
        _extra_info = {
            '数据源': 'MySQL 基础库 + Elasticsearch 评价数据库',
            '产品范围': org_name or org_type or '全市场（MySQL 存续判定）',
            '存续模式': survival_type,
            '评分结果范围': _score_scope_label,
            '评分组合（强制选择）': '、'.join(score_pairs) if score_pairs else '未选择',
            '辅助业务小类': '、'.join(sub_categories) if sub_categories else '未选择',
            '业务大类': '、'.join(business_categories) if business_categories else '未选择',
            '选取目录数': len(categories),
            '业务目录': '、'.join(CATEGORY_CN_NAME.get(c, c) for c in categories),
            '总字段数': len(df.columns),
            'ES 匹配': f'锚点命中 {with_anchor}/{total}；评分命中 {with_score}/{total}',
        }
        _overview, _md_path = generate_and_save_overview(
            config=_config,
            df_summary=df,
            output_path=out_path,
            wb=_wb,
            extra_info=_extra_info,
            user_requirement=user_requirement,
            confirmation_log=None,
            task=task,
            confirmation_records=confirmation_records,
        )
        # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
        from disclaimer_sheet import add_disclaimer_sheet
        add_disclaimer_sheet(_wb)
        _wb.save(out_path)
        log.info(f'[每日评价结果] 标准概览已生成: {_md_path}')
    except Exception as _e:
        # 概览失败不阻塞导出（主数据已落盘），但必须记录告警
        import traceback as _tb2
        log.warn(f'[每日评价结果] 标准概览生成失败（不影响导出文件）: {_e}')
        log.warn(_tb2.format_exc())
        try:
            # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
            from disclaimer_sheet import add_disclaimer_sheet
            add_disclaimer_sheet(_wb)
            _wb.save(out_path)
        except Exception:
            pass

    log.info(f'[每日评价结果] 导出完成: {out_path}')

    # 规范 36：写入 header_row 元数据（检查管线依赖，header=0）
    try:
        from openpyxl import load_workbook as _load_wb
        _wb2 = _load_wb(out_path)
        _wb2.properties.title = (
            f'header_row=1;protocol_version=v1.2;generated_at='
            f'{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'
        )
        _wb2.save(out_path)
        _wb2.close()
    except Exception as _e:
        log.warn(f'[每日评价结果] header_row 元数据写入失败（不影响导出文件）: {_e}')

    # 规范 36：数据检查强制执行（默认不可跳过）
    if auto_check:
        try:
            from data_check_analyzer import run_data_check
            # v1.6：从导出文件名推导 check_base（与 balance/benchmark 等 MySQL 主题一致）：
            #   剥离 `_导出_{14位时间戳}` 后缀得到纯项目名称，
            #   检查报告文件名 = {项目名称}_检查_{时间戳}.md（数据检查器自动追加 _检查_）
            check_base = os.path.splitext(os.path.basename(out_path))[0]
            import re as _re
            _m = _re.match(r'^(.*?)_导出_\d{14}$', check_base)
            if _m:
                check_base = _m.group(1)
            # 导出时间戳 14 位（YYYYMMDDHHMMSS），保证检查文件名与导出同时间戳
            _ts14 = timestamp.replace('_', '')
            _requirement_spec = {
                'product_scope': {
                    'target_date': target_date or '',
                    'survival_type': survival_type,
                    'dimension': 'sub',
                },
                'overview_config': {
                    'product_dimension': 'sub',
                    'target_date': target_date or '',
                    'survival_type': survival_type,
                    'org_scope': org_name or org_type or '全市场（MySQL 基础库）',
                    'field_scope': f'每日评价结果：{"、".join(CATEGORY_CN_NAME.get(c, c) for c in categories)}',
                },
                'overview_extra_info': {
                    '数据源': 'MySQL 基础库 + Elasticsearch 评价数据库',
                    '评分结果范围': _score_scope_label,
                    '评分组合（强制选择）': [p for p in score_pairs] if score_pairs else [],
                    '辅助业务小类': [s for s in sub_categories] if sub_categories else [],
                    '业务大类': [b for b in business_categories],
                    '业务目录': [CATEGORY_CN_NAME.get(c, c) for c in categories],
                },
            }
            _check_report = run_data_check(
                data_file_path=out_path,
                requirement_spec=_requirement_spec,
                output_dir=output_dir,
                mode='auto',
                sheet_name=MAIN_DATA_SHEET_NAME,
                enabled_rules=list(DAILY_EVALUATION_CHECK_RULES),
                report_filename_base=check_base,
                appendix_filename_base=check_base,
                timestamp=_ts14,
            )
            if _check_report is not None:
                log.info(
                    f'[每日评价结果] 数据检查完成：结论={getattr(_check_report, "conclusion", "")}，'
                    f'规则={_check_report.summary.get("total_rules", 0)}，'
                    f'通过={_check_report.summary.get("rules_passed", 0)}，'
                    f'失败={_check_report.summary.get("rules_failed", 0)}'
                )
        except Exception as _e:
            # 检查失败不阻塞导出，但必须记录告警（规范 36.3）
            import traceback as _tb
            log.warn(f'[每日评价结果] 数据检查自动执行失败（不影响导出文件）: {_e}')
            log.warn(_tb.format_exc())

    return out_path


def _reorder_columns(df, score_scope='all', business_categories=None, score_pair_fields_order=None):
    """固定列序（v1.2 新增，问题 1；v1.3 修复按业务大类组织列序；v1.4 评分组合固定顺序优先）

    顺序：主键 → 基础信息（MySQL 中文列）→ 同类锚点 → 评分组合字段（§4.7.2 固定顺序）
    → 其余业务小类字段（按业务大类分组）→ 兜底
    v1.3 修复：评分字段不再按"评分类型"（SCORE_CATEGORY_MAP 的 return/risk/comprehensive）
    简单排列，改为按**业务大类**（BUSINESS_CATEGORY_OUTPUT_ORDER，收益结果表→风险结果表→
    综合评价结果表→…）分组，组内按字段清单行序号排序；未关联业务大类字段置于最后。
    v1.4 新增：score_pair_fields_order 提供的评分组合字段（如 收益预测模型评分→收益预测模型
    评分同类跑赢比率→收益预测一级分档→…）在锚点之后、其余业务字段之前按固定顺序输出。

    Args:
        df: 合并后 DataFrame（MySQL 中文列 + ES 中文化列）
        score_scope: 评分结果范围（all/return/risk/comprehensive）
        business_categories: 已选业务大类列表（v1.3，用于分组顺序）
        score_pair_fields_order: 评分组合字段英文名顺序（v1.4，§4.7.2）

    Returns:
        按固定列序重排后的 DataFrame
    """
    from es_client import en_to_cn

    # 评分范围（score_scope）所选分类的中文列集合（问题 6 裁剪基准）
    score_cats = [score_scope] if score_scope != 'all' else list(SCORE_CATEGORY_MAP.keys())
    selected_score_cn = set()
    for cat in score_cats:
        for en_f in SCORE_CATEGORY_MAP.get(cat, []):
            selected_score_cn.add(en_to_cn(en_f, default=en_f))

    order = []
    # 1) 主键 + 基础信息（MySQL 中文列）
    for c in OUTPUT_BASIC_ORDER:
        if c in df.columns and c not in order:
            order.append(c)
    for c in MYSQL_BASIC_FIELDS:
        if c in df.columns and c not in order:
            order.append(c)
    # 2) 同类产品类型/同类同期限产品类型（ES 锚点中文化）
    for en_f in OUTPUT_ES_ANCHOR_ORDER:
        cn_f = en_to_cn(en_f, default=en_f)
        if cn_f in df.columns and cn_f not in order:
            order.append(cn_f)
    # 2.5) 评分组合字段（v1.4 §4.7.2，固定顺序优先）
    # v1.6：击败比率列中文名已带"（%）"后缀，匹配时需同步追加
    if score_pair_fields_order:
        for en_f in score_pair_fields_order:
            cn_f = FIELD_CN.get(en_f, en_f)
            if is_beat_rate_cn_column(cn_f) and not cn_f.endswith('（%）'):
                cn_f = f'{cn_f}（%）'
            if cn_f in df.columns and cn_f not in order:
                if score_scope != 'all' and is_score_field(cn_f) and cn_f not in selected_score_cn:
                    continue  # score_scope 裁剪非所选分类的评分列
                order.append(cn_f)
    # 3) 其余业务字段按业务大类分组（v1.3 修复）
    # v1.6：带"（%）"后缀的击败比率列先剥离后缀反查英文名，再按业务大类排序
    es_cols = []
    for c in df.columns:
        _base = str(c)
        if _base.endswith('（%）'):
            _base = _base[:-3]
        en = CN_TO_EN.get(_base)
        if en and en not in es_cols:
            es_cols.append(en)
    for en_f in get_business_sorted_es_fields(es_cols):
        cn_f = FIELD_CN.get(en_f, en_f)
        if is_beat_rate_cn_column(cn_f) and not cn_f.endswith('（%）'):
            cn_f = f'{cn_f}（%）'
        if cn_f in df.columns and cn_f not in order:
            if score_scope != 'all' and is_score_field(cn_f) and cn_f not in selected_score_cn:
                continue  # score_scope 裁剪非所选分类的评分列（问题 6；all 时不裁剪）
            order.append(cn_f)
    # 4) 兜底：未列入的列追加（评分范围裁剪兜底）
    for c in df.columns:
        if c not in order:
            if score_scope != 'all' and is_score_field(str(c)) and c not in selected_score_cn:
                continue  # 裁剪非所选分类的评分列（all 时不裁剪）
            order.append(c)
    return df[order]


def _parse_date_fields(df):
    """日期字段解析为 datetime（v1.2 新增，二次问题分析报告问题 4）

    参考 Excel 字段类型要求 date 格式；MySQL 返回字符串（YYYY-MM-DD），
    导出前解析为 datetime，配合 Excel number_format='yyyy-mm-dd' 展示。

    Args:
        df: 合并后 DataFrame

    Returns:
        日期列已解析为 datetime 的 DataFrame
    """
    for c in DATE_FIELDS_CN:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors='coerce')
    return df


def _write_main_sheet(df, output_path):
    """写入主数据 Sheet（固定样式，v1.1/v1.2 修复）

    样式与 query_engine.export_unified_excel / export_overview 完全一致
    （通用导出文件要求模板.md §8 固定输出样式，强制）：
      - 表头行（第 1 行，0-indexed=0）：蓝底 #4472C4 + 白色加粗字体
      - 评分列（列名含"评分"或以 score 结尾）：number_format = '0.00'
        （值已在 Step 3 统一 round(2)，此处仅设置展示格式）
      - 日期列（DATE_FIELDS_CN）：number_format = 'yyyy-mm-dd'（v1.2，问题 4）

    Args:
        df: 主数据 DataFrame（中文列名）
        output_path: Excel 输出路径

    Returns:
        openpyxl Workbook：写入成功返回 wb（供概览 sheet 继续使用），失败返回 None
    """
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from datetime import datetime as _dt

    try:
        wb = Workbook()
        ws = wb.active
        ws.title = MAIN_DATA_SHEET_NAME

        header_font = Font(bold=True, color='FFFFFF')
        header_fill = PatternFill('solid', fgColor='4472C4')
        score_fmt = '0.00'
        beat_fmt = '00.00'  # v1.6：击败比率（%）两位整数 + 两位小数
        date_fmt = 'yyyy-mm-dd'

        # 表头行（第 1 行）
        for j, col in enumerate(df.columns, start=1):
            cell = ws.cell(row=1, column=j, value=str(col))
            cell.font = header_font
            cell.fill = header_fill

        # 列格式定位（击败比率 00.00；评分列 0.00；日期列 yyyy-mm-dd）
        # v1.6：击败比率列（中文名含 击败比率/跑赢比率 或带（%）后缀）优先于评分列判定
        #   （评分组合字段如"收益预测模型评分同类跑赢比率（%）"同时含"评分"关键词）
        beat_cols = {
            j for j, col in enumerate(df.columns, start=1)
            if is_beat_rate_cn_column(str(col))
        }
        score_cols = {
            j for j, col in enumerate(df.columns, start=1)
            if j not in beat_cols and is_score_field(str(col))
        }
        date_cols = {
            j for j, col in enumerate(df.columns, start=1)
            if col in DATE_FIELDS_CN
        }

        # 数据行
        for i, row in enumerate(df.itertuples(index=False), start=2):
            for j, val in enumerate(row, start=1):
                cell = ws.cell(row=i, column=j, value=val)
                if j in beat_cols and isinstance(val, (int, float)):
                    cell.number_format = beat_fmt
                elif j in score_cols and isinstance(val, (int, float)):
                    cell.number_format = score_fmt
                elif j in date_cols and isinstance(val, _dt):
                    cell.number_format = date_fmt

        return wb
    except Exception:
        return None


def _default_logger():
    """默认 logger（标准输出）"""
    import logging
    logger = logging.getLogger('daily_evaluation')
    if not logger.handlers:
        h = logging.StreamHandler(sys.stdout)
        h.setFormatter(logging.Formatter('[%(levelname)s] %(message)s'))
        logger.addHandler(h)
        logger.setLevel(logging.INFO)
    return logger


# ============================================================
# CLI 入口
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description='导出每日评价结果（当前最新）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
可用目录（逗号分隔）: {', '.join(ALL_CATEGORIES)}
默认目录: {', '.join(DEFAULT_CATEGORIES)}

评分组合（v1.4，强制选择 ≥1，逗号分隔支持多选，§4.7）:
{', '.join(SCORE_PAIR_ORDER)}

辅助业务小类（v1.4，可选，当前辅助清单之一，逗号分隔支持多选，§4.8）:
{', '.join(AUXILIARY_SUB_CATEGORIES)}

业务大类（v1.3 兼容，按当前 BUSINESS_CATEGORIES 生成，逗号分隔，可选）:
{', '.join(BUSINESS_CATEGORIES)}
        """,
    )
    parser.add_argument(
        '--categories', type=str, default=None,
        help='业务目录，逗号分隔（默认: 基础信息+评价评分+业绩指标+预测数据）',
    )
    parser.add_argument(
        '--product-status', type=str, default='存续',
        help='产品状态过滤（默认: 存续，留空不过滤）',
    )
    parser.add_argument(
        '--institution-type', type=str, default=None,
        help='机构类型过滤（默认: 不过滤，如 "国有行理财子"）',
    )
    parser.add_argument(
        '--output-dir', type=str, default='./exports/daily_evaluation',
        help='输出目录',
    )
    parser.add_argument(
        '--output-prefix', type=str, default='每日评价结果',
        help='文件名前缀',
    )
    parser.add_argument(
        '--max-results', type=int, default=None,
        help='最大结果数（用于测试，默认: 全量）',
    )
    parser.add_argument(
        '--score-pair', type=str, default=None,
        help='评分组合，逗号分隔（v1.4 强制选择 ≥1：收益评分+收益评分击败 / 风险评分+风险评分击败 / 综合评分+综合评分击败）',
    )
    parser.add_argument(
        '--sub-category', type=str, default=None,
        help='辅助业务小类，逗号分隔（v1.4，可选，当前辅助清单之一，支持多选或不选）',
    )
    parser.add_argument(
        '--business-category', type=str, default=None,
        help='业务大类，逗号分隔（v1.3 兼容，按当前 BUSINESS_CATEGORIES 生成，可选）',
    )
    parser.add_argument(
        '--business-topic', type=str, default=None,
        help='业务主题，逗号分隔（v1.3 兼容，旧主题名自动解析为业务小类，可选）',
    )
    parser.add_argument(
        '--log-level', type=str, default='INFO',
        choices=['DEBUG', 'INFO', 'WARN', 'ERROR'],
    )
    args = parser.parse_args()

    # 解析目录
    categories = parse_categories_arg(args.categories)

    # v1.4：解析评分组合（强制，与辅助业务小类配合）
    score_pairs = parse_business_arg(args.score_pair, SCORE_PAIR_ORDER, '评分组合')
    sub_categories = parse_business_arg(args.sub_category, BUSINESS_SUB_CATEGORIES, '业务小类')
    # v1.3 兼容：解析业务分类（--business-category/--business-topic，可选）
    business_categories = parse_business_arg(args.business_category, BUSINESS_CATEGORIES, '业务大类')
    business_topics = parse_business_arg(args.business_topic, BUSINESS_TOPICS, '业务主题')

    # 配置日志
    import logging
    logger = logging.getLogger('daily_evaluation')
    logger.setLevel(getattr(logging, args.log_level))

    # 执行
    result_path = export_daily_evaluation(
        categories=categories,
        product_status=args.product_status,
        institution_type=args.institution_type,
        output_dir=args.output_dir,
        output_prefix=args.output_prefix,
        max_results=args.max_results,
        business_categories=business_categories,
        business_topics=business_topics,
        score_pairs=score_pairs,
        sub_categories=sub_categories,
        logger=logger,
    )

    if result_path:
        print(f'\n导出成功: {result_path}')
    else:
        print('\n导出失败')
        sys.exit(1)


if __name__ == '__main__':
    main()
