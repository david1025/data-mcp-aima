# -*- coding: utf-8 -*-
"""
test_c083_asset_amount_proportion_zero_consistency - R091 契约测试

冻结 2026-09-14（国有理财公司底层资产统计复盘）新增检查规则：

R091 底层资产分类金额与占比零值一致性检查（shelf_and_distributor_rules.py）：
  仅当"分类金额（万元）"与"分类资产总值占比（%）"**均为有效数字**时，零/非零状态必须一致：
    - 同时为 0        → 通过（未持有该类别）
    - 同时不为 0      → 通过（持有该类别）
    - 任一侧为空值    → 通过（不判异常；2026-09-14 用户反馈修正）
    - 均为数字且一个为 0、另一个不为 0 → 异常（需核查底层数据）
"""
import pandas as pd

from scripts.check_rules.shelf_and_distributor_rules import (
    check_asset_amount_proportion_zero_consistency,
)

AMT = '底层资产分类金额（万元）'
PROP = '底层资产分类的资产总值占比（%）'


def _df(amounts, props):
    return pd.DataFrame({
        '产品ID': [f'P{i}' for i in range(len(amounts))],
        '子产品ID': [f'S{i}' for i in range(len(amounts))],
        '登记编码': ['Z001'] * len(amounts),
        '发行机构销售代码': ['A'] * len(amounts),
        AMT: amounts,
        PROP: props,
    })


def test_both_zero_or_empty_pass():
    """金额与占比同时为 0 或空 → 通过（未持有该类别）。"""
    df = _df([0, None, 0.0], [0, None, 0.0])
    result = check_asset_amount_proportion_zero_consistency(df, None)
    assert result.passed
    assert result.anomalies == []


def test_both_nonzero_pass():
    """金额与占比同时不为 0 → 通过（持有该类别）。"""
    df = _df([100.0, 0.0001], [1.5, 0.01])
    result = check_asset_amount_proportion_zero_consistency(df, None)
    assert result.passed


def test_amount_zero_but_prop_nonzero_flagged():
    """金额为 0、占比不为 0（两者均为数字）→ 异常（R091）。"""
    df = _df([0, 0.5], [2.0, 3.0])
    result = check_asset_amount_proportion_zero_consistency(df, None)
    assert not result.passed
    assert len(result.anomalies) == 1
    assert result.anomalies[0].rule_id == 'R091'
    assert result.anomalies[0].severity == 'medium'


def test_amount_nonzero_but_prop_zero_flagged():
    """占比为 0、金额不为 0（两者均为数字）→ 异常（R091）。"""
    df = _df([100.0], [0])
    result = check_asset_amount_proportion_zero_consistency(df, None)
    assert not result.passed
    assert len(result.anomalies) == 1


def test_one_side_empty_not_flagged():
    """任一侧为空值、另一侧有数字 → 通过（不判异常，2026-09-14 用户反馈修正）。"""
    # 金额空、占比数字；金额数字、占比空；金额空、占比 0；金额 0、占比空
    df = _df([None, 100.0, None, 0], [15.78, None, 0, None])
    result = check_asset_amount_proportion_zero_consistency(df, None)
    assert result.passed, f'一侧为空不应判异常: {[i.message for i in result.anomalies]}'
    assert result.anomalies == []


def test_missing_columns_skipped():
    """缺列 → 跳过（passed，不误报）。"""
    df = pd.DataFrame({'产品ID': ['P1']})
    result = check_asset_amount_proportion_zero_consistency(df, None)
    assert result.passed


def test_rule_registered_and_mapped():
    """R091 已在 check_rules 注册，且映射到底层资产主题。"""
    import check_rules
    import theme_linkage_registry as tlr
    ids = {r['rule_id'] for r in check_rules.list_rules()}
    assert 'R091' in ids
    assert 'R091' in tlr.THEME_TO_CHECK_RULES.get('底层资产确认项', [])
