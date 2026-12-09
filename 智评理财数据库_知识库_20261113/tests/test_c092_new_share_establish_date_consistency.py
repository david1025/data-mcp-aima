# -*- coding: utf-8 -*-
"""
test_c092_new_share_establish_date_consistency - 「是否为新增份额」字段 + R092 契约测试

冻结 2026-09-14 新增能力：

1) 子产品维度附加派生字段「是否为新增份额」（basic_info_fields.derive_new_share_flag）：
   - 子产品实际成立日期 == 母产品实际成立日期 → 「否」（非新增份额）
   - 子产品实际成立日期 != 母产品实际成立日期 → 「是」（新增份额）
   - 母/子产品实际成立日期任一缺失（含无法解析）→ 空（底层数据问题）

2) 检查规则 R092 新增份额成立日期一致性检查（check_rules/new_share_rule.py）：
   - 子产品实际成立日期 < 母产品实际成立日期 → 异常（底层数据错误）
   - 母/子产品实际成立日期任一缺失 → 异常（底层数据问题）
"""
import inspect

import pandas as pd

from scripts.basic_info_fields import (
    DEFAULT_BASIC_FIELDS_ORDER,
    NEW_SHARE_FLAG_FIELD,
    PROD_ACTUAL_START_DATE_FIELD,
    SUB_DIMENSION_EXTRA_FIELDS,
    arrange_basic_info_columns,
    derive_new_share_flag,
    resolve_field_alias,
)
from scripts.check_rules.new_share_rule import (
    check_new_share_establish_date_consistency,
)
from scripts.check_rules.base_rule import CheckContext

SUB_DATE = '产品实际成立日期'


def _ctx(dimension='sub'):
    return CheckContext(product_scope={'dimension': dimension})


def _df(sub_dates, prod_dates, flags=None):
    n = len(sub_dates)
    data = {
        '产品ID': [f'P{i}' for i in range(n)],
        '子产品ID': [f'S{i}' for i in range(n)],
        '登记编码': ['Z001'] * n,
        '发行机构销售代码': [f'A{i}' for i in range(n)],
        SUB_DATE: sub_dates,
        PROD_ACTUAL_START_DATE_FIELD: prod_dates,
    }
    if flags is not None:
        data[NEW_SHARE_FLAG_FIELD] = flags
    return pd.DataFrame(data)


# ============================================================
# 1. 字段派生口径
# ============================================================

def test_derive_equal_dates_is_no():
    """子=母 → 非新增份额（否）。"""
    out = derive_new_share_flag(pd.Series(['2020-01-01']), pd.Series(['2020-01-01']))
    assert list(out) == ['否']


def test_derive_different_dates_is_yes():
    """子!=母 → 新增份额（是）。"""
    out = derive_new_share_flag(
        pd.Series(['2020-01-01', '2020-03-01']),
        pd.Series(['2020-01-01', '2020-01-01']),
    )
    assert list(out) == ['否', '是']


def test_derive_missing_either_side_is_blank():
    """任一方缺失（含无法解析）→ 空（底层数据问题）。"""
    out = derive_new_share_flag(
        pd.Series(['2020-01-01', None, '2020-01-01', None]),
        pd.Series(['2020-01-01', '2020-01-01', None, None]),
    )
    assert list(out) == ['否', '', '', '']


def test_field_registered_in_sub_dimension_extra_fields():
    """「是否为新增份额」登记为子产品维度附加派生字段（不计入 21 默认字段）。"""
    assert NEW_SHARE_FLAG_FIELD == '是否为新增份额'
    assert PROD_ACTUAL_START_DATE_FIELD == '母产品实际成立日期'
    assert NEW_SHARE_FLAG_FIELD in SUB_DIMENSION_EXTRA_FIELDS
    assert PROD_ACTUAL_START_DATE_FIELD in SUB_DIMENSION_EXTRA_FIELDS


def test_alias_resolved_to_new_share_flag():
    """别名「新增份额」解析到标准字段名。"""
    assert resolve_field_alias('新增份额') == NEW_SHARE_FLAG_FIELD


# ============================================================
# 1.1 列序（用户确认 2026-09-14：前移至「是否初始份额」之前）
# ============================================================

def test_extra_fields_placed_before_initial_share():
    """两个附加派生字段列序位于「是否初始份额」之前，且 21 默认字段相对顺序不变。"""
    default_cols = list(DEFAULT_BASIC_FIELDS_ORDER)
    ordered = arrange_basic_info_columns(
        default_cols, [PROD_ACTUAL_START_DATE_FIELD, NEW_SHARE_FLAG_FIELD]
    )
    assert ordered.index(NEW_SHARE_FLAG_FIELD) == ordered.index('是否初始份额') - 1
    assert ordered.index(PROD_ACTUAL_START_DATE_FIELD) == ordered.index('是否初始份额') - 2
    assert [c for c in ordered if c in default_cols] == default_cols


def test_arrange_returns_default_cols_when_no_extra():
    """无附加列时原样返回，不破坏既有顺序（母产品维度/未附加场景）。"""
    default_cols = list(DEFAULT_BASIC_FIELDS_ORDER)
    assert arrange_basic_info_columns(default_cols, []) == default_cols


def test_mysql_query_basic_info_supports_flag_param():
    """mysql_query_basic_info 支持 include_new_share_flag 参数（默认 True）。"""
    from scripts.query_engine import mysql_query_basic_info
    sig = inspect.signature(mysql_query_basic_info)
    assert 'include_new_share_flag' in sig.parameters
    assert sig.parameters['include_new_share_flag'].default is True


