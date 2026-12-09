#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
additional_rules - 补充检查规则（覆盖规范 22/30/32/35 的遗漏）

版本: v1.2
创建日期: 2026-07-20
最后更新: 2026-09-24（R020 新增「投资周期收益率」口径：统计依据=投资周期开始/结束日期，不要求「收益率统计日期」）

规则清单：
  R019 数值类型检查（规范 22：评分/收益率/回撤等应为数值类型）
  R020 统计日期字段展示检查（规范 30：每组指标前须有统计日期列）
  R021 资产分类字段顺序检查（规范 32：资产分类字段按指定顺序排列）
  R022 导出前排序验证（规范 35：导出数据应按预期排序）

依据：架构评估与落地执行方案.md §3.3 P1-6
"""

from typing import List, Optional

import pandas as pd

from . import register_check_rule
from .base_rule import (
    AnomalyRecord, CheckResult, CheckContext,
)

__version__ = '1.2.0'


# ============================================================
# R019 数值类型检查（规范 22）
# ============================================================

# 应为数值类型的字段关键词（与 universal_query_engine.NUMERIC_COL_KEYWORDS 对齐）
NUMERIC_FIELD_KEYWORDS = (
    '评分', '收益率', '回撤', '波动', '夏普', '卡玛', '胜率',
    '破净率', '规模', '期限', '天数', '费率', '比率',
    '净值', '增长率', '变动率',
)

# 修复4：明确排除的非数值字段（虽含数值关键词但实际是分类/文本字段）
# 这些字段不应被 R019 数值类型检查规则检查
EXCLUDE_NUMERIC_CHECK_FIELDS = {
    '收益率计算方式',      # 值为"复利"/"单利"，是分类字段
    '收益率统计日期',      # 是日期字段，不是数值
    '最大回撤统计日期',    # 是日期字段
    '波动率统计日期',      # 是日期字段
    # 优化 11：排除展示收益率相关字段（非数值型，是区间字符串）
    '展示收益率',
    '展示收益率类型',
    # 修复：展示收益率分类值为"收益"/"净值"/"其他"/"空值"，是分类字段非数值字段，
    # 但字段名含"收益率"关键词会被 R019 检查，需明确排除
    '展示收益率分类',
    '收益率类型',
    '收益率类型(原始)',
    '收益率周期',
    # 排除费率表中的布尔/分类字段（虽含"费率"关键词但非数值）
    '是否有累进费率',       # 是布尔字段（是/否），非数值
    '其他费率描述',         # 是文本字段
    '费率来源类型',         # 源类型字段（产品说明书/费率调整），非数值
    # 固定费率信息导出专用的分类字段（虽含"费率"关键词但实际是分类/中文文本）
    #   经统一从底层逻辑文档和代码明确：费率类型为分类字段，不应被视为数值
    '费率类型',             # 中文文本：说明书费率/费率调整
    '费率类型(原始)',       # 兼容中文化前的别名
    # 实际募集情况说明虽含"募集"但属于分类字段（非数值）
    #   1=未成立/2=有公告有数据/3=有公告无数据/4=未找到成立公告/5=募集失败
    '实际募集情况说明',
    # 排除兑付表中的布尔字段（虽含"基准"关键词但非数值）
    '兑付收益率是否达到业绩比较基准下限',
    '兑付收益率是否达到业绩比较基准中枢',
    '兑付收益率是否达到业绩比较基准上限',
    # 到期表现导出中的"是否达到"列名带"综合"/"披露"/"计算"前缀
    #   原仅排除短名"兑付收益率是否达到..."，但实际导出列名形如
    #   "综合兑付收益率是否达到业绩比较基准下限"（带收益率类型前缀）
    #   导致 16+ 条 R019 异常（任务 30 全为"否"）
    #   统一排除所有"是否达到"类字段
    '综合兑付收益率是否达到业绩比较基准下限',
    '综合兑付收益率是否达到业绩比较基准中枢',
    '综合兑付收益率是否达到业绩比较基准上限',
    '披露兑付收益率是否达到业绩比较基准下限',
    '披露兑付收益率是否达到业绩比较基准中枢',
    '披露兑付收益率是否达到业绩比较基准上限',
    '计算兑付收益率是否达到业绩比较基准下限',
    '计算兑付收益率是否达到业绩比较基准中枢',
    '计算兑付收益率是否达到业绩比较基准上限',
    # 排除 §6.4 净值的布尔型"是否初始净值"字段（虽含"净值"关键词但非数值，是/否）
    '是否初始净值',
    '是否初始份额',
    '是否多份额',
    # 存续规模主题：asset_amount_source（存续规模来源）为分类/枚举字段（§4 字典转义为中文标签），
    #   虽含"规模"关键词但非数值型，不应被 R019 检查（存续规模导出底层逻辑.md §4/§6.2）
    '存续规模来源',
    '母产品存续规模来源',
    '子产品存续规模来源',
    # v2.5.0 新增：指标计算任务按"测算存续规模"命名（v2.4.0 起），对应来源列"测算存续规模来源"同为中文标签列
    '测算存续规模来源',
    # 每日评价结果主题（v2.6.0 新增，ES 评价数据库）：
    #   peerSameTermProductType（同类同期限产品类型）为枚举分类字段（如"固收增强5"/"纯固收4"），
    #   虽含"期限"关键词但非数值型，不应被 R019 检查（每日评价结果导出底层逻辑.md §4.2.1 强制字段）
    '同类同期限产品类型',
    #   rawLatestNavDate（未插值最新净值日期）/ scaleDate（规模日期）为日期字段，
    #   虽含"净值"/"规模"关键词但非数值型，不应被 R019 检查（与"收益率统计日期"等豁免一致）
    '未插值最新净值日期',
    '规模日期',
}


@register_check_rule(
    rule_id='R019',
    name='数值类型检查',
    description='评分/收益率/回撤等字段应为数值类型（规范 22）',
    severity='medium',
    category='value_range',
)
def check_numeric_field_type(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查数值类字段是否为数值类型

    判定规则：
      - 含数值关键词的字段应可转为数值类型
      - 字符串型数值（如 "85.5"）会被标记为潜在异常
      - 完全无法转换的列标记为异常
    """
    result = CheckResult(
        rule_id='R019',
        rule_name='数值类型检查',
        severity='medium',
        category='value_range',
    )

    anomalies: List[AnomalyRecord] = []
    stats = {}

    for col in df.columns:
        # 修复4：排除明确不是数值类型的字段（虽含数值关键词）
        if col in EXCLUDE_NUMERIC_CHECK_FIELDS:
            continue
        # v2.5.0：以"来源"结尾的列均为字典转义的中文标签列（如"测算存续规模来源"/"存续规模来源"），
        #   非数值型，一律豁免 R019（与 EXCLUDE_NUMERIC_CHECK_FIELDS 白名单兜底一致）
        # v2.5.1：多统计日期横向扩展场景下列名带日期后缀（如"存续规模来源_20251231"），
        #   凡含"来源"的列一律豁免 R019（与 EXCLUDE_NUMERIC_CHECK_FIELDS 白名单兜底一致）
        if '来源' in str(col):  # 含"来源"的列一律豁免（列名可能非字符串，统一 str 化后再判断）
            continue
        # v2.2 修复（任务46）：列名含"是否"的为是/否判定列（如"近1月最大回撤是否超过业绩比较基准下限"、
        #   "是否初始份额"、"是否多份额"、"兑付收益率是否达到业绩比较基准下限"），值为中文"是/否"，
        #   非数值型，一律豁免 R019——避免"是否超过业绩比较基准下限"类列名含"回撤/收益率"关键词被误判为数值列
        if '是否' in str(col):
            continue
        if not any(kw in str(col) for kw in NUMERIC_FIELD_KEYWORDS):
            continue
        if col not in df.columns:
            continue

        non_null = df[col].dropna()
        if len(non_null) == 0:
            continue

        # 尝试转为数值
        converted = pd.to_numeric(non_null, errors='coerce')
        failed_mask = converted.isna() & non_null.notna()
        failed_count = int(failed_mask.sum())

        stats[col] = {
            'total': len(non_null),
            'non_numeric': failed_count,
            'non_numeric_rate': round(failed_count / len(non_null) * 100, 2) if len(non_null) > 0 else 0,
        }

        if failed_count > 0:
            # 取前 5 条异常样本
            failed_rows = non_null[failed_mask].head(5)
            for idx, val in failed_rows.items():
                row = df.loc[idx]
                anomalies.append(AnomalyRecord(
                    product_id=str(row.get('产品ID', '')),
                    sales_code=str(row.get('发行机构销售代码', '') or ''),
                    sub_product_id=str(row.get('子产品ID', '')),
                    register_code=str(row.get('登记编码', '')),
                    issuer=str(row.get('发行机构', '')),
                    product_name=str(row.get('母产品名称', '')),
                    sub_product_name=str(row.get('子产品名称', '')),
                    anomaly_field=col,
                    original_value=val,
                    expected_value='数值类型',
                    anomaly_reason=f'字段值 "{val}" 无法转为数值类型（规范 22）',
                    rule_id='R019',
                    severity='medium',
                ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'checked_fields': list(stats.keys()),
        'field_stats': stats,
        'total_anomalies': len(anomalies),
    }
    return result


# ============================================================
# R020 统计日期字段展示检查（规范 30）
# ============================================================

# 指标组与对应的统计日期列名映射
METRIC_DATE_FIELD_MAP = {
    '收益率': '收益率统计日期',
    '最大回撤': '最大回撤统计日期',
    '波动率': '波动率统计日期',
    '夏普比率': '夏普比率统计日期',
    '费率': '费率日期',
}

# 兑付表特殊映射：含"收益率"类字段时也接受"兑付到期日"作为统计日期
# 因为兑付表数据本身就有起息日和兑付到期日，"兑付到期日"实质上就是兑付收益率的统计日期
PAYMENT_DATE_FIELD_ALIAS = '兑付到期日'

# 投资周期收益率专属口径（2026-09-24）：其统计依据 = 「投资周期开始日期 + 投资周期结束日期」，
#   **不要求**「收益率统计日期」；缺少周期起止日期时按此口径判异常（规范 30 扩展）。
#   与"到期/兑付收益率 + 投资周期日期"同源，仅收益率字段命名不同（如"投资周期收益率（%）"）。
CYCLE_YIELD_KEYWORD = '投资周期收益率'
CYCLE_DATE_PAIR = ('投资周期开始日期', '投资周期结束日期')

# 净值数据特殊映射：含"收益率"类字段时也接受"净值日期"作为统计日期
# 因为净值数据本身就有"净值日期"列，对应单位净值/累计净值/万分收益/7日年化收益率
NET_WORTH_DATE_FIELD_ALIAS = '净值日期'

# 展示收益率字段关键词：命中任一即视为展示收益率字段
# 展示收益率数据来自 APP 货架，使用"货架统计日期"而非"收益率统计日期"
DISPLAY_YIELD_KEYWORDS = (
    '展示收益率', '收益率取值', '收益率下限', '收益率上限', '收益率类型',
)

# 货架统计日期列名（APP 货架数据的 capture_date）
SHELF_DATE_FIELD = '货架统计日期'


@register_check_rule(
    rule_id='R020',
    name='统计日期字段展示检查',
    description='每组指标前须有对应的统计日期列（规范 30）',
    severity='medium',
    category='completeness',
)
def check_metric_date_field_presence(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查统计日期字段是否与指标字段配对出现

    判定规则：
      - 若存在指标字段（如"年化收益率"），则应存在对应的统计日期列
      - 缺失统计日期列标记为异常
    """
    result = CheckResult(
        rule_id='R020',
        rule_name='统计日期字段展示检查',
        severity='medium',
        category='completeness',
    )

    anomalies: List[AnomalyRecord] = []
    missing_pairs = []

    # 到期产品专属处理：如果存在"投资周期开始日期"和"投资周期结束日期"，
    # 则视为收益率统计日期有效性判断依据，不再要求"收益率统计日期"列（规范 30 扩展）
    # 兑付表的"起息日"+"兑付到期日"也视为投资周期日期（任一组完整存在即视为有到期日期）
    MATURITY_DATE_FIELDS = {'投资周期开始日期', '投资周期结束日期', '起息日', '兑付到期日'}
    cols_set = set(df.columns)
    # 检查任一日期对是否同时存在
    has_maturity_dates = (
        ({'投资周期开始日期', '投资周期结束日期'}.issubset(cols_set)) or
        ({'起息日', '兑付到期日'}.issubset(cols_set))
    )

    # v1.2 修复（非标资产复盘）：非标资产主题的统计依据为自身日期列，
    #   与收益率统计日期无关。数据含「统计日期」（选项一）或「变更日期」（选项二）列时，
    #   视为统计日期已展示，跳过收益率统计日期的配对检查（规范 30 扩展）。
    #   v1.3 增强：产品全集重构后列名为「非标统计日期」，改为"列名包含"匹配，
    #   兼容 统计日期/变更日期/非标统计日期 等非标自身日期列。
    #   v2.1.43 修复（2026-09-07）：收紧别名判定，避免误伤其他主题的统计日期列——
    #   "货架统计日期""收益率统计日期""净值日期""数据日期""展示收益率统计日期"等列名
    #   均含"统计日期"子串，但属于货架/净值/展示收益率等主题而非非标资产，
    #   不再触发非标早退。非标日期列仅当列名含"非标"或恰为"统计日期/变更日期"时命中。
    NON_STANDARD_DATE_ALIASES = ('统计日期', '变更日期')

    def _is_non_standard_date_col(name: str) -> bool:
        name_s = str(name)
        if '非标' in name_s:
            return True
        if any(neg in name_s for neg in ('货架', '收益率', '净值日期', '数据日期', '展示')):
            return False
        return any(alias == name_s for alias in NON_STANDARD_DATE_ALIASES)

    non_std_date_cols = [c for c in df.columns if _is_non_standard_date_col(c)]
    if non_std_date_cols:
        result.passed = True
        result.summary = {
            'note': '非标资产主题：存在非标自身日期列（非标统计日期/统计日期/变更日期），'
                    '统计依据与收益率统计日期无关，跳过检查',
            'date_aliases': sorted(non_std_date_cols),
        }
        return result

    # 投资周期收益率专属（2026-09-24）：统计依据 = 「投资周期开始日期 + 投资周期结束日期」，
    #   不要求「收益率统计日期」；缺周期起止日期时按该口径记异常（规范 30 扩展）。
    cycle_yield_fields = [c for c in df.columns if CYCLE_YIELD_KEYWORD in str(c)]
    cycle_yield_set = set(cycle_yield_fields)
    if cycle_yield_fields:
        missing_cycle_dates = [d for d in CYCLE_DATE_PAIR if d not in cols_set]
        if missing_cycle_dates:
            missing_pairs.append({
                'metric_keyword': CYCLE_YIELD_KEYWORD,
                'expected_date_field': '投资周期开始日期/投资周期结束日期',
                'actual_metric_fields': cycle_yield_fields,
            })
            anomalies.append(AnomalyRecord(
                anomaly_field='投资周期开始日期/投资周期结束日期',
                original_value='缺失',
                expected_value='存在',
                anomaly_reason=(
                    f'存在投资周期收益率类指标字段 {cycle_yield_fields}，'
                    f'其统计依据为「投资周期开始日期 + 投资周期结束日期」，'
                    f'缺少 {missing_cycle_dates}（规范 30）'
                ),
                rule_id='R020',
                severity='medium',
            ))

    for metric_kw, date_col in METRIC_DATE_FIELD_MAP.items():
        # 检查是否存在含该关键词的指标字段
        metric_fields = [c for c in df.columns if metric_kw in str(c)]
        # 投资周期收益率的统计日期由「投资周期开始/结束日期」承担，不再按「收益率统计日期」检查
        if metric_kw == '收益率' and cycle_yield_set:
            metric_fields = [c for c in metric_fields if c not in cycle_yield_set]
        if not metric_fields:
            continue

        # 到期产品：有投资周期日期且指标是到期收益率类 -> 跳过统计日期检查
        if has_maturity_dates and metric_kw == '收益率':
            # 仅当指标字段含"到期收益率"或"兑付收益率"时才跳过（到期产品专属逻辑）
            # 兑付表的"兑付收益率"也视为到期收益率
            maturity_yield_fields = [
                c for c in metric_fields
                if '到期收益率' in str(c) or '兑付收益率' in str(c)
            ]
            if maturity_yield_fields:
                # 到期/兑付收益率 + 投资周期日期 -> 视为统计日期检查通过
                continue

        # APP货架数据特殊处理：含"近1个月收益率"/"近3个月收益率"等时间窗口收益率字段，
        # 同时含"数据日期"列时视为统计日期已展示
        APP_YIELD_KEYWORDS = ('近1个月收益率', '近3个月收益率', '近6个月收益率', '近1年收益率',
                              '近7日收益率', '成立以来收益率', '本月年化收益率', '收益率(%)')
        if metric_kw == '收益率' and any(any(kw in str(f) for kw in APP_YIELD_KEYWORDS) for f in metric_fields):
            # 检查是否有"数据日期"列
            app_date_fields = ['数据日期', '货架统计日期', '收益率统计日期']
            if any(col in df.columns for col in app_date_fields):
                # APP 货架数据有统计日期，跳过
                continue

        # 净值数据特殊处理：含"净值日期"列时视为收益率统计日期已展示
        if metric_kw == '收益率' and NET_WORTH_DATE_FIELD_ALIAS in df.columns:
            # 净值数据有"净值日期"列，视为统计日期已展示
            continue

        # 特殊处理：收益率类指标区分"展示收益率"与"标准收益率"
        # 展示收益率数据使用"货架统计日期"（来自 APP 货架数据的 capture_date），
        # 仅当存在标准收益率字段（如"近1个月年化收益率"）时才要求"收益率统计日期"
        if metric_kw == '收益率':
            display_yield_fields = [
                c for c in metric_fields
                if any(kw in str(c) for kw in DISPLAY_YIELD_KEYWORDS)
            ]
            standard_yield_fields = [
                c for c in metric_fields
                if '年化收益率' in str(c) and '展示' not in str(c)
            ]
            # 仅有展示收益率字段（无标准收益率字段）时，接受"货架统计日期"或"数据日期"
            if display_yield_fields and not standard_yield_fields:
                # APP货架数据使用"数据日期"或"货架统计日期"作为统计日期
                if SHELF_DATE_FIELD in df.columns or '数据日期' in df.columns:
                    # 货架统计日期或数据日期存在，跳过检查
                    continue
                missing_pairs.append({
                    'metric_keyword': metric_kw,
                    'expected_date_field': SHELF_DATE_FIELD,
                    'actual_metric_fields': metric_fields,
                })
                anomalies.append(AnomalyRecord(
                    anomaly_field=SHELF_DATE_FIELD,
                    original_value='缺失',
                    expected_value='存在',
                    anomaly_reason=f'存在展示收益率类指标字段 {metric_fields}，但缺少统计日期列 "{SHELF_DATE_FIELD}"（规范 30）',
                    rule_id='R020',
                    severity='medium',
                ))
                continue

        # 检查对应的统计日期列是否存在（v1.1：改为"列名包含统计日期字段"即可，
        # 如"2026-07-01收益率统计日期"视为收益率统计日期已展示；
        # 修复"相同指标多个统计日期"单Sheet横向/纵向输出方式下精确匹配误报）
        matched_date_cols = [c for c in df.columns if date_col in str(c)]
        if not matched_date_cols:
            missing_pairs.append({
                'metric_keyword': metric_kw,
                'expected_date_field': date_col,
                'actual_metric_fields': metric_fields,
            })
            anomalies.append(AnomalyRecord(
                anomaly_field=date_col,
                original_value='缺失',
                expected_value='存在（含统计日期前缀/后缀的列名亦可，如"2026-07-01' + date_col + '"）',
                anomaly_reason=(
                    f'存在 {metric_kw} 类指标字段 {metric_fields}，'
                    f'但没有任何一列名称包含统计日期字段 "{date_col}"（规范 30）'
                ),
                rule_id='R020',
                severity='medium',
            ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'checked_pairs': len(METRIC_DATE_FIELD_MAP),
        'missing_pairs': missing_pairs,
        'total_anomalies': len(anomalies),
    }
    return result


# ============================================================
# R021 资产分类字段顺序检查（规范 32）
# ============================================================

# 资产分类字段的预期顺序（规范 32）
EXPECTED_ASSET_FIELD_ORDER = [
    '底层资产识别标识',
    '一级资产分类',
    '二级资产分类',
    '三级资产分类',
    '四级资产分类',
    '资产占比',
]


@register_check_rule(
    rule_id='R021',
    name='资产分类字段顺序检查',
    description='资产分类字段应按指定顺序排列（规范 32）',
    severity='minor',
    category='consistency',
)
def check_asset_field_order(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """检查资产分类字段顺序

    判定规则：
      - 若存在资产分类字段，应按预期顺序排列
      - 顺序错误标记为异常
    """
    result = CheckResult(
        rule_id='R021',
        rule_name='资产分类字段顺序检查',
        severity='minor',
        category='consistency',
    )

    # 检查是否存在资产分类字段
    present_fields = [f for f in EXPECTED_ASSET_FIELD_ORDER if f in df.columns]
    if not present_fields:
        # 无资产分类字段，跳过
        result.passed = True
        result.summary = {'skipped': True, 'reason': '无资产分类字段'}
        return result

    # 检查在 df.columns 中的相对顺序
    col_list = list(df.columns)
    present_indices = [col_list.index(f) for f in present_fields]

    # 验证是否升序（即保持预期顺序）
    is_ordered = all(
        present_indices[i] < present_indices[i + 1]
        for i in range(len(present_indices) - 1)
    )

    anomalies: List[AnomalyRecord] = []
    if not is_ordered:
        anomalies.append(AnomalyRecord(
            anomaly_field='资产分类字段顺序',
            original_value=present_fields,
            expected_value=EXPECTED_ASSET_FIELD_ORDER,
            anomaly_reason='资产分类字段顺序与规范 32 预期顺序不一致',
            rule_id='R021',
            severity='minor',
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'present_fields': present_fields,
        'is_ordered': is_ordered,
        'total_anomalies': len(anomalies),
    }
    return result


# ============================================================
# R022 导出前排序验证（规范 35）
# ============================================================


@register_check_rule(
    rule_id='R022',
    name='导出前排序验证',
    description='导出数据应按预期排序（规范 35）',
    severity='minor',
    category='consistency',
)
def check_export_sort_order(
    df: pd.DataFrame, context: CheckContext
) -> CheckResult:
    """验证导出数据是否按预期排序

    判定规则：
      - 若 context 中提供 sort_config，检查 df 是否符合排序
      - 默认验证：子产品维度按"登记编码+发行机构销售代码"升序
      - 若无排序配置且无法推导，跳过
    """
    result = CheckResult(
        rule_id='R022',
        rule_name='导出前排序验证',
        severity='minor',
        category='consistency',
    )

    # 从 context 推导预期排序列
    # CheckContext.product_scope 字典中可能含 sort_config / dimension
    scope = getattr(context, 'product_scope', {}) if context else {}
    sort_config = scope.get('sort_config') if scope else None
    product_dimension = scope.get('dimension', 'sub') if scope else 'sub'

    if sort_config and isinstance(sort_config, dict):
        sort_columns = sort_config.get('sort_columns', [])
    else:
        # 默认排序：子产品维度按登记编码+销售代码升序
        if product_dimension == 'sub':
            sort_columns = [('登记编码', True), ('发行机构销售代码', True)]
        else:
            sort_columns = [('登记编码', True)]

    # 检查排序列是否在 df 中（保留元组以便获取 ascending）
    available_cols = [(c, asc) for c, asc in sort_columns if c in df.columns]
    if not available_cols:
        result.passed = True
        result.summary = {'skipped': True, 'reason': '排序列不在 DataFrame 中'}
        return result

    # 复合排序验证（规范 35）：
    # - 第一个排序列：检查全局单调性
    # - 后续排序列：检查在前面所有列的分组内是否单调
    # 例如 (登记编码 ASC, 发行机构销售代码 ASC)：
    #   登记编码全局升序，发行机构销售代码在同一登记编码组内升序
    anomalies: List[AnomalyRecord] = []
    for idx, (col, ascending) in enumerate(available_cols):
        if col not in df.columns:
            continue

        if idx == 0:
            # 第一个排序列：检查全局单调性
            values = df[col].dropna()
            if len(values) <= 1:
                continue
            if ascending:
                is_sorted = values.is_monotonic_increasing
            else:
                is_sorted = values.is_monotonic_decreasing
            if not is_sorted:
                anomalies.append(AnomalyRecord(
                    anomaly_field=col,
                    original_value=f'未按{"升序" if ascending else "降序"}排列',
                    expected_value=f'{"升序" if ascending else "降序"}',
                    anomaly_reason=f'字段 "{col}" 未按预期排序（规范 35）',
                    rule_id='R022',
                    severity='minor',
                ))
        else:
            # 后续排序列：检查在前面所有列分组内是否单调
            group_cols = [available_cols[j][0] for j in range(idx)]
            group_cols_existing = [c for c in group_cols if c in df.columns]
            if not group_cols_existing:
                # 无分组列，退化为全局检查
                values = df[col].dropna()
                if len(values) <= 1:
                    continue
                if ascending:
                    is_sorted = values.is_monotonic_increasing
                else:
                    is_sorted = values.is_monotonic_decreasing
                if not is_sorted:
                    anomalies.append(AnomalyRecord(
                        anomaly_field=col,
                        original_value=f'未按{"升序" if ascending else "降序"}排列',
                        expected_value=f'{"升序" if ascending else "降序"}',
                        anomaly_reason=f'字段 "{col}" 未按预期排序（规范 35）',
                        rule_id='R022',
                        severity='minor',
                    ))
            else:
                # 按前置列分组，检查组内单调性
                violated = False
                for _, group in df.groupby(group_cols_existing, sort=False):
                    values = group[col].dropna()
                    if len(values) <= 1:
                        continue
                    if ascending:
                        if not values.is_monotonic_increasing:
                            violated = True
                            break
                    else:
                        if not values.is_monotonic_decreasing:
                            violated = True
                            break
                if violated:
                    anomalies.append(AnomalyRecord(
                        anomaly_field=col,
                        original_value=f'未按{"升序" if ascending else "降序"}排列',
                        expected_value=f'在 {" + ".join(group_cols_existing)} 分组内{"升序" if ascending else "降序"}',
                        anomaly_reason=f'字段 "{col}" 在前置列分组内未按预期排序（规范 35，复合排序）',
                        rule_id='R022',
                        severity='minor',
                    ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'sort_columns': available_cols,
        'total_anomalies': len(anomalies),
    }
    return result


# ============================================================
# R087 净值新鲜度一致性检查（K6，2026-09-10 新增）
# ============================================================


@register_check_rule(
    rule_id='R087',
    name='净值新鲜度一致性检查',
    description=(
        '当任务已确认启用「净值新鲜度」口径（用户指定的窗口天数 N）时，底稿中'
        '「最新净值日期」须落在 [统计日-N天, 统计日] 内；为空 / 早于下界 / 晚于统计日 → 异常。'
        '未启用（默认）时不适用。仅校验"声明口径 vs 底稿实际"，不设固定阈值（规范 40.6）'
    ),
    severity='medium',
    category='consistency',
    applicable_fields=['最新净值日期', '未插值最新净值日期', '净值日期'],
)
def check_nav_freshness_consistency(df: pd.DataFrame, context) -> CheckResult:
    """净值新鲜度一致性检查（R087，任务级口径）

    判定口径（任务级，默认不启用）：
      - 从确认项『净值新鲜度口径』读取用户确认的（是否启用 / 窗口天数 N），
        或从 `context.product_scope['nav_freshness_*']` 读取；
      - **未启用** → 不适用（passed=True）；
      - **启用** → 底稿「最新净值日期」须 ∈ [统计日-N天, 统计日]；为空/不可解析/早于下界/
        晚于统计日 → 异常；
      - 统计日取 `context.product_scope` 的 `target_date`/`stat_date`/`统计日期`/`as_of_date`，
        缺失时回退底稿「净值日期/统计日期」列；仍无 → 不适用。
    """
    result = CheckResult(
        rule_id='R087',
        rule_name='净值新鲜度一致性检查',
        severity='medium',
        category='consistency',
    )

    scope = getattr(context, 'product_scope', None) or {}
    enabled = scope.get('nav_freshness_enabled')
    window_days = scope.get('nav_freshness_window_days')
    if enabled is None:
        # 回退：读确认项（source='user'/'default' 均可读值）
        try:
            from net_value_utils import (CONFIRM_ITEM_NAV_FRESHNESS_CALIBER,
                                         parse_nav_freshness_caliber)
            from confirmation_status import get_records
            rec = get_records().get(CONFIRM_ITEM_NAV_FRESHNESS_CALIBER)
            label = getattr(rec, 'value', '') if rec else ''
            if label:
                enabled, days = parse_nav_freshness_caliber(label)
                window_days = days if enabled else None
        except Exception:
            enabled = None
    if not enabled:
        result.passed = True
        result.summary = {
            'message': '未启用净值新鲜度口径（默认不启用），本规则不适用',
            'not_applicable': True,
        }
        return result
    if not window_days:
        result.passed = True
        result.summary = {
            'message': '启用净值新鲜度但缺少窗口天数，本规则不适用',
            'not_applicable': True,
        }
        return result

    # 净值日期列
    nav_col = None
    for cand in ('最新净值日期', '未插值最新净值日期', '净值日期'):
        if cand in df.columns:
            nav_col = cand
            break
    if nav_col is None:
        result.passed = True
        result.summary = {
            'message': '底稿无「最新净值日期」列，本规则不适用',
            'not_applicable': True,
        }
        return result

    # 统计日
    as_of = None
    for k in ('target_date', 'stat_date', '统计日期', 'as_of_date'):
        if scope.get(k):
            as_of = scope.get(k)
            break
    if not as_of and '统计日期' in df.columns and not df.empty:
        try:
            as_of = df['统计日期'].dropna().iloc[0]
        except (KeyError, IndexError):
            as_of = None
    if not as_of:
        result.passed = True
        result.summary = {
            'message': '缺少统计日，无法校验净值新鲜度，本规则不适用',
            'not_applicable': True,
        }
        return result

    try:
        import pandas as _pd
        as_of_ts = _pd.to_datetime(as_of, errors='coerce')
        window_days = int(window_days)
    except (TypeError, ValueError):
        as_of_ts = None
    if as_of_ts is None or _pd.isna(as_of_ts):
        result.passed = True
        result.summary = {
            'message': f'统计日不可解析（{as_of!r}），本规则不适用',
            'not_applicable': True,
        }
        return result

    cutoff = as_of_ts - _pd.Timedelta(days=window_days)
    anomalies: List[AnomalyRecord] = []
    for idx, v in df[nav_col].items():
        ts = _pd.to_datetime(v, errors='coerce')
        if _pd.isna(ts):
            reason = (f'已启用净值新鲜度（窗口 {window_days} 天），但「{nav_col}」为空/不可解析，'
                      f'无法证明净值新鲜；应剔除或补齐数据')
        elif ts < cutoff:
            reason = (f'已启用净值新鲜度（窗口 {window_days} 天，统计日 {as_of_ts.date()}），'
                      f'「{nav_col}」={ts.date()} 早于下界 {cutoff.date()}，属净值停更，应剔除')
        elif ts > as_of_ts:
            reason = (f'「{nav_col}」={ts.date()} 晚于统计日 {as_of_ts.date()}，数据异常')
        else:
            continue
        anomalies.append(AnomalyRecord(
            anomaly_field=nav_col,
            original_value='' if v is None else str(v),
            expected_value=f'{cutoff.date()} ~ {as_of_ts.date()}',
            anomaly_reason=reason,
            rule_id='R087',
            severity='medium',
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'window_days': window_days,
        'as_of_date': str(as_of_ts.date()),
        'anomaly_count': len(anomalies),
    }
    return result


# ============================================================
# R088 净值日期与到期日一致性检查（K8，2026-09-10 新增）
# ============================================================


@register_check_rule(
    rule_id='R088',
    name='净值日期与到期日一致性检查',
    description=(
        '底稿「最新净值日期」不得晚于本份额的**实际结束日期**（子产品维度看子产品'
        'actual_end_date、母产品维度看母产品 actual_end_date）；晚于者属**底层数据有误**，'
        '该净值不参与后续处理（剔除）并提示底层数据调整（规范 40.7）'
    ),
    severity='medium',
    category='consistency',
    applicable_fields=['最新净值日期', '未插值最新净值日期', '净值日期',
                       '子产品实际结束日期', '产品实际结束日期', 'actual_end_date'],
)
def check_nav_beyond_maturity(df: pd.DataFrame, context) -> CheckResult:
    """净值日期与到期日一致性检查（R088，K8 / 规范 40.7）

    判定口径：
      - 底稿含「净值日期」与「实际结束日期」两类列时生效；
      - 结束日期非空 且 净值日期 > 结束日期 → 异常（底层数据有误：已到期产品仍有净值，
        该净值不参与后续处理）；
      - 结束日期为空（长期存续）、净值日期为空/不可解析 → 不判异常（跳过）；
      - 缺少任一日期列或空表 → 不适用（passed=True）。
    """
    result = CheckResult(
        rule_id='R088',
        rule_name='净值日期与到期日一致性检查',
        severity='medium',
        category='consistency',
    )

    nav_col = None
    for cand in ('最新净值日期', '未插值最新净值日期', '净值日期'):
        if cand in df.columns:
            nav_col = cand
            break
    end_col = None
    for cand in ('子产品实际结束日期', '产品实际结束日期', '实际结束日期', 'actual_end_date'):
        if cand in df.columns:
            end_col = cand
            break
    if nav_col is None or end_col is None:
        result.passed = True
        result.summary = {
            'message': '底稿缺少净值日期或实际结束日期列，本规则不适用',
            'not_applicable': True,
        }
        return result

    anomalies: List[AnomalyRecord] = []
    for idx, row in df.iterrows():
        nav_ts = pd.to_datetime(row.get(nav_col), errors='coerce')
        end_ts = pd.to_datetime(row.get(end_col), errors='coerce')
        if pd.isna(nav_ts) or pd.isna(end_ts):
            continue
        if nav_ts <= end_ts:
            continue
        anomalies.append(AnomalyRecord(
            anomaly_field=f'{nav_col} / {end_col}',
            original_value=f'{nav_ts.date()} / {end_ts.date()}',
            expected_value=f'{nav_col} <= {end_col}',
            anomaly_reason=(
                f'产品已于 {end_ts.date()} 到期（{end_col}），但「{nav_col}」={nav_ts.date()} '
                f'晚于到期日，属底层数据有误：该净值不参与后续处理，请提示底层数据调整'
            ),
            rule_id='R088',
            severity='medium',
        ))

    result.passed = len(anomalies) == 0
    result.anomalies = anomalies
    result.summary = {
        'total_checked': int(len(df)),
        'nav_date_col': nav_col,
        'end_date_col': end_col,
        'anomaly_count': len(anomalies),
    }
    return result
