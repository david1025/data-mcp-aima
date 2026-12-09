#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
purchase_utils - 申赎情况主题工具模块（v1.5）

版本: v1.5
创建日期: 2026-07-26
最后更新: 2026-10-12

本模块提供申赎情况主题的通用工具函数：
  1. 场景识别（代销/购买/赎回）
  2. sub_id 收集（不应用 is_initial/main_flag 筛选）
  3. 代销/在架 时点有效性（起止日期空值语义，v1.1 新增）
  4. 数据合并（"、"连接，去重保序）
  5. 单位转换（元/份/天/周/月）
  6. 字段筛选（仅导出用户明确要求的字段）
  7. 销售对象联动导出校验
  8. 销售区域中文化（区域码 → 全国 / 全国（除…），v1.4 新增）

v1.1（2026-09-10）新增：
  - build_consignment_effective_condition() / is_consignment_effective()：
    代销记录时点有效判定，起止日期为空（NULL）视为无边界=长期有效，
    与货架引擎 app_shelf_query_engine 的时点口径一致（规范 40.3）。
v1.2（2026-09-10）新增（K2）：
  - 在架证据来源门禁：parse_on_shelf_source() / require_on_shelf_source()。
    "在架"判定之前强制核验用户已通过 AskUserQuestion 明确证据来源（代销表 vs 货架表），
    杜绝静默假定数据源；确认项为 confirmation_checklist『在架证据来源』（source='user'）。
v1.3（2026-09-10）新增（销售对象三层维度口径）：
  - merge_sales_object_by_dimension()：销售对象按维度合并的**唯一实现**——
    子产品维度（product_code+sale_code）下所有 sub_id 去重合并；母产品维度（product_code）
    按用户确认口径取「初始份额」或「全部子产品全 sub_id 合并」。
  - parse_sales_object_mother_caliber() / require_sales_object_mother_caliber()：
    母产品维度销售对象口径的归一化与 source='user' 门禁。
  - 移除旧的 merge_by_dimension() 桩实现（母产品分支未真正合并，且无调用方）。
v1.4（2026-09-10）新增（销售区域中文化唯一实现）：
  - format_sales_area() / short_province_name() / load_area_name_map()：
    销售区域编码清单 → 中文。覆盖全部 34 个省级区域（含港澳台）→『全国』；
    缺失 ≤4 个 →『全国（除…）』（港澳台三地合并为「港澳台」）；缺失 >4 个 → 列举已覆盖省份。
    由批量适配器 `batch/adapters/purchase.py` 复用，避免两处口径漂移（原实现内联在适配器内）。
v1.5（2026-10-12）新增（按代销机构圈定产品范围，范围下沉）：
  - build_consignment_scope_exists_sql()：EXISTS 子查询片段（供 scoped_query_builder 下沉）；
  - resolve_consignment_sub_ids()：按代销机构 + 统计时点取回 sub_id 白名单。
    均复用 build_consignment_effective_condition 的时点有效口径（规范 40.3），
    支撑"产品筛选按代销机构"（规范 40 / 范围下沉规范 I）。
