#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_underlying_asset_v2 - 底层资产导出 v3.3（产品维度下沉：子产品 / 母产品）

版本: v3.3
创建日期: 2026-07-25
最后更新: 2026-09-17

v3.3 变更（2026-09-17，产品维度下沉）：
  1. 新增 `product_dimension` 形参（'sub' 默认 / 'product'），并在
     `_merge_with_invest_type()` / `build_merged_prop()` / 落盘去重分支贯通。
  2. 母产品维度（'product'）按《数据提取规范》规范 47 取代表性子产品：
     排序 子产品主标识 DESC → 是否初始份额 DESC → 子产品ID ASC，
     去重键 = 登记编码 + 底层资产统计日期 + 底层资产序号（+ 投资方式），
     每母产品仅保留一条代表行（原实现恒按子产品维度，含发行机构销售代码，
     母产品维度请求无法生效——A0 注册表早已登记底层资产的母产品维度默认口径）。
  3. 子产品维度（'sub'）行为完全不变（向后兼容）。

v3.2 修复（2026-08-04，全主题审计）：
  1. 无资产记录产品保留基础信息行（用户原则"所有导出保留产品行"）：
     底层资产为"产品 × 资产明细"结构，每张表查询后以待查 product_ids 为基准
     差集补行——无资产记录产品导出一行基础信息（资产字段置空），不再被丢弃。

v2.0 重大变更（依据用户需求）：
  1. 双重强制确认：导出类型（分布/底层资产详情/两者都） + 投资类型（直接/间接/两者都）
  2. 字段重命名（v1.x → v2.0）：
     - 金额（元） → 底层资产成本/市值/分类金额（万元）
     - 资产占比（%） → 底层资产的资产净值/总值占比（%）
  3. 单位转换：元 → 万元（÷10000）
  4. 资产分类空值处理：一/二/三/四级分类空值 → "--"
  5. 未来日期检查：asset_date 禁止为未来日期

数据源（基础库 lh_dc_wealth_investment）：
  - lh_dc_wealth_asset_direct_prop         底层投资组合占比（直接投资）
  - lh_dc_wealth_asset_penetrating_prop    底层投资组合占比（穿透投资）
  - lh_dc_wealth_asset_direct_details      底层资产详情（直接投资）
  - lh_dc_wealth_asset_details             底层资产详情（穿透投资）

使用方式：
    from export_underlying_asset_v2 import export_underlying_asset
    result = export_underlying_asset(
        org_ids=org_ids,          # 由用户确认的机构 ID 列表（必填）
        target_date='YYYY-MM-DD',
        export_type='both',      # 分布+底层资产详情
        invest_type='both',      # 直接+间接
        non_interactive=True,
        product_dimension='sub',  # 'sub' 子产品维度（默认）/ 'product' 母产品维度
    )
