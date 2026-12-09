# -*- coding: utf-8 -*-
"""
daily_evaluation - _exec_daily_evaluation 业务适配器（v2.4 架构）

业务适配器独立存放于 scripts/batch/adapters/（规范：任务代码分离策略）。
本模块仅包含「每日评价结果」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

适配器注册：
    本模块需在 scripts/batch/task_router.py 的 _ADAPTER_MODULE_MAP 中新增：
        '_exec_daily_evaluation': 'daily_evaluation'
    并在 TASK_CATEGORY_MAP 中新增：
        '每日评价结果': ('_exec_daily_evaluation', '每日评价结果导出')
"""

import importlib.util
import os
import sys
from typing import Dict

from task_router import (
    TaskResult,
    resolve_output_dir,
    make_timestamp,
    _resolve_export_name,
    scan_excel_stats,
    find_check_file,
)

# 统一引导：通过 kb_path 收敛 scripts/ 依赖
# （适配器位于 scripts/batch/adapters/，距 scripts/kb_path.py 两级）
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_THIS_DIR, '..', '..', 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402,F401

# 业务主题模块（模块顶部导入，便于辅助函数复用）
import daily_evaluation_fields as _fields  # noqa: E402
import daily_evaluation_utils as _utils  # noqa: E402


def _exec_daily_evaluation(task: Dict, logger=None) -> TaskResult:
    """每日评价结果适配器

    从 MySQL 基础库导出存续产品全集，与 Elasticsearch 评价数据库匹配（v1.2）。
    用户可在任务内容中通过 --categories 指定业务目录。

    任务内容示例：
        "导出每日评价结果，包括基础信息、评价评分、业绩指标"
    """
    content = task.get('任务内容', '')

    # 从任务内容解析业务目录
    categories = _parse_categories_from_content(content)

    # v1.4：解析评分组合（强制，§4.7.1）与辅助业务小类（§4.8.1）
    #   优先级：任务内容显式参数 > 关键词匹配 > 确认项记录
    score_pairs = _parse_score_pairs_from_content(content)
    sub_categories = _parse_sub_categories_from_content(content)
    sub_category_fields = None  # 指定字段选项（§4.8.2 选项二）：由主 agent 交互确认后回填

    # v1.3 兼容：解析业务分类（业务大类 / 业务主题，可选）
    business_categories = _parse_business_from_content(content, _fields.BUSINESS_CATEGORIES, '业务大类')
    business_topics = _parse_business_from_content(content, _fields.BUSINESS_TOPICS, '业务主题')

    # 解析产品状态 / 机构类型（可选）
    product_status = _extract_kw(content, '产品状态', default='存续')
    institution_type = _extract_kw(content, '机构类型', default=None)

    # 解析任务内容中的统计日期（YYYY年M月D日 / YYYY-MM-DD），用于检查报告上下文
    target_date = _extract_date(content)

    # v1.2：读取确认项（评分结果范围 / 机构范围）—— 二次问题分析报告问题 2/6
    score_scope = 'all'
    org_name = None
    org_type = institution_type
    try:
        from confirmation_status import get_records as _get_conf_records
        _records = _get_conf_records()

        def _get_value(name, default=''):
            rec = _records.get(name)
            if rec and getattr(rec, 'value', None):
                return str(rec.value).strip()
            return default

        # 评分结果范围确认项 -> score_scope（内容语义解析，不依赖选项序号）
        _score_scope_value = _get_value('评分结果范围', '')
        if '收益' in _score_scope_value and '风险' not in _score_scope_value and '综合' not in _score_scope_value:
            score_scope = 'return'
        elif '风险' in _score_scope_value and '收益' not in _score_scope_value:
            score_scope = 'risk'
        elif '综合' in _score_scope_value and '收益' not in _score_scope_value and '风险' not in _score_scope_value:
            score_scope = 'comprehensive'
        else:
            score_scope = 'all'

        # 机构范围确认项 -> org_name / org_type（v1.3 修复）
        #   值若为机构类型词（如"理财公司"，对齐 task_router.ORG_TYPE_KEYWORDS）→ org_type；
        #   否则视为具体机构名 → org_name。
        _org_scope_value = _get_value('机构范围', '')
        if _org_scope_value and '全市场' not in _org_scope_value and '全部' not in _org_scope_value:
            _is_org_type = False
            try:
                from task_router import ORG_TYPE_KEYWORDS
                for _t in ORG_TYPE_KEYWORDS:
                    if _org_scope_value == _t:
                        _is_org_type = True
                        org_type = _t
                        break
            except Exception:
                pass
            if not _is_org_type:
                org_name = _org_scope_value

        # v1.4：从确认项记录兜底评分组合 / 业务小类（任务内容未显式指定时）
        if not score_pairs:
            _sp = _get_value('评分组合（强制选择）', '')
            if _sp:
                score_pairs = [
                    p for p in _fields.SCORE_PAIR_ORDER if p in _sp
                ]
        if not sub_categories:
            _sc = _get_value('业务小类（辅助选择）', '')
            if _sc:
                sub_categories = [
                    s for s in _fields.BUSINESS_SUB_CATEGORIES if s in _sc
                ]
        # v1.3 兼容：从确认项记录兜底业务分类（任务内容未显式指定时）
        if not business_categories:
            _bc = _get_value('业务大类', '')
            if _bc:
                business_categories = [
                    c for c in _fields.BUSINESS_CATEGORIES
                    if c in _bc and '（未关联）' != c
                ]
        if not business_topics:
            _bt = _get_value('业务主题', '')
            if _bt:
                business_topics = [
                    t for t in _fields.BUSINESS_TOPICS
                    if t in _bt
                ]

        # 业务字段筛选（投资性质/风险等级等，如 纯固收类）：
        #   优先级：task['field_filters'] 直传 > 任务内容解析 > 确认项"业务字段筛选"记录
        field_filters = task.get('field_filters') or {}
        if not field_filters:
            try:
                from task_router import safe_parse_field_filters
                field_filters, _amb = safe_parse_field_filters(content)
                field_filters = field_filters or {}
            except Exception:
                field_filters = {}
        if not field_filters:
            _ff = _get_value('业务字段筛选', '')
            if _ff:
                # 解析 "字段名=值" / "字段名=值1,值2" 形式
                field_filters = _parse_field_filters_text(_ff)
        if field_filters and logger:
            logger.info(f'[每日评价结果] 业务字段筛选: {field_filters}')
    except Exception:
        pass

    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
    timestamp = make_timestamp()
    # 修正：与 balance.py 一致，export_name 取确认项/任务主题解析出的纯前缀（不含 .xlsx）
    export_name = _resolve_export_name(task)

    if logger:
        logger.info(
            f'[每日评价结果] 目录={categories}, 产品状态={product_status}, '
            f'统计日期={target_date or "无"}, 评分范围={score_scope}, 机构={org_name or "全市场"}, '
            f'评分组合={score_pairs or "无"}, 业务小类={sub_categories or "无"}, '
            f'业务大类={business_categories or "无"}, 字段筛选={field_filters or "无"}'
        )

    # 调用 export_daily_evaluation 主流程
    # v1.1 修复（错误分析报告问题 1）：透传 task 用于概览"用户原始需求"模块，
    #   使批量执行模式的概览能完整记录任务分类/任务内容/导出路径
    # v1.2：透传 score_scope / org_name / org_type（二次问题分析报告问题 2/6）
    #   v1.3 修复：机构类型（如"理财公司"）必须经 org_type 透传，否则按全市场处理
    # v1.4：透传 score_pairs / sub_categories / sub_category_fields（§4.7.1 评分组合强制选择 + §4.8 辅助选择）
    # 业务字段筛选（投资性质二级=纯固收类等）：透传 field_filters 到 MySQL 主链路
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
        logger.info(f'[每日评价结果] 指定产品白名单: {len(sub_id_whitelist)} 个子产品')

    from export_daily_evaluation import export_daily_evaluation
    result_path = export_daily_evaluation(
        categories=categories,
        product_status=product_status,
        institution_type=institution_type,
        output_dir=output_dir,
        output_prefix=export_name,
        target_date=target_date,
        logger=logger,
        task=task,
        score_scope=score_scope,
        org_name=org_name,
        org_type=org_type,
        business_categories=business_categories,
        business_topics=business_topics,
        score_pairs=score_pairs,
        sub_categories=sub_categories,
        sub_category_fields=sub_category_fields,
        field_filters=field_filters,
        sub_id_whitelist=sub_id_whitelist,
    )

    if not result_path:
        return TaskResult()

    export_file = result_path if os.path.exists(result_path) else None
    row_count, sheet_count = scan_excel_stats(export_file) if export_file else (0, 0)
    # 与 basic_info/balance 等适配器一致：传入 check_filename 供 find_check_file 精确/模糊匹配
    check_filename = f'{export_name}_检查_{timestamp}.md'
    check_file = find_check_file(
        os.path.dirname(export_file) if export_file else output_dir,
        check_filename,
    )

    return TaskResult(
        export_file=export_file,
        check_file=check_file,
        product_count=row_count,
        row_count=row_count,
        sheet_count=sheet_count,
    )


