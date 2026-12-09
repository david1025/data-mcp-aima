#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
benchmark - 数据库性能基准测试脚本

版本: v1.0
创建日期: 2026-07-03
最后更新: 2026-07-03
修订历史:
  v1.0 (2026-07-03): 添加文件头版本号、修订历史、__version__ 变量

对每张表执行：
1. SELECT COUNT(*) 获取行数
2. 检测是否是年份分表
3. 根据行数推荐读取策略

依赖：mydb_module.py（用户已提供）
"""

import os
import sys
import json
import argparse
import warnings
from datetime import datetime
from collections import defaultdict

warnings.filterwarnings('ignore')

# 统一 sys.path 模板
import kb_path  # noqa: E402

__version__ = '1.0.0'

try:
    import mydb_module as mm
except ImportError as e:
    print(f'❌ 无法导入 mydb_module: {e}')
    print('   请确保 mydb_module.py 在 E:\\AI\\knowledge\\ 目录下')
    sys.exit(1)


# ==================== 配置 ====================

# 默认要测试的数据库列表
DEFAULT_DATABASES = [
    'lh_dc_wealth_investment',  # 基础库
    'calculation_metric',         # 计算库
    'spider',                     # 爬虫库
    'lxzp_fund_spider',           # 基金爬虫库
    'trust',                      # 信托库
]

# 推荐策略的阈值
THRESHOLDS = {
    'small': 100000,        # < 10万：全量读取
    'medium': 1000000,      # 10万-100万：分块
    'large': 1000000,       # > 100万：分块+分年份
}

OUTPUT_MD = r'e:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\MySQL_性能基准表.md'
OUTPUT_JSON = r'e:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\MySQL_性能基准表.json'


# ==================== 核心函数 ====================

def get_table_count(db, table_name):
    """获取表的行数"""
    try:
        sql = f'SELECT COUNT(*) AS cnt FROM `{table_name}`'
        result = db.read_one(sql)
        if result:
            return result.get('cnt', 0)
    except Exception as e:
        return None
    return 0


def is_year_partitioned_table(table_name):
    """检测是否是年份分表"""
    return '_年份分表' in table_name or '年份分表' in table_name


def recommend_strategy(row_count, is_year_part):
    """根据行数推荐读取策略"""
    if row_count is None:
        return '⚠️ 无法访问（需检查DB连接）'
    if is_year_part:
        return '按年读取（UNION或多次查询）'
    if row_count < THRESHOLDS['small']:
        return '✅ 全量读取'
    elif row_count < THRESHOLDS['medium']:
        return '⚡ 分块读取（10万/块）'
    else:
        return '🔥 分块 + 考虑分年份'


def load_tables_from_dict():
    """从已生成的字典中加载所有表名"""
    dict_dir = r'e:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\数据库字典'
    db_tables = defaultdict(list)

    if not os.path.exists(dict_dir):
        return db_tables

    for f in os.listdir(dict_dir):
        if f.endswith('_字典.md') and not f.startswith(('README_', '字典_')):
            # 提取数据库名（去掉"_字典.md"）
            db_name = f.replace('_字典.md', '')

            with open(os.path.join(dict_dir, f), 'r', encoding='utf-8') as fp:
                content = fp.read()
                # 提取表名（**表名**：`xxx` 模式）
                import re
                for m in re.finditer(r'\*\*表名\*\*：`([a-z_][a-z0-9_]*)`', content):
                    table_name = m.group(1)
                    if table_name not in db_tables[db_name]:
                        db_tables[db_name].append(table_name)

    return db_tables


def benchmark_database(db_name, table_names):
    """对单个数据库的所有表进行基准测试"""
    results = []
    print(f'\n📊 测试数据库：{db_name}')
    print(f'   表数量：{len(table_names)}')

    try:
        db = mm.CMyDb(dbname=db_name)
    except Exception as e:
        print(f'   ❌ 连接失败：{e}')
        return [{'db': db_name, 'table': t, 'count': None, 'error': str(e)} for t in table_names]

    for table_name in table_names:
        count = get_table_count(db, table_name)
        is_year = is_year_partitioned_table(table_name)
        strategy = recommend_strategy(count, is_year)

        result = {
            'db': db_name,
            'table': table_name,
            'count': count,
            'is_year_partitioned': is_year,
            'strategy': strategy
        }
        results.append(result)

        count_str = f'{count:,}' if count is not None else 'N/A'
        print(f'   {table_name}: {count_str} 行 → {strategy}')

    # 关闭连接
    try:
        db.condb.close()
    except:
        pass

    return results


def generate_markdown_report(all_results, db_tables):
    """生成 Markdown 格式的性能基准表"""
    md_lines = []
    md_lines.append('# 联信智评数据库 - 性能基准表')
    md_lines.append('')
    md_lines.append(f'> 自动生成于 {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    md_lines.append('')
    md_lines.append('## 📊 基准说明')
    md_lines.append('')
    md_lines.append('| 维度 | 说明 |')
    md_lines.append('|------|------|')
    md_lines.append('| 采样方法 | `SELECT COUNT(*) FROM table_name` |')
    md_lines.append('| 推荐策略 | 基于行数自动推荐 |')
    md_lines.append('| 阈值（小） | < 10万行 |')
    md_lines.append('| 阈值（中） | 10万 - 100万行 |')
    md_lines.append('| 阈值（大） | > 100万行 |')
    md_lines.append('| 年份分表 | 自动识别（表名含"年份分表"） |')
    md_lines.append('')
    md_lines.append('## 🎯 读取策略速查')
    md_lines.append('')
    md_lines.append('| 行数 | 推荐策略 | 备注 |')
    md_lines.append('|------|---------|------|')
    md_lines.append(f'| < {THRESHOLDS["small"]:,} | ✅ 全量读取 | 直接 Get_DataBase_Data |')
    md_lines.append(f'| {THRESHOLDS["small"]:,} - {THRESHOLDS["medium"]:,} | ⚡ 分块读取 | 10万/块，用 Save_Multi_Csv |')
    md_lines.append(f'| > {THRESHOLDS["medium"]:,} | 🔥 分块 + 考虑分年份 | 调用方指定年份范围 |')
    md_lines.append('| 年份分表 | 按年读取 | `SELECT * FROM table_2024` |')
    md_lines.append('')

    # 汇总统计
    md_lines.append('## 📈 各数据库汇总')
    md_lines.append('')

    by_db = defaultdict(list)
    for r in all_results:
        by_db[r['db']].append(r)

    md_lines.append('| 数据库 | 表数 | 总行数（可访问） | 大表 | 中表 | 小表 |')
    md_lines.append('|--------|------|----------------|------|------|------|')
    for db_name, db_results in by_db.items():
        total = len(db_results)
        accessible = [r for r in db_results if r['count'] is not None]
        total_rows = sum(r['count'] for r in accessible)
        large = sum(1 for r in accessible if r['count'] and r['count'] >= THRESHOLDS['medium'])
        medium = sum(1 for r in accessible if r['count'] and THRESHOLDS['small'] <= r['count'] < THRESHOLDS['medium'])
        small = sum(1 for r in accessible if r['count'] and r['count'] < THRESHOLDS['small'])
        md_lines.append(f'| {db_name} | {total} | {total_rows:,} | {large} | {medium} | {small} |')
    md_lines.append('')

    # 详细数据
    md_lines.append('## 📋 详细数据')
    md_lines.append('')

    for db_name, db_results in by_db.items():
        md_lines.append(f'### {db_name}')
        md_lines.append('')
        md_lines.append('| 表名 | 行数 | 年份分表 | 读取策略 |')
        md_lines.append('|------|------|----------|----------|')

        # 按行数排序（降序）
        sorted_results = sorted(db_results, key=lambda x: (x['count'] is None, -(x['count'] or 0)))

        for r in sorted_results:
            count_str = f'{r["count"]:,}' if r['count'] is not None else '⚠️ 无法访问'
            is_year = '✅' if r['is_year_partitioned'] else '❌'
            md_lines.append(f'| `{r["table"]}` | {count_str} | {is_year} | {r["strategy"]} |')

        md_lines.append('')

    # 年份分表单独列表
    year_tables = [r for r in all_results if r['is_year_partitioned']]
    if year_tables:
        md_lines.append('## 📅 年份分表清单（需按年读取）')
        md_lines.append('')
        md_lines.append('| 数据库 | 表名 | 行数 |')
        md_lines.append('|--------|------|------|')
        for r in year_tables:
            count_str = f'{r["count"]:,}' if r['count'] is not None else 'N/A'
            md_lines.append(f'| {r["db"]} | `{r["table"]}` | {count_str} |')
        md_lines.append('')

    # AI 使用提示
    md_lines.append('## 🤖 AI 使用提示')
    md_lines.append('')
    md_lines.append('当用户要求导出某张表时：')
    md_lines.append('')
    md_lines.append('1. **先查本表**看推荐策略')
    md_lines.append('2. **根据策略**选择对应的 mydb_module 函数：')
    md_lines.append('   - 全量：`Get_DataBase_Data`')
    md_lines.append('   - 分块：`read_data` + `Save_Multi_Csv`')
    md_lines.append('   - 年份分表：循环 `Get_DataBase_Data` 多次')
    md_lines.append('3. **处理特殊字段**：')
    md_lines.append('   - 参考 [MySQL_数据类型映射参考.md](MySQL_数据类型映射参考.md)')
    md_lines.append('   - 注意 2099-12-31 特殊值')
    md_lines.append('4. **业务查询**参考 [MySQL_业务数据表.md](MySQL_业务数据表.md)')

    # 写入文件
    with open(OUTPUT_MD, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md_lines))

    return OUTPUT_MD


def main():
    parser = argparse.ArgumentParser(description='数据库性能基准测试')
    parser.add_argument('--db', type=str, help='指定单个数据库（默认测试所有）')
    parser.add_argument('--placeholder', action='store_true', help='仅生成占位文件，不连接数据库')
    args = parser.parse_args()

    print('=' * 80)
    print('联信智评数据库 - 性能基准测试')
    print('=' * 80)

    # 加载所有表
    print('\n📂 加载表清单...')
    db_tables = load_tables_from_dict()
    if not db_tables:
        print('❌ 无法加载表清单，请先运行 excel_to_knowledge.py')
        sys.exit(1)
    total_tables = sum(len(tables) for tables in db_tables.values())
    print(f'   共 {len(db_tables)} 个数据库，{total_tables} 张表')

    if args.placeholder:
        print('\n⚠️ 占位模式：不连接数据库，生成占位报告')
        # 生成所有表都是"无法访问"的占位报告
        all_results = []
        for db_name, tables in db_tables.items():
            for t in tables:
                all_results.append({
                    'db': db_name,
                    'table': t,
                    'count': None,
                    'is_year_partitioned': is_year_partitioned_table(t),
                    'strategy': '⚠️ 无法访问（占位模式）'
                })
        output_file = generate_markdown_report(all_results, db_tables)
        print(f'\n✅ 占位报告已生成：{output_file}')
        return

    # 实际测试
    if args.db:
        # 只测试单个数据库
        if args.db in db_tables:
            dbs_to_test = {args.db: db_tables[args.db]}
        else:
            print(f'❌ 数据库 {args.db} 不在表清单中')
            sys.exit(1)
    else:
        # 测试所有数据库
        dbs_to_test = db_tables

    all_results = []
    for db_name, tables in dbs_to_test.items():
        try:
            results = benchmark_database(db_name, tables)
            all_results.extend(results)
        except Exception as e:
            print(f'❌ 测试 {db_name} 失败：{e}')

    # 生成报告
    if all_results:
        output_file = generate_markdown_report(all_results, db_tables)
        print(f'\n✅ 性能基准报告已生成：{output_file}')

        # 统计
        accessible = [r for r in all_results if r['count'] is not None]
        inaccessible = [r for r in all_results if r['count'] is None]
        print(f'\n📊 统计：')
        print(f'   总表数：{len(all_results)}')
        print(f'   可访问：{len(accessible)}')
        print(f'   不可访问：{len(inaccessible)}')

        # 保存 JSON
        with open(OUTPUT_JSON, 'w', encoding='utf-8') as f:
            json.dump(all_results, f, ensure_ascii=False, indent=2)
        print(f'   JSON：{OUTPUT_JSON}')


if __name__ == '__main__':
    main()
