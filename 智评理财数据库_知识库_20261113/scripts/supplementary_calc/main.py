# -*- coding: utf-8 -*-
"""
main - 净值指标补充计算业务主题：命令行主入口

用法示例：
    # 1) 只做线下计算 + 字段匹配（默认，生成匹配结果Excel供人工核对）
    python main.py --result-a <结果A.xlsx> --product-ids "id1,id2,id3" \
                   --output-dir ./输出目录

    # 2) 从文本/Excel 文件读取子产品ID列表
    python main.py --result-a <结果A.xlsx> --product-list ids.xlsx \
                   --output-dir ./输出目录

    # 3) 计算 + 匹配 + 用户确认后执行数据替换（仅替换差异项）
    python main.py --result-a <结果A.xlsx> --product-ids "id1" \
                   --output-dir ./输出目录 --apply

    # 4) 计算 + 匹配 + 替换全部匹配项（含一致项，谨慎使用）
    python main.py --result-a <结果A.xlsx> --product-list ids.txt \
                   --output-dir ./输出目录 --apply --replace-all
"""

import argparse
import importlib.util
import os
import sys
from datetime import datetime

# 统一引导：本目录模块按文件路径解析（替代 sys.path.insert 注入本目录），
# 同时支持「直接 python main.py 运行」与「包内导入」两种方式
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))


class _DirModuleFinder:
    """按文件路径解析指定目录下的顶层模块（不写入 sys.path）"""

    def __init__(self, directory):
        self._directory = directory

    def find_spec(self, fullname, path=None, target=None):
        if '.' in fullname:
            return None
        candidate = os.path.join(self._directory, f'{fullname}.py')
        if os.path.isfile(candidate):
            return importlib.util.spec_from_file_location(fullname, candidate)
        return None


if not any(isinstance(f, _DirModuleFinder) and f._directory == _THIS_DIR
           for f in sys.meta_path):
    sys.meta_path.insert(0, _DirModuleFinder(_THIS_DIR))

import pandas as pd  # noqa: E402

from calculator_runner import CALC_TABLE_METHODS, run_calculation_batch  # noqa: E402
from field_mapping import build_b_to_a_mapping, parse_a_column  # noqa: E402
from match_engine import (  # noqa: E402
    load_result_a,
    build_match_frame,
    save_match_excel,
    identify_metric_columns,
)
from replace_engine import apply_replacements, extract_sub_products_excel  # noqa: E402


def detect_needed_tables(a_columns) -> list:
    """根据结果A列名自动识别需要计算的指标表"""
    needed = set()
    for col in a_columns:
        pattern = parse_a_column(str(col))
        if pattern.suffix_type in ('value', 'benchmark_value', 'below', 'deviation'):
            for base in pattern.base_candidates:
                table = f'{base}_table'
                if table in CALC_TABLE_METHODS:
                    needed.add(table)
    # 收益率表：单利/复利都算（替换时按产品类型选择）
    if 'annualized_simple_return_table' in needed or 'annualized_compound_return_table' in needed:
        needed.add('annualized_simple_return_table')
        needed.add('annualized_compound_return_table')
    return sorted(needed)


