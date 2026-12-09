#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
report_product_resolver - 单产品评价报告 - 产品解析（内部自动选中）
version: v1.0

用途:
  按 发行机构销售代码 / 子产品名称 / 产品名称 / 登记编码 对 MySQL 做**模糊检索**，
  列出候选份额，**自动取最优**（唯一命中直接取；多命中按匹配度取最匹配），
  返回确定的 {sub_id, product_code, inst_sales_code, product_name, match_note, ...}。

  仅供本地/单产品解析使用；不改动现有导出/检查技能逻辑。
"""

__version__ = '1.0.0'


def _like_escaped(value):
    """转义 LIKE 特殊字符并包装为 %value%"""
    value = str(value or '').strip()
    value = value.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_').replace("'", "\\'")
    return f'%{value}%'


def _safe_quote(value):
    """SQL 字符串安全引用（单引号转义）"""
    return "'" + str(value or '').replace("'", "''") + "'"


def search_candidates(db, query, max_org_hits=200, logger=None):
    """按关键字对 子产品表 + 母产品表 + 机构表 做模糊检索，返回候选份额列表。

    Args:
        db: CMyDb 数据库连接
        query: 查询关键字（发行机构销售代码/子产品名称/产品名称/登记编码）
        max_org_hits: 检索数量上限（防止命中过多）
        logger: 日志对象（可选）

    Returns:
        list[dict]: 候选份额，按匹配度降序。每个候选含：
            sub_id, product_id, product_code, inst_sales_code, sub_product_name,
            product_name, org_id, org_name, org_abbreviation,
            main_flag, is_initial, actual_start_date, match_type
    """
    query = (query or '').strip()
    if not query:
        raise ValueError('查询关键字不能为空')

    like = _like_escaped(query)

    sql = f"""
    SELECT
        s.sub_id, s.sub_product_name, s.sale_code, s.product_id, s.product_code,
        s.org_id, s.main_flag, s.is_initial, s.actual_start_date,
        p.product_name,
        o.org_name, o.org_abbreviation
    FROM lh_dc_wealth_sub_product s
    LEFT JOIN lh_dc_wealth_product p
        ON p.product_id = s.product_id AND p.valid = 1
    LEFT JOIN lh_dc_wealth_org o
        ON o.id = s.org_id AND o.valid = 1
    WHERE s.valid = 1
      AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
      AND (
          s.sale_code LIKE '{like}'
          OR s.product_code LIKE '{like}'
          OR s.sub_product_name LIKE '{like}'
          OR p.product_name LIKE '{like}'
      )
    ORDER BY
        CASE WHEN s.sale_code = {_safe_quote(query)} THEN 0 ELSE 1 END,
        CASE WHEN s.product_code = {_safe_quote(query)} THEN 0 ELSE 1 END,
        CASE WHEN s.sub_product_name = {_safe_quote(query)} THEN 0 ELSE 1 END,
        s.main_flag DESC, s.is_initial DESC, s.sub_id
    LIMIT {int(max_org_hits)}
    """

    if logger:
        logger.info(f'[评价报告] 产品解析模糊检索: "{query}"')
    rows = db.read_data(sql) or []

    candidates = []
    for r in rows:
        # 判定匹配类型（用于 match_note / 排序）
        sale = str(r.get('sale_code') or '')
        code = str(r.get('product_code') or '')
        sub_name = str(r.get('sub_product_name') or '')
        prod_name = str(r.get('product_name') or '')
        if sale == query:
            match_type = 'sale_code_exact'
        elif code == query:
            match_type = 'product_code_exact'
        elif sub_name == query:
            match_type = 'sub_name_exact'
        elif prod_name == query:
            match_type = 'product_name_exact'
        else:
            match_type = 'fuzzy'

        candidates.append({
            'sub_id': r.get('sub_id'),
            'product_id': r.get('product_id'),
            'product_code': r.get('product_code'),
            'inst_sales_code': sale,
            'sub_product_name': r.get('sub_product_name'),
            'product_name': prod_name,
            'org_id': r.get('org_id'),
            'org_name': r.get('org_name'),
            'org_abbreviation': r.get('org_abbreviation'),
            'main_flag': r.get('main_flag'),
            'is_initial': r.get('is_initial'),
            'actual_start_date': r.get('actual_start_date'),
            'match_type': match_type,
        })

    return candidates


def resolve_product(db, query, logger=None):
    """解析产品，自动取最优份额。

    Args:
        db: CMyDb 数据库连接
        query: 查询关键字
        logger: 日志对象（可选）

    Returns:
        dict: 最优候选 + 候选列表 + 匹配说明，含
            {'sub_id','product_id','product_code','inst_sales_code',
             'sub_product_name','product_name','match_note','candidates'}
    """
    candidates = search_candidates(db, query, logger=logger)

    if not candidates:
        raise ValueError(f'未匹配到产品（关键字: {query}），请核对发行机构销售代码/子产品名称/产品名称/登记编码')

    best = candidates[0]
    total = len(candidates)

    if total == 1:
        note = f'按“{query}”匹配到 1 个份额，直接采用'
    else:
        dup_products = {c['product_code'] for c in candidates}
        if len(dup_products) == 1:
            note = (f'按“{query}”匹配到 {total} 个份额（同一产品登记编码 {best["product_code"]} '
                    f'下多销售代码/子产品），取最匹配主份额 {best["inst_sales_code"] or best["sub_product_name"]}')
        else:
            note = (f'按“{query}”匹配到 {total} 个候选，取最匹配 {best["inst_sales_code"] or best["sub_product_name"]} '
                    f'（{best["product_code"]}）；如需其他份额请用更精确的销售代码/子产品名')

    best['match_note'] = note
    best['candidates'] = candidates
    return best
