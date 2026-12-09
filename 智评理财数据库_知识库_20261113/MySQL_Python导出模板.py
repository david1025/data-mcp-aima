#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
联信智评 MySQL 数据导出模板（基于 mydb_module.py）

使用前准备：
1. 确保 mydb_module.py、Param_Data.py、my_log.py 在 Python 路径中
2. 修改 SQL_QUERY 和 OUTPUT_CONFIG 部分
3. 运行：python MySQL_Python导出模板.py

依赖：pymysql, pandas, openpyxl, colorama, tqdm
"""

# === 2026-08-01 统一引导：importlib.util + kb_path ===
import importlib.util
import os as _os, sys as _sys
_THIS_DIR = _os.path.dirname(_os.path.abspath(__file__))
_SCRIPTS_DIR = _os.path.join(_THIS_DIR, 'scripts')
_KB_PATH_FILE = _os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
_sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402
del _SCRIPTS_DIR, _THIS_DIR
# =====================================================================
import os
import argparse
import itertools
from datetime import datetime

import pandas as pd
from tqdm import tqdm

# 用户自定义模块
import mydb_module as mm
import my_log
from Param_Data import DataBaseParam


# ==================== 配置区 ====================

# 数据库 key（参考 MySQL_主档案.md）
DB_NAME = 'lh_dc_wealth_investment'  # 默认基础库

# 要执行的 SQL 查询
SQL_QUERY = """
SELECT 
    product_id,
    product_code,
    product_name,
    raising_type,
    raising_currency,
    is_net_worth_type,
    is_qdii,
    create_date,
    end_date
FROM lh_dc_wealth_product
WHERE deleted = 0
  AND create_date >= '2024-01-01'
