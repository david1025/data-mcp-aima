# -*- coding: utf-8 -*-
"""
test_c094_new_share_initial_share_mutex - R094 契约测试

冻结 2026-09-15 新增能力：

R094 新增份额与初始份额互斥检查（check_rules/new_share_rule.py）：
  - 「是否为新增份额」= 是 且「是否初始份额」= 是 → 异常（medium，须核对底层数据）；
  - 任一为「否」→ 通过；
  - 缺任一列 → 不适用（跳过）。
  例外（经人工核实）：最早份额提前结束、初始份额标记转移至存续最久份额，
  由 `R094_豁免名单.xlsx` 覆盖。
"""
import pandas as pd
import pytest

from scripts.check_rules.base_rule import CheckContext
from scripts.check_rules.new_share_rule import (
    check_new_share_vs_initial_share_mutex,
)

NEW_FLAG = '是否为新增份额'
INIT_FLAG = '是否初始份额'


def _ctx():
    return CheckContext(product_scope={'dimension': 'sub'})


def _df(new_flags, init_flags):
    n = len(new_flags)
    return pd.DataFrame({
        '产品ID': [f'P{i}' for i in range(n)],
        '子产品ID': [f'S{i}' for i in range(n)],
        '登记编码': ['Z001'] * n,
        '发行机构销售代码': [f'A{i}' for i in range(n)],
        NEW_FLAG: new_flags,
        INIT_FLAG: init_flags,
    })


# ============================================================
# 1. 判定逻辑
# ============================================================

def test_both_yes_is_anomaly():
    """两字段同时为「是」→ 异常（medium，须核对底层数据）。"""
    result = check_new_share_vs_initial_share_mutex(_df(['是'], ['是']), _ctx())
    assert not result.passed
    assert len(result.anomalies) == 1
    a = result.anomalies[0]
    assert a.rule_id == 'R094'
    assert a.severity == 'medium'
    assert '核对底层数据' in a.anomaly_reason


def test_no_no_passes():
    result = check_new_share_vs_initial_share_mutex(_df(['否', '否'], ['否', '否']), _ctx())
    assert result.passed
    assert result.anomalies == []


def test_new_yes_initial_no_passes():
    """新增份额=是 + 初始份额=否 → 通过（常态）。"""
    result = check_new_share_vs_initial_share_mutex(_df(['是'], ['否']), _ctx())
    assert result.passed


def test_new_no_initial_yes_passes():
    """新增份额=否 + 初始份额=是 → 通过（常态）。"""
    result = check_new_share_vs_initial_share_mutex(_df(['否'], ['是']), _ctx())
    assert result.passed


def test_blank_values_not_flagged():
    """空值不判异常（无法判定；缺失另由 R092 覆盖）。"""
    result = check_new_share_vs_initial_share_mutex(_df([None, ''], ['是', '是']), _ctx())
    assert result.passed


def test_numeric_and_bool_forms_recognised():
    """兼容 1/True 等"是"形态。"""
    result = check_new_share_vs_initial_share_mutex(_df([1], [True]), _ctx())
    assert not result.passed
    assert result.summary['mutex_violation_count'] == 1


def test_mixed_rows_only_violation_flagged():
    result = check_new_share_vs_initial_share_mutex(
        _df(['是', '否', '是', '否'], ['是', '是', '否', '否']), _ctx())
    assert not result.passed
    assert len(result.anomalies) == 1
    assert result.summary['mutex_violation_count'] == 1


# ============================================================
# 2. 不适用场景
# ============================================================

def test_skips_when_new_share_column_absent():
    """无「是否为新增份额」列（如母产品维度导出）→ 跳过检查。"""
    df = pd.DataFrame({'产品ID': ['P1'], INIT_FLAG: ['是']})
    result = check_new_share_vs_initial_share_mutex(df, _ctx())
    assert result.passed
    assert '跳过检查' in result.summary['message']


def test_skips_when_initial_share_column_absent():
    df = pd.DataFrame({'产品ID': ['P1'], NEW_FLAG: ['是']})
    result = check_new_share_vs_initial_share_mutex(df, _ctx())
    assert result.passed
    assert '跳过检查' in result.summary['message']


def test_skips_when_empty():
    result = check_new_share_vs_initial_share_mutex(pd.DataFrame(), _ctx())
    assert result.passed
    assert result.anomalies == []


# ============================================================
# 3. 规则注册与主题联动
# ============================================================

def test_r094_registered_and_linked():
    """R094 已注册，且映射到「基础信息确认项」主题。"""
    from scripts.check_rules import list_rules
    from scripts import theme_linkage_registry as tlr
    by_id = {r['rule_id']: r for r in list_rules()}
    assert 'R094' in by_id
    assert by_id['R094']['severity'] == 'medium'
    assert by_id['R094']['category'] == 'consistency'
    assert 'R094' in tlr.THEME_TO_CHECK_RULES.get('基础信息确认项', [])


def test_r094_exemption_file_valid_when_present():
    """R094 豁免名单存在时须通过有效性验证（已人工核实的同时为「是」记录）。"""
    import scripts.check_exemption as ce
    if not ce.has_exemption('R094'):
        pytest.skip('R094 豁免名单尚未配置')
    df = ce.load_exemption('R094')
    assert df is not None
    ok, errors = ce.validate_exemption(df)
    assert ok, errors
