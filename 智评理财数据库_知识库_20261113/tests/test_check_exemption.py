# -*- coding: utf-8 -*-
"""
test_check_exemption - 豁免名单管理机制测试

覆盖（依据：检查报告环节功能实现方案）：
  1. 有效性验证（字段完整/记录有效/格式正确）
  2. 与导出数据比对（仅统计当前导出数据中实际存在的豁免产品）
  3. 异常记录匹配（子产品ID/登记编码+销售代码组合/登记编码/产品ID）
  4. 判定逻辑（豁免后剩余为 0 → 通过；仍有异常 → 未通过）
  5. 动态维护（新增/删除/修改）+ 版本控制
  6. 报告提示语（排除了X个豁免名单中的产品后得到此结果）
  7. R026 规则 + 豁免集成端到端
"""
import os

import pandas as pd
import pytest

import scripts.check_exemption as ce
from scripts.check_rules.base_rule import AnomalyRecord, CheckResult
from scripts.check_rules.data_conflict_rules import check_register_code_with_raising_type
from scripts.check_rules.base_rule import CheckContext
from scripts.check_rules.shelf_and_distributor_rules import (
    check_asset_amount_validity,
    check_asset_proportion_validity,
)


# ============================================================
# Fixtures
# ============================================================

@pytest.fixture
def exemption_dir(tmp_path, monkeypatch):
    """将豁免名单数据目录重定向到临时目录，避免污染正式数据"""
    monkeypatch.setattr(ce, 'DEFAULT_EXEMPTION_DIR', str(tmp_path))
    return str(tmp_path)


def _exemption_df(rows):
    return pd.DataFrame(rows, columns=ce.EXEMPTION_COLUMNS)


def _anomaly(sub_id='', register_code='', sales_code='', product_id=''):
    return AnomalyRecord(
        product_id=product_id,
        sub_product_id=sub_id,
        register_code=register_code,
        sales_code=sales_code,
        anomaly_field='登记编码 + 募集方式',
        original_value='登记编码=xxx; 募集方式=xxx',
        expected_value='募集方式=公募',
        anomaly_reason='登记编码与募集方式冲突',
        rule_id='R026',
        severity='critical',
    )


# ============================================================
# 1. 有效性验证
# ============================================================

def test_validate_exemption_valid():
    df = _exemption_df([{'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1083225000255', '发行机构销售代码': 'SC01'}])
    ok, errors = ce.validate_exemption(df)
    assert ok is True
    assert errors == []


def test_validate_exemption_missing_field():
    df = pd.DataFrame([{'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1083225000255'}])
    ok, errors = ce.validate_exemption(df)
    assert ok is False
    assert any('缺少必需字段' in e for e in errors)


def test_validate_exemption_empty_identity():
    df = _exemption_df([{'产品ID': '', '子产品ID': '', '登记编码': '', '发行机构销售代码': 'SC01'}])
    ok, errors = ce.validate_exemption(df)
    assert ok is False
    assert any('均为空' in e for e in errors)


def test_validate_exemption_illegal_register_code():
    df = _exemption_df([{'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C108 2500255#', '发行机构销售代码': 'SC01'}])
    ok, errors = ce.validate_exemption(df)
    assert ok is False
    assert any('非法字符' in e for e in errors)


# ============================================================
# 2. 与导出数据比对（仅统计实际存在的豁免产品）
# ============================================================

def test_filter_existing_only_keeps_present_products():
    """需求 2：豁免名单 100 个产品中，当前导出实际存在 20 个 → 仅按 20 个计算"""
    exemption_df = _exemption_df([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C0001', '发行机构销售代码': 'SC01'},
        {'产品ID': 'P2', '子产品ID': 'S2', '登记编码': 'C0002', '发行机构销售代码': 'SC02'},
        {'产品ID': 'P3', '子产品ID': 'S3', '登记编码': 'C0003', '发行机构销售代码': 'SC03'},
    ])
    export_df = pd.DataFrame([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C0001', '发行机构销售代码': 'SC01'},
        {'产品ID': 'P9', '子产品ID': 'S9', '登记编码': 'C0099', '发行机构销售代码': 'SC99'},
    ])
    filtered = ce.filter_existing(exemption_df, export_df)
    assert len(filtered) == 1
    assert filtered.iloc[0]['登记编码'] == 'C0001'


