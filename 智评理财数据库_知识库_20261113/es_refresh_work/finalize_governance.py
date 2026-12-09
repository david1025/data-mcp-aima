import json,re,sys,hashlib
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
root=Path(__file__).resolve().parent.parent
gov=root/'0、治理总控/20260801数据治理'
evidence=gov/'审计证据_20261010_ES分类同步'
refs=json.loads((evidence/'reference_changes.json').read_text(encoding='utf-8'))
paths={x['path'] for x in refs['modified']}
paths.update([
 'scripts/tools/gen_es_field_business_map.py','scripts/es_field_business_map.py',
 'scripts/daily_evaluation_fields.py','scripts/daily_evaluation_utils.py','scripts/export_daily_evaluation.py',
 'scripts/test_daily_evaluation.py','scripts/export_es_field_dict.py','scripts/fill_business_category.py',
 'scripts/export_data_dictionary.py','scripts/README.md','scripts/README_历史变更.md',
 '1、数据库介绍/数据库字典/ES评价数据库_字典.md','1、数据库介绍/数据库字典/ES评价数据库_字典_历史变更.md',
 '1、数据库介绍/数据库字典/ES_字段类型映射.md','1、数据库介绍/数据库字典/ES_字段类型映射_历史变更.md',
 '1、数据库介绍/数据库字典/数据字典_ES评价_13索引.md','1、数据库介绍/数据库字典/数据字典_ES评价_13索引.xlsx',
 '1、数据库介绍/数据库字典/数据字典_ES评价_13索引_历史变更.md',
 '0、治理总控/20260801数据治理/事实源差异台账.md','0、治理总控/20260801数据治理/事实源差异台账_历史变更.md',
])
# Register the shared-code changes in the existing code-area history.
readme=root/'scripts/README.md';text=readme.read_text(encoding='utf-8')
text=text.replace('> **版本**：v7.43','> **版本**：v7.44',1).replace('> **最后更新**：2026-10-09','> **最后更新**：2026-10-10',1)
text=text.replace('| ES 字段业务映射生成器（生成 `es_field_business_map.py`） |','| ES 字段业务映射生成器（v1.5.0：人工 Excel → 分类/中文名/索引/顺序映射，校验空分类、重复键及跨索引冲突；不改原 Excel） |')
text=text.replace('| **数据字典生成器**（连库实核 → 产出两套 `数据字典_MySQL_229表` / `数据字典_ES评价_13索引` 的 md + xlsx） | v1.1 |','| **数据字典生成器**（ES 当前 mapping 与保留分类分别统计；ES 实核失败停止，产出两套 md + xlsx） | v1.2 |')
text=text.replace('确认项清单唯一权威数据源（`_ITEMS`/`TOPIC_ORDER`/`MANDATORY_ITEMS` + 条件依赖/互斥分批 `CONDITIONAL_ITEMS`/`DIMENSION_*`/`get_conditional_batches`，A0） | v1.4 |','确认项清单唯一权威数据源（`_ITEMS`/`TOPIC_ORDER`/`MANDATORY_ITEMS` + 条件依赖/互斥分批 `CONDITIONAL_ITEMS`/`DIMENSION_*`/`get_conditional_batches`，A0） | v1.4.1 |')
readme.write_text(text,encoding='utf-8')
hist=root/'scripts/README_历史变更.md';text=hist.read_text(encoding='utf-8')
row='| v7.44 | 2026-10-10 | 代码同步 / 字段修正 | 按用户最新人工 Excel 全量生成业务分类映射（生成器/生成模块 v1.5.0）；daily_evaluation_fields v1.7.0 大类动态生成并延续既有列序；daily_evaluation_utils/export_daily_evaluation v1.6.1 同步当前说明和CLI；export_es_field_dict/fill_business_category v1.1 防覆盖人工分类、补中文排名评分描述；export_data_dictionary v1.2 明细驱动汇总、ES快照分列；confirmation_checklist v1.4.1、confirmation_inference v1.1.1、task_router v1.2.1 同步提示；新增分类与防覆盖测试，旧分类数量/工作表断言改为现行契约。未修改人工Excel或数据库。 | 最新人工字段清单；ES只读快照；本次审计报告与验证证据 |\n'
if '| v7.44 |' not in text:
 text=text.replace('|---|---|---|---|---|\n','|---|---|---|---|---|\n'+row,1)
 # The existing table uses spaced separator cells in some revisions.
 if '| v7.44 |' not in text:text+='\n## 2026-10-10 ES人工分类同步\n\n| 版本 | 日期 | 变更类型 | 变更说明 | 依据来源 |\n|---|---|---|---|---|\n'+row
