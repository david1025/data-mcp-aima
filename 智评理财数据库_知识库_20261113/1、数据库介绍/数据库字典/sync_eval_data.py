import io
import urllib.request
import sys
import time
import pandas as pd
from elasticsearch import Elasticsearch, helpers
import mydb_module
import my_log

ES_HOST = "http://47.93.33.192:9200"
INDEX_PREFIX = "evaluates"
BATCH_SIZE = 100

CATEGORY_INDEX_MAP = {
    "main": INDEX_PREFIX,
    "performance": f"{INDEX_PREFIX}_performance",
    "asset": f"{INDEX_PREFIX}_asset",
    "trade": f"{INDEX_PREFIX}_trade",
    "fee": f"{INDEX_PREFIX}_fee",
    "manager": f"{INDEX_PREFIX}_manager",
    "peer": f"{INDEX_PREFIX}_peer",
    "drawdown_detail": f"{INDEX_PREFIX}_drawdown_detail",
    "score": f"{INDEX_PREFIX}_score",
    "prediction": f"{INDEX_PREFIX}_prediction",
    "field_mapping": f"{INDEX_PREFIX}_field_mapping",
}

MAIN_FIELDS = {
    "product_id", "sub_id",
    "同类产品类型", "同类同期限产品类型", "发行机构", "机构类型",
    "产品编码", "产品名称", "子份额产品名称", "销售代码",
    "募集方式", "募集币种", "运作模式", "开放类型", "风险等级", "一般/简易",
    "募集开始日期", "募集结束日期", "产品成立日期", "产品结束日期",
    "子份额募集开始日期", "子份额募集结束日期",
    "子份额产品成立日期", "子份额产品结束日期",
    "投资周期（天）", "期限类型", "实际募集规模", "投资性质", "投资性质二级",
    "产品状态", "有无投资管理报告", "是否多份额", "是否初始份额",
    "客户类型", "销售对象",
    "期限分类", "投资性质二级-补充", "期限性质分类",
    "未插值最新净值日期", "未插值最新累计净值", "插值最新净值日期", "插值最新累计净值",
    "回撤修复天数", "破净率", "胜率",
    "规模日期", "最新规模", "一个月前规模", "规模变动率",
    "日期", "产品策略", "净值更新频率",
    "同类同期限产品平均业绩比较基准", "同类同期限产品前25%业绩比较基准",
    "收益预测模型评分", "收益预测一级分档", "收益预测二级分档",
    "风险预测模型评分", "风险预测一级分档", "风险预测二级分档",
    "综合预测模型评分", "综合预测一级分档", "综合预测二级分档",
    "最高开放周期收益率", "最低开放周期收益率", "最近一个开放周期收益率",
}

PERIOD_MAP = {
    "近7日": "7d",
    "近1个月": "1m",
    "近3个月": "3m",
    "近6个月": "6m",
    "近1年": "1y",
    "近2年": "2y",
    "近3年": "3y",
    "今年以来": "ytd",
    "成立以来": "sinceInception",
    "本季以来": "sinceQuarterStart",
    "最高开放周期": "maxOpenCycle",
    "最低开放周期": "minOpenCycle",
    "最近一个开放周期": "lastOpenCycle",
}

METRIC_MAP = {
    "年化收益率": "annualizedReturn",
    "收益率": "returnRate",
    "最大回撤": "maxDrawdown",
    "波动率": "volatility",
    "下行波动率": "downsideVolatility",
    "夏普比率": "sharpeRatio",
    "卡玛比率": "calmarRatio",
    "信息比率": "informationRatio",
}

PEER_METRIC_MAP = {
    "中位数": "median",
    "最大值": "max",
    "最小值": "min",
    "25%分位点": "p25",
    "75%分位点": "p75",
    "均值": "mean",
}

DRAWDOWN_DETAIL_MAP = {
    "回撤次数": "drawdownCount",
    "累计回撤天数": "totalDrawdownDays",
    "平均单次回撤天数": "avgDrawdownDays",
    "最长回撤天数": "maxDrawdownDays",
    "累计修复天数": "totalRecoveryDays",
    "平均单次修复天数": "avgRecoveryDays",
    "最长修复天数": "maxRecoveryDays",
    "累计下降天数": "totalDeclineDays",
    "平均单次下降天数": "avgDeclineDays",
    "最长下降天数": "maxDeclineDays",
    "平均单次回撤幅度": "avgDrawdownMagnitude",
    "回撤幅度标准差": "drawdownMagnitudeStd",
    "破净回撤次数": "belowNavDrawdownCount",
    "回撤天数占比": "drawdownDaysRatio",
    "达基回撤次数": "reachBenchmarkDrawdownCount",
    "不达基回撤次数": "belowBenchmarkDrawdownCount",
    "破净次数": "belowNavCount",
    "累计破净天数": "totalBelowNavDays",
    "平均单次破净天数": "avgBelowNavDays",
    "最长破净天数": "maxBelowNavDays",
    "破净天数占比": "belowNavDaysRatio",
    "达基次数": "reachBenchmarkCount",
    "达基率": "reachBenchmarkRate",
    "超额收益次数": "excessReturnCount",
    "超额收益率": "excessReturnRate",
}

