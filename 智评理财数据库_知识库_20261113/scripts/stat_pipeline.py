#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
stat_pipeline - 数据统计前置流程编排

版本: v1.4.0
最后更新: 2026-10-09（版本元数据对齐）
创建日期: 2026-08-26

职责：
  承接「数据统计前置流程」——先判断上下文中是否已存在指定数据底稿（数据底稿检测），
  存在则直接基于底稿执行统计；不存在则自动触发数据导出任务（zhiping-data-export 技能），
  生成数据底稿后再进入统计。本模块为整个统计链路的编排入口。

前置流程（三段式）：
  Step1 数据底稿检测 detect_data_draft()：
     按优先级从会话上下文/显式引用/文件路径中识别数据底稿；
  Step2 导出触发 build_export_trigger() / ensure_data_draft()：
     检测不到底稿时，构造 ExportTrigger（含技能名 zhiping-data-export、原因、
     建议任务上下文、目标路径），交由调用方（TRAE 主 Agent）触发导出技能；
  Step3 统计执行 run_statistics()：
     底稿就绪后加载为 DataFrame，交由用户指定的建表处理器生成统计表，
     依次应用排序规则（stat_sort_rules）与表格格式（stat_table_format），落盘。

接口速览：
  DataDraft / ExportTrigger / DraftNotReadyError
  detect_data_draft(context, draft_path=None)
  load_data_draft(draft)
  is_export_artifact(path) / is_full_export_artifact(path)   # v1.5：标准产物 / 完整标准产物校验
  DRAFT_SOURCE_EXISTING / DRAFT_SOURCE_NEW_EXPORT / DRAFT_SOURCE_OPTIONS  # v1.5：统计底稿来源二选一
  build_export_trigger(context, draft_path=None)
  ensure_data_draft(context, draft_path=None, export_trigger_fn=None, logger=None)
  run_statistics(context, ...)
  # v1.3：统计衍生字段强制落入数据底稿
  DerivedFieldNotInDraftError / ensure_draft_has_derived_fields(df, derived_fields, logger=None)
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import pandas as pd

# 统一引导：scripts/ 根目录模块导入共享模块前必须经 kb_path 引导
import importlib.util
import os
import sys

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_THIS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

from stat_engine import StatError, describe
from stat_sort_rules import SortSelection, apply_sort
from stat_table_format import (
    StatTable,
    LAYOUT_SEPARATE_SHEETS,
    LAYOUT_VERTICAL,
    LAYOUT_HORIZONTAL,
    write_stat_tables,
)
from export_sheet_constants import find_main_data_sheet

__version__ = '1.4.0'  # v1.4 强制 require_export_provenance=True；v1.5 统计底稿来源二选一 + is_full_export_artifact；v1.3 统计衍生字段强制落入数据底稿；v1.6 交互式「统计输出方式」强制确认（StatsConfirmationRequiredError）

# 默认触发的数据导出技能
DEFAULT_EXPORT_SKILL = 'zhiping-data-export'


# ============================================================
# 统计衍生字段强制落入数据底稿（客户统计时新增字段的统一约束）
# ------------------------------------------------------------
# 规则（强制，不可绕过）：
#   凡客户统计时新增/构造的专属统计字段（例如「8月份最大回撤（%）」），
#   必须追加为数据底稿 DataFrame 的列，并经 export_unified_excel 落盘，
#   使其出现在标准导出产物的『数据底稿』sheet 中；
#   不得只存在于『统计结果』sheet 或内存统计表而遗漏于数据底稿。
# 新增字段的来源（举例）：统计口径由多个既有指标组合/回填而成
#   （如 8 月份最大回撤 = 近1月最大回撤优先、本月以来最大回撤兜底填充）。
# 伴生统计日期字段（强制）：
#   - 依据《净值计算指标导出底层逻辑.md》§5.1/§5.3/§13.2：每个导出指标均须
#     携带其"统计日期"字段（如 「近1月最大回撤（%）」→「最大回撤统计日期」），
#     且统计日期列应紧跟其指标列之前；
#   - 因此凡因组合/回填构造的衍生指标，其对应的统计日期列也必须一并入底稿
#     （如 8月份最大回撤 配套「最大回撤统计日期」= 取被采用回撤值来源的计算日期）。
#   - 此类"指标统计日期"伴生列同样纳入 derived_fields 强制校验清单。
# ============================================================


class DerivedFieldNotInDraftError(Exception):
    """统计衍生字段缺失于数据底稿：用户额外要求的统计字段必须落入『数据底稿』sheet。"""


