#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
app_shelf_query_engine - APP 货架数据库底层逻辑整合引擎

版本: v1.3.0
创建日期: 2026-07-20

功能：
  系统性整合 APP 货架数据库的表关系、字段转义、导出频次选择、日期过滤与导出范围控制：

    1. 表关系与数据关联：
       - lh_dc_wealth_app_product_data.sub_id  -> lh_dc_wealth_sub_product.sub_id
         （关联至基础数据库获取子产品基本信息；不限制 match_type 取值范围）
       - lh_dc_wealth_app_daily_product_data.app_product_id -> lh_dc_wealth_app_product_data.app_product_id
         （精确匹配）
       - lh_dc_wealth_app_shelf_label_data.shelf_label -> lh_dc_wealth_app_shelf_label_source.shelf_label_mark
         （获取货架内容解释，带日期过滤）

    2. 字段转义：
       - sale_status_std: 1=在售 / 2=不在售 / 3=无法确定
       - spider_order:    1=第一次 / 2=第二次

    3. 货架采集频次选择机制（4 种模式）：
       - prefer_second（推荐）：优先第二次，第二次不存在用第一次
       - first_only：仅第一次
       - second_only：仅第二次
       - custom：用户自定义

    4. 日期过滤：
       shelf_label_source 关联时强制应用：
       (start_time IS NULL OR start_time <= '{date}')
       AND (end_time IS NULL OR end_time >= '{date}')

    5. 导出范围控制：
       用户未指定具体货架标签时，默认仅导出 lh_dc_wealth_app_daily_product_data（每日 App 货架表）

    6. 性能优化（针对数据量极大的 lh_dc_wealth_app_shelf_label_data 表）：
       - 查询下推（valid/org_id/日期/spider_order/shelf_label）
       - 分段批量查询（避免 IN 丢失与单次大结果集）
       - shelf_label_source 小表缓存（functools.lru_cache）
       - 覆盖索引友好 SELECT 列表
       详细的索引/分区/缓存方案见同目录 ../MySQL_APP货架数据性能优化方案.md

依赖：
    kb_path / mydb_module / my_log
    data_extraction_utils (query_by_ids / query_by_sub_ids)
    field_value_maps (apply_local_value_map / FIELD_VALUE_MAPS)
    universal_query_engine (DictParser)
    export_confirmation (log_confirm_audit / get_default_config)