PREDICTION_MAP = {
    "收益预测模型评分": "returnPredictionModelScore",
    "收益预测一级分档": "returnPredictionTier1",
    "收益预测二级分档": "returnPredictionTier2",
    "风险预测模型评分": "riskPredictionModelScore",
    "风险预测一级分档": "riskPredictionTier1",
    "风险预测二级分档": "riskPredictionTier2",
    "综合预测模型评分": "comprehensivePredictionModelScore",
    "综合预测一级分档": "comprehensivePredictionTier1",
    "综合预测二级分档": "comprehensivePredictionTier2",
}

PREDICTION_SUFFIX_MAP = {
    "排名": "rank",
    "击败": "beat",
    "击败比率": "beatRate",
    "同类排名": "peerRank",
    "同类击败": "peerBeat",
    "同类击败比率": "peerBeatRate",
}

PEER_RANK_SUFFIX_MAP = {
    "排名": "rank",
    "击败数量": "beatCount",
    "击败比率": "beatRate",
    "击败比率评分": "beatRateScore",
}

MANUAL_MAP = {
    "product_id": "productId",
    "sub_id": "subId",
    "同类产品类型": "peerProductType",
    "同类同期限产品类型": "peerSameTermProductType",
    "发行机构": "issuingInstitution",
    "机构类型": "institutionType",
    "产品编码": "productCode",
    "产品名称": "productName",
    "子份额产品名称": "subShareProductName",
    "销售代码": "saleCode",
    "募集方式": "raisingType",
    "募集币种": "raisingCurrency",
    "运作模式": "operationMode",
    "开放类型": "openType",
    "风险等级": "riskLevel",
    "一般/简易": "generalOrSimplified",
    "募集开始日期": "raisingStartDate",
    "募集结束日期": "raisingEndDate",
    "子份额募集开始日期": "subShareRaisingStartDate",
    "子份额募集结束日期": "subShareRaisingEndDate",
    "产品成立日期": "productEstablishDate",
    "产品结束日期": "productEndDate",
    "子份额产品成立日期": "subShareEstablishDate",
    "子份额产品结束日期": "subShareEndDate",
    "投资周期（天）": "investmentCycleDays",
    "期限类型": "termType",
    "实际募集规模": "actualRaisingScale",
    "投资性质": "investmentType",
    "投资性质二级": "investmentTypeLevel2",
    "产品状态": "productStatus",
    "有无投资管理报告": "hasInvestmentManagementReport",
    "是否多份额": "isMultiShare",
    "是否初始份额": "isInitialShare",
    "货币类资产下限": "monetaryAssetLowerLimit",
    "货币类资产上限": "monetaryAssetUpperLimit",
    "固定收益类资产下限": "fixedIncomeAssetLowerLimit",
    "固定收益类资产上限": "fixedIncomeAssetUpperLimit",
    "标准债权类资产下限": "standardDebtAssetLowerLimit",
    "标准债权类资产上限": "standardDebtAssetUpperLimit",
    "非标准债权类资产下限": "nonStandardDebtAssetLowerLimit",
    "非标准债权类资产上限": "nonStandardDebtAssetUpperLimit",
    "权益类资产下限": "equityAssetLowerLimit",
    "权益类资产上限": "equityAssetUpperLimit",
    "商品及金融衍生品类资产下限": "commodityDerivativeAssetLowerLimit",
    "商品及金融衍生品类资产上限": "commodityDerivativeAssetUpperLimit",
    "其他资产下限": "otherAssetLowerLimit",
    "其他资产上限": "otherAssetUpperLimit",
    "客户类型": "customerType",
    "销售对象": "salesTarget",
    "认购起点": "subscriptionStartPoint",
    "申购起点": "purchaseStartPoint",
    "认购递增金额": "subscriptionIncrementAmount",
    "申购递增金额": "purchaseIncrementAmount",
    "存续期内是否开放申购": "isOpenPurchaseDuringPeriod",
    "申购频率1": "purchaseFrequency1",
    "申购频率2": "purchaseFrequency2",
    "申购频率3": "purchaseFrequency3",
    "存续期内是否开放赎回": "isOpenRedemptionDuringPeriod",
    "到期自动赎回": "autoRedemptionOnMaturity",
    "最低赎回份额": "minRedemptionShare",
    "赎回递增金额": "redemptionIncrementAmount",
    "最低持有份额": "minHoldingShare",
    "赎回频率1": "redemptionFrequency1",
    "赎回频率2": "redemptionFrequency2",
    "赎回频率3": "redemptionFrequency3",
    "巨额赎回标准": "massiveRedemptionStandard",
    "是否可质押": "isPledgeable",
    "是否可转让": "isTransferable",
    "是否可紧急赎回": "isEmergencyRedeemable",
    "申购频率（天）": "purchaseFrequencyDays",
    "赎回频率（天）": "redemptionFrequencyDays",
    "业绩比较基准形式": "benchmarkForm",
    "业绩比较基准下限": "benchmarkLowerLimit",
    "业绩比较基准上限": "benchmarkUpperLimit",
    "业绩比较基准中值": "benchmarkMedian",
    "认购/申购最长站岗期限": "maxSubscriptionWaitingPeriod",
    "投资本金到账日": "principalArrivalDate",
    "净值更新频率": "navUpdateFrequency",
    "日期": "date",
    "产品策略": "productStrategy",
    "费用日期": "feeDate",
    "销售费": "salesFee",
    "固定管理费": "fixedManagementFee",
    "托管费": "custodyFee",
    "认购费": "subscriptionFee",
    "申购费": "purchaseFee",
    "赎回费": "redemptionFee",
    "费用来源": "feeSource",
    "浮动费用日期": "floatingFeeDate",
    "计费基础_1": "feeBasis1",
    "计费方式_1": "feeMethod1",
    "收取比例_1": "feeRate1",
    "费率上限_1": "feeRateCap1",
    "计费基础_2": "feeBasis2",
    "计费方式_2": "feeMethod2",
    "收取比例_2": "feeRate2",
    "费率上限_2": "feeRateCap2",
    "计费基础_3": "feeBasis3",
    "计费方式_3": "feeMethod3",
    "收取比例_3": "feeRate3",
    "费率上限_3": "feeRateCap3",
    "计费基础_4": "feeBasis4",
    "计费方式_4": "feeMethod4",
    "收取比例_4": "feeRate4",
    "费率上限_4": "feeRateCap4",
    "计费基础_5": "feeBasis5",
    "计费方式_5": "feeMethod5",
    "收取比例_5": "feeRate5",
    "费率上限_5": "feeRateCap5",
    "计费基础_6": "feeBasis6",
    "计费方式_6": "feeMethod6",
    "收取比例_6": "feeRate6",
    "费率上限_6": "feeRateCap6",
    "任职开始日期_1": "tenureStartDate1",
    "任职结束日期_1": "tenureEndDate1",
    "投资经理_1": "investmentManager1",
    "投资经理经验_1": "investmentManagerExperience1",
    "投资经理学历_1": "investmentManagerEducation1",
    "任职开始日期_2": "tenureStartDate2",
    "任职结束日期_2": "tenureEndDate2",
    "投资经理_2": "investmentManager2",
    "投资经理经验_2": "investmentManagerExperience2",
    "投资经理学历_2": "investmentManagerEducation2",
    "任职开始日期_3": "tenureStartDate3",
    "任职结束日期_3": "tenureEndDate3",
    "投资经理_3": "investmentManager3",
    "投资经理经验_3": "investmentManagerExperience3",
    "投资经理学历_3": "investmentManagerEducation3",
    "未插值最新净值日期": "rawLatestNavDate",
    "未插值最新累计净值": "rawLatestAccumulatedNav",
    "插值最新净值日期": "interpolatedLatestNavDate",
    "插值最新累计净值": "interpolatedLatestAccumulatedNav",
    "回撤修复天数": "drawdownRecoveryDays",
    "破净率": "belowNavRate",
    "胜率": "winRate",
    "规模日期": "scaleDate",
    "最新规模": "latestScale",
    "一个月前规模": "scaleOneMonthAgo",
    "规模变动率": "scaleChangeRate",
    "期限分类": "termCategory",
    "投资性质二级-补充": "investmentTypeLevel2Supplement",
    "期限性质分类": "termNatureCategory",
    "同类同期限产品平均业绩比较基准": "peerSameTermAvgBenchmark",
    "同类同期限产品前25%业绩比较基准": "peerSameTermP25Benchmark",
    "宏观经济表现评分": "macroEconomicPerformanceScore",
    "货币市场表现评分": "moneyMarketPerformanceScore",
    "发行机构表现评分": "issuerPerformanceScore",
    "策略收益表现评分": "strategyReturnPerformanceScore",
    "权益类资产投资范围评分": "equityAssetInvestmentScopeScore",
    "策略定性表现评分": "strategyQualitativePerformanceScore",
    "申购延续性评分": "purchaseContinuityScore",
    "赎回延续性评分": "redemptionContinuityScore",
    "投资经理人数": "investmentManagerCount",
    "投资经理最高学历": "investmentManagerHighestEducation",
    "投资经理变更次数": "investmentManagerChangeCount",
    "投资经理任职时间": "investmentManagerTenure",
    "投资经理人数评分": "investmentManagerCountScore",
    "投资经理最高学历评分": "investmentManagerHighestEducationScore",
    "投资经理变更次数评分": "investmentManagerChangeCountScore",
    "投资经理任职时间评分": "investmentManagerTenureScore",
    "认购起点&申购起点": "subscriptionAndPurchaseStartPoint",
    "认购起点灵活性评分": "subscriptionFlexibilityScore",
    "销售对象灵活性评分": "salesTargetFlexibilityScore",
    "最短持有期限评分": "minHoldingPeriodScore",
    "认购费&申购费&赎回费": "subscriptionAndPurchaseAndRedemptionFee",
    "交易费用评分": "transactionFeeScore",
    "收取比例_1&收取比例_2&收取比例_3": "feeRate1And2And3",
    "浮动费用评分": "floatingFeeScore",
    "销售费&固定管理费&托管费": "salesAndManagementAndCustodyFee",
    "固定费率评分": "fixedFeeRateScore",
    "非标资产投向范围下限评分": "nonStandardAssetInvestmentLowerLimitScore",
    "非标资产投向范围上限评分": "nonStandardAssetInvestmentUpperLimitScore",
    "认购/申购最长站岗期限&投资本金到账日": "maxWaitingPeriodAndPrincipalArrivalDate",
    "最长资金站岗比例评分": "maxCapitalWaitingRatioScore",
    "绝对收益表现评分": "absoluteReturnPerformanceScore",
    "同类相对收益对比评分": "peerRelativeReturnComparisonScore",
    "同类同期限相对收益对比评分": "peerSameTermRelativeReturnComparisonScore",
    "宏观增长判断评分": "macroGrowthJudgmentScore",
    "发行机构评分": "issuerScore",
    "收益策略特征评分": "returnStrategyCharacteristicScore",
    "收益策略实施评分": "returnStrategyImplementationScore",
    "收益要求限制评分": "returnRequirementLimitScore",
    "收益增强影响评分": "returnEnhancementImpactScore",
    "收益量化指标评分": "returnQuantitativeIndicatorScore",
    "收益定性指标评分": "returnQualitativeIndicatorScore",
    "收益预测模型评分": "returnPredictionModelScore",
    "收益预测一级分档": "returnPredictionTier1",
    "收益预测二级分档": "returnPredictionTier2",
    "回撤修复天数评分": "drawdownRecoveryDaysScore",
    "破净率评分": "belowNavRateScore",
    "胜率评分": "winRateScore",
    "风险等级评分": "riskLevelScore",
    "非标资产投向下限评分": "nonStandardAssetInvestmentLowerScore",
    "非标资产投向上限评分": "nonStandardAssetInvestmentUpperScore",
    "是否披露实际募集规模评分": "isDiscloseActualRaisingScaleScore",
    "净值更新频率评分": "navUpdateFrequencyScore",
    "是否披露投资管理报告评分": "isDiscloseInvestmentReportScore",
    "是否可转让评分": "isTransferableScore",
    "是否可紧急赎回评分": "isEmergencyRedeemableScore",
    "是否可质押评分": "isPledgeableScore",
    "策略风险表现评分": "strategyRiskPerformanceScore",
    "与产品类型匹配度计数": "productTypeMatchCount",
    "与产品类型匹配度评分": "productTypeMatchScore",
    "与产品主题匹配度计数": "productThemeMatchCount",
    "与产品主题匹配度评分": "productThemeMatchScore",
    "产品定价匹配度-均值评分": "productPricingMatchMeanScore",
    "产品定价匹配度-25%评分": "productPricingMatchP25Score",
    "产品期限匹配度评分": "productTermMatchScore",
    "巨额赎回标准是否为空": "isMassiveRedemptionStandardEmpty",
    "巨额赎回标准是否为空评分": "isMassiveRedemptionStandardEmptyScore",
    "行业政策评分": "industryPolicyScore",
    "舆情风险评分": "publicOpinionRiskScore",
    "监管处罚评分": "regulatoryPenaltyScore",
    "回撤表现评分": "drawdownPerformanceScore",
    "同类回撤对比评分": "peerDrawdownComparisonScore",
    "同类同期限回撤对比评分": "peerSameTermDrawdownComparisonScore",
    "波动表现评分": "volatilityPerformanceScore",
    "同类波动对比评分": "peerVolatilityComparisonScore",
    "同类同期限波动对比评分": "peerSameTermVolatilityComparisonScore",
    "下行波动率评分": "downsideVolatilityScore",
    "同类下行波动率对比评分": "peerDownsideVolatilityComparisonScore",
    "同类同期限下行波动率对比评分": "peerSameTermDownsideVolatilityComparisonScore",
    "宏观市场风险评分": "macroMarketRiskScore",
    "产品风险评分": "productRiskScore",
    "资产流动性风险评分": "assetLiquidityRiskScore",
    "信息披露情况评分": "informationDisclosureScore",
    "投资者流动性风险评分": "investorLiquidityRiskScore",
    "策略风险特征评分": "strategyRiskCharacteristicScore",
    "策略风险实施评分": "strategyRiskImplementationScore",
    "行业风险评分": "industryRiskScore",
    "风险定量指标评分": "riskQuantitativeIndicatorScore",
    "风险定性指标评分": "riskQualitativeIndicatorScore",
    "风险预测模型评分": "riskPredictionModelScore",
    "风险预测一级分档": "riskPredictionTier1",
    "风险预测二级分档": "riskPredictionTier2",
    "策略定性评价评分": "strategyQualitativeEvaluationScore",
    "管理规模评分": "managementScaleScore",
    "规模变动率评分": "scaleChangeRateScore",
    "夏普比率评分": "sharpeRatioScore",
    "同类夏普比率对比评分": "peerSharpeRatioComparisonScore",
    "同类同期限夏普比率对比评分": "peerSameTermSharpeRatioComparisonScore",
    "卡玛比率评分": "calmarRatioScore",
    "同类卡玛比率对比评分": "peerCalmarRatioComparisonScore",
    "同类同期限卡玛比率对比评分": "peerSameTermCalmarRatioComparisonScore",
    "信息比率评分": "informationRatioScore",
    "同类信息比率对比评分": "peerInformationRatioComparisonScore",
    "同类同期限信息比率对比评分": "peerSameTermInformationRatioComparisonScore",
    "策略综合评价评分": "strategyComprehensiveEvaluationScore",
    "收益预测评分": "returnPredictionScore",
    "风险预测评分": "riskPredictionScore",
    "规模管理能力评分": "scaleManagementCapabilityScore",
    "综合定量指标评分": "comprehensiveQuantitativeIndicatorScore",
    "综合定性指标评分": "comprehensiveQualitativeIndicatorScore",
    "综合预测模型评分": "comprehensivePredictionModelScore",
    "综合预测一级分档": "comprehensivePredictionTier1",
    "综合预测二级分档": "comprehensivePredictionTier2",
}


