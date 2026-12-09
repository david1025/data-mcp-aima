#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
query_engine - 统一查询引擎（v3.1 核心）

版本: v3.5
创建日期: 2026-06-26
最后更新: 2026-09-26
修订历史:
  v3.4 (2026-09-23): 新增样例导出能力——export_unified_excel 新增 sample_rows 参数
                     （亦支持经 task_context['__sample_rows__'] 传入）：>0 时进入样例模式，
                     输出重命名为 `{base}_样例{ext}`、数据底稿仅保留前 N 条、关闭自动检查与参考 sheet；
                     用于"参数确认后先导出前 30 条样例供用户核对"的前置环节（详见 scripts/sample_data_check.py）。
  v3.3 (2026-09-23): 整数格式判定扩展为 `_is_integer_col`——白名单列之外，"（天）"量纲列
                     （如「{窗口}最大回撤持续时间（天）」「{窗口}最大回撤修复时间（天）」）
                     亦按整数（number_format='0'）转换与展示，修复回撤天数写成 7.00 的小数展示缺陷。
  v3.2 (2026-09-17): 修复 pandas 3.x 下 pd.NA 导致写盘崩溃（ValueError: Cannot convert <NA> to Excel）：
                     ① 写盘前统一调用 normalize_missing_for_excel 归一缺失值表示；
                     ② _to_numeric / _to_integer 增加 _is_missing 判定（原判定只认 float 型 NaN，
                        漏掉 pandas 可空扩展类型的 pd.NA，导致 pd.NA 原样透传到 Excel 写盘）
  v3.0 (2026-07-02): 合并 priority_query.py；新增单位归一化；新增批量优先级查询；切换统一路径模板
  v2.0 (2026-07-01): 初版核心逻辑

设计目标：
  1. 字段过滤：除用户明确要求的字段外，不导出多余字段（费率类可选）
  2. 全量查询：MySQL + ES 一律全量，不做抽样
  3. ES 分级查询：subId 优先，productId 回退（按索引分别尝试）
  4. 整合输出：默认输出"汇总表"（一行 = 一条主键）；原始数据放参考 sheet
  5. 优先级查询：单字段/多字段 × 单主键/多主键
  6. 单位归一化：ES 业绩指标 + 费率字段自动 × 100 → 还原为小数

依赖:
    kb_path           - 统一路径模板（自动）
    mydb_module       - MySQL 连接
    field_maps        - ES 字段映射
    es_client         - ES 客户端
    base_db_field_registry - 基础数据库字段注册表
    data_extraction_utils - 13 项基础规范工具函数
