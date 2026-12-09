# -*- coding: utf-8 -*-
"""
test_c078_metric_block_window_col - 指标块说明"时间窗口覆盖率"列查找契约测试

冻结 v2.6.1 修复：检查报告"指标块说明"章节中，收益率块的各时间窗口
非空数/覆盖率统计必须命中实际列（列名形如"近1月年化收益率（%）"），
不得再显示"无该列"。

背景：_auto_derive_metric_blocks 对收益率列名做了"年化"归一化，
但覆盖率统计处仍按 `{窗口}{块名}（%）` 精确拼接（"近1月收益率（%）"），
与真实列名"近1月年化收益率（%）"不一致，导致收益率块所有窗口显示"无该列"。
修复引入 _find_metric_window_col 统一列查找口径。
"""
import pandas as pd
from types import SimpleNamespace

from scripts.check_report_generator import (
    _build_metric_block_section,
    _find_metric_window_col,
)


def _fake_report(metric_blocks):
    return SimpleNamespace(summary={'metric_blocks': metric_blocks})


def _blocks_dict():
    """构造与 _auto_derive_metric_blocks 输出一致的指标块元数据。"""
    return [
        {
            'name': '收益率',
            'stat_date_col': '收益率统计日期',
            'need_x100': False,
            'windows': ['近1月', '近3月', '成立以来'],
            'source_tables': 'annualized_{compound,simple}_return + this_month_supplement_return',
        },
        {
            'name': '最大回撤',
            'stat_date_col': '最大回撤统计日期',
            'need_x100': True,
            'windows': ['近1月', '近3月', '成立以来'],
            'source_tables': 'max_drawdown + this_month_supplement_risk',
        },
    ]


def _sample_df():
    """构造含收益率块（年化收益率列）与最大回撤块列名的样例数据。"""
    return pd.DataFrame({
        '产品ID': ['p1', 'p2', 'p3'],
        '子产品ID': ['s1', 's2', 's3'],
        '收益率统计日期': ['2026-07-17'] * 3,
        '近1月年化收益率（%）': [1.5, None, 2.3],
        '近3月年化收益率（%）': [2.0, 1.8, None],
        '成立以来年化收益率（%）': [3.1, 2.9, 3.4],
        '最大回撤统计日期': ['2026-07-17'] * 3,
        '近1月最大回撤（%）': [0.5, 0.8, 0.6],
        '近3月最大回撤（%）': [1.2, 1.0, 1.4],
        '成立以来最大回撤（%）': [2.0, 1.9, 2.2],
    })


# ------------------------------------------------------------
# _find_metric_window_col 单元测试
# ------------------------------------------------------------

def test_find_metric_window_col_yield_block_matches_annualized_col():
    """收益率块：'近1月' 必须命中 '近1月年化收益率（%）'（块名'收益率'，实际列名带'年化'）。"""
    df = _sample_df()
    col = _find_metric_window_col(df, '近1月', '收益率')
    assert col == '近1月年化收益率（%）'


def test_find_metric_window_col_drawdown_block_matches_exact_col():
    """最大回撤块：'近1月' 必须命中 '近1月最大回撤（%）'（精确拼接，回归保护）。"""
    df = _sample_df()
    col = _find_metric_window_col(df, '近1月', '最大回撤')
    assert col == '近1月最大回撤（%）'


def test_find_metric_window_col_missing_returns_none():
    """未命中时返回 None（如不存在的窗口）。"""
    df = _sample_df()
    assert _find_metric_window_col(df, '近7日', '收益率') is None


# ------------------------------------------------------------
# _build_metric_block_section 集成测试
# ------------------------------------------------------------

def test_metric_block_section_yield_blocks_show_non_null_counts():
    """收益率块必须输出各窗口非空数与覆盖率，禁止'无该列'。"""
    df = _sample_df()
    lines = _build_metric_block_section(_fake_report(_blocks_dict()), df)
    text = '\n'.join(lines)

    assert '**收益率块**（总行数 3）：' in text
    assert '| 近1月 | 2 | 66.7% |' in text
    assert '| 近3月 | 2 | 66.7% |' in text
    assert '| 成立以来 | 3 | 100.0% |' in text
    assert '（无该列）' not in text

    assert '**最大回撤块**（总行数 3）：' in text
    assert '| 近1月 | 3 | 100.0% |' in text
