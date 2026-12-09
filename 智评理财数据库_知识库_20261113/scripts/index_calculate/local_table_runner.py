# -*- coding: utf-8 -*-
"""步骤六（表运行器）：在某个版本目录内，定向复现 5 张指标表（含业绩比较基准列）并 pickle 落盘。

必须放在「版本目录」内运行（模块之间是同目录相对导入）。

为什么定向复现而不是直接调用 Create_Table_module.Main_Mode：
  Main_Mode 会计算全部约 30 张表，且在 max_drawdown_benchmark_middle 步骤抛
  TypeError、在保存「表架构.xlsx」时对 None 崩溃（两版均存在），无法直接复用。
  这里只复现本流程在范围内的 5 张表所需的链路（产品链 + 业绩比较基准链）。

两版接线不同（自动识别）：
  2026_1：Interpolate_Net_Value_Daily_Growth_module（融合）+ Daily_Growth_Benchmark_module
          + Interpolate_Net_Value_Benchmark_module
  2024_2：Daily_Growth_module + Interpolate_Value_module
          + Accumulated_Return_Benchmark_module.Calculate_Daily_Growth_Accumulated_Return_Benchmark
          + Interpolate_Value_Benchmark_module

用法（cwd = 版本目录）：
  py -3.11 table_runner.py --version old|new --units <units.json> --out <pkl目录> [--only <sub_id>]

产出：<out>/__tables__<sub_id>__<version>.pkl
      dict: {'table:<tag>': DataFrame, 'bench:<name>': DataFrame/Series, '__meta__': Series}
"""

import argparse
import importlib
import importlib.machinery
import importlib.util
import json
import os
import sys
import traceback

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


# ===== 统一引导（受限目录解析器，2026-09-17）=====
# 背景：本脚本由流程复制进各「版本目录」独立运行；指标计算模块之间使用**同目录绝对导入**
#       （如 `import mydb_module` / `import DataBase_Info_module`），故本目录需可被「按名」解析。
# 原实现：顶层 `sys.path.insert(0, HERE)` —— 把本目录**永久**置于全局搜索路径最前，存在：
#       ① 同名模块劫持（index_calculate/mydb_module.py 与 scripts/mydb_module.py 同名）；
#       ② 被别的模块 import 时同样生效（调用即污染）；③ 无配对移除、顺序敏感。
# 现实现：用 sys.meta_path 解析器**按需**解析本目录内的顶层模块名，完全不修改 sys.path；
#       解析器插在 PathFinder 之前、内置/冻结模块之后 —— 同名时本目录仍优先（与原语义一致），
#       但不会遮蔽内置模块，也不影响调用方进程。见 scripts/README.md「统一引导规范」。
class _LocalDirFinder:
    """仅从指定目录按名解析顶层模块的导入器（不修改 sys.path）"""

    def __init__(self, directory):
        self.directory = directory

    def find_spec(self, fullname, path=None, target=None):
        if '.' in fullname:  # 只处理顶层模块名
            return None
        file_path = os.path.join(self.directory, fullname + '.py')
        if os.path.isfile(file_path):
            return importlib.util.spec_from_file_location(fullname, file_path)
        return None


def _install_local_dir(directory):
    """安装受限目录解析器（幂等；置于 PathFinder 之前以保持"本目录优先"语义）"""
    if any(isinstance(f, _LocalDirFinder) and f.directory == directory for f in sys.meta_path):
        return
    for index, finder in enumerate(sys.meta_path):
        # 注：sys.meta_path 中的 PathFinder 是**类对象**（非实例），须同时判断标识与名称
        if (finder is importlib.machinery.PathFinder
                or isinstance(finder, importlib.machinery.PathFinder)
                or getattr(finder, '__name__', '') == 'PathFinder'):
            sys.meta_path.insert(index, _LocalDirFinder(directory))
            return
    sys.meta_path.append(_LocalDirFinder(directory))


_install_local_dir(HERE)

TABLE_TAGS = ['accumulated_return_table', 'annualized_simple_return_table',
              'annualized_compound_return_table', 'max_drawdown_table',
              'volatility_seven_day_basis_table', 'sharpe_seven_day_basis_table']

META_METHODS = ('Get_Investment_Type', 'Get_Product_Code', 'Get_Product_Start_Date',
                'Get_Sub_Product_Start_Date', 'Get_Sub_Product_End_Date', 'Get_Has_Net_Value')


def meta_of(info):
    out = {}
    if info is None:
        return out
    for name in META_METHODS:
        f = getattr(info, name, None)
        if callable(f):
            try:
                out[name] = str(f())
            except Exception as exc:  # noqa: BLE001
                out[name] = f'ERR:{type(exc).__name__}'
    out['is_first_sub_product'] = str(getattr(info, 'is_first_sub_product', None))
    return out


