# -*- coding: utf-8 -*-
"""本地指标计算运行器（只读计算，不写库）

与 cyd-index-daily-check/version_runner.py 的差异：
  1. 不做 INTERMEDIATES 白名单过滤，保存该单元全部 DataFrame/Series 结果；
  2. 对已知缺失导入的模块做运行时补丁（不改源文件）。

用法（cwd = 指标计算版本目录）：
  py -3.11 local_runner.py --units units.json --out <pkl目录>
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


class _LocalDirFinder:
    def __init__(self, directory):
        self.directory = directory

    def find_spec(self, fullname, path=None, target=None):
        if '.' in fullname:
            return None
        fp = os.path.join(self.directory, fullname + '.py')
        if os.path.isfile(fp):
            return importlib.util.spec_from_file_location(fullname, fp)
        return None


def _install_local_dir(directory):
    if any(isinstance(f, _LocalDirFinder) and f.directory == directory for f in sys.meta_path):
        return
    for i, f in enumerate(sys.meta_path):
        if (f is importlib.machinery.PathFinder
                or isinstance(f, importlib.machinery.PathFinder)
                or getattr(f, '__name__', '') == 'PathFinder'):
            sys.meta_path.insert(i, _LocalDirFinder(directory))
            return
    sys.meta_path.append(_LocalDirFinder(directory))


_install_local_dir(HERE)

# 已知缺失导入的运行时补丁（只补模块属性，不改源文件）
PATCH_MODULES = {
    'Sharpe_Benchmark_Seven_Day_Basis_module': ['Daily_Growth_Benchmark_module'],
}

META_METHODS = ('Get_Investment_Type', 'Get_Product_Code', 'Get_Product_Start_Date',
                'Get_Sub_Product_Start_Date', 'Get_Sub_Product_End_Date', 'Get_Has_Net_Value')


def meta_of(info):
    out = {}
    if info is None:
        return out
    for name in META_METHODS:
        fn = getattr(info, name, None)
        if callable(fn):
            try:
                out[name] = str(fn())
            except Exception as exc:  # noqa: BLE001
                out[name] = f'ERR:{type(exc).__name__}'
    out['is_first_sub_product'] = str(getattr(info, 'is_first_sub_product', None))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--units', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    with open(args.units, encoding='utf-8-sig') as f:
        units = json.load(f)

    ok = fail = 0
    for u in units:
        tag, pid = u['tag'], u['sub_id']
        out_pkl = os.path.join(args.out, f'{tag}__{pid}.pkl')
        if os.path.exists(out_pkl):
            print('SKIP', tag, pid, flush=True)
            continue
        try:
            mod = importlib.import_module(u['module'])
            for name in PATCH_MODULES.get(u['module'], []):
                if not hasattr(mod, name):
                    setattr(mod, name, importlib.import_module(name))
            res = mod.Main_Mode(product_ids={'u': pid}, savefile=args.out, savename='_tmp_local')
            item = res.get('u') or {}
            payload = {k: v for k, v in item.items() if isinstance(v, (pd.DataFrame, pd.Series))}
            payload['__meta__'] = pd.Series(meta_of(item.get('db_info')), dtype=object)
            pd.to_pickle(payload, out_pkl)
            ok += 1
            print(f'DONE {tag} {pid} keys={list(payload.keys())}', flush=True)
        except Exception as exc:  # noqa: BLE001
            fail += 1
            print(f'FAIL {tag} {pid} {type(exc).__name__}: {exc}', flush=True)
            traceback.print_exc()
    print(f'== ok={ok} fail={fail} ==', flush=True)


if __name__ == '__main__':
    main()