def test_filter_existing_by_register_code():
    """豁免名单按登记编码命中（一个登记编码豁免多个销售代码）"""
    exemption_df = _exemption_df([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C0001', '发行机构销售代码': 'SC01'},
    ])
    # 导出数据中存在该登记编码但销售代码不同（多份额场景）
    export_df = pd.DataFrame([
        {'产品ID': 'P1', '子产品ID': 'S9', '登记编码': 'C0001', '发行机构销售代码': 'SC99'},
    ])
    filtered = ce.filter_existing(exemption_df, export_df)
    assert len(filtered) == 1


def test_count_products_dedup_by_sub_id():
    df = _exemption_df([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C0001', '发行机构销售代码': 'SC01'},
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C0001', '发行机构销售代码': 'SC02'},
        {'产品ID': 'P2', '子产品ID': 'S2', '登记编码': 'C0002', '发行机构销售代码': 'SC03'},
    ])
    assert ce.count_products(df) == 2


# ============================================================
# 3. 异常记录匹配
# ============================================================

def test_match_anomalies_by_register_code():
    """登记编码命中 → 豁免（需求 6：一个登记编码对应多个销售代码全部豁免）"""
    exemption_df = _exemption_df([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1083225000255', '发行机构销售代码': 'GTYG26025'},
        {'产品ID': 'P1', '子产品ID': 'S2', '登记编码': 'C1083225000255', '发行机构销售代码': 'GTYG26025'},
    ])
    anomalies = [
        _anomaly(sub_id='S1', register_code='C1083225000255', sales_code='GTYG26025'),
        _anomaly(sub_id='S2', register_code='C1083225000255', sales_code='GTYG26025'),
        _anomaly(sub_id='S9', register_code='C9999', sales_code='SC99'),
    ]
    exempted, remaining = ce.match_anomalies_to_exemption(anomalies, exemption_df)
    assert len(exempted) == 2
    assert len(remaining) == 1
    assert remaining[0].register_code == 'C9999'


def test_match_anomalies_by_sub_product_id():
    """子产品ID精确命中（登记编码不同也豁免）"""
    exemption_df = _exemption_df([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C0001', '发行机构销售代码': 'SC01'},
    ])
    anomalies = [
        _anomaly(sub_id='S1', register_code='C9999', sales_code='SC99'),
        _anomaly(sub_id='S2', register_code='C9999', sales_code='SC99'),
    ]
    exempted, remaining = ce.match_anomalies_to_exemption(anomalies, exemption_df)
    assert len(exempted) == 1
    assert exempted[0].sub_product_id == 'S1'
    assert remaining[0].sub_product_id == 'S2'


def test_match_anomalies_by_register_sales_combo():
    exemption_df = _exemption_df([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C0001', '发行机构销售代码': 'SC01'},
    ])
    anomalies = [
        _anomaly(sub_id='S9', register_code='C0001', sales_code='SC01'),
    ]
    exempted, remaining = ce.match_anomalies_to_exemption(anomalies, exemption_df)
    assert len(exempted) == 1
    assert len(remaining) == 0


# ============================================================
# 4. 判定逻辑
# ============================================================

