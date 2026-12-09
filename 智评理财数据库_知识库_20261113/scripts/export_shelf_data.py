#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_shelf_data - 指定银行"收益进阶-磐石·固收+"货架今年以来数据导出
（v2.2：银行机构必须由调用方显式传入，不设默认机构）

版本: v1.4.0
创建日期: 2026-07-21

任务：
  从民生银行手机银行APP的"收益进阶-磐石·固收+"货架中，
  提取今年以来（2026-01-01 起）的产品货架数据，关联基础库产品信息，
  导出为结构化 Excel（含导出概览页和数据检查报告）。

数据源：
  - lh_dc_wealth_app_shelf_label_data（APP 货架数据表，主表）
  - lh_dc_wealth_app_shelf_label_source（APP 货架体系表，货架层级）
  - lh_dc_wealth_sub_product（子产品表，通过 cross_db_join 关联）
  - lh_dc_wealth_product（母产品表，通过 cross_db_join 关联）
  - lh_dc_wealth_org（机构表，通过 cross_db_join 关联）
  - lh_cal_wealth_classification（分类表，通过 cross_db_join 关联）

筛选条件：
  - org_id = 由调用方显式传入（必填，不设默认机构）
  - shelf_label = '1034-7'（一级货架="收益进阶"，二级货架="磐石·固收+"）
  - spider_order = 1（每天第一次更新）
  - data_capture_time >= 'YYYY-01-01'（今年以来，YYYY 由调用方传入）
  - valid = 1

字段顺序规范（v1.2.0）：
  1. 基础库产品基本信息（21 个默认字段，按 DEFAULT_BASIC_FIELDS_ORDER 顺序）
  2. 销售银行、销售渠道
  3. 货架统计日期、第几次更新、货架标签
  4. 货架位置字段（一级货架、二级货架、三级货架、四级货架、货架顺序）
  5. 货架产品数据（代销机构销售代码、App产品名称、销售状态（原始/标准）、
     展示收益率类型、展示收益率分类、展示收益率、展示收益率下限/上限（%）、购买人次）

v1.2.0 优化说明：
  - 优化 2：货架统计日期使用 date 类型（去除时间部分，与产品实际成立日期格式一致）
  - 优化 3：销售状态（标准）字段修复——SQL 查询补充 sale_status_std 字段，
            并使用 field_value_maps 字典转义为中文（在售/不在售/无法确定）
  - 优化 4：新增"展示收益率分类"字段（根据展示收益率类型自动分类：收益/净值/其他/空值）
  - 优化 5：收益率提取规则——仅当"展示收益率分类"为"收益"时提取下限/上限，其他分类不提取
  - 优化 6：检查报告路径逻辑（单Sheet不创建子目录，多Sheet分项报告放子目录）

v1.3.0 优化说明：
  - 集成 shelf_data_utils 共享模块
  - 新增货架顺序正整数验证
  - 新增实际募集情况说明字段
  - Excel导出排序字段正整数格式显示

依据规范：
  - 规范 6/7/8/10/22/28/31/33/34/35/36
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
import kb_path  # noqa: E402

import pandas as pd
import mydb_module as mm
import my_log

# ============================================================
# 依赖模块导入
# ============================================================

# 集成检查报告共享运行时
from check_report_runtime import generate_shelf_check_report_bundle

# 集成 extract_numbers 标准化收益率提取
from data_extraction_utils import (
    extract_yield_range,
    extract_yield_value,
    query_by_ids,
    apply_dict_labels_batch,
    apply_yes_no_columns,
    apply_dict_labels,
    yes_no,
)
from field_value_maps import FIELD_VALUE_MAPS, apply_local_value_map

# 审计日志
from export_confirmation import log_confirm_audit
from export_overview import generate_shelf_export_overview
from path_manager import (
    get_default_export_root,
    resolve_check_path,
    resolve_export_path,
)

# 集成 cross_db_join 模块
from cross_db_join import (
    CrossDbJoinExecutor,
    CrossDbJoinSpec,
)

# 集成货架数据共享工具模块
from shelf_data_utils import (
    classify_yield_type as _classify_yield_type,
    apply_conditional_yield_range,
    validate_order_number,
    label_with_fallback as _label_with_fallback,
    yes_no_fallback as _yes_no_fallback,
    RAISING_CURRENCY_LOCAL_MAP,
    resolve_data_source,
    apply_default_sort_and_uniqueness_check,
    SHELF_DETAIL_SORT_CONFIG,
    SHELF_DETAIL_UNIQUE_FIELDS,
)


# ============================================================
# 任务常量
# ============================================================

# 目标银行（v2.2：不得在代码内默认机构；由调用方按用户提示词/确认项显式传入）
TARGET_ORG_ID = None
TARGET_BANK_NAME = None

# 货架标签（一级货架="收益进阶"，二级货架="磐石·固收+"）
TARGET_SHELF_LABEL = '1034-7'

# 采集频次（1=第一次）
SPIDER_ORDER = 1

# 数据起始日期（今年以来）—— v2.1.7：动态计算当前年的 1 月 1 日
DATE_START = datetime.now().strftime('%Y') + '-01-01'

# 数据库连接 key（APP 货架表实际存储在基础数据库中，经实际探测确认）
APP_DB_KEY = 'lh_dc_wealth_investment'   # APP 货架表所在库
BASE_DB_KEY = 'lh_dc_wealth_investment'  # 基础库所在库（同一库）

# 默认导出名称
DEFAULT_EXPORT_NAME = '货架数据导出'

# 收益率提取策略（用于排序的代表值）
YIELD_SORT_STRATEGY = 'lower'

# 募集币种本地映射兜底：使用 shelf_data_utils.RAISING_CURRENCY_LOCAL_MAP（共享模块统一管理）


# ============================================================
# 步骤 1：查询货架数据表（lh_dc_wealth_app_shelf_label_data）
# ============================================================

def query_shelf_label_data(db, org_id, shelf_label, spider_order, date_start,
                            logger=None):
    """查询指定银行指定货架的今年以来数据

    筛选条件：
      - org_id = 指定银行
      - shelf_label = 指定货架标签
      - spider_order = 指定采集频次
      - data_capture_time >= 指定起始日期
      - valid = 1

    Args:
        db: CMyDb 数据库连接
        org_id: 银行机构 id
        shelf_label: 货架标签（如 '1034-7'）
        spider_order: 采集频次（1=第一次，2=第二次）
        date_start: 起始日期 YYYY-MM-DD
        logger: 日志对象

    Returns:
        DataFrame: 货架数据
    """
    # 优化 3：SELECT 中补充 sale_status_std 字段（原查询遗漏导致"销售状态（标准）"始终为空）
    # 优化 9：补充 app_product_id 列（用于 App产品ID 导出 + 基础库 fallback 匹配）
    cols = (
        'id, org_id, sale_agency, product_code, app_product_id, product_name, sale_code, '
        'shelf_label, order_number, sale_status, sale_status_std, '
        'shelf_yield, shelf_yield_type, '
        'issuer_agency, num_of_purchase, data_capture_time, spider_order, '
        'create_time, update_time'
    )
    # 规范 8/10/31：valid=1 过滤，利用索引，禁止用 DATE() 函数包裹索引列
    sql = (
        f"SELECT {cols} FROM lh_dc_wealth_app_shelf_label_data "
        f"WHERE valid = 1 "
        f"AND org_id = {org_id} "
        f"AND shelf_label = '{shelf_label}' "
        f"AND spider_order = {spider_order} "
        f"AND data_capture_time >= '{date_start} 00:00:00' "
        f"ORDER BY data_capture_time, order_number"
    )
    if logger:
        logger.info(f'[货架数据] 查询 org_id={org_id}, shelf_label={shelf_label}, '
                    f'spider_order={spider_order}, date_start={date_start}')
    r = db.read_data(sql)
    df = pd.DataFrame(r) if r else pd.DataFrame()
    if logger:
        logger.info(f'  货架数据记录: {len(df)} 行')
    return df