def categorize_header(cn_header: str) -> str:
    h = cn_header.strip()

    if h in MAIN_FIELDS:
        return "main"

    # 预测字段：以PREDICTION_MAP key + "_"开头
    for pk in PREDICTION_MAP:
        if h.startswith(pk + "_"):
            return "prediction"

    # 同类对比数据（含同类/同类同期限 + 排名/击败/统计指标）
    if "同类" in h:
        return "peer"

    if any(k in h for k in [
        "年化收益率", "最大回撤", "波动率", "下行波动率",
        "夏普比率", "卡玛比率", "信息比率",
    ]):
        return "performance"

    if "评分" in h or "匹配度" in h:
        return "score"

    if "资产下限" in h or "资产上限" in h:
        return "asset"

    if any(k in h for k in [
        "费用日期", "销售费", "固定管理费", "托管费",
        "认购费", "申购费", "赎回费", "费用来源",
        "浮动费用", "计费基础", "计费方式", "收取比例", "费率上限",
    ]):
        return "fee"

    if any(k in h for k in [
        "认购起点", "申购起点", "认购递增", "申购递增",
        "存续期内是否开放申购", "申购频率1", "申购频率2", "申购频率3",
        "存续期内是否开放赎回", "到期自动赎回",
        "最低赎回份额", "赎回递增", "最低持有份额",
        "赎回频率1", "赎回频率2", "赎回频率3",
        "巨额赎回标准", "是否可质押", "是否可转让", "是否可紧急赎回",
        "申购频率（天）", "赎回频率（天）",
        "业绩比较基准形式", "业绩比较基准下限", "业绩比较基准上限", "业绩比较基准中值",
        "认购/申购最长站岗期限", "投资本金到账日",
    ]):
        return "trade"

    if "任职" in h or "投资经理" in h:
        return "manager"

    if any(k in h for k in [
        "回撤次数", "累计回撤天数", "平均单次回撤天数", "最长回撤天数",
        "累计修复天数", "平均单次修复天数", "最长修复天数",
        "累计下降天数", "平均单次下降天数", "最长下降天数",
        "平均单次回撤幅度", "回撤幅度标准差",
        "破净回撤次数", "回撤天数占比",
        "达基回撤次数", "不达基回撤次数",
        "破净次数", "累计破净天数", "平均单次破净天数", "最长破净天数",
        "破净天数占比", "达基次数", "达基率",
        "超额收益次数", "超额收益率",
    ]):
        return "drawdown_detail"

    return "main"


