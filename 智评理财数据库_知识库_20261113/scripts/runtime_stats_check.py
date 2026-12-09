#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
runtime_stats_check - 运行时动态口径核对工具

版本: v1.1
创建日期: 2026-08-11
最后更新: 2026-09-07
修订历史:
  v1.0 (2026-08-11): 新增。读取 A0 运行时模块与权威文档，输出"动态统计快照"，
                     用于替代治理台账中手写维护的动态数量，避免口径漂移。
  v1.1 (2026-09-07): 修复主编号缺失扫描硬编码 range(1, 76)（R076+ 不在扫描范围，
                     若缺号不会被发现）；改为按已注册主编号最大值动态推导扫描上界，
                     输出键名同步改为"主编号段缺失项"。

用途:
  知识库治理约定：所有动态统计口径（确认项数量/规则数量/规范数量/任务分类数/ES 索引数等）
  不再由文档手写维护，统一以本工具输出为准。运行方式：

    python scripts/runtime_stats_check.py            # 仅输出快照（Markdown）
    python scripts/runtime_stats_check.py --json     # 输出 JSON 便于程序化比对

  将输出结果同步到 `0、治理总控/20260801数据治理/事实源差异台账.md` 的
  "当前动态统计快照" 一节（更新数值与核对日期）。

依赖:
  - scripts/ 下各 A0 模块（confirmation_checklist / check_rules / basic_info_fields / batch.task_router）
  - 可解析的 `2、业务数据导出/数据提取规范.md`
  - 可选：Elasticsearch 连通（--with-es 时核对 ES 索引数）
"""

import argparse
import io
import json
import os
import re
import sys
import warnings
from datetime import datetime

import kb_path  # noqa: E402  # 统一 sys.path 引导
from field_maps import ES_HOST  # noqa: E402  # 支持 ES_HOST 环境变量覆盖（切换白名单地址）

warnings.filterwarnings('ignore')

__version__ = '1.1.0'

PROJECT_ROOT = kb_path.get_project_root()


# ==================== 各口径采集 ====================

def get_confirmation_stats() -> dict:
    """确认项 / 主题 / 必填项 数量（A0: scripts/confirmation_checklist.py）"""
    import confirmation_checklist as cc
    return {
        '确认项总数': len(cc._ITEMS),
        '确认主题总数': len(getattr(cc, 'TOPIC_ORDER', ())),
        '通用必填确认项': len(getattr(cc, 'MANDATORY_ITEMS', frozenset())),
    }


def get_rule_stats() -> dict:
    """已注册检查规则数（A0: scripts/check_rules）"""
    try:
        import scripts.check_rules as cr
    except Exception:
        import check_rules as cr
    rules = cr.list_rules()
    ids = [r['rule_id'] for r in rules]
    # 主编号段统计（缺失项 + 特殊命名规则）；扫描上界按已注册主编号最大值动态推导
    main = sorted(i for i in ids if re.fullmatch(r'R\d{3}', i))
    special = [i for i in ids if not re.fullmatch(r'R\d{3}', i)]
    main_nums = [int(i[1:]) for i in main]
    upper = max(main_nums) if main_nums else 0
    missing = [f'R{n:03d}' for n in range(1, upper + 1) if n not in main_nums]
    return {
        '已注册检查规则': len(rules),
        '主编号规则': len(main),
        '特殊命名规则': special,
        '主编号段缺失项': missing,
    }


def get_spec_stats() -> dict:
    """数据提取规范正式主编号数（解析 2、业务数据导出/数据提取规范.md）"""
    spec_path = os.path.join(PROJECT_ROOT, '2、业务数据导出', '数据提取规范.md')
    if not os.path.exists(spec_path):
        return {'规范总数': 'N/A（未找到 数据提取规范.md）'}
    text = open(spec_path, encoding='utf-8').read()
    headers = re.findall(r'^#{2,4}\s*规范\s*([0-9A-Za-z.]+)', text, re.M)
    # 主编号 = 形如 1/2/.../44 或 12B；扩展子编号（36.0/36.1/36.2/37.1 等含小数点）不计入
    mains = [h for h in headers if '.' not in h]
    subs = [h for h in headers if '.' in h]
    return {
        '规范正式主编号': len(set(mains)),
        '主编号清单': sorted(set(mains), key=lambda x: (not x.isdigit(), x)),
        '扩展子编号': sorted(set(subs)),
    }


def get_task_router_stats() -> dict:
    """任务路由分类数（A0: scripts/batch/task_router.py）"""
    import scripts.batch.task_router as tr
    cats = list(tr.TASK_CATEGORY_MAP.keys())
    return {'任务路由分类数': len(cats), '分类清单': cats}


def get_basic_fields_stats() -> dict:
    """基础产品公共字段顺序数（A0: scripts/basic_info_fields.py）"""
    import basic_info_fields as bif
    order = list(getattr(bif, 'DEFAULT_BASIC_FIELDS_ORDER', ()))
    return {'基础字段顺序': len(order)}


def get_es_stats() -> dict:
    """ES 索引数与文档总量（实测；可选）"""
    from elasticsearch import Elasticsearch
    es = Elasticsearch([ES_HOST], timeout=10)
    meta = es.indices.get(index='*')
    indices = sorted(k for k in meta if k[0] != '.')
    per = {}
    total = 0
    for i in indices:
        try:
            c = es.count(index=i)['count']
        except Exception:
            c = None
        per[i] = c
        if isinstance(c, int):
            total += c
    return {'ES 索引数': len(indices), 'ES 文档总量': total, '各索引文档数': per}


# ==================== 输出 ====================

def render_markdown(stats: dict, check_date: str) -> str:
    lines = [
        '## 当前动态统计快照（runtime_stats_check 自动生成）',
        '',
        f'> 核对日期：{check_date} ｜ 核对命令：`python scripts/runtime_stats_check.py`',
        '> 本表数值均来自 A0 运行时模块或权威文档解析，不再手写维护。',
        '',
        '| 统计对象 | 当前口径 | 动态来源 |',
        '|---|---|---|',
    ]
    for k, v in stats.items():
        if isinstance(v, (list, dict)):
            v = json.dumps(v, ensure_ascii=False)
        lines.append(f'| {k} | {v} | 运行时核对 |')
    return '\n'.join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description='运行时动态口径核对工具')
    parser.add_argument('--json', action='store_true', help='输出 JSON 格式')
    parser.add_argument('--with-es', action='store_true', help='联网核对 ES 索引数与文档总量')
    args = parser.parse_args()

    check_date = datetime.now().strftime('%Y-%m-%d')
    stats = {}
    stats.update(get_confirmation_stats())
    stats.update(get_rule_stats())
    stats.update(get_spec_stats())
    stats.update(get_task_router_stats())
    stats.update(get_basic_fields_stats())
    if args.with_es:
        try:
            stats.update(get_es_stats())
        except Exception as e:
            stats['ES 索引数'] = f'无法连接: {e}'

    if args.json:
        print(json.dumps(stats, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(stats, check_date))


if __name__ == '__main__':
    main()
