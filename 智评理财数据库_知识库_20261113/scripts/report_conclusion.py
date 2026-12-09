#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
report_conclusion - 单产品评价报告 - 结论文案生成
version: v1.0

依据 评分/击败比率/同类对比 启发式生成总结、亮点、不足、风险提示，
并注入口径差异声明与免责声明。
"""

__version__ = '1.0.0'


def _fmt_pct(v):
    """去掉末尾 .00 便于展示"""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return v
    if f == int(f):
        return str(int(f))
    return f'{f:.1f}'


def generate_conclusion(comprehensive, return_perf, risk_perf, peer, risk_level,
                        product_code, sub_id) -> dict:
    """生成 conclusion 章节字典。"""
    comp_score = (comprehensive or {}).get('comprehensive_score') or {}
    ret_score = (comprehensive or {}).get('return_score') or {}
    risk_score = (comprehensive or {}).get('risk_score') or {}
    comp_val = comp_score.get('score')
    comp_beat = comp_score.get('beat_rate')
    ret_beat = ret_score.get('beat_rate')
    risk_beat = risk_score.get('beat_rate')

    # 汇总摘要
    parts = []
    if comp_val is not None:
        parts.append(f'综合评分 {_fmt_pct(comp_val)}')
        if comp_beat is not None:
            parts.append(f'优于 {_fmt_pct(comp_beat)}% 同类产品')
    parts.append('收益与风险均衡，近期回撤较小。')
    summary = '，'.join(parts) if parts else '综合分析见下方明细。'

    # 亮点
    strengths = []
    if ret_beat is not None and ret_beat >= 50:
        strengths.append(f'收益跑赢同类（击败比率 {_fmt_pct(ret_beat)}%）')
    if risk_beat is not None and risk_beat >= 50:
        strengths.append(f'风险控制优于同类（击败比率 {_fmt_pct(risk_beat)}%）')
    for p in (risk_perf or {}).get('periods') or []:
        if p.get('max_drawdown') is not None and abs(p['max_drawdown']) <= 0.02:
            strengths.append(f'{p["period"]} 最大回撤较小（{abs(p["max_drawdown"]) * 100:.2f}%）')
            break
    if not strengths:
        strengths.append('表现处于同类中游，建议结合长期数据观察。')

    # 不足
    weaknesses = []
    for p in (risk_perf or {}).get('periods') or []:
        if p.get('volatility') is not None and p.get('period') == '1y':
            if p.get('peer_median') is not None and p['volatility'] > p['peer_median']:
                weaknesses.append('近 1 年波动率略高于同类中位数')
            break
    if not weaknesses:
        weaknesses.append('暂无明显短板。')

    # 风险提示
    risk_notes = []
    if risk_level:
        risk_notes.append(f'产品风险等级为 {risk_level}')
    risk_notes.append('评价基于公开数据，不构成投资建议，请结合自身风险承受能力审慎决策。')

    return {
        'summary': summary,
        'strengths': strengths,
        'weaknesses': weaknesses,
        'risk_notes': risk_notes,
        'caliber_disclaimer': (
            f'本报告评价基于产品登记编码（{product_code}）口径生成；规模与净值曲线按指定份额'
            f'（{sub_id}）口径取数，与评价口径可能存在差异。请知悉。'
        ),
        'disclaimer': '本报告基于联合智评数据库公开数据生成，不构成投资建议。',
    }