# ============================================================
# 文本解析辅助
# ============================================================

_CATEGORY_KEYWORDS = {
    '基础信息': 'main',
    '产品基础': 'main',
    '业绩': 'performance',
    '业绩指标': 'performance',
    '回撤': 'drawdown_detail',
    '回撤明细': 'drawdown_detail',
    '同类对比': 'peer',
    '对比': 'peer',
    '评分': 'score',
    '评价评分': 'score',
    '预测': 'prediction',
    '预测数据': 'prediction',
    '资产配置': 'asset',
    '交易规则': 'trade',
    '费用': 'fee',
    '费率': 'fee',
    '投资经理': 'manager',
}


def _extract_date(content):
    """从任务内容解析统计日期（YYYY年M月D日 / YYYY-MM-DD），失败返回 None"""
    import re
    if not content:
        return None
    m = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', content)
    if m:
        return f'{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}'
    m = re.search(r'(\d{4}-\d{2}-\d{2})', content)
    if m:
        return m.group(1)
    return None


def _parse_categories_from_content(content):
    """从任务内容解析业务目录

    解析规则：
      1. 显式 --categories xxx,yyy 优先
      2. 关键词命中（如"包括基础信息、评价评分"）
      3. 默认 DEFAULT_CATEGORIES
    """
    if not content:
        return list(_fields.DEFAULT_CATEGORIES)

    # 1. 显式参数
    if '--categories' in content:
        after = content.split('--categories', 1)[1].strip()
        first_token = after.split()[0] if after else ''
        cats = [c.strip() for c in first_token.split(',') if c.strip()]
        valid = [c for c in cats if c in _fields.ALL_CATEGORIES]
        if valid:
            if 'main' not in valid:
                valid = ['main'] + valid
            return valid

    # 2. 关键词匹配
    matched = []
    for kw, short in _CATEGORY_KEYWORDS.items():
        if kw in content and short not in matched:
            matched.append(short)
    if matched:
        if 'main' not in matched:
            matched = ['main'] + matched
        return matched

    # 3. 默认
    return list(_fields.DEFAULT_CATEGORIES)


