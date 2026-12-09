#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R096 / R097 / R098 时间口径一致性规则回归测试

覆盖：
  1. 规则已注册（R096 / R097 / R098）、severity / category 正确；
  2. R096：数据日期早于产品实际成立日期 → 异常；规模类以母产品实际成立日期为准；空值跳过；
  3. R097：逐日宽表首个非空日早于成立日期 → 异常；自首个非空日起断档 → 异常；
     全空行不判异常；非逐日宽表（长表）不适用；
  4. R098：逐日宽表存续右边界——到期日之后仍有值 → 异常；缺到期日列 → 不适用；
  5. 主题映射：R096 / R097 / R098 已进入 UNIVERSAL_RULES。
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
from scripts.theme_linkage_registry import UNIVERSAL_RULES  # noqa: E402


# ------------------------------------------------------------
# 1. 注册存在性 + 元数据
# ------------------------------------------------------------
def test_rules_registered():
    rules = {r['rule_id'] for r in list_rules()}
    assert 'R096' in rules
    assert 'R097' in rules
    assert 'R098' in rules

    r096 = get_rule('R096')
    assert r096['name'] == '数据日期早于产品实际成立日期检查'
    assert r096['severity'] == 'medium'
    assert r096['category'] == 'consistency'

    r097 = get_rule('R097')
    assert r097['name'] == '逐日宽表首日空值与序列连续性核查'
    assert r097['severity'] == 'medium'
    assert r097['category'] == 'completeness'

    r098 = get_rule('R098')
    assert r098['name'] == '逐日宽表存续右边界（到期日后仍有值）核查'
    assert r098['severity'] == 'medium'
    assert r098['category'] == 'completeness'


def test_theme_linkage():
    assert 'R096' in UNIVERSAL_RULES
    assert 'R097' in UNIVERSAL_RULES
    assert 'R098' in UNIVERSAL_RULES


# ------------------------------------------------------------
# 2. R096
# ------------------------------------------------------------
def _base_row(**kw):
    row = {
        '产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'Z1', '发行机构销售代码': 'C1',
        '发行机构': '测试机构', '母产品名称': '母产品', '子产品名称': '子产品A',
        '产品实际成立日期': pd.Timestamp('2026-03-01'), '母产品实际成立日期': pd.Timestamp('2026-02-01'),
    }
    row.update(kw)
    return row


def test_r096_date_before_establishment():
    fn = get_rule('R096')['func']

    df = pd.DataFrame([
        _base_row(净值日期=pd.Timestamp('2026-02-15')),   # 早于成立日 → 异常
        _base_row(净值日期=pd.Timestamp('2026-03-01')),   # 等于成立日 → 正常
        _base_row(净值日期=None),                         # 空值 → 跳过
    ])
    res = fn(df, CheckContext())
    assert res.rule_id == 'R096'
    assert res.anomaly_count == 1
    assert res.anomalies[0].anomaly_field == '净值日期'
    assert '早于' in res.anomalies[0].anomaly_reason
    assert res.summary['skipped_empty'] == 1


def test_r096_scale_basis_follows_dimension():
    """规模统计日期的成立日基准按数据维度选择（用户 2026-09-17 明确）。"""
    fn = get_rule('R096')['func']
    df = pd.DataFrame([
        _base_row(规模统计日期=pd.Timestamp('2026-02-15')),   # 介于母(02-01)与子(03-01)成立日之间
        _base_row(规模统计日期=pd.Timestamp('2026-01-15')),   # 早于母产品成立日 → 异常
    ])

    # 母产品规模口径：基准 = 母产品实际成立日期（2026-02-01）→ 02-15 正常、01-15 异常
    res_mother = fn(df, CheckContext(product_scope={'metric_dimension': 'product'}))
    assert res_mother.anomaly_count == 1
    assert res_mother.summary['active_fields'] == ['规模统计日期:规模统计日期|母产品实际成立日期']

    # 子产品规模口径（默认）：基准 = 产品实际成立日期（2026-03-01）→ 两行均早于成立日
    res_sub = fn(df, CheckContext(product_scope={'metric_dimension': 'sub'}))
    assert res_sub.anomaly_count == 2
    assert res_sub.summary['active_fields'] == ['规模统计日期:规模统计日期|产品实际成立日期']