# ============================================================
# 步骤 2：关联货架体系表（lh_dc_wealth_app_shelf_label_source）
# ============================================================

def enrich_shelf_label_source(df, db, org_id, shelf_label, logger=None):
    """关联 lh_dc_wealth_app_shelf_label_source 获取货架层级

    关联条件：
      - org_id 相同
      - shelf_label = shelf_label_mark
      - 日期区间匹配：(start_time IS NULL OR start_time <= data_capture_time)
                      AND (end_time IS NULL OR end_time >= data_capture_time)

    获取字段：l1shelf, l2shelf, l3shelf, l4shelf, shelf_label_source

    Args:
        df: 货架数据 DataFrame（需含 org_id, shelf_label, data_capture_time 列）
        db: CMyDb 数据库连接
        org_id: 银行机构 id
        shelf_label: 货架标签
        logger: 日志对象

    Returns:
        DataFrame: 关联货架层级后的 DataFrame
    """
    if df is None or df.empty:
        return df

    # 查询货架体系表（org_id + shelf_label_mark 匹配，valid=1）
    sql = (
        f"SELECT org_id, shelf_label_mark, shelf_label_source, "
        f"start_time, end_time, status, "
        f"l1shelf, l2shelf, l3shelf, l4shelf, note_text "
        f"FROM lh_dc_wealth_app_shelf_label_source "
        f"WHERE valid = 1 "
        f"AND org_id = {org_id} "
        f"AND shelf_label_mark = '{shelf_label}'"
    )
    if logger:
        logger.info(f'[货架体系] 查询 org_id={org_id}, shelf_label_mark={shelf_label}')
    r = db.read_data(sql)
    df_source = pd.DataFrame(r) if r else pd.DataFrame()

    if df_source.empty:
        if logger:
            logger.warn('[货架体系] 未查询到货架体系数据，跳过关联')
        return df

    if logger:
        logger.info(f'  货架体系记录: {len(df_source)} 行')

    # 字段加 src_ 前缀（保留 org_id 和 shelf_label_mark 作为关联键）
    rename_map = {c: f'src_{c}' for c in df_source.columns
                  if c not in ('org_id', 'shelf_label_mark')}
    df_source = df_source.rename(columns=rename_map)

    # 关联：org_id 相同 + shelf_label = shelf_label_mark
    df = df.merge(
        df_source,
        left_on=['org_id', 'shelf_label'],
        right_on=['org_id', 'shelf_label_mark'],
        how='left',
    )

    # 日期区间过滤：(start_time IS NULL OR start_time <= cap_date)
    #               AND (end_time IS NULL OR end_time >= cap_date)
    # start_time/end_time 为 varchar(10)，格式 'YYYY-MM-DD'，按字符串比较
    if 'data_capture_time' in df.columns:
        cap_date = pd.to_datetime(
            df['data_capture_time'], errors='coerce'
        ).dt.strftime('%Y-%m-%d')

        mask = pd.Series(True, index=df.index)
        if 'src_start_time' in df.columns:
            start_valid = df['src_start_time'].isna() | (df['src_start_time'] <= cap_date)
            mask &= start_valid
        if 'src_end_time' in df.columns:
            end_valid = df['src_end_time'].isna() | (df['src_end_time'] >= cap_date)
            mask &= end_valid

        before_count = len(df)
        df = df[mask].copy()
        if logger:
            logger.info(f'  日期区间过滤: {before_count} -> {len(df)} 行')

        # 去重：同一货架数据记录可能匹配多条体系记录，保留首条
        if 'id' in df.columns:
            df = df.drop_duplicates(subset=['id'], keep='first')

    if logger:
        logger.info(f'  货架体系关联后行数: {len(df)}')
    return df


# ============================================================
# 步骤 3：关联基础库产品信息（cross_db_join）
# ============================================================

