#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R100 货架层级非空与父级完整性检查 回归测试

覆盖：
  1. 规则已注册（R100）、severity=critical、category=completeness；
  2. 主题映射：R100 已进入「货架数据确认项」主题；
  3. 无货架层级列 → 不适用（passed=True）；
  4. 一级货架为空（NULL/''/'--'/'全部'）→ 异常；
  5. 二级/三级/四级货架非空但前面货架为空 → 异常；
  6. 合法货架层级 → 通过。
"""
import os
import sys

import pandas as pd
import pytest

_KB_ROOT = os.environ.get(
    'ZHIPING_KB_ROOT',
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
)
if os.path.join(_KB_ROOT, 'scripts') not in sys.path:
    sys.path.insert(0, os.path.join(_KB_ROOT, 'scripts'))

from scripts.check_rules import get_rule, list_rules  # noqa: E402
from scripts.check_rules.base_rule import CheckContext  # noqa: E402
from scripts.theme_linkage_registry import (  # noqa: E402
    get_rules_by_theme,
    THEME_TO_CHECK_RULES,
)


def test_rule_registered():
    rules = {r['rule_id'] for r in list_rules()}
    assert 'R100' in rules
    meta = get_rule('R100')
    assert meta['name'] == '货架层级非空与父级完整性检查'
    assert meta['severity'] == 'critical'
    assert meta['category'] == 'completeness'


def test_theme_linkage():
    assert 'R100' in THEME_TO_CHECK_RULES.get('货架数据确认项', [])
    assert 'R100' in get_rules_by_theme('货架数据确认项')


def _df(rows):
    return pd.DataFrame(rows, columns=['一级货架', '二级货架', '三级货架', '四级货架'])


def test_not_applicable_without_shelf_columns():
    fn = get_rule('R100')['func']
    df = pd.DataFrame([{'产品ID': 'P1', '登记编码': 'Z1'}])
    res = fn(df, CheckContext())
    assert res.passed is True
    assert res.summary.get('not_applicable') is True


def test_l1_empty_tokens_flagged():
    fn = get_rule('R100')['func']
    df = _df([
        [None, '--', '--', '--'],
        ['', '--', '--', '--'],
        ['--', '--', '--', '--'],
    ])
    res = fn(df, CheckContext())
    assert res.anomaly_count == 3
    assert all(a.anomaly_field == '一级货架' for a in res.anomalies)


def test_quanbu_is_real_shelf_name_not_empty():
    """'全部' 是货架体系表中的真实货架名（如 一级货架=全部、全部-每日可赎），不得判为空。"""
    fn = get_rule('R100')['func']
    df = _df([
        ['全部', '每日可赎', '--', '--'],
        ['全部', '全部', '--', '--'],
    ])
    res = fn(df, CheckContext())
    assert res.passed is True
    assert res.anomaly_count == 0


def test_deeper_filled_with_empty_ancestor_flagged():
    fn = get_rule('R100')['func']
    df = _df([
        ['--', '稳健理财', '--', '--'],          # 二级有值，一级空 → 异常（一级空 + 二级父级空，共 2 条）
        ['稳健理财', '--', '中短债', '--'],       # 三级有值，二级空 → 异常
        ['稳健理财', '稳健理财', '--', '具体产品'],  # 四级有值，三级空 → 异常
    ])
    res = fn(df, CheckContext())
    assert res.anomaly_count == 4
    fields = {a.anomaly_field for a in res.anomalies}
    assert fields == {'一级货架', '二级货架', '三级货架', '四级货架'}
    reasons = ' '.join(a.anomaly_reason for a in res.anomalies)
    assert '一级货架不能为空' in reasons
    assert '二级货架' in reasons
    assert '三级货架' in reasons


def test_valid_hierarchy_passes():
    fn = get_rule('R100')['func']
    df = _df([
        ['收益进阶', '--', '--', '--'],                 # 仅一级
        ['稳健理财', '中短债', '--', '--'],              # 到二级
        ['收益进阶', '磐石·固收+', '高端理财', '--'],     # 到三级
        ['收益进阶', '权益精选', '混合策略', '具体产品'],  # 到四级
    ])
    res = fn(df, CheckContext())
    assert res.passed is True
    assert res.anomaly_count == 0


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