def test_apply_exemption_passes_when_no_remaining():
    """需求 3：排除豁免产品后剩余异常为 0 → 判定通过"""
    result = CheckResult(
        rule_id='R026', rule_name='登记编码与募集方式冲突检查',
        severity='critical', category='data_conflict', passed=False,
        anomalies=[
            _anomaly(sub_id='S1', register_code='C1083225000255', sales_code='GTYG26025'),
        ],
    )
    exemption_df = _exemption_df([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1083225000255', '发行机构销售代码': 'GTYG26025'},
    ])
    export_df = pd.DataFrame([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1083225000255', '发行机构销售代码': 'GTYG26025'},
    ])

    x, remaining = ce.apply_exemption_to_result(result, exemption_df, export_df)

    assert result.passed is True
    assert result.anomaly_count == 0
    assert x == 1
    assert remaining == 0
    assert result.summary['exempted_applied'] is True
    assert result.summary['exempted_count'] == 1


def test_apply_exemption_keeps_non_exempted():
    """需求 3：排除豁免产品后仍存在异常 → 未通过，仅保留非豁免异常"""
    result = CheckResult(
        rule_id='R026', rule_name='登记编码与募集方式冲突检查',
        severity='critical', category='data_conflict', passed=False,
        anomalies=[
            _anomaly(sub_id='S1', register_code='C1083225000255', sales_code='GTYG26025'),
            _anomaly(sub_id='S9', register_code='C9999', sales_code='SC99'),
        ],
    )
    exemption_df = _exemption_df([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1083225000255', '发行机构销售代码': 'GTYG26025'},
    ])
    export_df = pd.DataFrame([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1083225000255', '发行机构销售代码': 'GTYG26025'},
        {'产品ID': 'P9', '子产品ID': 'S9', '登记编码': 'C9999', '发行机构销售代码': 'SC99'},
    ])

    x, remaining = ce.apply_exemption_to_result(result, exemption_df, export_df)

    assert result.passed is False
    assert result.anomaly_count == 1
    assert result.anomalies[0].sub_product_id == 'S9'
    assert x == 1  # 当前导出中实际存在的豁免产品数（仅 S1 命中豁免名单）
    assert remaining == 1


# ============================================================
# 5. 动态维护 + 版本控制
# ============================================================

def test_add_and_version_control(exemption_dir):
    records = [
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C0001', '发行机构销售代码': 'SC01'},
    ]
    path = ce.add_exemption('R026', records, operator='测试用户', note='首次添加')
    assert os.path.exists(path)

    # 版本 1
    _, history = ce._load_maintenance_history('R026')
    assert len(history) == 1
    assert history[0]['版本号'] == '1'
    assert history[0]['操作类型'] == '新增'
    assert history[0]['操作人员'] == '测试用户'

    # 再次添加 → 版本 2，记录合并去重
    ce.add_exemption('R026', [{'产品ID': 'P2', '子产品ID': 'S2', '登记编码': 'C0002', '发行机构销售代码': 'SC02'}], operator='测试用户')
    _, history = ce._load_maintenance_history('R026')
    assert len(history) == 2
    assert history[1]['版本号'] == '2'
    loaded = ce.load_exemption('R026')
    assert len(loaded) == 2


def test_delete_exemption(exemption_dir):
    ce.add_exemption('R026', [
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C0001', '发行机构销售代码': 'SC01'},
        {'产品ID': 'P2', '子产品ID': 'S2', '登记编码': 'C0002', '发行机构销售代码': 'SC02'},
    ], operator='测试用户')

    deleted, path = ce.delete_exemption('R026', register_codes=['C0001'], operator='测试用户')
    assert deleted == 1
    loaded = ce.load_exemption('R026')
    assert len(loaded) == 1
    assert loaded.iloc[0]['登记编码'] == 'C0002'

    _, history = ce._load_maintenance_history('R026')
    assert history[-1]['操作类型'] == '删除'


def test_update_exemption(exemption_dir):
    ce.add_exemption('R026', [
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C0001', '发行机构销售代码': 'SC01'},
    ], operator='测试用户')

    affected, path = ce.update_exemption(
        'R026', 'C0001',
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C0001', '发行机构销售代码': 'SC02'},
        operator='测试用户',
    )
    assert affected == 1
    loaded = ce.load_exemption('R026')
    assert len(loaded) == 1
    assert loaded.iloc[0]['发行机构销售代码'] == 'SC02'

    _, history = ce._load_maintenance_history('R026')
    assert history[-1]['操作类型'] == '修改'


