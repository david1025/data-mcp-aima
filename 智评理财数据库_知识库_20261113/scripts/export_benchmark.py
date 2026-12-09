#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
export_benchmark - 业绩比较基准导出模块（v1.6.0）

版本: v1.6.0
创建日期: 2026-08-13
最后更新: 2026-10-09（版本元数据对齐）
修订历史:
  v1.0 (2026-08-13): 首版，实现业绩比较基准业务主题的导出入口
  v1.1 (2026-08-13): 对齐《AI导出任务执行流程指南.md》：
      1. 导出入口内嵌 check_mandatory_gate() 强制门禁（杜绝绕过 dispatch）
      2. 应用固定导出样式（表头 #4472C4 蓝底白字 + 金额/日期/整数格式）
      3. 生成导出概览（Excel 内嵌"导出概览"sheet + 独立 MD 文件）
      4. 导出完成后自动触发数据检查（规范 36，默认不可跳过）
      5. 文件命名与输出路径遵循规范 37/38/39（path_manager）
  v1.2 (2026-08-13): 同步 benchmark_utils v1.1 日期筛选修正——
      benchmark_end_date 为空（NULL）表示基准仍在生效，时点/区间过滤
      改为 benchmark_end_date IS NULL OR benchmark_end_date >= 边界
  v1.3 (2026-08-20): 汇总导出新增子产品实际成立日期（actual_start_date）——
      通过 LEFT JOIN lh_dc_wealth_sub_product 联查，作为检查规则 R077
      "业绩比较基准生效日期 ≥ 子产品实际成立日期"的前置数据
  v1.4 (2026-09-08): 与通用导出规范对齐（修复归因问题）：
      1. 主数据 sheet 统一命名「数据底稿」（export_sheet_constants.MAIN_DATA_SHEET_NAME，
         禁止硬编码私有 sheet 名；历史「业绩比较基准/数值型业绩比较基准/指数型业绩比较基准」废弃）
      2. 汇总表列名中文化（SUMMARY_CN_HEADER_MAP）并只保留 10 个业务交付列，
         剔除库内技术字段 benchmark_id（详情ID）/ valid（是否有效）及内部 id/create_time/update_time
      3. 字典原地中文转义：benchmark_form / official_benchmark_form 中文回填原列，
         不再保留数字原值、不再输出英文标签列
      4. 修复 benchmark_utils.query_benchmark_summary 联查列清单 sub_id 字段歧义(1052)：
         指定列清单时统一加 b./s. 别名前缀
      5. 汇总导出检查唯一性复合键随中文交付列调整为
         子产品ID+业绩比较基准生效日期+业绩比较基准结束日期
  v1.5 (2026-09-10): K4 落链——export_benchmark_summary 时点统计接入
      benchmark_utils.select_effective_benchmark_per_product(as_of_date=stat_date)，
      强制"每产品唯一取统计时点生效档"（§统计底稿口径 规则 4 / R085）
  v1.6 (2026-09-11): 可选派生字段——按用户确认（确认项「是否导出打包价」，source='user'）
      在汇总导出中追加「打包价下限/中枢/上限（%）」三列
      （= 业绩比较基准下限/中枢/上限 + 固定管理费 + 托管费 + 销售费，规范 40.9）；
      实现 packing_price_utils.enrich_packing_price，门禁 require_packing_price_export。
      默认不追加（未确认/否/batch 均不追加，向后兼容）。

功能：
  1. export_benchmark_summary()：导出业绩比较基准汇总数据（核心，常规业务场景入口）
     - 按统计时间类型（时点/区间）严格筛选日期
     - 强制包含 benchmark_form + official_benchmark_form，并按系统字典表中文转义
  2. export_benchmark_numeric()：导出数值型业绩比较基准明细
     （仅当用户明确指定需要单独查询数值型业绩比较基准详细结果时启用）
  3. export_index_benchmark()：解析并导出指数型业绩比较基准公式
     （仅用于结构化公式解析查询，常规查询无需启用）

数据源（基础数据库 lh_dc_wealth_investment）：
  - lh_dc_wealth_benchmark_summary     业绩比较基准汇总表（核心）
  - lh_dc_wealth_benchmark_numeric     数值型业绩比较基准历史数据表
  - lh_dc_wealth_benchmark_index       指数型业绩比较基准历史数据表
  - lh_dc_wealth_benchmark_floating    指数型业绩比较基准浮动部分表

