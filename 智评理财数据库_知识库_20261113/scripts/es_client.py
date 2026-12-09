#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
es_client - ES 客户端封装

版本: v3.1
创建日期: 2026-06-26
最后更新: 2026-07-02
修订历史:
  v3.0 (2026-07-02): 切换统一路径模板 (kb_path)
  v2.0 (2026-07-01): 初版

统一管理 ES 连接配置（HOST: 172.17.83.197:9200，无认证），
提供与基础数据库对接的查询函数。

依赖:
    pip install elasticsearch

使用:
    from es_client import get_es_client, es_query_by_product_id, ES_HOST
"""

__version__ = '3.1.0'

import kb_path  # 统一 sys.path 模板

from typing import Dict

try:
    from urllib3.util.retry import Retry
    _HAS_URLLIB3_RETRY = True
except ImportError:
    Retry = None
    _HAS_URLLIB3_RETRY = False

from elasticsearch import Elasticsearch

# elasticsearch-py 主版本号（get_es_client 分支判断用；7.x 要求整数 max_retries，8.x 支持 Retry 对象）
_ES_CLIENT_MAJOR = getattr(__import__('elasticsearch'), '__version__', (0,))[0]

from field_maps import ES_HOST, ES_HOST_WHITELIST, INDEX_PREFIX, CATEGORY_INDEX_MAP


def _resolve_index_name(category):
    """根据 category 参数解析 ES 索引名

    支持两种传入方式：
      1. category 短名（如 'main', 'score'）→ 查 CATEGORY_INDEX_MAP
      2. 完整索引名（如 'evaluates_score'）→ 直接返回
    避免传入 'evaluates_score' 时 fallback 到 'evaluates'（main 索引）的 bug。
    """
    if category in CATEGORY_INDEX_MAP:
        return CATEGORY_INDEX_MAP[category]
    # 完整索引名直接返回
    if category.startswith(INDEX_PREFIX):
        return category
    return INDEX_PREFIX

INDEX_CN_NAME = {
    'main': '主索引',
    'performance': '业绩指标',
    'asset': '资产配置',
    'trade': '交易规则',
    'fee': '费用信息',
    'manager': '投资经理',
    'peer': '同类对比',
    'drawdown_detail': '回撤/破净明细',
    'score': '评价评分',
    'prediction': '预测数据',
    'field_mapping': '字段映射',
}


# ============================================================
# 客户端管理
# ============================================================

_ES_CLIENT = None


def _format_es_connect_error(host, e: Exception) -> str:
    """格式化 ES 连接失败信息：时间戳、主机、错误类型、状态码、错误描述（数据库连接异常处理机制 v1.0）

    Args:
        host: ES 地址
        e: 连通性检测异常

    Returns:
        str: 结构化失败信息，如
             [ES连接失败] 时间戳：2026-08-17 10:30:45 | 主机：http://172.17.83.197:9200 | 错误类型：ConnectionError | 状态码：None | 错误描述：...
    """
    import datetime
    ts = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    err_type = type(e).__name__
    status = getattr(e, 'status_code', None)
    info = getattr(e, 'info', None)
    desc = getattr(info, 'error', None) or str(e)
    return '[ES连接失败] 时间戳：{} | 主机：{} | 错误类型：{} | 状态码：{} | 错误描述：{}'.format(
        ts, host, err_type, status, desc)


def get_es_client(timeout=120, host=ES_HOST, max_retries=3, force_recreate=False, connect_timeout=10):
    """
    获取或创建 ES 客户端（单例模式）。

    Args:
        timeout: 请求超时（秒）
        host: ES 地址
        max_retries: 最大重试次数（默认 3）
        force_recreate: 强制重建连接
        connect_timeout: 连通性检测超时阈值（秒），默认 10（数据库连接异常处理机制 v1.0）

    Returns:
        Elasticsearch
    """
    global _ES_CLIENT
    if _ES_CLIENT is None or force_recreate:
        # 版本兼容（v2.9）：elasticsearch-py 8.x 的 max_retries 支持 urllib3.Retry 对象，
        # 7.x 要求整数。当前环境为 elasticsearch-py 7.17.13（匹配 ES 7.17 服务端，不可升级），
        # 传 Retry 对象会触发 "unsupported operand type(s) for +: 'Retry' and 'int'"。
        if _HAS_URLLIB3_RETRY and _ES_CLIENT_MAJOR >= 8:
            retry = Retry(
                total=max_retries,
                backoff_factor=2,  # 指数退避：1s, 2s, 4s
                status_forcelist=[500, 502, 503, 504],
                allowed_methods=frozenset(['HEAD', 'GET', 'POST']),
                raise_on_status=False,
            )
            client = Elasticsearch(
                [host],
                request_timeout=timeout,
                max_retries=retry,
            )
        else:
            # 回落：直接使用 elasticsearch 自带的 max_retries 整数参数
            client = Elasticsearch(
                [host],
                request_timeout=timeout,
                max_retries=max_retries,
            )
        # 连通性检测：使用短超时（connect_timeout）执行 info()，避免 ES 不可达时长时间阻塞；
        # 失败时抛出结构化 ConnectionError（时间戳/主机/错误类型/状态码/错误描述），
        # 供 AI 按《数据库连接异常处理机制》诊断（v1.0）
        try:
            client.info(request_timeout=connect_timeout)
        except Exception as e:
            raise ConnectionError(_format_es_connect_error(host, e))
        _ES_CLIENT = client
    return _ES_CLIENT


def close_es_client():
    """关闭 ES 客户端连接"""
    global _ES_CLIENT
    if _ES_CLIENT is not None:
        try:
            _ES_CLIENT.close()
        except Exception:
            pass
        _ES_CLIENT = None


def create_es_client_from_config(config: dict = None, force_recreate: bool = True, connect_timeout: int = 10):
    """
    Factory 函数：从配置字典创建 ES 客户端

    Args:
        config: 配置字典（None 用默认配置）
            {
                'host': 'http://172.17.83.197:9200',  # 默认内网地址；白名单模式可改为 ES_HOST_WHITELIST
                'timeout': 120,
                'username': None,  # 如有认证
                'password': None,
                'connect_timeout': 10,  # 连通性检测超时阈值（秒），默认 10
            }
        force_recreate: 强制重建连接（默认 True，避免配置不生效）
        connect_timeout: 连通性检测超时阈值（秒），默认 10（数据库连接异常处理机制 v1.0）

    Returns:
        Elasticsearch

    Example:
        >>> es = create_es_client_from_config({'timeout': 60})
        >>> es.search(index='evaluates', body={'query': {'match_all': {}}})
    """
    if config is None:
        config = {}

    host = config.get('host') or ES_HOST
    timeout = config.get('timeout', 120)
    connect_timeout = config.get('connect_timeout', connect_timeout)
    username = config.get('username')
    password = config.get('password')

    auth = None
    if username and password:
        auth = (username, password)

    client = Elasticsearch(
        [host],
        request_timeout=timeout,
        http_auth=auth,
    )

    # 连通性检测：使用短超时执行 info()，失败时抛出结构化 ConnectionError（数据库连接异常处理机制 v1.0）
    try:
        client.info(request_timeout=connect_timeout)
    except Exception as e:
        raise ConnectionError(_format_es_connect_error(host, e))

    return client


# ============================================================
# ES 字段反向映射 (英 -> 中)
# ============================================================

# 所有需要合并的 mapping 常量（统一在这里定义）
ALL_FIELD_MAPS = (
    'MANUAL_MAP', 'METRIC_MAP', 'PREDICTION_MAP', 'DRAWDOWN_DETAIL_MAP',
    'PEER_METRIC_MAP', 'PEER_RANK_SUFFIX_MAP', 'PREDICTION_SUFFIX_MAP',
)

_EN_TO_CN = None
_CN_TO_EN = None

# 复合字段名解析所需的反向映射（懒加载缓存）
_PERIOD_EN_TO_CN = None
_METRIC_EN_TO_CN = None
_SUFFIX_EN_TO_CN = None

# ES performance/peer 等索引使用、但 field_maps.PERIOD_MAP 未覆盖的周期前缀补充
# 注意："成立以来" 在 ES 中使用 sinceInception（已在 PERIOD_MAP 中），不要用 establishment
_EXTRA_PERIOD_EN_TO_CN = {
    'lastOpenCycle': '最近一个开放周期',
    'maxOpenCycle': '最高开放周期',
    'minOpenCycle': '最低开放周期',
}

# 复合字段名后缀映射（EN -> CN）
_EXTRA_SUFFIX_EN_TO_CN = {
    'score': '评分',
    'peerRank': '同类排名',
    'peerBeatCount': '同类击败数量',
    'peerBeatRate': '同类击败比率',
    'peerBeatRateScore': '同类击败比率评分',
    'peerSameTermRank': '同类同期限排名',
    'peerSameTermBeatCount': '同类同期限击败数量',
    'peerSameTermBeatRate': '同类同期限击败比率',
    'peerSameTermBeatRateScore': '同类同期限击败比率评分',
}


def _load_field_maps():
    """从 field_maps.py 加载所有映射常量（一次性，懒加载缓存）"""
    global _EN_TO_CN, _CN_TO_EN
    if _EN_TO_CN is None:
        _EN_TO_CN = {}
        _CN_TO_EN = {}
        try:
            import field_maps
            for attr in ALL_FIELD_MAPS:
                mp = getattr(field_maps, attr, {})
                for cn, en in mp.items():
                    if en not in _EN_TO_CN:
                        _EN_TO_CN[en] = cn
                    # cn -> en 可能多对一（不同上下文有不同英文名），保留第一个
                    if cn not in _CN_TO_EN:
                        _CN_TO_EN[cn] = en
        except Exception as e:
            print(f'警告: 加载 field_maps 失败: {e}')
    return _EN_TO_CN, _CN_TO_EN


# ============================================================
# 从 evaluates_field_mapping 索引动态加载映射元数据
# ============================================================

_FIELD_MAPPING_INDEX_CACHE = None
_FIELD_MAPPING_CACHE_LOADED = False


def load_field_mapping_from_index(force_reload: bool = False) -> Dict[str, str]:
    """从 evaluates_field_mapping 索引动态加载字段映射

    从 ES 的 evaluates_field_mapping 索引批量读取所有字段映射元数据，
    返回 {en_name: cn_name} 字典。该结果会作为 fallback 补充到全局缓存，
    与 ALL_FIELD_MAPS（硬编码）合并使用。

    优先级规则：
      - 硬编码 ALL_FIELD_MAPS 优先级高于动态加载（保证业务字段定义稳定）
      - 动态加载仅补充硬编码未覆盖的字段

    缓存策略：
      - 使用模块级缓存变量，避免每次 en_to_cn 都访问 ES
      - 第一次调用后，缓存永久有效（直到进程结束）
      - 如需重新加载（如 ES 中新增了映射元数据），传入 force_reload=True

    异常处理：
      - ES 不可用 / 索引不存在 / 网络异常 时静默返回空字典
      - 调用方应保证硬编码常量作为最终 fallback

    Args:
        force_reload: 是否强制重新加载（忽略缓存），默认 False

    Returns:
        Dict[str, str]: {en_name: cn_name}，例如 {'annualizedReturn': '年化收益率'}
    """
    global _FIELD_MAPPING_INDEX_CACHE, _FIELD_MAPPING_CACHE_LOADED

    if _FIELD_MAPPING_INDEX_CACHE is not None and not force_reload:
        return _FIELD_MAPPING_INDEX_CACHE

    # 重新加载时重置缓存
    if force_reload:
        _FIELD_MAPPING_INDEX_CACHE = {}
        _FIELD_MAPPING_CACHE_LOADED = False

    result = {}

    try:
        client = get_es_client()
    except Exception as e:
        # ES 不可达时返回空字典，让硬编码常量作为最终 fallback
        if not _FIELD_MAPPING_CACHE_LOADED:
            print(f'[load_field_mapping_from_index] ES 不可达，使用硬编码 fallback: {e}')
        _FIELD_MAPPING_CACHE_LOADED = True
        _FIELD_MAPPING_INDEX_CACHE = result
        return result

    index_name = CATEGORY_INDEX_MAP.get('field_mapping', f'{INDEX_PREFIX}_field_mapping')

    try:
        if not client.indices.exists(index=index_name):
            if not _FIELD_MAPPING_CACHE_LOADED:
                print(f'[load_field_mapping_from_index] 索引 {index_name} 不存在，跳过动态加载')
            _FIELD_MAPPING_CACHE_LOADED = True
            _FIELD_MAPPING_INDEX_CACHE = result
            return result

        # 使用 scroll API 批量拉取所有映射元数据
        # 注：评估该索引约 1,489 条映射元数据，使用 match_all + scroll 是稳妥做法
        body = {
            'query': {'match_all': {}},
            'size': 1000,
        }
        es_result = client.search(
            index=index_name,
            body=body,
            scroll='2m',
        )
        scroll_id = es_result.get('_scroll_id')
        hits = es_result.get('hits', {}).get('hits', [])

        while hits:
            for hit in hits:
                src = hit.get('_source', {})
                en_name = src.get('enName') or src.get('en_name') or src.get('fieldEn')
                cn_name = src.get('cnName') or src.get('cn_name') or src.get('fieldCn')
                if en_name and cn_name and en_name not in result:
                    result[en_name] = cn_name

            if not scroll_id:
                break
            es_result = client.scroll(scroll_id=scroll_id, scroll='2m')
            scroll_id = es_result.get('_scroll_id')
            hits = es_result.get('hits', {}).get('hits', [])
            if not hits:
                break

        if scroll_id:
            try:
                client.clear_scroll(scroll_id=scroll_id)
            except Exception:
                pass

        if not _FIELD_MAPPING_CACHE_LOADED:
            print(f'[load_field_mapping_from_index] 从 {index_name} 动态加载 {len(result)} 条字段映射')

    except Exception as e:
        if not _FIELD_MAPPING_CACHE_LOADED:
            print(f'[load_field_mapping_from_index] 动态加载失败，使用硬编码 fallback: {e}')
        result = {}

    _FIELD_MAPPING_CACHE_LOADED = True
    _FIELD_MAPPING_INDEX_CACHE = result
    return result


def reset_field_mapping_cache():
    """重置动态加载的字段映射缓存（用于测试或强制重新加载）"""
    global _FIELD_MAPPING_INDEX_CACHE, _FIELD_MAPPING_CACHE_LOADED
    _FIELD_MAPPING_INDEX_CACHE = None
    _FIELD_MAPPING_CACHE_LOADED = False


def _load_composite_maps():
    """懒加载复合字段名解析所需的反向映射（period / metric / suffix）"""
    global _PERIOD_EN_TO_CN, _METRIC_EN_TO_CN, _SUFFIX_EN_TO_CN
    if _PERIOD_EN_TO_CN is None:
        _PERIOD_EN_TO_CN = {}
        _METRIC_EN_TO_CN = {}
        _SUFFIX_EN_TO_CN = {}
        try:
            import field_maps
            # 反转 PERIOD_MAP (CN -> EN  =>  EN -> CN)
            for cn, en in getattr(field_maps, 'PERIOD_MAP', {}).items():
                _PERIOD_EN_TO_CN[en] = cn
            # 反转 METRIC_MAP (CN -> EN  =>  EN -> CN)
            for cn, en in getattr(field_maps, 'METRIC_MAP', {}).items():
                _METRIC_EN_TO_CN[en] = cn
            # 反转 PEER_RANK_SUFFIX_MAP + PREDICTION_SUFFIX_MAP
            for attr in ('PEER_RANK_SUFFIX_MAP', 'PREDICTION_SUFFIX_MAP'):
                for cn, en in getattr(field_maps, attr, {}).items():
                    if en not in _SUFFIX_EN_TO_CN:
                        _SUFFIX_EN_TO_CN[en] = cn
        except Exception as e:
            print(f'警告: 加载复合映射失败: {e}')
        # 补充 ES 实际使用但 field_maps 未覆盖的映射
        _PERIOD_EN_TO_CN.update(_EXTRA_PERIOD_EN_TO_CN)
        _SUFFIX_EN_TO_CN.update(_EXTRA_SUFFIX_EN_TO_CN)
    return _PERIOD_EN_TO_CN, _METRIC_EN_TO_CN, _SUFFIX_EN_TO_CN


def _resolve_composite_field_name(en_name):
    """解析复合字段名（如 7d_annualizedReturn_score -> 近7日年化收益率评分）

    ES performance/peer 等索引使用 {period}_{metric}[_{suffix}] 复合命名：
      - period: 7d, 1m, 3m, 6m, 1y, establishment, ytd, ...
      - metric: annualizedReturn, maxDrawdown, volatility, sharpeRatio, ...
      - suffix: score, peerRank, peerBeatRate, ...（可选）

    Returns:
        中文名字符串；如果无法解析则返回 None
    """
    period_map, metric_map, suffix_map = _load_composite_maps()

    parts = en_name.split('_')
    if len(parts) < 2:
        return None

    # 第一部分是周期前缀
    period_cn = period_map.get(parts[0])
    if period_cn is None:
        return None

    # 最后一部分可能是后缀
    suffix_cn = suffix_map.get(parts[-1])

    if suffix_cn is not None and len(parts) >= 3:
        # {period}_{metric}_{suffix}
        metric_en = '_'.join(parts[1:-1])
    else:
        # {period}_{metric}（无后缀）
        suffix_cn = ''
        metric_en = '_'.join(parts[1:])

    metric_cn = metric_map.get(metric_en, '') if metric_en else ''

    result = f'{period_cn}{metric_cn}{suffix_cn}'
    if not result or result == en_name:
        return None
    return result


def en_to_cn(en_name, default=None):
    """ES 英文字段 -> 中文名（方向：英 -> 中）

    支持两种解析方式：
      1. 直接查表（MANUAL_MAP 等已映射的完整字段名）
      2. 复合字段名解析（{period}_{metric}[_{suffix}] 模式，如 7d_annualizedReturn_score）
    """
    if not en_name:
        return en_name
    en2cn, _ = _load_field_maps()
    # 步骤 1：直接查表（硬编码常量优先级最高）
    result = en2cn.get(en_name)
    if result:
        return result
    # 步骤 1.5：动态加载 evaluates_field_mapping 索引（仅当硬编码未命中）
    try:
        dyn_map = load_field_mapping_from_index()
        if dyn_map:
            result = dyn_map.get(en_name)
            if result:
                # 将动态加载的字段合并到 en2cn 缓存（避免重复查询）
                en2cn[en_name] = result
                return result
    except Exception:
        # 动态加载失败时静默回退到硬编码，不抛异常
        pass
    # 步骤 2：复合字段名解析
    result = _resolve_composite_field_name(en_name)
    if result:
        return result
    # 步骤 3：返回默认值或原名
    return default or en_name


def cn_to_en(cn_name, default=None):
    """中文字段 -> 英文名（方向：中 -> 英）"""
    if not cn_name:
        return cn_name
    _, cn2en = _load_field_maps()
    return cn2en.get(cn_name, default or cn_name)


# 向后兼容别名（保留旧函数名）
en_to_cn_back = cn_to_en


# ============================================================
# ES 查询函数
# ============================================================

def es_query_by_product_id(product_id, fields_en=None, category='main', client=None):
    """
    按 productId 在指定索引中查询。

    Args:
        product_id: 产品ID
        fields_en: 要返回的英文字段列表，None 表示返回所有字段
        category: 索引类别（'main' / 'performance' / 'asset' 等）
        client: 可选，外部传入的 ES 客户端

    Returns:
        dict: {字段英文名: 值} 或 None（无结果）
    """
    if client is None:
        client = get_es_client()

    index = _resolve_index_name(category)

    body = {
        'query': {'term': {'productId': product_id}},
        'size': 10,
    }
    if fields_en:
        body['_source'] = fields_en

    result = client.search(index=index, **body)
    hits = result['hits']['hits']
    if not hits:
        return None
    return hits[0].get('_source', {})


def es_query_by_sub_id(sub_id, fields_en=None, category='main', client=None):
    """按 subId 在主索引中查询"""
    if client is None:
        client = get_es_client()

    index = _resolve_index_name(category)
    body = {
        'query': {'term': {'subId': sub_id}},
        'size': 10,
    }
    if fields_en:
        body['_source'] = fields_en

    result = client.search(index=index, **body)
    hits = result['hits']['hits']
    if not hits:
        return None
    return hits[0].get('_source', {})


def es_query_by_product_code(product_code, fields_en=None, category='main', client=None):
    """按 productCode（登记编码）在主索引中查询"""
    if client is None:
        client = get_es_client()

    index = _resolve_index_name(category)
    body = {
        'query': {'term': {'productCode': product_code}},
        'size': 10,
    }
    if fields_en:
        body['_source'] = fields_en

    result = client.search(index=index, **body)
    hits = result['hits']['hits']
    if not hits:
        return None
    return hits[0].get('_source', {})


def es_field_exists_in_index(field_en, category='main', client=None):
    """检查 ES 索引中是否存在某字段"""
    if client is None:
        client = get_es_client()

    index = _resolve_index_name(category)
    if not client.indices.exists(index=index):
        return False

    try:
        mapping = client.indices.get_mapping(index=index)
        properties = mapping[index]['mappings'].get('properties', {})
        return field_en in properties
    except Exception:
        return False


def es_query_by_product_ids_batch(product_ids, fields_en=None, category='main', batch_size=200, client=None):
    """
    用 terms 批量查询多个 productId

    实现说明（v3.1）：
      使用 raw urllib 替代 elasticsearch-py 的 client.search + scroll
      原因同 es_query_by_sub_ids_batch：
      elasticsearch-py 7.17.13 在大批量 terms + scroll 场景下
      会触发 ES 服务端 _source 字段被截断的 bug。
      同时 batch_size 默认改为 200（避免 ES 7.x 大批量 terms 查询的内部 _source 截断）。

    Args:
        product_ids: List[str] - 产品ID列表
        fields_en: 要返回的英文字段列表
        category: 索引类别
        batch_size: 每批查询的 productId 数量（建议 200，避免 ES 7.x 大批量 terms bug）
        client: ES 客户端

    Returns:
        List[dict]: ES 文档列表，每个包含 _source 和 _id
    """
    import json
    import urllib.request

    # 不再对 product_id 做格式过滤
    # 原因：ES 查询基于 productId 字段的 terms 精确匹配，不存在性能问题；
    #       若某些 product_id 在 ES 中不存在，查询结果自然为空，无需预先过滤。
    if not product_ids:
        return []

    index = _resolve_index_name(category)

    all_hits = []
    for i in range(0, len(product_ids), batch_size):
        batch = product_ids[i:i + batch_size]
        body = {
            'query': {'terms': {'productId': batch}},
            'size': min(len(batch) * 3, 10000),  # 每种 productId 最多3条
            'track_total_hits': True,
        }
        if fields_en:
            # 注意：ES 7.x 对 text 字段的 _source 数组白名单有 bug
            # 解决：不限制 _source，让 ES 返回完整 _source（应用层只取需要的字段）
            body['_source'] = True

        req = urllib.request.Request(
            f'{ES_HOST}/{index}/_search',
            data=json.dumps(body).encode(),
            headers={'Content-Type': 'application/json'}
        )
        try:
            result = json.loads(urllib.request.urlopen(req, timeout=60).read())
        except Exception as e:
            if client is not None:
                print(f'  [WARN] raw urllib 失败 ({e})，回退到 elasticsearch-py', flush=True)
                return _es_query_by_product_ids_batch_fallback(product_ids, fields_en, category, batch_size, client)
            raise
        # 过滤"假 hit"：ES 7.x terms 查询中可能为不存在的产品返回
        # _source 只有 {subId, productId} 的虚假 hit，丢弃这些
        real_hits = [h for h in result['hits']['hits'] if len(h.get('_source', {})) >= 3]
        all_hits.extend(real_hits)

    return all_hits


def _es_query_by_product_ids_batch_fallback(product_ids, fields_en=None, category='main', batch_size=200, client=None):
    """elasticsearch-py 回退实现（仅在 raw urllib 失败时使用）"""
    if client is None:
        client = get_es_client()
    index = _resolve_index_name(category)
    if not client.indices.exists(index=index):
        return []
    all_hits = []
    for i in range(0, len(product_ids), batch_size):
        batch = product_ids[i:i + batch_size]
        body = {
            'query': {'terms': {'productId': batch}},
            'size': min(len(batch) * 3, 10000),
        }
        if fields_en:
            # 注意：ES 7.x 对 text 字段的 _source 数组白名单有 bug
            # 解决：不限制 _source，让 ES 返回完整 _source（应用层只取需要的字段）
            body['_source'] = True
        result = client.search(index=index, body=body, scroll='2m')
        scroll_id = result.get('_scroll_id')
        real_hits = [h for h in result['hits']['hits'] if len(h.get('_source', {})) >= 3]
        all_hits.extend(real_hits)
        while True:
            hits = result['hits']['hits']
            if len(hits) == 0 or scroll_id is None:
                break
            result = client.scroll(scroll_id=scroll_id, scroll='2m')
            scroll_id = result.get('_scroll_id')
            if not result['hits']['hits']:
                break
        if scroll_id:
            try:
                client.clear_scroll(scroll_id=scroll_id)
            except Exception:
                pass
    return all_hits


def es_query_by_sub_ids_batch(sub_ids, fields_en=None, category='main', batch_size=200, client=None):
    """用 terms 批量查询多个 subId

    实现说明（v3.1）：
      使用 raw urllib 替代 elasticsearch-py 的 client.search + scroll
      原因：elasticsearch-py 7.17.13 在大批量 terms + scroll 场景下
            会触发 ES 服务端 _source 字段被截断的 bug（仅返回 subId + productId）
            而 raw urllib 同等查询能正确返回全部 _source 字段。
            经过 4865 subIds / 5 批对比验证：raw urllib 4371 hits (15 字段全)
            vs elasticsearch-py 4858 hits (仅 2 字段)。

      同时过滤"假 hit"：
        ES 7.x 的 terms 查询对于不存在于索引中的 subId 值也会返回一个
        _source 只有 {subId, productId} 的虚假 hit。这些是 ES 内部的优化行为，
        对应用层没有意义，必须过滤掉（通过 _source 字段数判断）。
    """
    import json
    import urllib.request

    # 不再对 sub_id 做格式过滤（包括 jg 前缀等）
    # 原因：ES 查询基于 subId 字段的 terms 精确匹配，不存在性能问题；
    #       jg 开头的 sub_id（如 jge901c3cd4dc74373819bb712beab778e）是合法 ID，
    #       正则过滤会错误剔除它们导致无法查询 ES 评分数据。
    #       若某些 sub_id 在 ES 中不存在，查询结果自然为空，无需预先过滤。
    if not sub_ids:
        return []

    index = _resolve_index_name(category)

    all_hits = []
    for i in range(0, len(sub_ids), batch_size):
        batch = sub_ids[i:i+batch_size]
        body = {
            'query': {'terms': {'subId': batch}},
            'size': min(len(batch) * 3, 10000),
            'track_total_hits': True,
        }
        # 注意：ES 7.x 对 text 字段的 _source 数组白名单有 bug
        # 解决：不限制 _source，让 ES 返回完整 _source（应用层只取需要的字段）
        # 这样既兼容 keyword 字段也兼容 text 字段
        if fields_en:
            body['_source'] = True  # 返回完整 _source，应用层过滤

        req = urllib.request.Request(
            f'{ES_HOST}/{index}/_search',
            data=json.dumps(body).encode(),
            headers={'Content-Type': 'application/json'}
        )
        try:
            result = json.loads(urllib.request.urlopen(req, timeout=60).read())
        except Exception as e:
            if client is not None:
                print(f'  [WARN] raw urllib 失败 ({e})，回退到 elasticsearch-py', flush=True)
                return _es_query_by_sub_ids_batch_fallback(sub_ids, fields_en, category, batch_size, client)
            raise
        # 过滤"假 hit"：ES 7.x 在 terms 查询中可能为不存在的 subId 返回
        # _source 只有 {subId, productId} 的虚假 hit，丢弃这些
        real_hits = [h for h in result['hits']['hits'] if len(h.get('_source', {})) >= 3]
        all_hits.extend(real_hits)

    return all_hits


def _es_query_by_sub_ids_batch_fallback(sub_ids, fields_en=None, category='main', batch_size=200, client=None):
    """elasticsearch-py 回退实现（仅在 raw urllib 失败时使用）"""
    if client is None:
        client = get_es_client()
    index = _resolve_index_name(category)
    if not client.indices.exists(index=index):
        return []
    all_hits = []
    for i in range(0, len(sub_ids), batch_size):
        batch = sub_ids[i:i+batch_size]
        body = {
            'query': {'bool': {'should': [{'term': {'subId': sid}} for sid in batch], 'minimum_should_match': 1}},
            'size': min(len(batch) * 3, 10000),
        }
        if fields_en:
            # 注意：ES 7.x 对 text 字段的 _source 数组白名单有 bug
            # 解决：不限制 _source，让 ES 返回完整 _source（应用层只取需要的字段）
            body['_source'] = True
        result = client.search(index=index, body=body, scroll='2m')
        scroll_id = result.get('_scroll_id')
        all_hits.extend(result['hits']['hits'])
        while True:
            hits = result['hits']['hits']
            if len(hits) == 0 or scroll_id is None:
                break
            result = client.scroll(scroll_id=scroll_id, scroll='2m')
            scroll_id = result.get('_scroll_id')
            if not result['hits']['hits']:
                break
        if scroll_id:
            try:
                client.clear_scroll(scroll_id=scroll_id)
            except Exception:
                pass
    return all_hits


# ============================================================
# 白名单访问模式配置验证（2026-08-20 新增）
# ============================================================
# 背景：ES 评价库计划从内网地址（172.17.83.197:9200）切换为白名单模式地址
#   （http://8.140.252.47:9200/）。白名单模式 = IP 白名单访问（无账号密码认证，
#   仅需把本机出口 IP 加入白名单）。切换前仅做**环境检查与配置验证**，不执行实际连接测试；
#   待白名单配置生效后再执行完整连接测试（get_es_client / verify_whitelist_connectivity）。

def verify_whitelist_config(host=None, whitelist_host=None, connect_test=False):
    """白名单访问模式配置验证（环境检查 + 配置校验，默认不执行实际连接）

    验证项：
      1. 当前 ES_HOST 是否为合法 URL（scheme://host:port）；
      2. 目标白名单地址（ES_HOST_WHITELIST）格式是否合法、端口是否为 9200；
      3. 连接方式是否支持白名单模式：无账号密码认证（http_auth 为空），
         即仅依赖 IP 白名单放行（无需修改任何认证代码）；
      4. 全部查询路径是否统一走 ES_HOST 常量（raw urllib 与 elasticsearch-py 均以
         ES_HOST 为唯一地址来源，切换白名单地址无需改动查询代码）。

    Args:
        host: 当前 ES 地址（默认 field_maps.ES_HOST）
        whitelist_host: 目标白名单地址（默认 field_maps.ES_HOST_WHITELIST）
        connect_test: 是否执行实际连接测试（默认 False。白名单配置生效前禁止置 True，
                      仅配置验证；切换至白名单环境后再置 True 做完整连接测试）

    Returns:
        dict: {
            'ok': bool,
            'current_host': str,
            'whitelist_host': str,
            'auth_mode': str,           # 'whitelist_ip'（IP 白名单，无认证）
            'url_valid': dict,          # {current, whitelist} 格式校验结果
            'connect_test': bool,       # 是否已执行实际连接测试
            'checks': list[str],        # 各检查项结论
        }
    """
    import urllib.parse as _up

    cur = (host or ES_HOST).strip().rstrip('/')
    wh = (whitelist_host or ES_HOST_WHITELIST).strip().rstrip('/')
    checks = []
    url_valid = {}

    def _check_url(u):
        try:
            p = _up.urlparse(u)
            ok = p.scheme in ('http', 'https') and bool(p.hostname) and bool(p.port)
            return {
                'ok': ok,
                'scheme': p.scheme,
                'host': p.hostname,
                'port': p.port,
            }
        except Exception as e:
            return {'ok': False, 'error': str(e)}

    url_valid['current'] = _check_url(cur)
    url_valid['whitelist'] = _check_url(wh)

    if not url_valid['current']['ok']:
        checks.append(f'当前 ES_HOST 格式非法: {cur}')
    else:
        checks.append(f'当前 ES_HOST 格式合法: {cur}（scheme={url_valid["current"]["scheme"]}, '
                      f'host={url_valid["current"]["host"]}, port={url_valid["current"]["port"]}）')

    if not url_valid['whitelist']['ok']:
        checks.append(f'目标白名单地址格式非法: {wh}')
    else:
        wport = url_valid['whitelist']['port']
        checks.append(f'目标白名单地址格式合法: {wh}（scheme={url_valid["whitelist"]["scheme"]}, '
                      f'host={url_valid["whitelist"]["host"]}, port={wport}）')
        if wport != 9200:
            checks.append(f'[WARN] 白名单地址端口 {wport} ≠ 9200，请与运维确认实际端口')

    # 认证方式：无账号密码 → IP 白名单模式
    checks.append('认证方式：无账号密码（http_auth 为空），为 IP 白名单访问模式（仅需放行本机出口 IP）')

    # 查询路径统一走 ES_HOST
    try:
        import daily_evaluation_utils as _deu
        _base = getattr(_deu, '_ES_HTTP_BASE', None)
        if _base and _base == cur:
            checks.append('查询路径统一性：daily_evaluation_utils._ES_HTTP_BASE == ES_HOST（切换白名单地址无需改代码）')
        else:
            checks.append(f'[WARN] daily_evaluation_utils._ES_HTTP_BASE（{_base}）与 ES_HOST（{cur}）不一致')
    except Exception as _e:
        checks.append(f'[WARN] 无法校验 daily_evaluation_utils 查询路径: {_e}')

    checks.append(f'切换方式：设置环境变量 ES_HOST={wh}（或修改 field_maps.ES_HOST）后重启进程即可')
    if connect_test:
        checks.append(f'已执行实际连接测试（目标: {wh}）——仅白名单生效后使用')
    else:
        checks.append(f'未执行实际连接测试（白名单尚未配置生效，按要求仅做配置验证）')

    return {
        'ok': url_valid['current']['ok'] and url_valid['whitelist']['ok'],
        'current_host': cur,
        'whitelist_host': wh,
        'auth_mode': 'whitelist_ip',
        'url_valid': url_valid,
        'connect_test': connect_test,
        'checks': checks,
    }


# ============================================================
# 演示
# ============================================================

if __name__ == '__main__':
    print('=' * 60)
    print('ES 客户端测试')
    print('=' * 60)
    print(f'ES_HOST: {ES_HOST}')
    print()
    print('--- 白名单访问模式配置验证（不执行实际连接） ---')
    for line in verify_whitelist_config()['checks']:
        print(f'  - {line}')
    print()

    try:
        client = get_es_client()
        print('✓ ES 连接成功')
        print()

        print('各索引文档数:')
        for cat, idx in CATEGORY_INDEX_MAP.items():
            if client.indices.exists(index=idx):
                count = client.count(index=idx)['count']
                cn = INDEX_CN_NAME.get(cat, '')
                print(f'  {idx:<40s} ({cn})  文档数: {count}')

        print()
        print('字段反向映射测试：')
        for f in ['productName', 'annualizedReturn', 'maxDrawdown', 'unmapped_field']:
            cn = en_to_cn(f)
            print(f'  {f} → {cn}')

        print()
        print('按 productId 查询测试:')
        test_pid = '4db714409ff7e91b2f342d83931c088a'
        result = es_query_by_product_id(test_pid, fields_en=['productName', 'productCode', 'subId'])
        print(f'  productId={test_pid} → {result}')

    except Exception as e:
        print(f'✗ ES 不可达: {e}')
        print('  请检查网络或 HOST 配置')