def ensure_draft_has_derived_fields(df, derived_fields, logger=None):
    """强制校验：用户额外要求的统计衍生字段（含伴随的指标统计日期列）必须存在于数据底稿 DataFrame 列中。

    在统计任务脚本合并标准数据底稿（df_summary）后、调用 export_unified_excel 落盘前调用。
    若缺失任一衍生字段，立即抛出 DerivedFieldNotInDraftError，强制要求拼入底稿后重新导出，
    从而保证新增字段不会只出现在『统计结果』sheet 而漏出『数据底稿』sheet。

    强制覆盖范围（两类均不可遗漏）：
      1) 用户额外要求新增/构造的统计衍生字段 —— 如「8月份最大回撤（%）」；
      2) 伴随上述衍生指标的"统计日期"列 —— 如「最大回撤统计日期」
         （依据《净值计算指标导出底层逻辑.md》§5.1/§5.3/§13.2：每个指标均须携带统计日期列）。

    参数:
      df: 数据底稿 DataFrame（即 export_unified_excel(df_summary=...) 的入参 df_summary）
      derived_fields: 衍生字段列表；元素可为列名字符串，
                       或 {列名: 口径说明} 字典（口径说明用于异常提示）。
                       注意：衍生指标与其统计日期列都应一并列入。
      logger: 可选日志对象

    返回:
      校验通过时原样返回输入 df（便于任务脚本串行调用后直接落盘）。

    异常:
      DerivedFieldNotInDraftError: 存在缺失衍生字段时抛出，列出缺失列名及处理要求。
    """
    import pandas as _pd
    if not isinstance(df, _pd.DataFrame):
        raise DerivedFieldNotInDraftError(
            '数据底稿必须是 pandas.DataFrame。请将合并后的 df_summary 传入后再校验。'
        )
    field_map = {}
    for f in derived_fields:
        if isinstance(f, dict):
            field_map.update(f)
        else:
            field_map[f] = '用户额外要求的统计字段'
    missing = [name for name in field_map if name not in df.columns]
    if not missing:
        if logger:
            logger.info(f'数据底稿已包含全部统计衍生字段（{len(field_map)} 个）：{list(field_map)}')
        return df
    detail = '；'.join(f'「{n}」（{field_map[n]}）' for n in missing)
    raise DerivedFieldNotInDraftError(
        f'统计衍生字段未落入数据底稿（缺失 {len(missing)} 个）：{detail}。\n'
        '强制要求：请将这些衍生字段合并进 df_summary（数据底稿），并经 export_unified_excel '
        '落盘，确保其出现在标准导出产物的『数据底稿』sheet 中，而不只存在于『统计结果』sheet。'
    )


# ============================================================
# 输出方式（需求 4：Excel 输出方式强制选择）
# ============================================================

OUTPUT_METHOD_MERGED = 'merged'      # 统计结果与导出数据合并为单个 Excel（文件名与数据导出一致）
OUTPUT_METHOD_SEPARATE = 'separate'  # 统计结果单独生成 Excel（{项目名称}_统计_{时间戳}.xlsx）

OUTPUT_METHOD_OPTIONS = [
    {'key': '1', 'method': OUTPUT_METHOD_MERGED,
     'description': '统计结果与导出数据合并为单个 Excel 文件，文件名与数据导出保持一致'},
    {'key': '2', 'method': OUTPUT_METHOD_SEPARATE,
     'description': '统计结果单独生成 Excel 文件，文件名严格遵循 {项目名称}_统计_{时间戳}.xlsx 规范'},
]


class StatsConfirmationRequiredError(StatError):
    """统计确认项未获用户确认时抛出（v1.3，交互式统计任务强制确认）。

    用于阻断"交互式统计任务未确认「统计输出方式」就按默认值输出统计结果"。
    """

    def __init__(self, item_name: str, options=None):
        self.item_name = item_name
        self.options = options or []
        opt_txt = '；'.join(o.get('description', '') for o in self.options)
        super().__init__(
            f'统计确认项「{item_name}」未确认：交互式统计任务必须由用户经 AskUserQuestion '
            f'明确选择后，以 register_confirmed_with_value("{item_name}", ..., source="user") 注册'
            f'（批量/非交互路径方可用默认值）。可选：{opt_txt}'
        )


