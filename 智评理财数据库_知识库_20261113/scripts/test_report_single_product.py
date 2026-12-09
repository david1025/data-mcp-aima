#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_report_single_product - 单产品评价报告 单元测试
version: v1.0

覆盖:
  1. report_json_schema   内容契约校验（必填/口径/无信息比率/测算规模/净值窗口）
  2. report_content_builder 8 章组装（mock 外部数据）
  3. report_conclusion    结论文案生成
  4. report_html_renderer 渲染成稿（HTML 占位符替换、设计说明生成）
  5. report_charts        SVG 图表生成

运行: python -m pytest scripts/test_report_single_product.py -v
"""

import os
import sys
import unittest

try:
    import kb_path  # noqa: F401
except ImportError:
    _KB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kb_path.py')
    if os.path.exists(_KB):
        import importlib.util
        _spec = importlib.util.spec_from_file_location('kb_path', _KB)
        if _spec and _spec.loader:
            _mod = importlib.util.module_from_spec(_spec)
            sys.modules.setdefault('kb_path', _mod)
            _spec.loader.exec_module(_mod)

# scripts 加入 sys.path
_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

from report_json_schema import validate_report_content
from report_content_builder import build_report_content
from report_conclusion import generate_conclusion
from report_html_renderer import render_content, generate_design_spec, _return_html, _risk_html, _risk_adjusted_html, _pct_signed, _sign_cls
from report_charts import svg_progress, svg_bars, svg_line, svg_radar


def _mock_product():
    return {
        'sub_id': 'S0001', 'product_id': 'P0001', 'product_code': 'C123456789',
        'inst_sales_code': 'SALE001', 'sub_product_name': '某某理财01号（A类）',
        'product_name': '某某理财01号', 'org_id': 111, 'org_abbreviation': '某某理财公司',
        'match_note': '按"SALE001"匹配到 1 个份额，直接采用',
    }


def _mock_base_info():
    return {
        '产品ID': 'P0001', '子产品ID': 'S0001', '登记编码': 'C123456789',
        '发行机构销售代码': 'SALE001', '母产品名称': '某某理财01号',
        '子产品名称': '某某理财01号（A类）', '发行机构类型': '理财公司',
        '发行机构': '某某理财公司', '募集方式': '公募', '产品实际成立日期': '2024-01-01',
        '产品实际结束日期': None, '实际募集情况说明': '正常', '风险等级': '二级（中低风险）',
        '投资性质': '固定收益类', '投资性质二级': '固收增强类', '开放类型': '定开型',
        '募集币种': '人民币', '最短持有期限（天）': '30', '是否初始份额': '是',
        '是否多份额': '是', '子产品主标识': '是',
    }


def _mock_es_record():
    return {
        'peerProductType': '固收增强类', 'peerSameTermProductType': '固收增强类-定开',
        'returnPredictionModelScore': 73.18, 'returnPredictionTier1': '中等', 'returnPredictionTier2': 'Y13',
        'returnPredictionModelScore_peerBeatRate': 50.45,
        'riskPredictionModelScore': 86.03, 'riskPredictionTier1': '很好', 'riskPredictionTier2': 'R4',
        'riskPredictionModelScore_peerBeatRate': 61.09,
        'comprehensivePredictionModelScore': 79.87, 'comprehensivePredictionTier1': '中等', 'comprehensivePredictionTier2': 'C14',
        'comprehensivePredictionModelScore_peerBeatRate': 56.78,
        'absoluteReturnPerformanceScore': 84.1, 'drawdownPerformanceScore': 88.6,
        'volatilityPerformanceScore': 86.3, 'comprehensiveQuantitativeIndicatorScore': 87.0,
        'scaleManagementCapabilityScore': 82.5,
        '1m_annualizedReturn': 1.29, '1m_maxDrawdown': -1.2, '1m_volatility': 2.1,
        '1m_sharpeRatio': 1.42, '1m_calmarRatio': 2.10,
        '6m_annualizedReturn': 1.80, '6m_maxDrawdown': -2.0, '6m_volatility': 2.8,
        '6m_sharpeRatio': 1.30, '6m_calmarRatio': 1.90,
        '1y_annualizedReturn': 3.12, '1y_maxDrawdown': -3.05, '1y_volatility': 4.20,
        '1y_sharpeRatio': 1.55, '1y_calmarRatio': 2.35,
        'sinceInception_annualizedReturn': 3.20, 'sinceInception_maxDrawdown': -4.0,
        'sinceInception_volatility': 5.5, 'sinceInception_sharpeRatio': 1.60,
        'sinceInception_calmarRatio': 2.50,
        '1m_annualizedReturn_peer_median': 1.05, '1m_annualizedReturn_peer_rank': 120,
        '1m_annualizedReturn_peer_beatRate': 0.65,
        '6m_annualizedReturn_peer_median': 1.60, '6m_annualizedReturn_peer_rank': 88,
        '6m_annualizedReturn_peer_beatRate': 0.71,
        'sinceInception_annualizedReturn_peer_median': 3.00, 'sinceInception_annualizedReturn_peer_rank': 25,
        'sinceInception_annualizedReturn_peer_beatRate': 0.80,
        '1y_annualizedReturn_peer_median': 2.90, '1y_annualizedReturn_peer_rank': 34,
        '1y_annualizedReturn_peer_beatRate': 0.79,
        '1y_maxDrawdown_peer_median': -3.50, '1y_maxDrawdown_peer_rank': 24,
        '1y_maxDrawdown_peer_beatRate': 0.76,
        '1y_sharpeRatio_peer_median': 1.40, '1y_sharpeRatio_peer_rank': 31,
        '1y_sharpeRatio_peer_beatRate': 0.70,
        '3y_annualizedReturn_peer_median': 2.60, '3y_annualizedReturn_peer_p25': 2.20,
        '3y_annualizedReturn_peer_p75': 3.10,
        '__join_mode': 'sub_id',
    }


def _mock_nav():
    from datetime import date
    return {
        'available': True,
        'caliber': '份额净值口径：sub_id=S0001',
        'dates': ['2024-01-01', '2024-06-01', '2025-01-01', '2026-08-29'],
        'unit_nav': [1.0000, 1.0100, 1.0200, 1.0234],
        'accumulated_nav': [1.0000, 1.0300, 1.0600, 1.0490],
        'scope': {'start': '2024-01-01', 'end': '2026-08-29', 'window': 'since_inception'},
    }


def _mock_scale():
    return {'scale_type': '测算规模', 'scale_amount': 123456.0, 'scale_unit': '万元',
            'scale_currency': '人民币', 'scale_date': '2026-08-29', 'scale_source': '测算'}


def _build_valid_content():
    return build_report_content(_mock_product(), _mock_base_info(), _mock_es_record(),
                                _mock_nav(), _mock_scale())


# ============================================================
# 1. schema 校验
# ============================================================

class TestReportJsonSchema(unittest.TestCase):
    def test_valid_content_passes(self):
        content = _build_valid_content()
        self.assertEqual(validate_report_content(content), [])

    def test_missing_inst_sales_code(self):
        content = _build_valid_content()
        content['meta']['inst_sales_code'] = ''
        self.assertTrue(any('inst_sales_code' in e for e in validate_report_content(content)))

    def test_information_ratio_rejected(self):
        content = _build_valid_content()
        content['risk_performance']['periods'][0]['information_ratio'] = 0.3
        self.assertTrue(any('information_ratio' in e for e in validate_report_content(content)))

    def test_scale_type_required(self):
        content = _build_valid_content()
        content['overview']['nav_scale']['scale_type'] = '存续规模'
        self.assertTrue(any('测算规模' in e for e in validate_report_content(content)))

    def test_missing_section(self):
        content = _build_valid_content()
        del content['net_value_trend']
        self.assertTrue(any('net_value_trend' in e for e in validate_report_content(content)))


# ============================================================
# 2. content builder
# ============================================================

class TestReportContentBuilder(unittest.TestCase):
    def test_eight_chapters(self):
        c = _build_valid_content()
        for key in ['meta', 'cover', 'overview', 'comprehensive', 'return_performance',
                    'risk_performance', 'net_value_trend', 'conclusion']:
            self.assertIn(key, c)

    def test_meta_fields(self):
        m = _build_valid_content()['meta']
        self.assertEqual(m['inst_sales_code'], 'SALE001')
        self.assertEqual(m['sub_product_name'], '某某理财01号（A类）')
        self.assertEqual(m['product_code'], 'C123456789')
        self.assertTrue(m['caliber_note'])

    def test_score_cards_round(self):
        comp = _build_valid_content()['comprehensive']
        self.assertEqual(comp['comprehensive_score']['score'], 79.87)
        self.assertEqual(comp['comprehensive_score']['beat_rate'], 56.78)
        self.assertEqual(comp['comprehensive_score']['tier2'], 'C14')
        self.assertEqual(comp['return_score']['score'], 73.18)
        self.assertEqual(comp['return_score']['tier2'], 'Y13')
        self.assertEqual(comp['risk_score']['score'], 86.03)
        self.assertEqual(comp['risk_score']['tier2'], 'R4')

    def test_score_caliber_and_conclusion(self):
        comp = _build_valid_content()['comprehensive']
        self.assertTrue(comp['caliber'])
        self.assertIn('评级结论', comp['conclusion'])
        self.assertIn('C14', comp['conclusion'])

    def test_return_performance_beat_rank_all_periods(self):
        periods = _build_valid_content()['return_performance']['periods']
        self.assertGreaterEqual(len(periods), 3)
        for p in periods:
            with self.subTest(period=p['period']):
                self.assertIsNotNone(p['beat_rate'], f'{p["period"]} 缺少击败比率')
                self.assertIsNotNone(p['rank'], f'{p["period"]} 缺少同类排名')

    def test_risk_perf_no_information_ratio(self):
        risk = _build_valid_content()['risk_performance']
        for p in risk['periods']:
            self.assertNotIn('information_ratio', p)

    def test_risk_beat_rate_present(self):
        c = _build_valid_content()
        for p in c['risk_performance']['periods']:
            self.assertIn('beat_rate', p)
            self.assertIn('rank', p)
        for p in c['comprehensive']['risk_adjusted']['periods']:
            self.assertIn('beat_rate', p)

    def test_nav_scale_estimated(self):
        ns = _build_valid_content()['overview']['nav_scale']
        self.assertEqual(ns['scale_type'], '测算规模')
        self.assertTrue(ns['scale_date'])

    def test_nav_window_since_inception(self):
        nv = _build_valid_content()['net_value_trend']
        self.assertEqual(nv['scope']['window'], 'since_inception')


# ============================================================
# 3. conclusion
# ============================================================

class TestReportConclusion(unittest.TestCase):
    def test_generate_conclusion(self):
        comp = _build_valid_content()['comprehensive']
        ret = _build_valid_content()['return_performance']
        risk = _build_valid_content()['risk_performance']
        conclusion = generate_conclusion(comp, ret, risk, None, '二级（中低风险）',
                                         'C123456789', 'S0001')
        self.assertTrue(conclusion['summary'])
        self.assertTrue(conclusion['strengths'])
        self.assertIn('C123456789', conclusion['caliber_disclaimer'])
        self.assertTrue(conclusion['disclaimer'])

    def test_embed_peer_compare_and_risk_adjusted(self):
        c = _build_valid_content()
        self.assertTrue(c['comprehensive']['risk_adjusted']['periods'])
        self.assertIsInstance(c['comprehensive']['peer_compare']['rows'], list)
        self.assertIsInstance(c['return_performance']['peer_compare']['rows'], list)
        self.assertIsInstance(c['risk_performance']['peer_compare']['rows'], list)

    def test_risk_no_sharpe_calmar(self):
        for p in _build_valid_content()['risk_performance']['periods']:
            self.assertNotIn('sharpe', p)
            self.assertNotIn('calmar', p)


# ============================================================
# 4. renderer
# ============================================================

class TestReportHtmlRenderer(unittest.TestCase):
    def test_render_content(self):
        c = _build_valid_content()
        html = render_content(c, os.path.join(_SCRIPTS, 'report_template.html'))
        self.assertIn('智评·理财产品深度评价报告', html)
        self.assertIn('产品概览', html)
        self.assertIn('综合评价', html)
        self.assertIn('conclusion', 'conclusion')
        # 无残留占位符
        self.assertNotIn('{{', html)

    def test_render_chart_svg_present(self):
        c = _build_valid_content()
        html = render_content(c, os.path.join(_SCRIPTS, 'report_template.html'))
        self.assertIn('<svg', html)

    def test_design_spec(self):
        spec = generate_design_spec(_build_valid_content())
        self.assertIn('设计对接说明', spec)
        self.assertIn('net_value_trend', spec)
        self.assertIn('评价', spec)

    def test_pct_signed_and_sign_cls(self):
        self.assertEqual(_pct_signed(0.007101885794), '+0.71%')
        self.assertEqual(_pct_signed(-0.0067), '-0.67%')
        self.assertEqual(_pct_signed(None), '—')
        self.assertEqual(_sign_cls(0.0071), ' col-up')
        self.assertEqual(_sign_cls(-0.0067), ' col-down')
        self.assertEqual(_sign_cls(None), '')

    def test_return_table_color_and_diff(self):
        ret = {'periods': [
            {'period': '1m', 'period_label': '近1月',
             'annualized_return': 0.0071, 'peer_median': 0.0138, 'beat_rate': None, 'rank': None},
            {'period': '1y', 'period_label': '近1年',
             'annualized_return': -0.02, 'peer_median': 0.01, 'beat_rate': 0.22, 'rank': '5'},
        ]}
        html = _return_html(ret)
        # 正收益 → 红，负收益 → 绿
        self.assertIn('col-up', html)
        self.assertIn('col-down', html)
        # 差值列展示 + 符号
        self.assertIn('较同类中位数', html)
        self.assertIn('-0.67%', html)   # 0.0071 - 0.0138
        self.assertIn('-3.00%', html)   # -0.02 - 0.01

    def test_risk_adjusted_sharpe_calmar_color(self):
        ra = {'periods': [
            {'period': '1y', 'period_label': '近1年', 'sharpe': 1.55, 'calmar': -0.8},
        ]}
        html = _risk_adjusted_html(ra)
        self.assertIn('col-up', html)    # 夏普 1.55 正 → 红
        self.assertIn('col-down', html)  # 卡玛 -0.8 负 → 绿
        self.assertIn('+1.55', html)
        self.assertIn('-0.80', html)


# ============================================================
# 5. charts
# ============================================================

class TestReportCharts(unittest.TestCase):
    def test_progress(self):
        self.assertTrue(svg_progress(85).startswith('<svg'))

    def test_bars(self):
        svg = svg_bars(['1月', '1年'], [{'name': 'a', 'color': '#4472C4', 'values': [1.0, 2.0]}])
        self.assertTrue(svg.startswith('<svg'))

    def test_line(self):
        svg = svg_line(['2024-01-01', '2025-01-01'], [{'name': 'a', 'color': '#4472C4', 'values': [1.0, 2.0]}])
        self.assertTrue(svg.startswith('<svg'))

    def test_radar(self):
        svg = svg_radar(['收益', '风险', '波动'], [80, 60, 50])
        self.assertTrue(svg.startswith('<svg'))


if __name__ == '__main__':
    unittest.main()
