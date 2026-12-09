#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_es_field_dict.py
版本: v1.1
最后更新: 2026-10-10
从 ES 实际 mapping 导出评价数据库全字段清单到 Excel，含业务视角分类。
已有人工字段清单时拒绝覆盖；重建须另存到新的 OUTPUT_FILE。

输出列（9 列）：
    总序号 | 索引 | 索引内序号 | 英文字段 | 中文字段 | 类型 | 业务含义 | 业务主题 | 备注

数据来源：
    1. ES 实际 mapping（GET /{index}/_mapping）—— 真实存在的字段与类型
    2. evaluates_field_mapping 索引（1,489 条 en->cn 动态映射）
    3. scripts/field_maps.py 硬编码映射常量
    4. ES评价数据库_字典.md 第四部分各索引字段清单 —— 补充"业务含义"列
    5. 动态字段命名模式解析（performance/peer/drawdown_detail/prediction）

用法：
    python export_es_field_dict.py
"""

import json
import re
import urllib.request
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# ============================================================
# 路径与常量
# ============================================================

SCRIPT_DIR = Path(__file__).resolve().parent
KB_ROOT = SCRIPT_DIR.parent
DICT_DIR = KB_ROOT / "1、数据库介绍" / "数据库字典"
MD_FILE = DICT_DIR / "ES评价数据库_字典.md"
OUTPUT_FILE = DICT_DIR / "ES评价数据库_字段清单_业务视角.xlsx"

from field_maps import ES_HOST  # 支持 ES_HOST 环境变量覆盖（切换白名单地址）

# 11 个索引（顺序与字典保持一致）
INDEXES = [
    # (index_name, category, index_cn_name)
    ("evaluates", "main", "主索引"),
    ("evaluates_performance", "performance", "业绩指标"),
    ("evaluates_asset", "asset", "资产配置"),
    ("evaluates_trade", "trade", "交易规则"),
    ("evaluates_fee", "fee", "费用信息"),
    ("evaluates_manager", "manager", "投资经理"),
    ("evaluates_peer", "peer", "同类对比"),
    ("evaluates_drawdown_detail", "drawdown_detail", "回撤/破净明细"),
    ("evaluates_score", "score", "评价评分"),
    ("evaluates_prediction", "prediction", "预测数据"),
    ("evaluates_field_mapping", "field_mapping", "字段映射元数据"),
]

# md 文档 §4.X 章节号 -> category
SECTION_TO_CATEGORY = {
    "4.1": "main",
    "4.2": "performance",
    "4.3": "asset",
    "4.4": "trade",
    "4.5": "fee",
    "4.6": "manager",
    "4.7": "peer",
    "4.8": "drawdown_detail",
    "4.9": "score",
    "4.10": "prediction",
    "4.11": "field_mapping",
}


# ============================================================
# ES 访问（urllib 直连，绕过 elasticsearch-py 版本兼容问题）
# ============================================================

def _es_get(url, timeout=60):
    req = urllib.request.Request(url, headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())


def _es_post(url, body, timeout=60):
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())


def fetch_es_mapping(index_name):
    """获取 ES 索引 mapping，返回 [(field_name, es_type), ...]（按 ES 内部顺序）"""
    url = f"{ES_HOST}/{index_name}/_mapping"
    data = _es_get(url)
    props = data[index_name]["mappings"].get("properties", {})
    result = []
    for fname, fdef in props.items():
        ftype = fdef.get("type", "")
        if not ftype and "properties" in fdef:
            ftype = "nested"
        if not ftype:
            # dynamic mapping 默认 text
            ftype = "text"
        result.append((fname, ftype))
    return result


def fetch_field_mapping_index():
    """从 evaluates_field_mapping 索引拉所有 en->cn 映射（约 1,489 条）"""
    all_pairs = {}
    body = {"query": {"match_all": {}}, "size": 1000, "sort": ["_doc"]}
    result = _es_post(f"{ES_HOST}/evaluates_field_mapping/_search?scroll=2m", body)
    scroll_id = result.get("_scroll_id")
    hits = result.get("hits", {}).get("hits", [])
    while hits:
        for h in hits:
            src = h.get("_source", {})
            en = src.get("enName")
            cn = src.get("cnName")
            if en and cn and en not in all_pairs:
                all_pairs[en] = cn
        if not scroll_id:
            break
        result = _es_post(
            f"{ES_HOST}/_search/scroll", {"scroll": "2m", "scroll_id": scroll_id}
        )
        scroll_id = result.get("_scroll_id")
        hits = result.get("hits", {}).get("hits", [])
    return all_pairs


def fetch_doc_count(index_name):
    """获取索引文档数"""
    try:
        data = _es_get(f"{ES_HOST}/{index_name}/_count")
        return data.get("count", 0)
    except Exception:
        return 0


# ============================================================
# 加载 field_maps.py 硬编码映射
# ============================================================

def load_hardcoded_maps():
    """从 field_maps.py 加载硬编码映射常量"""
    import field_maps

    en2cn = {}
    for attr in (
        "MANUAL_MAP",
        "METRIC_MAP",
        "PREDICTION_MAP",
        "DRAWDOWN_DETAIL_MAP",
        "PEER_METRIC_MAP",
        "PEER_RANK_SUFFIX_MAP",
        "PREDICTION_SUFFIX_MAP",
    ):
        mp = getattr(field_maps, attr, {})
        for cn, en in mp.items():
            # 只在 key 是中文时才加入反向映射
            # （MANUAL_MAP 里有少量 key 是英文下划线格式如 "product_id"，
            #   不是真正的中文名，过滤掉避免污染 en2cn）
            if not re.search(r"[\u4e00-\u9fff]", cn):
                continue
            if en not in en2cn:
                en2cn[en] = cn

    # 周期映射 EN -> CN
    period_en2cn = {en: cn for cn, en in getattr(field_maps, "PERIOD_MAP", {}).items()}
    period_en2cn.update(
        {
            "lastOpenCycle": "最近一个开放周期",
            "maxOpenCycle": "最高开放周期",
            "minOpenCycle": "最低开放周期",
        }
    )

    return en2cn, period_en2cn


# ============================================================
# 解析 md 文档第四部分，提取业务含义
# ============================================================

def expand_field_pattern(pattern):
    """展开字段缩写，返回字段名列表

    例：
      'feeBasis1-6' -> ['feeBasis1', ..., 'feeBasis6']
      'purchaseFrequency1/2/3' -> ['purchaseFrequency1', 'purchaseFrequency2', 'purchaseFrequency3']
      'productId / subId' -> ['productId', 'subId']
      'feeRate1And2And3' -> ['feeRate1And2And3']  # 不展开
    """
    pattern = pattern.strip()
    # 含 ' / ' 的多字段
    if " / " in pattern:
        return [p.strip() for p in pattern.split(" / ") if p.strip()]
    # 数字范围: prefix1-6
    m = re.match(r"^([a-zA-Z]+)(\d+)-(\d+)$", pattern)
    if m:
        prefix, start, end = m.group(1), int(m.group(2)), int(m.group(3))
        return [f"{prefix}{i}" for i in range(start, end + 1)]
    # 斜杠分隔数字后缀: prefix1/2/3
    m = re.match(r"^([a-zA-Z]+)(\d+(?:/\d+)+)$", pattern)
    if m:
        prefix = m.group(1)
        nums = m.group(2).split("/")
        return [f"{prefix}{n}" for n in nums]
    return [pattern]


def parse_md_business_meanings():
    """解析 ES评价数据库_字典.md 第四部分，返回
    {category: {field_en: (cn_name, business_meaning)}}
    """
    text = MD_FILE.read_text(encoding="utf-8")
    lines = text.split("\n")

    # 先确定 §4 各章节的行号范围，用于判断表格归属
    current_category = None
    in_section_4 = False

    # 结果：{category: {field_en: (cn, meaning)}}
    result = {cat: {} for cat in SECTION_TO_CATEGORY.values()}

    # 解析表格
    current_headers = None
    current_rows = []

    def flush_table():
        nonlocal current_headers, current_rows
        if not current_headers or not current_rows or current_category is None:
            current_headers = None
            current_rows = []
            return
        # 识别列含义
        col_map = {}
        for i, h in enumerate(current_headers):
            h_clean = h.strip()
            if h_clean == "#":
                col_map["seq"] = i
            elif "英文" in h_clean:
                col_map["en"] = i
            elif "中文" in h_clean:
                col_map["cn"] = i
            elif "类型" in h_clean:
                col_map["type"] = i
            elif "业务" in h_clean or "含义" in h_clean:
                col_map["meaning"] = i
            elif "单位" in h_clean:
                col_map["unit"] = i

        if "en" not in col_map:
            current_headers = None
            current_rows = []
            return

        for row in current_rows:
            if len(row) <= col_map["en"]:
                continue
            en_raw = row[col_map["en"]].strip()
            if not en_raw or en_raw == "-":
                continue
            cn = row[col_map["cn"]].strip() if "cn" in col_map and len(row) > col_map["cn"] else ""
            meaning = (
                row[col_map["meaning"]].strip()
                if "meaning" in col_map and len(row) > col_map["meaning"]
                else ""
            )
            unit = (
                row[col_map["unit"]].strip()
                if "unit" in col_map and len(row) > col_map["unit"]
                else ""
            )
            if meaning == "-":
                meaning = ""
            if unit and unit != "-":
                meaning = f"单位：{unit}" if not meaning else f"{meaning}（单位：{unit}）"

            # 展开缩写
            for field_en in expand_field_pattern(en_raw):
                if field_en and field_en not in result[current_category]:
                    result[current_category][field_en] = (cn, meaning)

        current_headers = None
        current_rows = []

    for line in lines:
        # 章节标题
        if line.startswith("#"):
            flush_table()
            m = re.match(r"^#+\s*(4\.\d+)", line)
            if m:
                section_num = m.group(1)
                current_category = SECTION_TO_CATEGORY.get(section_num)
                in_section_4 = current_category is not None
            else:
                # 离开 §4
                if in_section_4 and not line.startswith("####") and not line.startswith("#####"):
                    # 检查是否是 §5 之后
                    m2 = re.match(r"^#+\s*(\d+)\.", line)
                    if m2 and int(m2.group(1)) >= 5:
                        in_section_4 = False
                        current_category = None
            continue

        if not in_section_4:
            continue

        stripped = line.strip()
        # 表格行
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped.split("|")[1:-1]]
            # 分隔行
            if cells and all(re.match(r"^[-:]+$", c) for c in cells if c):
                continue
            if not current_headers:
                current_headers = cells
            else:
                current_rows.append(cells)
        else:
            # 非表格行，结束当前表格
            flush_table()

    flush_table()
    return result


# ============================================================
# 动态字段业务含义推导
# ============================================================

# peer 聚合后缀 EN -> CN
PEER_AGG_CN = {
    "peer_max": "同类最大值",
    "peer_min": "同类最小值",
    "peer_mean": "同类均值",
    "peer_median": "同类中位数",
    "peer_p25": "同类25%分位数",
    "peer_p75": "同类75%分位数",
    "peer_rank": "同类排名",
    "peer_排名评分": "同类排名评分",
    "peer_beatCount": "同类击败数量",
    "peer_beatRate": "同类击败比率",
    "peer_beatRateScore": "同类击败比率评分",
    "peerSameTerm_max": "同类同期限最大值",
    "peerSameTerm_min": "同类同期限最小值",
    "peerSameTerm_mean": "同类同期限均值",
    "peerSameTerm_median": "同类同期限中位数",
    "peerSameTerm_p25": "同类同期限25%分位数",
    "peerSameTerm_p75": "同类同期限75%分位数",
    "peerSameTerm_rank": "同类同期限排名",
    "peerSameTerm_排名评分": "同类同期限排名评分",
    "peerSameTerm_beatCount": "同类同期限击败数量",
    "peerSameTerm_beatRate": "同类同期限击败比率",
    "peerSameTerm_beatRateScore": "同类同期限击败比率评分",
}

# prediction 类型与后缀
PREDICTION_TYPE_CN = {
    "returnPredictionModelScore": "收益预测模型评分",
    "returnPredictionTier1": "收益预测一级分档",
    "returnPredictionTier2": "收益预测二级分档",
    "riskPredictionModelScore": "风险预测模型评分",
    "riskPredictionTier1": "风险预测一级分档",
    "riskPredictionTier2": "风险预测二级分档",
    "comprehensivePredictionModelScore": "综合预测模型评分",
    "comprehensivePredictionTier1": "综合预测一级分档",
    "comprehensivePredictionTier2": "综合预测二级分档",
}
PREDICTION_SUFFIX_CN = {
    "rank": "全市场排名",
    "peerRank": "同类排名",
    "beatRate": "全市场跑赢比率",
    "peerBeatRate": "同类跑赢比率",
}


def derive_dynamic_cn_and_meaning(field_en, index_cat, en2cn, period_en2cn):
    """对动态字段推导 (中文名, 业务含义)。
    若无法解析返回 (None, None)。
    """
    parts = field_en.split("_")
    if len(parts) < 2:
        return None, None

    # performance: {period}_{metric}[_score]
    if index_cat == "performance":
        period_cn = period_en2cn.get(parts[0])
        if not period_cn:
            return None, None
        if parts[-1] == "score" and len(parts) >= 3:
            metric_en = "_".join(parts[1:-1])
            metric_cn = en2cn.get(metric_en, metric_en)
            cn = f"{period_cn}{metric_cn}评分"
            return cn, cn
        else:
            metric_en = "_".join(parts[1:])
            metric_cn = en2cn.get(metric_en, metric_en)
            cn = f"{period_cn}{metric_cn}"
            return cn, cn

    # peer: {period}_{metric}_{aggregation}
    if index_cat == "peer":
        period_cn = period_en2cn.get(parts[0])
        if not period_cn:
            return None, None
        # 按后缀长度降序匹配
        for agg_suffix in sorted(PEER_AGG_CN.keys(), key=len, reverse=True):
            if field_en.endswith("_" + agg_suffix):
                metric_en = field_en[len(parts[0]) + 1 : -(len(agg_suffix) + 1)]
                if not metric_en:
                    continue
                metric_cn = en2cn.get(metric_en, metric_en)
                agg_cn = PEER_AGG_CN[agg_suffix]
                cn = f"{period_cn}{metric_cn}{agg_cn}"
                return cn, cn
        return None, None

    # drawdown_detail: {period}_{metric}
    if index_cat == "drawdown_detail":
        period_cn = period_en2cn.get(parts[0])
        if not period_cn:
            return None, None
        metric_en = "_".join(parts[1:])
        metric_cn = en2cn.get(metric_en, metric_en)
        cn = f"{period_cn}{metric_cn}"
        return cn, cn

    # prediction: {type}_{suffix}
    if index_cat == "prediction":
        for suffix in PREDICTION_SUFFIX_CN:
            if field_en.endswith("_" + suffix):
                type_en = field_en[: -(len(suffix) + 1)]
                type_cn = PREDICTION_TYPE_CN.get(type_en)
                if not type_cn:
                    return None, None
                suffix_cn = PREDICTION_SUFFIX_CN[suffix]
                cn = f"{type_cn}{suffix_cn}"
                return cn, cn
        return None, None

    return None, None


# ============================================================
# 业务主题分类
# ============================================================

def classify_topic(index_cat, field_en):
    """根据索引与字段名，返回业务主题大类"""
    if index_cat == "field_mapping":
        return "字段元数据"

    if field_en in ("productId", "subId"):
        return "产品标识"

    if index_cat == "main":
        if field_en in (
            "productCode", "productName", "subShareProductName", "saleCode",
            "issuingInstitution", "institutionType",
            "operationMode", "openType", "riskLevel",
        ):
            return "产品识别"
        if (
            field_en.startswith("raising")
            or field_en in (
                "actualRaisingScale", "customerType", "salesTarget",
                "isMultiShare", "isInitialShare",
            )
        ):
            return "募集信息"
        if field_en in (
            "investmentCycleDays", "termType", "termCategory", "termNatureCategory",
        ):
            return "期限信息"
        if (
            field_en.startswith("investmentType")
            or field_en in (
                "productStrategy", "hasInvestmentManagementReport",
                "generalOrSimplified",
            )
        ):
            return "投资性质"
        # 规模/净值字段（含 scale/Scale/Nav/nav）
        if (
            "scale" in field_en.lower()
            or "nav" in field_en.lower()
            or field_en == "navUpdateFrequency"
        ):
            return "净值与规模"
        if field_en in (
            "productStatus", "date", "productEstablishDate", "productEndDate",
            "subShareEstablishDate", "subShareEndDate",
        ):
            return "状态与日期"
        if (
            "OpenCycle_returnRate" in field_en
            or field_en in ("winRate", "belowNavRate", "drawdownRecoveryDays")
        ):
            return "业绩与风险"
        if field_en.startswith("peer"):
            return "同类对比"
        if "Prediction" in field_en:
            return "预测数据"
        return "其他"

    return {
        "performance": "业绩表现",
        "asset": "资产配置",
        "trade": "交易规则",
        "fee": "费用信息",
        "manager": "投资经理",
        "peer": "同类对比",
        "drawdown_detail": "风险与回撤",
        "score": "评价评分",
        "prediction": "预测数据",
    }.get(index_cat, "其他")


# ============================================================
# 字段名 -> 中文名 与 业务含义 综合解析
# ============================================================

def resolve_field(
    field_en,
    index_cat,
    hardcoded_en2cn,
    dynamic_index_en2cn,
    md_meanings,
    period_en2cn,
):
    """综合多种来源解析字段，返回 (中文字段, 业务含义)

    优先级：
      对动态字段索引（performance/peer/drawdown_detail/prediction）：
        中文名优先用复合解析（命名规范，无下划线），动态映射索引兜底
      对静态字段：
        中文名：硬编码 > 动态映射索引 > md 中文名
      业务含义：md 文档 > 复合解析 > 中文名
    """
    # md 业务含义（所有索引都查）
    md_cn, md_meaning = md_meanings.get(index_cat, {}).get(field_en, ("", ""))

    # 对动态字段索引，优先复合解析（中文名更规范）
    if index_cat in ("performance", "peer", "drawdown_detail", "prediction"):
        dyn_cn, dyn_meaning = derive_dynamic_cn_and_meaning(
            field_en, index_cat, hardcoded_en2cn, period_en2cn
        )
        if dyn_cn:
            # 业务含义：md 优先，否则用复合解析
            meaning = md_meaning or dyn_meaning
            return dyn_cn, meaning

    # 静态字段或复合解析失败
    # 优先级：硬编码 > md 中文名 > 动态映射索引
    # （动态映射索引里部分中文名实为英文格式如 "product_id"，需过滤）
    cn_name = hardcoded_en2cn.get(field_en)
    if not cn_name and md_cn and re.search(r"[\u4e00-\u9fff]", md_cn):
        cn_name = md_cn
    if not cn_name:
        dyn_cn = dynamic_index_en2cn.get(field_en)
        if dyn_cn and re.search(r"[\u4e00-\u9fff]", dyn_cn):
            cn_name = dyn_cn
    if not cn_name and md_cn:
        cn_name = md_cn

    meaning = md_meaning

    # 兜底
    if not cn_name:
        cn_name = field_en
    # 主键字段兜底（部分索引的 md/动态映射未覆盖 productId/subId 中文名，
    # 或 md 合并写为"主键"，统一替换为具体中文名）
    if field_en in ("productId", "subId") and cn_name in ("productId", "subId", "主键", ""):
        cn_name = "产品ID" if field_en == "productId" else "子产品ID"
    if not meaning:
        meaning = md_cn or cn_name

    return cn_name, meaning


# ============================================================
# Excel 输出
# ============================================================

HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
HEADER_FONT = Font(name="微软雅黑", size=11, bold=True, color="FFFFFF")
CELL_FONT = Font(name="微软雅黑", size=10)
THIN_BORDER = Border(
    left=Side(style="thin", color="BFBFBF"),
    right=Side(style="thin", color="BFBFBF"),
    top=Side(style="thin", color="BFBFBF"),
    bottom=Side(style="thin", color="BFBFBF"),
)
ALT_FILL = PatternFill(start_color="F2F2F2", end_color="F2F2F2", fill_type="solid")
TOPIC_COLORS = {
    "产品标识": "FFE699",
    "产品识别": "DDEBF7",
    "募集信息": "FFF2CC",
    "期限信息": "FCE4D6",
    "投资性质": "E2EFDA",
    "净值与规模": "D9E1F2",
    "状态与日期": "EDEDED",
    "业绩表现": "F8CBAD",
    "业绩与风险": "F8CBAD",
    "风险与回撤": "F4B084",
    "资产配置": "C6E0B4",
    "交易规则": "BDD7EE",
    "费用信息": "FFD966",
    "投资经理": "B4C7E7",
    "同类对比": "D5BCE5",
    "评价评分": "FFC000",
    "预测数据": "C9C9FF",
    "字段元数据": "D9D9D9",
    "其他": "FFFFFF",
}


def _require_new_output():
    """重建工具不得覆盖已经有人工作业的字段清单。"""
    if Path(OUTPUT_FILE).exists():
        raise FileExistsError(
            f"输出文件已存在，拒绝重建以保护人工业务分类：{OUTPUT_FILE}。"
            "请将 OUTPUT_FILE 设置为不存在的新路径后另存；更新已有清单应仅追加新字段。"
        )


def write_excel(all_rows, index_summary, topic_summary):
    """生成 Excel 文件
    all_rows: list of dict, 每行包含：
        total_seq, index_name, index_cn, seq_in_index, field_en, field_cn,
        es_type, meaning, topic, remark
    """
    _require_new_output()
    wb = Workbook()

    # ---------- Sheet 1: 全字段清单 ----------
    ws = wb.active
    ws.title = "全字段清单"

    headers = [
        "总序号", "索引", "索引内序号", "英文字段", "中文字段",
        "类型", "业务含义", "业务主题", "备注",
    ]
    ws.append(headers)
    for col_idx, _ in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER

    for i, row in enumerate(all_rows, start=2):
        ws.cell(row=i, column=1, value=row["total_seq"])
        ws.cell(row=i, column=2, value=f"{row['index_name']}（{row['index_cn']}）")
        ws.cell(row=i, column=3, value=row["seq_in_index"])
        ws.cell(row=i, column=4, value=row["field_en"])
        ws.cell(row=i, column=5, value=row["field_cn"])
        ws.cell(row=i, column=6, value=row["es_type"])
        ws.cell(row=i, column=7, value=row["meaning"])
        ws.cell(row=i, column=8, value=row["topic"])
        ws.cell(row=i, column=9, value=row["remark"])

        topic_color = TOPIC_COLORS.get(row["topic"], "FFFFFF")
        for col_idx in range(1, 10):
            cell = ws.cell(row=i, column=col_idx)
            cell.font = CELL_FONT
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            # 业务主题列上色
            if col_idx == 8:
                cell.fill = PatternFill(
                    start_color=topic_color, end_color=topic_color, fill_type="solid"
                )
                cell.font = Font(name="微软雅黑", size=10, bold=True)
            elif i % 2 == 0:
                cell.fill = ALT_FILL

    # 列宽
    widths = [8, 30, 10, 45, 28, 10, 50, 14, 25]
    for col_idx, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(col_idx)].width = w

    # 冻结首行
    ws.freeze_panes = "A2"
    # 自动筛选
    ws.auto_filter.ref = f"A1:I{len(all_rows) + 1}"

    # ---------- Sheet 2: 索引汇总 ----------
    ws2 = wb.create_sheet("索引汇总")
    ws2.append(["索引名", "索引中文名", "业务用途", "文档数", "字段数"])
    for col_idx in range(1, 6):
        cell = ws2.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER

    for r in index_summary:
        ws2.append([
            r["index_name"], r["index_cn"], r["usage"],
            r["doc_count"], r["field_count"],
        ])
    for i in range(2, len(index_summary) + 2):
        for col_idx in range(1, 6):
            cell = ws2.cell(row=i, column=col_idx)
            cell.font = CELL_FONT
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=True)
    for col_idx, w in enumerate([30, 18, 35, 14, 10], 1):
        ws2.column_dimensions[get_column_letter(col_idx)].width = w
    ws2.freeze_panes = "A2"

    # ---------- Sheet 3: 业务主题汇总 ----------
    ws3 = wb.create_sheet("业务主题汇总")
    ws3.append(["业务主题", "字段数量", "占比"])
    for col_idx in range(1, 4):
        cell = ws3.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER

    total = sum(t["count"] for t in topic_summary) or 1
    for i, t in enumerate(topic_summary, start=2):
        ws3.cell(row=i, column=1, value=t["topic"])
        ws3.cell(row=i, column=2, value=t["count"])
        ws3.cell(row=i, column=3, value=f"{t['count'] * 100 / total:.1f}%")
        color = TOPIC_COLORS.get(t["topic"], "FFFFFF")
        for col_idx in range(1, 4):
            cell = ws3.cell(row=i, column=col_idx)
            cell.font = CELL_FONT
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="center")
            if col_idx == 1:
                cell.fill = PatternFill(
                    start_color=color, end_color=color, fill_type="solid"
                )
                cell.font = Font(name="微软雅黑", size=10, bold=True)
    for col_idx, w in enumerate([18, 12, 10], 1):
        ws3.column_dimensions[get_column_letter(col_idx)].width = w
    ws3.freeze_panes = "A2"

    # ---------- Sheet 4: 说明 ----------
    ws4 = wb.create_sheet("说明")
    notes = [
        ("ES 评价数据库字段清单（业务视角）", ""),
        ("", ""),
        ("数据来源", ""),
        ("  1. ES 实际 mapping", f"GET {ES_HOST}/{{index}}/_mapping（真实存在的字段与类型）"),
        ("  2. 动态映射索引", "evaluates_field_mapping（约 1,489 条 en->cn 映射）"),
        ("  3. 硬编码映射", "scripts/field_maps.py（MANUAL_MAP 等 7 个常量）"),
        ("  4. 业务含义", "ES评价数据库_字典.md 第四部分各索引字段清单"),
        ("  5. 动态字段解析", "performance/peer/drawdown_detail/prediction 按命名模式推导"),
        ("", ""),
        ("列说明", ""),
        ("  总序号", "全表顺序号（1..N）"),
        ("  索引", "ES 索引名（中文别名）"),
        ("  索引内序号", "该字段在所属索引内的顺序号"),
        ("  英文字段", "ES mapping 中的字段名（驼峰）"),
        ("  中文字段", "字段中文名（硬编码 > 动态映射 > 复合解析）"),
        ("  类型", "ES mapping 中的字段类型（keyword/text/date 等）"),
        ("  业务含义", "字段业务含义（md 文档 > 复合解析 > 中文名）"),
        ("  业务主题", "业务视角划分（产品识别/募集/期限/业绩/风险/费率/经理/评价/预测/同类对比 等）"),
        ("  备注", "特殊说明（如元数据索引、主键等）"),
        ("", ""),
        ("业务主题分类", ""),
        ("  产品标识", "productId / subId（所有索引通用主键）"),
        ("  产品识别", "产品名/编码/发行机构/机构类型等"),
        ("  募集信息", "募集日期/规模/客户类型/销售对象/多份额/初始份额"),
        ("  期限信息", "投资周期/期限类型/期限分类/期限性质"),
        ("  投资性质", "投资性质/二级分类/产品策略/投资管理报告"),
        ("  净值与规模", "最新规模/规模日期/累计净值/插值净值/净值更新频率"),
        ("  状态与日期", "产品状态/数据日期/成立结束日期"),
        ("  业绩表现", "performance 索引全部字段（分时间窗口的年化收益/回撤/夏普等）"),
        ("  业绩与风险", "主索引中的开放周期收益率/胜率/破净率/回撤修复天数"),
        ("  风险与回撤", "drawdown_detail 索引全部字段（分时间窗口的回撤/破净明细）"),
        ("  资产配置", "asset 索引全部字段（各类资产上下限）"),
        ("  交易规则", "trade 索引全部字段（认购/申购/赎回规则/业绩比较基准）"),
        ("  费用信息", "fee 索引全部字段（固定费率/浮动费率）"),
        ("  投资经理", "manager 索引全部字段（姓名/学历/经验/任期）"),
        ("  同类对比", "peer 索引全部字段 + 主索引同类对比字段"),
        ("  评价评分", "score 索引全部字段（综合/量化/宏观/经理/费率/灵活度/流动性等评分）"),
        ("  预测数据", "prediction 索引全部字段 + 主索引预测字段"),
        ("  字段元数据", "field_mapping 索引（cnName/enName/category）"),
        ("", ""),
        ("生成时间", ""),
    ]
    for i, (k, v) in enumerate(notes, start=1):
        ws4.cell(row=i, column=1, value=k)
        ws4.cell(row=i, column=2, value=v)
        if i == 1:
            ws4.cell(row=i, column=1).font = Font(name="微软雅黑", size=14, bold=True)
        elif k and not v:
            ws4.cell(row=i, column=1).font = Font(name="微软雅黑", size=11, bold=True, color="4472C4")
        else:
            ws4.cell(row=i, column=1).font = Font(name="微软雅黑", size=10, bold=True)
            ws4.cell(row=i, column=2).font = CELL_FONT
        ws4.cell(row=i, column=1).alignment = Alignment(vertical="center")
        ws4.cell(row=i, column=2).alignment = Alignment(vertical="center", wrap_text=True)
    ws4.column_dimensions["A"].width = 22
    ws4.column_dimensions["B"].width = 80

    # 写入生成时间
    from datetime import datetime
    ws4.cell(row=len(notes) + 1, column=1, value="")
    ws4.cell(row=len(notes) + 2, column=1, value="生成脚本")
    ws4.cell(row=len(notes) + 2, column=2, value="scripts/export_es_field_dict.py")
    ws4.cell(row=len(notes) + 2, column=1).font = Font(name="微软雅黑", size=10, bold=True)
    ws4.cell(row=len(notes) + 2, column=2).font = CELL_FONT

    _require_new_output()
    wb.save(OUTPUT_FILE)
    return OUTPUT_FILE


# ============================================================
# 主流程
# ============================================================

def main():
    _require_new_output()
    print("=" * 70)
    print("ES 评价数据库字段清单导出（业务视角）")
    print("=" * 70)

    # 1. 加载硬编码映射
    print("\n[1/5] 加载 field_maps.py 硬编码映射...")
    hardcoded_en2cn, period_en2cn = load_hardcoded_maps()
    print(f"      硬编码映射 {len(hardcoded_en2cn)} 条，周期映射 {len(period_en2cn)} 条")

    # 2. 从 ES 拉动态映射
    print("\n[2/5] 从 evaluates_field_mapping 索引拉动态映射...")
    try:
        dynamic_index_en2cn = fetch_field_mapping_index()
        print(f"      动态映射 {len(dynamic_index_en2cn)} 条")
    except Exception as e:
        print(f"      [WARN] 动态映射拉取失败：{e}")
        dynamic_index_en2cn = {}

    # 3. 解析 md 业务含义
    print("\n[3/5] 解析 ES评价数据库_字典.md 业务含义...")
    md_meanings = parse_md_business_meanings()
    total_md = sum(len(v) for v in md_meanings.values())
    print(f"      md 业务含义覆盖 {total_md} 条字段")
    for cat, fields in md_meanings.items():
        if fields:
            print(f"        - {cat}: {len(fields)} 条")

    # 4. 遍历每个索引，拉 mapping 并组装行
    print("\n[4/5] 从 ES 拉各索引 mapping 并组装字段清单...")
    all_rows = []
    index_summary = []
    topic_counter = {}
    total_seq = 0

    for index_name, category, index_cn in INDEXES:
        try:
            mapping = fetch_es_mapping(index_name)
        except Exception as e:
            print(f"      [ERROR] {index_name} mapping 拉取失败：{e}")
            continue

        doc_count = fetch_doc_count(index_name)
        field_count = len(mapping)
        print(f"      {index_name:<40s} 字段 {field_count:>4d}  文档 {doc_count:>10d}")

        index_summary.append({
            "index_name": index_name,
            "index_cn": index_cn,
            "usage": INDEX_USAGE.get(category, ""),
            "doc_count": doc_count,
            "field_count": field_count,
        })

        for seq_in_index, (field_en, es_type) in enumerate(mapping, start=1):
            total_seq += 1
            cn_name, meaning = resolve_field(
                field_en,
                category,
                hardcoded_en2cn,
                dynamic_index_en2cn,
                md_meanings,
                period_en2cn,
            )
            topic = classify_topic(category, field_en)
            topic_counter[topic] = topic_counter.get(topic, 0) + 1

            # 备注
            remark = ""
            if category == "field_mapping":
                remark = "元数据索引，提供字段名映射表"
            elif field_en in ("productId", "subId"):
                remark = "主键（所有业务索引通过 productId+subId 关联）"
            elif field_en == "date":
                remark = "数据快照日期"

            all_rows.append({
                "total_seq": total_seq,
                "index_name": index_name,
                "index_cn": index_cn,
                "seq_in_index": seq_in_index,
                "field_en": field_en,
                "field_cn": cn_name,
                "es_type": es_type,
                "meaning": meaning,
                "topic": topic,
                "remark": remark,
            })

    # 5. 业务主题汇总
    topic_summary = [
        {"topic": t, "count": c}
        for t, c in sorted(topic_counter.items(), key=lambda x: -x[1])
    ]

    # 6. 输出 Excel
    print(f"\n[5/5] 生成 Excel：{OUTPUT_FILE}")
    write_excel(all_rows, index_summary, topic_summary)

    print("\n" + "=" * 70)
    print(f"完成！共导出 {len(all_rows)} 个字段，覆盖 {len(INDEXES)} 个索引")
    print(f"业务主题分布：")
    for t in topic_summary:
        print(f"  {t['topic']:<12s}  {t['count']:>5d} 字段")
    print(f"\n输出文件：{OUTPUT_FILE}")
    print("=" * 70)


# 索引用途说明（用于"索引汇总"sheet）
INDEX_USAGE = {
    "main": "产品基础信息（含母/子产品）",
    "performance": "业绩指标（收益率、回撤、夏普等）",
    "asset": "资产配置上下限（货币/固收/权益等）",
    "trade": "交易规则（认购起点/赎回规则等）",
    "fee": "费用信息（销售费/管理费/浮动费率等）",
    "manager": "投资经理信息（学历/经验/任期）",
    "peer": "同类产品对比（含分位数/排名等）",
    "drawdown_detail": "回撤/破净明细（多时间窗口）",
    "score": "评价评分（定性/定量/综合）",
    "prediction": "预测数据（收益/风险/综合预测）",
    "field_mapping": "字段名映射元数据",
}


if __name__ == "__main__":
    main()
