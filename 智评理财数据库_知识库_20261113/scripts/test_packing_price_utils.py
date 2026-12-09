#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_packing_price_utils - 打包价（同义：费前业绩比较基准）单元测试（v1.0）

版本: v1.0
创建日期: 2026-09-11

覆盖范围：
  1. 单档打包价求和 = 业绩比较基准（某档） + 固定管理费 + 托管费 + 销售费
  2. 缺值语义：四要素任一缺失/非数值 → 无源可算（None，不按 0 填充）
  3. 三费为 0 仍可算（免费份额）
  4. DataFrame 批量三档计算（英文列名 / 中文列名）
  5. 缺三费列 → 各档位为空
  6. 精度（保留 4 位小数）

运行方式：
    python -m pytest scripts/test_packing_price_utils.py -v
"""

import os
import re
import sys

import pandas as pd
import pytest

# 引导 scripts 目录（本测试与 packing_price_utils 同目录）
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import packing_price_utils as ppu


# ============================================================
# 1. 单项打包价求和
# ============================================================

class TestComputePackingPrice:
    def test_normal_sum(self):
        """打包价 = 基准 + 固定管理费 + 托管费 + 销售费"""
        assert ppu.compute_packing_price(3.5, 0.3, 0.05, 0.2) == 4.05

    def test_zero_fees(self):
        """三费为 0（免费份额）仍可算"""
        assert ppu.compute_packing_price(2.0, 0.0, 0.0, 0.0) == 2.0

    def test_string_numbers(self):
        """字符串数值可数值化"""
        assert ppu.compute_packing_price('3.0', '0.3', '0.05', '0.2') == 3.55

    def test_round_4_decimals(self):
        """结果保留 4 位小数"""
        assert ppu.compute_packing_price(1.11111, 0.12345, 0.06789, 0.22222) == 1.5247

    def test_missing_fee_none(self):
        """三费任一缺失 → 无源可算"""
        assert ppu.compute_packing_price(3.0, 0.3, None, 0.2) is None

    def test_missing_benchmark_none(self):
        """基准缺失 → 无源可算"""
        assert ppu.compute_packing_price(None, 0.3, 0.05, 0.2) is None

    def test_non_numeric_none(self):
        """非数值 → 无源可算"""
        assert ppu.compute_packing_price(3.0, 'N/A', 0.05, 0.2) is None

    def test_empty_string_none(self):
        """空字符串 → 无源可算"""
        assert ppu.compute_packing_price(3.0, 0.3, '', 0.2) is None

    def test_nan_none(self):
        """NaN → 无源可算"""
        assert ppu.compute_packing_price(float('nan'), 0.3, 0.05, 0.2) is None

    def test_bool_none(self):
        """布尔值不视为数值"""
        assert ppu.compute_packing_price(True, 0.3, 0.05, 0.2) is None


# ============================================================
# 2. 单行三档计算
# ============================================================

class TestComputePackingPriceBounds:
    def test_bounds(self):
        row = {
            'benchmark_min': 3.0, 'benchmark_middle': 3.5, 'benchmark_max': 4.0,
            'fixed_management_fee': 0.3, 'custody_fee': 0.05, 'sales_fee': 0.2,
        }
        res = ppu.compute_packing_price_bounds(row)
        assert res['下限'] == 3.55
        assert res['中枢'] == 4.05
        assert res['上限'] == 4.55

    def test_no_bounds_type_both_empty(self):
        """无上下限类型：下限/上限为空，中枢亦为空"""
        row = {
            'benchmark_min': None, 'benchmark_middle': None, 'benchmark_max': None,
            'fixed_management_fee': 0.3, 'custody_fee': 0.05, 'sales_fee': 0.2,
        }
        res = ppu.compute_packing_price_bounds(row)
        assert res['下限'] is None and res['中枢'] is None and res['上限'] is None


# ============================================================
# 3. DataFrame 批量
# ============================================================

class TestAddPackingPriceColumns:
    def test_dataframe_en_columns(self):
        df = pd.DataFrame([
            {'benchmark_min': 3.0, 'benchmark_middle': 3.5, 'benchmark_max': 4.0,
             'fixed_management_fee': 0.3, 'custody_fee': 0.05, 'sales_fee': 0.2},
            {'benchmark_min': 2.0, 'benchmark_middle': 2.5, 'benchmark_max': 3.0,
             'fixed_management_fee': 0.0, 'custody_fee': 0.0, 'sales_fee': 0.0},
        ])
        out = ppu.add_packing_price_columns(df)
        assert list(out['打包价下限（%）']) == [3.55, 2.0]
        assert list(out['打包价中枢（%）']) == [4.05, 2.5]
        assert list(out['打包价上限（%）']) == [4.55, 3.0]

    def test_dataframe_cn_columns(self):
        df = pd.DataFrame([{
            '业绩比较基准下限（%）': 3.0, '业绩比较基准中枢（%）': 3.5,
            '业绩比较基准上限（%）': 4.0,
            '固定管理费（%）': 0.3, '托管费（%）': 0.05, '销售费（%）': 0.2,
        }])
        out = ppu.add_packing_price_columns(df, use_cn_columns=True)
        assert out['打包价下限（%）'].iloc[0] == 3.55
        assert out['打包价中枢（%）'].iloc[0] == 4.05
        assert out['打包价上限（%）'].iloc[0] == 4.55

    def test_missing_fee_columns_all_null(self):
        df = pd.DataFrame([{
            'benchmark_min': 3.0, 'benchmark_middle': 3.5, 'benchmark_max': 4.0,
        }])
        out = ppu.add_packing_price_columns(df)
        assert pd.isna(out['打包价下限（%）']).all()
        assert pd.isna(out['打包价中枢（%）']).all()
        assert pd.isna(out['打包价上限（%）']).all()

    def test_original_not_mutated(self):
        df = pd.DataFrame([{
            'benchmark_min': 3.0, 'benchmark_middle': 3.5, 'benchmark_max': 4.0,
            'fixed_management_fee': 0.3, 'custody_fee': 0.05, 'sales_fee': 0.2,
        }])
        _ = ppu.add_packing_price_columns(df)
        assert '打包价下限（%）' not in df.columns

    def test_bad_input(self):
        with pytest.raises(ValueError, match='DataFrame'):
            ppu.add_packing_price_columns([1, 2, 3])

    def test_partial_missing_fee_row(self):
        """某行三费部分缺失 → 该行各档为空，其余行正常"""
        df = pd.DataFrame([
            {'benchmark_min': 3.0, 'benchmark_middle': 3.5, 'benchmark_max': 4.0,
             'fixed_management_fee': 0.3, 'custody_fee': 0.05, 'sales_fee': 0.2},
            {'benchmark_min': 3.0, 'benchmark_middle': 3.5, 'benchmark_max': 4.0,
             'fixed_management_fee': 0.3, 'custody_fee': None, 'sales_fee': 0.2},
        ])
        out = ppu.add_packing_price_columns(df)
        assert out['打包价中枢（%）'].iloc[0] == 4.05
        assert pd.isna(out['打包价中枢（%）'].iloc[1])


# ============================================================
# 4. 常量口径
# ============================================================

class TestConstants:
    def test_fee_components_order(self):
        """三费口径固定为 固定管理费 + 托管费 + 销售费"""
        assert ppu.PACKING_PRICE_FEE_COMPONENTS == [
            'fixed_management_fee', 'custody_fee', 'sales_fee']

    def test_bounds_order(self):
        assert ppu.PACKING_PRICE_BOUNDS == ('下限', '中枢', '上限')

    def test_output_columns(self):
        assert ppu.PACKING_PRICE_COLUMNS == {
            '下限': '打包价下限（%）',
            '中枢': '打包价中枢（%）',
            '上限': '打包价上限（%）',
        }


# ============================================================
# 5. 确认项解析（是否导出打包价）
# ============================================================

class TestParsePackingPriceExport:
    def test_yes_options(self):
        assert ppu.parse_packing_price_export('①是（追加三列）') is True
        assert ppu.parse_packing_price_export('是') is True
        assert ppu.parse_packing_price_export('导出') is True

    def test_no_options(self):
        assert ppu.parse_packing_price_export('②否（默认，不追加）') is False
        assert ppu.parse_packing_price_export('否') is False
        assert ppu.parse_packing_price_export('不导出') is False

    def test_unrecognized(self):
        assert ppu.parse_packing_price_export('') is None
        assert ppu.parse_packing_price_export(None) is None
        assert ppu.parse_packing_price_export('abc') is None


# ============================================================
# 6. 门禁（require_packing_price_export）与用户确认
# ============================================================

class TestPackingPriceGate:
    def setup_method(self):
        import confirmation_status as cs
        cs.clear_all()

    def teardown_method(self):
        import confirmation_status as cs
        cs.clear_all()

    def test_not_requested_no_gate(self):
        """requested=False 不做要求（向后兼容）"""
        assert ppu.require_packing_price_export(False) is False
        assert ppu.is_packing_price_export_requested() is False

    def test_requested_without_confirmation_raises(self):
        import pytest
        with pytest.raises(RuntimeError, match='门禁'):
            ppu.require_packing_price_export(True)

    def test_batch_confirmation_not_effective(self):
        """batch 预置不算用户主动确认 → 不追加、门禁阻断"""
        import confirmation_status as cs
        cs.register_batch_confirmed('是否导出打包价', value='①是（追加三列）')
        assert ppu.is_packing_price_export_requested() is False
        import pytest
        with pytest.raises(RuntimeError, match='门禁'):
            ppu.require_packing_price_export(True)

    def test_user_yes(self):
        import confirmation_status as cs
        with cs.user_confirmation_context():
            cs.register_active_user_confirmed('是否导出打包价', value='①是（追加三列）')
        assert ppu.is_packing_price_export_requested() is True
        assert ppu.require_packing_price_export(True) is True

    def test_user_no(self):
        import confirmation_status as cs
        with cs.user_confirmation_context():
            cs.register_active_user_confirmed('是否导出打包价', value='②否（默认，不追加）')
        assert ppu.is_packing_price_export_requested() is False
        import pytest
        with pytest.raises(RuntimeError, match='门禁'):
            ppu.require_packing_price_export(True)


# ============================================================
# 7. enrich_packing_price（从库补全缺失侧）
# ============================================================

class _FakeDb:
    """最小化 db 桩：按 SQL 中的 sub_id 条件返回内存行。"""

    def __init__(self, bench_rows=None, fee_rows=None):
        self.bench_rows = bench_rows or []
        self.fee_rows = fee_rows or []

    def connect_db(self):
        pass

    def read_data(self, sql):
        ids = set(re.findall(r"sub_id = '([^']+)'", sql))
        if 'lh_dc_wealth_benchmark_summary' in sql:
            return [r for r in self.bench_rows if r['sub_id'] in ids]
        if 'lh_dc_wealth_commision_charge' in sql:
            return [r for r in self.fee_rows
                    if r['sub_id'] in ids and f"source_type = {r['source_type']}" in sql]
        return []


class TestEnrichPackingPrice:
    def test_benchmark_present_fees_queried(self):
        """业绩比较基准导出场景：df 含基准，缺三费 → 从库补全后计算"""
        import pandas as pd
        db = _FakeDb(fee_rows=[
            {'sub_id': 'S1', 'source_type': 2, 'fee_date': '2026-01-01',
             'fixed_management_fee': 0.3, 'custody_fee': 0.05, 'sales_fee': 0.2},
        ])
        df = pd.DataFrame([{
            'sub_id': 'S1', 'benchmark_min': 3.0,
            'benchmark_middle': 3.5, 'benchmark_max': 4.0,
        }])
        out = ppu.enrich_packing_price(df, db, as_of_date='2026-06-30')
        assert out['打包价下限（%）'].iloc[0] == 3.55
        assert out['打包价中枢（%）'].iloc[0] == 4.05
        assert out['打包价上限（%）'].iloc[0] == 4.55

    def test_fee_present_benchmark_queried(self):
        """固定费率导出场景：df 含中文三费，缺基准 → 从库补全后计算"""
        import pandas as pd
        db = _FakeDb(bench_rows=[
            {'sub_id': 'S2', 'id': 1, 'benchmark_start_date': '2026-01-01',
             'benchmark_end_date': None, 'benchmark_min': 3.0,
             'benchmark_middle': 3.5, 'benchmark_max': 4.0},
        ])
        df = pd.DataFrame([{
            '子产品ID': 'S2',
            '固定管理费（%）': 0.3, '托管费（%）': 0.05, '销售费（%）': 0.2,
        }])
        out = ppu.enrich_packing_price(df, db, as_of_date='2026-06-30')
        assert out['打包价中枢（%）'].iloc[0] == 4.05

    def test_missing_sub_id_raises(self):
        import pandas as pd
        import pytest
        df = pd.DataFrame([{'产品名称': 'X'}])
        with pytest.raises(ValueError, match='sub_id'):
            ppu.enrich_packing_price(df, _FakeDb())


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-v']))
