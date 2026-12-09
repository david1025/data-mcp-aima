from pathlib import Path
import re
import openpyxl

root=Path(__file__).resolve().parents[1]
rows=list(openpyxl.load_workbook(root/'1、数据库介绍/数据库字典/ES评价数据库_字段清单_业务视角.xlsx',read_only=True,data_only=True)['全字段清单'].values)[1:]
cats=list(dict.fromkeys(r[7] for r in rows))
subs=list(dict.fromkeys(r[8] for r in rows))
def read(p): return (root/p).read_text(encoding='utf-8-sig')
def save(p,t): (root/p).write_text(t,encoding='utf-8')
def head(t,old,new,note):
    t=t.replace(old,new,1)
    return re.sub(r'^> \*\*最后更新\*\*：.*$', '> **最后更新**：2026-10-10（'+note+'）',t,count=1,flags=re.M)
def hist(p,entry):
    t=read(p)
    lines=t.splitlines()
    pos=next(i for i,l in enumerate(lines) if l.startswith('|---'))+1
    lines.insert(pos,entry)
    save(p,'\n'.join(lines)+'\n')

p='2、业务数据导出/每日评价结果/每日评价结果导出底层逻辑.md'
t=head(read(p),'v1.7.3','v1.8.0','按用户最新人工业务分类同步字段依赖；字段与分类数量统一引用运行时，源字段名原样保留')
t=t.replace('完整家族 1,505 字段','字段清单收录规模以 `scripts.es_field_business_map.ES_FIELD_BUSINESS_MAP` 为准（按索引＋字段计数，含保留历史字段）')
t=t.replace('16 个业务大类 + 38 个业务小类（v1.4，原"业务主题"18 个更名细化）','业务大类/业务小类清单与数量以 `scripts.es_field_business_map` 运行时注册为准')
t=t.replace('| **业务大类** | 16 类 |','| **业务大类** | 运行时 `BUSINESS_CATEGORIES` |').replace('| **业务小类** | 38 个 |','| **业务小类** | 运行时 `BUSINESS_SUB_CATEGORIES` |')
t=re.sub(r'> v1\.4 更名：字段清单列 I .*', '> 字段清单列 I 为“业务小类”，旧“业务主题”名（如“评价评分”）经 `resolve_sub_categories` 兼容解析。人工分类以最新 Excel「全字段清单」为权威；汇总工作表与字典须由该清单重新生成，不能用旧分类覆盖人工内容。',t)
start=t.index('**目录 ↔ 业务大类 / 业务小类 对应关系')
end=t.index('\n---',start)
table=['**目录 ↔ 业务大类 / 业务小类 对应关系（由最新人工分类清单汇总）**：','','| 索引目录 | 业务小类 | 业务大类 |','|---|---|---|']
for idx in dict.fromkeys(r[1] for r in rows):
    rr=[r for r in rows if r[1]==idx]
    table.append('| '+str(idx)+' | '+' / '.join(dict.fromkeys(r[8] for r in rr))+' | '+' / '.join(dict.fromkeys(r[7] for r in rr))+' |')
