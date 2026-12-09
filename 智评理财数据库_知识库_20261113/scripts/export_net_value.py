#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_net_value - 净值数据导出脚本

版本: v1.4.0
最后更新: 2026-10-09（版本元数据对齐）
创建日期: 2026-07-24

v1.1.0 修复（2026-08-04，全主题审计）：
  1. 无净值记录子产品保留基础信息行（存续规模 §9.2 同类）：
     以主子产品筛选后的待查集合为基准差集补行，净值字段置空；
     移除"df_net 为空即 return None"的整单失败路径（原满足存续但
     无任何净值记录的子产品被直接丢弃）。

功能：
  从 lh_dc_wealth_product_net_worth_history_{年份} 表中查询净值数据，
  关联基础库产品信息，导出为结构化 Excel（含导出概览页和数据检查报告）。

核心特性：
  1. 默认自动包含"是否初始净值"字段（中文转义处理）
  2. 最新净值快照优先筛选 is_initial=0（披露净值），无数据回退 is_initial=1
  3. 固定字段顺序：产品基本信息 -> 净值日期 -> 是否初始净值 -> 单位净值 -> 累计净值 -> 万份收益 -> 披露7日年化收益率

使用方式：
  python export_net_value.py --org-type 合资理财公司 --date 2026-07-01
  python export_net_value.py --org-id 486 --date 2026-07-01

依据规范：
  - 数据提取规范 v4.15/v4.16/v4.18（净值数据 is_initial 处理）
  - 净值数据导出底层逻辑 v1.0
