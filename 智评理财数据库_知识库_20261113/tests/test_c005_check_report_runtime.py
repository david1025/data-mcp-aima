import os
import tempfile
from types import SimpleNamespace

from scripts.check_report_runtime import generate_shelf_check_report_bundle


def _fake_report(passed, failed, conclusion, anomalies=None):
    return SimpleNamespace(
        summary={'rules_passed': passed, 'rules_failed': failed},
        conclusion=conclusion,
        anomaly_results=anomalies or [],
    )


def test_generate_shelf_check_report_bundle_uses_subdir_for_multi_sheet():
    captured = []

    def _run_check(**kwargs):
        captured.append(kwargs)
        return _fake_report(12, 1, '需关注')

    with tempfile.TemporaryDirectory() as temp_dir:
        xlsx_path = os.path.join(temp_dir, 'daily.xlsx')
        open(xlsx_path, 'w', encoding='utf-8').close()

        result = generate_shelf_check_report_bundle(
            xlsx_path=xlsx_path,
            export_dir=temp_dir,
            export_name='7家银行APP每日货架全量导出',
            timestamp='2026-07-31 23-50-00',
            all_sheets={'上海银行': object(), '浦发银行': object(), '汇总': object()},
            basic_info_rows=[
                ('导出名称', '7家银行APP每日货架全量导出'),
                ('检查范围', '2 个 sheet（排除汇总表和导出概览）'),
            ],
            excluded_sheet_names={'汇总'},
            run_check=_run_check,
        )

        assert result['sheet_names'] == ['上海银行', '浦发银行']
        assert result['detail_output_dir'].endswith('分sheet页检查报告')
        assert os.path.exists(result['merged_report_path'])
        assert len(captured) == 2
        assert captured[0]['sheet_name'] == '上海银行'
        assert captured[0]['output_dir'].endswith('分sheet页检查报告')


def test_generate_shelf_check_report_bundle_keeps_single_sheet_report_in_export_dir():
    with tempfile.TemporaryDirectory() as temp_dir:
        xlsx_path = os.path.join(temp_dir, 'shelf.xlsx')
        open(xlsx_path, 'w', encoding='utf-8').close()

        result = generate_shelf_check_report_bundle(
            xlsx_path=xlsx_path,
            export_dir=temp_dir,
            export_name='上海银行货架导出',
            timestamp='2026-07-31 23-55-00',
            all_sheets={'上海银行': object()},
            basic_info_rows=[('导出名称', '上海银行货架导出')],
            run_check=lambda **kwargs: _fake_report(8, 0, '通过'),
        )

        assert result['sheet_names'] == ['上海银行']
        assert result['detail_output_dir'] == temp_dir
        assert result['merged_report_path'].startswith(temp_dir)


def test_single_sheet_uses_standard_report_naming():
    captured = []

    def _run_check(**kwargs):
        captured.append(kwargs)
        return _fake_report(10, 0, '合格')

    with tempfile.TemporaryDirectory() as temp_dir:
        xlsx_path = os.path.join(temp_dir, 'shelf.xlsx')
        open(xlsx_path, 'w', encoding='utf-8').close()

        result = generate_shelf_check_report_bundle(
            xlsx_path=xlsx_path,
            export_dir=temp_dir,
            export_name='上海银行货架导出',
            timestamp='20260922_120000',
            all_sheets={'数据底稿': object()},
            basic_info_rows=[('导出名称', '上海银行货架导出')],
            run_check=_run_check,
        )

        assert len(captured) == 1
        assert captured[0]['report_filename_base'] == '上海银行货架导出'
        assert captured[0]['appendix_filename_base'] == '上海银行货架导出'
        assert captured[0]['output_dir'] == temp_dir
        assert captured[0]['timestamp'] == '20260922_120000'
        assert result['detail_output_dir'] == temp_dir
        assert result['merged_report_path'] == os.path.join(
            temp_dir, '上海银行货架导出_检查_20260922_120000.md'
        )
        assert result['check_reports'][0][0] == '数据底稿'