def test_has_exemption_and_on_demand(exemption_dir):
    assert ce.has_exemption('R999') is False
    ce.add_exemption('R026', [
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C0001', '发行机构销售代码': 'SC01'},
    ])
    assert ce.has_exemption('R026') is True


# ============================================================
# 6. 报告提示语
# ============================================================

def test_build_exemption_note():
    result = CheckResult(rule_id='R026', rule_name='登记编码与募集方式冲突检查')
    result.summary = {
        'exempted_applied': True,
        'exempted_count': 20,
        'remaining_count': 3,
    }
    note = ce.build_exemption_note(result)
    assert '排除了 20 个豁免名单中的产品' in note
    assert '剩余异常 3 条' in note


def test_build_exemption_note_not_applied():
    result = CheckResult(rule_id='R026', rule_name='登记编码与募集方式冲突检查')
    assert ce.build_exemption_note(result) == ''


# ============================================================
# 7. R026 规则 + 豁免集成端到端
# ============================================================

def _r026_df():
    """构造含豁免产品（募集方式错误）与非豁免产品的导出数据"""
    return pd.DataFrame([
        # 豁免产品：登记编码含A 但募集方式错误（应为私募）
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1155826A000001',
         '发行机构销售代码': 'HBXY310102', '发行机构': '测试机构',
         '母产品名称': '产品1', '子产品名称': '子产品1', '募集方式': '公募'},
        # 非豁免异常产品：登记编码不含A 但募集方式错误（应为公募）
        {'产品ID': 'P9', '子产品ID': 'S9', '登记编码': 'C9999',
         '发行机构销售代码': 'SC99', '发行机构': '测试机构',
         '母产品名称': '产品9', '子产品名称': '子产品9', '募集方式': '私募'},
        # 合规产品
        {'产品ID': 'P8', '子产品ID': 'S8', '登记编码': 'C8888',
         '发行机构销售代码': 'SC88', '发行机构': '测试机构',
         '母产品名称': '产品8', '子产品名称': '子产品8', '募集方式': '公募'},
    ])


def test_r026_integration_with_exemption(exemption_dir):
    """R026 规则发现异常 → 豁免名单应用 → 豁免产品剔除，剩余异常判定"""
    # 初始化 R026 豁免名单（含 登记编码 C1155826A000001）
    ce.add_exemption('R026', [
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1155826A000001', '发行机构销售代码': 'HBXY310102'},
    ], operator='测试用户')

    df = _r026_df()
    context = CheckContext(df=df)

    # Step 1: 执行 R026 规则
    result = check_register_code_with_raising_type(df, context)
    assert result.passed is False
    assert result.anomaly_count == 2  # 豁免产品 + 非豁免异常产品

    # Step 2: 按需加载豁免名单并应用
    assert ce.has_exemption('R026') is True
    exemption_df = ce.load_exemption('R026')
    assert exemption_df is not None
    ce.apply_exemption_to_result(result, exemption_df, df)

    # Step 3: 判定——豁免产品被剔除，剩余 1 条异常（非豁免产品）
    assert result.passed is False
    assert result.anomaly_count == 1
    assert result.anomalies[0].register_code == 'C9999'
    assert result.summary['exempted_applied'] is True
    assert result.summary['exempted_count'] == 1
    assert result.summary['remaining_count'] == 1
    # 附表用：当前导出中实际存在的豁免产品名单
    assert len(result.summary['exempted_export_products']) == 1


