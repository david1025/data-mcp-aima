# -*- coding: utf-8 -*-
"""
test_c081_integrity_reminder_fixes - 数据完整性提醒误报修复契约测试

冻结 2026-08-08（任务48 复盘）两处共享代码修复：

1. DI-DEDUP-002 假设性告警移除（data_integrity_checker.py::verify_dedup_keys）：
   多份额产品在子产品维度下"同登记编码含多个销售代码"为正常形态，原告警对正确
   导出的数据恒误报（任务48 被提示 54935 条"额外子产品"）；而真正误用单字段去重时
   每个登记编码仅剩 1 行，触发条件反而为 0（逻辑反置）。修复后：
   - 健康子产品导出（同登记编码多销售代码、无真实重复）→ 去重键校验通过，无告警
   - 真实 (登记编码, 销售代码) 重复 → DI-DEDUP-001 仍正常拦截

2. "数据缺失风险提示（通用提醒）"子章节移除（check_report_generator.py::
   _build_integrity_reminder_section）：
   原 _build_integrity_generic_reminders() 无条件展示其他历史任务（GLM 任务38 /
   Minimax 任务39）的排查内容表，与当前任务无关且易误导；数据提取规范 §F.2 仅要求
   校验通过提示"全部通过"、校验失败列出具体失败项。修复后检查报告中不再出现
   "数据缺失风险提示"章节及历史案例内容。
"""
import pandas as pd

from scripts.check_rules.base_rule import CheckReport
from scripts.check_report_generator import _build_integrity_reminder_section
from scripts.data_integrity_checker import verify_dedup_keys


# ============================================================
# 1. DI-DEDUP-002 移除
# ============================================================

def test_sub_dimension_multi_sale_codes_no_false_alarm():
    """健康子产品导出：同登记编码下多个销售代码（多份额产品）不应触发任何告警。"""
    df = pd.DataFrame({
        '登记编码': ['Z001', 'Z001', 'Z001', 'Z002'],
        '发行机构销售代码': ['A', 'B', 'C', 'A'],
    })
    result = verify_dedup_keys(df, dimension='sub')

    assert result.passed, f'健康数据不应告警: {[i.message for i in result.issues]}'
    assert result.issues == []


def test_real_duplicate_codes_still_detected():
    """真实 (登记编码, 销售代码) 重复仍由 DI-DEDUP-001 拦截。"""
    df = pd.DataFrame({
        '登记编码': ['Z001', 'Z001'],
        '发行机构销售代码': ['A', 'A'],
    })
    result = verify_dedup_keys(df, dimension='sub')

    assert not result.passed
    codes = [i.code for i in result.issues]
    assert 'DI-DEDUP-001' in codes
    assert 'DI-DEDUP-002' not in codes  # 假设性告警已移除


# ============================================================
# 2. "数据缺失风险提示"子章节移除
# ============================================================

def _integrity_summary(total_issues=1):
    """构造与 summarize_integrity_results 结构一致的 integrity_check 数据。"""
    return {
        'total_checks': 6,
        'passed_checks': 6 - total_issues,
        'total_issues': total_issues,
        'critical_issues': 0,
        'passed': total_issues == 0,
        'issues': [{
            '问题代码': 'DI-TEST-001',
            '严重等级': 'medium',
            '类别': 'test',
            '涉及字段': '测试字段',
            '问题描述': '测试完整性问题',
            '受影响记录数': 1,
            '明细': '',
        }] if total_issues else [],
        'check_details': [],
    }


def test_integrity_section_omits_historical_reminders_with_issues():
    """校验失败时：仍展示完整性问题清单，但不展示历史任务排查内容。"""
    report = CheckReport(summary={'integrity_check': _integrity_summary(total_issues=1)})
    text = '\n'.join(_build_integrity_reminder_section(report))

    # 完整性问题清单（7.3）仍展示
    assert '完整性问题清单' in text
    assert 'DI-TEST-001' in text
    # 历史任务排查内容（7.4）不再展示
    assert '数据缺失风险提示' not in text
    assert '历史案例' not in text
    assert 'GLM 任务38' not in text
    assert 'Minimax 任务39' not in text
    assert '存续过滤未应用' not in text


def test_integrity_section_omits_historical_reminders_all_passed():
    """校验全部通过时：提示全部通过，同样不展示历史任务排查内容。"""
    report = CheckReport(summary={'integrity_check': _integrity_summary(total_issues=0)})
    text = '\n'.join(_build_integrity_reminder_section(report))

    assert '所有完整性校验项均通过' in text
    assert '数据缺失风险提示' not in text
    assert 'GLM 任务38' not in text


def test_integrity_section_without_data_shows_notice():
    """未注入完整性校验结果：仅提示未执行，不展示历史任务排查内容。"""
    report = CheckReport(summary={})
    text = '\n'.join(_build_integrity_reminder_section(report))

    assert '未注入完整性校验结果' in text
    assert '数据缺失风险提示' not in text
    assert 'GLM 任务38' not in text
    assert '历史案例' not in text