def translate_header(header: str) -> str:
    header = header.strip()

    # 1. 直接手动映射
    if header in MANUAL_MAP:
        return MANUAL_MAP[header]

    # 2. 预测字段：{PREDICTION_MAP key}_{suffix}
    for pred_key, pred_val in PREDICTION_MAP.items():
        if header.startswith(pred_key + "_"):
            suffix = header[len(pred_key) + 1:]
            if suffix in PREDICTION_SUFFIX_MAP:
                return pred_val + "_" + PREDICTION_SUFFIX_MAP[suffix]

    # 3. 周期类模式
    for period_key, period_val in PERIOD_MAP.items():
        if not header.startswith(period_key):
            continue
        rest = header[len(period_key):]

        # 3a. {period}{metric}_同类同期限{stat}（有下划线，统计指标）
        if "_同类同期限" in rest:
            metric_part = rest[:rest.index("_同类同期限")]
            stat_part = rest[rest.index("_同类同期限") + len("_同类同期限"):]
            metric_val = METRIC_MAP.get(metric_part, metric_part)
            stat_val = PEER_METRIC_MAP.get(stat_part, stat_part)
            return f"{period_val}_{metric_val}_peerSameTerm_{stat_val}"

        # 3b. {period}{metric}_同类{stat}（有下划线，统计指标）
        if "_同类" in rest:
            metric_part = rest[:rest.index("_同类")]
            stat_part = rest[rest.index("_同类") + len("_同类"):]
            metric_val = METRIC_MAP.get(metric_part, metric_part)
            stat_val = PEER_METRIC_MAP.get(stat_part, stat_part)
            return f"{period_val}_{metric_val}_peer_{stat_val}"

        # 3c. {period}{metric}同类同期限{peer_rank_suffix}（无下划线，排名/击败）
        if "同类同期限" in rest:
            metric_part = rest[:rest.index("同类同期限")]
            suffix_part = rest[rest.index("同类同期限") + len("同类同期限"):]
            metric_val = METRIC_MAP.get(metric_part, metric_part)
            suffix_val = PEER_RANK_SUFFIX_MAP.get(suffix_part, suffix_part)
            return f"{period_val}_{metric_val}_peerSameTerm_{suffix_val}"

        # 3d. {period}{metric}同类{peer_rank_suffix}（无下划线，排名/击败）
        if "同类" in rest:
            metric_part = rest[:rest.index("同类")]
            suffix_part = rest[rest.index("同类") + len("同类"):]
            metric_val = METRIC_MAP.get(metric_part, metric_part)
            suffix_val = PEER_RANK_SUFFIX_MAP.get(suffix_part, suffix_part)
            return f"{period_val}_{metric_val}_peer_{suffix_val}"

        # 3e. {period}{metric}评分
        if rest.endswith("评分"):
            metric_part = rest[:-2]
            metric_val = METRIC_MAP.get(metric_part, metric_part)
            return f"{period_val}_{metric_val}_score"

        # 3f. {period}{METRIC_MAP key}
        if rest in METRIC_MAP:
            return f"{period_val}_{METRIC_MAP[rest]}"

        # 3g. {period}{DRAWDOWN_DETAIL_MAP key}
        if rest in DRAWDOWN_DETAIL_MAP:
            return f"{period_val}_{DRAWDOWN_DETAIL_MAP[rest]}"

        # 3h. {period}{rest} fallback
        return f"{period_val}_{rest}"

    return header