def test_r026_all_exempted_passes(exemption_dir):
    """豁免名单覆盖全部异常产品 → 排除后剩余为 0 → 判定通过"""
    ce.add_exemption('R026', [
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1155826A000001', '发行机构销售代码': 'HBXY310102'},
    ], operator='测试用户')

    df = pd.DataFrame([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1155826A000001',
         '发行机构销售代码': 'HBXY310102', '发行机构': '测试机构',
         '母产品名称': '产品1', '子产品名称': '子产品1', '募集方式': '公募'},
    ])
    context = CheckContext(df=df)

    result = check_register_code_with_raising_type(df, context)
    assert result.passed is False

    exemption_df = ce.load_exemption('R026')
    ce.apply_exemption_to_result(result, exemption_df, df)

    assert result.passed is True
    assert result.anomaly_count == 0
    assert result.summary['exempted_count'] == 1


# ============================================================
# 3.x 记录级复合豁免键 —— 底层资产（v1.3，2026-09-14 新增）
#   键 = 登记编码 + 发行机构销售代码 + 投资方式 + 底层资产序号（底层资产行主键）
#   目的：仅豁免该条资产记录，不做产品级宽匹配，避免掩盖其它资产行的异常
# ============================================================

def _asset_exemption_df(rows):
    return pd.DataFrame(rows, columns=ce.EXEMPTION_COLUMNS + ce.EXEMPTION_ASSET_COLS)


def _asset_anomaly(register_code, sales_code, invest_type, serial, sub_id='S1'):
    return AnomalyRecord(
        product_id='P1',
        sub_product_id=sub_id,
        register_code=register_code,
        sales_code=sales_code,
        anomaly_field='底层资产分类金额（万元）',
        original_value=-1.5,
        rule_id='R042',
        severity='medium',
        extra={'投资方式': invest_type, '底层资产序号': serial},
    )


def test_asset_record_key_exempts_exact_row_only():
    """仅底层资产主键完全一致的记录被豁免，同产品其它资产行不受影响。"""
    ex_df = _asset_exemption_df([{
        '产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1083225000255', '发行机构销售代码': 'SC01',
        '投资方式': '间接投资', '底层资产序号': '3',
    }])
    anomalies = [
        _asset_anomaly('C1083225000255', 'SC01', '间接投资', '3'),   # 主键命中 → 豁免
        _asset_anomaly('C1083225000255', 'SC01', '间接投资', '4'),   # 序号不同 → 不豁免
        _asset_anomaly('C1083225000255', 'SC01', '直接投资', '3'),   # 投资方式不同 → 不豁免
        _asset_anomaly('C1083225000255', 'SC99', '间接投资', '3'),   # 销售代码不同 → 不豁免
    ]
    exempted, remaining = ce.match_anomalies_to_exemption(anomalies, ex_df)
    assert len(exempted) == 1
    assert len(remaining) == 3


def test_asset_record_key_does_not_broad_match_product():
    """携带底层资产主键时不做产品级宽匹配：登记编码/子产品ID 不进入豁免键集合。"""
    ex_df = _asset_exemption_df([{
        '产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1083225000255', '发行机构销售代码': 'SC01',
        '投资方式': '间接投资', '底层资产序号': '3',
    }])
    keys = ce._build_exemption_keys(ex_df)
    assert keys[ce._KEY_REGISTER_CODES] == set()
    assert keys[ce._KEY_SUB_IDS] == set()
    assert keys[ce._KEY_PRODUCT_IDS] == set()
    assert keys[ce._KEY_ASSET_RECORDS] == {('C1083225000255', 'SC01', '间接投资', '3')}


def test_asset_record_key_serial_normalized():
    """底层资产序号 3 / '3.0' / '3.00' 归一化为同一记录键。"""
    ex_df = _asset_exemption_df([{
        '产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1', '发行机构销售代码': 'SC01',
        '投资方式': '间接投资', '底层资产序号': '3.00',
    }])
    exempted, remaining = ce.match_anomalies_to_exemption(
        [_asset_anomaly('C1', 'SC01', '间接投资', 3)], ex_df
    )
    assert len(exempted) == 1
    assert not remaining