def test_r096_scale_dimension_from_column_names():
    """无 context 声明时，按列名线索判定维度（母产品规模/子产品规模）。"""
    fn = get_rule('R096')['func']
    mother = pd.DataFrame([_base_row(母产品规模_万元=1.0, 规模统计日期=pd.Timestamp('2026-01-15'))])
    assert fn(mother, CheckContext()).summary['active_fields'] == \
        ['规模统计日期:规模统计日期|母产品实际成立日期']
    sub = pd.DataFrame([_base_row(子产品规模_万元=1.0, 规模统计日期=pd.Timestamp('2026-01-15'))])
    assert fn(sub, CheckContext()).summary['active_fields'] == \
        ['规模统计日期:规模统计日期|产品实际成立日期']


def test_r096_not_applicable_without_date_columns():
    fn = get_rule('R096')['func']
    df = pd.DataFrame([_base_row()])
    res = fn(df, CheckContext())
    assert res.passed is True
    assert res.summary.get('not_applicable') is True


# ------------------------------------------------------------
# 3. R097
# ------------------------------------------------------------
def _wide_df():
    d = {
        '产品ID': ['P1', 'P2', 'P3', 'P4'],
        '子产品ID': ['S1', 'S2', 'S3', 'S4'],
        '登记编码': ['Z1', 'Z2', 'Z3', 'Z4'],
        '发行机构销售代码': ['C1', 'C2', 'C3', 'C4'],
        '发行机构': ['测试机构'] * 4,
        '母产品名称': ['母产品'] * 4,
        '子产品名称': ['子'] * 4,
        '产品实际成立日期': [pd.Timestamp('2026-01-02')] * 4,
        '母产品实际成立日期': [pd.Timestamp('2026-01-02')] * 4,
    }
    # 注：此处用「子产品规模」而非「万份收益」——万份收益属**禁填充字段**，
    #     R097 对其不做连续性判定（2026-09-17 口径①），无法覆盖内部断档场景。
    # S1：首个非空日 2026-01-01 < 成立日 → 异常
    d['2026-01-01子产品规模（万元）'] = [0.5, None, None, None]
    d['2026-01-02子产品规模（万元）'] = [0.5, 0.6, None, None]
    # S2：**内部断档**（非空→空→非空：01-02 有值 / 01-03 空 / 01-04 有值）→ 异常
    d['2026-01-03子产品规模（万元）'] = [0.5, None, None, None]
    d['2026-01-04子产品规模（万元）'] = [0.5, 0.7, None, 0.9]
    # S3：全空 → 不判异常
    # S4：仅尾端 1 个值（尾部空值不是断档）→ 不判异常
    return pd.DataFrame(d)


def test_r097_first_day_and_gap():
    """前向填充类指标（固定费率）自首个非空日起必须连续。"""
    fn = get_rule('R097')['func']
    d = {
        '产品ID': ['P1', 'P2', 'P3', 'P4'],
        '子产品ID': ['S1', 'S2', 'S3', 'S4'],
        '登记编码': ['Z1', 'Z2', 'Z3', 'Z4'],
        '发行机构销售代码': ['C1', 'C2', 'C3', 'C4'],
        '发行机构': ['测试机构'] * 4,
        '母产品名称': ['母产品'] * 4,
        '子产品名称': ['子'] * 4,
        '产品实际成立日期': [pd.Timestamp('2026-01-02')] * 4,
        '母产品实际成立日期': [pd.Timestamp('2026-01-02')] * 4,
    }
    # S1：首个非空日 2026-01-01 < 成立日 → 异常
    d['2026-01-01固定管理费（%）'] = [0.5, None, None, None]
    d['2026-01-02固定管理费（%）'] = [0.5, 0.6, None, None]
    # S2：自首个非空日（01-02）起 01-03 内部断档、01-04 又有值 → 异常（前向填充未生效）
    d['2026-01-03固定管理费（%）'] = [0.5, None, None, 0.9]
    d['2026-01-04固定管理费（%）'] = [0.5, 0.6, None, 0.9]
    df = pd.DataFrame(d)
    res = fn(df, CheckContext())
    assert res.rule_id == 'R097'
    assert res.summary['daily_prefixes'] == 4
    assert res.summary['base_field'] == '产品实际成立日期'
    assert res.summary['all_null_rows'] == 1
    reasons = ' '.join(a.anomaly_reason for a in res.anomalies)
    assert '早于产品实际成立日期' in reasons          # S1
    assert '前向填充未生效' in reasons                # S2
    assert res.anomaly_count == 2
    assert res.summary['no_fill_table'] is False      # 子产品规模非禁填充字段


