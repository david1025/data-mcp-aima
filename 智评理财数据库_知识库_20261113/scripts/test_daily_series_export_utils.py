#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""daily_series_export_utils + 两段式检查报告 回归测试

覆盖：
  1. 逐日网格（自然日 / 交易日）
  2. 成立日截断基准按维度解析（母产品规模→母产品实际成立日期；子产品规模及其余→子产品实际成立日期）
  3. 截断过滤 + 当日精确匹配 + 向左前向填充（含展示区间之前的历史前值）
  4. 按日期分块组装宽表（同一天多个细分列相邻）
  5. 首日为空原因核查 4 情形
  6. 两段式报告：第 1 段基础信息块走既有规则引擎（既有样式），第 2 段逐日序列走 R096/R097/R098
  7. 禁填充字段（万份收益 / 七日年化：空值即空值，用户 2026-09-17 口径①）
  8. 到期日右边界截断（到期后一律空值，与成立日基准同维度，用户 2026-09-17 口径②）
  9. 矩阵键列（母产品级 → 登记编码；子产品级 → 子产品ID〔母产品维度行即代表性子产品，规范 47〕）
  10. 可选派生字段「母产品实际结束日期」（全局派生能力，仅「逐日序列展示」主题输出）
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
if _KB_ROOT not in sys.path:
    sys.path.insert(0, _KB_ROOT)

import daily_series_export_utils as dsu  # noqa: E402

GRID = ['2026-01-01', '2026-01-02', '2026-01-03']


# ------------------------------------------------------------
# 1. 逐日网格
# ------------------------------------------------------------
def test_build_daily_grid_calendar():
    grid = dsu.build_daily_grid('2026-01-01', '2026-01-05')
    assert grid == ['2026-01-01', '2026-01-02', '2026-01-03', '2026-01-04', '2026-01-05']


def test_build_daily_grid_trading():
    grid = dsu.build_daily_grid('2026-01-01', '2026-01-05',
                                granularity='trading',
                                observed_dates=['2026-01-01', '2026-01-05'])
    assert grid == ['2026-01-01', '2026-01-05']


def test_build_daily_grid_invalid():
    with pytest.raises(ValueError):
        dsu.build_daily_grid('2026-01-05', '2026-01-01')
    with pytest.raises(ValueError):
        dsu.build_daily_grid('2026-01-01', '2026-01-02', granularity='weekly')


def test_resolve_row_dimension():
    assert dsu.resolve_row_dimension('sub') == 'sub'
    assert dsu.resolve_row_dimension('product') == 'product'
    assert dsu.resolve_row_dimension('母产品维度') == 'product'
    assert dsu.resolve_row_dimension('子产品') == 'sub'
    assert dsu.resolve_row_dimension(None) == 'sub'
    assert dsu.resolve_row_dimension('未知值') == 'sub'


def test_row_dimension_spec_linkage():
    """行维度联动：唯一性键 / 排序 / 规模维度 / 代表性子产品 / 字段块。"""
    sub = dsu.row_dimension_spec('sub')
    assert sub['key_cols'] == ('登记编码', '发行机构销售代码')
    assert sub['scale_dimension'] == 'sub'
    assert sub['needs_representative_sub'] is False
    assert sub['basic_block_kind'] == 'sub'
    assert len(sub['sort_cols']) == 2

    prod = dsu.row_dimension_spec('product')
    assert prod['key_cols'] == ('登记编码',)
    assert prod['sort_cols'] == (('登记编码', True),)
    assert prod['product_dimension'] == 'product'
    assert prod['scale_dimension'] == 'product'
    assert prod['needs_representative_sub'] is True   # 规范 47 代表性子产品
    assert prod['basic_block_kind'] == 'product'      # 无 2 派生字段
    # 行维度 → 成立日截断基准 的联动
    assert dsu.resolve_establishment_field(prod['scale_dimension']) == '母产品实际成立日期'
    assert dsu.resolve_establishment_field(sub['scale_dimension']) == '产品实际成立日期'