def _parse_business_from_content(content, business_list, label):
    """从任务内容解析业务分类（v1.3，§4.6.1）

    解析规则（按优先级）：
      1. 显式参数：--business-category x,y / --business-topic x,y（逗号分隔，名称精确匹配）
      2. 关键词：任务内容中出现业务大类/业务主题名称（与合法列表精确匹配）
      3. 未命中返回空列表（由确认项记录兜底 / export 强制校验阻断）

    Args:
        content: 任务内容
        business_list: 合法取值列表（BUSINESS_CATEGORIES / BUSINESS_TOPICS）
        label: 参数名（用于日志）

    Returns:
        list[str]: 解析出的业务分类列表（未命中返回空列表）
    """
    if not content:
        return []

    # 1. 显式参数
    arg_key = '--business-category' if label == '业务大类' else '--business-topic'
    if arg_key in content:
        after = content.split(arg_key, 1)[1].strip()
        first_token = after.split()[0] if after else ''
        hits = [c.strip() for c in first_token.split(',') if c.strip()]
        valid = [h for h in hits if h in business_list]
        if valid:
            return valid

    # 2. 关键词精确匹配（名称出现即命中）
    matched = []
    for b in business_list:
        if b in content and b not in matched:
            matched.append(b)
    return matched


def _parse_score_pairs_from_content(content):
    """从任务内容解析评分组合（v1.4，§4.7.1 强制选择）

    解析规则（按优先级）：
      1. 显式参数：--score-pair x,y（逗号分隔，名称精确匹配 SCORE_PAIR_ORDER）
      2. 关键词：任务内容中出现评分组合名（精确匹配）或"收益评分+收益评分击败"等名称；
         也支持"收益评分""评分击败"等关键词组合识别
      3. 未命中返回空列表（由确认项记录兜底 / export 强制校验阻断）

    Args:
        content: 任务内容

    Returns:
        list[str]: 解析出的评分组合列表（按 SCORE_PAIR_ORDER 顺序，未命中返回空列表）
    """
    if not content:
        return []

    # 1. 显式参数
    if '--score-pair' in content:
        after = content.split('--score-pair', 1)[1].strip()
        first_token = after.split()[0] if after else ''
        hits = [c.strip() for c in first_token.split(',') if c.strip()]
        valid = [h for h in hits if h in _fields.SCORE_PAIR_ORDER]
        if valid:
            return valid

    # 2. 关键词（评分组合名精确出现）
    matched = []
    for p in _fields.SCORE_PAIR_ORDER:
        if p in content and p not in matched:
            matched.append(p)
    if matched:
        return matched

    # 3. 关键词组合识别：如"收益评分、评分击败" → 收益评分+收益评分击败
    for p in _fields.SCORE_PAIR_ORDER:
        _a, _b = _fields.SCORE_PAIR_SUB_CATEGORIES.get(p, (p, ''))
        if _a and _b and _a in content and _b in content:
            matched.append(p)
    return matched


