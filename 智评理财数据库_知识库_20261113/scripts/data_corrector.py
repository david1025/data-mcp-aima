#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
data_corrector - 底层数据修正模块

版本: v1.0
创建日期: 2026-07-19

功能：
  1. 自动修正导出数据中的底层数据矛盾（按规则指定方式填充）
  2. 生成产品级修正清单（产品ID+异常字段+原始值+预期值+异常原因+异常规则+严重等级）
  3. 与 check_rules 联动，识别需要修正的记录

支持的修正规则：
  R025 募集失败与净值数据冲突 → 实际募集情况披露说明 改为 "未找到成立公告"（字典值4）
  R026 登记编码与募集方式冲突 → 募集方式按登记编码是否含A调整（含A→私募；不含A→公募）

依据：用户指定的修正方式 + 第四部分_已有数据验证 v2.0 §6 数据修正流程
"""

import os
from datetime import datetime
from typing import List, Dict, Optional, Tuple

import pandas as pd

__version__ = '1.0.0'


# ============================================================
# 字段名候选（支持多种命名）
# ============================================================

RAISING_STATEMENT_FIELDS = [
    '实际募集情况披露说明', '实际募集情况说明', 'actual_raising_statement',
]
NET_WORTH_FIELDS = [
    '单位净值', '最新单位净值', '最新净值',
    'net_worth', 'latest_net_worth', 'recent_net_worth',
]
REGISTER_CODE_FIELDS = [
    '登记编码', 'register_code', 'registerCode',
]
RAISING_TYPE_FIELDS = [
    '募集方式', 'raising_type', 'raisingType',
]
OPEN_TYPE_FIELDS = [
    '开放类型', 'open_type',
]
MIN_HOLDING_FIELDS = [
    '最短持有期限（天）', '最短持有期限', 'min_holding_period',
]

# 修正清单标准列（v2.2：与检查附表统一为 14 个中文字段）
CORRECTION_COLUMNS = [
    '序号', '产品ID', '子产品ID', '登记编码', '发行机构销售代码', '发行机构',
    '母产品名称', '子产品名称', '异常字段', '原始值', '预期值', '异常原因',
    '异常规则', '严重等级',
]

# 严重等级中文映射
SEVERITY_CN = {'critical': '严重', 'medium': '中等', 'minor': '轻微', 'low': '低'}


# ============================================================
# 辅助函数
# ============================================================

def _find_column(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    """在 DataFrame 列中查找第一个存在的候选列名"""
    for col in candidates:
        if col in df.columns:
            return col
    return None


def _parse_exemptions(exemptions: Optional[Dict], rule_id: str) -> Tuple[set, set]:
    """解析豁免键集合（兼容单规则结构与按规则分组结构）

    Args:
        exemptions: 豁免配置，两种结构均可：
            - {rule_id: {'register_codes': set, 'sub_ids': set}}（检查引擎传入）
            - {'register_codes': set, 'sub_ids': set}（单规则直接传入）
        rule_id: 当前修正规则ID

    Returns:
        (登记编码豁免集合, 子产品ID豁免集合)
    """
    empty: Tuple[set, set] = (set(), set())
    if not exemptions:
        return empty
    if rule_id in exemptions:
        rule_exemptions = exemptions[rule_id]
    else:
        # 兼容单规则结构（不含 rule_id 键）
        rule_exemptions = exemptions
    if not isinstance(rule_exemptions, dict):
        return empty
    codes = rule_exemptions.get('register_codes') or set()
    sub_ids = rule_exemptions.get('sub_ids') or set()
    return (
        {str(c).strip() for c in codes if str(c).strip()},
        {str(s).strip() for s in sub_ids if str(s).strip()},
    )


def _parse_raising_statement_value(val) -> Optional[int]:
    """解析实际募集情况说明的字典值（数字/中文都支持）"""
    if pd.isna(val):
        return None
    val_str = str(val).strip()
    if not val_str:
        return None
    try:
        return int(val_str)
    except (ValueError, TypeError):
        pass
    # 通过中文反向查找
    raising_dict = {1: '未成立', 2: '有公告有数据', 3: '有公告无数据',
                    4: '未找到成立公告', 5: '募集失败'}
    for k, v in raising_dict.items():
        if v == val_str:
            return k
    return None


# ============================================================
# 修正规则定义
# ============================================================

def correct_r025_raising_failed(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[Dict]]:
    """R025 修正：募集失败+净值数据 → 将募集情况说明改为"未找到成立公告"

    Args:
        df: 原始 DataFrame

    Returns:
        (修正后的 DataFrame, 修正清单列表)
    """
    df_corrected = df.copy()
    corrections = []

    raising_field = _find_column(df, RAISING_STATEMENT_FIELDS)
    if not raising_field:
        return df_corrected, corrections

    # 找到任意一个净值字段
    net_worth_field = None
    for nf in NET_WORTH_FIELDS:
        if nf in df.columns:
            net_worth_field = nf
            break
    if not net_worth_field:
        return df_corrected, corrections

    for idx, row in df.iterrows():
        raising_val = row[raising_field]
        # 仅当募集情况说明=募集失败（5）时处理
        if _parse_raising_statement_value(raising_val) != 5:
            continue

        # 检查净值数据
        net_worth = row[net_worth_field]
        if pd.isna(net_worth):
            continue
        try:
            if float(net_worth) <= 0:
                continue
        except (ValueError, TypeError):
            continue

        # 净值数据存在 → 募集失败是矛盾的，改为"未找到成立公告"
        original_val = row[raising_field]
        df_corrected.at[idx, raising_field] = '未找到成立公告'

        corrections.append({
            'rule_id': 'R025',
            'product_id': str(row.get('产品ID', '')),
            'sub_product_id': str(row.get('子产品ID', '')),
            'register_code': str(row.get('登记编码', '')),
            'sales_code': str(row.get('发行机构销售代码', '')),
            'issuer': str(row.get('发行机构', '')),
            'product_name': str(row.get('母产品名称', '')),
            'sub_product_name': str(row.get('子产品名称', '')),
            'field_name': raising_field,
            'original_value': str(original_val),
            'corrected_value': '未找到成立公告',
            'correction_reason': '募集失败但有净值数据，改为"未找到成立公告"',
            'severity': 'critical',
        })

    return df_corrected, corrections


def correct_r026_register_raising(
    df: pd.DataFrame,
    exemptions: Optional[Dict] = None,
) -> Tuple[pd.DataFrame, List[Dict]]:
    """R026 修正：登记编码与募集方式冲突 → 按登记编码是否含A调整募集方式

    规则：
      1. 登记编码为空 → 允许募集方式为空（不修正）
      2. 登记编码含A → 募集方式改为"私募"
      3. 登记编码不含A → 募集方式改为"公募"
      4. （豁免名单联动 v1.0）登记编码/子产品ID 命中豁免名单 → 不修正、不进修正清单

    Args:
        df: 原始 DataFrame
        exemptions: 可选，豁免键集合（check_exemption 联动）
            结构：{'register_codes': set, 'sub_ids': set} 或
                 {rule_id: {'register_codes': set, 'sub_ids': set}}
            命中任一集合的登记编码/子产品ID 将被豁免（不修正）

    Returns:
        (修正后的 DataFrame, 修正清单列表)
    """
    df_corrected = df.copy()
    corrections = []

    # 解析豁免键（兼容单规则结构与按规则分组结构）
    exempt_codes, exempt_sub_ids = _parse_exemptions(exemptions, 'R026')

    register_field = _find_column(df, REGISTER_CODE_FIELDS)
    raising_field = _find_column(df, RAISING_TYPE_FIELDS)
    if not register_field or not raising_field:
        return df_corrected, corrections

    for idx, row in df.iterrows():
        register_val = row[register_field]
        raising_val = row[raising_field]

        register_str = str(register_val).strip() if not pd.isna(register_val) else ''
        # 1. 登记编码为空 → 允许募集方式为空
        if not register_str or register_str.lower() in ('nan', 'none', 'null'):
            continue

        # 4. 豁免名单联动：命中豁免 → 不修正
        sub_id_str = str(row.get('子产品ID', '')).strip() if not pd.isna(row.get('子产品ID')) else ''
        if register_str in exempt_codes or sub_id_str in exempt_sub_ids:
            continue

        # 2/3. 按登记编码是否含A确定期望募集方式
        has_A = 'A' in register_str.upper()
        expected = '私募' if has_A else '公募'

        raising_str = str(raising_val).strip() if not pd.isna(raising_val) else ''
        if not raising_str or raising_str.lower() in ('nan', 'none', 'null'):
            raising_str = ''

        # 募集方式与期望不一致 → 修正
        if raising_str != expected:
            df_corrected.at[idx, raising_field] = expected
            corrections.append({
                'rule_id': 'R026',
                'product_id': str(row.get('产品ID', '')),
                'sub_product_id': str(row.get('子产品ID', '')),
                'register_code': str(register_val),
                'sales_code': str(row.get('发行机构销售代码', '')),
                'issuer': str(row.get('发行机构', '')),
                'product_name': str(row.get('母产品名称', '')),
                'sub_product_name': str(row.get('子产品名称', '')),
                'field_name': raising_field,
                'original_value': f'登记编码={register_str}; 募集方式={raising_str or "空"}',
                'corrected_value': f'募集方式={expected}',
                'correction_reason': (
                    f'登记编码{"含" if has_A else "不含"}字母A，'
                    f'募集方式应为"{expected}"'
                ),
                'severity': 'critical',
            })

    return df_corrected, corrections


def correct_r024_min_holding_backfill(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[Dict]]:
    """R024 修正：活期型产品最短持有期限（天）为空值 → 回填为 1

    业务规则（用户确认，2026-08-27）：
      - 开放类型=活期型（活期类）产品的「最短持有期限（天）」必须为 1；
      - 若为其他数字 → 属于数据库数据问题，仅记入检查清单（R024 检查），本修正不改动；
      - 若为空值 → 属于数据库数据问题，记入检查清单（R024 检查），并支持回填为 1。

    修正策略：仅对"活期型 + 最短持有期限为空值"的记录回填为 1；
    非1且非空的记录不在此修正（留给人工核查底层库）。

    Args:
        df: 原始 DataFrame

    Returns:
        (修正后的 DataFrame, 修正清单列表)
    """
    df_corrected = df.copy()
    corrections = []

    open_field = _find_column(df_corrected, OPEN_TYPE_FIELDS)
    holding_field = _find_column(df_corrected, MIN_HOLDING_FIELDS)
    if not open_field or not holding_field:
        return df_corrected, corrections

    for idx, row in df_corrected.iterrows():
        open_val = row.get(open_field)
        open_str = str(open_val).strip() if not pd.isna(open_val) else ''
        # 仅处理开放类型=活期型（活期类）
        if open_str != '活期型':
            continue

        holding_val = row.get(holding_field)
        # 空值判定（NaN/None/空串）
        if pd.isna(holding_val):
            holding_empty = True
        else:
            holding_str = str(holding_val).strip()
            holding_empty = holding_str in ('', 'nan', 'none', 'null')
        if not holding_empty:
            continue  # 非空不回填（非1属于数据库问题，仅检查清单记录）

        df_corrected.at[idx, holding_field] = 1

        corrections.append({
            'rule_id': 'R024',
            'product_id': str(row.get('产品ID', '')),
            'sub_product_id': str(row.get('子产品ID', '')),
            'register_code': str(row.get('登记编码', '')),
            'sales_code': str(row.get('发行机构销售代码', '')),
            'issuer': str(row.get('发行机构', '')),
            'product_name': str(row.get('母产品名称', '')),
            'sub_product_name': str(row.get('子产品名称', '')),
            'field_name': holding_field,
            'original_value': '空',
            'corrected_value': '1',
            'correction_reason': '活期型（开放类型=活期型）产品的最短持有期限为空值，回填为 1',
            'severity': 'critical',
        })

    return df_corrected, corrections


def correct_r075_fee_date_after_maturity(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[Dict]]:
    """R075 修正：费率调整日期晚于产品实际到期日期

    业务规则：
      - 费率调整日期（费率日期）不应晚于产品实际到期日期（产品实际结束日期）
      - 如果产品实际到期日期为空，不属于异常，不修正
      - 修正方式：标记异常记录，在修正清单中提示"建议核查费率调整日期或产品到期日期"

    注意：本函数不自动修改数据值（因为无法确定是费率日期错误还是到期日期错误），
    仅生成修正清单记录，供人工核查。

    Args:
        df: 原始 DataFrame

    Returns:
        (修正后的 DataFrame, 修正清单列表)
    """
    df_corrected = df.copy()
    corrections = []

    # 查找费率日期列
    fee_date_col = None
    for col in ['费率日期', 'fee_date']:
        if col in df_corrected.columns:
            fee_date_col = col
            break

    # 查找产品实际到期日期列
    end_date_col = None
    for col in ['产品实际结束日期', '产品实际到期日期', 'actual_end_date']:
        if col in df_corrected.columns:
            end_date_col = col
            break

    if not fee_date_col or not end_date_col:
        return df_corrected, corrections

    for idx, row in df_corrected.iterrows():
        fee_date_val = row.get(fee_date_col)
        end_date_val = row.get(end_date_col)

        # 费率日期为空，跳过
        if pd.isna(fee_date_val) or str(fee_date_val).strip() == '':
            continue

        # 产品实际到期日期为空，跳过
        if pd.isna(end_date_val) or str(end_date_val).strip() == '':
            continue

        try:
            fee_date = pd.to_datetime(fee_date_val, errors='coerce')
            end_date = pd.to_datetime(end_date_val, errors='coerce')

            if pd.isna(fee_date) or pd.isna(end_date):
                continue

            # 费率日期 > 到期日期 -> 异常
            if fee_date > end_date:
                product_id = str(row.get('产品ID', idx) or idx)
                sub_product_id = str(row.get('子产品ID', '') or '')
                register_code = str(row.get('登记编码', '') or '')
                sales_code = str(row.get('发行机构销售代码', '') or '')
                issuer = str(row.get('发行机构', '') or '')
                product_name = str(row.get('母产品名称', '') or '')
                sub_product_name = str(row.get('子产品名称', '') or '')

                corrections.append({
                    'product_id': product_id,
                    'sub_product_id': sub_product_id,
                    'register_code': register_code,
                    'sales_code': sales_code,
                    'issuer': issuer,
                    'product_name': product_name,
                    'sub_product_name': sub_product_name,
                    'rule_id': 'R075',
                    'field_name': fee_date_col,
                    'original_value': str(fee_date_val),
                    'corrected_value': f'建议核查（产品到期日：{end_date_val}）',
                    'correction_reason': (
                        f'费率调整日期（{fee_date_val}）晚于产品实际到期日期（{end_date_val}），'
                        f'产品已到期但仍有费率调整记录，需人工核查'
                    ),
                    'severity': 'critical',
                })
        except (ValueError, TypeError):
            continue

    return df_corrected, corrections


# ============================================================
# 主入口
# ============================================================

def correct_underlying_data(
    df: pd.DataFrame,
    rules: Optional[List[str]] = None,
    exemptions: Optional[Dict] = None,
) -> Tuple[pd.DataFrame, List[Dict], Dict]:
    """底层数据自动修正主入口

    按指定规则修正 DataFrame 中的底层数据矛盾，并生成修正清单。

    Args:
        df: 原始 DataFrame
        rules: 启用的修正规则ID列表（None=全部启用）
            - 'R024': 活期型产品最短持有期限（天）空值回填为 1（v1.2 新增）
            - 'R025': 募集失败与净值数据冲突修正
            - 'R026': 登记编码与募集方式冲突修正
            - 'R075': 费率调整日期晚于产品到期日期修正（v2.1.28 新增）
        exemptions: 可选，豁免名单联动（v1.0 新增）
            结构：{rule_id: {'register_codes': set, 'sub_ids': set}}
            命中豁免的登记编码/子产品ID 不修正、不进修正清单

    Returns:
        (修正后的 DataFrame, 修正清单列表, 修正摘要字典)
    """
    enabled = rules or ['R024', 'R025', 'R026', 'R075']

    all_corrections: List[Dict] = []
    summary = {
        'enabled_rules': enabled,
        'correction_count': 0,
        'by_rule': {},
        'corrected_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }

    df_result = df.copy()

    if 'R024' in enabled:
        df_result, c0 = correct_r024_min_holding_backfill(df_result)
        all_corrections.extend(c0)
        summary['by_rule']['R024'] = len(c0)

    if 'R025' in enabled:
        df_result, c1 = correct_r025_raising_failed(df_result)
        all_corrections.extend(c1)
        summary['by_rule']['R025'] = len(c1)

    if 'R026' in enabled:
        df_result, c2 = correct_r026_register_raising(df_result, exemptions=exemptions)
        all_corrections.extend(c2)
        summary['by_rule']['R026'] = len(c2)

    if 'R075' in enabled:
        df_result, c3 = correct_r075_fee_date_after_maturity(df_result)
        all_corrections.extend(c3)
        summary['by_rule']['R075'] = len(c3)

    summary['correction_count'] = len(all_corrections)
    summary['affected_products'] = len(set(
        c['product_id'] + '_' + c['sub_product_id']
        for c in all_corrections
    ))

    return df_result, all_corrections, summary


def save_correction_list(
    corrections: List[Dict],
    output_path: str,
) -> str:
    """保存修正清单到 Excel

    修正清单列结构（v2.2 起与检查附表统一为 14 个中文字段）：
      序号、产品ID、子产品ID、登记编码、发行机构销售代码、发行机构、
      母产品名称、子产品名称、异常字段、原始值、预期值、异常原因、
      异常规则、严重等级

    Args:
        corrections: 修正清单列表
        output_path: 输出 Excel 路径

    Returns:
        保存的文件绝对路径
    """
    if not corrections:
        return ''

    abs_path = os.path.abspath(output_path)
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)

    rows = []
    for i, c in enumerate(corrections, 1):
        severity = c.get('severity', '')
        severity_cn = SEVERITY_CN.get(str(severity).lower(), severity)
        rows.append({
            '序号': i,
            '产品ID': c.get('product_id', ''),
            '子产品ID': c.get('sub_product_id', ''),
            '登记编码': c.get('register_code', ''),
            '发行机构销售代码': c.get('sales_code', ''),
            '发行机构': c.get('issuer', ''),
            '母产品名称': c.get('product_name', ''),
            '子产品名称': c.get('sub_product_name', ''),
            '异常字段': c.get('field_name', c.get('error_field', '')),
            '原始值': c.get('original_value', ''),
            '预期值': c.get('corrected_value', ''),
            '异常原因': c.get('correction_reason', ''),
            '异常规则': c.get('rule_id', ''),
            '严重等级': severity_cn,
        })
    df_corr = pd.DataFrame(rows, columns=CORRECTION_COLUMNS)

    with pd.ExcelWriter(abs_path, engine='openpyxl') as writer:
        df_corr.to_excel(writer, sheet_name='修正清单', index=False)

    return abs_path


def print_correction_summary(corrections: List[Dict], summary: Dict) -> None:
    """打印修正摘要"""
    if not corrections:
        print()
        print('=' * 70)
        print('  ✅ 无需修正：所有底层数据均符合规则')
        print('=' * 70)
        return

    print()
    print('=' * 70)
    print(f'  📝 底层数据自动修正摘要（{summary["correction_count"]} 条）')
    print('=' * 70)
    print(f'  修正时间：{summary["corrected_at"]}')
    print(f'  涉及产品：{summary["affected_products"]} 个')
    print()
    print('  各规则修正数：')
    for rule_id, count in summary.get('by_rule', {}).items():
        print(f'    {rule_id}: {count} 条')
    print()
    print('  修正明细（前10条）：')
    print('  ' + '-' * 66)
    for c in corrections[:10]:
        print(f'  [{c["rule_id"]}] {c["product_name"] or c["product_id"]}')
        print(f'    字段：{c["field_name"]}')
        print(f'    原值：{c["original_value"]}')
        print(f'    改为：{c["corrected_value"]}')
        print(f'    原因：{c["correction_reason"]}')
    if len(corrections) > 10:
        print(f'  ... 及其他 {len(corrections) - 10} 条')
    print('=' * 70)