def test_resolve_fill_policy_by_metric():
    """观察型指标不填充；状态型指标前向填充（用户 2026-09-17 口径）。"""
    assert dsu.resolve_fill_policy('2026-01-01万份收益') == 'none'
    assert dsu.resolve_fill_policy('2026-01-01七日年化收益率（%）') == 'none'
    assert dsu.resolve_fill_policy('2026-01-01revenue_per_10k_share') == 'none'
    assert dsu.resolve_fill_policy('2026-01-01母产品规模（万元）') == 'ffill'
    assert dsu.resolve_fill_policy('2026-01-01固定管理费（%）') == 'ffill'
    assert dsu.resolve_fill_policy('2026-01-01某未知指标') == 'ffill'   # 未命中回落全局
    pol = dsu.fill_policy_of_columns(['产品ID', '2026-01-01万份收益', '2026-01-01销售费（%）'])
    assert pol == {'2026-01-01万份收益': 'none', '2026-01-01销售费（%）': 'ffill'}


def test_build_end_cutoff_map():
    basic = pd.DataFrame({
        '登记编码': ['A', 'B', 'C'],
        '产品实际结束日期': [pd.Timestamp('2026-02-01'), None, pd.Timestamp('2026-03-01')],
        '母产品实际结束日期': [pd.Timestamp('2026-04-01'), pd.Timestamp('2026-05-01'), None],
    })
    m = dsu.build_end_cutoff_map(basic, '登记编码',
                                 ('母产品实际结束日期', '产品实际结束日期'))
    assert m['A'] == pd.Timestamp('2026-04-01')    # 优先母产品
    assert m['B'] == pd.Timestamp('2026-05-01')    # 母产品有值
    assert m['C'] == pd.Timestamp('2026-03-01')    # 母产品空 → 回落子产品
    m2 = dsu.build_end_cutoff_map(basic, '登记编码', ('产品实际结束日期',))
    assert m2['A'] == pd.Timestamp('2026-02-01')
    assert 'B' not in m2


def test_build_daily_matrix_end_cutoff_masks_after_maturity():
    """产品到期后不得继续填充：结束日之后的单元格一律为空。"""
    long_df = pd.DataFrame({
        'sub_id': ['S1', 'S1'],
        'd': ['2026-01-01', '2026-01-02'],
        'v': [1.0, 2.0],
    })
    grid = ['2026-01-01', '2026-01-02', '2026-01-03', '2026-01-04']
    mat = dsu.build_daily_matrix(long_df, 'sub_id', 'd', 'v', grid,
                                 end_cutoffs={'S1': pd.Timestamp('2026-01-02')})
    vals = mat.loc['S1'].tolist()
    assert vals[0] == 1.0 and vals[1] == 2.0
    assert pd.isna(vals[2]) and pd.isna(vals[3])   # 到期日之后被强制置空


# ------------------------------------------------------------
# 2. 成立日截断基准（按维度）
# ------------------------------------------------------------
def test_resolve_establishment_field_by_dimension():
    assert dsu.resolve_establishment_field('product') == '母产品实际成立日期'
    assert dsu.resolve_establishment_field('sub') == '产品实际成立日期'
    assert dsu.resolve_establishment_field('unknown') == '产品实际成立日期'


def test_dimension_from_daily_columns():
    assert dsu.dimension_from_daily_columns(['2026-01-01母产品规模（万元）']) == 'product'
    assert dsu.dimension_from_daily_columns(['2026-01-01子产品规模（万元）']) == 'sub'
    assert dsu.dimension_from_daily_columns(['2026-01-01万份收益']) == 'sub'


# ------------------------------------------------------------
# 3. 截断 + 逐日矩阵
# ------------------------------------------------------------
def test_build_cutoff_map_takes_earliest():
    basic = pd.DataFrame({
        '登记编码': ['A', 'A', 'B'],
        '母产品实际成立日期': [pd.Timestamp('2026-02-01'), pd.Timestamp('2026-01-15'), None],
    })
    cut = dsu.build_cutoff_map(basic, '登记编码', '母产品实际成立日期')
    assert cut['A'] == pd.Timestamp('2026-01-15')
    assert 'B' not in cut


def test_apply_cutoff_drops_before_start():
    long_df = pd.DataFrame({
        'product_code': ['A', 'A', 'A'],
        'asset_date': ['2025-12-31', '2026-01-01', '2026-01-02'],
        'v': [1.0, 2.0, 3.0],
    })
    cut = {'A': pd.Timestamp('2026-01-01')}
    out = dsu.apply_cutoff(long_df, 'product_code', 'asset_date', cut)
    assert out['asset_date'].tolist() == ['2026-01-01', '2026-01-02']


