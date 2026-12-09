# -*- coding: utf-8 -*-
"""
test_c093_min_holding_one_demand_type - R093 契约测试

冻结 2026-09-15 新增能力：

R093 最短持有期限为1天须为活期类检查（check_rules/business_logic_rules.py）：
  - 「最短持有期限（天）」= 1 且「开放类型」≠ 活期型 → 异常（medium，
    提示核对底层数据）；
  - 「最短持有期限（天）」= 1 且开放类型=活期型 → 通过；
  - 开放类型为空 → 无法判定，跳过该行；
  - 「最短持有期限（天）」≠ 1 → 不在本规则范围（由 R023/R024 覆盖）；
  - 缺列 → 不适用（跳过）。
  - 与 R024 互补：R024 校验 活期型 ⇒ 最短持有期限=1（反向）。
"""
import pandas as pd
import pytest

from scripts.check_rules.base_rule import CheckContext
from scripts.check_rules.business_logic_rules import (
    check_min_holding_one_is_demand_type,
)

HOLDING = '最短持有期限（天）'


def _ctx():
    return CheckContext(product_scope={'dimension': 'sub'})


def _df(holdings, open_types):
    n = len(holdings)
    return pd.DataFrame({
        '产品ID': [f'P{i}' for i in range(n)],
        '子产品ID': [f'S{i}' for i in range(n)],
        '登记编码': ['Z001'] * n,
        '发行机构销售代码': [f'A{i}' for i in range(n)],
        HOLDING: holdings,
        '开放类型': open_types,
    })


# ============================================================
# 1. 判定逻辑
# ============================================================

def test_holding_one_with_demand_type_passes():
    """最短持有期限=1 且 开放类型=活期型 → 通过。"""
    result = check_min_holding_one_is_demand_type(
        _df([1, 1], ['活期型', '活期型']), _ctx())
    assert result.passed
    assert result.anomalies == []
    assert result.summary['holding_one_count'] == 2


def test_holding_one_with_other_type_is_anomaly():
    """最短持有期限=1 但开放类型=定开型 → 异常（medium，须核对底层数据）。"""
    result = check_min_holding_one_is_demand_type(
        _df([1], ['定开型']), _ctx())
    assert not result.passed
    assert len(result.anomalies) == 1
    a = result.anomalies[0]
    assert a.rule_id == 'R093'
    assert a.severity == 'medium'
    assert a.anomaly_field == '开放类型'
    assert a.expected_value == '活期型'
    assert '核对底层数据' in a.anomaly_reason


def test_holding_one_with_open_apply_only_is_anomaly():
    """最短持有期限=1 但开放类型=仅开放申购 → 异常。"""
    result = check_min_holding_one_is_demand_type(
        _df([1], ['仅开放申购']), _ctx())
    assert not result.passed
    assert result.anomalies[0].original_value == '仅开放申购'


def test_holding_not_one_out_of_scope():
    """最短持有期限≠1 → 不在本规则范围（由 R023/R024 覆盖），不判异常。"""
    result = check_min_holding_one_is_demand_type(
        _df([7, 30, None], ['最短持有期型', '最短持有期型', '定开型']), _ctx())
    assert result.passed
    assert result.summary['holding_one_count'] == 0


def test_blank_open_type_skipped():
    """开放类型为空 → 无法判定，跳过该行（不判异常）。"""
    result = check_min_holding_one_is_demand_type(
        _df([1], [None]), _ctx())
    assert result.passed
    assert result.summary['holding_one_count'] == 1


def test_mixed_rows_only_violation_flagged():
    """混合数据：仅"=1 且非活期型"行被判异常。"""
    result = check_min_holding_one_is_demand_type(
        _df([1, 1, 1, 7], ['活期型', '定开型', '活期型', '最短持有期型']), _ctx())
    assert not result.passed
    assert len(result.anomalies) == 1
    assert result.summary['holding_one_count'] == 3
    assert result.summary['anomaly_count'] == 1


# ============================================================
# 2. 不适用场景
# ============================================================

def test_skips_when_holding_column_absent():
    """无「最短持有期限（天）」列 → 跳过检查。"""
    df = pd.DataFrame({'产品ID': ['P1'], '开放类型': ['定开型']})
    result = check_min_holding_one_is_demand_type(df, _ctx())
    assert result.passed
    assert '跳过检查' in result.summary['message']


def test_skips_when_open_type_column_absent():
    """无「开放类型」列 → 跳过检查（无法判定活期类）。"""
    df = pd.DataFrame({'产品ID': ['P1'], HOLDING: [1]})
    result = check_min_holding_one_is_demand_type(df, _ctx())
    assert result.passed
    assert '跳过检查' in result.summary['message']


def test_skips_when_empty():
    """空表 → 通过（无异常）。"""
    result = check_min_holding_one_is_demand_type(pd.DataFrame(), _ctx())
    assert result.passed
    assert result.anomalies == []


# ============================================================
# 3. 规则注册与主题联动
# ============================================================

def test_r093_registered_and_linked():
    """R093 已注册，且映射到「基础信息确认项」主题。"""
    from scripts.check_rules import list_rules
    from scripts import theme_linkage_registry as tlr
    by_id = {r['rule_id']: r for r in list_rules()}
    assert 'R093' in by_id
    assert by_id['R093']['severity'] == 'medium'
    assert by_id['R093']['category'] == 'consistency'
    assert 'R093' in tlr.THEME_TO_CHECK_RULES.get('基础信息确认项', [])


def test_r093_exemption_file_valid_when_present():
    """R093 豁免名单存在时须通过有效性验证（已人工核实的 4 支产品）。"""
    import scripts.check_exemption as ce
    if not ce.has_exemption('R093'):
        pytest.skip('R093 豁免名单尚未配置')
    df = ce.load_exemption('R093')
    assert df is not None
    ok, errors = ce.validate_exemption(df)
    assert ok, errors