hist.write_text(text,encoding='utf-8')
ledger=gov/'事实源差异台账.md';text=ledger.read_text(encoding='utf-8')
text=text.replace('> **版本**：v1.22','> **版本**：v1.23',1)
text=re.sub(r'^> \*\*最后更新\*\*：.*$', '> **最后更新**：2026-10-10（人工ES分类同步闭环，刷新运行时快照与D-016）',text,count=1,flags=re.M)
stats=json.loads((evidence/'runtime_stats.json').read_text(encoding='utf-8'))
from scripts import runtime_stats_check as runtime
snapshot=runtime.render_markdown(stats,'2026-10-10').replace('`python scripts/runtime_stats_check.py`','`runtime_stats_check.py` 各 `get_*()` API（保存于本次 runtime_stats.json）')
text=re.sub(r'## 当前动态统计快照[^\n]*\n.*?(?=\n## )',snapshot+'\n',text,count=1,flags=re.S)
new='| D-016 | 字段级 | ES 评价字典快照与当前 mapping | 2026-10-10只读实核：本清单11个索引一级字段共1613；人工Excel登记1735条、业务分类全部填写 | 旧1505字段清单及旧运行时分类未包含新增记录，历史保留字段与当前mapping数量混用 | 人工Excel分类作为权威同步到运行时映射、主字典、派生md/xlsx与导出说明；当前mapping/类型单独裁决，122条历史字段完整保留 | 已闭环（用户已完成两级分类并授权相关修复） | [本次ES快照](审计证据_20261010_ES分类同步/es_live_snapshot.json)、[派生字典核验](审计证据_20261010_ES分类同步/es_dictionary_verification.json)；原ExcelSHA256保持不变 |'
text=re.sub(r'^\| D-016 \|.*$',lambda _:new,text,flags=re.M)
ledger.write_text(text,encoding='utf-8')
lh=gov/'事实源差异台账_历史变更.md';text=lh.read_text(encoding='utf-8')
text+='\n## 2026-10-10 · v1.23\n\n- 变更类型：字段修正、代码同步。用户完成ES两级业务分类后授权全库相关修复，D-016关闭待确认；保留历史字段与当前mapping统计分列。\n- 影响范围：ES分类依赖文档、共享代码及派生字典；原人工Excel未改。依据：本次ES只读快照/人工字段清单/运行时API快照；代码与相关伴生已同步。\n'
lh.write_text(text,encoding='utf-8')
manifest=[]
for path in sorted(paths):
 p=root/path
 assert p.exists(),path
 manifest.append({'path':path,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
(evidence/'changed_files.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
# Register one change per current formal object; history files are tracked by their owners.
index=gov/'历史变更总索引.md';text=index.read_text(encoding='utf-8')
text=text.replace('> **版本**：v3.74','> **版本**：v3.75',1).replace('> **最后更新**：2026-10-09','> **最后更新**：2026-10-10',1)
entries=[];counter=max([int(n) for n in re.findall(r'CHG-20261010-(\d+)',text)]+[0])
for item in manifest:
 path=item['path']
 if '历史变更' in path:continue
 counter+=1;p=root/path
 category='代码同步' if p.suffix=='.py' else '字段修正'
 companion=p.with_name(p.stem+'_历史变更.md')
 history='是' if companion.exists() or p.suffix=='.py' else '不涉及'
 code='是' if p.suffix=='.py' else '不涉及'
 entries.append(f'| CHG-20261010-{counter:03d} | 2026-10-10 | {category} | ES人工业务分类同步：{p.name} | {path} | 字段分类、存在性口径或相关依赖 | 最新人工Excel；审计证据_20261010_ES分类同步/changed_files.json及本次修复报告 | REQ-ES-CLASSIFY-20261010 | {code} | {history} | 原Excel和数据库未改；代码历史统一登记scripts/README_历史变更.md |')
text=text.replace('\n## 四、使用规则','\n'+'\n'.join(entries)+'\n\n## 四、使用规则',1)
index.write_text(text,encoding='utf-8')
print(json.dumps({'changed_files':len(manifest),'change_index_entries':len(entries)},ensure_ascii=False))