table += ['', '> 业务分类是导出字段过滤与校验的基准（§4.6–§4.8）。最新人工清单已为所有字段填写分类；未来新增但未关联业务大类的字段仍适用既有过滤规则。分类已填写不代表字段仍在当前 ES mapping 中，导出必须继续进行存在性校验。', '> “英文字段”保存 ES 原始字段名，允许中英文混合，例如 `sinceInception_calmarRatio_peerSameTerm_排名评分`；查询与映射不得改写中文后缀。该字段与 `_rank` 为独立字段。']
t=t[:start]+'\n'.join(table)+'\n'+t[end:]
t=t.replace('`scripts/es_field_business_map.py`，1505 字段','`scripts/es_field_business_map.py`，数量以运行时映射为准')
t=t.replace('（38 个）','（清单以运行时注册为准）').replace('（38 个，避免与数据库业务主题混淆）','（避免与数据库业务主题混淆）')
t=t.replace('# 16 类','# 由最新人工分类生成').replace('# 38 个业务小类（v1.4）','# 由最新人工分类生成')
t=t.replace('未关联业务大类（157 个）','未关联业务大类（以运行时映射为准）')
t=t.replace('主键/交易规则/费率/资产配置等未对应参考输出表的字段（强制导出项豁免）','未来未填写业务大类且未匹配所选业务小类的字段（强制导出项豁免）；最新人工清单不存在未关联桶')
t=t.replace('在字段清单中**未关联业务大类**','在旧版字段清单中未关联业务大类；最新清单已填写分类').replace('作为强制导出项**豁免','仍作为强制导出项**豁免')
t=t.replace('其余 **32 个业务小类**','其余辅助业务小类（数量以运行时注册为准）').replace('（每批 8 个，共 4 批，`SUB_CATEGORY_BATCH_SIZE=8`）','（每批最多 `SUB_CATEGORY_BATCH_SIZE` 个，批数由 `get_sub_category_batches()` 动态计算）')
t=t.replace('"""返回 4 批 × 8 个辅助业务小类"""','"""按 SUB_CATEGORY_BATCH_SIZE 动态分批辅助业务小类"""')
t=t.replace('（v1.4 最新清单含「同类收益击败」「同类风险击败」等，勿以旧版本文档/Excel 手工清单为准）','（由最新人工 Excel 分类生成，含「同类同期限对比」等；不得沿用旧版本静态清单）')
t=t.replace('32 个分批','按运行时清单分批').replace('32 个之一','运行时清单之一').replace('其余 32 个业务小类','运行时辅助业务小类')
a=t.index('辅助业务小类（v1.4 可选，32 个）:')
b=t.index('\n示例:',a)
fixed={'收益评分','收益评分击败','风险评分','风险评分击败','综合评分','综合评分击败'}
t=t[:a]+'辅助业务小类（可选；实际清单以 AUXILIARY_SUB_CATEGORIES 为准）:\n  '+' / '.join(s for s in subs if s not in fixed)+'\n\n可用业务大类（可选；实际清单以 BUSINESS_CATEGORIES 为准）:\n  '+' / '.join(cats)+'\n'+t[b:]
t=t.replace('`evaluates_peer` 864 字段全输出','`evaluates_peer` 全字段输出').replace('| 同类对比 | ~36 | **864** |','| 同类对比 | 按运行时目录定义 | 以最新字段清单为准 |')
t=t.replace('| **同类对比目录** | `evaluates_peer` | 85,682 | 864 |','| **同类对比目录** | `evaluates_peer` | 85,682（历史快照） | 以最新字段清单为准 |')
save(p,t)
hist('2、业务数据导出/每日评价结果/每日评价结果导出底层逻辑_历史变更.md','| v1.8.0 | 2026-10-10 | 分类同步 | 依用户最新 Excel 人工分类重建索引分类表；去除 1505/16/38/32/157 等旧动态口径；辅助小类动态分批；明确历史保留字段存在性校验与混合中文字段名保留 | 最新业务视角 Excel 全字段清单；对应运行时模块同步 |')
p='2、业务数据导出/每日评价结果/README.md'
t=read(p).replace('v1.7.3','v1.8.0',1)
t=re.sub(r'\*\*最后更新\*\*:.*','**最后更新**: 2026-10-10（最新人工分类同步；动态数量与分类来源见主文档）',t,count=1)
t=t.replace('## 目录结构','> **人工分类权威来源**：[ES评价数据库_字段清单_业务视角.xlsx](../../1、数据库介绍/数据库字典/ES评价数据库_字段清单_业务视角.xlsx)「全字段清单」；字段规模、大类、小类与辅助选择批次以 `scripts/es_field_business_map.py` / `daily_evaluation_fields.py` 运行时为准。ES 字段名允许中文后缀，按源名称原样查询。\n\n## 目录结构',1)
save(p,t)
hist('2、业务数据导出/每日评价结果/README_历史变更.md','| v1.8.0 | 2026-10-10 | 分类同步 | 同步主文档分类来源、动态口径与中文字段名保留规则 | 最新人工分类 Excel、每日评价结果导出底层逻辑 v1.8.0 |')
p='1、数据库介绍/数据库介绍总览.md'
t=head(read(p),'v1.6','v1.7','ES 字段分类以最新人工 Excel 为源，导航不再固定字段数')
t=t.replace('11 个 evaluates_* 家族共 1505 字段 + 2 个 wealth_*','11 个 evaluates_* 家族 + 2 个 wealth_*；字段收录数与分类以最新业务视角 Excel 为准')
save(p,t)
hist('1、数据库介绍/数据库介绍总览_历史变更.md','| v1.7 | 2026-10-10 | 分类同步 | ES 权威字典入口去除 1505 旧字段数，指向最新业务视角 Excel 人工分类 | 用户最新人工分类 Excel |')
p='README.md'
t=head(read(p),'v7.39','v7.40','补充 ES 人工分类权威来源、分类同步模块和源字段名保留规则')
t=t.replace('- 字段映射：[scripts/field_maps.py](scripts/field_maps.py)','- 字段映射：[scripts/field_maps.py](scripts/field_maps.py)\n- 人工业务分类权威来源：[ES评价数据库_字段清单_业务视角.xlsx](1、数据库介绍/数据库字典/ES评价数据库_字段清单_业务视角.xlsx)「全字段清单」；运行时分类：[scripts/es_field_business_map.py](scripts/es_field_business_map.py)。字段规模与大类/小类数量以运行时映射为准；ES 原始字段名允许中文后缀，查询按原名保留。',1)
save(p,t)
hist('README_历史变更.md','| v7.40 | 2026-10-10 | 分类同步 | ES 导航新增人工分类 Excel 权威来源、运行时分类模块与混合中文字段名保留规则 | 用户最新业务视角字段清单 |')
p='5、纵向专项索引/字段映射与翻译_纵向索引.md'
t=head(read(p),'v1.5','v1.6','新增 ES 人工分类来源与生成映射模块，按源字段名保留中文后缀')
t=t.replace('| ES 字段映射 | `scripts/field_maps.py` | ES 索引字段名映射（256+条） |','| ES 字段映射 | `scripts/field_maps.py` | ES 索引字段名映射（数量以运行时为准，源名允许中文后缀） |\n| ES 人工业务分类 | `1、数据库介绍/数据库字典/ES评价数据库_字段清单_业务视角.xlsx` → `scripts/es_field_business_map.py` | 全字段清单为人工分类权威，按索引＋原始字段名生成大类/小类映射；保留旧字段并执行当前 mapping 存在性校验 |')
t=t.replace('业务大类/业务主题分类映射（字典 v1.3 第 5 章）','业务大类/业务小类分类映射（最新人工 Excel 全字段清单 → es_field_business_map；见字典第 5 章）')
save(p,t)
hist('5、纵向专项索引/字段映射与翻译_纵向索引_历史变更.md','| 2026-10-10 | v1.6 | 分类同步 | 新增人工 Excel 到运行时业务分类映射链路，去除旧字典 v1.3/业务主题称谓与 ES 映射数量硬编码，明确源字段名保留和当前 mapping 校验 | 用户最新人工分类 Excel | 是（对应映射模块同步） |')
print('Updated 5 main documents and 5 history documents.')