def _enrich_base_library_fallback(df, base_db, logger=None):
    """基础库关联 Fallback：通过 app_product_id 补全主匹配失败的行

    当 (product_code, sale_code) 主匹配失败导致 sub_sub_id 为空时，
    使用 app_product_id 作为 fallback 路径补全基础库信息：

      shelf_label_data.app_product_id
        -> lh_dc_wealth_app_product_data.app_product_id（精确匹配）
          -> lh_dc_wealth_app_product_data.sub_id
            -> lh_dc_wealth_sub_product.sub_id（跨库关联）
              -> 完整基础库信息（sub_id, product_id, sub_product_name 等）

    Args:
        df: 主匹配后的 DataFrame（需含 app_product_id, sub_sub_id 列）
        base_db: 基础库 CMyDb 连接
        logger: 日志对象

    Returns:
        DataFrame: 补全后的 DataFrame
    """
    if df is None or df.empty:
        return df

    # 判断是否有主匹配失败的行
    has_sub_id = 'sub_sub_id' in df.columns
    has_app_pid = 'app_product_id' in df.columns

    if not has_app_pid:
        if logger:
            logger.info('[Fallback] 无 app_product_id 列，跳过 fallback')
        return df

    # 识别需要 fallback 的行：sub_sub_id 为空 且 app_product_id 非空
    if has_sub_id:
        need_fallback_mask = df['sub_sub_id'].isna() & df['app_product_id'].notna() & (df['app_product_id'].astype(str) != '')
    else:
        need_fallback_mask = df['app_product_id'].notna() & (df['app_product_id'].astype(str) != '')

    fallback_count = need_fallback_mask.sum()
    if fallback_count == 0:
        if logger:
            logger.info('[Fallback] 无需 fallback（主匹配全部命中或无 app_product_id）')
        return df

    if logger:
        logger.info(f'[Fallback] {fallback_count} 行主匹配失败，尝试 app_product_id fallback')

    # 获取待匹配的 app_product_id 列表
    app_pids = df.loc[need_fallback_mask, 'app_product_id'].dropna().astype(str).unique().tolist()
    if not app_pids:
        return df

    # Step 1: 查询 app_product_data 表，通过 app_product_id 获取 sub_id
    app_pids_str = "','".join(str(p).replace("'", "''") for p in app_pids)
    sql_app = (
        f"SELECT app_product_id, sub_id, product_code, sale_org_sale_code, match_type "
        f"FROM lh_dc_wealth_app_product_data "
        f"WHERE valid = 1 AND app_product_id IN ('{app_pids_str}') "
        f"AND sub_id IS NOT NULL AND sub_id != ''"
    )
    if logger:
        logger.info(f'[Fallback] 查询 app_product_data: {len(app_pids)} 个 app_product_id')
    r_app = base_db.read_data(sql_app)
    df_app = pd.DataFrame(r_app) if r_app else pd.DataFrame()

    if df_app.empty:
        if logger:
            logger.warn(f'[Fallback] app_product_data 未匹配到 sub_id')
        return df

    # 去重：同一 app_product_id 保留首条（match_type 优先为 1=匹配成功）
    if 'match_type' in df_app.columns:
        df_app = df_app.sort_values('match_type', ascending=False, na_position='last')
    df_app = df_app.drop_duplicates(subset=['app_product_id'], keep='first')

    if logger:
        logger.info(f'[Fallback] app_product_data 匹配到 {len(df_app)} 个 sub_id')

    # Step 2: 用 sub_id 查询 sub_product 表获取完整基础库信息
    sub_ids = df_app['sub_id'].dropna().astype(str).unique().tolist()
    if not sub_ids:
        return df

    df_sub_fallback = query_by_ids(
        base_db, 'lh_dc_wealth_sub_product', sub_ids, 'sub_id',
        batch_size=500,
        extra_cols='sub_id, product_id, product_code, sale_code, sub_product_name, '
                   'internal_rating, actual_start_date, actual_end_date, '
                   'min_holding_period, main_flag, is_initial, actual_raising_statement',
        where='valid = 1',
        use_log=logger,
    )

    if df_sub_fallback is None or df_sub_fallback.empty:
        if logger:
            logger.warn(f'[Fallback] sub_product 表未通过 sub_id 匹配到记录')
        return df

    # 去重
    df_sub_fallback = df_sub_fallback.sort_values('main_flag', ascending=False, na_position='last')
    df_sub_fallback = df_sub_fallback.drop_duplicates(subset=['sub_id'], keep='first')

    # 字段加 sub_ 前缀（与主匹配保持一致：sub_id -> sub_sub_id）
    rename_map = {c: f'sub_{c}' for c in df_sub_fallback.columns}
    df_sub_fallback = df_sub_fallback.rename(columns=rename_map)

    # 关联 app_product_data -> sub_product（通过 sub_id）
    # 注意：df_sub_fallback 的 sub_id 已被重命名为 sub_sub_id
    df_app_merged = df_app.merge(df_sub_fallback, left_on='sub_id', right_on='sub_sub_id', how='left', suffixes=('', '_sub'))

    # 只保留 fallback 需要的行（app_product_id -> sub_* 字段）
    df_app_merged = df_app_merged[['app_product_id'] +
                                  [c for c in df_app_merged.columns if c.startswith('sub_')]]

    # 关键修复：去重，确保每个 app_product_id 只有一行（取首个有效的 sub_id）
    # 在 df_app_merged 中，每个 app_product_id 可能有多个 sub_id 候选
    # 取 sub_sub_id 不为空的首行（基础库匹配成功的行）
    if 'sub_sub_id' in df_app_merged.columns:
        # 优先保留 sub_sub_id 不为空的行
        df_app_merged['_has_sub_id'] = df_app_merged['sub_sub_id'].notna()
        df_app_merged = df_app_merged.sort_values('_has_sub_id', ascending=False)
        df_app_merged = df_app_merged.drop_duplicates(subset=['app_product_id'], keep='first')
        df_app_merged = df_app_merged.drop(columns=['_has_sub_id'])
    else:
        df_app_merged = df_app_merged.drop_duplicates(subset=['app_product_id'], keep='first')

    # 去除已存在的 sub_ 列冲突（df 中已有但为空）
    # 策略：使用 map 高效填充（避免逐行循环）
    df = df.copy()

    # 先合并 app_product_id -> sub_* 映射（多对一会产生多个行时仅取首行）
    df_fallback_map = df_app_merged.set_index('app_product_id')

    # 对需要 fallback 的行，用 app_product_id 查找并填充 sub_* 字段
    fallback_rows_idx = df.loc[need_fallback_mask].index
    filled_count = 0
    for idx in fallback_rows_idx:
        app_pid_val = df.at[idx, 'app_product_id']
        if pd.isna(app_pid_val) or str(app_pid_val).strip() == '':
            continue
        app_pid_key = str(app_pid_val)
        if app_pid_key in df_fallback_map.index:
            # 使用 iloc[0] 避免 Series 歧义（多行同名时取首条）
            try:
                row_data = df_fallback_map.loc[app_pid_key]
                if isinstance(row_data, pd.DataFrame):
                    row_data = row_data.iloc[0]
                for col in df_fallback_map.columns:
                    if col not in df.columns:
                        continue
                    current_val = df.at[idx, col]
                    if pd.isna(current_val) or current_val == '':
                        new_val = row_data[col]
                        if pd.notna(new_val) and new_val != '':
                            df.at[idx, col] = new_val
                            if col == 'sub_sub_id':
                                filled_count += 1
            except Exception as e:
                if logger:
                    logger.warn(f'[Fallback] 单行填充异常: {e}')

    if logger:
        logger.info(f'[Fallback] 通过 app_product_id 补全 {filled_count}/{fallback_count} 行基础库信息')

    return df


def enrich_base_library_info(df, base_db, logger=None):
    """关联基础库产品信息（子产品表、母产品表、机构表、分类表）

    关联链：
      1. 子产品表（lh_dc_wealth_sub_product）：通过 product_code + sale_code 关联
         获取 sub_id, product_id, sub_product_name, sale_code, internal_rating,
         actual_start_date, actual_end_date, min_holding_period, main_flag, is_initial
      2. 母产品表（lh_dc_wealth_product）：通过 product_id 关联
         获取 product_name, raising_type, raising_currency, open_type, is_multi_share, org_id
      3. 机构表（lh_dc_wealth_org）：通过 org_id 关联
         获取 org_name, org_abbreviation, bank_classification
      4. 分类表（lh_cal_wealth_classification）：通过 product_id 关联
         获取 investment_type, lh_secondary_classification1

    注意：shelf_label_data 表无 sub_id 字段，通过 (product_code, sale_code) 关联子产品表。
          cross_db_join 仅支持单列关联，故第一步手动查询+merge，后续使用 cross_db_join。

    Args:
        df: 源 DataFrame（需含 product_code, sale_code 列）
        base_db: 基础库 CMyDb 连接
        logger: 日志对象

    Returns:
        DataFrame: 关联基础库信息后的 DataFrame
    """
    if df is None or df.empty:
        return df

    # 1. 关联子产品表（通过 product_code + sale_code）
    #    先通过 product_code 查询子产品表，再在内存中按 (product_code, sale_code) 精确匹配
    product_codes = df['product_code'].dropna().astype(str).unique().tolist()
    if not product_codes:
        if logger:
            logger.warn('[基础库关联] product_code 为空，跳过关联')
        return df

    if logger:
        logger.info(f'[基础库关联] 查询子产品表: {len(product_codes)} 个 product_code')
    df_sub = query_by_ids(
        base_db, 'lh_dc_wealth_sub_product', product_codes, 'product_code',
        batch_size=500,
        extra_cols='sub_id, product_id, product_code, sale_code, sub_product_name, '
                   'internal_rating, actual_start_date, actual_end_date, '
                   'min_holding_period, main_flag, is_initial, actual_raising_statement',
        where='valid = 1',
        use_log=logger,
    )

    if df_sub is not None and not df_sub.empty:
        # 按 (product_code, sale_code) 去重，保留 main_flag 最大的记录
        df_sub = df_sub.sort_values('main_flag', ascending=False, na_position='last')
        df_sub = df_sub.drop_duplicates(subset=['product_code', 'sale_code'], keep='first')

        # 非关联键字段加 sub_ 前缀
        # v2.1.3 修复：sale_code 必须也加 sub_ 前缀（与基础库 sub_sale_code 区分）
        #   - 保留：product_code（merge key）
        #   - 重命名：sale_code → sub_sale_code（避免与原 df 的 sale_code 冲突）
        rename_map = {c: f'sub_{c}' for c in df_sub.columns
                      if c != 'product_code'}
        df_sub = df_sub.rename(columns=rename_map)

        # 在 (product_code, sale_code) 上 left join
        # v2.1.3 修复：df_sub 中的 sale_code 已被重命名为 sub_sale_code
        #   所以 merge on 只有 product_code（sale_code 单独 left_on/right_on）
        df = df.merge(
            df_sub,
            left_on=['product_code', 'sale_code'],
            right_on=['product_code', 'sub_sale_code'],
            how='left',
        )
        if logger:
            matched = df['sub_sub_id'].notna().sum() if 'sub_sub_id' in df.columns else 0
            logger.info(f'  子产品表关联: {matched}/{len(df)} 行命中')
    else:
        if logger:
            logger.warn('[基础库关联] 子产品表未匹配到记录')

    # 1b. Fallback：主匹配失败的行，通过 app_product_id -> app_product_data.sub_id -> sub_product 关联
    df = _enrich_base_library_fallback(df, base_db, logger=logger)

    # 2-4. 使用 cross_db_join 链式关联母产品表、机构表、分类表

    # 2. 关联母产品表（通过 sub_product_id -> product.product_id）
    spec_product = CrossDbJoinSpec(
        source_col='sub_product_id',
        target_db_key=BASE_DB_KEY,
        target_table='lh_dc_wealth_product',
        target_fields=[
            'product_id', 'product_name', 'raising_type', 'raising_currency',
            'open_type', 'is_multi_share', 'org_id',
        ],
        target_col='product_id',
        field_prefix='product_',
        extra_where='valid = 1',
    )

    # 3. 关联机构表（通过 product_org_id -> org.id）
    spec_org = CrossDbJoinSpec(
        source_col='product_org_id',
        target_db_key=BASE_DB_KEY,
        target_table='lh_dc_wealth_org',
        target_fields=['id', 'org_name', 'org_abbreviation', 'bank_classification'],
        target_col='id',
        field_prefix='org_',
        extra_where='valid = 1',
    )

    # 4. 关联分类表（通过 sub_product_id -> classification.product_id）
    spec_classification = CrossDbJoinSpec(
        source_col='sub_product_id',
        target_db_key=BASE_DB_KEY,
        target_table='lh_cal_wealth_classification',
        target_fields=['product_id', 'investment_type', 'lh_secondary_classification1'],
        target_col='product_id',
        field_prefix='classification_',
        extra_where='valid = 1',
    )

    executor = CrossDbJoinExecutor(logger=logger)
    try:
        df = executor.join_multiple(df, [spec_product, spec_org, spec_classification])
    finally:
        executor.close()

    if logger:
        logger.info(f'[基础库关联] 完成，当前列数: {len(df.columns)}')
    return df


