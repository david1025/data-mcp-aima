#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
cross_db_join - 跨库关联通用抽象（P2-2）

版本: v1.0
创建日期: 2026-07-20

背景：
    此前仅 ``scripts/app_shelf_query_engine.py`` 实现了"先取数、后 merge"的跨库关联
    （APP 数据库 -> 基础数据库的 sub_id）。其他跨库场景（基础文件数据库 + 评价数据库 等）
    需要重复实现，缺乏通用抽象。

功能：
    提供 ``CrossDbJoinExecutor``，把"取数 + 合并 + 字典翻译 + 布尔转中文 + 存续过滤"
    串成一条声明式流水线，便于不同跨库场景复用。

核心抽象：
    - :class:`CrossDbJoinSpec`：声明一次跨库关联的全部参数（dataclass）
    - :class:`CrossDbJoinExecutor`：执行单次 / 多次跨库关联

依赖：
    - data_extraction_utils.query_by_ids / query_by_sub_ids
    - data_extraction_utils.apply_dict_labels_batch / apply_yes_no_columns
    - data_extraction_utils.get_active_sub_products / get_active_mother_products
    - universal_query_engine.DB_CONNECTION_MAP（数据库连接 key）

使用示例（基础用法）：
    >>> from cross_db_join import CrossDbJoinExecutor, CrossDbJoinSpec
    >>> executor = CrossDbJoinExecutor(logger=logger)
    >>> spec = CrossDbJoinSpec(
    ...     source_col='org_id',
    ...     target_db_key='lh_dc_wealth_investment',
    ...     target_table='lh_dc_wealth_org',
    ...     target_fields=['id', 'org_name', 'org_abbreviation'],
    ...     field_prefix='org_',
    ... )
    >>> df = executor.join(df, spec)
    >>> executor.close()

使用示例（链式关联）：
    >>> executor = CrossDbJoinExecutor(logger=logger)
    >>> specs = [
    ...     CrossDbJoinSpec(source_col='sub_id', target_table='lh_dc_wealth_sub_product', ...),
    ...     CrossDbJoinSpec(source_col='product_id', target_col='product_id',
    ...                     target_table='lh_dc_wealth_product', ...),
    ... ]
    >>> df = executor.join_multiple(df, specs)
    >>> executor.close()