def test_filter_existing_asset_record_key():
    """filter_existing：按底层资产主键判断豁免记录是否存在于当前导出数据。"""
    ex_df = _asset_exemption_df([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1', '发行机构销售代码': 'SC01',
         '投资方式': '间接投资', '底层资产序号': '3'},
        {'产品ID': 'P1', '子产品ID': 'S2', '登记编码': 'C1', '发行机构销售代码': 'SC02',
         '投资方式': '间接投资', '底层资产序号': '9'},
    ])
    data_df = pd.DataFrame([{
        '产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1', '发行机构销售代码': 'SC01',
        '投资方式': '间接投资', '底层资产序号': 3,
    }])
    kept = ce.filter_existing(ex_df, data_df)
    assert len(kept) == 1
    assert kept.iloc[0]['发行机构销售代码'] == 'SC01'


def test_add_exemption_writes_asset_record_cols(exemption_dir):
    """add_exemption：携带底层资产主键时写出 投资方式/底层资产序号 两列。"""
    ce.add_exemption('R042', [
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1', '发行机构销售代码': 'SC01',
         '投资方式': '间接投资', '底层资产序号': '3'},
    ], note='记录级豁免测试')
    saved = pd.read_excel(ce.exemption_file_path('R042'), sheet_name='豁免名单', dtype=str)
    assert list(saved.columns)[:6] == ce.EXEMPTION_COLUMNS + ce.EXEMPTION_ASSET_COLS
    assert saved.iloc[0]['底层资产序号'] == '3'
    assert saved.iloc[0]['投资方式'] == '间接投资'


def test_r042_r043_anomalies_carry_asset_record_keys():
    """规则侧契约：R042 / R043 的异常记录必须携带记录级豁免键（投资方式 + 底层资产序号）。

    否则豁免名单中的记录级行无法与之匹配（`_anomaly_in_keys` 依赖 extra 中的键字段）。
    """
    df = pd.DataFrame([{
        '产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1', '发行机构销售代码': 'SC01',
        '发行机构': '测试机构', '投资方式': '间接投资', '底层资产序号': 3,
        '底层资产分类金额（万元）': -1.5,
        '底层资产分类的资产总值占比（%）': -0.5,
    }])
    for result in (check_asset_amount_validity(df, None), check_asset_proportion_validity(df, None)):
        assert result.anomalies, f'{result.rule_id} 应命中异常'
        for a in result.anomalies:
            assert a.extra.get('投资方式') == '间接投资', a.extra
            assert str(a.extra.get('底层资产序号')) in ('3', '3.0'), a.extra


def test_r043_record_level_exemption_end_to_end(exemption_dir):
    """R043 端到端：记录级豁免仅豁免该条资产行，同份额其它资产行仍报异常。"""
    df = pd.DataFrame([
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1', '发行机构销售代码': 'SC01',
         '发行机构': '测试机构', '投资方式': '间接投资', '底层资产序号': 3,
         '底层资产分类的资产总值占比（%）': -0.5},
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1', '发行机构销售代码': 'SC01',
         '发行机构': '测试机构', '投资方式': '间接投资', '底层资产序号': 4,
         '底层资产分类的资产总值占比（%）': -0.7},
    ])
    ce.add_exemption('R043', [
        {'产品ID': 'P1', '子产品ID': 'S1', '登记编码': 'C1', '发行机构销售代码': 'SC01',
         '投资方式': '间接投资', '底层资产序号': '3'},
    ], note='记录级豁免端到端测试')

    result = check_asset_proportion_validity(df, None)
    assert len(result.anomalies) == 2

    exemption_df = ce.load_exemption('R043', df=df)
    ce.apply_exemption_to_result(result, exemption_df, df)
    assert len(result.anomalies) == 1, '仅序号 3 被豁免，序号 4 应仍报异常'
    assert result.anomalies[0].extra['底层资产序号'] == 4
    assert result.passed is False
