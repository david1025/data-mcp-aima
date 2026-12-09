# -*- coding: utf-8 -*-
"""
calculator_runner - 净值指标补充计算：线下计算执行模块

职责：
  1. 将 scripts/index_calculate 目录加入 sys.path，加载 Index_Calculator_module。
  2. 接收子产品 ID（product_id / sub_id），实例化 IndexCalculator 并调用
     对应的 Create_* 方法生成「结果B」（各指标计算表 DataFrame）。
  3. 支持一次处理多个产品 ID，并按需只计算结果A中出现的指标族（表级懒加载）。

结果B结构约定（与 scripts/index_calculate/Create_Table_module.py 一致）：
  每个计算表 DataFrame 列名形如：
    ['product_id', 'calculate_date',
     '{period}_{base}', '{period}_{base}_benchmark_lower',
     '{period}_{base}_benchmark_upper',
     '{period}_{base}_below_benchmark_lower',
     '{period}_{base}_benchmark_lower_deviation',
     '{period}_{base}_benchmark_upper_deviation',
     'valid', 'create_time', 'update_time']
  其中 period ∈ {seven_day, month, quarter, half, one_year, two_year,
                three_year, this_quarter, this_year, establishment}
  部分方法返回 tuple（按周期分表1/2/3），本模块统一合并为单表。
"""

import importlib.util
import os
import sys
import traceback
from typing import Dict, List, Optional

import pandas as pd

# ============================================================
# 路径：定位 scripts/index_calculate 目录
# ============================================================
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS_DIR = os.path.dirname(_THIS_DIR)  # scripts/
INDEX_CALCULATE_DIR = os.path.join(_SCRIPTS_DIR, 'index_calculate')


class _DirModuleFinder:
    """按文件路径解析 index_calculate 目录下的模块（替代 sys.path.insert 注入该目录）

    index_calculate 为扁平目录，模块间以裸名相互 import（如
    Index_Calculator_module 内 `import DataBase_Info_module`），必须让该目录参与
    顶层模块解析。本 Finder 置于 sys.meta_path 首位（保持原目录优先级），
    等价于原 `sys.path.insert(0, INDEX_CALCULATE_DIR)`，但不写入 sys.path。
    """

    def __init__(self, directory):
        self._directory = directory

    def find_spec(self, fullname, path=None, target=None):
        if '.' in fullname:
            return None
        candidate = os.path.join(self._directory, f'{fullname}.py')
        if os.path.isfile(candidate):
            return importlib.util.spec_from_file_location(fullname, candidate)
        return None


_INDEX_CALC_FINDER = _DirModuleFinder(INDEX_CALCULATE_DIR)


def ensure_index_calculate_path() -> None:
    """确保 scripts/index_calculate 目录参与模块解析（等价原 sys.path 注入）

    同时关闭「业务表白名单运行时护栏」（规范 48）：指标计算引擎读取的是录入库源表
    （``lc_product*`` / ``bs_*`` / ``app_lc_product`` / ``sys_dict_data`` 等），
    不在《MySQL_表清单》业务字典范围内，属既定合法链路。
    该开关仅在进程内生效，且会打印一次提示以便留痕。
    """
    if not any(f is _INDEX_CALC_FINDER for f in sys.meta_path):
        sys.meta_path.insert(0, _INDEX_CALC_FINDER)
    try:
        from table_whitelist import set_enforcement, is_enforcement_enabled
        if is_enforcement_enabled():
            set_enforcement(
                False,
                reason='指标计算引擎源表（lc_product*/bs_*/app_lc_product 等）非业务字典表',
            )
            print('[table_whitelist] 已为指标计算引擎关闭表白名单护栏（引擎源表不在业务字典内）')
    except Exception:
        pass  # 白名单模块不可用时不阻塞引擎加载


def _get_index_calculator_module():
    """加载 Index_Calculator_module（延迟加载）"""
    ensure_index_calculate_path()
    try:
        import Index_Calculator_module  # noqa: F401
        return Index_Calculator_module
    except Exception as e:
        raise RuntimeError(
            '加载 Index_Calculator_module 失败，请确认：\n'
            '  1) 环境变量 LH_DC_WEALTH_INVESTMENT_PASSWORD 已设置\n'
            '  2) 环境变量 LH_DC_TRUST_PASSWORD 已设置\n'
            '  3) scripts/index_calculate 目录完整\n'
            f'错误信息: {e}'
        )