def parse_product_ids(product_ids: str, product_list: str) -> list:
    """解析子产品ID：支持逗号/换行分隔的字符串，或 txt/csv/xlsx 文件"""
    ids = []
    if product_ids:
        for part in product_ids.replace('，', ',').split(','):
            part = part.strip()
            if part:
                ids.append(part)
    if product_list:
        if not os.path.exists(product_list):
            raise FileNotFoundError(f'产品ID列表文件不存在: {product_list}')
        ext = os.path.splitext(product_list)[1].lower()
        if ext in ('.xlsx', '.xls'):
            df = pd.read_excel(product_list)
            col = df.columns[0]
            ids.extend(str(v).strip() for v in df[col].dropna() if str(v).strip())
        else:
            with open(product_list, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        ids.append(line)
    # 去重保序
    seen = set()
    return [i for i in ids if not (i in seen or seen.add(i))]


def run_supplementary_calculation(
    result_a_path: str,
    product_ids: list,
    output_dir: str,
    apply: bool = False,
    replace_all: bool = False,
    show: bool = False,
    logger=None,
) -> dict:
    """净值指标补充计算完整流程编排

    Returns:
        {
          'result_a_df': 结果A DataFrame,
          'needed_tables': 计算表清单,
          'result_b': 线下计算结果,
          'match_df': 匹配明细,
          'match_excel': 匹配结果Excel路径,
          'corrected_file': 修正后结果A路径（apply=True 时）,
          'audit_md': 审计日志MD路径（apply=True 时）,
          'audit_csv': 审计日志CSV路径（apply=True 时）,
          'verify_file': 指定子产品单独结果（核验Excel）路径,
        }
    """
    def _log(msg):
        if logger:
            logger.info(msg)
        else:
            print(msg)

    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    os.makedirs(output_dir, exist_ok=True)

    # Step 1: 读取结果A
    _log(f'[1/6] 读取结果A: {result_a_path}')
    result_a_df, sheet_name = load_result_a(result_a_path)
    _log(f'      结果A 共 {len(result_a_df)} 行，Sheet: {sheet_name}')

    # Step 2: 识别需要的计算表
    metric_cols = identify_metric_columns(result_a_df)
    needed_tables = detect_needed_tables(metric_cols)
    _log(f'[2/6] 需要的计算表: {needed_tables}')

    # Step 3: 线下计算（结果B）
    _log(f'[3/6] 对 {len(product_ids)} 个子产品执行线下指标计算...')
    result_b = run_calculation_batch(product_ids, needed_tables, show=show)
    success = sum(1 for v in result_b.values() if v)
    _log(f'      计算完成，成功 {success}/{len(product_ids)}')

    # Step 4: 字段匹配 + 导出匹配Excel
    _log('[4/6] 构建字段匹配明细...')
    match_df = build_match_frame(result_a_df, result_b, product_ids)
    match_excel = save_match_excel(match_df, output_dir, timestamp, product_ids)
    _log(f'      匹配结果Excel: {match_excel}')

    result = {
        'result_a_df': result_a_df,
        'needed_tables': needed_tables,
        'result_b': result_b,
        'match_df': match_df,
        'match_excel': match_excel,
        'timestamp': timestamp,
    }

    # Step 5: 数据替换（用户确认后）
    if apply:
        _log('[5/6] 执行数据替换...')
        if not replace_all:
            # 仅替换差异项（是否一致=False 且已匹配）
            confirmed = match_df[
                (match_df['结果B字段名'].notna())
                & (~match_df['是否一致'].fillna(False).astype(bool))
            ].copy()
        else:
            confirmed = match_df[match_df['结果B字段名'].notna()].copy()
        _log(f'      确认替换 {len(confirmed)} 个字段')
        corrected_file, audit_md, audit_csv = apply_replacements(
            result_a_path, confirmed, output_dir, timestamp,
        )
        result['confirmed_df'] = confirmed
        result['corrected_file'] = corrected_file
        result['audit_md'] = audit_md
        result['audit_csv'] = audit_csv
        _log(f'      修正文件: {corrected_file}')
        _log(f'      审计日志: {audit_md}')
        _log(f'      审计CSV: {audit_csv}')

    # Step 6: 抽取指定子产品单独结果（核验文件）
    # 已替换时基于修正后结果A（核验回填后的正确性），否则基于原始结果A
    _log('[6/6] 抽取指定子产品单独结果（核验用）...')
    verify_src = result.get('corrected_file', result_a_path)
    verify_file = extract_sub_products_excel(verify_src, product_ids, output_dir, timestamp)
    result['verify_file'] = verify_file
    _log(f'      指定子产品核验Excel: {verify_file}')

    return result


def main():
    parser = argparse.ArgumentParser(description='净值指标补充计算业务主题')
    parser.add_argument('--result-a', required=True, help='系统导出结果A Excel 文件路径')
    parser.add_argument('--product-ids', default='', help='子产品ID列表，逗号分隔')
    parser.add_argument('--product-list', default='', help='子产品ID列表文件（txt/csv/xlsx）')
    parser.add_argument('--output-dir', default='', help='输出目录（默认与结果A同目录）')
    parser.add_argument('--apply', action='store_true', help='执行数据替换（默认仅匹配）')
    parser.add_argument('--replace-all', action='store_true', help='替换全部匹配项（默认仅替换差异项）')
    parser.add_argument('--show', action='store_true', help='显示 IndexCalculator 计算过程')
    args = parser.parse_args()

    product_ids = parse_product_ids(args.product_ids, args.product_list)
    if not product_ids:
        parser.error('请通过 --product-ids 或 --product-list 提供至少一个子产品ID')

    output_dir = args.output_dir or os.path.dirname(os.path.abspath(args.result_a))
    run_supplementary_calculation(
        result_a_path=args.result_a,
        product_ids=product_ids,
        output_dir=output_dir,
        apply=args.apply,
        replace_all=args.replace_all,
        show=args.show,
    )


if __name__ == '__main__':
    main()