def test_build_daily_matrix_ffill_and_prev_value():
    long_df = pd.DataFrame({
        'sub_id': ['S1', 'S1', 'S2'],
        'd': ['2025-12-31', '2026-01-02', '2026-01-01'],
        'v': [9.0, 3.0, 7.0],
    })
    mat = dsu.build_daily_matrix(long_df, 'sub_id', 'd', 'v', GRID)
    # S1：2025-12-31 历史前值 9 填充首日，01-02 覆盖为 3，01-03 继续前向填充 3
    assert mat.loc['S1'].tolist() == [9.0, 3.0, 3.0]
    assert mat.loc['S2'].tolist() == [7.0, 7.0, 7.0]


def test_build_daily_matrix_cutoff_removes_prev_value():
    long_df = pd.DataFrame({
        'sub_id': ['S1', 'S1'],
        'd': ['2025-12-31', '2026-01-02'],
        'v': [9.0, 3.0],
    })
    cut = {'S1': pd.Timestamp('2026-01-01')}
    mat = dsu.build_daily_matrix(long_df, 'sub_id', 'd', 'v', GRID, cutoffs=cut)
    vals = mat.loc['S1'].tolist()
    # 成立日（2026-01-01）之前的记录被剔除 → 首日无值可填（空）；01-02 起有值并向后填充
    assert pd.isna(vals[0])
    assert vals[1] == 3.0
    assert vals[2] == 3.0


def test_build_daily_matrix_no_fill():
    long_df = pd.DataFrame({'sub_id': ['S1'], 'd': ['2026-01-01'], 'v': [5.0]})
    mat = dsu.build_daily_matrix(long_df, 'sub_id', 'd', 'v', GRID, fill_mode='none')
    vals = mat.loc['S1'].tolist()
    assert vals[0] == 5.0 and pd.isna(vals[1]) and pd.isna(vals[2])


# ------------------------------------------------------------
# 3-2. 禁填充字段（万份收益 / 七日年化：空值即空值，用户 2026-09-17 口径①）
# ------------------------------------------------------------
def test_is_no_fill_value_keywords():
    assert dsu.is_no_fill_value('万份收益')
    assert dsu.is_no_fill_value('七日年化收益率（%）')
    assert dsu.is_no_fill_value('revenue_per_10k_share')
    assert dsu.is_no_fill_value('yield_7d')
    assert not dsu.is_no_fill_value('exchanged_asset_amount')
    assert not dsu.is_no_fill_value('fixed_management_fee')


def test_is_no_fill_value_net_worth_keywords():
    """单位净值 / 累计净值为当日披露值 → 空值即空值（用户 2026-10-09 口径）。"""
    assert dsu.is_no_fill_value('单位净值')
    assert dsu.is_no_fill_value('累计净值')
    assert dsu.is_no_fill_value('2026-01-02单位净值')
    assert dsu.is_no_fill_value('2026-01-02累计净值')
    assert dsu.is_no_fill_value('net_worth')
    assert dsu.is_no_fill_value('accumulated_net')


def test_resolve_fill_mode_forces_none_on_net_worth():
    assert dsu.resolve_fill_mode('net_worth', 'ffill') == 'none'
    assert dsu.resolve_fill_mode('accumulated_net', 'ffill') == 'none'
    assert dsu.resolve_fill_mode('单位净值', 'ffill') == 'none'
    assert dsu.resolve_fill_mode('累计净值', 'ffill') == 'none'


def test_build_daily_matrix_net_worth_skips_ffill():
    """单位净值：即使整体 fill_mode='ffill'，也退化为不填充（空值即空值）。"""
    nf = pd.DataFrame({'sub_id': ['S1'], 'd': ['2026-01-01'], 'net_worth': [1.05]})
    mat = dsu.build_daily_matrix(nf, 'sub_id', 'd', 'net_worth', GRID, fill_mode='ffill')
    vals = mat.loc['S1'].tolist()
    assert vals[0] == 1.05 and pd.isna(vals[1]) and pd.isna(vals[2])
    an = pd.DataFrame({'sub_id': ['S1'], 'd': ['2026-01-01'], 'accumulated_net': [1.07]})
    mat2 = dsu.build_daily_matrix(an, 'sub_id', 'd', 'accumulated_net', GRID, fill_mode='ffill')
    vals2 = mat2.loc['S1'].tolist()
    assert vals2[0] == 1.07 and pd.isna(vals2[1]) and pd.isna(vals2[2])