def confirm_output_method(non_interactive: bool = False,
                          default: str = OUTPUT_METHOD_MERGED,
                          logger=None) -> str:
    """Excel 输出方式强制确认（需求 4）

    在 TRAE 环境中，主 Agent 必须将 2 种输出方式完整展示给用户，
    由用户通过 AskUserQuestion 明确选择，未确认前不得输出统计文件。
    优先读取已注册确认项「统计输出方式」；未注册时：
      - non_interactive=True → 返回 default（批量/脚本路径）；
      - non_interactive=False（交互式）→ 抛 StatsConfirmationRequiredError，
        强制用户确认后注册，**不再静默采用默认值**（v1.3 收紧）。

    返回:
      OUTPUT_METHOD_MERGED 或 OUTPUT_METHOD_SEPARATE。

    异常:
      StatsConfirmationRequiredError: 交互式模式下「统计输出方式」未确认。
    """
    try:
        from confirmation_status import get_records
        rec = get_records().get('统计输出方式')
        if rec and getattr(rec, 'value', ''):
            v = str(rec.value)
            if '独立' in v or '单独' in v or v.startswith('2'):
                return OUTPUT_METHOD_SEPARATE
            return OUTPUT_METHOD_MERGED
    except Exception:
        pass
    if non_interactive:
        return default
    if logger:
        logger.info('【统计输出方式确认】请用户明确选择（1/2）：')
        for opt in OUTPUT_METHOD_OPTIONS:
            logger.info(f'  [{opt["key"]}] {opt["description"]}')
    # v1.3：交互式模式下不再静默采用默认值，强制要求用户确认后注册
    raise StatsConfirmationRequiredError('统计输出方式', OUTPUT_METHOD_OPTIONS)


def collect_stats_config(sort_selection=None, layout=None, output_method=None,
                         non_interactive: bool = True, logger=None) -> dict:
    """统一前置确认入口（需求 1）：一次性收集统计相关的全部确认项

    在流程初始阶段（导出前）集中收集：排序方向、多表布局、Excel 输出方式。
    中间处理过程不再出现二次确认交互；除非发生数据校验失败/系统处理错误/功能实现障碍。

    参数:
      sort_selection: 已确认的 SortSelection（否则由调用方在初始确认中收集）；
      layout: 已确认的布局（LAYOUT_*，否则调用 confirm_table_layout）；
      output_method: 已确认的输出方式（否则 confirm_output_method）；
      non_interactive: 非交互模式（True 时全部取默认/已注册值）。

    返回:
      dict: {'sort_selection':..., 'layout':..., 'output_method':..., 'project_name':...}。
    """
    from stat_sort_rules import confirm_sort_selection, SORT_DIR_DEFAULT
    from stat_table_format import confirm_table_layout
    if sort_selection is None:
        sort_selection = confirm_sort_selection(non_interactive=non_interactive,
                                                default=SORT_DIR_DEFAULT)
    if layout is None:
        layout = confirm_table_layout(non_interactive=non_interactive, default=LAYOUT_VERTICAL)
    if output_method is None:
        output_method = confirm_output_method(non_interactive=non_interactive)
    return {'sort_selection': sort_selection, 'layout': layout, 'output_method': output_method}


# ============================================================
# 数据结构
# ============================================================

@dataclass
class DataDraft:
    """数据底稿（统计输入）

    字段说明:
      path: 底稿文件绝对路径（df 直接注入时可为 None）；
      kind: 底稿类型，excel / csv / df；
      df: 已加载的 DataFrame（未加载时为 None，由 load_data_draft 填充）；
      sheet_name: Excel 底稿工作表名（默认 None，取第一个数据 sheet）；
      from_existing: 是否为上下文/路径中已存在的底稿（False=新导出生成的底稿）；
      provenance: 底稿来源标记，用于区分是否由 zhiping-data-export 标准产出。
                 取值：'export'=zhiping-data-export 标准产物 / 'injected_df'=上下文直接注入的
                 DataFrame（无导出来源证据）/ None=未知来源。统计侧要求"临时导出数据必须先走
                 zhiping-data-export"时，会校验该字段（配合 require_export_provenance），
                 非 'export' 来源一律视为需重新走 zhiping-data-export，防止手写 SQL 构造底稿绕过。
    """

    path: Optional[str] = None
    kind: str = 'df'
    df: Optional[pd.DataFrame] = None
    sheet_name: Optional[str] = None
    from_existing: bool = True
    provenance: Optional[str] = None


@dataclass
class ExportTrigger:
    """导出触发请求（供调用方触发 zhiping-data-export 技能）

    字段说明:
      needed: 是否需要导出（True=未检测到数据底稿，需先导出）；
      skill_name: 应调用的导出技能（默认 zhiping-data-export）；
      reason: 触发原因（描述为何没有现成底稿）；
      task_context: 建议的导出任务上下文（主题/机构/日期等属性，交由技能解析）；
      suggested_path: 建议的底稿目标路径。
    """

    needed: bool = True
    skill_name: str = DEFAULT_EXPORT_SKILL
    reason: str = ''
    task_context: Dict[str, Any] = field(default_factory=dict)
    suggested_path: Optional[str] = None


class DraftNotReadyError(StatError):
    """数据底稿未就绪（需先触发导出）

    当 ensure_data_draft 未提供 export_trigger_fn 且检测不到底稿时抛出，
    携带 ExportTrigger 供调用方（TRAE 主 Agent）据此触发 zhiping-data-export。
    """

    def __init__(self, trigger: ExportTrigger):
        self.trigger = trigger
        super().__init__(
            f'未检测到数据底稿，需先触发导出技能「{trigger.skill_name}」：{trigger.reason}'
        )


