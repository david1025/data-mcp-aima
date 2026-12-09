#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
merge_engine - 多业务主题任务结果合并引擎（v1.0）

版本: v1.1.0
创建日期: 2026-08-03

核心职责（多主题任务组合，详见《多业务主题任务拼接底层逻辑.md》）：
  1. 产品行集：所有主题子产品ID并集去重 → 总产品数量
  2. 行键：按 (子产品ID[, 统计日期]) 对齐（auto 模式：任一主题含日期列则启用复合键）
  3. 行对齐：全外连接语义，缺失列留空，不丢行不丢产品
  4. 列合并：
       - 同名同内容 → 忽略（保留一份）
       - 同名异内容 → 主主题优先 + 检查报告告警（不静默覆盖）
       - 新列 → 追加末尾
  5. 无丢失校验：各主题来源键集全部保留（MG-2）
  6. 主题间字段顺序（v1.1.0）：通过 theme_column_order 参数按用户确认的
     主题区块顺序重排列合并结果列（主题内部字段顺序保持默认），
     对应"主题间字段顺序"强制确认项

差异解释检查项（统一检查报告按主题分节呈现）：
  MA-1/MB-1/MC-1...：合并后总产品数量 > 单主题产品数量的原因解释（差异集分布）
  MB-2/MC-2...：单主题 子产品ID数 vs 数据行数（日期条件 M/N 展开）的解释
  MG-1：并集去重数校验
  MG-2：无丢失校验（各主题键集 ⊆ 合并键集）

设计约束：
  - 纯数据合并能力，不依赖数据库连接 / task_router，可独立导入与测试
  - 与业务主题无关：主题结果以 DataFrame 形式传入，不感知主题 SQL
  - 被任务专属组合代码 / 编排层调用，禁止把业务主题 SQL 写回本模块

依赖：
  - pandas
  - scripts/kb_path.py（统一引导）