def test_flag_derived_positionally_not_by_label():
    """回归（2026-09-15 索引对齐缺陷）：派生列必须按**位置**赋值。

    缺陷：df_merged 经去重 / field_filters 过滤后为稀疏索引，
    derive_new_share_flag 返回 0..n-1 稠密索引，按标签赋值会导致
    越界行为空（NaN）、命中但错位的行取到他人取值。
    """
    import pathlib
    from scripts import query_engine as qe
    src = pathlib.Path(qe.__file__).read_text(encoding='utf-8')
    marker = 'df_merged[NEW_SHARE_FLAG_FIELD] = derive_new_share_flag('
    idx = src.index(marker)
    stmt_tail = src[idx: src.index(')', idx) + 40]
    assert '.to_numpy()' in stmt_tail, (
        '派生列必须按位置赋值（.to_numpy()），否则稀疏索引下会产生空值/错位取值'
    )


def test_positional_assignment_fills_sparse_index_frame():
    """行为对照：稀疏索引 DataFrame 按位置赋值 → 无空值且取值与口径一致。"""
    sparse_index = [0, 1, 4, 5, 9000, 9001]
    df = pd.DataFrame({
        SUB_DATE: ['2020-01-01', '2020-03-01', '2020-01-01', '2020-05-01', '2020-01-01', '2020-02-01'],
        PROD_ACTUAL_START_DATE_FIELD: ['2020-01-01', '2020-01-01', '2020-01-01',
                                       '2020-01-01', '2020-01-01', '2020-01-01'],
    }, index=sparse_index)
    df[NEW_SHARE_FLAG_FIELD] = derive_new_share_flag(
        df[SUB_DATE], df[PROD_ACTUAL_START_DATE_FIELD]
    ).to_numpy()
    assert not df[NEW_SHARE_FLAG_FIELD].isna().any()
    assert list(df[NEW_SHARE_FLAG_FIELD]) == ['否', '是', '否', '是', '否', '是']


# ============================================================
# 2. R092 检查规则
# ============================================================

def test_r092_sub_earlier_than_product_is_anomaly():
    """子产品实际成立日期 < 母产品实际成立日期 → 异常（底层数据错误）。"""
    df = _df(['2019-12-31'], ['2020-01-01'], ['是'])
    result = check_new_share_establish_date_consistency(df, _ctx('sub'))
    assert not result.passed
    assert len(result.anomalies) == 1
    assert result.anomalies[0].rule_id == 'R092'
    assert result.anomalies[0].severity == 'critical'
    assert '底层数据错误' in result.anomalies[0].anomaly_reason


def test_r092_missing_date_is_anomaly():
    """母/子产品实际成立日期任一缺失 → 异常（底层数据问题，列留空）。"""
    df = _df(['2020-01-01', None], ['2020-01-01', '2020-01-01'], ['否', ''])
    result = check_new_share_establish_date_consistency(df, _ctx('sub'))
    assert not result.passed
    assert len(result.anomalies) == 1
    assert '底层数据问题' in result.anomalies[0].anomaly_reason
    assert result.summary['missing_date_count'] == 1


def test_r092_normal_rows_pass():
    """子>=母 且日期齐全 → 通过。"""
    df = _df(['2020-01-01', '2020-06-01'], ['2020-01-01', '2020-01-01'], ['否', '是'])
    result = check_new_share_establish_date_consistency(df, _ctx('sub'))
    assert result.passed
    assert result.anomalies == []


def test_r092_dates_present_but_flag_blank_is_anomaly():
    """日期齐全但「是否为新增份额」为空 → 异常（2026-09-15 加固断言）。"""
    df = _df(['2020-01-01', '2020-06-01'], ['2020-01-01', '2020-01-01'], [None, None])
    result = check_new_share_establish_date_consistency(df, _ctx('sub'))
    assert not result.passed
    assert len(result.anomalies) == 2
    assert result.summary['flag_mismatch_count'] == 2
    assert '为空' in result.anomalies[0].anomaly_reason


def test_r092_dates_present_but_flag_mismatch_is_anomaly():
    """日期齐全但取值与口径不符（子==母 却为「是」）→ 异常。"""
    df = _df(['2020-01-01', '2020-06-01'], ['2020-01-01', '2020-01-01'], ['是', '否'])
    result = check_new_share_establish_date_consistency(df, _ctx('sub'))
    assert not result.passed
    assert len(result.anomalies) == 2
    assert result.summary['flag_mismatch_count'] == 2
    assert '不符' in result.anomalies[0].anomaly_reason


def test_r092_skips_when_columns_absent():
    """无「母产品实际成立日期」列（如母产品维度导出）→ 跳过检查。"""
    df = pd.DataFrame({'产品ID': ['P1'], SUB_DATE: ['2020-01-01']})
    result = check_new_share_establish_date_consistency(df, _ctx('sub'))
    assert result.passed
    assert '跳过检查' in result.summary['message']

def test_r092_skips_product_dimension():
    """母产品维度导出 → 跳过检查。"""
    df = _df(['2019-12-31'], ['2020-01-01'], ['是'])
    result = check_new_share_establish_date_consistency(df, _ctx('product'))
    assert result.passed
    assert result.summary['message'] == '非子产品维度导出，跳过检查'


# ============================================================
# 3. 规则注册与主题联动
# ============================================================

def test_r092_registered_and_linked():
    """R092 已注册，且映射到「基础信息确认项」主题。"""
    from scripts.check_rules import list_rules
    from scripts import theme_linkage_registry as tlr
    ids = [r['rule_id'] for r in list_rules()]
    assert 'R092' in ids
    assert 'R092' in tlr.THEME_TO_CHECK_RULES.get('基础信息确认项', [])