配置文件格式见 configs/app_shelf_query_template.json
"""

__version__ = '1.3.0'

# === 统一引导：通过 kb_path 收敛 scripts/ 依赖 ===
import importlib.util
import os
import sys

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
# ======================================================================

from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

# kb_path 在 scripts/ 下（已通过上方统一引导加载）
import kb_path  # noqa: E402

import mydb_module as mm
import my_log

from data_extraction_utils import (
    query_by_ids, query_by_sub_ids,
    apply_yes_no_columns, apply_dict_labels_batch,
)
from field_value_maps import FIELD_VALUE_MAPS, apply_local_value_map
from universal_query_engine import DictParser, DB_CONNECTION_MAP
from export_confirmation import (
    log_confirm_audit, get_default_config, confirm_before_export,
)
from shelf_data_utils import resolve_shelf_source
from cross_db_join import CrossDbJoinExecutor, CrossDbJoinSpec
from app_shelf_query_runtime import (
    build_app_shelf_audit_config,
    export_app_shelf_frames,
    load_app_shelf_config,
    resolve_app_shelf_output_dir,
)


# ============================================================
# 常量定义
# ============================================================

# APP 货架表连接 key（对应 mydb_module 的连接配置）
# 数据源实况校正（2026-09-22）：APP 货架表（lh_dc_wealth_app_*）物理位于基础库 schema
# `lh_dc_wealth_investment`，不存在独立 `lh_dc_wealth_app` 连接 key；经 DB_CONNECTION_MAP 映射取得。
APP_DB_KEY = DB_CONNECTION_MAP['APP数据库']        # 数据源实况：'lh_dc_wealth_investment'（APP 货架表物理存于基础库 schema，无独立 lh_dc_wealth_app 连接）
BASE_DB_KEY = DB_CONNECTION_MAP['基础数据库']       # 'lh_dc_wealth_investment'

# APP 货架相关表名
TBL_DAILY_PRODUCT = 'lh_dc_wealth_app_daily_product_data'      # APP 每日产品表（去重结果集）
TBL_APP_PRODUCT = 'lh_dc_wealth_app_product_data'              # APP 产品汇总表
TBL_SHELF_LABEL_DATA = 'lh_dc_wealth_app_shelf_label_data'     # APP 货架数据表（大表）
TBL_SHELF_LABEL_SOURCE = 'lh_dc_wealth_app_shelf_label_source'  # APP 货架体系表
TBL_SUB_PRODUCT = 'lh_dc_wealth_sub_product'                   # 子产品基本信息表（基础数据库）

# 采集频次选择模式
SPIDER_ORDER_MODES = {
    'prefer_second': '优先使用第二次数据，第二次数据不存在时使用第一次数据（推荐）',
    'first_only': '仅使用第一次数据',
    'second_only': '仅使用第二次数据',
    'custom': '用户自定义输入选项',
}
SPIDER_ORDER_DEFAULT = 'prefer_second'

# 货架数据分段查询批量大小（控制单次结果集，配合大表性能优化）
SHELF_BATCH_SIZE = 500

# 货架数据每日查询的安全上限（防止误操作拉全表）
SHELF_DAILY_LIMIT = 200000


# ============================================================
# 字段转义工具
# ============================================================

def translate_sale_status_std(df: pd.DataFrame, source_col: str = 'sale_status_std',
                              target_col: str = '销售状态-标准化',
                              drop_original: bool = True) -> pd.DataFrame:
    """sale_status_std 字段转义：1=在售 / 2=不在售 / 3=无法确定

    确保所有导出数据中该字段以中文形式呈现。
    drop_original=True（默认）时删除原始列，仅保留中文列，避免导出中出现原始数字编码。
    """
    df = apply_local_value_map(
        df, source_col, FIELD_VALUE_MAPS['sale_status_std'], target_col
    )
    if drop_original and source_col in df.columns and target_col in df.columns:
        df = df.drop(columns=[source_col])
    return df


def translate_spider_order(df: pd.DataFrame, source_col: str = 'spider_order',
                           target_col: str = '采集频次',
                           drop_original: bool = True) -> pd.DataFrame:
    """spider_order 字段转义：1=第一次 / 2=第二次

    drop_original=True（默认）时删除原始列，仅保留中文列。
    注意：应在 _dedupe_prefer_second（依赖数字 spider_order）之后调用。
    """
    df = apply_local_value_map(
        df, source_col, FIELD_VALUE_MAPS['spider_order'], target_col
    )
    if drop_original and source_col in df.columns and target_col in df.columns:
        df = df.drop(columns=[source_col])
    return df


# ============================================================
# 导出频次选择机制（强制确认）
# ============================================================

def confirm_spider_order_mode(default_mode: str = SPIDER_ORDER_DEFAULT,
                              interactive: bool = True,
                              custom_input: Optional[str] = None) -> Dict[str, Any]:
    """导出频次选择确认机制

    强制用户确认导出数据对应的采集频次（spider_order）。

    Args:
        default_mode: 默认模式（prefer_second / first_only / second_only / custom）
        interactive: True=终端交互 input()；False=使用 default_mode（AI 调用前须先经 AskUserQuestion 确认）
        custom_input: custom 模式下的用户自定义描述

    Returns:
        {
            'mode': 模式 key,
            'description': 模式描述,
            'spider_order_filter': 用于 SQL 的 spider_order 过滤值列表，
                                   None 表示不按 spider_order 过滤（prefer_second 模式取 1+2 后在内存去重），
            'custom_text': custom 模式下的自定义描述（其他模式为 None），
        }
    """
    print()
    print('=' * 70)
    print('  货架采集频次确认（spider_order）')
    print('=' * 70)
    print('  lh_dc_wealth_app_shelf_label_data 表每日可能存在多次采集：')
    print('    spider_order=1 -> 第一次')
    print('    spider_order=2 -> 第二次')
    print('  请确认导出数据对应的采集频次：')
    print()
    mode_keys = list(SPIDER_ORDER_MODES.keys())
    for i, k in enumerate(mode_keys, 1):
        # SPIDER_ORDER_MODES['prefer_second'] 描述已含"（推荐）"，此处不再追加
        print(f'    [{i}] {SPIDER_ORDER_MODES[k]}')

    if interactive:
        try:
            choice = input(f'  请输入选择（1-{len(mode_keys)}，默认 {mode_keys.index(default_mode)+1}）：').strip()
        except (EOFError, KeyboardInterrupt):
            choice = ''
        if choice.isdigit() and 1 <= int(choice) <= len(mode_keys):
            mode = mode_keys[int(choice) - 1]
        else:
            mode = default_mode
    else:
        mode = default_mode
        print(f'  （非交互模式，使用默认：{mode}）')

    # custom 模式获取自定义描述
    custom_text = None
    if mode == 'custom':
        if custom_input:
            custom_text = custom_input
        elif interactive:
            try:
                custom_text = input('  请输入自定义采集频次规则描述：').strip() or '用户自定义（未输入描述）'
            except (EOFError, KeyboardInterrupt):
                custom_text = '用户自定义（未输入描述）'
        else:
            custom_text = '用户自定义（未输入描述）'

    # 推导 spider_order_filter
    if mode == 'first_only':
        spider_order_filter = [1]
    elif mode == 'second_only':
        spider_order_filter = [2]
    else:
        # prefer_second：先取 1+2，在内存按业务键去重保留第二次
        # custom：不强制过滤，交由自定义规则在内存处理
        spider_order_filter = None

    result = {
        'mode': mode,
        'description': SPIDER_ORDER_MODES[mode],
        'spider_order_filter': spider_order_filter,
        'custom_text': custom_text,
    }
    print(f'  -> 已选择：[{mode}] {result["description"]}')
    return result


# ============================================================
# 导出范围控制
# ============================================================

def resolve_export_scope(shelf_labels: Optional[List[str]] = None,
                         include_shelf_data: Optional[bool] = None,
                         scope: Optional[str] = None) -> Dict[str, Any]:
    """导出范围控制解析（委托 shelf_data_utils.resolve_shelf_source 统一裁决）

    依据「导出范围」确认项取值（``scope``）决定取哪些表；未显式给出 ``scope`` 时，
    按向后兼容口径从 ``shelf_labels`` / ``include_shelf_data`` 推导：
      - 未指定货架标签且未显式要求货架数据 → 仅每日展示产品数据
      - 指定货架标签 或 显式要求货架数据     → 两者都取（每日展示产品 + 货架明细）

    Args:
        shelf_labels: 用户指定的货架标签列表（None 或空列表表示未指定）
        include_shelf_data: 是否显式要求包含货架采集数据
        scope: 「导出范围」确认项取值（SHELF_SCOPES 之一）；给出时优先，
            并以其 use_daily_product / use_shelf_detail 为准

    Returns:
        {
            'export_daily_product': bool,  # 是否导出每日产品表
            'export_shelf_label': bool,    # 是否导出货架明细（采集）数据
            'shelf_labels': List[str],     # 实际生效的货架标签过滤（空表示不过滤）
            'scope_reason': str,           # 范围判定说明
        }
    """
    has_shelf_labels = bool(shelf_labels)

    if scope is not None:
        decision = resolve_shelf_source(scope)
        export_daily = decision['use_daily_product']
        export_shelf = decision['use_shelf_detail']
        scope_reason = f'{decision["reason"]}；scope={decision["scope"]}'
    else:
        # 向后兼容：未显式给出 scope 时按旧口径推导（默认含每日产品表）
        export_daily = True
        export_shelf = bool(include_shelf_data) or has_shelf_labels
        scope_reason = '未指定具体货架标签，默认仅导出每日 App 货架表（lh_dc_wealth_app_daily_product_data）'
        if has_shelf_labels:
            scope_reason = f'已指定 {len(shelf_labels)} 个货架标签，同时导出每日产品表与货架采集数据'
        elif include_shelf_data:
            scope_reason = '已显式要求包含货架采集数据，导出每日产品表与货架采集数据（全量货架标签）'

    return {
        'export_daily_product': export_daily,
        'export_shelf_label': export_shelf,
        'shelf_labels': list(shelf_labels) if shelf_labels else [],
        'scope_reason': scope_reason,
    }


# ============================================================
# APP 货架查询执行器
# ============================================================

class AppShelfQueryExecutor:
    """APP 货架数据库查询执行器

    封装表关联、字段转义、日期过滤、导出范围控制等底层逻辑。
    所有查询默认带 valid = 1 过滤（规范 31）。
    """

    def __init__(self, logger=None):
        self.logger = logger
        self._app_db = None
        self._base_db = None
        self._cross_join = None  # CrossDbJoinExecutor（按需创建）
        self._shelf_source_cache = {}  # 修复 #18：实例级缓存替代 lru_cache

    # ---------- 连接管理 ----------

    def _get_app_db(self):
        """获取 APP 数据库连接"""
        if self._app_db is None:
            self._app_db = mm.CMyDb(dbname=APP_DB_KEY)
        try:
            self._app_db.connect_db()
        except Exception as e:  # 修复 #16：数据库连接失败友好提示
            raise ConnectionError(f'无法连接 APP 数据库 ({APP_DB_KEY}): {e}') from e
        return self._app_db

    def _get_base_db(self):
        """获取基础数据库连接（用于关联子产品基本信息）"""
        if self._base_db is None:
            self._base_db = mm.CMyDb(dbname=BASE_DB_KEY)
        self._base_db.connect_db()
        return self._base_db

    def close(self):
        """关闭数据库连接"""
        # 关闭跨库关联执行器（其连接由本类托管，因此 close 不会真关闭）
        if self._cross_join is not None:
            # 仅清空缓存，不实际关闭 base_db（由本类统一管理）
            self._cross_join._db_cache.clear()
            self._cross_join = None
        self._shelf_source_cache.clear()  # 修复 #18：清理实例级缓存
        for attr in ('_app_db', '_base_db'):
            db = getattr(self, attr, None)
            if db is not None:
                try:
                    db.condb.close()
                except Exception as e:  # 修复 #23：添加日志
                    if self.logger:
                        self.logger.warn(f'关闭连接失败: {e}')
                setattr(self, attr, None)

    # ---------- 1. 每日产品表查询（默认导出范围） ----------

    def query_daily_product_data(self, target_date: str,
                                 org_ids: Optional[List[int]] = None,
                                 extra_where: str = '') -> pd.DataFrame:
        """查询 lh_dc_wealth_app_daily_product_data（App 展示产品去重结果集）

        Args:
            target_date: 货架统计日期（'YYYY-MM-DD'），匹配 capture_date
            org_ids: 销售/发行机构 id 列表（可选，对应 sale_org_id）
            extra_where: 额外 WHERE 条件

        Returns:
            DataFrame（含 sale_status_std 原始值，转义在调用方执行）

        Note:
            展示收益率(shelf_yield)字段可通过 data_extraction_utils.extract_yield_range
            函数提取下限和上限数值。
        """
        db = self._get_app_db()
        org_filter = ''
        if org_ids:
            org_ids_str = ','.join(str(i) for i in org_ids)
            org_filter = f' AND sale_org_id IN ({org_ids_str})'

        where = f"valid = 1 AND capture_date = '{target_date}'{org_filter}"
        if extra_where:
            where += f' AND ({extra_where})'

        # 列出业务所需字段（避免 SELECT * 拉大表）
        cols = (
            'capture_date, app_product_id, app_name, sale_org_id, sale_agency, '
            'sale_name, sale_org_sale_code, sale_status, sale_status_std, '
            'shelf_yield, shelf_yield_type, num_of_purchase, issue_org_id, '
            'issue_agency, sub_id, issue_org_sale_code, product_code, update_time'
        )
        sql = f"SELECT {cols} FROM {TBL_DAILY_PRODUCT} WHERE {where}"
        if self.logger:
            self.logger.info(f'[每日产品表] 查询: target_date={target_date}, org_ids={org_ids}')
            self.logger.info(f'  SQL: {sql[:200]}')
        r = db.read_data(sql)
        df = pd.DataFrame(r) if r else pd.DataFrame()
        if self.logger:
            self.logger.info(f'  每日产品表结果: {len(df)} 行')
        return df

    # ---------- 2. 关联 APP 产品汇总表（app_product_id 精确匹配） ----------

    def enrich_with_app_product_data(self, df_daily: pd.DataFrame,
                                     fields: Optional[List[str]] = None) -> pd.DataFrame:
        """通过 app_product_id 精确匹配关联 lh_dc_wealth_app_product_data

        获取 APP 产品汇总信息（首次获取时间、match_type 等）。
        关联时不限制 match_type 取值范围。

        Args:
            df_daily: 每日产品表 DataFrame（必须含 app_product_id）
            fields: 需要从产品汇总表获取的字段（默认匹配类型/首次获取时间等）

        Returns:
            合并后的 DataFrame（产品汇总表字段加 app_ 前缀以避免列名冲突）
        """
        if df_daily is None or df_daily.empty:
            return df_daily

        app_product_ids = df_daily['app_product_id'].dropna().astype(str).unique().tolist()
        if not app_product_ids:
            if self.logger:
                self.logger.warn('[产品汇总表] app_product_id 为空，跳过关联')
            return df_daily

        if fields is None:
            # 不限制 match_type 取值范围，故 SELECT 包含 match_type 但 WHERE 不带 match_type 条件
            fields = ['app_product_id', 'app_name', 'sale_org_id', 'sale_agency',
                      'sale_name', 'sale_org_sale_code', 'first_capture_time',
                      'issue_agency', 'issue_org_id', 'sub_id', 'issue_org_sale_code',
                      'product_code', 'match_type']

        db = self._get_app_db()
        if self.logger:
            self.logger.info(f'[产品汇总表] 关联 {len(app_product_ids)} 个 app_product_id（精确匹配，不限制 match_type）')
        df_product = query_by_ids(
            db, TBL_APP_PRODUCT, app_product_ids, 'app_product_id',
            batch_size=SHELF_BATCH_SIZE,
            extra_cols=', '.join(fields),
            where='valid = 1',  # 仅过滤 valid，不限制 match_type
            use_log=self.logger,
        )

        if df_product is None or df_product.empty:
            if self.logger:
                self.logger.warn('[产品汇总表] 未关联到数据')
            return df_daily

        # 产品汇总表字段加前缀，避免与每日产品表字段冲突
        rename_map = {c: f'app_prod_{c}' for c in df_product.columns
                      if c != 'app_product_id'}
        df_product = df_product.rename(columns=rename_map)

        df_merged = df_daily.merge(df_product, on='app_product_id', how='left')
        if self.logger:
            self.logger.info(f'  关联后行数: {len(df_merged)}（含 match_type 分布: '
                             f'{df_merged.get("app_prod_match_type").value_counts().to_dict() if "app_prod_match_type" in df_merged else "N/A"}）')
        return df_merged

    # ---------- 3. 关联子产品基本信息（跨库，sub_id） ----------

    def enrich_with_sub_product(self, df: pd.DataFrame,
                                sub_fields: Optional[List[str]] = None) -> pd.DataFrame:
        """通过 sub_id 关联基础数据库 lh_dc_wealth_sub_product（不限制 match_type）

        跨库关联：APP 数据库的 sub_id -> 基础数据库的 lh_dc_wealth_sub_product.sub_id
        采用"先取数、后 merge"的方式实现跨库关联。

        实现：内部委托给 :class:`CrossDbJoinExecutor`（P2-2 抽象）。
        保留原函数签名不变，行为完全兼容：
          - 跨库关联 APP.sub_id -> 基础数据库.lh_dc_wealth_sub_product.sub_id
          - 字典翻译 internal_rating（规范 6）
          - 布尔转中文（规范 7，sub_is_*/sub_has_* 列）
          - valid=1 过滤（规范 31）

        Args:
            df: 含 sub_id 的 DataFrame
            sub_fields: 需要获取的子产品字段（默认 sub_id/sub_product_name/product_id/product_code/sale_code 等）

        Returns:
            合并后的 DataFrame（子产品字段加 sub_ 前缀避免冲突）
        """
        if df is None or df.empty or 'sub_id' not in df.columns:
            return df

        if sub_fields is None:
            sub_fields = [
                'sub_id', 'sub_product_name', 'product_id', 'product_code', 'sale_code',
                'internal_rating', 'product_revenue_type', 'actual_start_date',
                'actual_end_date', 'min_holding_period', 'org_id', 'main_flag', 'is_initial',
            ]

        spec = CrossDbJoinSpec(
            source_col='sub_id',
            target_db_key=BASE_DB_KEY,
            target_table=TBL_SUB_PRODUCT,
            target_fields=sub_fields,
            field_prefix='sub_',
            extra_where='valid = 1',
            batch_size=SHELF_BATCH_SIZE,
            apply_dict_labels=[('sub_internal_rating', 'internal_rating')],
            apply_yes_no_columns=None,  # 沿用历史行为：自动识别 sub_is_/sub_has_
        )

        # 延迟创建并复用 executor
        if self._cross_join is None:
            self._cross_join = CrossDbJoinExecutor(logger=self.logger)
            # 让 cross_join 复用本执行器的 base_db 连接，避免重复建立
            self._cross_join._db_cache[BASE_DB_KEY] = self._get_base_db()

        return self._cross_join.join(df, spec)

    # ---------- 4. 货架采集数据查询（大表，性能优化） ----------

    def query_shelf_label_data(self, target_date: str,
                               org_ids: Optional[List[int]] = None,
                               shelf_labels: Optional[List[str]] = None,
                               spider_order_mode: str = SPIDER_ORDER_DEFAULT,
                               spider_order_filter: Optional[List[int]] = None) -> pd.DataFrame:
        """查询 lh_dc_wealth_app_shelf_label_data（每日 App 货架采集数据，大表）

        性能优化要点：
          - 强制 valid=1 下推
          - 强制 data_capture_time 日期范围下推（避免全表扫描）
          - org_id / shelf_label / spider_order 均下推到 WHERE
          - 按机构分段查询，控制单次结果集
          - 显式 LIMIT 安全上限

        Args:
            target_date: 货架统计日期（匹配 data_capture_time 的日期部分）
            org_ids: 机构 id 列表（可选）
            shelf_labels: 货架标签列表（可选）
            spider_order_mode: 采集频次模式
            spider_order_filter: spider_order 过滤值（None=不过滤，由 mode 推导）

        Returns:
            DataFrame

        Note:
            展示收益率(shelf_yield)字段可通过 data_extraction_utils.extract_yield_range
            函数提取下限和上限数值。
        """
        db = self._get_app_db()

        # 基础 WHERE（强制下推）
        # 规范 10：禁止用 DATE() 函数包裹索引列，改用区间查询命中索引
        _next_date = (datetime.strptime(target_date, '%Y-%m-%d') + timedelta(days=1)).strftime('%Y-%m-%d')
        where_parts = [
            "valid = 1",
            f"data_capture_time >= '{target_date} 00:00:00'",
            f"data_capture_time < '{_next_date} 00:00:00'",
        ]
        if org_ids:
            org_ids_str = ','.join(str(i) for i in org_ids)
            where_parts.append(f'org_id IN ({org_ids_str})')
        if shelf_labels:
            labels_str = "','".join(str(s).replace("'", "''") for s in shelf_labels)
            where_parts.append(f"shelf_label IN ('{labels_str}')")
        if spider_order_filter:
            spider_str = ','.join(str(i) for i in spider_order_filter)
            where_parts.append(f'spider_order IN ({spider_str})')

        where_clause = ' AND '.join(where_parts)

        cols = (
            'id, org_id, sale_agency, product_code, app_product_id, product_name, sale_code, '
            'shelf_label, order_number, sale_status, shelf_yield, shelf_yield_type, '
            'issuer_agency, num_of_purchase, data_capture_time, spider_order, '
            'create_time, update_time'
        )

        # 按机构分段（无机构则单次查询，带安全 LIMIT）
        if org_ids:
            frames = []
            for oid in org_ids:
                seg_where = where_clause.replace(
                    f'org_id IN ({",".join(str(i) for i in org_ids)})',
                    f'org_id = {oid}',
                )
                sql = (f'SELECT {cols} FROM {TBL_SHELF_LABEL_DATA} '
                       f'WHERE {seg_where} LIMIT {SHELF_DAILY_LIMIT}')
                if self.logger:
                    self.logger.info(f'[货架数据] 查询 org_id={oid}, date={target_date}')
                r = db.read_data(sql)
                if r:
                    frames.append(pd.DataFrame(r))
            df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        else:
            sql = (f'SELECT {cols} FROM {TBL_SHELF_LABEL_DATA} '
                   f'WHERE {where_clause} LIMIT {SHELF_DAILY_LIMIT}')
            if self.logger:
                self.logger.info(f'[货架数据] 查询 date={target_date}（未指定机构，带 LIMIT {SHELF_DAILY_LIMIT}）')
                self.logger.info(f'  SQL: {sql[:200]}')
            r = db.read_data(sql)
            df = pd.DataFrame(r) if r else pd.DataFrame()

        if self.logger:
            self.logger.info(f'  货架数据查询结果: {len(df)} 行')

        # prefer_second 模式：内存按业务键去重，优先保留 spider_order=2
        if spider_order_mode == 'prefer_second' and not df.empty and 'spider_order' in df.columns:
            df = self._dedupe_prefer_second(df)

        return df

    @staticmethod
    def _dedupe_prefer_second(df: pd.DataFrame) -> pd.DataFrame:
        """prefer_second 模式去重

        业务键：(org_id, shelf_label, order_number, 日期(data_capture_time))
        排序：spider_order DESC（第二次优先），保留每组首条。
        第二次不存在时自然回退到第一次。
        """
        if df.empty:
            return df
        df = df.copy()
        df['_cap_date'] = pd.to_datetime(df['data_capture_time'], errors='coerce').dt.date.astype(str)
        dedup_keys = ['org_id', 'shelf_label', 'order_number', '_cap_date']
        # 缺失键容错：缺失的键统一填充，避免 drop_duplicates 丢行
        for k in dedup_keys:
            if k not in df.columns:
                df[k] = ''
        df_sorted = df.sort_values(by='spider_order', ascending=False, na_position='last')
        df_dedup = df_sorted.drop_duplicates(subset=dedup_keys, keep='first')
        df_dedup = df_dedup.drop(columns=['_cap_date'], errors='ignore')
        return df_dedup.reset_index(drop=True)

    # ---------- 5. 货架体系表关联（带日期过滤，小表缓存） ----------

    def enrich_with_shelf_label_source(self, df_shelf: pd.DataFrame,
                                       target_date: str) -> pd.DataFrame:
        """关联 lh_dc_wealth_app_shelf_label_source 获取货架内容解释

        关联条件：shelf_label = shelf_label_mark 且 org_id 相同
        日期过滤（强制应用）：
          (start_time IS NULL OR start_time <= '{date}')
          AND (end_time IS NULL OR end_time >= '{date}')
        其中 {date} 为货架统计日期。

        小表使用 lru_cache 缓存，避免重复查询。

        Args:
            df_shelf: 货架采集数据 DataFrame（含 org_id, shelf_label）
            target_date: 货架统计日期

        Returns:
            合并后的 DataFrame（货架体系字段加 src_ 前缀）
        """
        if df_shelf is None or df_shelf.empty:
            return df_shelf

        df_source = self._load_shelf_label_source(target_date)
        if df_source is None or df_source.empty:
            if self.logger:
                self.logger.warn('[货架体系] 未查询到有效货架体系数据，跳过关联')
            return df_shelf

        rename_map = {c: f'src_{c}' for c in df_source.columns
                      if c not in ('org_id', 'shelf_label_mark')}
        df_source = df_source.rename(columns=rename_map)

        # 关联：org_id 相同 + shelf_label = shelf_label_mark
        df_merged = df_shelf.merge(
            df_source,
            left_on=['org_id', 'shelf_label'],
            right_on=['org_id', 'shelf_label_mark'],
            how='left',
        )
        if self.logger:
            self.logger.info(f'  货架体系关联后行数: {len(df_merged)}')
        return df_merged

    def _load_shelf_label_source(self, target_date: str) -> pd.DataFrame:
        """加载货架体系表（带日期过滤，实例级缓存）

        日期过滤条件（强制）：
          (start_time IS NULL OR start_time <= '{date}')
          AND (end_time IS NULL OR end_time >= '{date}')

        注意：start_time/end_time 在字典中为 varchar(10)，按字符串比较即可
        （格式为 'YYYY-MM-DD' 或 'YYYYMMDD'，调用方应保证 target_date 格式一致）。
        """
        # 修复 #18：使用实例级缓存替代 @lru_cache，避免缓存共享和内存泄漏
        if target_date in self._shelf_source_cache:
            if self.logger:
                self.logger.info(f'[货架体系] 命中实例缓存 target_date={target_date}')
            return self._shelf_source_cache[target_date]

        db = self._get_app_db()
        date = target_date
        where = (
            f"valid = 1 "
            f"AND (start_time IS NULL OR start_time <= '{date}') "
            f"AND (end_time IS NULL OR end_time >= '{date}')"
        )
        cols = (
            'org_id, app_name, shelf_label_mark, shelf_label_source, '
            'start_time, end_time, status, login_type, '
            'l1shelf, l2shelf, l3shelf, l4shelf, note_text'
        )
        sql = f"SELECT {cols} FROM {TBL_SHELF_LABEL_SOURCE} WHERE {where}"
        if self.logger:
            self.logger.info(f'[货架体系] 加载 target_date={date}（带日期过滤，实例缓存）')
        r = db.read_data(sql)
        df = pd.DataFrame(r) if r else pd.DataFrame()
        if self.logger:
            self.logger.info(f'  货架体系结果: {len(df)} 行')
        self._shelf_source_cache[target_date] = df
        return df


# ============================================================
# 端到端编排
# ============================================================

def export_app_shelf_data(config: Dict[str, Any], logger=None,
                          interactive: bool = False) -> Dict[str, pd.DataFrame]:
    """APP 货架数据导出主流程

    完整整合表关联、字段转义、导出频次、日期过滤、导出范围控制。

    Args:
        config: 配置字典（见 configs/app_shelf_query_template.json）
            {
              'target_date': 'YYYY-MM-DD',           # 货架统计日期（必填）
              'org_ids': [int, ...],                 # 机构 id（可选）
              'shelf_labels': [str, ...],            # 货架标签（可选，控制导出范围）
              'spider_order_mode': 'prefer_second',  # 采集频次模式
              'include_shelf_data': bool,            # 是否显式包含货架采集数据
              'enrich_sub_product': True,            # 是否关联子产品基本信息
              'enrich_app_product': True,            # 是否关联 APP 产品汇总表
              'enrich_shelf_source': True,           # 是否关联货架体系表
              'export': {...}                        # 导出配置
            }
        logger: 日志记录器
        interactive: 是否交互模式（采集频次确认）

    Returns:
        {'daily_product': df, 'shelf_label': df} 各导出数据集
    """
    if logger is None:
        # v2.1.7 修复：兼容 my_log 缺失 MyLogger 的情况（如 mock 测试环境）
        MyLogger = getattr(my_log, 'MyLogger', None)
        if MyLogger is None:
            import logging as _logging
            _fallback_logger = _logging.getLogger('app_shelf')
            if not _fallback_logger.handlers:
                _fallback_logger.addHandler(_logging.StreamHandler())
                _fallback_logger.setLevel(_logging.INFO)
            logger = _fallback_logger
        else:
            logger = MyLogger(name=f'app_shelf_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    target_date = config['target_date']
    org_ids = config.get('org_ids')
    shelf_labels = config.get('shelf_labels')
    include_shelf_data = config.get('include_shelf_data')
    shelf_scope_choice = config.get('shelf_scope')
    enrich_sub = config.get('enrich_sub_product', True)
    enrich_app = config.get('enrich_app_product', True)
    enrich_src = config.get('enrich_shelf_source', True)

    logger.info('=' * 60)
    logger.info(f'APP 货架数据导出: target_date={target_date}')
    logger.info('=' * 60)

    # 1. 导出范围控制（给出 shelf_scope 时以「导出范围」确认项为准）
    scope = resolve_export_scope(shelf_labels, include_shelf_data, shelf_scope_choice)
    logger.info(f'[导出范围] {scope["scope_reason"]}')
    logger.info(f'  导出每日产品表: {scope["export_daily_product"]}')
    logger.info(f'  导出货架采集数据: {scope["export_shelf_label"]}')

    # 2. 采集频次确认（仅当导出货架数据时）
    spider_config = None
    if scope['export_shelf_label']:
        spider_config = confirm_spider_order_mode(
            default_mode=config.get('spider_order_mode', SPIDER_ORDER_DEFAULT),
            interactive=interactive,
            custom_input=config.get('spider_order_custom'),
        )
        logger.info(f'[采集频次] mode={spider_config["mode"]}, filter={spider_config["spider_order_filter"]}')

    # 规范 28：导出前确认（强制）——所有数据导出脚本必须调用 confirm_before_export
    audit_config = build_app_shelf_audit_config(
        target_date=target_date,
        org_ids=org_ids,
        shelf_labels=scope['shelf_labels'],
        scope_reason=scope['scope_reason'],
        spider_mode=spider_config['mode'] if spider_config else None,
    )
    if interactive:
        confirmed = confirm_before_export(default_config=audit_config)
        if confirmed is None:
            logger.info('用户取消导出')
            return {}
        # 修复 #9：仅更新确认模块返回的通用键，不混入无关的存续/追溯键
        for _key in ('product_dimension', 'target_date'):
            if _key in confirmed:
                audit_config[_key] = confirmed[_key]
    else:
        # 非交互模式：使用默认配置（AI 调用前须先经 AskUserQuestion 确认）
        default_cfg = get_default_config(target_date=target_date)
        for _key in ('product_dimension', 'target_date'):
            if _key in default_cfg:
                audit_config[_key] = default_cfg[_key]
    log_confirm_audit('app_shelf_export_confirm', 'confirmed', audit_config)

    executor = AppShelfQueryExecutor(logger=logger)
    result = {}

    try:
        # 3. 每日产品表（默认导出范围）
        if scope['export_daily_product']:
            df_daily = executor.query_daily_product_data(
                target_date=target_date, org_ids=org_ids,
            )
            # 关联 APP 产品汇总表（app_product_id 精确匹配，不限制 match_type）
            if enrich_app and not df_daily.empty:
                df_daily = executor.enrich_with_app_product_data(df_daily)
            # 关联子产品基本信息（跨库 sub_id）
            if enrich_sub and not df_daily.empty:
                df_daily = executor.enrich_with_sub_product(df_daily)
            # sale_status_std 转义（确保中文呈现）
            if not df_daily.empty:
                df_daily = translate_sale_status_std(df_daily)

            # v1.3.0 口径修正（2026-09-22，用户裁定）：每日货架表默认排序 + 唯一性检查（自动执行）
            #   口径（唯一权威 = shelf_data_utils.DAILY_PRODUCT_SORT_CONFIG / DAILY_PRODUCT_UNIQUE_FIELDS）：
            #     销售银行 → 销售渠道 → 货架统计日期 → 代销机构销售代码（全升序）
            #   唯一性检查字段与排序字段一致；发现重复仅告警，不阻断导出。
            #   数据库列映射：销售银行=sale_agency, 销售渠道=app_name,
            #                  货架统计日期=capture_date,
            #                  代销机构销售代码=issue_org_sale_code（回退 sale_org_sale_code）
            _daily_code_col = (
                'issue_org_sale_code' if 'issue_org_sale_code' in df_daily.columns
                else ('sale_org_sale_code' if 'sale_org_sale_code' in df_daily.columns else None)
            )
            _daily_sort_cols = []
            _daily_sort_asc = []
            for _col, _asc in [
                ('sale_agency', True), ('app_name', True),
                ('capture_date', True), (_daily_code_col, True),
            ]:
                if _col and _col in df_daily.columns:
                    _daily_sort_cols.append(_col)
                    _daily_sort_asc.append(_asc)
            if _daily_sort_cols:
                df_daily = df_daily.sort_values(
                    by=_daily_sort_cols, ascending=_daily_sort_asc
                ).reset_index(drop=True)
                logger.info(
                    f'[每日产品表] 默认排序（自动执行）: 字段={_daily_sort_cols}, 升序={_daily_sort_asc}'
                )

            # 唯一性检查（字段与排序字段一致，仅检查存在的列）
            _daily_unique_cols = list(_daily_sort_cols)
            if _daily_unique_cols:
                _dup_mask = df_daily.duplicated(subset=_daily_unique_cols, keep=False)
                _dup_count = int(_dup_mask.sum())
                if _dup_count > 0:
                    logger.warn(
                        f'[每日产品表] 唯一性检查告警（自动执行）: 字段组合 '
                        f'{_daily_unique_cols} 存在 {_dup_count} 条重复记录'
                        f'（不阻断导出，仅告警）'
                    )

            result['daily_product'] = df_daily
            logger.info(f'[每日产品表] 最终行数: {len(df_daily)}')

        # 4. 货架采集数据（仅在导出范围内）
        if scope['export_shelf_label']:
            df_shelf = executor.query_shelf_label_data(
                target_date=target_date,
                org_ids=org_ids,
                shelf_labels=scope['shelf_labels'] or None,
                spider_order_mode=spider_config['mode'],
                spider_order_filter=spider_config['spider_order_filter'],
            )
            # 关联货架体系表（带日期过滤）
            if enrich_src and not df_shelf.empty:
                df_shelf = executor.enrich_with_shelf_label_source(df_shelf, target_date)
            # 关联子产品基本信息（通过 product_code / sale_code 也可，此处仍以 sub_id 为主键）
            if enrich_sub and not df_shelf.empty and 'sub_id' in df_shelf.columns:
                df_shelf = executor.enrich_with_sub_product(df_shelf)
            # spider_order 转义
            if not df_shelf.empty and 'spider_order' in df_shelf.columns:
                df_shelf = translate_spider_order(df_shelf)
            result['shelf_label'] = df_shelf
            logger.info(f'[货架采集数据] 最终行数: {len(df_shelf)}')

        # 规范 18/22/31/33/34/35/36：统一导出流程
        # 通过调用 export_unified_excel 触发：主汇总表(18) + 数值格式化(22) +
        # valid 列删除(31) + 导出概览(33) + 日期格式化(34) + 排序确认(35) + 数据检查(36)
        export_cfg = config.get('export', {})
        output_dir, prefix, _ts = resolve_app_shelf_output_dir(export_cfg)

        # 延迟导入避免循环依赖（与 query_engine.py 模式一致）
        from query_engine import export_unified_excel

        export_paths = export_app_shelf_frames(
            result=result,
            output_dir=output_dir,
            prefix=prefix,
            timestamp=_ts,
            target_date=target_date,
            logger=logger,
            export_unified_excel=export_unified_excel,
        )

        log_confirm_audit('app_shelf_export_complete', 'success', audit_config,
                          result={k: len(v) for k, v in result.items()},
                          output_path=export_paths)
        return result

    except Exception as e:
        logger.error(f'APP 货架数据导出失败: {e}')
        import traceback
        logger.error(traceback.format_exc())
        log_confirm_audit('app_shelf_export_error', 'failed', audit_config, result=str(e))
        raise
    finally:
        executor.close()


# ============================================================
# 命令行入口
# ============================================================

def _load_config(config_path: str) -> Dict[str, Any]:
    return load_app_shelf_config(config_path)


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(
        description='APP 货架数据库底层逻辑整合引擎',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  python app_shelf_query_engine.py --config configs/app_shelf_query_template.json
  python app_shelf_query_engine.py --target-date 2026-07-20 --org-ids 491
        ''',
    )
    parser.add_argument('--config', help='JSON 配置文件路径')
    parser.add_argument('--target-date', help='货架统计日期 YYYY-MM-DD')
    parser.add_argument('--org-ids', nargs='*', type=int, help='机构 id 列表')
    parser.add_argument('--shelf-labels', nargs='*', help='货架标签列表')
    parser.add_argument('--spider-order-mode',
                        choices=list(SPIDER_ORDER_MODES.keys()),
                        default=SPIDER_ORDER_DEFAULT, help='采集频次模式')
    parser.add_argument('--include-shelf-data', action='store_true', help='显式包含货架采集数据')
    parser.add_argument('--interactive', action='store_true', help='交互模式（采集频次确认）')
    args = parser.parse_args()

    if args.config:
        cfg = _load_config(args.config)
    else:
        cfg = {}
    if args.target_date:
        cfg['target_date'] = args.target_date
    if args.org_ids:
        cfg['org_ids'] = args.org_ids
    if args.shelf_labels:
        cfg['shelf_labels'] = args.shelf_labels
    cfg.setdefault('spider_order_mode', args.spider_order_mode)
    cfg.setdefault('include_shelf_data', args.include_shelf_data)

    if 'target_date' not in cfg:
        parser.error('必须提供 --target-date 或在配置文件中指定 target_date')

    result = export_app_shelf_data(cfg, interactive=args.interactive)
    print()
    print('=' * 60)
    print('APP 货架数据导出完成')
    print('=' * 60)
    for name, df in result.items():
        print(f'  {name}: {len(df)} 行 x {len(df.columns)} 列')
