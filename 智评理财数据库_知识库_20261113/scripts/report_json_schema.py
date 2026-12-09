#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
report_json_schema - 单产品深度评价报告 - 内容 JSON 契约
version: v1.0

用途:
  - 定义 8 章内容 JSON 的顶层结构常量与强约束字段
  - validate_report_content(dict) -> list[str]：校验内容是否齐全、口径是否正确
    （必填 inst_sales_code / sub_product_name、口径提示字段、无 information_ratio、
      测算规模带日期、净值窗口、结论口径声明等）

这是 code↔design、未来 MCP 的唯一内容契约。字段口径详见
《7、评价报告导出/报告内容JSON规范.md》。
"""

__version__ = '1.0.0'

# 8 章顶层 key（按顺序）
SECTION_KEYS = [
    'meta', 'cover', 'overview', 'comprehensive',
    'return_performance', 'risk_performance',
    'net_value_trend', 'conclusion',
]

# meta 强约束字段
REQUIRED_META_KEYS = [
    'product_code',      # 登记编码（评价结果口径）
    'sub_id',            # 份额ID（净值/规模/曲线口径）
    'inst_sales_code',   # 发行机构销售代码（必含）
    'sub_product_name',  # 子产品名称（必含）
]

# 口径提示字段（必须存在，提示"评价按登记编码、净值/规模按份额"差异）
CALIBER_TIP_KEYS = [
    ('meta', 'caliber_note'),
    ('cover', 'caliber_tip'),
    ('conclusion', 'caliber_disclaimer'),
]

# 综合评分三大卡 key
SCORE_CARD_KEYS = ['return_score', 'risk_score', 'comprehensive_score']
# 评分卡内部字段
SCORE_CARD_FIELDS = ['label', 'score', 'tier1', 'tier2', 'beat_rate']
# 精选细分项字段
SCORE_SUB_ITEM_FIELDS = ['field', 'label', 'score']

# 收益/风险表现 period 条目必含字段
RETURN_PERIOD_FIELDS = ['period', 'annualized_return']
RISK_PERIOD_FIELDS = ['period', 'max_drawdown', 'volatility', 'downward_volatility']
# 综合维度（夏普/卡玛·风险调整后收益）period 必含字段
RISK_ADJUSTED_PERIOD_FIELDS = ['period', 'sharpe', 'calmar']

# 净值窗口（成立以来）
NET_VALUE_WINDOW = 'since_inception'
# 测算规模类型
SCALE_TYPE_ESTIMATED = '测算规模'

# 报告标题（默认）
DEFAULT_REPORT_TITLE = '智评·理财产品深度评价报告'


def _is_date_only(v):
    """判断值是否为 'YYYY-MM-DD' 纯日期字符串（不带时间）"""
    s = str(v)
    return len(s) == 10 and s[4] == '-' and s[7] == '-'


def validate_report_content(content: dict) -> list:
    """校验内容 JSON 是否满足 8 章契约。

    返回错误信息列表；空列表表示校验通过。

    Args:
        content: 内容字典（顶层 8 章）

    Returns:
        list[str]: 校验错误信息（无错误则返回空列表）
    """
    errors = []
    if not isinstance(content, dict):
        return ['[整体] 内容必须是 dict 对象']

    # 1. 顶层 8 章齐全
    for key in SECTION_KEYS:
        if key not in content:
            errors.append(f'[章节] 缺少顶层章节: {key}')

    # 2. meta 强约束
    meta = content.get('meta') or {}
    for key in REQUIRED_META_KEYS:
        if not meta.get(key):
            errors.append(f'[meta] 必填字段缺失或为空: {key}')

    # 3. 口径提示字段
    for section, key in CALIBER_TIP_KEYS:
        sec = content.get(section) or {}
        if not sec.get(key):
            errors.append(f'[{section}] 口径提示字段缺失或为空: {key}')

    # 4. 综合评价：三大评分卡
    comp = content.get('comprehensive') or {}
    for card in SCORE_CARD_KEYS:
        if card not in comp:
            errors.append(f'[comprehensive] 缺少评分卡: {card}')
            continue
        c = comp[card] or {}
        for f in SCORE_CARD_FIELDS:
            if f not in c:
                errors.append(f'[comprehensive.{card}] 缺少字段: {f}')

    # 5. 风险表现：不含 information_ratio；不含 夏普/卡玛（属综合评价维度）
    risk = content.get('risk_performance') or {}
    for period in risk.get('periods') or []:
        if 'information_ratio' in period:
            errors.append('[risk_performance] 不应包含 information_ratio（信息比率不参与）')
        if 'sharpe' in period or 'calmar' in period:
            errors.append('[risk_performance] 不应包含 sharpe/calmar（夏普/卡玛属综合评价维度）')

    # 5b. 综合评价：夏普/卡玛（风险调整后收益）
    ra = comp.get('risk_adjusted') or {}
    for i, period in enumerate(ra.get('periods') or []):
        for f in RISK_ADJUSTED_PERIOD_FIELDS:
            if f not in period:
                errors.append(f'[comprehensive.risk_adjusted.periods[{i}]] 缺少字段: {f}')

    # 5c. 各表现章节需内嵌同类/同期限对比（peer_compare）
    for _sec in ('comprehensive', 'return_performance', 'risk_performance'):
        _s = content.get(_sec) or {}
        _pc = _s.get('peer_compare')
        if not isinstance(_pc, dict):
            errors.append(f'[{_sec}] 缺少 peer_compare（同类/同期限对比）')
        elif not isinstance(_pc.get('rows'), list):
            errors.append(f'[{_sec}.peer_compare] rows 必须为数组')

    # 6. 测算规模
    ov = content.get('overview') or {}
    nav_scale = ov.get('nav_scale') or {}
    if nav_scale.get('scale_type') != SCALE_TYPE_ESTIMATED:
        errors.append('[overview.nav_scale] scale_type 必须为"测算规模"')
    if not nav_scale.get('scale_date'):
        errors.append('[overview.nav_scale] 缺少 scale_date（测算规模最新日期）')

    # 7. 净值窗口
    nv = content.get('net_value_trend') or {}
    scope = nv.get('scope') or {}
    if scope.get('window') != NET_VALUE_WINDOW:
        errors.append(f'[net_value_trend.scope] window 必须为 "{NET_VALUE_WINDOW}"（成立以来）')

    # 7b. 统计日期口径：除基本信息外，各表现章节必须标注统计日期与口径
    for _sec in ('comprehensive', 'return_performance', 'risk_performance'):
        _s = content.get(_sec) or {}
        if not _s.get('stats_date'):
            errors.append(f'[{_sec}] 缺少 stats_date（统计日期口径）')
        if not _s.get('stats_caliber'):
            errors.append(f'[{_sec}] 缺少 stats_caliber（统计日期口径说明）')
    if not nv.get('stats_caliber'):
        errors.append('[net_value_trend] 缺少 stats_caliber（统计日期口径说明）')

    # 7c. 日期只显示到日（不允许带时间 00:00:00）
    for _path in ('meta.establish_date', 'meta.latest_nav_date'):
        _seg, _key = _path.split('.')
        _v = (content.get(_seg) or {}).get(_key)
        if _v and not _is_date_only(_v):
            errors.append(f'[{_path}] 日期应只显示到日（YYYY-MM-DD），当前为 {_v}')
    _nvs = (content.get('overview') or {}).get('nav_scale') or {}
    for _key in ('scale_date', 'nav_date'):
        _v = _nvs.get(_key)
        if _v and not _is_date_only(_v):
            errors.append(f'[overview.nav_scale.{_key}] 日期应只显示到日（YYYY-MM-DD），当前为 {_v}')
    for _key in ('start', 'end'):
        _v = scope.get(_key)
        if _v and not _is_date_only(_v):
            errors.append(f'[net_value_trend.scope.{_key}] 日期应只显示到日（YYYY-MM-DD），当前为 {_v}')

    # 8. 收益/风险 period 必含基础字段
    ret = content.get('return_performance') or {}
    for i, period in enumerate(ret.get('periods') or []):
        for f in RETURN_PERIOD_FIELDS:
            if f not in period:
                errors.append(f'[return_performance.periods[{i}]] 缺少字段: {f}')

    return errors