# ============================================================
# Step1 数据底稿检测
# ============================================================

def _is_excel(path: str) -> bool:
    return path.lower().endswith(('.xlsx', '.xlsm', '.xls'))


# 快速中间格式（避免统计环节重读 Excel）：pickle / parquet
INTERMEDIATE_FAST_EXTENSIONS = ('.pkl', '.pickle', '.parquet')
_INTERMEDIATE_PREFER = 'pickle'  # 默认 pickle（标准库，任何环境可用）；parquet 需 pyarrow，可选


def _is_fast_format(path: str) -> bool:
    return path.lower().endswith(INTERMEDIATE_FAST_EXTENSIONS)


def is_export_artifact(path: str) -> bool:
    """判定路径是否为 zhiping-data-export 标准导出产物。

    标准产物特征（用于统计侧校验"底稿必须来自 zhiping-data-export"）：
      1. 文件存在于磁盘；
      2. 文件命名符合规范 37：`{export_name}_导出_{14位时间戳}.xlsx`；
      3. 工作簿含标准主数据 sheet（`数据底稿`，兼容历史旧名 `主汇总表`）。
    任一不满足即视为非标准导出产物；统计侧若 require_export_provenance=True，应拒绝将其当作底稿，
    转而触发 zhiping-data-export 重新导出，防止手写 SQL 构造底稿绕过标准链路。
    """
    if not path or not Path(path).exists():
        return False
    name = os.path.basename(path)
    if not name.lower().endswith(('.xlsx', '.xlsm')):
        return False
    if '_导出_' not in name:
        return False
    ts = os.path.splitext(name.rsplit('_导出_', 1)[-1])[0]
    if not (len(ts) == 14 and ts.isdigit()):
        return False
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        names = set(wb.sheetnames)
        wb.close()
        return any(n.strip() in ('数据底稿', '主汇总表') for n in names)
    except Exception:
        return False


# ============================================================
# 统计底稿来源（v1.5：用户必须在统计前二选一，主 Agent 用 AskUserQuestion 确认）
# ============================================================

DRAFT_SOURCE_EXISTING = 'existing'        # ① 统计已有数据（引用既有标准导出产物）
DRAFT_SOURCE_NEW_EXPORT = 'new_export'    # ② 当前现导出后统计（先走 zhiping-data-export 标准导出）
DRAFT_SOURCE_OPTIONS = [
    {'key': '1', 'source': DRAFT_SOURCE_EXISTING,
     'description': '统计已有数据：引用既有的 zhiping-data-export 标准导出产物（须含「数据底稿」sheet）作为统计底稿，不重新导出'},
    {'key': '2', 'source': DRAFT_SOURCE_NEW_EXPORT,
     'description': '当前现导出后统计：先走 zhiping-data-export 标准导出链路现导（dispatch / 主题权威导出入口），'
                    '产物须为完整标准结构（数据底稿 + 导出概览 + 声明页，经 is_full_export_artifact 校验）后再统计'},
]


def is_full_export_artifact(path: str) -> bool:
    """判定路径是否为「完整标准导出产物」（统计底稿来源=现导出后统计的强制校验，v1.5）

    在 is_export_artifact（仅要求主数据 sheet）基础上，进一步要求工作簿含标准三件套：
      数据底稿（兼容旧名主汇总表）+ 导出概览 + 声明页。
    用于"统计底稿来源=② 当前现导出后统计"场景：现导产物缺任一标准 sheet 即视为不合规，
    不得作为统计底稿，须重新走 zhiping-data-export 标准链路导出。

    返回:
      bool: True=完整标准导出产物。
    """
    if not is_export_artifact(path):
        return False
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        names = {str(n).strip() for n in wb.sheetnames}
        wb.close()
    except Exception:
        return False
    from export_sheet_constants import (
        OVERVIEW_SHEET_NAME,
        DISCLAIMER_SHEET_NAME,
        TEMPLATE_DISCLAIMER_SHEET_NAME,
    )
    has_overview = OVERVIEW_SHEET_NAME.strip() in names
    has_disclaimer = (DISCLAIMER_SHEET_NAME.strip() in names
                      or TEMPLATE_DISCLAIMER_SHEET_NAME.strip() in names)
    return has_overview and has_disclaimer


def _detect_kind(path: str) -> str:
    """根据路径后缀判定底稿类型：excel / csv / fast（快速中间格式）。"""
    if _is_excel(path):
        return 'excel'
    if _is_fast_format(path):
        return 'fast'
    return 'csv'


def _is_dataframe(value: Any) -> bool:
    return isinstance(value, pd.DataFrame)


