#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
test_es_dynamic_mapping - ES 动态映射加载（P2-1b）单元测试

版本: v1.0
创建日期: 2026-07-20

覆盖范围：
  - load_field_mapping_from_index 解析 cnName/enName 字段映射
  - 缓存命中：第二次调用不再访问 ES
  - force_reload=True 强制刷新
  - ES 不可用时的静默 fallback
  - 索引不存在时的静默 fallback
  - 单测间隔离（每测试前 reset 缓存）

策略：
  mock get_es_client 与 client.search 拦截 ES 调用，无真实连接。

运行方式：
  python -m pytest tests/test_es_dynamic_mapping.py -v
"""

import importlib.util
import os
import sys
import unittest
import unittest.mock as mock_lib

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts')
_KB_PATH_FILE = os.path.join(SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402


# ============================================================
# 必须在 import es_client 前注入 fake mydb_module（避免依赖链断裂）
# ============================================================
import types

if 'mydb_module' not in sys.modules:
    fake = types.ModuleType('mydb_module')
    class _StubCMyDb:
        def __init__(self, *args, **kwargs):
            pass
        def connect_db(self):
            return True
        def read_data(self, *args, **kwargs):
            return []
    fake.CMyDb = _StubCMyDb
    sys.modules['mydb_module'] = fake
    # 本模块测试结束后移除 fake，避免污染后续测试模块
    unittest.addModuleCleanup(lambda: sys.modules.pop('mydb_module', None))


# ============================================================
# 导入 es_client（在 mock 之前完成，确保模块级常量已加载）
# ============================================================
import es_client  # noqa: E402
from es_client import (  # noqa: E402
    load_field_mapping_from_index,
    reset_field_mapping_cache,
)


# ============================================================
# Mock 数据构造
# ============================================================

def _make_fake_hits(cn_en_pairs):
    """根据 (enName, cnName, category) 元组列表构造 ES search 返回结构"""
    hits = []
    for en_name, cn_name, category in cn_en_pairs:
        hits.append({
            '_id': f'id_{en_name}',
            '_source': {
                'enName': en_name,
                'cnName': cn_name,
                'category': category,
            },
        })
    return hits


def _make_fake_es_search_result(hits, scroll_id=None):
    """构造 ES search 响应结构"""
    return {
        '_scroll_id': scroll_id or 'scroll_123',
        'took': 5,
        'timed_out': False,
        'hits': {
            'total': {'value': len(hits), 'relation': 'eq'},
            'hits': hits,
        },
    }


def _make_fake_es_client(search_results=None,
                         indices_exists_result=True,
                         ping_result=True):
    """构造 fake ES client（可定制 search / indices.exists / ping 行为）"""
    client = mock_lib.MagicMock()
    client.ping = mock_lib.MagicMock(return_value=ping_result)
    client.indices = mock_lib.MagicMock()
    client.indices.exists = mock_lib.MagicMock(return_value=indices_exists_result)

    # 默认 search 行为：根据 index 返回对应的预制结果
    if search_results is None:
        search_results = {}

    def fake_search(index=None, body=None, scroll=None, **kwargs):
        if index in search_results:
            result = search_results[index]
            if isinstance(result, Exception):
                raise result
            return result
        # 默认返回空
        return _make_fake_es_search_result([])

    client.search = mock_lib.MagicMock(side_effect=fake_search)

    # scroll/clear_scroll: 返回空 hits 终止循环
    client.scroll = mock_lib.MagicMock(return_value=_make_fake_es_search_result([]))
    client.clear_scroll = mock_lib.MagicMock(return_value={'succeeded': True})

    return client


# ============================================================
# 测试夹具基类：自动 reset 缓存 + 提供统一的 mock 注入
# ============================================================

class _BaseDynamicMappingTest(unittest.TestCase):
    """所有 load_field_mapping_from_index 测试的基类"""

    def setUp(self):
        """每个测试前重置缓存，避免污染"""
        reset_field_mapping_cache()
        # Patch get_es_client
        self._orig_get_es_client = es_client.get_es_client
        self._fake_client = None

    def tearDown(self):
        """恢复 monkey-patch"""
        es_client.get_es_client = self._orig_get_es_client
        reset_field_mapping_cache()

    def _inject_fake_client(self, client):
        """注入 fake ES client 到 es_client 模块"""
        self._fake_client = client
        es_client.get_es_client = mock_lib.MagicMock(return_value=client)


# ============================================================
# 核心功能测试
# ============================================================

class TestParseFieldMapping(_BaseDynamicMappingTest):
    """P2-1b：load_field_mapping_from_index 解析 cnName/enName 字段映射"""

    def test_basic_parse_returns_correct_dict(self):
        """基础解析：ES 返回 hits -> 函数返回 {enName: cnName}"""
        hits = _make_fake_hits([
            ('annualizedReturn', '年化收益率', 'main'),
            ('maxDrawdown', '最大回撤', 'main'),
            ('sharpeRatio', '夏普比率', 'main'),
        ])
        search_result = _make_fake_es_search_result(hits)
        client = _make_fake_es_client(search_results={'evaluates_field_mapping': search_result})
        self._inject_fake_client(client)

        result = load_field_mapping_from_index()

        # 验证返回 dict 包含所有映射
        self.assertIsInstance(result, dict)
        self.assertEqual(result.get('annualizedReturn'), '年化收益率')
        self.assertEqual(result.get('maxDrawdown'), '最大回撤')
        self.assertEqual(result.get('sharpeRatio'), '夏普比率')
        # 验证数量正确
        self.assertEqual(len(result), 3)

    def test_dedup_same_en_name(self):
        """同一 enName 多次出现时只保留首个 cnName"""
        hits = _make_fake_hits([
            ('annualizedReturn', '年化收益率', 'main'),
            ('annualizedReturn', '年化收益率（重复）', 'main'),  # 重复 enName
            ('sharpeRatio', '夏普比率', 'main'),
        ])
        search_result = _make_fake_es_search_result(hits)
        client = _make_fake_es_client(search_results={'evaluates_field_mapping': search_result})
        self._inject_fake_client(client)

        result = load_field_mapping_from_index()

        self.assertEqual(len(result), 2)
        # 第一个出现的 cnName 应被保留
        self.assertEqual(result.get('annualizedReturn'), '年化收益率')

    def test_skip_entries_without_cn_name(self):
        """跳过缺失 cnName 的记录"""
        hits = [
            {'_id': '1', '_source': {'enName': 'field1', 'cnName': '字段1', 'category': 'main'}},
            {'_id': '2', '_source': {'enName': 'field2', 'cnName': '', 'category': 'main'}},
            {'_id': '3', '_source': {'enName': 'field3', 'category': 'main'}},  # 无 cnName
            {'_id': '4', '_source': {'enName': 'field4', 'cnName': '字段4', 'category': 'main'}},
        ]
        search_result = _make_fake_es_search_result(hits)
        client = _make_fake_es_client(search_results={'evaluates_field_mapping': search_result})
        self._inject_fake_client(client)

        result = load_field_mapping_from_index()

        self.assertEqual(len(result), 2)
        self.assertIn('field1', result)
        self.assertIn('field4', result)
        self.assertNotIn('field2', result)
        self.assertNotIn('field3', result)

    def test_empty_es_returns_empty_dict(self):
        """ES 返回空 hits -> 返回空 dict"""
        search_result = _make_fake_es_search_result([])
        client = _make_fake_es_client(search_results={'evaluates_field_mapping': search_result})
        self._inject_fake_client(client)

        result = load_field_mapping_from_index()

        self.assertIsInstance(result, dict)
        self.assertEqual(len(result), 0)


# ============================================================
# 缓存测试
# ============================================================

class TestCacheBehavior(_BaseDynamicMappingTest):
    """load_field_mapping_from_index 缓存行为测试"""

    def test_second_call_uses_cache(self):
        """第二次调用应使用缓存，不重新访问 ES"""
        hits = _make_fake_hits([
            ('annualizedReturn', '年化收益率', 'main'),
            ('maxDrawdown', '最大回撤', 'main'),
        ])
        search_result = _make_fake_es_search_result(hits)
        client = _make_fake_es_client(search_results={'evaluates_field_mapping': search_result})
        self._inject_fake_client(client)

        # 第一次调用：应触发 ES search
        result1 = load_field_mapping_from_index()
        self.assertEqual(len(result1), 2)
        self.assertEqual(client.search.call_count, 1)

        # 第二次调用：应走缓存
        result2 = load_field_mapping_from_index()
        self.assertEqual(result2, result1)
        # ES search 不应被再次调用
        self.assertEqual(client.search.call_count, 1, '第二次调用应走缓存，不重新访问 ES')

    def test_force_reload_skips_cache(self):
        """force_reload=True 应强制重新加载"""
        hits_v1 = _make_fake_hits([
            ('field1', '字段1', 'main'),
        ])
        hits_v2 = _make_fake_hits([
            ('field1', '字段1（已更新）', 'main'),
            ('field2', '字段2', 'main'),
        ])
        # 第一次 search 返回 v1，第二次返回 v2
        client = mock_lib.MagicMock()
        client.ping = mock_lib.MagicMock(return_value=True)
        client.indices = mock_lib.MagicMock()
        client.indices.exists = mock_lib.MagicMock(return_value=True)

        search_results = [_make_fake_es_search_result(hits_v1),
                          _make_fake_es_search_result(hits_v2)]
        client.search = mock_lib.MagicMock(side_effect=search_results)
        client.scroll = mock_lib.MagicMock(return_value=_make_fake_es_search_result([]))
        client.clear_scroll = mock_lib.MagicMock(return_value={'succeeded': True})

        self._inject_fake_client(client)

        # 第一次调用
        result1 = load_field_mapping_from_index()
        self.assertEqual(result1.get('field1'), '字段1')
        self.assertEqual(len(result1), 1)

        # 第二次：使用 force_reload=True
        result2 = load_field_mapping_from_index(force_reload=True)
        self.assertEqual(result2.get('field1'), '字段1（已更新）')
        self.assertEqual(len(result2), 2)
        # ES search 应被调用 2 次
        self.assertEqual(client.search.call_count, 2)

    def test_reset_cache_clears_state(self):
        """reset_field_mapping_cache 应清空缓存"""
        hits = _make_fake_hits([
            ('field1', '字段1', 'main'),
        ])
        search_result = _make_fake_es_search_result(hits)
        client = _make_fake_es_client(search_results={'evaluates_field_mapping': search_result})
        self._inject_fake_client(client)

        # 触发加载
        result1 = load_field_mapping_from_index()
        self.assertEqual(len(result1), 1)

        # reset 后再调用：应重新访问 ES
        reset_field_mapping_cache()
        result2 = load_field_mapping_from_index()
        self.assertEqual(client.search.call_count, 2, 'reset 后应重新加载')


# ============================================================
# Fallback 测试
# ============================================================

class TestFallbackBehavior(_BaseDynamicMappingTest):
    """ES 不可用 / 索引不存在时的 fallback 测试"""

    def test_es_unavailable_returns_empty_dict(self):
        """get_es_client 抛异常 -> 返回空 dict（不抛错）"""
        def fake_get_client(*args, **kwargs):
            raise ConnectionError('ES 不可达')

        es_client.get_es_client = fake_get_client

        result = load_field_mapping_from_index()

        # ES 不可用时应返回空 dict（让硬编码常量作为 fallback）
        self.assertIsInstance(result, dict)
        self.assertEqual(len(result), 0)

    def test_index_not_exists_returns_empty_dict(self):
        """索引不存在 -> 返回空 dict（不抛错）"""
        client = _make_fake_es_client(indices_exists_result=False)
        self._inject_fake_client(client)

        result = load_field_mapping_from_index()

        self.assertIsInstance(result, dict)
        self.assertEqual(len(result), 0)
        # search 不应被调用（因为索引不存在）
        self.assertEqual(client.search.call_count, 0)

    def test_search_exception_returns_empty_dict(self):
        """search 抛异常 -> 返回空 dict（不抛错）"""
        client = mock_lib.MagicMock()
        client.ping = mock_lib.MagicMock(return_value=True)
        client.indices = mock_lib.MagicMock()
        client.indices.exists = mock_lib.MagicMock(return_value=True)
        client.search = mock_lib.MagicMock(side_effect=Exception('ES 查询失败'))
        client.scroll = mock_lib.MagicMock(return_value=_make_fake_es_search_result([]))
        client.clear_scroll = mock_lib.MagicMock(return_value={'succeeded': True})

        self._inject_fake_client(client)

        result = load_field_mapping_from_index()

        self.assertIsInstance(result, dict)
        self.assertEqual(len(result), 0)

    def test_fallback_result_is_cached(self):
        """ES 不可用时返回的空 dict 也应被缓存（避免每次调用都尝试连接）"""
        def fake_get_client(*args, **kwargs):
            raise ConnectionError('ES 不可达')

        es_client.get_es_client = fake_get_client

        result1 = load_field_mapping_from_index()
        result2 = load_field_mapping_from_index()

        self.assertEqual(result1, result2)
        self.assertEqual(len(result1), 0)


# ============================================================
# 集成测试：与 en_to_cn 的协作
# ============================================================

class TestIntegrationWithEnToCn(_BaseDynamicMappingTest):
    """验证动态加载的映射能影响 en_to_cn 的解析结果"""

    def test_dynamic_mapping_supplements_hardcoded(self):
        """动态加载的映射可补充硬编码未覆盖的字段"""
        # 硬编码 MANUAL_MAP 中没有 'customField_xxx'
        # 动态加载补充该字段
        hits = _make_fake_hits([
            ('customField_abc', '自定义字段ABC', 'main'),
        ])
        search_result = _make_fake_es_search_result(hits)
        client = _make_fake_es_client(search_results={'evaluates_field_mapping': search_result})
        self._inject_fake_client(client)

        # 触发动态加载
        dyn_map = load_field_mapping_from_index()
        self.assertIn('customField_abc', dyn_map)

        # 验证 en_to_cn 能通过动态映射返回正确的中文名
        cn_name = es_client.en_to_cn('customField_abc')
        self.assertEqual(cn_name, '自定义字段ABC')


# ============================================================
# 主入口
# ============================================================

if __name__ == '__main__':
    print('=' * 60)
    print('es_client.load_field_mapping_from_index 单元测试（P2-1b）')
    print('=' * 60)
    unittest.main(verbosity=2)
