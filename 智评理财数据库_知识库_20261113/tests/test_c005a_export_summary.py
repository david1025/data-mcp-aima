from openpyxl import Workbook

from scripts.export_summary import (
    generate_shelf_summary_sheet,
    select_delivery_sheet_names,
)


def test_select_delivery_sheet_names_excludes_non_delivery_and_keeps_order():
    names = select_delivery_sheet_names(
        {
            '导出概览': object(),
            '上海银行': object(),
            '检查报告': object(),
            '浦发银行': object(),
            '汇总': object(),
        },
        excluded_sheet_names={'汇总'},
    )

    assert names == ['上海银行', '浦发银行']


def test_generate_shelf_summary_sheet_writes_title_sections_and_base_summary():
    wb = Workbook()
    ws = wb.active
    ws.title = '汇总'

    generate_shelf_summary_sheet(
        ws=ws,
        title_rows=[
            '7 家银行 APP 每日货架全量导出汇总（2026-07-13 ~ 2026-07-17）',
            '生成时间: 2026-08-01 09:00:00',
            '目标银行: 上海银行, 浦发银行',
            '日期范围: 2026-07-13 ~ 2026-07-17',
            '筛选规则: 按银行范围与日期范围全量导出，不限制收益率类型，不限制排名',
            '收益率排序策略: lower（代表值取值方式）',
        ],
        section_blocks=[
            {
                'title': '【6a】关键统计指标：各银行全量收益率统计',
                'headers': ['银行', '记录数', '最高(%)', '最低(%)', '平均(%)', '中位数(%)'],
                'rows': [['上海银行', 2, 3.80, 3.20, 3.50, 3.50]],
            },
            {
                'title': '【6d】趋势变化说明：各银行每日导出记录数与收益率均值变化',
                'headers': ['银行', '货架统计日期', '导出记录数', '平均展示收益率下限(%)'],
                'rows': [['上海银行', '2026-07-13', 2, 3.50]],
            },
        ],
        base_summary_block={
            'title': '【基础汇总】各银行全量导出数量统计',
            'headers': ['银行', '导出记录数', '原始记录数'],
            'rows': [['上海银行', 2, 2]],
        },
    )

    values = [
        str(value)
        for row in ws.iter_rows(values_only=True)
        for value in row
        if value is not None
    ]
    assert ws['A1'].value == '7 家银行 APP 每日货架全量导出汇总（2026-07-13 ~ 2026-07-17）'
    assert '【6a】关键统计指标：各银行全量收益率统计' in values
    assert '【基础汇总】各银行全量导出数量统计' in values
    assert 'Top10' not in ''.join(values)
