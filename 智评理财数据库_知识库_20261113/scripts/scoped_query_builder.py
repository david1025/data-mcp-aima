#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""scoped_query_builder - 统一待查集合 SQL 构建器（v1.1.0）

版本: v1.1.0
创建日期: 2026-08-04
最后更新: 2026-10-12（v1.1.0：新增 consignment_org_ids 代销机构范围下沉）

核心职责（范围下沉规范 §I）：
  将所有可用范围限制（org_ids / survival_type / field_filters / bank_classification）
  统一下沉到"待查集合 SQL"，避免全市场基础表全量加载后 Python 层过滤。

设计原则：
  1. 所有过滤条件在 SQL 层 AND 组合，不分步加载
  2. 待查集合尽可能小 → 减少年份分表查询批次 + 基础信息表范围化加载量
  3. 结果不变：下沉的过滤条件与原 Python 层过滤等价（同字段同值集）
  4. 统一入口：export_balance / export_net_value / export_underlying_asset_v2 共用

与 query_engine.mysql_query_basic_info 的关系：
  - mysql_query_basic_info 是"基础信息查询"金标准（已全量下沉）
  - 本模块是"待查集合 SQL"统一构建器（供各导出脚本获取 sub_id/product_code 集合）
  - 两者存续判定逻辑对齐（共用 survival_type 7 模式 + raising_statement != 5）

依赖：
  - scripts/export_balance.py::build_balance_survival_filter（存续条件构建）
  - scripts/basic_info_fields_runtime.py::build_filter_sql_conditions（字段过滤条件构建）