def is_new_style():
    try:
        importlib.import_module('Interpolate_Net_Value_Daily_Growth_module')
        return True
    except Exception:  # noqa: BLE001
        return False


def build(pid, errs, new_style):
    """返回 {变量名: 对象}；单步失败记入 errs 并置 None，下游自行跳过。"""

    def call(label, modname, funcname, need_ok=True, **kw):
        if need_ok and any(v is None for v in kw.values()):
            errs.append((label, 'SKIP(上游为空)'))
            return None
        try:
            fn = getattr(importlib.import_module(modname), funcname)
        except Exception as exc:  # noqa: BLE001
            errs.append((label, f'IMPORT {type(exc).__name__}: {exc}'))
            return None
        try:
            return fn(**kw)
        except Exception as exc:  # noqa: BLE001
            errs.append((label, f'{type(exc).__name__}: {exc}'))
            return None

    v = {}
    v['db_info'] = call('db_info', 'DataBase_Info_module', 'DataBaseInfo', need_ok=False,
                        product_id=pid)
    v['combined_net_value'] = call('combined_net_value', 'Combined_Net_Value_module',
                                   'Get_Combined_Value', db_info=v['db_info'])

    if new_style:
        pair = call('interpolate_net_value+daily_growth', 'Interpolate_Net_Value_Daily_Growth_module',
                    'Calculate_Interpolate_Net_Value_Daily_Growth',
                    db_info=v['db_info'], combined_net_value=v['combined_net_value'])
        if isinstance(pair, (tuple, list)) and len(pair) == 2:
            v['interpolate_net_value'], v['daily_growth'] = pair
        else:
            v['interpolate_net_value'] = v['daily_growth'] = None
        v['daily_growth_benchmark'] = call(
            'daily_growth_benchmark', 'Daily_Growth_Benchmark_module',
            'Calculate_Daily_Growth_Benchmark', db_info=v['db_info'])
        v['accumulated_return_benchmark'] = call(
            'accumulated_return_benchmark', 'Accumulated_Return_Benchmark_module',
            'Calculate_Accumulated_Return_Benchmark',
            daily_growth_benchmark=v['daily_growth_benchmark'])
        v['interpolate_net_value_benchmark'] = call(
            'interpolate_net_value_benchmark', 'Interpolate_Net_Value_Benchmark_module',
            'Calculate_Interpolate_Net_Value_Benchmark',
            accumulated_return_benchmark=v['accumulated_return_benchmark'])
        v['accumulated_net_ratio'] = call(
            'accumulated_net_ratio', 'Accumulated_Net_Ratio_module',
            'Calculate_Accumulate_Net_Ratio',
            db_info=v['db_info'], interpolate_net_value=v['interpolate_net_value'])
        v['max_drawdown'] = call(
            'max_drawdown', 'Max_Drawdown_module', 'Calculate_Max_Drawdown',
            db_info=v['db_info'], combined_net_value=v['combined_net_value'],
            interpolate_net_value=v['interpolate_net_value'])
        v['max_drawdown_benchmark'] = call(
            'max_drawdown_benchmark', 'Max_Drawdown_Benchmark_module',
            'Calculate_Max_Drawdown_Benchmark',
            db_info=v['db_info'], interpolate_value_benchmark=v['interpolate_net_value_benchmark'])
    else:
        v['daily_growth'] = call('daily_growth', 'Daily_Growth_module', 'Calculate_Daily_Growth',
                                 db_info=v['db_info'], combined_net_value=v['combined_net_value'])
        pair = call('daily_growth_benchmark+accumulated_return_benchmark',
                    'Accumulated_Return_Benchmark_module',
                    'Calculate_Daily_Growth_Accumulated_Return_Benchmark', db_info=v['db_info'])
        if isinstance(pair, (tuple, list)) and len(pair) == 2:
            v['daily_growth_benchmark'], v['accumulated_return_benchmark'] = pair
        else:
            v['daily_growth_benchmark'] = v['accumulated_return_benchmark'] = None
        v['interpolate_value'] = call(
            'interpolate_value', 'Interpolate_Value_module', 'Get_Interpolate_Net_Value',
            db_info=v['db_info'], combined_net_value=v['combined_net_value'],
            daily_growth=v['daily_growth'])
        v['interpolate_value_benchmark'] = call(
            'interpolate_value_benchmark', 'Interpolate_Value_Benchmark_module',
            'Calculate_Interpolate_Value_Benchmark',
            accumulated_return_benchmark=v['accumulated_return_benchmark'])
        v['accumulated_net_ratio'] = call(
            'accumulated_net_ratio', 'Accumulated_Net_Ratio_module', 'Calculate_Accumulate_Net_Ratio',
            db_info=v['db_info'], combined_net_value=v['combined_net_value'],
            daily_growth=v['daily_growth'])
        v['max_drawdown'] = call(
            'max_drawdown', 'Max_Drawdown_module', 'Calculate_Max_Drawdown',
            db_info=v['db_info'], combined_net_value=v['combined_net_value'],
            interpolate_value=v['interpolate_value'])
        v['max_drawdown_benchmark'] = call(
            'max_drawdown_benchmark', 'Max_Drawdown_Benchmark_module',
            'Calculate_Max_Drawdown_Benchmark',
            db_info=v['db_info'], interpolate_value_benchmark=v['interpolate_value_benchmark'])

    v['accumulated_return'] = call(
        'accumulated_return', 'Accumulated_Return_module', 'Calculate_Accumulated_Return',
        daily_growth=v['daily_growth'], accumulated_net_ratio=v['accumulated_net_ratio'])
    v['annualized_simple_return'] = call(
        'annualized_simple_return', 'Annualized_Simple_Return_module',
        'Calculate_Annualized_Simple_Return', accumulated_return=v['accumulated_return'])
    v['annualized_simple_return_benchmark'] = call(
        'annualized_simple_return_benchmark', 'Annualized_Simple_Return_Benchmark_module',
        'Calculate_Annualized_Simple_Return_Benchmark',
        db_info=v['db_info'], accumulated_return_benchmark=v['accumulated_return_benchmark'])
    v['annualized_compound_return'] = call(
        'annualized_compound_return', 'Annualized_Compound_Return_module',
        'Calculate_Annualized_Compound_Return', accumulated_return=v['accumulated_return'])
    v['annualized_compound_return_benchmark'] = call(
        'annualized_compound_return_benchmark', 'Annualized_Compound_Return_Benchmark_module',
        'Calculate_Annualized_Compound_Return_Benchmark',
        db_info=v['db_info'], accumulated_return_benchmark=v['accumulated_return_benchmark'])
    v['volatility_seven_day_basis'] = call(
        'volatility_seven_day_basis', 'Volatility_Seven_Day_Basis_module',
        'Calculate_Volatility_Seven_Day_Basis',
        db_info=v['db_info'], annualized_simple_return=v['annualized_simple_return'],
        annualized_compound_return=v['annualized_compound_return'])
    v['volatility_benchmark_seven_day_basis'] = call(
        'volatility_benchmark_seven_day_basis', 'Volatility_Benchmark_Seven_Day_Basis_module',
        'Calculate_Volatility_Benchmark_Seven_Day_Basis',
        db_info=v['db_info'], annualized_simple_return_benchmark=v['annualized_simple_return_benchmark'])

    # ===== 夏普比率（产品 + 业绩比较基准）=====
    v['seven_day_annualized_excess_return'] = call(
        'seven_day_annualized_excess_return', 'Excess_Return_module',
        'Calculate_Excess_Return_Seven_Day_basis',
        db_info=v['db_info'], annualized_simple_return=v['annualized_simple_return'],
        annualized_compound_return=v['annualized_compound_return'])
    v['annualized_mean_excess_return'] = call(
        'annualized_mean_excess_return', 'Excess_Return_module',
        'Calculate_Annualized_Mean_Excess_Return',
        db_info=v['db_info'],
        seven_day_annualized_excess_return=v['seven_day_annualized_excess_return'])
    v['sharpe_seven_day_basis'] = call(
        'sharpe_seven_day_basis', 'Sharpe_Seven_Day_Basis_module',
        'Calculate_Sharpe_Seven_Day_Basis',
        annualized_mean_excess_return=v['annualized_mean_excess_return'],
        volatility_seven_day_basis=v['volatility_seven_day_basis'])
    v['seven_day_annualized_simple_excess_return_benchmark'] = call(
        'seven_day_annualized_simple_excess_return_benchmark', 'Excess_Return_Benchmark_module',
        'Calculate_Seven_Day_Annualized_Simple_Excess_Return_Benchmark',
        db_info=v['db_info'],
        annualized_simple_return_benchmark=v['annualized_simple_return_benchmark'])
    v['annualized_simple_mean_excess_return_benchmark'] = call(
        'annualized_simple_mean_excess_return_benchmark', 'Excess_Return_Benchmark_module',
        'Calculate_Annualized_Simple_Mean_Excess_Return_Benchmark',
        db_info=v['db_info'],
        seven_day_annualized_simple_excess_return_benchmark=v[
            'seven_day_annualized_simple_excess_return_benchmark'])
    v['sharpe_benchmark_seven_day_basis'] = call(
        'sharpe_benchmark_seven_day_basis', 'Sharpe_Benchmark_Seven_Day_Basis_module',
        'Calculate_Sharpe_Benchmark_Seven_Day_Basis',
        annualized_simple_mean_excess_return_benchmark=v[
            'annualized_simple_mean_excess_return_benchmark'],
        volatility_benchmark_seven_day_basis=v['volatility_benchmark_seven_day_basis'])

    v['accumulated_return_table'] = call(
        'accumulated_return_table', 'Create_Table_module', 'Create_Accumulated_Return_Table',
        db_info=v['db_info'], accumulated_return=v['accumulated_return'],
        accumulated_return_benchmark=v['accumulated_return_benchmark'])
    v['annualized_simple_return_table'] = call(
        'annualized_simple_return_table', 'Create_Table_module',
        'Create_Annualized_Simple_Return_Table',
        db_info=v['db_info'], annualized_simple_return=v['annualized_simple_return'],
        annualized_simple_return_benchmark=v['annualized_simple_return_benchmark'])
    v['annualized_compound_return_table'] = call(
        'annualized_compound_return_table', 'Create_Table_module',
        'Create_Annualized_Compound_Return_Table',
        db_info=v['db_info'], annualized_compound_return=v['annualized_compound_return'],
        annualized_compound_return_benchmark=v['annualized_compound_return_benchmark'])
    v['max_drawdown_table'] = call(
        'max_drawdown_table', 'Create_Table_module', 'Create_Max_Drawdown_Table',
        db_info=v['db_info'], max_drawdown=v['max_drawdown'],
        max_drawdown_benchmark=v['max_drawdown_benchmark'])
    v['volatility_seven_day_basis_table'] = call(
        'volatility_seven_day_basis_table', 'Create_Table_module',
        'Create_Volatility_Seven_Day_Basis_Table',
        db_info=v['db_info'], volatility_seven_day_basis=v['volatility_seven_day_basis'],
        volatility_benchmark_seven_day_basis=v['volatility_benchmark_seven_day_basis'])
    v['sharpe_seven_day_basis_table'] = call(
        'sharpe_seven_day_basis_table', 'Create_Table_module',
        'Create_Sharpe_Seven_Day_Basis_Table',
        db_info=v['db_info'], sharpe_seven_day_basis=v['sharpe_seven_day_basis'],
        sharpe_benchmark_seven_day_basis=v['sharpe_benchmark_seven_day_basis'])
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--version', required=True)
    ap.add_argument('--units', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--only', default=None)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    with open(args.units, encoding='utf-8') as f:
        units = json.load(f)
    subs = sorted({u['sub_id'] for u in units})
    if args.only:
        subs = [s for s in subs if s == args.only]

    style = '2026-style' if is_new_style() else '2024-style'
    print(f'== table_runner version={args.version} style={style} sub_ids={len(subs)} ==', flush=True)

    ok, fail = 0, 0
    for pid in subs:
        out_pkl = os.path.join(args.out, f'__tables__{pid}__{args.version}.pkl')
        if os.path.exists(out_pkl):
            print('SKIP(exists)', pid, flush=True)
            continue
        errs = []
        try:
            v = build(pid, errs, style == '2026-style')
            payload = {f'table:{k}': v[k] for k in TABLE_TAGS if isinstance(v.get(k), pd.DataFrame)}
            for k, val in v.items():
                if k == 'db_info' or k in TABLE_TAGS:
                    continue
                if isinstance(val, (pd.DataFrame, pd.Series)):
                    payload[f'series:{k}'] = val
            payload['__meta__'] = pd.Series(meta_of(v.get('db_info')), dtype=object)
            payload['__errors__'] = pd.Series(errs, dtype=object)
            pd.to_pickle(payload, out_pkl)
            n_tab = len([k for k in payload if k.startswith('table:')])
            if n_tab == len(TABLE_TAGS):
                ok += 1
                print(f'DONE {pid} tables={n_tab} steps_err={len(errs)}', flush=True)
            else:
                fail += 1
                print(f'PART {pid} tables={n_tab}/{len(TABLE_TAGS)} steps_err={len(errs)}', flush=True)
        except Exception as exc:  # noqa: BLE001
            fail += 1
            print(f'FAIL {pid} {type(exc).__name__}: {exc}', flush=True)
            traceback.print_exc()
        for lb, msg in errs:
            print(f'    [step-err] {pid} {lb} :: {msg}', flush=True)
    print(f'== table_runner version={args.version} full={ok} partial_or_fail={fail} ==', flush=True)


if __name__ == '__main__':
    main()