def _parse_sub_categories_from_content(content):
    """从任务内容解析辅助业务小类（v1.4，§4.8.1）

    解析规则（按优先级）：
      1. 显式参数：--sub-category x,y（逗号分隔，名称精确匹配 BUSINESS_SUB_CATEGORIES）
      2. 关键词精确匹配：任务内容中出现业务小类名
      3. 关键词模糊匹配：match_sub_categories_by_keywords（字段名部分匹配 + 语义关联），
         命中则返回该业务小类（全字段模式；指定字段选项由主 agent 交互确认后经
         sub_category_fields 回填）
      4. 未命中返回空列表（用户可不选辅助业务小类）

    Args:
        content: 任务内容

    Returns:
        list[str]: 解析出的业务小类列表（未命中返回空列表）
    """
    if not content:
        return []

    # 1. 显式参数
    if '--sub-category' in content:
        after = content.split('--sub-category', 1)[1].strip()
        first_token = after.split()[0] if after else ''
        hits = [c.strip() for c in first_token.split(',') if c.strip()]
        valid = [h for h in hits if h in _fields.BUSINESS_SUB_CATEGORIES]
        if valid:
            return valid

    # 2. 关键词精确匹配（业务小类名出现即命中）
    matched = []
    for s in _fields.BUSINESS_SUB_CATEGORIES:
        if s in content and s not in matched:
            matched.append(s)
    if matched:
        return matched

    # 3. 关键词模糊匹配（§4.8.2：字段名部分匹配 + 业务小类名语义关联）
    fuzzy = _fields.match_sub_categories_by_keywords(content)
    return [s for s in fuzzy if s not in matched]


def _extract_kw(content, key, default=None):
    """从文本中提取 'key=值' 或 'key：值' 形式的参数"""
    if not content:
        return default
    for sep in ('=', '：', ':'):
        marker = key + sep
        if marker in content:
            value = content.split(marker, 1)[1].strip().split()[0]
            if value:
                return value
    return default


def _parse_field_filters_text(text):
    """解析 "字段名=值" / "字段名=值1,值2" / "字段名：值" 形式为 field_filters 字典

    例："投资性质二级=纯固收类" → {'投资性质二级': ['纯固收类']}
         "风险等级=1,2"         → {'风险等级': ['1', '2']}

    Args:
        text: 确认项"业务字段筛选"记录值

    Returns:
        dict: {中文字段名: [值列表]}；无法解析时返回空 dict
    """
    import re
    filters = {}
    if not text:
        return filters
    for part in text.replace('；', ';').replace('，', ',').split(';'):
        part = part.strip()
        if not part:
            continue
        m = re.match(r'^(.+?)[=:：](.+)$', part)
        if not m:
            continue
        field = m.group(1).strip()
        values = [v.strip() for v in m.group(2).split(',') if v.strip()]
        if field and values:
            filters[field] = values
    return filters
