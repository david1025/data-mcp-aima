# -*- coding: utf-8 -*-
"""
test_c079_check_report_section_number - 检查报告章节编号契约测试

冻结 v2.6.2 修复："需调整的底层数据"章节的子标题编号必须跟随一级标题
（一级为"六"时子标题为 6.1/6.2），禁止硬编码为 5.x。

背景：_build_underlying_data_correction_section 的一级标题由 next_section
动态编号，但子标题（修正清单总览 / 详细清单 / 修正清单文件）硬编码为
"### 5.x"。当报告含"收益率充足率分析"等前置章节时，该章节排到"六"，
子标题仍显示 5.1/5.2，与父章节号不一致。修复改为 next_subsection 动态编号。
"""
from types import SimpleNamespace

from scripts.check_report_generator import _build_underlying_data_correction_section


def _make_counters(start_section=5):
    """构造与报告主构建函数一致的编号生成器（start_section=当前一级标题序号）。"""
    section = [start_section]
    subsection = [0]
    cn = ['', '一', '二', '三', '四', '五', '六', '七', '八', '九', '十']

    def next_section(title):
        section[0] += 1
        subsection[0] = 0
        num = cn[section[0]] if section[0] < len(cn) else str(section[0])
        return f'## {num}、{title}'

    def next_subsection(title):
        subsection[0] += 1
        return f'### {section[0]}.{subsection[0]} {title}'

    return next_section, next_subsection


def test_no_corrections_subtitles_follow_parent_number():
    """无修正项分支：一级"六"时子标题必须为 6.1/6.2（禁止 5.x）。"""
    next_section, next_subsection = _make_counters(start_section=5)
    report = SimpleNamespace(corrections=[], correction_list_path=None)

    lines = _build_underlying_data_correction_section(report, next_section, next_subsection)
    text = '\n'.join(lines)

    assert '## 六、需调整的底层数据' in text
    assert '### 6.1 修正清单总览' in text
    assert '### 6.2 需调整的产品详细清单（前 10 条）' in text
    assert '### 5.1 ' not in text
    assert '### 5.2 ' not in text


def test_with_corrections_subtitles_follow_parent_number():
    """有修正项分支：一级"六"时子标题为 6.1/6.2，修正清单文件为 6.3。"""
    next_section, next_subsection = _make_counters(start_section=5)
    corrections = [{
        'rule_id': 'R026',
        'sub_product_id': 's1',
        'register_code': 'Z0001',
        'sales_code': 'SC01',
        'field_name': '募集方式',
        'original_value': '公募',
        'corrected_value': '私募',
        'correction_reason': '登记编码含A',
        'severity': 'medium',
    }]
    report = SimpleNamespace(corrections=corrections, correction_list_path='/tmp/fix.xlsx')

    lines = _build_underlying_data_correction_section(report, next_section, next_subsection)
    text = '\n'.join(lines)

    assert '## 六、需调整的底层数据' in text
    assert '### 6.1 修正清单总览' in text
    assert '### 6.2 需调整的产品详细清单（前 10 条）' in text
    assert '### 6.3 修正清单文件' in text
    assert '### 5.1 ' not in text
    assert '### 5.2 ' not in text


def test_fallback_without_counter_keeps_default_5x():
    """next_subsection 为空（直接调用）时保持原默认编号（向后兼容）。"""
    report = SimpleNamespace(corrections=[], correction_list_path=None)
    lines = _build_underlying_data_correction_section(report, None, None)
    text = '\n'.join(lines)

    assert '## 五、需调整的底层数据' in text
    assert '### 5.1 修正清单总览' in text
    assert '### 5.2 需调整的产品详细清单（前 10 条）' in text
