#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
data_extraction_utils - 13 项 MySQL 数据提取规范工具库

版本: v3.6
创建日期: 2026-06-26
最后更新: 2026-10-26（规范 30 统计日期分族：母产品/子产品存续规模各自独立成族）
修订历史:
  v3.6 (2026-10-26): 规范 30 STAT_DATE_FAMILIES 拆族——新增「母产品存续规模」「子产品存续规模」
                     两个独立族，原「存续规模」族加 exclude（母产品/子产品）。修复混合维度
                     导出中「子产品存续规模统计日期」被当作同族重复列静默删除的问题
                     （《存续规模导出底层逻辑》§6.5 要求母、子两套规模日期都输出）。
  v3.5 (2026-09-22): 修复 reorder_stat_date_columns（规范 30）——统计日期列在本表
                     无同族指标列时保持原列位（原实现错误置末），修复「货架统计日期」
                     在 APP 每日货架产品导出中被移到结果表最后一列的问题
  v3.4 (2026-09-17): 新增 normalize_missing_for_excel —— 落盘前缺失值序列化归一
                     （pd.NA -> None），修复 pandas 3.x 可空扩展类型导致 openpyxl
                     写盘抛 ValueError: Cannot convert <NA> to Excel 的缺陷
  v3.1 (2026-07-03): 删除无用的 import sys；修订历史补充说明
  v3.0 (2026-07-02): 切换统一路径模板 (kb_path)
  v2.0 (2026-07-01): 初版（13 项）
  v1.0 (2026-06-26): 12 项规范工具函数

提供 13 项数据提取规范的工具函数（v1.0 → v2.0 增加 1 项 = 规范 13: 子产品去重）：

  v1.0 的 12 项：
  1. 分段查询 sub_id（避免 IN 丢失）
  2. 每个分组取一条（main_flag 降序）
  3. 批量获取字典标签（dict_label）
  4. 布尔值转 是/否
  5. 存续子产品提取
  6. 合并时按 main_flag 降序取首条
  7. 所有 SQL 必须 valid=1
  8. IN 转 OR（分段查询内部用 OR 拼接）
  9. 字典关联返回中文
  10. 默认导出字段
  11. 字段补充说明
  12. 区分母/子产品层面

  v2.0 增加 1 项：
  13. **子产品去重**（按 product_code + sale_code）