"""

import re
from datetime import date as _date, datetime as _datetime
from typing import List, Dict, Optional, Set, Tuple, Any


# ============================================================
# 场景类型常量
# ============================================================

# 场景类型
SCENARIO_DISTRIBUTOR = 'distributor'        # 代销机构
SCENARIO_PURCHASE = 'purchase'              # 购买相关
SCENARIO_REDEMPTION = 'redemption'          # 赎回相关
SCENARIO_CUSTOM = 'custom'                  # 自定义

# 维度类型
DIMENSION_PRODUCT = 'product'               # 母产品维度
DIMENSION_SUB = 'sub'                       # 子产品维度

# 字段单位
UNIT_YUAN = '元'                            # 金额字段
UNIT_SHARE = '份'                           # 份额字段
UNIT_DAY = '天'
UNIT_WEEK = '周'
UNIT_MONTH = '月'
UNIT_QUARTER = '季'
UNIT_YEAR = '年'

# 频率单位字典
FREQUENCY_UNIT_DICT = {
    1: UNIT_DAY,
    2: UNIT_WEEK,
    3: UNIT_MONTH,
    4: UNIT_QUARTER,
    5: UNIT_YEAR,
}


# ============================================================
# 代销机构相关字段
# ============================================================

DISTRIBUTOR_FIELDS = {
    'sub_id': '子产品ID',
    'org_id': '代销机构ID',
    'sale_code': '销售代码',
    'consignment_start_date': '委托起始日期',
    'consignment_end_date': '委托结束日期',
    'org_abbreviation': '代销机构',
}

# 代销机构场景触发关键词
DISTRIBUTOR_KEYWORDS = ['代销', '代销机构', '销售渠道', '委托']


# ============================================================
# 代销 / 在架 时点有效性（起止日期空值语义）
# ============================================================

# 代销表（lh_dc_wealth_affiliate_agencies）的代销起止日期字段
CONSIGNMENT_START_FIELD = 'consignment_start_date'
CONSIGNMENT_END_FIELD = 'consignment_end_date'

# 视为"空/无值"的字符串（兼容 DataFrame 读取后的各种空占位）
_NULL_LIKE_TOKENS = {'', 'none', 'nan', 'nat', 'null'}


def _to_date(value: Any) -> Optional[_date]:
    """把 date/datetime/字符串（YYYY-MM-DD[ HH:MM:SS]）解析为 date；空值/无法解析返回 None"""
    if value is None:
        return None
    if isinstance(value, _datetime):
        return value.date()
    if isinstance(value, _date):
        return value
    text = str(value).strip()
    if text.lower() in _NULL_LIKE_TOKENS:
        return None
    head = text[:10].replace('/', '-')
    try:
        return _datetime.strptime(head, '%Y-%m-%d').date()
    except ValueError:
        return None


def is_consignment_effective(start_date: Any,
                             end_date: Any,
                             as_of_date: Any) -> bool:
    """判定代销记录在统计日是否有效（起止日期为空视为无边界=长期有效）。

    业务语义（依据 lh_dc_wealth_affiliate_agencies 表说明）：
      代销关系"除特别公告披露终止代销外，不披露代销结束日期"，
      因此起止日期为空（NULL）表示**没有边界**，应视为长期有效；
      NULL 绝不可按 SQL 三值逻辑被当作"不满足 <= 统计日"而整条丢弃
      （这就是"代销公告无起止日期导致产品漏出在架池"的根因，规范 40.3）。

    判定：
      - start 非空且 start > 统计日 → 无效（尚未开始）
      - end   非空且 end   < 统计日 → 无效（已终止）
      - 其余（含起止日期为空）→ 有效

    Args:
        start_date / end_date: 代销开始/结束日期（date/datetime/str/None）
        as_of_date: 统计日期（date/datetime/str，必填）

    Returns:
        bool：该代销记录在统计日是否有效
    """
    asof = _to_date(as_of_date)
    if asof is None:
        raise ValueError('统计日期无法解析，无法判定代销时点有效性')
    start = _to_date(start_date)
    end = _to_date(end_date)
    if start is not None and start > asof:
        return False
    if end is not None and end < asof:
        return False
    return True


def build_consignment_effective_condition(as_of_date: str,
                                          start_field: str = CONSIGNMENT_START_FIELD,
                                          end_field: str = CONSIGNMENT_END_FIELD) -> str:
    """构建代销记录"时点有效"SQL 条件（空值视为无边界=长期有效）。

    与货架引擎 app_shelf_query_engine 的时点口径完全一致：
        (start IS NULL OR start <= 统计日) AND (end IS NULL OR end >= 统计日)

    ⚠️ 该条件必须整体使用；若只写 ``start_field <= 统计日`` 而不带 ``IS NULL``，
    在 SQL 三值逻辑下 NULL 记录会被静默丢弃（规范 40.3 明令禁止）。

    Args:
        as_of_date: 统计日期（YYYY-MM-DD）
        start_field / end_field: 起止日期字段名（默认代销表字段；可传带表别名的字段）

    Returns:
        SQL 布尔条件字符串（可直接挂到 WHERE 的 AND 之后）
    """
    return (f"({start_field} IS NULL OR {start_field} <= '{as_of_date}') "
            f"AND ({end_field} IS NULL OR {end_field} >= '{as_of_date}')")


# ============================================================
# 按代销机构圈定产品范围（范围下沉；规范 I / 规范 40）
# ------------------------------------------------------------
# 产品筛选场景：给定"代销机构 org_id 集合 + 统计日期"，圈定"被这些机构在统计
# 时点有效代销"的子产品 sub_id 集合。提供两个层次：
#   ① build_consignment_scope_exists_sql()：纯 SQL 片段（EXISTS 子查询），
#      供 scoped_query_builder 下沉到待查集合 SQL（不加载白名单，最省内存）；
#   ② resolve_consignment_sub_ids()：直接执行查询取回 sub_id 白名单，
#      供 mysql_query_basic_info(target_sub_ids=...) 等按白名单取数的主题复用。
# 两处共用 build_consignment_effective_condition 的时点有效口径（规范 40.3），
# 杜绝"只写 <= 统计日"导致 NULL 代销记录被静默丢弃。
# ============================================================

# 代销机构信息表（代销关系唯一权威源，规范 40）
CONSIGNMENT_TABLE = 'lh_dc_wealth_affiliate_agencies'


def build_consignment_scope_exists_sql(org_ids, as_of_date: str, *,
                                       sub_id_field: str = 's.sub_id',
                                       alias: str = 'a',
                                       table_name: str = CONSIGNMENT_TABLE) -> str:
    """构建"按代销机构圈定产品范围"的 EXISTS 子查询片段（范围下沉，规范 I / 规范 40）。

    语义：外层子产品 ``sub_id_field`` 被**任一**目标代销机构在统计时点**有效**代销。
    条件 = 代销关系 ``valid=1``
           AND ``org_id IN (目标代销机构)``
           AND 时点有效（起止日期为空=长期有效，经
               :func:`build_consignment_effective_condition` 生成，规范 40.3）。

    Args:
        org_ids: 目标代销机构 org_id 列表（非空）
        as_of_date: 统计日期（YYYY-MM-DD）
        sub_id_field: 外层待查集合的子产品ID字段/表达式（默认 ``'s.sub_id'``）
        alias: 代销表别名（默认 ``'a'``）
        table_name: 代销表名（默认 :data:`CONSIGNMENT_TABLE`）

    Returns:
        SQL EXISTS 片段字符串（可直接挂到 WHERE 的 AND 之后）。

    Raises:
        ValueError: ``org_ids`` 为空。
    """
    ids = []
    for o in (org_ids or []):
        try:
            ids.append(int(o))
        except (TypeError, ValueError):
            continue
    if not ids:
        raise ValueError('按代销机构圈定产品范围必须提供非空 org_ids')
    ids_str = ','.join(str(i) for i in ids)
    eff = build_consignment_effective_condition(
        as_of_date,
        f'{alias}.{CONSIGNMENT_START_FIELD}',
        f'{alias}.{CONSIGNMENT_END_FIELD}',
    )
    return (f'EXISTS (SELECT 1 FROM {table_name} {alias} '
            f'WHERE {alias}.sub_id = {sub_id_field} AND {alias}.valid = 1 '
            f'AND {alias}.org_id IN ({ids_str}) AND {eff})')


def resolve_consignment_sub_ids(db, org_ids, as_of_date: str, *, logger=None) -> List[str]:
    """按代销机构 + 统计时点解析命中的子产品 sub_id 集合（代销范围唯一共享实现）。

    用途：产品筛选时按"某代销机构（可多家）在统计时点有效代销"圈定 sub_id 白名单，
    供各主题下沉取数复用（``mysql_query_basic_info`` 的 ``target_sub_ids`` /
    ``build_product_scope_sql`` 的 ``sub_id_whitelist``）。

    Args:
        db: 数据库连接（``mydb_module.CMyDb``，具备 ``read_data``）
        org_ids: 目标代销机构 org_id 列表（非空）
        as_of_date: 统计日期（YYYY-MM-DD）
        logger: 日志对象（可选）

    Returns:
        去重保序的 sub_id 列表。

    Raises:
        ValueError: ``org_ids`` 为空。
    """
    ids = []
    for o in (org_ids or []):
        try:
            ids.append(int(o))
        except (TypeError, ValueError):
            continue
    if not ids:
        raise ValueError('按代销机构圈定产品范围必须提供非空 org_ids')
    ids_str = ','.join(str(i) for i in ids)
    eff = build_consignment_effective_condition(as_of_date)
    sql = (f'SELECT DISTINCT a.sub_id FROM {CONSIGNMENT_TABLE} a '
           f'WHERE a.valid = 1 AND a.org_id IN ({ids_str}) AND {eff}')
    rows = db.read_data(sql) or []
    out, seen = [], set()
    for r in rows:
        sid = r.get('sub_id') if isinstance(r, dict) else None
        if not sid:
            continue
        s = str(sid).strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    if logger:
        logger.info(f'[代销范围 规范40] org_ids={ids} 时点 {as_of_date} 命中 sub_id {len(out)} 个')
    return out


# ============================================================
# 在架证据来源（K2：统一"在架"口径，杜绝静默假定数据源）
# ============================================================

# 确认项名称（confirmation_checklist『在架口径确认项』）
CONFIRM_ITEM_ON_SHELF_SOURCE = '在架证据来源'

# 在架证据来源内部标识
ON_SHELF_SOURCE_CONSIGNMENT = 'consignment'   # 代销表 lh_dc_wealth_affiliate_agencies
ON_SHELF_SOURCE_SHELF = 'shelf'               # 货架表（每日货架表 / 货架详情表）
ON_SHELF_SOURCE_OTHER = 'other'               # 其他 / 用户自定义

# 用户在 AskUserQuestion 可见的中文选项 → 内部标识
ON_SHELF_SOURCE_OPTION_KEYS = ('代销表', '货架表', '其他')
ON_SHELF_SOURCE_LABEL_TO_CODE = {
    '代销表': ON_SHELF_SOURCE_CONSIGNMENT,
    '货架表': ON_SHELF_SOURCE_SHELF,
    '其他': ON_SHELF_SOURCE_OTHER,
}

# ============================================================
# K3：统一"在架"判定全局口径（规范 40.4 权威定义，代码唯一出处）
#
# "在架/在架产品"是泛化业务词，知识库统一判定口径如下：
#   1. 时点语义：在架 = 在给定统计时点仍可申购/销售；时点并不改变产品本身，
#      而是对"代销/货架"关系在时点上的有效性做筛选。
#   2. 证据来源（二选一，必二选一，杜绝静默假定）：
#       ① 代销表  lh_dc_wealth_affiliate_agencies  —— 代销/委托在架口径
#           （起止日期为空 = NULL = 长期有效，规范 40.3）；
#       ② 货架表  APP 货架（每日货架表 / 货架详情表）—— 银行 APP 实际展示口径。
#   3. 统一入口：任何"在架判定"路径都必须先经过 require_on_shelf_source() 门禁
#      （K2），校验「在架证据来源」已由用户主动确认（source='user'）且与实现一致；
#      货架引擎因本身即货架口径，证据来源恒为 shelf（仍需在入口声明，勿静默短路）。
#   4. 违规即异常：未确认 / batch 预置 / 与实现不一致 → 运行时 RuntimeError 阻断，
#      并由检查规则 R084 在导出底稿上复核一致性。
# ============================================================

# 统一判定口径的文字定义（供文档/日志/概览引用，避免各模块各自表述漂移）
ON_SHELF_UNIFIED_MEANING = (
    '在架 = 统计时点仍可申购/销售，依据证据来源在时点上筛选代销/货架关系；'
    '证据来源二选一（代销表或货架表）须经用户主动确认，代销起止日期为空=长期有效'
    '（规范 40.3 / 40.4）。'
)


def parse_on_shelf_source(label: Any) -> str:
    """把『在架证据来源』确认项的取值归一化为内部标识。

    兼容两种入参：①中文选项原文（含'代销表/货架表/其他'等字样）；
    ②已归一化的内部标识（consignment/shelf/other）。

    Args:
        label: 确认项取值

    Returns:
        内部标识（consignment / shelf / other）

    Raises:
        ValueError: 无法识别时抛出，提示正确选项。
    """
    if label is None:
        raise ValueError('在架证据来源为空：请通过 AskUserQuestion 让用户确认为代销表/货架表/其他')
    text = str(label).strip()
    for key, code in ON_SHELF_SOURCE_LABEL_TO_CODE.items():
        if key in text:
            return code
    low = text.lower()
    if low in {ON_SHELF_SOURCE_CONSIGNMENT, ON_SHELF_SOURCE_SHELF, ON_SHELF_SOURCE_OTHER}:
        return low
    raise ValueError(
        f'无法识别的在架证据来源：{text!r}（应为 代销表/货架表/其他 之一）'
    )


def require_on_shelf_source(required_source: str) -> str:
    """K2 门禁：在架判定前强制校验『在架证据来源』已由用户主动确认且一致。

    代销表维度做"在架"筛选前，本函数强制要求确认项『在架证据来源』已以
    source='user' 登记（AskUserQuestion + user_confirmation_context 内调用
    register_active_user_confirmed 注册）。未确认 / 与 required 不一致时抛错阻断，
    杜绝代码静默假定数据源（K2：代销表 vs 货架表口径不统一问题）。

    Args:
        required_source: 本次代码实际采用的证据来源（ON_SHELF_SOURCE_* 之一）

    Returns:
        归一化的证据来源标识（与 required_source 相同）

    Raises:
        RuntimeError: 未确认（source 非 'user'）或确认值与 required 不一致。
        ImportError: 非 AI 人工环境（无 confirmation_status）时忽略，按 required 放行。
    """
    # 非 AI 人工终端（无确认模块）不阻断；仅 AI 任务链路强制执行。
    try:
        from confirmation_status import is_item_active_confirmed, get_records
    except ImportError:
        return required_source

    # 严格门禁：仅认 source='user'（AskUserQuestion 主动确认）；batch/default/programmatic 一律不放行。
    if not is_item_active_confirmed(CONFIRM_ITEM_ON_SHELF_SOURCE):
        raise RuntimeError(
            f'在架证据来源门禁拦截：代销在架判定前必须由用户通过 AskUserQuestion '
            f'确认为使用代销表还是货架表，并在 user_confirmation_context 内以 '
            f'source="user" 注册「{CONFIRM_ITEM_ON_SHELF_SOURCE}」。'
        )
    record = get_records().get(CONFIRM_ITEM_ON_SHELF_SOURCE)
    label = getattr(record, 'value', '') if record else ''
    confirmed = parse_on_shelf_source(label)
    if confirmed != required_source:
        raise RuntimeError(
            f'在架证据来源与实现不符：用户确认={confirmed}，本次代销在架判定需要 '
            f'{required_source}。请改用与确认一致的证据来源重新执行，'
            f'或重新 AskUserQuestion 更改「{CONFIRM_ITEM_ON_SHELF_SOURCE}」。'
        )
    return confirmed


# ============================================================
# 销售对象口径：三层维度（母产品 / 子产品·份额 / sub_id）
#
# 库内数据分三层维度：
#   第一层 母产品维度   product_code                     （lh_dc_wealth_product）
#   第二层 子产品/份额  product_code + sale_code          （lh_dc_wealth_sub_product）
#   第三层 sub_id 维度  sub_id
# 一个母产品含 1..N 个子产品（份额），一个子产品含 1..N 个 sub_id。
#
# 销售对象口径（规范 40.1 / 40.5）：
#   - 子产品维度（强制统一）：同一子产品下所有 sub_id 的 customer_type 去重合并，
#     作为该子产品的销售对象，并以合并结果作为筛选条件；
#   - 母产品维度（须用户确认）：母产品的销售对象取
#       ① 初始份额（is_initial=1 的份额）的销售对象；或
#       ② 全部子产品下全部 sub_id 的销售对象去重合并。
# 禁止静默假定母产品维度口径（require_sales_object_mother_caliber 门禁）。
# ============================================================

# 确认项名称（confirmation_checklist『申赎情况确认项』）
CONFIRM_ITEM_SALES_OBJECT_MOTHER_CALIBER = '母产品维度销售对象口径'

# 母产品维度销售对象口径内部标识
SALES_OBJECT_MOTHER_INITIAL = 'initial_share'        # ① 初始份额的
SALES_OBJECT_MOTHER_MERGE_ALL = 'merge_all_sub_ids'  # ② 全部子产品全 sub_id 合并

# 用户可见中文选项 → 内部标识
SALES_OBJECT_MOTHER_LABEL_TO_CODE = {
    '初始份额': SALES_OBJECT_MOTHER_INITIAL,
    '全部合并': SALES_OBJECT_MOTHER_MERGE_ALL,
}

# 合并连接符（与既有销售对象/代销机构合并口径一致）
MERGE_DELIMITER = '、'


def _is_truthy_flag(value) -> bool:
    """判断 is_initial / main_flag 类布尔标记是否为真。"""
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    return s in ('1', '1.0', 'true', 'y', 'yes', '是')


def _flag_score(value) -> int:
    """布尔标记打分（真=1，假/空=0），用于 main_flag 排序。"""
    return 1 if _is_truthy_flag(value) else 0


def _dedupe_join(values) -> str:
    """去重保序后用「、」连接（忽略空值）。"""
    out = []
    for v in values:
        if v is None:
            continue
        s = str(v).strip()
        if not s:
            continue
        if s not in out:
            out.append(s)
    return MERGE_DELIMITER.join(out)


def parse_sales_object_mother_caliber(label: Any) -> str:
    """把『母产品维度销售对象口径』确认项取值归一化为内部标识。

    兼容两种入参：①中文选项原文（含'初始份额/全部合并'字样）；
    ②已归一化的内部标识（initial_share/merge_all_sub_ids）。

    Args:
        label: 确认项取值

    Returns:
        内部标识（initial_share / merge_all_sub_ids）

    Raises:
        ValueError: 无法识别时抛出，提示正确选项。
    """
    if label is None:
        raise ValueError(
            '母产品维度销售对象口径为空：请通过 AskUserQuestion 让用户确认为「初始份额」还是「全部合并」'
        )
    text = str(label).strip()
    for key, code in SALES_OBJECT_MOTHER_LABEL_TO_CODE.items():
        if key in text:
            return code
    low = text.lower()
    if low in (SALES_OBJECT_MOTHER_INITIAL, SALES_OBJECT_MOTHER_MERGE_ALL):
        return low
    raise ValueError(
        f'无法识别的母产品维度销售对象口径：{text!r}（应为 初始份额/全部合并 之一）'
    )


def require_sales_object_mother_caliber(required_caliber: str) -> str:
    """门禁：母产品维度取销售对象前，强制校验口径已由用户主动确认且一致。

    母产品维度下取销售对象前，本函数强制要求确认项『母产品维度销售对象口径』
    已以 source='user' 登记（AskUserQuestion + user_confirmation_context 内调用
    register_active_user_confirmed 注册）。未确认 / 与 required 不一致时抛错阻断，
    杜绝静默假定口径。

    Args:
        required_caliber: 本次代码实际采用的口径（SALES_OBJECT_MOTHER_* 之一）

    Returns:
        归一化的口径标识（与 required_caliber 相同）

    Raises:
        RuntimeError: 未确认（source 非 'user'）或确认值与 required 不一致。
        ImportError: 非 AI 人工环境（无 confirmation_status）时忽略，按 required 放行。
    """
    # 非 AI 人工终端（无确认模块）不阻断；仅 AI 任务链路强制执行。
    try:
        from confirmation_status import is_item_active_confirmed, get_records
    except ImportError:
        return required_caliber

    if not is_item_active_confirmed(CONFIRM_ITEM_SALES_OBJECT_MOTHER_CALIBER):
        raise RuntimeError(
            f'母产品维度销售对象口径门禁拦截：母产品维度取销售对象前必须由用户通过 '
            f'AskUserQuestion 确认为「初始份额」还是「全部合并」，并在 user_confirmation_context '
            f'内以 source="user" 注册「{CONFIRM_ITEM_SALES_OBJECT_MOTHER_CALIBER}」。'
        )
    record = get_records().get(CONFIRM_ITEM_SALES_OBJECT_MOTHER_CALIBER)
    label = getattr(record, 'value', '') if record else ''
    confirmed = parse_sales_object_mother_caliber(label)
    if confirmed != required_caliber:
        raise RuntimeError(
            f'母产品维度销售对象口径与实现不符：用户确认={confirmed}，本次实现需要 '
            f'{required_caliber}。请改用与确认一致的口径，或重新 AskUserQuestion '
            f'更改「{CONFIRM_ITEM_SALES_OBJECT_MOTHER_CALIBER}」。'
        )
    return confirmed


def merge_sales_object_by_dimension(records: List[Dict],
                                    product_dimension: str,
                                    mother_caliber: Optional[str] = None,
                                    value_key: str = 'value') -> Dict:
    """按维度合并销售对象（规范 40.1 / 40.5 的**唯一实现**）。

    三层维度口径（详见模块头部注释）：
      - 子产品维度（DIMENSION_SUB）：组键 = `(product_code, sale_code)`，
        合并该子产品下**所有 sub_id** 的取值（去重保序、「、」连接）；
      - 母产品维度（DIMENSION_PRODUCT）：组键 = `product_code`，
        按 mother_caliber 取值：
          * `SALES_OBJECT_MOTHER_INITIAL`：取代表**初始份额**（is_initial=1，多个时按
            `main_flag DESC, sub_id ASC` 选代表）的销售对象；该母产品无初始份额时
            **回退**合并全部 sub_id；
          * `SALES_OBJECT_MOTHER_MERGE_ALL`：合并该母产品下**全部子产品全部 sub_id** 的取值。

    Args:
        records: 记录列表，每条含 `sub_id` / `product_code` / `sale_code` /
            `is_initial` / `main_flag` / `<value_key>` 键（缺键按空处理）
        product_dimension: 产品维度（DIMENSION_PRODUCT / DIMENSION_SUB）
        mother_caliber: 母产品维度口径（SALES_OBJECT_MOTHER_* 之一，母产品维度必填）
        value_key: 取值字段名（默认 'value'）

    Returns:
        `{组键: 合并值字符串}`：子产品维度键为 `(product_code, sale_code)` 元组，
        母产品维度键为 `product_code` 字符串。

    Raises:
        ValueError: 产品维度非法；或母产品维度未提供合法 mother_caliber。
    """
    if product_dimension not in (DIMENSION_PRODUCT, DIMENSION_SUB):
        raise ValueError(
            f'无效的产品维度: {product_dimension}（应为 {DIMENSION_PRODUCT}/{DIMENSION_SUB}）'
        )
    if product_dimension == DIMENSION_PRODUCT and mother_caliber not in (
            SALES_OBJECT_MOTHER_INITIAL, SALES_OBJECT_MOTHER_MERGE_ALL):
        raise ValueError(
            '母产品维度合并销售对象必须提供 mother_caliber '
            f'（{SALES_OBJECT_MOTHER_INITIAL}/{SALES_OBJECT_MOTHER_MERGE_ALL}）'
        )

    grouped: Dict[Any, List] = {}
    initial_candidates: Dict[str, List] = {}
    for r in records:
        if not isinstance(r, dict):
            continue
        pc = r.get('product_code')
        if pc is None:
            continue
        val = r.get(value_key)
        if product_dimension == DIMENSION_SUB:
            sc = r.get('sale_code')
            grouped.setdefault((str(pc), '' if sc is None else str(sc)), []).append(val)
        else:
            pkey = str(pc)
            grouped.setdefault(pkey, []).append(val)
            # 初始份额候选：is_initial=1 的记录（按 main_flag DESC, sub_id ASC 选代表）
            if _is_truthy_flag(r.get('is_initial')):
                initial_candidates.setdefault(pkey, []).append(
                    (_flag_score(r.get('main_flag')), str(r.get('sub_id') or ''), val)
                )

    result: Dict[Any, str] = {}
    for key, vals in grouped.items():
        if (product_dimension == DIMENSION_PRODUCT
                and mother_caliber == SALES_OBJECT_MOTHER_INITIAL
                and initial_candidates.get(key)):
            # 取代表「初始份额」：main_flag 降序、sub_id 升序后的首条，用其销售对象
            best = sorted(initial_candidates[key], key=lambda t: (-t[0], t[1]))[0]
            result[key] = _dedupe_join([best[2]])
        else:
            result[key] = _dedupe_join(vals)
    return result


# ============================================================
# 购买相关字段（lh_dc_wealth_purchase）
# ============================================================

PURCHASE_FIELDS = {
    'init_subscription_start_amount': '认购起点（元）',
    'init_subscription_inc_amount': '认购递增金额（元）',
    'subscription_start_amount': '申购起点（元）',
    'subscription_inc_amount': '申购递增金额（元）',
    # 销售对象字段
    'customer_type': '销售对象',
    'customer_remark': '销售对象备注',
    # 份额字段（份）
    'min_holding_share': '最低持有份额（份）',
    # 频率/周期字段
    'subscription_frequency_unit': '申购频率单位',
    'subscription_frequency': '申购频率',
    'subscription_period_unit': '申购周期单位',
    'subscription_term': '每次申购期限',
    # 其他字段
    'sales_area': '销售区域',
}

# 购买场景触发关键词
PURCHASE_KEYWORDS = [
    '认购', '申购', '购买', '销售区域', '销售对象',
    '认购起点', '申购起点', '认购递增', '申购递增',
    '认购频率', '认购周期', '最低持有份额',
]


# ============================================================
# 赎回相关字段（lh_dc_wealth_redemption）
# ============================================================

REDEMPTION_FIELDS = {
    # 份额字段（份）
    'max_redemption_share': '单一客户赎回上限（份）',
    'redemption_incremental_shares': '赎回递增份额（份）',
    'min_redemption_share': '最低赎回份额（份）',
    # 频率/周期字段
    'redemption_frequency_unit': '赎回频率单位',
    'redemption_frequency_value': '赎回频率数值',
    'redemption_period_units': '赎回周期单位',
    'redemption_period': '每次赎回期限',
    # 其他字段
    'is_principal_redeemed_one_time': '本金是否一次性赎回',
}

# 赎回场景触发关键词
REDEMPTION_KEYWORDS = [
    '赎回', '赎回起点', '赎回递增', '赎回频率',
    '赎回周期', '最低赎回份额', '本金到账',
]


# ============================================================
# 金额字段标识（用于单位校验）
# ============================================================

AMOUNT_FIELDS = {
    'init_subscription_start_amount',
    'init_subscription_inc_amount',
    'subscription_start_amount',
    'subscription_inc_amount',
}

# 份额字段标识
SHARE_FIELDS = {
    'min_holding_share',
    'min_redemption_share',
    'max_redemption_share',
    'redemption_incremental_shares',
}

# 频率单位字段
FREQUENCY_UNIT_FIELDS = {
    'subscription_frequency_unit',
    'subscription_period_unit',
    'redemption_frequency_unit',
    'redemption_period_units',
}


# ============================================================
# 1. 场景识别
# ============================================================

def identify_scenario(text: str) -> str:
    """识别场景类型

    Args:
        text: 用户需求文本

    Returns:
        场景类型（SCENARIO_DISTRIBUTOR / SCENARIO_PURCHASE / SCENARIO_REDEMPTION / SCENARIO_CUSTOM）

    规则：
        - 包含"货架"、"App"关键词 → 不属于申赎情况自定义场景
        - 包含"代销"关键词 → SCENARIO_DISTRIBUTOR
        - 包含"赎回"关键词 → SCENARIO_REDEMPTION
        - 包含"认购/申购/购买/销售" → SCENARIO_PURCHASE
    """
    text_lower = text.lower().strip()

    # 优先判断赎回（更具体）
    if any(kw in text for kw in REDEMPTION_KEYWORDS):
        return SCENARIO_REDEMPTION

    # 次优判断代销
    if any(kw in text for kw in DISTRIBUTOR_KEYWORDS):
        return SCENARIO_DISTRIBUTOR

    # 再次判断购买
    if any(kw in text for kw in PURCHASE_KEYWORDS):
        return SCENARIO_PURCHASE

    return SCENARIO_CUSTOM


def validate_scenario_matches(scenario: str, fields: List[str]) -> Tuple[bool, str]:
    """验证导出字段与场景匹配性

    Args:
        scenario: 场景类型
        fields: 导出字段列表

    Returns:
        (是否合法, 错误信息)

    规则：
        - 代销机构场景 → 不应导出购买/赎回字段
        - 购买场景 → 不应导出赎回字段
        - 赎回场景 → 不应导出购买字段
    """
    if scenario == SCENARIO_DISTRIBUTOR:
        # 代销机构场景：不应导出购买/赎回字段
        purchase_fields = set(PURCHASE_FIELDS.keys()) - {'sub_id'}  # 排除关联字段
        redemption_fields = set(REDEMPTION_FIELDS.keys()) - {'sub_id'}
        invalid = set(fields) & (purchase_fields | redemption_fields)
        if invalid:
            return False, f'代销机构场景不应导出购买/赎回字段: {invalid}'

    elif scenario == SCENARIO_PURCHASE:
        # 购买场景：不应导出赎回字段
        redemption_fields = set(REDEMPTION_FIELDS.keys()) - {'sub_id'}
        invalid = set(fields) & redemption_fields
        if invalid:
            return False, f'购买场景不应导出赎回字段: {invalid}'

    elif scenario == SCENARIO_REDEMPTION:
        # 赎回场景：不应导出购买字段
        purchase_fields = set(PURCHASE_FIELDS.keys()) - {'sub_id'}
        invalid = set(fields) & purchase_fields
        if invalid:
            return False, f'赎回场景不应导出购买字段: {invalid}'

    return True, ''


# ============================================================
# 2. sub_id 收集（不应用 is_initial/main_flag 筛选）
# ============================================================

def build_sub_id_query_sql(product_dimension: str,
                            product_code: str,
                            sale_code: Optional[str] = None,
                            sub_product_table: str = 'lh_dc_wealth_sub_product') -> str:
    """构建 sub_id 收集 SQL（不应用 is_initial 和 main_flag 筛选）

    Args:
        product_dimension: 产品维度（product/sub）
        product_code: 登记编码
        sale_code: 发行机构销售代码（子产品维度必填）
        sub_product_table: 子产品表名

    Returns:
        SQL 语句
    """
    if product_dimension == DIMENSION_PRODUCT:
        # 母产品维度：仅 product_code
        return f"""
        SELECT s.sub_id
        FROM {sub_product_table} s
        WHERE s.product_code = ?
          AND s.valid = 1
        -- 不筛选 is_initial 和 main_flag（申赎情况专用）
        """.strip()
    else:
        # 子产品维度：product_code + sale_code
        if not sale_code:
            raise ValueError('子产品维度必须提供 sale_code')
        return f"""
        SELECT s.sub_id
        FROM {sub_product_table} s
        WHERE s.product_code = ?
          AND s.sale_code = ?
          AND s.valid = 1
        -- 不筛选 is_initial 和 main_flag（申赎情况专用）
        """.strip()


# ============================================================
# 3. 数据合并（"、"连接，去重保序）
# ============================================================

def resolve_sales_object_product_keys(db, customer_types, logger=None) -> List[Tuple[str, str]]:
    """销售对象筛选：解析命中指定销售对象的产品键集合（产品级判断，规范 40.1）

    依据《数据提取规范》规范 40.1，销售对象筛选为**产品级判断**：
      - 从 `lh_dc_wealth_purchase` 找出 `customer_type IN (目标类型)` 的 sub_id；
      - 关联 `lh_dc_wealth_sub_product` 得到这些 sub_id 所属的产品键 `(product_code, sale_code)`；
      - 返回去重后的产品键列表（一个产品下任一 sub_id 命中即入选）。

    后续流程（由调用方执行）：
      1. 基础信息查询按产品键白名单限制（保留命中产品下的**所有**子产品，
         不按 main_flag / is_initial 过滤，见 query_engine.product_keys_whitelist）；
      2. 对符合条件的数据按 `main_flag DESC, is_initial DESC, sub_id ASC` 排序；
      3. 取排序后第一条 sub_id 作为该产品的代表性子产品 ID，用于匹配其他字段。

    Args:
        db: mydb_module 数据库连接（dbname='lh_dc_wealth_investment'）
        customer_types: 销售对象类型列表（如 [2, 3, 8]，对应 机构客户(不含同业)/同业客户/机构其他限制）
        logger: 日志对象（可选）

    Returns:
        去重保序的产品键列表 [(product_code, sale_code), ...]
    """
    if not customer_types:
        return []
    ct_in = ','.join(str(int(x)) for x in customer_types)
    sql = (
        f'SELECT DISTINCT s.product_code, s.sale_code '
        f'FROM lh_dc_wealth_purchase p '
        f'JOIN lh_dc_wealth_sub_product s ON p.sub_id = s.sub_id '
        f'WHERE p.valid = 1 AND p.customer_type IN ({ct_in}) AND s.valid = 1'
    )
    rows = db.read_data(sql) or []
    keys = []
    seen = set()
    for r in rows:
        pc = r.get('product_code')
        sc = r.get('sale_code')
        if pc is None:
            continue
        sc = sc if sc is not None else ''
        k = (str(pc), str(sc))
        if k not in seen:
            seen.add(k)
            keys.append(k)
    if logger:
        logger.info(f'[销售对象筛选 规范40.1] customer_type IN ({ct_in}) 命中产品键 {len(keys)} 个')
    return keys


def merge_distributor_by_dimension(records: List[Dict],
                                   product_dimension: str = DIMENSION_SUB,
                                   value_key: str = 'org_abbreviation',
                                   order_key: str = 'org_id') -> Dict:
    """按维度合并代销机构（规范 40 / 40.6 的**唯一实现**）。

    口径（与用户 2026-11-11 明确要求一致）：
      - 子产品维度（DIMENSION_SUB）：组键 = `(product_code, sale_code)`；
      - 母产品维度（DIMENSION_PRODUCT）：组键 = `product_code`，
        必须汇总该母产品下**全部有效份额（`valid=1`）的全部 sub_id** 的代销机构，
        去重后按机构ID升序、用中文顿号「、」连接成单个单元格。
        不得只取代表性子产品（那会漏掉只在副份额上架的销售渠道）。

    Args:
        records: 记录列表，每条含 `sub_id` / `product_code` / `sale_code` /
            `<value_key>` / `<order_key>` 键（缺键按空处理）
        product_dimension: 产品维度（DIMENSION_PRODUCT / DIMENSION_SUB）
        value_key: 取值字段名（默认 'org_abbreviation'）
        order_key: 排序键字段名（默认 'org_id'，保证输出稳定）

    Returns:
        `{组键: 合并值字符串}`：子产品维度键为 `(product_code, sale_code)` 元组，
        母产品维度键为 `product_code` 字符串。

    Raises:
        ValueError: 产品维度非法。
    """
    if product_dimension not in (DIMENSION_PRODUCT, DIMENSION_SUB):
        raise ValueError(
            f'无效的产品维度: {product_dimension}（应为 {DIMENSION_PRODUCT}/{DIMENSION_SUB}）'
        )

    grouped: Dict[Any, Dict[str, Any]] = {}
    for r in records:
        if not isinstance(r, dict):
            continue
        pc = r.get('product_code')
        if pc is None:
            continue
        val = r.get(value_key)
        if val is None or str(val).strip() == '':
            continue
        if product_dimension == DIMENSION_SUB:
            sc = r.get('sale_code')
            key: Any = (str(pc), '' if sc is None else str(sc))
        else:
            key = str(pc)
        bucket = grouped.setdefault(key, {})
        name = str(val).strip()
        # 同名机构保留最小排序键，保证稳定
        okey = str(r.get(order_key) if r.get(order_key) is not None else '')
        if name not in bucket or okey < bucket[name]:
            bucket[name] = okey

    return {
        key: '、'.join(name for name, _ in sorted(bucket.items(), key=lambda t: (t[1], t[0])))
        for key, bucket in grouped.items()
    }


def merge_distributor_values(df_records: List[Dict]) -> Dict[str, str]:
    """合并代销机构数据

    Args:
        df_records: 代销机构原始记录列表，每个记录包含 sub_id, org_abbreviation 等字段

    Returns:
        按 sub_id 合并的字典 {sub_id: "机构1、机构2、..."}

    规则：
        - 同一 sub_id 的多个机构用"、"连接
        - 去重保序
        - 跳过空值
    """
    sub_id_values: Dict[str, List[str]] = {}

    for record in df_records:
        sub_id = record.get('sub_id')
        org_name = record.get('org_abbreviation')
        if not sub_id or not org_name:
            continue

        if sub_id not in sub_id_values:
            sub_id_values[sub_id] = []

        if org_name not in sub_id_values[sub_id]:
            sub_id_values[sub_id].append(org_name)

    return {sub_id: '、'.join(values) for sub_id, values in sub_id_values.items()}


def merge_by_field(df_records: List[Dict], field: str,
                    preserve_order: bool = True) -> Dict[str, str]:
    """按字段合并数据（"、"连接）

    Args:
        df_records: 原始记录列表
        field: 要合并的字段名
        preserve_order: 是否保持原始顺序

    Returns:
        按 sub_id 合并的字典 {sub_id: "value1、value2、..."}
    """
    sub_id_values: Dict[str, List[str]] = {}

    for record in df_records:
        sub_id = record.get('sub_id')
        value = record.get(field)
        if not sub_id or value is None or value == '':
            continue

        value_str = str(value)

        if sub_id not in sub_id_values:
            sub_id_values[sub_id] = []

        if preserve_order:
            if value_str not in sub_id_values[sub_id]:
                sub_id_values[sub_id].append(value_str)
        else:
            sub_id_values[sub_id].append(value_str)

    return {sub_id: '、'.join(values) for sub_id, values in sub_id_values.items()}


# ============================================================
# 4. 单位转换
# ============================================================

def convert_frequency_unit(value: Any) -> str:
    """申购赎回频率单位转换（数字 → 中文）

    Args:
        value: 数字字段值（1/2/3/4/5）

    Returns:
        中文单位（天/周/月/季/年）
    """
    if value is None:
        return ''
    try:
        key = int(value)
        return FREQUENCY_UNIT_DICT.get(key, str(value))
    except (ValueError, TypeError):
        return str(value)


def convert_amount_field(value: Any) -> str:
    """金额字段格式化（元 → 带"元"后缀的字符串）

    Args:
        value: 金额数值（元）

    Returns:
        格式化后的字符串
    """
    if value is None:
        return ''
    try:
        return f'{float(value):.2f}'
    except (ValueError, TypeError):
        return str(value)


def convert_share_field(value: Any) -> str:
    """份额字段格式化（份 → 带"份"后缀的字符串）

    Args:
        value: 份额数值

    Returns:
        格式化后的字符串
    """
    if value is None:
        return ''
    try:
        return f'{float(value):.2f}'
    except (ValueError, TypeError):
        return str(value)


def convert_all_frequency_units_in_record(record: Dict) -> Dict:
    """转换记录中所有频率单位字段

    Args:
        record: 数据记录

    Returns:
        转换后的记录
    """
    result = dict(record)
    for field in FREQUENCY_UNIT_FIELDS:
        if field in result:
            result[field] = convert_frequency_unit(result[field])
    return result


# ============================================================
# 5. 字段筛选
# ============================================================

def get_fields_by_scenario(scenario: str) -> List[str]:
    """根据场景获取默认字段列表

    Args:
        scenario: 场景类型

    Returns:
        字段列表（数据库字段名）
    """
    if scenario == SCENARIO_DISTRIBUTOR:
        return list(DISTRIBUTOR_FIELDS.keys())
    elif scenario == SCENARIO_PURCHASE:
        return list(PURCHASE_FIELDS.keys())
    elif scenario == SCENARIO_REDEMPTION:
        return list(REDEMPTION_FIELDS.keys())
    else:
        return []


def filter_fields_by_user_request(available_fields: List[str],
                                   user_requested_fields: List[str]) -> List[str]:
    """根据用户要求筛选字段

    Args:
        available_fields: 可用字段列表
        user_requested_fields: 用户明确要求的字段列表

    Returns:
        筛选后的字段列表（保留用户要求的字段顺序）

    规则：
        - 仅导出用户明确要求的字段
        - 未要求的字段不得导出
    """
    if not user_requested_fields:
        return available_fields

    available_set = set(available_fields)
    filtered = [f for f in user_requested_fields if f in available_set]
    return filtered


# ============================================================
# 6. 列名转换
# ============================================================

def get_column_label(field: str) -> str:
    """获取字段的中文列名

    Args:
        field: 数据库字段名

    Returns:
        中文列名
    """
    # 优先在 3 个字段字典中查找
    for fields_dict in [DISTRIBUTOR_FIELDS, PURCHASE_FIELDS, REDEMPTION_FIELDS]:
        if field in fields_dict:
            return fields_dict[field]

    # 未找到时使用字段名本身
    return field


def get_column_labels(fields: List[str]) -> Dict[str, str]:
    """批量获取字段的中文列名

    Args:
        fields: 字段列表

    Returns:
        字段 → 中文列名的映射
    """
    return {field: get_column_label(field) for field in fields}


# ============================================================
# 7. 销售对象联动校验
# ============================================================

def validate_customer_type_2fields(fields: List[str]) -> Tuple[bool, str]:
    """验证销售对象字段联动导出

    Args:
        fields: 导出字段列表

    Returns:
        (是否合法, 错误信息)

    规则：
        - 当导出 customer_type 时，必须同时导出 customer_remark
        - 当导出 customer_remark 时，必须同时导出 customer_type
    """
    has_customer_type = 'customer_type' in fields
    has_customer_remark = 'customer_remark' in fields

    if has_customer_type and not has_customer_remark:
        return False, '导出销售对象时必须同时导出 customer_remark'
    if has_customer_remark and not has_customer_type:
        return False, '导出销售对象备注时必须同时导出 customer_type'

    return True, ''


# ============================================================
# 8. 字段单位校验
# ============================================================

def validate_amount_field_label(label: str) -> bool:
    """验证金额字段列名是否包含"（元）"标识

    Args:
        label: 列名

    Returns:
        是否合法
    """
    return label.endswith('（元）')


def validate_share_field_label(label: str) -> bool:
    """验证份额字段列名是否包含"（份）"标识

    Args:
        label: 列名

    Returns:
        是否合法
    """
    return label.endswith('（份）')


def validate_field_labels(fields: List[str]) -> Tuple[bool, List[str]]:
    """验证所有字段的列名规范

    Args:
        fields: 字段列表

    Returns:
        (是否合法, 错误信息列表)
    """
    errors = []
    for field in fields:
        label = get_column_label(field)
        if field in AMOUNT_FIELDS and not validate_amount_field_label(label):
            errors.append(f'金额字段 {field} 列名应包含"（元）"标识')
        if field in SHARE_FIELDS and not validate_share_field_label(label):
            errors.append(f'份额字段 {field} 列名应包含"（份）"标识')

    return len(errors) == 0, errors


# ============================================================
# 9. SQL 校验
# ============================================================

def validate_sql_no_is_initial_main_flag_filter(sql: str) -> Tuple[bool, List[str]]:
    """验证 SQL 不包含 is_initial 和 main_flag 筛选

    Args:
        sql: SQL 语句

    Returns:
        (是否合法, 错误信息列表)

    规则：申赎情况导出时，sub_id 收集不应应用 is_initial / main_flag 筛选
    """
    errors = []
    sql_lower = sql.lower()

    # 排除注释
    sql_clean = re.sub(r'--.*$', '', sql_lower, flags=re.MULTILINE)

    if re.search(r'\bis_initial\s*=', sql_clean):
        errors.append('申赎情况导出 SQL 不应包含 is_initial 筛选条件')
    if re.search(r'\bmain_flag\s*=', sql_clean):
        errors.append('申赎情况导出 SQL 不应包含 main_flag 筛选条件')

    return len(errors) == 0, errors


# ============================================================
# 10. 销售区域中文化（区域码 → 中文，v1.4 新增）
#     共享唯一实现：批量适配器与通用链路复用，避免两处口径漂移。
# ============================================================

# 全国 34 个省级区域编码（含港澳台）
ALL_PROVINCE_CODES = frozenset({
    '110000', '120000', '130000', '140000', '150000',
    '210000', '220000', '230000',
    '310000', '320000', '330000', '340000', '350000', '360000', '370000',
    '410000', '420000', '430000', '440000', '450000', '460000',
    '500000', '510000', '520000', '530000', '540000',
    '610000', '620000', '630000', '640000', '650000',
    '710000', '810000', '820000',
})

# 港澳台（香港 810000 / 澳门 820000 / 台湾 710000）合并展示为「港澳台」
SAR_TW_CODES = frozenset({'710000', '810000', '820000'})

# 缺失省级区域 ≤ 该阈值时用「全国（除…）」简写
AREA_MISSING_INLINE_MAX = 4

# 省级名后缀（依次去除）与民族后缀
_AREA_NAME_SUFFIXES = ('特别行政区', '自治区', '省', '市')
_AREA_NAME_ETHNIC_SUFFIXES = ('壮族', '回族', '维吾尔')


def short_province_name(name: str) -> str:
    """省级名称简写：去「特别行政区/自治区/省/市」后缀及民族后缀。

    例：新疆维吾尔自治区→新疆、广西壮族自治区→广西、香港特别行政区→香港。
    """
    s = str(name or '').strip()
    for suf in _AREA_NAME_SUFFIXES:
        if s.endswith(suf):
            s = s[:-len(suf)]
            break
    for eth in _AREA_NAME_ETHNIC_SUFFIXES:
        if s.endswith(eth):
            s = s[:-len(eth)]
            break
    return s


def load_area_name_map(db, logger=None) -> Dict[str, str]:
    """从 lh_wealth_area 读取区域码→名称映射 {area_code: area_name}（valid=1）。

    读取失败返回空 dict（调用方按区域码原样展示即可）。
    """
    area_map: Dict[str, str] = {}
    try:
        rows = db.read_data(
            "SELECT area_code, area_name FROM lh_wealth_area WHERE valid=1") or []
        for ar in rows:
            if isinstance(ar, dict):
                area_map[str(ar.get('area_code'))] = ar.get('area_name')
            else:
                area_map[str(ar[0])] = ar[1]
    except Exception as e:
        if logger:
            logger.warn(f'[销售区域] 读取 lh_wealth_area 失败: {e}')
    return area_map


def format_sales_area(raw_value, area_map: Optional[Dict[str, str]] = None) -> str:
    """销售区域编码清单 → 中文（唯一共享口径，v1.4）。

    规则（2026-09-10 统一）：
      - 覆盖全部 34 个省级区域（含港澳台）→ ``全国``；
      - 缺失 ≤ ``AREA_MISSING_INLINE_MAX``(4) 个 → ``全国（除…）``，
        港澳台三地合并为「港澳台」（如 ``全国（除港澳台）``、``全国（除港澳台、新疆）``）；
      - 缺失 > 4 个 → 列举已覆盖省份名称；
      - 省级名一律简写（见 :func:`short_province_name`）。

    Args:
        raw_value: 逗号分隔的区域码字符串（``lh_dc_wealth_purchase.sales_area`` 原值）
        area_map: {area_code: area_name} 映射；缺省或未命中时以区域码原样显示
    """
    if not raw_value or not str(raw_value).strip():
        return ''
    area_map = area_map or {}
    codes = [c.strip() for c in str(raw_value).split(',') if c.strip()]
    if not codes:
        return ''

    names: List[str] = []
    for code in codes:
        name = short_province_name(area_map.get(code, code))
        if name not in names:
            names.append(name)

    province_selected = set(codes) & ALL_PROVINCE_CODES
    missing = ALL_PROVINCE_CODES - province_selected
    if not missing:
        return '全国'
    if len(missing) <= AREA_MISSING_INLINE_MAX:
        parts: List[str] = []
        if missing & SAR_TW_CODES:
            parts.append('港澳台')
        parts += [short_province_name(area_map.get(mc, mc))
                  for mc in sorted(missing - SAR_TW_CODES)]
        return f'全国（除{"、".join(parts)}）'
    return '、'.join(names)


__version__ = '1.5.0'
