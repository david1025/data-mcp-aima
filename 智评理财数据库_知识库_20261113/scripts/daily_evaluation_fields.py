#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
daily_evaluation_fields - 每日评价结果业务主题 - 字段定义与目录分类

版本: v1.7.0
最后更新: 2026-10-10（人工业务分类全量同步；可选大类动态生成）
创建日期: 2026-08-11

用途:
    提供每日评价结果业务主题的字段定义、目录分类与维度筛选规则。

数据源:
    Elasticsearch 7.17 @ http://172.17.83.197:9200

业务目录（业务目录 = ES 评价索引家族分类 + 输出时的可选过滤维度）:
    - 基础信息目录:    evaluates                （主索引，产品基础信息）
    - 业绩指标目录:    evaluates_performance    （业绩指标，按时间窗口）
    - 资产配置目录:    evaluates_asset          （资产配置上下限）
    - 交易规则目录:    evaluates_trade          （交易规则）
    - 费用信息目录:    evaluates_fee            （费用信息）
    - 投资经理目录:    evaluates_manager        （投资经理信息）
    - 同类对比目录:    evaluates_peer           （同类产品对比）
    - 回撤明细目录:    evaluates_drawdown_detail（回撤/破净明细）
    - 评价评分目录:    evaluates_score          （评价评分）
    - 预测数据目录:    evaluates_prediction     （预测数据）

用户可选目录:
    导出时由用户通过 confirmation 选取需要包含的目录（1-N 个），
    未选取的目录字段不会进入输出，避免一次性输出 1400+ 列。

v1.3 新增（业务大类/业务主题强制选择与字段过滤）:
    - BUSINESS_CATEGORIES（16 类）/ BUSINESS_TOPICS（18 个）：业务分类常量
    - MANDATORY_EXPORT_FIELDS：强制导出项（豁免"未关联业务大类字段过滤"）
    - require_business_selection / should_keep_field_by_business / filter_records_by_business
      对应《每日评价结果导出底层逻辑.md》§4.6（v1.3 强制选择 + 字段过滤 + 校验）。

v1.4（2026-08-20，依据最新《ES评价数据库_字段清单_业务视角.xlsx》）:
    - 字段清单列 I 由"业务主题"更名为"业务小类"（38 个小类，避免与数据库业务主题混淆），
      es_field_business_map 生成常量更名为 FIELD_BUSINESS_SUB_CATEGORY；
    - BUSINESS_TOPICS（18 个旧主题）→ BUSINESS_SUB_CATEGORIES（38 个小类）；
    - 新增评分组合强制选择：SCORE_PAIR_OPTIONS（收益/风险/综合"评分+评分击败"三选≥1，§4.7），
      每个组合 6 字段按固定顺序输出（模型评分→同类跑赢比率→一级分档→一级分档同类跑赢比率→二级分档→二级分档同类跑赢比率）；
    - 新增辅助业务小类选择：AUXILIARY_SUB_CATEGORIES（排除 6 个评分类后的 32 个小类，分批呈现）+
      关键词模糊匹配 match_sub_categories_by_keywords（字段名部分匹配 + 业务小类名语义关联），
      匹配到的小类提供"全字段 / 指定字段（推荐）"两选项；
    - 旧"业务主题"兼容：LEGACY_TOPIC_TO_SUB_CATEGORIES 将旧主题名映射到新业务小类（如 评价评分 → 各评分/击败/效果小类）。