依赖：mydb_module.py（用户已有）
使用：from data_extraction_utils import ...
"""

__version__ = '3.6.0'

import re
from typing import Any, Optional, Tuple

import pandas as pd

import kb_path  # 统一 sys.path 模板

# v3.3 新增：pandas 版本动态适配（DeepSeek 智能体兼容 pandas 3.0+）
# 历史代码 `df[col].dtype == 'object'` 在 pandas 3.0+ 失效（字符串列 dtype 改为 'str'）
from version_compat import is_string_like_dtype


# ============================================================
# 规范 7：布尔值显示
# ============================================================

def yes_no(v):
    """
    布尔值转 是/否

    Args:
        v: 原始值（0/1/None/NaN）
    Returns:
        '是' / '否' / None
    """
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    try:
        return '是' if int(v) == 1 else '否'
    except (TypeError, ValueError):
        return None


def convert_bool_columns(df):
    """
    自动识别 is_/has_ 开头字段，转为 是/否

    Args:
        df: 输入 DataFrame
    Returns:
        转换后的 DataFrame
    """
    bool_cols = [c for c in df.columns if c.startswith(('is_', 'has_'))]
    for col in bool_cols:
        df[col] = df[col].apply(yes_no)
    return df


# ============================================================
# 规范 9：sub_id 分段查询
# ============================================================

def query_by_sub_ids(db, table_name, sub_ids, batch_size=500,
                     extra_cols='*', where='', use_log=None):
    """
    分段查询 sub_id（避免 IN 丢失）

    Args:
        db: CMyDb 数据库连接
        table_name: 表名
        sub_ids: sub_id 列表
        batch_size: 每批查询数量（默认 500）
        extra_cols: 选择的列
        where: 额外 WHERE 条件
        use_log: 日志对象
    Returns:
        DataFrame: 查询结果
    """
    if not sub_ids:
        return pd.DataFrame()

    # 确保数据库连接
    db.connect_db()

    all_dfs = []
    sub_ids_list = [str(sid) for sid in sub_ids if sid]
    total_batches = (len(sub_ids_list) + batch_size - 1) // batch_size

    for i in range(0, len(sub_ids_list), batch_size):
        batch = sub_ids_list[i:i + batch_size]
        batch_num = i // batch_size + 1

        # 用 OR 拼接，不用 IN
        conditions = ' OR '.join([f"sub_id = '{sid}'" for sid in batch])

        # 确保数据库连接
        db.connect_db()

        sql = f"SELECT {extra_cols} FROM {table_name} WHERE ({conditions})"
        if where:
            sql += f" AND ({where})"

        if use_log:
            use_log.info(f'查询第 {batch_num}/{total_batches} 批，{len(batch)} 个 sub_id')

        result = db.read_data(sql)
        if result:
            all_dfs.append(pd.DataFrame(result))

    if all_dfs:
        df_result = pd.concat(all_dfs, ignore_index=True)
        if use_log:
            use_log.info(f'{table_name} 分段查询完成：{len(df_result)} 条记录')
        return df_result
    if use_log:
        use_log.info(f'{table_name} 分段查询完成：0 条记录')
    return pd.DataFrame()


def query_by_ids(db, table_name, ids, id_col, batch_size=500,
                 extra_cols='*', where='', use_log=None):
    """
    分段查询任意主键（通用版本）

    Args:
        db: CMyDb 数据库连接
        table_name: 表名
        ids: id 列表
        id_col: id 列名（如 'product_id', 'org_id'）
        batch_size: 每批查询数量
        extra_cols: 选择的列
        where: 额外 WHERE 条件
        use_log: 日志对象
    """
    if not ids:
        return pd.DataFrame()

    all_dfs = []
    ids_list = [str(i) for i in ids if i]
    total_batches = (len(ids_list) + batch_size - 1) // batch_size

    for i in range(0, len(ids_list), batch_size):
        batch = ids_list[i:i + batch_size]
        batch_num = i // batch_size + 1

        conditions = ' OR '.join([f"{id_col} = '{iid}'" for iid in batch])

        # 确保数据库连接
        db.connect_db()

        sql = f"SELECT {extra_cols} FROM {table_name} WHERE ({conditions})"
        if where:
            sql += f" AND ({where})"

        if use_log:
            use_log.info(f'查询第 {batch_num}/{total_batches} 批，{len(batch)} 个 {id_col}')

        result = db.read_data(sql)
        if result:
            all_dfs.append(pd.DataFrame(result))

    if all_dfs:
        df_result = pd.concat(all_dfs, ignore_index=True)
        if use_log:
            use_log.info(f'{table_name} 分段查询完成：{len(df_result)} 条记录')
        return df_result
    if use_log:
        use_log.info(f'{table_name} 分段查询完成：0 条记录')
    return pd.DataFrame()


# ============================================================
# 规范 2/3：每个分组取一条（main_flag / is_initial 降序）
# ============================================================

def query_one_per_group(db, table_name, group_by_cols, order_by_cols,
                        extra_cols='*', where='', use_log=None):
    """
    每个分组取一条（按指定列降序/升序）

    Args:
        db: CMyDb 数据库连接
        table_name: 表名
        group_by_cols: 分组列列表（如 ['product_code', 'sale_code']）
        order_by_cols: 排序列（带方向，如 ['main_flag DESC', 'sub_id ASC']）
        extra_cols: 选择的列
        where: 额外 WHERE 条件
        use_log: 日志对象
    Returns:
        DataFrame: 每组第一条
    """
    cols_str = ', '.join(extra_cols) if isinstance(extra_cols, list) else extra_cols
    order_str = ', '.join(order_by_cols)

    # 使用子查询实现每组第一条
    if isinstance(group_by_cols, list):
        partition_cols = ', '.join([f"t.{col}" for col in group_by_cols])
        group_str = ', '.join(group_by_cols)
    else:
        partition_cols = f"t.{group_by_cols}"
        group_str = group_by_cols

    # ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)
    partition_by = f"PARTITION BY {partition_cols}"
    order_by = f"ORDER BY {order_str}"

    # 确保数据库连接
    db.connect_db()

    sql = f"""
    SELECT {cols_str}
    FROM (
        SELECT {cols_str},
               ROW_NUMBER() OVER ({partition_by} {order_by}) AS rn
        FROM {table_name} t
        {('WHERE ' + where) if where else ''}
    ) ranked
    WHERE ranked.rn = 1
    """
    if use_log:
        use_log.info(f'分组取首条：{table_name}, 分组={group_by_cols}, 排序={order_by_cols}')

    result = db.read_data(sql)
    if result:
        return pd.DataFrame(result)
    return pd.DataFrame()


def get_main_sub_product(db, product_code, sale_code, use_log=None):
    """
    获取指定 product_code + sale_code 的主份额子产品（main_flag 降序）

    Args:
        db: CMyDb 数据库连接
        product_code: 母产品登记编码
        sale_code: 销售代码
        use_log: 日志对象
    Returns:
        单行 DataFrame
    """
    return query_one_per_group(
        db=db,
        table_name='lh_dc_wealth_sub_product',
        group_by_cols=['product_code', 'sale_code'],
        order_by_cols=['main_flag DESC', 'sub_id ASC'],
        extra_cols='*',
        where=f"product_code = '{product_code}' AND sale_code = '{sale_code}' AND valid = 1",
        use_log=use_log
    )


def dedupe_by_key(df, key_cols, sort_cols=[('main_flag', False), ('is_initial', False), ('sub_id', True)]):
    """
    按 key_cols 分组，保留按 sort_cols 排序后的第一条（规范 13）

    默认按 (product_code, sale_code) 分组，按 main_flag DESC, is_initial DESC, sub_id ASC 排序
    保留每组的第一条（主份额优先，其次初始份额，最后 sub_id 最小）
    （规范 47：母产品维度统一 main_flag DESC, is_initial DESC 取首条）

    Args:
        df: 输入 DataFrame
        key_cols: 分组列列表，如 ['product_code', 'sale_code']
        sort_cols: 排序列 [(col, ascending_bool), ...]
    Returns:
        去重后的 DataFrame
    """
    if df is None or df.empty:
        return df

    sort_by = [c[0] for c in sort_cols if c[0] in df.columns]
    ascending = [c[1] for c in sort_cols if c[0] in df.columns]

    if not sort_by:
        sort_by = ['sub_id']
        ascending = [True]

    df_sorted = df.sort_values(by=sort_by, ascending=ascending)
    df_dedup = df_sorted.drop_duplicates(subset=key_cols, keep='first').reset_index(drop=True)
    return df_dedup


# ============================================================
# 落盘前缺失值序列化归一（pandas 3.x 可空扩展类型兼容，v3.4 新增）
# ============================================================

def normalize_missing_for_excel(df, logger=None, context: str = ''):
    """把非浮点列的缺失值统一为 None，保证 openpyxl 可写（pandas 3.x 兼容）

    背景：
      openpyxl 的 ``Cell.value`` setter 只接受 None 与 ``float('nan')``（nan 内部转 None）。
      pandas 3.x 下可空扩展类型（Int64 / boolean / string 等）的缺失值是 ``pd.NA``，
      直接写盘会抛 ``ValueError: Cannot convert <NA> to Excel``。

    口径（与《导出空值填充规则规范》不冲突）：
      - 只统一"缺失"的**表示形式**（``pd.NA`` / ``np.nan`` -> None），**不填充任何业务值**；
      - ``float64`` / ``float32`` 列的 ``np.nan`` 原样保留（openpyxl 本就可写，行为不变）；
      - 数值 0、``--``、``2099-12-31`` 等非缺失值不受影响。

    Args:
        df: 待写盘的 DataFrame（None / 空时原样返回）
        logger: 可选日志对象
        context: 可选上下文标识（用于日志定位，如"数据底稿"）

    Returns:
        处理后的 DataFrame（缺失值已归一为 None）
    """
    if df is None or getattr(df, 'empty', True):
        return df

    fixed_cols = []
    pd_na_cols = []
    for col in df.columns:
        series = df[col]
        try:
            null_mask = series.isna()
        except (TypeError, ValueError):
            continue
        null_count = int(null_mask.sum())
        if null_count == 0:
            continue
        # np.nan 本就可写，浮点列保持原样
        if str(series.dtype) in ('float64', 'float32'):
            continue
        # 抽样识别 pd.NA（pandas 可空扩展类型缺失），用于日志留痕
        if not pd_na_cols:
            for val in series[null_mask].head(3):
                if val is pd.NA:
                    pd_na_cols.append(str(col))
                    break
        df[col] = series.astype(object).where(~null_mask, None)
        fixed_cols.append(f'{col}({null_count})')

    if logger and fixed_cols:
        _ctx = f'{context} ' if context else ''
        logger.info(f'{_ctx}缺失值序列化归一（-> None，仅改缺失表示、不填充业务值）: {fixed_cols}')
        if pd_na_cols:
            logger.info(f'{_ctx}其中检出 pandas 可空缺失值 pd.NA 的列: {pd_na_cols}')
    return df


# ============================================================
# 规范 30：统计日期列排序（统计日期列置于对应指标列之前）
# ============================================================

# 统计日期"族"注册表：同一底表派生的指标共享一个统计日期列
#   key:        族标识（用于匹配统计日期列名，取最长匹配）
#   date:       规范统计日期列名（同族仅保留一个）
#   indicators: 该族指标列的匹配关键词（统计日期列移动到首个命中指标列之前）
#   exclude:    统计日期列名的排除关键词（避免误并入本族）
STAT_DATE_FAMILIES = [
    {'key': '收益率', 'date': '收益率统计日期',
     'indicators': ['收益率'], 'exclude': ['展示', '货架', '到期', '兑付']},
    {'key': '最大回撤', 'date': '最大回撤统计日期',
     'indicators': ['最大回撤'], 'exclude': []},
    {'key': '波动率', 'date': '波动率统计日期',
     'indicators': ['波动率'], 'exclude': []},
    # 混合维度（母+子规模并列）各自独立成族：两套规模日期语义不同（可能不同日），
    # 若并入同一族会被规范 30 合并删除（《存续规模导出底层逻辑》§6.5 要求二者都输出）。
    {'key': '母产品存续规模', 'date': '母产品存续规模统计日期',
     'indicators': ['母产品存续规模'], 'exclude': []},
    {'key': '子产品存续规模', 'date': '子产品存续规模统计日期',
     'indicators': ['子产品存续规模'], 'exclude': []},
    {'key': '存续规模', 'date': '存续规模统计日期',
     'indicators': ['存续规模'], 'exclude': ['母产品', '子产品']},
    {'key': '净值', 'date': '净值统计日期',
     'indicators': ['单位净值', '累计净值'], 'exclude': ['收益率']},
    {'key': '货架', 'date': '货架统计日期',
     'indicators': ['货架'], 'exclude': []},
    {'key': '费率', 'date': '费率统计日期',
     'indicators': ['费率'], 'exclude': []},
    {'key': '底层资产', 'date': '底层资产统计日期',
     'indicators': ['资产占比'], 'exclude': []},
    {'key': '投资范围', 'date': '投资范围统计日期',
     'indicators': ['投资范围'], 'exclude': []},
]


def _assign_date_family(date_col):
    """为统计日期列匹配所属族（最长 key 匹配；受 exclude 约束）"""
    name = str(date_col)
    best = None
    for fam in STAT_DATE_FAMILIES:
        key = fam['key']
        if key not in name:
            continue
        if any(ex in name for ex in fam.get('exclude', [])):
            continue
        if best is None or len(key) > len(best['key']):
            best = fam
    return best


def reorder_stat_date_columns(df, logger=None):
    """规范 30：把所有统计日期列移动到对应指标列之前；同一底表的统计日期只保留一个。

    规则：
      1. 同一底表（同族）的多个统计日期列只保留一个（优先规范列名，其次首个）；
      2. 每个统计日期列移动到其对应指标列之前（如 收益率统计日期 → 各收益率指标之前）；
         本表无同族指标列时**保持原列位**（不移动、不置末）；
      3. 未纳入注册族的统计日期列，按其列名去掉"统计日期"后的词干就近前移；
         同样，无匹配指标列时保持原列位。

    参数:
      df: 数据底稿 / 主汇总表 DataFrame
      logger: 可选日志对象
    返回:
      重新排列（并去重统计日期列）后的 DataFrame
    """
    if df is None or getattr(df, 'empty', True):
        return df
    cols = list(df.columns)
    stat_date_cols = [c for c in cols if isinstance(c, str) and '统计日期' in c]
    if not stat_date_cols:
        return df

    # 1) 同一底表（同族）的统计日期列只保留一个
    drop_cols = []
    family_date = {}  # 族 key -> 保留的统计日期列名
    for fam in STAT_DATE_FAMILIES:
        members = [c for c in stat_date_cols if _assign_date_family(c) is fam]
        if not members:
            continue
        keep = fam['date'] if fam['date'] in members else members[0]
        family_date[fam['key']] = keep
        for c in members:
            if c != keep:
                drop_cols.append(c)

    work = df.drop(columns=drop_cols) if drop_cols else df
    if drop_cols and logger:
        try:
            logger.info(f'规范 30：同一底表统计日期列合并，移除 {drop_cols}')
        except Exception:
            pass

    # 2) 逐个统计日期列移动到对应指标列之前
    ordered = list(work.columns)

    def _move_before(date_col, indicators):
        if date_col not in ordered:
            return
        orig_idx = ordered.index(date_col)
        ordered.remove(date_col)
        target = None
        for i, c in enumerate(ordered):
            if any(kw in str(c) for kw in indicators):
                target = i
                break
        if target is None:
            # 无对应指标列：保持原列位（不移动）。
            # 修复（2026-09-22）：原实现会将该列 append 到末尾，导致「货架统计日期」
            # 等"本表无同族指标列"的统计日期被错误移到结果表最后（如货架每日产品导出），
            # 违反货架字段顺序规范（货架统计日期应位于 销售渠道 与 代销机构销售代码 之间）。
            ordered.insert(orig_idx, date_col)
        else:
            ordered.insert(target, date_col)

    for fam in STAT_DATE_FAMILIES:
        keep = family_date.get(fam['key'])
        if keep:
            _move_before(keep, fam['indicators'])

    # 3) 未纳入注册族的统计日期列：按词干就近前移
    known = set(family_date.values())
    for c in [x for x in ordered if isinstance(x, str) and '统计日期' in x]:
        if c in known:
            continue
        stem = str(c).replace('统计日期', '').strip()
        if stem:
            _move_before(c, [stem])

    if logger:
        try:
            logger.info(f'规范 30：统计日期列排序后 列顺序 = {ordered}')
        except Exception:
            pass
    return work[ordered]


def apply_yes_no_columns(df, columns):
    """
    将指定列转为 是/否（规范 7）

    Args:
        df: 输入 DataFrame
        columns: 要转换的列名列表
    Returns:
        转换后的 DataFrame（添加 {col}_label 列）
    """
    for col in columns:
        if col in df.columns:
            df[f'{col}_label'] = df[col].apply(yes_no)
    return df


def apply_dict_labels_robust(df, db, dict_mappings, use_log=None):
    """
    更健壮的字典翻译（增强版 apply_dict_labels_batch）

    Args:
        df: 输入 DataFrame
        db: CMyDb 连接
        dict_mappings: [(source_col, dict_type), ...]
        use_log: 日志对象
    Returns:
        添加了 _label 列的 DataFrame
    """
    for source_col, dict_type in dict_mappings:
        if source_col not in df.columns:
            if use_log:
                use_log.warn(f'列 {source_col} 不在 DataFrame 中，跳过')
            continue
        df = apply_dict_labels(df, db, dict_type, source_col, use_log=use_log)
    return df


def get_active_sub_products_with_init(db, org_ids, target_date, use_log=None):
    """
    获取指定日期的存续子产品（包含 is_initial 和 main_flag）

    与 get_active_sub_products 相同，但确保 SELECT 包含：
    - is_initial (首期产品标记)
    - main_flag (主份额标记)

    Args:
        db: CMyDb 数据库连接
        org_ids: 发行机构 id 列表
        target_date: 存续判断日期
        use_log: 日志对象
    Returns:
        DataFrame
    """
    if not org_ids:
        return pd.DataFrame()
    # 确保数据库连接
    db.connect_db()

    org_ids_str = ','.join([str(oid) for oid in org_ids])

    sql = f"""
    SELECT
        s.sub_id,
        s.sub_product_name,
        s.sale_code,
        s.product_id,
        s.product_code,
        s.internal_rating,
        s.product_revenue_type,
        s.actual_start_date,
        s.actual_end_date,
        s.min_holding_period,
        s.is_fixed_term,
        s.org_id,
        s.main_flag,
        s.is_initial,
        s.valid
    FROM lh_dc_wealth_sub_product s
    WHERE s.valid = 1
      AND s.org_id IN ({org_ids_str})
      AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
      AND s.actual_start_date <= '{target_date}'
      AND (s.actual_end_date IS NULL OR s.actual_end_date > '{target_date}')
    ORDER BY s.org_id, s.product_code, s.sale_code, s.main_flag DESC, s.is_initial DESC, s.sub_id ASC
    """
    if use_log:
        use_log.info(f'查询存续子产品（含 is_initial/main_flag）：target_date={target_date}')

    result = db.read_data(sql)
    if result:
        return pd.DataFrame(result)
    return pd.DataFrame()


# ============================================================
# 规范 6：字典关联（dict_label）
# ============================================================

def get_dict_labels(db, dict_type, dict_values=None, use_log=None):
    """
    批量获取字典标签（dict_label）

    Args:
        db: CMyDb 数据库连接
        dict_type: 字典类型
        dict_values: 字典值列表（None=取所有）
        use_log: 日志对象
    Returns:
        dict: {dict_value: dict_label}
    """
    if dict_values:
        values_str = "','".join([str(v) for v in dict_values])
        where = f"dict_type = '{dict_type}' AND valid = 1 AND dict_value IN ('{values_str}')"
    else:
        where = f"dict_type = '{dict_type}' AND valid = 1"

    # 确保数据库连接
    db.connect_db()

    sql = f"SELECT dict_value, dict_label FROM lh_dc_wealth_constant_dict WHERE {where}"

    result = db.read_data(sql)
    if not result:
        return {}

    return {row['dict_value']: row['dict_label'] for row in result}


def apply_dict_labels(df, db, dict_type, source_col, target_col=None, use_log=None):
    """
    给 DataFrame 的某列添加字典翻译列

    Args:
        df: 输入 DataFrame
        db: CMyDb 连接
        dict_type: 字典类型
        source_col: 源列名（数字）
        target_col: 目标列名（中文），默认 {source_col}_label
        use_log: 日志对象
    Returns:
        添加了翻译列的 DataFrame
    """
    if target_col is None:
        target_col = f'{source_col}_label'

    # 获取唯一值（统一转为 str）
    # 关键：处理 tinyint 读为 float 的情况（如 2.0 → 2）
    unique_values_raw = df[source_col].dropna().astype(str).unique().tolist()
    if not unique_values_raw:
        df[target_col] = None
        return df

    # 关键修复：去重时同时保留 '2.0' 和 '2'，让字典查询都能命中
    clean_values = set()
    for v in unique_values_raw:
        clean_values.add(v)
        if v.endswith('.0'):
            clean_values.add(v[:-2])  # 去掉 .0

    # 批量查询字典
    label_map = get_dict_labels(db, dict_type, list(clean_values), use_log)

    # 关键修复：构建兼容的 label_map，'2.0' 和 '2' 都映射到同一标签
    new_label_map = {}
    for k, v in label_map.items():
        new_label_map[k] = v
        new_label_map[f'{k}.0'] = v

    # 映射：源列值（可能是 '2.0' 或 '2'）都能匹配
    df[target_col] = df[source_col].astype(str).map(new_label_map)
    return df


def apply_dict_labels_batch(df, db, dict_mappings, use_log=None):
    """
    批量添加多个字典翻译列

    Args:
        df: 输入 DataFrame
        db: CMyDb 连接
        dict_mappings: [(source_col, dict_type), ...]
        use_log: 日志对象
    Returns:
        添加了多列的 DataFrame
    """
    if use_log:
        use_log.info(f'批量字典翻译开始：{len(dict_mappings)} 个字段')
    for source_col, dict_type in dict_mappings:
        df = apply_dict_labels(df, db, dict_type, source_col, use_log=use_log)
    if use_log:
        use_log.info(f'批量字典翻译完成：{len(dict_mappings)} 个字段')
    return df


def apply_field_value_labels(df, db, source_col, dict_type=None, local_map=None,
                             target_col=None, use_log=None):
    """统一字段值转换入口（字典表优先，本地映射补充未命中的值）

    集中管理所有字段值转换：
      1. 若 dict_type 不为 None，先查 lh_dc_wealth_constant_dict 字典表
      2. 字典表未命中的值（NaN），用 local_map 本地映射补充
      3. 若 dict_type 为 None，直接使用 local_map
      4. 若两者都无，target_col 保持 None

    Args:
        df: 输入 DataFrame
        db: CMyDb 连接（dict_type 不为 None 时需要）
        source_col: 源列名
        dict_type: 字典类型（如 'raising_type'），可为 None
        local_map: 本地映射字典 {'原始值': '中文标签'}，可为 None
        target_col: 目标列名（None 则生成 {source_col}_label）
        use_log: 日志对象

    Returns:
        添加了目标列的 DataFrame
    """
    if target_col is None:
        target_col = f'{source_col}_label'

    if source_col not in df.columns:
        df[target_col] = None
        return df

    # 构建本地兼容映射（同时包含 '2' 和 '2.0' 两种形式）
    def _build_local_map(raw_map):
        new_map = {}
        for k, v in raw_map.items():
            new_map[k] = v
            new_map[f'{k}.0'] = v
        return new_map

    # 步骤1：尝试字典表
    if dict_type and db is not None:
        df = apply_dict_labels(df, db, dict_type, source_col,
                               target_col=target_col, use_log=use_log)
        # 步骤2：用本地映射补充字典表未命中的值（NaN）
        if local_map:
            local_compat = _build_local_map(local_map)
            mask_nan = df[target_col].isna()
            if mask_nan.any():
                df.loc[mask_nan, target_col] = df.loc[mask_nan, source_col].astype(str).map(local_compat)
                if use_log:
                    filled = mask_nan.sum() - df.loc[mask_nan, target_col].isna().sum()
                    if filled > 0:
                        use_log.info(f'字段 {source_col} 本地映射补充 {filled} 条（字典表未命中）')
    elif local_map:
        # dict_type 为 None，直接使用本地映射
        local_compat = _build_local_map(local_map)
        df[target_col] = df[source_col].astype(str).map(local_compat)
        if use_log:
            use_log.info(f'字段 {source_col} 使用本地映射表转换（未指定字典表）')

    return df


# ============================================================
# 业务函数：存续子产品
# ============================================================

def get_active_sub_products(db, org_ids, target_date, use_log=None):
    """
    获取指定日期的存续子产品（封装的业务函数）

    Args:
        db: CMyDb 数据库连接
        org_ids: 发行机构 id 列表
        target_date: 存续判断日期（'YYYY-MM-DD'）
        use_log: 日志对象
    Returns:
        DataFrame: 存续子产品（含 main_flag 排序）
    """
    if not org_ids:
        return pd.DataFrame()
    # 确保数据库连接
    db.connect_db()

    org_ids_str = ','.join([str(oid) for oid in org_ids])

    # 确保数据库连接
    db.connect_db()

    sql = f"""
    SELECT
        s.sub_id,
        s.sub_product_name,
        s.sale_code,
        s.product_id,
        s.product_code,
        s.internal_rating,
        s.product_revenue_type,
        s.actual_start_date,
        s.actual_end_date,
        s.min_holding_period,
        s.is_fixed_term,
        s.org_id,
        s.main_flag,
        s.is_initial,
        s.valid
    FROM lh_dc_wealth_sub_product s
    WHERE s.valid = 1
      AND s.org_id IN ({org_ids_str})
      AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
      AND s.actual_start_date <= '{target_date}'
      AND (s.actual_end_date IS NULL OR s.actual_end_date > '{target_date}')
    ORDER BY s.org_id, s.product_code, s.sale_code, s.main_flag DESC, s.is_initial DESC, s.sub_id ASC
    """
    if use_log:
        use_log.info(f'查询存续子产品：target_date={target_date}, 机构数={len(org_ids)}')

    result = db.read_data(sql)
    if result:
        return pd.DataFrame(result)
    return pd.DataFrame()


def get_active_mother_products(db, product_ids, target_date, use_log=None):
    """
    获取指定日期的存续母产品

    Args:
        db: CMyDb 数据库连接
        product_ids: 母产品 id 列表
        target_date: 存续判断日期
        use_log: 日志对象
    Returns:
        DataFrame
    """
    if not product_ids:
        return pd.DataFrame()

    product_ids_str = "','".join([str(pid) for pid in product_ids])

    # 确保数据库连接
    db.connect_db()

    sql = f"""
    SELECT
        p.product_id,
        p.product_code,
        p.product_name,
        p.raising_type,
        p.raising_currency,
        p.is_net_worth_type,
        p.is_qdii,
        p.is_multi_share,
        p.is_fixed_term,
        p.actual_start_date,
        p.actual_end_date,
        p.min_holding_period,
        p.org_id,
        p.is_initial,
        p.valid
    FROM lh_dc_wealth_product p
    WHERE p.valid = 1
      AND p.product_id IN ('{product_ids_str}')
      AND p.actual_start_date <= '{target_date}'
      AND (p.actual_end_date IS NULL OR p.actual_end_date > '{target_date}')
    ORDER BY p.is_initial DESC, p.product_id
    """
    if use_log:
        use_log.info(f'查询存续母产品：{len(product_ids)} 个')

    result = db.read_data(sql)
    if result:
        return pd.DataFrame(result)
    return pd.DataFrame()


# ============================================================
# 规范 2：合并时按 main_flag 降序取首条
# ============================================================

def keep_one_per_main_flag(df, group_cols=['product_code', 'sale_code'],
                           sort_cols=[('main_flag', False), ('sub_id', True)]):
    """
    DataFrame 按 main_flag 降序取首条（每个分组保留一行）

    Args:
        df: 输入 DataFrame
        group_cols: 分组列
        sort_cols: 排序列 [(col, ascending_bool), ...]
    Returns:
        保留首条后的 DataFrame
    """
    df_sorted = df.sort_values(
        by=[c[0] for c in sort_cols],
        ascending=[c[1] for c in sort_cols]
    )
    return df_sorted.drop_duplicates(subset=group_cols, keep='first').reset_index(drop=True)


def dedupe_sub_product_by_main_flag(df, logger=None, task_category=None, extra_dedup_keys=None,
                                     product_dimension='sub', is_final_dedup=False,
                                     history_mode=False):
    """v2.1.23 新增：子产品维度通用去重（方案 A 统一入口）

    按 (登记编码, 发行机构销售代码) 去重，保留 main_flag=1 的主份额记录。
    支持中英文列名自动适配，缺列时自动降级。

    两层业务唯一键（2026-09-24 用户澄清；权威释义见《基础常识定期更新文档》§9.1.1）：
      - 母产品维度（product_dimension='product'）：唯一键 = 登记编码（product_code）。
      - 份额维度（product_dimension='sub'）：唯一键 = 登记编码 + 发行机构销售代码
        （product_code + sale_code）；同一份额键下按 main_flag 倒序取第一条（规范 2）。
        ⚠️ 同一 (product_code, sale_code) 在库中并不唯一（可含多条 sub_id，如按销售对象
        拆分的个人/机构子份额），故须本函数取代表记录。

    本函数是 task_router 各适配器的统一去重入口，确保所有业务主题
    在导出前都执行子产品维度去重，避免同一产品
    出现 main_flag=0/1 两条重复记录。

    去重原则（规范 13 v2.1.24 修订）：
      - 母产品维度（product_dimension='product'）：按 (登记编码) 去重
      - 子产品维度（product_dimension='sub'）：按 (登记编码, 发行机构销售代码) + extra_dedup_keys 去重
      - 按 子产品主标识 DESC 排序（main_flag=1 优先）
      - 每组保留第一条（即主份额记录）
      - 申赎情况：
        - 中间查询阶段（is_final_dedup=False）：跳过去重（每个 sub_id 都是独立事件）
        - 最终拼接后（is_final_dedup=True）：执行去重（避免最终结果重复）
      - 底层资产等明细类主题通过 extra_dedup_keys 保留每条明细

    Args:
        df: 输入 DataFrame（可能含中文字段名或英文字段名）
        logger: 日志对象（可选）
        task_category: 任务分类
        extra_dedup_keys: 额外的去重键列表（如 ['底层资产序号']），
            用于明细类主题（每个产品有多条明细记录的场景）
        product_dimension: 产品维度（'sub' 子产品 / 'product' 母产品）
            - 'product'：仅按登记编码去重（每母产品取一条）
            - 'sub'：按登记编码+发行机构销售代码去重（默认）
        is_final_dedup: 是否为最终去重（仅对申赎情况生效）
            - False（默认）：申赎情况跳过去重（中间查询阶段）
            - True：申赎情况执行去重（最终拼接后）

    Returns:
        去重后的 DataFrame
    """
    if df is None or df.empty:
        return df

    # 申赎情况特殊处理：
    #   - 中间查询阶段（is_final_dedup=False）：跳过去重（每个 sub_id 都是独立事件）
    #   - 最终拼接后（is_final_dedup=True）：执行去重（避免最终结果重复）
    if task_category == '申赎情况' and not is_final_dedup:
        if logger:
            logger.info(f'  dedupe_sub_product: 申赎情况中间阶段跳过去重（is_final_dedup=False）')
        return df

    # 中英文列名映射（优先中文，降级英文）
    code_col_candidates = ['登记编码', 'product_code']
    sale_col_candidates = ['发行机构销售代码', 'sale_code']
    main_flag_col_candidates = ['子产品主标识', 'main_flag']

    # 查找实际存在的列名
    def _find_col(candidates):
        for c in candidates:
            if c in df.columns:
                return c
        return None

    code_col = _find_col(code_col_candidates)

    # 净值数据区间模式（history_mode=True）下，去重键必须包含"净值日期"
    #   根因：区间场景下每个子产品每天的净值都需要保留
    #        原代码去重键=(登记编码, 发行机构销售代码) 会把多日期合并为 1 条
    #   修复：当 history_mode=True 且 DataFrame 含"净值日期"列时，
    #        把它加入 extra_dedup_keys（如果尚未包含）
    if task_category == '净值数据' and history_mode:
        date_col = _find_col(['净值日期', 'net_worth_date'])
        if date_col and (not extra_dedup_keys or date_col not in extra_dedup_keys):
            if extra_dedup_keys is None:
                extra_dedup_keys = []
            extra_dedup_keys = list(extra_dedup_keys) + [date_col]
            if logger:
                logger.info(f'  dedupe_sub_product: 净值数据区间模式，加入"净值日期"作为额外去重键（{date_col}）')
    sale_col = _find_col(sale_col_candidates)
    main_flag_col = _find_col(main_flag_col_candidates)

    # 检查必要列是否存在
    if not code_col:
        if logger:
            logger.warn(f'  dedupe_sub_product: 缺少登记编码/product_code 列，跳过去重')
        return df

    # 构建去重键列表
    # v2.1.24 修订：母产品维度仅按登记编码去重，不按发行机构销售代码
    dedup_keys = [code_col]
    if product_dimension != 'product' and sale_col:
        # 子产品维度：加入发行机构销售代码
        dedup_keys.append(sale_col)

    # v2.1.23 新增：额外去重键（如底层资产序号）
    if extra_dedup_keys:
        for key in extra_dedup_keys:
            # 支持中文和英文列名
            actual_key = _find_col([key, key]) if isinstance(key, str) else None
            if actual_key and actual_key not in dedup_keys:
                dedup_keys.append(actual_key)

    # 检查是否实际有重复
    before_count = len(df)
    dup_count = df.duplicated(subset=dedup_keys).sum()

    if dup_count == 0:
        if logger:
            logger.info(f'  dedupe_sub_product: 无重复记录（{before_count} 行），跳过去重')
        return df

    # 按 main_flag DESC 排序后去重
    if main_flag_col:
        # 将 main_flag 转为数值类型进行排序（可能是中文"是/否"或数字 0/1）
        # v3.3 修复：使用 is_string_like_dtype 替代 dtype == 'object'，兼容 pandas 3.0+（dtype='str'）
        df_temp = df.copy()
        if is_string_like_dtype(df_temp[main_flag_col]):
            # 中文"是/否"场景：是=1, 否=0
            df_temp['_main_flag_sort'] = df_temp[main_flag_col].map({'是': 1, '否': 0}).fillna(0)
        else:
            df_temp['_main_flag_sort'] = pd.to_numeric(df_temp[main_flag_col], errors='coerce').fillna(0)
        # v2.1.24 修订：增加 sub_id 作为次要排序键（ASC），与 dedupe_by_key 保持一致
        sub_id_col = _find_col(['子产品ID', 'sub_id'])
        if sub_id_col:
            df_temp['_sub_id_sort'] = df_temp[sub_id_col].astype(str)
            df_temp = df_temp.sort_values(by=['_main_flag_sort', '_sub_id_sort'], ascending=[False, True])
            df_temp = df_temp.drop_duplicates(subset=dedup_keys, keep='first')
            df_temp = df_temp.drop(columns=['_main_flag_sort', '_sub_id_sort']).reset_index(drop=True)
        else:
            df_temp = df_temp.sort_values(by='_main_flag_sort', ascending=False)
            df_temp = df_temp.drop_duplicates(subset=dedup_keys, keep='first')
            df_temp = df_temp.drop(columns=['_main_flag_sort']).reset_index(drop=True)
        df = df_temp
    else:
        # 无 main_flag 列，直接去重（保留第一条）
        df = df.drop_duplicates(subset=dedup_keys, keep='first').reset_index(drop=True)

    after_count = len(df)
    if logger:
        stage_label = '最终' if (task_category == '申赎情况' and is_final_dedup) else ''
        logger.info(
            f'  dedupe_sub_product{stage_label}: {before_count} -> {after_count} '
            f'(去除 {before_count - after_count} 条重复，键={dedup_keys}, 维度={product_dimension})'
        )

    # v3.3 修复（Minimax 问题4）：同 main_flag=0 多记录告警
    #   当同一去重键组合下存在多条 main_flag=0 记录时，去重函数仅按 sub_id 排序保留首条，
    #   其余被丢弃。这些被丢弃的记录可能是不同 sub_id 的独立子产品（如现金管理类多份额），
    #   需告警提示调用方复核去重键是否需扩展 sub_id。
    if main_flag_col and after_count < before_count:
        try:
            _pre_dedup = df_temp if 'df_temp' in dir() else None
            if _pre_dedup is not None and main_flag_col in _pre_dedup.columns:
                _flag_series = _pre_dedup[main_flag_col]
                if is_string_like_dtype(_flag_series):
                    _zero_mask = _flag_series.astype(str).isin(['否', '0'])
                else:
                    _zero_mask = pd.to_numeric(_flag_series, errors='coerce').fillna(-1) == 0
                _dup_keys_check = [k for k in dedup_keys if k in _pre_dedup.columns]
                if _dup_keys_check:
                    _zero_dups = _pre_dedup[_zero_mask].duplicated(
                        subset=_dup_keys_check, keep=False
                    )
                    _zero_dup_count = int(_zero_dups.sum())
                    if _zero_dup_count > 0 and logger:
                        logger.warn(
                            f'  dedupe_sub_product 告警：发现 {_zero_dup_count} 条同 main_flag=0 的'
                            f'重复记录（去重键={_dup_keys_check}），这些记录可能为不同 sub_id 的'
                            f'独立子产品，请复核去重键是否需扩展 sub_id'
                        )
        except Exception:
            pass

    return df


# ============================================================
# 工具：获取机构列表
# ============================================================

def get_org_by_bank_classification(db, bank_classification, use_log=None):
    """
    按 bank_classification 获取机构列表

    Args:
        db: CMyDb 数据库连接
        bank_classification: 银行分类（2=股份行理财子 等）
        use_log: 日志对象
    Returns:
        DataFrame
    """
    # 确保数据库连接
    db.connect_db()

    # 确保数据库连接
    db.connect_db()

    sql = f"""
    SELECT id AS org_id, org_name, org_abbreviation, bank_classification
    FROM lh_dc_wealth_org
    WHERE bank_classification = {bank_classification}
      AND valid = 1
    ORDER BY id
    """
    result = db.read_data(sql)
    if result:
        return pd.DataFrame(result)
    return pd.DataFrame()


# ============================================================
# 字典批量预加载
# ============================================================

def preload_dicts(db, dict_types, use_log=None):
    """
    预加载多个字典（用于大数据量时避免重复查询）

    Args:
        db: CMyDb 数据库连接
        dict_types: 字典类型列表 ['raising_type', 'internal_rating', ...]
        use_log: 日志对象
    Returns:
        dict: {dict_type: {dict_value: dict_label}}
    """
    if not dict_types:
        return {}

    types_str = "','".join(dict_types)
    # 确保数据库连接
    db.connect_db()

    sql = f"""
    SELECT dict_type, dict_value, dict_label
    FROM lh_dc_wealth_constant_dict
    WHERE dict_type IN ('{types_str}')
      AND valid = 1
    """
    result = db.read_data(sql)
    if not result:
        return {}

    result_map = {}
    for row in result:
        dt = row['dict_type']
        if dt not in result_map:
            result_map[dt] = {}
        result_map[dt][row['dict_value']] = row['dict_label']

    if use_log:
        use_log.info(f'预加载 {len(result_map)} 个字典：{list(result_map.keys())}')

    return result_map


def apply_preloaded_dicts(df, dict_map, mappings):
    """
    使用预加载的字典批量翻译

    Args:
        df: 输入 DataFrame
        dict_map: 预加载的 {dict_type: {value: label}}
        mappings: [(source_col, dict_type), ...]
    Returns:
        翻译后的 DataFrame
    """
    for source_col, dict_type in mappings:
        if dict_type in dict_map and source_col in df.columns:
            target_col = f'{source_col}_label'
            # 关键修复：兼容 '2.0' 和 '2'
            new_label_map = {}
            for k, v in dict_map[dict_type].items():
                new_label_map[k] = v
                new_label_map[f'{k}.0'] = v
            df[target_col] = df[source_col].astype(str).map(new_label_map)
    return df


def compute_rate_total(df, fee_cols=None, target_col='费率总计(%)'):
    """
    计算费率总计（销售费+托管费+固定管理费+申购费+赎回费+其他费用）

    规范（禁止空值填充）：
      - 缺失的费率列保持为 NaN，不填充为 0
      - 缺失字段创建为全 NaN 列（而非全 0 列）
      - sum(axis=1) 自动跳过 NaN，仅当所有列都为 NaN 时结果才为 NaN
      - 这样保留"数据缺失"与"费率为 0"的语义区分

    Args:
        df: 输入 DataFrame
        fee_cols: 费率列名列表（默认 6 项）
        target_col: 目标列名
    Returns:
        添加了费率总计列的 DataFrame
    """
    if fee_cols is None:
        fee_cols = [
            'sales_fee', 'custody_fee', 'fixed_management_fee',
            'subscription_fee', 'redemption_fee', 'other_fee'
        ]

    # 规范（禁止空值填充）：缺失列创建为全 NaN，而非全 0
    for col in fee_cols:
        if col not in df.columns:
            df[col] = pd.Series(dtype=float, index=df.index)  # 全 NaN
        # 转 numeric 但不 fillna：保持 NaN 表示"数据缺失"
        df[col] = pd.to_numeric(df[col], errors='coerce')

    # 计算费率总计：sum(axis=1, min_count=1) 至少有 1 个非空才计算，否则为 NaN
    # 这样避免"全 NaN 行被算成 0"的隐性填充
    df[target_col] = df[fee_cols].sum(axis=1, min_count=1)
    return df


# ============================================================
# 规范：展示收益率提取（基于 mydb_module.extract_numbers）
# ============================================================

try:
    from mydb_module import extract_numbers as _extract_numbers
except (ImportError, AttributeError):
    def _extract_numbers(s, return_first=True):
        """extract_numbers 的 fallback 实现（当 mydb_module 不可用时）

        基于 r'[-+]?\d+\.?\d*' 正则表达式提取数值，行为与
        mydb_module.extract_numbers 保持一致：
          - 含运算符 +×÷＋*x 时返回 None（负号不算）
          - 支持全角字符转换
          - return_first=True 返回第一个数值
          - return_first=False 返回第二个数值（无第二个时返回第一个）

        与原函数的差异：使用更简单的正则边界判断，但对于展示收益率
        字段的常见格式（'3.5%' / '3.5%~4.0%' / '2%-3%' 等）行为一致。
        """
        if not isinstance(s, str):
            s = '' if s is None else str(s)
        # 含运算符返回 None（与原函数一致，负号不算运算符）
        if re.search(r'[+×÷＋*x]', s) is not None:
            return None
        # 全角字符转换
        s = s.translate(str.maketrans('０１２３４５６７８９．％', '0123456789.%'))
        # 处理范围分隔符：将数字/百分号后的 - _ ~ 替换为空格
        # 避免 '2%-3%' 中的 - 被误识别为 3 的负号
        normalized = re.sub(r'(?<=[\d%])[-_~](?=[+-]?\d)', ' ', s)
        # 提取所有数值
        matches = re.findall(r'[-+]?\d+\.?\d*', normalized)
        numbers = []
        for m in matches:
            if m in ('', '+', '-'):
                continue
            try:
                numbers.append(float(m))
            except ValueError:
                continue
        if not numbers:
            return None
        if return_first:
            return numbers[0]
        return numbers[1] if len(numbers) > 1 else numbers[0]


def extract_yield_range(shelf_yield: Any) -> Tuple[Optional[float], Optional[float]]:
    """从展示收益率字符串提取下限和上限数值

    基于 mydb_module.extract_numbers 函数，统一处理两类 APP 货架数据表
    (lh_dc_wealth_app_daily_product_data / lh_dc_wealth_app_shelf_label_data)
    的 shelf_yield 字段。

    降级处理机制：
        当无法提取展示收益率上限时（上限为 None 或与下限相同，即单值场景），
        上限自动与下限保持一致（哪怕都是空值）。这样保证返回的上下限语义
        对称，避免下游因上限为 None 而需额外判空。

    Args:
        shelf_yield: 展示收益率字符串，如 '3.5%' / '3.5%~4.0%' / '业绩比较基准 3.5%'

    Returns:
        Tuple[Optional[float], Optional[float]]: (展示收益率下限, 展示收益率上限)
        - 单值 '3.5%' -> (3.5, 3.5)    上限降级为下限
        - 区间 '3.5%~4.0%' -> (3.5, 4.0)  正常区间不变
        - 空值/None/无法解析 -> (None, None)  下限为 None 时上限也为 None
    """
    # 处理 None / NaN / 空字符串
    if shelf_yield is None:
        return (None, None)
    try:
        if pd.isna(shelf_yield):
            return (None, None)
    except (TypeError, ValueError):
        pass
    s = str(shelf_yield).strip()
    if not s:
        return (None, None)

    # 调用 extract_numbers 获取下限和上限
    lower = _extract_numbers(s, return_first=True)
    upper = _extract_numbers(s, return_first=False)

    # 降级处理：上限提取失败（None）或与下限相同（单值场景）时，
    # 上限自动与下限保持一致；下限为 None 时上限也为 None
    if upper is None or upper == lower:
        return (lower, lower)
    return (lower, upper)


def extract_yield_value(shelf_yield: Any, strategy: str = 'lower') -> Optional[float]:
    """从展示收益率提取代表值

    Args:
        shelf_yield: 展示收益率字符串
        strategy: 'lower'=取下限, 'upper'=取上限, 'mean'=取均值

    Returns:
        float 或 None
    """
    lower, upper = extract_yield_range(shelf_yield)
    if strategy == 'lower':
        return lower
    elif strategy == 'upper':
        return upper
    elif strategy == 'mean':
        if lower is None:
            return None
        if upper is None:
            return lower
        return (lower + upper) / 2
    return lower  # 未知 strategy 默认返回下限


def app_return_type_rank(x):
    """根据展示收益率类型分类

    将 APP 货架数据的展示收益率类型（shelf_yield_type）按规则归类为：
    - "收益"：含"年化"/"收益"/"涨跌幅"/"涨幅"/"基准"等关键词
    - "净值"：含"净值"
    - "其他"：不匹配以上任何关键词
    - "空值"：None/NaN/空字符串

    Args:
        x: 展示收益率类型字符串

    Returns:
        str: "收益" / "净值" / "其他" / "空值"
    """
    if x is None:
        return '空值'
    try:
        if pd.isna(x):
            return '空值'
    except (TypeError, ValueError):
        pass
    s = str(x).strip()
    if not s or s.lower() in ('nan', 'none', 'null'):
        return '空值'
    if '年化' in s or '收益' in s or '涨跌幅' in s or '涨幅' in s or '基准' in s:
        return '收益'
    if '净值' in s:
        return '净值'
    return '其他'


# ============================================================
# 演示
# ============================================================

if __name__ == '__main__':
    print('=' * 60)
    print('data_extraction_utils - 工具库')
    print('=' * 60)
    print('提供的函数：')
    print('  1. yes_no(v) - 布尔转是/否')
    print('  2. convert_bool_columns(df) - 自动转换 is_/has_ 字段')
    print('  3. query_by_sub_ids(db, table, sub_ids) - 分段查询')
    print('  4. query_by_ids(db, table, ids, id_col) - 通用分段查询')
    print('  5. query_one_per_group(db, ...) - 分组取首条')
    print('  6. get_main_sub_product(db, code, sale_code) - 主份额子产品')
    print('  7. get_dict_labels(db, type) - 字典标签')
    print('  8. apply_dict_labels(df, db, type, col) - 应用翻译')
    print('  9. apply_dict_labels_batch(df, db, mappings) - 批量翻译')
    print(' 10. get_active_sub_products(db, org_ids, date) - 存续子产品')
    print(' 11. get_active_mother_products(db, product_ids, date) - 存续母产品')
    print(' 12. keep_one_per_main_flag(df) - 合并取首条')
    print(' 13. get_org_by_bank_classification(db, code) - 机构查询')
    print(' 14. preload_dicts(db, types) - 字典预加载')
    print(' 15. apply_preloaded_dicts(df, map, mappings) - 应用预加载')
    print()
    print('使用方式：')
    print('  from data_extraction_utils import query_by_sub_ids, get_dict_labels')
