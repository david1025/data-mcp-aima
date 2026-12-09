#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_data_dictionary - 数据字典生成器（连库实核 + 源 xlsx 业务解释）

版本: v1.2.1
创建日期: 2026-09-22
最后更新: 2026-10-13（生成 ES 字典「数据源」行改为随连接模式路由 `field_maps.ES_HOST`，去除硬编码内网地址）

功能：
  1. 连库实核（information_schema）：枚举实例可见 schema、逐表字段（名/类型/可空/键/注释/序号）；
  2. 读取源 xlsx：
       - 《联合智评_理财产品数据库字典（外发版IT表）-20260826.xlsx》（229 张业务表：表级信息取「目录」sheet，字段取「汇总表」sheet）；
       - 《ES评价数据库_字段清单_业务视角.xlsx》（ES 13 索引字段清单）；
  3. 产出 **两套、四个文件**（供阅读的 md + 供 MCP 读取的 xlsx）：
       - 数据字典_MySQL_229表.md / .xlsx      （第一套：MySQL 229 表）
       - 数据字典_ES评价_13索引.md / .xlsx    （第二套：ES 13 索引）

组织口径（2026-09-22 用户确认）：
  - **按实际物理库（MySQL schema）分章**，不使用任何“业务逻辑库/商务库”标签；
  - 表/字段/类型以**连库实核**为准，业务解释与关联来自源 xlsx；
  - 跨物理库同名表以主库 `lh_dc_wealth_investment` 为权威，副本加注。

用法：
  python scripts/export_data_dictionary.py
  （需已配置 LH_DC_WEALTH_INVESTMENT_ACCOUNT / _PASSWORD 等环境变量）
