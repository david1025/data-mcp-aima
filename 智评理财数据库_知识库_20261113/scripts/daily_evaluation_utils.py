#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
daily_evaluation_utils - 每日评价结果业务主题 - 数据访问层

版本: v1.6.1
最后更新: 2026-10-10（中文名来源说明随最新人工字段清单同步）
创建日期: 2026-08-11

用途:
    提供从 Elasticsearch 评价数据库高效读取每日评价结果数据的方法。
    核心 API:
      - query_latest_daily_evaluation()  : 导出当前最新评价结果（全量）
      - query_by_sub_ids()               : 按 subId 列表查询（精确筛选）
      - query_by_org()                   : 按发行机构筛选
      - merge_categories()               : 跨目录合并（多索引 join）
      - normalize_field_units()          : 单位归一化（ES % / 100 → 小数）

数据源:
    Elasticsearch 7.17 @ http://172.17.83.197:9200
    索引家族: evaluates / evaluates_performance / evaluates_asset / ...

性能优化策略:
    1. 使用 _pit / search_after 分页（替代 scroll，避免大结果集内存爆炸）
    2. 批量查询 terms + raw urllib（避开 elasticsearch-py 大批量 _source 截断 bug）
    3. 多目录数据并行拉取（按 subId 集合一次 terms 拉取）
    4. 字段白名单（_source 过滤），减少网络传输