MAIN_INDEX_MAPPINGS = {
    "dynamic": True,
    "properties": {
        "productId": {"type": "keyword"},
        "subId": {"type": "keyword"},
        "productCode": {"type": "keyword"},
        "productName": {"type": "keyword"},
        "issuingInstitution": {"type": "keyword"},
        "productStatus": {"type": "keyword"},
        "riskLevel": {"type": "keyword"},
        "investmentType": {"type": "keyword"},
        "operationMode": {"type": "keyword"},
        "openType": {"type": "keyword"},
        "raisingType": {"type": "keyword"},
        "raisingCurrency": {"type": "keyword"},
    }
}

SUB_INDEX_MAPPINGS = {
    "dynamic": True,
    "properties": {
        "productId": {"type": "keyword"},
        "subId": {"type": "keyword"},
    }
}

FIELD_MAPPING_INDEX_MAPPINGS = {
    "dynamic": True,
    "properties": {
        "cnName": {"type": "keyword"},
        "enName": {"type": "keyword"},
        "category": {"type": "keyword"},
    }
}

INDEX_MAPPINGS_MAP = {
    "main": MAIN_INDEX_MAPPINGS,
    "field_mapping": FIELD_MAPPING_INDEX_MAPPINGS,
}


def create_indices(client: Elasticsearch):
    for category, index_name in CATEGORY_INDEX_MAP.items():
        if client.indices.exists(index=index_name):
            print(f"  [{category}] Deleting old index '{index_name}' ...")
            client.indices.delete(index=index_name)
            print(f"  [{category}] Old index '{index_name}' deleted.")

        mappings = INDEX_MAPPINGS_MAP.get(category, SUB_INDEX_MAPPINGS)
        try:
            client.indices.create(index=index_name, body={
                "settings": {
                    "index": {
                        "mapping": {"total_fields": {"limit": 2000}},
                        "number_of_shards": 1,
                        "number_of_replicas": 0,
                    }
                },
                "mappings": mappings
            })
            print(f"  [{category}] Index '{index_name}' created.")
        except Exception as e:
            if "resource_already_exists_exception" in str(e):
                print(f"  [{category}] Index '{index_name}' already exists (concurrent).")
            else:
                print(f"  [{category}] Failed to create index '{index_name}': {e}")
                raise


