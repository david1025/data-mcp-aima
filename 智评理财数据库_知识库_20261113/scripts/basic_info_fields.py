#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
basic_info_fields - 基础产品信息字段定义模块（v1.0.0）

版本: v1.6.0
创建日期: 2026-07-27
最后更新: 2026-09-17（可选附加派生字段「母产品实际结束日期」`PROD_ACTUAL_END_DATE_FIELD` / `OPTIONAL_EXTRA_FIELDS` / `resolve_extra_fields(include_prod_end_date=)`——全局派生能力，**仅「逐日序列展示」主题显式输出**）

职责：
    定义基础产品信息的字段集合、字段顺序、维度筛选规则。
    本模块从 scripts/query_engine.py 迁移，实现基本信息代码的模块化管理。

依赖关系：
    本模块为纯数据定义模块，无外部依赖。
    scripts/query_engine.py 和本模块通过 re-export 保持向后兼容。

引用机制：
    其他模块应从本模块导入字段定义：
        from basic_info_fields import (
            DEFAULT_BASIC_FIELDS_ORDER,
            DEFAULT_BASIC_FIELDS_CN,
            PRODUCT_DIMENSION_FIELDS_ORDER,
            DIMENSION_FIELD_RULES,
            get_dimension_fields_order,
            filter_fields_by_dimension,
        )
    scripts/query_engine.py 仍保留 re-export 以兼容现有代码。
