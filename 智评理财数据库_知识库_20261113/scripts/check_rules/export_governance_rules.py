#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_governance_rules - 导出治理类检查规则

版本: v1.6
创建日期: 2026-09-10
最后更新: 2026-09-23（v1.6：R082 判定口径修正——多指标族分块布局下，"统计日期列"只须位于**本族**指标之前，
          故改为"指标列之前不存在任何统计日期列才记异常"；修复 收益率统计日期→收益率→最大回撤统计日期→最大回撤
          这类多族布局的误报。v1.5：回撤开始/结束/修复日期属数据日期，不再判为统计日期列）

规则清单：
  R080 导出源表有效数据限制检查
       （导出链路实际执行过的 SQL 若引用 lh_ 底层表，全文须含 valid 限制，
         否则该底层表未加有效数据限制（规范 8）→ 记为异常）
  R081 导出内容用户确认来源检查
       （导出流程登记的各确认项来源须为「用户经 AskUserQuestion 主动确认」；
         batch/programmatic 等脚本确认视为异常，batch 在批量任务表场景豁免为提示）
  R082 统计日期与统计指标字段序检查
       （适用主题内，统计日期列须位于统计指标列之前，否则字段序错误 → 记为异常）
       注：v1.4（2026-09-22）修复误报——以「是否」开头的布尔标记列
       （是否为新增份额 / 是否初始份额 / 是否多份额 等）属基础信息字段，不判为统计指标列。
       注：v1.5（2026-09-23）修复误报——最大回撤开始/结束/修复日期为回撤发生/修复的"数据日期"，
       非统计日期列（统计日期列应含"统计日期"语义），不再参与字段序判定。
       注：v1.6（2026-09-23）修正判定口径——多指标族分块时统计日期列只须位于本族指标之前，
       改为"指标列之前不存在任何统计日期列才记异常"，修复多族布局误报。
  R083 在架代销起止日期空值处理检查（v1.1 新增）
       （在架/代销类导出 SQL 对代销起止日期做比较时须带 IS NULL 保护，
         否则 NULL（无起止日期=长期有效）记录会被三值逻辑丢弃 → 记为异常）
  R084 在架证据来源统一门禁一致性检查（v1.2 新增）
       （对代销表做"在架/时点有效"筛选的 SQL，须保证任务已通过「在架证据来源」
         统一确认门禁（source='user'，取值 代销表/货架表/其他），杜绝静默假定数据源，
         是对 K3「统一在架判定」的强制落地 → 记为异常）
  R095 导出源表表白名单合规检查（v1.3 新增）
       （导出链路实际执行过的 SQL 所引用的表，须全部落在《MySQL_表清单》白名单内；
         引用白名单外的表——典型如按"表名相似度"误选的库内中间表
         `middle_latest_max_drawdown`（正确表为 `lh_dc_wealth_max_drawdown_{年份}`）——
         一律记为异常，是对"不许在库里随便找表"的强制落地 → 记为异常）

依据：
  - 《数据提取规范》规范 8：底层表查询须加 valid=1 有效数据限制
  - 《数据提取规范》规范 40.3：代销/在架起止日期空值语义（NULL=长期有效）
  - 《数据提取规范》规范 40.4：在架判定全局口径（统一判定，K3）
  - 《数据提取规范》规范 48：表白名单与范围外表强制确认
  - confirmation_status 确认来源口径（user/default/batch/programmatic）
  - 每日评价结果 / 指标计算 / 规模数据 / 净值数据 字段序要求