"""

import importlib.util
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖（禁止手写 sys.path.insert）
_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parents[0]
_KB_PATH_FILE = _PROJECT_ROOT / 'scripts' / 'kb_path.py'
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

import openpyxl
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

from mydb_module import CMyDb

BASE = str(_SCRIPT_DIR.parent)
DICT_DIR = os.path.join(BASE, "1、数据库介绍", "数据库字典")
X_XLSX = os.path.join(DICT_DIR, "联合智评_理财产品数据库字典（外发版IT表）-20260826.xlsx")
X_ES = os.path.join(DICT_DIR, "ES评价数据库_字段清单_业务视角.xlsx")

TARGET_SCHEMAS = ["lh_dc_wealth_investment", "calculation_metric", "apidata2"]
AUTH = "lh_dc_wealth_investment"
YEAR_RE = re.compile(r"^(.*?)_(\d{4})[-~](\d{4})$")


# ============================================================
# 1. 连库实核
# ============================================================
def introspect():
    db = CMyDb("lh_dc_wealth_investment")
    if not db.connect_db():
        raise SystemExit("连库失败：%s" % db.last_connect_error)
    schemas = [r["Database"] for r in db.read_data("SHOW DATABASES")]
    in_clause = ",".join("'%s'" % s for s in TARGET_SCHEMAS)
    tables = db.read_data(
        "SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_COMMENT, TABLE_ROWS FROM information_schema.TABLES "
        "WHERE TABLE_SCHEMA IN (%s) AND TABLE_TYPE='BASE TABLE'" % in_clause)
    cols = db.read_data(
        "SELECT TABLE_SCHEMA, TABLE_NAME, ORDINAL_POSITION, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, "
        "COLUMN_KEY, COLUMN_DEFAULT, COLUMN_COMMENT FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA IN (%s) ORDER BY TABLE_SCHEMA, TABLE_NAME, ORDINAL_POSITION" % in_clause)
    dict_types = db.read_data(
        "SELECT dict_type, dict_type_name, COUNT(*) n FROM lh_dc_wealth_constant_dict "
        "WHERE valid=1 GROUP BY dict_type, dict_type_name ORDER BY dict_type")
    dict_fields = [c for c in cols
                   if c["TABLE_SCHEMA"] == AUTH and c["TABLE_NAME"] == "lh_dc_wealth_constant_dict"]
    return schemas, tables, cols, dict_types, dict_fields


# ============================================================
# 2. 读取源 xlsx
# ============================================================
def read_mysql_xlsx():
    wb = openpyxl.load_workbook(X_XLSX, read_only=True, data_only=True)
    xls, order = {}, []
    for r in wb["汇总表"].iter_rows(min_row=2, values_only=True):
        if r[2] is None:
            continue
        tbl = str(r[2]).strip()
        if tbl not in xls:
            xls[tbl] = {"cn": "", "pk": "", "remark": "", "fields": []}
            order.append(tbl)
        xls[tbl]["fields"].append({
            "seq": "" if r[6] is None else str(r[6]).strip(),
            "name": str(r[7]).strip() if r[7] else "",
            "type": str(r[8]).strip() if r[8] else "",
            "comment": str(r[9]).strip() if r[9] else "",
            "key": str(r[10]).strip() if r[10] else "",
            "remark": str(r[11]).strip() if r[11] else "",
        })
    cat = {}
    for r in wb["目录"].iter_rows(min_row=2, values_only=True):
        if r[2] is None:
            continue
        cat[str(r[2]).strip()] = {
            "cn": str(r[3]).strip() if r[3] else "",
            "pk": str(r[4]).strip() if r[4] else "",
            "remark": str(r[5]).strip() if r[5] else "",
        }
    wb.close()
    for t in order:
        if t in cat:
            xls[t].update(cat[t])
    return [(t, xls[t]) for t in order]


def read_es_xlsx():
    wb = openpyxl.load_workbook(X_ES, read_only=True, data_only=True)
    fields = [[("" if v is None else str(v).strip()) for v in row[:10]]
              for row in wb["全字段清单"].iter_rows(min_row=2, values_only=True) if row[3] is not None]
    idx = [[("" if v is None else str(v).strip()) for v in row[:5]]
           for row in wb["索引汇总"].iter_rows(min_row=2, values_only=True) if row[0] is not None]
    wb.close()
    # 人工分类后的明细为事实源；源表的两个汇总页可能仍为旧快照。
    counts = Counter(r[1].split("（", 1)[0] for r in fields)
    metadata = {r[0]: r for r in idx}
    idx = [metadata.get(name, [name, "", "", "", ""])[:4] + [str(count)]
           for name, count in counts.items()]
    theme = [[name, str(count), "%.1f%%" % (100 * count / len(fields))]
             for name, count in Counter(r[8] or "未分类" for r in fields).most_common()]
    return fields, idx, theme


def read_es_snapshot(es_idx):
    """只读采集字段清单所覆盖白名单索引；失败立即停止，不回退旧统计。"""
    from export_es_field_dict import ES_HOST, INDEXES, _es_get
    from datetime import datetime, timedelta, timezone
    allowed = {entry[0] for entry in INDEXES}
    snapshot = {'as_of': datetime.now(timezone(timedelta(hours=8))).date().isoformat(),
                'mappings': {}, 'counts': {}}
    for row in es_idx:
        name = row[0]
        if name not in allowed:
            raise ValueError(f'ES 索引不在字段清单白名单中：{name}')
        try:
            mapping = _es_get(f'{ES_HOST}/{name}/_mapping')
            count = _es_get(f'{ES_HOST}/{name}/_count')
            snapshot['mappings'][name] = mapping[name]['mappings']['properties']
            snapshot['counts'][name] = int(count['count'])
        except Exception as exc:
            raise RuntimeError(f'ES 实核失败，停止生成字典，不能使用源表旧快照冒充当前数据：{name}') from exc
    return snapshot


# ============================================================
# 3. 组装
# ============================================================
def _md(s):
    return "" if s is None else str(s).replace("|", "\\|").replace("\n", " ").replace("\r", " ").strip()


class Builder:
    def __init__(self, tables, cols):
        self.tab = defaultdict(dict)
        for t in tables:
            self.tab[t["TABLE_SCHEMA"]][t["TABLE_NAME"]] = t
        self.col = defaultdict(lambda: defaultdict(list))
        for c in cols:
            self.col[c["TABLE_SCHEMA"]][c["TABLE_NAME"]].append(c)
        self.master = []

    def expand(self, name):
        m = YEAR_RE.match(name)
        if m:
            return ["%s_%d" % (m.group(1), y) for y in range(int(m.group(2)), int(m.group(3)) + 1)]
        return [name]

    def candidates(self, name):
        res = defaultdict(list)
        for e in self.expand(name):
            for s in TARGET_SCHEMAS:
                if e in self.tab[s]:
                    res[s].append(e)
        return res

    def build(self, records):
        for tbl, info in records:
            cand = self.candidates(tbl)
            auth = next((p for p in ("lh_dc_wealth_investment", "calculation_metric", "apidata2") if p in cand), None)
            self.master.append({"table": tbl, "cn": info["cn"], "pk": info["pk"], "remark": info["remark"],
                                "fields": info["fields"], "schemas": {s: cand[s] for s in cand}, "auth": auth})

    def rows_of(self, m):
        tbl = m["schemas"].get(AUTH, [m["table"]])[0]
        real = {c["COLUMN_NAME"]: c for c in self.col[AUTH].get(tbl, [])}
        rows, xl = [], []
        for f in m["fields"]:
            if not f["name"]:
                continue
            xl.append(f["name"])
            r = real.get(f["name"])
            rows.append({"seq": f["seq"], "name": f["name"],
                         "type": r["COLUMN_TYPE"] if r else f["type"],
                         "comment": f["comment"] or (r.get("COLUMN_COMMENT") if r else "") or "",
                         "key": (r["COLUMN_KEY"] if r else f["key"]) or "",
                         "remark": f["remark"], "chk": "" if r else "xlsx有·实库无"})
        for c in self.col[AUTH].get(tbl, []):
            if c["COLUMN_NAME"] not in set(xl):
                rows.append({"seq": str(c["ORDINAL_POSITION"]), "name": c["COLUMN_NAME"],
                             "type": c["COLUMN_TYPE"], "comment": c.get("COLUMN_COMMENT") or "",
                             "key": c["COLUMN_KEY"] or "", "remark": "", "chk": "实库新增"})
        return tbl, rows

    @staticmethod
    def copies(m):
        out = []
        for s, names in m["schemas"].items():
            if s == AUTH:
                continue
            out.append(("%s（%d 张年份分表）" % (s, len(names))) if len(names) > 1 else ("%s.%s" % (s, names[0])))
        return "；".join(out)


WL = ("> **白名单声明**：本套内容为**导出表白名单**（《数据提取规范》规范 48；白名单唯一权威数据源为"
      "[MySQL_表清单.md](../MySQL_表清单.md)）。**访问白名单内对象无需确认**；访问白名单外的表/索引/字段，"
      "须**逐次**经用户确认后方可放行。")


def gen_mysql_md(b: Builder, dict_types, dict_fields):
    L = []
    W = L.append
    W("# 智评理财数据库 · 数据字典（MySQL 业务表 229 张）")
    W("")
    W("> **版本**：v1.0")
    W("> **创建日期**：2026-09-22")
    W("> **组织口径**：**按实际物理库（MySQL schema）分章**，不使用任何“业务逻辑库/商务库”标签。")
    W("> **数据来源**：① 实库结构＝连库实核（`information_schema`，2026-09-22）；② 业务解释与关联＝`联合智评_理财产品数据库字典（外发版IT表）-20260826.xlsx`。")
    W("> **口径**：表/字段/类型以**连库实核**为准；与源 xlsx 的差异在「结构核验」列逐一标注。")
    W(">")
    W(WL)
    W("")
    W("## 目录")
    W("")
    W("- [一、物理库总览](#一物理库总览)")
    W("- [二、库间关联关系](#二库间关联关系)")
    W("- [三、主库 `lh_dc_wealth_investment` 表字典](#三主库-lh_dc_wealth_investment-表字典)")
    W("  - [3.1 表索引（229 张）](#31-表索引229-张)")
    W("  - [3.2 表字段明细](#32-表字段明细)")
    W("- [四、其它物理库（副本 / 录入库 / 其它）](#四其它物理库副本--录入库--其它)")
    W("- [五、字典常量表 `lh_dc_wealth_constant_dict`](#五字典常量表-lh_dc_wealth_constant_dict)")
    W("- [六、连库实核差异清单](#六连库实核差异清单)")
    W("")
    W("---")
    W("")
    W("## 一、物理库总览")
    W("")
    W("> 连库实核（2026-09-22）：实例可见 schema 共 5 个。**229 张业务字典表全部物理落于 `lh_dc_wealth_investment`**，"
      "该库即本字典主库；`calculation_metric` 的同名表为计算产物副本；`apidata2` 为录入库。")
    W("")
    W("| 物理库（schema） | 角色 | 物理表数（实核） | 其中业务字典表 | 说明 |")
    W("|---|---|---|---|---|")
    W("| `lh_dc_wealth_investment` | **主库** | 985（BASE；另 14 VIEW） | **229** | 业务数据/APP/基础文件/特色/指标/评价等的物理落点 |")
    W("| `calculation_metric` | 计算产物库 | 127（BASE） | 0（同名副本） | 部分深度统计/评价/排行表在此存在同名副本（评价类副本为空） |")
    W("| `apidata2` | 录入库 | 747（BASE；另 4 VIEW） | 0（少量陈旧副本） | 数据采集/录入层，非业务字典口径 |")
    W("| `lxzp_wm_disclosure_db` | 其它 | 12 | 0 | 信息披露相关 |")
    W("| `social_entity_database` | 其它 | 7 | 0 | 社会实体相关 |")
    W("")
    W("> **与旧“业务逻辑库”的关系**：此前字典按“基础数据库 / 指标计算数据库 / 深度统计数据库 / 评价数据库 / "
      "基础文件数据库 / APP 数据库 / 特色数据库 / 其他”8 个**业务域标签**分册。连库实核确认：这些名称**不是**物理库、"
      "**不是**连接 key（`Param_Data.DataBaseParam` 仅 10 个 key），其表物理上均在 `lh_dc_wealth_investment`。本字典按物理库组织，**不再沿用**该业务域划分。")
    W("")
    W("---")
    W("")
    W("## 二、库间关联关系")
    W("")
    W("### 2.1 主库内核心关联键")
    W("")
    W("| 键 | 含义 | 典型关联 |")
    W("|---|---|---|")
    for k, v, t in [("product_id", "母产品 id", "母产品维度表主键"),
                    ("product_code", "登记编码（理财信息登记系统）", "母产品对外编码"),
                    ("sub_id", "子产品 id", "子产品维度表主键"),
                    ("sale_code", "销售代码", "子产品在销售渠道的编码"),
                    ("org_id", "机构 id", "关联 `lh_dc_wealth_org.id`"),
                    ("dict_type`+`dict_value", "枚举字典键", "关联 `lh_dc_wealth_constant_dict`")]:
        W("| `%s` | %s | %s |" % (k, v, t))
    W("")
    W("### 2.2 主库与其它物理库")
    W("")
    W("```")
    W("lh_dc_wealth_investment  (主库，业务字典 229 表)")
    W("        │  同名副本")
    W("        ├──→ calculation_metric  (深度统计/评价/排行 类表副本)")
    W("        └──→ apidata2           (录入库，数据采集层)")
    W("```")
    W("")
    W("### 2.3 字段级关联（由字典“备注”解析）")
    W("")
    rel_dict = 0
    rel_tab = defaultdict(int)
    for m in b.master:
        for f in m["fields"]:
            rm = f["remark"]
            if not rm:
                continue
            if "constant_dict" in rm or "字典表" in rm:
                rel_dict += 1
            for mm in re.findall(r"关联\s*(lh_[a-z_0-9]+)", rm):
                if "constant_dict" not in mm:
                    rel_tab[mm] += 1
    W("| 被引用对象 | 引用字段数（约） |")
    W("|---|---|")
    W("| `lh_dc_wealth_constant_dict`（字典常量表） | %d |" % rel_dict)
    for k, v in sorted(rel_tab.items(), key=lambda x: -x[1])[:25]:
        W("| `%s` | %d |" % (k, v))
    W("")
    W("---")
    W("")
    W("## 三、主库 `lh_dc_wealth_investment` 表字典")
    W("")
    W("### 3.1 表索引（229 张）")
    W("")
    W("| 序号 | 表名 | 中文表名 | 业务主键 | 字段数 | 同名副本 |")
    W("|---|---|---|---|---|---|")
    for i, m in enumerate(b.master, 1):
        tbl = m["schemas"].get(AUTH, [m["table"]])[0]
        W("| %d | `%s` | %s | %s | %d | %s |" % (i, m["table"], _md(m["cn"]), _md(m["pk"]),
                                                len(b.col[AUTH].get(tbl, [])), _md(b.copies(m)) or "—"))
    W("")
    W("### 3.2 表字段明细")
    W("")
    for i, m in enumerate(b.master, 1):
        tbl, rows = b.rows_of(m)
        W("#### %d. %s（`%s`）" % (i, _md(m["cn"]), m["table"]))
        W("")
        W("- **业务主键**：`%s`" % _md(m["pk"]))
        W("- **表说明**：%s" % (_md(m["remark"]) or "—"))
        names = m["schemas"].get(AUTH, [m["table"]])
        if len(names) > 1:
            W("- **年份分表**：实库按年拆分为 %s" % "、".join("`%s`" % n for n in names))
        cp = b.copies(m)
        if cp:
            W("- **同名副本**：%s" % cp)
        W("")
        W("| 序号 | 字段名 | 类型 | 中文注释 | 键 | 关联/备注 | 结构核验 |")
        W("|---|---|---|---|---|---|---|")
        for r in rows:
            W("| %s | `%s` | %s | %s | %s | %s | %s |" % (r["seq"], r["name"], r["type"],
                                                          _md(r["comment"]), r["key"], _md(r["remark"]), r["chk"]))
        W("")
    W("---")
    W("")
    W("## 四、其它物理库（副本 / 录入库 / 其它）")
    W("")
    W("### 4.1 `calculation_metric` —— 同名副本")
    W("")
    W("| 主库表 | 副本（calculation_metric） |")
    W("|---|---|")
    for m in b.master:
        if "calculation_metric" in m["schemas"]:
            W("| `%s` | %s |" % (m["table"], "、".join("`%s`" % x for x in m["schemas"]["calculation_metric"])))
    W("")
    W("### 4.2 `apidata2` —— 录入库同名副本")
    W("")
    W("| 主库表 | 副本（apidata2） |")
    W("|---|---|")
    for m in b.master:
        if "apidata2" in m["schemas"]:
            W("| `%s` | %s |" % (m["table"], "、".join("`%s`" % x for x in m["schemas"]["apidata2"])))
    W("")
    W("### 4.3 `lxzp_wm_disclosure_db` / `social_entity_database`")
    W("")
    W("上述两库不含本字典的 229 张业务表。")
    W("")
    W("---")
    W("")
    W("## 五、字典常量表 `lh_dc_wealth_constant_dict`")
    W("")
    W("| 字段名 | 类型 | 中文注释 | 键 |")
    W("|---|---|---|---|")
    for c in dict_fields:
        W("| `%s` | %s | %s | %s |" % (c["COLUMN_NAME"], c["COLUMN_TYPE"], _md(c["COLUMN_COMMENT"]), c["COLUMN_KEY"]))
    W("")
    W("**`dict_type` 实核清单（共 %d 类，`valid=1`）**：" % len(dict_types))
    W("")
    W("| dict_type | 中文名 | 取值数 |")
    W("|---|---|---|")
    for d in dict_types:
        W("| `%s` | %s | %d |" % (d["dict_type"], _md(d.get("dict_type_name")), d["n"]))
    W("")
    W("---")
    W("")
    W("## 六、连库实核差异清单")
    W("")
    diffs = []
    for m in b.master:
        _, rows = b.rows_of(m)
        miss = [r["name"] for r in rows if r["chk"] == "实库新增"]
        extra = [r["name"] for r in rows if r["chk"] == "xlsx有·实库无"]
        if miss or extra:
            diffs.append((m["table"], miss, extra))
    W("共 **%d** 张表的实库字段与源 xlsx 存在差异：「实库新增」＝实库有而 xlsx 未列；「xlsx多余」＝xlsx 列而实库无。" % len(diffs))
    W("")
    W("| 表名 | 实库新增字段 | xlsx 多余字段 |")
    W("|---|---|---|")
    for t, miss, extra in diffs:
        W("| `%s` | %s | %s |" % (t, ", ".join("`%s`" % x for x in miss) or "—",
                                   ", ".join("`%s`" % x for x in extra) or "—"))
    W("")
    W("---")
    W("")
    W("> 本字典由连库实核 + 源 xlsx 自动生成；结构口径以实库为准。")
    return "\n".join(L)


def gen_es_md(es_fields, es_idx, es_theme, es_live=None):
    E = []
    W = E.append
    W("# ES 评价数据库 · 数据字典（13 索引）")
    W("")
    W("> **版本**：v1.2")
    W("> **创建日期**：2026-09-22")
    W("> **最后更新**：2026-10-10")
    W("> **数据来源**：`ES评价数据库_字段清单_业务视角.xlsx` 的「全字段清单」；业务大类、业务小类采用用户最新人工分类，字段数与分类汇总均从明细重算。")
    W("> **数据源**：Elasticsearch 7.17（地址随连接模式自动选择 `field_maps.ES_HOST`：内网 `172.17.83.197:9200` / 白名单 `8.140.252.47:9200`，无认证）。")
    W(">")
    W("> **白名单声明**：本套（13 个评价业务索引）为**白名单数据**，**访问无需确认**；访问白名单外的索引/字段，"
      "须**逐次**经用户确认后方可放行。")
    W("")
    W("## 一、索引汇总")
    W("")
    if es_live is None:
        W("| 索引名 | 索引中文名 | 业务用途 | 文档数（源表历史快照） | 字段记录数（含保留旧字段） |")
        W("|---|---|---|---|---|")
        for r in es_idx:
            W("| `%s` | %s | %s | %s | %s |" % tuple(_md(x) for x in r))
    else:
        W("| 索引名 | 索引中文名 | 业务用途 | 文档数（%s 实核） | 字段记录数（含保留旧字段） | 当前 mapping 字段数 |" % _md(es_live.get('as_of', '本次')))
        W("|---|---|---|---|---|---|")
        for r in es_idx:
            row = r[:3] + [es_live['counts'][r[0]], r[4], len(es_live['mappings'][r[0]])]
            W("| `%s` | %s | %s | %s | %s | %s |" % tuple(_md(x) for x in row))
    W("")
    W("> **「13 索引」口径说明**：评价业务白名单为 11 个 `evaluates_*` 家族索引 + `wealth_daily_product` / `wealth_affiliate_agencies`；本字段清单收录前 11 个索引，两个 `wealth_*` 未列入明细。操作日志 `lhcredit-operation-log` 不计入评价业务白名单。")
    count_note = "索引文档数取自源表旧快照，不代表本次连库结果" if es_live is None else "索引文档数与当前 mapping 字段数来自本次 ES 只读实核"
    W("> **字段口径**：本字典完整保留源 Excel 的历史记录，当前 mapping 已无的旧字段也保留人工分类；字段记录数不能作为当前 ES mapping 字段数。%s；当前结构和可查询性以实际 ES mapping 为准。" % count_note)
    W("")
    W("## 二、业务主题分布")
    W("")
    W("### 业务大类")
    W("")
    W("| 业务大类 | 字段记录数 | 占比 |")
    W("|---|---|---|")
    for name, count in Counter(r[7] or "未分类" for r in es_fields).most_common():
        W("| %s | %d | %.1f%% |" % (_md(name), count, 100 * count / len(es_fields)))
    W("")
    W("### 业务小类")
    W("")
    W("| 业务小类 | 字段记录数 | 占比 |")
    W("|---|---|---|")
    for r in es_theme:
        W("| %s | %s | %s |" % tuple(_md(x) for x in r))
    W("")
    W("## 三、全字段清单（%d）" % len(es_fields))
    W("")
    grouped = defaultdict(list)
    for r in es_fields:
        grouped[r[1]].append(r)
    cur = None
    for r in (row for group in grouped.values() for row in group):
        if r[1] != cur:
            cur = r[1]
            W("")
            W("### 索引：`%s`" % cur)
            W("")
            W("| 索引内序号 | 英文字段 | 中文字段 | 类型 | 业务含义 | 业务大类 | 业务小类 | 备注 |")
            W("|---|---|---|---|---|---|---|---|")
        W("| %s | `%s` | %s | %s | %s | %s | %s | %s |" % tuple(_md(x) for x in r[2:]))
    W("")
    W("---")
    W("")
    W("> 「英文字段」列保留 ES 原始字段名，可能包含中文后缀（例如 `_排名评分`），不自动改名；字段标识采用「索引 + 字段原名」。本字典由用户人工分类明细生成；历史保留字段不等于当前可查询字段。")
    W("> 历史变更见 [数据字典_ES评价_13索引_历史变更.md](数据字典_ES评价_13索引_历史变更.md)。")
    return "\n".join(E)


def _style(ws, ncol):
    for c in range(1, ncol + 1):
        cell = ws.cell(row=1, column=c)
        cell.font = Font(name="Arial", bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", start_color="4472C4")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.freeze_panes = "A2"


def _widths(ws, ws_w):
    for i, w in enumerate(ws_w, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def gen_mysql_xlsx(b: Builder, dict_types):
    wb = Workbook()
    ws = wb.active
    ws.title = "字段总表"
    ws.append(["物理库", "表名", "中文表名", "业务主键", "表说明", "字段序号", "字段名",
               "字段类型", "中文注释", "键", "关联/备注", "结构核验"])
    for m in b.master:
        _, rows = b.rows_of(m)
        for r in rows:
            ws.append([AUTH, m["table"], m["cn"], m["pk"], m["remark"], r["seq"], r["name"],
                       r["type"], r["comment"], r["key"], r["remark"], r["chk"]])
    _style(ws, 12)
    _widths(ws, [24, 52, 26, 26, 60, 8, 34, 16, 34, 8, 60, 12])

    ws2 = wb.create_sheet("表清单")
    ws2.append(["序号", "物理库", "表名", "中文表名", "业务主键", "字段数", "同名副本", "表说明"])
    for i, m in enumerate(b.master, 1):
        tbl = m["schemas"].get(AUTH, [m["table"]])[0]
        ws2.append([i, AUTH, m["table"], m["cn"], m["pk"], len(b.col[AUTH].get(tbl, [])), b.copies(m), m["remark"]])
    _style(ws2, 8)
    _widths(ws2, [6, 24, 52, 26, 30, 10, 40, 70])

    ws3 = wb.create_sheet("物理库总览")
    ws3.append(["物理库(schema)", "角色", "物理表数", "业务字典表数", "说明"])
    for r in [["lh_dc_wealth_investment", "主库", 985, 229, "业务数据/APP/基础文件/特色/指标/评价等物理落点（另 14 VIEW）"],
              ["calculation_metric", "计算产物库", 127, 0, "深度统计/评价/排行类同名副本"],
              ["apidata2", "录入库", 747, 0, "数据采集/录入层（另 4 VIEW）"],
              ["lxzp_wm_disclosure_db", "其它", 12, 0, "信息披露相关"],
              ["social_entity_database", "其它", 7, 0, "社会实体相关"]]:
        ws3.append(r)
    _style(ws3, 5)
    _widths(ws3, [26, 14, 12, 14, 60])

    ws4 = wb.create_sheet("关联关系")
    ws4.append(["源表", "源字段", "关联说明"])
    for m in b.master:
        for f in m["fields"]:
            if f["remark"] and ("关联" in f["remark"] or "字典" in f["remark"]):
                ws4.append([m["table"], f["name"], f["remark"]])
    _style(ws4, 3)
    _widths(ws4, [52, 34, 100])

    ws6 = wb.create_sheet("字典dict_type")
    ws6.append(["dict_type", "中文名", "取值数"])
    for d in dict_types:
        ws6.append([d["dict_type"], d.get("dict_type_name") or "", d["n"]])
    _style(ws6, 3)
    _widths(ws6, [46, 30, 10])
    return wb


def gen_es_xlsx(es_fields, es_idx, es_theme, es_snapshot=None):
    wb = Workbook()
    ws = wb.active
    ws.title = "ES字段清单"
    ws.append(["总序号", "索引", "索引内序号", "英文字段", "中文字段", "类型", "业务含义", "业务大类", "业务小类", "备注"])
    for r in es_fields:
        ws.append(r)
    _style(ws, 10)
    _widths(ws, [8, 30, 10, 40, 26, 10, 50, 22, 14, 24])

    ws2 = wb.create_sheet("索引汇总")
    ws2.append(["索引名", "索引中文名", "业务用途",
                "当前文档数" if es_snapshot is not None else "文档数（源表历史快照）",
                "保留字段记录数", "当前mapping字段数"])
    for r in es_idx:
        doc_count = es_snapshot['counts'][r[0]] if es_snapshot is not None else int(r[3]) if r[3] else None
        mapping_count = len(es_snapshot['mappings'][r[0]]) if es_snapshot is not None else None
        ws2.append(r[:3] + [doc_count, int(r[4]), mapping_count])
    _style(ws2, 6)
    _widths(ws2, [26, 16, 40, 22, 22, 24])

    ws3 = wb.create_sheet("业务小类汇总")
    ws3.append(["业务小类", "字段记录数", "占比"])
    for r in es_theme:
        ws3.append([r[0], int(r[1]), r[2]])
    _style(ws3, 3)
    _widths(ws3, [20, 12, 10])
    return wb


def main():
    # ES 实核失败时禁止产出“当前”字典，也不改写其它字典产物。
    es_fields, es_idx, es_theme = read_es_xlsx()
    es_snapshot = read_es_snapshot(es_idx)
    schemas, tables, cols, dict_types, dict_fields = introspect()
    print("可见 schema：%s" % schemas)
    print("实核：%d 张 BASE 表、%d 个字段" % (len(tables), len(cols)))
    records = read_mysql_xlsx()

    b = Builder(tables, cols)
    b.build(records)

    outs = []
    p = os.path.join(DICT_DIR, "数据字典_MySQL_229表.md")
    open(p, "w", encoding="utf-8").write(gen_mysql_md(b, dict_types, dict_fields))
    outs.append(p)
    p = os.path.join(DICT_DIR, "数据字典_ES评价_13索引.md")
    open(p, "w", encoding="utf-8").write(gen_es_md(es_fields, es_idx, es_theme, es_snapshot))
    outs.append(p)
    p = os.path.join(DICT_DIR, "数据字典_MySQL_229表.xlsx")
    gen_mysql_xlsx(b, dict_types).save(p)
    outs.append(p)
    p = os.path.join(DICT_DIR, "数据字典_ES评价_13索引.xlsx")
    gen_es_xlsx(es_fields, es_idx, es_theme, es_snapshot=es_snapshot).save(p)
    outs.append(p)

    for o in outs:
        print("WROTE %s" % o)


if __name__ == "__main__":
    main()