# ============================================================
# 步骤 4：字典翻译（参考 export_app_daily_products.py，原 export_app_yield_top10.py 已合并）
# ============================================================

def apply_dict_translations(df, db, logger=None):
    """手动应用字典翻译

    对基础库关联得到的原始字段值进行字典翻译。
    使用 data_extraction_utils.apply_dict_labels 查询字典表。

    字典翻译映射：
      - sub_internal_rating -> internal_rating
      - product_raising_type -> raising_type
      - product_raising_currency -> raising_currency
      - product_open_type -> open_type
      - org_bank_classification -> bank_classification
      - classification_investment_type -> investment_type

    布尔字段转是/否：
      - sub_main_flag
      - sub_is_initial
      - product_is_multi_share

    Args:
        df: 源 DataFrame
        db: CMyDb 数据库连接
        logger: 日志对象

    Returns:
        DataFrame: 添加了 _label 后缀翻译列的 DataFrame
    """
    if df is None or df.empty:
        return df

    # 字典翻译映射：[(列名, 字典类型名), ...]
    dict_mappings = [
        ('sub_internal_rating', 'internal_rating'),
        ('sub_actual_raising_statement', 'actual_raising_statement'),  # v2.1.1 新增
        ('product_raising_type', 'raising_type'),
        ('product_raising_currency', 'currency'),  # v2.2 修复：币种字典类型为 'currency'（非 'raising_currency'）
        ('product_open_type', 'open_type'),
        ('org_bank_classification', 'bank_classification'),
        ('classification_investment_type', 'investment_type'),
    ]

    # 布尔字段转是/否
    yes_no_cols = ['sub_main_flag', 'sub_is_initial', 'product_is_multi_share']

    # 逐个字段翻译，避免一个失败影响全部
    for source_col, dict_type in dict_mappings:
        if source_col not in df.columns:
            if logger:
                logger.warn(f'[字典翻译] 字段 {source_col} 不存在，跳过')
            continue
        try:
            df = apply_dict_labels(df, db, dict_type, source_col, use_log=logger)
        except Exception as e:
            if logger:
                logger.warn(f'[字典翻译] {source_col} 翻译失败: {e}')

    # 募集币种兜底逻辑：字典表无数据时使用本地映射补充
    if 'product_raising_currency_label' in df.columns and 'product_raising_currency' in df.columns:
        label_series = df['product_raising_currency_label']
        is_all_empty = label_series.isna().all() or (
            label_series.astype(str).str.strip() == ''
        ).all()
        if is_all_empty:
            if logger:
                logger.warn('[字典翻译] product_raising_currency 字典表无数据，使用本地映射补充')
            local_compat = {}
            for k, v in RAISING_CURRENCY_LOCAL_MAP.items():
                local_compat[k] = v
                local_compat[f'{k}.0'] = v
            df['product_raising_currency_label'] = df['product_raising_currency'].astype(str).map(local_compat)
            if logger:
                filled = df['product_raising_currency_label'].notna().sum()
                logger.info(f'  本地映射补充 {filled} 条募集币种')

    # 布尔字段逐个翻译
    for col in yes_no_cols:
        if col not in df.columns:
            continue
        try:
            df = apply_yes_no_columns(df, [col])
        except Exception as e:
            if logger:
                logger.warn(f'[布尔翻译] {col} 翻译失败: {e}')

    return df


# ============================================================
# 步骤 5：收益率提取（extract_yield_range）
# ============================================================

def extract_yields(df, logger=None):
    """使用 extract_yield_range 提取展示收益率下限/上限

    在 DataFrame 中增加：
      - '收益率下限': extract_yield_range 返回的下限
      - '收益率上限': extract_yield_range 返回的上限（已由底层实现降级处理）

    Args:
        df: 源 DataFrame（需含 shelf_yield 列）
        logger: 日志对象

    Returns:
        DataFrame: 添加了收益率下限/上限列的 DataFrame
    """
    if df is None or df.empty:
        return df

    df = df.copy()
    range_result = df['shelf_yield'].apply(lambda x: extract_yield_range(x))
    df['收益率下限'] = range_result.apply(lambda t: t[0] if t else None)
    df['收益率上限'] = range_result.apply(lambda t: t[1] if t else None)

    # 校验降级逻辑：上限为 None 但下限有值时记录告警
    if df['收益率上限'].isna().any() and df['收益率下限'].notna().any():
        if logger:
            logger.warn('部分记录的收益率上限为空但下限有值，请检查 extract_yield_range 降级逻辑')

    if logger:
        valid_count = df['收益率下限'].notna().sum()
        logger.info(f'[收益率提取] 有效下限: {valid_count}/{len(df)} 行')

    return df


# ============================================================
# 步骤 6：构建最终导出 DataFrame（字段顺序规范）
# ============================================================