"""

__version__ = '1.6.1'

import importlib.util
import os
import sys
import json
import urllib.request
from typing import Dict, List, Optional, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed

# kb_path 统一路径引导
try:
    import kb_path  # noqa: F401
except ImportError:
    _KB_PATH = os.path.join(os.path.dirname(__file__), 'kb_path.py')
    if os.path.exists(_KB_PATH):
        import importlib.util
        _spec = importlib.util.spec_from_file_location('kb_path', _KB_PATH)
        if _spec and _spec.loader:
            _mod = importlib.util.module_from_spec(_spec)
            sys.modules.setdefault('kb_path', _mod)
            _spec.loader.exec_module(_mod)

from es_client import (
    get_es_client, ES_HOST, CATEGORY_INDEX_MAP, INDEX_PREFIX,
    _resolve_index_name, load_field_mapping_from_index, en_to_cn,
)
from daily_evaluation_fields import (
    CATEGORY_FIELD_MAP, DEFAULT_CATEGORIES,
    PRIMARY_KEYS, PERCENT_FIELDS_ES, normalize_es_percent,
    CATEGORY_CN_NAME, get_category_field_count,
    MAIN_FIELDS, MAIN_ES_FIELDS, MYSQL_BASIC_FIELDS,
    SCORE_FIELDS, SCORE_CATEGORY_MAP,
    is_score_field, round_score_value,
    is_beat_rate_field, is_beat_rate_cn_column,
    _BEAT_RATE_CN_SUFFIX,
)


# ============================================================
# 扩展主键（含回退关联标记）
# ============================================================

# product_id 也作为一级回退关联键
FALLBACK_PRIMARY_KEYS = ('productId',)


# ============================================================
# 常量
# ============================================================

# 默认 ES 端口（raw urllib 使用）
# ES 访问基础地址：统一取 field_maps.ES_HOST（支持环境变量覆盖，白名单模式切换无需改代码）
_ES_HTTP_BASE = ES_HOST

# 批量查询子产品ID 批次大小（参考 es_client v3.1 经验值）
DEFAULT_BATCH_SIZE = 500

# 单次 search 请求最大返回（防止单 subId 多条记录时截断）
DEFAULT_SIZE_PER_SUBID = 5

# search_after 单次请求大小
SEARCH_AFTER_PAGE_SIZE = 1000

# 跨目录并行查询的最大线程数（避免 ES 过载）
MAX_PARALLEL_CATEGORIES = 4


# ============================================================
# 自定义异常
# ============================================================

class DailyEvaluationError(Exception):
    """每日评价结果业务主题基础异常"""
    pass


class ESQueryError(DailyEvaluationError):
    """ES 查询失败"""
    pass


class EmptyResultError(DailyEvaluationError):
    """查询结果为空"""
    pass


# ============================================================
# 工具函数
# ============================================================

def _raw_search(index, body, timeout=120):
    """通过 raw urllib 调用 ES _search（避开 elasticsearch-py 大批量 bug）

    Args:
        index: 索引名
        body: 查询体 dict
        timeout: 超时秒数

    Returns:
        dict: ES 响应

    Raises:
        ESQueryError: 查询失败
    """
    req = urllib.request.Request(
        f'{_ES_HTTP_BASE}/{index}/_search',
        data=json.dumps(body).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        raise ESQueryError(f'ES raw_search 失败: index={index}, err={e}') from e


def _is_real_hit(hit, min_fields=3):
    """过滤 ES 7.x terms 查询的"假 hit"（仅 {subId, productId} 两条字段）

    Args:
        hit: ES hit 字典
        min_fields: 至少需要多少字段才算"真 hit"

    Returns:
        bool: 是否为真 hit
    """
    return len(hit.get('_source', {})) >= min_fields


def _build_main_source_whitelist() -> list:
    """构造主索引 _source 白名单（v1.1 修复，错误分析报告问题 3/6）

    - 以 MAIN_FIELDS 为唯一权威字段清单（29 个业务字段 + 主键）
    - productStatus 同时作为 term 过滤字段，已在 MAIN_FIELDS 中，无需额外补充
    - 保证"字段白名单机制"真正落地：主索引查询按 MAIN_FIELDS 请求字段，
      不再硬编码 `['productId', 'subId', 'productStatus']` 3 字段
    """
    seen = []
    for f in MAIN_FIELDS:
        if f not in seen:
            seen.append(f)
    return seen


def _filter_source_by_whitelist(source: dict, fields_en: Optional[Iterable[str]]) -> dict:
    """应用层字段白名单裁剪（v1.1 修复，错误分析报告问题 3/5c）

    背景：ES 7.x 对 text 字段 `_source` 白名单有截断 bug（仅返回 subId+productId），
    因此查询统一 `_source=True` 全量返回，再在**应用层**按字段白名单裁剪。
    这样既规避 ES bug，又保证概览"字段数量"与实际输出列一致。

    Args:
        source: ES hit 的 _source 字典
        fields_en: 白名单字段列表；None 表示不裁剪（全量保留）

    Returns:
        裁剪后的 source 字典（始终保留 PRIMARY_KEYS 中存在的键，供跨目录 join）
    """
    if not fields_en:
        return source
    keep = set(fields_en) | set(PRIMARY_KEYS)
    return {k: v for k, v in source.items() if k in keep}


# ============================================================
# 核心 API: 全量最新评价结果导出
# ============================================================

def query_latest_daily_evaluation(
    categories: Optional[List[str]] = None,
    fields_en: Optional[List[str]] = None,
    product_status: Optional[str] = '存续',
    institution_type: Optional[str] = None,
    page_size: int = SEARCH_AFTER_PAGE_SIZE,
    max_results: Optional[int] = None,
    client=None,
) -> Dict[str, List[dict]]:
    """导出当前最新评价结果（全量场景）

    按 user 选择的目录，**并行**拉取所有 sub_product 主键和对应评价字段，
    不需要日期限制（按用户确认：ES 每日全删全入，"最新"= 当前快照）。

    Args:
        categories: 用户选取的目录列表，None = 使用 DEFAULT_CATEGORIES
        fields_en: 自定义英文字段列表，None = 按 categories 自动推导
        product_status: 产品状态过滤（如 '存续'），None = 不过滤
        institution_type: 机构类型过滤（如 '国有行理财子'），None = 不过滤
        page_size: search_after 分页大小
        max_results: 最大结果数（用于测试或限流），None = 全量
        client: ES 客户端

    Returns:
        Dict[category, List[hit]]: {目录: 命中列表}
            每个 hit 形如 {'_source': {...}, '_id': '...'}
    """
    if categories is None:
        categories = list(DEFAULT_CATEGORIES)
    if not categories:
        raise DailyEvaluationError('至少需要选择一个目录')

    # 主键目录必须存在（其他目录按 subId 关联）
    if 'main' not in categories:
        categories = ['main'] + categories

    # 拉取主索引所有 sub_id（必须含 productId 以支持回退关联）
    main_filter = []
    if product_status:
        main_filter.append({'term': {'productStatus': product_status}})
    if institution_type:
        main_filter.append({'term': {'institutionType': institution_type}})

    # v1.1 修复（错误分析报告问题 3/6）：主索引 _source 白名单改为 MAIN_FIELDS，
    # 使"基础信息目录"业务字段（产品名称/发行机构/成立日期/同类产品类型等）真正进入查询结果，
    # 不再仅拉取 sub_id 集合（此前 24 个基础信息字段全部缺失）。
    main_source = _build_main_source_whitelist()
    main_query = {
        'query': {'bool': {'filter': main_filter}} if main_filter else {'match_all': {}},
        'size': page_size,
        # 主索引 _source 白名单 = MAIN_FIELDS（含 productStatus，同时作为 term 过滤字段）
        '_source': main_source,
        'sort': [{'subId': 'asc'}],
    }

    main_hits = _search_after_paginate(
        CATEGORY_INDEX_MAP['main'], main_query, max_results=max_results,
    )

    if not main_hits:
        return {cat: [] for cat in categories}

    # 收集 sub_id 与 product_id 列表（用于回退关联）
    sub_ids = []
    product_ids = set()
    for h in main_hits:
        src = h.get('_source', {})
        sid = src.get('subId')
        pid = src.get('productId')
        if sid:
            sub_ids.append(sid)
        if pid:
            product_ids.add(pid)

    result = {'main': main_hits}
    other_cats = [c for c in categories if c != 'main']

    if sub_ids and other_cats:
        # 并行拉取其他目录（两阶段：sub_id 优先 + product_id 回退）
        # v1.1 修复（错误分析报告问题 3/5c）：字段白名单机制落地——
        # 每个目录按 CATEGORY_FIELD_MAP 白名单传入 fields_en，应用层裁剪，
        # 使"总字段数"统计与实际输出列一致（不再输出索引全量字段）
        with ThreadPoolExecutor(max_workers=MAX_PARALLEL_CATEGORIES) as pool:
            futures = {
                pool.submit(
                    query_by_sub_ids_with_product_fallback,
                    sub_ids=sub_ids,
                    product_ids=list(product_ids),
                    category=cat,
                    fields_en=fields_en if fields_en else list(CATEGORY_FIELD_MAP.get(cat, [])),
                    batch_size=DEFAULT_BATCH_SIZE,
                    client=client,
                ): cat
                for cat in other_cats
            }
            for fut in as_completed(futures):
                cat = futures[fut]
                try:
                    # query_by_sub_ids_with_product_fallback 返回 Dict[sub_id, hit]
                    # 转为 List[hit]，并保留 __join_mode 信息
                    sub_id_to_hit = fut.result()
                    result[cat] = list(sub_id_to_hit.values())
                except Exception as e:
                    # 单目录失败不阻塞其他目录，返回空列表并记录
                    sys.stderr.write(f'[WARN] 目录 {cat} 查询失败: {e}\n')
                    result[cat] = []

    return result


def _search_after_paginate(index, query, max_results=None):
    """使用 search_after 替代 scroll，分页拉取所有命中

    Args:
        index: 索引名
        query: 查询体（需含 sort 字段）
        max_results: 最大结果数限制

    Returns:
        List[hit]
    """
    all_hits = []
    search_after = None

    while True:
        body = dict(query)
        if search_after is not None:
            body['search_after'] = search_after

        try:
            resp = _raw_search(index, body)
        except ESQueryError as e:
            sys.stderr.write(f'[WARN] search_after 失败: {e}\n')
            break

        hits = resp.get('hits', {}).get('hits', [])
        if not hits:
            break

        all_hits.extend(h for h in hits if _is_real_hit(h))

        if max_results and len(all_hits) >= max_results:
            all_hits = all_hits[:max_results]
            break

        # 取最后一条的 sort 值作为下次的 search_after
        last_sort = hits[-1].get('sort')
        if not last_sort:
            break
        search_after = last_sort

    return all_hits


# ============================================================
# 核心 API: 按 subId 列表查询（精确筛选）
# ============================================================

def query_by_sub_ids(
    sub_ids: Iterable[str],
    category: str = 'main',
    fields_en: Optional[List[str]] = None,
    batch_size: int = DEFAULT_BATCH_SIZE,
    client=None,
    logger=None,
) -> List[dict]:
    """批量按 subId 列表查询某目录数据

    v1.5 优化（2026-08-21，ES 查询慢问题）：
      - 字段白名单改用 ES 端 `_source` includes（白名单主机 ES 8.19 实测无
        ES 7.x 的 text 字段截断 bug），避免 `_source=True` 全量返回
        （peer 索引 864 字段/文档 → 仅返回请求字段，传输量降约 40 倍）；
      - 分批查询逐批输出进度日志（logger），便于观察执行进度。

    Args:
        sub_ids: subId 列表
        category: 索引目录短名（'main'/'score'/...）
        fields_en: 要返回的字段列表，None = 全字段
        batch_size: 每批查询的 subId 数（默认 500，单次不超过该上限）
        client: ES 客户端（仅用于 ping 验证，可选）
        logger: 日志对象（可选，提供时逐批输出进度）

    Returns:
        List[hit]: ES hit 列表
    """
    sub_ids = list(sub_ids)
    if not sub_ids:
        return []

    index = _resolve_index_name(category)

    all_hits = []
    total = len(sub_ids)
    total_batches = (total + batch_size - 1) // batch_size
    for i in range(0, total, batch_size):
        batch = sub_ids[i:i + batch_size]
        body = {
            'query': {'terms': {'subId': batch}},
            'size': min(len(batch) * DEFAULT_SIZE_PER_SUBID, 10000),
            'track_total_hits': True,
        }
        # v1.5：ES 端 _source includes 白名单（白名单主机 ES 8.19 已验证可用）
        if fields_en:
            _incl = [f for f in fields_en if f not in PRIMARY_KEYS]
            body['_source'] = {'includes': list(PRIMARY_KEYS) + _incl}
        else:
            body['_source'] = True

        if logger:
            logger.info(
                f'[每日评价结果] ES {index} 查询第 {i // batch_size + 1}/{total_batches} 批，'
                f'{len(batch)} 个 subId（已查 {min(i + len(batch), total)}/{total}）'
            )

        try:
            resp = _raw_search(index, body)
        except ESQueryError:
            raise

        hits = resp.get('hits', {}).get('hits', [])
        for h in hits:
            if not _is_real_hit(h):
                continue
            # v1.1 修复（错误分析报告问题 3/5c）：应用层按字段白名单裁剪
            if fields_en:
                h['_source'] = _filter_source_by_whitelist(h.get('_source', {}), fields_en)
            all_hits.append(h)

    return all_hits


# ============================================================
# 核心 API: 按 productId 列表查询（回退关联用）
# ============================================================

def query_by_product_ids(
    product_ids: Iterable[str],
    category: str = 'main',
    fields_en: Optional[List[str]] = None,
    batch_size: int = DEFAULT_BATCH_SIZE,
    client=None,
    logger=None,
) -> List[dict]:
    """批量按 productId 列表查询某目录数据（回退关联使用）

    与 query_by_sub_ids 的区别：
      - 查询字段：productId（母产品ID）
      - 用于 sub_id 在某目录中查不到时的回退关联
      - v1.5：同样支持 _source includes 白名单 + 分批进度日志（同 query_by_sub_ids）

    注意：productId 可能匹配到多条 subId 记录（同母产品多份额），
    调用方需根据需要去重。

    Args:
        product_ids: productId 列表
        category: 索引目录短名
        fields_en: 要返回的字段列表
        batch_size: 每批查询的 productId 数
        client: ES 客户端
        logger: 日志对象（可选，提供时逐批输出进度）

    Returns:
        List[hit]: ES hit 列表
    """
    product_ids = list(product_ids or [])
    if not product_ids:
        return []

    index = _resolve_index_name(category)

    all_hits = []
    total = len(product_ids)
    total_batches = (total + batch_size - 1) // batch_size
    for i in range(0, total, batch_size):
        batch = product_ids[i:i + batch_size]
        body = {
            'query': {'terms': {'productId': batch}},
            'size': min(len(batch) * DEFAULT_SIZE_PER_SUBID, 10000),
            'track_total_hits': True,
        }
        # v1.5：ES 端 _source includes 白名单（白名单主机 ES 8.19 已验证可用）
        if fields_en:
            _incl = [f for f in fields_en if f not in PRIMARY_KEYS]
            body['_source'] = {'includes': list(PRIMARY_KEYS) + _incl}
        else:
            body['_source'] = True

        if logger:
            logger.info(
                f'[每日评价结果] ES {index} 查询第 {i // batch_size + 1}/{total_batches} 批，'
                f'{len(batch)} 个 productId（已查 {min(i + len(batch), total)}/{total}）'
            )

        try:
            resp = _raw_search(index, body)
        except ESQueryError:
            raise

        hits = resp.get('hits', {}).get('hits', [])
        for h in hits:
            if not _is_real_hit(h):
                continue
            # v1.1 修复（错误分析报告问题 3/5c）：应用层按字段白名单裁剪
            if fields_en:
                h['_source'] = _filter_source_by_whitelist(h.get('_source', {}), fields_en)
            all_hits.append(h)

    return all_hits


def query_by_sub_ids_with_product_fallback(
    sub_ids: Iterable[str],
    product_ids: Iterable[str],
    category: str = 'main',
    fields_en: Optional[List[str]] = None,
    batch_size: int = DEFAULT_BATCH_SIZE,
    client=None,
) -> Dict[str, dict]:
    """按 subId 优先 + productId 回退的两阶段查询

    两阶段策略：
      阶段1：用 sub_id 列表 terms 查询
      阶段2：找出 sub_id 在阶段1中**未匹配**的索引（孤儿 sub_id），
             用这些孤儿子产品对应的 product_id 列表回退查询

    Args:
        sub_ids: subId 列表（必填，第一阶段）
        product_ids: product_id 列表（必填，第二阶段）
        category: 索引目录短名
        fields_en: 要返回的字段列表
        batch_size: 每批查询数
        client: ES 客户端

    Returns:
        Dict[sub_id, hit]: 合并后的 {sub_id: hit} 映射
            每个 hit 已含 _source，且 _source 中含 '__join_mode' 字段：
              - 'sub_id':   sub_id 直接命中
              - 'product_id': product_id 回退命中
              - 'none':     两阶段都未命中（孤儿）

    性能说明：
      - 第一阶段失败才会触发第二阶段（节省 95%+ 场景的查询成本）
      - 当某 product_id 匹配多个 subId 记录时，记录会被多次返回，
        调用方在 merge_categories 中按 main 目录优先级去重
    """
    sub_ids = list(sub_ids or [])
    product_ids = list(product_ids or [])
    result = {}

    if not sub_ids and not product_ids:
        return result

    # 阶段 1: sub_id 直接查询
    matched_sub_ids = set()
    if sub_ids:
        sub_hits = query_by_sub_ids(
            sub_ids=sub_ids,
            category=category,
            fields_en=fields_en,
            batch_size=batch_size,
            client=client,
        )
        for hit in sub_hits:
            src = dict(hit.get('_source', {}))
            sid = src.get('subId')
            if not sid:
                continue
            # 同一 subId 可能匹配多条，取第一条
            if sid not in result:
                src['__join_mode'] = 'sub_id'
                result[sid] = {'_source': src, '_id': hit.get('_id')}
                matched_sub_ids.add(sid)

    # 阶段 2: product_id 回退查询
    orphan_sub_ids = set(sub_ids) - matched_sub_ids
    if orphan_sub_ids and product_ids:
        # 只回退查询孤儿 sub_id 对应的 product_id
        # 注：调用方传入的 product_ids 应该是所有 sub_ids 对应的 product_id 集合
        # 这里为了简化，用全部 product_ids（ES terms 会快速过滤）
        prod_hits = query_by_product_ids(
            product_ids=product_ids,
            category=category,
            fields_en=fields_en,
            batch_size=batch_size,
            client=client,
        )
        for hit in prod_hits:
            src = dict(hit.get('_source', {}))
            sid = src.get('subId')
            if not sid:
                continue
            # 仅对孤儿 sub_id 做回退（已通过 sub_id 命中的不再覆盖）
            if sid in orphan_sub_ids and sid not in result:
                src['__join_mode'] = 'product_id'
                result[sid] = {'_source': src, '_id': hit.get('_id')}

    # 标记真正孤儿（两阶段都未命中）
    for sid in sub_ids:
        if sid not in result:
            result[sid] = {'_source': {'subId': sid, '__join_mode': 'none'}}

    return result


# ============================================================
# 核心 API: 按发行机构查询
# ============================================================

def query_by_org(
    issuing_institution: Optional[str] = None,
    institution_type: Optional[str] = None,
    category: str = 'main',
    fields_en: Optional[List[str]] = None,
    max_results: Optional[int] = None,
    client=None,
) -> List[dict]:
    """按发行机构 / 机构类型筛选（仅在主索引生效）

    Args:
        issuing_institution: 发行机构名称（精确匹配）
        institution_type: 机构类型（如 '国有行理财子'）
        category: 目录
        fields_en: 字段白名单
        max_results: 最大结果数

    Returns:
        List[hit]
    """
    if category != 'main':
        raise DailyEvaluationError('按机构筛选仅支持主索引 main')

    filters = []
    if issuing_institution:
        filters.append({'term': {'issuingInstitution': issuing_institution}})
    if institution_type:
        filters.append({'term': {'institutionType': institution_type}})

    query = {
        'query': {'bool': {'filter': filters}} if filters else {'match_all': {}},
        'size': SEARCH_AFTER_PAGE_SIZE,
        '_source': fields_en if fields_en else True,
        'sort': [{'subId': 'asc'}],
    }

    return _search_after_paginate(
        _resolve_index_name(category), query, max_results=max_results,
    )


# ============================================================
# 跨目录合并（支持 subId → productId 回退关联）
# ============================================================

def merge_categories(category_results: Dict[str, List[dict]]) -> List[dict]:
    """将多目录查询结果按 subId 合并为单条记录

    **回退关联支持**（v1.1）：
      - 字段 `__join_mode` 由 `query_by_sub_ids_with_product_fallback` 写入
      - 优先级：'sub_id' > 'product_id' > 'none'
      - 同 subId 命中多条时，仅保留首个 __join_mode 优先级最高的记录

    Args:
        category_results: {category: [hit, ...]}，如 query_latest_daily_evaluation 的返回

    Returns:
        List[dict]: 每条记录的字段已合并，含关联模式标记
    """
    if not category_results:
        return []

    # 以 main 目录为基准（其他目录按 subId 拼接）
    main_hits = category_results.get('main', [])
    if not main_hits:
        return []

    # subId -> 合并后的 source
    merged_map = {}
    # subId -> 关联模式（用于后续记录到 final record）
    join_mode_map = {}

    # 关联模式优先级：sub_id > product_id > none
    _JOIN_PRIORITY = {'sub_id': 3, 'product_id': 2, 'none': 1, None: 0}

    # 先填充 main
    for hit in main_hits:
        src = dict(hit.get('_source', {}))
        sub_id = src.get('subId')
        if not sub_id:
            continue
        merged_map[sub_id] = src
        # main 目录的关联模式默认为 sub_id（main 是主索引）
        join_mode_map[sub_id] = 'sub_id'

    # 再合并其他目录（按关联优先级选择更好的记录）
    for cat, hits in category_results.items():
        if cat == 'main':
            continue
        for hit in hits:
            src = hit.get('_source', {})
            sub_id = src.get('subId')
            if not sub_id or sub_id not in merged_map:
                continue
            # 冲突检测：主键字段保留 main 目录的，其他字段直接合并
            # 同时记录关联模式（取最高优先级）
            current_mode = src.get('__join_mode')
            current_priority = _JOIN_PRIORITY.get(current_mode, 0)
            existing_priority = _JOIN_PRIORITY.get(join_mode_map.get(sub_id), 0)
            if current_priority > existing_priority:
                join_mode_map[sub_id] = current_mode or 'sub_id'

            for k, v in src.items():
                if k in PRIMARY_KEYS:
                    continue
                # 跳过关联模式标记字段（不写入数据列）
                if k == '__join_mode':
                    continue
                merged_map[sub_id][k] = v

    # 把关联模式写入每条记录（便于追溯）
    final_records = []
    for sub_id, record in merged_map.items():
        record['__join_mode'] = join_mode_map.get(sub_id, 'sub_id')
        final_records.append(record)

    return final_records


# ============================================================
# 单位归一化（应用层）
# ============================================================

def normalize_field_units(records: List[dict], categories: Optional[List[str]] = None) -> List[dict]:
    """对合并后的记录列表应用单位归一化（ES % / 100 → 小数）

    Args:
        records: 合并后的记录列表
        categories: 已选目录列表，用于按目录过滤归一化字段

    Returns:
        List[dict]: 单位归一化后的记录
    """
    if not records:
        return records

    for rec in records:
        for field_name in list(rec.keys()):
            if field_name in PRIMARY_KEYS:
                continue
            rec[field_name] = normalize_es_percent(rec.get(field_name), field_name)

    return records


def apply_score_rounding(records: List[dict]) -> List[dict]:
    """对评分字段统一四舍五入到两位小数（v1.1 修复，错误分析报告问题 5a）

    ES 字典 §6.2.3 约定 *Score 评分字段为"两位小数离散值"（0-100），
    但源数据实际为 14 位浮点（如 85.42321477419364）。导出前统一 round(2)，
    避免 Excel 展示长尾小数、下游评分比较受浮点尾数干扰。

    Args:
        records: 合并后的记录列表（字段名为英文）

    Returns:
        List[dict]: 评分值已 round 到两位小数的记录
    """
    if not records:
        return records

    for rec in records:
        for field_name in list(rec.keys()):
            if is_score_field(field_name):
                rec[field_name] = round_score_value(rec.get(field_name))

    return records


def normalize_beat_rates(records: List[dict], logger=None) -> List[dict]:
    """击败比率归一化：round(2) + 0-100 值域校验（**不做 ×100 缩放**）

    击败比率字段（ES 英文名含 beatRate、不含 beatRateScore 后缀，如
    `returnPredictionModelScore_peerBeatRate`）在 ES 端**已存储为 0-100 的百分数**
    （用户 2026-09-26 确认；连库抽样 min=0、max=100，>98% 取值 >1）。导出统一按以下规则处理：
      1. 值域校验：非空值应在 0-100（含 0/100 边界），越界值收集并 WARN 告警
         （越界 = 底层数据质量问题，暴露给用户知晓）；
      2. **仅 round(2)，不 ×100**（配合列名"（%）"后缀，值域即 0-100）。
         越界值按原值导出，导出后由 `R_DE_BEAT_RATE_RANGE`（0-100 检查，§4.9）在检查报告中捕获。

    历史：v1.6 曾按"ES 端存储 0-1 小数"的假设做 ×100，导致 0-100 的百分数被**二次放大**
    （如 28.84 → 2884.00），2026-09-26 修正为不缩放。

    调用顺序：应在 `apply_score_rounding` 之后（击败比率英文名不以 score 结尾，
    不受评分 round 影响）；中文化由调用方 `append_beat_rate_suffix` 追加"（%）"。

    Args:
        records: 合并后的记录列表（字段名为英文）
        logger: 日志对象（可选，越界告警输出）

    Returns:
        List[dict]: 击败比率值已 round(2) 的记录
    """
    if not records:
        return records

    _out_of_range = []  # (field_name, sub_id, value)
    for rec in records:
        for field_name in list(rec.keys()):
            if not is_beat_rate_field(field_name):
                continue
            val = rec.get(field_name)
            if val is None or val == '' or val == '--':
                continue
            try:
                num = float(val)
            except (ValueError, TypeError):
                # 非数值占位（如 '--'）保留原值，不转换
                continue
            if not (0.0 <= num <= 100.0):
                _out_of_range.append((field_name, rec.get('subId', ''), val))
            rec[field_name] = round(num, 2)

    if _out_of_range:
        _msg = '；'.join(f'{f}(subId={s})={v}' for f, s, v in _out_of_range[:10])
        if len(_out_of_range) > 10:
            _msg += f'；…共 {len(_out_of_range)} 条'
        _warn = (f'[每日评价结果] 击败比率原始值越界 0-100 范围（按原值导出，'
                 f'将由 R_DE_BEAT_RATE_RANGE 检查捕获）: {_msg}')
        if logger:
            logger.warn(_warn)
        else:
            sys.stderr.write(f'[WARN] {_warn}\n')

    return records


def append_beat_rate_suffix(records: List[dict]) -> List[dict]:
    """击败比率中文字段名追加"（%）"后缀（v1.6 新增，用户确认 2026-08-21）

    在 `rename_fields_to_cn` 之后调用：中文列名含"击败比率"/"跑赢比率"（且非
    "XX同类击败比率评分"）的列统一追加"（%）"，与 0-100 值域语义一致。

    Args:
        records: 字段名已中文化的记录列表

    Returns:
        List[dict]: 击败比率列名已追加"（%）"后缀的记录
    """
    if not records:
        return records

    renamed_records = []
    for rec in records:
        new_rec = {}
        for cn_name, value in rec.items():
            if is_beat_rate_cn_column(cn_name) and not cn_name.endswith(_BEAT_RATE_CN_SUFFIX):
                new_rec[f'{cn_name}{_BEAT_RATE_CN_SUFFIX}'] = value
            else:
                new_rec[cn_name] = value
        renamed_records.append(new_rec)

    return renamed_records


# ============================================================
# 字段重命名（英文 -> 中文）
# ============================================================

def rename_fields_to_cn(records: List[dict]) -> List[dict]:
    """将记录的字段名从英文改为中文（用于 Excel 列头）

    v1.6：中文化优先使用 `FIELD_CN`（es_field_business_map 从人工字段清单生成的全量中文名，
    本地加载不依赖 ES），未命中时回退 `es_client.en_to_cn`（动态索引/复合解析）。
    修复：`returnPredictionModelScore_peerBeatRate` 等 prediction 字段在 ES 不可达
    （fallback 模式）时也能正确中文化，保证击败比率"（%）"后缀与列序检查可用。

    Args:
        records: 记录列表

    Returns:
        List[dict]: 字段名已重命名
    """
    if not records:
        return records

    # v1.6：本地硬编码中文名映射（es_field_business_map，优先）
    try:
        from es_field_business_map import FIELD_CN as _FIELD_CN_LOCAL
    except Exception:
        _FIELD_CN_LOCAL = {}

    # 动态映射（一次性缓存，ES 可达时补充；失败静默回退）
    try:
        dyn_map = load_field_mapping_from_index()
    except Exception:
        dyn_map = {}

    # 主键字段固定中文化（field_maps.MANUAL_MAP 将 productId/subId 误标为 product_id/sub_id）
    _PRIMARY_CN = {'productId': '产品ID', 'subId': '子产品ID'}

    renamed_records = []
    for rec in records:
        new_rec = {}
        for en_name, value in rec.items():
            if en_name in _PRIMARY_CN:
                new_rec[_PRIMARY_CN[en_name]] = value
                continue
            # v1.6：FIELD_CN 硬编码优先（本地可靠），再回退 en_to_cn
            cn_name = _FIELD_CN_LOCAL.get(en_name) or en_to_cn(en_name, default=en_name)
            new_rec[cn_name] = value
        renamed_records.append(new_rec)

    return renamed_records


# ============================================================
# 便利函数：获取所有目录的统计摘要
# ============================================================

def get_categories_summary(categories: Optional[List[str]] = None):
    """获取目录统计摘要（用于概览页）

    Args:
        categories: 目录列表，None = 默认

    Returns:
        dict: {
            'categories': [(cat_short, cat_cn, field_count), ...],
            'total_fields': int,
        }
    """
    if categories is None:
        categories = list(DEFAULT_CATEGORIES)

    rows = []
    total = 0
    for cat in categories:
        if cat not in CATEGORY_CN_NAME:
            continue
        cn = CATEGORY_CN_NAME[cat]
        cnt = get_category_field_count(cat)
        rows.append({'short': cat, 'cn': cn, 'field_count': cnt})
        total += cnt
    return {'categories': rows, 'total_fields': total}


# ============================================================
# v1.2 新增：MySQL 主链路（二次问题分析报告问题 2/3/5/6）
#   业务规则："先从基础数据库导出全部相应产品，再与 ES 数据库结果进行匹配，
#   即使 ES 匹配结果为空也需保留该产品"
# ============================================================

def _resolve_org_ids(org_name=None, org_type=None, db=None):
    """解析机构 ID 列表（延迟导入 batch.task_router，避免循环依赖）

    Args:
        org_name: 机构名称（None=全市场）
        org_type: 机构类型（None=全市场）
        db: MySQL 连接

    Returns:
        list[int]: org_id 列表
    """
    try:
        from batch.task_router import resolve_org_ids
    except ImportError:
        _batch_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'batch')
        _task_router_file = os.path.join(_batch_dir, 'task_router.py')
        _task_router_spec = importlib.util.spec_from_file_location('task_router', _task_router_file)
        if _task_router_spec is None or _task_router_spec.loader is None:
            raise ImportError(f'无法加载 task_router: {_task_router_file}')
        _task_router_module = importlib.util.module_from_spec(_task_router_spec)
        sys.modules.setdefault('task_router', _task_router_module)
        _task_router_spec.loader.exec_module(_task_router_module)
        resolve_org_ids = _task_router_module.resolve_org_ids
    return resolve_org_ids(org_name, org_type, db=db)


def query_daily_evaluation_primary(
    target_date: str,
    org_name: Optional[str] = None,
    org_type: Optional[str] = None,
    survival_type: str = 'point',
    score_scope: str = 'all',
    index_fields: Optional[Dict[str, List[str]]] = None,
    max_results: Optional[int] = None,
    field_filters: Optional[dict] = None,
    sub_id_whitelist: Optional[List[str]] = None,  # v1.5.0 新增：指定产品 sub_id 白名单（范围下沉）
    db=None,
    logger=None,
) -> Dict[str, object]:
    """MySQL 主链路查询：基础库产品全集 + ES 评价匹配（v1.2 新增）

    流程：
      1. resolve_org_ids(机构范围) → org_ids（需求未限定机构 = 全市场 2712 家）
      2. mysql_query_basic_info(存续判定 point) → df_basic
         （产品实际成立日期/产品实际结束日期/实际募集情况说明 等 21 列中文）
      3. 用 sub_ids 查 ES evaluates → 同类产品类型/同类同期限产品类型（锚点）
      4. 用 sub_ids 查 ES evaluates_score → 评分（按 score_scope 裁剪）
      5. 未命中 ES 的产品保留（基础信息来自 MySQL，评分为空）

    Args:
        target_date: 统计日期（YYYY-MM-DD）
        org_name: 机构名称（None=全市场）
        org_type: 机构类型（None=全市场）
        survival_type: 存续模式（规范 20，默认 point 统计日期存续）
        score_scope: 评分结果范围（all/return/risk/comprehensive）
        index_fields: 额外索引字段（v1.3 修复，{索引短名: [字段英文名]}）。
                      None 时默认 main 锚点 + score 评分（v1.2 行为）；
                      提供后按索引分组查询，score 组仍受 score_scope 裁剪。
        max_results: 最大结果数（测试限流）
        field_filters: 业务字段值筛选（{中文字段名: [值列表]}），如
                       {'投资性质二级': ['纯固收类']}；None=不过滤（透传 mysql_query_basic_info）
        db: MySQL 连接（None 时自建）
        logger: 日志对象

    Returns:
        dict: {
            'df_basic': pd.DataFrame,     # MySQL 基础信息（中文列）
            'main_anchors': dict,         # sub_id -> 锚点字段（兼容保留）
            'score_hits': dict,           # sub_id -> 评分字段（兼容保留）
            'index_hits': dict,           # 索引短名 -> {sub_id: {字段英文名: 值}}（v1.3 新增，全量）
            'sub_ids': list,              # MySQL 存续产品 sub_id 全集
        }
    """
    import pandas as pd
    from query_engine import mysql_query_basic_info

    # 评分范围裁剪（index_fields 中的 score 组字段受 score_scope 约束）
    if score_scope and score_scope != 'all':
        score_fields = list(SCORE_CATEGORY_MAP.get(score_scope, []))
    else:
        score_fields = list(SCORE_FIELDS)

    # v1.3：按索引分组字段（index_fields 提供业务分类匹配的字段；score 组与 score_fields 求并集裁剪）
    index_fields = index_fields or {}
    if index_fields:
        _extra_score = [f for f in index_fields.get('score', []) if f in score_fields]
        if score_scope == 'all':
            _extra_score = index_fields.get('score', [])
        index_fields['score'] = _extra_score

    # Step 1: MySQL 连接 + 机构 ID
    own_db = False
    if db is None:
        import mydb_module as mm
        db = mm.CMyDb(dbname='lh_dc_wealth_investment')
        db.connect_db()
        own_db = True

    try:
        org_ids = _resolve_org_ids(org_name, org_type, db=db)
        if not org_ids:
            if logger:
                logger.warn('[每日评价结果] 机构范围未匹配到任何机构，返回空')
            return {'df_basic': pd.DataFrame(), 'main_anchors': {}, 'score_hits': {},
                    'sub_ids': []}
        if logger:
            logger.info(f'[每日评价结果] MySQL 机构范围: {len(org_ids)} 家机构')

        # Step 2: MySQL 基础信息（存续判定 + 业务字段筛选）
        _basic_kwargs = dict(
            fields_cn=[c for c in MYSQL_BASIC_FIELDS if c not in ('产品ID', '子产品ID')],
            survival_type=survival_type,
            product_dimension='sub',
            return_id_sets=True,
            field_filters=field_filters,
            logger=logger,
        )
        # v1.5.0：仅在指定产品白名单存在时附加 target_sub_ids，保持无白名单时的既有调用签名
        if sub_id_whitelist:
            _basic_kwargs['target_sub_ids'] = sub_id_whitelist
        df_basic, id_sets = mysql_query_basic_info(db, org_ids, target_date, **_basic_kwargs)
        if df_basic.empty:
            if logger:
                logger.warn('[每日评价结果] MySQL 存续产品为空（含业务字段筛选后为空）')
            return {'df_basic': df_basic, 'main_anchors': {}, 'score_hits': {}, 'sub_ids': []}

        sub_ids = list(id_sets['sub_ids'])
        # v1.5 优化：产品全集以 df_basic 为准（存续判定 + 业务字段筛选后），
        #   ES 匹配仅需覆盖过滤后的子产品，避免对非目标产品发起查询
        #   （本次场景：理财公司纯固收 96979 -> 48110，ES 查询量减半）
        if '子产品ID' in df_basic.columns:
            _keep = set(df_basic['子产品ID'].astype(str))
            sub_ids = [s for s in sub_ids if str(s) in _keep]
            if logger and len(sub_ids) < len(id_sets['sub_ids']):
                logger.info(
                    f'[每日评价结果] 业务字段筛选生效，ES 匹配范围收敛: '
                    f'{len(id_sets["sub_ids"])} -> {len(sub_ids)}'
                )
        if max_results:
            sub_ids = sub_ids[:max_results]
            _mask = df_basic['子产品ID'].isin(sub_ids)
            df_basic = df_basic[_mask].copy()
        if logger:
            logger.info(f'[每日评价结果] MySQL 存续产品全集: {len(sub_ids)} 个')

        # Step 3: ES main 索引（锚点 + 业务分类匹配的 main 预测字段，v1.3 修复）
        main_fields = list(MAIN_ES_FIELDS)
        for _f in (index_fields.get('main') or []):
            if _f not in main_fields:
                main_fields.append(_f)
        main_anchors = {}
        if sub_ids and main_fields:
            anchor_hits = query_by_sub_ids(
                sub_ids=sub_ids, category='main',
                fields_en=list(main_fields),
                batch_size=DEFAULT_BATCH_SIZE,
                logger=logger,
            )
            for h in anchor_hits:
                src = h.get('_source', {})
                sid = src.get('subId')
                if sid:
                    main_anchors[sid] = {
                        k: src.get(k) for k in main_fields
                    }
            if logger:
                logger.info(f'[每日评价结果] ES main 命中: {len(main_anchors)}/{len(sub_ids)}')

        # Step 4: 各索引字段查询（index_hits 统一收集，v1.3 修复）
        #   v1.5 优化：非 main 索引并行查询（ThreadPoolExecutor），缩短 ES 匹配耗时
        index_hits = {'main': main_anchors}
        score_hits = {}
        _query_indexes = {k: v for k, v in (index_fields or {}).items() if k != 'main'}
        # v1.2 兼容：未提供 index_fields 时仍查询 v1.2 的 score 精选字段
        if not index_fields and score_fields:
            _query_indexes['score'] = score_fields
        _todo = {k: v for k, v in _query_indexes.items() if v}

        def _query_one_index(_idx, _fields):
            _hits = {}
            if sub_ids:
                _raw = query_by_sub_ids(
                    sub_ids=sub_ids, category=_idx,
                    fields_en=list(_fields),
                    batch_size=DEFAULT_BATCH_SIZE,
                    logger=logger,
                )
                for h in _raw:
                    src = h.get('_source', {})
                    sid = src.get('subId')
                    if sid:
                        _hits[sid] = {k: src.get(k) for k in _fields}
                if logger:
                    logger.info(f'[每日评价结果] ES {_idx} 命中: {len(_hits)}/{len(sub_ids)}')
            return _idx, _hits

        if len(_todo) > 1:
            with ThreadPoolExecutor(
                max_workers=min(MAX_PARALLEL_CATEGORIES, len(_todo))
            ) as _pool:
                _futs = {
                    _pool.submit(_query_one_index, _idx, _fields): _idx
                    for _idx, _fields in _todo.items()
                }
                for _fut in as_completed(_futs):
                    _idx, _hits = _fut.result()
                    index_hits[_idx] = _hits
                    if _idx == 'score':
                        score_hits = _hits
        else:
            for _idx, _fields in _todo.items():
                _done_idx, _hits = _query_one_index(_idx, _fields)
                index_hits[_done_idx] = _hits
                if _done_idx == 'score':
                    score_hits = _hits

        return {
            'df_basic': df_basic,
            'main_anchors': main_anchors,
            'score_hits': score_hits,
            'index_hits': index_hits,
            'sub_ids': sub_ids,
        }
    finally:
        if own_db:
            try:
                db.condb.close()
            except Exception:
                pass


def merge_with_mysql_primary(result: Dict[str, object]) -> List[dict]:
    """以 MySQL 基础信息为基准合并 ES 锚点与评分（v1.2 新增）

    每行 = 一个 MySQL 存续子产品：
      - 基础字段：来自 df_basic（中文列名，原样保留）
      - 同类产品类型/同类同期限产品类型：来自 ES main 锚点（未命中为空）
      - 评分：来自 ES score（未命中为空，产品仍保留）

    Args:
        result: query_daily_evaluation_primary 返回

    Returns:
        List[dict]: 每条记录含 中文基础列 + 各 ES 索引命中字段（英文名）
    """
    import pandas as pd

    df_basic = result.get('df_basic')
    main_anchors = result.get('main_anchors', {})
    score_hits = result.get('score_hits', {})
    index_hits = result.get('index_hits')

    if df_basic is None or df_basic.empty:
        return []

    # v1.3：统一用 index_hits 合并（含 main/score/prediction/performance 等索引）；
    #   无 index_hits（旧调用）时回退 main_anchors + score_hits
    if index_hits is None:
        index_hits = {}
        if main_anchors:
            index_hits['main'] = main_anchors
        if score_hits:
            index_hits['score'] = score_hits

    records = []
    sub_id_col = '子产品ID' if '子产品ID' in df_basic.columns else 'sub_id'
    for _idx, row in df_basic.iterrows():
        rec = {}
        for c in df_basic.columns:
            rec[c] = row[c]
        sid = row.get(sub_id_col)
        if sid:
            for _idx_hits in index_hits.values():
                rec.update(_idx_hits.get(sid, {}))
        records.append(rec)

    # MySQL 优先规范：同义字段冲突时以 MySQL 为准（如 最短持有期限（天）↔ investmentCycleDays）。
    #   ES 同义字段值归并到对应 MySQL 中文列（MySQL 空时回填），并剔除 ES 同义字段列，避免导出重复/冲突列。
    from db_field_priority_registry import apply_mysql_priority_to_records
    records = apply_mysql_priority_to_records(records)
    return records