"""

__version__ = '1.6.0'

import pandas as pd

# ============================================================
# 1. 默认基本信息字段集合（无序，仅用于"是否包含"判断）
# ============================================================
# 注意：此处为集合（无序），仅用于"是否包含"判断
# 字段顺序以 DEFAULT_BASIC_FIELDS_ORDER 为准（规范 12 v3.1）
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

# ============================================================
# 2. 默认字段权威顺序（规范 12 v3.1，共 21 个，含子产品主标识放最后）
# ============================================================
# v4.5 新增：实际募集情况说明（actual_raising_statement），用于验证存续判定
# v2.1.10 修复：'最短持有期限' -> '最短持有期限（天）'（统一单位标识）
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
# 2.1 子产品维度附加派生字段（2026-09-14 新增，不计入 21 个默认字段）
# ============================================================
# 背景：「新增份额」= 该份额（发行机构销售代码）的实际成立日期与母产品实际成立日期
#   不一致的份额（即产品成立后开放期追加发行的份额）。
# 口径（用户确认 2026-09-14）：
#   - 子产品实际成立日期 == 母产品实际成立日期 → 「否」（非新增份额）
#   - 子产品实际成立日期 != 母产品实际成立日期 → 「是」（新增份额）
#   - 母产品实际成立日期 / 子产品实际成立日期 任一缺失 → 留空（属底层数据问题，
#     由检查规则 R092 记录，需检查底层数据）
# 适用范围：仅**子产品维度**（母产品维度无"份额"概念）；凡导出字段范围含基础信息的
#   主题，在子产品维度下均自动追加，位置在「是否初始份额」**之前**
#   （用户确认 2026-09-14 调整：原置于全部默认字段之后，现前移至锚点列之前；
#    不改变 21 字段既有顺序与口径）。
# 配套列「母产品实际成立日期」为派生/检查所需基准（检查报告 R092 据此判定"子<母"），
#   与「是否为新增份额」成对输出。
PROD_ACTUAL_START_DATE_FIELD = '母产品实际成立日期'
NEW_SHARE_FLAG_FIELD = '是否为新增份额'
SUB_DIMENSION_EXTRA_FIELDS = [
    PROD_ACTUAL_START_DATE_FIELD,
    NEW_SHARE_FLAG_FIELD,
]
# 附加派生字段的插入锚点：上述两列在导出结果中固定位于该列**之前**
SUB_DIMENSION_EXTRA_ANCHOR = '是否初始份额'

# 可选附加派生字段（**默认不输出**，用户 2026-09-17 确认）：
#   「母产品实际结束日期」——**全局派生能力**（与「母产品实际成立日期」同构，
#   取自 lh_dc_wealth_product.actual_end_date），用于逐日宽表的**到期日右边界**截断
#   与检查规则 R098（数据日期不得晚于到期日）。
#   ⚠️ 输出范围：**仅「逐日序列展示」主题显式追加**（经 resolve_extra_fields(True)）；
#   其余主题的字段块保持 21 默认 + 2 派生不变（母产品维度按 keep/ignore 规则不追加）。
PROD_ACTUAL_END_DATE_FIELD = '母产品实际结束日期'
OPTIONAL_EXTRA_FIELDS = [
    PROD_ACTUAL_END_DATE_FIELD,
]


def resolve_extra_fields(include_prod_end_date=False):
    """返回子产品维度附加派生字段列表（**输出开关的唯一入口**）。

    Args:
        include_prod_end_date: 是否追加「母产品实际结束日期」。
            仅「逐日序列展示」主题传 True；其余主题保持默认 False
            （字段块 = 21 默认 + 2 派生，口径不变）。

    Returns:
        list[str]，顺序 = 母产品实际成立日期 → 是否为新增份额 →（可选）母产品实际结束日期
        （三列均插入锚点列「是否初始份额」之前）
    """
    fields = list(SUB_DIMENSION_EXTRA_FIELDS)
    if include_prod_end_date:
        fields.append(PROD_ACTUAL_END_DATE_FIELD)
    return fields

# ============================================================
# 3. 基础字段重命名权威映射
# ============================================================
DEFAULT_BASIC_RENAME_MAP = {
    'product_id': '产品ID',
    'sub_id': '子产品ID',
    'product_code': '登记编码',
    'sale_code': '发行机构销售代码',
    'product_name': '母产品名称',
    'sub_product_name': '子产品名称',
    # 2026-08-21 修复：'issue_agency' 仅存在于 APP 库（lh_dc_wealth_app_*），
    #   基础库无该字段；基础库"发行机构"由 lh_dc_wealth_org.org_abbreviation 提供，
    #   故改为 org_abbreviation（与 query_engine.py rename_map 一致）。
    'org_abbreviation': '发行机构',
    'bank_classification': '发行机构类型',
    'raising_type': '募集方式',
    'actual_start_date': '产品实际成立日期',
    'actual_end_date': '产品实际结束日期',
    'actual_raising_statement': '实际募集情况说明',
    'internal_rating': '风险等级',
    'investment_type': '投资性质',
    'lh_secondary_classification1': '投资性质二级',
    'open_type': '开放类型',
    'raising_currency': '募集币种',
    'min_holding_period': '最短持有期限（天）',
    'is_multi_share': '是否多份额',
    # 2026-08-21 补充：'是否初始份额' 此前缺失 rename 映射（DEFAULT_BASIC_FIELDS_ORDER
    #   与 FIELD_FILTER_MAP 均有定义，RENAME_MAP 漏项），补全以保证 21 字段覆盖完整。
    'is_initial': '是否初始份额',
    'main_flag': '子产品主标识',
}

# ============================================================
# 4. 维度字段筛选规则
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

# ============================================================
# 5. 母产品维度默认字段顺序
# ============================================================
# 去除子产品专属字段，保留 是否初始份额 + 子产品主标识
PRODUCT_DIMENSION_FIELDS_ORDER = [
    '产品ID', '登记编码', '母产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额', '子产品主标识',
]


# ============================================================
# 6. 辅助函数
# ============================================================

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


def arrange_basic_info_columns(ordered_default_cols, extra_cols,
                               anchor=SUB_DIMENSION_EXTRA_ANCHOR):
    """将子产品维度附加派生字段插入到锚点列**之前**，其余列顺序保持不变。

    用户确认（2026-09-14）：「母产品实际成立日期」「是否为新增份额」两列在导出结果中
    位于「是否初始份额」之前（不再置于全部默认字段之后）；21 个默认字段的既有顺序与
    口径不变。

    Args:
        ordered_default_cols: 已按 DEFAULT_BASIC_FIELDS_ORDER 排序的默认字段列（仅含实际存在列）
        extra_cols: 待插入的附加派生字段列（按 SUB_DIMENSION_EXTRA_FIELDS 顺序）
        anchor: 插入锚点列名（默认「是否初始份额」）

    Returns:
        插入后的列顺序列表；extra_cols 为空时原样返回 ordered_default_cols

    Examples:
        >>> arrange_basic_info_columns(['产品ID', '是否初始份额', '是否多份额'], ['母产品实际成立日期', '是否为新增份额'])
        ['产品ID', '母产品实际成立日期', '是否为新增份额', '是否初始份额', '是否多份额']
    """
    ordered_default_cols = list(ordered_default_cols)
    extra_cols = [c for c in extra_cols if c not in ordered_default_cols]
    if not extra_cols:
        return ordered_default_cols
    insert_at = ordered_default_cols.index(anchor) if anchor in ordered_default_cols else len(ordered_default_cols)
    return ordered_default_cols[:insert_at] + extra_cols + ordered_default_cols[insert_at:]


# ============================================================
# 6.1 子产品维度附加派生字段计算（2026-09-14 新增）
# ============================================================

def derive_new_share_flag(sub_actual_start, prod_actual_start) -> pd.Series:
    """派生「是否为新增份额」（子产品维度附加字段）

    口径（用户确认 2026-09-14）：
      - 子产品实际成立日期 == 母产品实际成立日期 → '否'（非新增份额）
      - 子产品实际成立日期 != 母产品实际成立日期 → '是'（新增份额）
      - 母产品实际成立日期 / 子产品实际成立日期 任一缺失（含无法解析）：
        → ''（空），属**底层数据问题**，需检查底层数据，由检查规则 R092 记录

    Args:
        sub_actual_start: 子产品实际成立日期（Series / 可迭代）
        prod_actual_start: 母产品实际成立日期（Series / 可迭代）

    Returns:
        pd.Series（object，取值 '是' / '否' / ''），长度与输入一致
    """
    sub = pd.to_datetime(pd.Series(sub_actual_start).reset_index(drop=True), errors='coerce')
    prod = pd.to_datetime(pd.Series(prod_actual_start).reset_index(drop=True), errors='coerce')
    out = pd.Series('', index=sub.index, dtype=object)
    both_present = sub.notna() & prod.notna()
    out[both_present & (sub == prod)] = '否'
    out[both_present & (sub != prod)] = '是'
    return out


# ============================================================
# 6.2 子产品名称空值回填（《导出空值填充规则规范》§3.3 B 类，2026-09-16 统一实现）
# ============================================================
# 背景（2026-09-16 修复）：该规则原分散实现在两个主题中且口径不一致——
#   · query_engine.mysql_query_basic_info（基础信息主题）仅判断"是否多份额=否"即整列覆盖，
#     违反前置条件②（子产品名称必须为空）与"已有非空值必须保留原值"，
#     导致非多份额产品的**非空**子产品名称被母产品名称无条件覆盖；
#   · export_balance（规模数据主题）完全未实现该规则。
#   结果：同一 sub_id 的「子产品名称」在「基础信息」「规模数据」两主题间取值不同，
#   多主题合并时触发列冲突告警。
# 现统一为下述唯一实现，两主题共用。

SUB_NAME_COL = '子产品名称'
PROD_NAME_COL = '母产品名称'
MULTI_SHARE_COL = '是否多份额'

_BLANK_TOKENS = ('', 'None', 'nan', 'NaN', 'NaT', '--')


def is_blank_value(value) -> bool:
    """导出侧空值判定：None / NaN / 空白串 / 占位符（'--'）视为空。

    用于《导出空值填充规则规范》§3.3 B 类的"子产品名称为空"前置条件判定。
    """
    if value is None:
        return True
    try:
        if isinstance(value, float) and value != value:  # NaN
            return True
    except Exception:
        pass
    return str(value).strip() in _BLANK_TOKENS


def fill_sub_product_name(
    df,
    sub_col: str = SUB_NAME_COL,
    prod_col: str = PROD_NAME_COL,
    multi_share_col: str = MULTI_SHARE_COL,
):
    """非多份额产品的子产品名称空值回填（唯一实现，返回回填条数）。

    规则（《导出空值填充规则规范》§3.3 B 类，强制）：
      同时满足 ① `是否多份额 = 否` ② `子产品名称`为空 ③ `母产品名称`有值
      → 用当前行 `母产品名称` 回填 `子产品名称`；
      否则保持原值（`是否多份额=是`/为空 不填充；已有非空子产品名称不得被覆盖）。

    Args:
        df: DataFrame（原地修改）
        sub_col / prod_col / multi_share_col: 三列列名（默认中文导出列名）

    Returns:
        int: 实际回填条数；必要列缺失时返回 0（不报错，便于跨主题复用）
    """
    if df is None or not hasattr(df, 'columns'):
        return 0
    if not all(c in df.columns for c in (sub_col, prod_col, multi_share_col)):
        return 0

    mask = (
        (df[multi_share_col] == '否')
        & df[sub_col].map(is_blank_value)
        & ~df[prod_col].map(is_blank_value)
    )
    count = int(mask.sum())
    if count:
        # 目标列可能为 float64（整列为空时 pandas 推断），先转 object 再回填，
        # 避免 pandas 2.x「Setting an item of incompatible dtype」告警/未来报错
        if df[sub_col].dtype != object:
            df[sub_col] = df[sub_col].astype(object)
        df.loc[mask, sub_col] = df.loc[mask, prod_col]
    return count


# ============================================================
# 7. 业务字段值筛选映射表（v1.1.0 新增）
# ============================================================
# 中文字段名 -> (英文字段名, 所属表别名, 值类型, 枚举值映射)
# 所属表别名: 's'=子产品表, 'p'=母产品表, 'c'=分类表
# 值类型: 'int'=整数枚举, 'str'=字符串, 'bool'=0/1
# 枚举值映射: 中文值 -> 数据库值，用于用户友好输入
FIELD_FILTER_MAP = {
    # === 字符串型字段：支持精确匹配和模糊搜索（需用户强制确认匹配模式） ===
    '登记编码': {
        'field': 'product_code',
        'table_alias': 's',
        'value_type': 'str',
        'enum': None,
        'supports_fuzzy': True,  # 支持模糊搜索（LIKE '%value%'）
        'default_match_mode': 'exact',  # 默认精确匹配，需用户确认才启用模糊
    },
    '发行机构销售代码': {
        'field': 'sale_code',
        'table_alias': 's',
        'value_type': 'str',
        'enum': None,
        'supports_fuzzy': True,
        'default_match_mode': 'exact',
    },
    '母产品名称': {
        'field': 'product_name',
        'table_alias': 'p',
        'value_type': 'str',
        'enum': None,
        'supports_fuzzy': True,
        'default_match_mode': 'exact',
    },
    '子产品名称': {
        'field': 'sub_product_name',
        'table_alias': 's',
        'value_type': 'str',
        'enum': None,
        'supports_fuzzy': True,
        'default_match_mode': 'exact',
    },
    # === 整数枚举型字段 ===
    '风险等级': {
        'field': 'internal_rating',
        'table_alias': 's',
        'value_type': 'int',
        'enum': {
            '一级': 1, '低风险': 1,
            '二级': 2, '中低风险': 2,
            '三级': 3, '中风险': 3,
            '四级': 4, '中高风险': 4,
            '五级': 5, '高风险': 5,
        },
    },
    '最短持有期限（天）': {
        'field': 'min_holding_period',
        'table_alias': 's',
        'value_type': 'int',
        'enum': None,  # 自由整数，无枚举
        'supports_range': True,  # 支持范围筛选（如 "30-180" 表示 30~180 天）
    },
    '投资性质': {
        'field': 'investment_type',
        'table_alias': 'c',
        'value_type': 'int',
        'enum': {
            '固定收益类': 1,
            '权益类': 2,
            '商品及金融衍生品类': 3,
            '混合类': 4,
            '现金管理类': 5,
        },
    },
    '投资性质二级': {
        'field': 'lh_secondary_classification1',
        'table_alias': 'c',
        'value_type': 'str',
        'enum': None,  # 自由文本，无枚举
        # 不支持模糊搜索：投资性质二级为分类字段，仅支持精确匹配
    },
    # v1.0 新增（2026-08-24，固收非标口径确认-情况一）：投资性质三级
    #   「固收非标口径确认」情况一（债+非标）经此筛选 lh_secondary_classification2='债券+非标类'
    '投资性质三级': {
        'field': 'lh_secondary_classification2',
        'table_alias': 'c',
        'value_type': 'str',
        'enum': None,  # 自由文本分类（债券+非标类/纯债类/二级固收增强类等），仅精确匹配
    },
    '开放类型': {
        'field': 'open_type',
        'table_alias': 'p',
        'value_type': 'int',
        'enum': {
            # 对齐 lh_dc_wealth_constant_dict dict_type='open_type'
            '定开型': 1,
            '最短持有期型': 2,
            '封闭式': 3,
            '活期型': 4,
            '客户周期型': 5,
            '仅开放申购': 6,
            '其他开放式': 7,
            '申赎分离型': 8,
            '仅开放赎回': 9,
        },
    },
    '募集方式': {
        'field': 'raising_type',
        'table_alias': 'p',
        'value_type': 'int',
        'enum': {
            '公募': 1,
            '私募': 2,
        },
    },
    '募集币种': {
        'field': 'raising_currency',
        'table_alias': 'p',
        'value_type': 'str',  # v2.1.17 修复：原 'int' 错误，币种名是字符串（人民币/美元/欧元）
        'enum': None,  # 关联字典 dict_type='currency'，值不固定
    },
    '是否初始份额': {
        'field': 'is_initial',
        'table_alias': 's',
        'value_type': 'bool',
        'enum': {'是': 1, '否': 0},
    },
    '是否多份额': {
        'field': 'is_multi_share',
        'table_alias': 'p',
        'value_type': 'bool',
        'enum': {'是': 1, '否': 0},
    },
    '子产品主标识': {
        'field': 'main_flag',
        'table_alias': 's',
        'value_type': 'bool',
        'enum': {'是': 1, '否': 0},
    },
}


# ============================================================
# 8. 字段别名映射表（v1.2.0 新增）
# ============================================================
# 用户可能使用不同的术语来指代同一个字段，本表将这些别名统一映射到标准字段名。
# resolve_field_alias() 函数根据此表将用户输入的字段名转换为标准字段名。
#
# 映射规则：
#   - 标准字段名为 DEFAULT_BASIC_FIELDS_ORDER 中定义的 21 个字段名
#   - 别名不区分大小写，匹配时统一转小写比较
#   - 别名可以是一简称、口语化表达、英文翻译等
FIELD_ALIAS_MAP = {
    # 标准字段名: [别名列表]
    '产品ID': ['product_id', '产品id', '母产品id', '母产品编号'],
    '子产品ID': ['sub_id', '子产品id', '子产品编号', 'sub_product_id'],
    '登记编码': ['产品编码', '登记号', '产品代码', '编码', 'product_code', '产品登记编码'],
    '发行机构销售代码': ['销售代码', '机构销售代码', '销售码', 'sale_code', '发行机构代码'],
    '母产品名称': ['母产品名', 'product_name', '母产品全称'],
    '子产品名称': ['子产品名', 'sub_product_name', '子名称', '份额名称'],
    '发行机构类型': ['机构类型', '发行人类型', 'issuer_type', '机构分类'],
    '发行机构': ['发行人', '管理机构', '发行机构名称', 'issuer', '管理机构名称', '发行机构名'],
    '募集方式': ['募集类型', '发行方式', 'raising_type', '公私募'],
    '产品实际成立日期': ['成立日期', '实际成立日', 'actual_start_date', '成立日', '产品成立日'],
    '产品实际结束日期': ['到期日期', '结束日期', '实际到期日', 'actual_end_date', '到期日', '产品到期日', '产品结束日'],
    '实际募集情况说明': ['募集情况', '募集状态', 'actual_raising_statement', '募集情况说明'],
    '风险等级': ['风险', '风险级别', 'internal_rating', '风险分类', '产品风险'],
    '投资性质': ['投资类型', 'investment_type', '产品类型', '投资分类'],
    '投资性质二级': ['投资性质2', '二级投资性质', '二级分类', 'lh_secondary_classification1', '投资性质二级分类'],
    # v1.0 新增（2026-08-24）：投资性质三级别名（含债+非标口语变体）
    '投资性质三级': ['投资性质3', '三级投资性质', '三级分类', 'lh_secondary_classification2', '投资性质三级分类',
                '债券+非标类', '债+非标', '债加非标', '债券加非标', '债券非标'],
    '开放类型': ['开放周期', '开放状态', 'open_type', '开放频率'],
    '募集币种': ['币种', '募集货币', 'raising_currency', '认购币种', '产品币种'],
    '最短持有期限（天）': [
        '期限', '产品期限', '投资期限', '持有期限', '持有期',
        '最短持有期限', '期限(天)', '最短持有期限(天)', 'min_holding_period',
        '持有天数', '最短持有天数', '投资天数', '产品持有期限',
    ],
    '是否初始份额': ['初始份额', 'is_initial', '是否初始', '初始份额标识'],
    '是否多份额': ['多份额', 'is_multi_share', '是否多份额产品', '多份额标识'],
    '子产品主标识': ['主标识', 'main_flag', '主份额标识', '是否主份额'],
    # 2026-09-14 新增：子产品维度附加派生字段「是否为新增份额」（不计入 21 默认字段）
    '是否为新增份额': ['新增份额', '是否新增份额', '新增份额标识', '新增份额标记', '是否新增'],
}


# ============================================================
# 9. 歧义字段别名映射表（v1.3.0 新增）
# ============================================================
# 某些用户输入的术语可能对应多个标准字段，无法自动确定指向哪一个。
# 这些歧义词不放入 FIELD_ALIAS_MAP，而是放入本表，由交互确认环节
# 强制用户选择具体指向哪个标准字段。
#
# 设计说明：
#   - 歧义词不参与 resolve_field_alias() 的自动解析（该函数原样返回）
#   - 调用方应先调用 get_ambiguous_candidates() 检查是否为歧义词
#   - 如果是歧义词，强制用户从候选字段中选择
AMBIGUOUS_FIELD_ALIASES = {
    # '产品名称' / '产品名' 可能指母产品名称或子产品名称，需用户确认
    '产品名称': ['母产品名称', '子产品名称'],
    '产品名': ['母产品名称', '子产品名称'],
    # v1.1 新增（2026-09-02）：'最短持有期' 可能指开放类型（最短持有期型）或最短持有期限（天），需用户确认
    # 注意：'短持'/'最短持有期产品'/'最短持有期类型'/'最短持有期类' 明确指向"开放类型=最短持有期型"，
    #       而 '最短持有期限'（带"限"字）明确指向"最短持有期限（天）"字段，均不进入本歧义词表。
    '最短持有期': ['开放类型', '最短持有期限（天）'],
}


def get_ambiguous_candidates(user_input: str):
    """检查用户输入是否为歧义字段名，返回候选标准字段名列表

    歧义词是指可能对应多个标准字段的术语（如"产品名称"可能指母产品名称
    或子产品名称）。这些词不参与自动解析，需调用方强制用户确认。

    Args:
        user_input: 用户输入的字段名

    Returns:
        候选标准字段名列表（如 ['母产品名称', '子产品名称']）；
        如果不是歧义词，返回 None

    Examples:
        >>> get_ambiguous_candidates('产品名称')
        ['母产品名称', '子产品名称']
        >>> get_ambiguous_candidates('产品名')
        ['母产品名称', '子产品名称']
        >>> get_ambiguous_candidates('登记编码')
        None
    """
    lower_input = user_input.lower()
    for ambiguous_term, candidates in AMBIGUOUS_FIELD_ALIASES.items():
        if ambiguous_term.lower() == lower_input:
            return list(candidates)
    return None


def resolve_field_alias(user_input: str) -> str:
    """将用户输入的字段名别名解析为标准字段名

    查找顺序：
      1. 精确匹配标准字段名（DEFAULT_BASIC_FIELDS_ORDER）
      2. 大小写不敏感匹配 FIELD_ALIAS_MAP 中的别名

    注意：歧义词（如"产品名称"）不参与本函数的自动解析。
    调用方应先调用 get_ambiguous_candidates() 检查歧义。

    Args:
        user_input: 用户输入的字段名（可能是别名、简称、英文等）

    Returns:
        标准字段名；如果无法匹配则原样返回

    Examples:
        >>> resolve_field_alias('期限')
        '最短持有期限（天）'
        >>> resolve_field_alias('产品编码')
        '登记编码'
        >>> resolve_field_alias('风险')
        '风险等级'
        >>> resolve_field_alias('产品名称')
        '产品名称'  # 歧义词，原样返回，需调用方处理
        >>> resolve_field_alias('未知字段')
        '未知字段'
    """
    # 1. 精确匹配标准字段名
    if user_input in DEFAULT_BASIC_FIELDS_CN:
        return user_input

    # 2. 大小写不敏感匹配别名
    lower_input = user_input.lower()
    for std_name, aliases in FIELD_ALIAS_MAP.items():
        for alias in aliases:
            if alias.lower() == lower_input:
                return std_name

    # 3. 无法匹配，原样返回
    return user_input


def _like_to_regex(like_pattern: str) -> str:
    """将 SQL LIKE 模式转换为 Python 正则表达式

    LIKE 通配符转换规则：
      - '%'  -> '.*'  （匹配任意字符序列）
      - '_'  -> '.'   （匹配单个字符）
      - 其他正则特殊字符（如 . * + ? [ ] ( ) { } ^ $ \\ |）会被转义

    Args:
        like_pattern: SQL LIKE 模式（如 'Z7000%', '%理财%', '工银_理财'）

    Returns:
        Python 正则表达式字符串（如 'Z7000.*', '.*理财.*', '工银.理财'）

    Examples:
        >>> _like_to_regex('Z7000%')
        'Z7000.*'
        >>> _like_to_regex('%理财%')
        '.*理财.*'
        >>> _like_to_regex('工银_理财')
        '工银.理财'
    """
    import re
    # 先转义所有正则特殊字符，再替换 LIKE 通配符
    result = re.escape(like_pattern)
    # re.escape 会把 % 和 _ 也转义（在某些 Python 版本中），所以需要还原
    # 实际上 re.escape 在 Python 3.7+ 不再转义 % 和 _，但为安全起见统一处理
    result = result.replace(r'\%', '.*').replace(r'\_', '.')
    # 如果 re.escape 没有转义 % 和 _，直接替换
    result = result.replace('%', '.*').replace('_', '.')
    return result


def _parse_range_value(value):
    """解析范围筛选值

    支持的格式：
      - "30-180" 或 "30~180" -> (30, 180)  闭区间
      - ">=30" -> (30, None)                >=30
      - "<=180" -> (None, 180)              <=180
      - ">30" -> (30, None, 'open')         >30（开区间下界）
      - "<180" -> (None, 180, 'open')       <180（开区间上界）
      - "30" -> None（非范围，是精确值）

    Args:
        value: 字符串或数字

    Returns:
        (min_val, max_val, min_open, max_open) 元组，或 None（非范围值）
    """
    if isinstance(value, (int, float)):
        return None  # 纯数字不是范围

    value = str(value).strip()

    # >=30, >30
    if value.startswith('>='):
        try:
            return (int(value[2:]), None, False, None)
        except ValueError:
            return None
    if value.startswith('>'):
        try:
            return (int(value[1:]), None, True, None)
        except ValueError:
            return None

    # <=180, <180
    if value.startswith('<='):
        try:
            return (None, int(value[2:]), None, False)
        except ValueError:
            return None
    if value.startswith('<'):
        try:
            return (None, int(value[1:]), None, True)
        except ValueError:
            return None

    # 30-180, 30~180, 30到180
    import re
    range_match = re.match(r'^(\d+)\s*[-~到]\s*(\d+)$', value)
    if range_match:
        lo, hi = int(range_match.group(1)), int(range_match.group(2))
        return (lo, hi, False, False)

    return None


def extract_match_mode(cn_name, filter_input):
    """从筛选输入中提取匹配模式和值列表

    筛选输入支持两种格式：
      1. 简单列表: [v1, v2] — 不含匹配模式，使用字段默认模式
      2. 带模式字典: {'values': [v1, v2], 'match_mode': 'exact|fuzzy|both|custom'}

    匹配模式说明（仅对 supports_fuzzy=True 的字符串字段有效）：
      - 'exact':  仅精确匹配（= / IN）
      - 'fuzzy':  仅模糊搜索（LIKE '%value%'）
      - 'both':   精确匹配 + 模糊搜索（OR 组合）
      - 'custom': 自定义匹配规则（LIKE '{value}'，用户输入含 % _ 的 LIKE 模式）

    对于非字符串字段或 supports_fuzzy=False 的字段，始终返回 'exact'。

    Args:
        cn_name: 中文字段名
        filter_input: 筛选输入（列表或字典）

    Returns:
        (match_mode, values) 元组
    """
    if isinstance(filter_input, dict) and 'values' in filter_input:
        match_mode = filter_input.get('match_mode', 'exact')
        values = filter_input['values']
    else:
        values = filter_input
        match_mode = 'exact'

    # 非字符串字段或不支持模糊的字段，强制 exact
    if cn_name in FIELD_FILTER_MAP:
        spec = FIELD_FILTER_MAP[cn_name]
        if not spec.get('supports_fuzzy') or spec['value_type'] != 'str':
            match_mode = 'exact'
        elif match_mode not in ('exact', 'fuzzy', 'both', 'custom'):
            match_mode = spec.get('default_match_mode', 'exact')
    else:
        match_mode = 'exact'

    return match_mode, values


def normalize_field_filter(cn_name, values):
    """将用户输入的筛选值归一化为数据库值

    支持范围筛选语法（当字段 supports_range=True 时）：
      - "30-180"：30 到 180 天之间（闭区间）
      - ">=30"：大于等于 30
      - "<=180"：小于等于 180
      - ">30"：大于 30（开区间）
      - "<180"：小于 180（开区间）
      - 30：精确匹配 30（与其他精确值一起组成 IN）

    Args:
        cn_name: 中文字段名（如"风险等级"）
        values: 用户输入的值列表（可为中文、数字或范围表达式）

    Returns:
        归一化后的值列表（数据库值），范围值以 {'range': (min, max, min_open, max_open)} 字典表示
    """
    if cn_name not in FIELD_FILTER_MAP:
        return values
    spec = FIELD_FILTER_MAP[cn_name]
    enum = spec.get('enum')

    # 范围筛选处理（仅对 supports_range=True 的字段）
    if spec.get('supports_range'):
        result = []
        for v in values:
            range_info = _parse_range_value(v)
            if range_info is not None:
                # 范围值，以字典形式保留
                result.append({'range': range_info})
            else:
                # 精确值
                try:
                    result.append(int(v) if not isinstance(v, int) else v)
                except (ValueError, TypeError):
                    pass
        return result

    if enum is None:
        # 无枚举映射，尝试转为 int（如果是 int 类型）
        if spec['value_type'] == 'int':
            return [int(v) if not isinstance(v, int) else v for v in values]
        return [str(v) for v in values]
    # 有枚举映射
    result = []
    for v in values:
        if v in enum:
            result.append(enum[v])
        elif isinstance(v, int) or (isinstance(v, str) and v.isdigit()):
            result.append(int(v))
        else:
            # 尝试模糊匹配
            for k, db_val in enum.items():
                if v in k or k in v:
                    result.append(db_val)
                    break
    return result


def build_filter_sql_conditions(field_filters):
    """根据 field_filters 构建 SQL WHERE 条件片段

    支持范围筛选：当字段 supports_range=True 且值为 {'range': (min, max, min_open, max_open)} 时，
    生成 BETWEEN 或 >= / > / <= / < 条件。

    Args:
        field_filters: {中文字段名: [值列表]} 字典

    Returns:
        (conditions_str, params) 元组
        conditions_str: SQL WHERE 条件字符串（不含前导 AND）
        params: 需要子查询过滤的 (表别名, 字段名, 值列表) 列表（用于跨表字段）
    """
    if not field_filters:
        return '', []

    same_table_conditions = []  # 子产品表条件（直接 WHERE）
    cross_table_params = []     # 跨表条件（需子查询/JOIN）

    for cn_name, filter_input in field_filters.items():
        if cn_name not in FIELD_FILTER_MAP:
            continue
        spec = FIELD_FILTER_MAP[cn_name]

        # 提取匹配模式和值列表
        match_mode, raw_values = extract_match_mode(cn_name, filter_input)
        db_values = normalize_field_filter(cn_name, raw_values)
        if not db_values:
            continue

        alias = spec['table_alias']
        field = spec['field']

        # 分离精确值和范围值
        exact_values = [v for v in db_values if not isinstance(v, dict)]
        range_values = [v['range'] for v in db_values if isinstance(v, dict) and 'range' in v]

        if alias == 's':
            # 子产品表字段：直接加 WHERE
            parts = []

            is_str = (spec['value_type'] == 'str')
            supports_fuzzy = spec.get('supports_fuzzy', False)

            # 精确值条件
            if exact_values:
                if is_str and supports_fuzzy:
                    if match_mode == 'custom':
                        # 自定义匹配模式：用户输入的值直接作为 LIKE 模式
                        # 例如用户输入 "Z7000%" 表示以 Z7000 开头的所有编码
                        # 此时 % 和 _ 是用户主动输入的 LIKE 通配符，不视为通配符值
                        for pv in exact_values:
                            parts.append(f"s.{field} LIKE '{pv}'")
                    else:
                        # exact / fuzzy / both 模式：值带 * 或 ? 通配符的始终走 LIKE
                        wildcard_vals = [v for v in exact_values if '*' in str(v) or '?' in str(v) or '%' in str(v)]
                        plain_vals = [v for v in exact_values if v not in wildcard_vals]

                        # 通配符值：转为 LIKE
                        for fv in wildcard_vals:
                            pattern = str(fv).replace('*', '%').replace('?', '_')
                            parts.append(f"s.{field} LIKE '{pattern}'")

                        # 根据 match_mode 处理普通值
                        if plain_vals:
                            if match_mode in ('exact', 'both'):
                                if len(plain_vals) == 1:
                                    parts.append(f"s.{field} = '{plain_vals[0]}'")
                                else:
                                    val_str = ','.join(f"'{v}'" for v in plain_vals)
                                    parts.append(f"s.{field} IN ({val_str})")

                            if match_mode in ('fuzzy', 'both'):
                                for pv in plain_vals:
                                    parts.append(f"s.{field} LIKE '%{pv}%'")
                else:
                    # 数字型
                    if len(exact_values) == 1:
                        parts.append(f"s.{field} = {exact_values[0]}")
                    else:
                        val_str = ','.join(str(v) for v in exact_values)
                        parts.append(f"s.{field} IN ({val_str})")

            # 范围条件
            for (lo, hi, lo_open, hi_open) in range_values:
                if lo is not None and hi is not None:
                    # 闭区间: BETWEEN
                    parts.append(f"s.{field} BETWEEN {lo} AND {hi}")
                elif lo is not None:
                    if lo_open:
                        parts.append(f"s.{field} > {lo}")
                    else:
                        parts.append(f"s.{field} >= {lo}")
                elif hi is not None:
                    if hi_open:
                        parts.append(f"s.{field} < {hi}")
                    else:
                        parts.append(f"s.{field} <= {hi}")

            if parts:
                if len(parts) == 1:
                    same_table_conditions.append(parts[0])
                else:
                    same_table_conditions.append(f"({' OR '.join(parts)})")
        else:
            # 跨表字段：记录参数（含匹配模式），后续通过 DataFrame 后过滤
            cross_table_params.append((alias, field, db_values, match_mode))

    conditions_str = ' AND '.join(same_table_conditions)
    return conditions_str, cross_table_params


def apply_field_filters_dataframe(df, field_filters):
    """在 DataFrame 层应用字段值筛选（跨表字段后过滤）

    支持范围筛选：当值为 {'range': (min, max, min_open, max_open)} 时，
    在 DataFrame 层面用比较运算符过滤。

    Args:
        df: 已合并所有表的 DataFrame（列名为中文）
        field_filters: {中文字段名: [值列表]} 字典

    Returns:
        过滤后的 DataFrame
    """
    if not field_filters or df.empty:
        return df

    mask = pd.Series([True] * len(df), index=df.index)

    for cn_name, filter_input in field_filters.items():
        if cn_name not in FIELD_FILTER_MAP:
            continue
        if cn_name not in df.columns:
            continue

        spec = FIELD_FILTER_MAP[cn_name]

        # 提取匹配模式和值列表
        match_mode, raw_values = extract_match_mode(cn_name, filter_input)
        db_values = normalize_field_filter(cn_name, raw_values)
        if not db_values:
            continue

        # 分离精确值和范围值
        exact_values = [v for v in db_values if not isinstance(v, dict)]
        range_values = [v['range'] for v in db_values if isinstance(v, dict) and 'range' in v]

        # v2.1.12 修复：对于有 enum 的字段，DataFrame 列已 rename 为 label（中文）
        #   exact_values 是数字 db_value（经 normalize 转）--与 label 列不匹配
        #   解决：将 db_value 映射回 label（反向 enum）
        # v2.1.17 修复：enum 中多个 key 可能映射到同一个 value（如"三级"和"中风险"都->3）
        #   原 1-to-1 反向映射只保留最后一个 label，导致其他 label 不匹配
        #   修复：改为 1-to-many 映射，保留所有 label
        enum = spec.get('enum')
        label_values = []  # v2.1.17：初始化为空列表，确保后续分支可安全引用
        if enum and exact_values and not spec.get('supports_fuzzy', False):
            # 构造反向映射 db_value -> [所有 label 列表]
            value_to_labels = {}
            for k, v in enum.items():
                value_to_labels.setdefault(v, []).append(k)
            for v in exact_values:
                if v in value_to_labels:
                    label_values.extend(value_to_labels[v])
            if label_values:
                # v2.1.17 修复：同时保留原始 db_value，因为 df 列可能含数字（未翻译）或中文标签（已翻译）
                exact_values = label_values + [v for v in exact_values if v not in label_values]

        col = df[cn_name]

        is_str = (spec['value_type'] == 'str')
        supports_fuzzy = spec.get('supports_fuzzy', False)

        # 精确值匹配
        col_mask = pd.Series([False] * len(df), index=df.index)
        if exact_values:
            if is_str and supports_fuzzy:
                if match_mode == 'custom':
                    # 自定义匹配模式：用户输入的值作为 LIKE 模式
                    # 将 LIKE 模式转换为正则表达式后匹配（% -> .*, _ -> .）
                    # 例如用户输入 "Z7000%" 匹配以 Z7000 开头的所有编码
                    for pv in exact_values:
                        regex_pattern = _like_to_regex(str(pv))
                        col_mask = col_mask | col.astype(str).str.match(regex_pattern, na=False)
                else:
                    # exact / fuzzy / both 模式
                    wildcard_vals = [v for v in exact_values if '*' in str(v) or '?' in str(v) or '%' in str(v)]
                    plain_vals = [v for v in exact_values if v not in wildcard_vals]

                    # 精确匹配（match_mode = exact 或 both）
                    if plain_vals and match_mode in ('exact', 'both'):
                        col_mask = col_mask | col.isin(plain_vals)

                    # 模糊搜索（match_mode = fuzzy 或 both）
                    if plain_vals and match_mode in ('fuzzy', 'both'):
                        for pv in plain_vals:
                            col_mask = col_mask | col.astype(str).str.contains(str(pv), na=False)

                    # 通配符值始终走模糊匹配
                    for fv in wildcard_vals:
                        pattern = str(fv).replace('*', '').replace('?', '').replace('%', '')
                        col_mask = col_mask | col.astype(str).str.contains(pattern, na=False)
            else:
                # 数字型或非 fuzzy 字符串字段：精确匹配
                col_mask = col_mask | col.isin(exact_values)
                # v2.1.17 修复：enum 字段的标签可能被字典翻译为组合格式（如"三级（中风险）"）
                #   isin 无法匹配组合标签，补充 str.contains 匹配
                if enum and label_values:
                    col_str = col.astype(str)
                    for lv in label_values:
                        if isinstance(lv, str) and lv:
                            col_mask = col_mask | col_str.str.contains(lv, na=False)

        # 范围匹配
        for (lo, hi, lo_open, hi_open) in range_values:
            numeric_col = pd.to_numeric(col, errors='coerce')
            if lo is not None and hi is not None:
                if lo_open and hi_open:
                    col_mask = col_mask | ((numeric_col > lo) & (numeric_col < hi))
                elif lo_open:
                    col_mask = col_mask | ((numeric_col > lo) & (numeric_col <= hi))
                elif hi_open:
                    col_mask = col_mask | ((numeric_col >= lo) & (numeric_col < hi))
                else:
                    col_mask = col_mask | ((numeric_col >= lo) & (numeric_col <= hi))
            elif lo is not None:
                if lo_open:
                    col_mask = col_mask | (numeric_col > lo)
                else:
                    col_mask = col_mask | (numeric_col >= lo)
            elif hi is not None:
                if hi_open:
                    col_mask = col_mask | (numeric_col < hi)
                else:
                    col_mask = col_mask | (numeric_col <= hi)

        mask = mask & col_mask

    return df[mask]


# ============================================================
# 显式接口
# ============================================================
__all__ = [
    'DEFAULT_BASIC_FIELDS_CN',
    'DEFAULT_BASIC_FIELDS_ORDER',
    'DEFAULT_BASIC_RENAME_MAP',
    'PRODUCT_DIMENSION_FIELDS_ORDER',
    'DIMENSION_FIELD_RULES',
    'PROD_ACTUAL_START_DATE_FIELD',
    'NEW_SHARE_FLAG_FIELD',
    'SUB_DIMENSION_EXTRA_FIELDS',
    'SUB_DIMENSION_EXTRA_ANCHOR',
    'PROD_ACTUAL_END_DATE_FIELD',
    'OPTIONAL_EXTRA_FIELDS',
    'resolve_extra_fields',
    'arrange_basic_info_columns',
    'derive_new_share_flag',
    'FIELD_FILTER_MAP',
    'FIELD_ALIAS_MAP',
    'resolve_field_alias',
    'get_dimension_fields_order',
    'filter_fields_by_dimension',
    'normalize_field_filter',
    'extract_match_mode',
    'build_filter_sql_conditions',
    'apply_field_filters_dataframe',
    '_parse_range_value',
]
