# -*- coding: utf-8 -*-
"""
test_c082_underlying_dedup_theme_key - 去重键校验"主题自定义唯一键"契约测试

冻结 2026-09-14（国有理财公司底层资产统计复盘）共享代码修复：

根因：data_integrity_checker.verify_dedup_keys 硬编码子产品维度唯一键为
(登记编码, 发行机构销售代码)。底层资产等"一条子产品含多条资产明细"的主题，
其唯一键是 [子产品ID, 底层资产序号]（由适配器 check_requirement_spec.uniqueness_fields
提供），按默认键必然重复 → 正确导出被恒定误报 DI-DEDUP-001 critical
（实例：国有理财公司底层资产 85957 条误报）。

修复：verify_dedup_keys 新增 unique_fields 参数，run_integrity_checks 透传
context['uniqueness_fields']；未提供时维持默认键行为（向后兼容）。
"""
import pandas as pd

from scripts.data_integrity_checker import verify_dedup_keys, run_integrity_checks


def _underlying_asset_df():
    """底层资产雏形：同一子产品（同登记编码+同销售代码）含多条资产序号明细。"""
    return pd.DataFrame({
        '产品ID': ['P1', 'P1', 'P1', 'P2'],
        '子产品ID': ['S1', 'S1', 'S1', 'S2'],
        '登记编码': ['Z001', 'Z001', 'Z001', 'Z002'],
        '发行机构销售代码': ['A', 'A', 'A', 'A'],
        '底层资产序号': [1, 2, 3, 1],
        '投资方式': ['直接投资', '直接投资', '间接投资', '直接投资'],
    })


# ============================================================
# 1. 主题唯一键：健康底层资产导出不再误报
# ============================================================

def test_theme_unique_fields_no_false_alarm():
    """健康底层资产数据（同登记编码多资产序号）按主题唯一键校验应通过。"""
    df = _underlying_asset_df()
    result = verify_dedup_keys(df, dimension='sub',
                               unique_fields=['子产品ID', '底层资产序号'])
    assert result.passed, f'不应误报: {[i.message for i in result.issues]}'
    assert result.issues == []


def test_default_key_still_false_alarms_for_underlying():
    """未提供主题唯一键时，沿用默认 (登记编码, 销售代码)，底层资产仍会误报（回归保护）。"""
    df = _underlying_asset_df()
    result = verify_dedup_keys(df, dimension='sub')
    assert not result.passed
    assert result.issues[0].code == 'DI-DEDUP-001'


# ============================================================
# 2. 主题唯一键：真实重复仍被拦截
# ============================================================

def test_theme_unique_fields_detect_real_duplicate():
    """按主题唯一键存在真实重复（同子产品同资产序号）→ DI-DEDUP-001。"""
    df = pd.DataFrame({
        '子产品ID': ['S1', 'S1'],
        '底层资产序号': [1, 1],
        '登记编码': ['Z001', 'Z001'],
        '发行机构销售代码': ['A', 'A'],
    })
    result = verify_dedup_keys(df, dimension='sub',
                               unique_fields=['子产品ID', '底层资产序号'])
    assert not result.passed
    assert result.issues[0].code == 'DI-DEDUP-001'
    assert '子产品ID' in result.issues[0].field


# ============================================================
# 3. 主题唯一键字段缺失 → 回落默认逻辑（不误报）
# ============================================================

def test_theme_unique_fields_missing_col_falls_back():
    """unique_fields 含 df 不存在的列时，回落默认逻辑（此处默认键不重复 → 通过）。"""
    df = pd.DataFrame({
        '登记编码': ['Z001', 'Z002'],
        '发行机构销售代码': ['A', 'A'],
    })
    result = verify_dedup_keys(df, dimension='sub',
                               unique_fields=['子产品ID', '底层资产序号'])
    assert result.passed


# ============================================================
# 4. run_integrity_checks 透传 uniqueness_fields
# ============================================================

def test_run_integrity_checks_passes_uniqueness_fields():
    """上下文提供 uniqueness_fields → 去重键校验按主题键判定，不误报。"""
    df = _underlying_asset_df()
    results = run_integrity_checks(df=df, context={
        'dimension': 'sub',
        'uniqueness_fields': ['子产品ID', '底层资产序号'],
    })
    dedup = next(r for r in results if r.check_name == '去重键校验')
    assert dedup.passed


def test_run_integrity_checks_without_fields_keeps_default():
    """未提供 uniqueness_fields → 维持默认键行为（回归保护）。"""
    df = _underlying_asset_df()
    results = run_integrity_checks(df=df, context={'dimension': 'sub'})
    dedup = next(r for r in results if r.check_name == '去重键校验')
    assert not dedup.passed