def detect_data_draft(context: Dict[str, Any],
                      draft_path: Optional[str] = None,
                      require_export_provenance: bool = False) -> Optional[DataDraft]:
    """数据底稿检测（优先级从高到低）

    检测顺序：
      1. context['data_draft']：
           若为 DataDraft 直接返回；
           若为路径字符串则包装为 DataDraft；
      2. context['data_frame'] / context['df']：内存中已加载的 DataFrame；
      3. context['draft_path']：显式底稿路径；
      4. 入参 draft_path：显式传入路径；
      （路径类统一做存在性校验，文件不存在则跳过，视为无底稿。）

    参数:
      context: 会话上下文字典（可能含 data_draft / data_frame / df / draft_path）；
      draft_path: 调用方显式传入的底稿路径；
      require_export_provenance: 是否强制要求底稿必须为 zhiping-data-export 标准产物。
            为 True 时，上下文注入的无来源 DataFrame/普通路径一律不作为已有底稿放行，
            返回 None → 走 DraftNotReadyError 触发 zhiping-data-export，防止手写 SQL 构造底稿绕过。

    返回:
      DataDraft: 检测到则返回；否则返回 None（表示需要触发导出）。
    """
    if isinstance(context, dict):
        # 1. data_draft
        dd = context.get('data_draft')
        if isinstance(dd, DataDraft):
            if require_export_provenance and dd.provenance != 'export':
                return None
            return dd
        if isinstance(dd, str) and dd.strip():
            if Path(dd).exists():
                prov = 'export' if is_export_artifact(dd) else None
                if require_export_provenance and prov != 'export':
                    return None
                return DataDraft(path=dd,
                                 kind=_detect_kind(dd),
                                 df=None,
                                 provenance=prov)
        # 2. 内存 DataFrame（无导出来源证据 → provenance='injected_df'）
        df_ctx = context.get('data_frame') or context.get('df')
        if _is_dataframe(df_ctx):
            if require_export_provenance:
                return None  # 强制走 zhiping-data-export，禁止手写 SQL 构造底稿
            return DataDraft(df=df_ctx, kind='df', from_existing=True,
                             provenance='injected_df')
        # 3. context 中的路径
        ctx_path = context.get('draft_path')
        if isinstance(ctx_path, str) and ctx_path.strip() and Path(ctx_path).exists():
            prov = 'export' if is_export_artifact(ctx_path) else None
            if require_export_provenance and prov != 'export':
                return None
            return DataDraft(path=ctx_path,
                             kind=_detect_kind(ctx_path),
                             df=None,
                             provenance=prov)

    # 4. 入参路径
    if draft_path:
        if Path(draft_path).exists():
            prov = 'export' if is_export_artifact(draft_path) else None
            if require_export_provenance and prov != 'export':
                return None
            return DataDraft(path=str(Path(draft_path).resolve()),
                             kind=_detect_kind(draft_path),
                             df=None,
                             provenance=prov)
        # 路径存在性校验：不存在提示无底稿（交由导出触发）
        return None
    return None


def get_draft_reference(context: Dict[str, Any]) -> bool:
    """判断上下文中是否存在明确的数据底稿引用

    返回:
      bool: True=存在显式底稿引用（含路径或 DataFrame），False=无引用。
    """
    if not isinstance(context, dict):
        return False
    dd = context.get('data_draft')
    if isinstance(dd, (DataDraft, str)) or _is_dataframe(
            context.get('data_frame') or context.get('df')):
        return True
    return bool(context.get('draft_path'))


# ============================================================
# 底稿加载
# ============================================================

def load_data_draft(draft: DataDraft) -> DataDraft:
    """加载数据底稿为 DataFrame

    参数:
      draft: DataDraft（path 或 df 至少其一）。

    返回:
      DataDraft: df 已填充的同一实例。

    异常:
      ValueError: 底稿无 path 也无 df，无法加载。
    """
    if draft.df is not None:
        return draft
    if not draft.path:
        raise ValueError('数据底稿既无 path 也无 df，无法加载')

    path = str(draft.path)
    if draft.kind == 'excel' or _is_excel(path):
        if draft.sheet_name:
            draft.df = pd.read_excel(path, sheet_name=draft.sheet_name,
                                     header=_detect_header_row(path, draft.sheet_name))
        else:
            xls = pd.ExcelFile(path)
            # 需求 3：底稿按标准 [声明页, 导出概览, 数据底稿] 组织，
            #   优先识别主数据 sheet（数据底稿 / 历史旧名），无效则回退跳过声明页/概览页取首个非空 sheet
            main_sheet = find_main_data_sheet(xls.sheet_names)
            if main_sheet:
                draft.df = xls.parse(main_sheet, header=_detect_header_row(path, main_sheet))
                draft.sheet_name = main_sheet
            else:
                for sn in xls.sheet_names:
                    if sn.strip() in ('声明页', '声明 ', '声明', '导出概览'):
                        continue
                    tmp = xls.parse(sn, header=_detect_header_row(path, sn))
                    if len(tmp) > 0:
                        draft.df = tmp
                        draft.sheet_name = sn
                        break
                if draft.df is None:
                    hdr = _detect_header_row(path, xls.sheet_names[0])
                    draft.df = xls.parse(xls.sheet_names[0], header=hdr)
                    draft.sheet_name = xls.sheet_names[0]
    elif draft.kind == 'fast' or _is_fast_format(path):
        # 快速中间格式（pickle/parquet）：统计环节避免重读 Excel
        if path.lower().endswith('.parquet'):
            draft.df = pd.read_parquet(path)
        else:
            draft.df = pd.read_pickle(path)
    else:
        draft.df = pd.read_csv(path)
    return draft