"""

__version__ = '1.4.0'

import importlib.util
import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parents[0]
_KB_PATH_FILE = _PROJECT_ROOT / 'scripts' / 'kb_path.py'
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

_BASIC_INFO_FILE = _PROJECT_ROOT / 'scripts' / 'basic_info_fields.py'
_BASIC_INFO_SPEC = importlib.util.spec_from_file_location('basic_info_fields', _BASIC_INFO_FILE)
if _BASIC_INFO_SPEC is None or _BASIC_INFO_SPEC.loader is None:
    raise ImportError(f'无法加载 basic_info_fields: {_BASIC_INFO_FILE}')
_BASIC_INFO_MODULE = importlib.util.module_from_spec(_BASIC_INFO_SPEC)
sys.modules.setdefault('basic_info_fields', _BASIC_INFO_MODULE)
_BASIC_INFO_SPEC.loader.exec_module(_BASIC_INFO_MODULE)

_TASK_ROUTER_FILE = _PROJECT_ROOT / 'scripts' / 'batch' / 'task_router.py'


def _load_task_router_bank_classification_label_map():
    """按文件路径加载 task_router 的机构类型映射，避免局部 sys.path 注入。"""
    task_router_spec = importlib.util.spec_from_file_location('task_router', _TASK_ROUTER_FILE)
    if task_router_spec is None or task_router_spec.loader is None:
        raise ImportError(f'无法加载 task_router: {_TASK_ROUTER_FILE}')

    task_router_module = sys.modules.get('task_router')
    if task_router_module is None:
        task_router_module = importlib.util.module_from_spec(task_router_spec)
        sys.modules['task_router'] = task_router_module
        task_router_spec.loader.exec_module(task_router_module)

    return getattr(task_router_module, 'BANK_CLASSIFICATION_LABEL_TO_VALUE')

import pandas as pd
import mydb_module as mm
import my_log

# 共享模块（2026-08-21 修复：统一为平铺导入，与 scripts/README 统一引导规范一致；
#   此前混用 from scripts.xxx 包式导入，依赖知识库根目录在 sys.path 且 scripts 可作包导入）
from data_extraction_utils import (
    apply_dict_labels_batch, apply_yes_no_columns, query_by_ids,
)
from basic_info_fields import DEFAULT_BASIC_FIELDS_ORDER, DEFAULT_BASIC_RENAME_MAP
from query_engine import (
    export_unified_excel,
)
from field_value_maps import FIELD_VALUE_MAPS, apply_local_value_map
from export_confirmation import log_confirm_audit

# 净值数据工具模块
from net_value_utils import (
    transform_is_initial,
    query_latest_net_value,
    query_net_value_counts,  # v1.4.0 新增：净值数量/万份收益数量统计
    query_net_value_history,
    rename_net_value_fields,
    order_net_value_fields,
    format_net_value_numbers,
    get_net_value_number_formats,
    get_net_value_date_fields,
    get_uniqueness_keys,  # v2.1.18 新增：唯一性检查键动态生成（§13.3）
    NET_VALUE_EXPORT_FIELDS,
    NET_VALUE_RENAME_MAP,
)


# ============================================================
# 配置
# ============================================================

DB_NAME = 'lh_dc_wealth_investment'

# 基础信息字段（与 DEFAULT_BASIC_FIELDS_ORDER 一致，21字段）
BASE_INFO_FIELDS = DEFAULT_BASIC_FIELDS_ORDER

# 净值字段
NET_WORTH_FIELDS = [
    '净值日期', '是否初始净值', '单位净值', '累计净值',
    '万份收益', '披露7日年化收益率（%）',
]

# 最终字段顺序
FINAL_COL_ORDER = list(DEFAULT_BASIC_FIELDS_ORDER) + NET_WORTH_FIELDS

# 数据库字段 -> 中文导出字段名（基础信息部分）
RENAME_MAP_BASE = DEFAULT_BASIC_RENAME_MAP


# ============================================================
# 核心导出函数
# ============================================================

def append_missing_net_value_rows(
    df_merged,
    df_subs,
    df_prod,
    df_cls,
    df_org,
    org_class_map,
    org_abbr_map,
    logger=None,
):
    """无净值记录子产品保留基础信息行（v1.1.0 新增，存续规模 §9.2 同类）

    以主子产品筛选后的待查集合 df_subs 为基准，与 df_merged 中已出现 sub_id
    取差集，从 df_subs（已含基础信息）补全基础信息行，净值字段置空。

    Args:
        df_merged: 当前结果 DataFrame（以净值记录为起点 merge 后的结果）
        df_subs: 待查子产品 DataFrame（主子产品筛选后，含完整基础字段）
        df_prod / df_cls / df_org: 母产品/分类/机构信息 DataFrame
        org_class_map / org_abbr_map: org_id -> 机构类型/机构名 映射
        logger: 日志对象（可选）

    Returns:
        补行后的 DataFrame
    """
    if df_subs is None or df_subs.empty:
        return df_merged

    if df_merged is not None and 'sub_id' in df_merged.columns and not df_merged.empty:
        _merged_keys = set(df_merged['sub_id'].astype(str))
    else:
        _merged_keys = set()
    _missing = df_subs[~df_subs['sub_id'].astype(str).isin(_merged_keys)].copy()
    if _missing.empty:
        return df_merged

    # 模拟 Step 7 merge 的后缀：df_subs 的 is_initial（是否初始份额）与净值表
    #   is_initial（是否初始净值）冲突，在 df_merged 中带 _sub 后缀
    if ('is_initial' in _missing.columns
            and df_merged is not None and 'is_initial_sub' in df_merged.columns):
        _missing = _missing.rename(columns={'is_initial': 'is_initial_sub'})

    # 补 product / cls / org 信息（与 Step 7 相同路径）
    if df_prod is not None and not df_prod.empty:
        _missing = _missing.merge(
            df_prod, on='product_id', how='left', suffixes=('', '_prod')
        )
    if df_cls is not None and not df_cls.empty:
        _missing = _missing.merge(
            df_cls, on='product_id', how='left', suffixes=('', '_cls')
        )
    if df_org is not None and not df_org.empty:
        _missing['发行机构类型'] = _missing['org_id'].map(org_class_map or {})
        _missing['发行机构'] = _missing['org_id'].map(org_abbr_map or {})

    # 对齐 df_merged 的列：缺失列（净值字段等）补 None，仅保留 df_merged 的列
    if df_merged is not None:
        for _c in df_merged.columns:
            if _c not in _missing.columns:
                _missing[_c] = None
        _missing = _missing[df_merged.columns]
        df_merged = pd.concat([df_merged, _missing], ignore_index=True, sort=False)
    else:
        df_merged = _missing

    if logger:
        logger.info(
            f'  §9.2 无净值记录子产品保留基础信息行：{len(_missing)} 行（净值字段置空）'
        )
    return df_merged


def export_net_value_snapshot(org_type=None, org_id=None, org_ids=None, statistics_date=None,
                               export_name=None, output_dir=None, logger=None,
                               dimension='sub',
                               uniqueness_dimension=None,
                               uniqueness_composite_enabled=True,
                               uniqueness_date_type='净值日期',
                               uniqueness_fields=None,
                               sort_config=None,
                               field_scope='基础信息+净值',
                               date_start=None, date_end=None,
                               history_mode=False,
                               field_filters=None,  # v4.1 新增：业务字段值筛选（范围下沉）
                               survival_type='point',  # v4.1 新增：存续模式（范围下沉）
                               use_project_name=True,  # v1.2.0 新增：是否用 export_name 作为导出一级子文件夹
                               main_flag_only=False,  # v1.3.0 新增：份额级口径——仅保留 main_flag=1 子产品（每个份额 1 条）
                               sub_id_whitelist=None):  # v1.5.0 新增：指定产品 sub_id 白名单（范围下沉）
    """导出最新净值快照数据

    每个子产品取统计日期及之前的最新一条净值（优先 is_initial=0）。

    v2.1.18 新增：支持区间历史模式（date_start/date_end + history_mode=True）
        - 时间点模式（默认）：取统计日期及之前的最新一条净值
        - 区间模式（history_mode=True）：取 [date_start, date_end] 范围内的所有净值
          用于任务 37 等"区间每日净值"场景

    Args:
        org_type: 机构类型（如 '合资理财公司'），与 org_id / org_ids 互斥
        org_id: 单个机构ID（int）
        org_ids: 机构ID列表（v2.1.18 新增），与 org_type / org_id 互斥
            用于多机构场景（如"城商理财公司"解析为 8 个机构）
        statistics_date: 统计日期 YYYY-MM-DD（时间点模式用）
        date_start: 区间起始日期 YYYY-MM-DD（v2.1.18 新增，区间模式用）
        date_end: 区间结束日期 YYYY-MM-DD（v2.1.18 新增，区间模式用）
        history_mode: 是否为区间历史模式（v2.1.18 新增）
        export_name: 导出项目名称
        output_dir: 输出目录
        logger: 日志对象
        dimension: 导出维度 ('sub'=子产品, 'product'=母产品)
            - sub: 按 main_flag desc + is_initial desc 取每母产品主子产品
            - product: 按 is_initial desc + main_flag desc 取每母产品主子产品
        uniqueness_dimension: §15.1 唯一性检查产品维度（默认与 dimension 一致）
        uniqueness_composite_enabled: §15.2 复合维度唯一性开关
        uniqueness_date_type: §15.3 唯一性检查日期类型
        sort_config: 排序配置（None = 强制默认"登记编码+销售代码升序"）
            用户必须通过 "基础排序方式" 确认项确认；如不传则使用默认排序
        field_scope: 字段范围（v2.1.31 新增），可选值：
            - '基础信息'：仅导出21个基础信息字段
            - '仅净值'：仅导出6个净值相关字段
            - '基础信息+净值'（默认）：完整数据（21基础信息+6净值=27列）
        use_project_name: v1.2.0 新增；是否把 export_name 作为导出一级子文件夹
            （True=旧行为，文件落在 {output_dir}/{export_name}/；False=直接落在 {output_dir}/，
             供批量适配器遵循用户确认的项目名/文件名，避免多余嵌套与交互式确认）
        main_flag_only: v1.3.0 新增；份额级口径开关。False（默认）=旧行为「每母产品取 1 条主子产品」；
            True=仅保留 main_flag=1 的子产品，并按 (母产品, 销售代码) 去重（每个份额 1 条），
            使其与「指标计算」主题的全子产品范围可按 main_flag=1 对齐

    Returns:
        str: 导出文件路径，失败返回 None
    """
    if logger is None:
        logger = my_log.MyLogger()

    # v1.7 修复：§15.1 唯一性维度默认与导出维度一致
    if uniqueness_dimension is None:
        uniqueness_dimension = dimension

    # v2.1.7：statistics_date None 时使用当前日期
    if statistics_date is None:
        statistics_date = datetime.now().strftime('%Y-%m-%d')

    # 默认导出名称
    if export_name is None:
        if org_type:
            export_name = f'{org_type}{statistics_date}产品净值'
        elif org_id:
            export_name = f'机构{org_id}_{statistics_date}产品净值'
        else:
            export_name = f'产品净值_{statistics_date}'

    if output_dir is None:
        output_dir = os.path.join('.', 'exports', export_name)

    os.makedirs(output_dir, exist_ok=True)

    db = mm.CMyDb(DB_NAME)
    db.connect_db()  # v4.21 修复：必须显式连接数据库

    try:
        # Step 1: 查询机构信息
        # v2.1.18 修复：支持 org_ids（list）+ 正确处理 org_type 映射
        #   根因：
        #     1. 原代码 FIELD_VALUE_MAPS.get('bank_classification_reverse', {}) 返回 {}，找不到映射
        #        → fallback = 5（合资行理财子），导致任务 37 "城商理财公司"被误判为合资
        #     2. 原代码 if org_type 优先于 elif org_id，导致即使传 org_id 也会走 org_type 分支
        #   修复：
        #     - 增加 org_ids 参数（list）支持多机构
        #     - 改用 task_router 的 BANK_CLASSIFICATION_LABEL_TO_VALUE 字典
        #     - org_ids 优先于 org_type（机构 ID 列表是最精确的）
        logger.info('[Step 1] 查询机构信息')
        if org_ids:
            # 优先级最高：直接用机构 ID 列表
            org_ids_str = ','.join([str(o) for o in org_ids])
            sql_org = f"""
                SELECT id, org_abbreviation, bank_classification
                FROM lh_dc_wealth_org
                WHERE valid = 1 AND id IN ({org_ids_str})
            """
        elif org_id:
            sql_org = f"""
                SELECT id, org_abbreviation, bank_classification
                FROM lh_dc_wealth_org
                WHERE valid = 1 AND id = {org_id}
            """
        elif org_type:
            # 按机构类型查询（用 task_router 的正确映射字典）
            # v2.1.18 修复：导入 task_router.BANK_CLASSIFICATION_LABEL_TO_VALUE
            try:
                BANK_CLASSIFICATION_LABEL_TO_VALUE = _load_task_router_bank_classification_label_map()
            except Exception:
                BANK_CLASSIFICATION_LABEL_TO_VALUE = {
                    '国有行理财子': 1, '股份行理财子': 2, '城商行理财子': 3,
                    '农商行理财子': 4, '合资行理财子': 5,
                }
            # 1) 优先尝试按 label 精确匹配
            class_code = BANK_CLASSIFICATION_LABEL_TO_VALUE.get(org_type)
            if class_code is None:
                # 2) 兼容 '城商理财公司'/'城商理财' 等变体（用字符串包含匹配）
                for label, code in BANK_CLASSIFICATION_LABEL_TO_VALUE.items():
                    if org_type in label or label in org_type:
                        class_code = code
                        break
            if class_code is None:
                logger.warn(f'[Step 1] 未知机构类型: {org_type!r}，fallback 到 valid=1 全部机构')
                sql_org = "SELECT id, org_abbreviation, bank_classification FROM lh_dc_wealth_org WHERE valid = 1"
            else:
                sql_org = f"""
                    SELECT id, org_abbreviation, bank_classification
                    FROM lh_dc_wealth_org
                    WHERE valid = 1 AND bank_classification = {class_code}
                """
        else:
            sql_org = "SELECT id, org_abbreviation, bank_classification FROM lh_dc_wealth_org WHERE valid = 1"

        r = db.read_data(sql_org)
        df_org = pd.DataFrame(r) if r else pd.DataFrame()
        logger.info(f'  机构数: {len(df_org)}')

        if df_org.empty:
            logger.warn('未找到匹配的机构')
            return None

        target_org_ids = df_org['id'].tolist()
        # v5.0 修复：把具体机构名传入 issuers（解决 R013 拼接白名单问题）
        target_org_abbrs = df_org['org_abbreviation'].tolist() if 'org_abbreviation' in df_org.columns else []

        # 字典翻译机构类型
        df_org = apply_dict_labels_batch(df_org, db, [
            ('bank_classification', 'bank_classification'),
        ], use_log=logger)

        # Step 2: 查询存续子产品
        # v5.0 修复：用户反馈"默认要求在统计日期时需要存续"
        # v2.1.18 修复：区间模式（history_mode=True）按 [date_start, date_end] 判断存续
        #   - 时间点模式：actual_start_date <= statistics_date AND (end_date IS NULL OR end_date > statistics_date)
        #   - 区间模式：actual_start_date <= date_end AND (end_date IS NULL OR end_date > date_start)
        # v4.1 优化（范围下沉规范 §I）：使用统一构建器，将 org_ids + survival_type +
        #   field_filters 全部下沉到待查集合 SQL，避免全量加载后 Python 层过滤
        if history_mode and date_start and date_end:
            _ref_start = date_start
            _ref_end = date_end
            logger.info(f'[Step 2] 查询区间 {date_start} ~ {date_end} 内存续的子产品')
        else:
            _ref_start = statistics_date
            _ref_end = statistics_date
            logger.info(f'[Step 2] 查询存续子产品（加严：统计日期时必须存续）')
        org_ids_str = ','.join([str(o) for o in target_org_ids])
        # v1.5.0：指定产品 sub_id 白名单（范围下沉；仅用于降级 SQL 兜底）
        _wl_sql = ''
        if sub_id_whitelist:
            _wl_ids = ','.join("'" + str(s) + "'" for s in sub_id_whitelist)
            _wl_sql = f"\n                  AND s.sub_id IN ({_wl_ids})"

        # v4.1：构建待查集合 SQL（统一构建器，含 field_filters 下沉）
        try:
            from scoped_query_builder import build_product_scope_sql
            _scope = build_product_scope_sql(
                org_ids=target_org_ids,
                survival_type='range' if (history_mode and date_start and date_end) else 'point',
                target_date=_ref_end,
                date_range=(_ref_start, _ref_end) if (history_mode and date_start and date_end) else None,
                field_filters=field_filters,
                sub_id_whitelist=sub_id_whitelist,
                scope_type='sub',
            )
            # 净值导出需要完整的子产品字段（不止 sub_id/product_id/product_code），
            # 所以在统一构建器的 WHERE 条件基础上，扩展 SELECT 列
            _where_clause = _scope.sql.split('WHERE', 1)[1].strip().rstrip(';')
            sql_sub = f"""
                SELECT s.sub_id, s.product_id, s.org_id, s.sale_code, s.sub_product_name,
                       s.actual_start_date, s.actual_end_date,
                       s.internal_rating, s.min_holding_period, s.is_initial, s.main_flag,
                       s.actual_raising_statement
                FROM lh_dc_wealth_sub_product s
                INNER JOIN lh_dc_wealth_product p ON s.product_id = p.product_id
                {_scope.extra_joins}
                WHERE {_where_clause}
            """
            if logger:
                _scope.log_summary(logger)
        except Exception:
            # 降级：使用原 ad-hoc SQL（不带 field_filters，向后兼容）
            sql_sub = f"""
                SELECT s.sub_id, s.product_id, s.org_id, s.sale_code, s.sub_product_name,
                       s.actual_start_date, s.actual_end_date,
                       s.internal_rating, s.min_holding_period, s.is_initial, s.main_flag,
                       s.actual_raising_statement
                FROM lh_dc_wealth_sub_product s
                WHERE s.org_id IN ({org_ids_str})
                  AND s.valid = 1
                  AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
                  AND (s.actual_raising_statement IS NULL OR s.actual_raising_statement != 5)
                  AND (s.actual_end_date IS NULL OR s.actual_end_date > '{_ref_start}')
                  AND s.actual_start_date <= '{_ref_end}'{_wl_sql}
            """
        r = db.read_data(sql_sub)
        df_subs = pd.DataFrame(r) if r else pd.DataFrame()
        logger.info(f'  存续子产品数: {len(df_subs)}')

        if df_subs.empty:
            logger.warn('无存续子产品')
            return None

        # Step 3: 查询净值数据
        # v2.1.18 修复：支持区间历史模式（任务 37 场景）
        #   - 时间点模式：取 statistics_date 及之前的最新一条
        #   - 区间模式：取 [date_start, date_end] 范围内的所有每日净值
        sub_ids = df_subs['sub_id'].unique().tolist()
        logger.info(f'  待查询子产品数: {len(sub_ids)}')

        if history_mode and date_start and date_end:
            logger.info(f'[Step 3] 查询区间 {date_start} ~ {date_end} 全部每日净值（区间历史模式）')
            df_net = query_net_value_history(
                db, sub_ids, date_start, date_end,
                batch_size=500, logger=logger
            )
        else:
            logger.info(f'[Step 3] 查询 {statistics_date} 及之前的最新净值数据')
            df_net = query_latest_net_value(
                db, sub_ids, statistics_date,
                prefer_is_initial_0=True,
                lookback_mode='to_2019',  # v4.21 修复：默认追溯到 2019 年
                batch_size=500, logger=logger
            )
        logger.info(f'  净值数据: {len(df_net)} 条')

        if df_net.empty:
            # v1.1.0 修复（存续规模 §9.2 同类）：不再 return None 整单失败，
            # 构造含 sub_id 键列的空 DataFrame，继续走后续主子产品筛选与合并，
            # 最终以"无净值记录子产品保留基础信息行（净值字段置空）"方式导出。
            logger.warn('无净值数据，仅导出基础信息行（净值字段置空，§9.2 同类处理）')
            df_net = pd.DataFrame({'sub_id': pd.Series(dtype='object')})

        # v1.7 重大修复：实施数据提取规范 v4.6 规范 2.1"主子产品筛选"算法
        # 子产品维度：按 main_flag 降序 + is_initial 降序，每个母产品只取 1 条
        # 母产品维度：按 is_initial 降序 + main_flag 降序，每个母产品只取 1 条
        # 字段位置：is_initial/main_flag 均在 lh_dc_wealth_sub_product 表（母产品表无此字段）
        # v2.1.18 修复：主子产品去重在 sub_id 维度进行（保留主子产品）
        #   - 区间模式：每个 (product_id, sub_id) 都属于"主子产品组"，每个 sub_id 都需要保留
        #   - 但同一 product_id 下的 main_flag=0 和 main_flag=1 两个子产品应只保留 1 个（主子产品）
        #   - 所以区间模式下仍需要主子产品去重
        logger.info('[Step 3.5] 主子产品筛选（main_flag desc, is_initial desc）—— 数据提取规范 v4.6 规范 2.1')
        if 'main_flag' in df_subs.columns and 'is_initial' in df_subs.columns:
            # 数据规范化
            df_subs['_main_flag_num'] = pd.to_numeric(df_subs['main_flag'], errors='coerce').fillna(0)
            df_subs['_is_initial_num'] = pd.to_numeric(df_subs['is_initial'], errors='coerce').fillna(0)
            if main_flag_only:
                # v1.3.0 新增：份额级口径——仅保留 main_flag=1 的子产品，按 (母产品, 销售代码) 去重
                #   （使净值侧与「指标计算」主题的全子产品范围可按 main_flag=1 对齐）
                _dedup_subset = (['product_id', 'sale_code']
                                 if 'sale_code' in df_subs.columns else ['product_id'])
                _work = df_subs[df_subs['_main_flag_num'] == 1].sort_values(
                    by=['_main_flag_num', '_is_initial_num'], ascending=[False, False])
                _label = f'份额级筛选(main_flag=1, 去重键={_dedup_subset})'
            else:
                # 按规范排序（默认：每母产品取 1 条主子产品）
                _dedup_subset = ['product_id']
                if dimension == 'product':
                    # 母产品维度：is_initial desc + main_flag desc
                    _work = df_subs.sort_values(
                        by=['_is_initial_num', '_main_flag_num'],
                        ascending=[False, False]
                    )
                else:
                    # 子产品维度（默认）：main_flag desc + is_initial desc
                    _work = df_subs.sort_values(
                        by=['_main_flag_num', '_is_initial_num'],
                        ascending=[False, False]
                    )
                _label = '母产品去重'
            # 去重
            df_subs_dedup = _work.drop_duplicates(subset=_dedup_subset, keep='first')
            before_count = len(df_subs)
            after_count = len(df_subs_dedup)
            logger.info(f'  {_label}: {before_count} -> {after_count} (减少 {before_count - after_count})')
            df_subs = df_subs_dedup.drop(columns=['_main_flag_num', '_is_initial_num'])

            # 同步过滤 df_net
            valid_sub_ids = set(df_subs['sub_id'].tolist())
            df_net = df_net[df_net['sub_id'].isin(valid_sub_ids)]
            logger.info(f'  净值数据过滤后: {len(df_net)} 条')

        # v1.4.0 新增：净值数量 / 万份收益数量（供后续准入条件：净值数量>1、现金类万份收益数量>=7）
        #   净值数量 = valid=1 的净值记录条数；万份收益数量 = 万份收益(revenue_per_10k_share)非空条数
        #   取值范围与 query_latest_net_value 一致（lookback_mode='to_2019'）
        try:
            _cnt_sub_ids = (df_net['sub_id'].dropna().unique().tolist()
                            if 'sub_id' in df_net.columns else [])
            df_cnt = query_net_value_counts(
                db, _cnt_sub_ids, statistics_date,
                lookback_mode='to_2019', batch_size=500, logger=logger,
            )
            if not df_cnt.empty:
                df_net = df_net.merge(df_cnt, on='sub_id', how='left')
            for _src, _dst in (('nv_count', '净值数量'), ('rev_count', '万份收益数量')):
                if _src in df_net.columns:
                    df_net[_dst] = pd.to_numeric(df_net[_src], errors='coerce').fillna(0).astype(int)
                    df_net = df_net.drop(columns=[_src])
                else:
                    df_net[_dst] = 0
            logger.info(f'  净值数量/万份收益数量已挂接（{len(df_net)} 行）')
        except Exception as e:
            logger.warn(f'净值数量/万份收益数量统计失败（不影响导出）: {e}')

        # Step 4: 查询母产品基本信息和分类
        logger.info('[Step 4] 查询母产品基本信息')
        unique_product_ids = df_subs['product_id'].unique().tolist()

        df_prod = query_by_ids(
            db, 'lh_dc_wealth_product', unique_product_ids, 'product_id', 500,
            extra_cols='product_id, product_code, product_name, raising_type, open_type, raising_currency, is_multi_share',
            where='valid = 1', use_log=logger
        )

        df_cls = query_by_ids(
            db, 'lh_cal_wealth_classification', unique_product_ids, 'product_id', 500,
            extra_cols='product_id, investment_type, lh_secondary_classification1',
            where='valid = 1', use_log=logger
        )

        # Step 5: 字典翻译
        logger.info('[Step 5] 字典翻译')
        if df_prod is not None and not df_prod.empty:
            df_prod = apply_dict_labels_batch(df_prod, db, [
                ('raising_type', 'raising_type'),
                ('open_type', 'open_type'),
                ('raising_currency', 'currency'),
            ], use_log=logger)
            for col in ['raising_type_label', 'open_type_label', 'raising_currency_label']:
                if col in df_prod.columns:
                    df_prod[col.replace('_label', '')] = df_prod[col]
                    df_prod = df_prod.drop(columns=[col])

        if not df_subs.empty:
            df_subs = apply_dict_labels_batch(df_subs, db, [
                ('internal_rating', 'internal_rating'),
                ('actual_raising_statement', 'actual_raising_statement'),
            ], use_log=logger)
            for col in ['internal_rating_label', 'actual_raising_statement_label']:
                if col in df_subs.columns:
                    df_subs[col.replace('_label', '')] = df_subs[col]
                    df_subs = df_subs.drop(columns=[col])

            for bf in ['is_initial', 'main_flag']:
                if bf in df_subs.columns:
                    df_subs = apply_yes_no_columns(df_subs, [bf])
                    label_col_b = f'{bf}_label'
                    if label_col_b in df_subs.columns:
                        df_subs[bf] = df_subs[label_col_b]
                        df_subs = df_subs.drop(columns=[label_col_b])

        if df_prod is not None and not df_prod.empty and 'is_multi_share' in df_prod.columns:
            df_prod = apply_yes_no_columns(df_prod, ['is_multi_share'])
            label_col = 'is_multi_share_label'
            if label_col in df_prod.columns:
                df_prod['is_multi_share'] = df_prod[label_col]
                df_prod = df_prod.drop(columns=[label_col])

        if not df_org.empty:
            df_org = apply_dict_labels_batch(df_org, db, [
                ('bank_classification', 'bank_classification'),
            ], use_log=logger)
            label_col = 'bank_classification_label'
            if label_col in df_org.columns:
                df_org['bank_classification'] = df_org[label_col]
                df_org = df_org.drop(columns=[label_col])

        if df_cls is not None and not df_cls.empty:
            df_cls = apply_dict_labels_batch(df_cls, db, [('investment_type', 'investment_type')], use_log=logger)
            label_col = 'investment_type_label'
            if label_col in df_cls.columns:
                df_cls['investment_type'] = df_cls[label_col]
                df_cls = df_cls.drop(columns=[label_col])

        # Step 6: 募集方式自动填充
        logger.info('[Step 6] 募集方式自动填充')
        if df_prod is not None and not df_prod.empty:
            def _apply_raise_rule(row):
                pc = row.get('product_code')
                rt = row.get('raising_type')
                if pd.isna(pc) or str(pc).strip() == '':
                    return rt
                code_str = str(pc).strip().upper()
                if 'A' in code_str:
                    return '私募'
                return '公募'
            df_prod['raising_type'] = df_prod.apply(_apply_raise_rule, axis=1)

        # Step 7: 合并数据
        logger.info('[Step 7] 合并数据')
        df_merged = df_net.copy()
        df_merged = df_merged.merge(df_subs, on='sub_id', how='left', suffixes=('', '_sub'))

        if df_prod is not None and not df_prod.empty:
            df_merged = df_merged.merge(df_prod, on='product_id', how='left', suffixes=('', '_prod'))

        if df_cls is not None and not df_cls.empty:
            df_merged = df_merged.merge(df_cls, on='product_id', how='left', suffixes=('', '_cls'))

        # 映射发行机构/发行机构类型
        if not df_org.empty and 'org_id' in df_merged.columns:
            org_class_map = {}
            org_abbr_map = {}
            for _, row in df_org.iterrows():
                org_class_map[row['id']] = row['bank_classification']
                org_abbr_map[row['id']] = row['org_abbreviation']
            df_merged['发行机构类型'] = df_merged['org_id'].map(org_class_map)
            df_merged['发行机构'] = df_merged['org_id'].map(org_abbr_map)
        else:
            org_class_map = {}
            org_abbr_map = {}

        # Step 7.5 v1.1.0 修复（存续规模 §9.2 同类）：无净值记录子产品保留基础信息行
        #   根因：df_merged 以 df_net（净值记录）为起点，满足存续+筛选条件但
        #   无任何净值记录的子产品被直接丢弃（任务 37 等净值任务曾出现缺失）。
        #   修复：以主子产品筛选后的待查集合 df_subs 为基准差集补行（见
        #   append_missing_net_value_rows），净值字段置空。
        df_merged = append_missing_net_value_rows(
            df_merged, df_subs, df_prod, df_cls, df_org,
            org_class_map, org_abbr_map, logger=logger,
        )

        # 清理多余列
        cols_to_drop = ['org_id', 'product_name_prod', 'raising_type_original']
        for col in cols_to_drop:
            if col in df_merged.columns:
                df_merged = df_merged.drop(columns=[col])

        # 重命名净值字段（is_initial_net_worth -> 是否初始净值 等）
        # 注意：净值表的 is_initial 和子产品表的 is_initial 冲突，需特殊处理
        if 'is_initial' in df_merged.columns:
            # 净值表的 is_initial（是否初始净值）可能被子产品表的 is_initial（是否初始份额）覆盖
            # 保留净值表的 is_initial 为 is_initial_net
            if 'is_initial_net' not in df_merged.columns:
                df_merged['is_initial_net'] = df_merged['is_initial']
            # v4.21 修复：删除原始 is_initial（净值表字段），已用 is_initial_net 保留。
            #   否则 RENAME_MAP_BASE 中 'is_initial' -> '是否初始份额' 会误把净值表的
            #   is_initial 又改名为"是否初始份额"，与子产品表 is_initial_sub 重命名产生重复列。
            df_merged = df_merged.drop(columns=['is_initial'])

        # v4.21 修复：先把子产品的 is_initial_sub 重命名为"是否初始份额"，避免后续 RENAME_MAP_BASE 中
        # 'is_initial' -> '是否初始份额' 误把净值表的 is_initial 改名
        if 'is_initial_sub' in df_merged.columns:
            df_merged = df_merged.rename(columns={'is_initial_sub': '是否初始份额'})

        # 重命名
        df_merged = df_merged.rename(columns=RENAME_MAP_BASE)

        # 净值字段重命名（覆盖基础信息的重命名）
        df_merged = rename_net_value_fields(df_merged)

        # 如果"是否初始净值"被基础信息的重命名覆盖，恢复净值表的值
        if 'is_initial_net' in df_merged.columns and '是否初始净值' in df_merged.columns:
            # 使用净值表的 is_initial 值
            df_merged['是否初始净值'] = df_merged['is_initial_net'].apply(
                lambda v: '是' if (v is not None and not pd.isna(v) and int(v) == 1)
                else ('否' if v is not None and not pd.isna(v) else None)
            )
            df_merged = df_merged.drop(columns=['is_initial_net'])
        elif 'is_initial_net' in df_merged.columns:
            # 转义净值表的 is_initial
            df_merged = transform_is_initial(df_merged.rename(columns={'is_initial_net': 'is_initial'}))
            if 'is_initial' in df_merged.columns and '是否初始净值' in df_merged.columns:
                df_merged = df_merged.drop(columns=['is_initial'])

        # 数值格式化
        df_merged = format_net_value_numbers(df_merged)

        # 字段顺序
        existing_order = [c for c in FINAL_COL_ORDER if c in df_merged.columns]
        extra_cols = [c for c in df_merged.columns if c not in FINAL_COL_ORDER]
        df_final = df_merged[existing_order + extra_cols].copy()

        # v2.1.31：根据 field_scope 筛选导出字段
        #   '基础信息'：仅保留21个基础信息字段
        #   '仅净值'：仅保留6个净值字段
        #   '基础信息+净值'（默认）：保留全部27列
        if field_scope == '基础信息':
            scope_cols = [c for c in BASE_INFO_FIELDS if c in df_final.columns]
            df_final = df_final[scope_cols].copy()
            logger.info(f'  字段范围筛选: 基础信息（{len(scope_cols)} 列）')
        elif field_scope == '仅净值':
            scope_cols = [c for c in NET_WORTH_FIELDS if c in df_final.columns]
            df_final = df_final[scope_cols].copy()
            logger.info(f'  字段范围筛选: 仅净值（{len(scope_cols)} 列）')
        else:
            logger.info(f'  字段范围筛选: 基础信息+净值（{len(df_final.columns)} 列）')

        logger.info(f'  最终结果: {len(df_final)} 行 x {len(df_final.columns)} 列')

        # Step 8: 导出 Excel
        logger.info('[Step 8] 导出 Excel + 检查报告')
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')  # v1.2.0：规范37 标准 14 位时间戳（原 '%Y%m%d_%H%M%S' 致 is_export_artifact 不识别为标准产物）
        filename = f'{export_name}_导出_{timestamp}.xlsx'
        filepath = os.path.join(output_dir, filename)

        # 排序配置（v1.8 修复：用户确认"基础排序方式"后才能使用对应排序）
        # 默认排序 = 登记编码+销售代码升序（子产品维度默认）
        # 如调用方传入 sort_config 则使用调用方的配置（用户已确认）
        if sort_config is None:
            sort_config = {
                'sort_columns': [
                    ('登记编码', True),
                    ('发行机构销售代码', True),
                ],
                'description': '登记编码+销售代码升序（用户确认）',
                'user_overridable': False,  # 强制排序：用户已确认
                'tiered_sort': True,
            }
            logger.info(f'  使用默认排序: {sort_config["description"]}（基于"基础排序方式"确认项）')
        else:
            logger.info(f'  使用调用方传入的排序: {sort_config.get("description", sort_config.get("sort_columns"))}')

        # 顶部注释
        header_note = (
            f'数据来源说明：\n'
            f'  1. 净值数据来自 lh_dc_wealth_product_net_worth_history_{statistics_date[:4]}（按年分表）；\n'
            f'  2. 统计日期：{statistics_date}，每子产品取统计日期及之前的最新一条；\n'
            f'  3. 优先筛选 is_initial=0（披露净值），无数据回退 is_initial=1（成立净值）；\n'
            f'  4. 是否初始净值字段自动包含并中文转义。\n'
        )

        # v2.1.23 新增：子产品维度 main_flag 去重（方案 A 统一入口）
        # v2.1.18 修复：区间模式传 history_mode=True 跳过去重
        # 2026-08-21 修复：包式导入改平铺（与统一引导规范一致）
        from data_extraction_utils import dedupe_sub_product_by_main_flag
        df_final = dedupe_sub_product_by_main_flag(
            df_final, logger=logger, task_category='净值数据',
            history_mode=history_mode,
        )

        filepath = export_unified_excel(
            df_final,
            {},
            df_final,
            output_path=filepath,
            project_name=export_name if use_project_name else None,  # v1.2.0：批量适配器传 False 以避免交互式确认与多余子文件夹；v4.21 修复：export_name -> project_name
            sort_config=sort_config,
            auto_check=True,
            overview_config={
                # v5.0 修复：传入 issuers 白名单，让 R013 通过
                'issuers': target_org_abbrs,
            },
            overview_extra_info={
                'header_note': header_note,
                # §15 联动字段（v1.5）：透传到 _derive_check_spec_from_config
                'uniqueness_dimension': uniqueness_dimension,
                'uniqueness_composite_enabled': uniqueness_composite_enabled,
                'uniqueness_date_type': uniqueness_date_type,
                # v2.1.18 修复：透传用户确认的"唯一性检查字段组合"到 R012
                #   根因：之前未透传，导致 R012 回退到默认 2 字段（[登记编码, 发行机构销售代码]）
                #   修复：根据产品维度 + history_mode 动态生成 [子产品ID(+净值日期)]
                'uniqueness_fields': uniqueness_fields if uniqueness_fields else (
                    get_uniqueness_keys(dimension, history_mode) if dimension in ('sub', 'product') else ['登记编码', '发行机构销售代码']
                ),
            },
        )

        # 审计日志
        log_confirm_audit(
            'net_value_complete', 'success',
            {'statistics_date': statistics_date, 'org_type': org_type or str(org_id)},
            result={'records': len(df_final), 'columns': len(df_final.columns)},
            output_path=filepath,
        )

        logger.info(f'导出完成: {filepath}')
        return filepath

    except Exception as e:
        logger.error(f'导出失败: {e}')
        raise
    finally:
        try:
            db.condb.close()
        except Exception:
            pass


# ============================================================
# CLI 入口
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description=f'净值数据导出脚本 v{__version__}',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument('--org-type', type=str, default=None,
                        help='机构类型（如：合资理财公司）')
    parser.add_argument('--org-id', type=int, default=None,
                        help='机构ID（如：486）')
    parser.add_argument('--date', type=str, default=None,
                        help='统计日期 YYYY-MM-DD（默认：当前日期）')
    parser.add_argument('--name', type=str, default=None,
                        help='导出项目名称')
    parser.add_argument('--output', type=str, default=None,
                        help='输出目录')

    args = parser.parse_args()

    if not args.org_type and not args.org_id:
        parser.error('请指定 --org-type 或 --org-id')

    filepath = export_net_value_snapshot(
        org_type=args.org_type,
        org_id=args.org_id,
        statistics_date=args.date,
        export_name=args.name,
        output_dir=args.output,
    )

    if filepath:
        print(f'\n导出成功: {filepath}')
    else:
        print('\n导出失败')


if __name__ == '__main__':
    main()