"""

__version__ = '1.1.0'

import os
import sys
import importlib.util
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

# ============================================================
# 统一引导：通过 kb_path 收敛 scripts/ 依赖
# ============================================================

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS_DIR = _THIS_DIR
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402


# ============================================================
# 数据结构
# ============================================================


@dataclass
class ScopeSQLResult:
    """待查集合 SQL 构建结果"""

    sql: str                         # 完整 SQL（可直接 db.read_data）
    scope_type: str                  # 'sub' / 'product_code' / 'product_id'
    filter_summary: Dict[str, Any] = field(default_factory=dict)  # 过滤条件摘要（用于日志）
    extra_joins: str = ''            # 跨表字段过滤需要的 JOIN（如 classification 表）
    estimated_count: Optional[int] = None  # 预估行数（可选，调试用）

    def log_summary(self, logger=None) -> str:
        """生成日志摘要字符串"""
        s = self.filter_summary
        parts = []
        if s.get('org_ids'):
            parts.append(f"机构={len(s['org_ids'])}个")
        if s.get('bank_classification'):
            parts.append(f"机构类型={s['bank_classification']}")
        if s.get('survival_type'):
            parts.append(f"存续={s['survival_type']}")
        if s.get('field_filters'):
            ff = s['field_filters']
            parts.append(f"字段过滤={list(ff.keys())}")
        if s.get('sub_id_whitelist'):
            parts.append(f"sub_id白名单={len(s['sub_id_whitelist'])}个")
        if s.get('consignment_org_ids'):
            parts.append(f"代销机构={len(s['consignment_org_ids'])}个")
        summary = ', '.join(parts) if parts else '无过滤（全市场）'
        if logger:
            logger.info(f'  待查集合过滤条件: {summary}')
        return summary


# ============================================================
# 主入口
# ============================================================


def build_product_scope_sql(
    org_ids: Optional[List[int]] = None,
    bank_classification: Optional[str] = None,
    survival_type: str = 'point',
    target_date: str = '',
    date_range: Optional[Tuple[str, str]] = None,
    field_filters: Optional[Dict[str, Any]] = None,
    sub_id_whitelist: Optional[List[str]] = None,
    scope_type: str = 'sub',
    new_issue_date_field: str = 'first_raising_start_date',
    new_issue_date_range: Optional[Tuple[str, str]] = None,
    consignment_org_ids: Optional[List[int]] = None,
    consignment_as_of_date: str = '',
) -> ScopeSQLResult:
    """构建待查产品集合 SQL（统一入口，所有过滤条件下沉）

    将 org_ids / bank_classification / survival_type / field_filters / sub_id_whitelist
    全部下沉到 SQL WHERE 子句，避免全量加载后 Python 层过滤。

    Args:
        org_ids: 机构 ID 列表（None=不限制机构）
        bank_classification: 机构类型名称（如 '城商理财公司'，通过 FIELD_VALUE_MAPS 映射）
            注：bank_classification 与 org_ids 互斥，org_ids 优先
        survival_type: 存续模式（point/range/point_today/no_date_founded/
                       no_date_established/new_issue/no_filter）
        target_date: 时点统计日期（YYYY-MM-DD）
        date_range: 区间 (start, end)，range/new_issue 模式用
        field_filters: 业务字段值筛选 {中文字段名: [值列表]}
            如 {'风险等级': [3, 4], '投资性质': ['固定收益类']}
            同表字段直接 WHERE，跨表字段自动生成 JOIN
        sub_id_whitelist: sub_id 精确白名单（新发产品等场景）
        scope_type: 返回集合类型
            - 'sub': SELECT DISTINCT sub_id, product_id, product_code（默认，子产品维度）
            - 'product_code': SELECT DISTINCT product_code, product_id（母产品维度）
            - 'product_id': SELECT DISTINCT product_id（仅母产品 ID，底层资产等场景）
        new_issue_date_field: 新发日期字段（默认 first_raising_start_date）
        new_issue_date_range: 独立新发区间（与 survival_type 独立 AND 组合）
        consignment_org_ids: 代销机构 org_id 列表。非空时下沉
            「被这些机构在 consignment_as_of_date 时点有效代销」条件（EXISTS 子查询，
            规范 40 / 范围下沉规范 I）；为 None/空时**不新增任何过滤**（保持既有行为）。
        consignment_as_of_date: 代销时点有效判定日期（consignment_org_ids 非空时必填）。

    Returns:
        ScopeSQLResult（含 SQL + 过滤条件摘要）

    Examples:
        # 城商理财公司 + 风险等级3 + 时点存续
        result = build_product_scope_sql(
            org_ids=[1, 2, 3, 4, 5, 6, 7, 8],
            survival_type='point',
            target_date='2026-06-30',
            field_filters={'风险等级': [3]},
        )
        rows = db.read_data(result.sql)

        # 全市场 + 投资性质筛选（减少待查集合）
        result = build_product_scope_sql(
            survival_type='point',
            target_date='2026-06-30',
            field_filters={'投资性质': ['现金管理类']},
        )
    """
    filter_summary: Dict[str, Any] = {}
    where_parts = ['s.valid = 1', 's.is_test_sub_product = 0']
    extra_joins = ''

    # 1. 机构过滤（org_ids 优先于 bank_classification）
    if org_ids:
        org_ids_str = ','.join([str(int(o)) for o in org_ids])
        where_parts.append(f's.org_id IN ({org_ids_str})')
        filter_summary['org_ids'] = org_ids
    elif bank_classification:
        # 通过 bank_classification 反查 org_ids（需 FIELD_VALUE_MAPS）
        try:
            from field_value_maps import FIELD_VALUE_MAPS
            reverse_map = FIELD_VALUE_MAPS.get('bank_classification_reverse', {})
            org_type_value = reverse_map.get(bank_classification)
            if org_type_value:
                where_parts.append(
                    f'EXISTS (SELECT 1 FROM lh_dc_wealth_org o '
                    f'WHERE o.id = s.org_id AND o.bank_classification = {int(org_type_value)} '
                    f'AND o.valid = 1)'
                )
                filter_summary['bank_classification'] = bank_classification
        except Exception:
            pass  # 无法映射则跳过（降级为无机构过滤）

    # 2. 存续过滤（复用 export_balance.build_balance_survival_filter）
    try:
        from export_balance import build_balance_survival_filter
        survival_cond = build_balance_survival_filter(
            survival_type, target_date,
            start_date=date_range[0] if date_range else None,
            end_date=date_range[1] if date_range else None,
        )
        if survival_cond:
            # build_balance_survival_filter 返回以 " AND " 开头的字符串，
            # 需去除前导 AND 后加入 where_parts（where_parts 用 " AND " 连接）
            cond = survival_cond.strip()
            if cond.upper().startswith('AND'):
                cond = cond[3:].strip()
            if cond:
                where_parts.append(cond)
        filter_summary['survival_type'] = survival_type
        if target_date:
            filter_summary['target_date'] = target_date
        if date_range:
            filter_summary['date_range'] = date_range
    except Exception:
        pass  # 降级：不加存续过滤

    # 3. 业务字段过滤（风险等级、投资性质等）
    if field_filters:
        try:
            from basic_info_fields_runtime import build_filter_sql_conditions
            same_table_cond, cross_table_params = build_filter_sql_conditions(field_filters)
            if same_table_cond:
                where_parts.append(same_table_cond)
            # 跨表字段（如投资性质在 classification 表）需要 JOIN
            # v1.0.1 修复：cross_table_params 为 4 元组 (alias, field, values, match_mode)，
            #   原 3 元组解包抛 ValueError 被 except 静默吞掉，导致"投资性质=权益类"等
            #   跨表字段筛选整体失效（范围下沉规范 §I 核心路径）
            if cross_table_params:
                for alias, field_name, values, _match_mode in cross_table_params:
                    if alias == 'c':
                        extra_joins += (
                            f' JOIN lh_cal_wealth_classification c '
                            f'ON s.product_id = c.product_id AND c.valid = 1'
                        )
                        if values:
                            vals_str = ','.join([f"'{v}'" for v in values])
                            where_parts.append(f'c.{field_name} IN ({vals_str})')
                    elif alias == 'p':
                        # 产品表字段过滤（如开放类型 open_type）。
                        # scope_type='sub'/'product_code' 已 JOIN 产品表 p（见下方 from_clause），
                        # 直接加 WHERE；'product_id' 未 JOIN p，需追加 JOIN。
                        if scope_type not in ('sub', 'product_code'):
                            extra_joins += (
                                ' JOIN lh_dc_wealth_product p '
                                'ON s.product_id = p.product_id'
                            )
                        if values:
                            vals_str = ','.join([f"'{v}'" for v in values])
                            where_parts.append(f'p.{field_name} IN ({vals_str})')
            filter_summary['field_filters'] = field_filters
        except Exception:
            pass  # 降级：不加字段过滤

    # 4. sub_id 白名单
    if sub_id_whitelist:
        sid_list = ','.join([f"'{sid}'" for sid in sub_id_whitelist])
        where_parts.append(f's.sub_id IN ({sid_list})')
        filter_summary['sub_id_whitelist'] = sub_id_whitelist

    # 5. 独立新发日期区间（与 survival_type 独立 AND 组合）
    if new_issue_date_range and survival_type != 'new_issue':
        ni_a, ni_b = new_issue_date_range
        where_parts.append(
            f"s.{new_issue_date_field} >= '{ni_a}' "
            f"AND s.{new_issue_date_field} <= '{ni_b}'"
        )
        filter_summary['new_issue_date_range'] = new_issue_date_range

    # 5.1 代销机构范围下沉（规范 40 / 范围下沉规范 I）
    #     非空时：被目标代销机构在统计时点有效代销（EXISTS 子查询）；
    #     为空时严格保持既有行为（不新增过滤）。
    if consignment_org_ids:
        try:
            from purchase_utils import build_consignment_scope_exists_sql
            where_parts.append(build_consignment_scope_exists_sql(
                consignment_org_ids, consignment_as_of_date or target_date,
            ))
            filter_summary['consignment_org_ids'] = list(consignment_org_ids)
            if consignment_as_of_date or target_date:
                filter_summary['consignment_as_of_date'] = (
                    consignment_as_of_date or target_date)
        except Exception:
            pass  # 降级：不加代销范围过滤

    # 6. 构建 SQL（根据 scope_type 选择 SELECT 列）
    where_clause = ' AND '.join(where_parts)

    if scope_type == 'product_code':
        select_cols = 'DISTINCT p.product_code, p.product_id'
        from_clause = (
            'lh_dc_wealth_sub_product s '
            'INNER JOIN lh_dc_wealth_product p ON s.product_id = p.product_id'
        )
    elif scope_type == 'product_id':
        select_cols = 'DISTINCT s.product_id'
        from_clause = 'lh_dc_wealth_sub_product s'
    else:  # 'sub' (默认)
        select_cols = 'DISTINCT s.sub_id, s.product_id, p.product_code'
        from_clause = (
            'lh_dc_wealth_sub_product s '
            'INNER JOIN lh_dc_wealth_product p ON s.product_id = p.product_id'
        )

    sql = f"""
    SELECT {select_cols}
    FROM {from_clause}
    {extra_joins}
    WHERE {where_clause}
    """

    return ScopeSQLResult(
        sql=sql,
        scope_type=scope_type,
        filter_summary=filter_summary,
        extra_joins=extra_joins,
    )


def build_org_scope_sql(
    org_ids: Optional[List[int]] = None,
    bank_classification: Optional[str] = None,
) -> str:
    """构建机构表范围化查询 SQL（避免全量加载 org 表）

    Args:
        org_ids: 机构 ID 列表（None=全市场，返回全表 SQL）
        bank_classification: 机构类型名称（通过 FIELD_VALUE_MAPS 映射为 bank_classification 值）

    Returns:
        机构表查询 SQL（含 WHERE 条件）
    """
    if org_ids:
        org_ids_str = ','.join([str(int(o)) for o in org_ids])
        return (
            f'SELECT id, org_abbreviation, bank_classification '
            f'FROM lh_dc_wealth_org WHERE id IN ({org_ids_str})'
        )

    if bank_classification:
        try:
            from field_value_maps import FIELD_VALUE_MAPS
            reverse_map = FIELD_VALUE_MAPS.get('bank_classification_reverse', {})
            org_type_value = reverse_map.get(bank_classification)
            if org_type_value:
                return (
                    f'SELECT id, org_abbreviation, bank_classification '
                    f'FROM lh_dc_wealth_org '
                    f'WHERE bank_classification = {int(org_type_value)} AND valid = 1'
                )
        except Exception:
            pass

    # 全市场：org 表很小（~300行），全量加载可接受
    return 'SELECT id, org_abbreviation, bank_classification FROM lh_dc_wealth_org'