def test_resolve_fill_mode_forces_none_on_no_fill_field():
    assert dsu.resolve_fill_mode('revenue_per_10k_share', 'ffill') == 'none'
    assert dsu.resolve_fill_mode('yield_7d', 'ffill') == 'none'
    assert dsu.resolve_fill_mode('exchanged_asset_amount', 'ffill') == 'ffill'


def test_build_daily_matrix_no_fill_field_skips_ffill():
    """万份收益：即使整体 fill_mode='ffill'，也退化为不填充（空值即空值）。"""
    nf = pd.DataFrame({'sub_id': ['S1'], 'd': ['2026-01-01'],
                       'revenue_per_10k_share': [5.0]})
    mat = dsu.build_daily_matrix(
        nf, 'sub_id', 'd', 'revenue_per_10k_share', GRID, fill_mode='ffill')
    vals = mat.loc['S1'].tolist()
    assert vals[0] == 5.0 and pd.isna(vals[1]) and pd.isna(vals[2])
    # 对照：同一份数据、非禁填充字段 → 前向填充照常生效
    ok = pd.DataFrame({'sub_id': ['S1'], 'd': ['2026-01-01'],
                       'exchanged_asset_amount': [5.0]})
    mat2 = dsu.build_daily_matrix(
        ok, 'sub_id', 'd', 'exchanged_asset_amount', GRID, fill_mode='ffill')
    assert mat2.loc['S1'].tolist() == [5.0, 5.0, 5.0]


# ------------------------------------------------------------
# 3-3. 到期日右边界截断（到期后一律空值，用户 2026-09-17 口径②）
# ------------------------------------------------------------
def test_resolve_maturity_field_by_dimension():
    assert dsu.resolve_maturity_field('product') == '母产品实际结束日期'
    assert dsu.resolve_maturity_field('sub') == '产品实际结束日期'


def test_resolve_cutoff_spec_includes_end_fields():
    spec = dsu.resolve_cutoff_spec('product', True)
    assert spec['enabled'] is True and spec['field'] == '母产品实际成立日期'
    assert spec['end_enabled'] is True and spec['end_field'] == '母产品实际结束日期'


def test_build_end_cutoff_map_takes_latest():
    basic = pd.DataFrame({
        '登记编码': ['A', 'A', 'B'],
        '母产品实际结束日期': [pd.Timestamp('2026-02-01'), pd.Timestamp('2026-03-15'), None],
    })
    end = dsu.build_end_cutoff_map(basic, '登记编码', '母产品实际结束日期')
    assert end['A'] == pd.Timestamp('2026-03-15')
    assert 'B' not in end


def test_apply_end_cutoff_drops_after_end():
    long_df = pd.DataFrame({
        'sub_id': ['S1', 'S1', 'S1'],
        'd': ['2026-01-01', '2026-01-02', '2026-01-03'],
        'v': [1.0, 2.0, 3.0],
    })
    end = {'S1': pd.Timestamp('2026-01-02')}
    out = dsu.apply_end_cutoff(long_df, 'sub_id', 'd', end)
    assert out['d'].tolist() == ['2026-01-01', '2026-01-02']


def test_build_daily_matrix_end_cutoff_blanks_after_maturity():
    """到期日之后不得再有逐日数据：到期日当天的值不得被前向填充铺到之后。"""
    long_df = pd.DataFrame({'sub_id': ['S1'], 'd': ['2026-01-02'], 'v': [3.0]})
    end = {'S1': pd.Timestamp('2026-01-02')}
    mat = dsu.build_daily_matrix(long_df, 'sub_id', 'd', 'v', GRID, end_cutoffs=end)
    vals = mat.loc['S1'].tolist()
    assert pd.isna(vals[0])     # 01-01 无记录 → 空
    assert vals[1] == 3.0       # 01-02 = 到期日，仍有值
    assert pd.isna(vals[2])     # 01-03 > 到期日 → 置空（未被前向填充）


