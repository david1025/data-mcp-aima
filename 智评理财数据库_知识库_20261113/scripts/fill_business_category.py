#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
fill_business_category.py
版本: v1.1
最后更新: 2026-10-10
将 ES 字段清单的每个字段匹配到"每日评价数据表.xlsx"中的中文表名，
仅填写"业务大类"列的空单元格，保留已有人工大类、小类；无新增填充则不保存。

匹配策略（按优先级）：
  1. 中文名规范化匹配（去下划线、统一分位点/分位数为分位）
  2. peer 索引英文规则映射（分位类->同类产品表，排名类->评价数据表）
  3. prediction 索引英文前缀规则映射
  4. performance 索引 _score 字段规则映射
  5. 未匹配留空

冲突消歧：按 ES 指标类型（收益/风险/综合）选择对应表
"""

import re
import sys
from pathlib import Path

from openpyxl import load_workbook

DICT_DIR = Path(__file__).resolve().parent.parent / "1、数据库介绍" / "数据库字典"
PARAM_FILE = DICT_DIR / "每日评价数据表.xlsx"
ES_FILE = DICT_DIR / "ES评价数据库_字段清单_业务视角.xlsx"


# ============================================================
# 指标到评价维度的映射（用于消歧和规则映射）
# ============================================================

# 业绩指标 -> 评价维度（收益/风险/综合）
METRIC_TO_DIMENSION = {
    "annualizedReturn": "收益",
    "returnRate": "收益",
    "maxDrawdown": "风险",
    "volatility": "风险",
    "downsideVolatility": "风险",
    "sharpeRatio": "综合",
    "calmarRatio": "综合",
    "informationRatio": "综合",
}

# 评价维度 -> 评价数据表
DIMENSION_TO_DATA_TABLE = {
    "收益": "理财产品收益评价数据表",
    "风险": "理财产品风险评价数据表",
    "综合": "理财产品综合评价数据表",
}

# 评价维度 -> 评价结果表
DIMENSION_TO_RESULT_TABLE = {
    "收益": "理财产品收益评价结果表",
    "风险": "理财产品风险评价结果表",
    "综合": "理财产品综合评价结果表",
}

# 评价维度 -> 同类产品表
DIMENSION_TO_PEER_TABLE = {
    "收益": "同类产品收益表",
    "风险": "同类产品风险表",
    "综合": "同类产品综合表",
}

# 评价维度 -> 同类同期限产品表
DIMENSION_TO_PEER_SAME_TERM_TABLE = {
    "收益": "同类同期限产品收益表",
    "风险": "同类同期限产品风险表",
    "综合": "同类同期限产品综合表",
}

# peer 分位类后缀（-> 同类产品表 / 同类同期限产品表）
PEER_PERCENTILE_SUFFIXES = {
    "peer_max", "peer_min", "peer_mean", "peer_median",
    "peer_p25", "peer_p75",
    "peerSameTerm_max", "peerSameTerm_min", "peerSameTerm_mean",
    "peerSameTerm_median", "peerSameTerm_p25", "peerSameTerm_p75",
}

# peer 排名类后缀（-> 评价数据表）
PEER_RANK_SUFFIXES = {
    "peer_rank", "peer_beatCount", "peer_beatRate", "peer_beatRateScore",
    "peerSameTerm_rank", "peerSameTerm_beatCount",
    "peerSameTerm_beatRate", "peerSameTerm_beatRateScore",
}

# prediction 类型前缀 -> 评价结果表
PREDICTION_PREFIX_TO_TABLE = {
    "returnPrediction": "理财产品收益评价结果表",
    "riskPrediction": "理财产品风险评价结果表",
    "comprehensivePrediction": "理财产品综合评价结果表",
}

# drawdown_detail 指标 -> 详情表类型
DD_BELLOW_NAV_FIELDS = {
    "belowNavCount", "belowNavDrawdownCount",
    "totalBelowNavDays", "avgBelowNavDays", "maxBelowNavDays",
    "belowNavDaysRatio",
}
DD_REACH_BENCHMARK_FIELDS = {
    "reachBenchmarkCount", "reachBenchmarkRate",
    "excessReturnCount", "excessReturnRate",
}


# ============================================================
# 规范化
# ============================================================

def normalize_cn(name):
    """规范化中文名用于匹配"""
    if not name:
        return ""
    return (
        name.replace("_", "")
        .replace(" ", "")
        .replace("　", "")
        .replace("分位点", "分位")
        .replace("分位数", "分位")
    )


# ============================================================
# 读取参数表构建映射
# ============================================================

def load_param_table_mapping():
    """从参数表读取 {规范化中文名: [表名列表]} 映射"""
    wb = load_workbook(PARAM_FILE, read_only=True)
    ws = wb["参数表"]

    # {原始中文名: [表名列表]}
    raw_map = {}
    for row in ws.iter_rows(min_row=4, values_only=True):
        if len(row) < 5:
            continue
        cn_table = row[1]
        merged_cols = row[4]
        if not cn_table or not merged_cols:
            continue
        # 分割（同时处理英文逗号和中文逗号）
        cols = re.split(r"[,，]", str(merged_cols))
        for col in cols:
            col = col.strip()
            if not col:
                continue
            if col in raw_map:
                if cn_table not in raw_map[col]:
                    raw_map[col].append(cn_table)
            else:
                raw_map[col] = [cn_table]

    # {规范化中文名: [表名列表]}
    norm_map = {}
    for cn, tables in raw_map.items():
        norm = normalize_cn(cn)
        if norm in norm_map:
            for t in tables:
                if t not in norm_map[norm]:
                    norm_map[norm].append(t)
        else:
            norm_map[norm] = list(tables)

    wb.close()
    return raw_map, norm_map


# ============================================================
# 消歧
# ============================================================

def disambiguate(tables, field_en, index_cat):
    """从多个候选表名中选择最合适的一个"""
    if len(tables) == 1:
        return tables[0]

    # 按 ES 指标类型消歧
    dimension = None
    for metric, dim in METRIC_TO_DIMENSION.items():
        if metric in field_en:
            dimension = dim
            break

    if dimension:
        # 优先匹配对应维度的表
        preferred = [
            DIMENSION_TO_DATA_TABLE.get(dimension),
            DIMENSION_TO_RESULT_TABLE.get(dimension),
            DIMENSION_TO_PEER_TABLE.get(dimension),
            DIMENSION_TO_PEER_SAME_TERM_TABLE.get(dimension),
        ]
        for pref in preferred:
            if pref and pref in tables:
                return pref

    # 无法消歧，取第一个
    return tables[0] if tables else None


# ============================================================
# 匹配逻辑
# ============================================================

def parse_index_cat(index_name):
    """从索引名解析 category"""
    if not index_name:
        return ""
    # 格式: "evaluates_peer（同类对比）"
    m = re.match(r"evaluates_(\w+?)（", index_name)
    if m:
        return m.group(1)
    if "主索引" in index_name:
        return "main"
    return ""


def match_peer_field(field_en):
    """peer 索引字段规则映射"""
    parts = field_en.split("_")
    if len(parts) < 3:
        return None

    period = parts[0]

    # 确定指标
    metric = None
    for m in METRIC_TO_DIMENSION:
        if m in field_en:
            metric = m
            break
    if not metric:
        return None

    dimension = METRIC_TO_DIMENSION[metric]

    # 确定聚合后缀
    for suffix in sorted(PEER_PERCENTILE_SUFFIXES, key=len, reverse=True):
        if field_en.endswith("_" + suffix):
            if suffix.startswith("peerSameTerm"):
                return DIMENSION_TO_PEER_SAME_TERM_TABLE[dimension]
            else:
                return DIMENSION_TO_PEER_TABLE[dimension]

    for suffix in sorted(PEER_RANK_SUFFIXES, key=len, reverse=True):
        if field_en.endswith("_" + suffix):
            # 排名类 -> 评价数据表
            return DIMENSION_TO_DATA_TABLE[dimension]

    return None


def match_prediction_field(field_en):
    """prediction 索引字段规则映射"""
    for prefix, table in PREDICTION_PREFIX_TO_TABLE.items():
        if field_en.startswith(prefix):
            return table
    return None


def match_performance_score_field(field_en):
    """performance 索引 _score 字段规则映射"""
    if "_score" not in field_en:
        return None

    # 确定指标
    for metric, dim in METRIC_TO_DIMENSION.items():
        if metric in field_en:
            return DIMENSION_TO_RESULT_TABLE[dim]
    return None


def match_drawdown_field(field_en):
    """drawdown_detail 索引字段规则映射（中文名匹配失败时用）"""
    parts = field_en.split("_", 1)
    if len(parts) < 2:
        return None
    metric = parts[1]

    if metric in DD_BELLOW_NAV_FIELDS:
        return "理财产品破净详情数据表"
    if metric in DD_REACH_BENCHMARK_FIELDS:
        return "理财产品达基详情数据表"
    # 其余归回撤详情
    return "理财产品回撤详情数据表"


def match_field(field_en, field_cn, index_name, raw_map, norm_map):
    """主匹配函数：返回中文表名或 None"""
    index_cat = parse_index_cat(index_name)

    # === 层级 1：中文名规范化匹配 ===
    if field_cn:
        # 精确匹配
        if field_cn in raw_map:
            return disambiguate(raw_map[field_cn], field_en, index_cat)

        # 规范化匹配
        norm = normalize_cn(field_cn)
        if norm in norm_map:
            return disambiguate(norm_map[norm], field_en, index_cat)

    # === 层级 2：peer 索引英文规则映射 ===
    if index_cat == "peer":
        result = match_peer_field(field_en)
        if result:
            return result

    # === 层级 3：prediction 索引英文规则映射 ===
    if index_cat == "prediction":
        result = match_prediction_field(field_en)
        if result:
            return result

    # === 层级 4：performance 索引 _score 规则映射 ===
    if index_cat == "performance":
        result = match_performance_score_field(field_en)
        if result:
            return result

    # === 层级 5：drawdown_detail 索引规则映射 ===
    if index_cat == "drawdown_detail":
        result = match_drawdown_field(field_en)
        if result:
            return result

    # === 层级 6：score 索引 - 尝试用评分名称中的关键词 ===
    if index_cat == "score":
        # 开放周期收益率评分 -> 收益评价结果表
        if "OpenCycle" in field_en and "returnRate" in field_en:
            return "理财产品收益评价结果表"
        # 含"回撤"/"波动"/"下行"-> 风险结果表
        # 含"夏普"/"卡玛"/"信息" -> 综合结果表
        # 含"绝对收益"/"收益量化"/"收益定性" -> 收益结果表
        # 含"预测"-> 按预测类型
        # 含"综合"/"策略" -> 综合结果表
        if any(k in field_en for k in
               ["Drawdown", "Volatility", "belowNav", "Risk", "risk"]):
            if "Risk" in field_en or "risk" in field_en:
                return "理财产品风险评价结果表"
            return "理财产品风险评价结果表"
        if any(k in field_en for k in
               ["Sharpe", "Calmar", "Information", "Comprehensive", "Strategy"]):
            return "理财产品综合评价结果表"
        if any(k in field_en for k in
               ["absoluteReturn", "returnQuantitative", "returnQualitative",
                "Return"]):
            return "理财产品收益评价结果表"

    return None


# ============================================================
# 主流程
# ============================================================

def main():
    print("=" * 70)
    print("填充业务大类列")
    print("=" * 70)

    # 1. 读取参数表映射
    print("\n[1/3] 读取参数表映射...")
    raw_map, norm_map = load_param_table_mapping()
    print(f"      原始中文名: {len(raw_map)} 条")
    print(f"      规范化中文名: {len(norm_map)} 条")

    # 2. 读取 ES 字段清单并匹配
    print("\n[2/3] 匹配字段...")
    wb = load_workbook(ES_FILE)
    ws = wb["全字段清单"]

    # 确认表头（用户新增了"业务大类"列）
    header = [ws.cell(row=1, column=c).value for c in range(1, ws.max_column + 1)]
    print(f"      表头: {header}")

    # 找"业务大类"列号
    biz_col = None
    for c in range(1, ws.max_column + 1):
        if ws.cell(row=1, column=c).value == "业务大类":
            biz_col = c
            break
    if not biz_col:
        print("      [ERROR] 未找到'业务大类'列")
        return

    matched = 0
    unmatched = 0
    preserved = 0
    unmatched_samples = []
    table_counter = {}

    for r in range(2, ws.max_row + 1):
        existing = ws.cell(row=r, column=biz_col).value
        if existing is not None and str(existing).strip():
            preserved += 1
            continue
        field_en = ws.cell(row=r, column=4).value  # 英文字段
        field_cn = ws.cell(row=r, column=5).value  # 中文字段
        index_name = ws.cell(row=r, column=2).value  # 索引

        table = match_field(field_en, field_cn, index_name, raw_map, norm_map)

        if table:
            ws.cell(row=r, column=biz_col, value=table)
            matched += 1
            table_counter[table] = table_counter.get(table, 0) + 1
        else:
            unmatched += 1
            if len(unmatched_samples) < 15:
                unmatched_samples.append((index_name, field_en, field_cn))

    # 3. 保存
    if matched:
        print("\n[3/3] 保存新增的空白分类填充...")
        wb.save(ES_FILE)
    else:
        print("\n[3/3] 没有新增分类，保留原文件，不保存。")
    wb.close()

    total = matched + unmatched + preserved
    print(f"\n{'=' * 70}")
    print(f"匹配结果: 总 {total} 字段")
    print(f"  保留人工分类: {preserved}")
    print(f"  新填充成功: {matched} ({matched * 100 / max(total, 1):.1f}%)")
    print(f"  未匹配空白: {unmatched} ({unmatched * 100 / max(total, 1):.1f}%)")

    print(f"\n业务大类分布:")
    for table, cnt in sorted(table_counter.items(), key=lambda x: -x[1]):
        print(f"  {table:<30s}  {cnt:>5d} 字段")

    if unmatched_samples:
        print(f"\n未匹配字段示例:")
        for idx, en, cn in unmatched_samples:
            print(f"  {idx:<35s} | {en:<40s} | {cn}")

    print(f"\n输出文件: {ES_FILE}")
    print("=" * 70)


if __name__ == "__main__":
    main()