def draft_from_export_result(result) -> DataDraft:
    """把导出结果包装为数据底稿（优先内存 DataFrame，避免重读 Excel）。

    导出函数（如 export_balance）的返回值通常含 'df'。
    当次自动导出新数据用于统计时，应优先取内存 DataFrame（kind='df'），
    或由调用方经 save_draft_fast 落盘为快速中间文件(pickle/parquet)后再 load。

    Args:
        result: 导出结果，可能是 dict（含 'df' 键）或 DataDraft / 路径字符串。

    Returns:
        DataDraft
    """
    if isinstance(result, DataDraft):
        if result.provenance is None:
            result.provenance = 'export'
        return result
    if isinstance(result, str):
        return DataDraft(path=result, kind=_detect_kind(result), provenance='export')
    if isinstance(result, dict):
        df = result.get('df')
        if df is not None and _is_dataframe(df):
            return DataDraft(kind='df', df=df,
                             path=result.get('path') or result.get('output_path'),
                             from_existing=False, provenance='export')
        p = result.get('path') or result.get('output_path')
        if p:
            return DataDraft(path=p, kind=_detect_kind(p), provenance='export')
    raise ValueError(f'无法从导出结果构造数据底稿: {type(result)!r}')


def save_draft_fast(df: pd.DataFrame, path: str, logger=None) -> str:
    """将 DataFrame 落盘为快速中间文件（pickle/parquet），供统计环节快速重载。

    - path 以 .parquet 结尾 → parquet（需 pyarrow）；否则 → pickle（标准库，通用）。
    - 说明：这是避免「导出→Excel→再读 Excel」慢链路的推荐做法。

    Returns:
        实际落盘路径。
    """
    if df is None:
        raise ValueError('DataFrame 为空，无法保存快速中间文件')
    import os
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    if path.lower().endswith('.parquet'):
        df.to_parquet(path, index=False)
    else:
        df.to_pickle(path)
    if logger:
        logger.info(f'[stat_pipeline] 快速中间文件已保存: {path}（{len(df)} 行）')
    return path


def save_draft_fast_from_result(result, path: str, logger=None) -> str:
    """把导出结果的 DataFrame 直接落盘为快速中间文件（免 Excel 往返）。"""
    draft = draft_from_export_result(result)
    if draft.df is None:
        draft = load_data_draft(draft)
    return save_draft_fast(draft.df, path, logger=logger)


def _detect_header_row(path: str, sheet_name: str) -> int:
    """从工作簿 properties.title 元数据读取 header_row（1-indexed），返回 pandas header（0-indexed）。

    导出统一写入 `header_row=N;...` 元数据（如含测算提示时表头在第 3 行 → header=2）。
    读取不到时回退 0（默认首行即表头）。
    """
    try:
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
        title = wb.properties.title or ''
        wb.close()
        for part in title.split(';'):
            if part.startswith('header_row='):
                row = int(part.split('=', 1)[1])
                return max(0, row - 1)
    except Exception:
        pass
    return 0


# ============================================================
# Step2 导出触发
# ============================================================

def build_export_trigger(context: Dict[str, Any],
                         draft_path: Optional[str] = None) -> ExportTrigger:
    """构造导出触发请求

    依据检测失败的结果，生成建议的 zhiping-data-export 技能调用参数。

    参数:
      context: 会话上下文；
      draft_path: 期望的底稿路径。

    返回:
      ExportTrigger: 含技能名、原因、建议任务上下文与目标路径。
    """
    task_ctx = {}
    if isinstance(context, dict):
        for key in ('业务主题', '主题', '任务主题', '机构', '机构类型', '日期', '统计日期'):
            if key in context and context[key]:
                task_ctx[key] = context[key]
    reason = '上下文中未检测到已存在的数据底稿'
    if isinstance(context, dict) and context.get('draft_request'):
        task_ctx.update(context['draft_request'])
        reason += f"；用户诉求: {context['draft_request']}"
    return ExportTrigger(
        needed=True,
        skill_name=DEFAULT_EXPORT_SKILL,
        reason=reason,
        task_context=task_ctx,
        suggested_path=str(Path(draft_path).resolve()) if draft_path else None,
    )