"""

__version__ = '3.5.0'

import os
import re
import traceback
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import kb_path  # 统一 sys.path 模板
import path_manager

import pandas as pd

from export_sheet_constants import MAIN_DATA_SHEET_NAME
from sample_data_check import sample_path_for

import mydb_module as mm
import my_log
from stat_table_format import num_fmt_for_export

from base_db_field_registry import (
    get_base_db_field_map,
    get_field_table,
    is_field_in_base_db,
    get_tables_for_key_type,
)
from data_extraction_utils import (
    apply_dict_labels_batch,
    apply_yes_no_columns,
    dedupe_by_key,
    query_by_ids,
    query_by_sub_ids,
    compute_rate_total,
    normalize_missing_for_excel,
    reorder_stat_date_columns,
)
from es_client import (
    CATEGORY_INDEX_MAP,
    ES_HOST,
    ALL_FIELD_MAPS,
    get_es_client,
    en_to_cn,
    cn_to_en,
    es_query_by_sub_ids_batch,
    es_query_by_product_ids_batch,
    es_query_by_sub_id,
    es_query_by_product_id,
    es_query_by_product_code,
    load_field_mapping_from_index,
    reset_field_mapping_cache,
)


# ============================================================
# 全局常量
# ============================================================

# 数据源标识
SRC_MYSQL = 'mysql'
SRC_ES = 'es'
SRC_NONE = 'none'

# 全局导出设置：导出结果是否保留 "MySQL_原始" 参考 sheet。
# 默认 False（所有导出结果不再保留该 sheet，以减轻导出结果文件大小）；
# 个别任务确需该参考页时，可在调用 export_unified_excel / export_with_confirmation
# 时显式传参 include_mysql_raw_sheet=True 覆盖本设置。
INCLUDE_MYSQL_RAW_SHEET = False

# 收费类字段黑名单（需要用户明确要求"费率信息"才导出）
# 包含：MySQL 中文字段 + ES 英文字段
FEE_RELATED_CN = {
    # ===== MySQL 中文字段 =====
    # v2.1.26 修复：移除"费率日期"
    #   原因：固定费率信息导出主题的"费率日期"是业务对外字段（不是底层数据库时间戳）
    #   用户最新要求"不允许过滤费率日期，在导出的字段里需要有费率统计日期"
    #   仅保留数值类的费率字段
    '销售费', '托管费', '固定管理费', '申购费', '赎回费', '其他费用',
    '费率总计', '销售服务费', '销售费(%)', '托管费(%)', '固定管理费(%)',
    '申购费(%)', '赎回费(%)', '其他费用(%)', '费率总计(%)',
    '业绩报酬', '浮动费率', '超额业绩报酬', '固定管理费率', '销售服务费率',
    '管理费率', '托管费率', '认购费率', '申购费率', '赎回费率',
    # ===== ES 英文字段（基础费率） =====
    'subscriptionFee', 'purchaseFee', 'redemptionFee', 'fixedManagementFee',
    'custodyFee', 'salesFee', 'subscriptionAndPurchaseAndRedemptionFee',
    'salesAndManagementAndCustodyFee',
    # ===== ES 浮动费率规则字段 =====
    'floatingFeeDate', 'feeDate', 'feeSource',
    'feeBasis1', 'feeBasis2', 'feeBasis3', 'feeBasis4', 'feeBasis5', 'feeBasis6',
    'feeMethod1', 'feeMethod2', 'feeMethod3', 'feeMethod4', 'feeMethod5', 'feeMethod6',
    'feeRate1', 'feeRate2', 'feeRate3', 'feeRate4', 'feeRate5', 'feeRate6',
    'feeRate1And2And3',
    'feeRateCap1', 'feeRateCap2', 'feeRateCap3', 'feeRateCap4',
}

# 费率字段子串关键词（用于模糊匹配含后缀的费率字段，如 '销售费(%)'）
# 比 '费' in f 更精确，避免误伤含"费"但非费率的字段
FEE_KEYWORDS = (
    '费率', '销售费', '托管费', '管理费', '申购费', '赎回费',
    '其他费用', '费率总计', '销售服务费',
)

# v2.1.11 模块化：基本信息字段定义已迁移至 scripts/basic_info_fields.py（v3.0 架构统一迁移）
# 此处保留 re-export 以兼容现有代码（task_router 等仍可从 query_engine 导入）
# 新代码应直接从 basic_info_fields 导入
# --- 原始定义已迁移，以下为向后兼容 re-export ---
# 默认基本信息字段（不需要用户指定就导出）
# 注意：此处为集合（无序），仅用于"是否包含"判断
# 字段顺序以 DEFAULT_BASIC_FIELDS_ORDER 为准（规范 12 v3.1）
# v2.1.20 修正：去除'募集开始日期'/'募集结束日期'，回归 21 字段标准
#   这两个字段属于发行信息主题（参考发行信息导出底层逻辑.md §3.1），不应纳入基础信息
DEFAULT_BASIC_FIELDS_CN = {
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额', '子产品主标识',
}

# 默认字段权威顺序（规范 12 v3.1，共 21 个，含子产品主标识放最后）
# v4.5 新增：实际募集情况说明（actual_raising_statement），用于验证存续判定
# v2.1.10 修复：'最短持有期限' → '最短持有期限（天）'（统一单位标识，与成立情况模块一致）
# v2.1.20 修正：去除'募集开始日期'/'募集结束日期'，回归 21 字段标准
#   这两个字段属于发行信息主题（参考发行信息导出底层逻辑.md §3.1），不应纳入基础信息
DEFAULT_BASIC_FIELDS_ORDER = [
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额',
    # 子产品主标识为辅助字段，放最后
    '子产品主标识',
]

# ============================================================
# 维度字段筛选规则
# ============================================================
# 母产品维度：保留 是否初始份额、子产品主标识；忽略 子产品ID、发行机构销售代码、子产品名称
# 子产品维度：全部默认字段保留，不额外忽略
DIMENSION_FIELD_RULES = {
    'product': {
        'keep_extra': ['是否初始份额', '子产品主标识'],   # 即使来自子产品表也保留
        'ignore': ['子产品ID', '发行机构销售代码', '子产品名称'],
    },
    'sub': {
        'keep_extra': [],
        'ignore': [],
    },
}

# 母产品维度默认字段顺序
# 去除子产品专属字段，保留 是否初始份额 + 子产品主标识
# v2.1.20 修正：去除'募集开始日期'/'募集结束日期'，回归基础信息 21 字段标准
#   这两个字段属于发行信息主题，不应纳入基础信息
PRODUCT_DIMENSION_FIELDS_ORDER = [
    '产品ID', '登记编码', '母产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额', '子产品主标识',
]


def get_dimension_fields_order(dimension='sub'):
    """根据产品维度返回字段权威顺序

    Args:
        dimension: 'sub'（子产品维度，默认）或 'product'（母产品维度）

    Returns:
        字段顺序列表
    """
    if dimension == 'product':
        return list(PRODUCT_DIMENSION_FIELDS_ORDER)
    return list(DEFAULT_BASIC_FIELDS_ORDER)


def filter_fields_by_dimension(fields, dimension='sub'):
    """根据产品维度筛选字段

    母产品维度规则：
      - 忽略：子产品ID、发行机构销售代码、子产品名称
      - 保留：是否初始份额、子产品主标识（即使源自子产品表）

    Args:
        fields: 候选字段列表
        dimension: 'sub' 或 'product'

    Returns:
        筛选后的字段列表
    """
    rules = DIMENSION_FIELD_RULES.get(dimension, {})
    ignore_set = set(rules.get('ignore', []))

    result = [f for f in fields if f not in ignore_set]
    return result

# ES 业绩指标 + 费率字段（已 ×100，归一化时除以 100）
ES_PERCENT_FIELDS = {
    # 业绩指标
    'annualizedReturn', 'maxDrawdown', 'volatility', 'downsideVolatility',
    # 费率
    'salesFee', 'fixedManagementFee', 'custodyFee', 'subscriptionFee',
    'purchaseFee', 'redemptionFee',
    'subscriptionAndPurchaseAndRedemptionFee', 'salesAndManagementAndCustodyFee',
    'feeRate1', 'feeRate2', 'feeRate3', 'feeRate4', 'feeRate5', 'feeRate6',
    'feeRate1And2And3', 'feeRateCap1', 'feeRateCap2', 'feeRateCap3', 'feeRateCap4',
}


# ============================================================
# 字段过滤机制
# ============================================================

def filter_allowed_fields(fields: List[str], user_requested_fee: bool = False) -> List[str]:
    """
    字段过滤机制（规范 19）：
      - 始终允许默认基本信息字段
      - 收费类字段只在 user_requested_fee=True 时导出
      - 其他字段原样保留
    """
    allowed = []
    skipped_fee = []
    for f in fields:
        if f in FEE_RELATED_CN or any(kw in f for kw in FEE_KEYWORDS):
            if user_requested_fee:
                allowed.append(f)
            else:
                skipped_fee.append(f)
        else:
            allowed.append(f)

    if skipped_fee:
        print(f'[字段过滤] 已过滤 {len(skipped_fee)} 个费率相关字段（用户未要求费率信息）: {skipped_fee[:5]}...')

    return allowed


# ============================================================
# 单位归一化（规范 16）
# ============================================================

def normalize_es_to_mysql_unit(
    value: Any,
    field_name: str,
) -> Any:
    """
    将 ES 字段值归一化为 MySQL 约定的小数单位。

    ES 端 annualizedReturn / maxDrawdown / volatility / downsideVolatility / 费率字段
    都是"已 ×100"的值，跨数据源整合时需要除以 100 才能和 MySQL 对齐。

    Args:
        value: 原始 ES 字段值（可能是 float/int/Decimal/None）
        field_name: ES 字段英文名，用于判断是否需要除以 100

    Returns:
        归一化后的值：
          - 百分比字段（ES_PERCENT_FIELDS 中的）：float(value) / 100
          - 非百分比字段：原值透传
          - None：透传 None
          - 转换失败：透传原值
    """
    if field_name in ES_PERCENT_FIELDS and value is not None:
        try:
            return float(value) / 100
        except (ValueError, TypeError):
            return value
    return value


# ============================================================
# MySQL 统一查询
# ============================================================

def mysql_query_basic_info(
    db,
    target_org_ids: List[int],
    target_date: str,
    fields_cn: List[str],
    logger=None,
    include_fee: bool = False,
    survival_type: str = 'point',
    date_range: tuple = None,
    product_dimension: str = 'sub',
    target_sub_ids: List[str] = None,  # v2.1.7：子产品 ID 白名单（外部传入场景）
    # v2.3.1 新增：产品键白名单（销售对象产品级筛选场景）
    #   依据《数据提取规范》规范 40.1：销售对象筛选为产品级判断——保留命中产品下的
    #   **所有**子产品（不去重、不按 main_flag/is_initial 过滤），由去重阶段
    #   按 main_flag DESC, is_initial DESC 取第一条作为代表 sub_id（规范 47）。
    #   与 target_sub_ids 二选一（互斥），同时提供时优先 target_sub_ids（保持旧行为）。
    product_keys_whitelist: list = None,  # [(product_code, sale_code), ...]
    # v2.1.9 升级：去重控制开关（用户确认原则：除"申赎信息"外都需要去重）
    enable_dedupe: bool = True,            # 是否按 (product_code, sale_code) 去重
    dedupe_key_cols: tuple = ('product_code', 'sale_code'),  # 去重 key 列
    return_id_sets: bool = False,         # 是否同时返回 4 ID 集合（sub_id, product_id, product_code, sale_code）
    # v2.1.10 升级：日期判据字段（用于 new_issue 模式）
    #   v2.1.17 修正：默认从 'actual_start_date' 改为 'first_raising_start_date'
    #     根因：新发产品的业务语义应按"募集开始日期"筛选，而非"产品实际成立日期"
    #     "新发或发行标准确认"和"新发或发行类型"确认项均引用"募集开始日期"
    #     旧默认值 'actual_start_date' 导致部分场景显示"产品实际成立日期"而非"募集开始日期"
    #     修复：默认改为 'first_raising_start_date'（募集开始日期），与发行信息主题一致
    new_issue_date_field: str = 'first_raising_start_date',
    # v2.1.14 新增：独立的新发区间筛选（与 survival_type 解耦）
    #   用于"6 月新发 + 存续不限制"场景：
    #   - survival_type 控制 actual_start_date / actual_end_date / actual_raising_statement 的存续条件
    #   - new_issue_date_range 单独追加 WHERE 子句：new_issue_date_field BETWEEN A AND B
    #   - 两个条件独立 AND 组合，互不干扰
    new_issue_date_range: tuple = None,  # ('2026-06-01', '2026-06-30')；None 时不追加
    # v2.1.11 新增：业务字段值筛选（风险等级、投资性质、开放类型等）
    field_filters: dict = None,  # {中文字段名: [值列表]}，如 {'风险等级': [3, 4], '投资性质': ['固定收益类']}
    # 2026-09-14 新增：子产品维度附加派生字段（是否追加「母产品实际成立日期」+「是否为新增份额」）
    #   口径：份额的实际成立日期与母产品实际成立日期不一致 → 新增份额
    #   仅子产品维度生效（母产品维度无"份额"概念）；默认 True，母产品维度调用方可传 False
    include_new_share_flag: bool = True,
    # 2026-09-17 新增：可选附加派生字段「母产品实际结束日期」（`lh_dc_wealth_product.actual_end_date`）
    #   全局派生能力（与「母产品实际成立日期」同构），用于逐日宽表的**到期日右边界**截断与检查规则 R098。
    #   ⚠️ 输出范围：**仅「逐日序列展示」主题显式传 True**（经 basic_info_fields.resolve_extra_fields(True)）；
    #   其余主题保持默认 False → 字段块 = 21 默认 + 2 派生不变（向后兼容）。
    include_prod_end_date: bool = False,
):
    """
    统一 MySQL 基本信息查询（应用 13 项规范 + 字段过滤）。

    规范 20（v3.1）：存续产品时间范围判断
      - survival_type='point'（默认）：时间点存续，target_date 作为时点 A
        判定：actual_start_date <= A AND (actual_end_date IS NULL OR actual_end_date >= A)
      - survival_type='range'：时间段存续，date_range=(A, B)
        判定：actual_start_date <= B AND (actual_end_date IS NULL OR actual_end_date >= A)

    v2.1.9 升级（用户确认架构原则）：
      "根据筛选条件，找到对应的 product_code、sale_code、product_id 和 sub_id，
       满足去重要求（申赎信息除外），最后根据业务主题匹配字段"

      - 内部统一流程：
        1. 根据 survival_type + date_range 一次 SQL 查 4 ID 集合
           （sub_id, product_id, product_code, sale_code）
        2. 默认按 (product_code, sale_code) 去重（规范 13）— enable_dedupe 控制
        3. 根据 business_category 匹配字段
      - enable_dedupe=False 用于"申赎信息"场景（每个 sub_id 都是独立事件，不能去重）
      - return_id_sets=True 时返回 (df, id_sets) 元组，便于下游使用 4 ID 集合

    v2.3.1 升级（规范 40.1 销售对象产品级筛选）：
      - product_keys_whitelist：[(product_code, sale_code), ...] 产品键白名单。
        依据《数据提取规范》规范 40.1，销售对象筛选为**产品级判断**：
        保留命中产品下的**所有**子产品（不按 sub_id 过滤、不按 main_flag/is_initial 过滤），
        由去重阶段按 main_flag DESC, is_initial DESC 取第一条作为代表 sub_id（规范 47）。
      - 与 target_sub_ids 互斥（同时提供时优先 target_sub_ids 保持旧行为）。
    """
    if logger:
        logger.info(f'MySQL 基础信息查询：org_ids={target_org_ids}, fields={len(fields_cn)}, survival={survival_type}')

    if not target_org_ids:
        if logger:
            logger.warn('  org_ids 为空列表，返回空 DataFrame')
        return pd.DataFrame()

    try:
        db.connect_db()
    except Exception as e:  # 修复 #16：数据库连接失败友好提示
        raise ConnectionError(f'无法连接数据库: {e}') from e
    org_ids_str = ','.join([str(o) for o in target_org_ids])

    # 规范 20（v4.5 修正）：存续判定规则
    #   区间存续：actual_start_date <= B AND actual_end_date > A AND actual_raising_statement != 5
    #   时间点存续：actual_start_date <= A AND actual_end_date > A AND actual_raising_statement != 5
    #   注：actual_end_date 使用严格大于（>），到期日当天不视为存续
    #       actual_raising_statement != 5 排除已终止产品
    # v2.1.10 修复：FROM 始终使用 lh_dc_wealth_sub_product s，table_alias 固定为 's'
    #   母产品维度（product_dimension='product'）通过去重实现（每母产品取一条）
    table_alias = 's'
    raising_stmt_field = f'{table_alias}.actual_raising_statement'

    # 规范 20（v4.5 修正）：存续判定规则
    #   区间存续：actual_start_date <= B AND actual_end_date > A AND actual_raising_statement != 5
    #   时间点存续：actual_start_date <= A AND actual_end_date > A AND actual_raising_statement != 5
    #   注：actual_end_date 使用严格大于（>），到期日当天不视为存续
    #       actual_raising_statement != 5 排除已终止产品
    #
    # v2.1.7 升级：扩展 6 种存续模式（与确认项'存续产品模式'对应）
    #   1. point：统计日期存续（actual_start_date <= A AND (end IS NULL OR end > A) AND != 5）
    #   2. point_today：最新日期存续（同上但 A = CURRENT_DATE）
    #   3. range：统计区间存续（actual_start_date <= B AND (end IS NULL OR end > A) AND != 5）
    #   4. no_date_founded：不限定日期但需要成立（仅 != 5）
    #   5. no_date_established：不限定日期但需要已经成立（actual_start_date <= A AND != 5）
    #   6. no_filter：日期和状态不限制（无 WHERE 条件）
    #
    # v2.1.8 升级：新增 模式 7
    #   7. new_issue：新发产品（筛选字段 ∈ [A, B]）
    #      与 range 区别：range 是"区间内存续"，new_issue 是"区间内筛选字段落入"
    #      用途：任务 4 类场景（"X 月新发产品"=X 月内筛选字段落入区间的产品）
    #   v2.1.10 升级：date_field 可配置（new_issue_date_field 参数）
    #     v2.1.17 修正：默认改为 first_raising_start_date（募集开始日期）
    #     - 基础信息模块和发行信息主题均默认 first_raising_start_date（募集开始日期）
    #     - 用户可通过"新发日期字段"确认项覆盖为 actual_start_date 等
    #     - 旧默认值 actual_start_date（产品实际成立日期）已废弃

    # v2.1.30 修正：募集情况说明过滤逻辑已合并到存续产品模式
    #   模式 1-5（point/point_today/range/no_date_founded/no_date_established）必须过滤（业务约束）
    #   模式 6（no_filter）默认不过滤（审计场景）
    #   原独立确认项"募集情况说明过滤"已移除，不再读取确认状态
    # v2.1.12 修复：原定义在 survival_cond 之后导致 UnboundLocalError--移到前面
    exclude_failed_raising = True
    if survival_type in ('no_filter',):
        # 模式 6：日期和状态不限制，默认不过滤募集失败产品
        exclude_failed_raising = False

    from datetime import date as _date
    if survival_type == 'new_issue' and date_range:
        # 模式 7（v2.1.8 新增）：区间内新成立（新发产品）
        #   判定：date_field >= A AND date_field <= B
        #   不考虑 actual_end_date 和 raising_statement（不限定"已结束"或"募集失败"）
        #   用途：任务 4 类场景（"X 月新发产品"）
        # v2.1.10 升级：date_field 可配置（默认 actual_start_date，可改 first_raising_start_date）
        #   任务 4 走"发行信息"业务主题时，应使用 first_raising_start_date（募集开始日期）
        date_a, date_b = date_range
        date_field = new_issue_date_field
        survival_cond = (
            f"{table_alias}.{date_field} >= '{date_a}' "
            f"AND {table_alias}.{date_field} <= '{date_b}'"
        )
        if logger:
            logger.info(f'  存续类型=新发产品（区间内{date_field}），范围={date_a} ~ {date_b}')
    elif survival_type == 'range' and date_range:
        date_a, date_b = date_range
        # v2.1.13：是否追加 raising_statement != 5 取决于 exclude_failed_raising
        if exclude_failed_raising:
            survival_cond = (
                f"{table_alias}.actual_start_date <= '{date_b}' "
                f"AND ({table_alias}.actual_end_date IS NULL OR {table_alias}.actual_end_date > '{date_a}') "
                f"AND ({raising_stmt_field} IS NULL OR {raising_stmt_field} != 5)"
            )
        else:
            survival_cond = (
                f"{table_alias}.actual_start_date <= '{date_b}' "
                f"AND ({table_alias}.actual_end_date IS NULL OR {table_alias}.actual_end_date > '{date_a}')"
            )
        if logger:
            logger.info(f'  存续类型=统计区间存续，范围={date_a} ~ {date_b}，排除actual_raising_statement=5={exclude_failed_raising}')
    elif survival_type == 'point_today':
        # 模式 2：最新日期存续（target_date = today）
        today = _date.today().strftime('%Y-%m-%d')
        if exclude_failed_raising:
            survival_cond = (
                f"{table_alias}.actual_start_date <= '{today}' "
                f"AND ({table_alias}.actual_end_date IS NULL OR {table_alias}.actual_end_date > '{today}') "
                f"AND ({raising_stmt_field} IS NULL OR {raising_stmt_field} != 5)"
            )
        else:
            survival_cond = (
                f"{table_alias}.actual_start_date <= '{today}' "
                f"AND ({table_alias}.actual_end_date IS NULL OR {table_alias}.actual_end_date > '{today}')"
            )
        if logger:
            logger.info(f'  存续类型=最新日期存续，时点={today}（当前日期），排除actual_raising_statement=5={exclude_failed_raising}')
    elif survival_type == 'no_date_founded':
        # 模式 4：不限定日期但需要成立（仅 != 5）
        if exclude_failed_raising:
            survival_cond = f"({raising_stmt_field} IS NULL OR {raising_stmt_field} != 5)"
        else:
            survival_cond = '1=1'
        if logger:
            logger.info(f'  存续类型=不限定日期但需要成立（仅排除actual_raising_statement=5={exclude_failed_raising}）')
    elif survival_type == 'no_date_established':
        # 模式 5：不限定日期但需要已经成立（actual_start_date <= A AND != 5）
        # A 用 target_date（无则用 today）
        anchor_date = target_date if target_date else _date.today().strftime('%Y-%m-%d')
        if exclude_failed_raising:
            survival_cond = (
                f"{table_alias}.actual_start_date <= '{anchor_date}' "
                f"AND ({raising_stmt_field} IS NULL OR {raising_stmt_field} != 5)"
            )
        else:
            survival_cond = f"{table_alias}.actual_start_date <= '{anchor_date}'"
        if logger:
            logger.info(f'  存续类型=不限定日期但需要已经成立，时点={anchor_date}，排除actual_raising_statement=5={exclude_failed_raising}')
    elif survival_type == 'no_filter':
        # 模式 6：日期和状态不限制（无 WHERE 条件）
        survival_cond = '1=1'
        if logger:
            logger.info(f'  存续类型=日期和状态不限制（不过滤，募集情况过滤={exclude_failed_raising}）')
    else:
        # 默认：模式 1 时间点存续
        if exclude_failed_raising:
            survival_cond = (
                f"{table_alias}.actual_start_date <= '{target_date}' "
                f"AND ({table_alias}.actual_end_date IS NULL OR {table_alias}.actual_end_date > '{target_date}') "
                f"AND ({raising_stmt_field} IS NULL OR {raising_stmt_field} != 5)"
            )
        else:
            survival_cond = (
                f"{table_alias}.actual_start_date <= '{target_date}' "
                f"AND ({table_alias}.actual_end_date IS NULL OR {table_alias}.actual_end_date > '{target_date}')"
            )
        if logger:
            logger.info(f'  存续类型=统计日期存续，时点={target_date}，排除actual_raising_statement=5={exclude_failed_raising}')

    # v2.1.7 新增：target_sub_ids 白名单（用于"新发产品"等精确子集场景）
    # v2.3.3 修复：白名单过大时单个 IN 子句挂起，与 product_keys 白名单统一改为分块查询。
    sub_id_chunks = []               # 元素为 (SQL 片段, 参数元组)；空列表 = 无 sub_id 白名单
    SUB_ID_CHUNK = 5000              # sub_id 白名单分块大小（sub_id 有 idx_sub_id 索引，分块后走索引）
    if target_sub_ids:
        for i in range(0, len(target_sub_ids), SUB_ID_CHUNK):
            batch = target_sub_ids[i:i + SUB_ID_CHUNK]
            placeholders = ','.join(['%s'] * len(batch))
            fragment = f' AND s.sub_id IN ({placeholders})'
            sub_id_chunks.append((fragment, tuple(batch)))
        if logger:
            logger.info(f'  应用 sub_id 白名单：{len(target_sub_ids)} 个子产品，'
                        f'分 {len(sub_id_chunks)} 块查询（{SUB_ID_CHUNK}/块）')

    # v2.3.1 新增：product_keys_whitelist 产品键白名单（规范 40.1 销售对象产品级筛选）
    #   与 target_sub_ids 互斥；优先保留 target_sub_ids 旧行为。
    #   v2.3.2 修复：白名单可达数十万，单个 IN 子句导致 MySQL 长时间挂起，
    #     改为按产品键分块（PRODUCT_KEY_CHUNK/块）查询后拼接（沿用 query_by_ids 分段思路）。
    product_key_chunks = []          # 元素为已拼好的 SQL 片段；空列表 = 无白名单
    PRODUCT_KEY_CHUNK = 5000         # 产品键白名单分块大小（规范 40.1 场景白名单可达数十万）
    if not target_sub_ids and product_keys_whitelist:
        key_pairs = []
        for pc, sc in product_keys_whitelist:
            key_pairs.append(f"('{str(pc).replace(chr(39), chr(39)+chr(39))}', "
                             f"'{str(sc).replace(chr(39), chr(39)+chr(39))}')")
        if key_pairs:
            for i in range(0, len(key_pairs), PRODUCT_KEY_CHUNK):
                batch = key_pairs[i:i + PRODUCT_KEY_CHUNK]
                product_key_chunks.append(f' AND (s.product_code, s.sale_code) IN ({",".join(batch)})')
            if logger:
                logger.info(f'  应用产品键白名单（规范40.1 销售对象产品级筛选）：{len(key_pairs)} 个产品，'
                            f'分 {len(product_key_chunks)} 块查询（{PRODUCT_KEY_CHUNK}/块，保留全部子产品）')

    # v2.1.11：业务字段值筛选 - 子产品表字段直接加入 WHERE
    field_filter_cond = ''
    # v2.1.12 修复：exclude_failed_raising 已在 survival_cond 构造前定义（上方）
    #   原代码在此处重复定义导致 UnboundLocalError

    field_filter_cond = ''
    if field_filters:
        # 导入筛选工具（延迟导入避免循环依赖）
        from basic_info_fields_runtime import (
            apply_field_filters_dataframe,
            build_filter_sql_conditions,
        )

        same_table_cond, _cross_table_params = build_filter_sql_conditions(field_filters)
        if same_table_cond:
            field_filter_cond = f' AND {same_table_cond}'

    # PyMySQL applies %-formatting to the complete SQL when bound params exist.
    # Escape percent signs from literal LIKE patterns so they survive that formatting.
    if sub_id_chunks and field_filter_cond:
        field_filter_cond = field_filter_cond.replace('%', '%%')

    # v2.1.14 新增：独立的"新发日期"区间条件（与 survival_cond 并列 AND）
    #   当用户希望"6月新发 + 存续不限制"时，把区间 [A, B] 单独传入 new_issue_date_range
    #   SQL 条件：new_issue_date_field BETWEEN A AND B
    #   与 survival_type='new_issue' 互斥（避免双重应用）
    new_issue_date_filter = ''
    if new_issue_date_range and survival_type != 'new_issue':
        ni_a, ni_b = new_issue_date_range
        new_issue_date_filter = (
            f" AND {table_alias}.{new_issue_date_field} >= '{ni_a}' "
            f"AND {table_alias}.{new_issue_date_field} <= '{ni_b}'"
        )
        if logger:
            logger.info(
                f'  v2.1.14: 独立新发区间筛选（{new_issue_date_field}） {ni_a} ~ {ni_b}，'
                f'与 survival_type={survival_type} 独立 AND 组合'
            )

    # v2.1.14 新增：打印"实际生效 SQL 条件摘要"，便于适配器追溯
    #   解决"用户不知道 no_filter 实际过滤了什么"问题
    if logger:
        logger.info('  ' + '=' * 60)
        logger.info(f'  [v2.1.14 实际生效条件摘要]')
        logger.info(f'    survival_type: {survival_type}')
        logger.info(f'    survival_cond: {survival_cond}')
        if new_issue_date_filter:
            logger.info(f'    new_issue_date_range: {new_issue_date_range} (field={new_issue_date_field})')
            logger.info(f'    new_issue_date_filter: {new_issue_date_filter.strip()}')
        else:
            logger.info(f'    new_issue_date_range: None (未启用新发/到期/成立区间确认)')
        if sub_id_chunks:
            logger.info(f'    sub_id 白名单: {len(target_sub_ids)} 个，{len(sub_id_chunks)} 块')
        if product_key_chunks:
            logger.info(f'    product_keys 白名单（规范40.1）: {len(product_keys_whitelist)} 个产品，'
                        f'{len(product_key_chunks)} 块，保留全部子产品')
        if field_filter_cond:
            logger.info(f'    field_filters: {field_filters}')
        logger.info('  ' + '=' * 60)

    sql = f"""
    SELECT
        s.sub_id, s.sub_product_name, s.sale_code,
        s.product_id, s.product_code,
        s.actual_start_date, s.actual_end_date,
        s.actual_raising_statement,
        s.min_holding_period, s.org_id,
        s.main_flag, s.is_initial,
        s.internal_rating,
        -- v2.1.13 升级：发行信息主题必查字段（与发行信息导出底层逻辑.md §3.1 对齐）
        s.first_raising_start_date, s.first_raising_end_date
    FROM lh_dc_wealth_sub_product s
    WHERE s.org_id IN ({org_ids_str}) AND s.valid = 1
      -- 规范 46：过滤测试产品（is_test_sub_product=1）；NULL 视为非测试保留
      AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
      AND {survival_cond}{{whitelist_frag}}{new_issue_date_filter}{field_filter_cond}
    ORDER BY s.product_code, s.sale_code, s.main_flag DESC, s.is_initial DESC
    """
    # v2.3.2/v2.3.3：白名单分块执行后拼接（sub_id 或 product_keys，互斥；避免单 IN 子句挂起）
    #   无白名单时整表一次查询
    df_parts = []
    if sub_id_chunks:
        query_chunks = sub_id_chunks
    elif product_key_chunks:
        query_chunks = [(fragment, None) for fragment in product_key_chunks]
    else:
        query_chunks = [('', None)]

    for _frag, _params in query_chunks:
        _sql = sql.replace('{whitelist_frag}', _frag)
        if _params is None:
            _r = db.read_data(_sql)
        else:
            _r = db.read_data(_sql, _params)
        if _r:
            df_parts.append(pd.DataFrame(_r))
    df_sub = pd.concat(df_parts, ignore_index=True) if df_parts else pd.DataFrame()
    if logger:
        logger.info(f'  存续子产品（未去重）：{len(df_sub)} 个')

    # v2.1.9 升级：去重开关
    #   enable_dedupe=True（默认）：按 (product_code, sale_code) 去重（规范 13）
    #   enable_dedupe=False："申赎信息"场景，每个 sub_id 都是独立事件，不能去重
    if enable_dedupe:
        # 两层业务唯一键（2026-09-24 用户澄清；权威释义见《基础常识定期更新文档》§9.1.1）：
        #   母产品维度：唯一键 = 登记编码（product_code），按 product_code 去重（每母产品取一条）；
        #   份额维度：唯一键 = 登记编码 + 发行机构销售代码（product_code + sale_code），按二者去重。
        #   两者均按 main_flag DESC, is_initial DESC, sub_id ASC 取首条（规范 2 / 47）。
        #   ⚠️ 同一 (product_code, sale_code) 在库中并不唯一（可含多条 sub_id，如按销售对象
        #   拆分的个人/机构子份额），故份额维度须去重取代表记录，不得直接全量输出。
        # v2.1.10 修复：母产品维度按 product_code 去重（每母产品取一条）
        if product_dimension == 'product':
            effective_dedupe_keys = ['product_code']
            if logger:
                logger.info(f'  母产品维度：按 product_code 去重（每母产品取一条）')
        else:
            effective_dedupe_keys = list(dedupe_key_cols)
        df_sub = dedupe_by_key(
            df_sub, key_cols=effective_dedupe_keys,
            sort_cols=[('main_flag', False), ('is_initial', False), ('sub_id', True)]
        )
        if logger:
            logger.info(f'  去重后：{len(df_sub)} 个')
    else:
        if logger:
            logger.info(f'  enable_dedupe=False，跳过去重（"申赎信息"场景）：{len(df_sub)} 个')

    # v2.1.9 升级：可同时返回 4 ID 集合（便于下游使用）
    id_sets = None
    if return_id_sets and not df_sub.empty:
        id_sets = {
            'sub_ids': df_sub['sub_id'].dropna().unique().tolist(),
            'product_ids': df_sub['product_id'].dropna().unique().tolist(),
            'product_codes': df_sub['product_code'].dropna().unique().tolist(),
            'sale_codes': df_sub['sale_code'].dropna().unique().tolist(),
        }
        if logger:
            logger.info(f'  4 ID 集合：sub_id={len(id_sets["sub_ids"])} '
                       f'product_id={len(id_sets["product_ids"])} '
                       f'product_code={len(id_sets["product_codes"])} '
                       f'sale_code={len(id_sets["sale_codes"])}')

    df_sub = apply_yes_no_columns(df_sub, ['is_initial', 'main_flag'])
    df_sub = apply_dict_labels_batch(df_sub, db, [
        ('internal_rating', 'internal_rating'),
        ('actual_raising_statement', 'actual_raising_statement'),
    ], use_log=logger)

    if df_sub.empty:
        if logger:
            logger.info('  查询结果为空，返回空 DataFrame')
        if return_id_sets:
            return pd.DataFrame(), {'sub_ids': [], 'product_ids': [], 'product_codes': [], 'sale_codes': []}
        return pd.DataFrame()

    product_ids = df_sub['product_id'].unique().tolist()

    # 母产品（含 raising_type / open_type / raising_currency / is_multi_share - 这 4 个字段在子产品表上没有）
    # 注：raising_type/open_type/raising_currency 实际在母产品表 lh_dc_wealth_product 上，
    #     规范 12 描述为子产品表可能有误，此处按实际表结构从母产品表获取。
    _prod_extra = ('product_id, product_code, product_name, raising_type, open_type, '
                   'raising_currency, is_multi_share, actual_raising_statement, actual_start_date')
    if include_prod_end_date:
        # 2026-09-17：可选派生列「母产品实际结束日期」仅在调用方显式要求时取数（逐日序列展示主题）
        _prod_extra += ', actual_end_date'
    df_prod = query_by_ids(
        db, 'lh_dc_wealth_product', product_ids, 'product_id', 500,
        extra_cols=_prod_extra,
        where='valid = 1', use_log=logger
    )

    # 机构
    sql_org = f"SELECT id AS org_id, org_name, org_abbreviation, bank_classification FROM lh_dc_wealth_org WHERE id IN ({org_ids_str}) AND valid = 1"
    r = db.read_data(sql_org)
    df_org = pd.DataFrame(r)
    # 字典翻译：机构的 bank_classification（发行机构类型）
    if df_org is not None and not df_org.empty:
        df_org = apply_dict_labels_batch(df_org, db, [
            ('bank_classification', 'bank_classification'),
        ], use_log=logger)

    # 分类
    # v1.0 新增（2026-08-24）：extra_cols 增加 lh_secondary_classification2（投资性质三级），
    #   支撑「固收非标口径确认」情况一（债+非标）的 DataFrame 层后过滤；
    #   该列最终不在 21 默认字段内，字段裁剪阶段会被移除，不改变既有导出列
    df_cls = query_by_ids(
        db, 'lh_cal_wealth_classification', product_ids, 'product_id', 500,
        extra_cols='product_id, investment_type, lh_secondary_classification1, lh_secondary_classification2',
        where='valid = 1', use_log=logger
    )

    # 字典翻译：母产品的 raising_type / open_type / raising_currency
    if df_prod is not None and not df_prod.empty:
        # 母产品的 actual_raising_statement 重命名以避免与子产品合并时冲突
        if 'actual_raising_statement' in df_prod.columns:
            df_prod = df_prod.rename(columns={'actual_raising_statement': 'actual_raising_statement_prod'})
        # 2026-09-14 新增：母产品实际成立日期（用于派生「是否为新增份额」）
        #   改名以区别于子产品表的 actual_start_date，避免合并时列名冲突（_x/_y）
        if 'actual_start_date' in df_prod.columns:
            df_prod = df_prod.rename(columns={'actual_start_date': 'prod_actual_start_date'})
        # 2026-09-17 新增：母产品实际结束日期（可选派生列；改名以避免与子产品表 actual_end_date 合并冲突）
        if include_prod_end_date and 'actual_end_date' in df_prod.columns:
            df_prod = df_prod.rename(columns={'actual_end_date': 'prod_actual_end_date'})
        df_prod = apply_dict_labels_batch(df_prod, db, [
            ('raising_type', 'raising_type'),
            ('open_type', 'open_type'),
            ('raising_currency', 'currency'),  # 注意：货币用 'currency' 字典
            ('actual_raising_statement_prod', 'actual_raising_statement'),
        ], use_log=logger)

    # 字典翻译：分类表的 investment_type
    if df_cls is not None and not df_cls.empty:
        df_cls = apply_dict_labels_batch(df_cls, db, [('investment_type', 'investment_type')], use_log=logger)

    # 合并
    df_merged = df_sub.copy()
    if df_prod is not None and not df_prod.empty:
        dup_cols = [c for c in ['product_code', 'product_name'] if c in df_prod.columns and c in df_sub.columns]
        df_prod_clean = df_prod.drop(columns=dup_cols, errors='ignore')
        df_merged = df_merged.merge(df_prod_clean, on='product_id', how='left')

    df_merged = df_merged.merge(df_org, on='org_id', how='left')

    if df_cls is not None and not df_cls.empty:
        df_merged = df_merged.merge(df_cls, on='product_id', how='left')

    # 重命名
    rename_map = {
        'sub_id': '子产品ID', 'sub_product_name': '子产品名称',
        'product_id': '产品ID', 'product_code': '登记编码',
        'sale_code': '发行机构销售代码', 'product_name': '母产品名称',
        'org_abbreviation': '发行机构', 'bank_classification_label': '发行机构类型',
        'raising_type_label': '募集方式', 'raising_currency_label': '募集币种',
        'open_type_label': '开放类型', 'internal_rating_label': '风险等级',
        'investment_type_label': '投资性质',
        'lh_secondary_classification1': '投资性质二级',
        # v1.0 新增（2026-08-24）：投资性质三级（固收非标口径确认-情况一筛选列；
        #   仅用于 DataFrame 后过滤，字段裁剪阶段因不在 21 默认字段内会被移除）
        'lh_secondary_classification2': '投资性质三级',
        'min_holding_period': '最短持有期限（天）', 'is_initial_label': '是否初始份额',
        'is_multi_share_label': '是否多份额',
        'main_flag_label': '子产品主标识',
        'actual_start_date': '产品实际成立日期',
        'actual_end_date': '产品实际结束日期',
        # 2026-09-14 新增：母产品实际成立日期（子产品维度附加派生字段的基准列）
        'prod_actual_start_date': '母产品实际成立日期',
        # 2026-09-17 新增：母产品实际结束日期（可选派生列，仅逐日序列展示主题输出）
        'prod_actual_end_date': '母产品实际结束日期',
        'actual_raising_statement_label': '实际募集情况说明',
        'actual_raising_statement_prod_label': '实际募集情况说明_母产品',
        # v2.1.13 升级：发行信息主题字段映射（与发行信息导出底层逻辑.md §3.1 对齐）
        'first_raising_start_date': '募集开始日期',
        'first_raising_end_date': '募集结束日期',
    }
    df_merged = df_merged.rename(columns=rename_map)

    # 规范 7：布尔值转 是/否 - is_multi_share 字段
    # 注：apply_yes_no_columns 已处理 is_initial / main_flag，此处补充 is_multi_share
    if 'is_multi_share' in df_merged.columns:
        df_merged = apply_yes_no_columns(df_merged, ['is_multi_share'])
        # apply_yes_no_columns 会生成 is_multi_share_label，重命名为中文
        if 'is_multi_share_label' in df_merged.columns:
            df_merged = df_merged.rename(columns={'is_multi_share_label': '是否多份额'})
            df_merged = df_merged.drop(columns=['is_multi_share'], errors='ignore')

    # 规范 v3.1 任务 2.4 /《导出空值填充规则规范》§3.3 B 类：
    #   非多份额产品的子产品名称空值回填（回填值 = 当前行母产品名称）
    # 【2026-09-16 修复】统一走 basic_info_fields.fill_sub_product_name（唯一实现）：
    #   必须**同时满足**① 是否多份额=否 ② 子产品名称为空 ③ 母产品名称有值，
    #   已有非空子产品名称必须保留原值。原实现仅判断"是否多份额=否"即整列覆盖，
    #   导致非多份额产品的非空子产品名称被母产品名称无条件覆盖，
    #   与「规模数据」主题同名列（取子产品表 sub_product_name）取值不一致。
    try:
        from basic_info_fields import fill_sub_product_name
        _filled_count = fill_sub_product_name(df_merged)
        if logger:
            logger.info(
                f'  子产品名称回填（非多份额 且 子产品名称为空 且 母产品名称有值）：'
                f'{_filled_count} 条')
    except Exception as _e:  # 回填失败不阻断主流程
        if logger:
            logger.warn(f'  子产品名称回填跳过: {_e}')

    # v2.1.11：业务字段值筛选 - 跨表字段（母产品表/分类表）在 DataFrame 层后过滤
    if field_filters:
        df_merged = apply_field_filters_dataframe(df_merged, field_filters)
        if logger:
            logger.info(f'  [field_filters] 跨表字段后过滤后: {len(df_merged)} 条')

    # 2026-09-14 新增：子产品维度附加派生字段「母产品实际成立日期」+「是否为新增份额」
    #   口径（用户确认）：份额（发行机构销售代码）的实际成立日期与母产品实际成立日期
    #     不一致 → 「是」（新增份额）；一致 → 「否」；任一日期缺失 → 留空（底层数据问题，R092 记录）
    #   仅子产品维度生效（母产品维度无"份额"概念），列序前移至「是否初始份额」之前
    #   （用户确认 2026-09-14，详见下方字段排序列序处理）。
    from basic_info_fields import (
        PROD_ACTUAL_START_DATE_FIELD,
        NEW_SHARE_FLAG_FIELD,
        SUB_DIMENSION_EXTRA_FIELDS,
        arrange_basic_info_columns,
        derive_new_share_flag,
        resolve_extra_fields,
    )
    # 附加派生字段清单（**输出开关的唯一入口**）：
    #   默认 = 母产品实际成立日期 + 是否为新增份额；
    #   include_prod_end_date=True 时追加「母产品实际结束日期」（仅逐日序列展示主题）。
    _extra_fields = resolve_extra_fields(include_prod_end_date)
    if include_new_share_flag and product_dimension != 'product':
        if '产品实际成立日期' in df_merged.columns and PROD_ACTUAL_START_DATE_FIELD in df_merged.columns:
            # 2026-09-15 修复（派生列索引对齐缺陷）：
            #   derive_new_share_flag() 内部 reset_index(drop=True)，返回 0..n-1 稠密索引；
            #   而 df_merged 经去重 / field_filters 跨表过滤后索引为**稀疏索引**。
            #   若直接按标签赋值，pandas 会以标签对齐：标签越界的行取不到值（NaN → 导出为空）、
            #   标签命中但错位的行会取到**其他行**的取值（口径错误）。
            #   故必须按**位置**赋值（.to_numpy()）。
            df_merged[NEW_SHARE_FLAG_FIELD] = derive_new_share_flag(
                df_merged['产品实际成立日期'],
                df_merged[PROD_ACTUAL_START_DATE_FIELD],
            ).to_numpy()
            if logger:
                _ns_flag = df_merged[NEW_SHARE_FLAG_FIELD].astype(object)
                # 空值 = 缺失值(NaN/None) 或 空字符串；此前只统计 '' 会漏掉 NaN，掩盖缺陷
                _ns_blank = int(
                    _ns_flag.isna().sum()
                    + (pd.Series(_ns_flag).map(
                        lambda v: isinstance(v, str) and v.strip() == '').sum())
                )
                _ns_yes = int((_ns_flag == '是').sum())
                logger.info(
                    f'  [新增份额] 派生「{NEW_SHARE_FLAG_FIELD}」：是 {_ns_yes} 条 / '
                    f'空（成立日期缺失，底层数据问题） {_ns_blank} 条'
                )
        elif logger:
            logger.warn(f'  [新增份额] 缺「产品实际成立日期」或「{PROD_ACTUAL_START_DATE_FIELD}」列，跳过派生')

    # 字段过滤
    all_avail = [c for c in df_merged.columns if c in rename_map.values() or c in DEFAULT_BASIC_FIELDS_CN]
    base_keep = list(DEFAULT_BASIC_FIELDS_CN & set(all_avail))
    user_fields = filter_allowed_fields(fields_cn, user_requested_fee=include_fee)

    keep = list(dict.fromkeys(base_keep + user_fields))
    # 2026-08-24：保留被 field_filters 选中用于筛选的字段列（支撑债+非标场景的"投资性质三级"
    #   lh_secondary_classification2）。该列不在 21 默认字段内，仅在作为筛选条件输出时保留为导出列。
    if field_filters:
        for cn in field_filters:
            if cn in df_merged.columns and cn not in keep:
                keep.append(cn)
    # 2026-09-14：子产品维度附加派生字段随基础信息一并输出（母产品实际成立日期、是否为新增份额）
    # 2026-09-17：逐日序列展示主题经 resolve_extra_fields(True) 追加「母产品实际结束日期」
    for cn in _extra_fields:
        if cn in df_merged.columns and cn not in keep:
            keep.append(cn)
    keep = [c for c in keep if c in df_merged.columns]
    df_merged = df_merged[keep].copy()

    # 规范 12 v3.1 任务 2.1：按 DEFAULT_BASIC_FIELDS_ORDER 排序默认字段
    # 用户额外字段（不在默认清单中的）按原顺序追加在默认字段之后
    ordered_cols = [c for c in DEFAULT_BASIC_FIELDS_ORDER if c in df_merged.columns]
    # 2026-09-14（用户确认）：子产品维度附加派生字段「母产品实际成立日期」「是否为新增份额」
    #   列序前移至「是否初始份额」**之前**（原置于全部默认字段之后）；
    #   21 个默认字段的既有顺序与口径不变；其他用户额外字段仍追加在默认字段之后。
    _extra_present = [c for c in _extra_fields if c in df_merged.columns]
    ordered_cols = arrange_basic_info_columns(ordered_cols, _extra_present)
    extra_cols = [c for c in df_merged.columns if c not in ordered_cols]
    df_merged = df_merged[ordered_cols + extra_cols]

    # v2.1.9 升级：return_id_sets=True 时返回 (df, id_sets) 元组
    #   - id_sets 包含 4 ID 集合：sub_ids, product_ids, product_codes, sale_codes
    if return_id_sets:
        return df_merged, id_sets
    return df_merged


# ============================================================
# ES 工具函数（从 priority_query.py 合并）
# ============================================================

def _query_es_field(es_client, key_type, key_value, field_en, default_category='main'):
    """在 ES 中查指定英文字段值。"""
    if es_client is None or not field_en or not key_value:
        return None

    try:
        if key_type == 'product_id':
            result = es_query_by_product_id(
                key_value, fields_en=[field_en], category=default_category, client=es_client
            )
        elif key_type == 'sub_id':
            result = es_query_by_sub_id(
                key_value, fields_en=[field_en], category=default_category, client=es_client
            )
        elif key_type == 'product_code':
            result = es_query_by_product_code(
                key_value, fields_en=[field_en], category=default_category, client=es_client
            )
        else:
            return None
        if not result:
            return None
        return result.get(field_en)
    except (ConnectionError, TimeoutError, KeyError, ValueError, TypeError) as e:
        print(f'_query_es_field 查询失败: {e}')
        return None


def _query_es_full_record(es_client, key_type, key_value, default_category='main'):
    """从 ES 一次取整条记录（用于批量）"""
    if es_client is None or not key_value:
        return {}

    try:
        if key_type == 'product_id':
            result = es_query_by_product_id(key_value, category=default_category, client=es_client)
        elif key_type == 'sub_id':
            result = es_query_by_sub_id(key_value, category=default_category, client=es_client)
        elif key_type == 'product_code':
            result = es_query_by_product_code(key_value, category=default_category, client=es_client)
        else:
            return {}
        return result or {}
    except Exception:
        return {}


def _query_mysql_field(db, table, pk_col, pk_value, field_en):
    """在基础数据库的某张表中查指定字段值。"""
    if not table or not pk_col or pk_value is None or not field_en:
        return None
    db.connect_db()
    pk_value_escaped = str(pk_value).replace("'", "\\'")
    sql = (
        f'SELECT `{field_en}` AS v FROM `{table}` '
        f'WHERE `{pk_col}` = \'{pk_value_escaped}\' AND valid = 1 LIMIT 1'
    )
    try:
        result = db.read_one(sql)
        if result is None:
            return None
        return result.get('v')
    except (ConnectionError, TimeoutError, KeyError, ValueError, TypeError) as e:
        print(f'_query_mysql_field 查询失败: {e}')
        return None


def _select_table_for_field(field_cn, key_type):
    """根据字段名和主键类型，选出最合适的基础数据库表。"""
    locs = get_field_table(field_cn)
    if not locs:
        return None, None, None
    candidate_tables = get_tables_for_key_type(key_type)
    candidate_table_set = {t for t, _ in candidate_tables}
    matched = [(t, e, c) for t, e, c in locs if t in candidate_table_set]
    if matched:
        matched_sorted = sorted(
            matched,
            key=lambda x: (
                0 if 'wide_table' in x[0] else 1,
                0 if 'sub_product' in x[0] and 'wide' not in x[0] else 1,
                0 if 'product' in x[0] and 'sub' not in x[0] and 'wide' not in x[0] else 1,
                x[0],
            ),
        )
        return matched_sorted[0]
    table, en, cn = locs[0]
    return table, en, cn


def _resolve_pk_value(db, table, key_type, key_value, use_log=None):
    """解析主键值（key_type=product_code 时需要先查 product_id）"""
    if key_type in ('product_id', 'sub_id', 'org_id'):
        return key_value
    if key_type == 'product_code':
        if db is None:
            return key_value
        db.connect_db()
        key_value_escaped = str(key_value).replace("'", "\\'")
        for try_table, pk_col in [
            ('lh_dc_wealth_sub_product', 'product_id'),
            ('lh_dc_wealth_product', 'product_id'),
        ]:
            sql = (
                f'SELECT `{pk_col}` AS v FROM `{try_table}` '
                f'WHERE product_code = \'{key_value_escaped}\' AND valid = 1 LIMIT 1'
            )
            try:
                result = db.read_one(sql)
                if result and result.get('v'):
                    return result['v']
            except Exception:
                continue
        return None
    return key_value


def en_to_cn_back(cn_name):
    """向后兼容：原 en_to_cn_back 名称，现已用 es_client.cn_to_en 替代。"""
    return cn_to_en(cn_name)


def warm_up_field_mapping(force_reload: bool = False):
    """预热字段映射缓存（程序启动时调用，避免首次查询时延）

    调用 es_client.load_field_mapping_from_index() 触发动态加载入口初始化，
    使后续 en_to_cn / cn_to_en 调用直接命中缓存，避免每次都访问 ES。

    使用场景：
      - 程序启动时调用一次（warm-up）
      - 长时间运行的服务，需要刷新缓存时（force_reload=True）

    Args:
        force_reload: 是否强制重新加载（默认 False，复用缓存）

    Returns:
        dict: {'status': 'success'/'failed', 'dynamic_loaded': N, ...}
    """
    try:
        mapping = load_field_mapping_from_index(force_reload=force_reload)
        hardcoded_total = 0
        try:
            import field_maps
            for attr in ALL_FIELD_MAPS:
                hardcoded_total += len(getattr(field_maps, attr, {}))
        except Exception:
            pass
        return {
            'status': 'success',
            'dynamic_loaded': len(mapping) if mapping else 0,
            'hardcoded_total': hardcoded_total,
        }
    except Exception as e:
        return {
            'status': 'failed',
            'error': str(e),
        }


# ============================================================
# 单字段优先级查询
# ============================================================

def get_field_priority(
    field_cn_name: str,
    key_type: str,
    key_value: str,
    db: Optional[Any] = None,
    es_client: Optional[Any] = None,
    default_es_category: str = 'main',
    use_log: Optional[Any] = None,
) -> Tuple[Any, str, Optional[str]]:
    """
    字段优先级查询：先 MySQL 后 ES。

    Args:
        field_cn_name: 中文字段名
        key_type: 主键类型（sub_id / product_id / product_code / org_id）
        key_value: 主键值
        db: MySQL 连接（None 时跳过 MySQL 查询）
        es_client: ES 客户端（None 时跳过 ES 查询）
        default_es_category: ES 索引类别默认值
        use_log: 日志对象（None 时不记录）

    Returns:
        (value, source, en_name) 元组：
          - value: 字段值（MySQL 优先，回退到 ES）
          - source: 数据源标识（'mysql' / 'es' / 'none'）
          - en_name: 英文字段名（camelCase，可能为 None）
    """
    if use_log:
        use_log.info(f'查询字段 "{field_cn_name}" (key_type={key_type}, value={key_value})')

    # Step 0（MySQL 优先规范）：若传入字段为某 ES 同义字段的中文名（如 投资周期（天）），
    #   先映射到其 MySQL 权威字段名（如 最短持有期限（天）），确保 MySQL 优先。
    from db_field_priority_registry import get_mysql_cn_column_for_es
    _es_en_candidate = cn_to_en(field_cn_name)
    if _es_en_candidate:
        _mysql_cn_authority = get_mysql_cn_column_for_es(_es_en_candidate)
        if _mysql_cn_authority:
            field_cn_name = _mysql_cn_authority
            if use_log:
                use_log.info(f'  同义字段映射为 MySQL 权威字段名: {_mysql_cn_authority}')

    if not field_cn_name or not key_type or not key_value:
        return None, SRC_NONE, None

    # Step 1: 判断字段是否在基础数据库
    if is_field_in_base_db(field_cn_name):
        table, en, cn = _select_table_for_field(field_cn_name, key_type)
        if table and en and key_value:
            pk_value = _resolve_pk_value(db, table, key_type, key_value, use_log)
            if pk_value is None:
                if use_log:
                    use_log.info(f'  主键解析失败（需先用辅助键查真实主键）')
            else:
                value = _query_mysql_field(db, table, key_type, pk_value, en)
                if value is not None:
                    # MySQL 值无需 ES 单位归一化（字段名不匹配 ES_PERCENT_FIELDS，调用为 no-op）
                    if use_log:
                        use_log.info(f'  ✓ MySQL 命中: {table}.{en} = {value}')
                    return value, SRC_MYSQL, en
                else:
                    if use_log:
                        use_log.info(f'  ✗ MySQL 无数据，尝试 ES')
    else:
        if use_log:
            use_log.info(f'  字段不在基础数据库，直接走 ES')
        en = en_to_cn_back(field_cn_name)

    # Step 4: ES 查询
    if es_client is None:
        try:
            es_client = get_es_client()
        except Exception as e:
            if use_log:
                use_log.warn(f'  ES 不可达: {e}')
            return None, SRC_NONE, en

    en_field = en or en_to_cn_back(field_cn_name)
    if not en_field:
        return None, SRC_NONE, None

    es_value = _query_es_field(
        es_client, key_type, key_value, en_field, default_es_category
    )
    if es_value is not None:
        # 单位归一化
        es_value = normalize_es_to_mysql_unit(es_value, en_field)
        if use_log:
            use_log.info(f'  ✓ ES 命中: {en_field} = {es_value}')
        return es_value, SRC_ES, en_field

    return None, SRC_NONE, en_field


# ============================================================
# 批量查询
# ============================================================

def batch_query_single_key(
    field_cn_names: List[str],
    key_type: str,
    key_value: str,
    db: Optional[Any] = None,
    es_client: Optional[Any] = None,
    default_es_category: str = 'main',
    use_log: Optional[Any] = None,
) -> 'pd.DataFrame':
    """
    单主键 × 多字段批量查询。

    Args:
        field_cn_names: 中文字段名列表
        key_type: 主键类型（sub_id / product_id / product_code / org_id）
        key_value: 主键值
        db: MySQL 连接（None 时跳过 MySQL 查询）
        es_client: ES 客户端（None 时跳过 ES 查询）
        default_es_category: ES 索引类别默认值
        use_log: 日志对象（None 时不记录）

    Returns:
        pandas.DataFrame，包含以下列：
          - 字段中文名：原始中文字段名
          - 字段英文名：camelCase 英文名（可能为空字符串）
          - 值：字段值
          - 数据源：'mysql' / 'es' / 'none'
          - 状态：'命中' / '未命中'
    """
    rows = []
    for field_cn in field_cn_names:
        value, source, en_name = get_field_priority(
            field_cn, key_type, key_value, db, es_client, default_es_category, use_log
        )
        status = '命中' if value is not None else '未命中'
        rows.append({
            '字段中文名': field_cn,
            '字段英文名': en_name or '',
            '值': value,
            '数据源': source,
            '状态': status,
        })
    return pd.DataFrame(rows)


def batch_query_multi_keys(
    field_cn_names,
    key_type,
    key_values,
    db=None,
    es_client=None,
    default_es_category='main',
    use_log=None,
):
    """
    多主键 × 多字段批量查询。
    """
    if not field_cn_names or not key_values:
        return pd.DataFrame(), pd.DataFrame()

    if use_log:
        use_log.info(f'批量查询：{len(key_values)} 个主键 × {len(field_cn_names)} 个字段')

    field_routes = []
    for f in field_cn_names:
        if is_field_in_base_db(f):
            table, en, cn = _select_table_for_field(f, key_type)
            field_routes.append({
                'cn': f, 'en': en, 'table': table, 'source': SRC_MYSQL,
            })
        else:
            en = en_to_cn_back(f)
            field_routes.append({
                'cn': f, 'en': en, 'table': None, 'source': SRC_ES,
            })

    es_records = {}
    if es_client is None:
        try:
            es_client = get_es_client()
        except Exception as e:
            if use_log:
                use_log.warn(f'ES 不可达，仅查询 MySQL: {e}')

    if es_client is not None:
        for kv in key_values:
            rec = _query_es_full_record(es_client, key_type, kv, default_es_category)
            if rec:
                es_records[kv] = rec

    result_rows = []
    source_rows = []

    for kv in key_values:
        row = {key_type: kv}
        for route in field_routes:
            f_cn = route['cn']
            f_en = route['en']
            value = None
            source = SRC_NONE

            if route['source'] == SRC_MYSQL and db is not None and route['table']:
                pk_value = _resolve_pk_value(db, route['table'], key_type, kv, use_log)
                if pk_value is not None:
                    value = _query_mysql_field(db, route['table'], key_type, pk_value, f_en)
                    if value is not None:
                        # MySQL 值无需 ES 单位归一化（字段名不匹配 ES_PERCENT_FIELDS，调用为 no-op）
                        source = SRC_MYSQL
            elif route['source'] == SRC_ES and kv in es_records:
                value = es_records[kv].get(f_en)
                if value is not None:
                    # 仅对 ES 数据源调用单位归一化
                    value = normalize_es_to_mysql_unit(value, f_en)
                    source = SRC_ES

            row[f_cn] = value
            source_rows.append({
                key_type: kv,
                '字段': f_cn,
                '值': value,
                '数据源': source,
            })

        result_rows.append(row)

    df_result = pd.DataFrame(result_rows)
    df_source = pd.DataFrame(source_rows)

    if use_log:
        use_log.info(f'查询完成：结果表 {df_result.shape}，数据源表 {df_source.shape}')

    return df_result, df_source


# ============================================================
# ES 分级查询（规范 17）
# ============================================================

def es_query_with_id_fallback(
    es_client,
    index_name,
    sub_ids: List[str],
    product_ids: Optional[List[str]] = None,
    fields_en: Optional[List[str]] = None,
    sub_id_to_product_id: Optional[Dict[str, str]] = None,
):
    """
    ES 分级 ID 查询（v3.0 优化版）：
      1. 先用 subIds 批量查
      2. 查不到的 subId，根据 sub_id_to_product_id 映射回退到 productId 查询
         （只查未命中的 subId 对应的 productId，避免重复查询）

    Args:
        sub_id_to_product_id: 子产品ID → 母产品ID 的映射。如果提供，只用 missed
                              subIds 对应的 productIds 回退（精确回退）。
                              如果不提供，回退到所有 product_ids（旧行为）。
    """
    hits_by_subid = []
    hits_by_productid = []

    if sub_ids:
        hits_by_subid = es_query_by_sub_ids_batch(
            sub_ids, fields_en=fields_en,
            category=index_name, batch_size=200, client=es_client
        )

    # 计算未命中的 subIds
    found_sub_ids = {h['_source'].get('subId') for h in hits_by_subid if h.get('_source')}
    missed_sub_ids = [sid for sid in sub_ids if sid not in found_sub_ids]

    if not missed_sub_ids:
        return hits_by_subid, []

    # 决定回退时用哪些 productIds
    if sub_id_to_product_id:
        # 精确回退：只查 missed subIds 对应的 productIds（去重）
        fallback_product_ids = list({
            sub_id_to_product_id[sid]
            for sid in missed_sub_ids
            if sid in sub_id_to_product_id
        })
    else:
        # 兼容旧行为：用所有 product_ids
        fallback_product_ids = product_ids or []

    if fallback_product_ids:
        hits_by_productid = es_query_by_product_ids_batch(
            fallback_product_ids, fields_en=fields_en,
            category=index_name, batch_size=200, client=es_client
        )

    return hits_by_subid, hits_by_productid


def es_query_all_categories(
    es_client,
    df_basic: pd.DataFrame,
    es_fields_by_category: Dict[str, List[str]],
    logger=None,
    enable_productid_fallback: bool = True,
):
    """
    全量查询所有 ES 索引，按分级机制（subId → productId 回退）。
    """
    all_sub_ids = df_basic['子产品ID'].dropna().astype(str).unique().tolist()
    all_product_ids = df_basic['产品ID'].dropna().astype(str).unique().tolist()

    # 构建 sub_id → product_id 映射（用于精确回退）
    sub_id_to_product_id = dict(zip(
        df_basic['子产品ID'].dropna().astype(str),
        df_basic['产品ID'].dropna().astype(str),
    ))

    if logger:
        logger.info(f'ES 全量查询：{len(all_sub_ids)} 个 subId + {len(all_product_ids)} 个 productId')

    results = {}

    for category, field_cn_list in es_fields_by_category.items():
        if category not in CATEGORY_INDEX_MAP:
            continue
        index_name = CATEGORY_INDEX_MAP[category]

        en_fields = [cn_to_en(f) for f in field_cn_list]
        # 必须把 subId / productId 加到 fields_en 中，否则 ES 返回的 _source 不会包含这些字段
        fields_with_ids = list(set(en_fields + ['subId', 'productId']))

        try:
            if enable_productid_fallback:
                hits_sub, hits_prod = es_query_with_id_fallback(
                    es_client, index_name, all_sub_ids, all_product_ids,
                    fields_en=fields_with_ids,
                    sub_id_to_product_id=sub_id_to_product_id,  # ← v3.0 优化：精确回退
                )
            else:
                hits_sub = es_query_by_sub_ids_batch(
                    all_sub_ids, fields_en=fields_with_ids,
                    category=index_name, batch_size=1000, client=es_client
                )
                hits_prod = []

            rows_sub = []
            for hit in hits_sub:
                src = hit.get('_source', {})
                row = {'子产品ID': src.get('subId', '')}
                for cn in field_cn_list:
                    en = cn_to_en(cn)
                    value = src.get(en)
                    # 单位归一化
                    value = normalize_es_to_mysql_unit(value, en)
                    row[cn] = value
                rows_sub.append(row)

            rows_prod = []
            for hit in hits_prod:
                src = hit.get('_source', {})
                row = {'产品ID': src.get('productId', '')}
                for cn in field_cn_list:
                    en = cn_to_en(cn)
                    value = src.get(en)
                    # 单位归一化
                    value = normalize_es_to_mysql_unit(value, en)
                    row[cn] = value
                rows_prod.append(row)

            results[category] = {
                'subId_命中': pd.DataFrame(rows_sub),
                'productId_回退': pd.DataFrame(rows_prod),
            }
            if logger:
                logger.info(f'  {category}: subId命中 {len(rows_sub)}, productId回退 {len(rows_prod)}')
        except Exception as e:
            if logger:
                logger.warn(f'  {category}: 查询失败 - {e}')

    return results


# ============================================================
# 整合输出（规范 18）
# ============================================================

def prompt_metric_date_method(target_date, metric_fields, logger=None, default_method='latest_before'):
    """
    规范 25（v3.2）：统计日期相关指标的用户交互处理

    当业务需求涉及需要统计返回统计日期的指标计算字段时，提示用户选择数据获取方式：
      [1] latest_before：读取统计日期之前的最新一条数据（默认）
      [2] exact_date：仅统计统计日期当天的数据

    Args:
        target_date: 统计日期（如 '2026-06-30'）
        metric_fields: 涉及的指标字段列表
        logger: 日志记录器
        default_method: 默认方法（'latest_before' 或 'exact_date'）

    Returns:
        str: 用户选择的方法（'latest_before' 或 'exact_date'）
    """
    print()
    print('=' * 60)
    print('指标数据获取方式选择（规范 25）')
    print('=' * 60)
    print(f'统计日期: {target_date}')
    print(f'涉及指标: {metric_fields[:5]}{"..." if len(metric_fields) > 5 else ""}')
    print()
    print('请选择指标数据获取方式：')
    print('  [1] 读取统计日期之前的最新一条数据（latest_before）')
    print('      - 含义：取统计日期当天或之前最近一次更新的数据')
    print('      - 适用：需要"截至某日"的指标值')
    print('  [2] 仅统计统计日期当天的数据（exact_date）')
    print('      - 含义：仅取统计日期当天计算出的数据')
    print('      - 适用：需要"某日精确"的指标值')

    method_map = {'1': 'latest_before', '2': 'exact_date'}
    default_choice = '1' if default_method == 'latest_before' else '2'

    try:
        choice = input(f'请输入选择（1/2，默认 {default_choice}）：').strip() or default_choice
        method = method_map.get(choice, default_method)
    except (EOFError, KeyboardInterrupt):
        # 非交互环境（如自动化运行）使用默认值
        method = default_method
        print(f'（非交互环境，使用默认: {method}）')

    # 规范 25：日志记录用户选择
    if logger:
        logger.info(f'指标数据获取方式: {method} (用户选择: {choice})')
        logger.info(f'  统计日期: {target_date}')
        logger.info(f'  涉及指标: {metric_fields}')

    print(f'已选择: {method}')
    return method


def prompt_metric_date_method_unified(survival_type, target_date, date_range=None,
                                      metric_fields=None, logger=None,
                                      default_method='latest_before',
                                      default_range_choice='a'):
    """统一的日期统计方式确认入口（规范 25 扩展）

    根据 survival_type 分流到不同的确认流程：
      - survival_type='point'：调用 prompt_metric_date_method（2 选项：latest_before/exact_date）
      - survival_type='range'：调用 confirm_date_method_for_range（4 选项：a/b/c/d）

    适用于费率、收益率、业绩比较基准、底层资产等所有含独立日期字段的导出场景。

    Args:
        survival_type: 存续类型（'point' 或 'range'）
        target_date: 统计日期（point 模式使用）
        date_range: (date_a, date_b) 元组（range 模式使用）
        metric_fields: 涉及的指标字段列表
        logger: 日志记录器
        default_method: point 模式默认方法（'latest_before' 或 'exact_date'）
        default_range_choice: range 模式默认选项（'a'/'b'/'c'/'d'）

    Returns:
        dict: {
            'survival_type': 'point' 或 'range',
            'method': 方法标识,
            'description': 方法描述,
            'target_date': target_date（point 模式）,
            'date_range': (date_a, date_b)（range 模式）,
            'custom_text': 自定义描述（custom 模式）,
        }
    """
    metric_fields = metric_fields or []

    if survival_type == 'range' and date_range:
        # 时间段存续模式：调用 4 选项确认
        from export_confirmation import confirm_date_method_for_range
        result = confirm_date_method_for_range(
            date_range=date_range,
            metric_fields=metric_fields,
            logger=logger,
            default_choice=default_range_choice,
        )
        return {
            'survival_type': 'range',
            'method': result['method'],
            'description': result['description'],
            'target_date': None,
            'date_range': date_range,
            'custom_text': result.get('custom_text'),
            'date_a': result['date_a'],
            'date_b': result['date_b'],
        }
    else:
        # 时间点存续模式：调用原有 2 选项确认
        method = prompt_metric_date_method(
            target_date=target_date,
            metric_fields=metric_fields,
            logger=logger,
            default_method=default_method,
        )
        method_desc = {
            'latest_before': f'时间点({target_date})之前的最新一条记录',
            'exact_date': f'时间点({target_date})当天的记录',
        }
        return {
            'survival_type': 'point',
            'method': method,
            'description': method_desc.get(method, method),
            'target_date': target_date,
            'date_range': None,
            'custom_text': None,
        }


def build_summary_table(
    df_basic: pd.DataFrame,
    es_results: Dict[str, Dict[str, pd.DataFrame]],
    logger=None,
    include_productid_fallback: bool = True,
):
    """
    构建整合主汇总表（行=子产品，列=MySQL+ES 全字段拼接）。

    合并策略（v3.1 升级版）：
      1. 优先用 subId 命中数据合并到主表的 子产品ID 列
      2. 合并后，主表中 subId 字段为空的子产品，尝试用 productId 回退数据回填
      3. 都没有的子产品，保留空值

    v3.1 新增（规范 21）：
      - ES 字段列名清洗：移除 [category]_ 前缀
      - ES 字段中文化：英文字段名 -> 中文（通过 en_to_cn）
      - 重复字段去重：ES 字段与 MySQL 默认字段重名时，仅保留 MySQL 默认字段

    Args:
        include_productid_fallback: 是否启用 productId 回退（默认 True）
    """
    if df_basic.empty:
        return pd.DataFrame()

    # 延迟导入 en_to_cn（避免循环依赖）
    from es_client import en_to_cn
    # 延迟导入同义字段注册表（MySQL 优先规范）
    from db_field_priority_registry import get_mysql_cn_column_for_es

    summary = df_basic.copy()
    # MySQL 默认字段集合（用于去重判断）
    mysql_default_cols = set(df_basic.columns)

    for category, parts in es_results.items():
        # Step 1: 合并 subId 命中（精确匹配子产品ID）
        df_sub_part = parts.get('subId_命中', pd.DataFrame())
        if not df_sub_part.empty:
            merge_col = '子产品ID' if '子产品ID' in df_sub_part.columns else None
            if merge_col:
                # 规范 21 步骤 1+2+3：清洗列名 + 中文化 + 去重
                new_columns = {}
                keep_columns = [merge_col]  # 至少保留合并键
                for c in df_sub_part.columns:
                    if c == merge_col:
                        continue
                    # 步骤 1：移除 [category]_ 前缀（如有）
                    clean_name = c
                    if c.startswith(f'[{category}]_'):
                        clean_name = c[len(f'[{category}]_'):]
                    # 步骤 2：英文字段转中文
                    cn_name = en_to_cn(clean_name)
                    # 步骤 2.5（MySQL 优先规范）：ES 字段与 MySQL 同义字段冲突时，保留 MySQL
                    mysql_syn_cn = get_mysql_cn_column_for_es(clean_name)
                    if mysql_syn_cn and mysql_syn_cn in mysql_default_cols:
                        # 与 MySQL 同义字段冲突，跳过 ES 字段（保留 MySQL 权威列）
                        if logger:
                            logger.info(
                                f'  [去重·MySQL优先] ES 字段 {c} ({clean_name}) 与 MySQL 同义字段 '
                                f'{mysql_syn_cn} 冲突，保留 MySQL'
                            )
                        continue
                    # 步骤 3：与 MySQL 默认字段去重
                    if cn_name in mysql_default_cols:
                        # 与 MySQL 默认字段重名，跳过 ES 字段（保留 MySQL）
                        if logger:
                            logger.info(f'  [去重] ES 字段 {c} -> {cn_name} 与 MySQL 默认字段重复，已去除')
                        continue
                    # 检查是否与已处理的 ES 字段重名（同 category 内去重）
                    if cn_name in keep_columns:
                        continue
                    new_columns[c] = cn_name
                    keep_columns.append(cn_name)
                df_sub_part = df_sub_part.rename(columns=new_columns)
                # 仅保留合并键 + 去重后的中文字段
                df_sub_part = df_sub_part[[merge_col] + [new_columns[c] for c in new_columns]]
                summary = summary.merge(df_sub_part, on=merge_col, how='left')

        # Step 2: 合并 productId 回退（仅回填 subId 未命中的子产品）
        if include_productid_fallback:
            df_prod_part = parts.get('productId_回退', pd.DataFrame())
            if not df_prod_part.empty and '产品ID' in summary.columns:
                merge_col = '产品ID' if '产品ID' in df_prod_part.columns else None
                if merge_col:
                    # 重命名回退字段（避免与 subId 命中的列冲突）
                    # 同时做中文化（与 subId 命中保持一致），确保后续 fillna 能正确匹配主列
                    prod_rename = {}
                    for c in df_prod_part.columns:
                        if c == merge_col:
                            continue
                        clean_name = c
                        if c.startswith(f'[{category}]_'):
                            clean_name = c[len(f'[{category}]_'):]
                        cn_name = en_to_cn(clean_name)
                        prod_rename[c] = f'[{category}]_{cn_name}_回退'
                    df_prod_part = df_prod_part.rename(columns=prod_rename)
                    # left join + 用回退值填充空值
                    summary = summary.merge(df_prod_part, on=merge_col, how='left')

                    # Step 3: 找到 productId 回退的列
                    fallback_cols = [c for c in summary.columns if c.startswith(f'[{category}]_') and c.endswith('_回退')]

                    for fb_col in fallback_cols:
                        # 对应的主列名（去掉 [category]_ 前缀 + _回退 后缀）
                        # subId 命中的主列名是纯中文（已通过 en_to_cn 转换），这里同样去掉前缀后即为中文名
                        main_col = fb_col.replace(f'[{category}]_', '').replace('_回退', '')
                        if main_col in summary.columns:
                            # 用回退值填充主列为空的行
                            # 规范（禁止空值填充）：此处的 fillna 是业务合理的"取最优值"
                            # - 主列空值表示 subId 在 ES 中未命中（数据缺失）
                            # - 回退列值表示 productId 在 ES 中命中（有数据）
                            # - 用回退值填充空值等价于"有数据优先用，无数据用次优数据"
                            # - 不属于"用 0/默认值填充空值"的禁止行为
                            summary[main_col] = summary[main_col].fillna(summary[fb_col])
                        # 删除 _回退 列（避免重复）
                        summary = summary.drop(columns=[fb_col])

    if logger:
        logger.info(f'主汇总表: {len(summary)} 行 x {len(summary.columns)} 列')

    return summary


def _disp_len(v) -> int:
    """按显示宽度估算字符串宽度：CJK/全角字符按 2，其余按 1（用于列宽自适应）。"""
    s = '' if v is None else str(v).replace('\n', '')
    return sum(2 if ord(ch) > 0x2E7F else 1 for ch in s)


def _auto_fit_column_widths(ws, header_row: int = 1, min_w: int = 8, max_w: int = 40) -> None:
    """数据 sheet 列宽自适应（规范：全数据导出统一）。

    按表头 + 数据行的最大显示宽度（CJK 计 2 宽）设置列宽，排除备注/说明行；
    上限 max_w，避免中文表头被截断/重叠，也避免大数值被科学计数法截断。
    """
    from openpyxl.utils import get_column_letter
    for c in range(1, ws.max_column + 1):
        max_width = min_w
        for r in range(1, ws.max_row + 1):
            cell = ws.cell(row=r, column=c)
            if cell.value is None:
                continue
            # 排除备注/说明行（斜体灰字）
            try:
                if cell.font and cell.font.italic:
                    continue
            except Exception:
                pass
            # 排除表头之前的空提示行
            if r < header_row:
                continue
            w = _disp_len(cell.value)
            if w > max_width:
                max_width = w
        ws.column_dimensions[get_column_letter(c)].width = min(max(max_width + 2, min_w), max_w)


def _force_disclaimer_first(wb) -> None:
    """将法律声明 sheet 强制移动到工作簿第 0 位（规范 45）。

    幂等：按「声明页」/「声明 」查找并重排 wb._sheets；不存在则不调整。
    解决 add_overview_sheet 将「导出概览」插到 0 位挤掉声明页的问题。
    """
    from export_sheet_constants import DISCLAIMER_SHEET_NAME
    from disclaimer_sheet import _TEMPLATE_SHEET_NAME
    target = None
    for name in (DISCLAIMER_SHEET_NAME, _TEMPLATE_SHEET_NAME):
        if name in wb.sheetnames:
            target = name
            break
    if target is None or wb.sheetnames[0] == target:
        return
    idx = wb.sheetnames.index(target)
    ws = wb.worksheets[idx]
    wb._sheets = [ws] + [s for s in wb._sheets if s is not ws]


def export_unified_excel(
    df_summary: pd.DataFrame,
    es_results: Dict[str, Dict[str, pd.DataFrame]],
    df_basic_raw: pd.DataFrame,
    output_path: str,
    include_raw_sheets: bool = True,
    file_size_limit_mb: int = 50,
    include_mysql_raw_sheet: Optional[bool] = None,
    logger=None,
    overview_config: Dict = None,
    overview_extra_info: Dict = None,
    sort_config: Dict = None,
    date_format_config: Dict = None,
    auto_check: bool = True,
    check_requirement_spec: Dict = None,
    project_name: str = None,
    task_context: Dict = None,
    user_requirement: Dict = None,
    require_user_source: bool = False,
    sample_rows: Optional[int] = None,
    disabled_rules: list = None,
):
    """
    统一 Excel 输出（sheet 顺序与名称统一，详见 export_sheet_constants.py）：
      Sheet 0: 声明页（法律声明）
      Sheet 1: 导出概览（如提供 overview_config，规范 33）
      Sheet 2: 数据底稿（主数据，历史名"主汇总表"）
      Sheet 3-N: ES 各子部分（subId_命中 / productId_回退）
      Sheet N+1: MySQL 原始数据（如 include_mysql_raw_sheet 生效为 True 且文件未超限）

    规范 34（日期字段处理）：所有日期字段在导出保存至 Excel 时，
      默认与产品实际成立日期格式一致（YYYY-MM-DD 字符串）。
      通过 date_format_config 可自定义日期格式。

    规范 35（导出前排序确认）：通过 sort_config 应用排序规则。
      sort_config 结构：
        - 'sort_columns': [(列名, ascending), ...] 排序列及方向
        - 'description': 排序描述

    规范 36（数据检查强制执行，v4.0 新增）：
      导出完成后自动触发数据检查分析（auto_check=True 默认强制）。
      无论导出数据量大小或类型如何，均执行数据检查，无法跳过。
      检查结果（主报告 + 附表）输出到与导出文件同目录。

    Args:
        overview_config: 导出配置字典（来自 confirm_before_export）。如提供，则在 Excel 中添加"导出概览"sheet 并生成 MD 文档
        overview_extra_info: 额外概览信息字典（可扩展）
        include_mysql_raw_sheet: 是否保留 "MySQL_原始" 参考 sheet（None 时按全局设置
                      INCLUDE_MYSQL_RAW_SHEET 生效，默认不保留以减轻文件大小；True 显式保留）
        auto_check: 导出后是否自动执行数据检查（默认True，规范36强制）
        check_requirement_spec: 数据检查的数据要求说明（None则使用overview_config推导）
        project_name: 可选项目名称；提供后使用 path_manager 规范化输出目录，None 保持原路径
        task_context: v2.1.7 新增；可选任务字典（包含'任务分类'键），
                      传入后会按任务分类动态校验专项必填项（基础信息/指标计算等专项）。
                      None 时仅校验通用 10 项（v2.1.7 升级：原 9 项 + 存续产品模式）。
        require_user_source: True 时导出门禁**仅认 source='user'**（用户经 AskUserQuestion 主动确认），
                     用于交互式单任务导出强制"必须用户确认"；False 沿用既有口径（batch 亦放行）。
        sample_rows: 样例导出条数（None=全量，默认）。>0 时进入"样例模式"：
                     ① 输出路径重命名为 `{base}_样例{ext}`（不覆盖全量产物）；
                     ② 数据底稿仅保留前 sample_rows 条；
                     ③ 强制关闭自动数据检查与参考 sheet（样例仅用于人工目视核对）。
                     另可经 task_context['__sample_rows__'] 传入（dispatch 样例模式使用）。
        disabled_rules: 检查规则黑名单（透传 run_data_check；None=不禁用，向后兼容）。
                     供主题适配器把"不适用规则集"置为不参与本次检查（报告显示 ⚪ 不适用）。
    """
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.cell.cell import Cell
    from disclaimer_sheet import add_disclaimer_sheet

    # 样例模式解析（显式参数优先，其次取 task_context 标记）
    _sample_rows = sample_rows
    if _sample_rows is None and task_context:
        try:
            _sample_rows = task_context.get('__sample_rows__')
        except Exception:
            _sample_rows = None
    if _sample_rows is not None:
        try:
            _sample_rows = int(_sample_rows)
        except (TypeError, ValueError):
            _sample_rows = None
    if _sample_rows is not None and _sample_rows <= 0:
        _sample_rows = None
    if _sample_rows is not None:
        # 样例模式：重命名输出 + 关闭检查/参考 sheet（保持向后兼容：仅样例模式改变行为）
        output_path = sample_path_for(output_path)
        auto_check = False
        include_raw_sheets = False
        if logger:
            logger.info(f'[样例模式] 仅导出前 {_sample_rows} 条样例：{os.path.basename(output_path)}'
                        f'（已关闭数据检查与参考 sheet）')

    # 规范 8 / R080 源侧检查（v2.2 新增）：快照"本次任务查询阶段"已执行的 SQL，并清空采集器。
    #   说明：调用方（主题导出/适配器）在进入本函数前已完成数据查询，故此刻采集到的 SQL
    #   即为本次导出的底层取数 SQL；快照后清空，避免跨任务串味。
    #   快照经 check_requirement_spec['source_sqls'] 透传，供 R080 逐表核对 valid=1 限制。
    try:
        import mydb_module as _mm_sql_capture
        _captured_source_sqls = _mm_sql_capture.get_captured_sqls()
        _mm_sql_capture.clear_sql_capture()
    except Exception:
        _captured_source_sqls = []
    import decimal

    # v1.5.0 中央兜底：指定产品 sub_id 白名单一致性护栏（范围下沉失效时的告警，不静默）
    if task_context:
        try:
            _wl_task = task_context.get('sub_id白名单')
        except Exception:
            _wl_task = None
        if _wl_task:
            _allowed = {str(s).strip() for s in _wl_task if str(s).strip()}
            _cols = getattr(df_summary, 'columns', [])
            _id_col = '子产品ID' if '子产品ID' in _cols else ('sub_id' if 'sub_id' in _cols else None)
            if _allowed and _id_col is not None and not df_summary.empty:
                _out_ids = {str(v).strip() for v in df_summary[_id_col].dropna().tolist()}
                _extra = sorted(_out_ids - _allowed)
                if _extra and logger:
                    logger.warn(f'[指定产品范围] 输出含白名单外子产品 {len(_extra)} 个：'
                                f'{_extra[:5]}（白名单未生效或数据口径异常）')

    # 规范 28 v4.5 强制门禁：导出前检查必填确认项
    # v2.1.7 升级：支持传入 task（来自参数 task_context）做动态门禁
    from confirmation_checklist import check_mandatory_gate
    _gate_passed, _unconfirmed = check_mandatory_gate(task=task_context,
                                                      require_user_source=require_user_source)
    if not _gate_passed:
        print(f'\n❌ 导出门禁拦截：以下必填确认项尚未完成：{_unconfirmed}')
        print('  请通过 AskUserQuestion 完成所有必填确认项后再执行导出。')
        print('  确认完成后调用 confirmation_checklist.register_confirmed("确认项名称") 注册。')
        return None

    confirmed_project_name = None
    export_root = None
    if project_name is not None:
        confirmed_project_name = path_manager.confirm_project_name(
            default_name=project_name
        )
        export_root = os.path.dirname(os.path.abspath(output_path))
        output_path = path_manager.resolve_export_path(
            confirmed_project_name,
            os.path.basename(output_path),
            custom_root=export_root,
        )

    _output_dir = os.path.dirname(output_path) or '.'
    os.makedirs(_output_dir, exist_ok=True)

    # 规范 22（v3.1）：数值类型转换辅助函数
    def _is_missing(val) -> bool:
        """缺失值判定：None / np.nan / pd.NaT / pd.NA 均可识别

        v3.2 修复：原实现写作 `isinstance(val, float) and pd.isna(val)`，
        只能识别 float 型 NaN；pandas 3.x 可空扩展类型（Int64 等）的缺失值是
        pd.NA（非 float），会被漏判并原样透传到 Excel 写盘 → openpyxl 抛
        `ValueError: Cannot convert <NA> to Excel`。
        """
        if val is None:
            return True
        try:
            return bool(pd.isna(val))
        except (TypeError, ValueError):
            return False

    def _to_numeric(val):
        """将值转换为数值类型（float），无法转换的返回原值"""
        if _is_missing(val):
            return None
        if isinstance(val, (int, float)):
            return float(val)
        if isinstance(val, decimal.Decimal):
            return float(val)
        if isinstance(val, str):
            s = val.strip()
            if not s:
                return None
            try:
                return float(s)
            except (ValueError, TypeError):
                return val  # 非数值字符串，保留原值
        return val

    # 规范 22 例外（v3.2 新增）：最短持有期限必须为整数格式（不保留小数）
    # v4.3：扩展整数格式字段集，新增"底层资产分类序号"
    # v4.17：扩展整数格式字段集，新增"排名"（任务15排名按正整数int64）
    # v1.4：新增"非标资产序号"（非标资产主题，要求 Excel 展示为整数形态）
    # v1.5：新增"底层资产序号"（底层资产主题实际列名，与规范"底层资产分类序号"对齐，
    #   修复底层资产主题序号被写成 0.00 的展示缺陷）
    INTEGER_COL_NAMES = {'最短持有期限（天）', '底层资产分类序号', '底层资产序号',
                         '排名', '非标资产序号', '浮动费率序号'}

    def _is_integer_col(col_name):
        """整数格式列判定（v1.6 新增）。

        白名单列之外，"（天）"量纲列（如「{窗口}最大回撤持续时间（天）」
        「{窗口}最大回撤修复时间（天）」，单位为自然日）也须整数展示，
        避免写成 7.00 这类带小数的形式。
        """
        return (col_name in INTEGER_COL_NAMES) or str(col_name).endswith('（天）')

    def _to_integer(val):
        """将值转换为整数，无法转换的返回原值（规范 22 例外：最短持有期限）"""
        # 处理缺失值（None / np.nan / pd.NA 等，v3.2 起统一走 _is_missing）
        if _is_missing(val):
            return None
        if isinstance(val, (int, float)):
            return int(val)
        if isinstance(val, decimal.Decimal):
            return int(val)
        if isinstance(val, str):
            s = val.strip()
            if not s:
                return None
            try:
                return int(float(s))
            except (ValueError, TypeError):
                return val
        return val

    # 识别数值型列（基于列名后缀判断，规范 22）
    NUMERIC_COL_KEYWORDS = ('评分', '收益率', '回撤', '波动', '夏普', '卡玛', '胜率',
                            '破净率', '规模', '期限', '天数', '费率', '比率',
                            '净值的', '净值', '增长率', '变动率')
    # 评分字段英文名（用于识别未中文化的列）
    NUMERIC_COL_EN_SUFFIXES = ('Score', 'Return', 'Drawdown', 'Volatility',
                               'Ratio', 'Rate', 'Scale', 'Days', 'WinRate')

    def _is_numeric_column(col_name):
        """判断列是否为数值型"""
        if any(kw in col_name for kw in NUMERIC_COL_KEYWORDS):
            return True
        if any(col_name.endswith(suf) or suf in col_name for suf in NUMERIC_COL_EN_SUFFIXES):
            return True
        return False

    # 规范 30：统计日期列置于对应指标列之前；同一底表的统计日期只保留一个
    df_summary = reorder_stat_date_columns(df_summary, logger=logger)

    # 样例模式：仅保留前 N 条（与全量导出同一取数/字段处理管线，故为"真实输出的前缀"）
    _sample_total = None
    if _sample_rows is not None and df_summary is not None:
        _sample_total = len(df_summary)
        df_summary = df_summary.head(_sample_rows).reset_index(drop=True)

    wb = Workbook()
    ws1 = wb.active
    ws1.title = MAIN_DATA_SHEET_NAME
    ws1['A1'] = f'生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'
    if _sample_rows is not None:
        ws1['A2'] = (f'数据底稿（样例）：按同一取数与字段处理管线导出的前 {len(df_summary)} 条'
                     f'（全量共 {_sample_total} 条），x {len(df_summary.columns)} 列')
    else:
        ws1['A2'] = f'数据底稿：每个子产品的全部字段拼接（MySQL+ES），共 {len(df_summary)} 行 x {len(df_summary.columns)} 列'
    for j, col in enumerate(df_summary.columns, start=1):
        cell = ws1.cell(row=4, column=j, value=col)
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='4472C4')

    # 规范 22：数据类型转换 - 数值型列转换为 float
    # 规范 22 例外：最短持有期限转换为整数（v3.2 新增）
    df_fix = df_summary.astype('object') if df_summary is not None else df_summary
    if df_fix is not None:
        for col in df_fix.columns:
            if _is_integer_col(col):
                # 例外：最短持有期限/回撤天数等整数列强制转为整数
                df_fix[col] = df_fix[col].apply(_to_integer)
            elif _is_numeric_column(col):
                df_fix[col] = df_fix[col].apply(_to_numeric)

        # v4.4 规范 32 增强：底层资产分类字段空值填充为 "--"
        # 适用字段：一级资产分类、二级资产分类、三级资产分类、四级资产分类
        # 目的：底层资产分类中部分行可能没有二级/三级/四级分类（数据库 NaN），
        #       为统一展示格式，使用 "--" 替代空值，使 Excel 显示更直观
        ASSET_CLASSIFY_NULL_FILL = '--'
        ASSET_CLASSIFY_FIELDS = ('一级资产分类', '二级资产分类', '三级资产分类', '四级资产分类')
        for col in df_fix.columns:
            if col in ASSET_CLASSIFY_FIELDS:
                # 使用 isinstance 检查空值，兼容 NaN/None/空字符串
                null_mask = df_fix[col].isna() | df_fix[col].astype(str).str.strip().isin(['', 'nan', 'None', 'NaN'])
                null_count = null_mask.sum()
                if null_count > 0:
                    df_fix.loc[null_mask, col] = ASSET_CLASSIFY_NULL_FILL
                    if logger:
                        logger.info(f'空值填充（v4.4）: {col} 字段 {null_count} 个空值已填充为 "{ASSET_CLASSIFY_NULL_FILL}"')

        # 规范 34（日期字段处理）：所有日期字段统一转为 datetime.date 对象
        # 保留为日期类型（而非字符串），使 Excel 可识别为日期列，支持筛选/排序
        # 显示格式通过单元格 number_format 控制（YYYY-MM-DD）
        # 仅匹配中文"日期"关键字，避免误匹配含"date"子串的非日期列
        DATE_COL_KEYWORDS = ('日期',)
        # 默认日期显示格式：与产品实际成立日期一致
        default_date_fmt = (date_format_config or {}).get('format', '%Y-%m-%d')
        # 可指定特定列使用不同格式
        custom_date_cols = (date_format_config or {}).get('columns', {})
        # 记录哪些列是日期列，后续写单元格时设置 number_format
        date_columns_fmt = {}

        def _to_date_obj(val):
            """将日期值转为 datetime.date 对象（保留日期类型，不转字符串）"""
            if val is None or (isinstance(val, float) and pd.isna(val)):
                return None
            try:
                if isinstance(val, datetime):
                    return val.date()
                if isinstance(val, pd.Timestamp):
                    return val.date()
                if hasattr(val, 'year') and hasattr(val, 'month') and hasattr(val, 'day'):
                    return val  # 已经是 date 对象
                if isinstance(val, str):
                    parsed = pd.to_datetime(val, errors='coerce')
                    if pd.isna(parsed):
                        return val  # 无法解析的字符串保留原值
                    return parsed.date()
                return val
            except Exception:
                return val

        for col in df_fix.columns:
            is_date_col = any(kw in col for kw in DATE_COL_KEYWORDS)
            if is_date_col:
                fmt = custom_date_cols.get(col, default_date_fmt)
                df_fix[col] = df_fix[col].apply(_to_date_obj)
                # 记录该列的显示格式，用于后续单元格 number_format 设置
                # openpyxl 日期格式用 yyyy-mm-dd（不区分大小写）
                excel_fmt = fmt.replace('%Y', 'yyyy').replace('%m', 'mm').replace('%d', 'dd')
                date_columns_fmt[col] = excel_fmt
                if logger:
                    logger.info(f'日期字段处理: {col} -> datetime.date 对象, 显示格式 {excel_fmt}')

    # 规范 35（导出前排序确认）：应用排序规则
    if sort_config and df_fix is not None and not df_fix.empty:
        sort_columns = sort_config.get('sort_columns', [])
        if sort_columns:
            # 仅保留实际存在的列
            valid_cols = [(c, a) for c, a in sort_columns if c in df_fix.columns]
            skipped_cols = [c for c, _ in sort_columns if c not in df_fix.columns]
            if skipped_cols and logger:
                logger.warn(f'排序跳过不存在的列: {skipped_cols}')
            if valid_cols:
                col_names = [c for c, _ in valid_cols]
                ascending_list = [a for _, a in valid_cols]
                df_fix = df_fix.sort_values(by=col_names, ascending=ascending_list).reset_index(drop=True)
                if logger:
                    logger.info(f'应用排序: {sort_config.get("description", valid_cols)}')
            elif logger:
                logger.warn(f'排序列均不存在于DataFrame: {sort_columns}')

    # v1.9 修复：净值数值字段特殊格式（单位净值/累计净值 6 位小数）
    #   原代码 query_engine.py:1791 硬编码 '0.00'，所有数值列都被强制设置 2 位小数
    #   净值数据导出底层逻辑 v1.9 §5.2：单位净值/累计净值应为 6 位小数
    #   修复：先检查净值字段特殊格式表，命中则用专用格式
    _NET_VALUE_NUMBER_FORMATS = {
        '单位净值': '0.000000',  # v1.9: 4位 -> 6位
        '累计净值': '0.000000',  # v1.9: 4位 -> 6位
        '万份收益': '0.0000',
        '披露7日年化收益率（%）': '0.00',
    }

    # v3.2 修复（pandas 3.x 兼容）：写盘前把缺失值统一归一为 None
    #   背景：可空扩展类型（Int64/boolean/string）的缺失值是 pd.NA，openpyxl 不可写
    #   （Cell.value 仅接受 None / float('nan')）→ ValueError: Cannot convert <NA> to Excel
    df_fix = normalize_missing_for_excel(df_fix, logger=logger, context='数据底稿')

    for i, row in enumerate(df_fix.itertuples(index=False), start=5):
        for j, val in enumerate(row, start=1):
            cell = ws1.cell(row=i, column=j, value=val)
            # 规范 22：数值型单元格设置数字格式
            col_name = df_fix.columns[j - 1]
            if _is_integer_col(col_name) and val is not None and not (isinstance(val, float) and pd.isna(val)):
                # 例外：最短持有期限/回撤天数等整数列用整数格式（规范 22 v3.2）
                cell.number_format = '0'
            elif col_name in date_columns_fmt and val is not None and not (isinstance(val, float) and pd.isna(val)):
                # 规范 34：日期型单元格设置日期格式（保留日期类型，非字符串）
                cell.number_format = date_columns_fmt[col_name]
            elif col_name in _NET_VALUE_NUMBER_FORMATS and val is not None and not (isinstance(val, float) and pd.isna(val)):
                # v1.9 修复：净值数值字段特殊格式（单位净值/累计净值 6 位小数等）
                cell.number_format = _NET_VALUE_NUMBER_FORMATS[col_name]
            elif isinstance(val, (int, float)) and not pd.isna(val):
                cell.number_format = num_fmt_for_export(col_name)

    # 数据底稿列宽自适应（规范：全数据导出统一）
    try:
        _auto_fit_column_widths(ws1, header_row=4)
    except Exception:
        pass

    try:
        # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
        add_disclaimer_sheet(wb)
        _force_disclaimer_first(wb)
        wb.save(output_path)
    except PermissionError:
        print(f'⚠️ 文件被占用，无法保存: {output_path}')
        print('  请关闭 Excel 后重试，或更改输出路径。')
        raise

    # 写入导出协议元数据（供检查端自动适配）——v2.3.1 修复
    # 原实现仅在 can_include_raw（include_raw_sheets=True 且文件未超限）分支写入，
    # 导致 include_raw_sheets=False 的导出缺失 header_row 标记（检查 IC-5 / DI-META-001）。
    # 元数据描述的是"数据底稿/主汇总表"的表头行，与是否保留参考 sheet 无关，改为无条件写入。
    # - header_row: 数据底稿（主汇总表）的表头起始行（检查端读取此值而非硬编码）
    # - protocol_version: 导出协议版本
    try:
        wb_properties = wb.properties
        wb_properties.title = f'header_row=4;protocol_version=v4.0;generated_at={datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'
    except Exception:
        pass  # 元数据写入失败不影响主流程

    file_size_mb = os.path.getsize(output_path) / 1024 / 1024
    can_include_raw = include_raw_sheets and file_size_mb < file_size_limit_mb
    # 全局设置：默认不保留 "MySQL_原始" 参考 sheet（减轻导出结果文件大小）
    # 生效值 = 显式传参（非 None）> 全局设置 INCLUDE_MYSQL_RAW_SHEET
    mysql_raw_allowed = (
        include_mysql_raw_sheet
        if include_mysql_raw_sheet is not None
        else INCLUDE_MYSQL_RAW_SHEET
    )

    if can_include_raw:
        if logger:
            logger.info(f'文件大小 {file_size_mb:.2f}MB < {file_size_limit_mb}MB，添加参考 sheet')

        for category, parts in es_results.items():
            for part_name, df_part in parts.items():
                if df_part is None or df_part.empty:
                    continue
                sheet_name = f'ES_{category}_{part_name}'[:31]
                ws = wb.create_sheet(sheet_name)
                ws['A1'] = f'参考数据：{category} {part_name}'
                for j, col in enumerate(df_part.columns, start=1):
                    cell = ws.cell(row=3, column=j, value=col)
                    cell.font = Font(bold=True)
                    cell.fill = PatternFill('solid', fgColor='D9E1F2')
                df_fix2 = normalize_missing_for_excel(
                    df_part.astype('object'), logger=logger, context=sheet_name)
                for i, row in enumerate(df_fix2.itertuples(index=False), start=4):
                    for j, val in enumerate(row, start=1):
                        ws.cell(row=i, column=j, value=val)

        if mysql_raw_allowed and df_basic_raw is not None and not df_basic_raw.empty:
            ws = wb.create_sheet('MySQL_原始')
            ws['A1'] = '参考数据：MySQL 基本信息（原始）'
            for j, col in enumerate(df_basic_raw.columns, start=1):
                cell = ws.cell(row=3, column=j, value=col)
                cell.font = Font(bold=True)
                cell.fill = PatternFill('solid', fgColor='D9E1F2')
            df_fix3 = normalize_missing_for_excel(
                df_basic_raw.astype('object'), logger=logger, context='MySQL_原始')
            for i, row in enumerate(df_fix3.itertuples(index=False), start=4):
                for j, val in enumerate(row, start=1):
                    ws.cell(row=i, column=j, value=val)

        try:
            # 法律声明（规范 R）：重新插入到第一个位置（概览/参考 sheet 可能已插到 0）
            add_disclaimer_sheet(wb)
            _force_disclaimer_first(wb)
            wb.save(output_path)
        except PermissionError:
            print(f'⚠️ 文件被占用，无法保存: {output_path}')
            print('  请关闭 Excel 后重试，或更改输出路径。')
            raise
    else:
        if logger:
            logger.info(f'文件大小 {file_size_mb:.2f}MB 超限（>{file_size_limit_mb}MB），仅保留数据底稿（主数据）')

    # 规范 33：导出概览（Excel sheet + MD 文档）
    # 底层强制执行：如果调用方未传 overview_config，自动从 df_summary 推导默认配置
    # 这样新脚本即使不传参也能生成带中文解释的概览
    if overview_config is None:
        overview_config = _auto_derive_overview_config(df_summary, logger=logger)
    md_path = None  # v2.2：概览 MD 路径（供任务计时收尾回填）
    if overview_config is not None:
        try:
            from export_overview import generate_and_save_overview
            # v2.0 新增：透传 task_context 和 confirmation_records 到概览生成
            # 用于在概览中展示"用户原始需求"和"需求确认记录"两个模块
            try:
                from confirmation_status import get_records as _get_conf_records
                _conf_records = _get_conf_records()
            except Exception:
                _conf_records = None
            overview, md_path = generate_and_save_overview(
                config=overview_config,
                df_summary=df_summary,
                output_path=output_path,
                wb=wb,
                extra_info=overview_extra_info,
                task=task_context,
                confirmation_records=_conf_records,
                user_requirement=user_requirement,
            )
            try:
                # 法律声明（规范 R）：概览 sheet 插到 0 位，需将声明页重新置顶
                add_disclaimer_sheet(wb)
                _force_disclaimer_first(wb)
                wb.save(output_path)
            except PermissionError:
                print(f'⚠️ 文件被占用，无法保存: {output_path}')
                print('  请关闭 Excel 后重试，或更改输出路径。')
                raise
            if logger:
                logger.info(f'导出概览已生成: Excel sheet + MD ({md_path})')
        except Exception as e:
            if logger:
                logger.warn(f'概览生成失败（不影响主数据）: {e}')

    # 规范 36（v4.0 新增）：数据检查强制执行
    # 导出完成后自动触发数据检查分析，无论数据量大小或类型，默认不可跳过
    _check_report_path = None  # v2.2：检查报告路径（供任务计时收尾回填）
    if auto_check:
        try:
            from data_check_analyzer import run_data_check
            # 推导数据要求说明：优先使用 check_requirement_spec，否则从 overview_config 推导
            if check_requirement_spec is None:
                check_requirement_spec = _derive_check_spec_from_config(
                    overview_config, overview_extra_info
                )
            # 改进 #2：把 overview_config / overview_extra_info 透传至 check report
            if isinstance(check_requirement_spec, dict):
                check_requirement_spec.setdefault('overview_config', overview_config or {})
                check_requirement_spec.setdefault('overview_extra_info', overview_extra_info or {})
                # R080 源侧检查：透传本次任务查询阶段的执行 SQL（无 SQL 时不注入，规则按不适用跳过）
                if _captured_source_sqls:
                    check_requirement_spec.setdefault('source_sqls', _captured_source_sqls)

            # 改进 #1 + v2.1.7 修复：按统一命名规则生成检查报告/附表文件名
            # 从 output_path 推导 {export_name} 作为文件名基础（不含"检查"与时间戳，由 run_data_check 内部统一加）
            # v2.1.7 修复说明：旧版本在 query_engine 端拼了一次 "_检查"，再传给 run_data_check 时
            #       data_check_analyzer.py:299 又追加 "_检查_时间戳"，导致最终文件名为
            #       "任务1_存续产品基本信息_20260630_检查_检查_20260727_141321.md"（双"检查"）
            # 修复：只传 _导出_ 之前的部分，由 data_check_analyzer.py 统一加 "_检查" 标识
            output_basename = os.path.splitext(os.path.basename(output_path))[0]
            # v2.2 修复：提取导出时间戳（`_导出_{14位时间戳}`）并复用，保证检查文件名与导出同时间戳
            _m_ts = re.search(r'_导出_(\d{14})$', output_basename)
            _export_ts = _m_ts.group(1) if _m_ts else None
            if '_导出_' in output_basename:
                # 取 _导出_ 之前的部分作为 export_name（如"任务1_存续产品基本信息_20260630"）
                check_base = output_basename.split('_导出_')[0]
            else:
                check_base = output_basename

            if logger:
                logger.info('规范36：导出完成，自动触发数据检查分析...')
            check_report = run_data_check(
                data_file_path=output_path,
                requirement_spec=check_requirement_spec,
                output_dir=export_root if confirmed_project_name else (os.path.dirname(output_path) or '.'),
                mode='auto',
                sheet_name=MAIN_DATA_SHEET_NAME,
                project_name=confirmed_project_name,
                report_filename_base=check_base,
                appendix_filename_base=check_base,
                timestamp=_export_ts,
                disabled_rules=disabled_rules,
            )
            _check_report_path = check_report.report_path if check_report else None
            if logger:
                logger.info(f'数据检查完成：结论={check_report.conclusion}，'
                           f'规则={check_report.summary["total_rules"]}，'
                           f'通过={check_report.summary["rules_passed"]}，'
                           f'失败={check_report.summary["rules_failed"]}')
        except Exception as e:
            # 检查失败不阻塞导出，但必须记录告警
            if logger:
                logger.warn(f'规范36：数据检查自动执行失败（不影响导出文件）: {e}')
                logger.warn(traceback.format_exc())
            print(f'⚠️ 数据检查自动执行失败: {e}')

    # ============================================================
    # v2.2 任务计时收尾：标记任务结束时间并回填三个时间字段
    # （导出概览 sheet"三、核心信息" / 概览 MD / 检查报告 MD 与 AI 对话回复保持一致）
    # 任务用时 = 任务结束时间 - 任务开始时间，剔除用户确认等待时间
    # ============================================================
    try:
        from task_timing import finalize_artifacts as _finalize_task_timing
        _finalize_task_timing(
            export_file=output_path,
            check_file=_check_report_path,
            overview_md=md_path,
            wb=wb,
            logger=logger,
        )
    except Exception:
        if logger:
            logger.warn('任务计时收尾失败（不影响导出结果）')

    # 规范 8 / R080：清空 SQL 采集器，确保概览/检查阶段产生的 SQL 不流入下一个任务
    try:
        _mm_sql_capture.clear_sql_capture()
    except Exception:
        pass

    return output_path


def _auto_derive_overview_config(df_summary: pd.DataFrame, logger=None) -> Dict:
    """底层强制推导：从 df_summary 自动构建 overview_config

    当调用方未传 overview_config 时，底层自动从数据推导默认配置，
    确保所有导出都有概览 sheet + 中文解释。

    推导规则：
    - product_dimension: 默认 'sub'（子产品维度）
    - target_date: 从"收益率统计日期"列取最大值，否则用今天
    - date_method: 默认 'exact_date'
    - survival_type: 默认 'point'
    - org_scope: 从"发行机构"列推导
    - issuer_types: 从"发行机构类型"列推导
    - lookback_start_date: 默认 '2019-01-01'
    """
    config = {
        'product_dimension': 'sub',
        'date_method': 'exact_date',
        'survival_type': 'point',
        'lookback_start_date': '2019-01-01',
    }

    # 推导统计日期
    if '收益率统计日期' in df_summary.columns:
        dates = pd.to_datetime(df_summary['收益率统计日期'], errors='coerce').dropna()
        if len(dates) > 0:
            config['target_date'] = dates.max().strftime('%Y-%m-%d')
    if 'target_date' not in config:
        from datetime import date
        config['target_date'] = date.today().strftime('%Y-%m-%d')

    # 推导机构范围
    if '发行机构类型' in df_summary.columns:
        types = df_summary['发行机构类型'].dropna().unique().tolist()
        if types:
            config['issuer_types'] = types
    if '发行机构' in df_summary.columns:
        issuers = df_summary['发行机构'].dropna().unique().tolist()
        if issuers:
            config['org_scope'] = ', '.join(issuers)

    if logger:
        logger.info(f'底层自动推导 overview_config: {config}')

    return config


def _derive_check_spec_from_config(
    overview_config: Dict = None,
    overview_extra_info: Dict = None,
) -> Dict:
    """从导出配置推导数据检查的数据要求说明

    Args:
        overview_config: 导出配置（confirm_before_export 返回的 config）
        overview_extra_info: 额外概览信息

    Returns:
        数据要求说明字典（符合 CheckContext 结构）

    v2.2 修正（发行机构合规性检查）：
      - 当 org_type='wealth_company' 时，设置 issuer_types 白名单（5 类理财公司类型），
        不设置 issuers（避免把"理财公司"整体描述误当作具体机构名）
      - 当 org_type='all' 时，不设置 issuers 和 issuer_types（跳过发行机构合规性检查）
      - 当 org_scope 含具体机构名时，才设置 issuers 白名单
    """
    config = overview_config or {}
    extra = overview_extra_info or {}

    # 推导产品范围
    product_scope = {}
    org_scope = config.get('org_scope', '') or extra.get('发行机构简称', '')
    org_type = config.get('org_type', 'all')

    # v2.2 + v2.1.7 修复：发行机构合规性检查的"全市场/全部"判定
    # 背景：_auto_derive_overview_config 会把 df 中的 234 个机构名拼成一个字符串传给 org_scope，
    #       之前的逻辑按"是否含'所有'/'理财公司'"判断是否设置 issuers 白名单，导致 234 个机构名
    #       被当作 1 个机构名传入 product_scope.issuers，使 R013 误判 100% 不合规。
    # 修复：增加"全市场描述"黑名单（逗号、分号、+ 连接的多机构名、整体描述词），
    #       一律识别为"全市场范围" → 不设置 issuers 白名单 → R013 自动跳过。
    FULL_MARKET_KEYWORDS = (
        '所有', '全部', '全市场', '全行业', '理财公司',
        '国有理财', '股份理财', '城商理财', '农商理财', '合资理财',
    )
    # org_scope 同时含多个机构名（用逗号/分号/+/顿号拼接） → 视为"全市场"
    org_scope_is_full_market = (
        not org_scope
        or any(kw in org_scope for kw in FULL_MARKET_KEYWORDS)
        or (org_scope.count(',') + org_scope.count(';') + org_scope.count('+') + org_scope.count('、')) >= 2
    )

    # v2.2：发行机构合规性检查修复
    if org_type == 'wealth_company':
        # 仅限理财公司：设置 issuer_types 白名单（5 类理财公司类型）
        # 不设置 issuers，避免把"理财公司"描述误当作具体机构名
        product_scope['issuer_types'] = [
            '国有行理财子', '股份行理财子', '城商行理财子', '农商行理财子', '合资行理财子'
        ]
        # v4.3：如果调用方传入 issuers（具体机构名），也保留作为白名单
        if config.get('issuers'):
            product_scope['issuers'] = config['issuers']
    elif org_scope and org_type == 'all' and not org_scope_is_full_market:
        # org_scope 含具体机构名时（如"招银理财"），设置 issuers 白名单
        # 仅当 org_scope 是单一具体机构名时（不是全市场描述、不是多机构拼接）才设置
        product_scope['issuers'] = [org_scope.split('+')[0].strip()] if org_scope else []

    product_scope['dimension'] = config.get('product_dimension', 'sub')
    product_scope['target_date'] = config.get('target_date', '')
    product_scope['survival_type'] = config.get('survival_type', 'point')
    # 改进 #7：透传 date_method 至检查上下文
    product_scope['date_method'] = config.get('date_method', 'exact_date')
    # v2.4（多统计日期区间支持）：透传区间范围 (A1, A4) 与多统计日期列表，
    # 供 R015 存续状态合规性检查 / DI-SURVIVAL 存续过滤校验在"相同指标多个统计日期"
    # 单Sheet纵向/横向输出方式下按区间语义判定（成立<=A4 且 (结束为空 或 结束>A1)）
    _range = config.get('survival_date_range') or extra.get('survival_date_range')
    if _range is not None:
        product_scope['survival_date_range'] = tuple(_range)
    _multi_dates = config.get('multi_point_dates') or extra.get('multi_point_dates')
    if _multi_dates:
        product_scope['multi_point_dates'] = list(_multi_dates)
    # v1.4（到期表现专用校验）：透传业务主题与到期含义，供检查侧按主题路由——
    #   到期表现主题改走"到期日 ∈ [A,B]（两端包含）"校验（产品到期=产品实际结束日期、
    #   投资周期到期=投资周期结束日期），不再套用"结束日期 > 区间起点"的存续口径。
    _theme = config.get('task_category') or extra.get('task_category') or extra.get('业务主题')
    if _theme:
        product_scope['task_category'] = _theme
    _caliber = (config.get('maturity_caliber') or config.get('caliber')
                or extra.get('maturity_caliber'))
    if _caliber:
        product_scope['maturity_caliber'] = _caliber
    # 改进 #3：发行机构类型白名单（如"城商理财子"），与发行机构具体名分离
    issuer_types = config.get('issuer_types') or extra.get('issuer_types')
    if issuer_types:
        product_scope['issuer_types'] = (issuer_types
                                          if isinstance(issuer_types, list)
                                          else [issuer_types])

    # 推导导出规范
    export_spec = {
        'fee_included': config.get('include_fee', False),
        'es_included': bool(extra.get('es_included', False)),
    }

    # §15 联动：v1.5 唯一性保障字段
    # 优先级：config > extra > 默认值
    uniqueness_fields_value = (
        config.get('uniqueness_fields')
        or extra.get('uniqueness_fields')
        or []
    )
    # 默认：登记编码 + 发行机构销售代码
    if not uniqueness_fields_value:
        uniqueness_fields_value = ['登记编码', '发行机构销售代码']

    # §15.1 联动：产品维度（sub/product）
    uniqueness_dimension = (
        config.get('uniqueness_dimension')
        or extra.get('uniqueness_dimension')
        or 'sub'  # 默认子产品
    )

    # §15.2 联动：复合唯一性开关
    uniqueness_composite_enabled = (
        config.get('uniqueness_composite_enabled')
        if config.get('uniqueness_composite_enabled') is not None
        else extra.get('uniqueness_composite_enabled', True)
    )

    # §15.3 联动：唯一性检查日期类型
    uniqueness_date_type = (
        config.get('uniqueness_date_type')
        or extra.get('uniqueness_date_type')
        or '净值日期'
    )

    return {
        'product_scope': product_scope,
        'field_constraints': {},
        'export_spec': export_spec,
        # §15 联动字段（v1.5）
        'uniqueness_fields': uniqueness_fields_value,
        'uniqueness_dimension': uniqueness_dimension,
        'uniqueness_composite_enabled': uniqueness_composite_enabled,
        'uniqueness_date_type': uniqueness_date_type,
    }


# ============================================================
# 规范 28（v3.7 强制化）：带导出前确认的统一导出入口
# ============================================================

def export_with_confirmation(
    df_summary: pd.DataFrame,
    es_results: Dict[str, Dict[str, pd.DataFrame]],
    df_basic_raw: pd.DataFrame,
    output_path: str,
    confirm_config: Dict = None,
    include_raw_sheets: bool = True,
    file_size_limit_mb: int = 50,
    include_mysql_raw_sheet: Optional[bool] = None,
    logger=None,
    overview_extra_info: Dict = None,
    sort_config: Dict = None,
    date_format_config: Dict = None,
    project_name: str = None,
):
    """带导出前确认的统一导出入口（规范28强制，v3.7新增）

    所有通过 query_engine 导出 Excel 的场景，推荐使用本函数替代直接调用 export_unified_excel。
    本函数在导出前强制调用 confirm_before_export()，用户取消则不执行导出。

    Args:
        confirm_config: 传给 confirm_before_export 的 default_config，至少包含 target_date 和 org_scope
        include_mysql_raw_sheet: 是否保留 "MySQL_原始" 参考 sheet（None 时按全局设置
                      INCLUDE_MYSQL_RAW_SHEET 生效，默认不保留以减轻文件大小；True 显式保留）
        overview_extra_info: 额外概览信息（规范33）
        sort_config: 排序配置（规范35）
        date_format_config: 日期格式化配置（规范34）
        project_name: 可选项目名称；提供后确认并作为规范化导出文件夹名

    Returns:
        导出文件路径；用户取消时返回 None
    """
    from export_confirmation import confirm_before_export, log_confirm_audit

    default_config = confirm_config or {
        'target_date': '2026-07-10',
        'org_scope': '未指定',
    }

    config = confirm_before_export(default_config=default_config)
    if config is None:
        print('用户取消导出')
        return None

    # confirm_before_export() 内部已调用 log_confirm_audit('export_confirm', ...)，
    # 此处不再重复记录确认审计（修复 #8）

    # 必填项二次验证（规范 28 v4.5 强制）
    # 确认 provenance 强制：必须带来源与真实取值（裸集合注册不再视为用户确认）。
    from confirmation_checklist import check_mandatory_gate
    _gate_passed, _unconfirmed = check_mandatory_gate()
    if not _gate_passed:
        print(f'\n❌ 导出被阻断：以下必填确认项未完成：{_unconfirmed}')
        log_confirm_audit('export_confirm', 'blocked_mandatory_incomplete', config)
        return None

    result_path = export_unified_excel(
        df_summary=df_summary,
        es_results=es_results,
        df_basic_raw=df_basic_raw,
        output_path=output_path,
        include_raw_sheets=include_raw_sheets,
        file_size_limit_mb=file_size_limit_mb,
        include_mysql_raw_sheet=include_mysql_raw_sheet,
        logger=logger,
        overview_config=config,                    # 规范33：概览生成
        overview_extra_info=overview_extra_info,    # 规范33：额外概览信息
        sort_config=sort_config,                   # 规范35：排序应用
        date_format_config=date_format_config,      # 规范34：日期格式化
        project_name=project_name,                  # 规范37/38：路径管理
    )

    log_confirm_audit(
        'export_complete', 'success', config,
        output_path=result_path
    )
    return result_path