def build_export_df(df, bank_name):
    """构建最终导出 DataFrame，含完整产品信息与货架数据

    字段顺序规范（v1.4.0）：
      1. 基础库产品基本信息（22 个字段，含 App产品ID，按规范顺序）
      2. 销售银行
      3. 销售渠道
      4. 货架统计日期
      5. 第几次更新
      6. 货架标签
      7. 一级货架、二级货架、三级货架、四级货架
      8. 货架顺序
      9. 代销机构销售代码（原"销售代码"）
     10. App产品名称（原"产品名称"）
     11. 销售状态（原始）、销售状态（标准）
     12. 展示收益率类型（原"收益率类型"）
     13. 展示收益率分类（优化 4 新增，根据展示收益率类型自动分类）
     14. 展示收益率（原"收益率取值"）
     15. 展示收益率下限（%）、展示收益率上限（%）（优化 5：仅"收益"分类才提取）
     16. 购买人次（原"申购人数"）

    优化说明（v1.2.0）：
      - 优化 1：字段名称标准化（销售代码->代销机构销售代码、收益率取值->展示收益率 等）
      - 优化 2：货架统计日期使用 date 类型（去除时间部分，与产品实际成立日期格式一致）
      - 优化 3：销售状态（标准）--SQL 补充 sale_status_std 字段并使用 FIELD_VALUE_MAPS
                字典转义（在售/不在售/无法确定）
      - 优化 4：新增"展示收益率分类"字段（根据展示收益率类型分类：收益/净值/其他/空值）
      - 优化 5：仅当"展示收益率分类"为"收益"时，提取并填充收益率下限/上限
      - 优化 6（历史）：发行机构销售代码回退到货架数据自带的 sale_code
      - 优化 7（历史）：移除冗余"登记编码(货架)"字段
      - 优化 8（历史）：移除重复"销售机构"和"发行机构(货架)"字段

    注意：
      - 布尔字段（是否初始份额/是否多份额/子产品主标识）使用 yes_no 转义。
      - 募集币种使用本地映射兜底。

    Args:
        df: 源 DataFrame（已完成基础库关联和字典翻译）
        bank_name: 销售银行名称

    Returns:
        DataFrame: 最终导出 DataFrame
    """
    if df is None or df.empty:
        return pd.DataFrame()

    df = df.copy()

    # 优化 2：货架统计日期使用 date 类型（去除时间部分，与产品实际成立日期格式一致）
    if 'data_capture_time' in df.columns:
        df['货架统计日期'] = pd.to_datetime(
            df['data_capture_time'], errors='coerce'
        ).dt.date
    else:
        df['货架统计日期'] = None

    # spider_order 转义（1 -> 第一次）
    if 'spider_order' in df.columns:
        df = apply_local_value_map(
            df, 'spider_order',
            FIELD_VALUE_MAPS.get('spider_order', {}),
            '第几次更新',
        )

    # 规范 §4.1（v2.1.3 修复）：发行机构销售代码**仅**使用基础库 sub_product.sale_code
    # 严禁回退到货架数据的 sale_code（那是代销机构销售代码）
    # 关键区分：
    #   - 发行机构销售代码 = sub_product.sale_code（基础库，子产品表）
    #   - 代销机构销售代码 = 货架详情表 sale_code / 每日货架表 sale_org_sale_code
    # 关联失败（sub_sale_code 为空）则保持空值，绝不回退
    issue_sale_code = df.get('sub_sale_code', '') if df.get('sub_sale_code') is not None else ''

    # ---- 优化 3/4/5：预计算导出字段（需在构建 out 之前准备）----

    # 优化 3：销售状态（标准）--从 shelf_label_data.sale_status_std 获取，
    #         并使用 field_value_maps 字典转义为中文（在售/不在售/无法确定）
    #         注意：FIELD_VALUE_MAPS 已在文件顶部导入，无需重复 import
    _sale_status_std_map = FIELD_VALUE_MAPS.get('sale_status_std', {})
    sale_status_std_raw = df.get('sale_status_std', '')
    if hasattr(sale_status_std_raw, 'astype'):
        sale_status_std_series = sale_status_std_raw.astype(str).map(_sale_status_std_map).fillna('')
    else:
        sale_status_std_series = ''

    # 优化 4：展示收益率分类（根据 shelf_yield_type 原始值分类）
    yield_type_raw = df.get('shelf_yield_type', '')
    if hasattr(yield_type_raw, 'apply'):
        yield_category = yield_type_raw.apply(_classify_yield_type)
    else:
        yield_category = ''

    # 优化 5：仅当"展示收益率分类"为"收益"时，提取并填充收益率下限/上限；
    #         对于"空值"/"净值"/"其他"分类，这两个字段不提取（保持为空）。
    if '收益率下限' in df.columns and '收益率上限' in df.columns and hasattr(yield_category, '__eq__'):
        yield_lower = df['收益率下限'].copy()
        yield_upper = df['收益率上限'].copy()
        # 分类非"收益"的位置置为 None
        yield_lower = yield_lower.where(yield_category == '收益', None)
        yield_upper = yield_upper.where(yield_category == '收益', None)
    else:
        yield_lower = df.get('收益率下限', '')
        yield_upper = df.get('收益率上限', '')

    # 按规范顺序构建导出字段（优化 2）
    out = pd.DataFrame({
        # 1. 基础库产品基本信息（21 个默认字段，按 DEFAULT_BASIC_FIELDS_ORDER 顺序）
        '产品ID': df.get('sub_product_id', ''),
        '子产品ID': df.get('sub_sub_id', ''),
        # 优化 9：新增 App产品ID（来源：货架详情表 app_product_id 字段，用于系统对接）
        'App产品ID': df.get('app_product_id', ''),
        '登记编码': df.get('product_code', ''),
        '发行机构销售代码': issue_sale_code,
        '母产品名称': df.get('product_product_name', ''),
        '子产品名称': df.get('sub_sub_product_name', ''),
        '发行机构类型': df.get('org_bank_classification_label', ''),
        # v2.1.5 修复：发行机构使用机构简称（org_abbreviation），与基础信息模块保持一致
        #   优先取机构简称，回退机构全称
        '发行机构': df.get('org_org_abbreviation', df.get('org_org_name', '')),
        '募集方式': _label_with_fallback(df, 'product_raising_type_label', 'product_raising_type'),
        '产品实际成立日期': df.get('sub_actual_start_date', ''),
        '产品实际结束日期': df.get('sub_actual_end_date', ''),
        '实际募集情况说明': df.get('sub_actual_raising_statement_label', 
                              df.get('sub_actual_raising_statement', '')),
        '风险等级': df.get('sub_internal_rating_label',
                              df.get('sub_internal_rating', '')),
        '投资性质': df.get('classification_investment_type_label',
                              df.get('classification_investment_type', '')),
        '投资性质二级': df.get('classification_lh_secondary_classification1', ''),
        '开放类型': _label_with_fallback(df, 'product_open_type_label', 'product_open_type'),
        '募集币种': _label_with_fallback(df, 'product_raising_currency_label', 'product_raising_currency'),
        # v2.1.4 修复：统一字段名为"最短持有期限（天）"（v2.1.4 文档规范）
        '最短持有期限（天）': df.get('sub_min_holding_period', ''),
        '是否初始份额': _yes_no_fallback(df, 'sub_is_initial_label', 'sub_is_initial'),
        '是否多份额': _yes_no_fallback(df, 'product_is_multi_share_label', 'product_is_multi_share'),
        '子产品主标识': _yes_no_fallback(df, 'sub_main_flag_label', 'sub_main_flag'),

        # 2. 销售银行（v2.1.5 修复：使用 detail 表的 sale_agency 字段，区分"招商银行"和"招商企业银行"）
        # 3. 销售渠道（v2.1.5 修复：使用体系表的 app_name 字段，区分"招商银行"和"招商企业银行"）
        #    注意：app_name 在 export_shelf_order_cmb.py 中被重命名为 src_app_name
        '销售银行': df.get('sale_agency', bank_name) if 'sale_agency' in df.columns else bank_name,
        '销售渠道': df.get('src_app_name', df.get('app_name', bank_name)) if ('src_app_name' in df.columns or 'app_name' in df.columns) else bank_name,

        # 4. 货架统计日期（date 类型，优化 2）
        '货架统计日期': df['货架统计日期'],

        # 5. 第几次更新
        '第几次更新': df.get('第几次更新', ''),

        # 6. 货架标签
        '货架标签': df.get('shelf_label', ''),

        # 7. 货架位置字段
        '一级货架': df.get('src_l1shelf', ''),
        '二级货架': df.get('src_l2shelf', ''),
        '三级货架': df.get('src_l3shelf', ''),
        '四级货架': df.get('src_l4shelf', ''),

        # 8. 货架顺序（验证为正整数，来源：每日货架详情表 order_number 字段）
        '货架顺序': validate_order_number(df.get('order_number', '')) if hasattr(df.get('order_number', ''), 'apply') else df.get('order_number', ''),

        # 9. 代销机构销售代码（原"销售代码"，优化 1）
        '代销机构销售代码': df.get('sale_code', ''),

        # 10. App产品名称（原"产品名称"，优化 1）
        'App产品名称': df.get('product_name', ''),

        # 11. 销售状态（原始）- 来自 shelf_label_data.sale_status（优化 1）
        '销售状态（原始）': df.get('sale_status', ''),
        # 优化 3：销售状态（标准）- 从 shelf_label_data.sale_status_std 获取，
        #        并使用 FIELD_VALUE_MAPS 字典转义为中文（在售/不在售/无法确定）
        '销售状态（标准）': sale_status_std_series,

        # 12. 展示收益率类型（原"收益率类型"，优化 1）
        '展示收益率类型': df.get('shelf_yield_type', ''),

        # 13. 展示收益率分类（优化 4 新增，根据展示收益率类型自动分类：收益/净值/其他/空值）
        '展示收益率分类': yield_category,

        # 14. 展示收益率（原"收益率取值"，优化 1）
        '展示收益率': df.get('shelf_yield', ''),

        # 15. 展示收益率下限/上限（优化 2：使用全角括号"（%）"）
        #     优化 5：仅当"展示收益率分类"为"收益"时填充，其他分类不提取（为空）
        '展示收益率下限（%）': yield_lower,
        '展示收益率上限（%）': yield_upper,

        # 16. 购买人次（原"申购人数"，优化 1）
        '购买人次': df.get('num_of_purchase', ''),
    })

    # 规范 §5.5：货架默认值填充（仅二级/三级/四级货架填"--"，其他字段不自动填充）
    # 关键：此规则下沉到 build_export_df 内部，所有调用者（export_shelf_data.py / export_shelf_order_cmb.py）
    # 都自动应用，避免重复犯错误
    for col in ['二级货架', '三级货架', '四级货架']:
        if col in out.columns:
            out[col] = out[col].fillna('--').replace('', '--')

    return out