# ============================================================
# 计算表 -> IndexCalculator 方法名 注册表
# ============================================================
# 结果A中出现的指标族映射到 IndexCalculator 的 Create_* 方法。
# 部分方法返回 tuple（按周期分表1/2/3），统一由 _merge_tuple_tables 合并。
CALC_TABLE_METHODS = {
    'accumulated_return_table': 'Create_Accumulated_Return_Table',
    'annualized_simple_return_table': 'Create_Annualized_Simple_Return_Table',
    'annualized_compound_return_table': 'Create_Annualized_Compound_Return_Table',
    'max_drawdown_table': 'Create_Max_Drawdown_Table',
    'volatility_seven_day_basis_table': 'Create_Volatility_Seven_Day_Basis_Table',
    'downward_volatility_seven_day_basis_table': 'Create_Downward_Volatility_Seven_Day_Basis_Table',
    'skewness_seven_day_basis_table': 'Create_Skewness_Seven_Day_Basis_Table',
    'kurtosis_seven_day_basis_table': 'Create_Kurtosis_Seven_Day_Basis_Table',
    'sharpe_seven_day_basis_table': 'Create_Sharpe_Seven_Day_Basis_Table',
    'sortino_seven_day_basis_table': 'Create_Sortino_Seven_Day_Basis_Table',
    'calmar_seven_day_basis_table': 'Create_Calmar_Seven_Day_Basis_Table',
    'beta_seven_day_basis_table': 'Create_Beta_Seven_Day_Basis_Table',
    'jensen_seven_day_basis_table': 'Create_Jensen_Seven_Day_Basis_Table',
    'tracking_error_seven_day_basis_table': 'Create_Tracking_Error_Seven_Day_Basis_Table',
    'information_ratio_seven_day_basis_table': 'Create_Information_Ratio_Seven_Day_Basis_Table',
    'excess_return_seven_day_basis_table': 'Create_Excess_Return_Seven_Day_Basis_Table',
    'net_value_under_one_ratio_table': 'Create_Net_Value_Under_One_Ratio_Table',
}

# 方法返回 tuple 的计算表（按周期分表，需合并）
TUPLE_RESULT_TABLES = {
    'skewness_seven_day_basis_table', 'kurtosis_seven_day_basis_table',
    'calmar_seven_day_basis_table', 'beta_seven_day_basis_table',
    'jensen_seven_day_basis_table', 'tracking_error_seven_day_basis_table',
    'information_ratio_seven_day_basis_table',
}


def _merge_tuple_tables(result, table_name: str) -> Optional[pd.DataFrame]:
    """将返回 tuple 的计算结果合并为单表（按列去重，保留首个 calculate_date）"""
    if result is None:
        return None
    if isinstance(result, pd.DataFrame):
        return result
    if isinstance(result, (tuple, list)):
        frames = [r for r in result if isinstance(r, pd.DataFrame) and not r.empty]
        if not frames:
            return None
        merged = pd.concat(frames, axis=1)
        # 去重重复列（如多个 calculate_date），保留第一个
        seen = set()
        cols = []
        for c in merged.columns:
            if c not in seen:
                seen.add(c)
                cols.append(c)
        return merged.loc[:, cols]
    return None


def run_calculation(
    product_id: str,
    table_names: List[str],
    show: bool = False,
) -> Dict[str, Optional[pd.DataFrame]]:
    """对单个子产品 ID 执行线下指标计算

    Args:
        product_id: 子产品 ID（sub_id / sub_product_id）
        table_names: 需要计算的表名列表（CALC_TABLE_METHODS 的 key）
        show: 是否显示 IndexCalculator 计算过程，默认 False

    Returns:
        {表名: DataFrame}，计算失败的表为 None（调用方通过日志记录）
    """
    module = _get_index_calculator_module()
    calculator = module.IndexCalculator(product_id=product_id, show=show)
    results: Dict[str, Optional[pd.DataFrame]] = {}
    for table_name in table_names:
        method_name = CALC_TABLE_METHODS.get(table_name)
        if method_name is None:
            results[table_name] = None
            continue
        try:
            method = getattr(calculator, method_name)
            raw = method()
            results[table_name] = _merge_tuple_tables(raw, table_name)
        except Exception as e:
            results[table_name] = None
            if show:
                traceback.print_exc()
            else:
                print(f'    [计算失败] 表={table_name}, 产品={product_id}: {str(e)[:120]}')
    return results


def run_calculation_batch(
    product_ids: List[str],
    table_names: List[str],
    show: bool = False,
) -> Dict[str, Dict[str, Optional[pd.DataFrame]]]:
    """批量对多个子产品 ID 执行线下指标计算

    Args:
        product_ids: 子产品 ID 列表
        table_names: 需要计算的表名列表
        show: 是否显示计算过程

    Returns:
        {product_id: {表名: DataFrame}}
    """
    results = {}
    for pid in product_ids:
        try:
            results[pid] = run_calculation(pid, table_names, show=show)
        except Exception as e:
            results[pid] = {}
            traceback.print_exc()
    return results


def collect_all_b_fields(result_b: Dict[str, Dict[str, Optional[pd.DataFrame]]]) -> Dict[str, List[str]]:
    """从全部计算结果收集各表的字段名（供字段映射使用）

    Args:
        result_b: {product_id: {表名: DataFrame}}

    Returns:
        {表名: [字段名列表]}（字段名并集）
    """
    field_sets: Dict[str, List[str]] = {}
    for pid, tables in result_b.items():
        for tname, df in tables.items():
            if df is not None and not df.empty:
                field_sets.setdefault(tname, [])
                for col in df.columns:
                    if col not in field_sets[tname]:
                        field_sets[tname].append(col)
    return field_sets
