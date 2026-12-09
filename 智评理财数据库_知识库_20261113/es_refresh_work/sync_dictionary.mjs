import fs from 'node:fs/promises';
import {FileBlob,SpreadsheetFile} from '@oai/artifact-tool';
const base='../1、数据库介绍/数据库字典/';
const evidence='../0、治理总控/20260801数据治理/审计证据_20261010_ES分类同步/';
const target=base+'数据字典_ES评价_13索引.xlsx';
const wb=await SpreadsheetFile.importXlsx(await FileBlob.load(target));
if(process.argv.includes('--preview')){
 const blob=await wb.render({sheetName:'ES字段清单',range:'A1:J5',scale:1,format:'png'});
 await fs.writeFile('dictionary_before.png',new Uint8Array(await blob.arrayBuffer()));
 console.log((await wb.inspect({kind:'sheet',include:'id,name',maxChars:1000})).ndjson);
}else{
 const data=JSON.parse(await fs.readFile(evidence+'es_dictionary_data.json','utf8'));
 const live=JSON.parse(await fs.readFile(evidence+'es_live_snapshot.json','utf8'));
 const detail=wb.worksheets.getItem('ES字段清单');
 const oldRows=1506;
 for(let row=oldRows+1;row<=data.fields.length+1;row++)detail.getRange(`A${row}:J${row}`).copyFrom(detail.getRange('A1506:J1506'),'all');
 const rows=data.fields.map(row=>row.map((value,col)=>[0,2].includes(col)?Number(value):value||null));
 detail.getRange(`A2:J${rows.length+1}`).values=rows;
 detail.getRange(`A2:J${rows.length+1}`).format.rowHeight=32;
 const summary=wb.worksheets.getItem('索引汇总');
 summary.getRange('F1:F12').copyFrom(summary.getRange('E1:E12'),'all');
 summary.getRange('A1:F1').values=[['索引名','索引中文名','业务用途','ES文档数（2026-10-10）','Excel保留字段数','当前mapping字段数']];
 summary.getRange('A2:F12').values=data.index_summary.map(row=>[row[0],row[1],row[2],live.counts[row[0]],Number(row[4]),Object.keys(live.mappings[row[0]]).length]);
 summary.getRange('D1:F1').format.wrapText=true;
 summary.getRange('D1:F12').format.columnWidth=22;
 summary.getRange('D2:F12').setNumberFormat('#,##0');
 const minor=wb.worksheets.getItem('业务主题汇总');
 minor.name='业务小类汇总';
 minor.getRange('A1:C1').values=[['业务小类','字段数量','占比']];
 for(let row=20;row<=data.minor_summary.length+1;row++)minor.getRange(`A${row}:C${row}`).copyFrom(minor.getRange('A19:C19'),'all');
 minor.getRange(`A2:C${data.minor_summary.length+1}`).values=data.minor_summary.map(row=>[row[0],Number(row[1]),Number(row[1])/rows.length]);
 minor.getRange(`B2:B${data.minor_summary.length+1}`).setNumberFormat('#,##0');
 minor.getRange(`C2:C${data.minor_summary.length+1}`).setNumberFormat('0.0%');
 wb.recalculate();
 console.log((await wb.inspect({kind:'table',range:'索引汇总!A1:F4',tableMaxCols:6,tableMaxRows:4,maxChars:2000})).ndjson);
 for(const [sheetName,range,label] of [['ES字段清单','D1621:J1625','detail'],['索引汇总','A1:F12','indexes'],['业务小类汇总','A1:C12','subcategories']]){
  const blob=await wb.render({sheetName,range,scale:1,format:'png'});
  await fs.writeFile(`dictionary_${label}.png`,new Uint8Array(await blob.arrayBuffer()));
 }
 await fs.copyFile(target,evidence+'数据字典_ES评价_13索引_同步前.xlsx.bak');
 await(await SpreadsheetFile.exportXlsx(wb)).save(target);
 console.log(JSON.stringify({records:rows.length,minorCategories:data.minor_summary.length,output:target}));
}
