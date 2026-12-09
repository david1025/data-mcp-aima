import os
import tempfile

import openpyxl
import pandas as pd

from scripts.export_overview import generate_shelf_export_overview


def _sample_summary():
    return pd.DataFrame([
        {"银行": "上海银行", "记录数": 2, "字段数": 33},
    ])


def test_generate_shelf_export_overview_writes_required_shared_fields():
    with tempfile.TemporaryDirectory() as temp_dir:
        xlsx_path = os.path.join(temp_dir, "app_daily.xlsx")
        wb = openpyxl.Workbook()
        wb.remove(wb.active)

        overview, md_path = generate_shelf_export_overview(
            wb=wb,
            output_path=xlsx_path,
            export_name="7家银行APP每日货架全量导出",
            df_summary=_sample_summary(),
            org_scope="7家银行",
            stats_date="2026-07-13 ~ 2026-07-17",
            data_source="每日货架表 + 产品汇总表",
            base_join_desc="子产品表+母产品表+机构表",
            sheet_count=8,
            total_records=2,
            date_range="2026-07-13 ~ 2026-07-17",
            filter_rule="按银行范围与日期范围全量导出",
            export_scope="指定日期范围内的每日货架全量产品",
            extra_info={"专题备注": "测试"},
        )

        ws = wb["导出概览"]
        values = [
            str(value)
            for row in ws.iter_rows(values_only=True)
            for value in row
            if value is not None
        ]

        assert overview["机构范围"] == "7家银行"
        assert overview["统计日期"] == "2026-07-13 ~ 2026-07-17"
        assert overview["输出结果路径"] == os.path.abspath(xlsx_path)
        assert overview["概览结果路径"].endswith("_概览.md")
        assert "机构范围" in values
        assert "统计日期" in values
        assert "输出结果路径" in values
        assert "概览结果路径" in values
        assert os.path.exists(md_path)


def test_generate_shelf_export_overview_keeps_business_specific_items_in_extra_info():
    with tempfile.TemporaryDirectory() as temp_dir:
        xlsx_path = os.path.join(temp_dir, "shelf.xlsx")

        overview, _ = generate_shelf_export_overview(
            wb=None,
            output_path=xlsx_path,
            export_name="招商银行货架顺序",
            df_summary=_sample_summary(),
            org_scope="招商银行（org_id=1001）",
            stats_date="2026-07-20",
            data_source="每日货架详情表",
            base_join_desc="子产品表+母产品表+机构表+分类表+货架体系表",
            sheet_count=1,
            extra_info={"采集频次": "第2次", "货架标签": "理财精选"},
        )

        assert overview["采集频次"] == "第2次"
        assert overview["货架标签"] == "理财精选"


# ============================================================
# v2.5 契约：所有业务主题概览必须记录"用户原始需求"（root-cause 修复）
# ============================================================

def test_task_requirement_registry_register_get_clear():
    """v2.5 契约：进程级任务需求描述注册表（register/get/clear）"""
    from scripts.confirmation_status import (
        register_task_requirement,
        get_task_requirement,
        clear_all,
    )
    try:
        register_task_requirement('查一下今天上海银行货架前五产品')
        assert get_task_requirement() == '查一下今天上海银行货架前五产品'
        register_task_requirement('   ')  # 空白视为清空
        assert get_task_requirement() == ''
    finally:
        clear_all()


def test_shelf_overview_records_user_requirement_via_registry():
    """v2.5 契约：未透传 task/user_requirement 时，概览从进程级注册表兜底记录用户原始需求，且不触发缺失告警"""
    from scripts.confirmation_status import register_task_requirement, clear_all
    try:
        register_task_requirement('查一下今天上海银行在货架位置下，展示位置排名前五的产品')
        with tempfile.TemporaryDirectory() as temp_dir:
            xlsx_path = os.path.join(temp_dir, "shelf.xlsx")
            overview, _ = generate_shelf_export_overview(
                wb=None,
                output_path=xlsx_path,
                export_name="货架TOP5",
                df_summary=_sample_summary(),
                org_scope="上海银行",
                stats_date="2026-08-13",
                data_source="货架详情表",
                base_join_desc="基础库",
                sheet_count=1,
            )
            assert '展示位置排名前五' in overview['_user_requirement']['需求描述']
            assert '提示词缺失告警' not in overview['_user_requirement'].get('背景信息', '')
    finally:
        clear_all()


def test_shelf_overview_explicit_user_requirement_priority():
    """v2.5 契约：显式 user_requirement 优先于注册表兜底"""
    from scripts.confirmation_status import register_task_requirement, clear_all
    try:
        register_task_requirement('注册表需求文字')
        with tempfile.TemporaryDirectory() as temp_dir:
            xlsx_path = os.path.join(temp_dir, "shelf.xlsx")
            overview, _ = generate_shelf_export_overview(
                wb=None,
                output_path=xlsx_path,
                export_name="货架TOP5",
                df_summary=_sample_summary(),
                org_scope="上海银行",
                stats_date="2026-08-13",
                data_source="货架详情表",
                base_join_desc="基础库",
                sheet_count=1,
                user_requirement={'需求描述': '显式需求文字'},
            )
            assert overview['_user_requirement']['需求描述'] == '显式需求文字'
    finally:
        clear_all()


def test_shelf_overview_missing_requirement_falls_back_to_warning():
    """v2.4/v2.5 契约：注册表为空且未显式传参时，概览必须给出提示词缺失告警（不得静默缺失）"""
    from scripts.confirmation_status import clear_all
    clear_all()  # 确保注册表为空（隔离）
    with tempfile.TemporaryDirectory() as temp_dir:
        xlsx_path = os.path.join(temp_dir, "shelf.xlsx")
        overview, _ = generate_shelf_export_overview(
            wb=None,
            output_path=xlsx_path,
            export_name="货架TOP5",
            df_summary=_sample_summary(),
            org_scope="上海银行",
            stats_date="2026-08-13",
            data_source="货架详情表",
            base_join_desc="基础库",
            sheet_count=1,
        )
        assert '未记录提示词' in overview['_user_requirement']['需求描述']
        assert '提示词缺失告警' in overview['_user_requirement']['背景信息']
