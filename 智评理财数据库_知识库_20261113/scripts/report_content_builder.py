#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
report_content_builder - 单产品评价报告 - 内容组装核心
version: v1.0

依据 8 章内容契约，把 基础信息 + ES 评价 + 份额净值 + 测算规模 组装成 dict，
并做单位归一化（百分比/100、评分 round2、击败比率 0-1→0-100）与口径提示注入。

对外暴露:
  build_report_content(product, base_info, es_record, nav, scale, logger=None) -> dict
"""

__version__ = '1.0.0'

import datetime as _dt

from report_json_schema import DEFAULT_REPORT_TITLE


# 收益/风险表现 period 列表（展示顺序）
PERIODS = ['7d', '1m', '3m', '6m', '1y', 'ytd', 'sinceInception']
PERIOD_LABEL = {
    '7d': '近7日', '1m': '近1月', '3m': '近3月', '6m': '近6月',
    '1y': '近1年', 'ytd': '今年以来', 'sinceInception': '成立以来',
}

# 百分比字段（ES 已 ×100，导出 ×100 展示为 %，内部存小数需 /100）
PERCENT_FIELDS = {'annualizedReturn', 'maxDrawdown', 'volatility',
                  'downwardVolatility', 'belowNavRate'}

# 精选细分指标（默认 5 项）
SCORE_SUB_ITEMS = [
    ('absoluteReturnPerformanceScore', '绝对收益表现评分'),
    ('drawdownPerformanceScore', '回撤表现评分'),
    ('volatilityPerformanceScore', '波动表现评分'),
    ('comprehensiveQuantitativeIndicatorScore', '综合定量指标评分'),
    ('scaleManagementCapabilityScore', '规模管理能力评分'),
]

# 三大评分卡：分数与分档来自主索引 evaluates；击败比率来自 evaluates_prediction（0-100）
SCORE_CARD_DEF = {
    'return_score': ('returnPredictionModelScore', '收益预测模型评分',
                     'returnPredictionTier1', 'returnPredictionTier2',
                     'returnPredictionModelScore_peerBeatRate'),
    'risk_score': ('riskPredictionModelScore', '风险预测模型评分',
                   'riskPredictionTier1', 'riskPredictionTier2',
                   'riskPredictionModelScore_peerBeatRate'),
    'comprehensive_score': ('comprehensivePredictionModelScore', '综合预测模型评分',
                            'comprehensivePredictionTier1', 'comprehensivePredictionTier2',
                            'comprehensivePredictionModelScore_peerBeatRate'),
}

# 评分口径说明
SCORE_CALIBER_TEXT = (
    '评分口径：收益/风险/综合预测模型评分为联合智评预测评分（0-100），分值越高代表预期表现越优；'
    '一级分档为定性档位（如 很好/中等/偏低），二级分档为评级代码（前缀 Y=收益、R=风险、C=综合）。'
    '击败比率为该产品跑赢同类产品的比例（0-100%）。本报告评分按产品登记编码口径生成。'
)


# 数值/字段访问工具
def _num(v):
    try:
        f = float(v)
        return f
    except (TypeError, ValueError):
        return None


def _round2(v):
    v = _num(v)
    return round(v, 2) if v is not None else None


def _pct(v):
    """百分比字段：ES 已 ×100，转换为小数"""
    v = _num(v)
    return v / 100.0 if v is not None else None


def _beat(v):
    """击败比率（0-100 %）：评分卡来源（evaluates_prediction 即为 0-100），两位小数"""
    v = _num(v)
    return round(v, 2) if v is not None else None


def _beat_ratio(v):
    """击败比率（0-100 %）：同类对比/业绩来源（evaluates_peer/performance 为 0-1 比例），×100 转百分比，两位小数"""
    v = _num(v)
    return round(v * 100, 2) if v is not None else None


def _val(record, key):
    if not record:
        return None
    return record.get(key)


def _today():
    return _dt.date.today().strftime('%Y-%m-%d')


# ============================================================
# 各章节构建
# ============================================================

def _build_meta(product, base_info, es_record, join_mode):
    product_code = base_info.get('登记编码') or product.get('product_code')
    sub_id = base_info.get('子产品ID') or product.get('sub_id')
    inst_sales = base_info.get('发行机构销售代码') or product.get('inst_sales_code')
    stats_date = _today()
    return {
        'product_code': str(product_code or ''),
        'sub_id': str(sub_id or ''),
        'product_id': str(base_info.get('产品ID') or product.get('product_id') or ''),
        'product_name': base_info.get('母产品名称') or product.get('product_name') or '',
        'sub_product_name': base_info.get('子产品名称') or product.get('sub_product_name') or '',
        'issuing_institution': base_info.get('发行机构') or product.get('org_abbreviation') or '',
        'institution_type': base_info.get('发行机构类型') or '',
        'inst_sales_code': str(inst_sales or ''),
        'risk_level': base_info.get('风险等级') or '',
        'investment_nature': base_info.get('投资性质') or '',
        'product_type': base_info.get('投资性质二级') or '',
        'peer_product_type': es_record.get('peerProductType'),
        'peer_same_term_type': es_record.get('peerSameTermProductType'),
        'establish_date': _fmt_date(base_info.get('产品实际成立日期')),
        'latest_nav_date': _fmt_date(base_info.get('产品实际结束日期')),
        'evaluation_date': stats_date,
        'stats_date': stats_date,
        'stats_caliber': (
            f'统计日期 {stats_date}：评价类数据为联合智评每日评价结果最新快照，'
            f'按产品登记编码口径生成；净值/规模按具体份额口径取数。'
        ),
        'match_note': product.get('match_note') or '',
        'join_mode': join_mode,
        'unit_standard': '收益率/回撤为小数；评分为 0-100；击败比率为 0-100（%）',
        'caliber_note': (
            '本报告评价结论基于产品登记编码口径生成；规模与净值曲线按具体份额口径取数，'
            '二者可能存在口径差异。具体数值请以联合智评数据库为准。'
        ),
        'generated_at': _dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }


def _fmt_date(v):
    """把日期（可能为 datetime/date/字符串）格式化为 yyyy-mm-dd"""
    if v is None:
        return None
    if isinstance(v, (_dt.date, _dt.datetime)):
        return v.strftime('%Y-%m-%d')
    s = str(v)
    if len(s) >= 10:
        return s[:10]
    return s


def _build_cover(meta, comp_score):
    return {
        'report_title': DEFAULT_REPORT_TITLE,
        'subtitle': f'（份额口径：{meta["sub_product_name"]}）',
        'summary': comp_score.get('summary') or '产品深度评价详见正文。',
        'caliber_tip': '报告按产品登记编码口径生成评价，份额间可能存有口径差异。请结合具体份额阅读。',
    }


def _build_overview(base_info, nav, scale, es_record):
    unit_nav = None
    acc_nav = None
    nav_date = None
    if nav and nav.get('available') and nav.get('unit_nav'):
        unit_nav = nav['unit_nav'][-1]
        acc_nav = nav.get('accumulated_nav', [])[-1] if nav.get('accumulated_nav') else None
        nav_date = nav['dates'][-1]
    return {
        'basic_info': {
            '登记编码': base_info.get('登记编码'),
            '产品ID': base_info.get('产品ID'),
            '子产品ID': base_info.get('子产品ID'),
            '母产品名称': base_info.get('母产品名称'),
            '子产品名称': base_info.get('子产品名称'),
            '发行机构': base_info.get('发行机构'),
            '发行机构类型': base_info.get('发行机构类型'),
            '发行机构销售代码': base_info.get('发行机构销售代码'),
            '募集方式': base_info.get('募集方式'),
            '产品实际成立日期': _fmt_date(base_info.get('产品实际成立日期')),
            '产品实际结束日期': _fmt_date(base_info.get('产品实际结束日期')),
            '实际募集情况说明': base_info.get('实际募集情况说明'),
            '风险等级': base_info.get('风险等级'),
            '投资性质': base_info.get('投资性质'),
            '投资性质二级': base_info.get('投资性质二级'),
            '开放类型': base_info.get('开放类型'),
            '募集币种': base_info.get('募集币种'),
            '最短持有期限（天）': base_info.get('最短持有期限（天）'),
            '是否初始份额': base_info.get('是否初始份额'),
            '是否多份额': base_info.get('是否多份额'),
            '子产品主标识': base_info.get('子产品主标识'),
        },
        'nav_scale': {
            'latest_nav': unit_nav,
            'nav_accumulated': acc_nav,
            'nav_date': _fmt_date(nav_date),
            'scale_type': scale.get('scale_type', '测算规模'),
            'scale_amount': scale.get('scale_amount'),
            'scale_unit': scale.get('scale_unit', '万元'),
            'scale_currency': scale.get('scale_currency', '人民币'),
            'scale_date': _fmt_date(scale.get('scale_date')),
            'scale_stats_date': _fmt_date(scale.get('scale_date')),
            'scale_stats_caliber': (
                f'测算规模为子产品口径（{scale.get("scale_unit", "万元")} · {scale.get("scale_currency", "人民币")}），'
                f'统计日期 {_fmt_date(scale.get("scale_date"))}；最新单位净值按份额口径，日期 {_fmt_date(nav_date)}。'
            ),
        },
        'since_inception_return': _pct(es_record.get('sinceInception_annualizedReturn')),
    }


def _grade(score):
    if score is None:
        return '—'
    if score >= 90:
        return '优'
    if score >= 80:
        return '良'
    if score >= 70:
        return '中'
    return '待提升'


def _build_comprehensive(es_record):
    comp = {}
    for card_key, (score_en, label, tier1_en, tier2_en, beat_en) in SCORE_CARD_DEF.items():
        score = _round2(es_record.get(score_en))
        comp[card_key] = {
            'label': label,
            'score': score,
            'tier1': es_record.get(tier1_en) or _grade(score),
            'tier2': es_record.get(tier2_en),
            'beat_rate': _beat(es_record.get(beat_en)),
        }
    sub_items = []
    for en, cn in SCORE_SUB_ITEMS:
        sub_items.append({'field': en, 'label': cn, 'score': _round2(es_record.get(en))})
    comp['score_sub_items'] = sub_items
    comp['caliber'] = SCORE_CALIBER_TEXT
    comp['conclusion'] = _rating_conclusion(comp)
    return comp


def _fmt2(v):
    v = _num(v)
    return f'{v:.2f}' if v is not None else '—'


def _rating_conclusion(comp):
    ret = comp.get('return_score') or {}
    risk = comp.get('risk_score') or {}
    com = comp.get('comprehensive_score') or {}
    return (
        f'评级结论：综合 {_s2(com.get("tier2"))}（{_s2(com.get("tier1"))}）、'
        f'收益 {_s2(ret.get("tier2"))}（{_s2(ret.get("tier1"))}）、'
        f'风险 {_s2(risk.get("tier2"))}（{_s2(risk.get("tier1"))}）。'
        f'综合预测模型评分 {_fmt2(com.get("score"))}，优于 {_fmt2(com.get("beat_rate"))}% 同类产品。'
    )


def _s2(v):
    return str(v if v is not None else '—')


def _build_return_performance(es_record):
    periods = []
    for p in PERIODS:
        ret = es_record.get(f'{p}_annualizedReturn')
        if ret is None:
            continue
        periods.append({
            'period': p,
            'period_label': PERIOD_LABEL.get(p, p),
            'annualized_return': _pct(ret),                      # 小数
            'peer_median': _pct(es_record.get(f'{p}_annualizedReturn_peer_median')),
            'beat_rate': _beat_ratio(es_record.get(f'{p}_annualizedReturn_peer_beatRate')),
            'rank': es_record.get(f'{p}_annualizedReturn_peer_rank'),
        })
    return {'periods': periods}


def _build_risk_performance(es_record):
    periods = []
    for p in PERIODS:
        md = es_record.get(f'{p}_maxDrawdown')
        if md is None:
            continue
        peer_median = _pct(es_record.get(f'{p}_maxDrawdown_peer_median'))
        down_vol = es_record.get(f'{p}_downsideVolatility') if es_record.get(f'{p}_downsideVolatility') is not None \
            else es_record.get(f'{p}_downwardVolatility')
        periods.append({
            'period': p,
            'period_label': PERIOD_LABEL.get(p, p),
            'max_drawdown': _pct(md),
            'volatility': _pct(es_record.get(f'{p}_volatility')),
            'downward_volatility': _pct(down_vol),
            'below_nav_rate': _pct(es_record.get(f'{p}_belowNavRate')),
            'avg_recovery_days': None,
            'peer_median': peer_median,
            'beat_rate': _beat_ratio(es_record.get(f'{p}_maxDrawdown_peer_beatRate')),
            'rank': es_record.get(f'{p}_maxDrawdown_peer_rank'),
        })
    return {'periods': periods}


_PEER_PERIODS = ['1y', '3y']


def _build_peer_rows(es_record, metrics):
    """构建某一维度的同类/同期限对比行。
    metrics: [(metric_en, metric_cn), ...]
    """
    rows = []
    for p in _PEER_PERIODS:
        for metric, cn in metrics:
            value_en = f'{p}_{metric}'
            value = es_record.get(value_en)
            if value is None:
                continue
            pct_field = metric in PERCENT_FIELDS
            v = _pct(value) if pct_field else _num(value)
            rows.append({
                'period': p,
                'period_label': PERIOD_LABEL.get(p, p),
                'metric': metric,
                'metric_label': cn,
                'value': v,
                'peer_p25': (_pct(es_record.get(f'{p}_{metric}_peer_p25')) if pct_field
                             else _num(es_record.get(f'{p}_{metric}_peer_p25'))),
                'peer_median': (_pct(es_record.get(f'{p}_{metric}_peer_median')) if pct_field
                                else _num(es_record.get(f'{p}_{metric}_peer_median'))),
                'peer_p75': (_pct(es_record.get(f'{p}_{metric}_peer_p75')) if pct_field
                             else _num(es_record.get(f'{p}_{metric}_peer_p75'))),
                'rank': es_record.get(f'{p}_{metric}_peer_rank'),
                'beat_rate': _beat_ratio(es_record.get(f'{p}_{metric}_peer_beatRate')),
            })
    return rows


def _build_peer_compare(es_record, metrics) -> dict:
    """构建内嵌的同类/同期限对比块（含同类类型说明）。"""
    return {
        'peer_product_type': es_record.get('peerProductType'),
        'peer_same_term_type': es_record.get('peerSameTermProductType'),
        'rows': _build_peer_rows(es_record, metrics),
    }


def _build_risk_adjusted(es_record) -> dict:
    """综合维度：夏普/卡玛（风险调整后收益），各期。"""
    periods = []
    for p in PERIODS:
        sh = es_record.get(f'{p}_sharpeRatio')
        cl = es_record.get(f'{p}_calmarRatio')
        if sh is None and cl is None:
            continue
        periods.append({
            'period': p,
            'period_label': PERIOD_LABEL.get(p, p),
            'sharpe': _num(sh),
            'calmar': _num(cl),
            'beat_rate': _beat_ratio(es_record.get(f'{p}_sharpeRatio_peer_beatRate')),
        })
    return {'periods': periods}


def _build_nav(nav):
    if not nav:
        return {'available': False, 'caliber': '', 'dates': [], 'unit_nav': [],
                'accumulated_nav': [], 'scope': {'window': 'since_inception'}}
    return nav


# ============================================================
# 主入口
# ============================================================

def build_report_content(product, base_info, es_record, nav, scale, logger=None) -> dict:
    """组装 8 章内容 dict。"""
    join_mode = es_record.get('__join_mode', 'sub_id')

    meta = _build_meta(product, base_info, es_record, join_mode)
    comprehensive = _build_comprehensive(es_record)
    return_performance = _build_return_performance(es_record)
    risk_performance = _build_risk_performance(es_record)
    net_value_trend = _build_nav(nav)

    # 内嵌各自维度的同类/同期限对比 + 综合维度夏普/卡玛（风险调整后收益）
    comprehensive['risk_adjusted'] = _build_risk_adjusted(es_record)
    comprehensive['peer_compare'] = _build_peer_compare(es_record, [('sharpeRatio', '夏普比率')])
    return_performance['peer_compare'] = _build_peer_compare(es_record, [('annualizedReturn', '年化收益率')])
    risk_performance['peer_compare'] = _build_peer_compare(es_record, [('maxDrawdown', '最大回撤')])

    # 统计日期口径：除基本信息外，各表现章节均标注统计日期与口径
    stats_date = meta.get('stats_date')
    eval_caliber = (
        f'统计日期 {stats_date}：评价类数据为联合智评每日评价结果最新快照，按产品登记编码口径生成。'
    )
    for section in (comprehensive, return_performance, risk_performance):
        section['stats_date'] = stats_date
        section['stats_caliber'] = eval_caliber

    nav_end = (net_value_trend.get('scope') or {}).get('end')
    net_value_trend['stats_date'] = nav_end
    net_value_trend['stats_caliber'] = (
        f'份额净值按具体份额（sub_id）口径取数，统计区间 {nav_end}（成立以来）。'
        if nav_end else '暂无该份额净值数据。'
    )

    from report_conclusion import generate_conclusion
    conclusion = generate_conclusion(
        comprehensive, return_performance, risk_performance, None,
        meta.get('risk_level'), meta.get('product_code'), meta.get('sub_id'),
    )

    # cover 需要 summary（先有 conclusion）
    cover = _build_cover(meta, conclusion)

    return {
        'meta': meta,
        'cover': cover,
        'overview': _build_overview(base_info, nav, scale, es_record),
        'comprehensive': comprehensive,
        'return_performance': return_performance,
        'risk_performance': risk_performance,
        'net_value_trend': net_value_trend,
        'conclusion': conclusion,
    }