def parse_and_sync(result_data: pd.DataFrame, client: Elasticsearch, logger=None, error_logger=None):
    raw_headers = list(result_data.columns)
    translated_headers = [translate_header(h) for h in raw_headers]
    categories = [categorize_header(h) for h in raw_headers]

    category_counts = {}
    for cat in categories:
        category_counts[cat] = category_counts.get(cat, 0) + 1

    def _log(msg):
        if logger:
            logger.info(msg, blank=8)
        else:
            print(msg)

    _log(f"Total columns: {len(raw_headers)}")
    _log("Column distribution by category:")
    for cat, cnt in sorted(category_counts.items(), key=lambda x: -x[1]):
        index_name = CATEGORY_INDEX_MAP.get(cat, "unknown")
        _log(f"  {cat:20s} -> {index_name:40s} : {cnt} columns")

    actions = []
    total_rows = 0
    synced_rows = 0

    for idx, row in result_data.iterrows():
        total_rows += 1

        docs_by_category = {}
        for i, col in enumerate(raw_headers):
            val = row[col]
            if pd.isna(val) or str(val).strip() == "" or str(val).lower() == "nan" or str(val).lower() == "none":
                continue
            cat = categories[i]
            en_key = translated_headers[i]
            if cat not in docs_by_category:
                docs_by_category[cat] = {}
            # 统一转为字符串，避免ES动态映射类型冲突（如数字字段混入文本值）
            docs_by_category[cat][en_key] = str(val)

        if not docs_by_category:
            continue

        product_id = None
        sub_id = None
        for cat, doc in docs_by_category.items():
            if "productId" in doc:
                product_id = doc["productId"]
            if "subId" in doc:
                sub_id = doc["subId"]

        if not product_id:
            for cat, doc in docs_by_category.items():
                if "productCode" in doc:
                    product_id = doc["productCode"]
                    break
        if not product_id:
            product_id = str(total_rows)
        if not sub_id:
            sub_id = "0"

        doc_id = f"{product_id}_{sub_id}"

        for cat, doc in docs_by_category.items():
            if cat != "main":
                if "productId" not in doc:
                    doc["productId"] = product_id
                if "subId" not in doc:
                    doc["subId"] = sub_id

            index_name = CATEGORY_INDEX_MAP[cat]
            actions.append({
                "_index": index_name,
                "_id": doc_id,
                "_source": doc,
            })

        if len(actions) >= BATCH_SIZE:
            _bulk_sync(client, actions, error_logger)
            synced_rows += BATCH_SIZE
            _log(f"Synced ~{synced_rows}/{total_rows} rows ...")
            actions = []

    if actions:
        _bulk_sync(client, actions, error_logger)
        synced_rows += len(actions)

    _log(f"Done! Total rows: {total_rows}, Synced rows: {synced_rows}")

    # 将中英文字段映射写入 field_mapping 索引
    _log("Writing CN<->EN field mapping to field_mapping index ...")
    mapping_index = CATEGORY_INDEX_MAP["field_mapping"]
    mapping_actions = []
    for i, cn_name in enumerate(raw_headers):
        en_name = translated_headers[i]
        cat = categories[i]
        mapping_actions.append({
            "_index": mapping_index,
            "_id": en_name,
            "_source": {
                "cnName": cn_name,
                "enName": en_name,
                "category": cat,
            },
        })
    if mapping_actions:
        _bulk_sync(client, mapping_actions, error_logger)
    _log(f"Field mapping written: {len(mapping_actions)} fields")