def ensure_data_draft(context: Dict[str, Any],
                      draft_path: Optional[str] = None,
                      export_trigger_fn: Optional[Callable[[ExportTrigger], Any]] = None,
                      require_export_provenance: bool = True,
                      logger=None) -> DataDraft:
    """确保数据底稿就绪（核心前置逻辑）

    流程：
      1. detect_data_draft()：检测上下文/路径中是否已有数据底稿；
      2. 有 -> load_data_draft() 直接返回，进入统计；
      3. 无 -> build_export_trigger() 生成触发请求；
         a. 未提供 export_trigger_fn -> 抛出 DraftNotReadyError（携带 trigger），
            由 TRAE 主 Agent 调用 zhiping-data-export 技能生成底稿；
         b. 提供了 export_trigger_fn -> 调用之，并将返回结果（路径或 DataDraft）
            重新检测/加载，返回就绪底稿。

    参数:
      context: 会话上下文；
      draft_path: 期望/显式底稿路径；
      export_trigger_fn: 导出触发回调 callable(ExportTrigger)->路径或DataDraft，
                         None 时以异常形式将触发请求抛出；
      require_export_provenance: 是否强制要求底稿必须为 zhiping-data-export 标准产物。
            为 True 时，仅接受 provenance='export' 的底稿；若上下文注入无来源 DataFrame 或
            非标准路径，则视为无底稿并强制触发 zhiping-data-export，防止手写 SQL 构造底稿绕过。
            默认 True（v1.4 起强制）：统计底稿必须先经 zhiping-data-export 标准导出；
            仅受控算法单测等场景可显式传 False 放行注入底稿。
      logger: 日志记录器。

    返回:
      DataDraft: 就绪的数据底稿（df 已加载）。

    异常:
      DraftNotReadyError: 未提供 export_trigger_fn 且无现成底稿，需先触发导出。
    """
    draft = detect_data_draft(context, draft_path, require_export_provenance)
    if draft is not None:
        if logger:
            logger.info(f'[stat_pipeline] 已检测到数据底稿: '
                        f'{draft.path or "内存DataFrame"}（kind={draft.kind}, provenance={draft.provenance}）')
        return load_data_draft(draft)

    trigger = build_export_trigger(context, draft_path)
    if logger:
        logger.warn(f'[stat_pipeline] 未检测到数据底稿，需触发导出技能「{trigger.skill_name}」'
                    f'，原因: {trigger.reason}')

    if export_trigger_fn is None:
        raise DraftNotReadyError(trigger)

    if logger:
        logger.info(f'[stat_pipeline] 正在调用导出触发回调生成数据底稿…')
    export_result = export_trigger_fn(trigger)
    if isinstance(export_result, DataDraft):
        return load_data_draft(export_result)

    # 导出结果带 df → 直接内存使用（避免重读 Excel，见 draft_from_export_result）
    if isinstance(export_result, dict) and export_result.get('df') is not None:
        return load_data_draft(draft_from_export_result(export_result))

    # 回调返回路径 -> 重新检测
    reloaded = detect_data_draft(context, export_result) or detect_data_draft(
        {'draft_path': export_result}, export_result)
    if reloaded is None:
        raise DraftNotReadyError(trigger)
    return load_data_draft(reloaded)


# ============================================================
# Step3 统计执行编排
# ============================================================

def _default_build_tables(df: pd.DataFrame, context: Dict[str, Any]) -> List[StatTable]:
    """默认建表处理器：若用户未提供 build_tables_fn，则对各数值列输出描述性统计表

    为演示通用能力，默认对所有数值列计算 count/sum/mean/median/min/max，
    生成一张「通用描述性统计表」。
    """
    if df is None or len(df) == 0:
        raise StatError('数据底稿为空，无法生成统计表')
    rows = []
    for col in df.columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            stats = describe(df[col])
            rows.append({
                '列名': col,
                '计数': stats['count'],
                '求和': stats['sum'],
                '均值': stats['mean'],
                '中位数': stats['median'],
                '最小值': stats['min'],
                '最大值': stats['max'],
            })
    if not rows:
        raise StatError('底稿中未找到数值列，无法执行默认统计')
    stat_df = pd.DataFrame(rows)
    return [StatTable(title='通用描述性统计', df=stat_df)]


def _apply_sort_to_table(table: StatTable, selection: SortSelection) -> StatTable:
    """对单张统计表应用排序选择（默认秩序按 dimension，空值置尾）"""
    if selection is None or selection.sort_col is None:
        return table
    if selection.direction == 'default':
        sorted_df = apply_sort(table.df, selection.sort_col,
                               direction='default',
                               dimension=selection.dimension)
    else:
        sorted_df = apply_sort(table.df, selection.sort_col,
                               direction=selection.direction)
    return StatTable(title=table.title, df=sorted_df, remark=table.remark,
                     caption=table.caption)


