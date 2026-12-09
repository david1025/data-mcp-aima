# -*- coding: utf-8 -*-
"""步骤五（运行器）：在某个版本目录内运行单元清单，把结果与中间变量以 pickle 落盘。

必须放在「版本目录」内运行（模块之间是同目录相对导入）；建议由技能流程自动复制进去。

用法（cwd = 版本目录）：
  py -3.11 version_runner.py --version old|new --units <units.json> --out <pkl目录> [--only tag|sub_id]

产出：<out>/<tag>__<sub_id>__<version>.pkl
      dict: {结果key: DataFrame/Series, ..., '__meta__': Series}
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
# 原实现：顶层 `sys.path.insert(0, HERE)`（本文件原有两处）—— 把本目录**永久**置于全局搜索
#       路径最前，存在：① 同名模块劫持（index_calculate/mydb_module.py 与 scripts/mydb_module.py
#       同名）；② 被别的模块 import 时同样生效（调用即污染）；③ 无配对移除、顺序敏感。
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

# 同目录 common.py 存在时取其 INTERMEDIATES；单独复制到版本目录时用内置同名字典
try:
    from common import INTERMEDIATES
except ImportError:
    INTERMEDIATES = ['combined_net_value', 'daily_growth', 'accmulated_net_ratio',
                     'interpolate_value', 'interpolate_net_value', 'accumulated_return',
                     'annualized_simple_return', 'annualized_compound_return', 'max_drawdown',
                     'volatility_seven_day_basis']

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

    ok, fail = 0, 0
    for u in units:
        tag, pid = u['tag'], u['sub_id']
        if args.only and args.only != f'{tag}|{pid}':
            continue
        out_pkl = os.path.join(args.out, f'{tag}__{pid}__{args.version}.pkl')
        if os.path.exists(out_pkl):
            print('SKIP(exists)', tag, pid, flush=True)
            continue
        try:
            mod = importlib.import_module(u['module'])
            res = mod.Main_Mode(product_ids={'u': pid}, savefile=args.out, savename='_tmp_cmp')
            item = res.get('u') or {}
            payload = {k: item[k] for k in INTERMEDIATES
                       if isinstance(item.get(k), (pd.DataFrame, pd.Series))}
            if u['key'] not in payload:
                raise RuntimeError(f"结果 key「{u['key']}」缺失，实际 keys={list(item.keys())}")
            payload['__meta__'] = pd.Series(meta_of(item.get('db_info')), dtype=object)
            pd.to_pickle(payload, out_pkl)
            ok += 1
            print(f'DONE {tag} {pid} keys={[k for k in payload if k != "__meta__"]}', flush=True)
        except Exception as exc:  # noqa: BLE001
            fail += 1
            print(f'FAIL {tag} {pid} {type(exc).__name__}: {exc}', flush=True)
            traceback.print_exc()
    print(f'== version={args.version} ok={ok} fail={fail} ==', flush=True)


if __name__ == '__main__':
    main()
