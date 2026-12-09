#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
report_html_renderer - 单产品评价报告 - 渲染成稿
version: v1.0

读取 内容 JSON + 内置模板 report_template.html，用内联 SVG 渲染图表，
输出**自包含** <产品>_评价报告.html；并提供生成 设计对接说明.md 的函数。
"""

__version__ = '1.0.0'

import os
import json

from report_charts import svg_progress, svg_bars, svg_line, svg_radar


# 数值展示工具（缺失值统一显示 "—"）
def _pct(v, nd=2):
    return '—' if v is None else f'{float(v) * 100:.{nd}f}%'


def _num(v, nd=2):
    return '—' if v is None else f'{float(v):.{nd}f}'


def _s(v):
    return str(v if v is not None else '—')


def _grade(score):
    """按分值给定性等级"""
    if score is None:
        return '—'
    if score >= 90:
        return '优'
    if score >= 80:
        return '良'
    if score >= 70:
        return '中'
    return '待提升'


def _stats_note(section):
    """生成"统计日期口径"说明块（有则显示）"""
    c = (section or {}).get('stats_caliber')
    return f'<div class="section-sub">{_s(c)}</div>' if c else ''


def _risk_adjusted_html(ra):
    """综合维度：夏普/卡玛（风险调整后收益）"""
    periods = (ra or {}).get('periods') or []
    if not periods:
        return ''
    body = ''.join(
        f'<tr><th>{_s(p.get("period_label", p["period"]))}</th>'
        f'<td class="{_sign_cls(p.get("sharpe")).strip()}">{_num_signed(p.get("sharpe"))}</td>'
        f'<td class="{_sign_cls(p.get("calmar")).strip()}">{_num_signed(p.get("calmar"))}</td></tr>'
        for p in periods
    )
    return f"""
    <div class="section-sub">夏普/卡玛 · 风险调整后收益</div>
    <div style="overflow-x:auto"><table>
      <thead><tr><th>区间</th><th>夏普比率</th><th>卡玛比率</th></tr></thead>
      <tbody>{body}</tbody>
    </table></div>
    """


def _peer_compare_html(pc, title):
    """内嵌的同类/同期限对比表"""
    rows = (pc or {}).get('rows') or []
    if not rows:
        return ''
    body = ''.join(
        f'<tr><th>{_s(r.get("metric_label"))}·{_s(r.get("period_label", r["period"]))}</th>'
        f'<td>{_num(r.get("value"), 4)}</td>'
        f'<td>{_num(r.get("peer_p25"), 4)}</td>'
        f'<td>{_num(r.get("peer_median"), 4)}</td>'
        f'<td>{_num(r.get("peer_p75"), 4)}</td>'
        f'<td class="extrad">{_rank(r.get("rank"))}</td>'
        f'<td class="extrad">{_pct(r.get("beat_rate"))}</td></tr>'
        for r in rows
    )
    note = ''
    if (pc or {}).get('peer_product_type') or (pc or {}).get('peer_same_term_type'):
        note = (f'<div class="section-sub">同类产品：{_s(pc.get("peer_product_type"))} ｜ '
                f'同类同期限：{_s(pc.get("peer_same_term_type"))}</div>')
    return f"""
    <div class="section-sub">{title}</div>
    <div style="overflow-x:auto"><table>
      <thead><tr><th>指标</th><th>本产品</th><th>同类P25</th><th>同类中位数</th><th>同类P75</th><th>同类排名</th><th>击败比率（%）</th></tr></thead>
      <tbody>{body}</tbody>
    </table></div>{note}
    """


def _pct_signed(v, nd=2):
    """带正负号的百分比（小数输入），正收益显示 +，负收益显示 -"""
    if v is None:
        return '—'
    p = float(v) * 100
    return ('+' if p > 0 else '') + f'{p:.{nd}f}%'


def _num_signed(v, nd=2):
    """带正负号的数值（非百分比，如夏普/卡玛），正加 +，负加 -"""
    if v is None:
        return '—'
    f = float(v)
    return ('+' if f > 0 else '') + f'{f:.{nd}f}'


def _beat_cls(v):
    """击败比率阈值着色：>50 用红(正/胜)，<50 用绿(弱)；=50/None 中性"""
    if v is None:
        return ''
    f = float(v)
    if f > 50:
        return ' hl-beat-up'
    if f < 50:
        return ' hl-beat-down'
    return ''


def _sign_cls(v):
    """按正负返回颜色类：正=红(col-up)，负=绿(col-down)"""
    if v is None:
        return ''
    if float(v) > 0:
        return ' col-up'
    if float(v) < 0:
        return ' col-down'
    return ''


def _rank(v):
    """排名显示：整数值去掉小数位"""
    if v is None:
        return '—'
    f = float(v)
    return str(int(f)) if f == int(f) else f'{f:g}'


# ============================================================
# 各章节 HTML
# ============================================================

def _cover_info(meta):
    parts = [
        f'<span>产品：{_s(meta.get("product_name"))}</span>',
        f'<span>份额：{_s(meta.get("sub_product_name"))}</span>',
        f'<span>登记编码：{_s(meta.get("product_code"))}</span>',
        f'<span>发行机构销售代码：{_s(meta.get("inst_sales_code"))}</span>',
        f'<span>发行机构：{_s(meta.get("issuing_institution"))}</span>',
    ]
    if meta.get('risk_level'):
        parts.append(f'<span>风险等级：{_s(meta.get("risk_level"))}</span>')
    return ''.join(parts)


def _overview_html(ov):
    bi = ov.get('basic_info') or {}
    rows = []
    for k in ['母产品名称', '子产品名称', '发行机构', '发行机构类型', '登记编码',
              '发行机构销售代码', '募集方式', '产品实际成立日期', '产品实际结束日期',
              '风险等级', '投资性质', '投资性质二级', '开放类型', '募集币种',
              '最短持有期限（天）', '是否多份额', '实际募集情况说明']:
        if k in bi and bi[k] not in (None, ''):
            rows.append(f'<tr><th>{k}</th><td>{_s(bi[k])}</td></tr>')

    ns = ov.get('nav_scale') or {}
    scale_txt = ''
    if ns.get('scale_amount') is not None:
        scale_txt = (f'{_num(ns["scale_amount"], 2)} {_s(ns.get("scale_unit","万元"))}'
                     f'（{_s(ns.get("scale_currency","人民币"))}）'
                     f' · {_s(ns.get("scale_type","测算规模"))} · 统计日期 {_s(ns.get("scale_date"))}')
    else:
        scale_txt = '暂无测算规模数据'

    since_ret = _pct(ov.get('since_inception_return'))

    return f"""
    <div class="grid2">
      <div><table><tbody>{''.join(rows)}</tbody></table></div>
      <div>
        <div class="sub-items">
          <span class="sub-item">最新单位净值：<b>{_num(ns.get('latest_nav'), 4)}</b>（{_s(ns.get('nav_date'))}）</span>
          <span class="sub-item">累计净值：<b>{_num(ns.get('nav_accumulated'), 4)}</b></span>
          <span class="sub-item">成立以来年化收益率：<b>{_pct(ov.get('since_inception_return'))}</b></span>
          <span class="sub-item">测算规模：<b>{_s(ns.get('scale_amount'))}</b>（{scale_txt}）</span>
        </div>
      </div>
    </div>
    {f'<div class="section-sub">{_s(ns.get("scale_stats_caliber"))}</div>' if ns.get('scale_stats_caliber') else ''}
    """


def _comprehensive_html(comp):
    def card(key):
        c = comp.get(key) or {}
        score = c.get('score')
        beat = c.get('beat_rate')
        tier1 = _s(c.get('tier1'))
        tier2 = c.get('tier2')
        t2span = f' <span class="tier code">{_s(tier2)}</span>' if tier2 else ''
        tcls = {'return_score': 't-return', 'risk_score': 't-risk',
                'comprehensive_score': 't-comp'}.get(key, '')
        dat = f' data-count="{score}" data-dec="2"' if score is not None else ''
        beat_txt = f'<span class="beat-text{_beat_cls(beat)}">{_pct(beat)}</span>' if beat is not None else ''
        return f"""
        <div class="score-card {tcls} reveal">
          <div class="score"{dat}>{_num(score)}</div>
          <div class="label">{_s(c.get('label'))}</div>
          <div><span class="tier">{tier1}</span>{t2span}</div>
          <div class="beat-row">{svg_progress(beat, label=c.get('label', ''))}{beat_txt}</div>
        </div>"""

    cards = ''.join(card(k) for k in ['return_score', 'risk_score', 'comprehensive_score'])

    subs = []
    for it in comp.get('score_sub_items') or []:
        subs.append(f'<span class="sub-item">{_s(it.get("label"))}：<b>{_num(it.get("score"))}</b></span>')

    conclusion = _s(comp.get('conclusion')) if comp.get('conclusion') else ''
    caliber = _s(comp.get('caliber')) if comp.get('caliber') else ''
    ra_html = _risk_adjusted_html(comp.get('risk_adjusted'))
    pc_html = _peer_compare_html(comp.get('peer_compare'), '同类/同期限对比 · 综合维度')

    return f"""
    {_stats_note(comp)}
    <div class="cards">{cards}</div>
    <div class="score-conclusion">{conclusion}</div>
    <div class="section-sub">精选细分指标</div>
    <div class="sub-items">{''.join(subs)}</div>
    {ra_html}
    {pc_html}
    <div class="caliber-note">{caliber}</div>
    """


def _return_html(ret):
    periods = ret.get('periods') or []
    labels = [p.get('period_label', p['period']) for p in periods]
    self_vals = [p.get('annualized_return') for p in periods]
    median_vals = [p.get('peer_median') for p in periods]

    chart = ''
    if labels:
        chart = svg_bars(
            labels,
            [{'name': '本产品', 'color': '#E5473A', 'values': self_vals},
             {'name': '同类中位数', 'color': '#E8A33D', 'values': median_vals}],
            title='各期年化收益率对比（本产品 vs 同类中位数）',
        )

    rows = []
    for p in periods:
        ar = p.get('annualized_return')
        pm = p.get('peer_median')
        diff = (ar - pm) if (ar is not None and pm is not None) else None
        rows.append(
            f'<tr><th>{_s(p.get("period_label", p["period"]))}</th>'
            f'<td class="{_sign_cls(ar).strip()}">{_pct_signed(ar)}</td>'
            f'<td class="col-peer">{_pct_signed(pm)}</td>'
            f'<td class="{_sign_cls(diff).strip()}">{_pct_signed(diff)}</td>'
            f'<td class="extrad">{_pct(p.get("beat_rate"))}</td>'
            f'<td class="extrad">{_rank(p.get("rank"))}</td></tr>'
        )

    return f"""
    {_stats_note(ret)}
    <div class="chart-holder">{chart or '<div class="empty">暂无收益数据</div>'}</div>
    <div style="overflow-x:auto"><table>
      <thead><tr><th>区间</th><th>本产品年化收益率</th><th>同类中位数</th><th>较同类中位数</th><th>击败比率（%）</th><th>同类排名</th></tr></thead>
      <tbody>{''.join(rows) or '<tr><td colspan="6">暂无收益数据</td></tr>'}</tbody>
    </table></div>
    {_peer_compare_html(ret.get('peer_compare'), '同类/同期限对比 · 收益维度')}
    """


def _risk_html(risk):
    periods = risk.get('periods') or []

    # 雷达图：近1年/成立以来 收益风险维度（用各期指标）
    radar_cats = ['收益', '风险控制', '波动', '夏普', '卡玛']
    radar_vals = []
    p1y = next((p for p in periods if p['period'] == '1y'), None)
    if p1y:
        radar_vals = [
            100 * max(0.0, min(1.0, (p1y.get('volatility') or 0) / 0.05)) if p1y.get('volatility') else 0,
            100 * max(0.0, min(1.0, abs((p1y.get('max_drawdown') or 0)) / 0.05)) if p1y.get('max_drawdown') else 0,
            100 * max(0.0, min(1.0, abs((p1y.get('downward_volatility') or 0)) / 0.05)) if p1y.get('downward_volatility') else 0,
            100 * max(0.0, min(1.0, (p1y.get('sharpe') or 0) / 3.0)) if p1y.get('sharpe') else 0,
            100 * max(0.0, min(1.0, (p1y.get('calmar') or 0) / 3.0)) if p1y.get('calmar') else 0,
        ]
    radar = svg_radar(radar_cats, radar_vals, title='近1年收益风险维度', color='#0FA86A') if p1y else ''

    rows = []
    for p in periods:
        pm = p.get('peer_median')
        beat = p.get('beat_rate')
        rows.append(
            f'<tr><th>{_s(p.get("period_label", p["period"]))}</th>'
            f'<td>{_pct(p.get("max_drawdown"))}</td>'
            f'<td>{_pct(p.get("volatility"))}</td>'
            f'<td>{_pct(p.get("downward_volatility"))}</td>'
            f'<td class="{_beat_cls(beat).strip()}">{_pct(pm) if pm is not None else "—"}</td>'
            f'<td class="{_beat_cls(beat).strip()}">{_pct(beat) if beat is not None else "—"}</td></tr>'
        )

    return f"""
    {_stats_note(risk)}
    <div class="grid2">
      <div class="chart-holder">{radar or '<div class="empty">暂无雷达数据</div>'}</div>
      <div><table>
        <thead><tr><th>区间</th><th>最大回撤</th><th>波动率</th><th>下行波动率</th><th>同类中位数<br>(回撤)</th><th>击败</th></tr></thead>
        <tbody>{''.join(rows) or '<tr><td colspan="6">暂无风险数据</td></tr>'}</tbody>
      </table></div>
    </div>
    {_peer_compare_html(risk.get('peer_compare'), '同类/同期限对比 · 风险维度')}
    """


def _nav_html(nav):
    if not nav.get('available'):
        return f'{_stats_note(nav)}<div class="empty">暂无该份额净值数据</div>'
    chart = svg_line(
        nav.get('dates') or [],
        [{'name': '单位净值', 'color': '#E5473A', 'values': nav.get('unit_nav') or []},
         {'name': '累计净值', 'color': '#E1732F', 'values': nav.get('accumulated_nav') or []}],
        title='份额净值走势（成立以来）',
    )
    return f'{_stats_note(nav)}<div class="chart-holder">{chart}</div>'


def _conclusion_html(conclusion):
    strengths = ''.join(f'<span class="tag good">{_s(s)}</span>' for s in conclusion.get('strengths') or [])
    weaknesses = ''.join(f'<span class="tag bad">{_s(s)}</span>' for s in conclusion.get('weaknesses') or [])
    notes = ''.join(f'<span class="tag">{_s(n)}</span>' for n in conclusion.get('risk_notes') or [])
    return f"""
    <div class="summary">{_s(conclusion.get('summary'))}</div>
    <div class="section-sub">亮点</div><div class="tags">{strengths or '<span class="muted">—</span>'}</div>
    <div class="section-sub">待关注</div><div class="tags">{weaknesses or '<span class="muted">—</span>'}</div>
    <div class="section-sub">风险提示</div><div class="tags">{notes or '<span class="muted">—</span>'}</div>
    <div class="disclaimer">{_s(conclusion.get('caliber_disclaimer'))}</div>
    <div class="disclaimer">{_s(conclusion.get('disclaimer'))}</div>
    """


# ============================================================
# 渲染主函数
# ============================================================

def render_content(content: dict, template_path: str = None) -> str:
    """渲染成稿 HTML。"""
    if template_path is None:
        template_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'report_template.html')
    with open(template_path, 'r', encoding='utf-8') as f:
        tpl = f.read()

    meta = content.get('meta') or {}
    cover = content.get('cover') or {}

    replacements = {
        '{{TITLE}}': _s(cover.get('report_title')),
        '{{SUBTITLE}}': _s(cover.get('subtitle')),
        '{{PRODUCT_INFO}}': _cover_info(meta),
        '{{CALIBER_TIP}}': _s(cover.get('caliber_tip')),
        '{{SUMMARY}}': _s(cover.get('summary')),
        '{{PRODUCT_NAME}}': _s(meta.get('product_name')),
        '{{OVERVIEW}}': _overview_html(content.get('overview') or {}),
        '{{COMPREHENSIVE}}': _comprehensive_html(content.get('comprehensive') or {}),
        '{{RETURN}}': _return_html(content.get('return_performance') or {}),
        '{{RISK}}': _risk_html(content.get('risk_performance') or {}),
        '{{NAV}}': _nav_html(content.get('net_value_trend') or {}),
        '{{CONCLUSION}}': _conclusion_html(content.get('conclusion') or {}),
        '{{GENERATED_AT}}': meta.get('generated_at', ''),
    }
    for k, v in replacements.items():
        tpl = tpl.replace(k, v)
    return tpl


def render_to_file(content: dict, html_path: str, template_path: str = None) -> str:
    """渲染并写入 html 文件，返回路径。"""
    html = render_content(content, template_path)
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html)
    return html_path


# ============================================================
# 设计对接说明.md（供 design 模式/未来 MCP 交接）
# ============================================================

def generate_design_spec(content: dict) -> str:
    """生成 设计对接说明.md 文本。"""
    meta = content.get('meta') or {}
    sections = []
    sections.append('# 设计对接说明（智评·单产品深度评价报告）\n')
    sections.append(f'- 报告标题：{_s(content.get("cover", {}).get("report_title"))}')
    sections.append(f'- 产品：{_s(meta.get("product_name"))}（份额：{_s(meta.get("sub_product_name"))}）')
    sections.append(f'- 登记编码：{_s(meta.get("product_code"))} ｜ 发行机构销售代码：{_s(meta.get("inst_sales_code"))}')
    sections.append('- **口径提示**：评价按登记编码口径生成；净值/规模/曲线按份额口径取数，二者可能有差异。')
    sections.append('\n## 章节与视觉元素\n')
    element_map = [
        ('产品概览', '基础信息表 + 净值/测算规模卡；测算规模须标注"测算规模"与最新统计日期', 'overview.basic_info / overview.nav_scale'),
        ('综合评价', '三大评分卡（收益/风险/综合）：大数字 + 分档徽章 + 击败比率进度条 + 精选细分指标 + 夏普/卡玛（风险调整后收益）+ 综合维度同类/同期限对比', 'comprehensive.return_score/risk_score/comprehensive_score/score_sub_items/risk_adjusted/peer_compare'),
        ('收益表现', '各期年化收益率对比柱状图（本产品 vs 同类中位数）+ 指标表 + 收益维度同类/同期限对比', 'return_performance.periods[] / peer_compare'),
        ('风险表现', '回撤/波动/下行波动率/低于净值比率指标卡 + 收益风险雷达图；**不含信息比率，不含夏普/卡玛**', 'risk_performance.periods[] / peer_compare'),
        ('份额净值走势', '份额口径的 单位净值+累计净值 折线（成立以来）', 'net_value_trend.dates/unit_nav/accumulated_nav'),
        ('结论', '结构化亮点/待关注/风险提示 + **口径差异声明** + 免责声明', 'conclusion.summary/strengths/weaknesses/risk_notes/caliber_disclaimer'),
    ]
    for title, desc, path in element_map:
        sections.append(f'### {title}\n- 需要的视觉元素：{desc}\n- 数据 JSON 路径：`{path}`\n')
    sections.append('## 样式偏好\n- 参考配色：互联网金融风（品牌蓝 #2A5BFF、深蓝 #0B2E8A、浅紫蓝 #EDF2FF）。**中国金融色语义：红=正收益/上涨（#E5473A），绿=负收益/风险（#0FA86A）**；琥珀橙 #FFAF45 表示同类对比中性色。')
    sections.append('- 版式：渐变 Hero 封面 + 章节卡片 + 数据卡片化；顶部章节快捷导航；加载入场动效。')
    sections.append('- 响应式：电脑版多栏详细；手机版单栏压缩、表格横向滚动查看。')
    sections.append('- 约束：单文件自包含（内嵌数据、内联 SVG/CSS/JS）、无外部资源、可独立打开。')
    return '\n'.join(sections)


# 供 test / CLI 打印内容
def _json_default(o):
    """JSON 序列化兜底：date/datetime → 字符串；numpy 标量 → python 标量"""
    import datetime as _dt
    if isinstance(o, (_dt.date, _dt.datetime)):
        return o.strftime('%Y-%m-%d') if isinstance(o, _dt.date) else o.strftime('%Y-%m-%d %H:%M:%S')
    try:
        import numpy as np
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
    except Exception:
        pass
    raise TypeError(f'Object of type {type(o).__name__} is not JSON serializable')


def dump_content_json(content: dict, path: str) -> str:
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(content, f, ensure_ascii=False, indent=2, default=_json_default)
    return path