"""

import importlib.util
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict

import pandas as pd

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

import mydb_module as mm
from export_confirmation import (
    confirm_asset_both_types,
    confirm_asset_export_type,
    confirm_asset_invest_type,
    resolve_asset_tables,
    get_asset_default_config,
    validate_asset_date_not_future,
    ASSET_EXPORT_PROP,
    ASSET_EXPORT_TOP10,
    ASSET_EXPORT_BOTH,
    ASSET_INVEST_DIRECT,
    ASSET_INVEST_PENETRATING,
    ASSET_INVEST_BOTH,
)


# ============================================================
# 配置常量
# ============================================================

DB_NAME = 'lh_dc_wealth_investment'
BATCH_SIZE = 500

# 前十大底层资产字段顺序（v3.1 规范）
TOP10_FIELD_ORDER = [
    # 基础库基本信息（21 个默认字段）
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额', '子产品主标识',
    # 底层资产字段
    # v2.1.21：投资方式列位于底层资产统计日期之前（仅合并模式生效）
    '投资方式',
    '底层资产统计日期',
    '底层资产序号',
    '一级资产分类', '二级资产分类', '三级资产分类', '四级资产分类',
    '资产代码',
    '底层资产名称', '底层资产全称',
    '底层资产成本（万元）', '底层资产市值（万元）',
    '底层资产的资产总值占比（%）', '底层资产的资产净值占比（%）',
    '资产识别码',
]

# 底层资产分类字段顺序（v3.1 规范）
PROP_FIELD_ORDER = [
    # 基础库基本信息（21 个默认字段）
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额', '子产品主标识',
    # 底层资产字段
    # v2.1.22：投资方式列位于底层资产统计日期之前（合并模式生效，与 TOP10_FIELD_ORDER 对齐）
    '投资方式',
    '底层资产统计日期',
    '底层资产序号',
    '一级资产分类', '二级资产分类', '三级资产分类', '四级资产分类',
    '底层资产分类（原始值）',
    '底层资产分类金额（万元）',
    '底层资产分类的资产总值占比（%）',
    '底层资产分类的资产净值占比（%）',
]


# ============================================================
# Step 1: 字段转换与空值处理
# ============================================================

def fill_classify_with_dash(df, logger=None):
    """资产分类字段空值填充为 '--'（v2.0 规范）

    规则：一级/二级/三级/四级资产分类，如导出后为空值，统一使用 "--" 填充。
    包括 None、NaN、空字符串、字符串 "0"（表示无下级分类）。

    Args:
        df: 待处理 DataFrame
        logger: 日志对象

    Returns:
        DataFrame: 处理后的 DataFrame
    """
    classify_cols = ['一级资产分类', '二级资产分类', '三级资产分类', '四级资产分类']
    count = 0
    for col in classify_cols:
        if col not in df.columns:
            continue
        # 标记前统计
        before = df[col].isna().sum() + (df[col].astype(str) == '0').sum()
        # 填充
        df[col] = df[col].fillna('--')
        df.loc[df[col].astype(str).str.strip() == '', col] = '--'
        # 数字 0 表示"无下级分类"
        df.loc[df[col].astype(str).str.strip() == '0', col] = '--'
        # 转换：None、nan、NaN 也填充
        df[col] = df[col].astype(str).replace('nan', '--')
        after = (df[col] == '--').sum()
        count += after
    if logger:
        logger.info(f'  资产分类空值填充：{count} 个单元格使用 "--" 填充')
    return df


def convert_amount_to_wan(df, amount_col, target_col=None, logger=None):
    """金额单位转换：元 → 万元（v2.0 规范）

    Args:
        df: 待处理 DataFrame
        amount_col: 数据库原列名（如 'amount' / 'asset_cost' / 'asset_value'）
        target_col: 目标列名（如 '底层资产分类金额（万元）'），None 则使用 {amount_col}_wan
        logger: 日志对象

    Returns:
        DataFrame: 添加了万元列的 DataFrame
    """
    if amount_col not in df.columns:
        return df

    if target_col is None:
        target_col = f'{amount_col}_wan'

    # 元 → 万元：除以 10000，保留 4 位小数
    df[target_col] = (pd.to_numeric(df[amount_col], errors='coerce') / 10000.0).round(4)

    if logger:
        non_null = df[target_col].notna().sum()
        logger.info(f'  金额转换 {amount_col} → {target_col}：{non_null} 行（元 → 万元）')

    return df


# ============================================================
# Step 2: 字典翻译与字段重命名
# ============================================================

def translate_classify_dict(df, db, logger=None):
    """资产分类字典翻译（v2.0 规范）

    将数据库中数字编码的资产分类字段翻译为中文。
    """
    from data_extraction_utils import apply_dict_labels_batch

    if df is None or df.empty:
        return df

    # 数据库列名 → 中文列名映射
    classify_db_to_cn = {
        'primary_asset_classify': '一级资产分类',
        'secondary_asset_classify': '二级资产分类',
        'tertiary_asset_classify': '三级资产分类',
        'quaternary_asset_classify': '四级资产分类',
    }

    # 字典翻译
    for db_col, cn_col in classify_db_to_cn.items():
        if db_col in df.columns:
            df = apply_dict_labels_batch(
                df, db, [(db_col, db_col.split('_')[0] + '_asset_classify')], use_log=logger,
            )
            label_col = f'{db_col}_label'
            if label_col in df.columns:
                # 翻译后的值直接覆盖原列
                df[cn_col] = df[label_col].fillna(df[db_col])  # 翻译失败时回退到原值
                df = df.drop(columns=[label_col])

    # 关键：填充空值为 "--"
    df = fill_classify_with_dash(df, logger)

    return df


def rename_top10_fields(df, logger=None):
    """前十大底层资产字段重命名（v1.x → v2.0）"""
    rename_map = {
        'product_id': '产品ID',
        'sub_id': '子产品ID',
        'product_code': '登记编码',
        'sale_code': '发行机构销售代码',
        'product_name': '母产品名称',
        'sub_product_name': '子产品名称',
        'org_abbreviation': '发行机构',
        'bank_classification': '发行机构类型',
        'raising_type': '募集方式',
        'raising_currency': '募集币种',
        'open_type': '开放类型',
        'internal_rating': '风险等级',
        'investment_type': '投资性质',
        'lh_secondary_classification1': '投资性质二级',
        'min_holding_period': '最短持有期限（天）',
        'is_initial': '是否初始份额',
        'is_multi_share': '是否多份额',
        'main_flag': '子产品主标识',
        'actual_start_date': '产品实际成立日期',
        'actual_end_date': '产品实际结束日期',
        'actual_raising_statement': '实际募集情况说明',
        # 底层资产字段重命名（v1.x -> v2.0）
        'asset_date': '底层资产统计日期',
        'serial_number': '底层资产序号',
        'asset_code': '资产代码',
        'asset_name': '底层资产名称',
        'asset_full_name': '底层资产全称',
        'asset_cost_wan': '底层资产成本（万元）',
        'asset_value_wan': '底层资产市值（万元）',
        'asset_proportion': '底层资产的资产净值占比（%）',
        'asset_total_proportion': '底层资产的资产总值占比（%）',
        'wd_id': '资产识别码',
    }
    df = df.rename(columns=rename_map)
    return df


def rename_prop_fields(df, logger=None):
    """底层资产分类字段重命名（v1.x → v2.0）"""
    rename_map = {
        'product_id': '产品ID',
        'sub_id': '子产品ID',
        'product_code': '登记编码',
        'sale_code': '发行机构销售代码',
        'product_name': '母产品名称',
        'sub_product_name': '子产品名称',
        'org_abbreviation': '发行机构',
        'bank_classification': '发行机构类型',
        'raising_type': '募集方式',
        'raising_currency': '募集币种',
        'open_type': '开放类型',
        'internal_rating': '风险等级',
        'investment_type': '投资性质',
        'lh_secondary_classification1': '投资性质二级',
        'min_holding_period': '最短持有期限（天）',
        'is_initial': '是否初始份额',
        'is_multi_share': '是否多份额',
        'main_flag': '子产品主标识',
        'actual_start_date': '产品实际成立日期',
        'actual_end_date': '产品实际结束日期',
        'actual_raising_statement': '实际募集情况说明',
        # 底层资产字段重命名（v1.x -> v2.0）
        'asset_date': '底层资产统计日期',
        'serial_number': '底层资产序号',
        'asset_type_raw': '底层资产分类（原始值）',
        'amount_wan': '底层资产分类金额（万元）',
        'proportion_assets': '底层资产分类的资产总值占比（%）',
        'proportion_assets_net': '底层资产分类的资产净值占比（%）',
    }
    df = df.rename(columns=rename_map)
    return df


# ============================================================
# Step 3: 字段顺序排列
# ============================================================

def reorder_columns(df, field_order, logger=None):
    """按指定顺序排列字段（v2.0 规范）"""
    existing = [c for c in field_order if c in df.columns]
    extras = [c for c in df.columns if c not in existing]
    df = df[existing + extras]
    if logger:
        logger.info(f'  字段顺序：{len(existing)} 个规范字段 + {len(extras)} 个额外字段')
    return df


# ============================================================
# Step 4: 顶层导出函数
# ============================================================

def dedupe_asset_rows_by_dimension(df, extra_dedup_keys=None,
                                   product_dimension: str = 'sub', logger=None):
    """按产品维度对底层资产明细行去重（v3.3 新增：产品维度下沉）

    口径（《数据提取规范》规范 47 / 13）：
      - 子产品维度（'sub'，默认，行为与历史完全一致）：
        键 = 登记编码 + 发行机构销售代码 + extra_dedup_keys；
        排序 main_flag DESC → sub_id ASC（沿用 dedupe_sub_product_by_main_flag）。
      - 母产品维度（'product'）：
        键 = 登记编码 + extra_dedup_keys（**不含**发行机构销售代码）；
        排序 子产品主标识 DESC → 是否初始份额 DESC → 子产品ID ASC
        （主份额优先、其次初始份额，保证 R079 不被误触发）；
        每个母产品每个资产明细行只保留一条代表行。
    """
    if df is None or df.empty:
        return df
    _extra = [k for k in (extra_dedup_keys or []) if k in df.columns]
    if str(product_dimension).lower() == 'product':
        from data_extraction_utils import dedupe_by_key
        _keys = [c for c in (['登记编码'] + _extra) if c in df.columns]
        if not _keys:
            return df
        return dedupe_by_key(
            df,
            key_cols=_keys,
            sort_cols=[
                ('子产品主标识', False),
                ('是否初始份额', False),
                ('子产品ID', True),
            ],
        )
    from data_extraction_utils import dedupe_sub_product_by_main_flag
    return dedupe_sub_product_by_main_flag(
        df, logger=logger, task_category='底层资产', extra_dedup_keys=_extra,
    )


def _merge_with_invest_type(dfs_list, logger=None, product_dimension: str = 'sub'):
    """合并 direct/penetrating 表并添加"投资方式"列（v2.1.22/v2.1.26/v3.3）

    2026-09-14：由 export_underlying_asset 内嵌函数上提为模块级函数，
    供"落盘写出"与"免 Excel 往返的内存合并"（build_merged_prop）共用同一逻辑。

    v2.1.26：合并前对每个表应用子产品去重（保留 main_flag=是 的主份额记录）
    v2.1.27：sub-product 去重键追加"投资方式"，避免直接/间接同行互相覆盖。
    v3.3  ：去重改由 dedupe_asset_rows_by_dimension 统一处理，支持母产品维度。
    """
    merged_parts = []
    for table_name, df in dfs_list:
        df_copy = df.copy()
        _before = len(df_copy)
        _dedup_keys = ['底层资产序号', '底层资产统计日期']
        if '投资方式' in df_copy.columns and '投资方式' not in _dedup_keys:
            _dedup_keys.append('投资方式')
        df_copy = dedupe_asset_rows_by_dimension(
            df_copy, extra_dedup_keys=_dedup_keys,
            product_dimension=product_dimension, logger=logger,
        )
        if logger and len(df_copy) < _before:
            logger.info(f'  按维度去重 [{product_dimension}] [{table_name}]: '
                        f'{_before} -> {len(df_copy)} 行')
        if 'direct' in table_name:
            df_copy['投资方式'] = '直接投资'
        else:
            df_copy['投资方式'] = '间接投资'
        merged_parts.append(df_copy)
    if not merged_parts:
        return None
    merged_df = pd.concat(merged_parts, ignore_index=True)
    # 调整"投资方式"列位置至"底层资产统计日期"之前
    cols = list(merged_df.columns)
    if '投资方式' in cols and '底层资产统计日期' in cols:
        cols.remove('投资方式')
        idx_target = cols.index('底层资产统计日期')
        cols.insert(idx_target, '投资方式')
        merged_df = merged_df[cols]
    return merged_df


def build_merged_prop(all_dfs, logger=None, product_dimension: str = 'sub'):
    """在内存中构建"底层资产分布"合并表（invest_type=both & merge_mode=merge）。

    2026-09-14 新增：供下游（如 batch/adapters/underlying_asset.py）在调用
    `export_underlying_asset(output_dir=None)` 后直接取用 DataFrame，
    免去"先写原始 Excel → 再读回 Excel"的往返（大表下可省数分钟~十几分钟）。

    v3.3：新增 product_dimension 透传（'sub' 默认 / 'product' 母产品维度）。
    注：适配器现按"导出范围"选用分布表或详情表（见 adapters/underlying_asset.py），
    本函数保留以兼容既有调用方。

    Args:
        all_dfs: export_underlying_asset 返回的 dataframes（[(table_name, df), ...]）
        logger: 日志对象（可选）
        product_dimension: 产品维度（'sub' 子产品 / 'product' 母产品）
    Returns:
        合并后的 DataFrame（含"投资方式"列）；无分布表时返回 None
    """
    if not all_dfs:
        return None
    prop_dfs = [(tn, df) for tn, df in all_dfs if 'prop' in tn]
    if not prop_dfs:
        return None
    return _merge_with_invest_type(
        prop_dfs, logger=logger, product_dimension=product_dimension)


def export_underlying_asset(
    org_ids: List[int],
    target_date: str,
    export_type: str = ASSET_EXPORT_BOTH,
    invest_type: str = ASSET_INVEST_BOTH,
    non_interactive: bool = True,
    output_dir: Optional[str] = None,
    logger=None,
    merge_mode: str = 'merge',
    field_filters: Optional[Dict] = None,
    survival_type: str = 'point',  # v4.1 新增：存续模式（范围下沉）
    product_dimension: str = 'sub',  # v3.3 新增：产品维度（'sub' 子产品 / 'product' 母产品）
    sub_id_whitelist: Optional[List[str]] = None,  # v1.5.0 新增：指定产品 sub_id 白名单（范围下沉）
) -> Dict:
    """底层资产导出主函数（v2.0）

    Args:
        org_ids: 机构 ID 列表
        target_date: 统计日期（YYYY-MM-DD）
        export_type: 导出类型（prop / top10 / both）
        invest_type: 投资类型（direct / penetrating / both）
        non_interactive: 非交互模式（使用默认配置）
        output_dir: 输出目录
        logger: 日志对象
        merge_mode: v2.1.20 新增，当 invest_type=both 时的数据呈现方式
            'merge' = 合并展示（增加"投资方式"列）
            'separate' = 分表展示（直接投资/间接投资分别写入独立 sheet）
        product_dimension: v3.3 新增，产品维度
            'sub'     = 子产品维度（默认；键含发行机构销售代码，行为与历史一致）
            'product' = 母产品维度（键 = 登记编码 + 底层资产统计日期 + 底层资产序号，
                        按规范 47 取代表性子产品：主份额优先 → 其次初始份额）

    Returns:
        dict: {
            'tables_processed': 处理的表数量,
            'rows_total': 总行数,
            'prop_count': 分布表行数,
            'top10_count': 前十大表行数,
            'tables': ['table1', 'table2', ...],
        }
    """
    # 1. 数据有效性检查（v2.0 强制）
    if not validate_asset_date_not_future(target_date, logger):
        raise ValueError(f'底层资产日期 {target_date} 为未来日期，禁止导出')

    # 2. 计算需要查询的表
    tables = resolve_asset_tables(export_type, invest_type)
    if logger:
        logger.info(f'v2.0 底层资产导出：{len(tables)} 张表 {tables}')

    # 3. 数据库连接
    db = mm.CMyDb(dbname=DB_NAME)
    db.connect_db()

    try:
        # 4. 查询子产品 product_id
        org_ids_str = ','.join([str(o) for o in org_ids])
        # v1.5.0：指定产品 sub_id 白名单（范围下沉；仅用于降级 SQL 兜底）
        _wl_sql = ''
        if sub_id_whitelist:
            _wl_ids = ','.join("'" + str(s) + "'" for s in sub_id_whitelist)
            _wl_sql = f"\n                AND s.sub_id IN ({_wl_ids})"
        # v4.1 优化（范围下沉规范 §I）：使用统一构建器，将 org_ids + survival_type +
        #   field_filters 全部下沉到待查集合 SQL，避免全量加载后 Python 层过滤
        try:
            from scoped_query_builder import build_product_scope_sql
            _scope = build_product_scope_sql(
                org_ids=org_ids,
                survival_type=survival_type,
                target_date=target_date,
                field_filters=field_filters,
                sub_id_whitelist=sub_id_whitelist,
                scope_type='product_id',
            )
            sql_sub = _scope.sql
            if logger:
                _scope.log_summary(logger)
        except Exception:
            # 降级：使用原 ad-hoc SQL（向后兼容）
            # v2.1.25 新增：支持业务字段筛选（投资性质等）
            _field_filter_sql = ''
            _extra_join = ''
            if field_filters:
                # 投资性质筛选（混合类=4, 固定收益类=1, 权益类=2, 商品及金融衍生品类=3, 现金管理类=5）
                _inv_type_map = {
                    '固定收益类': 1, '权益类': 2, '商品及金融衍生品类': 3,
                    '混合类': 4, '现金管理类': 5,
                }
                if '投资性质' in field_filters:
                    _inv_values = field_filters['投资性质']
                    _inv_codes = [_inv_type_map.get(v) for v in _inv_values if v in _inv_type_map]
                    if _inv_codes:
                        _inv_codes_str = ','.join([str(c) for c in _inv_codes])
                        _field_filter_sql += f' AND c.investment_type IN ({_inv_codes_str})'
                        _extra_join = 'JOIN lh_cal_wealth_classification c ON s.product_id = c.product_id AND c.valid = 1'
                        if logger:
                            logger.info(f'  v2.1.25 投资性质筛选: {_inv_values} -> codes={_inv_codes}')
            sql_sub = f"""
                SELECT DISTINCT s.product_id
                FROM lh_dc_wealth_sub_product s
                {_extra_join}
                WHERE s.org_id IN ({org_ids_str}) AND s.valid = 1
                AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
                {_field_filter_sql}{_wl_sql}
            """
        r = db.read_data(sql_sub)
        product_ids = [row['product_id'] for row in r] if r else []
        if logger:
            logger.info(f'涉及母产品数：{len(product_ids)} 个')

        if not product_ids:
            return {
                'tables_processed': 0,
                'rows_total': 0,
                'prop_count': 0,
                'top10_count': 0,
                'tables': [],
            }

        # 5. 根据表名分类处理
        prop_count = 0
        top10_count = 0
        all_dfs = []

        for table_name in tables:
            is_prop = 'prop' in table_name
            try:
                df = _query_and_process_asset_table(
                    db, table_name, product_ids, target_date,
                    is_prop=is_prop, logger=logger,
                )
                if df is not None and not df.empty:
                    all_dfs.append((table_name, df))
                    if is_prop:
                        prop_count += len(df)
                    else:
                        top10_count += len(df)
            except Exception as e:
                if logger:
                    logger.error(f'处理表 {table_name} 失败: {e}')

        # 6. 汇总
        total_rows = prop_count + top10_count
        if logger:
            logger.info(f'v2.0 导出完成：分布表 {prop_count} 行 + 前十大表 {top10_count} 行 = {total_rows} 行')

        # 7. 保存到 Excel 文件（如果指定了 output_dir）
        if output_dir is not None and all_dfs:
            os.makedirs(output_dir, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            export_name = f'底层资产_{target_date}'
            filename = f'{export_name}_导出_{timestamp}.xlsx'
            filepath = os.path.join(output_dir, filename)

            # v2.1.22 重构：合并/分表展示模式同时适用于 prop（分布）和 details（前十大）表
            #   merge_mode='merge'：direct/penetrating 同类表合并到一个 sheet，增加"投资方式"列
            #   merge_mode='separate'：direct/penetrating 同类表分别写入独立 sheet
            #   v2.1.20 原bug：合并逻辑仅对 details 表生效，prop 表（分布）不添加"投资方式"列
            #   v2.1.22 修复：prop 表也支持合并模式，与 details 表逻辑对齐
            _prop_dfs = [(tn, df) for tn, df in all_dfs if 'prop' in tn]
            _details_dfs = [(tn, df) for tn, df in all_dfs if 'details' in tn]
            _has_prop = len(_prop_dfs) > 0
            _has_details = len(_details_dfs) > 0

            if invest_type == 'both' and merge_mode == 'merge':
                # 合并模式：prop 和 details 分别合并，各自增加"投资方式"列
                with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
                    if _has_prop:
                        merged_prop = _merge_with_invest_type(
                            _prop_dfs, logger=logger, product_dimension=product_dimension)
                        if merged_prop is not None:
                            merged_prop.to_excel(writer, sheet_name='底层资产分布', index=False)
                            if logger:
                                logger.info(f'  v2.1.22 合并模式（分布）：{len(merged_prop)} 行（含"投资方式"列）')
                    if _has_details:
                        merged_details = _merge_with_invest_type(
                            _details_dfs, logger=logger, product_dimension=product_dimension)
                        if merged_details is not None:
                            merged_details.to_excel(writer, sheet_name='底层资产详情', index=False)
                            if logger:
                                logger.info(f'  v2.1.22 合并模式（详情）：{len(merged_details)} 行（含"投资方式"列）')
            elif invest_type == 'both' and merge_mode == 'separate':
                # 分表模式：direct/penetrating 分别写入独立 sheet
                with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
                    for table_name, df in all_dfs:
                        # v2.1.26：分表模式同样应用去重（v3.3 起按产品维度）
                        _before = len(df)
                        df = dedupe_asset_rows_by_dimension(
                            df, extra_dedup_keys=['底层资产序号', '底层资产统计日期'],
                            product_dimension=product_dimension, logger=logger,
                        )
                        if logger and len(df) < _before:
                            logger.info(f'  按维度去重 [{product_dimension}] [{table_name}]: '
                                        f'{_before} -> {len(df)} 行')
                        if 'prop' in table_name:
                            sheet_name = '底层资产分布（直接投资）' if 'direct' in table_name else '底层资产分布（间接投资）'
                        else:
                            sheet_name = '底层资产详情（直接投资）' if 'direct' in table_name else '底层资产详情（间接投资）'
                        df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
                if logger:
                    logger.info(f'  v2.1.22 分表模式：直接投资/间接投资独立 sheet')
            else:
                # 默认：单表或非 both 模式，按原逻辑
                with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
                    for table_name, df in all_dfs:
                        # v2.1.26：单表模式同样应用去重（v3.3 起按产品维度）
                        _before = len(df)
                        df = dedupe_asset_rows_by_dimension(
                            df, extra_dedup_keys=['底层资产序号', '底层资产统计日期'],
                            product_dimension=product_dimension, logger=logger,
                        )
                        if logger and len(df) < _before:
                            logger.info(f'  按维度去重 [{product_dimension}] [{table_name}]: '
                                        f'{_before} -> {len(df)} 行')
                        sheet_name = table_name.replace('lh_dc_wealth_asset_', '')[:31]
                        df.to_excel(writer, sheet_name=sheet_name, index=False)

            # v2.1.20 修复：设置"底层资产序号"列的Excel数字格式为整数（避免显示为 1.00）
            try:
                import openpyxl as _opx
                _wb = _opx.load_workbook(filepath)
                for _ws in _wb.worksheets:
                    # 找表头行
                    _header_row = None
                    _sn_col = None
                    for r in range(1, min(_ws.max_row + 1, 6)):
                        for c in range(1, _ws.max_column + 1):
                            v = _ws.cell(r, c).value
                            if v == '底层资产序号':
                                _header_row = r
                                _sn_col = c
                                break
                        if _header_row:
                            break
                    if _header_row and _sn_col:
                        for r in range(_header_row + 1, _ws.max_row + 1):
                            _ws.cell(r, _sn_col).number_format = '0'
                # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
                try:
                    from disclaimer_sheet import add_disclaimer_sheet
                    add_disclaimer_sheet(_wb)
                except Exception:
                    pass  # 声明页插入失败不影响主数据保存
                _wb.save(filepath)
            except Exception:
                pass
            if logger:
                logger.info(f'导出文件已保存：{filepath}')

        return {
            'tables_processed': len(tables),
            'rows_total': total_rows,
            'prop_count': prop_count,
            'top10_count': top10_count,
            'tables': tables,
            'dataframes': all_dfs,  # 测试用：返回实际数据
        }
    finally:
        try:
            db.condb.close()
        except Exception:
            pass


def _query_missing_product_basic(db, missing_product_ids, is_prop, logger=None,
                                 target_date: Optional[str] = None):
    """查询无资产记录产品的代表性子产品基础信息（v3.2，全主题审计）

    用户原则（2026-08-04）：**所有导出都必须保留满足筛选条件的产品行**。
    底层资产为"产品 × 资产明细"结构，无资产记录产品补 1 行基础信息
    （资产相关列置空）。

    每个 product_id 取 1 条代表性子产品（main_flag DESC + is_initial DESC，规范 47，
    与 _query_and_process_asset_table 的 s JOIN 语义对齐），列结构与主查询一致，
    供主流程统一走字典翻译 / 字段重命名。

    Args:
        db: CMyDb 连接
        missing_product_ids: 无资产记录的产品 ID 列表
        is_prop: 是否为分布表（决定资产列结构）
        logger: 日志对象（可选）

    Returns:
        DataFrame：补行（英文列，与主查询对齐），空则空 DataFrame
    """
    if not missing_product_ids:
        return pd.DataFrame()

    ids_str = ','.join([f"'{pid}'" for pid in missing_product_ids])

    # v1.6：代表性子产品须为统计日时点存续且非募集失败（与明细行口径一致，问题3/4）
    _survival_where = ''
    if target_date:
        _survival_where = (
            f" AND actual_start_date <= '{target_date}'"
            f" AND (actual_end_date IS NULL OR actual_end_date > '{target_date}')"
            f" AND (actual_raising_statement IS NULL OR actual_raising_statement != 5)"
        )

    if is_prop:
        asset_cols = (
            'NULL AS serial_number, NULL AS asset_date, '
            'NULL AS primary_asset_classify, NULL AS secondary_asset_classify, '
            'NULL AS tertiary_asset_classify, NULL AS quaternary_asset_classify, '
            'NULL AS asset_type_raw, NULL AS amount, '
            'NULL AS proportion_assets, NULL AS proportion_assets_net, '
            'NULL AS amount_wan'
        )
    else:
        asset_cols = (
            'NULL AS wd_id, NULL AS serial_number, NULL AS asset_date, '
            'NULL AS primary_asset_classify, NULL AS secondary_asset_classify, '
            'NULL AS tertiary_asset_classify, NULL AS quaternary_asset_classify, '
            'NULL AS asset_code, NULL AS asset_name, NULL AS asset_full_name, '
            'NULL AS asset_cost, NULL AS asset_value, '
            'NULL AS asset_proportion, NULL AS asset_total_proportion, '
            'NULL AS asset_cost_wan, NULL AS asset_value_wan'
        )

    sql = f"""
        SELECT s.product_id, {asset_cols},
               s.sub_id, s.product_code, s.sale_code, s.internal_rating,
               s.is_initial, s.main_flag, s.sub_product_name,
               s.actual_start_date, s.actual_end_date,
               s.actual_raising_statement, s.min_holding_period,
               p.product_name, p.org_id, p.raising_type, p.is_multi_share,
               p.open_type, p.raising_currency,
               o.org_abbreviation, o.bank_classification,
               c.investment_type, c.lh_secondary_classification1
        FROM lh_dc_wealth_sub_product s
        INNER JOIN (
            SELECT sub_id,
                   ROW_NUMBER() OVER (
                       PARTITION BY product_id
                       ORDER BY main_flag DESC, is_initial DESC, sub_id ASC
                   ) AS rn
            FROM lh_dc_wealth_sub_product
            WHERE product_id IN ({ids_str}) AND valid = 1
              AND (is_test_sub_product IS NULL OR is_test_sub_product = 0){_survival_where}
        ) t ON s.sub_id = t.sub_id AND t.rn = 1
        LEFT JOIN lh_dc_wealth_product p ON s.product_id = p.product_id AND p.valid = 1
        LEFT JOIN lh_dc_wealth_org o ON p.org_id = o.id AND o.valid = 1
        LEFT JOIN lh_cal_wealth_classification c ON s.product_id = c.product_id AND c.valid = 1
        WHERE s.product_id IN ({ids_str}) AND s.valid = 1
          AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
    """
    r = db.read_data(sql)
    if not r:
        return pd.DataFrame()
    df = pd.DataFrame(r)
    if logger:
        logger.info(f'  无资产记录产品基础信息（代表性子产品）: {len(df)} 行')
    return df


def _query_and_process_asset_table(
    db, table_name, product_ids, target_date, is_prop, logger=None,
):
    """查询并处理单张底层资产表

    流程：分段查询 → 字典翻译 → 单位转换 → 字段重命名 → 空值填充 → 字段顺序排列
    """
    # 分段查询（每批 500）
    all_dfs = []
    for i in range(0, len(product_ids), BATCH_SIZE):
        batch = product_ids[i:i + BATCH_SIZE]
        conditions = ' OR '.join([f"a.product_id = '{pid}'" for pid in batch])

        if is_prop:
            sql = f"""
                SELECT a.product_id, a.serial_number, a.asset_date,
                       a.primary_asset_classify, a.secondary_asset_classify,
                       a.tertiary_asset_classify, a.quaternary_asset_classify,
                       a.asset_type_raw, a.amount, a.proportion_assets, a.proportion_assets_net,
                       ROUND(a.amount / 10000.0, 4) AS amount_wan,
                       s.sub_id, s.product_code, s.sale_code, s.internal_rating,
                       s.is_initial, s.main_flag, s.sub_product_name,
                       s.actual_start_date, s.actual_end_date,
                       s.actual_raising_statement, s.min_holding_period,
                       p.product_name, p.org_id, p.raising_type, p.is_multi_share,
                       p.open_type, p.raising_currency,
                       o.org_abbreviation, o.bank_classification,
                       c.investment_type, c.lh_secondary_classification1
                FROM {table_name} a
                LEFT JOIN lh_dc_wealth_sub_product s ON a.product_id = s.product_id AND s.valid = 1
                LEFT JOIN lh_dc_wealth_product p ON s.product_id = p.product_id AND p.valid = 1
                LEFT JOIN lh_dc_wealth_org o ON p.org_id = o.id AND o.valid = 1
                LEFT JOIN lh_cal_wealth_classification c ON s.product_id = c.product_id AND c.valid = 1
                WHERE ({conditions})
                  AND a.asset_date = '{target_date}'
                  AND a.valid = 1
                  -- v1.6 口径修复（问题3/4）：明细行与产品池时点存续口径对齐，
                  --   过滤非存续子产品（成立晚于统计日 / 已结束）与募集失败（=5），
                  --   避免同一母产品下其它份额被一并带入
                  AND s.actual_start_date <= '{target_date}'
                  AND (s.actual_end_date IS NULL OR s.actual_end_date > '{target_date}')
                  AND (s.actual_raising_statement IS NULL OR s.actual_raising_statement != 5)
                -- v2.1.18 业务变更：不限定 serial_number ≤ 10（导出全部底层资产详情）
                -- v3.1 标准排序：登记编码升序 -> 统计日期升序 -> 序号升序
                ORDER BY s.product_code ASC, a.asset_date ASC, a.serial_number ASC
                """
        else:  # details 表
            sql = f"""
                SELECT a.product_id, a.wd_id, a.serial_number, a.asset_date,
                       a.primary_asset_classify, a.secondary_asset_classify,
                       a.tertiary_asset_classify, a.quaternary_asset_classify,
                       a.asset_code, a.asset_name, a.asset_full_name,
                       a.asset_cost, a.asset_value, a.asset_proportion, a.asset_total_proportion,
                       ROUND(a.asset_cost / 10000.0, 4) AS asset_cost_wan,
                       ROUND(a.asset_value / 10000.0, 4) AS asset_value_wan,
                       s.sub_id, s.product_code, s.sale_code, s.internal_rating,
                       s.is_initial, s.main_flag, s.sub_product_name,
                       s.actual_start_date, s.actual_end_date,
                       s.actual_raising_statement, s.min_holding_period,
                       p.product_name, p.org_id, p.raising_type, p.is_multi_share,
                       p.open_type, p.raising_currency,
                       o.org_abbreviation, o.bank_classification,
                       c.investment_type, c.lh_secondary_classification1
                FROM {table_name} a
                LEFT JOIN lh_dc_wealth_sub_product s ON a.product_id = s.product_id AND s.valid = 1
                LEFT JOIN lh_dc_wealth_product p ON s.product_id = p.product_id AND p.valid = 1
                LEFT JOIN lh_dc_wealth_org o ON p.org_id = o.id AND o.valid = 1
                LEFT JOIN lh_cal_wealth_classification c ON s.product_id = c.product_id AND c.valid = 1
                WHERE ({conditions})
                  AND a.asset_date = '{target_date}'
                  AND a.valid = 1
                  -- v1.6 口径修复（问题3/4）：明细行与产品池时点存续口径对齐，
                  --   过滤非存续子产品（成立晚于统计日 / 已结束）与募集失败（=5）
                  AND s.actual_start_date <= '{target_date}'
                  AND (s.actual_end_date IS NULL OR s.actual_end_date > '{target_date}')
                  AND (s.actual_raising_statement IS NULL OR s.actual_raising_statement != 5)
                -- v2.1.18 业务变更：不限定 serial_number ≤ 10（导出全部底层资产详情）
                -- v3.1 标准排序：登记编码升序 -> 统计日期升序 -> 序号升序
                ORDER BY s.product_code ASC, a.asset_date ASC, a.serial_number ASC
                """

        db.connect_db()
        r = db.read_data(sql)
        if r:
            all_dfs.append(pd.DataFrame(r))

    if not all_dfs:
        # v3.3 修复：整表无资产记录时不得直接返回空表——否则"无资产记录产品保留基础信息行"
        #   （用户原则"所有导出保留产品行"）被跳过，该投资方式维度在底稿中整块缺失
        #   （典型场景：某机构全部产品均无直接投资持仓 → "直接投资"维度凭空消失）。
        #   现改为在待查产品非空时继续走下方统一的补行流程。
        if not product_ids:
            return pd.DataFrame()
        df = pd.DataFrame()
        if logger:
            logger.info(f'  查询 {table_name}：0 行（整表无资产记录，改按待查产品补基础信息行）')
    else:
        df = pd.concat(all_dfs, ignore_index=True)
        if logger:
            logger.info(f'  查询 {table_name}：{len(df)} 行')

    # v3.2 修复（全主题审计，用户原则"所有导出保留产品行"）：
    #   无资产记录产品保留基础信息行（资产字段置空）——以待查 product_ids 为
    #   基准，与当前表已出现的产品取差集补行；补行走下方同一套字典翻译/重命名流程。
    # v3.3：去掉原 `not df.empty` 守卫（整表无资产记录时同样补行，见上方说明）。
    if product_ids:
        _present_ids = set(df['product_id'].astype(str)) if not df.empty else set()
        _missing_ids = [str(pid) for pid in product_ids if str(pid) not in _present_ids]
        if _missing_ids:
            _basic = _query_missing_product_basic(db, _missing_ids, is_prop, logger,
                                                  target_date=target_date)
            if _basic is not None and not _basic.empty:
                df = _basic if df.empty else pd.concat([df, _basic], ignore_index=True)
                if logger:
                    logger.info(
                        f'  §9.2 无资产记录产品保留基础信息行：{len(_basic)} 行'
                        f'（资产字段置空，表 {table_name}）'
                    )
    if df.empty:
        return pd.DataFrame()

    # 字典翻译
    df = translate_classify_dict(df, db, logger)

    # 字段重命名
    if is_prop:
        df = rename_prop_fields(df, logger)
    else:
        df = rename_top10_fields(df, logger)

    # v3.1 字段值中文转义（在 rename 完成后统一处理）
    #   原因：translate_classify_dict 在 rename 之前调用，处理资产分类字段；
    #         其他基础信息字段需在 rename 后对中文列做字典翻译和布尔转义。
    #   规则：除"底层资产序号"外，所有数字编码字段值都需中文转义。
    #   - 字典字段：数字代码 -> 中文标签（通过 lh_dc_wealth_constant_dict 字典表）
    #   - 布尔字段：0/1 -> 是/否
    from data_extraction_utils import apply_dict_labels_batch, apply_yes_no_columns

    # ---- 字典字段翻译（数字代码 -> 中文标签）----
    # dict_type 与基础产品信息模块（query_engine.py）保持一致
    dict_field_mappings = [
        ('募集方式', 'raising_type'),
        ('发行机构类型', 'bank_classification'),
        ('风险等级', 'internal_rating'),
        ('实际募集情况说明', 'actual_raising_statement'),
        ('开放类型', 'open_type'),
        ('募集币种', 'currency'),  # 注意：dict_type 为 'currency' 而非 'raising_currency'
        ('投资性质', 'investment_type'),
    ]
    for cn_col, dict_type in dict_field_mappings:
        if cn_col in df.columns:
            df = apply_dict_labels_batch(
                df, db, [(cn_col, dict_type)], use_log=logger,
            )
            label_col = f'{cn_col}_label'
            if label_col in df.columns:
                # 翻译失败时回退到原数字值
                df[cn_col] = df[label_col].fillna(df[cn_col])
                df = df.drop(columns=[label_col])

    # ---- 布尔字段翻译（0/1 -> 是/否，规范 7）----
    bool_fields = ['是否初始份额', '是否多份额', '子产品主标识']
    for bool_col in bool_fields:
        if bool_col in df.columns:
            df = apply_yes_no_columns(df, [bool_col])
            label_col = f'{bool_col}_label'
            if label_col in df.columns:
                # 翻译失败时回退到原值（与字典字段兜底逻辑保持一致）
                df[bool_col] = df[label_col].fillna(df[bool_col])
                df = df.drop(columns=[label_col])

    # 字段顺序排列
    field_order = PROP_FIELD_ORDER if is_prop else TOP10_FIELD_ORDER
    df = reorder_columns(df, field_order, logger)

    # v2.1.20 修复：底层资产序号显式整数化（双重验证）
    #   要求：导出数据原始格式必须为整数，Excel 展示为正整数（避免小数位/科学计数法）
    if '底层资产序号' in df.columns:
        df['底层资产序号'] = pd.to_numeric(df['底层资产序号'], errors='coerce')
        df['底层资产序号'] = df['底层资产序号'].apply(
            lambda x: int(x) if pd.notna(x) else None
        ).astype('Int64')

    # v2.1.19 修复：移除冗余英文字段（已被中文字段替代，无需保留原始英文名）
    #   原 bug：reorder_columns 把不规范的额外字段追加到末尾（extras），
    #         导致导出文件出现 primary_asset_classify 等7个英文字段，
    #         R008 据此报"字段名中文化检查"异常。
    #   修复：reorder 后主动 drop 这些冗余英文字段
    _redundant_en_fields = [
        'primary_asset_classify', 'secondary_asset_classify',
        'tertiary_asset_classify', 'quaternary_asset_classify',
        'asset_cost', 'asset_value', 'org_id',
        # v2.1.22 修复：amount 已通过 amount_wan 转换为"底层资产分类金额（万元）"，原始列需清理
        'amount',
        # 翻译过程中可能残留的 label 列
        'bank_classification', 'bank_classification_label',
    ]
    _cols_to_drop = [c for c in _redundant_en_fields if c in df.columns]
    if _cols_to_drop and logger:
        logger.info(f'  v2.1.19 移除冗余英文字段: {_cols_to_drop}')
    df = df.drop(columns=_cols_to_drop, errors='ignore')

    return df


# ============================================================
# Step 5: CLI 入口
# ============================================================

def main():
    """命令行入口（演示用）"""
    import argparse

    parser = argparse.ArgumentParser(description='底层资产导出 v2.0')
    parser.add_argument('--org-ids', nargs='+', type=int, default=None,
                        help='机构 ID 列表（必填；不提供则拒绝执行，不设默认机构范围）')
    # v2.1.7：不硬编码日期，None 表示使用当前日期
    parser.add_argument('--target-date', default=None,
                        help='统计日期（默认：当前日期）')
    parser.add_argument('--export-type', choices=['prop', 'top10', 'both'],
                        default='both', help='导出类型')
    parser.add_argument('--invest-type', choices=['direct', 'penetrating', 'both'],
                        default='both', help='投资类型')
    parser.add_argument('--non-interactive', action='store_true', default=True,
                        help='非交互模式')

    args = parser.parse_args()
    if not args.org_ids:
        parser.error('机构范围未指定：必须通过 --org-ids 显式给出（代码不提供默认机构范围）')

    import my_log
    logger = my_log.MyLogger(name=f'asset_v2_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    print('=' * 70)
    print('底层资产导出 v2.0')
    print('=' * 70)
    print(f'机构 IDs: {args.org_ids}')
    print(f'统计日期: {args.target_date}')
    print(f'导出类型: {args.export_type}')
    print(f'投资类型: {args.invest_type}')
    print()

    result = export_underlying_asset(
        org_ids=args.org_ids,
        target_date=args.target_date,
        export_type=args.export_type,
        invest_type=args.invest_type,
        non_interactive=args.non_interactive,
        logger=logger,
    )

    print()
    print('=' * 70)
    print('导出完成')
    print('=' * 70)
    print(f'  处理表数: {result["tables_processed"]}')
    print(f'  分布表行数: {result["prop_count"]}')
    print(f'  前十大表行数: {result["top10_count"]}')
    print(f'  总行数: {result["rows_total"]}')

    return result


if __name__ == '__main__':
    main()
