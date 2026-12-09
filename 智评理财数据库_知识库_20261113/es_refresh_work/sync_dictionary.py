"""Bundled Artifact Tool entry point is unavailable; preserve the existing XLSX using openpyxl."""
import json, shutil, copy, hashlib, sys
from pathlib import Path
import openpyxl
from PIL import Image, ImageDraw, ImageFont
sys.stdout.reconfigure(encoding='utf-8')
root=Path(__file__).resolve().parent.parent
evidence=root/'0、治理总控/20260801数据治理/审计证据_20261010_ES分类同步'
target=root/'1、数据库介绍/数据库字典/数据字典_ES评价_13索引.xlsx'
source=root/'1、数据库介绍/数据库字典/ES评价数据库_字段清单_业务视角.xlsx'
original_hash=hashlib.sha256(source.read_bytes()).hexdigest()
data=json.loads((evidence/'es_dictionary_data.json').read_text(encoding='utf-8'))
live=json.loads((evidence/'es_live_snapshot.json').read_text(encoding='utf-8'))
w=openpyxl.load_workbook(target)
backup=evidence/'数据字典_ES评价_13索引_同步前.xlsx.bak'
if not backup.exists():shutil.copy2(target,backup)
s=w['ES字段清单']
for index, row in enumerate(data['fields'],2):
 for col,value in enumerate(row,1):
  cell=s.cell(index,col)
  if index>1506:cell._style=copy.copy(s.cell(1506,col)._style)
  cell.value=int(value) if col in (1,3) else value or None
 s.row_dimensions[index].height=42
s.auto_filter.ref=f'A1:J{s.max_row}'
for col,width in [('D',70),('E',44),('G',60),('H',36)]:s.column_dimensions[col].width=width
summary=w['索引汇总']
headers=['索引名','索引中文名','业务用途','ES文档数（2026-10-10）','Excel保留字段数','当前mapping字段数']
for col,title in enumerate(headers,1):
 cell=summary.cell(1,col);cell._style=copy.copy(summary.cell(1,min(col,5))._style);cell.value=title
for rowidx,row in enumerate(data['index_summary'],2):
 values=[row[0],row[1],row[2],live['counts'][row[0]],int(row[4]),len(live['mappings'][row[0]])]
 for col,value in enumerate(values,1):
  cell=summary.cell(rowidx,col);cell._style=copy.copy(summary.cell(rowidx,min(col,5))._style);cell.value=value
  if col>=4:cell.number_format='#,##0'
for col in ('D','E','F'):summary.column_dimensions[col].width=24
summary.row_dimensions[1].height=36
summary.auto_filter.ref='A1:F12'
minor=w['业务主题汇总'];minor.title='业务小类汇总';minor.cell(1,1,'业务小类')
for rowidx,row in enumerate(data['minor_summary'],2):
 for col,value in enumerate([row[0],int(row[1]),int(row[1])/len(data['fields'])],1):
  cell=minor.cell(rowidx,col)
  if rowidx>19:cell._style=copy.copy(minor.cell(19,col)._style)
  cell.value=value
  if col==3:cell.number_format='0.0%'
 minor.row_dimensions[rowidx].height=20
minor.auto_filter.ref=f'A1:C{minor.max_row}'
w.save(target);w.close()
result=openpyxl.load_workbook(target,read_only=True,data_only=False)
rows=list(result['ES字段清单'].values)[1:]
expected=[tuple(int(v) if c in (0,2) else v or None for c,v in enumerate(row)) for row in data['fields']]
assert rows==expected
assert sum(row[1] for row in list(result['业务小类汇总'].values)[1:])==len(rows)
assert original_hash==hashlib.sha256(source.read_bytes()).hexdigest()
result.close()
# Render the saved workbook's values/styles for bounded visual review (not a native Excel screenshot).
w=openpyxl.load_workbook(target)
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',16)
for sheetname, widths, maxrow, label in [('索引汇总',[310,150,350,240,170,200],12,'indexes'),('业务小类汇总',[320,150,130],13,'subcategories')]:
 sheet=w[sheetname];height=48;image=Image.new('RGB',(sum(widths)+2,height*maxrow+2),'white');draw=ImageDraw.Draw(image)
 for rowidx in range(1,maxrow+1):
  x=1
  for col,width in enumerate(widths,1):
   cell=sheet.cell(rowidx,col);fill='#4472C4' if rowidx==1 else ('#F2F2F2' if rowidx%2==0 else '#FFFFFF')
   draw.rectangle((x,(rowidx-1)*height+1,x+width,rowidx*height),fill=fill,outline='#D9D9D9')
   value=cell.value
   text=f'{value:.1%}' if cell.number_format=='0.0%' else (f'{value:,}' if isinstance(value,int) else str(value or ''))
   draw.text((x+6,(rowidx-1)*height+15),text,font=font,fill='white' if rowidx==1 else 'black')
   x+=width
 image.save(evidence/f'dictionary_{label}_preview.png')
w.close()
verification={'rows':len(rows),'categories':len({r[7] for r in rows}),'subcategories':len({r[8] for r in rows}),'source_sha256':original_hash,'source_unchanged':True,'saved_detail_exact_match':True,'summary_sum_matches':True,'authoring_engine':'bundled openpyxl fallback: @oai/artifact-tool/index.js missing'}
(evidence/'es_xlsx_verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(verification,ensure_ascii=False,indent=2))
