#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
shelf_data_utils - 货架数据导出共享工具模块

版本: v1.4.0
创建日期: 2026-07-24
最后更新: 2026-09-22

概述：
  本模块为 export_shelf_data.py 和 export_app_daily_products.py 提供共享的工具函数
  和常量定义，消除两个导出脚本之间的重复代码，确保数据源选择、收益率分类、
  字段顺序规范等逻辑的一致性。

功能模块：
  1. 动态数据源选择（resolve_data_source / resolve_shelf_order_source）
  2. 统一收益率分类（classify_yield_type，基于 data_extraction_utils.app_return_type_rank）
  3. 货架顺序字段验证（validate_order_number）
  4. 条件收益率上下限提取（apply_conditional_yield_range）
  5. 共享常量与辅助函数（label_with_fallback / yes_no_fallback 等）

依赖：
  - scripts/data_extraction_utils.py（app_return_type_rank, yes_no）
  - pandas

依据规范：
  - 规范 6/7/8/10/22/28/31/33/34/35/36
"""

__version__ = '1.4.0'
__created__ = '2026-07-24'

# ============================================================
# 统一引导：通过 importlib.util + kb_path 注入共享路径
# ============================================================
import importlib.util
import os as _os, sys as _sys
_THIS_DIR = _os.path.dirname(_os.path.abspath(__file__))
_KB_ROOT = _os.path.dirname(_THIS_DIR)
_SCRIPTS_DIR = _os.path.join(_KB_ROOT, 'scripts')
_KB_PATH_FILE = _os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
_sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402
# ======================================================================

import pandas as pd

from data_extraction_utils import app_return_type_rank, yes_no


# v2.1.7 显式接口：模块对外暴露的函数/常量
__all__ = [
    # 常量：表名
    'SHELF_LABEL_DATA_TABLE',
    'SHELF_LABEL_SOURCE_TABLE',
    'DAILY_PRODUCT_DATA_TABLE',
    # 数据源选择
    'resolve_data_source',
    'resolve_shelf_order_source',
    # 货架数据源统一路由（「导出范围」确认项唯一落地入口）
    'resolve_shelf_source',
    'resolve_org_shelf_source',
    'SHELF_SCOPE_SHELF_DETAIL',
    'SHELF_SCOPE_DAILY_PRODUCT',
    'SHELF_SCOPE_BOTH',
    'SHELF_SCOPES',
    # 收益率分类
    'classify_yield_type',
    'YIELD_CATEGORY_RANK',
    # 字段验证
    'validate_order_number',
    'POSITIVE_INTEGER_PATTERN',
    # 收益率范围
    'apply_conditional_yield_range',
    # 辅助函数
    'label_with_fallback',
    'yes_no_fallback',
    # 多级货架筛选（v2.1.7 新增）
    'filter_by_shelf_level',
    'build_shelf_level_filter_sql',
    'SHELF_LEVEL_L1',
    'SHELF_LEVEL_L2',
    'SHELF_LEVEL_L3',
    'SHELF_LEVEL_L4',
    'SHELF_LEVEL_COLUMNS',
    'SHELF_LEVEL_CN_COLUMNS',
    'SHELF_LEVEL_ORDER',
]


# ============================================================
# 1. 动态数据源选择
# ============================================================

# 货架详情表（含 shelf_label, order_number, spider_order, num_of_purchase 等货架维度字段）
# 即"每日货架详情表"，是 order_number（货架顺序）的唯一权威数据来源
SHELF_LABEL_DATA_TABLE = 'lh_dc_wealth_app_shelf_label_data'

# 每日货架表（每日产品汇总，不含具体货架标签/采集频次等维度）
DAILY_PRODUCT_DATA_TABLE = 'lh_dc_wealth_app_daily_product_data'

# 货架体系表（货架层级配置：一/二/三/四级货架名称 + 生效起止日期）
# 与货架详情表配套使用；亦是「机构维度货架路径」独立导出的唯一数据源
SHELF_LABEL_SOURCE_TABLE = 'lh_dc_wealth_app_shelf_label_source'


def resolve_data_source(need_shelf_label=False, need_spider_order=False,
                         need_purchase_count=False, need_order_number=False):
    """动态选择数据源表

    当导出需求涉及具体货架标签、第几次采集要求、购买人次或货架顺序等特定维度时，
    使用每日货架详情表(lh_dc_wealth_app_shelf_label_data)；
    在其他常规导出场景下，使用每日货架表(lh_dc_wealth_app_daily_product_data)。

    Args:
        need_shelf_label: 是否需要货架标签维度
        need_spider_order: 是否需要采集频次维度
        need_purchase_count: 是否需要购买人次维度
        need_order_number: 是否需要货架顺序维度

    Returns:
        str: 数据源表名
    """
    if need_shelf_label or need_spider_order or need_purchase_count or need_order_number:
        return SHELF_LABEL_DATA_TABLE
    return DAILY_PRODUCT_DATA_TABLE


def resolve_shelf_order_source():
    """解析货架顺序（order_number）场景的数据源

    所有涉及货架顺序（lh_dc_wealth_app_shelf_label_data 表中的 order_number 字段）
    的业务场景，必须统一使用每日货架详情表作为数据来源。

    每日货架表(lh_dc_wealth_app_daily_product_data)不含 order_number 字段，
    无法提供货架顺序维度数据，因此货架顺序场景强制路由到每日货架详情表。

    Returns:
        str: 数据源表名（固定为 SHELF_LABEL_DATA_TABLE）

    Note:
        本函数为货架顺序场景的专用入口，与 resolve_data_source(need_order_number=True)
        等价，但语义更明确，便于在业务代码中显式表达"此处需要货架顺序"的意图。
    """
    return SHELF_LABEL_DATA_TABLE


# ------------------------------------------------------------
# 1.1 货架数据源统一路由（「导出范围」确认项唯一落地入口）
# ------------------------------------------------------------

# 「导出范围」确认项的三档取值（唯一定义处；export_confirmation 引用本处常量）
SHELF_SCOPE_SHELF_DETAIL = 'shelf_detail'      # 是：货架明细数据（货架详情表 + 配套货架体系表）
SHELF_SCOPE_DAILY_PRODUCT = 'daily_product'    # 否：每日展示产品数据（货架明细按产品去重后的结果）
SHELF_SCOPE_BOTH = 'both'                      # 两者都需要：同时导出货架明细数据与每日展示产品数据

SHELF_SCOPES = (
    SHELF_SCOPE_SHELF_DETAIL,
    SHELF_SCOPE_DAILY_PRODUCT,
    SHELF_SCOPE_BOTH,
)


def resolve_shelf_source(scope=None, *, need_shelf_path=False, need_shelf_order=False,
                         need_capture_order=False, need_purchase_count=False,
                         need_daily_product=False):
    """货架数据源统一路由（唯一权威入口）

    依据「导出范围」确认项的取值（``scope``），或依据需求是否涉及货架维度（``need_*`` 标志），
    决定本次导出取哪些表。判定口径（业务依据）：

    - 货架路径 / 货架排序 / 第几次采集 / 购买人次，都是**随货架位置变化、在每日货架表
      去重时被丢弃**的维度，因此凡涉及其中任一项 → 必须取货架详情表
      ``lh_dc_wealth_app_shelf_label_data``，并配套货架体系表
      ``lh_dc_wealth_app_shelf_label_source``（提供一/二/三/四级货架层级）；
    - 不涉及上述维度 → 取每日货架表 ``lh_dc_wealth_app_daily_product_data``
      （货架明细按产品去重后的结果）；
    - 两者都需要 → 同时取上述两类。

    Args:
        scope: 「导出范围」确认项取值，取值见 :data:`SHELF_SCOPES`。**优先于 need_* 标志。**
        need_shelf_path: 是否涉及货架路径（一级~四级货架）
        need_shelf_order: 是否涉及货架排序（货架顺序 order_number）
        need_capture_order: 是否涉及第几次采集（采集频次 spider_order）
        need_purchase_count: 是否涉及购买人次（num_of_purchase）
        need_daily_product: 是否需要每日展示产品数据（去重后的产品级结果）

    Returns:
        dict: {
            'scope': 归一后的口径标识（SHELF_SCOPES 之一）,
            'use_shelf_detail': bool,   # 是否取货架详情表 + 配套货架体系表
            'use_daily_product': bool,  # 是否取每日货架表
            'tables': List[str],        # 实际取用的表名列表
            'reason': str,              # 判定说明
        }

    Raises:
        ValueError: 当 ``scope`` 非 None 且不在 :data:`SHELF_SCOPES` 中。
    """
    if scope is not None:
        if scope not in SHELF_SCOPES:
            raise ValueError(
                f'未知的货架导出范围 scope={scope!r}，应为 {SHELF_SCOPES} 之一'
            )
        normalized = scope
    else:
        need_dimension = (
            need_shelf_path or need_shelf_order
            or need_capture_order or need_purchase_count
        )
        if need_dimension and need_daily_product:
            normalized = SHELF_SCOPE_BOTH
        elif need_dimension:
            normalized = SHELF_SCOPE_SHELF_DETAIL
        else:
            normalized = SHELF_SCOPE_DAILY_PRODUCT

    if normalized == SHELF_SCOPE_SHELF_DETAIL:
        use_detail, use_daily = True, False
        reason = ('涉及货架路径/货架排序/第几次采集/购买人次'
                  ' → 取货架明细数据（货架详情表 + 配套货架体系表）')
    elif normalized == SHELF_SCOPE_BOTH:
        use_detail, use_daily = True, True
        reason = '既涉及货架维度、又需要每日展示产品数据 → 两类数据均取'
    else:  # SHELF_SCOPE_DAILY_PRODUCT
        use_detail, use_daily = False, True
        reason = '不涉及货架维度 → 取每日展示产品数据（货架明细按产品去重后的结果）'

    tables = []
    if use_detail:
        tables.extend([SHELF_LABEL_DATA_TABLE, SHELF_LABEL_SOURCE_TABLE])
    if use_daily:
        tables.append(DAILY_PRODUCT_DATA_TABLE)

    return {
        'scope': normalized,
        'use_shelf_detail': use_detail,
        'use_daily_product': use_daily,
        'tables': tables,
        'reason': reason,
    }


def resolve_org_shelf_source():
    """解析「机构维度货架路径」独立导出的数据源

    仅用于了解某银行 App 的货架层级结构（与产品维度数据无关，需单独确认），
    唯一数据源为货架体系表 ``lh_dc_wealth_app_shelf_label_source``。

    Returns:
        str: 数据源表名（固定为 :data:`SHELF_LABEL_SOURCE_TABLE`）
    """
    return SHELF_LABEL_SOURCE_TABLE


# ============================================================
# 2. 统一收益率分类
# ============================================================


def classify_yield_type(yield_type_series):
    """对展示收益率类型进行统一分类

    统一使用 data_extraction_utils.app_return_type_rank 进行分类。
    所有需要展示收益率分类的功能都通过此函数进行统一分类处理。

    Args:
        yield_type_series: shelf_yield_type 列（pandas Series 或单值）

    Returns:
        分类结果（Series 或 str）：'收益' / '净值' / '其他' / '空值'
    """
    if isinstance(yield_type_series, pd.Series):
        return yield_type_series.apply(app_return_type_rank)
    return app_return_type_rank(yield_type_series)


# ============================================================
# 3. 货架顺序字段验证
# ============================================================


def validate_order_number(order_number_series):
    """验证货架顺序字段为正整数

    确保货架顺序字段的值为正整数。
    非正整数或无效值将被置为 None。

    Args:
        order_number_series: 货架顺序字段（pandas Series，来源：order_number）

    Returns:
        验证后的 Series，值为正整数或 None
    """
    def _validate_single(v):
        if v is None:
            return None
        try:
            if pd.isna(v):
                return None
        except (TypeError, ValueError):
            pass
        try:
            iv = int(v)
            return iv if iv > 0 else None
        except (TypeError, ValueError):
            return None

    if isinstance(order_number_series, pd.Series):
        return order_number_series.apply(_validate_single)
    return _validate_single(order_number_series)


# ============================================================
# 4. 条件收益率上下限提取
# ============================================================


def apply_conditional_yield_range(yield_lower, yield_upper, yield_category):
    """条件提取收益率上下限

    仅当收益率分类被确认为"收益"类型时，才提取并展示收益率下限（%）和展示收益率上限（%）字段；
    在其他分类情况下，这两个字段应返回空值。

    Args:
        yield_lower: 收益率下限 Series
        yield_upper: 收益率上限 Series
        yield_category: 收益率分类 Series（来自 classify_yield_type）

    Returns:
        tuple: (conditional_lower, conditional_upper) - 条件处理后的下限和上限
    """
    mask = yield_category == '收益'
    conditional_lower = yield_lower.where(mask)
    conditional_upper = yield_upper.where(mask)
    return conditional_lower, conditional_upper


# ============================================================
# 5. 共享常量与辅助函数
# ============================================================

# 募集币种本地映射兜底
# 与 lh_dc_wealth_constant_dict(dict_type='currency') 完全对齐（v2.2 修正：原 16 项版本编号错位，现 14 项为准）
RAISING_CURRENCY_LOCAL_MAP = {
    '1': '人民币', '2': '美元', '3': '欧元', '4': '港币', '5': '日元', '6': '澳元',
    '7': '英镑', '8': '澳门元', '9': '卢布', '10': '加拿大元', '11': '克朗',
    '12': '法郎', '13': '新加坡元', '14': '新西兰元',
}

# 基础库基本信息字段顺序（21字段，含实际募集情况说明）
# 与 query_engine.py 的 DEFAULT_BASIC_FIELDS_ORDER 保持一致
BASIC_FIELDS_ORDER = [
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额', '子产品主标识',
]

# 货架详情表(每日货架表)标准导出字段顺序
DAILY_PRODUCT_EXPORT_FIELDS = [
    '产品ID', '子产品ID', 'App产品ID',
    '登记编码', '发行机构销售代码', '母产品名称', '子产品名称',
    '发行机构类型', '发行机构', '募集方式',
    '产品实际成立日期', '产品实际结束日期', '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级', '开放类型', '募集币种',
    '最短持有期限（天）', '是否初始份额', '是否多份额', '子产品主标识',
    '销售银行', '销售渠道', '货架统计日期',
    '代销机构销售代码', 'App产品名称',
    '销售状态',
    '展示收益率类型', '展示收益率分类',
    '展示收益率下限（%）', '展示收益率上限（%）',
]


# ============================================================
# 货架数据唯一性检查与默认排序规则（自动执行，不作为确认环节）
# ============================================================
# v1.4.0 口径修正（2026-09-22，用户裁定）：两套默认排序此前被装反，现按
#   「表实际拥有的维度字段」归位；排序键与唯一性键成对一致、且全部升序
#   （两表均以 销售银行/销售渠道 起头）：
#     · 货架详情表（含 销售银行/销售渠道/第几次更新/一级~四级货架/货架顺序）：
#         销售银行 → 销售渠道 → 货架统计日期 → 第几次更新 → 一级货架 → 二级货架 → 三级货架 → 四级货架 → 货架顺序（全升序）
#     · 每日货架表（仅 sale_agency / app_name / capture_date / 代销代码 4 个维度）：
#         销售银行 → 销售渠道 → 货架统计日期 → 代销机构销售代码（全升序）
#
# 字段映射（中文导出列名 → 数据库字段名）：
#   销售银行         → sale_agency（货架详情表）/ bank_name（每日货架表，由调用方传入）
#   销售渠道         → app_name
#   货架统计日期     → data_capture_time（货架详情表）/ capture_date（每日货架表）
#   代销机构销售代码 → sale_code（货架详情表）/ sale_org_sale_code 或 issue_org_sale_code（每日货架表）
#   第几次更新       → spider_order
#   一级货架         → l1shelf / src_l1shelf
#   二级货架         → l2shelf / src_l2shelf
#   三级货架         → l3shelf / src_l3shelf
#   四级货架         → l4shelf / src_l4shelf
#   货架顺序         → order_number
# ============================================================

# 货架详情表（lh_dc_wealth_app_shelf_label_data）唯一性检查字段（中文导出列名）
SHELF_DETAIL_UNIQUE_FIELDS = [
    '销售银行', '销售渠道',
    '货架统计日期', '第几次更新',
    '一级货架', '二级货架', '三级货架', '四级货架', '货架顺序',
]

# 货架详情表默认排序规则（全部升序）
SHELF_DETAIL_SORT_CONFIG = [
    ('销售银行', True),
    ('销售渠道', True),
    ('货架统计日期', True),
    ('第几次更新', True),
    ('一级货架', True),
    ('二级货架', True),
    ('三级货架', True),
    ('四级货架', True),
    ('货架顺序', True),
]

# 每日货架表（lh_dc_wealth_app_daily_product_data）唯一性检查字段（中文导出列名）
# 说明：每日货架表不含 第几次更新 / 一级~四级货架 / 货架顺序，仅 4 个维度可用
DAILY_PRODUCT_UNIQUE_FIELDS = [
    '销售银行', '销售渠道', '货架统计日期', '代销机构销售代码',
]

# 每日货架表默认排序规则（全部升序）
DAILY_PRODUCT_SORT_CONFIG = [
    ('销售银行', True),
    ('销售渠道', True),
    ('货架统计日期', True),
    ('代销机构销售代码', True),
]


def resolve_shelf_unique_fields(df) -> list:
    """按表类型返回适用的货架唯一性检查字段（仅保留 df 中实际存在的列）。

    判定：含「第几次更新」列 → 货架详情表；否则 → 每日货架表。
    （货架详情表独有 第几次更新 / 一级~四级货架 / 货架顺序；每日货架表不含这些列。）
    """
    columns = set(getattr(df, 'columns', []) or [])
    candidates = (
        SHELF_DETAIL_UNIQUE_FIELDS if '第几次更新' in columns
        else DAILY_PRODUCT_UNIQUE_FIELDS
    )
    return [c for c in candidates if c in columns]


def apply_default_sort_and_uniqueness_check(
    df,
    sort_config,
    unique_fields,
    logger=None,
    table_label='',
):
    """应用默认排序规则和唯一性检查（v2.2.0 新增）

    在导出前对 DataFrame 自动执行排序和唯一性检查，不作为确认环节。
    排序字段缺失时跳过排序；唯一性字段缺失时跳过唯一性检查。
    唯一性检查发现重复仅记录告警，不阻断导出。

    Args:
        df: 待处理的 DataFrame（列名应为中文导出列名）
        sort_config: 排序配置列表，如 [('销售银行', True), ('销售渠道', True), ...]
        unique_fields: 唯一性检查字段列表，如 ['销售银行', '销售渠道', ...]
        logger: 日志对象（可选）
        table_label: 表标识（用于日志，如 '货架详情表' / '每日货架表'）

    Returns:
        排序后的 DataFrame
    """
    if df is None or df.empty:
        return df

    # 1. 默认排序
    sort_cols = []
    sort_asc = []
    for col, asc in sort_config:
        if col in df.columns:
            sort_cols.append(col)
            sort_asc.append(asc)
    if sort_cols:
        df = df.sort_values(by=sort_cols, ascending=sort_asc).reset_index(drop=True)
        if logger:
            logger.info(
                f'  {table_label}默认排序（自动执行）: '
                f'字段={sort_cols}, 升序={sort_asc}'
            )

    # 2. 唯一性检查
    unique_cols = [c for c in unique_fields if c in df.columns]
    if len(unique_cols) == len(unique_fields):
        dup_mask = df.duplicated(subset=unique_cols, keep=False)
        dup_count = int(dup_mask.sum())
        if dup_count > 0 and logger:
            logger.warn(
                f'  {table_label}唯一性检查告警（自动执行）: 字段组合 '
                f'{unique_cols} 存在 {dup_count} 条重复记录'
                f'（不阻断导出，仅告警）'
            )

    return df


def label_with_fallback(df, label_col, orig_col):
    """获取翻译列，为空时元素级回退到原始列

    pandas Series 不支持 ``or`` 操作做元素级回退，故使用 ``combine_first`` 实现：
    当 label 为 NaN 时使用 orig 的对应值。

    Args:
        df: 源 DataFrame
        label_col: 翻译列名（如 'product_open_type_label'）
        orig_col: 原始列名（如 'product_open_type'）

    Returns:
        Series 或标量：回退后的值序列
    """
    label = df.get(label_col)
    orig = df.get(orig_col)
    if label is None:
        return orig if orig is not None else ''
    if orig is None:
        return label
    return label.combine_first(orig)


def yes_no_fallback(df, label_col, orig_col):
    """布尔字段转是/否，含兜底逻辑

    优先使用 apply_yes_no_columns 生成的 _label 列；
    若 _label 列不存在或为空，手动将 0/1 转为 否/是。

    Args:
        df: 源 DataFrame
        label_col: 翻译列名（如 'sub_is_initial_label'）
        orig_col: 原始列名（如 'sub_is_initial'）

    Returns:
        Series：是/否 字符串序列
    """
    if label_col in df.columns:
        label_series = df[label_col]
        if label_series.notna().any() and (label_series.astype(str).str.strip() != '').any():
            orig = df.get(orig_col)
            if orig is not None:
                return label_series.combine_first(orig)
            return label_series

    if orig_col in df.columns:
        return df[orig_col].apply(yes_no)
    return ''


# ============================================================
# 多级货架筛选机制（v2.1.7 新增）
# ============================================================

# 货架级别常量
SHELF_LEVEL_L1 = 'l1'  # 一级货架
SHELF_LEVEL_L2 = 'l2'  # 二级货架
SHELF_LEVEL_L3 = 'l3'  # 三级货架
SHELF_LEVEL_L4 = 'l4'  # 四级货架

# 货架级别顺序（用于比较"更细的级别"）
SHELF_LEVEL_ORDER = [SHELF_LEVEL_L1, SHELF_LEVEL_L2, SHELF_LEVEL_L3, SHELF_LEVEL_L4]


def _level_index(level: str) -> int:
    """获取货架级别在 SHELF_LEVEL_ORDER 中的索引"""
    if level not in SHELF_LEVEL_ORDER:
        raise ValueError(f'level 必须是 {SHELF_LEVEL_ORDER} 之一，收到: {level!r}')
    return SHELF_LEVEL_ORDER.index(level)

# 货架列名映射
SHELF_LEVEL_COLUMNS = {
    SHELF_LEVEL_L1: 'l1shelf',  # 源数据库字段
    SHELF_LEVEL_L2: 'l2shelf',
    SHELF_LEVEL_L3: 'l3shelf',
    SHELF_LEVEL_L4: 'l4shelf',
}

# 中文列名映射（用于导出 DataFrame）
SHELF_LEVEL_CN_COLUMNS = {
    SHELF_LEVEL_L1: '一级货架',
    SHELF_LEVEL_L2: '二级货架',
    SHELF_LEVEL_L3: '三级货架',
    SHELF_LEVEL_L4: '四级货架',
}


def _is_shelf_value_filled(value) -> bool:
    """判断某个货架级别字段值是否"已填充"（非空、非空字符串、非占位符 '--'）

    用于多级货架筛选时判断"该级货架是否有效"。

    Args:
        value: 字段值

    Returns:
        bool: True 表示已填充（有效），False 表示为空或占位符
    """
    if value is None:
        return False
    if isinstance(value, float):
        try:
            import math
            if math.isnan(value):
                return False
        except Exception:
            pass
    s = str(value).strip()
    # 空字符串、'--'、'None'、'nan' 都视为未填充
    # v2.1.5 修复：'全部' 也是占位符（用于标记"无下一级货架"），视为未填充
    if s == '' or s == '--' or s == '全部' or s.lower() in ('none', 'nan', 'null'):
        return False
    return True


def filter_by_shelf_level(df: pd.DataFrame, level: str) -> pd.DataFrame:
    """按货架级别筛选数据

    当客户说"仅导出一级货架内容"时，筛选条件为：
      - 一级货架名称 不为空
      - 二级货架名称 为空（或"--"占位符）

    依此类推：
      - 仅导出二级货架：一级非空 ∧ 二级非空 ∧ 三级为空
      - 仅导出三级货架：二级非空 ∧ 三级非空 ∧ 四级为空
      - 仅导出四级货架：三级非空 ∧ 四级非空

    Args:
        df: 含 l1shelf/l2shelf/l3shelf/l4shelf 列的 DataFrame
        level: 目标筛选级别 ('l1' / 'l2' / 'l3' / 'l4')

    Returns:
        DataFrame: 筛选后的 DataFrame

    Raises:
        ValueError: level 不在 SHELF_LEVEL_L1..L4 中
    """
    if level not in SHELF_LEVEL_COLUMNS:
        raise ValueError(
            f'level 必须是 {list(SHELF_LEVEL_COLUMNS.keys())} 之一，收到: {level!r}'
        )

    if df is None or len(df) == 0:
        return df

    # 必须包含 4 级货架列
    for col in SHELF_LEVEL_COLUMNS.values():
        if col not in df.columns:
            raise ValueError(
                f'DataFrame 缺少必需的货架列 {col!r}，请先调用 fetch_shelf_label_source 加载货架体系数据'
            )

    target_col = SHELF_LEVEL_COLUMNS[level]
    target_idx = _level_index(level)

    # 目标级别：必须已填充
    mask_filled = df[target_col].apply(_is_shelf_value_filled)

    # 1. 比目标级别更细的级别：必须为全部或空（"为全部或者为空"）
    mask_finer_empty = pd.Series(True, index=df.index)
    for col_level, col_name in SHELF_LEVEL_COLUMNS.items():
        col_idx = SHELF_LEVEL_ORDER.index(col_level)
        if col_idx > target_idx:
            col_empty = ~df[col_name].apply(_is_shelf_value_filled)
            mask_finer_empty = mask_finer_empty & col_empty

    # 2. 比目标级别更粗的级别：必须已填充（"一级货架名称不为空"）
    mask_coarser_filled = pd.Series(True, index=df.index)
    for col_level, col_name in SHELF_LEVEL_COLUMNS.items():
        col_idx = SHELF_LEVEL_ORDER.index(col_level)
        if col_idx < target_idx:
            col_filled = df[col_name].apply(_is_shelf_value_filled)
            mask_coarser_filled = mask_coarser_filled & col_filled

    return df[mask_filled & mask_finer_empty & mask_coarser_filled].copy()


def build_shelf_level_filter_sql(level: str) -> str:
    """生成按货架级别筛选的 SQL WHERE 条件

    用于在 SQL 查询阶段就过滤掉不需要的级别，比 Python 端过滤更高效。

    Args:
        level: 目标筛选级别 ('l1' / 'l2' / 'l3' / 'l4')

    Returns:
        str: SQL WHERE 条件字符串（不含 WHERE 关键字）

    Examples:
        >>> build_shelf_level_filter_sql('l1')
        "(l1shelf IS NOT NULL AND l1shelf != '' AND l1shelf != '--') AND (l2shelf IS NULL OR l2shelf = '' OR l2shelf = '--')"
    """
    if level not in SHELF_LEVEL_COLUMNS:
        raise ValueError(
            f'level 必须是 {list(SHELF_LEVEL_COLUMNS.keys())} 之一，收到: {level!r}'
        )

    target_col = SHELF_LEVEL_COLUMNS[level]
    target_idx = _level_index(level)

    # 1. 目标级别：不为空
    target_not_empty = (
        f"({target_col} IS NOT NULL "
        f"AND TRIM({target_col}) != '' "
        f"AND TRIM({target_col}) != '--')"
    )

    # 2. 比目标级别更细的级别：为 NULL 或空字符串
    finer_empty_parts = []
    for col_level, col_name in SHELF_LEVEL_COLUMNS.items():
        col_idx = SHELF_LEVEL_ORDER.index(col_level)
        if col_idx > target_idx:
            finer_empty_parts.append(
                f"({col_name} IS NULL OR TRIM({col_name}) = '' OR TRIM({col_name}) = '--')"
            )

    # 3. 比目标级别更粗的级别：必须已填充
    coarser_filled_parts = []
    for col_level, col_name in SHELF_LEVEL_COLUMNS.items():
        col_idx = SHELF_LEVEL_ORDER.index(col_level)
        if col_idx < target_idx:
            coarser_filled_parts.append(
                f"({col_name} IS NOT NULL AND TRIM({col_name}) != '' AND TRIM({col_name}) != '--')"
            )

    all_parts = [target_not_empty] + coarser_filled_parts + finer_empty_parts
    return " AND ".join(all_parts)

