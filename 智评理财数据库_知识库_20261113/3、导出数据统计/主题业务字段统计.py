#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
主题业务字段统计脚本（可复用，供业务字段数量持续更新）

统计口径：
  - 业务字段 = 主题涉及的数据源表在数据字典中的"全部可导出业务字段"（数据库字段全集）
  - 技术字段不计入：
      内部 ID / 主键 / 外键（^id$、^.*_id$）
      内部系统标记（valid / create_time / update_time / etl_time / modify_time / del_flag / main_flag 等）
  - 相同字段名出现在不同数据表中视作不同字段，唯一键 = (表名, 字段名)
  - 多主题合并去重：跨主题共享的 (表, 字段) 只计一次
  - 年份分表（_2019-2027 等）在字典中为单条目，按一张表计

用法：
  python 3、导出数据统计/主题业务字段统计.py

更新时机：
  数据字典（1、数据库介绍/数据库字典/*_字典.md）或主题数据源表变更后，重新运行本脚本，
  并同步更新各主题 README 的「业务字段数量」章节与《业务数据导出总览.md》汇总表。
"""
import re
import os
from collections import OrderedDict
from datetime import datetime

KB = r'e:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\智评理财数据库'
DICT_DIR = os.path.join(KB, '1、数据库介绍', '数据库字典')
# 导出产物保存目录：每次运行生成带日期时间标识的 Excel 副本（不覆盖历史）
OUTPUT_DIR = os.path.join(KB, '0、治理总控', '业务字段统计')

# 技术字段排除规则
TECH_PATTERNS = [re.compile(r'^id$'), re.compile(r'^.*_id$')]
TECH_NAMES = {'valid', 'create_time', 'update_time', 'etl_time', 'modify_time',
              'del_flag', 'main_flag', 'is_deleted'}


def is_tech_field(field: str) -> bool:
    f = field.strip().lower()
    if f in TECH_NAMES:
        return True
    return any(p.match(f) for p in TECH_PATTERNS)


def parse_dictionary(md_path: str):
    """解析字典 md：返回 {table_name: [(field_name, comment), ...]}（按出现顺序去重）"""
    with open(md_path, encoding='utf-8-sig') as fp:
        text = fp.read()
    tables = OrderedDict()
    for blk in re.split(r'(?m)^###\s+', text)[1:]:
        tm = re.search(r'-\s*\*\*表名\*\*：`([^`]+)`', blk)
        if not tm:
            continue
        table = tm.group(1).strip()
        fields = []
        in_f = False
        for line in blk.splitlines():
            if line.startswith('| 序号 | 字段名'):
                in_f = True
                continue
            if in_f:
                if not line.startswith('|'):
                    in_f = False
                    continue
                cells = [c.strip() for c in line.strip().strip('|').split('|')]
                if len(cells) >= 4 and cells[0].isdigit():
                    fields.append((cells[1].strip('`').strip(), cells[3]))
        seen = set()
        uniq = []
        for f, c in fields:
            if f not in seen:
                seen.add(f)
                uniq.append((f, c))
        tables[table] = uniq
    return tables


# ============================================================
# 主题 -> 涉及表清单（依据各主题 README 数据源 + 底层逻辑文档）
# ============================================================
THEME_TABLES = {
    '基础产品信息': [
        'lh_dc_wealth_product', 'lh_dc_wealth_sub_product',
        'lh_dc_wealth_org', 'lh_cal_wealth_classification',
    ],
    '发行信息': [
        'lh_dc_wealth_product', 'lh_dc_wealth_sub_product',
        'lh_dc_wealth_org', 'lh_dc_wealth_chinawealth_product',
    ],
    '成立情况': [
        'lh_dc_wealth_product', 'lh_dc_wealth_sub_product',
        'lh_dc_wealth_org', 'lh_cal_wealth_classification',
    ],
    '存续规模': [
        'lh_dc_wealth_product_balance_2019~2027',
        'lh_dc_wealth_product_sub_balance_2019~2027',
        'lh_dc_wealth_sub_product', 'lh_dc_wealth_product', 'lh_dc_wealth_org',
    ],
    '固定费率信息': [
        'lh_dc_wealth_commision_charge', 'lh_dc_wealth_progressive_commission_charge',
        'lh_dc_wealth_sub_product', 'lh_dc_wealth_product', 'lh_dc_wealth_org',
    ],
    '浮动费率': [
        'lh_dc_wealth_floating_commision_charge',
        'lh_dc_wealth_sub_product', 'lh_dc_wealth_product', 'lh_dc_wealth_org',
    ],
    '货架数据': [
        'lh_dc_wealth_app_shelf_label_data', 'lh_dc_wealth_app_daily_product_data',
        'lh_dc_wealth_app_shelf_label_source', 'lh_dc_wealth_app_product_data',
        'lh_dc_wealth_product', 'lh_dc_wealth_sub_product', 'lh_dc_wealth_org',
    ],
    '申赎情况': [
        'lh_dc_wealth_affiliate_agencies', 'lh_dc_wealth_purchase',
        'lh_dc_wealth_redemption', 'lh_dc_wealth_org',
    ],
    '净值指标计算': [],  # 指标计算库全部 + 基础信息表 + 测算规模表（运行时填充）
    '净值数据': [
        'lh_dc_wealth_product_net_worth_history_2019~2027',
        'lh_dc_wealth_product_net_worth_history_cash',
        'lh_dc_wealth_sub_product', 'lh_dc_wealth_product', 'lh_dc_wealth_org',
    ],
    '到期表现': [
        'lh_dc_wealth_payment_summary',
        'lh_dc_wealth_sub_product', 'lh_dc_wealth_product', 'lh_dc_wealth_org',
        'lh_cal_wealth_classification',
    ],
    '业绩比较基准': [
        'lh_dc_wealth_benchmark_summary', 'lh_dc_wealth_benchmark_numeric',
        'lh_dc_wealth_benchmark_index', 'lh_dc_wealth_benchmark_floating',
    ],
    '底层资产': [
        'lh_dc_wealth_asset_direct_prop', 'lh_dc_wealth_asset_penetrating_prop',
        'lh_dc_wealth_asset_direct_details', 'lh_dc_wealth_asset_details',
        'lh_dc_wealth_product', 'lh_dc_wealth_sub_product',
        'lh_dc_wealth_org', 'lh_cal_wealth_classification',
    ],
    '投资范围': [
        'lh_dc_wealth_product_investment_scope',
        'lh_dc_wealth_product', 'lh_dc_wealth_org', 'lh_cal_wealth_classification',
    ],
    '产品系列': [
        'lh_dc_wealth_product_series', 'lh_dc_wealth_series', 'lh_dc_wealth_sub_series',
        'lh_dc_wealth_org',
    ],
    '产品标签': [
        'lh_dc_wealth_tag_product_code', 'lh_dc_wealth_tag_sale_code',
        'lh_dc_wealth_constant_dict',
    ],
    '非标资产': [
        'lh_dc_wealth_asset_details_non', 'lh_dc_wealth_asset_details_non_scale',
        'lh_dc_wealth_product', 'lh_dc_wealth_org', 'lh_cal_wealth_classification',
    ],
    '产品机构': [
        'lh_dc_wealth_product_org_relation', 'lh_dc_wealth_affiliate_agencies',
        'lh_dc_wealth_sub_product', 'lh_dc_wealth_product', 'lh_dc_wealth_org',
    ],
}

# 不在数据字典中、需手动补充字段定义的表（来源：业务主题底层逻辑文档）
MANUAL_TABLES = {
    'lh_dc_wealth_asset_details_non_scale': [
        # (字段名, 中文注释) 来源：非标资产导出底层逻辑.md §3.2
        ('id', '自增id'),
        ('calculate_date', '计算日期'),
        ('product_code', '产品登记编码'),
        ('product_name', '产品名称'),
        ('org_id', '机构ID'),
        ('project_name', '项目名称'),
        ('project_code', '项目代码'),
        ('customer', '融资客户'),
        ('transaction_structure_model', '交易结构/投资模式'),
        ('asset_amount', '月末存续规模'),
        ('change_amount', '较上月变动规模'),
        ('remaining_financing_period', '剩余融资期限'),
        ('return_of_assets', '资产收益率'),
        ('risk_status', '风险状况'),
        ('risk_status_std', '风险状况标准码'),
        ('proportion_of_portfolio', '组合占比(%)'),
        ('valid', '是否有效'),
    ],
}

# ============================================================
# 解析字典
# ============================================================
dict_files = {
    '基础': os.path.join(DICT_DIR, '基础数据库_字典.md'),
    '指标计算': os.path.join(DICT_DIR, '指标计算数据库_字典.md'),
    'APP': os.path.join(DICT_DIR, 'APP数据库_字典.md'),
    '其他': os.path.join(DICT_DIR, '其他_字典.md'),
    '评价': os.path.join(DICT_DIR, '评价数据库_字典.md'),
    '基础文件': os.path.join(DICT_DIR, '基础文件数据库_字典.md'),
    '深度统计': os.path.join(DICT_DIR, '深度统计数据库_字典.md'),
    '特色': os.path.join(DICT_DIR, '特色数据库_字典.md'),
}
all_tables = {}
for name, path in dict_files.items():
    if os.path.exists(path):
        all_tables.update(parse_dictionary(path))
    else:
        print(f'[warn] 字典不存在: {path}')

# 注入不在数据字典中的手动补充表
for t, fields in MANUAL_TABLES.items():
    if t not in all_tables:
        all_tables[t] = fields

# 净值指标计算：指标计算库全部 71 张表 + 基础信息 4 表 + 测算规模 1 表
metric_table_names = list(parse_dictionary(dict_files['指标计算']).keys())
NCI_EXTRA = ['lh_dc_wealth_product', 'lh_dc_wealth_sub_product', 'lh_dc_wealth_org',
             'lh_cal_wealth_classification',
             'lh_dc_wealth_product_balance_2019~2027']
THEME_TABLES['净值指标计算'] = metric_table_names + NCI_EXTRA

# ============================================================
# ES 评价数据库（每日评价结果主题）—— 数据源为 Elasticsearch 索引，独立统计
# ============================================================
ES_DICT = os.path.join(DICT_DIR, 'ES评价数据库_字典.md')
ES_THEME_TABLES = {}  # {theme: {index: (字段数, 业务字段数)}}

# 从 ES 字典第 1 章总览表的"索引名/字段数"列解析 evaluates_* 各索引字段数
def parse_es_field_counts(md_path):
    counts = {}
    with open(md_path, encoding='utf-8-sig') as fp:
        text = fp.read()
    # 兼容两种表头格式：
    #   旧：| `evaluates` | ... | ... | 字段数 | ...
    #   新：| evaluates | ES 文档数 | mapping 一级字段数 | Excel 保留记录数 |
    # 统一取「mapping 一级字段数」列（新格式第 3 列 / cells[2]）。
    for line in text.splitlines():
        stripped = line.strip()
        if not (stripped.startswith('| evaluates') or stripped.startswith('| `evaluates')):
            continue
        cells = [c.strip() for c in stripped.strip('|').split('|')]
        # 只识别「索引 / 文档数 / mapping 字段数[ / Excel 记录数]」总览表；
        # 文档后文的字段分类矩阵同样以 | evaluates 开头，列数很多，必须排除。
        if len(cells) not in (3, 4):
            continue
        idx = cells[0].strip('`').strip()
        try:
            counts[idx] = int(cells[2])
        except ValueError:
            continue
    return counts

if os.path.exists(ES_DICT):
    es_counts = parse_es_field_counts(ES_DICT)
    # 业务索引 = all evaluates_* 中排除元数据索引 evaluates_field_mapping
    es_biz = {k: v for k, v in es_counts.items() if k != 'evaluates_field_mapping'}
    es_meta = {k: v for k, v in es_counts.items() if k == 'evaluates_field_mapping'}
    es_total = sum(es_biz.values())
    es_meta_count = sum(es_meta.values())
    ES_THEME_TABLES['每日评价结果'] = {'indexes': es_biz, 'meta_count': es_meta_count}
    print(f'[ES] 每日评价结果：业务索引 {len(es_biz)} 个，字段 {es_total}；元数据索引 field_mapping {es_meta_count} 字段')
else:
    print(f'[warn] ES 字典不存在: {ES_DICT}')

# ============================================================
# 叠加/派生主题（非独立数据主题，字段与独立主题重叠，不纳入独立求和）
# ============================================================
SUB_THEMES = {
    '现金管理类': {
        'base_themes': ['净值数据', '存续规模'],
        'note': '叠加在净值数据/规模数据之上，仅增加 7 日年化双数据源、万份收益、最短持有期限等额外要求，字段与上述主题重叠，不重复统计。',
    },
    '净值指标补充计算': {
        'base_themes': ['净值指标计算'],
        'note': '净值指标计算结果 A 的线下重算与替换修正能力，复用净值指标计算字段，不单独统计。',
    },
    '打包价': {
        'base_themes': ['业绩比较基准', '固定费率信息'],
        'note': '费前业绩比较基准口径（同义；≠ 投资回报率）：打包价下限/中枢/上限 = 业绩比较基准下限/中枢/上限 + 固定管理费 + 托管费 + 销售费；不新增数据源表，可选派生字段（确认项「是否导出打包价」，默认不追加，挂靠业绩比较基准/固定费率主题，source=\'user\' 门禁）；共享模块 scripts/packing_price_utils.py + 检查规则 R090，规范 40.9，2026-09-11 新增。',
    },
    '逐日序列展示': {
        'base_themes': ['存续规模', '净值数据', '固定费率信息', '申赎情况'],
        'note': '指定字段在日期序列（逐日宽表）形式下展示导出；不新增数据源表，按指标复用母/子产品规模表（lh_dc_wealth_product_balance/sub_balance）、净值历史表（lh_dc_wealth_product_net_worth_history）、固定费率表（lh_dc_wealth_commision_charge）、申购表（lh_dc_wealth_purchase）；适配器 scripts/batch/adapters/daily_series.py + 模块 daily_series_export_utils；TASK_CATEGORY_MAP 第 17 项「逐日序列展示」，属派生展示形态主题。',
    },
}

# 注：任务分类「指定产品导出」（TASK_CATEGORY_MAP 第 18 项）与「胜率计算」（第 20 项）不纳入字段统计——两者均为形态主题：
#     ① 指定产品导出：按用户指定产品清单匹配/二次筛选，字段完全复用被筛选主题的既有字段；
#     ② 胜率计算：基于既有年化收益/日涨幅系列表（lh_dc_wealth_annualized_*_return_{年}、lh_dc_wealth_daily_growth_{年}）
#        与机构表现算胜率，不新增数据源表、无独立业务字段可计。
#     故二者均不计入 THEME_TABLES/SUB_THEMES 的求和与去重。

# ============================================================
# 统计
# ============================================================
missing = [(t, th) for th, tables in THEME_TABLES.items() for t in tables if t not in all_tables]
print('缺失表检查：', '无缺失' if not missing else missing)

union_total = set()
union_business = set()
theme_stats = {}
theme_biz_fields = {}   # {theme: {table: [业务字段名, ...]}}

for theme, tables in THEME_TABLES.items():
    biz = set()
    tot = set()
    rows = []
    table_biz = {}
    for t in tables:
        flds = all_tables.get(t, [])
        biz_fields = [f for f, c in flds if not is_tech_field(f)]
        tb = {(t, f) for f in biz_fields}
        tt = {(t, f) for f, c in flds}
        biz |= tb
        tot |= tt
        rows.append((t, len(tt), len(tt) - len(tb), len(tb)))
        table_biz[t] = biz_fields
    union_total |= tot
    union_business |= biz
    theme_stats[theme] = (len(tables), len(tot), len(tot) - len(biz), len(biz), rows)
    theme_biz_fields[theme] = table_biz

print('\n================ 全部业务主题字段统计 ================')
print(f'{"主题":<12}{"涉及表":>6}{"总字段":>8}{"技术":>8}{"业务":>8}')
print('-' * 48)
for theme, (nt, tt, th, bb, rows) in theme_stats.items():
    print(f'{theme:<12}{nt:>6}{tt:>8}{th:>8}{bb:>8}')
print('-' * 48)
print(f'{"全部主题求和":<12}{sum(v[0] for v in theme_stats.values()):>6}'
      f'{sum(v[1] for v in theme_stats.values()):>8}'
      f'{sum(v[2] for v in theme_stats.values()):>8}'
      f'{sum(v[3] for v in theme_stats.values()):>8}')

print('\n================ 全部业务主题合并去重求和 ================')
print(f'合并后全部字段（含技术，唯一键=(表名,字段名)）: {len(union_total)}')
print(f'合并后业务字段: {len(union_business)}')

print('\n================ 表级明细 ================')
for theme, (nt, tt, th, bb, rows) in theme_stats.items():
    print(f'\n### {theme}')
    for t, a, b, c in rows:
        print(f'  {t}: 总 {a} | 技术 {b} | 业务 {c}')


# ============================================================
# 生成「业务主题 ↔ 业务字段」映射关系表（1、数据库介绍/业务主题字段映射.md）
# ============================================================
def fmt_fields(fields, limit=30):
    """字段清单展示：<=limit 全列，>limit 列前 limit 个加省略"""
    if len(fields) <= limit:
        return '、'.join(fields)
    return '、'.join(fields[:limit]) + f'…（共 {len(fields)} 个）'


def gen_mapping_md():
    lines = []
    lines.append('# 业务主题 ↔ 业务字段映射关系')
    lines.append('')
    lines.append('> **自动生成**：由 [主题业务字段统计.py](../3、导出数据统计/主题业务字段统计.py) 生成，重新运行即可更新本文件。')
    lines.append('> **统计口径**：业务字段 = 主题涉及的数据源表在数据字典中的**全部可导出业务字段**（数据库字段全集）。')
    lines.append('> 技术字段不计入：内部 ID / 主键 / 外键（`id`、`*_id` 结尾）与内部系统标记（`valid`、`create_time`、`update_time`、`main_flag` 等）。')
    lines.append('> 相同字段名出现在不同数据表中视作不同字段，唯一键 = (表名, 字段名)；年份分表（_2019-2027 等）在字典中为单条目。')
    lines.append('> **关联文档**：各主题 README「业务字段数量」章节；[业务数据导出总览](../2、业务数据导出/业务数据导出总览.md)「业务字段统计」汇总。')
    lines.append('')
    lines.append('---')
    lines.append('')
    lines.append('## 一、主题汇总')
    lines.append('')
    lines.append('| 业务主题 | 涉及表 | 总字段 | 技术字段 | 业务字段 |')
    lines.append('|---------|-------|-------|---------|---------|')
    for theme, (nt, tt, th, bb, rows) in theme_stats.items():
        lines.append(f'| {theme} | {nt} | {tt} | {th} | {bb} |')
    lines.append(f'| **MySQL 独立主题求和** | {sum(v[0] for v in theme_stats.values())} '
                 f'| {sum(v[1] for v in theme_stats.values())} '
                 f'| {sum(v[2] for v in theme_stats.values())} '
                 f'| {sum(v[3] for v in theme_stats.values())} |')
    lines.append(f'| **MySQL 独立主题去重求和**（唯一键=(表名,字段名)） | - | {len(union_total)} | - | **{len(union_business)}** |')
    # ES 每日评价结果
    for theme, info in ES_THEME_TABLES.items():
        es_total = sum(info['indexes'].values())
        es_idx_count = len(info['indexes'])
        lines.append(f'| {theme}（ES 评价索引） | {es_idx_count} | {es_total} | - | {es_total} |')
    lines.append('')
    lines.append('> **注**：① 每日评价结果主题数据源为 Elasticsearch 评价索引，不含于 MySQL 表统计与去重；数字为 ES 字典全部 evaluates_* 索引去掉元数据索引 evaluates_field_mapping 后的字段总数。')
    lines.append('> ② 以下为叠加/派生主题，非独立数据主题，字段与独立主题重叠，不参与求和与去重：'
                 + '；'.join(f'{k}（基于 {"/".join(v["base_themes"])}）' for k, v in SUB_THEMES.items()))
    lines.append('')
    lines.append('---')
    lines.append('')
    lines.append('## 二、主题 → 表 → 业务字段明细')
    lines.append('')
    lines.append('> 字段清单按字典中表内顺序列出；净值指标计算等大表仅展示前 30 个字段。')
    lines.append('')
    for theme, (nt, tt, th, bb, rows) in theme_stats.items():
        lines.append(f'### {theme}（{bb} 个业务字段）')
        lines.append('')
        lines.append('| 涉及表 | 业务字段数 | 业务字段清单 |')
        lines.append('|--------|-----------|-------------|')
        for t, a, b, c in rows:
            lines.append(f'| {t} | {c} | {fmt_fields(theme_biz_fields[theme].get(t, []))} |')
        lines.append('')
    # ES 每日评价明细
    for theme, info in ES_THEME_TABLES.items():
        lines.append(f'### {theme}（ES 业务索引 {len(info["indexes"])} 个，共 {sum(info["indexes"].values())} 字段）')
        lines.append('')
        lines.append('| ES 索引 | 字段数 |')
        lines.append('|--------|-------|')
        for idx, cnt in info['indexes'].items():
            lines.append(f'| {idx} | {cnt} |')
        lines.append('')
    lines.append('---')
    lines.append('')
    lines.append('## 三、叠加/派生主题说明')
    lines.append('')
    lines.append('| 主题 | 归属 | 说明 |')
    lines.append('|------|------|------|')
    for k, v in SUB_THEMES.items():
        lines.append(f"| {k} | 基于 {'/'.join(v['base_themes'])} | {v['note']} |")
    lines.append('')
    lines.append('---')
    lines.append('')
    lines.append('## 四、表 → 业务主题归属（体现共享与去重）')
    lines.append('')
    lines.append('> 同一张表被多个业务主题共用时，其字段在多个主题中各自统计；跨主题去重时按 (表名, 字段名) 只计一次。')
    lines.append('')
    table_themes = {}
    for theme, (nt, tt, th, bb, rows) in theme_stats.items():
        for t, a, b, c in rows:
            table_themes.setdefault(t, []).append(theme)
    lines.append('| 涉及表 | 业务字段数 | 所属业务主题（共享数） |')
    lines.append('|--------|-----------|------------------------|')
    for t in sorted(table_themes, key=lambda x: (-len(table_themes[x]), x)):
        ths = table_themes[t]
        lines.append(f'| {t} | {sum(len(theme_biz_fields[x].get(t, [])) for x in ths)} | '
                     f'{len(ths)} 个：{"、".join(ths)} |')
    lines.append('')
    lines.append('---')
    lines.append('')
    lines.append('## 五、跨主题去重说明')
    lines.append('')
    lines.append(f'- MySQL 独立主题业务字段求和：**{sum(v[3] for v in theme_stats.values())}**')
    lines.append(f'- MySQL 跨主题去重后（唯一键=(表名, 字段名)）：**{len(union_business)}**')
    lines.append(f'- MySQL 跨主题重复计数的 (表, 字段) 组合数：**{sum(v[3] for v in theme_stats.values()) - len(union_business)}**')
    shared = sorted([(t, len(table_themes[t])) for t in table_themes if len(table_themes[t]) >= 2],
                    key=lambda x: -x[1])
    if shared:
        lines.append(f'- 共享最多的表：' + '；'.join(f'{t}（{n} 个主题）' for t, n in shared[:5]))
    lines.append('')
    out_path = os.path.join(KB, '1、数据库介绍', '业务主题字段映射.md')
    with open(out_path, 'w', encoding='utf-8') as fp:
        fp.write('\n'.join(lines))
    print(f'\n已生成映射表：{out_path}')


gen_mapping_md()


# ============================================================
# 生成两份双向映射 Excel（字段→主题，主题→字段）
# ============================================================
def _style_header(ws, row=1):
    """给首行加粗+冻结+自动筛选"""
    from openpyxl.styles import Font, PatternFill, Alignment
    fill = PatternFill('solid', fgColor='D9E1F2')
    for cell in ws[row]:
        cell.font = Font(bold=True)
        cell.fill = fill
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions


def _autofit(ws, max_width=60):
    """简易列宽自适应"""
    for col_cells in ws.columns:
        try:
            letter = col_cells[0].column_letter
        except AttributeError:
            continue
        width = 8
        for c in col_cells:
            v = c.value
            if v is None:
                continue
            s = str(v)
            # 中文字符算 2 宽
            w = sum(2 if ord(ch) > 127 else 1 for ch in s)
            if w > width:
                width = w
        ws.column_dimensions[letter].width = min(width + 2, max_width)


def gen_mapping_excel():
    """生成一份合并 Excel「业务主题字段双向映射.xlsx」：
    Sheet 1 [汇总统计]：各主题字段合计 + 跨主题去重 + 0业务字段提示
    Sheet 2 [字段→主题]：字段维度，所属主题逗号分隔（3167 行）
    Sheet 3 [主题→字段明细]：主题维度，字段全集（4652 行）
    Sheet 4 [0业务字段提示]：专门列出业务字段=0 的表
    """
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        print('[warn] openpyxl 未安装，跳过 Excel 生成')
        return

    # 构建 (表名, 字段名) -> 所属业务主题 列表（仅 MySQL 独立主题）
    field_to_themes = {}  # {(table, field): [theme1, theme2, ...]}
    for theme, tables in THEME_TABLES.items():
        for t in tables:
            flds = all_tables.get(t, [])
            for f, _c in flds:
                field_to_themes.setdefault((t, f), []).append(theme)

    wb = Workbook()

    # ---------- Sheet 1: 汇总统计 ----------
    ws_sum = wb.active
    ws_sum.title = '汇总统计'
    headers_sum = ['序号', '业务主题', '主题类型', '涉及表/索引数',
                   '总字段数', '技术字段数', '业务字段数',
                   '是否有业务字段', '去重后业务字段数', '提示']
    ws_sum.append(headers_sum)
    sum_rows = []
    # MySQL 独立主题
    mysql_biz_sum = 0
    for theme, (nt, tt, th, bb, rows) in theme_stats.items():
        has_biz = '有' if bb > 0 else '无'
        tip = ''
        if bb == 0:
            tip = f'⚠ 该主题所有字段均为技术字段，无业务字段；涉及表：{",".join(t for t, *_ in rows)}'
        # 去重后业务字段数：该主题的业务字段去重后（实际上 MySQL 独立主题内部不重复，所以等于 bb）
        dedup_biz = bb  # 单主题内部不重复
        sum_rows.append((theme, 'MySQL 独立主题', nt, tt, th, bb, has_biz, dedup_biz, tip))
        mysql_biz_sum += bb
    # ES 每日评价结果
    if ES_THEME_TABLES:
        es_info = ES_THEME_TABLES['每日评价结果']
        es_idx_count = len(es_info['indexes'])
        es_total = sum(es_info['indexes'].values())
        sum_rows.append((
            '每日评价结果', 'ES 业务主题', es_idx_count, es_total, 0, es_total,
            '有', es_total, f'ES 索引字段全集视为业务字段；元数据索引 field_mapping {es_info["meta_count"]} 字段已排除'
        ))
    # 派生/叠加主题
    for k, v in SUB_THEMES.items():
        sum_rows.append((
            k, '派生/叠加主题', 0, 0, 0, 0, '复用', 0,
            f"字段复用基础主题（{','.join(v['base_themes'])}），不单独统计；说明：{v['note']}"
        ))
    for i, r in enumerate(sum_rows, 1):
        ws_sum.append([i] + list(r))
    # 末尾追加合计行
    ws_sum.append([
        '', '【MySQL 独立主题合计】', '', sum(v[2] for v in sum_rows if v[1] == 'MySQL 独立主题'),
        sum(v[3] for v in sum_rows if v[1] == 'MySQL 独立主题'),
        sum(v[4] for v in sum_rows if v[1] == 'MySQL 独立主题'),
        sum(v[5] for v in sum_rows if v[1] == 'MySQL 独立主题'),
        '', len(union_business),
        f'各主题业务字段求和：{mysql_biz_sum}；跨主题去重后：{len(union_business)}；重复计数：{mysql_biz_sum - len(union_business)}'
    ])
    # 合计行高亮
    from openpyxl.styles import Font, PatternFill, Alignment
    fill_total = PatternFill('solid', fgColor='FFE699')
    for cell in ws_sum[ws_sum.max_row]:
        cell.font = Font(bold=True)
        cell.fill = fill_total
    _style_header(ws_sum)
    _autofit(ws_sum)

    # ---------- Sheet 2: 字段 → 主题 ----------
    ws1 = wb.create_sheet('字段→主题')
    headers1 = ['序号', '表名', '字段名', '中文注释', '是否技术字段',
                '所属业务主题（逗号分隔）', '主题数', '备注']
    ws1.append(headers1)
    seen_keys = set()
    rows_data1 = []
    for theme, tables in THEME_TABLES.items():
        for t in tables:
            flds = all_tables.get(t, [])
            for f, c in flds:
                key = (t, f)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                themes = field_to_themes.get(key, [])
                is_tech = is_tech_field(f)
                remark = ''
                if is_tech:
                    remark = '技术字段（ID/外键/系统标记），不计入业务字段统计'
                elif not themes:
                    remark = '未归属任何业务主题（仅字典登记）'
                rows_data1.append((
                    t, f, c, '是' if is_tech else '否',
                    ','.join(themes) if themes else '',
                    len(themes),
                    remark,
                ))
    rows_data1.sort(key=lambda r: (r[0],))
    for i, r in enumerate(rows_data1, 1):
        ws1.append([i] + list(r))
    _style_header(ws1)
    _autofit(ws1)

    # ---------- Sheet 3: 主题 → 字段明细 ----------
    ws_det = wb.create_sheet('主题→字段明细')
    headers_det = ['业务主题', '序号', '表名', '字段名', '中文注释',
                   '是否技术字段', '是否业务字段']
    ws_det.append(headers_det)
    det_rows = []
    for theme, tables in THEME_TABLES.items():
        seq = 0
        for t in tables:
            flds = all_tables.get(t, [])
            for f, c in flds:
                is_tech = is_tech_field(f)
                seq += 1
                det_rows.append((theme, seq, t, f, c,
                                 '是' if is_tech else '否',
                                 '否' if is_tech else '是'))
    for r in det_rows:
        ws_det.append(list(r))
    _style_header(ws_det)
    _autofit(ws_det)

    # ---------- Sheet 4: 0 业务字段提示 ----------
    ws_zero = wb.create_sheet('0业务字段提示')
    headers_zero = ['业务主题', '涉及表', '表总字段数', '技术字段数', '业务字段数', '说明']
    ws_zero.append(headers_zero)
    zero_rows = []
    for theme, (nt, tt, th, bb, rows) in theme_stats.items():
        if bb == 0:
            for t, a, b, c in rows:
                zero_rows.append((theme, t, a, b, c,
                                  '该表全部为技术字段（ID/外键/系统标记），无业务字段'))
        elif any(c == 0 for t, a, b, c in rows):
            for t, a, b, c in rows:
                if c == 0:
                    zero_rows.append((theme, t, a, b, c,
                                      '该表全部为技术字段（ID/外键/系统标记），无业务字段'))
    if not zero_rows:
        ws_zero.append(['-', '-', '-', '-', '-', '所有 MySQL 独立主题均存在业务字段'])
    else:
        for r in zero_rows:
            ws_zero.append(list(r))
    _style_header(ws_zero)
    _autofit(ws_zero)

    # 输出目录：0、治理总控/业务字段统计，文件名带日期时间标识（保留每次运行的历史副本）
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    out = os.path.join(OUTPUT_DIR, f'业务主题字段双向映射_{timestamp}.xlsx')
    wb.save(out)
    print(f'\n已生成合并 Excel：{out}')
    print(f'  - Sheet [汇总统计]：{len(sum_rows) + 1} 行（含合计行）')
    print(f'  - Sheet [字段→主题]：{len(rows_data1)} 行')
    print(f'  - Sheet [主题→字段明细]：{len(det_rows)} 行')
    print(f'  - Sheet [0业务字段提示]：{len(zero_rows) if zero_rows else 0} 行')
    # 同步删除旧的合并前两份文件（历史位置 3、导出数据统计）
    for old in ['业务字段_到_业务主题.xlsx', '业务主题_到_业务字段.xlsx']:
        old_path = os.path.join(KB, '3、导出数据统计', old)
        if os.path.exists(old_path):
            try:
                os.remove(old_path)
                print(f'  - 已删除旧文件：{old}')
            except OSError:
                pass


gen_mapping_excel()
