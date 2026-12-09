import json,hashlib,re,sys
from pathlib import Path
from urllib.parse import unquote
import openpyxl
from scripts import es_field_business_map as mapping
from scripts import daily_evaluation_fields as fields
sys.stdout.reconfigure(encoding='utf-8')
root=Path(__file__).resolve().parent.parent
evidence=root/'0、治理总控/20260801数据治理/审计证据_20261010_ES分类同步'
source=root/'1、数据库介绍/数据库字典/ES评价数据库_字段清单_业务视角.xlsx'
w=openpyxl.load_workbook(source,read_only=True,data_only=True)
rows=list(w['全字段清单'].values)[1:];w.close()
assert hashlib.sha256(source.read_bytes()).hexdigest()=='634ddf12bc2bce559a126aca7fc3d8c0c49c26066fc1489ded2c57d2f5dfef23'
assert mapping.SOURCE_SHA256==hashlib.sha256(source.read_bytes()).hexdigest()
assert mapping.SOURCE_RECORD_COUNT==len(rows)
assert set(fields.BUSINESS_CATEGORIES)=={r[7] for r in rows}
assert set(fields.BUSINESS_SUB_CATEGORIES)=={r[8] for r in rows}
assert set(fields.BUSINESS_CATEGORIES).issubset(fields.BUSINESS_CATEGORY_OUTPUT_ORDER)
for r in rows:
 en=r[3];ix=re.split('[（(]',r[1])[0]
 short={'evaluates':'main',**{name:'_'.join(name.split('_')[1:]) for name in {re.split('[（(]',x[1])[0] for x in rows} if name!='evaluates'}}[ix]
 assert mapping.INDEX_FIELD_BUSINESS_CATEGORY[(short,en)]==r[7]
 assert mapping.INDEX_FIELD_BUSINESS_SUB_CATEGORY[(short,en)]==r[8]
 assert mapping.FIELD_BUSINESS_CATEGORY[en]==r[7]
 assert mapping.FIELD_BUSINESS_SUB_CATEGORY[en]==r[8]
 assert mapping.FIELD_CN[en]==r[4]
 assert en in fields.get_fields_by_sub_category(r[8])
 assert en in fields.get_fields_by_business([r[7]],[])
assert [s for b in fields.get_sub_category_batches() for s in b]==fields.AUXILIARY_SUB_CATEGORIES
live=json.loads((evidence/'es_live_snapshot.json').read_text(encoding='utf-8'))
source_keys={(re.split('[（(]',r[1])[0],r[3]) for r in rows}
live_keys={(ix,en) for ix in {x[0] for x in source_keys} for en in live['mappings'][ix]}
assert not live_keys-source_keys
type_differences=[]
for r in rows:
 ix=re.split('[（(]',r[1])[0]
 if r[3] in live['mappings'][ix]:
  typ=live['mappings'][ix][r[3]].get('type') or ('nested' if 'properties' in live['mappings'][ix][r[3]] else 'text')
  if typ!=r[5]:type_differences.append((ix,r[3],r[5],typ))
assert not type_differences
manifest=json.loads((evidence/'changed_files.json').read_text(encoding='utf-8'))
links=[]
for item in manifest:
 p=root/item['path']
 if p.suffix!='.md' or '历史变更' in p.name:continue
 text=p.read_text(encoding='utf-8')
 # Only current prose links; examples inside fenced code are not navigation targets.
 text=re.sub(r'```.*?```','',text,flags=re.S)
 for target in re.findall(r'\]\(([^)]+)\)',text):
  target=target.strip().strip('<>')
  if re.match(r'^[a-zA-Z][\w+.-]*:',target) or target.startswith('#'):continue
  target=unquote(target.split('#')[0])
  if target and not (p.parent/target).exists():links.append({'file':item['path'],'target':target})
result={'record_count':len(rows),'unique_field_names':len(mapping.FIELD_CN),'majors':len(fields.BUSINESS_CATEGORIES),'minors':len(fields.BUSINESS_SUB_CATEGORIES),'auxiliary_minors':len(fields.AUXILIARY_SUB_CATEGORIES),'auxiliary_batches':len(fields.get_sub_category_batches()),'all_manual_classifications_match_runtime':True,'all_majors_and_minors_selectable':True,'current_mapping_fields':len(live_keys),'uncovered_live_fields':0,'retained_historical_fields':len(source_keys-live_keys),'type_differences':type_differences,'source_unchanged':True,'missing_navigation_links':links}
(evidence/'final_sync_verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