def test_r097_observation_metric_gaps_allowed():
    """观察型指标（万份收益/七日年化）不填充，断档不算异常（用户 2026-09-17 口径）。"""
    fn = get_rule('R097')['func']
    d = {
        '产品ID': ['P1'], '子产品ID': ['S1'], '登记编码': ['Z1'],
        '发行机构销售代码': ['C1'], '发行机构': ['M'], '母产品名称': ['MP'], '子产品名称': ['SP'],
        '产品实际成立日期': [pd.Timestamp('2026-01-01')],
        '母产品实际成立日期': [pd.Timestamp('2026-01-01')],
        '2026-01-01万份收益': [0.5],
        '2026-01-02万份收益': [None],      # 未披露 → 允许空
        '2026-01-03万份收益': [0.7],
    }
    res = fn(pd.DataFrame(d), CheckContext())
    assert res.anomaly_count == 0
    assert res.passed is True


def test_r098_value_after_maturity_is_anomaly():
    """产品到期（产品实际结束日期）之后仍有值 → 异常（R098，与 R096 对称）。"""
    fn = get_rule('R098')['func']
    d = {
        '产品ID': ['P1'], '子产品ID': ['S1'], '登记编码': ['Z1'],
        '发行机构销售代码': ['C1'], '发行机构': ['M'], '母产品名称': ['MP'], '子产品名称': ['SP'],
        '产品实际成立日期': [pd.Timestamp('2026-01-01')],
        '母产品实际成立日期': [pd.Timestamp('2026-01-01')],
        '产品实际结束日期': [pd.Timestamp('2026-01-02')],
        '2026-01-01固定管理费（%）': [0.5],
        '2026-01-02固定管理费（%）': [0.5],
        '2026-01-03固定管理费（%）': [0.5],   # 已到期却仍有值 → 异常
    }
    res = fn(pd.DataFrame(d), CheckContext())
    assert res.anomaly_count == 1
    assert '越过存续右边界' in res.anomalies[0].anomaly_reason


def test_r098_not_applicable_without_end_date_column():
    """缺「产品实际结束日期」列 → R098 不适用（判通过），不得误报。"""
    fn = get_rule('R098')['func']
    df = pd.DataFrame({
        '产品ID': ['P1'], '子产品ID': ['S1'], '登记编码': ['Z1'],
        '发行机构销售代码': ['C1'], '发行机构': ['M'], '母产品名称': ['MP'], '子产品名称': ['SP'],
        '产品实际成立日期': [pd.Timestamp('2026-01-01')],
        '母产品实际成立日期': [pd.Timestamp('2026-01-01')],
        '2026-01-01固定管理费（%）': [0.5],
        '2026-01-02固定管理费（%）': [0.5],
    })
    res = fn(df, CheckContext())
    assert res.passed is True
    assert res.summary.get('not_applicable') is True


def test_r098_mother_scale_uses_mother_end_date():
    """含「母产品规模」→ 到期日基准取母产品实际结束日期（与成立日同维度）。"""
    fn = get_rule('R098')['func']
    df = pd.DataFrame({
        '产品ID': ['P1'], '子产品ID': ['S1'], '登记编码': ['Z1'],
        '发行机构销售代码': ['C1'], '发行机构': ['M'], '母产品名称': ['MP'], '子产品名称': ['SP'],
        '产品实际成立日期': [pd.Timestamp('2026-01-01')],
        '母产品实际成立日期': [pd.Timestamp('2026-01-01')],
        '母产品实际结束日期': [pd.Timestamp('2026-01-02')],
        '产品实际结束日期': [pd.Timestamp('2026-01-01')],
        '2026-01-02母产品规模（万元）': [100.0],   # 母产品口径未到期 → 不判
        '2026-01-03母产品规模（万元）': [None],
    })
    res = fn(df, CheckContext())
    assert res.summary['end_field'] == '母产品实际结束日期'
    assert res.anomaly_count == 0