def _bulk_sync(client: Elasticsearch, actions: list, error_logger=None):
    max_retries = 3
    for attempt in range(max_retries):
        try:
            success, errors = helpers.bulk(client, actions, raise_on_error=False, request_timeout=120)
            if errors:
                error_count = 0
                for err in errors:
                    if err.get("index", {}).get("status", 200) != 200:
                        error_count += 1
                        if error_count <= 3:
                            msg = f"  Bulk error: {err}"
                            if error_logger:
                                error_logger.error(msg)
                            else:
                                print(msg)
                if error_count > 3:
                    msg = f"  ... and {error_count - 3} more errors"
                    if error_logger:
                        error_logger.error(msg)
                    else:
                        print(msg)
            return
        except Exception as e:
            msg = f"Bulk sync attempt {attempt + 1} failed: {e}"
            if error_logger:
                error_logger.error(msg)
            else:
                print(msg)
            if attempt < max_retries - 1:
                time.sleep(2 ** attempt)
            else:
                raise


def save_result_data_to_es(result_data: pd.DataFrame, date: str, logger: my_log.MyLogger, error_logger: my_log.MyLogger):
    """
    将result_data保存到Elasticsearch（带中英文字段翻译）
    :param result_data: pandas DataFrame, 产品评价全部数据
    :param date: str, 日期
    :param logger: my_log.MyLogger, 日志
    :param error_logger: my_log.MyLogger, 错误日志
    """
    try:
        start_time = mydb_module.Format_Content_Begin(text='开始保存数据到Elasticsearch', use_log=logger, sign='*')
        logger.info(f'连接Elasticsearch: {ES_HOST}', blank=4)

        client = Elasticsearch([ES_HOST], verify_certs=False, request_timeout=120)
        if not client.ping():
            logger.error('无法连接到Elasticsearch')
            error_logger.error('无法连接到Elasticsearch')
            return

        logger.info('成功连接到Elasticsearch', blank=4)
        logger.info('开始创建索引', blank=4)

        create_indices(client)

        logger.info('索引创建完成', blank=4)
        logger.info('开始准备数据', blank=4)

        parse_and_sync(result_data, client, logger=logger, error_logger=error_logger)

        mydb_module.Format_Content_End(starttime=start_time, text='Elasticsearch保存完成', use_log=logger, sign='*')

    except Exception as e:
        logger.error(f'保存数据到Elasticsearch失败: {str(e)}')
        error_logger.error(f'保存数据到Elasticsearch失败: {str(e)}')
        import traceback
        error_logger.error(traceback.format_exc())


if __name__ == "__main__":
    # 独立运行示例：读取CSV文件同步到ES
    if len(sys.argv) < 2:
        print("Usage: python sync_eval_data.py <csv_file>")
        sys.exit(1)

    csv_file = sys.argv[1]
    df = pd.read_csv(csv_file)
    dummy_logger = my_log.MyLogger(name='es_sync')
    dummy_error_logger = my_log.MyLogger(name='es_sync_error')
    save_result_data_to_es(df, date='standalone', logger=dummy_logger, error_logger=dummy_error_logger)