# ============================================================
# 步骤 7：导出概览 Sheet（参考 export_app_yield_top10.py）
# ============================================================

def build_overview_sheet(ws=None, export_name=DEFAULT_EXPORT_NAME, timestamp='',
                        org_id=TARGET_ORG_ID, bank_name=TARGET_BANK_NAME,
                        shelf_label=TARGET_SHELF_LABEL, date_start=DATE_START,
                        customer_sheet_count=1, total_records=0, logger=None,
                        org_scope=None, stats_date=None, output_result_path='',
                        overview_result_path='', wb=None, output_path='',
                        df_summary=None):
    """通过共享包装器生成货架导出概览。

    兼容历史调用方式：允许旧代码继续传入 `ws`，但实际概览内容统一委托
    `generate_shelf_export_overview()` 生成，避免本地重复维护。
    """
    workbook = wb or (ws.parent if ws is not None else None)
    resolved_output_path = output_path or output_result_path or os.path.abspath(
        f'{export_name}_导出.xlsx'
    )
    resolved_org_scope = org_scope or f'{bank_name}（org_id={org_id}）'
    resolved_stats_date = stats_date or date_start
    resolved_overview_path = overview_result_path or (
        os.path.splitext(os.path.abspath(resolved_output_path))[0] + '_概览.md'
    )

    summary_df = df_summary if df_summary is not None else pd.DataFrame(
        index=range(total_records)
    )

    return generate_shelf_export_overview(
        wb=workbook,
        output_path=resolved_output_path,
        export_name=export_name,
        df_summary=summary_df,
        org_scope=resolved_org_scope,
        stats_date=resolved_stats_date,
        data_source='APP货架数据表（lh_dc_wealth_app_shelf_label_data）',
        base_join_desc='子产品表、母产品表、机构表、分类表',
        sheet_count=customer_sheet_count,
        total_records=total_records,
        date_range=f'{date_start} 至今',
        filter_rule=(
            f'org_id={org_id} AND shelf_label={shelf_label} AND '
            f'spider_order={SPIDER_ORDER} AND data_capture_time>={date_start} AND valid=1'
        ),
        export_scope=f'{bank_name}（org_id={org_id}）/{shelf_label}',
        extra_info={
            '生成时间': timestamp,
            '目标银行': f'{bank_name}（org_id={org_id}）',
            '货架标签': f'{shelf_label}（一级货架=收益进阶，二级货架=磐石·固收+）',
            '数据起始日期': date_start,
            '采集频次': f'spider_order={SPIDER_ORDER}（第一次更新）',
            '货架层级来源': 'APP货架体系表（lh_dc_wealth_app_shelf_label_source）',
            '字段说明': '产品实际结束日期为空属正常现象：产品均在存续期，actual_end_date 字段在产品到期清算后才填充',
            '导出内容说明': (
                f'本次导出包含{bank_name}手机银行APP渠道"{shelf_label}"货架'
                f'（一级货架="收益进阶"，二级货架="磐石·固收+"）'
                f'自{date_start}以来的产品货架数据。'
                f'导出结果包含基础库产品基本信息（22个字段，含App产品ID）、货架位置信息和货架产品数据'
                f'（代销机构销售代码、App产品名称、销售状态（原始/标准）、展示收益率等）。'
            ),
            '概览结果路径': resolved_overview_path,
        },
    )


# ============================================================
# 步骤 8-9：数据检查报告共享包装器
# ============================================================

def build_check_report_bundle(*, xlsx_path, export_dir, export_name, timestamp,
                              all_sheets, customer_sheet_count, total_records,
                              date_start, logger=None):
    """构建货架导出的检查报告包并委托共享运行时执行。"""
    basic_info_rows = [
        ('导出名称', export_name),
        ('目标银行', f'{TARGET_BANK_NAME}（org_id={TARGET_ORG_ID}）'),
        ('货架标签', f'{TARGET_SHELF_LABEL}（收益进阶-磐石·固收+）'),
        ('数据起始日期', date_start),
        ('采集频次', f'spider_order={SPIDER_ORDER}（第一次更新）'),
        ('数据来源', 'APP货架数据表（lh_dc_wealth_app_shelf_label_data）'),
        ('货架层级来源', 'APP货架体系表（lh_dc_wealth_app_shelf_label_source）'),
        ('基础库关联', '子产品表、母产品表、机构表、分类表'),
        (
            '筛选规则',
            f'org_id={TARGET_ORG_ID} AND shelf_label={TARGET_SHELF_LABEL} '
            f'AND spider_order={SPIDER_ORDER} '
            f'AND data_capture_time>={date_start} AND valid=1',
        ),
        ('检查范围', f'{len(all_sheets)} 个 sheet'),
        ('sheet页数量', str(customer_sheet_count)),
        ('总记录数', str(total_records)),
    ]
    return generate_shelf_check_report_bundle(
        xlsx_path=xlsx_path,
        export_dir=export_dir,
        export_name=export_name,
        timestamp=timestamp,
        all_sheets=all_sheets,
        basic_info_rows=basic_info_rows,
        excluded_sheet_names=set(),
        logger=logger,
    )