"""

__version__ = '1.6.0'

import re
from typing import Dict, List

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

# 确认来源口径（复用 confirmation_status 权威常量，避免双份维护漂移）
# 运行环境经 kb_path 统一引导，scripts/ 必在 sys.path 上，可安全直接导入。
from confirmation_status import (
    get_records,
    CONFIRM_SOURCE_USER,
    CONFIRM_SOURCE_DEFAULT,
    CONFIRM_SOURCE_BATCH,
    CONFIRM_SOURCE_PROGRAMMATIC,
)

# 表白名单（规范 48）运行时权威：复用 table_whitelist，避免双份维护
from table_whitelist import find_out_of_scope_tables, get_whitelist_info


# ============================================================
# R080 导出源表有效数据限制检查
# ============================================================

# 匹配 FROM / JOIN 后的表名（含 schema.table 形式）
_SQL_TABLE_RE = re.compile(r'\b(?:FROM|JOIN)\s+([A-Za-z0-9_\.]+)', re.IGNORECASE)
# 认定为底层数据表的表名前缀（仅对 lh_ 前缀表做有效数据限制检查）
_LH_TABLE_PREFIX = 'lh_'


def _extract_source_tables(sql: str) -> List[str]:
    """从单条 SQL 中提取 FROM/JOIN 后的 lh_ 底层表名（去重，保持首次出现顺序）。

    过滤规则：
      - 仅保留以 ``lh_`` 开头的标识符（非底层表如派生表别名一律忽略）；
      - 派生表（``FROM (subquery) alias``）不会匹配到标识符，天然被排除。
    """
    tables: List[str] = []
    seen = set()
    for m in _SQL_TABLE_RE.finditer(sql or ''):
        name = m.group(1)
        if not name.lower().startswith(_LH_TABLE_PREFIX):
            continue
        if name in seen:
            continue
        seen.add(name)
        tables.append(name)
    return tables


@register_check_rule(
    rule_id='R080',
    name='导出源表有效数据限制检查',
    description=('导出链路实际执行过的 SQL 若引用 lh_ 底层表，'
                 '全文须包含 valid 有效数据限制，否则该底层表未加 valid=1 限制（规范 8）'),
    severity='critical',
    category='compliance',
)
def check_export_source_valid_limit(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """导出源表有效数据限制检查（R080，规范 8）

    数据来源（按优先级）：
      ① context.source_sqls（本次导出实际执行过的 SQL 列表）
      ② context.product_scope['source_sqls']

    判定口径：
      - 对每条 SQL 提取 FROM/JOIN 后的 lh_ 底层表；
      - 若该条 SQL 全文（大小写不敏感）不含 ``valid`` → 其命中的每个底层表记为异常；
      - source_sqls 为空 → 不适用（passed=True, is_skipped=True）。
    """
    result = CheckResult(
        rule_id='R080',
        rule_name='导出源表有效数据限制检查',
        severity='critical',
        category='compliance',
    )

    source_sqls = getattr(context, 'source_sqls', None)
    if not source_sqls:
        scope = getattr(context, 'product_scope', None) or {}
        source_sqls = scope.get('source_sqls') or []
    source_sqls = [s for s in source_sqls if isinstance(s, str) and s.strip()]

    if not source_sqls:
        result.passed = True
        result.is_skipped = True
        result.summary = {
            'message': '未获取到导出 SQL 上下文（source_sqls 为空），本规则不适用',
            'not_applicable': True,
        }
        return result

    anomalies: List[AnomalyRecord] = []
    all_tables: List[str] = []
    seen_tables = set()
    missing_valid_tables: List[str] = []

    for sql in source_sqls:
        tables = _extract_source_tables(sql)
        for t in tables:
            if t not in seen_tables:
                seen_tables.add(t)
                all_tables.append(t)
        # 该条 SQL 全文不含 valid → 命中的底层表均未加有效数据限制
        if 'valid' in sql.lower():
            continue
        for t in tables:
            if t not in missing_valid_tables:
                missing_valid_tables.append(t)
            anomalies.append(AnomalyRecord(
                anomaly_field=t,
                original_value='',
                expected_value='SQL 须包含 valid = 1 有效数据限制',
                anomaly_reason=f'底层表「{t}」查询未加 valid=1 限制（规范 8）',
                rule_id='R080',
                severity='critical',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'sql_count': len(source_sqls),
        'tables_checked': len(all_tables),
        'missing_valid_tables': missing_valid_tables,
        'anomaly_count': len(anomalies),
        'remediation': '发现未加 valid=1 的底层表，须按规范 8 修正导出代码后重新生成数据',
    }
    return result


# ============================================================
# R081 导出内容用户确认来源检查
# ============================================================

# 批量任务表场景识别：export_source 转小写后含 'batch' 即视为批量场景
_BATCH_SCENE_TOKEN = 'batch'


@register_check_rule(
    rule_id='R081',
    name='导出内容用户确认来源检查',
    description=('导出流程登记的各确认项来源须为「用户经 AskUserQuestion 主动确认」；'
                 'batch/programmatic 等脚本确认视为异常（batch 在批量任务表场景豁免为提示）'),
    severity='critical',
    category='compliance',
)
def check_confirmation_source(df: pd.DataFrame, context: CheckContext) -> CheckResult:
    """导出内容用户确认来源检查（R081）

    判定口径（conformation_status.ConfirmationRecord.source）：
      - user         → 用户主动确认（合规）
      - default      → 用户显式选择「采用默认值」（合规，但计入 default_items 提示）
      - programmatic → 程序化裸注册（一律判异常）
      - batch        → 脚本/批量预置；批量任务表场景（export_source 含 batch）豁免为提示，
                       其余场景判异常

    records 为空 → 不适用（passed=True, is_skipped=True）。
    """
    result = CheckResult(
        rule_id='R081',
        rule_name='导出内容用户确认来源检查',
        severity='critical',
        category='compliance',
    )

    records = get_records()
    if not records:
        result.passed = True
        result.is_skipped = True
        result.summary = {
            'message': '当前进程无确认记录（confirmation_status 为空），本规则不适用',
            'not_applicable': True,
        }
        return result

    scope = getattr(context, 'product_scope', None) or {}
    export_source = str(scope.get('export_source', '') or '').lower()
    is_batch_scene = _BATCH_SCENE_TOKEN in export_source

    anomalies: List[AnomalyRecord] = []
    sources: Dict[str, int] = {}
    non_user_items: List[str] = []
    default_items: List[str] = []
    batch_exempt_items: List[str] = []

    for item_name, rec in records.items():
        source = getattr(rec, 'source', '') or ''
        sources[source] = sources.get(source, 0) + 1

        if source == CONFIRM_SOURCE_USER:
            continue
        if source == CONFIRM_SOURCE_DEFAULT:
            default_items.append(item_name)
            continue
        if source == CONFIRM_SOURCE_BATCH and is_batch_scene:
            # 批量任务表场景：batch 确认为合法预置，豁免为提示
            batch_exempt_items.append(item_name)
            continue

        # programmatic 一律异常；batch 在非批量场景异常
        non_user_items.append(item_name)
        anomalies.append(AnomalyRecord(
            anomaly_field=item_name,
            original_value=source,
            expected_value='user（用户经 AskUserQuestion 主动确认）',
            anomaly_reason=(
                f'确认项「{item_name}」来源为 {source}（脚本/程序化确认），'
                f'非用户确认，需用户确认后重新执行导出'
            ),
            rule_id='R081',
            severity='critical',
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_records': len(records),
        'sources': sources,
        'non_user_items': non_user_items,
        'default_items': default_items,
        'batch_exempt_items': batch_exempt_items,
        'anomaly_count': len(anomalies),
        'remediation': '存在非用户确认的确认项，需用户逐项确认后重新执行导出',
    }
    return result


# ============================================================
# R082 统计日期与统计指标字段序检查
# ============================================================

# 适用主题白名单（task_category）；模块级常量，便于后续扩展
ORDER_CHECK_TASK_CATEGORIES = {'每日评价结果', '指标计算', '规模数据', '净值数据'}

# task_category 缺失时的 export_source 子串兜底匹配关键词
ORDER_CHECK_EXPORT_SOURCE_HINTS = (
    'daily_evaluation', 'net_value_metric', 'balance', 'net_value',
)

# 统计指标列关键词
_INDICATOR_KEYWORDS = (
    '收益率', '年化', '回撤', '波动率', '夏普', '索提诺', '卡玛',
    '信息比率', '跟踪误差', '贝塔', '偏度', '峰度', '评分', '排名',
    '击败', '规模', '份额', '净值', '万份收益',
)
_INDICATOR_RE = re.compile('|'.join(_INDICATOR_KEYWORDS))


# 最大回撤发生/修复日期（回撤数据日期，非统计日期列）——v1.5
#   「{窗口}最大回撤开始日期 / 结束日期 / 修复日期」记录回撤发生/结束/修复的日期，
#   属"数据日期"而非"统计日期列"，不参与"统计日期列须在指标列之前"的字段序判定。
_DRAWDOWN_TIME_DATE_RE = re.compile(r'最大回撤(开始|结束|修复)日期')


def _is_date_column(col) -> bool:
    """列名是否为统计日期列（含「日期」，或含 date，大小写不敏感）"""
    name = str(col)
    # R082 误报修复（2026-09-23，v1.5）：回撤开始/结束/修复日期为数据日期，非统计日期列
    if _DRAWDOWN_TIME_DATE_RE.search(name):
        return False
    return ('日期' in name) or ('date' in name.lower())


def _is_indicator_column(col) -> bool:
    """列名是否为统计指标列（命中指标关键词且不含日期语义）"""
    name = str(col)
    if _is_date_column(col):
        return False
    # R082 误报修复（2026-09-22）：布尔标记列（以「是否」开头）非统计指标，
    #   如「是否为新增份额 / 是否初始份额 / 是否多份额 / 是否超过业绩比较基准…」
    #   否则会因列名含「份额」等关键词被误判为指标列（属基础信息字段）。
    if name.strip().startswith('是否'):
        return False
    return bool(_INDICATOR_RE.search(name))


def _is_order_check_applicable(context: CheckContext) -> bool:
    """判断当前任务是否属于字段序检查适用主题"""
    scope = getattr(context, 'product_scope', None) or {}
    task_category = str(scope.get('task_category', '') or '').strip()
    if task_category in ORDER_CHECK_TASK_CATEGORIES:
        return True
    export_source = str(scope.get('export_source', '') or '').lower()
    return any(hint in export_source for hint in ORDER_CHECK_EXPORT_SOURCE_HINTS)


@register_check_rule(
    rule_id='R082',
    name='统计日期与统计指标字段序检查',
    description=('适用主题内统计指标列之前须存在统计日期列，'
                 '指标列之前不存在统计日期列即字段序错误（多族分块按各族统计日期判断）'),
    severity='critical',
    category='format',
)
def check_date_before_indicator_order(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """统计日期与统计指标字段序检查（R082）

    适用主题（task_category 白名单 / export_source 子串兜底）：
      每日评价结果 / 指标计算 / 规模数据 / 净值数据

    判定口径：
      - 日期列 = 列名含「日期」或 date（大小写不敏感）；
      - 指标列 = 列名命中指标关键词且不含日期语义；
      - 对每个指标列 index i，若其**之前不存在任何统计日期列**（∄ d < i）
        → 记为异常（v1.6：按"指标列须有统计日期列在前"判定，兼容
        收益率统计日期→收益率→最大回撤统计日期→最大回撤 这类多指标族分块布局）；
      - 非适用主题 / 无日期列或指标列 → 不适用（passed=True, is_skipped=True）。
    """
    result = CheckResult(
        rule_id='R082',
        rule_name='统计日期与统计指标字段序检查',
        severity='critical',
        category='format',
    )

    if not _is_order_check_applicable(context):
        result.passed = True
        result.is_skipped = True
        result.summary = {
            'message': '当前任务分类不在字段序检查适用主题内',
            'not_applicable': True,
        }
        return result

    columns = list(df.columns)
    date_indices = [(i, c) for i, c in enumerate(columns) if _is_date_column(c)]
    indicator_indices = [(i, c) for i, c in enumerate(columns) if _is_indicator_column(c)]

    if not date_indices or not indicator_indices:
        result.passed = True
        result.is_skipped = True
        result.summary = {
            'message': '导出结果不含统计日期列或统计指标列，本规则不适用',
            'not_applicable': True,
            'date_columns': [str(c) for _, c in date_indices],
            'indicator_columns': [str(c) for _, c in indicator_indices],
        }
        return result

    anomalies: List[AnomalyRecord] = []
    for i, ind_col in indicator_indices:
        # v1.6（2026-09-23）：多指标族分块时，"统计日期列"只须位于**本族**指标之前；
        #   故判定改为——指标列之前**不存在任何**统计日期列才记异常（原"任一后续日期列"
        #   在 收益率统计日期→收益率→最大回撤统计日期→最大回撤 这类多族布局下会误报）。
        if any(d < i for d, _ in date_indices):
            continue
        later_dates = [(d, c) for d, c in date_indices if d > i]
        tail = (f'（其后的统计日期列为「{later_dates[0][1]}」，列序 {later_dates[0][0]}）'
                if later_dates else '')
        anomalies.append(AnomalyRecord(
            anomaly_field=str(ind_col),
            original_value=f'列序 {i}',
            expected_value='统计日期列须位于统计指标列之前',
            anomaly_reason=(
                f'指标列「{ind_col}」之前不存在统计日期列{tail}，违反字段序要求'
            ),
            rule_id='R082',
            severity='critical',
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'date_columns': [str(c) for _, c in date_indices],
        'indicator_columns': [str(c) for _, c in indicator_indices],
        'violation_count': len(anomalies),
        'remediation': '统计日期未排在对应统计指标之前，须强制重新排序后重新导出结果',
    }
    return result


# ============================================================
# R083 在架代销起止日期空值处理检查
# ============================================================

# 代销机构表（规范 40.3 适用对象）
_AFFILIATE_TABLE = 'lh_dc_wealth_affiliate_agencies'
# 代销起止日期字段
_CONSIGNMENT_DATE_FIELDS = ('consignment_start_date', 'consignment_end_date')
# 日期比较运算符（字段名后紧跟比较符）
_DATE_COMPARATOR_RE = {
    f: re.compile(rf'\b{re.escape(f)}\b\s*(?:<=|>=|<>|!=|<|>|=)', re.IGNORECASE)
    for f in _CONSIGNMENT_DATE_FIELDS
}
# IS NULL 空值保护
_NULL_GUARD_RE = {
    f: re.compile(rf'\b{re.escape(f)}\b\s+IS\s+NULL', re.IGNORECASE)
    for f in _CONSIGNMENT_DATE_FIELDS
}


def _get_source_sqls(context: CheckContext) -> List[str]:
    """从上下文取导出链路实际执行过的 SQL（与 R080 同源，含 product_scope 回退）"""
    source_sqls = getattr(context, 'source_sqls', None)
    if not source_sqls:
        scope = getattr(context, 'product_scope', None) or {}
        source_sqls = scope.get('source_sqls') or []
    return [s for s in source_sqls if isinstance(s, str) and s.strip()]


@register_check_rule(
    rule_id='R083',
    name='在架代销起止日期空值处理检查',
    description=('在架/代销类导出 SQL 对代销起止日期做比较时须带 IS NULL 保护，'
                 '否则 NULL（无起止日期=长期有效）记录会被 SQL 三值逻辑丢弃（规范 40.3）'),
    severity='critical',
    category='compliance',
)
def check_consignment_null_guard(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """在架代销起止日期空值处理检查（R083，规范 40.3）

    数据来源（同 R080）：
      ① context.source_sqls（本次导出实际执行过的 SQL 列表）
      ② context.product_scope['source_sqls']

    判定口径：
      - 仅对引用了代销表 lh_dc_wealth_affiliate_agencies 的 SQL 生效；
      - 若该 SQL 对 consignment_start_date / consignment_end_date 施加了日期比较
        （< / <= / > / >= / = / <> / !=），但该字段未配套 ``IS NULL`` 保护 → 记为异常；
      - 不含代销表，或 source_sqls 为空 → 不适用（passed=True, is_skipped=True）。
    """
    result = CheckResult(
        rule_id='R083',
        rule_name='在架代销起止日期空值处理检查',
        severity='critical',
        category='compliance',
    )

    source_sqls = _get_source_sqls(context)
    if not source_sqls:
        result.passed = True
        result.is_skipped = True
        result.summary = {
            'message': '未获取到导出 SQL 上下文（source_sqls 为空），本规则不适用',
            'not_applicable': True,
        }
        return result

    anomalies: List[AnomalyRecord] = []
    checked_sql_count = 0
    unguarded_fields: List[str] = []

    for sql in source_sqls:
        if _AFFILIATE_TABLE not in sql.lower():
            continue
        checked_sql_count += 1
        for field in _CONSIGNMENT_DATE_FIELDS:
            if not _DATE_COMPARATOR_RE[field].search(sql):
                continue
            if _NULL_GUARD_RE[field].search(sql):
                continue
            if field not in unguarded_fields:
                unguarded_fields.append(field)
            anomalies.append(AnomalyRecord(
                anomaly_field=field,
                original_value='',
                expected_value=f'{field} 比较须配套 IS NULL 保护',
                anomaly_reason=(
                    f'代销表字段「{field}」用于日期比较但未加 IS NULL 保护：'
                    f'空（NULL）起止日期表示长期有效，会被 SQL 三值逻辑丢弃（规范 40.3）'
                ),
                rule_id='R083',
                severity='critical',
            ))

    if checked_sql_count == 0:
        result.passed = True
        result.is_skipped = True
        result.summary = {
            'message': '导出 SQL 未涉及代销表（lh_dc_wealth_affiliate_agencies），本规则不适用',
            'not_applicable': True,
        }
        return result

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'affiliate_sql_count': checked_sql_count,
        'unguarded_fields': unguarded_fields,
        'anomaly_count': len(anomalies),
        'remediation': ('代销起止日期比较未带 IS NULL 保护，须改用 '
                        'purchase_utils.build_consignment_effective_condition 生成条件后重新生成数据'),
    }
    return result


# ============================================================
# R084 在架证据来源统一门禁一致性检查（K3：统一"在架"判定）
# ============================================================


@register_check_rule(
    rule_id='R084',
    name='在架证据来源统一门禁一致性检查',
    description=('对代销表做"在架/时点有效"筛选的导出 SQL，任务必须已通过「在架证据来源」'
                 '统一确认门禁（AskUserQuestion，source="user"，取值 代销表/货架表/其他）；'
                 '否则静默假定数据源（代销表 vs 货架表口径不统一）→ 记为异常（规范 40.4 / K3）'),
    severity='critical',
    category='compliance',
)
def check_in_shelf_source_unified_gate(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """在架证据来源统一门禁一致性检查（R084，规范 40.4 / K3）

    数据来源（同 R080/R083）：
      ① context.source_sqls（本次导出实际执行过的 SQL 列表）
      ② context.product_scope['source_sqls']

    判定口径：
      - 识别"在架判定"特征：SQL 引用代销表 lh_dc_wealth_affiliate_agencies，
        且对 consignment_start_date / consignment_end_date 施加日期比较；
      - 只要出现该类 SQL，就必须保证确认项「在架证据来源」已以 source='user' 登记
        （K2 门禁），否则说明本次在架判定未经统一入口 → 记为异常；
      - 确认项已登记但来源非 user（batch/programmatic/default）→ 记为异常（门禁只认 user）；
      - 确认值无法被 parse_on_shelf_source 识别（非法取值）→ 记为异常；
      - 无在架判定 SQL，或 source_sqls 为空 → 不适用（passed=True, is_skipped=True）。
    """
    result = CheckResult(
        rule_id='R084',
        rule_name='在架证据来源统一门禁一致性检查',
        severity='critical',
        category='compliance',
    )

    source_sqls = _get_source_sqls(context)
    if not source_sqls:
        result.passed = True
        result.is_skipped = True
        result.summary = {
            'message': '未获取到导出 SQL 上下文（source_sqls 为空），本规则不适用',
            'not_applicable': True,
        }
        return result

    # 识别"在架判定"SQL：引用代销表且对代销起止日期做比较
    in_shelf_sql_count = 0
    for sql in source_sqls:
        if _AFFILIATE_TABLE not in sql.lower():
            continue
        if any(_DATE_COMPARATOR_RE[field].search(sql) for field in _CONSIGNMENT_DATE_FIELDS):
            in_shelf_sql_count += 1

    if in_shelf_sql_count == 0:
        result.passed = True
        result.is_skipped = True
        result.summary = {
            'message': '导出 SQL 未对代销表做在架/时点有效筛选，本规则不适用',
            'not_applicable': True,
            'in_shelf_sql_count': in_shelf_sql_count,
        }
        return result

    from purchase_utils import CONFIRM_ITEM_ON_SHELF_SOURCE, parse_on_shelf_source

    anomalies: List[AnomalyRecord] = []
    record = get_records().get(CONFIRM_ITEM_ON_SHELF_SOURCE)
    confirmed = bool(record)
    source_of_record = getattr(record, 'source', None) if record else None
    value = getattr(record, 'value', '') if record else ''

    if not confirmed:
        anomalies.append(AnomalyRecord(
            anomaly_field=CONFIRM_ITEM_ON_SHELF_SOURCE,
            original_value='',
            expected_value='source="user" 的「在架证据来源」确认',
            anomaly_reason=(
                f'检测到 {in_shelf_sql_count} 条对代销表的在架/时点有效筛选 SQL，'
                f'但任务未通过「{CONFIRM_ITEM_ON_SHELF_SOURCE}」统一确认门禁：'
                f'在架判定未走统一入口，存在代销表/货架表口径静默假定风险（规范 40.4 / K3）'
            ),
            rule_id='R084',
            severity='critical',
        ))
    elif source_of_record != CONFIRM_SOURCE_USER:
        anomalies.append(AnomalyRecord(
            anomaly_field=CONFIRM_ITEM_ON_SHELF_SOURCE,
            original_value=str(source_of_record),
            expected_value=CONFIRM_SOURCE_USER,
            anomaly_reason=(
                f'「{CONFIRM_ITEM_ON_SHELF_SOURCE}」已登记但来源为 '
                f'"{source_of_record}"，须为用户主动确认 source="user"（K2 门禁只认 user）'
            ),
            rule_id='R084',
            severity='critical',
        ))
    else:
        # source='user'：进一步校验取值是否合法（parse_on_shelf_source 可识别）
        try:
            parse_on_shelf_source(value)
        except ValueError:
            anomalies.append(AnomalyRecord(
                anomaly_field=CONFIRM_ITEM_ON_SHELF_SOURCE,
                original_value=str(value),
                expected_value='代销表/货架表/其他 之一',
                anomaly_reason=f'「{CONFIRM_ITEM_ON_SHELF_SOURCE}」取值无法识别：{value!r}',
                rule_id='R084',
                severity='critical',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'in_shelf_sql_count': in_shelf_sql_count,
        'confirmed': confirmed,
        'confirmed_source': source_of_record,
        'confirmed_value': value if confirmed else '',
        'anomaly_count': len(anomalies),
        'remediation': (
            '在架判定须先通过「在架证据来源」统一确认门禁：在 user_confirmation_context 内 '
            '以 register_active_user_confirmed 登记（source="user"），并经 '
            'purchase_utils.require_on_shelf_source 校验一致后再生成在架数据'
        ),
    }
    return result


# ============================================================
# R095 导出源表表白名单合规检查（规范 48）
# ============================================================


def _get_approved_out_of_scope(context: CheckContext) -> List[str]:
    """取「经用户逐次确认放行」的范围外表清单（规范 48 放行口径留痕）。

    来源优先级：context.product_scope['approved_out_of_scope_tables']
              → context.approved_out_of_scope_tables
    """
    scope = getattr(context, 'product_scope', None) or {}
    raw = scope.get('approved_out_of_scope_tables')
    if raw is None:
        raw = getattr(context, 'approved_out_of_scope_tables', None)
    if raw is None:
        raw = []
    if isinstance(raw, str):
        raw = [raw]
    return [str(t).strip() for t in raw if str(t).strip()]


@register_check_rule(
    rule_id='R095',
    name='导出源表表白名单合规检查',
    description=('导出链路实际执行过的 SQL 所引用的表，须全部落在《MySQL_表清单》'
                 '白名单内；引用白名单外的表（如按表名相似度误选的库内中间表）'
                 '一律记为异常（规范 48）'),
    severity='critical',
    category='compliance',
)
def check_source_table_whitelist(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """导出源表表白名单合规检查（R095，规范 48）

    数据来源（同 R080/R083）：
      ① context.source_sqls（本次导出实际执行过的 SQL 列表）
      ② context.product_scope['source_sqls']

    判定口径：
      - 对每条 SQL 提取 FROM/JOIN/UPDATE/INTO 引用的表名（系统库 information_schema 等豁免）；
      - 表名不在《MySQL_表清单》白名单内（年份分表按具体年份展开判定）→ 记为异常；
      - product_scope['approved_out_of_scope_tables'] 中已登记的范围外表视为已确认放行；
      - source_sqls 为空 → 不适用（passed=True, is_skipped=True）。
    """
    result = CheckResult(
        rule_id='R095',
        rule_name='导出源表表白名单合规检查',
        severity='critical',
        category='compliance',
    )

    source_sqls = _get_source_sqls(context)
    if not source_sqls:
        result.passed = True
        result.is_skipped = True
        result.summary = {
            'message': '未获取到导出 SQL 上下文（source_sqls 为空），本规则不适用',
            'not_applicable': True,
        }
        return result

    approved = {t.lower() for t in _get_approved_out_of_scope(context)}
    out_of_scope = [
        t for t in find_out_of_scope_tables(source_sqls) if t not in approved
    ]

    anomalies: List[AnomalyRecord] = [
        AnomalyRecord(
            anomaly_field=t,
            original_value='',
            expected_value='须为《MySQL_表清单》白名单内的表',
            anomaly_reason=(
                f'导出的 SQL 引用了白名单外的表「{t}」（规范 48）：'
                '应改用《MySQL_表清单》中该指标对应的标准表；'
                '确需使用范围外表时须经用户逐次确认后放行'
            ),
            rule_id='R095',
            severity='critical',
        )
        for t in out_of_scope
    ]

    info = get_whitelist_info()
    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'sql_count': len(source_sqls),
        'whitelist_manifest': info.get('manifest_path', ''),
        'whitelist_literal_count': info.get('literal_count', 0),
        'whitelist_year_split_count': info.get('year_split_count', 0),
        'approved_out_of_scope_tables': sorted(approved),
        'out_of_scope_tables': out_of_scope,
        'anomaly_count': len(anomalies),
        'remediation': (
            '将源表替换为《MySQL_表清单》白名单内的标准表后重新导出；'
            '确需使用范围外表时，须经 AskUserQuestion 逐次确认，'
            '并写入 product_scope["approved_out_of_scope_tables"] 留痕'
        ),
    }
    return result