def test_build_daily_matrix_end_cutoff_drops_records_after_end():
    """到期日之后的底层记录被剔除，不参与前向填充（不得把期后值回灌到期内）。"""
    long_df = pd.DataFrame({
        'sub_id': ['S1', 'S1'],
        'd': ['2026-01-01', '2026-01-03'],
        'v': [1.0, 9.0],
    })
    end = {'S1': pd.Timestamp('2026-01-02')}
    mat = dsu.build_daily_matrix(long_df, 'sub_id', 'd', 'v', GRID, end_cutoffs=end)
    vals = mat.loc['S1'].tolist()
    assert vals[0] == 1.0 and vals[1] == 1.0 and pd.isna(vals[2])


def test_build_daily_matrix_end_cutoff_absent_key_keeps_fill():
    """未取到到期日的 key（存续期产品 actual_end_date 为空）不做右截断。"""
    long_df = pd.DataFrame({'sub_id': ['S1'], 'd': ['2026-01-01'], 'v': [4.0]})
    end = {'S2': pd.Timestamp('2026-01-02')}
    mat = dsu.build_daily_matrix(long_df, 'sub_id', 'd', 'v', GRID, end_cutoffs=end)
    assert mat.loc['S1'].tolist() == [4.0, 4.0, 4.0]


# ------------------------------------------------------------
# 4. 按日期分块组装
# ------------------------------------------------------------
def test_build_daily_wide_date_major_ordering():
    basic = pd.DataFrame({'登记编码': ['A'], '产品实际成立日期': [pd.Timestamp('2026-01-01')]})
    mats = {
        'mgmt': pd.DataFrame([[0.1, None, 0.3]], index=['A'], columns=GRID),
        'sale': pd.DataFrame([[0.05, None, 0.07]], index=['A'], columns=GRID),
    }
    wide = dsu.build_daily_wide(
        basic, mats, '登记编码',
        [('固定管理费（%）', 'mgmt'), ('销售费（%）', 'sale')], GRID)
    daily = [c for c in wide.columns if dsu.is_daily_column(c)]
    # 每天的两个细分列必须相邻（按日期分块，而非按指标分块）
    assert daily == ['2026-01-01固定管理费（%）', '2026-01-01销售费（%）',
                     '2026-01-02固定管理费（%）', '2026-01-02销售费（%）',
                     '2026-01-03固定管理费（%）', '2026-01-03销售费（%）']


# ------------------------------------------------------------
# 5. 首日为空原因核查
# ------------------------------------------------------------
def _audit_df():
    return pd.DataFrame({
        '子产品ID': ['S1', 'S2', 'S3', 'S4'],
        '登记编码': ['Z1', 'Z2', 'Z3', 'Z4'],
        '发行机构销售代码': ['C1', 'C2', 'C3', 'C4'],
        # S2 成立日=2026-01-01（首日即有值，非"早于成立日"）
        '产品实际成立日期': [pd.Timestamp('2026-01-02'), pd.Timestamp('2026-01-01'),
                             pd.Timestamp('2026-01-02'), pd.Timestamp('2026-01-02')],
        '2026-01-01万份收益': [None, 0.6, None, None],
        '2026-01-02万份收益': [0.5, 0.6, None, None],
        '2026-01-03万份收益': [0.5, None, None, None],
    })


def test_first_day_audit_cases():
    st = dsu.first_day_audit(_audit_df(), GRID, ['万份收益'], '子产品ID', '产品实际成立日期',
                             prev_keys={'S3'})
    assert st['行数'] == 4
    assert st['首日有值行数'] == 1          # S2
    assert st['首日为空行数'] == 3          # S1/S3/S4
    assert st['合法①成立日当天'] == 1       # S1 首个非空日=01-02=成立日
    assert st['合法②全空'] == 1             # S4 全空且无历史
    assert st['异常行数'] == 1              # S3 全空但历史有记录
    assert 'S3' in st['异常明细']['子产品ID'].tolist()


def test_first_day_audit_flags_data_before_start():
    df = _audit_df()
    df.loc[1, '产品实际成立日期'] = pd.Timestamp('2026-01-02')   # S2 首日有值却早于成立日 → 异常
    st = dsu.first_day_audit(df, GRID, ['万份收益'], '子产品ID', '产品实际成立日期',
                             prev_keys=set())
    assert st['异常行数'] == 1
    assert dsu.FIRST_DAY_ANOMALY_BEFORE_START in st['异常明细']['判定'].tolist()