ORDER BY create_date DESC
LIMIT 1000;
"""

# 输出配置
OUTPUT_CONFIG = {
    'output_dir': './exports',               # 输出目录
    'file_prefix': '母产品_20260521',        # 文件名前缀
    'save_csv': True,                         # 是否保存 CSV
    'save_excel': True,                       # 是否保存 Excel
    'encoding': 'utf-8-sig',                  # CSV 编码
    'include_timestamp': True,                # 文件名是否包含时间戳
    'max_rows_per_excel': 100000,             # 每个 Excel 最大行数
}

# 日期列处理（参考 mydb_module.Get_DataBase_Data 的 parse_dates）
PARSE_DATES = {
    'create_date': True,    # True=空日期填充为 2099-12-31
    'end_date': False,      # False=保留空值
}


# ==================== 核心函数 ====================

def export_data():
    """主导出流程"""
    # 1. 初始化日志
    logger = my_log.MyLogger(name=f'数据导出_{DB_NAME}_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    try:
        # 2. 连接数据库
        logger.info('=' * 50)
        logger.info(f'开始导出数据 - 数据库：{DB_NAME}')
        logger.info('=' * 50)
        db = mm.CMyDb(dbname=DB_NAME)

        # 3. 读取数据
        df = mm.Get_DataBase_Data(
            database=db,
            sql=SQL_QUERY,
            name=DB_NAME,
            parse_dates=PARSE_DATES,
            use_log=logger
        )

        if df is None or df.empty:
            logger.error('数据为空，请检查 SQL')
            return None

        logger.info(f'数据维度：{df.shape[0]} 行 x {df.shape[1]} 列')

        # 4. 准备输出目录
        output_dir = OUTPUT_CONFIG['output_dir']
        mm.FileCheck(filepath=output_dir)

        # 5. 准备文件名
        prefix = OUTPUT_CONFIG['file_prefix']
        if OUTPUT_CONFIG['include_timestamp']:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            file_base = f'{prefix}_{timestamp}'
        else:
            file_base = prefix

        # 6. 保存为 CSV（使用 mydb_module）
        if OUTPUT_CONFIG['save_csv']:
            csv_path = os.path.join(output_dir, f'{file_base}.csv')
            mm.Save_Csv(
                data=df,
                savefile=output_dir,
                savename=file_base,
                mode='w',
                header=True,
                encoding=OUTPUT_CONFIG['encoding'],
                index=False
            )
            logger.info(f'CSV 已保存：{csv_path}')

        # 7. 保存为 Excel（使用 mydb_module）
        if OUTPUT_CONFIG['save_excel']:
            excel_path = os.path.join(output_dir, f'{file_base}.xlsx')
            mm.Saves_DataFrames_To_Excel(
                savepath=output_dir,
                savename=file_base,
                savedata={
                    DB_NAME: (f'来源：{DB_NAME}\n导出时间：{datetime.now()}', df)
                },
                sheet_name='数据',
                special_date_dict={DB_NAME: list(PARSE_DATES.keys())},
                use_log=logger
            )
            logger.info(f'Excel 已保存：{excel_path}')

        # 6. 关闭数据库
        db.condb.close()
        db.condb = None
        logger.info('数据库连接已关闭')
        logger.info('=' * 50)
        logger.info('导出任务完成！')
        logger.info('=' * 50)

        return df

    except Exception as e:
        logger.error(f'导出失败：{e}')
        import traceback
        logger.error(traceback.format_exc())
        return None


def export_large_table(table_name, year_column=None, year_start=None, year_end=None, db_name=DB_NAME):
    """
    导出大表的模板（支持分块 + 年份分表）

    Args:
        table_name: 表名
        year_column: 年份列名（如 'year_partition'）
        year_start: 起始年份
        year_end: 结束年份
        db_name: 数据库 key
    """
    logger = my_log.MyLogger(name=f'大表导出_{table_name}_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    try:
        db = mm.CMyDb(dbname=db_name)
        output_dir = f'./exports/{table_name}'
        mm.FileCheck(filepath=output_dir)

        # 方式1：年份分表（如 lh_dc_wealth_table_2023）
        if year_column and year_start and year_end:
            logger.info(f'按年份读取：{year_start} - {year_end}')
            save_count = itertools.count(1)
            for year in tqdm(range(year_start, year_end + 1), desc='按年份读取'):
                # 假设年份分表命名规则
                year_table_name = f'{table_name}_{year}'
                sql = f'SELECT * FROM {year_table_name}'
                df_year = mm.Get_DataBase_Data(
                    database=db,
                    sql=sql,
                    name=f'年份_{year}',
                    use_log=logger
                )
                if df_year is not None and not df_year.empty:
                    mm.Save_Multi_Csv(
                        save_count=save_count,
                        save_data=df_year,
                        savefile=output_dir,
                        savename=table_name,
                        encoding='utf-8-sig',
                        index=False,
                        use_log=logger,
                        msg=f'已导出 {year} 年数据 ({len(df_year)} 行)'
                    )

        # 方式2：单表分块读取
        else:
            logger.info(f'单表分块读取：{table_name}')
            # 先获取总行数
            count_sql = f'SELECT COUNT(*) AS cnt FROM {table_name}'
            count_result = db.read_one(count_sql)
            total = count_result['cnt'] if count_result else 0
            logger.info(f'总行数：{total}')

            CHUNK = OUTPUT_CONFIG['max_rows_per_excel']
            save_count = itertools.count(1)

            for offset in tqdm(range(0, total, CHUNK), desc='分块读取'):
                sql = f'SELECT * FROM {table_name} LIMIT {CHUNK} OFFSET {offset}'
                df_chunk = mm.Get_DataBase_Data(
                    database=db,
                    sql=sql,
                    name=f'分块_{offset}',
                    use_log=logger
                )
                if df_chunk is not None and not df_chunk.empty:
                    mm.Save_Multi_Csv(
                        save_count=save_count,
                        save_data=df_chunk,
                        savefile=output_dir,
                        savename=table_name,
                        encoding='utf-8-sig',
                        index=False
                    )

        logger.info('大表导出完成')

    except Exception as e:
        logger.error(f'导出失败：{e}')


def export_with_data_compare():
    """导出 + 对比（用于增量更新检测）"""
    logger = my_log.MyLogger(name='数据导出+对比')
    db = mm.CMyDb(dbname=DB_NAME)

    # 读取新数据
    df_new = mm.Get_DataBase_Data(
        database=db,
        sql=SQL_QUERY,
        name='新数据',
        use_log=logger
    )

    # 读取上次保存的数据（如有）
    save_file = './cache/last_export.pkl'
    if os.path.exists(save_file):
        df_old_list = mm.Load_Value(
            save_file='./cache',
            save_name='last_export',
            save_num=1,
            use_log=logger
        )
        df_old = df_old_list[0]

        # 对比
        diff = mm.DataFrame_Compare(
            data1=df_old,
            data2=df_new,
            keywords=['product_id'],
            output=True,
            use_log=logger
        )
        logger.info(f'差异：{diff}')

    # 保存本次数据
    mm.FileCheck(filepath='./cache')
    mm.Save_Value(
        save_file='./cache',
        save_name='last_export',
        save_list=[df_new],
        save_statement='上次导出的产品数据',
        use_log=logger
    )

    # 导出为 Excel
    mm.Saves_DataFrames_To_Excel(
        savepath='./exports',
        savename='products_with_diff',
        savedata={'新数据': ('', df_new)},
        use_log=logger
    )


# ==================== CLI 入口 ====================

def main():
    global DB_NAME
    parser = argparse.ArgumentParser(description='联信智评 MySQL 数据导出工具')
    parser.add_argument('--db', type=str, default=DB_NAME, help='数据库 key')
    parser.add_argument('--mode', type=str, default='normal',
                        choices=['normal', 'large', 'compare'],
                        help='导出模式：normal=标准, large=大表分块, compare=对比')
    parser.add_argument('--table', type=str, help='大表模式下的表名')
    parser.add_argument('--year-start', type=int, help='起始年份')
    parser.add_argument('--year-end', type=int, help='结束年份')
    args = parser.parse_args()

    DB_NAME = args.db

    if args.mode == 'normal':
        export_data()
    elif args.mode == 'large':
        if not args.table:
            print('❌ 大表模式需要 --table 参数')
            return
        export_large_table(
            table_name=args.table,
            year_start=args.year_start,
            year_end=args.year_end
        )
    elif args.mode == 'compare':
        export_with_data_compare()


if __name__ == '__main__':
    main()
