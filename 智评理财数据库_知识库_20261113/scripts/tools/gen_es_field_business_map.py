# -*- coding: utf-8 -*-
"""工具脚本：从《ES评价数据库_字段清单_业务视角.xlsx》全字段清单生成 es_field_business_map.py

字段清单列：A总序号 | B索引 | C索引内序号 | D英文字段 | E中文字段 | F类型 | G业务含义
            | H业务大类 | I业务小类 | J备注

版本: v1.5.0
最后更新: 2026-10-10
分类与原字段名以人工字段清单为准；生成前检查表头、空分类、重复键及跨索引分类冲突。
保留索引级映射，兼容字段级映射；共享主键的兼容映射取首次出现，避免覆盖来源索引。

用法：py scripts/tools/gen_es_field_business_map.py
输出：scripts/es_field_business_map.py（字段级业务分类映射，供 daily_evaluation_fields 使用）
"""
import os
import re
import openpyxl
import hashlib
from datetime import datetime, timezone, timedelta

__version__ = '1.5.0'

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
XLSX = os.path.join(
    BASE, '1、数据库介绍', '数据库字典', 'ES评价数据库_字段清单_业务视角.xlsx'
)
OUT = os.path.join(BASE, 'scripts', 'es_field_business_map.py')

# xlsx 索引列 → ES 短名（与 query_by_sub_ids 的 category 一致）
INDEX_SHORT = {
    'evaluates': 'main',
    'evaluates_asset': 'asset',
    'evaluates_drawdown_detail': 'drawdown_detail',
    'evaluates_fee': 'fee',
    'evaluates_manager': 'manager',
    'evaluates_peer': 'peer',
    'evaluates_performance': 'performance',
    'evaluates_prediction': 'prediction',
    'evaluates_score': 'score',
    'evaluates_trade': 'trade',
    'evaluates_field_mapping': 'field_mapping',
}


def _norm_index(raw):
    """'evaluates_score（评价评分）' → 'score'；'evaluates（主索引）' → 'main'"""
    if not raw:
        return None
    key = re.split('[（(]', str(raw))[0].strip()
    return INDEX_SHORT.get(key, key)


def read_source_rows(source=XLSX):
    wb = openpyxl.load_workbook(source, read_only=True, data_only=True)
    ws = wb['全字段清单']
    expected = ['总序号', '索引', '索引内序号', '英文字段', '中文字段', '类型', '业务含义', '业务大类', '业务小类', '备注']
    if list(next(ws.values))[:10] != expected:
        wb.close()
        raise ValueError('人工字段清单表头不匹配，停止生成，避免读取错列')
    rows = []
    keys, flat = set(), {}
    try:
        for i, r in enumerate(ws.iter_rows(min_row=2, values_only=True), start=1):
            if not r[3]:
                continue
            row = {'order': i, 'en': str(r[3]).strip(), 'cn': str(r[4] or '').strip(),
                   'cat': str(r[7] or '').strip(), 'sub': str(r[8] or '').strip(),
                   'index': _norm_index(r[1])}
            if not row['cat'] or not row['sub']:
                raise ValueError(f'Excel 第 {i + 1} 行业务分类为空，停止生成')
            if row['index'] not in INDEX_SHORT.values():
                raise ValueError(f'Excel 第 {i + 1} 行索引不在字段清单支持范围内')
            key = (row['index'], row['en'])
            if key in keys:
                raise ValueError(f'重复索引字段：{key!r}')
            keys.add(key)
            if row['en'] in flat and any(flat[row['en']][k] != row[k] for k in ('cat', 'sub', 'cn')):
                raise ValueError(f'字段 {row["en"]} 跨索引中文名或分类冲突，不能生成兼容映射')
            flat.setdefault(row['en'], row)
            rows.append(row)
    finally:
        wb.close()
    if not rows:
        raise ValueError('字段清单为空，停止生成')
    return rows


def main():
    rows = read_source_rows()
    unique = {}
    for row in rows:
        unique.setdefault(row['en'], row)

    lines = [
        '# -*- coding: utf-8 -*-',
        '# 自动生成：scripts/tools/gen_es_field_business_map.py（请勿手工编辑）',
        f'# 数据源：ES评价数据库_字段清单_业务视角.xlsx 全字段清单（生成日期 {datetime.now(timezone(timedelta(hours=8))).date().isoformat()}）',
        "__version__ = '1.5.0'",
        f'SOURCE_SHA256 = {hashlib.sha256(open(XLSX, "rb").read()).hexdigest()!r}',
        f'SOURCE_RECORD_COUNT = {len(rows)}',
        f'SOURCE_UNIQUE_FIELD_COUNT = {len(unique)}',
        '',
        '# 英文字段 → 业务大类（空字符串 = 未关联）',
        'FIELD_BUSINESS_CATEGORY = {',
    ]
    for r in unique.values():
        lines.append(f'    {r["en"]!r}: {r["cat"]!r},')
    lines.append('}')
    lines.append('')
    lines.append('# 英文字段 → 业务小类（v1.4，空字符串 = 未关联；原"业务主题"列更名）')
    lines.append('FIELD_BUSINESS_SUB_CATEGORY = {')
    for r in unique.values():
        lines.append(f'    {r["en"]!r}: {r["sub"]!r},')
    lines.append('}')
    lines.append('')
    lines.append('# 英文字段 → 索引短名（query_by_sub_ids category）')
    lines.append('FIELD_INDEX = {')
    for r in unique.values():
        lines.append(f'    {r["en"]!r}: {r["index"]!r},')
    lines.append('}')
    lines.append('')
    lines.append('# 英文字段 → 中文字段名')
    lines.append('FIELD_CN = {')
    for r in unique.values():
        lines.append(f'    {r["en"]!r}: {r["cn"]!r},')
    lines.append('}')
    lines.append('')
    lines.append('# 英文字段 → 全字段清单行序号（组内排序依据）')
    lines.append('FIELD_ORDER = {')
    for r in unique.values():
        lines.append(f'    {r["en"]!r}: {r["order"]!r},')
    lines.append('}')
    for name, prop in [('INDEX_FIELD_BUSINESS_CATEGORY', 'cat'), ('INDEX_FIELD_BUSINESS_SUB_CATEGORY', 'sub'), ('INDEX_FIELD_CN', 'cn'), ('INDEX_FIELD_ORDER', 'order')]:
        lines.extend(['', '# (索引短名, 原字段名) → 索引级事实值', f'{name} = {{'])
        for r in rows:
            lines.append(f'    {(r["index"], r["en"])!r}: {r[prop]!r},')
        lines.append('}')

    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')

    n = len(rows)
    cats = len({r['cat'] for r in rows if r['cat']})
    subs = len({r['sub'] for r in rows if r['sub']})
    idxs = len({r['index'] for r in rows if r['index']})
    print(f'生成完成: {OUT}')
    print(f'字段总数: {n}，业务大类: {cats} 类，业务小类: {subs} 个，索引: {idxs} 个')


if __name__ == '__main__':
    main()