"""

__version__ = '1.1.0'

import os
import sys
import importlib.util
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

# ============================================================
# 统一引导：通过 kb_path 收敛 scripts/ 依赖
# ============================================================

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS_DIR = os.path.dirname(_THIS_DIR)  # scripts/ 目录（统一代码根，v3.0 迁移后）
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

import pandas as pd

# ============================================================
# 数据结构
# ============================================================


@dataclass
class ThemeStat:
    """单个主题结果统计（用于差异解释检查项）"""

    name: str                       # 主题名称（任务A/任务B...）
    unique_products: int            # 子产品ID去重数
    row_count: int                  # 数据行数（不含表头）
    expanded_rows: int = 0          # 日期条件展开行数 = row_count - unique_products（>=0）
    is_primary: bool = False        # 是否主主题（列冲突时优先）
    date_expansion: bool = False    # 是否存在日期条件展开（unique_products < row_count）
    multi_date_products: int = 0    # 多日期产品数（日期展开明细）


@dataclass
class MergeCheckItem:
    """差异解释型检查项（进入统一检查报告）"""

    code: str                       # MA-1 / MB-1 / MB-2 / MG-1 / MG-2 ...
    theme: str                      # 所属主题（全局项为空字符串）
    question: str                   # 检查内容（"为什么..."）
    answer: str                     # 系统计算口径与数字答案
    passed: bool                    # 通过/告警
    detail: str = ''                # 明细（差异分布 / 多日期产品清单等）


@dataclass
class MergeResult:
    """多主题合并统一结果结构"""

    merged_df: pd.DataFrame              # 合并后结果表
    product_count: int                   # 总产品数量（并集去重）
    row_count: int                       # 合并后数据行数
    theme_stats: List[ThemeStat]         # 各主题统计
    check_items: List[MergeCheckItem]    # 差异解释检查项
    warnings: List[str] = field(default_factory=list)   # 列冲突等告警
    key_cols: List[str] = field(default_factory=list)   # 实际使用的行键列

    def to_dict(self) -> Dict[str, Any]:
        return {
            'product_count': self.product_count,
            'row_count': self.row_count,
            'theme_stats': [
                {
                    'name': s.name,
                    'unique_products': s.unique_products,
                    'row_count': s.row_count,
                    'expanded_rows': s.expanded_rows,
                    'is_primary': s.is_primary,
                    'date_expansion': s.date_expansion,
                    'multi_date_products': s.multi_date_products,
                }
                for s in self.theme_stats
            ],
            'check_items': [
                {
                    'code': i.code,
                    'theme': i.theme,
                    'question': i.question,
                    'answer': i.answer,
                    'passed': i.passed,
                    'detail': i.detail,
                }
                for i in self.check_items
            ],
            'warnings': list(self.warnings),
            'key_cols': list(self.key_cols),
        }


# ============================================================
# 内部工具
# ============================================================

_DEFAULT_EMPTY_KEYS = {'', 'nan', 'None', '<NA>'}


def _normalize_key_col(df: pd.DataFrame, col: str) -> pd.DataFrame:
    """规范化行键列：统一转字符串、去空白、剔除空键行"""
    if col not in df.columns:
        raise ValueError(f'主题结果缺少行键列: {col}（可用列: {list(df.columns)}）')
    df = df.copy()
    df[col] = df[col].astype(str).str.strip()
    mask = df[col].isin(_DEFAULT_EMPTY_KEYS)
    if mask.any():
        df = df[~mask]
    return df


def _dedupe_identical(
    left_vals: Sequence[Any],
    right_vals: Sequence[Any],
) -> bool:
    """判断两主题某列在重叠行上是否逐行内容相同（规则4：同名同内容忽略）"""
    if len(left_vals) == 0:
        return True
    return all(str(a) == str(b) for a, b in zip(left_vals, right_vals))


def _reorder_theme_columns(
    merged: pd.DataFrame,
    theme_column_order: List[str],
    theme_results: List[Dict[str, Any]],
    key_cols: Optional[List[str]] = None,
) -> pd.DataFrame:
    """按用户确认的主题间字段顺序重排列合并结果列（主题区块顺序）。

    规则（对应"主题间字段顺序"确认项）：
      - 仅重排主题**区块之间**的顺序；每个主题内部字段顺序保持该主题默认输出
      - 行键列（子产品ID/统计日期等合并键）始终置前，不归属任何主题区块
      - 列归属：以各主题结果 DataFrame 的列为归属依据
      - 未匹配到任何主题的列（理论不会出现）追加末尾

    Args:
        merged: 合并后的结果 DataFrame
        theme_column_order: 用户确认的主题区块顺序（主题名列表）
        theme_results: 各主题结果列表（含 'name' 与 'df'，用于列归属）
        key_cols: 行键列（合并键，置前）

    Returns:
        按主题区块顺序重排后的 DataFrame（列顺序变化，行列数据不变）
    """
    theme_cols: Dict[str, List[str]] = {}
    for item in theme_results:
        name = item.get('name') or ''
        df = item.get('df')
        if name and df is not None and hasattr(df, 'columns'):
            theme_cols[name] = list(df.columns)

    ordered: List[str] = []
    seen: set = set()
    # 行键列置前（不归属任何主题区块）
    for col in key_cols or []:
        if col in merged.columns:
            ordered.append(col)
            seen.add(col)
    # 按用户确认的主题区块顺序排列各主题列（主题内部保持默认顺序）
    for theme in theme_column_order:
        for col in theme_cols.get(theme, []):
            if col not in seen and col in merged.columns:
                ordered.append(col)
                seen.add(col)
    # 未归属列追加末尾（保持原有相对顺序）
    for col in merged.columns:
        if col not in seen:
            ordered.append(col)
            seen.add(col)
    return merged[ordered]


def _merge_two(
    df_left: pd.DataFrame,
    df_right: pd.DataFrame,
    key_cols: List[str],
    right_theme: str,
    right_is_primary: bool,
    warnings: List[str],
) -> pd.DataFrame:
    """两两全外合并，应用列合并规则（规则4）

    - 同名同内容 → 忽略（保留一份）
    - 同名异内容 → 主主题优先 + 告警
    - 新列 → 追加末尾
    """
    merged = pd.merge(df_left, df_right, on=key_cols, how='outer',
                      suffixes=('', '__right'), sort=False)

    for col in df_right.columns:
        if col in key_cols:
            continue
        if col in df_left.columns:
            # ---- 同名列：合并值 + 冲突检测 ----
            right_col = f'{col}__right'
            overlap = merged[col].notna() & merged[right_col].notna()
            conflict = False
            if overlap.any():
                lv = merged.loc[overlap, col]
                rv = merged.loc[overlap, right_col]
                if not _dedupe_identical(lv.tolist(), rv.tolist()):
                    conflict = True
            # 主主题优先（不静默覆盖）：缺失侧用另一侧补齐
            if right_is_primary:
                merged[col] = merged[right_col].fillna(merged[col])
            else:
                merged[col] = merged[col].fillna(merged[right_col])
            if conflict:
                kept = right_theme if right_is_primary else '主主题'
                warnings.append(
                    f'列冲突: "{col}" 在主题 [{right_theme}] 与主主题内容不一致，'
                    f'已保留{kept}值'
                )
            merged = merged.drop(columns=[right_col])
        else:
            # ---- 新列：追加末尾（无冲突，pandas 未加后缀）----
            pass

    return merged


# ============================================================
# 主入口
# ============================================================


def merge_by_product_id(
    theme_results: List[Dict[str, Any]],
    product_id_col: str = '子产品ID',
    date_col: str = '统计日期',
    primary_index: int = 0,
    merge_mode: str = 'auto',
    fill_date: str = '',
    theme_column_order: Optional[List[str]] = None,
) -> MergeResult:
    """多业务主题任务结果按子产品ID合并（多主题任务拼接核心入口）

    Args:
        theme_results: 各主题结果列表，每项为 dict：
            {'name': 主题名称, 'df': DataFrame, 'primary': bool(可选)}
            顺序即主题顺序（首个/primary=True 为主主题，行集对齐与列冲突裁决基准）
        product_id_col: 子产品ID 列名（默认 '子产品ID'）
        date_col: 统计日期列名（默认 '统计日期'；auto 模式下任一主题含该列即启用复合键）
        primary_index: 主主题索引（默认 0，即第一个主题）
        merge_mode: 'auto' | 'product' | 'product_date'
            - 'product': 仅按子产品ID 合并（点数据场景，无日期展开）
            - 'product_date': 按 (子产品ID, 统计日期) 合并（日期条件 M/N 展开场景）
            - 'auto': 任一主题含 date_col → product_date，否则 product
        fill_date: product_date 模式下，无日期列的主题补该值（默认空串，
                  表示该主题为点数据，行独立保留不与其他日期行强对齐）
        theme_column_order: 用户确认的主题间字段顺序（主题名列表，可选）。
            提供时合并结果列按该顺序重排主题字段区块（主题内部字段顺序保持默认），
            对应"主题间字段顺序"强制确认项。

    Returns:
        MergeResult（合并表 + 产品数/行数 + 各主题统计 + 差异解释检查项 + 告警）

    Raises:
        ValueError: theme_results 为空 / 主主题索引越界 / 缺少子产品ID列
    """
    if not theme_results:
        raise ValueError('theme_results 不能为空（至少需要一个主题结果）')
    if primary_index < 0 or primary_index >= len(theme_results):
        raise ValueError(f'primary_index={primary_index} 越界（主题数={len(theme_results)}）')

    # 0) 规范化输入：主题名称 / 主主题标记
    names: List[str] = []
    dfs: List[pd.DataFrame] = []
    primaries: List[bool] = []
    for i, item in enumerate(theme_results):
        name = item.get('name') or f'主题{i + 1}'
        df = item.get('df')
        if df is None or not isinstance(df, pd.DataFrame):
            raise ValueError(f'主题 [{name}] 缺少 DataFrame（theme_results 每项需含 df）')
        names.append(name)
        dfs.append(df)
        primaries.append(bool(item.get('primary', False)) or (i == primary_index))

    # 1) 确定行键列（规则2）
    has_date = any(date_col in df.columns for df in dfs)
    if merge_mode == 'product_date':
        key_cols = [product_id_col, date_col]
    elif merge_mode == 'product':
        key_cols = [product_id_col]
    else:  # auto
        key_cols = [product_id_col, date_col] if has_date else [product_id_col]

    # 2) 规范化各主题：行键列转字符串、无日期列主题补 fill_date
    clean_results: List[Tuple[str, pd.DataFrame, bool]] = []
    for name, df, is_primary in zip(names, dfs, primaries):
        df = _normalize_key_col(df, product_id_col)
        if len(key_cols) == 2:
            if date_col not in df.columns:
                df = df.copy()
                df[date_col] = fill_date
            else:
                df = _normalize_key_col(df, date_col)
        clean_results.append((name, df, is_primary))

    # 3) 主题统计（差异解释检查项的数据来源）
    theme_stats: List[ThemeStat] = []
    for name, df, is_primary in clean_results:
        unique = int(df[product_id_col].nunique())
        rows = int(len(df))
        expanded = max(rows - unique, 0)
        multi_date = 0
        if len(key_cols) == 2 and expanded > 0:
            counts = df.groupby(product_id_col)[date_col].nunique()
            multi_date = int((counts > 1).sum())
        theme_stats.append(ThemeStat(
            name=name,
            unique_products=unique,
            row_count=rows,
            expanded_rows=expanded,
            is_primary=is_primary,
            date_expansion=expanded > 0,
            multi_date_products=multi_date,
        ))

    # 4) 全外合并（规则1/3/4）——基座从主主题开始，其余按序全外合并
    warnings: List[str] = []
    primary_idx = primaries.index(True)
    merged = clean_results[primary_idx][1]
    for idx in range(len(clean_results)):
        if idx == primary_idx:
            continue
        _, right_df, right_primary = clean_results[idx]
        merged = _merge_two(merged, right_df, key_cols,
                            clean_results[idx][0], right_primary, warnings)

    # 5) 结果统计
    product_count = int(merged[product_id_col].nunique())
    row_count = int(len(merged))

    # 6) 差异解释检查项（规则：MA/MB/MC + MG）
    theme_key_sets = [
        set(map(tuple, df[key_cols].astype(str).itertuples(index=False, name=None)))
        for _, df, _ in clean_results
    ]
    merged_key_set = set(
        map(tuple, merged[key_cols].astype(str).itertuples(index=False, name=None))
    )
    theme_product_sets = [
        set(df[product_id_col].astype(str)) for _, df, _ in clean_results
    ]
    check_items = _build_check_items(
        theme_stats=theme_stats,
        theme_product_sets=theme_product_sets,
        theme_key_sets=theme_key_sets,
        merged_key_set=merged_key_set,
        merged_product_count=product_count,
    )

    # 6.5) 主题间字段顺序（用户确认）：按主题区块顺序重排列（主题内部顺序保持默认）
    if theme_column_order:
        merged = _reorder_theme_columns(merged, theme_column_order, theme_results,
                                        key_cols=key_cols)

    return MergeResult(
        merged_df=merged,
        product_count=product_count,
        row_count=row_count,
        theme_stats=theme_stats,
        check_items=check_items,
        warnings=warnings,
        key_cols=key_cols,
    )


# ============================================================
# 差异解释检查项构建
# ============================================================


def _build_check_items(
    theme_stats: List[ThemeStat],
    theme_product_sets: List[set],
    theme_key_sets: List[set],
    merged_key_set: set,
    merged_product_count: int,
) -> List[MergeCheckItem]:
    """构建差异解释检查项（MA/MB/MC... + MG）

    检查项规则（详见《多业务主题任务拼接底层逻辑.md》§4）：
      - X-1: 合并总产品数 > 主题产品数的差异解释（差异集分布 + 清单）
      - X-2: 主题 子产品ID数 vs 行数（日期条件展开）解释
      - MG-1: 并集去重数校验
      - MG-2: 无丢失校验（各主题键集 ⊆ 合并键集）
    """
    items: List[MergeCheckItem] = []
    letters = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J']
    union_products = set().union(*theme_product_sets) if theme_product_sets else set()

    for i, s in enumerate(theme_stats):
        letter = letters[i] if i < len(letters) else f'T{i + 1}'

        # ---- X-1 差异解释：合并总产品数 > 主题产品数 ----
        diff = merged_product_count - s.unique_products
        if diff > 0:
            other_products = union_products - theme_product_sets[i]
            question = (f'为什么合并后的总产品数量 {merged_product_count} 行 '
                        f'大于{("主主题 " if s.is_primary else "")}'
                        f'[{s.name}] 去重后的 {s.unique_products} 行产品数量')
            answer = (f'差异 {diff} 个产品来自其他主题（各主题共用一套筛选条件，'
                      f'但数据可用范围不同）；产品并集 = '
                      f'{merged_product_count}（MG-1 校验）')
            detail = _build_diff_distribution(
                other_products=other_products,
                theme_product_sets=theme_product_sets,
                theme_stats=theme_stats,
                exclude_idx=i,
                total_diff=diff,
            )
            items.append(MergeCheckItem(
                code=f'M{letter}-1',
                theme=s.name,
                question=question,
                answer=answer,
                passed=True,
                detail=detail,
            ))

        # ---- X-2 日期条件展开解释：产品数 vs 行数 ----
        if s.date_expansion:
            question = (f'为什么[{s.name}] 去重后的 {s.unique_products} 个子产品ID '
                        f'对应了 {s.row_count} 行数据（存在日期条件导致数据量增加）')
            answer = (f'日期条件展开 {s.expanded_rows} 行（{s.row_count} - '
                      f'{s.unique_products}），其中多日期产品 '
                      f'{s.multi_date_products} 个；Σ各产品行数 = {s.row_count}')
            items.append(MergeCheckItem(
                code=f'M{letter}-2',
                theme=s.name,
                question=question,
                answer=answer,
                passed=True,
                detail=f'展开行数 {s.expanded_rows} = {s.row_count} - '
                       f'{s.unique_products}；多日期产品 {s.multi_date_products} 个',
            ))

    # ---- MG-1 并集去重数校验 ----
    items.append(MergeCheckItem(
        code='MG-1',
        theme='',
        question=f'合并后总产品数量 = 各主题子产品ID并集去重数 = {merged_product_count}',
        answer=f'并集去重校验通过：{merged_product_count} = |A∪B∪C...|',
        passed=len(union_products) == merged_product_count,
        detail=f'总产品数量 {merged_product_count}（各主题子产品ID并集去重）',
    ))

    # ---- MG-2 无丢失校验：各主题键集 ⊆ 合并键集 ----
    no_loss_detail = []
    for i, s in enumerate(theme_stats):
        missing = theme_key_sets[i] - merged_key_set
        if missing:
            no_loss_detail.append(
                f'[{s.name}] 丢失 {len(missing)} 个键（{list(missing)[:5]}...）'
            )
    no_loss_passed = not no_loss_detail
    items.append(MergeCheckItem(
        code='MG-2',
        theme='',
        question='无丢失校验：各主题来源数据是否全部保留在合并结果中',
        answer=f'键级无丢失校验{"通过" if no_loss_passed else "失败"}：'
               f'各主题键集均为合并键集子集',
        passed=no_loss_passed,
        detail='；'.join(no_loss_detail) if no_loss_detail else '各主题键集均完整保留在合并结果中',
    ))

    return items


def _build_diff_distribution(
    other_products: set,
    theme_product_sets: List[set],
    theme_stats: List[ThemeStat],
    exclude_idx: int,
    total_diff: int,
) -> str:
    """差异集分布统计：差异产品中，仅各其他主题独有 / 多主题共有的数量"""
    parts = []
    others = [i for i in range(len(theme_stats)) if i != exclude_idx]
    for i in others:
        only = other_products - set().union(
            *[theme_product_sets[j] for j in others if j != i]
        )
        if only:
            parts.append(f'仅[{theme_stats[i].name}]独有 {len(only)} 个')
    shared = set().intersection(
        *[theme_product_sets[i] for i in others]
    ) & other_products if others else set()
    if shared:
        parts.append(f'多主题共有 {len(shared)} 个')
    summary = '；'.join(parts) if parts else '差异分布明细不可再细分'
    return f'差异集共 {total_diff} 个：{summary}'