def test_declaration_and_overview_sheets_excluded_by_default():
    captured = []

    def _run_check(**kwargs):
        captured.append(kwargs)
        return _fake_report(1, 0, '合格')

    with tempfile.TemporaryDirectory() as temp_dir:
        xlsx_path = os.path.join(temp_dir, 'x.xlsx')
        open(xlsx_path, 'w', encoding='utf-8').close()

        result = generate_shelf_check_report_bundle(
            xlsx_path=xlsx_path,
            export_dir=temp_dir,
            export_name='E',
            timestamp='t',
            all_sheets={'声明页': object(), '导出概览': object(), '数据底稿': object()},
            basic_info_rows=[],
            run_check=_run_check,
        )

        assert result['sheet_names'] == ['数据底稿']
        assert len(captured) == 1
        assert captured[0]['sheet_name'] == '数据底稿'


def test_overview_config_derived_from_product_scope():
    captured = []

    def _run_check(**kwargs):
        captured.append(kwargs)
        return _fake_report(1, 0, '合格')

    with tempfile.TemporaryDirectory() as temp_dir:
        xlsx_path = os.path.join(temp_dir, 'x.xlsx')
        open(xlsx_path, 'w', encoding='utf-8').close()

        spec = {
            'product_scope': {
                'target_date': '2026-09-22',
                'survival_type': 'no_filter',
                'dimension': 'sub',
                'org_scope': '招商银行',
            }
        }
        generate_shelf_check_report_bundle(
            xlsx_path=xlsx_path,
            export_dir=temp_dir,
            export_name='E',
            timestamp='t',
            all_sheets={'数据底稿': object()},
            basic_info_rows=[],
            requirement_spec=spec,
            run_check=_run_check,
        )

        overview = captured[0]['requirement_spec']['overview_config']
        assert overview['target_date'] == '2026-09-22'
        assert overview['survival_type'] == 'no_filter'
        assert overview['product_dimension'] == 'sub'
        assert overview['org_scope'] == '招商银行'


def test_overview_config_survival_range_derives_target_date():
    captured = []

    def _run_check(**kwargs):
        captured.append(kwargs)
        return _fake_report(1, 0, '合格')

    with tempfile.TemporaryDirectory() as temp_dir:
        xlsx_path = os.path.join(temp_dir, 'x.xlsx')
        open(xlsx_path, 'w', encoding='utf-8').close()

        spec = {'product_scope': {'survival_date_range': ['2026-01-01', '2026-09-22']}}
        generate_shelf_check_report_bundle(
            xlsx_path=xlsx_path,
            export_dir=temp_dir,
            export_name='E',
            timestamp='t',
            all_sheets={'数据底稿': object()},
            basic_info_rows=[],
            requirement_spec=spec,
            run_check=_run_check,
        )

        overview = captured[0]['requirement_spec']['overview_config']
        assert overview['target_date'] == '2026-01-01 ~ 2026-09-22'


def test_explicit_overview_config_wins_and_spec_not_mutated():
    captured = []

    def _run_check(**kwargs):
        captured.append(kwargs)
        return _fake_report(1, 0, '合格')

    with tempfile.TemporaryDirectory() as temp_dir:
        xlsx_path = os.path.join(temp_dir, 'x.xlsx')
        open(xlsx_path, 'w', encoding='utf-8').close()

        spec = {'product_scope': {'target_date': '2026-01-01', 'org_scope': 'X'}}
        generate_shelf_check_report_bundle(
            xlsx_path=xlsx_path,
            export_dir=temp_dir,
            export_name='E',
            timestamp='t',
            all_sheets={'数据底稿': object()},
            basic_info_rows=[],
            requirement_spec=spec,
            overview_config={'target_date': '2026-09-22', 'org_scope': '招商银行'},
            run_check=_run_check,
        )

        overview = captured[0]['requirement_spec']['overview_config']
        assert overview['target_date'] == '2026-09-22'
        assert overview['org_scope'] == '招商银行'
        assert 'overview_config' not in spec