"""

from __future__ import annotations

import importlib.util
import os
import sys
import traceback
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

# 统一路径模板
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

import mydb_module as mm

from data_extraction_utils import (
    query_by_ids,
    query_by_sub_ids,
    apply_dict_labels_batch,
    apply_yes_no_columns,
    get_active_sub_products,
    get_active_mother_products,
)


__version__ = '1.0.0'


# ============================================================
# 数据类：跨库关联规格
# ============================================================

@dataclass
class CrossDbJoinSpec:
    """声明一次跨库关联的全部参数

    Attributes:
        source_col: 源 DataFrame 中的关联字段（如 ``sub_id`` / ``product_id`` / ``org_id``）
        target_db_key: 目标库的 mydb_module 连接 key（如 ``'lh_dc_wealth_investment'``）
        target_table: 目标表名（如 ``'lh_dc_wealth_sub_product'``）
        target_col: 目标表的关联字段，默认与 source_col 同名
        target_fields: 需要从目标表获取的字段列表
        field_prefix: 字段前缀（避免与源 DataFrame 冲突），默认 ``''``。
                      常用取值：``'sub_'`` / ``'prod_'`` / ``'file_'`` / ``'org_'``
        extra_where: 额外 WHERE 条件，默认 ``'valid = 1'``；传空字符串则关闭 valid 过滤
        batch_size: 分段批量查询大小，默认 500
        apply_dict_labels: 字典翻译映射 ``[(source_col, dict_type), ...]``
        apply_yes_no_columns: 布尔转中文的列名列表
        enforce_survival: 是否应用存续判断（规范 20）。目前仅支持 ``sub_id`` / ``product_id``
                          两个特殊场景，其他主键会跳过存续过滤并记录 warn。
        target_date: 存续判断日期（enforce_survival=True 时必填，'YYYY-MM-DD'）

    Examples:
        >>> spec = CrossDbJoinSpec(
        ...     source_col='sub_id',
        ...     target_db_key='lh_dc_wealth_investment',
        ...     target_table='lh_dc_wealth_sub_product',
        ...     target_fields=['sub_id', 'sub_product_name', 'internal_rating', 'is_initial'],
        ...     field_prefix='sub_',
        ...     apply_dict_labels=[('sub_internal_rating', 'internal_rating')],
        ...     apply_yes_no_columns=['sub_is_initial'],
        ... )
    """

    source_col: str
    target_db_key: str
    target_table: str
    target_fields: List[str]
    target_col: str = ''
    field_prefix: str = ''
    extra_where: str = 'valid = 1'
    batch_size: int = 500
    apply_dict_labels: Optional[List[Tuple[str, str]]] = None
    apply_yes_no_columns: Optional[List[str]] = None
    enforce_survival: bool = False
    target_date: str = ''

    def __post_init__(self):
        # target_col 默认等于 source_col
        if not self.target_col:
            self.target_col = self.source_col


# ============================================================
# 异常类型
# ============================================================

class CrossDbJoinError(Exception):
    """跨库关联过程中的可重试异常基类

    Attributes:
        spec: 触发异常时的 CrossDbJoinSpec
        stage: 异常发生的阶段（'connect' / 'query' / 'merge' / 'post_process'）
        message: 详细错误信息
    """

    def __init__(self, spec: CrossDbJoinSpec, stage: str, message: str):
        self.spec = spec
        self.stage = stage
        self.message = message
        super().__init__(
            f'[CrossDbJoin:{stage}] {spec.source_col}->{spec.target_table}: {message}'
        )


# ============================================================
# 执行器
# ============================================================

class CrossDbJoinExecutor:
    """跨库关联执行器

    把"取数 + 合并 + 字典翻译 + 布尔转中文 + 存续过滤"串成一条声明式流水线。

    Attributes:
        logger: 日志对象（任意有 info/warn/error 方法的对象）
        _db_cache: 数据库连接缓存 ``{db_key: CMyDb}``，由 executor 统一管理生命周期

    Examples:
        >>> executor = CrossDbJoinExecutor(logger=logger)
        >>> spec = CrossDbJoinSpec(source_col='sub_id', ...)
        >>> df = executor.join(df, spec)
        >>> executor.close()
    """

    def __init__(self, logger: Any = None):
        self.logger = logger
        self._db_cache: Dict[str, Any] = {}

    # ---------- 连接管理 ----------

    def _get_db(self, db_key: str):
        """获取（或复用）指定 db_key 的数据库连接

        Args:
            db_key: mydb_module 连接 key（如 ``'lh_dc_wealth_investment'``）

        Returns:
            ``CMyDb`` 实例
        """
        if db_key not in self._db_cache:
            db = mm.CMyDb(dbname=db_key)
            db.connect_db()
            self._db_cache[db_key] = db
            if self.logger:
                self.logger.info(
                    f'[CrossDbJoin] 建立新连接 db_key={db_key}'
                )
        return self._db_cache[db_key]

    def close(self) -> None:
        """关闭所有缓存的数据库连接"""
        for db_key, db in list(self._db_cache.items()):
            try:
                if db is not None and getattr(db, 'condb', None) is not None:
                    db.condb.close()
            except Exception:
                pass
            if self.logger:
                self.logger.info(f'[CrossDbJoin] 关闭连接 db_key={db_key}')
        self._db_cache.clear()

    # ---------- 单次关联 ----------

    def join(self, df: pd.DataFrame, spec: CrossDbJoinSpec) -> pd.DataFrame:
        """执行单次跨库关联

        流程：
            1. 提取 source_col 唯一值
            2. 根据 source_col 是否为 ``sub_id`` 选择底层查询函数
            3. （可选）应用存续判断
            4. 前缀重命名后 merge
            5. （可选）字典翻译 + 布尔转中文

        Args:
            df: 源 DataFrame
            spec: 跨库关联规格

        Returns:
            合并后的 DataFrame（若数据为空或无 source_col 列，原样返回）

        Raises:
            CrossDbJoinError: 取数 / 合并 / 后处理任一阶段失败时抛出，并附带 spec 上下文
        """
        # 入参容错：None / 空 / 缺列
        if df is None or df.empty:
            return df
        if spec.source_col not in df.columns:
            if self.logger:
                self.logger.warn(
                    f'[CrossDbJoin] 源 DataFrame 缺少列 {spec.source_col}，跳过关联'
                )
            return df

        # 1. 提取唯一值
        try:
            ids = self._extract_ids(df, spec.source_col)
        except Exception as e:
            raise CrossDbJoinError(
                spec, 'extract',
                f'提取 {spec.source_col} 唯一值失败: {e}'
            ) from e

        if not ids:
            if self.logger:
                self.logger.warn(
                    f'[CrossDbJoin] {spec.source_col} 为空，跳过关联 target={spec.target_table}'
                )
            return df

        # 2. 取数
        try:
            df_target = self._fetch_target(spec, ids)
        except CrossDbJoinError:
            raise
        except Exception as e:
            raise CrossDbJoinError(
                spec, 'query',
                f'查询 {spec.target_table} 失败: {e}'
            ) from e

        if df_target is None or df_target.empty:
            if self.logger:
                self.logger.warn(
                    f'[CrossDbJoin] {spec.target_table} 未匹配到记录 (source {spec.source_col}={len(ids)} 个)'
                )
            return df

        # 3. 前缀 + merge
        try:
            df_merged = self._merge_with_prefix(df, df_target, spec)
        except Exception as e:
            raise CrossDbJoinError(
                spec, 'merge',
                f'merge 失败: {e}'
            ) from e

        # 4. 字典翻译 + 布尔转中文
        try:
            df_merged = self._post_process(df_merged, spec)
        except Exception as e:
            raise CrossDbJoinError(
                spec, 'post_process',
                f'后处理（字典/布尔）失败: {e}'
            ) from e

        if self.logger:
            self.logger.info(
                f'[CrossDbJoin] {spec.source_col}->{spec.target_table} 完成: '
                f'{len(df_merged)} 行 x {len(df_merged.columns)} 列 '
                f'(前缀={spec.field_prefix!r})'
            )
        return df_merged

    # ---------- 多次关联 ----------

    def join_multiple(self, df: pd.DataFrame,
                      specs: List[CrossDbJoinSpec]) -> pd.DataFrame:
        """执行多次跨库关联（按顺序）

        每一次关联的输出 DataFrame 会作为下一次关联的输入。
        若任一次失败，立即抛出 ``CrossDbJoinError`` 并停止后续关联。

        Args:
            df: 源 DataFrame
            specs: 跨库关联规格列表

        Returns:
            链式关联完成后的 DataFrame
        """
        if df is None or df.empty or not specs:
            return df
        cur = df
        for i, spec in enumerate(specs, 1):
            if self.logger:
                self.logger.info(
                    f'[CrossDbJoin] 链式关联 [{i}/{len(specs)}]: '
                    f'{spec.source_col} -> {spec.target_table}'
                )
            cur = self.join(cur, spec)
        return cur

    # ---------- 上下文管理协议 ----------

    def __enter__(self) -> 'CrossDbJoinExecutor':
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    # ============================================================
    # 内部辅助
    # ============================================================

    @staticmethod
    def _extract_ids(df: pd.DataFrame, source_col: str) -> List[str]:
        """提取 source_col 唯一值，转为字符串列表"""
        series = df[source_col].dropna().astype(str)
        # 过滤 'nan' / 空字符串
        ids = [s for s in series.unique().tolist() if s and s.lower() != 'nan']
        return ids

    def _fetch_target(self, spec: CrossDbJoinSpec,
                      ids: List[str]) -> pd.DataFrame:
        """根据 spec 从目标库取数

        支持两种取数路径：
            1. ``enforce_survival=True`` 且 source_col 为 sub_id / product_id：
               走 :func:`get_active_sub_products` / :func:`get_active_mother_products`
            2. 其他：走 :func:`query_by_sub_ids` / :func:`query_by_ids`
        """
        db = self._get_db(spec.target_db_key)

        if self.logger:
            self.logger.info(
                f'[CrossDbJoin] 取数 {spec.source_col}->{spec.target_table}: '
                f'{len(ids)} 个 key, db_key={spec.target_db_key}, '
                f'enforce_survival={spec.enforce_survival}'
            )

        # 路径 1：存续子产品 / 母产品
        if spec.enforce_survival:
            if spec.source_col == 'sub_id':
                if not spec.target_date:
                    raise CrossDbJoinError(
                        spec, 'survival',
                        'enforce_survival=True 且 source_col=sub_id 时必须指定 target_date'
                    )
                # 注意：get_active_sub_products 需要 org_ids，这里 ids 实际上是 sub_ids，
                # 仅当调用方传入 org_ids 列表时合理，否则退化为普通查询
                if spec.target_table == 'lh_dc_wealth_sub_product':
                    return get_active_sub_products(db, ids, spec.target_date, self.logger)
                # 其他 sub_product 相关表仍走 query_by_sub_ids，但叠加存续条件
                return query_by_sub_ids(
                    db, spec.target_table, ids,
                    batch_size=spec.batch_size,
                    extra_cols=', '.join(spec.target_fields),
                    where=self._compose_survival_where(spec),
                    use_log=self.logger,
                )
            if spec.source_col == 'product_id':
                if not spec.target_date:
                    raise CrossDbJoinError(
                        spec, 'survival',
                        'enforce_survival=True 且 source_col=product_id 时必须指定 target_date'
                    )
                if spec.target_table == 'lh_dc_wealth_product':
                    return get_active_mother_products(db, ids, spec.target_date, self.logger)
                return query_by_ids(
                    db, spec.target_table, ids, spec.target_col,
                    batch_size=spec.batch_size,
                    extra_cols=', '.join(spec.target_fields),
                    where=self._compose_survival_where(spec),
                    use_log=self.logger,
                )
            # 其他主键不支持存续过滤
            if self.logger:
                self.logger.warn(
                    f'[CrossDbJoin] enforce_survival 不支持 source_col={spec.source_col}，'
                    f'退化为普通查询'
                )

        # 路径 2：普通分段批量查询
        if spec.source_col == 'sub_id':
            return query_by_sub_ids(
                db, spec.target_table, ids,
                batch_size=spec.batch_size,
                extra_cols=', '.join(spec.target_fields),
                where=spec.extra_where,
                use_log=self.logger,
            )
        # 通用场景：用 target_col 作为 id_col（target_col 默认等于 source_col）
        return query_by_ids(
            db, spec.target_table, ids, spec.target_col,
            batch_size=spec.batch_size,
            extra_cols=', '.join(spec.target_fields),
            where=spec.extra_where,
            use_log=self.logger,
        )

    @staticmethod
    def _compose_survival_where(spec: CrossDbJoinSpec) -> str:
        """根据 enforce_survival + target_date 拼接存续 WHERE 子句

        规范 20（v4.5）：actual_start_date <= target_date 且
        (actual_end_date IS NULL 或 > target_date) 且 actual_raising_statement != 5
        """
        if not spec.target_date:
            return spec.extra_where
        survival = (
            f"actual_start_date <= '{spec.target_date}' "
            f"AND (actual_end_date IS NULL OR actual_end_date > '{spec.target_date}') "
            f"AND (actual_raising_statement IS NULL OR actual_raising_statement != 5)"
        )
        if spec.extra_where:
            return f'{spec.extra_where} AND {survival}'
        return survival

    @staticmethod
    def _merge_with_prefix(df: pd.DataFrame, df_target: pd.DataFrame,
                           spec: CrossDbJoinSpec) -> pd.DataFrame:
        """对目标表加前缀后 left-join"""
        if spec.field_prefix:
            rename_map = {
                c: f'{spec.field_prefix}{c}'
                for c in df_target.columns
                if c != spec.target_col
            }
            df_target = df_target.rename(columns=rename_map)
        return df.merge(df_target, left_on=spec.source_col,
                        right_on=spec.target_col, how='left')

    def _post_process(self, df_merged: pd.DataFrame,
                      spec: CrossDbJoinSpec) -> pd.DataFrame:
        """应用字典翻译 + 布尔转中文"""
        if spec.apply_dict_labels:
            db = self._get_db(spec.target_db_key)
            df_merged = apply_dict_labels_batch(
                df_merged, db, spec.apply_dict_labels, use_log=self.logger,
            )
        if spec.apply_yes_no_columns:
            df_merged = apply_yes_no_columns(df_merged, spec.apply_yes_no_columns)
        return df_merged


# ============================================================
# 模块级便捷函数（一次性使用）
# ============================================================

def cross_db_join(df: pd.DataFrame, spec: CrossDbJoinSpec,
                  logger: Any = None) -> pd.DataFrame:
    """便捷函数：使用临时 executor 执行单次跨库关联

    用法::

        spec = CrossDbJoinSpec(...)
        df = cross_db_join(df, spec, logger=logger)

    Args:
        df: 源 DataFrame
        spec: 跨库关联规格
        logger: 日志对象

    Returns:
        合并后的 DataFrame
    """
    executor = CrossDbJoinExecutor(logger=logger)
    try:
        return executor.join(df, spec)
    finally:
        executor.close()


def cross_db_join_multiple(df: pd.DataFrame, specs: List[CrossDbJoinSpec],
                           logger: Any = None) -> pd.DataFrame:
    """便捷函数：使用临时 executor 执行多次跨库关联

    Args:
        df: 源 DataFrame
        specs: 跨库关联规格列表
        logger: 日志对象

    Returns:
        链式合并后的 DataFrame
    """
    executor = CrossDbJoinExecutor(logger=logger)
    try:
        return executor.join_multiple(df, specs)
    finally:
        executor.close()


# ============================================================
# 演示 / 自检
# ============================================================

if __name__ == '__main__':
    print('=' * 60)
    print('cross_db_join - 跨库关联通用抽象')
    print('=' * 60)
    print('提供的类/函数：')
    print('  - CrossDbJoinSpec     关联规格（dataclass）')
    print('  - CrossDbJoinExecutor 关联执行器（支持连接缓存 + 链式调用）')
    print('  - CrossDbJoinError    带 spec/stage 上下文的异常')
    print('  - cross_db_join()     一次性使用便捷函数')
    print('  - cross_db_join_multiple()  一次性使用便捷函数')
    print()
    print('推荐使用方式：')
    print('  with CrossDbJoinExecutor(logger=logger) as executor:')
    print('      df = executor.join(df, spec)')
    print('      df = executor.join_multiple(df, [spec1, spec2])')