# ============================================================
# 主流程
# ============================================================

def main(export_name=DEFAULT_EXPORT_NAME,
         date_start=DATE_START,
         interactive=False,
         sub_id_whitelist=None,  # v1.5.0 新增：指定产品 sub_id 白名单（货架粒度后置过滤）
         org_id=None,            # v2.2：必填，由调用方按用户给定机构显式传入
         bank_name=None):        # v2.2：必填，机构名称（用于概览/日志/检查）
    """主流程

    完整执行货架数据导出流程：
      1. 查询货架数据表（lh_dc_wealth_app_shelf_label_data）
      2. 关联货架体系表获取货架层级
      3. 关联基础库产品信息（cross_db_join）
      4. 字典翻译
      5. 收益率提取
      6. 构建导出 DataFrame
      7. 导出 Excel（含导出概览页）
      8. 分 sheet 数据检查
      9. 合并检查报告

    Args:
        export_name: 本次导出名称（作为输出文件夹名）
        date_start: 数据起始日期 YYYY-MM-DD
        interactive: 是否交互模式（保留参数，未使用）

    Returns:
        Optional[str]: 导出文件路径，失败返回 None
    """
    if not org_id or not bank_name:
        raise ValueError(
            '机构范围未指定：货架数据导出必须由调用方显式传入 org_id 与 bank_name'
            '（来自用户提示词或确认项），代码不提供默认机构'
        )
    global TARGET_ORG_ID, TARGET_BANK_NAME
    TARGET_ORG_ID = int(org_id)
    TARGET_BANK_NAME = str(bank_name)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    logger = my_log.MyLogger(name=f'shelf_data_v{__version__}_{timestamp}')

    logger.info('=' * 70)
    logger.info(f'{TARGET_BANK_NAME}货架数据导出 v{__version__}: {TARGET_SHELF_LABEL} 自 {date_start} 起')
    logger.info(f'本次导出名称: {export_name}')
    logger.info(f'目标银行: {TARGET_BANK_NAME}（org_id={TARGET_ORG_ID}）')
    logger.info(f'货架标签: {TARGET_SHELF_LABEL}（收益进阶-磐石·固收+）')
    logger.info('=' * 70)

    # ============================================================
    # 文件路径与命名规范（统一走 path_manager）
    # ============================================================
    EXPORT_ROOT = get_default_export_root()
    EXPORT_DIR = os.path.join(EXPORT_ROOT, export_name)
    EXPORT_XLSX = resolve_export_path(
        export_name, f'{export_name}_导出_{timestamp}.xlsx'
    )
    CHECK_REPORT = resolve_check_path(
        export_name, f'{export_name}_检查_{timestamp}.md'
    )

    # 审计配置
    audit_config = {
        'product_dimension': 'sub',
        'target_date': f'{date_start}~至今',
        'org_scope': f'{TARGET_BANK_NAME}（org_id={TARGET_ORG_ID}）',
        'export_scope': f'shelf_label={TARGET_SHELF_LABEL}, spider_order={SPIDER_ORDER}',
        'data_source': 'APP货架数据表（lh_dc_wealth_investment）',
        'export_name': export_name,
        'export_xlsx_path': EXPORT_XLSX,
        'check_report_path': CHECK_REPORT,
    }

    logger.info(f'输出目录: {EXPORT_DIR}')
    logger.info(f'导出文件: {EXPORT_XLSX}')
    logger.info(f'检查报告: {CHECK_REPORT}')

    log_confirm_audit('shelf_data_confirm', 'confirmed', audit_config)

    # 确保输出目录存在
    os.makedirs(EXPORT_DIR, exist_ok=True)

    # 连接数据库
    app_db = mm.CMyDb(dbname=APP_DB_KEY)
    app_db.connect_db()
    base_db = mm.CMyDb(dbname=BASE_DB_KEY)
    base_db.connect_db()

    try:
        # Step 1: 查询货架数据表
        logger.info('[Step 1] 查询货架数据表')
        df = query_shelf_label_data(
            app_db, TARGET_ORG_ID, TARGET_SHELF_LABEL, SPIDER_ORDER,
            date_start, logger=logger,
        )
        if df.empty:
            logger.warn('货架数据为空，终止导出')
            print('货架数据为空，未生成导出文件')
            return None

        original_count = len(df)

        # Step 2: 关联货架体系表获取货架层级
        logger.info('[Step 2] 关联货架体系表')
        df = enrich_shelf_label_source(
            df, app_db, TARGET_ORG_ID, TARGET_SHELF_LABEL, logger=logger,
        )

        # Step 3: 关联基础库产品信息
        logger.info('[Step 3] 关联基础库产品信息')
        df = enrich_base_library_info(df, base_db, logger=logger)

        # Step 4: 字典翻译
        logger.info('[Step 4] 字典翻译')
        df = apply_dict_translations(df, base_db, logger=logger)

        # Step 5: 收益率提取
        logger.info('[Step 5] 收益率提取')
        df = extract_yields(df, logger=logger)

        # Step 6: 构建导出 DataFrame
        logger.info('[Step 6] 构建导出 DataFrame')
        out_df = build_export_df(df, TARGET_BANK_NAME)
        if out_df.empty:
            logger.warn('导出 DataFrame 为空，终止导出')
            print('导出 DataFrame 为空，未生成导出文件')
            return None
        # v1.5.0：指定产品 sub_id 白名单——货架为"货架位次"粒度，子产品ID 为派生列；
        #   应用白名单即仅保留清单内产品的货架行（未匹配行/空 sub_id 行被剔除）。
        if sub_id_whitelist:
            _wl_col = next((c for c in ('子产品ID', 'sub_id') if c in out_df.columns), None)
            if _wl_col is None:
                raise ValueError('货架数据在指定产品范围下缺少子产品ID列，无法按白名单限定')
            _allow = {str(s) for s in sub_id_whitelist}
            _before = len(out_df)
            out_df = out_df[out_df[_wl_col].astype(str).isin(_allow)].reset_index(drop=True)
            logger.info(f'[指定产品范围] 货架行白名单过滤: {_before} -> {len(out_df)}')
            if out_df.empty:
                logger.warn('指定产品范围内无货架记录，终止导出')
                return None
        # 注意：build_export_df 内部已自动应用规范 §5.5（货架默认值填充）
        # 二/三/四级货架空值已自动填 "--"

        # Step 6.1/6.2: 货架详情表默认排序 + 唯一性检查（自动执行，不作为确认环节）
        #   口径（shelf_data_utils v1.4.0，唯一权威 = SHELF_DETAIL_SORT_CONFIG / _UNIQUE_FIELDS）：
        #     销售银行 → 销售渠道 → 货架统计日期 → 第几次更新 → 一级货架 → 二级货架 → 三级货架 → 四级货架 → 货架顺序（全升序）
        #   唯一性检查字段与排序字段一致；发现重复仅告警，不阻断导出。
        out_df = apply_default_sort_and_uniqueness_check(
            out_df,
            SHELF_DETAIL_SORT_CONFIG,
            SHELF_DETAIL_UNIQUE_FIELDS,
            logger=logger,
            table_label='货架详情表',
        )

        sheet_name = '磐石·固收+货架数据'[:31]  # Excel sheet 名长度限制 31
        all_sheets = {sheet_name: out_df}

        # Step 7: 导出 Excel（含导出概览页）
        logger.info('[Step 7] 导出 Excel（含导出概览页）')
        xlsx_path = EXPORT_XLSX

        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment

        wb = Workbook()
        wb.remove(wb.active)

        # 导出概览 Sheet（由共享包装器统一写入 Excel/MD）
        customer_sheet_count = len(all_sheets)
        build_overview_sheet(
            wb=wb,
            output_path=xlsx_path,
            export_name=export_name,
            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            org_id=TARGET_ORG_ID,
            bank_name=TARGET_BANK_NAME,
            shelf_label=TARGET_SHELF_LABEL,
            date_start=date_start,
            customer_sheet_count=customer_sheet_count,
            total_records=len(out_df),
            df_summary=out_df,
            logger=logger,
        )

        # 各数据 sheet（header 在第 1 行，便于检查模块读取）
        for sn, df_sheet in all_sheets.items():
            ws = wb.create_sheet(sn)

            # 表头（第 1 行）
            for j, col in enumerate(df_sheet.columns, start=1):
                cell = ws.cell(row=1, column=j, value=col)
                cell.font = Font(bold=True, color='FFFFFF')
                cell.fill = PatternFill('solid', fgColor='4472C4')
                cell.alignment = Alignment(horizontal='center')

            # 数据（第 2 行起）
            # 优化 2：日期字段列名集合，需设置 number_format 去除时间部分
            date_cols = {'货架统计日期', '产品实际成立日期', '产品实际结束日期'}
            for i, row in enumerate(df_sheet.itertuples(index=False), start=2):
                for j, val in enumerate(row, start=1):
                    cell = ws.cell(row=i, column=j, value=val)
                    col_name = df_sheet.columns[j - 1]
                    # 数值列格式化（优化 2：字段名使用全角括号"（%）"）
                    if col_name in ('展示收益率下限（%）', '展示收益率上限（%）') \
                            and isinstance(val, (int, float)):
                        cell.number_format = '0.00'
                    # 优化 2：日期列格式化（仅显示日期，不显示时间部分）
                    if col_name in date_cols and val is not None:
                        cell.number_format = 'yyyy-mm-dd'
                    # 货架顺序：正整数格式显示
                    if col_name == '货架顺序' and val is not None:
                        cell.number_format = '0'

            # 列宽
            for j, col in enumerate(df_sheet.columns, start=1):
                try:
                    max_len = max(
                        len(str(col)),
                        df_sheet[col].astype(str).str.len().max() if len(df_sheet) > 0 else 0,
                    )
                except Exception:
                    max_len = len(str(col))
                col_letter = chr(64 + j) if j <= 26 else 'A'
                ws.column_dimensions[col_letter].width = min(max_len + 4, 30)

        # 写入 Excel 元数据（便于检查模块读取表头行）
        wb.properties.title = f'header_row=1;protocol_version=v1.0;generated_at={timestamp}'

        # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
        from disclaimer_sheet import add_disclaimer_sheet
        add_disclaimer_sheet(wb)

        wb.save(xlsx_path)

        # 输出统计
        total_records = sum(len(df_s) for df_s in all_sheets.values())
        print()
        print('=' * 70)
        print(f'导出完成（v{__version__}）')
        print('=' * 70)
        print(f'本次导出名称: {export_name}')
        print(f'输出目录: {os.path.abspath(EXPORT_DIR)}')
        print(f'输出文件: {os.path.abspath(xlsx_path)}')
        print(f'文件大小: {os.path.getsize(xlsx_path) / 1024:.2f} KB')
        print(f'交付客户 Sheet 数: {customer_sheet_count}（含 {len(all_sheets)} 个数据页）')
        print(f'Excel 总 Sheet 数: {len(wb.sheetnames)}（含导出概览页）')
        print(f'总记录数: {total_records}')
        print(f'原始货架数据记录: {original_count}')

        log_confirm_audit(
            'shelf_data_complete', 'success', audit_config,
            result={'customer_sheets': customer_sheet_count,
                    'total_sheets': len(wb.sheetnames),
                    'records': total_records},
            output_path=xlsx_path,
        )

        # ============================================================
        # Step 8-9: 分 sheet 数据检查 + 合并检查报告
        # ============================================================
        logger.info('[Step 8-9] 分 sheet 执行数据检查并合并报告')
        report_bundle = build_check_report_bundle(
            xlsx_path=xlsx_path,
            export_dir=EXPORT_DIR,
            export_name=export_name,
            timestamp=timestamp,
            all_sheets=all_sheets,
            customer_sheet_count=customer_sheet_count,
            total_records=total_records,
            date_start=date_start,
            logger=logger,
        )
        if report_bundle['check_reports']:
            logger.info(f'合并检查报告: {report_bundle["merged_report_path"]}')
            print(f'检查报告: {os.path.abspath(report_bundle["merged_report_path"])}')
        else:
            logger.warn('无 sheet 检查报告生成')

        return xlsx_path

    except Exception as e:
        logger.error(f'导出失败: {e}')
        import traceback
        logger.error(traceback.format_exc())
        log_confirm_audit('shelf_data_error', 'failed', audit_config, result=str(e))
        raise
    finally:
        try:
            app_db.condb.close()
            base_db.condb.close()
        except Exception as e:
            if logger:
                logger.warn(f'关闭数据库连接时异常: {e}')


