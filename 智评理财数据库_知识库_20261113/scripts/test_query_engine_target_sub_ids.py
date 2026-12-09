"""Contract tests for parameterized sub-product ID queries."""
import importlib.util
import os
import sys
import unittest
from unittest.mock import patch


_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_SCRIPT_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'Cannot load kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402,F401

import mydb_module  # noqa: E402
import query_engine  # noqa: E402


_MISSING = object()


class _Cursor:
    def __init__(self):
        self.calls = []

    def execute(self, sql, *args):
        self.calls.append((sql, args))

    def fetchall(self):
        return [{'value': 7}]


class _FakeDb:
    def __init__(self):
        self.calls = []

    def connect_db(self):
        pass

    def read_data(self, sql, params=_MISSING):
        self.calls.append((sql, params))
        return []


def _run_basic_info_query(
    target_sub_ids,
    field_filters=None,
    product_keys_whitelist=None,
):
    db = _FakeDb()
    with patch.object(
        query_engine,
        'apply_dict_labels_batch',
        side_effect=lambda dataframe, *args, **kwargs: dataframe,
    ):
        query_engine.mysql_query_basic_info(
            db=db,
            target_org_ids=[1],
            target_date='2026-09-25',
            fields_cn=[],
            survival_type='no_filter',
            target_sub_ids=target_sub_ids,
            field_filters=field_filters,
            product_keys_whitelist=product_keys_whitelist,
        )
    return db.calls


class TestParameterizedReadData(unittest.TestCase):
    def test_read_data_binds_params_and_preserves_single_argument_call(self):
        db = object.__new__(mydb_module.CMyDb)
        db.condb = None
        db.cursor = _Cursor()

        result = db.read_data('SELECT %s AS value', (7,))
        self.assertEqual(result, [{'value': 7}])
        self.assertEqual(
            db.cursor.calls,
            [('SELECT %s AS value', ((7,),))],
        )

        db.cursor.calls.clear()
        result = db.read_data('SELECT 1')
        self.assertEqual(result, [{'value': 7}])
        self.assertEqual(db.cursor.calls, [('SELECT 1', ())])


class TestTargetSubIdQuery(unittest.TestCase):
    def test_sub_ids_are_bound_instead_of_interpolated(self):
        malicious_id = "x') OR 1=1 --"
        calls = _run_basic_info_query(['ID-1', malicious_id])

        self.assertEqual(len(calls), 1)
        sql, params = calls[0]
        self.assertNotIn(malicious_id, sql)
        self.assertEqual(params, ('ID-1', malicious_id))
        self.assertEqual(sql.count('%s'), 2)

    def test_sub_ids_are_bound_in_chunks_of_5000(self):
        sub_ids = [f'ID-{index}' for index in range(5001)]
        calls = _run_basic_info_query(sub_ids)

        self.assertEqual(len(calls), 2)
        self.assertEqual([len(params) for _, params in calls], [5000, 1])
        self.assertEqual(calls[0][1], tuple(sub_ids[:5000]))
        self.assertEqual(calls[1][1], (sub_ids[5000],))
        self.assertEqual(calls[0][0].count('%s'), 5000)
        self.assertEqual(calls[1][0].count('%s'), 1)

    def test_bound_query_preserves_literal_like_wildcards(self):
        calls = _run_basic_info_query(
            ['ID-1'],
            field_filters={
                '登记编码': {'values': ['ABC'], 'match_mode': 'fuzzy'},
            },
        )

        sql, params = calls[0]
        formatted_sql = sql % tuple(f"'{value}'" for value in params)
        self.assertIn("s.product_code LIKE '%ABC%'", formatted_sql)

    def test_none_and_empty_sub_id_lists_keep_single_argument_behavior(self):
        for sub_ids in (None, []):
            with self.subTest(sub_ids=sub_ids):
                calls = _run_basic_info_query(sub_ids)

                self.assertEqual(len(calls), 1)
                sql, params = calls[0]
                self.assertIs(params, _MISSING)
                self.assertNotIn('s.sub_id IN', sql)

    def test_product_key_whitelist_keeps_single_argument_path(self):
        calls = _run_basic_info_query(
            None,
            product_keys_whitelist=[('P-1', 'S-1')],
        )

        self.assertEqual(len(calls), 1)
        sql, params = calls[0]
        self.assertIs(params, _MISSING)
        self.assertIn("s.product_code, s.sale_code) IN (('P-1', 'S-1'))", sql)


if __name__ == '__main__':
    unittest.main()
