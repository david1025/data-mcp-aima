#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
report_es_fetcher - 单产品评价报告 - ES 评价数据抓取
version: v1.0

用途:
  按 产品 sub_id（优先）+ product_id（回退）从 ES 评价库抓取单产品的
  main/score/performance/peer/prediction 各目录字段，合并为一条记录。

  复用 daily_evaluation_utils.query_by_sub_ids / query_by_product_ids，
  不改动其逻辑。
"""

__version__ = '1.0.0'

import sys

from daily_evaluation_utils import (
    query_by_sub_ids,
    query_by_product_ids,
)
from daily_evaluation_fields import (
    MAIN_ES_FIELDS,
    SCORE_FIELDS,
    PERFORMANCE_FIELDS_TEMPLATE,
    PEER_FIELDS_TEMPLATE,
    PREDICTION_FIELDS,
)

# 收益/风险表现 period（用于补充 peer 中位数与下行波动率抓取）
_REPORT_PERIODS = ['7d', '1m', '3m', '6m', '1y', 'ytd', 'sinceInception']

# 补充抓取：业绩表现里的下行波动率（若存在）
_EXTRA_PERF_FIELDS = []
for p in _REPORT_PERIODS:
    _EXTRA_PERF_FIELDS += [f'{p}_downsideVolatility', f'{p}_downwardVolatility']

# 补充抓取：同类对比各期字段（peer 索引存在：中位数/击败比率/排名）
_EXTRA_PEER_FIELDS = []
for p in _REPORT_PERIODS:
    _EXTRA_PEER_FIELDS += [
        f'{p}_annualizedReturn_peer_median',
        f'{p}_annualizedReturn_peer_beatRate',
        f'{p}_annualizedReturn_peer_rank',
    ]

# 主索引评分/分档字段（evaluates）：模型评分/一级分档/二级分档
MAIN_SCORE_TIER_FIELDS = [
    'returnPredictionModelScore', 'returnPredictionTier1', 'returnPredictionTier2',
    'riskPredictionModelScore', 'riskPredictionTier1', 'riskPredictionTier2',
    'comprehensivePredictionModelScore', 'comprehensivePredictionTier1', 'comprehensivePredictionTier2',
]

# 各目录待抓取英文字段
CAT_FIELDS = {
    'main': list(MAIN_ES_FIELDS) + MAIN_SCORE_TIER_FIELDS,
    'score': list(SCORE_FIELDS),
    'performance': list(PERFORMANCE_FIELDS_TEMPLATE) + _EXTRA_PERF_FIELDS,
    'peer': list(PEER_FIELDS_TEMPLATE) + _EXTRA_PEER_FIELDS,
    'prediction': list(PREDICTION_FIELDS),
}


def _pick_hit(hits, sub_id=None):
    """从 hit 列表中优先取指定 sub_id 的记录，否则取第一条"""
    if not hits:
        return None
    for h in hits:
        if sub_id and h.get('_source', {}).get('subId') == sub_id:
            return h
    return hits[0]


def fetch_es_evaluation(sub_id, product_id=None, client=None, logger=None) -> dict:
    """抓取单产品的 ES 评价数据，返回字段合并后的字典（英文字段名）。

    Args:
        sub_id: 子产品（份额）ID
        product_id: 母产品 ID（用于 sub_id 未命中时的回退）
        client: ES 客户端（可选，透传）
        logger: 日志对象（可选）

    Returns:
        dict: {字段英文名: 值}，另含 '__join_mode'('sub_id'/'product_id'/'none')
    """
    merged = {}
    join_mode = 'sub_id'

    for cat, fields in CAT_FIELDS.items():
        if not fields:
            continue
        try:
            hits = query_by_sub_ids(sub_ids=[sub_id], category=cat, fields_en=list(fields), client=client)
        except Exception as e:
            if logger:
                logger.warn(f'[评价报告] ES 目录 {cat} 查询失败: {e}')
            else:
                sys.stderr.write(f'[WARN] 目录 {cat} 查询失败: {e}\n')
            hits = []

        hit = _pick_hit(hits, sub_id)
        if hit is None and product_id:
            # sub_id 未命中 → product_id 回退（评价按登记编码/母产品口径）
            try:
                prod_hits = query_by_product_ids(product_ids=[product_id], category=cat, fields_en=list(fields), client=client)
            except Exception as e:
                prod_hits = []
            hit = _pick_hit(prod_hits, None)
            if hit is not None:
                join_mode = 'product_id'

        if hit is None:
            continue

        src = hit.get('_source', {})
        for k, v in src.items():
            if k in ('price_date',):  # 无关字段跳过（按需）
                continue
            merged[k] = v

    merged['__join_mode'] = join_mode
    return merged
