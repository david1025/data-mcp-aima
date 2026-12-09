#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_shelf_level_filter - 多级货架筛选测试（v2.1.7 新增）

版本: v1.0.0
创建日期: 2026-07-27

验证：
  1. _is_shelf_value_filled：空值/占位符/正常值的判断
  2. filter_by_shelf_level：按级别筛选（仅一级/二级/三级/四级）
  3. build_shelf_level_filter_sql：生成 SQL WHERE 条件
  4. 多级货架筛选规则的正确性

业务规则（来自客户确认）：
  - 仅导出一级货架：l1 非空 ∧ l2/l3/l4 都为空
  - 仅导出二级货架：l1/l2 非空 ∧ l3/l4 都为空
  - 仅导出三级货架：l1/l2/l3 非空 ∧ l4 为空
  - 仅导出四级货架：l1/l2/l3/l4 都非空

运行方式：
  python -m pytest test_shelf_level_filter.py -v
"""

import importlib.util
import os as _os
import sys as _sys
from pathlib import Path as _Path

_SELF_DIR = _Path(__file__).resolve().parent
_SCRIPTS_DIR = _os.fspath(_SELF_DIR.parents[0] / 'scripts')
_KB_PATH_FILE = _Path(_SCRIPTS_DIR) / 'kb_path.py'
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
_sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

_SHELF_UTILS_FILE = _SELF_DIR / 'shelf_data_utils.py'
_SHELF_UTILS_SPEC = importlib.util.spec_from_file_location('shelf_data_utils', _SHELF_UTILS_FILE)
if _SHELF_UTILS_SPEC is None or _SHELF_UTILS_SPEC.loader is None:
    raise ImportError(f'无法加载 shelf_data_utils: {_SHELF_UTILS_FILE}')
_SHELF_UTILS_MODULE = _sys.modules.get('shelf_data_utils')
if _SHELF_UTILS_MODULE is None:
    _SHELF_UTILS_MODULE = importlib.util.module_from_spec(_SHELF_UTILS_SPEC)
    _sys.modules['shelf_data_utils'] = _SHELF_UTILS_MODULE
    _SHELF_UTILS_SPEC.loader.exec_module(_SHELF_UTILS_MODULE)

import math
import pytest
import pandas as pd

from shelf_data_utils import (
    filter_by_shelf_level,
    build_shelf_level_filter_sql,
    SHELF_LEVEL_L1,
    SHELF_LEVEL_L2,
    SHELF_LEVEL_L3,
    SHELF_LEVEL_L4,
    SHELF_LEVEL_COLUMNS,
    SHELF_LEVEL_CN_COLUMNS,
    SHELF_LEVEL_ORDER,
    _is_shelf_value_filled,
    _level_index,
)


# ============================================================
# _is_shelf_value_filled 测试
# ============================================================

class TestIsShelfValueFilled:
    """_is_shelf_value_filled 单元测试"""

    @pytest.mark.parametrize("value,expected", [
        ('收益进阶', True),
        ('磐石·固收+', True),
        ('高端理财', True),
        ('XYZ', True),
        # 空值
        ('', False),
        ('   ', False),
        (None, False),
        # 占位符
        ('--', False),
        ('  --  ', False),  # 修剪后是 '--'
        # 特殊字符串
        ('nan', False),
        ('NaN', False),
        ('null', False),
        ('None', False),
    ])
    def test_value_judgement(self, value, expected):
        """测试各种值的填充判断"""
        assert _is_shelf_value_filled(value) == expected

    def test_nan_float(self):
        """测试 NaN float"""
        assert _is_shelf_value_filled(float('nan')) is False
        assert _is_shelf_value_filled(math.nan) is False

    def test_zero_int(self):
        """测试 0（不是空）"""
        # 0 不是 None/nan/空字符串/--，视为已填充
        # 注：实际业务里 0 不会出现，这里只是边界测试
        assert _is_shelf_value_filled(0) is True


# ============================================================
# filter_by_shelf_level 测试
# ============================================================

class TestFilterByShelfLevel:
    """filter_by_shelf_level 单元测试"""

    def setup_method(self):
        """准备测试数据：包含各种货架级别组合的 DataFrame"""
        self.df = pd.DataFrame({
            'l1shelf': [
                '收益进阶',  # 仅 l1
                '收益进阶',  # l1 + l2
                '收益进阶',  # l1 + l2 + l3
                '收益进阶',  # l1 + l2 + l3 + l4
                '稳健理财',  # 仅 l1（不同名称）
                '稳健理财',  # l1 + l2
                '稳健理财',  # l1 + l2 + l3
                '现金管理',  # 仅 l1
                '现金管理',  # l1 + l3（跳级）
                '现金管理',  # l1 + l2 + l3 + l4
            ],
            'l2shelf': [
                '',
                '磐石·固收+',
                '中短债',
                '精选',
                '',
                '低波动',
                '中短债',
                '',
                '',
                'A 类',
            ],
            'l3shelf': [
                '',
                '',
                '高端理财',
                '高端理财',
                '',
                '',
                '低波动',
                '',
                '高端',
                '高端',
            ],
            'l4shelf': [
                '',
                '',
                '',
                '具体产品',
                '',
                '',
                '',
                '',
                '',
                '具体',
            ],
        })

    def test_filter_l1(self):
        """仅导出一级货架：l1 非空 ∧ l2/l3/l4 都为空"""
        result = filter_by_shelf_level(self.df, SHELF_LEVEL_L1)
        # 期望：第 0、4、7 行（仅 l1）
        assert len(result) == 3, f'期望 3 行，实际 {len(result)} 行'
        l1_values = result['l1shelf'].tolist()
        assert '收益进阶' in l1_values  # 第 0 行
        assert '稳健理财' in l1_values  # 第 4 行
        assert '现金管理' in l1_values  # 第 7 行

    def test_filter_l2(self):
        """仅导出二级货架：l1/l2 非空 ∧ l3/l4 都为空"""
        result = filter_by_shelf_level(self.df, SHELF_LEVEL_L2)
        # 期望：第 1、5 行（l1+l2，没有 l3/l4）
        assert len(result) == 2, f'期望 2 行，实际 {len(result)} 行'
        l1_values = result['l1shelf'].tolist()
        assert '收益进阶' in l1_values  # 第 1 行
        assert '稳健理财' in l1_values  # 第 5 行

    def test_filter_l3(self):
        """仅导出三级货架：l1/l2/l3 非空 ∧ l4 为空"""
        result = filter_by_shelf_level(self.df, SHELF_LEVEL_L3)
        # 期望：第 2、6 行（l1+l2+l3，没有 l4）
        assert len(result) == 2, f'期望 2 行，实际 {len(result)} 行'
        l1_values = result['l1shelf'].tolist()
        assert '收益进阶' in l1_values  # 第 2 行
        assert '稳健理财' in l1_values  # 第 6 行

    def test_filter_l4(self):
        """仅导出四级货架：l1/l2/l3/l4 都非空"""
        result = filter_by_shelf_level(self.df, SHELF_LEVEL_L4)
        # 期望：第 3、9 行（l1+l2+l3+l4）
        assert len(result) == 2, f'期望 2 行，实际 {len(result)} 行'
        l1_values = result['l1shelf'].tolist()
        assert '收益进阶' in l1_values  # 第 3 行
        assert '现金管理' in l1_values  # 第 9 行

    def test_filter_invalid_level(self):
        """测试非法 level"""
        with pytest.raises(ValueError, match='level 必须是'):
            filter_by_shelf_level(self.df, 'l5')

    def test_filter_empty_dataframe(self):
        """测试空 DataFrame"""
        empty_df = pd.DataFrame(columns=['l1shelf', 'l2shelf', 'l3shelf', 'l4shelf'])
        result = filter_by_shelf_level(empty_df, SHELF_LEVEL_L1)
        assert len(result) == 0

    def test_filter_missing_columns(self):
        """测试缺失列"""
        bad_df = pd.DataFrame({'l1shelf': ['A'], 'l2shelf': ['']})
        with pytest.raises(ValueError, match='缺少必需的货架列'):
            filter_by_shelf_level(bad_df, SHELF_LEVEL_L1)

    def test_filter_with_placeholder(self):
        """测试 '--' 占位符应当被视为空"""
        df_with_placeholder = pd.DataFrame({
            'l1shelf': ['A', 'A', 'A'],
            'l2shelf': ['', '--', ''],
            'l3shelf': ['', '', '--'],
            'l4shelf': ['', '', ''],
        })
        # 第 0 行：仅 l1（l2='' 空，l3='' 空，l4='' 空）✓
        # 第 1 行：l2='--' 视为空，l3='' 空 → 仅 l1 ✓
        # 第 2 行：l2='' 空，l3='--' 视为空 → 仅 l1 ✓
        result = filter_by_shelf_level(df_with_placeholder, SHELF_LEVEL_L1)
        assert len(result) == 3


# ============================================================
# build_shelf_level_filter_sql 测试
# ============================================================

class TestBuildShelfLevelFilterSql:
    """build_shelf_level_filter_sql 单元测试"""

    def test_l1_sql(self):
        """仅导出一级货架的 SQL"""
        sql = build_shelf_level_filter_sql(SHELF_LEVEL_L1)
        # 必须包含 l1 非空条件
        assert "l1shelf IS NOT NULL" in sql
        assert "TRIM(l1shelf) != ''" in sql
        assert "TRIM(l1shelf) != '--'" in sql
        # 必须包含 l2/l3/l4 空条件
        assert "l2shelf IS NULL" in sql
        assert "l3shelf IS NULL" in sql
        assert "l4shelf IS NULL" in sql

    def test_l2_sql(self):
        """仅导出二级货架的 SQL"""
        sql = build_shelf_level_filter_sql(SHELF_LEVEL_L2)
        # 必须包含 l1/l2 非空条件
        assert "l1shelf IS NOT NULL" in sql
        assert "l2shelf IS NOT NULL" in sql
        # 必须包含 l3/l4 空条件
        assert "l3shelf IS NULL" in sql
        assert "l4shelf IS NULL" in sql
        # 不应要求 l1 也为"空"
        assert "l1shelf IS NULL" not in sql

    def test_l3_sql(self):
        """仅导出三级货架的 SQL"""
        sql = build_shelf_level_filter_sql(SHELF_LEVEL_L3)
        # 必须包含 l1/l2/l3 非空条件
        assert "l1shelf IS NOT NULL" in sql
        assert "l2shelf IS NOT NULL" in sql
        assert "l3shelf IS NOT NULL" in sql
        # 必须包含 l4 空条件
        assert "l4shelf IS NULL" in sql
        # 不应要求 l1/l2 也为"空"
        assert "l1shelf IS NULL" not in sql
        assert "l2shelf IS NULL" not in sql

    def test_l4_sql(self):
        """仅导出四级货架的 SQL（最深层级，只需 l4 非空）"""
        sql = build_shelf_level_filter_sql(SHELF_LEVEL_L4)
        # 必须包含 l4 非空条件
        assert "l4shelf IS NOT NULL" in sql
        # 不应要求其他级别为空（已是最深层）
        assert "l1shelf IS NULL" not in sql
        assert "l2shelf IS NULL" not in sql
        assert "l3shelf IS NULL" not in sql

    def test_invalid_level(self):
        """测试非法 level"""
        with pytest.raises(ValueError, match='level 必须是'):
            build_shelf_level_filter_sql('l5')


# ============================================================
# 常量测试
# ============================================================

class TestShelfLevelConstants:
    """多级货架常量测试"""

    def test_level_order(self):
        """级别顺序必须正确"""
        assert SHELF_LEVEL_ORDER == ['l1', 'l2', 'l3', 'l4']

    def test_level_columns_mapping(self):
        """级别到列名的映射"""
        assert SHELF_LEVEL_COLUMNS[SHELF_LEVEL_L1] == 'l1shelf'
        assert SHELF_LEVEL_COLUMNS[SHELF_LEVEL_L2] == 'l2shelf'
        assert SHELF_LEVEL_COLUMNS[SHELF_LEVEL_L3] == 'l3shelf'
        assert SHELF_LEVEL_COLUMNS[SHELF_LEVEL_L4] == 'l4shelf'

    def test_level_cn_columns_mapping(self):
        """级别到中文列名的映射"""
        assert SHELF_LEVEL_CN_COLUMNS[SHELF_LEVEL_L1] == '一级货架'
        assert SHELF_LEVEL_CN_COLUMNS[SHELF_LEVEL_L2] == '二级货架'
        assert SHELF_LEVEL_CN_COLUMNS[SHELF_LEVEL_L3] == '三级货架'
        assert SHELF_LEVEL_CN_COLUMNS[SHELF_LEVEL_L4] == '四级货架'

    def test_level_index(self):
        """级别索引"""
        assert _level_index(SHELF_LEVEL_L1) == 0
        assert _level_index(SHELF_LEVEL_L2) == 1
        assert _level_index(SHELF_LEVEL_L3) == 2
        assert _level_index(SHELF_LEVEL_L4) == 3
        with pytest.raises(ValueError):
            _level_index('l5')


# ============================================================
# 业务场景综合测试
# ============================================================

class TestBusinessScenarios:
    """业务场景综合测试"""

    def test_realistic_scenario(self):
        """真实业务场景测试

        场景：某银行APP货架体系
        - 收益进阶（一级）下分：磐石·固收+（二级）→ 高端理财（三级）→ 具体产品（四级）
        - 收益进阶（一级）下分：精选固收（二级）
        - 稳健理财（一级）下分：中短债（二级）→ 低波动（三级）
        - 现金管理（一级）下直接挂产品（无下级）
        """
        df = pd.DataFrame({
            'l1shelf': ['收益进阶'] * 5 + ['稳健理财'] * 2 + ['现金管理'] * 2,
            'l2shelf': [
                '磐石·固收+', '磐石·固收+', '磐石·固收+',  # 3 条
                '精选固收', '精选固收',  # 2 条
                '中短债', '中短债',  # 2 条
                '', '',  # 现金管理无下级
            ],
            'l3shelf': [
                '', '高端理财', '高端理财',  # 磐石·固收+ 下的高端理财
                '', '',  # 精选固收无下级
                '', '低波动',  # 中短债下的低波动
                '', '',  # 现金管理无下级
            ],
            'l4shelf': [
                '', '', '具体产品',  # 磐石·固收+ → 高端理财 → 具体产品
                '', '',
                '', '',
                '', '',
            ],
        })

        # 仅导出一级：只有"现金管理"2 条满足（l1 非空 ∧ l2/l3/l4 都为空）
        # 其他一级（收益进阶/稳健理财）都有下级，不满足"仅一级"
        l1_result = filter_by_shelf_level(df, SHELF_LEVEL_L1)
        assert len(l1_result) == 2, f'一级筛选: 期望 2 行（现金管理 2 条），实际 {len(l1_result)}'
        # 全部应该是"现金管理"
        assert all(l1_result['l1shelf'] == '现金管理')

        # 仅导出二级：l1 非空 + l2 非空 + l3/l4 都为空
        # 行 0: l1=收益进阶, l2=磐石·固收+, l3='' → ✓
        # 行 3, 4: l1=收益进阶, l2=精选固收, l3='' → ✓✓ (2 行)
        # 行 5: l1=稳健理财, l2=中短债, l3='' → ✓
        # 共 4 行
        l2_result = filter_by_shelf_level(df, SHELF_LEVEL_L2)
        assert len(l2_result) == 4, f'二级筛选: 期望 4 行（磐石·固收+ 1 + 精选固收 2 + 中短债 1），实际 {len(l2_result)}'

        # 仅导出三级：l1/l2/l3 都非空 + l4 为空
        # 行 1: l1=收益进阶, l2=磐石·固收+, l3=高端理财, l4='' → ✓
        # 行 6: l1=稳健理财, l2=中短债, l3=低波动, l4='' → ✓
        # 共 2 行
        l3_result = filter_by_shelf_level(df, SHELF_LEVEL_L3)
        assert len(l3_result) == 2, f'三级筛选: 期望 2 行（高端理财 1 + 低波动 1），实际 {len(l3_result)}'

        # 仅导出四级：l1/l2/l3/l4 都非空
        # 磐石·固收+ → 高端理财 → 具体产品 1 条
        l4_result = filter_by_shelf_level(df, SHELF_LEVEL_L4)
        assert len(l4_result) == 1, f'四级筛选: 期望 1 行（具体产品），实际 {len(l4_result)}'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
