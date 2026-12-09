#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
report_charts - 单产品评价报告 - 内联 SVG 图表生成
version: v1.0

生成 进度条 / 柱状比较 / 净值折线 / 收益风险雷达 的内联 SVG 字符串，
保证报告离线、无外部 CDN/JS 依赖。所有函数返回可直接嵌入 HTML 的 <svg> 字符串。
"""

__version__ = '1.0.0'

import math

# 配色（C端暖调：暖陶杏主色 + 琥珀同类 + 红涨绿跌）
_PRIMARY = '#E1732F'        # 暖陶杏（品牌主色 / 综合）
_ACCENT = '#E8A33D'         # 暖琥珀（同类对比中性）
_LIGHT = '#FBEADF'          # 主色浅
_LIGHT_BLUE = '#FDF3EA'     # 主色更浅（进度条底）
_GRAY = '#9C9284'           # 中性灰
_TEXT = '#2C261E'


def _esc(v):
    """简易 HTML 转义"""
    return str(v if v is not None else '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def svg_progress(percent, label='', width=280, height=16):
    """击败比率进度条，percent 为 0-100"""
    percent = 0 if percent is None else max(0.0, min(100.0, float(percent)))
    fill_w = (percent / 100.0) * width
    text_x = width + 8
    return (
        f'<svg viewBox="0 0 {width + 54} {height}" width="{width + 54}" height="{height}" '
        f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{_esc(label)} {_esc(percent)}%">'
        f'<rect x="0" y="0" width="{width}" height="{height}" rx="4" fill="{_LIGHT_BLUE}"/>'
        f'<rect x="0" y="0" width="{fill_w}" height="{height}" rx="4" fill="{_PRIMARY}"/>'
        f'<text x="{text_x}" y="{height - 4}" font-size="12" fill="{_TEXT}" '
        f'font-family="sans-serif">{_esc(round(percent, 1))}%</text>'
        f'</svg>'
    )


def svg_bars(labels, series, title='', height=200, bar_width=26):
    """分组柱状图。labels: [str]；series: [{name,color,values:[float]}]"""
    if not labels or not series:
        return ''
    n = len(labels)
    group = len(series)
    pad = 28
    chart_w = max(120, n * (group * bar_width + 14))
    plot_w = chart_w - pad - 40
    all_vals = [abs(v) for s in series for v in s['values'] if v is not None]
    max_val = max(all_vals) if all_vals else 1
    max_val = max_val or 1
    plot_h = height - pad - 22

    parts = [f'<svg viewBox="0 0 {chart_w} {height}" width="{chart_w}" height="{height}" '
             f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{_esc(title)}">']
    if title:
        parts.append(f'<text x="{pad}" y="14" font-size="12" fill="{_TEXT}" font-family="sans-serif">{_esc(title)}</text>')

    # 网格 + 纵轴
    for gi in range(5):
        v = max_val * gi / 4.0
        y = pad + plot_h - plot_h * (v / max_val)
        parts.append(f'<line x1="{pad}" y1="{y:.1f}" x2="{pad + plot_w}" y2="{y:.1f}" '
                     f'stroke="{_GRAY}" stroke-width="0.6" />')
        parts.append(f'<text x="{pad - 4}" y="{y + 3:.1f}" font-size="9" text-anchor="end" '
                     f'fill="{_GRAY}" font-family="sans-serif">{v:.2f}</text>')

    # 分组柱
    for i, lab in enumerate(labels):
        base_x = pad + i * (group * bar_width + 14) + 4
        for si, s in enumerate(series):
            val = s['values'][i]
            if val is None:
                continue
            val = float(val)
            h = plot_h * abs(val) / max_val
            x = base_x + si * bar_width
            y = pad + plot_h - h
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width}" height="{h:.1f}" '
                         f'rx="2" fill="{s["color"]}" />')
        parts.append(f'<text x="{base_x + group * bar_width / 2:.1f}" y="{pad + plot_h + 12}" '
                     f'font-size="10" text-anchor="middle" fill="{_TEXT}" font-family="sans-serif">{_esc(lab)}</text>')

    # 图例
    lx = pad
    ly = pad + plot_h + 26
    for s in series:
        parts.append(f'<rect x="{lx}" y="{ly}" width="10" height="10" fill="{s["color"]}" />')
        parts.append(f'<text x="{lx + 14}" y="{ly + 9}" font-size="10" fill="{_TEXT}" '
                     f'font-family="sans-serif">{_esc(s["name"])}</text>')
        lx += 14 + 14 * len(s['name']) + 14

    parts.append('</svg>')
    return ''.join(parts)


def svg_line(dates, series, height=240, width=560, title=''):
    """折线图。dates: [str] 仅取首尾均匀展示；series: [{name,color,values:[float]}]"""
    if not dates or not series:
        return ''
    pad_l, pad_r, pad_t, pad_b = 44, 12, 22, 26
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    n = len(dates)
    all_vals = [v for s in series for v in s['values'] if v is not None]
    if not all_vals:
        return ''
    vmin, vmax = min(all_vals), max(all_vals)
    if vmin == vmax:
        vmax += 1e-6

    def xy(i, v):
        x = pad_l + (plot_w * i / (n - 1 if n > 1 else 1))
        y = pad_t + plot_h - plot_h * ((v - vmin) / (vmax - vmin))
        return x, y

    parts = [f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
             f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{_esc(title)}">']
    if title:
        parts.append(f'<text x="{pad_l}" y="14" font-size="12" fill="{_TEXT}" font-family="sans-serif">{_esc(title)}</text>')

    # 网格
    for gi in range(5):
        v = vmin + (vmax - vmin) * gi / 4.0
        y = pad_t + plot_h - plot_h * (gi / 4.0)
        parts.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{pad_l + plot_w}" y2="{y:.1f}" stroke="{_GRAY}" stroke-width="0.6"/>')
        parts.append(f'<text x="{pad_l - 4}" y="{y + 3:.1f}" font-size="9" text-anchor="end" fill="{_GRAY}" font-family="sans-serif">{v:.4f}</text>')

    for s in series:
        pts = []
        for i, v in enumerate(s['values']):
            if v is None:
                continue
            x, y = xy(i, v)
            pts.append(f'{x:.1f},{y:.1f}')
        if pts:
            parts.append(f'<polyline points="{" ".join(pts)}" fill="none" '
                         f'stroke="{s["color"]}" stroke-width="2" />')
            # 数据点
            for i, v in enumerate(s['values']):
                if v is None:
                    continue
                x, y = xy(i, v)
                parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2" fill="{s["color"]}" />')

    # 时间刻度
    for i in range(n):
        if i % max(1, n // 6) == 0:
            x, _ = xy(i, vmin)
            parts.append(f'<text x="{x:.1f}" y="{pad_t + plot_h + 14}" font-size="9" '
                         f'text-anchor="middle" fill="{_GRAY}" font-family="sans-serif">{_esc(dates[i])}</text>')

    # 图例
    lx = pad_l
    ly = 14
    for s in series:
        parts.append(f'<rect x="{lx}" y="{ly}" width="10" height="10" fill="{s["color"]}" />')
        parts.append(f'<text x="{lx + 14}" y="{ly + 9}" font-size="10" fill="{_TEXT}" font-family="sans-serif">{_esc(s["name"])}</text>')
        lx += 14 + 14 * len(s['name']) + 16

    parts.append('</svg>')
    return ''.join(parts)


def svg_radar(categories, values, max_value=100.0, size=230, title='', color=None):
    """雷达图。categories: [str]；values: [float]"""
    color = color or _PRIMARY
    n = len(categories)
    if n < 3 or not values:
        return ''
    cx = cy = size / 2
    radius = size / 2 - 30
    angle_step = 2 * math.pi / n

    def point(idx, r):
        ang = -math.pi / 2 + idx * angle_step
        return cx + r * math.cos(ang), cy + r * math.sin(ang)

    parts = [f'<svg viewBox="0 0 {size} {size}" width="{size}" height="{size}" '
             f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{_esc(title)}">']
    if title:
        parts.append(f'<text x="{cx}" y="14" font-size="12" text-anchor="middle" fill="{_TEXT}" '
                     f'font-family="sans-serif">{_esc(title)}</text>')

    # 网格环
    for ring in (0.25, 0.5, 0.75, 1.0):
        pts = []
        for idx in range(n):
            x, y = point(idx, radius * ring)
            pts.append(f'{x:.1f},{y:.1f}')
        parts.append(f'<polygon points="{" ".join(pts)}" fill="none" stroke="{_GRAY}" stroke-width="0.6" '
                     f'stroke-opacity="0.5" />')

    # 轴线
    for idx in range(n):
        x, y = point(idx, radius)
        parts.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="{_GRAY}" stroke-width="0.6" />')
        lx, ly = point(idx, radius + 12)
        parts.append(f'<text x="{lx:.1f}" y="{ly + 4:.1f}" font-size="9" text-anchor="middle" '
                     f'fill="{_TEXT}" font-family="sans-serif">{_esc(categories[idx])}</text>')

    # 数值多边形
    pts = []
    for idx in range(n):
        r = radius * max(0.0, min(1.0, float(values[idx]) / max_value))
        x, y = point(idx, r)
        pts.append(f'{x:.1f},{y:.1f}')
    parts.append(f'<polygon points="{" ".join(pts)}" fill="{color}" fill-opacity="0.25" '
                 f'stroke="{color}" stroke-width="2" />')
    for idx in range(n):
        r = radius * max(0.0, min(1.0, float(values[idx]) / max_value))
        x, y = point(idx, r)
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.5" fill="{color}" />')

    parts.append('</svg>')
    return ''.join(parts)