执行约束（以《AI导出任务执行流程指南.md》为准）：
  - 任务执行必须走 dispatch() 路由（scripts/batch/adapters/benchmark.py 适配器）；
    禁止在任务脚本中绕过 dispatch() 直接调用本模块导出函数。
  - 本模块导出函数内嵌 check_mandatory_gate()，必填确认项未全部确认时直接拦截。

使用方式：
    from export_benchmark import export_benchmark_summary
    df = export_benchmark_summary(
        stat_type='point',
        stat_date='2026-06-30',
        output_path='exports/业绩比较基准_导出_20260813.xlsx',
    )
"""

__version__ = '1.6.0'

import importlib.util
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict

import pandas as pd

# 统一引导：通过 kb_path 收敛项目与 scripts 依赖
_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parents[0]
_KB_PATH_FILE = _PROJECT_ROOT / 'scripts' / 'kb_path.py'
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: F401,E402

import mydb_module as mm

import benchmark_utils as bu
import packing_price_utils as ppu


# ============================================================
# 配置常量
# ============================================================

DB_NAME = bu.DB_NAME

# 业绩比较基准汇总表默认导出字段（业务交付字段，含统一规范强制字段）
# 注：benchmark_id（详情ID）/ valid（有效性）为库内技术字段：valid 仅用于 WHERE valid=1 过滤、
#     benchmark_id 仅用于详情/索引关联，均不进入交付底稿（v1.4 剔除）。
DEFAULT_SUMMARY_COLUMNS = [
    'sub_id',
    'benchmark_start_date',
    'benchmark_end_date',
    'benchmark_form',
    'official_benchmark_form',
    'benchmark_min',
    'benchmark_middle',
    'benchmark_max',
    'conclusion',
    # v1.5 新增：LEFT JOIN 子产品表联查实际成立日期，供 R077
    # "业绩比较基准生效日期 ≥ 子产品实际成立日期"检查使用
    'actual_start_date',
]

# 统一主数据 sheet 名（规范：通用导出文件要求模板 / export_sheet_constants，
# 禁止硬编码私有 sheet 名；本主题历史 sheet 名「业绩比较基准」已废弃）
try:
    from export_sheet_constants import MAIN_DATA_SHEET_NAME as _MAIN_DATA_SHEET_NAME
except Exception:  # pragma: no cover - 兜底
    _MAIN_DATA_SHEET_NAME = '数据底稿'
MAIN_DATA_SHEET_NAME = _MAIN_DATA_SHEET_NAME

# 汇总表对外交付中文列名映射（数据底稿列名中文化，口径与
# check_rules/benchmark_rules.py 兼容名及《基础数据库_字典.md》中文含义一致）
SUMMARY_CN_HEADER_MAP = {
    'sub_id': '子产品ID',
    'benchmark_start_date': '业绩比较基准生效日期',
    'benchmark_end_date': '业绩比较基准结束日期',
    'benchmark_form': '业绩比较基准类型',
    'official_benchmark_form': '业绩比较基准类型-监管',
    'benchmark_min': '业绩比较基准下限（%）',
    'benchmark_middle': '业绩比较基准中枢（%）',
    'benchmark_max': '业绩比较基准上限（%）',
    'conclusion': '业绩比较基准公式',
    'actual_start_date': '产品实际成立日期',
}


def to_deliverable_summary_df(df: pd.DataFrame) -> pd.DataFrame:
    """汇总表对外交付格式（数据底稿用）：
      1) 字典值原地中文转义：benchmark_form / official_benchmark_form 不再保留数字原值
         （translate_benchmark_forms 产生的中文标签列回填后删除）；
      2) 列名按 SUMMARY_CN_HEADER_MAP 中文化并只保留业务交付字段顺序
         （不含库内技术字段 benchmark_id/valid；valid 以 SQL 过滤，benchmark_id 不交付）。
    返回新 DataFrame；英文原始列与中文标签列均不进入交付结果。
    """
    work = df.copy()
    for src, lab in (('benchmark_form', 'benchmark_form_label'),
                     ('official_benchmark_form', 'official_benchmark_form_label')):
        if src in work.columns and lab in work.columns:
            lbl = work[lab].map(
                lambda x: '' if x is None or str(x).strip() == '' else str(x).strip())
            src_s = work[src].map(lambda x: '' if x is None else x)
            # 已转出中文的用中文回填；未转出（空标签）保留原值
            work[src] = pd.Series([
                (v if isinstance(v, str) and v else o)
                for v, o in zip(lbl.tolist(), src_s.tolist())
            ], index=work.index)
        work.drop(columns=[lab], inplace=True, errors='ignore')

    remap = SUMMARY_CN_HEADER_MAP
    work.rename(columns=remap, inplace=True)
    # 业务交付列顺序（等同 DEFAULT_SUMMARY_COLUMNS，转中文后）
    order = [remap[c] for c in DEFAULT_SUMMARY_COLUMNS if remap[c] in work.columns]
    order = [c for c in order if c in work.columns]
    # v1.6：按用户确认追加的打包价三列（已为中文列名）追加在末尾，避免被裁剪
    order += [c for c in ppu.PACKING_PRICE_COLUMNS.values()
              if c in work.columns and c not in order]
    return work[order].reset_index(drop=True)


# ============================================================
# 固定导出样式（与 query_engine.export_unified_excel / export_overview 完全一致）
#   样式为全局固定规范（见 通用导出文件要求模板.md），任何主题不得自行变更。
# ============================================================
EXPORT_HEADER_FILL_COLOR = '4472C4'   # 表头蓝底（与统一导出引擎一致）
EXPORT_HEADER_FONT_COLOR = 'FFFFFF'   # 表头白字（加粗）
EXPORT_DATE_NUMBER_FORMAT = 'yyyy-mm-dd'      # 日期列
EXPORT_AMOUNT_NUMBER_FORMAT = '0.00'          # 金额列
EXPORT_INT_NUMBER_FORMAT = '0'                # 整数列

# 日期列（业绩比较基准主题）
EXPORT_DATE_COLS = {
    'benchmark_start_date', 'benchmark_end_date',
    'actual_start_date',   # v1.5 新增：子产品实际成立日期（R077 检查前置数据）
    'execution_date',
}
# 整数列（业绩比较基准主题）
EXPORT_INT_COLS = {
    'valid', 'is_range', 'open_ended_type',
}


def _apply_standard_excel_style(wb, sheet_name: str, columns: List[str],
                                header_row: int = 1):
    """应用固定导出样式。

    与 query_engine.export_unified_excel / export_overview 的固定样式保持一致：
      - 表头行（header_row，1-indexed）：蓝底 #4472C4 + 白色加粗字体
      - 日期列：number_format = 'yyyy-mm-dd'
      - 整数列：number_format = '0'
    """
    from openpyxl.styles import Font, PatternFill

    ws = wb[sheet_name]
    header_font = Font(bold=True, color=EXPORT_HEADER_FONT_COLOR)
    header_fill = PatternFill('solid', fgColor=EXPORT_HEADER_FILL_COLOR)

    # 1) 表头行样式
    for j in range(1, len(columns) + 1):
        cell = ws.cell(row=header_row, column=j)
        cell.font = header_font
        cell.fill = header_fill

    # 2) 数据区数字格式（仅需设置的列）
    col_formats = {}
    for j, col in enumerate(columns, start=1):
        if col in EXPORT_DATE_COLS:
            col_formats[j] = EXPORT_DATE_NUMBER_FORMAT
        elif col in EXPORT_INT_COLS:
            col_formats[j] = EXPORT_INT_NUMBER_FORMAT
    for j, fmt in col_formats.items():
        for row in range(header_row + 1, ws.max_row + 1):
            cell = ws.cell(row=row, column=j)
            cell.number_format = fmt


# ============================================================
# 导出入口
# ============================================================

def _check_gate():
    """内嵌强制门禁（v2.2 加固）：必填确认项未全部确认时拦截导出。"""
    try:
        from confirmation_checklist import check_mandatory_gate as _check_mandatory_gate
        _gate_passed, _gate_unconfirmed = _check_mandatory_gate()
        if not _gate_passed:
            raise RuntimeError(
                '业绩比较基准导出门禁拦截：以下必填确认项尚未由用户显式确认，'
                '请通过 AskUserQuestion 确认后调用 register_confirmed_with_value 注册，'
                f'未确认项：{_gate_unconfirmed}'
            )
    except RuntimeError:
        raise
    except ImportError:
        pass  # 确认模块不可用时（非 AI 调用环境）不阻断


def _open_db(db=None):
    """获取数据库连接；返回 (db, owns_db)。"""
    if db is None:
        _conn = mm.CMyDb(dbname=DB_NAME)
        _conn.connect_db()
        return _conn, True
    return db, False


def _write_excel(df: pd.DataFrame, sheet_name: str, output_path: str,
                 use_log=None, overview_config: Optional[Dict] = None,
                 user_requirement: Optional[Dict] = None) -> Optional[str]:
    """按固定样式落盘 Excel，并生成导出概览（Excel 内嵌"导出概览"sheet + 独立 MD 文件）。

    Returns:
        str | None: 导出概览 MD 文件路径（生成失败时为 None）
    """
    overview_md = None
    with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name=sheet_name, index=False)

        # 应用固定导出样式（表头蓝底白字 + 日期/整数格式）
        try:
            _apply_standard_excel_style(writer.book, sheet_name, list(df.columns), header_row=1)
        except Exception:
            if use_log:
                use_log.warn('  固定样式应用失败（不影响数据）')

        # 写入 header_row 元数据，供检查端 _detect_header_row_from_metadata 读取
        try:
            writer.book.properties.title = (
                f'header_row=1;protocol_version=v2.2;'
                f'generated_at={datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'
            )
        except Exception:
            pass

        # 生成导出概览（Excel 内嵌"导出概览"sheet + 独立 MD 文件）
        try:
            from export_overview import generate_and_save_overview
            _overview, overview_md = generate_and_save_overview(
                config=overview_config or {},
                df_summary=df,
                output_path=output_path,
                wb=writer.book,
                user_requirement=user_requirement or {},
            )
            if use_log:
                use_log.info(f'  已生成导出概览: {overview_md}')
        except Exception as e:
            if use_log:
                use_log.warn(f'  导出概览生成失败（不影响导出）: {e}')

        # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
        # 注意：需在导出概览之后插入（概览会插到第 0 位），保证声明页置顶
        try:
            from disclaimer_sheet import add_disclaimer_sheet
            add_disclaimer_sheet(writer.book)
        except Exception as e:
            if use_log:
                use_log.warn(f'  法律声明页生成失败（不影响导出）: {e}')

    if use_log:
        use_log.info(f'  已保存: {output_path}')
    return overview_md


def _run_auto_check(output_path: str, sheet_name: str, requirement_spec: Dict,
                    use_log=None):
    """导出完成后自动触发数据检查（规范 36，默认不可跳过）。"""
    try:
        from data_check_analyzer import run_data_check
        if use_log:
            use_log.info('  规范 36：导出完成，自动触发数据检查分析...')
        # 检查文件名 = {export_name}_检查_{导出时间戳}（与导出同前缀、同时间戳）
        _out_base = os.path.basename(output_path)
        _m_export = re.match(r'^(.*?)_导出_(\d{14})\.(xlsx|xlsm)$', _out_base)
        if _m_export:
            _check_base = f'{_m_export.group(1)}_检查'
            _check_ts = _m_export.group(2)
        else:
            _check_base = os.path.splitext(_out_base)[0]
            _check_ts = None
        _check_report = run_data_check(
            data_file_path=output_path,
            sheet_name=sheet_name,
            requirement_spec=requirement_spec,
            output_dir=os.path.dirname(output_path) or '.',
            report_filename_base=_check_base,
            appendix_filename_base=f'{_check_base}附表',
            timestamp=_check_ts,
            logger=use_log,
        )
        if _check_report and getattr(_check_report, 'report_path', None):
            if use_log:
                use_log.info(f'  数据检查完成: {_check_report.report_path}')
    except Exception as e:
        if use_log:
            use_log.warn(f'  数据检查失败（不影响主数据）: {e}')


def _build_overview_config(stat_type, stat_date, period_start, period_end):
    """构建导出概览 config（与检查报告"导出概览"段共用）。"""
    if stat_type == bu.STATS_TYPE_POINT:
        return {
            'stat_type': '时点',
            'stat_date': stat_date,
        }
    return {
        'stat_type': '区间',
        'period_start': period_start,
        'period_end': period_end,
    }


def export_benchmark_summary(db=None, stat_type: Optional[str] = None,
                             stat_date: Optional[str] = None,
                             period_start: Optional[str] = None,
                             period_end: Optional[str] = None,
                             extra_where: Optional[str] = None,
                             columns: Optional[List[str]] = None,
                             output_path: Optional[str] = None,
                             use_log=None,
                             pre_write_enrich=None) -> pd.DataFrame:
    """业绩比较基准汇总数据导出（核心，常规业务场景入口）。

    统一规范：
      - 强制字段：所有业绩比较基准数据导出必须包含 benchmark_form 与
        official_benchmark_form 两个字段
      - 数据转义：上述两个字段的值必须根据系统字典表
        lh_dc_wealth_constant_dict 做中文转义处理，确保导出结果可读性
      - 日期筛选：按统计时间类型（时点/区间）严格执行
      - 执行约束：内嵌强制门禁（check_mandatory_gate）+ 固定样式 + 导出概览 + 自动数据检查

    Args:
        db: CMyDb 数据库连接（None 时自动创建）
        stat_type: 统计时间类型（bu.STATS_TYPE_POINT=时点 / bu.STATS_TYPE_INTERVAL=区间）
        stat_date: 统计日期（时点类型）
        period_start / period_end: 统计周期起止日期（区间类型）
        extra_where: 附加筛选条件（不含 AND）
        columns: 导出字段列表（None = DEFAULT_SUMMARY_COLUMNS）
        output_path: 导出文件路径（None = 不落盘，仅返回 DataFrame）
        use_log: 日志对象（可选）
        pre_write_enrich: 可选落盘前钩子 callable(deliver_df)->DataFrame；
            用于在写 Excel 前对交付底稿做附加列合并（如拼接基础信息），
            默认 None（不改变既有行为）

    Returns:
        DataFrame: 含中文标签列的汇总表导出结果
    """
    # 执行约束：内嵌强制门禁（指南 §8.3 v2.2 加固）
    _check_gate()

    conn, owns_db = _open_db(db)
    try:
        df = bu.query_benchmark_summary(
            conn,
            stat_type=stat_type,
            stat_date=stat_date,
            period_start=period_start,
            period_end=period_end,
            extra_where=extra_where,
            columns=columns or DEFAULT_SUMMARY_COLUMNS,
            include_actual_start_date=True,   # v1.5：联查子产品实际成立日期（R077 检查前置数据）
        )
        # K4（2026-09-10）：时点统计一律收敛为"统计时点生效档"，每产品唯一一条
        #   —— 《业绩比较基准导出底层逻辑.md》§统计底稿口径 规则 4；对应检查规则 R085
        if stat_type == bu.STATS_TYPE_POINT and stat_date:
            _rows_before = len(df)
            df = bu.select_effective_benchmark_per_product(df, as_of_date=stat_date)
            if use_log and len(df) != _rows_before:
                use_log.info(
                    f'  K4: 按时点 {stat_date} 收敛每产品生效基准，'
                    f'{_rows_before} -> {len(df)} 行')
        # 统一规范：强制字段校验 + 汇总表必备字段校验 + 字典中文转义
        bu.ensure_mandatory_export_fields(df)
        # v1.1 新增：汇总表导出必须包含下限/中枢/上限/公式
        bu.ensure_summary_mandatory_fields(df)
        df = bu.translate_benchmark_forms(df, conn, use_log=use_log)
        # v1.3 统一规范：汇总表字段按表结构顺序重排（字典转义标签列追加末尾）
        df = bu.reorder_summary_columns(df)

        # v1.6（可选）：按用户确认（确认项「是否导出打包价」，source='user'）追加打包价三列
        packing_price_added = False
        if ppu.is_packing_price_export_requested():
            ppu.require_packing_price_export(True)
            df = ppu.enrich_packing_price(
                df, conn,
                as_of_date=stat_date if stat_type == bu.STATS_TYPE_POINT else None,
                use_log=use_log,
            )
            packing_price_added = True
            if use_log:
                use_log.info('  已按用户确认追加打包价（下限/中枢/上限）')

        if output_path:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            overview_config = _build_overview_config(stat_type, stat_date,
                                                     period_start, period_end)
            user_requirement = {
                '原始需求': (
                    f'导出业绩比较基准汇总；统计时间类型='
                    f'{"时点" if stat_type == bu.STATS_TYPE_POINT else "区间"}'
                    + (f'；统计日期={stat_date}' if stat_date else '')
                    + (f'；统计周期={period_start}~{period_end}' if period_start else '')
                    + ('；追加打包价（下限/中枢/上限）' if packing_price_added else '')
                ),
                '选项设置': f'stat_type={stat_type}; stat_date={stat_date}; '
                           f'period_start={period_start}; period_end={period_end}; '
                           f'include_packing_price={packing_price_added}',
            }
            # v1.4 修复：主数据 sheet 统一命名「数据底稿」+ 中文列名 + 字典原地转义
            deliver_df = to_deliverable_summary_df(df)
            if pre_write_enrich is not None:
                deliver_df = pre_write_enrich(deliver_df)
            _write_excel(deliver_df, MAIN_DATA_SHEET_NAME, output_path,
                         use_log=use_log,
                         overview_config=overview_config,
                         user_requirement=user_requirement)
            # 导出完成后自动触发数据检查（指南 §2 Step 7/8）
            _run_auto_check(
                output_path, MAIN_DATA_SHEET_NAME,
                {
                    'product_scope': overview_config,
                    'uniqueness_fields': [
                        '子产品ID', '业绩比较基准生效日期', '业绩比较基准结束日期',
                    ],
                    'overview_config': overview_config,
                },
                use_log=use_log,
            )

        return df
    finally:
        if owns_db:
            try:
                conn.condb.close()
            except Exception:
                pass


def export_benchmark_numeric(db=None, sub_ids: Optional[List[str]] = None,
                             execution_date: Optional[str] = None,
                             output_path: Optional[str] = None,
                             use_log=None) -> pd.DataFrame:
    """数值型业绩比较基准明细导出。

    使用条件：仅当用户明确指定需要单独查询数值型业绩比较基准的详细结果时启用。
    数据内容：提供数值型业绩比较基准特有的详细字段信息，
    包括但不限于持有期限、购买金额等专属属性。

    Args:
        db: CMyDb 数据库连接（None 时自动创建）
        sub_ids: 子产品 ID 列表（None = 全部）
        execution_date: 执行日期（精确匹配）
        output_path: 导出文件路径（None = 不落盘）
        use_log: 日志对象（可选）

    Returns:
        DataFrame: 数值型业绩比较基准明细（含 open_ended_type 中文标签）
    """
    # 执行约束：内嵌强制门禁（指南 §8.3 v2.2 加固）
    _check_gate()

    conn, owns_db = _open_db(db)
    try:
        df = bu.query_benchmark_numeric(conn, sub_ids=sub_ids,
                                        execution_date=execution_date)
        if 'open_ended_type' in df.columns:
            df = bu.translate_open_ended_type(df)

        if output_path:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            overview_config = {
                'stat_type': '数值型明细',
                'execution_date': execution_date,
            }
            user_requirement = {
                '原始需求': f'导出数值型业绩比较基准明细；执行日期={execution_date or "不限"}',
                '选项设置': f'sub_ids={sub_ids}; execution_date={execution_date}',
            }
            _write_excel(df, MAIN_DATA_SHEET_NAME, output_path,
                         use_log=use_log,
                         overview_config=overview_config,
                         user_requirement=user_requirement)
            _run_auto_check(
                output_path, MAIN_DATA_SHEET_NAME,
                {'product_scope': overview_config,
                 'uniqueness_fields': ['sub_id', 'execution_date']},
                use_log=use_log,
            )

        return df
    finally:
        if owns_db:
            try:
                conn.condb.close()
            except Exception:
                pass


def export_index_benchmark(db=None, sub_ids: Optional[List[str]] = None,
                           execution_date: Optional[str] = None,
                           index_name_map: Optional[Dict] = None,
                           output_path: Optional[str] = None,
                           use_log=None) -> pd.DataFrame:
    """指数型业绩比较基准公式解析导出。

    使用范围：仅用于指数型业绩比较基准的结构化公式解析查询
    （例如明确需要查询涉及的指数构成时），常规查询无需启用。
    实现规范（benchmark_utils）：
      - lh_dc_wealth_benchmark_index：按序号（serial_number）对结果有序拼接，
        按 index_id × weight_value 的方式求和，is_range 判断下限/上限属性
      - lh_dc_wealth_benchmark_floating：存储上下限需额外添加的浮动调整值，
        存储值已×100，使用时需注意还原计算
      - weight_value 存储时已×100，为空默认 100

    Args:
        db: CMyDb 数据库连接（None 时自动创建）
        sub_ids: 子产品 ID 列表（None = 全部）
        execution_date: 执行日期（精确匹配）
        index_name_map: 指数名称映射 {index_id: 指数名称}（可选）
        output_path: 导出文件路径（None = 不落盘）
        use_log: 日志对象（可选）

    Returns:
        DataFrame: 指数型业绩比较基准解析结果
    """
    # 执行约束：内嵌强制门禁（指南 §8.3 v2.2 加固）
    _check_gate()

    conn, owns_db = _open_db(db)
    try:
        df = bu.query_index_benchmark(conn, sub_ids=sub_ids,
                                      execution_date=execution_date,
                                      index_name_map=index_name_map)

        if output_path:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            overview_config = {
                'stat_type': '指数型公式解析',
                'execution_date': execution_date,
            }
            user_requirement = {
                '原始需求': f'导出指数型业绩比较基准公式解析；执行日期={execution_date or "不限"}',
                '选项设置': f'sub_ids={sub_ids}; execution_date={execution_date}',
            }
            _write_excel(df, MAIN_DATA_SHEET_NAME, output_path,
                         use_log=use_log,
                         overview_config=overview_config,
                         user_requirement=user_requirement)
            _run_auto_check(
                output_path, MAIN_DATA_SHEET_NAME,
                {'product_scope': overview_config,
                 'uniqueness_fields': ['sub_id']},
                use_log=use_log,
            )

        return df
    finally:
        if owns_db:
            try:
                conn.condb.close()
            except Exception:
                pass


# ============================================================
# CLI 入口
# ============================================================

def main():
    """命令行入口"""
    import argparse
    import my_log

    parser = argparse.ArgumentParser(description='业绩比较基准导出 v1.1')
    parser.add_argument('--type', choices=['summary', 'numeric', 'index'],
                        default='summary', help='导出类型（summary=汇总[核心] / numeric=数值型 / index=指数型公式）')
    parser.add_argument('--stat-type', choices=[bu.STATS_TYPE_POINT, bu.STATS_TYPE_INTERVAL],
                        default=bu.STATS_TYPE_POINT, help='统计时间类型（point=时点 / interval=区间）')
    parser.add_argument('--stat-date', default=None, help='统计日期（时点类型）')
    parser.add_argument('--period-start', default=None, help='统计周期开始日期（区间类型）')
    parser.add_argument('--period-end', default=None, help='统计周期结束日期（区间类型）')
    parser.add_argument('--execution-date', default=None, help='执行日期（numeric/index 类型）')
    parser.add_argument('--sub-ids', nargs='+', default=None, help='子产品 ID 列表')
    parser.add_argument('--output', default=None, help='导出文件路径')

    args = parser.parse_args()
    logger = my_log.MyLogger(name=f'benchmark_v1_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    print('=' * 70)
    print('业绩比较基准导出 v1.1')
    print('=' * 70)

    if args.type == 'summary':
        df = export_benchmark_summary(
            stat_type=args.stat_type,
            stat_date=args.stat_date,
            period_start=args.period_start,
            period_end=args.period_end,
            output_path=args.output,
            use_log=logger,
        )
    elif args.type == 'numeric':
        df = export_benchmark_numeric(
            sub_ids=args.sub_ids,
            execution_date=args.execution_date,
            output_path=args.output,
            use_log=logger,
        )
    else:
        df = export_index_benchmark(
            sub_ids=args.sub_ids,
            execution_date=args.execution_date,
            output_path=args.output,
            use_log=logger,
        )

    print()
    print('=' * 70)
    print('导出完成')
    print(f'  总行数: {len(df)}')
    print(f'  字段数: {len(df.columns)}')
    return df


if __name__ == '__main__':
    main()