def test_r097_not_applicable_on_long_table():
    fn = get_rule('R097')['func']
    df = pd.DataFrame([_base_row(净值日期=pd.Timestamp('2026-03-01'))])
    res = fn(df, CheckContext())
    assert res.passed is True
    assert res.summary.get('not_applicable') is True


def test_r097_scale_uses_mother_start_date():
    fn = get_rule('R097')['func']
    df = pd.DataFrame({
        '产品ID': ['P1'], '子产品ID': ['S1'], '登记编码': ['Z1'],
        '发行机构销售代码': ['C1'], '发行机构': ['M'], '母产品名称': ['MP'], '子产品名称': ['SP'],
        '产品实际成立日期': [pd.Timestamp('2026-01-05')],
        '母产品实际成立日期': [pd.Timestamp('2026-01-05')],
        '2026-01-01母产品规模（万元）': [None],
        '2026-01-02母产品规模（万元）': [100.0],
    })
    res = fn(df, CheckContext())
    assert res.summary['base_field'] == '母产品实际成立日期'


def test_r097_tail_blank_after_maturity_not_anomaly():
    """口径②：产品到期后**尾部连续空值不算断档**（只有内部断档才判异常）。"""
    fn = get_rule('R097')['func']
    df = pd.DataFrame({
        '产品ID': ['P1'], '子产品ID': ['S1'], '登记编码': ['Z1'],
        '发行机构销售代码': ['C1'], '发行机构': ['M'], '母产品名称': ['MP'], '子产品名称': ['SP'],
        '产品实际成立日期': [pd.Timestamp('2026-01-01')],
        '母产品实际成立日期': [pd.Timestamp('2026-01-01')],
        '2026-01-01子产品规模（万元）': [100.0],
        '2026-01-02子产品规模（万元）': [110.0],
        '2026-01-03子产品规模（万元）': [None],   # 到期后（右边界截断）
        '2026-01-04子产品规模（万元）': [None],
    })
    res = fn(df, CheckContext())
    assert res.summary['no_fill_table'] is False
    assert res.anomaly_count == 0
    assert res.passed is True


def test_r097_no_fill_table_skips_continuity():
    """口径①：禁填充字段表（万份收益 / 七日年化）**不做连续性判定**，内部空档不报异常。"""
    fn = get_rule('R097')['func']
    df = pd.DataFrame({
        '产品ID': ['P1'], '子产品ID': ['S1'], '登记编码': ['Z1'],
        '发行机构销售代码': ['C1'], '发行机构': ['M'], '母产品名称': ['MP'], '子产品名称': ['SP'],
        '产品实际成立日期': [pd.Timestamp('2026-01-01')],
        '母产品实际成立日期': [pd.Timestamp('2026-01-01')],
        '2026-01-01万份收益': [0.5],
        '2026-01-02万份收益': [None],    # 内部空档（未披露，非填充缺陷）
        '2026-01-03万份收益': [0.6],
    })
    res = fn(df, CheckContext())
    assert res.summary['no_fill_table'] is True
    assert res.anomaly_count == 0
    assert res.passed is True


def test_r097_no_fill_table_still_flags_first_day_before_start():
    """禁填充字段表仍保留「首个非空日早于成立日期」判定（口径①只免连续性判定）。"""
    fn = get_rule('R097')['func']
    df = pd.DataFrame({
        '产品ID': ['P1'], '子产品ID': ['S1'], '登记编码': ['Z1'],
        '发行机构销售代码': ['C1'], '发行机构': ['M'], '母产品名称': ['MP'], '子产品名称': ['SP'],
        '产品实际成立日期': [pd.Timestamp('2026-01-02')],
        '母产品实际成立日期': [pd.Timestamp('2026-01-02')],
        '2026-01-01万份收益': [0.5],
        '2026-01-02万份收益': [0.5],
    })
    res = fn(df, CheckContext())
    assert res.summary['no_fill_table'] is True
    assert res.anomaly_count == 1
    assert '早于产品实际成立日期' in res.anomalies[0].anomaly_reason


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