# ============================================================
# 命令行入口
# ============================================================

if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description=f'指定银行"收益进阶-磐石·固收+"货架今年以来数据导出（v{__version__}；机构必填）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f'''
版本: v{__version__}

数据来源:
  - lh_dc_wealth_app_shelf_label_data（APP 货架数据表）
  - lh_dc_wealth_app_shelf_label_source（APP 货架体系表）
  - 基础库（子产品表、母产品表、机构表、分类表）

筛选条件（机构由 --org-id/--bank-name 必填指定）:
  - org_id = 由用户确认（不设默认机构）
  - shelf_label = '{TARGET_SHELF_LABEL}'（收益进阶-磐石·固收+）
  - spider_order = {SPIDER_ORDER}（第一次更新）
  - data_capture_time >= '{DATE_START}'（今年以来）
  - valid = 1

示例:
  python export_shelf_data.py
  python export_shelf_data.py --export-name 自定义导出名称
  python export_shelf_data.py --date-start 2026-01-01
        ''',
    )
    parser.add_argument('--export-name', default=DEFAULT_EXPORT_NAME,
                        help=f'本次导出名称（作为输出文件夹名），默认 {DEFAULT_EXPORT_NAME}')
    parser.add_argument('--date-start', default=DATE_START,
                        help=f'数据起始日期 YYYY-MM-DD，默认 {DATE_START}')
    parser.add_argument('--interactive', action='store_true',
                        help='交互模式（保留参数，未使用）')
    parser.add_argument('--org-id', type=int, required=True,
                        help='目标银行机构 ID（必填，不设默认机构）')
    parser.add_argument('--bank-name', required=True,
                        help='目标银行名称（必填，用于概览/日志/检查）')
    parser.add_argument('--version', action='version',
                        version=f'export_shelf_data v{__version__}')
    args = parser.parse_args()

    main(
        export_name=args.export_name,
        date_start=args.date_start,
        interactive=args.interactive,
        org_id=args.org_id,
        bank_name=args.bank_name,
    )