# ------------------------------------------------------------
# 6. 两段式检查报告
# ------------------------------------------------------------
def test_two_part_check_report(tmp_path):
    from check_report_generator import generate_markdown_report
    from data_check_analyzer import run_data_check

    basic = pd.DataFrame({
        '产品ID': ['P1', 'P2'], '子产品ID': ['S1', 'S2'],
        '登记编码': ['Z1', 'Z2'], '发行机构销售代码': ['C1', 'C2'],
        '发行机构': ['机构A', '机构A'], '母产品名称': ['M1', 'M2'], '子产品名称': ['S1', 'S2'],
        '最短持有期限（天）': [1, 1],
        '产品实际成立日期': [pd.Timestamp('2026-01-02'), pd.Timestamp('2026-01-01')],
        '母产品实际成立日期': [pd.Timestamp('2026-01-02'), pd.Timestamp('2026-01-01')],
    })
    wide = basic.copy()
    for d in GRID:
        wide[f'{d}万份收益'] = [0.5, 0.6]

    data_file = tmp_path / 'wide.xlsx'
    wide.to_excel(data_file, index=False)

    # 第 1 段：产品数据（基础信息块）→ 既有规则引擎 + 既有样式
    part1 = run_data_check(data_file_path=str(data_file), df=basic, generate_report=False,
                           requirement_spec={'product_scope': {'dimension': 'sub'}})
    assert part1 is not None
    assert part1.report_path == ''            # 未落盘

    # 第 2 段：日期序列 → R096/R097/R098
    part2 = dsu.run_daily_series_checks(wide, str(data_file), GRID)
    assert part2 is not None
    ids = {r.rule_id for r in list(part2.anomaly_results) + list(part2.compliance_results)}
    assert ids == {'R096', 'R097', 'R098'}
    assert part2.summary['date_series']['grid_days'] == 3

    part1.extra_reports = [part2]
    md = tmp_path / 'report.md'
    generate_markdown_report(part1, str(md), mode='standalone')
    content = md.read_text(encoding='utf-8')

    assert '任务专属检查段（日期序列宽表）' in content
    assert '日期序列（逐日宽表）检查' in content
    assert 'R096' in content and 'R097' in content and 'R098' in content
    assert '逐日序列口径' in content


# ------------------------------------------------------------
# 7. 逐日序列检查规则清单
# ------------------------------------------------------------
def test_daily_series_rules_include_r098():
    assert dsu.DAILY_SERIES_RULES == ['R096', 'R097', 'R098']


# ------------------------------------------------------------
# 8. 矩阵键列（行维度/指标维度联动；代表性子产品）
# ------------------------------------------------------------
def test_resolve_matrix_key_col():
    # 母产品级指标 → 母产品键
    assert dsu.resolve_matrix_key_col('product') == '登记编码'
    # 子产品级指标 → 子产品键（母产品维度行时该列即代表性子产品，规范 47）
    assert dsu.resolve_matrix_key_col('sub') == '子产品ID'
    assert dsu.resolve_matrix_key_col(None) == '子产品ID'
    assert dsu.PRODUCT_KEY_COL == '登记编码'
    assert dsu.REPRESENTATIVE_SUB_COL == '子产品ID'


# ------------------------------------------------------------
# 9. 可选派生字段「母产品实际结束日期」（仅逐日序列展示主题输出）
# ------------------------------------------------------------
def test_resolve_extra_fields_optional_prod_end_date():
    from basic_info_fields import (
        PROD_ACTUAL_END_DATE_FIELD, NEW_SHARE_FLAG_FIELD,
        PROD_ACTUAL_START_DATE_FIELD, resolve_extra_fields,
    )
    # 默认（其余主题）：21 默认 + 2 派生，口径不变
    assert resolve_extra_fields() == [PROD_ACTUAL_START_DATE_FIELD, NEW_SHARE_FLAG_FIELD]
    # 逐日序列展示主题：追加可选派生字段「母产品实际结束日期」
    assert resolve_extra_fields(True) == [
        PROD_ACTUAL_START_DATE_FIELD, NEW_SHARE_FLAG_FIELD, PROD_ACTUAL_END_DATE_FIELD]


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