"""

__version__ = '1.7.0'


# ============================================================
# 业务目录常量
# ============================================================

# ES category 短名 -> 业务目录中文名
CATEGORY_CN_NAME = {
    'main': '基础信息目录',
    'performance': '业绩指标目录',
    'asset': '资产配置目录',
    'trade': '交易规则目录',
    'fee': '费用信息目录',
    'manager': '投资经理目录',
    'peer': '同类对比目录',
    'drawdown_detail': '回撤明细目录',
    'score': '评价评分目录',
    'prediction': '预测数据目录',
}

# 所有可选取的业务目录（不包含 field_mapping 元数据索引）
ALL_CATEGORIES = list(CATEGORY_CN_NAME.keys())

# 默认目录（基础信息 + 评价评分 + 业绩指标 + 预测）
DEFAULT_CATEGORIES = ['main', 'score', 'performance', 'prediction']


# ============================================================
# 字段定义
# ============================================================

# 基础信息字段（v1.2 重构，二次问题分析报告问题 2/3/5）
#   产品范围与基础信息以 **MySQL 基础库（lh_dc_wealth_sub_product）** 为准：
#     - 产品实际成立日期/产品实际结束日期/实际募集情况说明 由 MySQL 提供（ES 无 actual_* 字段）
#     - 中文列名直接作为导出列名（来自 mysql_query_basic_info 返回）
MYSQL_BASIC_FIELDS = [
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额', '子产品主标识',
]

# 主索引（ES evaluates）锚点字段 —— 仅取"同类产品类型"分类锚点
#   v1.2：产品状态/规模/净值/回撤/胜率等无关字段全部剔除（参考 Excel 8 类业务表均不含）
MAIN_ES_FIELDS = [
    'peerProductType',        # 同类产品类型
    'peerSameTermProductType',  # 同类同期限产品类型
]

# 兼容别名：ES 主索引字段（供 _build_main_source_whitelist 等历史引用）
# 主键英文名 + 同类产品类型锚点（基础信息字段由 MySQL 基础库提供，不走 ES 主索引）
MAIN_FIELDS = ['productId', 'subId'] + list(MAIN_ES_FIELDS)

# 输出列序（v1.2 固定，二次问题分析报告问题 1）：
#   主键 → 基础信息 → 同类产品类型 → 同类同期限产品类型 → 评价数据（评分）
# 其中基础信息/主键为中文列名（MySQL），同类类型/评分为 ES 字段（导出时中文化）
OUTPUT_BASIC_ORDER = [
    '产品ID', '子产品ID', '登记编码', '发行机构销售代码',
    '母产品名称', '子产品名称',
    '发行机构类型', '发行机构',
    '募集方式', '产品实际成立日期', '产品实际结束日期',
    '实际募集情况说明',
    '风险等级', '投资性质', '投资性质二级',
    '开放类型', '募集币种', '最短持有期限（天）',
    '是否初始份额', '是否多份额', '子产品主标识',
]
OUTPUT_ES_ANCHOR_ORDER = ['peerProductType', 'peerSameTermProductType']

# 日期字段（导出时解析为 datetime + yyyy-mm-dd 格式，二次问题分析报告问题 4）
DATE_FIELDS_CN = {'产品实际成立日期', '产品实际结束日期'}
DATE_FIELDS_ES = frozenset({'productEstablishDate', 'productEndDate',
                            'subShareEstablishDate', 'subShareEndDate',
                            'rawLatestNavDate', 'scaleDate'})

# 评价评分目录 - 评价结果核心字段（v1.2 按收益/风险/综合三类组织，
#   二次问题分析报告问题 6：对应参考 Excel 收益/风险/综合评价结果表）
# 2026-08-21 修复：MySQL 侧不存在 *_daily_evaluation_result 表（真实库核验零匹配），
#   实际数据表为 lh_dc_wealth_return/risk/comprehesive_evaluation_data（评价数据表）
#   及对应 *_evaluation_score1~3（评分表）；此处注释改为真实表名。
# 归组顺序（严禁调整，用户确认 2026-08-20）：收益评价 → 风险评价 → 综合评价。
#   综合评价（价值）固定置于收益、风险之后；评价结果类整体在输出中前置，突出评价结果与价值。
#   关联常量：SCORE_CATEGORY_CN / SCORE_SCOPE_OPTIONS / SCORE_PAIR_ORDER / SCORE_FIELD_BUSINESS_CATEGORY
#           / BUSINESS_CATEGORY_OUTPUT_ORDER（收益1 → 风险2 → 综合3，均为"收益→风险→综合"）。
SCORE_CATEGORY_MAP = {
    # 收益评价（lh_dc_wealth_return_evaluation_data / lh_dc_wealth_return_evaluation_score1~3）
    'return': [
        'returnQuantitativeIndicatorScore',   # 收益量化指标评分
        'absoluteReturnPerformanceScore',     # 绝对收益表现评分
        'strategyReturnPerformanceScore',     # 策略收益表现评分
        'issuerPerformanceScore',             # 发行机构表现评分
        'macroEconomicPerformanceScore',      # 宏观经济表现评分
        'issuerScore',                        # 发行机构评分
    ],
    # 风险评价（lh_dc_wealth_risk_evaluation_data / lh_dc_wealth_risk_evaluation_score1~3）
    'risk': [
        'drawdownPerformanceScore',           # 回撤表现评分
        'volatilityPerformanceScore',         # 波动表现评分
        'belowNavRateScore',                  # 破净率评分
        'riskLevelScore',                     # 风险等级评分
        'productRiskScore',                   # 产品风险评分
        'informationDisclosureScore',         # 信息披露情况评分
        'investorLiquidityRiskScore',         # 投资者流动性风险评分
        'strategyRiskCharacteristicScore',    # 策略风险特征评分
        'riskQuantitativeIndicatorScore',     # 风险定量指标评分
        'industryPolicyScore',                # 行业政策评分
        'industryRiskScore',                  # 行业风险评分
        'publicOpinionRiskScore',             # 舆情风险评分
        'productTermMatchScore',              # 产品期限匹配度评分（参考表风险评价结果表）
    ],
    # 综合评价（lh_dc_wealth_comprehesive_evaluation_data / lh_dc_wealth_comprehesive_evaluation_score1~3）
    'comprehensive': [
        'strategyComprehensiveEvaluationScore',   # 策略综合评价评分
        'strategyQualitativeEvaluationScore',     # 策略定性评价评分
        'comprehensiveQuantitativeIndicatorScore',  # 综合定量指标评分
        'comprehensiveQualitativeIndicatorScore',   # 综合定性指标评分
        'managementScaleScore',                   # 管理规模评分
        'scaleManagementCapabilityScore',         # 规模管理能力评分
        'returnPredictionScore',                  # 收益预测评分
        'riskPredictionScore',                    # 风险预测评分
    ],
}

SCORE_CATEGORY_CN = {
    'return': '收益评价',
    'risk': '风险评价',
    'comprehensive': '综合评价',
}

# 全部评分字段（三类合并，去重保序）
SCORE_FIELDS = []
for _cat_fields in SCORE_CATEGORY_MAP.values():
    for _f in _cat_fields:
        if _f not in SCORE_FIELDS:
            SCORE_FIELDS.append(_f)

# 评分结果范围确认项取值（v1.2 新增）：全部 / 收益评价 / 风险评价 / 综合评价
SCORE_SCOPE_ALL = '全部评分结果'
SCORE_SCOPE_OPTIONS = (
    ('all', SCORE_SCOPE_ALL),
    ('return', '收益评价'),
    ('risk', '风险评价'),
    ('comprehensive', '综合评价'),
)

# 业绩指标目录 - 业绩核心字段
# 业绩指标按 {period}_{metric} 模式动态生成，仅精选关键字段
PERFORMANCE_CORE_PERIODS = ['1m', '3m', '6m', '1y', 'sinceInception']
PERFORMANCE_CORE_METRICS = ['annualizedReturn', 'maxDrawdown', 'sharpeRatio',
                            'calmarRatio', 'volatility']
PERFORMANCE_FIELDS_TEMPLATE = [
    f'{period}_{metric}' for period in PERFORMANCE_CORE_PERIODS
    for metric in PERFORMANCE_CORE_METRICS
]

# 业绩指标评分（_score 后缀）
# ES 字段一致性核查报告问题 3（2026-08-11）：_score 字段并非全周期存在，
#   实际仅 3m/6m/1y/sinceInception 存在评分（1m/2y/3y/ytd 无 _score，7d 仅 annualizedReturn）
PERFORMANCE_SCORE_PERIODS = ['3m', '6m', '1y', 'sinceInception']
PERFORMANCE_SCORE_METRICS = ['annualizedReturn', 'maxDrawdown', 'sharpeRatio']
PERFORMANCE_SCORE_FIELDS = [
    f'{period}_{metric}_score'
    for period in PERFORMANCE_SCORE_PERIODS
    for metric in PERFORMANCE_SCORE_METRICS
]

# 回撤明细目录 - 关键指标
DRAWDOWN_CORE_PERIODS = ['1m', '3m', '6m', '1y']
DRAWDOWN_CORE_METRICS = [
    'drawdownCount', 'belowNavCount', 'belowNavDrawdownCount',
    'reachBenchmarkRate', 'excessReturnRate',
    'drawdownDaysRatio', 'belowNavDaysRatio',
    'avgDrawdownDays', 'avgRecoveryDays',
    'maxDrawdownDays', 'maxRecoveryDays',
]
DRAWDOWN_FIELDS_TEMPLATE = [
    f'{period}_{metric}' for period in DRAWDOWN_CORE_PERIODS
    for metric in DRAWDOWN_CORE_METRICS
]

# 同类对比目录 - 关键分位
# ES 字段一致性核查报告问题 5（2026-08-11）：rank/beatRate 排名聚合并非全周期存在，
#   实际仅 1y/3m/6m/7d/lastOpenCycle/sinceInception 含排名类聚合；
#   3y 只有分位数聚合（_peer/_peerSameTerm 的 max/min/mean/median/p25/p75）
PEER_CORE_PERIODS = ['1y', '3y']
PEER_CORE_METRICS = ['annualizedReturn', 'maxDrawdown', 'sharpeRatio']
# 分位数后缀：1y/3y 都存在
PEER_QUANTILE_SUFFIXES = ['_peer_p25', '_peer_median', '_peer_p75']
# 排名类后缀：仅 1y 存在（3y 无 rank/beatRate）
PEER_RANK_SUFFIXES = ['_peer_rank', '_peer_beatRate', '_peerSameTerm_rank']
PEER_FIELDS_TEMPLATE = (
    [f'{p}_{m}{s}'
     for p in PEER_CORE_PERIODS
     for m in PEER_CORE_METRICS
     for s in PEER_QUANTILE_SUFFIXES]
    + [f'1y_{m}{s}'
       for m in PEER_CORE_METRICS
       for s in PEER_RANK_SUFFIXES]
)

# 预测数据目录 - 全部字段（9 预测类型 × 4 聚合）
PREDICTION_TYPES = [
    'returnPredictionModelScore', 'returnPredictionTier1', 'returnPredictionTier2',
    'riskPredictionModelScore', 'riskPredictionTier1', 'riskPredictionTier2',
    'comprehensivePredictionModelScore', 'comprehensivePredictionTier1',
    'comprehensivePredictionTier2',
]
PREDICTION_SUFFIXES = ['_rank', '_peerRank', '_beatRate', '_peerBeatRate']
PREDICTION_FIELDS = [
    f'{pt}{sfx}' for pt in PREDICTION_TYPES for sfx in PREDICTION_SUFFIXES
]

# 资产配置目录 - 全部字段
ASSET_FIELDS = [
    'monetaryAssetLowerLimit', 'monetaryAssetUpperLimit',
    'fixedIncomeAssetLowerLimit', 'fixedIncomeAssetUpperLimit',
    'standardDebtAssetLowerLimit', 'standardDebtAssetUpperLimit',
    'nonStandardDebtAssetLowerLimit', 'nonStandardDebtAssetUpperLimit',
    'equityAssetLowerLimit', 'equityAssetUpperLimit',
    'commodityDerivativeAssetLowerLimit', 'commodityDerivativeAssetUpperLimit',
    'otherAssetLowerLimit', 'otherAssetUpperLimit',
]

# 交易规则目录 - 关键字段
TRADE_FIELDS = [
    'subscriptionStartPoint', 'subscriptionIncrementAmount',
    'purchaseStartPoint', 'purchaseIncrementAmount',
    'minHoldingShare', 'minRedemptionShare',
    'isPledgeable', 'isTransferable', 'isEmergencyRedeemable',
    'isOpenPurchaseDuringPeriod', 'isOpenRedemptionDuringPeriod',
    'benchmarkForm', 'benchmarkLowerLimit', 'benchmarkUpperLimit', 'benchmarkMedian',
]

# 费用信息目录 - 关键字段
FEE_FIELDS = [
    'feeDate',
    'salesFee', 'fixedManagementFee', 'custodyFee',
    'subscriptionFee', 'purchaseFee', 'redemptionFee',
    'subscriptionAndPurchaseAndRedemptionFee',
    'salesAndManagementAndCustodyFee',
    'floatingFeeDate',
]

# 投资经理目录 - 关键字段
MANAGER_FIELDS = [
    'investmentManager1', 'investmentManager2', 'investmentManager3',
    'investmentManagerCount', 'investmentManagerHighestEducation',
    'investmentManagerTenure', 'investmentManagerChangeCount',
]


# ============================================================
# 目录 -> 字段列表
# ============================================================

CATEGORY_FIELD_MAP = {
    'main': MAIN_FIELDS,
    'score': SCORE_FIELDS,
    'performance': PERFORMANCE_FIELDS_TEMPLATE + PERFORMANCE_SCORE_FIELDS,
    'prediction': PREDICTION_FIELDS,
    'drawdown_detail': DRAWDOWN_FIELDS_TEMPLATE,
    'peer': PEER_FIELDS_TEMPLATE,
    'asset': ASSET_FIELDS,
    'trade': TRADE_FIELDS,
    'fee': FEE_FIELDS,
    'manager': MANAGER_FIELDS,
}


def get_category_field_count(category):
    """获取某目录的字段数（动态字段按模板展开计算）"""
    fields = CATEGORY_FIELD_MAP.get(category, [])
    if category == 'performance':
        return len(PERFORMANCE_FIELDS_TEMPLATE) + len(PERFORMANCE_SCORE_FIELDS)
    if category == 'drawdown_detail':
        return len(DRAWDOWN_FIELDS_TEMPLATE)
    if category == 'peer':
        return len(PEER_FIELDS_TEMPLATE)
    if category == 'prediction':
        return len(PREDICTION_FIELDS)
    return len(fields)


def get_all_fields_for_categories(categories):
    """根据用户选取的目录，返回所有字段列表（含主键 productId/subId）

    Args:
        categories: 用户选取的目录列表（如 ['main', 'score', 'performance']）

    Returns:
        list[str]: 字段英文名列表
    """
    if not categories:
        return list(MAIN_FIELDS)

    all_fields = []
    seen = set()
    for cat in categories:
        if cat not in CATEGORY_FIELD_MAP:
            continue
        for f in CATEGORY_FIELD_MAP[cat]:
            if f not in seen:
                all_fields.append(f)
                seen.add(f)
    # 确保主键在最前
    for key in ('productId', 'subId'):
        if key not in seen:
            all_fields.insert(0, key)
            seen.add(key)
    return all_fields


def get_category_summary(categories):
    """获取目录选择摘要（用于概览页）

    Returns:
        list[tuple[str, str, int]]: [(目录短名, 中文名, 字段数), ...]
    """
    summary = []
    for cat in categories:
        if cat not in CATEGORY_CN_NAME:
            continue
        cn = CATEGORY_CN_NAME[cat]
        cnt = get_category_field_count(cat)
        summary.append((cat, cn, cnt))
    return summary


# ============================================================
# 主键 / 排序列
# ============================================================

# 主键英文名（ES 侧）与别名（v1.2：基础信息主键以 MySQL 中文列名输出）
PRIMARY_KEYS = ['productId', 'subId']
PRIMARY_KEYS_ALIAS = ['productId', 'subId']

# 默认排序字段
DEFAULT_SORT_FIELDS = [
    ('strategyComprehensiveEvaluationScore', 'desc'),
    ('issuerScore', 'desc'),
]


# ============================================================
# 单位归一化（与字典约定一致）
# ============================================================

# ES 端已 ×100 的百分比字段（导出时需 /100 与 MySQL 对齐）
PERCENT_FIELDS_ES = frozenset({
    'annualizedReturn', 'maxDrawdown', 'volatility', 'downsideVolatility',
    'salesFee', 'fixedManagementFee', 'custodyFee',
    'subscriptionFee', 'purchaseFee', 'redemptionFee',
    'subscriptionAndPurchaseAndRedemptionFee',
    'salesAndManagementAndCustodyFee',
})


def normalize_es_percent(value, field_name):
    """ES 百分比字段归一化（已 ×100 → 小数）

    与 es_client.py 规范 §6.2.1 一致：
      ES annualizedReturn=1.2921 表示 1.2921%（已 ×100）
      归一化后 0.012921 与 MySQL 对齐
    """
    if field_name in PERCENT_FIELDS_ES and value not in (None, '', '--'):
        try:
            return float(value) / 100.0
        except (ValueError, TypeError):
            return value
    return value


# ============================================================
# 评分精度（v1.1 新增，错误分析报告问题 5）
# ============================================================

# ES 字典 §6.2.3：*Score 评分字段为"两位小数离散值"（0-100）
# 源数据可能为 14 位浮点（如 85.42321477419364），导出时统一 round 到两位小数
SCORE_ROUND_DIGITS = 2

# 评分字段识别关键词（中文列名 / 英文列名通用）
_SCORE_CN_KEYWORD = '评分'
_SCORE_EN_SUFFIX = 'score'


def is_score_field(field_name: str) -> bool:
    """判断字段是否为评分字段（导出时需 round(SCORE_ROUND_DIGITS)）

    识别规则：
      - 中文列名：含"评分"（如 最高开放周期收益率评分）
      - 英文列名：以 score 结尾（如 strategyComprehensiveEvaluationScore）
    """
    if not field_name:
        return False
    name_lower = str(field_name).lower()
    return _SCORE_CN_KEYWORD in str(field_name) or name_lower.endswith(_SCORE_EN_SUFFIX)


# ============================================================
# 击败比率字段识别（v1.6 新增，用户确认 2026-08-21）
# ============================================================
# 击败比率字段（*beatRate*）：ES 端**已存储为 0-100 百分数**（如 65.11 表示跑赢 65.11% 同类产品；
# 用户 2026-09-26 确认 + 连库抽样 min=0/max=100、>98% 取值 >1），导出时需：
# ① 校验值在 0-100 范围（含边界）；② **不 ×100**（仅 round2）；③ 列名追加"（%）"后缀；
# ④ Excel 展示 number_format='00.00'（两位整数 + 两位小数）。
#
# 注意与 `*_beatRateScore`（如"近1年年化收益率同类击败比率评分"）区分：
#   - `*_beatRate` / `*_peerBeatRate`          → 0-100 百分数，加"（%）"后缀
#   - `*_beatRateScore`（含"评分"后缀）        → 0-100 评分，不加"（%）"（仍按评分列处理）
_BEAT_RATE_EN_KEYWORDS = ('beatRate',)
_BEAT_RATE_SCORE_EN_SUFFIX = 'beatRateScore'
_BEAT_RATE_CN_KEYWORDS = ('击败比率', '跑赢比率')
_BEAT_RATE_CN_SUFFIX = '（%）'


def is_beat_rate_field(field_name) -> bool:
    """判断 ES 英文字段是否为击败比率字段（原始值 0-100 百分数）

    识别规则：
      - 英文名含 beatRate（同类/全市场击败比率）
      - 排除以 beatRateScore 结尾的字段（那是 0-100 的"击败比率评分"，按评分列处理）
    """
    if not field_name:
        return False
    name_lower = str(field_name).lower()
    return (
        _BEAT_RATE_EN_KEYWORDS[0].lower() in name_lower
        and not name_lower.endswith(_BEAT_RATE_SCORE_EN_SUFFIX.lower())
    )


def is_beat_rate_cn_column(col) -> bool:
    """判断中文列名是否为击败比率列（含（%）后缀 / "击败比率"或"跑赢比率"）

    识别规则：
      - 列名含"（%）"后缀（已转换的击败比率列）
      - 或含"击败比率" / "跑赢比率" 且**不以"评分"结尾**
        （排除"XX同类击败比率评分"等 0-100 评分列，其按评分列 0.00 处理）
    """
    if not col:
        return False
    name = str(col)
    if name.endswith(_BEAT_RATE_CN_SUFFIX):
        return True
    return (
        any(kw in name for kw in _BEAT_RATE_CN_KEYWORDS)
        and not name.endswith('评分')
    )


def round_score_value(value, digits: int = SCORE_ROUND_DIGITS):
    """评分值统一四舍五入到两位小数

    仅对数值型有效；字符串/空值原样保留（避免破坏 '--' / None 等占位）。
    """
    if value is None or value == '' or value == '--':
        return value
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return value
        try:
            return round(float(s), digits)
        except (ValueError, TypeError):
            return value
    if isinstance(value, (int, float)):
        try:
            return round(float(value), digits)
        except (ValueError, TypeError):
            return value
    return value


# ============================================================
# v1.4 业务小类 / 评分组合强制选择（依据最新字段清单）
# ============================================================
# 依据：《ES评价数据库_字典.md》第 5 章（v1.4）与《ES评价数据库_字段清单_业务视角.xlsx》
# 落地：《每日评价结果导出底层逻辑.md》§4.6/§4.7
#
# v1.4 说明：字段清单列 I 由"业务主题"（18 个）更名为"业务小类"（38 个），
#   避免与数据库"业务主题"（如"每日评价结果"是第 12 个业务主题）混淆。
#   当前大类、小类及字段数量以人工字段清单生成的 es_field_business_map 为准。

# 业务小类按字段清单出现顺序去重，随 es_field_business_map 再生成自动更新
from es_field_business_map import (
    FIELD_BUSINESS_CATEGORY,
    FIELD_BUSINESS_SUB_CATEGORY,
    FIELD_INDEX,
    FIELD_CN,
    FIELD_ORDER,
)

_ORDERED_SUBS = []
for _en in sorted(FIELD_BUSINESS_SUB_CATEGORY.keys(), key=lambda x: FIELD_ORDER.get(x, 99999)):
    _s = FIELD_BUSINESS_SUB_CATEGORY[_en]
    if _s and _s not in _ORDERED_SUBS:
        _ORDERED_SUBS.append(_s)
BUSINESS_SUB_CATEGORIES = list(_ORDERED_SUBS)

# 评分类业务小类（强制选择覆盖的 6 个，v1.4 §4.7）
MANDATORY_SCORE_SUB_CATEGORIES = frozenset({
    '收益评分', '收益评分击败',
    '风险评分', '风险评分击败',
    '综合评分', '综合评分击败',
})

# 辅助业务小类：排除固定评分类集合后动态生成，分批呈现供选择
AUXILIARY_SUB_CATEGORIES = [
    c for c in BUSINESS_SUB_CATEGORIES if c not in MANDATORY_SCORE_SUB_CATEGORIES
]

# 评分组合强制选择（v1.4 §4.7.1，三选≥1，支持多选）
#   每个组合 = 该类型"评分"业务小类 3 字段 + "评分击败"业务小类 3 字段，
#   按固定顺序排列：模型评分 → 模型评分同类跑赢比率 → 一级分档 → 一级分档同类跑赢比率
#                  → 二级分档 → 二级分档同类跑赢比率
SCORE_PAIR_OPTIONS = {
    '收益评分+收益评分击败': [
        'returnPredictionModelScore',              # 收益预测模型评分
        'returnPredictionModelScore_peerBeatRate', # 收益预测模型评分同类跑赢比率
        'returnPredictionTier1',                   # 收益预测一级分档
        'returnPredictionTier1_peerBeatRate',      # 收益预测一级分档同类跑赢比率
        'returnPredictionTier2',                   # 收益预测二级分档
        'returnPredictionTier2_peerBeatRate',      # 收益预测二级分档同类跑赢比率
    ],
    '风险评分+风险评分击败': [
        'riskPredictionModelScore',
        'riskPredictionModelScore_peerBeatRate',
        'riskPredictionTier1',
        'riskPredictionTier1_peerBeatRate',
        'riskPredictionTier2',
        'riskPredictionTier2_peerBeatRate',
    ],
    '综合评分+综合评分击败': [
        'comprehensivePredictionModelScore',
        'comprehensivePredictionModelScore_peerBeatRate',
        'comprehensivePredictionTier1',
        'comprehensivePredictionTier1_peerBeatRate',
        'comprehensivePredictionTier2',
        'comprehensivePredictionTier2_peerBeatRate',
    ],
}

# 评分组合 → 覆盖的业务小类（供字段过滤时豁免/匹配）
SCORE_PAIR_SUB_CATEGORIES = {
    '收益评分+收益评分击败': ('收益评分', '收益评分击败'),
    '风险评分+风险评分击败': ('风险评分', '风险评分击败'),
    '综合评分+综合评分击败': ('综合评分', '综合评分击败'),
}

# 评分组合输出顺序（收益 → 风险 → 综合，§4.7.2 字段顺序）
SCORE_PAIR_ORDER = [
    '收益评分+收益评分击败',
    '风险评分+风险评分击败',
    '综合评分+综合评分击败',
]

# 旧"业务主题"名 → 新业务小类映射（v1.4 兼容，旧主题名在任务内容/确认项中仍可识别）
LEGACY_TOPIC_TO_SUB_CATEGORIES = {
    '评价评分': [
        '收益评分', '风险评分', '综合评分',
        '收益定量评分', '风险定量评分', '综合定量评分',
        '收益定性评分', '风险定性评分', '综合定性评分',
        '收益评分效果', '风险评分效果', '综合评分效果',
        '收益评分击败', '风险评分击败', '综合评分击败',
    ],
}

# 辅助业务小类分批大小（v1.4 §4.8，分批呈现）
SUB_CATEGORY_BATCH_SIZE = 8

# 业务大类直接来自最新人工分类，不推断、不合并用户填写的不同名称。
BUSINESS_CATEGORIES = list(dict.fromkeys(
    FIELD_BUSINESS_CATEGORY[en]
    for en in sorted(FIELD_BUSINESS_CATEGORY, key=lambda key: FIELD_ORDER.get(key, 99999))
    if FIELD_BUSINESS_CATEGORY[en]
))

# 业务主题（v1.4 起由"业务小类"替代：BUSINESS_SUB_CATEGORIES，数量以生成映射为准）
#   v1.4 兼容别名：旧代码引用 BUSINESS_TOPICS 时映射为业务小类全集，
#   避免与数据库"业务主题"（任务分类）混淆，推荐改用 BUSINESS_SUB_CATEGORIES。
BUSINESS_TOPICS = list(BUSINESS_SUB_CATEGORIES)

# 强制导出项（v1.1 明确 / v1.3 延续：豁免"未关联业务大类字段过滤"，§4.6.2）
#   productId / subId：主键（行身份标识，跨索引关联锚点）
#   peerProductType / peerSameTermProductType：同类分组 / 同类同期限分组分析锚点
MANDATORY_EXPORT_FIELDS = ['productId', 'subId', 'peerProductType', 'peerSameTermProductType']
# MySQL 主键中文列名（映射自 productId / subId，同样豁免未关联过滤）
MANDATORY_EXPORT_CN = {'产品ID', '子产品ID'}

# 基础信息中文列（字段范围含"基础信息"时豁免业务分类过滤，v1.3 修复）
#   背景：MySQL 基础字段不在 ES 字段清单中、无业务大类归属；
#         用户确认"字段范围=基础信息+评分结果"后，基础信息列不应被业务分类过滤剔除。
BASIC_INFO_CN_FIELDS = [c for c in MYSQL_BASIC_FIELDS if c not in ('产品ID', '子产品ID')]

# 评分分类 -> 业务大类（字典 §5.1：score 索引字段归属三类评价结果表）
SCORE_FIELD_BUSINESS_CATEGORY = {
    'return': '理财产品收益评价结果表',
    'risk': '理财产品风险评价结果表',
    'comprehensive': '理财产品综合评价结果表',
}

# 字段级业务分类**全量**映射（生成自《ES评价数据库_字段清单_业务视角.xlsx》全字段清单，
#   数量以生成模块为准；py scripts/tools/gen_es_field_business_map.py 可重新生成）
#   FIELD_BUSINESS_CATEGORY / FIELD_BUSINESS_SUB_CATEGORY 已在上述 v1.4 区块导入
# 中文列名 → 英文（用于 _reorder_columns 按业务大类排序时反查）
CN_TO_EN = {cn: en for en, cn in FIELD_CN.items() if cn}

# 业务大类在输出列序中的分组顺序（v1.3：按业务大类组织列序）
BUSINESS_CATEGORY_OUTPUT_ORDER = {
    '理财产品收益评价结果表': 1,
    '理财产品风险评价结果表': 2,
    '理财产品综合评价结果表': 3,
    '理财产品收益评价数据表': 4,
    '理财产品风险评价数据表': 5,
    '理财产品综合评价数据表': 6,
    '同类产品收益表': 7,
    '同类同期限产品收益表': 8,
    '同类产品风险表': 9,
    '同类同期限产品风险表': 10,
    '同类产品综合表': 11,
    '同类同期限产品综合表': 12,
    '理财产品回撤详情数据表': 13,
    '理财产品破净详情数据表': 14,
    '理财产品达基详情数据表': 15,
}
# 延续既有收益→风险→综合列序，新大类按人工字段清单首次出现顺序接在后面。
for _category in BUSINESS_CATEGORIES:
    if _category not in BUSINESS_CATEGORY_OUTPUT_ORDER:
        BUSINESS_CATEGORY_OUTPUT_ORDER[_category] = len(BUSINESS_CATEGORY_OUTPUT_ORDER) + 1


class BusinessSelectionError(ValueError):
    """v1.3 业务分类未选择异常（§8 错误处理）"""
    pass


class ScorePairSelectionError(ValueError):
    """v1.4 评分组合未选择异常（§4.7.1 强制选择，§8 错误处理）"""
    pass


def resolve_sub_categories(business_topics=None):
    """将旧"业务主题"名解析为业务小类（v1.4 兼容）

    旧主题名（如"评价评分"）经 LEGACY_TOPIC_TO_SUB_CATEGORIES 映射到业务小类；
    本身就是业务小类的值原样保留；未知值忽略。

    Args:
        business_topics: 旧业务主题名 / 业务小类名列表

    Returns:
        list[str]: 解析后的业务小类列表
    """
    resolved = []
    for t in (business_topics or []):
        if not t:
            continue
        if t in BUSINESS_SUB_CATEGORIES:
            if t not in resolved:
                resolved.append(t)
        elif t in LEGACY_TOPIC_TO_SUB_CATEGORIES:
            for s in LEGACY_TOPIC_TO_SUB_CATEGORIES[t]:
                if s not in resolved:
                    resolved.append(s)
    return resolved


def require_business_selection(business_categories=None, business_topics=None):
    """v1.3 强制选择校验（§4.6.1；v1.4 保留兼容）

    导出前必须选择 ≥1 个业务大类 **或** ≥1 个业务主题（旧语义），否则阻止导出。
    v1.4 起每日评价结果主题的强制选择由 require_score_pair_selection（§4.7.1）接管，
    本函数保留给旧任务/旧参数使用（business_topics 会解析为业务小类）。

    Returns:
        (categories, topics) 清洗后的有效列表；topics 为解析后的业务小类
    """
    cats = [c for c in (business_categories or []) if c and c in BUSINESS_CATEGORIES]
    topics = resolve_sub_categories(business_topics)
    if not cats and not topics:
        raise BusinessSelectionError('必须至少选择一个业务大类或业务主题后才能导出')
    return cats, topics


def require_score_pair_selection(score_pairs=None):
    """v1.4 评分组合强制选择校验（§4.7.1）

    用户必须从三个评分组合中选择至少一项（支持多选），否则阻止导出：
      - 收益评分+收益评分击败
      - 风险评分+风险评分击败
      - 综合评分+综合评分击败

    Args:
        score_pairs: 用户选择的评分组合列表

    Returns:
        list[str]: 清洗后的评分组合列表（按 SCORE_PAIR_ORDER 顺序）

    Raises:
        ScorePairSelectionError: 未选择任何评分组合
    """
    valid = [p for p in SCORE_PAIR_ORDER if p in (score_pairs or [])]
    if not valid:
        raise ScorePairSelectionError(
            '必须从"收益评分+收益评分击败"、"风险评分+风险评分击败"、'
            '"综合评分+综合评分击败"中选择至少一项后才能导出'
        )
    return valid


def get_score_pair_fields(score_pairs):
    """评分组合 → 导出字段列表（§4.7.2，固定顺序）

    顺序：按 SCORE_PAIR_ORDER（收益→风险→综合），组合内按
    "模型评分→同类跑赢比率→一级分档→一级分档同类跑赢比率→二级分档→二级分档同类跑赢比率"排列。

    Args:
        score_pairs: 已选评分组合列表

    Returns:
        list[str]: 去重后的 ES 英文字段列表
    """
    fields = []
    for p in SCORE_PAIR_ORDER:
        if p in (score_pairs or []):
            for f in SCORE_PAIR_OPTIONS[p]:
                if f not in fields:
                    fields.append(f)
    return fields


def should_keep_field_by_business(field, business_categories, business_topics, exempt_cn=None,
                                  sub_categories=None):
    """v1.4 字段过滤规则（§4.6.2）：未关联业务大类/业务小类字段默认剔除，强制导出项豁免

    Args:
        field: 字段名（ES 英文字段 或 MySQL 中文列）
        business_categories: 已选业务大类集合（v1.3，可选）
        business_topics: 已选业务主题集合（v1.3 兼容，会自动解析为业务小类）
        exempt_cn: 额外豁免的中文列集合（基础信息等，v1.3 修复）
        sub_categories: 已选业务小类集合（v1.4，辅助选择 + 评分组合覆盖的小类）

    Returns:
        True 保留 / False 剔除
    """
    # 1. 强制导出项（英文）无条件保留
    if field in MANDATORY_EXPORT_FIELDS:
        return True
    # 2. MySQL 主键中文列（产品ID/子产品ID）豁免
    if field in MANDATORY_EXPORT_CN:
        return True
    # 3. 基础信息豁免（字段范围含"基础信息"时，MySQL 基础列不参与业务分类过滤）
    if exempt_cn and field in exempt_cn:
        return True
    # 4. 有业务分类映射的字段：与所选业务大类/业务小类/业务主题匹配则保留
    biz_cat = FIELD_BUSINESS_CATEGORY.get(field)
    biz_sub = FIELD_BUSINESS_SUB_CATEGORY.get(field)
    if biz_cat or biz_sub:
        if biz_cat and business_categories and biz_cat in business_categories:
            return True
        if biz_sub and sub_categories and biz_sub in sub_categories:
            return True
        if biz_sub and business_topics and biz_sub in business_topics:
            return True
        return False
    # 5. 未关联（无业务分类映射）→ 剔除
    return False


def filter_records_by_business(records, business_categories, business_topics, exempt_cn=None,
                               sub_categories=None):
    """v1.4 按业务分类过滤记录字段（§4.6.2/§4.6.3）

    基于**所有记录字段键的并集**判定保留字段（修复：首条记录可能 ES 全部未命中，
    仅含 MySQL 基础列，若用首条记录 keys 判定会导致 ES 字段全部丢失），
    随后对每条记录仅保留保留字段。

    Args:
        records: merge_with_mysql_primary 返回的记录列表
        business_categories: 已选业务大类列表（v1.3，可选）
        business_topics: 已选业务主题列表（v1.3 兼容）
        exempt_cn: 额外豁免的中文列集合（基础信息等，v1.3 修复）
        sub_categories: 已选业务小类集合（v1.4，辅助选择 + 评分组合覆盖的小类）

    Returns:
        (filtered_records, dropped_fields):
          filtered_records: 过滤后的记录列表
          dropped_fields: 被剔除的字段名列表（供校验 WARN）
    """
    if not records:
        return records, []
    cats = set(business_categories or [])
    topics = set(business_topics or [])
    subs = set(sub_categories or [])
    # 修复：并集收集所有记录出现的字段键（ES 未命中的记录只有基础列，
    # 首条记录不一定命中所有索引，不能以其 keys 作为保留字段全集）
    keys = []
    _seen = set()
    for rec in records:
        for k in rec:
            if k not in _seen:
                _seen.add(k)
                keys.append(k)
    keep = [f for f in keys if should_keep_field_by_business(f, cats, topics, exempt_cn, subs)]
    dropped = [f for f in keys if f not in keep]
    # 用 rec.get 兼容字段缺失（如 ES 未命中的记录可能缺少锚点/评分字段）
    filtered = [{k: rec.get(k) for k in keep} for rec in records]
    return filtered, dropped


def get_fields_by_business(business_categories, business_topics):
    """v1.4 正向字段提取（§4.6 修复）：按业务分类返回 ES 字段列表

    以《ES评价数据库_字段清单_业务视角.xlsx》的字段级业务分类为基准，
    匹配所选业务大类/业务小类（旧"业务主题"名经 resolve_sub_categories 解析）的全部
    ES 字段（含强制导出项兜底），按字段清单行序号排序。

    Args:
        business_categories: 已选业务大类列表
        business_topics: 已选业务小类 / 旧业务主题名列表

    Returns:
        list[str]: 匹配的 ES 英文字段列表
    """
    cats = set(business_categories or [])
    subs = set(resolve_sub_categories(business_topics))
    fields = []
    for en in sorted(FIELD_BUSINESS_SUB_CATEGORY.keys(), key=lambda x: FIELD_ORDER.get(x, 99999)):
        biz_cat = FIELD_BUSINESS_CATEGORY.get(en) or ''
        biz_sub = FIELD_BUSINESS_SUB_CATEGORY.get(en) or ''
        if (biz_cat and biz_cat in cats) or (biz_sub and biz_sub in subs):
            fields.append(en)
    # 强制导出项兜底（主键/锚点必然存在）
    for mf in MANDATORY_EXPORT_FIELDS:
        if mf not in fields:
            fields.append(mf)
    return fields


def get_fields_by_sub_category(sub_category):
    """业务小类 → 字段列表（v1.4 §4.8）

    Args:
        sub_category: 业务小类名（当前 BUSINESS_SUB_CATEGORIES 中的值）

    Returns:
        list[str]: 该业务小类下的 ES 英文字段列表（按字段清单行序号升序）
    """
    return [
        en for en, s in sorted(
            FIELD_BUSINESS_SUB_CATEGORY.items(),
            key=lambda x: FIELD_ORDER.get(x[0], 99999),
        )
        if s == sub_category
    ]


def get_fields_by_sub_selection(score_pairs, sub_categories=None, sub_category_fields=None):
    """v1.4 按评分组合 + 业务小类正向提取导出字段（§4.7/§4.8）

    字段顺序：
      1. 评分组合字段（get_score_pair_fields，固定顺序，§4.7.2）；
      2. 辅助业务小类字段（按业务大类分组顺序，get_business_sorted_es_fields）；
      3. 强制导出项兜底（主键/锚点）。

    Args:
        score_pairs: 已选评分组合列表（强制，≥1）
        sub_categories: 已选辅助业务小类列表（可选）
        sub_category_fields: 指定字段选项（v1.4 §4.8 选项二）：
                             {业务小类: [ES 英文字段]}，仅导出列出的字段；
                             未提供或值为 None/空时导出该小类全部字段

    Returns:
        list[str]: 去重后的 ES 英文字段列表
    """
    fields = get_score_pair_fields(score_pairs)
    extra = []
    for sub in (sub_categories or []):
        if sub in MANDATORY_SCORE_SUB_CATEGORIES:
            continue  # 评分类小类由评分组合覆盖，避免重复
        specified = (sub_category_fields or {}).get(sub)
        if specified:
            sub_fields = [f for f in specified if FIELD_BUSINESS_SUB_CATEGORY.get(f) == sub]
        else:
            sub_fields = get_fields_by_sub_category(sub)
        for f in sub_fields:
            if f not in extra:
                extra.append(f)
    fields += get_business_sorted_es_fields(extra)
    for mf in MANDATORY_EXPORT_FIELDS:
        if mf not in fields:
            fields.append(mf)
    return fields


def get_sub_category_batches(sub_categories=None, batch_size=None):
    """辅助业务小类分批（v1.4 §4.8，分批呈现供用户选择）

    Args:
        sub_categories: 参与分批的业务小类（默认 AUXILIARY_SUB_CATEGORIES，数量动态生成）
        batch_size: 每批数量（默认 SUB_CATEGORY_BATCH_SIZE=8）

    Returns:
        list[list[str]]: 分批后的业务小类列表
    """
    subs = sub_categories or AUXILIARY_SUB_CATEGORIES
    size = batch_size or SUB_CATEGORY_BATCH_SIZE
    return [subs[i:i + size] for i in range(0, len(subs), size)]


# 业务小类名语义分词词汇（v1.4 关键词模糊匹配用，§4.8.2）
_SUB_CATEGORY_NAME_TOKENS = [
    '同类同期限', '同类', '收益', '风险', '综合', '击败', '评分',
    '定量', '定性', '效果', '业绩', '回撤', '调整后收益',
    '资产配置', '净值与规模', '交易规则', '费率', '投资经理',
    '期限', '投资性质', '募集', '状态与日期', '基本信息', '产品标识',
    '业绩比较基准', '字段元数据',
]


def _segment_sub_category_name(name):
    """业务小类名分词（最长匹配优先）"""
    tokens = []
    rest = name
    while rest:
        matched = False
        for tk in _SUB_CATEGORY_NAME_TOKENS:
            if rest.startswith(tk):
                tokens.append(tk)
                rest = rest[len(tk):]
                matched = True
                break
        if not matched:
            # 无法分词则整词兜底（避免死循环）
            tokens.append(rest)
            rest = ''
    return tokens


def match_sub_categories_by_keywords(prompt, sub_categories=None):
    """v1.4 关键词模糊匹配业务小类（§4.8.2）

    匹配规则（部分匹配 + 语义关联）：
      - 第一层（字段名匹配）：提示词中包含某字段的中文名（部分匹配）→ 命中该字段所属业务小类，
        并记录命中的指定字段（供"选项二：指定字段"使用）；
      - 第二层（业务小类名语义关联）：提示词同时包含业务小类名的全部语义分词
        （如"同类同期限+收益+击败"）→ 该业务小类整体命中（供"选项一：全部字段"）。

    示例：提示词"近1年年化收益率同类同期限击败比率"包含"收益"、"近1年"、"同类同期限"、"击败"，
          命中业务小类"同类同期限收益击败"，指定字段为"近1年年化收益率同类同期限击败比率"。

    Args:
        prompt: 用户提示词（需求描述）
        sub_categories: 参与匹配的业务小类（默认 AUXILIARY_SUB_CATEGORIES，数量动态生成）

    Returns:
        dict: {业务小类: {'matched_fields': list[en], 'matched_field_cn': list[cn]}}
          matched_fields 非空 = 命中指定字段（对应选项二，推荐）；
          matched_fields 为空 = 业务小类整体命中（对应选项一，全部字段）
    """
    if not prompt:
        return {}
    text = str(prompt).replace(' ', '').replace('，', '').replace(',', '')
    subs = sub_categories or AUXILIARY_SUB_CATEGORIES
    results = {}
    for sub in subs:
        matched_fields = []
        matched_cn = []
        # 第一层：字段中文名部分匹配
        for en in get_fields_by_sub_category(sub):
            cn = FIELD_CN.get(en, '')
            if cn and cn in text and en not in matched_fields:
                matched_fields.append(en)
                matched_cn.append(cn)
        if matched_fields:
            results[sub] = {'matched_fields': matched_fields, 'matched_field_cn': matched_cn}
            continue
        # 第二层：业务小类名语义关联（全部语义分词命中）
        tokens = _segment_sub_category_name(sub)
        if tokens and all(t in text for t in tokens):
            results[sub] = {'matched_fields': [], 'matched_field_cn': []}
    # 去噪：若某命中的指定字段中文名是**另一更长命中字段**的子串（如"近1年年化收益率"
    # 是"近1年年化收益率同类同期限击败比率"的前缀），剔除短字段，避免噪音小类误命中
    all_cn = [c for info in results.values() for c in info['matched_field_cn']]
    longest = sorted(set(all_cn), key=len, reverse=True)
    for sub in list(results.keys()):
        info = results[sub]
        if not info['matched_fields']:
            continue
        keep_f, keep_cn = [], []
        for en, cn in zip(info['matched_fields'], info['matched_field_cn']):
            if any(cn in longer and cn != longer for longer in longest):
                continue  # 短字段被更长字段覆盖
            keep_f.append(en)
            keep_cn.append(cn)
        if keep_f:
            info['matched_fields'] = keep_f
            info['matched_field_cn'] = keep_cn
        else:
            results.pop(sub, None)
    return results


def format_sub_category_match_options(sub, match_info):
    """格式化匹配结果 → 用户确认两选项（v1.4 §4.8.2）

    Args:
        sub: 业务小类名
        match_info: match_sub_categories_by_keywords 返回的该小类信息

    Returns:
        str: 两选项描述文本（选项一全字段 / 选项二指定字段（推荐））
    """
    total = len(get_fields_by_sub_category(sub))
    matched = match_info.get('matched_fields') or []
    lines = [f'【{sub}】（共 {total} 个字段）']
    if matched:
        lines.append(f'  选项一：导出该业务小类下全部 {total} 个字段')
        lines.append(f'  选项二：仅导出指定字段（{len(matched)} 个，系统推荐）：'
                     f'{"、".join(match_info.get("matched_field_cn") or [])}')
    else:
        lines.append(f'  选项一：导出该业务小类下全部 {total} 个字段（系统推荐）')
        lines.append('  选项二：从该业务小类中指定字段导出（请给出具体字段名）')
    return '\n'.join(lines)


def group_fields_by_index(fields):
    """按 ES 索引短名分组（v1.3 修复：查询路径按索引组织）

    主键/锚点（MANDATORY_EXPORT_FIELDS）不参与分组：
      - productId/subId：由 MySQL 主链路提供
      - peerProductType/peerSameTermProductType：由 main 锚点查询提供

    Args:
        fields: ES 英文字段列表

    Returns:
        dict: {索引短名: [字段英文名]}
    """
    groups = {}
    for f in fields:
        if f in MANDATORY_EXPORT_FIELDS:
            continue
        idx = FIELD_INDEX.get(f)
        if idx:
            groups.setdefault(idx, []).append(f)
    return groups


def get_business_sorted_es_fields(fields):
    """按业务大类分组 + 组内按字段清单顺序排序（v1.3 修复列序）

    排序规则：
      1. 业务大类顺序：BUSINESS_CATEGORY_OUTPUT_ORDER（收益结果表→风险结果表→综合结果表→…）
      2. 同大类内：按字段清单行序号（FIELD_ORDER）升序
      3. 未关联业务大类的字段置于最后

    Args:
        fields: ES 英文字段列表

    Returns:
        list[str]: 排序后的 ES 字段列表
    """
    def _sort_key(en):
        cat = FIELD_BUSINESS_CATEGORY.get(en) or ''
        cat_rank = BUSINESS_CATEGORY_OUTPUT_ORDER.get(cat, 999)
        order = FIELD_ORDER.get(en, 99999)
        return (cat_rank, order)

    return sorted(fields, key=_sort_key)


def validate_export_fields(fields, business_categories, business_topics, sub_categories=None):
    """v1.4 字段验证（§4.6.3）：强制导出项自动兜底 + 未匹配字段告警

    Args:
        fields: 待导出字段列表
        business_categories: 已选业务大类列表
        business_topics: 已选业务小类 / 旧业务主题列表
        sub_categories: 已选业务小类集合（v1.4）

    Returns:
        (valid_fields, warnings):
          valid_fields: 校验通过的字段列表
          warnings: 告警信息列表
    """
    cats = set(business_categories or [])
    topics = set(business_topics or [])
    subs = set(sub_categories or [])
    warnings = []
    valid = []
    for f in fields:
        if should_keep_field_by_business(f, cats, topics, sub_categories=subs):
            valid.append(f)
        else:
            warnings.append(f'字段 {f} 未关联所选业务分类，已剔除')
    # 强制导出项自动兜底（确保主键/锚点必然存在）
    for mf in MANDATORY_EXPORT_FIELDS:
        if mf not in valid:
            warnings.append(f'强制导出项 {mf} 已自动补充')
    return valid, warnings