def run_statistics(
    context: Dict[str, Any],
    draft_path: Optional[str] = None,
    export_trigger_fn: Optional[Callable[[ExportTrigger], Any]] = None,
    build_tables_fn: Optional[Callable[[pd.DataFrame, Dict[str, Any]], List[StatTable]]] = None,
    sort_selection: Optional[SortSelection] = None,
    layout: str = LAYOUT_SEPARATE_SHEETS,
    output_method: str = OUTPUT_METHOD_MERGED,
    output_path: str = '统计分析.xlsx',
    sheet_name: str = '统计分布',
    project_name: Optional[str] = None,
    require_export_provenance: bool = True,
    logger=None,
) -> dict:
    """数据统计主入口（前置流程 + 核心统计 + 排序 + 格式化落盘）

    参数:
      context: 会话上下文（含数据底稿引用或导出触发所需属性）；
      draft_path: 数据底稿路径（可选）；
      export_trigger_fn: 导出触发回调（可选，None 时若缺底稿将抛出
                         DraftNotReadyError 交由上层触发 zhiping-data-export）；
      build_tables_fn: 建表处理器 callable(df, context)->[StatTable]，
                       None 时使用默认通用描述性统计；
      sort_selection: SortSelection（强制排序选择结果），None 则不排序；
      layout: 多表布局（LAYOUT_SEPARATE_SHEETS / HORIZONTAL / VERTICAL）；
      output_method: 输出方式（OUTPUT_METHOD_MERGED 合并进数据底稿 / OUTPUT_METHOD_SEPARATE 独立文件）；
      output_path: 输出 xlsx 路径（独立方式或无可合并底稿路径时使用）；
      sheet_name: 单 sheet 布局的工作表名；
      project_name: 项目名称（独立方式生成 {项目名称}_统计_{时间戳}.xlsx 时使用）；
      require_export_provenance: 是否强制要求底稿必须为 zhiping-data-export 标准产物
            （默认 True，v1.4 起强制）。为 True 时仅接受标准导出产物，上下文注入的
            无来源 DataFrame / 非标准路径一律不放行并触发 zhiping-data-export，
            防止任务侧手写 SQL 构造统计底稿绕过标准导出链路。
      logger: 日志记录器。

    返回:
      dict: {draft, tables, output_path, sort_selection, layout, output_method}。
    """
    # Step1-2 数据底稿检测/导出触发
    draft = ensure_data_draft(context, draft_path, export_trigger_fn,
                              require_export_provenance=require_export_provenance,
                              logger=logger)
    df = draft.df

    # Step3a 建表（核心统计）
    tables = build_tables_fn(df, context) if build_tables_fn \
        else _default_build_tables(df, context)

    # Step3b 排序
    if sort_selection is not None:
        tables = [_apply_sort_to_table(t, sort_selection) for t in tables]

    # Step3c 格式化落盘（识别输出方式）
    final_path = _resolve_stats_output_path(
        draft, tables, layout, output_method, output_path, sheet_name,
        project_name=project_name or (context or {}).get('项目名称'),
        logger=logger,
    )
    if logger:
        logger.info(f'[stat_pipeline] 统计分析完成，输出: {final_path}'
                    f'（{len(tables)} 张表，布局={layout}，输出方式={output_method}）')

    return {
        'draft': draft,
        'tables': tables,
        'output_path': final_path,
        'sort_selection': sort_selection,
        'layout': layout,
        'output_method': output_method,
    }


def _resolve_stats_output_path(draft: DataDraft, tables, layout: str,
                               output_method: str, output_path: str,
                               sheet_name: str, project_name: Optional[str] = None,
                               logger=None) -> str:
    """根据输出方式解析并写入统计结果，返回实际落盘路径。"""
    from datetime import datetime

    if output_method == OUTPUT_METHOD_SEPARATE:
        # 文件名严格遵循 {项目名称}_统计_{时间戳}.xlsx
        ts = datetime.now().strftime('%Y%m%d%H%M%S')
        base = project_name or '统计分析'
        if not output_path or os.path.basename(output_path) == '统计分析.xlsx':
            out_dir = os.path.dirname(draft.path) if (draft.path and draft.path != '统计分析.xlsx') else '.'
            output_path = os.path.join(out_dir, f'{base}_统计_{ts}.xlsx')
        return write_stat_tables(tables, layout, output_path, sheet_name)

    # merged：统计结果合并进数据底稿（追加 sheet），文件名与数据导出一致
    if draft.path and os.path.exists(draft.path):
        from stat_table_format import merge_stat_tables_into
        return merge_stat_tables_into(draft.path, tables, layout, sheet_name)
    return write_stat_tables(tables, layout, output_path, sheet_name)
