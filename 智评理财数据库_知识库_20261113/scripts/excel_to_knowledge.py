#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
excel_to_knowledge - Excel 数据库字典 → 知识库 Markdown 转换脚本

版本: v1.0
创建日期: 2026-07-03
最后更新: 2026-07-03
修订历史:
  v1.0 (2026-07-03): 切换统一路径模板 (kb_path)；改造硬编码路径；新增 __version__

将 Excel 格式的数据库字典转换为知识库 Markdown 文档。
供 AI 读取后自动生成 MySQL 数据导出脚本。

使用：
    python excel_to_knowledge.py
    python excel_to_knowledge.py --excel "path/to/excel.xlsx" --output "path/to/output"
"""

import os
import re
import json
import argparse
import warnings
from datetime import datetime
from collections import defaultdict

import kb_path  # 统一 sys.path 模板

import openpyxl
from openpyxl.utils import get_column_letter
from tqdm import tqdm

warnings.filterwarnings('ignore')

__version__ = '1.0.0'


# ==================== 配置 ====================

# 路径推导：使用 kb_path 而不是硬编码
DEFAULT_EXCEL_PATH = os.path.join(
    kb_path.get_ai_knowledge_root(),
    '联合智评_理财产品数据库字典（外发版IT表）-20260826.xlsx'
)
DEFAULT_OUTPUT_DIR = os.path.join(
    kb_path.get_kb_root(),
    '数据库字典'
)

# 8 个数据库的分类
DATABASE_MAPPING = {
    'APP数据库': 'APP数据库',
    '基础数据库': '基础数据库',
    '基础文件数据库': '基础文件数据库',
    '指标计算数据库': '指标计算数据库',
    '评价数据库': '评价数据库',
    '深度统计数据库': '深度统计数据库',
    '特色数据库': '特色数据库',
}


# ==================== 解析函数 ====================

def parse_summary_sheet(wb):
    """解析汇总表 sheet，返回 {表名: {字段信息列表}}"""
    ws = wb['汇总表']
    summary_data = defaultdict(lambda: {
        'db_name': '',
        'table_name': '',
        'chinese_name': '',
        'primary_key': '',
        'table_remark': '',
        'fields': []
    })

    current_table = None
    rows = list(ws.iter_rows(values_only=True))

    for row in tqdm(rows[1:], desc='解析汇总表', leave=False):
        if not row or row[0] is None:
            continue
        # 字段序号
        field_idx = row[6]
        # 关键字段
        table_name = row[2]
        chinese_name = row[3]
        primary_key = row[4]
        table_remark = row[5]
        field_name = row[7]
        field_type = row[8]
        field_comment = row[9]
        key_setting = row[10]
        field_remark = row[11] if len(row) > 11 else None

        # 跳过空字段
        if not field_name or not isinstance(field_name, str):
            continue

        if table_name and isinstance(table_name, str) and table_name.strip():
            # 新表
            if current_table != table_name:
                current_table = table_name
                summary_data[table_name]['db_name'] = row[1] if row[1] else ''
                summary_data[table_name]['table_name'] = table_name
                summary_data[table_name]['chinese_name'] = chinese_name or ''
                summary_data[table_name]['primary_key'] = primary_key or ''
                summary_data[table_name]['table_remark'] = table_remark or ''

            # 添加字段
            if field_name and field_name != '字段名':  # 跳过表头
                summary_data[table_name]['fields'].append({
                    'idx': field_idx,
                    'name': field_name,
                    'type': field_type or '',
                    'comment': field_comment or '',
                    'key': key_setting or '',
                    'remark': field_remark or ''
                })

    return dict(summary_data)


def extract_foreign_keys(remark_text):
    """从备注中提取外键关系"""
    if not remark_text or not isinstance(remark_text, str):
        return []

    fks = []
    # 模式: 关联lh_dc_wealth_xxx（关联字段为该表的id）
    # 模式: 关联lh_dc_wealth_xxx的xxx字段
    patterns = [
        r'关联\s*(lh_dc_\w+)',
        r'JOIN\s+(lh_dc_\w+)',
    ]

    for pattern in patterns:
        matches = re.findall(pattern, remark_text)
        for m in matches:
            fks.append({
                'target_table': m,
                'context': remark_text[:200]
            })

    # 去重
    seen = set()
    unique_fks = []
    for fk in fks:
        key = fk['target_table']
        if key not in seen:
            seen.add(key)
            unique_fks.append(fk)

    return unique_fks


def detect_year_partitioned_table(table_name):
    """检测是否是年份分表"""
    return '_年份分表' in table_name or '年份分表' in table_name


# ==================== 生成函数 ====================

def generate_database_markdown(db_name, tables_data, output_dir):
    """为单个数据库生成 Markdown 字典"""
    md_lines = []
    md_lines.append(f'# {db_name} - 数据字典')
    md_lines.append('')
    md_lines.append(f'> 自动生成于 {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    md_lines.append(f'> 数据来源：联合智评_理财产品数据库字典（外发版IT表）-20260826.xlsx')
    md_lines.append('')
    md_lines.append('---')
    md_lines.append('')

    # 按表名排序
    sorted_tables = sorted(tables_data.items(), key=lambda x: x[0])

    md_lines.append(f'## 统计')
    md_lines.append('')
    md_lines.append(f'- 表数量：**{len(sorted_tables)}** 张')
    md_lines.append('')

    # 表索引
    md_lines.append('## 表索引')
    md_lines.append('')
    md_lines.append('| 序号 | 表名 | 中文表名 | 业务主键 | 年份分表 |')
    md_lines.append('|------|------|----------|----------|----------|')
    for i, (table_name, tdata) in enumerate(sorted_tables, 1):
        is_year = '是' if detect_year_partitioned_table(table_name) else '否'
        md_lines.append(f'| {i} | `{table_name}` | {tdata.get("chinese_name", "")} | {tdata.get("primary_key", "")} | {is_year} |')
    md_lines.append('')
    md_lines.append('---')
    md_lines.append('')

    # 每张表的详细信息
    md_lines.append('## 表详细信息')
    md_lines.append('')

    for table_name, tdata in sorted_tables:
        md_lines.append(f'### {tdata.get("chinese_name", table_name)}')
        md_lines.append('')
        md_lines.append(f'- **表名**：`{table_name}`')
        md_lines.append(f'- **业务主键**：`{tdata.get("primary_key", "")}`')
        if tdata.get('table_remark'):
            md_lines.append(f'- **表说明**：{tdata.get("table_remark", "")}')
        md_lines.append('')

        # 字段
        fields = tdata.get('fields', [])
        if fields:
            md_lines.append('**字段定义**：')
            md_lines.append('')
            md_lines.append('| 序号 | 字段名 | 类型 | 中文注释 | 主键 | 备注 |')
            md_lines.append('|------|--------|------|----------|------|------|')
            for f in fields:
                key_str = '🔑' if f.get('key') == 'PRI' else ('🔗' if f.get('key') == 'MUL' else ('⚡' if f.get('key') == 'UNI' else ''))
                md_lines.append(f'| {f.get("idx", "")} | `{f.get("name", "")}` | {f.get("type", "")} | {f.get("comment", "")} | {key_str} | {(f.get("remark", "") or "")[:100]} |')
            md_lines.append('')

        # 外键（从字段备注中提取）
        all_fks = []
        for f in fields:
            fks = extract_foreign_keys(f.get('remark', ''))
            for fk in fks:
                fk['source_field'] = f.get('name', '')
                all_fks.append(fk)

        if all_fks:
            md_lines.append('**外键关系**：')
            md_lines.append('')
            seen_targets = set()
            for fk in all_fks:
                key = (fk['source_field'], fk['target_table'])
                if key not in seen_targets:
                    seen_targets.add(key)
                    md_lines.append(f'- `{fk["source_field"]}` → `{fk["target_table"]}`')
            md_lines.append('')

        md_lines.append('---')
        md_lines.append('')

    # 写入文件
    output_file = os.path.join(output_dir, f'{db_name}_字典.md')
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md_lines))

    return output_file, len(sorted_tables)


def generate_index(databases_info, output_dir):
    """生成总索引"""
    md_lines = []
    md_lines.append('# 联合智评数据库字典 - 总索引')
    md_lines.append('')
    md_lines.append(f'> 自动生成于 {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    md_lines.append(f'> 数据来源：联合智评_理财产品数据库字典（外发版IT表）-20260826.xlsx')
    md_lines.append('')
    md_lines.append('## 数据库分布')
    md_lines.append('')

    total_tables = 0
    md_lines.append('| 数据库 | 表数量 | 字典文件 |')
    md_lines.append('|--------|--------|----------|')

    for db_name, info in databases_info.items():
        count = info['count']
        total_tables += count
        filename = info['filename']
        md_lines.append(f'| {db_name} | {count} | [{filename}]({filename}) |')

    md_lines.append(f'| **合计** | **{total_tables}** | |')
    md_lines.append('')

    md_lines.append('## 补充文档')
    md_lines.append('')
    md_lines.append('- [字典_中英文字段映射](字典_中英文字段映射.md)')
    md_lines.append('- [字典_外键关系_人类可读版](字典_外键关系_人类可读版.md)')
    md_lines.append('- [字典_外键关系_AI结构化版.json](字典_外键关系_AI结构化版.json)')
    md_lines.append('')

    md_lines.append('## 快速查找')
    md_lines.append('')
    md_lines.append('| 我想找... | 在哪里 |')
    md_lines.append('|-----------|--------|')
    md_lines.append('| 某张表的字段定义 | 对应数据库的字典文件 |')
    md_lines.append('| 某字段的中文含义 | 中英文字段映射 |')
    md_lines.append('| 表之间的关联关系 | 外键关系_人类可读版 |')
    md_lines.append('| 适合 AI 解析的关联 | 外键关系_AI结构化版.json |')
    md_lines.append('')

    output_file = os.path.join(output_dir, 'README_字典总索引.md')
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md_lines))

    return output_file


def generate_field_mapping(tables_data, output_dir):
    """生成中英文字段映射表"""
    md_lines = []
    md_lines.append('# 中英文字段映射表')
    md_lines.append('')
    md_lines.append(f'> 自动生成于 {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    md_lines.append('')
    md_lines.append('## 用途')
    md_lines.append('')
    md_lines.append('- SQL 查询时使用**英文**字段名')
    md_lines.append('- DataFrame/Excel 表头可使用**中文**别名')
    md_lines.append('- 此表提供双向查询能力')
    md_lines.append('')
    md_lines.append('## 字段映射（按表分组）')
    md_lines.append('')

    sorted_tables = sorted(tables_data.items(), key=lambda x: x[1].get('chinese_name', x[0]))

    for table_name, tdata in sorted_tables:
        chinese_name = tdata.get('chinese_name', table_name)
        fields = tdata.get('fields', [])

        if not fields:
            continue

        md_lines.append(f'### `{table_name}` ({chinese_name})')
        md_lines.append('')
        md_lines.append('| 英文字段 | 中文注释 | 数据类型 | 主键 |')
        md_lines.append('|----------|----------|----------|------|')
        for f in fields:
            key_str = '🔑 PRI' if f.get('key') == 'PRI' else ('🔗 MUL' if f.get('key') == 'MUL' else ('⚡ UNI' if f.get('key') == 'UNI' else ''))
            md_lines.append(f'| `{f.get("name", "")}` | {f.get("comment", "")} | {f.get("type", "")} | {key_str} |')
        md_lines.append('')

    output_file = os.path.join(output_dir, '字典_中英文字段映射.md')
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md_lines))

    return output_file


def generate_fk_documents(tables_data, output_dir):
    """生成外键关系文档（人类可读 + AI结构化）"""
    # 收集所有外键
    all_fks = []
    for table_name, tdata in tables_data.items():
        for f in tdata.get('fields', []):
            fks = extract_foreign_keys(f.get('remark', ''))
            for fk in fks:
                all_fks.append({
                    'source_table': table_name,
                    'source_table_cn': tdata.get('chinese_name', ''),
                    'source_field': f.get('name', ''),
                    'target_table': fk['target_table'],
                    'context': fk['context']
                })

    # ========== 人类可读版 ==========
    md_lines = []
    md_lines.append('# 外键关系（人类可读版）')
    md_lines.append('')
    md_lines.append(f'> 自动生成于 {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    md_lines.append(f'> 共计 {len(all_fks)} 条外键关系')
    md_lines.append('')

    # 按目标表分组
    by_target = defaultdict(list)
    for fk in all_fks:
        by_target[fk['target_table']].append(fk)

    md_lines.append('## 按目标表分组')
    md_lines.append('')
    for target_table in sorted(by_target.keys()):
        fks = by_target[target_table]
        md_lines.append(f'### 关联到 `{target_table}`')
        md_lines.append('')
        md_lines.append(f'共 {len(fks)} 个外键引用此表：')
        md_lines.append('')
        md_lines.append('| 源表 | 源表中文名 | 源字段 |')
        md_lines.append('|------|-----------|--------|')
        for fk in fks:
            md_lines.append(f'| `{fk["source_table"]}` | {fk["source_table_cn"]} | `{fk["source_field"]}` |')
        md_lines.append('')

    md_lines.append('## 按源表分组')
    md_lines.append('')
    by_source = defaultdict(list)
    for fk in all_fks:
        by_source[fk['source_table']].append(fk)

    for source_table in sorted(by_source.keys()):
        fks = by_source[source_table]
        md_lines.append(f'### `{source_table}`')
        md_lines.append('')
        md_lines.append(f'本表有 {len(fks)} 个外键：')
        md_lines.append('')
        md_lines.append('| 源字段 | 目标表 |')
        md_lines.append('|--------|--------|')
        for fk in fks:
            md_lines.append(f'| `{fk["source_field"]}` | `{fk["target_table"]}` |')
        md_lines.append('')

    output_md = os.path.join(output_dir, '字典_外键关系_人类可读版.md')
    with open(output_md, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md_lines))

    # ========== AI结构化版（JSON） ==========
    ai_fks = {
        'metadata': {
            'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'total_relations': len(all_fks),
            'description': '外键关系AI结构化版，供AI直接解析生成JOIN语句'
        },
        'foreign_keys': all_fks,
        'table_relations': {
            target: [
                {'source_table': fk['source_table'], 'source_field': fk['source_field']}
                for fk in fks
            ]
            for target, fks in by_target.items()
        }
    }

    output_json = os.path.join(output_dir, '字典_外键关系_AI结构化版.json')
    with open(output_json, 'w', encoding='utf-8') as f:
        json.dump(ai_fks, f, ensure_ascii=False, indent=2)

    return output_md, output_json, len(all_fks)


# ==================== 主函数 ====================

def main():
    parser = argparse.ArgumentParser(description='将 Excel 数据库字典转换为知识库 Markdown 文档')
    parser.add_argument('--excel', type=str, default=DEFAULT_EXCEL_PATH, help='Excel 字典文件路径')
    parser.add_argument('--output', type=str, default=DEFAULT_OUTPUT_DIR, help='输出目录')
    args = parser.parse_args()

    excel_path = args.excel
    output_dir = args.output

    print('=' * 80)
    print('联合智评-理财产品数据库字典 转换工具')
    print('=' * 80)
    print(f'Excel 文件：{excel_path}')
    print(f'输出目录：{output_dir}')
    print()

    # 检查文件
    if not os.path.exists(excel_path):
        print(f'❌ Excel 文件不存在：{excel_path}')
        sys.exit(1)

    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)

    # 打开 Excel
    print('📖 打开 Excel 文件...')
    wb = openpyxl.load_workbook(excel_path, read_only=True, data_only=True)
    print(f'   共 {len(wb.sheetnames)} 个 sheet')
    print()

    # 解析汇总表
    print('🔍 解析汇总表...')
    tables_data = parse_summary_sheet(wb)
    print(f'   共解析 {len(tables_data)} 张表')
    print()

    # 按数据库分组
    print('📂 按数据库分组...')
    db_groups = defaultdict(dict)
    for table_name, tdata in tables_data.items():
        db_name = tdata.get('db_name', '其他')
        # 处理空值或非法值
        if not db_name or not isinstance(db_name, str) or db_name.strip() in ('', '#N/A', 'N/A'):
            db_name = '其他'
        if db_name in DATABASE_MAPPING:
            db_name = DATABASE_MAPPING[db_name]
        db_groups[db_name][table_name] = tdata

    # 统计
    print()
    print('📊 各数据库表数量:')
    for db_name, tables in sorted(db_groups.items(), key=lambda x: -len(x[1])):
        print(f'   {db_name}: {len(tables)} 张表')
    print()

    # 生成每个数据库的字典
    print('📝 生成数据库字典 Markdown...')
    databases_info = {}
    for db_name, tables in db_groups.items():
        output_file, count = generate_database_markdown(db_name, tables, output_dir)
        databases_info[db_name] = {
            'count': count,
            'filename': os.path.basename(output_file)
        }
        print(f'   ✅ {db_name}: {count} 张表 → {os.path.basename(output_file)}')

    # 特殊：字典常量表（如有）
    if '字典常量表' in tables_data:
        output_file, count = generate_database_markdown('字典常量表', {'字典常量表': tables_data['字典常量表']}, output_dir)
        print(f'   ✅ 字典常量表: {count} 张表 → {os.path.basename(output_file)}')

    print()

    # 生成总索引
    print('📑 生成总索引...')
    index_file = generate_index(databases_info, output_dir)
    print(f'   ✅ {os.path.basename(index_file)}')
    print()

    # 生成字段映射
    print('🔤 生成中英文字段映射...')
    mapping_file = generate_field_mapping(tables_data, output_dir)
    print(f'   ✅ {os.path.basename(mapping_file)}')
    print()

    # 生成外键文档
    print('🔗 生成外键关系文档...')
    fk_md, fk_json, fk_count = generate_fk_documents(tables_data, output_dir)
    print(f'   ✅ {os.path.basename(fk_md)}（{fk_count} 条外键）')
    print(f'   ✅ {os.path.basename(fk_json)}')
    print()

    # 统计
    total_size = 0
    for f in os.listdir(output_dir):
        fp = os.path.join(output_dir, f)
        if os.path.isfile(fp):
            total_size += os.path.getsize(fp)

    print('=' * 80)
    print('🎉 转换完成！')
    print('=' * 80)
    print(f'   数据库：{len(db_groups)} 个')
    print(f'   表：{len(tables_data)} 张')
    print(f'   外键：{fk_count} 条')
    print(f'   输出文件：{len(databases_info) + 4} 个')
    print(f'   总大小：{total_size / 1024:.1f} KB')
    print(f'   输出目录：{output_dir}')

    wb.close()


if __name__ == '__main__':
    main()
