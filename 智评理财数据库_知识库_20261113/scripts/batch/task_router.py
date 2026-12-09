#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
task_router - 任务路由与参数解析模块

版本: v1.2.2
创建日期: 2026-07-27
最后更新: 2026-11-02（新增 parse_org_names：多机构同一任务解析）

核心职责（v2.4 架构收窄）：
  1. 任务分类 -> 业务适配器路由（TASK_CATEGORY_MAP，19 类任务）
  2. 从任务内容的自然语言中解析参数（机构名/类型、日期、口径等）
  3. 机构名/类型 -> org_id 列表的解析（查 lh_dc_wealth_org 表）
  4. 门禁控制、导出格式规范、导出概览协调（共性核心）
  5. 业务适配器注册（scripts/batch/adapters/，业务逻辑独立存放）

设计说明（v2.4 架构）：
  20 个业务适配器已迁移至 scripts/batch/adapters/（按主题分模块），
  task_router 仅保留路由/门禁/参数解析/输出路径/文件名/调度等共性核心。
  新增任务独有业务逻辑严禁写回 task_router——在 adapters/ 或任务专属目录独立存放，
  并在 _ADAPTER_MODULE_MAP / TASK_CATEGORY_MAP 注册即可（详见《新任务开发规范》）。

统一返回结构 TaskResult：
  {
    'export_file': 导出文件绝对路径（或 None）,
    'check_file': 检查报告绝对路径（或 None）,
    'product_count': 产品数量,
    'row_count': 数据行数（不含表头）,
    'sheet_count': sheet数量,
    'overview_md': 导出概览 MD 路径（或 None）,
  }

依赖：
  - scripts/batch/adapters/（业务适配器包）
  - scripts/ 下的通用模块（mydb_module, query_engine, kb_path 等）

变更历史：
  - v1.2.2 (2026-11-02): 新增 parse_org_names（解析任务内容中全部具体机构名）
      - [新增] 支持"工银理财和农银理财"等多机构同一任务；parse_org_scope 行为不变
      - [新增] resolve_org_ids(..., exact_name=True)：机构名精确匹配（避免同名机构连带命中）
  - v1.2.0 (2026-09-23): 新增「样例数据检查」前置环节
      - [新增] dispatch(..., sample_mode=False, sample_rows=30)：样例模式仅导出前 N 条（_样例_ 产物）
      - [新增] 全量导出前执行 sample_data_check.assert_sample_gate（交互式须先确认"是否导出样例"，
        选择"是"时须确认样例无误，否则暂停）
      - [共享] 逻辑封装于 scripts/sample_data_check.py（决策/结论以动态确认记录留痕，不新增 _ITEMS 项）
  - v1.1.0 (2026-08-03): v2.4 架构重构
      - [重构] 11 个业务适配器（_exec_*）迁移至 scripts/batch/adapters/（按主题分模块）
      - [收窄] task_router 仅保留门禁控制、导出格式规范、导出概览、参数解析、输出路径、dispatch
      - [新增] _ADAPTER_MODULE_MAP 适配器注册中心 + _load_adapter 懒加载 + 兼容别名
      - [规范] 任务代码分离策略与新任务开发规范（2、业务数据导出/新任务开发规范.md）
  - v1.0.0 (2026-07-27): 初版，从任务管理表路由到业务模块
  - v1.0.1 (2026-07-27): v2.1.7 修复
      - [重大] 修复 resolve_org_ids 字符串/数字类型 bug：
        原代码生成 `bank_classification IN ('国有行理财子')` 因字段实际是数字（1-18）导致条件永远失效，
        退化为 `valid=1` 全市场。本版本通过新增 BANK_CLASSIFICATION_LABEL_TO_VALUE
        反向映射字典，把 label 转数字后生成正确 SQL：`bank_classification IN (1)`
      - [规范] 实施"含理财→专指理财子"规范（详见数据提取规范.md D.2 节）：
        国有理财公司/股份理财公司/城商理财公司/农商理财公司/合资理财公司
        全部专指对应的 5 类理财子公司（bc=1-5），不含母行本体
      - [新增] 5 个精确单值 key：国有行理财子/股份行理财子/城商行理财子/农商行理财子/合资行理财子
      - [新增] 6 个"银行/行"本体 key：国有银行/股份制银行/城商行/农商行/外资银行/农村合作联社
      - [测试] 新增 tests/test_task_router_org_type.py（9 个测试 + 19 subtests）
"""

__version__ = '1.2.2'  # v1.2.2：新增 parse_org_names（多机构同一任务）/ v2.6：样例数据检查前置环节

import importlib.util
import os
import re
import sys
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple

import openpyxl

# ============================================================
# 统一引导：通过 kb_path 收敛 scripts/ 依赖
# ============================================================

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS_DIR = os.path.dirname(_THIS_DIR)  # scripts/ 目录（统一代码根，v3.0 迁移后）
_EXPORT_DIR = os.path.join(os.path.dirname(_SCRIPTS_DIR), '2、业务数据导出')
_KB_PATH_FILE = os.path.join(_SCRIPTS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402
# v2.3 修复：知识库根目录 = 项目根（智评理财数据库/），必须委托统一路径服务 kb_path 推导。
# 历史缺陷：os.path.dirname(_THIS_DIR) 得到的是 scripts/ 子目录，导致任务表相对路径
# （相对知识库根）被错误锚定到 scripts/ 下 —— 日志路径多出 scripts\ 前缀、
# 并在 scripts/ 下创建空目录污染代码树。此处收敛到 kb_path.get_project_root()，
# 与 path_manager / export_balance 等模块的 KB 根定义保持一致。
_KB_ROOT = kb_path.get_project_root()


_LOCAL_MODULE_FILES = {
    'shelf_data_utils': ('shelf_data_utils.py',),
    'export_shelf_data': ('export_shelf_data.py',),
    'export_shelf_order_cmb': ('export_shelf_order_cmb.py',),
    'export_establishment_situation': ('export_establishment_situation.py',),
    'export_underlying_asset_v2': ('export_underlying_asset_v2.py',),
    'export_fixed_fee_info': ('export_fixed_fee_info.py',),
    'export_floating_fee_info': ('export_floating_fee_info.py',),  # 浮动费率主题（浮动管理费率/超额业绩报酬）
    'export_maturity_performance': ('export_maturity_performance.py',),
    'export_net_value': ('export_net_value.py',),
    'cash_mgmt_utils': ('cash_mgmt_utils.py',),
    'net_value_metric_utils': ('net_value_metric_utils.py',),
    'export_net_value_metric': ('export_net_value_metric.py',),
    'export_balance': ('export_balance.py',),
    'export_non_standard_asset': ('export_non_standard_asset.py',),  # 第14个业务主题（非标资产投资管理）
    'export_benchmark': ('export_benchmark.py',),  # 业绩比较基准主题（基准汇总/数值型/指数型）
    'daily_series_export_utils': ('daily_series_export_utils.py',),  # 逐日序列展示主题（日期序列宽表）
    'specified_product_utils': ('specified_product_utils.py',),  # 指定产品导出主题（清单匹配）
}

_LOCAL_MODULE_PRELOADS = {
    'export_shelf_data': ('shelf_data_utils',),
    'export_shelf_order_cmb': ('shelf_data_utils', 'export_shelf_data'),
    'export_net_value_metric': ('net_value_metric_utils',),
}


def _load_local_module(module_name: str):
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing

    for dependency in _LOCAL_MODULE_PRELOADS.get(module_name, ()):
        _load_local_module(dependency)

    module_parts = _LOCAL_MODULE_FILES.get(module_name)
    if module_parts is None:
        raise ImportError(f'未登记本地模块: {module_name}')

    module_path = os.path.join(_SCRIPTS_DIR, *module_parts)
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载本地模块 {module_name}: {module_path}')

    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(module_name, module)
    module_spec.loader.exec_module(module)
    return module


# v2.1.23 新增：统一子产品维度去重函数（方案 A）
from data_extraction_utils import dedupe_sub_product_by_main_flag
import my_log  # 规范 37：任务级日志定向到 output_dir
from export_sheet_constants import MAIN_DATA_SHEET_NAMES, MAIN_DATA_SHEET_NAME
import sample_data_check  # 样例数据检查（导出前：是否导出样例 + 样例是否无误门禁）


# ============================================================
# 数据结构
# ============================================================

class TaskResult:
    """任务执行统一结果结构"""

    def __init__(
        self,
        export_file: Optional[str] = None,
        check_file: Optional[str] = None,
        product_count: int = 0,
        row_count: int = 0,
        sheet_count: int = 0,
        overview_md: Optional[str] = None,  # v2.1.17 新增：导出概览 MD 路径
        extra_export_files: Optional[List[str]] = None,  # 2026-11-02：双口径分表导出的其余文件
    ):
        self.export_file = export_file
        self.check_file = check_file
        self.product_count = product_count
        self.row_count = row_count
        self.sheet_count = sheet_count
        self.overview_md = overview_md
        self.extra_export_files = list(extra_export_files or [])

    def to_dict(self) -> Dict[str, Any]:
        return {
            'export_file': self.export_file,
            'check_file': self.check_file,
            'product_count': self.product_count,
            'row_count': self.row_count,
            'sheet_count': self.sheet_count,
            'extra_export_files': self.extra_export_files,
        }

    def __repr__(self):
        return (f'TaskResult(export={self.export_file is not None}, '
                f'check={self.check_file is not None}, '
                f'products={self.product_count}, rows={self.row_count}, '
                f'sheets={self.sheet_count})')


# ============================================================
# 任务分类 -> 适配器函数 路由表
# ============================================================
# key = 任务分类（与任务管理表"任务分类"列一致，2026-08-21 说明：
#   任务分类名与主题文件夹名存在差异属正常——"发行情况"对应主题文件夹"发行信息"、
#   "规模数据"对应"存续规模"，此为任务管理表口径，不可改名）
# value = (适配器函数名, 业务模块说明)
TASK_CATEGORY_MAP = {
    '基础信息': ('_exec_basic_info', '基础信息通用查询'),
    '发行情况': ('_exec_issue_info', '发行信息导出（新发产品，按募集开始日期）'),
    '成立情况': ('_exec_establishment', '成立情况导出'),
    '底层资产': ('_exec_underlying_asset', '底层资产导出'),
    '固定费率': ('_exec_fixed_fee', '固定费率信息导出'),
    '浮动费率': ('_exec_floating_fee', '浮动费率信息导出（浮动管理费率/超额业绩报酬）'),
    '到期表现': ('_exec_maturity_performance', '到期表现导出'),
    '货架数据': ('_exec_shelf_data', '货架数据导出'),
    '净值数据': ('_exec_net_value', '净值数据导出'),
    '规模数据': ('_exec_balance', '存续规模/规模数据导出'),
    '申赎情况': ('_exec_purchase', '申赎情况导出'),
    '指标计算': ('_exec_net_value_metric', '净值指标计算导出'),
    '每日评价结果': ('_exec_daily_evaluation', 'ES评价数据库_每日评价结果导出'),
    '投资范围': ('_exec_investment_scope', '投资范围导出（lh_dc_wealth_product_investment_scope）'),
    '非标资产': ('_exec_non_standard_asset', '非标资产投资管理导出（选项一特定时点/选项二时间段变动）'),
    '业绩比较基准': ('_exec_benchmark', '业绩比较基准汇总/明细导出（基准汇总表 core）'),
    '逐日序列展示': ('_exec_daily_series', '指定字段在日期序列（逐日宽表）形式下展示导出'),
    '指定产品导出': ('_exec_specified_product', '指定产品导出（用户清单匹配，不限日期、不剔募集失败）'),
    '产品机构': ('_exec_product_org', '产品机构导出（发行机构/代销机构/托管机构整合）'),
    '胜率计算': ('_exec_win_rate', '胜率计算（成立以来至统计日期，按周期统计收益率达标占比）'),
}


# ============================================================
# 任务分类别名归一（v2.6：业务主题目录名/内嵌主题 → 官方 dispatch 分类）
# ============================================================
# 背景：dispatch 只认 TASK_CATEGORY_MAP 官方分类名（20 个）。而 `2、业务数据导出/`
#   业务主题目录（27 个，含派生主题「打包价」）存在与官方分类名不同/无独立分类的名称，若直接以其作为
#   task['任务分类'] 会触发「不支持的任务分类」中断导出。本映射把这些目录名归一到
#   官方分类；需要附加分流/扩展语义的用 flags 标记，供适配器读取。
# 对应关系（业务主题目录 → 官方分类）：
#   基础产品信息→基础信息；发行信息→发行情况；固定费率信息→固定费率；
#   存续规模→规模数据；净值指标计算→指标计算；
#   现金管理类→规模数据（适配器内嵌分流，见 __raw_category_hint__）；
#   产品系列→基础信息（需追加一级/二级系列字段，见 __need_product_series__）。
#   产品标签→基础信息（需追加母/子产品标签字段，见 __need_product_tag__）。
TASK_CATEGORY_ALIASES = {
    '基础产品信息': ('基础信息', {}),
    '发行信息': ('发行情况', {}),
    '固定费率信息': ('固定费率', {}),
    '存续规模': ('规模数据', {}),
    '净值指标计算': ('指标计算', {}),
    '现金管理类': ('规模数据', {'__raw_category_hint__': '现金管理类'}),
    '产品系列': ('基础信息', {'__need_product_series__': True}),
    '产品标签': ('基础信息', {'__need_product_tag__': True}),
    '产品机构': ('产品机构', {}),
}

# 非 dispatch 导出分类：给出明确引导（含正确执行路径），避免裸报错
NON_DISPATCH_CATEGORY_GUIDE = {
    '净值指标补充计算': (
        '分类「净值指标补充计算」不属 dispatch 导出分类：其为线下「净值指标补充计算 + 替换 + 审计」工作流，'
        '应走 supplementary_calc.main.run_supplementary_calculation 专项脚本流程；'
        '如需按净值指标主题导出（产品级指标），请使用官方分类「指标计算」。'
    ),
}


def _normalize_task_category(task: Dict, category: str, logger=None) -> str:
    """任务分类别名归一 + 引导报错（v2.6）

    dispatch 仅接受 TASK_CATEGORY_MAP 官方分类名。处理流程：
      1) 命中官方分类名 → 原样返回；
      2) 命中 TASK_CATEGORY_ALIASES（业务主题目录名）→ 写回 task['任务分类']=官方分类，
         注入 flags 标记（如现金管理分流/产品系列扩展），返回官方分类；
      3) 命中 NON_DISPATCH_CATEGORY_GUIDE → raise ValueError（含正确路径引导）；
      4) 其他未知 → raise ValueError（列出官方分类与可归一别名，便于纠正而非静默中断）。

    返回:
      str: 归一后的官方任务分类。
    """
    raw = str(category or '').strip()
    if not raw:
        return raw
    if raw in TASK_CATEGORY_MAP:
        return raw
    if raw in NON_DISPATCH_CATEGORY_GUIDE:
        raise ValueError(NON_DISPATCH_CATEGORY_GUIDE[raw])
    alias = TASK_CATEGORY_ALIASES.get(raw)
    if alias is not None:
        canonical, flags = alias
        if logger:
            logger.info(f'[任务分类别名] "{raw}" -> "{canonical}"（业务主题目录名归一）')
        task['__raw_task_category__'] = raw
        task['任务分类'] = canonical
        for k, v in flags.items():
            task.setdefault(k, v)
        return canonical
    supported = '、'.join(TASK_CATEGORY_MAP.keys())
    aliased = '、'.join(TASK_CATEGORY_ALIASES.keys())
    raise ValueError(
        f'不支持的任务分类: {raw}。支持官方分类({len(TASK_CATEGORY_MAP)}个): {supported}；'
        f'可归一别名({len(TASK_CATEGORY_ALIASES)}个): {aliased}；'
        f'非导出分类(需走专项流程): {list(NON_DISPATCH_CATEGORY_GUIDE.keys())}'
    )


# ============================================================
# 自然语言参数解析
# ============================================================

# 机构类型关键词 -> 数据库 bank_classification 字典标签列表
# 依据：基础数据库 lh_dc_wealth_org.bank_classification 是数字（1-18），
#       标签通过 lh_dc_wealth_constant_dict (dict_type='bank_classification') 关联
#
# v2.1.7 规范（用户确认）：
#   - 机构类型名中含"理财"→ 专指对应的理财子公司（不含母行本体）
#       例："国有理财公司"= 国有行理财子（bc=1）≠ 国有银行（bc=6）
#           "股份理财公司"= 股份行理财子（bc=2）≠ 股份制银行（bc=7）
#           "城商理财公司"= 城商行理财子（bc=3）≠ 城商行（bc=8）
#           "农商理财公司"= 农商行理财子（bc=4）≠ 农商行（bc=9）
#           "合资理财公司"= 合资行理财子（bc=5）[无"合资银行"本体]
#   - 机构类型名中含"银行/行"→ 专指对应的银行本体（不含理财子）
#       例："国有银行"= bc=6（≠ bc=1）；"股份制银行"= bc=7（≠ bc=2）
#           "城商行"= bc=8（≠ bc=3）；"农商行"= bc=9（≠ bc=4）
#   - "理财公司"（泛指）= bc=1+2+3+4+5（5 类理财子全集，不含母行/同业）
#   - "全市场"= valid=1 全部（不过滤 bank_classification）
ORG_TYPE_KEYWORDS = {
    # ---- 6 个含"理财"的机构类型：专指理财子 ----
    '国有理财公司': ['国有行理财子'],  # 专指 bc=1，不含 bc=6 国有银行
    '国有理财': ['国有行理财子'],      # 同上
    '股份理财公司': ['股份行理财子'],  # 专指 bc=2，不含 bc=7 股份制银行
    '股份制理财公司': ['股份行理财子'],  # v2.1.12 新增：股份制=股份
    '股份制理财': ['股份行理财子'],      # v1.2 修复：无"公司"后缀变体（如"股份制理财发行的"）
    '股份理财': ['股份行理财子'],
    '城商理财公司': ['城商行理财子'],  # 专指 bc=3，不含 bc=8 城商行
    '城商理财': ['城商行理财子'],
    '农商理财公司': ['农商行理财子'],  # 专指 bc=4，不含 bc=9 农商行
    '农商理财': ['农商行理财子'],
    '合资理财公司': ['合资行理财子'],  # 专指 bc=5
    '合资理财': ['合资行理财子'],
    # ---- 5 个精确单值（理财子）----
    '国有行理财子': ['国有行理财子'],
    '股份行理财子': ['股份行理财子'],
    '城商行理财子': ['城商行理财子'],
    '农商行理财子': ['农商行理财子'],
    '合资行理财子': ['合资行理财子'],
    # ---- 6 个"银行/行"本体（不含理财子）----
    '国有银行': ['国有银行'],         # bc=6
    '股份制银行': ['股份制银行'],     # bc=7
    '城商行': ['城商行'],             # bc=8
    '农商行': ['农商行'],             # bc=9
    '外资银行': ['外资银行'],         # bc=10
    '农村合作联社': ['农村合作联社'], # bc=11
    # ---- 泛指 ----
    '理财公司': None,  # 特殊：None = 全部 5 类理财子（bc=1-5）
    # ---- v2.1.17 新增：泛指"银行"=全部银行本体（不含理财子）----
    '银行': ['国有银行', '股份制银行', '城商行', '农商行', '外资银行', '农村合作联社'],  # bc=6,7,8,9,10,11
    '全部银行': ['国有银行', '股份制银行', '城商行', '农商行', '外资银行', '农村合作联社'],  # 同上
}

# v2.1.7 修复：bank_classification 数字 → 中文标签 字典
# 依据：lh_dc_wealth_constant_dict (dict_type='bank_classification', valid=1)
# 完整 18 条（详见 diag_bc_dict3.py 输出）
BANK_CLASSIFICATION_DICT = {
    1: '国有行理财子',
    2: '股份行理财子',
    3: '城商行理财子',
    4: '农商行理财子',
    5: '合资行理财子',
    6: '国有银行',
    7: '股份制银行',
    8: '城商行',
    9: '农商行',
    10: '外资银行',
    11: '农村合作联社',
    12: '民营银行',
    13: '其他银行',
    14: '平台机构',
    15: '证券公司',
    16: '资管机构',
    17: '其他非银机构',
    18: '直销银行',
}

# v2.1.7 修复：中文标签 → bank_classification 数字（反向映射）
BANK_CLASSIFICATION_LABEL_TO_VALUE = {v: k for k, v in BANK_CLASSIFICATION_DICT.items()}

# 具体机构名 -> 模糊匹配关键词（用于 org_abbreviation 模糊查询）
# 任务表中出现的具体机构
SPECIFIC_ORG_NAMES = [
    '招银理财', '信银理财', '杭银理财', '光大理财', '工银理财',
    '建信理财', '中银理财', '农银理财', '交银理财', '中邮理财',
    '兴银理财', '浦银理财', '民生理财', '华夏理财',
    '渤银理财', '宁银理财', '苏银理财', '南银理财',
    '渝农商理财', '泰信理财', '上银理财',
]


def parse_org_scope(content: str) -> Tuple[Optional[str], Optional[str]]:
    """从任务内容解析机构范围

    Returns:
        (org_name, org_type):
          - org_name: 具体机构名（如 '招银理财'），无则 None
          - org_type: 机构类型关键词（如 '城商理财公司'），无则 None
          - 全市场/理财公司场景返回 (None, '理财公司')
    """
    if not content:
        return None, None
    # 优先匹配具体机构名
    for name in SPECIFIC_ORG_NAMES:
        if name in content:
            return name, None

    # v2.1.25 修复：先检查 ORG_TYPE_KEYWORDS 中的精确机构类型（不含泛指词）
    #   避免"股份制理财公司"被全市场组合逻辑误判（因"理财公司"是"股份制理财公司"子串）
    #   仅排除泛指词 '理财公司' 和 '银行'，它们在全市场组合中单独处理
    _GENERIC_ORG_TYPES = {'理财公司', '银行', '全部银行'}
    for org_type, _ in ORG_TYPE_KEYWORDS.items():
        if org_type in _GENERIC_ORG_TYPES:
            continue
        if org_type in content:
            return None, org_type

    # v2.1.17 修复：识别"全市场/所有/全部"+"X"和"Y"组合（全市场语义）
    #   "所有/全部"+"X"和"Y"=全市场（org_type=None）
    #   v2.1.25 修复：增加机构类型词校验，避免"所有需要确认的内容和文档"等非机构语义误判
    #   v2.1.27 修复：进一步精确——只有当"全市场/所有/全部"后的"X"和"Y"中含
    #   真正的机构类型词时，才认为是"全市场组合"，否则跳过这段逻辑
    #   避免任务25 "理财公司"等场景被误判为全市场
    _has_org_keyword = any(kw in content for kw in ('银行', '理财公司', '发行机构', '机构'))
    if _has_org_keyword and ('全市场' in content or '全部' in content or '所有' in content):
        # v2.1.27 修复：只有当"全市场/所有/全部"+"X"和"Y"组合中
        #   含"银行"/"理财公司"等明确机构类型词时，才认为是全市场
        #   例："所有理财公司和股份行"=全市场 ✅
        #       "所有需要确认的内容和文档"=不是全市场 ❌（不含"银行/理财公司"）
        #       "所有发行机构"=全市场 ✅
        if ('和' in content or '及' in content or '与' in content or '、' in content):
            # v2.1.27 修复：进一步判断"和"前后的实体是否含机构类型词
            #   提取"和/及/与/、"分隔的左右实体，检查是否含机构类型词
            _SPLIT_PATTERN = re.compile(r'[和及与、]')
            _segments = _SPLIT_PATTERN.split(content)
            # 查找含"全市场/所有/全部"的段
            _trigger_idx = -1
            for i, seg in enumerate(_segments):
                if '全市场' in seg or '全部' in seg or '所有' in seg:
                    _trigger_idx = i
                    break
            # 检查触发段的**下一段**是否含机构类型词
            # 例："所有需要确认的内容"+"和"+"文档" → 下一段"文档"不含机构类型词
            #   "所有发行机构"+"和"+"股份行" → 下一段"股份行"含机构类型词
            if _trigger_idx >= 0 and _trigger_idx + 1 < len(_segments):
                _next_seg = _segments[_trigger_idx + 1]
                _has_org_in_next = any(kw in _next_seg for kw in (
                    '银行', '理财公司', '发行机构', '机构',
                ))
                if _has_org_in_next:
                    return None, None  # 组合 = 全市场
            # 触发段的**前一段**也检查（更严格）
            if _trigger_idx > 0:
                _prev_seg = _segments[_trigger_idx - 1]
                _has_org_in_prev = any(kw in _prev_seg for kw in (
                    '银行', '理财公司', '发行机构', '机构',
                ))
                if _has_org_in_prev:
                    return None, None  # 组合 = 全市场

    # 匹配机构类型
    for org_type, _ in ORG_TYPE_KEYWORDS.items():
        if org_type in content:
            return None, org_type

    # v2.1.17 修复：处理"全市场"+"X"组合
    #   - "全市场"= 所有银行+所有理财公司（org_type=None，全机构）
    #   - "全市场理财公司"= 仅 5 类理财子（org_type='理财公司'）
    #   - "全市场银行"= 仅银行本体（org_type='银行'）
    #   - "全市场国有理财公司"= 仅国有行理财子（已在前面 ORG_TYPE_KEYWORDS 匹配）
    has_full_market = '全市场' in content or '全部机构' in content
    if has_full_market:
        if '理财公司' in content:
            return None, '理财公司'
        if '银行' in content:
            return None, '银行'
        return None, None  # 全市场 = 所有银行+理财公司

    # "所有银行" / "所有发行机构" 等
    if '所有' in content or '全部' in content:
        if '理财公司' in content:
            return None, '理财公司'
        if '银行' in content:
            return None, '银行'
        return None, None

    if '理财公司' in content:
        return None, '理财公司'

    return None, None


def parse_org_names(content: str) -> List[str]:
    """解析任务内容中出现的**全部**具体机构名（v1.2.2 新增）。

    与 ``parse_org_scope`` 的区别：后者仅返回第一个命中的具体机构名，
    本函数用于"工银理财和农银理财"这类多机构同一任务场景，按在内容中
    出现的先后顺序返回去重后的机构名列表。

    Returns:
        机构名列表（可能为空）；无具体机构名时返回 []。
    """
    if not content:
        return []
    hits = []
    for name in SPECIFIC_ORG_NAMES:
        pos = content.find(name)
        if pos >= 0:
            hits.append((pos, name))
    hits.sort(key=lambda x: x[0])
    return [name for _, name in hits]


def parse_date_info(content: str) -> Dict[str, Optional[str]]:
    """从任务内容解析日期信息

    解析支持：
      - "2026年6月底" -> {'date': '2026-06-30', 'type': 'month_end'}
      - "2026年7月" -> {'date': '2026-07-31', 'type': 'month_end'}
      - "2026年7月11日" -> {'date': '2026-07-11', 'type': 'point'}
      - "2026年一季度" -> {'date': '2026-03-31', 'type': 'quarter_end'}
      - "2026年以来" -> {'start': '2026-01-01', 'type': 'since'}
      - "2026年4月到6月" -> {'start': '2026-04-01', 'end': '2026-06-30', 'type': 'range'}

    Returns:
        日期信息字典，含 date/start/end/type 字段
    """
    result = {'date': None, 'start': None, 'end': None, 'type': None}
    if not content:
        return result

    # 年月底：2026年6月底 / 2026年6月份底
    m = re.search(r'(\d{4})年(\d{1,2})月(?:份)?底', content)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        result['date'] = f'{y:04d}-{mo:02d}-{_last_day_of_month(y, mo)}'
        result['type'] = 'month_end'
        return result

    # 区间：2026年4月到6月 / 2026年4月至6月 / 2026年1-6月（连字符）（放在 month 之前，避免被 month 正则吞掉）
    m = re.search(r'(\d{4})年(\d{1,2})月[到至](\d{1,2})月', content)
    if m:
        y = int(m.group(1))
        ms = int(m.group(2))
        me = int(m.group(3))
        result['start'] = f'{y:04d}-{ms:02d}-01'
        result['end'] = f'{y:04d}-{me:02d}-{_last_day_of_month(y, me)}'
        result['type'] = 'range'
        return result
    # v2.1.15 新增：连字符区间 2026年1-6月 / 2026年1月-6月
    #   起始月可带"月"字或不带，结束月必须带"月"字
    m = re.search(r'(\d{4})年(\d{1,2})(?:月)?-(\d{1,2})月', content)
    if m:
        y = int(m.group(1))
        ms = int(m.group(2))
        me = int(m.group(3))
        if 1 <= ms <= 12 and 1 <= me <= 12 and ms <= me:
            result['start'] = f'{y:04d}-{ms:02d}-01'
            result['end'] = f'{y:04d}-{me:02d}-{_last_day_of_month(y, me)}'
            result['type'] = 'range'
            return result

    # 年月（无"底"）：2026年7月 / 2026年7月份（视为整月，同时提供 start/end 供区间类任务）
    # 负向断言排除"底/数字/到/至"，避免误匹配区间和"月底"；
    # v2.1.18（2026-10-28）：允许"X月份"写法（此前 (?![份...]) 会把常见表述"2026年10月份"整条漏解析）
    m = re.search(r'(\d{4})年(\d{1,2})月(?![底\d到至])', content)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        # 若内容含"成立"/"新发"/"到期"等区间语义，视为整月
        result['date'] = f'{y:04d}-{mo:02d}-{_last_day_of_month(y, mo)}'
        result['type'] = 'month'
        # 同时提供 start/end 便于区间类任务
        result['start'] = f'{y:04d}-{mo:02d}-01'
        result['end'] = result['date']
        return result

    # 年季度：2026年一季度/二季度/三季度/四季度
    quarter_map = {'一': 1, '二': 2, '三': 3, '四': 4, '1': 1, '2': 2, '3': 3, '4': 4}
    m = re.search(r'(\d{4})年([一二三四1234])季度', content)
    if m:
        y = int(m.group(1))
        q = quarter_map.get(m.group(2), 1)
        end_month = q * 3
        result['date'] = f'{y:04d}-{end_month:02d}-{_last_day_of_month(y, end_month)}'
        result['type'] = 'quarter_end'
        # 季度区间
        start_month = (q - 1) * 3 + 1
        result['start'] = f'{y:04d}-{start_month:02d}-01'
        result['end'] = result['date']
        return result

    # 具体日期：2026年7月11日
    m = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', content)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        result['date'] = f'{y:04d}-{mo:02d}-{d:02d}'
        result['type'] = 'point'
        return result

    # 年以来：2026年以来
    m = re.search(r'(\d{4})年以来', content)
    if m:
        y = int(m.group(1))
        result['start'] = f'{y:04d}-01-01'
        result['type'] = 'since'
        return result

    # v2.1.12 新增：当前/今天/现在日期识别
    #   "当前存续"/"现在存续"/"今天存续" → 返回今天作为统计日期
    #   此类语义对应 survival_type='point_today'（最新日期存续）
    # v2.1.17 扩展：支持"当前"后接任意中文词（如"当前全市场"），表示"今天"语义
    from datetime import datetime
    import re as _re_dt
    today_kw_match = _re_dt.search(r'(当前存续|当前在续|当前[\u4e00-\u9fff]+|现在存续|今日存续|今天存续)', content)
    if today_kw_match:
        result['date'] = datetime.now().strftime('%Y-%m-%d')
        result['type'] = 'point_today'
        return result

    return result


def _last_day_of_month(year: int, month: int) -> int:
    """返回某年某月的最后一天"""
    if month == 12:
        return 31
    import calendar
    return calendar.monthrange(year, month)[1]


def _parse_bank_names_from_content(content: str) -> List[str]:
    """v2.1.5 新增：从任务内容解析多个银行名

    任务34需求：'导出工商银行、光大银行在...'
    通过顿号（、）分隔多个银行名，每个含"银行"关键词

    v2.1.5 修复：用白名单银行名列表，避免被误识别
    """
    if not content:
        return []
    # v2.1.5 修复：用白名单银行名（覆盖常见银行）
    KNOWN_BANKS = [
        '工商银行', '中国工商银行', '中国工商银行股份有限公司',
        '光大银行', '中国光大银行', '中国光大银行股份有限公司',
        '招商银行', '招商银行股份有限公司',
        '建设银行', '中国建设银行',
        '农业银行', '中国农业银行',
        '中国银行',
        '交通银行',
        '浦发银行',
        '中信银行',
        '民生银行',
        '兴业银行',
        '平安银行',
        '华夏银行',
        '广发银行',
        '浙商银行',
        '恒丰银行',
        '渤海银行',
        '上海银行', '北京银行', '南京银行', '宁波银行',
        '杭州银行', '江苏银行', '徽商银行', '哈尔滨银行',
        '上海农商银行', '北京农商银行',
        '农业银行', '邮储银行', '邮政储蓄银行',
        '工商银行股份有限公司', '光大银行股份有限公司',
    ]
    found = []
    seen = set()
    # 按银行名长度从长到短匹配，优先匹配长名
    for bank in sorted(KNOWN_BANKS, key=len, reverse=True):
        if bank in content and bank not in seen:
            seen.add(bank)
            found.append(bank)
    return found


def _parse_date_range(content: str) -> Tuple[Optional[str], Optional[str]]:
    """v2.1.5 新增：从任务内容解析日期范围（YYYY-MM-DD, YYYY-MM-DD）

    任务34需求：'2026年7月每天...' -> ('2026-07-01', '2026-07-31')
    """
    if not content:
        return None, None
    # 区间：2026年7月（默认当月1日~最后一天）
    m = re.search(r'(\d{4})年(\d{1,2})月(?:每天|每日|整月|全月|整月|共|之间)?', content)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        last_day = _last_day_of_month(y, mo)
        return f'{y:04d}-{mo:02d}-01', f'{y:04d}-{mo:02d}-{last_day:02d}'
    # 显式区间：2026-07-01 至 2026-07-31
    m2 = re.search(r'(\d{4})-(\d{2})-(\d{2})[到至~](\d{4})-(\d{2})-(\d{2})', content)
    if m2:
        s = f'{m2.group(1)}-{m2.group(2)}-{m2.group(3)}'
        e = f'{m2.group(4)}-{m2.group(5)}-{m2.group(6)}'
        return s, e
    return None, None


def resolve_org_ids(
    org_name: Optional[str] = None,
    org_type: Optional[str] = None,
    db=None,
    exact_name: bool = False,
) -> List[int]:
    """将机构名/类型解析为 org_id 列表

    依据 lh_dc_wealth_org 表：
      - org_name: 默认模糊匹配 org_abbreviation 或 org_name；
        exact_name=True 时按 org_abbreviation/org_name **精确相等**匹配（v1.2.2 新增）
      - org_type: 匹配 bank_classification 字典值

    Args:
        org_name: 具体机构名（如 '招银理财'）
        org_type: 机构类型关键词（如 '城商理财公司'）
        db: 数据库连接（None 时新建临时连接）
        exact_name: 是否对机构名做精确匹配（避免"工银理财"连带命中"高盛工银理财"）

    Returns:
        org_id 列表
    """
    import mydb_module as mm

    own_db = False
    if db is None:
        db = mm.CMyDb(dbname='lh_dc_wealth_investment')
        db.connect_db()
        own_db = True

    try:
        conditions = ['valid = 1']

        # 机构类型 -> bank_classification 字典值（数字）
        # v2.1.7 修复：原代码用字符串 IN（'国有行理财子'）永远为 False，因
        #       bank_classification 实际是数字（1-18）；现改为通过
        #       BANK_CLASSIFICATION_LABEL_TO_VALUE 把 label 转成数字再 IN
        if org_type and org_type in ORG_TYPE_KEYWORDS:
            type_values = ORG_TYPE_KEYWORDS[org_type]
            if type_values is None:
                # "理财公司"：全部 5 个理财公司类型（不含母行）
                type_values = [
                    '国有行理财子', '股份行理财子', '城商行理财子',
                    '农商行理财子', '合资行理财子',
                ]
            # 把 label 列表转换为数字列表（跳过无效 label）
            numeric_values = []
            for label in type_values:
                v = BANK_CLASSIFICATION_LABEL_TO_VALUE.get(label)
                if v is not None:
                    numeric_values.append(v)
                else:
                    # label 不在字典中，记录警告
                    import logging
                    logging.warning(
                        f'[resolve_org_ids] org_type={org_type!r} 含未识别 label={label!r}，已跳过'
                    )
            if numeric_values:
                type_str = ','.join(str(v) for v in numeric_values)
                conditions.append(f'bank_classification IN ({type_str})')
            else:
                # 全部 label 都无效——fallback 到仅 valid=1（保留所有机构）
                import logging
                logging.warning(
                    f'[resolve_org_ids] org_type={org_type!r} 所有 label 都无效，'
                    f'fallback 到 valid=1 全部机构'
                )

        # 具体机构名 -> 精确 / 模糊匹配
        if org_name:
            _name = str(org_name).replace("'", "''")
            if exact_name:
                conditions.append(
                    f"(org_abbreviation = '{_name}' OR org_name = '{_name}')")
            else:
                conditions.append(
                    f"(org_abbreviation LIKE '%{_name}%' OR org_name LIKE '%{_name}%')")

        where = ' AND '.join(conditions)
        sql = f"SELECT id FROM lh_dc_wealth_org WHERE {where}"
        rows = db.read_data(sql)
        return [r['id'] for r in rows] if rows else []
    finally:
        if own_db:
            try:
                db.condb.close()
            except Exception:
                pass


# ============================================================
# 输出路径处理
# ============================================================

def resolve_output_dir(export_file_path: str, task: Dict[str, Any] = None,
                       create: bool = True) -> str:
    """将任务表的"导出文件路径"（相对路径）解析为绝对路径并创建

    任务表中路径形如：6、批量测试/测试数据/基础信息/1、存续产品基本信息
    相对于知识库根目录。

    create 参数（默认 True）：create=False 时仅解析绝对路径、不创建目录，
    供 preview_params（--dry-run 预览）等只读场景使用，避免预览产生建目录副作用。

    v2.1.9 升级：支持路径占位符（方案 A2）
      占位符：
        【序号】    -> 当前任务的"序号"（如 4）
        【业务主题】-> 当前任务的"任务主题"（如"指定机构新发产品基本信息"）
      注意：占位符解析发生在调用层，本函数只处理最终的相对路径->绝对路径

    v2.1.12 彻底修复：路径为空时不再回退到 default，而是根据 task 自动推导
      推导规则：6、批量测试/测试数据/{任务分类}/{序号}、{任务主题}
      避免"导出文件路径"未填时产物落到错误的 default 目录
    """
    if not export_file_path:
        # v2.1.12：路径为空时根据 task 自动推导，不再回退到 default
        if task:
            seq = task.get('序号', '')
            category = task.get('任务分类', '')
            theme = task.get('任务主题', '')
            if category and theme:
                export_file_path = f'6、批量测试/测试数据/{category}/{seq}、{theme}'
            elif category:
                export_file_path = f'6、批量测试/测试数据/{category}'
            else:
                export_file_path = '6、批量测试/测试数据/default'
        else:
            export_file_path = '6、批量测试/测试数据/default'
    if os.path.isabs(export_file_path):
        abs_dir = export_file_path
    else:
        # v2.3 修复：相对路径锚定为知识库根目录（_KB_ROOT = kb_path.get_project_root()），
        #   不再被错误锚定到 scripts/ 下；os.path.normpath 统一混合分隔符，
        #   保证日志路径与实际落盘位置一致。
        abs_dir = os.path.normpath(os.path.join(_KB_ROOT, export_file_path))
    if create:
        os.makedirs(abs_dir, exist_ok=True)
    return abs_dir


def resolve_path_placeholders(path_template: str, task: Dict[str, Any]) -> str:
    """解析任务管理表 col 11 路径模板中的占位符（方案 A2）

    支持占位符：
      【序号】    → task['序号']
      【业务主题】→ task['任务主题']

    示例：
      输入：path_template='6、批量测试/测试数据/基础信息/【序号】、【业务主题】'
            task={'序号': 4, '任务主题': '指定机构新发产品基本信息'}
      输出：'6、批量测试/测试数据/基础信息/4、指定机构新发产品基本信息'

    任务管理表约定（v2.1.9）：
      - col 11 填模板字符串（含占位符），便于用户复制粘贴
      - 实际执行时由 task_router 自动替换为实际值
      - 用户也可直接填实际值（向后兼容）
    """
    if not path_template:
        return ''
    return (path_template
            .replace('【序号】', str(task.get('序号', '')))
            .replace('【业务主题】', str(task.get('任务主题', ''))))


def make_timestamp() -> str:
    return datetime.now().strftime('%Y%m%d%H%M%S')


def _resolve_export_name(task: Dict[str, Any]) -> str:
    """解析导出名称（export_name）

    数据源优先级（底层逻辑文档 §10.5 / 通用导出文件要求模板 §2.2）：
      1. 确认项"导出文件和检查文件名称"（剥离 `_导出_{时间戳}` / `_检查_{时间戳}` 模板后缀）
      2. 确认项"导出项目名称"（剥离模板后缀；排除"任务主题"占位默认值）
      3. 任务主题（完整保留，不截断括号）——确认项缺失/未注册时的回退
      4. 兜底 `任务{序号}`

    export_name 为最终文件名前缀：`{export_name}_导出_{timestamp}` / `{export_name}_检查_{timestamp}`。
    任务主题含中文括号（如"全市场产品的存续规模查询（2026-03-31）"）时严禁按固定长度截断
    （原 [:20] 会把括号截断为"（2026-03"）。
    """
    try:
        from confirmation_status import get_records
        _recs = get_records()
    except Exception:
        _recs = None

    def _strip_template(val: str) -> str:
        # 剥离模板后缀：_导出_{时间戳} / _检查_{时间戳} / _导出_20260802214100 等
        val = re.sub(
            r'_导出_\{\{?\s*[^}]*\}?\}|_检查_\{\{?\s*[^}]*\}?\}|_导出_\d{8,}|_检查_\d{8,}',
            '', val,
        )
        return val.strip('_').strip()

    # 优先级 1：确认项"导出文件和检查文件名称"
    if _recs:
        _rec = _recs.get('导出文件和检查文件名称')
        if _rec and getattr(_rec, 'value', ''):
            _val = _strip_template(str(_rec.value))
            if _val:
                return _val

    # 优先级 2：确认项"导出项目名称"
    if _recs:
        _rec = _recs.get('导出项目名称')
        if _rec and getattr(_rec, 'value', ''):
            _val = _strip_template(str(_rec.value))
            if _val and _val != '任务主题':
                return _val

    # 优先级 3：任务主题（完整保留，不截断）
    theme = task.get('任务主题') or ''
    if theme and theme != f'任务{task.get("序号", "")}':
        return re.sub(r'[\\/:*?"<>|]', '', theme).strip()

    # 兜底
    return f'任务{task.get("序号", "")}'


def build_export_filename(task: Dict[str, Any], timestamp: str) -> str:
    """构建导出文件名：{export_name}_导出_{时间戳}.xlsx

    export_name 数据源优先级（见 _resolve_export_name）：
      确认项"导出文件和检查文件名称" → "导出项目名称" → 完整任务主题（不截断中文括号）。
    """
    export_name = _resolve_export_name(task)
    return f'{export_name}_导出_{timestamp}.xlsx'


def build_check_filename(task: Dict[str, Any], timestamp: str) -> str:
    """构建检查报告文件名：{export_name}_检查_{时间戳}.md"""
    export_name = _resolve_export_name(task)
    return f'{export_name}_检查_{timestamp}.md'


def build_export_filename_with_seq_date(task: Dict, target_date: str, timestamp: str) -> str:
    """构建导出文件名（用户确认格式：含任务序号+日期）

    格式：任务{序号}_{主题}_{YYYYMMDD}_导出_{HHMMSS}.xlsx
    示例：任务1_存续产品基本信息_20260630_导出_123045.xlsx

    export_name 数据源优先级（与 build_export_filename 一致，见 _resolve_export_name）：
      确认项"导出文件和检查文件名称" → "导出项目名称" → 完整任务主题（不截断中文括号）。

    交互式单任务（AI 对话驱动，task 无任务表序号）：序号为空时**不加**"任务{seq}_"前缀，
    直接以用户确认名称命名，保持批量任务（必有整数序号）行为完全不变。
    """
    seq = task.get('序号')
    export_name = _resolve_export_name(task)
    date_part = target_date.replace('-', '') if target_date else '00000000'
    time_part = timestamp[8:] if len(timestamp) >= 14 else timestamp
    if seq in (None, ''):
        return f'{export_name}_{date_part}_导出_{time_part}.xlsx'
    return f'任务{seq}_{export_name}_{date_part}_导出_{time_part}.xlsx'


def build_check_filename_with_seq_date(task: Dict, target_date: str, timestamp: str) -> str:
    """构建检查报告文件名（与导出文件同前缀；交互式无序号任务同样不加任务前缀）"""
    seq = task.get('序号')
    export_name = _resolve_export_name(task)
    date_part = target_date.replace('-', '') if target_date else '00000000'
    time_part = timestamp[8:] if len(timestamp) >= 14 else timestamp
    if seq in (None, ''):
        return f'{export_name}_{date_part}_检查_{time_part}.md'
    return f'任务{seq}_{export_name}_{date_part}_检查_{time_part}.md'


def scan_excel_stats(filepath: str) -> Tuple[int, int]:
    """扫描导出的 Excel 文件，返回 (数据行数不含表头, sheet数量)

    表头行检测优先级（v2.2 修复，复用检查管线 _detect_header_row_from_metadata 逻辑）：
      1. Excel properties.title 中的 header_row=N 元数据（1-indexed）：
         - daily_evaluation 主题：header_row=1（表头在第 1 行）
         - export_unified_excel 数据底稿：header_row=4
      2. 兜底（无元数据）：数据底稿表头在第 4 行，其他 sheet 表头在第 3 行

    口径说明（v2.2 修复）：
      - 概览 sheet（导出概览）不计入数据行（此前会把概览行数虚增进产品数量）
      - 主数据 sheet（数据底稿/主汇总表/评价结果）按元数据 header_row 扣除表头
    """
    if not filepath or not os.path.exists(filepath):
        return 0, 0
    try:
        # 仅统计行数和 sheet 数，不需要公式值，故不使用 data_only
        wb = openpyxl.load_workbook(filepath)
        sheet_count = len(wb.sheetnames)

        # 从元数据读取主数据表头行（与检查管线一致，解耦硬编码 header_row）
        header_row = 4  # 兜底：MySQL 数据底稿约定
        try:
            title_meta = wb.properties.title or ''
            if 'header_row=' in title_meta:
                for part in title_meta.split(';'):
                    if part.startswith('header_row='):
                        header_row = int(part.split('=', 1)[1])
                        break
        except Exception:
            pass

        total_rows = 0
        for sn in wb.sheetnames:
            if sn == '导出概览':
                # 概览 sheet 不计入数据行（避免虚增产品数量）
                continue
            ws = wb[sn]
            rows = ws.max_row or 0
            # 主数据 sheet 按元数据扣除表头；其他 sheet 兜底扣 3 行
            header_rows = header_row if sn in MAIN_DATA_SHEET_NAMES else 3
            total_rows += max(0, rows - header_rows)
        wb.close()
        return total_rows, sheet_count
    except Exception:
        return 0, 0


def merge_fee_export_files(source_files, out_path, task=None, overview_config=None,
                           target_date=None, time_range='point',
                           product_dimension='sub', logger=None) -> str:
    """把多个同结构费率导出文件的主数据 Sheet 纵向合并为一个文件。

    2026-11-02 新增：费率确认项改为「费率导出内容」多选后，
    同时勾选说明书费率与实际执行费率且用户选择「合并为一张表」时使用。
    - 行的区分依赖源文件已带「费率类型」列（说明书费率 / 实际执行费率）；
    - 字段顺序以最后一个源文件（实际执行费率，字段最全）为主，其余列追加在后；
    - 合并文件重新生成法律声明页与导出概览。

    Returns:
        合并后文件路径（out_path）。
    """
    import pandas as pd
    from openpyxl import load_workbook
    from disclaimer_sheet import add_disclaimer_sheet
    from export_overview import generate_and_save_overview

    frames = []
    for path in source_files:
        frames.append(pd.read_excel(path, sheet_name=MAIN_DATA_SHEET_NAME))
    if not frames:
        raise ValueError('merge_fee_export_files: 没有可合并的源文件')

    order = list(frames[-1].columns)
    for frame in frames[:-1]:
        for col in frame.columns:
            if col not in order:
                order.append(col)
    merged = pd.concat(frames, ignore_index=True, sort=False)
    merged = merged[order]

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with pd.ExcelWriter(out_path, engine='openpyxl') as writer:
        merged.to_excel(writer, sheet_name=MAIN_DATA_SHEET_NAME, index=False)

    try:
        wb = load_workbook(out_path)
        add_disclaimer_sheet(wb)
        wb.save(out_path)
        wb.close()
    except Exception as e:
        if logger:
            logger.warn(f'  合并文件法律声明页生成失败（不影响主数据）: {e}')

    try:
        wb = load_workbook(out_path)
        config = {
            'product_dimension': product_dimension,
            'target_date': target_date,
            'survival_type': 'point' if time_range == 'point' else 'range',
            'date_method': 'exact_date',
        }
        if overview_config:
            config.update(overview_config)
        generate_and_save_overview(
            config=config, df_summary=merged, output_path=out_path,
            wb=wb, task=task)
        add_disclaimer_sheet(wb)
        wb.save(out_path)
    except Exception as e:
        if logger:
            logger.warn(f'  合并文件导出概览生成失败（不影响主数据）: {e}')
    finally:
        try:
            wb.close()
        except Exception:
            pass
    if logger:
        logger.info(f'  已合并 {len(source_files)} 份费率数据 → {out_path}')
    return out_path


def find_check_file(output_dir: str, check_filename: str) -> Optional[str]:
    """在输出目录查找检查报告文件

    检查报告由 query_engine.export_unified_excel 自动生成（规范36）。
    实际命名约定（v2.1.7 登记）：
      - data_check_analyzer.py::run_data_check() 接收导出文件路径作为 data_file_path
      - 若不传入 report_filename_base，则报告文件名 = {导出文件basename}_检查_{timestamp}.md
      - 实际生成文件名形如：任务1_存续产品基本信息_20260630_导出_140723_检查_20260727_141321.md

    本函数查找策略：
      1. 精确匹配传入的 check_filename
      2. 模糊匹配：取导出文件前缀（去掉"检查_时间戳"部分），扫描所有 .md，按时间戳最大返回
    """
    if not os.path.isdir(output_dir):
        return None
    # 1. 精确匹配
    exact = os.path.join(output_dir, check_filename)
    if os.path.exists(exact):
        return exact
    # 2. 模糊匹配
    base = os.path.splitext(check_filename)[0]  # 去掉扩展名

    # 2a. 前缀匹配（最严格）
    candidates = []
    for fn in os.listdir(output_dir):
        if fn.endswith('.md') and '检查' in fn:
            candidates.append(fn)

    if not candidates:
        return None

    # 优先匹配前缀
    prefix_matches = [fn for fn in candidates if fn.startswith(base)]
    if prefix_matches:
        candidates = prefix_matches

    # 2b. 若多个候选，取时间戳最大的（文件名末尾通常为 _YYYYMMDD_HHMMSS）
    # 简单按文件名排序后取最后一个（时间戳越大越靠后）
    candidates.sort()
    return os.path.join(output_dir, candidates[-1])


# ============================================================
# 各任务分类适配器
# ============================================================
# 每个适配器接收 (task, logger) 返回 TaskResult
# 内部解析任务内容参数 -> 调用对应业务模块 -> 收集结果

def parse_field_filters(content: str) -> dict:
    """从任务内容中解析业务字段值筛选条件

    支持的解析模式：
    - "风险等级三级" -> {'风险等级': ['三级']}
    - "投资性质固定收益类" -> {'投资性质': ['固定收益类']}
    - "公募产品" -> {'募集方式': ['公募']}
    - "私募" -> {'募集方式': ['私募']}

    字段别名解析（v1.2.0 新增）：
    - "期限=30-180" -> {'最短持有期限（天）': ['30-180']}（别名自动解析）
    - "产品编码=Z70001" -> {'登记编码': ...}（别名自动解析）

    字符串字段（登记编码、发行机构销售代码、母产品名称、子产品名称）的匹配模式解析：
    - "精确匹配登记编码Z70001" -> {'登记编码': {'values': ['Z70001'], 'match_mode': 'exact'}}
    - "模糊搜索母产品名称工银" -> {'母产品名称': {'values': ['工银'], 'match_mode': 'fuzzy'}}
    - "自定义匹配登记编码Z7000%" -> {'登记编码': {'values': ['Z7000%'], 'match_mode': 'custom'}}
    - "登记编码Z70001"（未指定模式） -> {'登记编码': {'values': ['Z70001'], 'match_mode': 'exact'}}

    v2.1.11 新增：自然语言模式识别
    - "子产品名称中包含"W"" -> {'子产品名称': {'values': ['W'], 'match_mode': 'fuzzy'}}
    - "登记编码含 Z7002" -> {'登记编码': {'values': ['Z7002'], 'match_mode': 'fuzzy'}}
    - 关键词：'中包含' / '包含' / '含' / '中含' / '带' / '带关键词' + 引号或裸值

    v2.1.12 升级：歧义词强制用户确认
    - "产品名称中包含"目标盈"" -> 触发歧义检测
      → 旧版：直接判为"母产品名称"（错误）
      → 新版：要求用户确认"母产品名称 / 子产品名称 / 两者都算"
    - 歧义词检测通过 get_ambiguous_candidates() 实现
    - 返回值：除了 filters 字典外，还会附加 ambiguous_list 列表

    Returns:
        tuple: (filters: dict, ambiguous_list: list)
        - filters: 标准筛选条件字典
        - ambiguous_list: 歧义词列表，每项是 {'raw': '产品名称', 'value': '目标盈', 'match_mode': 'fuzzy', 'candidates': ['母产品名称', '子产品名称']}
    """
    filters = {}
    ambiguous_list = []  # v2.1.12 升级：记录歧义词
    import re

    # 导入别名解析函数
    try:
        from basic_info_fields_runtime import resolve_field_alias, get_ambiguous_candidates
    except ImportError:
        def resolve_field_alias(x):
            return x
        def get_ambiguous_candidates(x):
            return None

    # 风险等级（支持"风险等级为三级"/"风险等级三级"/"风险等级3级"等变体）
    risk_match = re.search(r'风险等级(?:为)?[一二三四五]级|风险等级(?:为)?[1-5](?:级)?', content)
    if risk_match:
        val = risk_match.group()
        # 提取级别
        level_map = {'一': '1', '二': '2', '三': '3', '四': '4', '五': '5'}
        for k, v in level_map.items():
            if k in val:
                filters['风险等级'] = [v]
                break
        if '风险等级' not in filters and any(c.isdigit() for c in val):
            digits = [c for c in val if c.isdigit()]
            if digits:
                filters['风险等级'] = digits

    # v1.0 新增（2026-08-24，固收非标口径确认-情况一）：投资性质三级分类识别
    #   "债+非标"/"债加非标"/"债券+非标类"等口语变体 -> 标准库值 '债券+非标类'
    #   （lh_cal_wealth_classification.lh_secondary_classification2）
    #   注意：须先于二级识别（更精确）；用户已确认「固收非标口径确认」=情况一时，
    #   dispatch 会向任务内容注入标准词 '债券+非标类'，由本段统一解析
    tertiary_non_standard_variants = ['债券+非标类', '债+非标', '债加非标', '债券加非标', '债券非标']
    matched_tertiary_non = any(v in content for v in tertiary_non_standard_variants)
    if matched_tertiary_non:
        filters['投资性质三级'] = ['债券+非标类']

    # v2.1.12 升级：投资性质二级分类优先识别（精确到二级）
    #   例如"偏债混合类"是 investment_type=4（混合类）的二级分类
    #   若任务明确"偏债混合类"等二级词汇，应优先映射为"投资性质二级"而不是"投资性质"
    secondary_classifications = [
        '\u504f\u503a\u6df7\u5408\u7c7b',  # 偏债混合类
        '\u504f\u80a1\u6df7\u5408\u7c7b',  # 偏股混合类
        '\u5e73\u8861\u6df7\u5408\u7c7b',  # 平衡混合类
        '\u5176\u4ed6\u6df7\u5408\u7c7b',  # 其他混合类
        '\u7eaf\u56fa\u6536\u7c7b',        # 纯固收类
        '\u56fa\u6536\u589e\u5f3a\u7c7b',  # 固收增强类
        '\u5176\u4ed6\u56fa\u6536\u7c7b',  # 其他固收类
        '\u4e0d\u542b\u6743\u76ca\u7c7b',  # 不含权益类（备用）
        '\u7075\u6d3b\u914d\u7f6e\u7c7b',  # 灵活配置类
    ]
    matched_secondary = None
    for sec in secondary_classifications:
        if sec in content:
            matched_secondary = sec
            break
    if matched_secondary:
        filters['投资性质二级'] = [matched_secondary]
        # v2.1.12 同时设置主分类（因为 SQL JOIN lh_cal_wealth_classification
        #   仍可通过主分类辅助过滤，缩短范围；但最终过滤走 DataFrame 后过滤）
        # 注意：主分类推断——如果用户用了二级词，就不强制设置主分类
        #   留空由 DataFrame 后过滤按"投资性质二级"精确匹配
    else:
        # 投资性质（主分类）
        for inv_type in ['固定收益类', '权益类', '商品及金融衍生品类', '混合类', '现金管理类']:
            if inv_type in content:
                filters['投资性质'] = [inv_type]
                break

    # 募集方式
    if '公募' in content:
        filters['募集方式'] = ['公募']
    elif '私募' in content:
        filters['募集方式'] = ['私募']

    # v2.1.20 新增：募集币种识别
    #   "外币" = 非人民币（排除性筛选，在 DataFrame 层面排除"人民币"和空值）
    #   具体币种（美元/港币/日元等）也可识别，直接作为精确匹配值
    if '外币' in content:
        filters['募集币种'] = ['外币']
    else:
        for currency in ['人民币', '美元', '港币', '日元', '英镑', '欧元', '澳元', '加拿大元']:
            if currency in content:
                filters['募集币种'] = [currency]
                break

    # 是否初始份额
    if '初始份额' in content:
        if '非初始' in content or '不是初始' in content:
            filters['是否初始份额'] = ['否']
        else:
            filters['是否初始份额'] = ['是']

    # v2.1.12 新增：是否多份额识别
    #   关键判断：先看是否有"否/不"前缀，否则再看是否有"是/多/分"前缀
    #   支持："不分份额" / "非多份额" / "不是多份额" / "是否多份额=否" → 否
    #         "多份额" / "分份额" / "多份额产品" / "分份额产品" / "是否多份额=是" → 是
    #   注："分份额"是"多份额"的同义词（口语习惯）
    import re as _re_multi
    multi_neg_match = _re_multi.search(
        r'(不分份额|非多份额|不是多份额|\u662f\u5426\u591a\u4efd\u989d\s*[=:\uff1a]\s*\u5426)', content
    )
    multi_pos_match = _re_multi.search(
        r'(?<!不)(?<!非)(?<!不是)(?<!非)\u591a\u4efd\u989d|\u5206\u4efd\u989d|\u662f\u5426\u591a\u4efd\u989d\s*[=:\uff1a]\s*\u662f', content
    )
    if multi_neg_match:
        filters['是否多份额'] = ['否']
    elif multi_pos_match:
        filters['是否多份额'] = ['是']

    # 字符串字段筛选（需确认匹配模式）
    # 解析格式："精确匹配登记编码Z70001" 或 "模糊搜索母产品名称工银" 或 "登记编码=Z70001"
    fuzzy_fields = {
        '登记编码': '登记编码',
        '发行机构销售代码': '销售代码',
        '母产品名称': '母产品名称',
        '子产品名称': '子产品名称',
    }

    for cn_name, keyword in fuzzy_fields.items():
        # 尝试匹配 "精确匹配{keyword}{value}" 或 "精确匹配 {keyword} {value}"
        exact_pattern = rf'精确匹配\s*{keyword}\s*[=：]?\s*(\S+)'
        fuzzy_pattern = rf'模糊搜索\s*{keyword}\s*[=：]?\s*(\S+)'
        # both_pattern 允许"精确...模糊...{keyword}"或"模糊...精确...{keyword}"
        # 使用 .* 连接，允许中间出现"匹配""搜索"等动词
        both_pattern = rf'(?:精确.*模糊|模糊.*精确).*{keyword}\s*[=：]?\s*(\S+)'
        custom_pattern = rf'自定义匹配\s*{keyword}\s*[=：]?\s*(\S+)'
        plain_pattern = rf'{keyword}\s*[=：]\s*(\S+)'

        # v2.1.11 新增：自然语言模式（如"产品名称中包含"目标盈""）
        #   关键词：'中包含' / '包含' / '含' / '中含' / '带' / '含'
        #   目标值：引号（""/''）内 or 紧跟关键词的非空白序列
        # v2.1.12 升级：歧义词检测
        #   - 非歧义词 alias（母产品名/子产品名/产品编码/销售代码）→ 直接归类
        #   - 歧义词 alias（产品名称/产品名）→ 记录到 ambiguous_list
        #   注：歧义词需要被检查，但为了能识别到它们，需要在某个字段的 alias 列表中
        #     这里选择母产品名称/子产品名称 都加入歧义词 alias
        nl_field_aliases = {
            '母产品名称': ['母产品名', '母产品名称'],
            '子产品名称': ['子产品名', '子产品名称'],
            '登记编码': ['登记编码', '产品编码', '产品登记编码'],
            '发行机构销售代码': ['发行机构销售代码', '销售代码'],
        }
        # 歧义词 alias——只加到"母产品名称"字段（避免重复触发）
        #   理由：子产品名称字段循环时，"子产品名" alias 已能匹配"子产品名称"内容
        #         不需要再让"产品名称"歧义 alias 在此字段出现
        ambiguous_aliases = ['产品名称', '产品名']
        # 当前 cn_name 字段对应的 nl_patterns
        nl_patterns = []
        # 非歧义词 alias
        for alias in nl_field_aliases.get(cn_name, []):
            # v2.1.12 升级：verbs 升级，支持"中含有"（如"登记编码中含有"）
            #   "登记编码中含有"实际是"登记编码" + "中" + "含有"——verb 模式需包含
            nl_patterns.append(rf'{re.escape(alias)}\s*(?:中含有|中包含|含有|中含|含|带有|带|包含)\s*[\u201c\u201d\"]\s*(\S+?)\s*[\u201c\u201d\"]')
            nl_patterns.append(rf'{re.escape(alias)}\s*(?:中含有|中包含|含有|中含|含|带有|带|包含)\s*(\S+)')
        # 歧义词 alias——只加到"母产品名称"字段（避免重复触发）
        # v2.1.12 第六版（最终）：歧义 alias 完整添加——
        #   关键洞察：当内容"子产品名称中包含W"时
        #   - 母产品名 alias 模式不匹配（内容是"子产品名称"不是"母产品名"）
        #   - "产品名称" alias 模式能匹配（span=3）——但**长 alias 优先**——"子产品名"也匹配 span=2
        #   - 所以子产品名 alias 会"胜出"——直接归类到 子产品名
        #   - "产品名称" alias 触发歧义——但因已归类，不会重复加入 ambiguous
        #   移除 lookbehind 限制——因为 span 优先级足以正确选 alias
        if cn_name == '母产品名称':
            for alias in ambiguous_aliases:
                nl_patterns.append(rf'{re.escape(alias)}\s*(?:中含有|中包含|含有|中含|含|带有|带|包含)\s*[\u201c\u201d\"]\s*(\S+?)\s*[\u201c\u201d\"]')
                nl_patterns.append(rf'{re.escape(alias)}\s*(?:中含有|中包含|含有|中含|含|带有|带|包含)\s*(\S+)')

        exact_match = re.search(exact_pattern, content)
        fuzzy_match = re.search(fuzzy_pattern, content)
        both_match = re.search(both_pattern, content)
        custom_match = re.search(custom_pattern, content)
        plain_match = re.search(plain_pattern, content)
        # v2.1.12 升级：nl_match 选 span 最小（最靠前）的 alias
        #   旧逻辑：按 alias 在列表中顺序——可能选中错误的 alias
        #   新逻辑：按出现位置——如"子产品名称"在内容中比"产品名称"靠前
        # v2.1.12 第四版：start 相同时，end 小的优先（更精确匹配）——避免贪婪
        #   例：内容"产品名称中包含"目标盈"的产品..."
        #     p1（带引号）: start=38, end=50, value="目标盈"
        #     p2（无引号）: start=38, end=64, value="\"目标盈\"的产品..."
        #   选 p1（end 短）——精确
        # 自定义排序：start 越小越优先（最靠前）；start 相同时 end 越小越优先（更精确）
        # 用 functools.cmp_to_key 实现真正的"两阶段比较"
        from functools import cmp_to_key
        def _nl_cmp(a, b):
            # a 胜（返回负数） vs b 胜（返回正数）
            if a.start() != b.start():
                return a.start() - b.start()  # start 小的胜
            # start 相同——end 小的胜（更精确——精确匹配引号包住的部分）
            return a.end() - b.end()
        nl_candidates = []
        for p in nl_patterns:
            m = re.search(p, content)
            if m:
                nl_candidates.append(m)
        nl_match = None
        if nl_candidates:
            nl_match = min(nl_candidates, key=cmp_to_key(_nl_cmp))

        # 优先级：both > custom > exact > fuzzy > plain > natural_language
        # both 必须在 exact/fuzzy 之前检查，否则 "精确匹配模糊搜索..." 会被
        # exact_pattern 或 fuzzy_pattern 抢先匹配，导致 both 永远不被选中
        if both_match:
            filters[cn_name] = {'values': [both_match.group(1)], 'match_mode': 'both'}
        elif custom_match:
            filters[cn_name] = {'values': [custom_match.group(1)], 'match_mode': 'custom'}
        elif exact_match:
            filters[cn_name] = {'values': [exact_match.group(1)], 'match_mode': 'exact'}
        elif fuzzy_match:
            filters[cn_name] = {'values': [fuzzy_match.group(1)], 'match_mode': 'fuzzy'}
        elif plain_match:
            # 未指定匹配模式，默认 exact（用户需在确认环节强制确认）
            filters[cn_name] = {'values': [plain_match.group(1)], 'match_mode': 'exact'}
        elif nl_match:
            # v2.1.11：自然语言识别（如"产品名称中包含"目标盈""）
            #   默认按 fuzzy 模式处理（"包含"语义）
            # v2.1.12 升级：检测歧义词（如"产品名称"）——不直接判给母产品名称
            val = nl_match.group(1)
            # 清理尾部标点（如"的"）
            val = val.rstrip('的了')
            # 提取 alias（动词前的部分）
            full_text = nl_match.group(0)
            _verb_re_search = re.search(r'(?:中含有|中包含|含有|中含|含|带有|带|包含)', full_text)
            if _verb_re_search:
                raw_alias = full_text[:_verb_re_search.start()].strip()
            else:
                raw_alias = cn_name
            # v2.1.12 关键：歧义词检查
            ambiguous_candidates = get_ambiguous_candidates(raw_alias)
            if ambiguous_candidates:
                # 歧义词！记录到 ambiguous_list（不直接判给某个字段）
                # 避免重复添加：按 (raw, value) 唯一
                # v2.1.12 第三版：先记录候选——**循环结束后**再判断是否真的歧义
                #   旧逻辑：每个字段循环时立即判断——但字段循环顺序导致误判
                #   新逻辑：先收集到 ambiguous_candidates 列表——所有字段循环完后统一判断
                if not any(a['raw'] == raw_alias and a['value'] == val for a in ambiguous_list):
                    ambiguous_list.append({
                        'raw': raw_alias,         # 原始别名（"产品名称"）
                        'value': val,             # 目标值（"目标盈"）
                        'match_mode': 'fuzzy',    # 匹配模式
                        'candidates': ambiguous_candidates,  # 候选标准字段
                        'verb': 'contains',       # 语义（包含/等于）
                        'source_cn_name': cn_name,  # 哪个字段循环触发的
                    })
            else:
                # 非歧义词——按 cn_name 写入
                filters[cn_name] = {'values': [val], 'match_mode': 'fuzzy'}

    # 字段别名解析：检查 "字段别名=值" 格式，将别名转换为标准字段名
    # 仅处理尚未被上面识别的 "别名=值" 模式
    alias_pattern = re.findall(r'([^\s=]+)\s*[=：]\s*(\S+)', content)
    for alias_name, alias_value in alias_pattern:
        values = [v.strip() for v in alias_value.split(',') if v.strip()]
        if not values:
            continue

        # 歧义词检查：如"产品名称"可能指母产品名称或子产品名称
        # 非交互场景下默认同时应用到所有候选字段（相当于"两者都应用"）
        ambiguous_candidates = get_ambiguous_candidates(alias_name)
        if ambiguous_candidates:
            for cand_name in ambiguous_candidates:
                if cand_name not in filters:
                    filters[cand_name] = {'values': values, 'match_mode': 'exact'}
            continue

        # 常规别名解析
        std_name = resolve_field_alias(alias_name)
        # 如果解析出了标准名且与原始名不同，且尚未在 filters 中
        if std_name != alias_name and std_name not in filters:
            # 检查是否为字符串字段（需要匹配模式）
            fuzzy_field_names = {'登记编码', '发行机构销售代码', '母产品名称', '子产品名称'}
            if std_name in fuzzy_field_names:
                filters[std_name] = {'values': values, 'match_mode': 'exact'}
            else:
                filters[std_name] = values

    # v2.1.12 第三版：循环结束后，**统一**处理歧义——剔除已被精确归类的
    #   逻辑：歧义 value 如果被任何"具体 alias"（母产品名/子产品名/母产品名称/子产品名称）归类了
    #         → 该歧义已被解决，从 ambiguous_list 中移除
    final_ambiguous = []
    for amb in ambiguous_list:
        is_resolved = False
        for c in ('母产品名称', '子产品名称'):
            f = filters.get(c)
            if f and amb['value'] in f.get('values', []):
                is_resolved = True
                break
        if not is_resolved:
            final_ambiguous.append(amb)
    ambiguous_list = final_ambiguous

    # v2.1.12 升级：返回 (filters, ambiguous_list) 元组
    #   filters: 确定的筛选条件
    #   ambiguous_list: 需要用户确认的歧义词列表
    #   兼容旧代码：旧代码只期望 dict——通过 safe_parse_field_filters 包装
    return filters, ambiguous_list


def safe_parse_field_filters(content: str) -> Tuple[Dict, list]:
    """v2.1.14 新增：parse_field_filters 的安全包装器

    解决问题：parse_field_filters 自 v2.1.12 起返回 (filters, ambiguous_list) 元组，
    但旧适配器代码常写成 `field_filters = parse_field_filters(content)` 然后调用
    `field_filters.items()`，会报 'tuple' object has no attribute 'items'。

    本函数保证无论底层签名如何变化，**都返回 (dict, list) 元组**，
    适配器代码统一按以下安全模式使用：
        field_filters, ambiguous_list = safe_parse_field_filters(content)

    Args:
        content: 任务内容文本

    Returns:
        Tuple[Dict, list]: (filters, ambiguous_list)
    """
    try:
        result = parse_field_filters(content)
        if isinstance(result, tuple) and len(result) == 2:
            return result
        elif isinstance(result, dict):
            return result, []
        else:
            return {}, []
    except Exception:
        return {}, []


# ============================================================
# v2.1.12 升级：歧义词 4 项筛选逻辑确认（强制）
# ============================================================
# 依据：[基础产品信息导出底层逻辑.md § 歧义词处理章节]
# 当 parse_field_filters 返回 ambiguous_list 非空时，必须**显式**让用户选 4 项之一
# ============================================================

AMBIGUOUS_WORD_OPTIONS = [
    {
        'key': '1',
        'field': '母产品名称',
        'description': '母产品名称 LIKE %关键词%（单字段模糊）',
        'logic': None,
    },
    {
        'key': '2',
        'field': '子产品名称',
        'description': '子产品名称 LIKE %关键词%（单字段模糊）',
        'logic': None,
    },
    {
        'key': '3',
        'field': '母产品名称 + 子产品名称',
        'description': '母产品名称 LIKE %关键词% AND 子产品名称 LIKE %关键词%（双字段 AND）',
        'logic': 'AND',
    },
    {
        'key': '4',
        'field': '母产品名称 + 子产品名称',
        'description': '母产品名称 LIKE %关键词% OR 子产品名称 LIKE %关键词%（双字段 OR）',
        'logic': 'OR',
    },
]


def confirm_ambiguous_word(
    ambiguous: Dict,
    task_no: Optional[int] = None,
    user_choice: Optional[str] = None,
    logger=None,
) -> Optional[Dict]:
    """歧义词 4 项筛选逻辑确认

    v2.1.12 新增：当 parse_field_filters 检测到歧义词时，**必须**调用本函数
    让用户在 4 项中明确选择一项（或取消）。

    Args:
        ambiguous: 单个歧义词 dict，格式为：
            {
                'raw': '产品名称',  # 原始别名
                'value': '目标盈',  # 目标关键词
                'match_mode': 'fuzzy',  # 匹配模式
                'candidates': ['母产品名称', '子产品名称'],  # 候选标准字段
                'verb': 'contains',  # 语义
            }
        task_no: 任务序号（用于日志和确认项注册）
        user_choice: 用户选择（'1'/'2'/'3'/'4'/'0'）——非交互场景下可由 AI 传入
        logger: 日志对象

    Returns:
        - 若 user_choice == '0'：返回 None（取消该字段筛选）
        - 若 user_choice == '1'/'2'/'3'/'4'：返回 dict，包含更新后的 filters
          格式为：
          {
              'filters': [
                  {'field': '母产品名称', 'values': ['目标盈'], 'match_mode': 'fuzzy', 'logic': None/AND/OR},
                  ...
              ],
              'choice': '3',
              'choice_description': '...',
          }

        - 若 user_choice 为 None 或不在 5 个选项内：返回 None（需进一步确认）
    """
    if user_choice is None:
        # 非交互场景必须传入 user_choice
        if logger:
            logger.warn(f'  [confirm_ambiguous_word] 歧义词未提供用户选择: {ambiguous.get("raw")}={ambiguous.get("value")}')
        return None

    user_choice = str(user_choice).strip()

    # 取消选项
    if user_choice == '0':
        if logger:
            logger.info(f'  [confirm_ambiguous_word] 用户取消歧义词: {ambiguous.get("raw")}={ambiguous.get("value")}')
        # 写入确认项
        try:
            from confirmation_status import register_confirmed_with_value, user_confirmation_context
            with user_confirmation_context():
                register_confirmed_with_value(
                    f'歧义词_{ambiguous["raw"]}_{ambiguous["value"]}_筛选逻辑',
                    '0（取消）',
                    source='user',
                    task_no=task_no,
                )
        except ImportError:
            pass
        return None

    # 4 项有效选项
    if user_choice not in ('1', '2', '3', '4'):
        if logger:
            logger.warn(f'  [confirm_ambiguous_word] 无效选择: {user_choice}')
        return None

    option = AMBIGUOUS_WORD_OPTIONS[int(user_choice) - 1]

    # 构造返回的 filters 列表
    filters_out = []
    match_mode = ambiguous.get('match_mode', 'fuzzy')
    value = ambiguous.get('value')

    if user_choice == '1':
        # 母产品名称（单字段）
        filters_out.append({
            'field': '母产品名称',
            'values': [value],
            'match_mode': match_mode,
            'logic': None,
        })
    elif user_choice == '2':
        # 子产品名称（单字段）
        filters_out.append({
            'field': '子产品名称',
            'values': [value],
            'match_mode': match_mode,
            'logic': None,
        })
    elif user_choice == '3':
        # AND：双字段都加
        filters_out.append({
            'field': '母产品名称',
            'values': [value],
            'match_mode': match_mode,
            'logic': 'AND',
        })
        filters_out.append({
            'field': '子产品名称',
            'values': [value],
            'match_mode': match_mode,
            'logic': 'AND',
        })
    elif user_choice == '4':
        # OR：双字段都加
        filters_out.append({
            'field': '母产品名称',
            'values': [value],
            'match_mode': match_mode,
            'logic': 'OR',
        })
        filters_out.append({
            'field': '子产品名称',
            'values': [value],
            'match_mode': match_mode,
            'logic': 'OR',
        })

    if logger:
        logger.info(f'  [confirm_ambiguous_word] 歧义词「{ambiguous["raw"]}={value}」'
                   f'用户选 [${user_choice}] {option["description"]}')

    # 写入确认项（v2.1.12：明确记录用户选择）
    try:
        from confirmation_status import register_confirmed_with_value, user_confirmation_context
        with user_confirmation_context():
            register_confirmed_with_value(
                f'歧义词_{ambiguous["raw"]}_{value}_筛选逻辑',
                f'{user_choice}（{option["field"]} | {option["description"]}）',
                source='user',
                task_no=task_no,
            )
    except ImportError:
        pass

    return {
        'filters': filters_out,
        'choice': user_choice,
        'choice_description': option['description'],
    }


def apply_ambiguous_resolutions(
    filters: dict,
    ambiguous_list: list,
    choices: Dict[int, str],
    task_no: Optional[int] = None,
    logger=None,
) -> dict:
    """批量应用歧义词解析结果到 filters

    v2.1.12 新增：调用方（如 AI Agent）一次性传入每个 ambiguous 项的用户选择，
    本函数统一处理并返回更新后的 filters。

    Args:
        filters: parse_field_filters 返回的 filters dict
        ambiguous_list: parse_field_filters 返回的 ambiguous_list
        choices: {ambiguous_index: user_choice} 映射，如 {0: '4', 1: '0'}
        task_no: 任务序号
        logger: 日志对象

    Returns:
        更新后的 filters dict
    """
    if not ambiguous_list:
        return filters

    for idx, amb in enumerate(ambiguous_list):
        user_choice = choices.get(idx)
        if user_choice is None:
            if logger:
                logger.warn(f'  [apply_ambiguous_resolutions] ambiguous[{idx}] 缺用户选择，跳过: {amb.get("raw")}')
            continue

        result = confirm_ambiguous_word(amb, task_no=task_no, user_choice=user_choice, logger=logger)
        if result is None:
            # 取消选项 [0]
            continue

        for f in result['filters']:
            field = f['field']
            values = f['values']
            match_mode = f['match_mode']
            logic = f.get('logic')
            # 写入 filters——保留 logic 标记
            existing = filters.get(field, {})
            if isinstance(existing, dict) and 'values' in existing:
                # 已存在——合并（简化：覆盖）
                filters[field] = {
                    'values': values,
                    'match_mode': match_mode,
                    'logic': logic,
                }
            else:
                filters[field] = {
                    'values': values,
                    'match_mode': match_mode,
                    'logic': logic,
                }

    return filters


# ============================================================
# v2.4 架构：20 个业务适配器已迁移至 scripts/batch/adapters/（按主题分模块）
#   basic_info / issue_info / establishment / underlying_asset / fixed_fee / floating_fee /
#   maturity_performance / shelf_data / net_value / balance / purchase / net_value_metric /
#   daily_evaluation / investment_scope / non_standard_asset / benchmark / daily_series /
#   specified_product / product_org / win_rate
# 本文件仅保留路由/门禁/参数解析/输出路径/文件名等共性核心；
# 业务执行逻辑严禁写回 task_router（任务代码分离策略，见新任务开发规范）。
# ============================================================
# 辅助函数
# ============================================================

def _find_latest_file(directory: str, ext: str) -> Optional[str]:
    """查找目录下指定后缀的最新文件（按修改时间）"""
    if not os.path.isdir(directory):
        return None
    candidates = []
    for fn in os.listdir(directory):
        if fn.lower().endswith(ext.lower()):
            full = os.path.join(directory, fn)
            candidates.append((os.path.getmtime(full), full))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


def _locate_and_move(result_path: Optional[str], target_dir: str) -> Optional[str]:
    """将模块输出的文件移动到任务指定目录

    某些货架模块输出到自身默认目录，需移动到任务表的"导出文件路径"。
    v2.1.27 修复：Windows下文件可能被占用（导出进程未完全释放句柄），
    先尝试 shutil.move，失败时降级为 shutil.copy + os.remove。
    """
    import shutil
    if not result_path or not os.path.exists(result_path):
        # 降级：在 target_dir 找最新 xlsx
        return _find_latest_file(target_dir, '.xlsx')

    os.makedirs(target_dir, exist_ok=True)
    target_path = os.path.join(target_dir, os.path.basename(result_path))
    if os.path.abspath(result_path) == os.path.abspath(target_path):
        return target_path

    # 先尝试 move（效率高）
    try:
        shutil.move(result_path, target_path)
        return target_path
    except (PermissionError, OSError) as e:
        # v2.1.27：Windows 文件被占用时降级为 copy + remove
        import time as _time
        _time.sleep(0.5)  # 等待文件句柄释放
        try:
            shutil.copy2(result_path, target_path)
            try:
                os.remove(result_path)
            except (PermissionError, OSError):
                pass  # 副本已生成，源文件删除失败可接受
            return target_path
        except Exception as _ce:
            # 终极降级：保留源文件，只返回目标路径
            return target_path
    return target_path


# ============================================================
# 主调度入口
# ============================================================

# 任务序号 -> 任务分类 的映射（用于序号直连场景）
# v2.1.11 升级：与新任务管理表同步（实际 13 个任务分类：基础信息/发行情况/规模数据/净值数据/指标计算/底层资产/成立情况/到期表现/申赎情况/货架数据/固定费率/投资范围/每日评价结果）
# 旧 27 任务（v2.1.10 之前）映射已废弃
TASK_NO_CATEGORY = {
    # 基础信息（任务 1-12）
    1: '基础信息', 2: '基础信息', 3: '基础信息', 4: '基础信息',
    5: '基础信息', 6: '基础信息', 7: '基础信息', 8: '基础信息',
    9: '基础信息', 10: '基础信息', 11: '基础信息', 12: '基础信息',
    # 发行情况（任务 13-15）
    13: '发行情况', 14: '发行情况', 15: '发行情况',
    # 成立情况（任务 16-22）
    16: '成立情况', 17: '成立情况', 18: '成立情况', 19: '成立情况',
    20: '成立情况', 21: '成立情况', 22: '成立情况',
    # 底层资产（任务 23）
    23: '底层资产',
    # 固定费率（任务 24-27）
    24: '固定费率', 25: '固定费率', 26: '固定费率', 27: '固定费率',
    # 到期表现（任务 28-30）
    28: '到期表现', 29: '到期表现', 30: '到期表现',
    # 货架数据（任务 31-34）
    31: '货架数据', 32: '货架数据', 33: '货架数据', 34: '货架数据',
    # 净值数据（任务 35-37）
    35: '净值数据', 36: '净值数据', 37: '净值数据',
    # 规模数据（任务 38-41）
    38: '规模数据', 39: '规模数据', 40: '规模数据', 41: '规模数据',
    # 申赎情况（任务 42-43）
    42: '申赎情况', 43: '申赎情况',
    # 指标计算（任务 44-47）
    44: '指标计算', 45: '指标计算', 46: '指标计算', 47: '指标计算',
}


def _parse_gushou_non_scenario(value: str) -> Optional[str]:
    """解析「固收非标口径确认」取值 -> 场景代码

    Args:
        value: 用户确认的取值字符串（如 '①情况一：债+非标--投资性质三级筛选'）

    Returns:
        'scenario1'（债+非标，投资性质三级筛选）/ 'scenario2'（非标资产业务主题）/ None（无法解析）
    """
    v = (value or '').strip()
    if not v:
        return None
    # 语义词优先（选项序号可能随推荐顺序变化，仅作回退）
    if '投资性质三级' in v or '债券+非标' in v or '债加非标' in v or '债+非标' in v:
        return 'scenario1'
    if '非标资产' in v and ('主题' in v or '业务' in v):
        return 'scenario2'
    if '情况一' in v or v.startswith('①'):
        return 'scenario1'
    if '情况二' in v or v.startswith('②'):
        return 'scenario2'
    return None


def _parse_feibiao_increase_scenario(value: str) -> Optional[str]:
    """解析「非标资产增减口径确认」取值 -> 场景代码

    Args:
        value: 用户确认的取值字符串（如 '①产品级：非标资产占比增加/减少'）

    Returns:
        'product_level'（产品级非标资产占比增减）/ 'asset_level'（具体非标资产规模增减）/ None
    """
    v = (value or '').strip()
    if not v:
        return None
    # 语义词优先
    if '产品级' in v or '占比' in v or '大类' in v:
        return 'product_level'
    if '具体' in v and ('非标' in v or '资产' in v or '规模' in v) or ('明细' in v or '规模增减' in v):
        return 'asset_level'
    if '产品级' in v or v.startswith('①'):
        return 'product_level'
    if '具体' in v or v.startswith('②'):
        return 'asset_level'
    return None


def _apply_feibiao_increase_route(task: Dict[str, Any], logger=None) -> bool:
    """「非标资产增减口径确认」执行联动（强制确认分流，2026-08-24）

    任务内容含"非标"且提到"增加/减少/新增"时，用户已确认口径后的分流执行：
      - ① 产品级：非标资产占比增加/减少（检查底层资产大类占比中非标资产比例变化）
           任务仍走原业务主题（底层资产分析视角），不重路由，仅记录确认口径
      - ② 具体：某个具体非标资产规模增加/减少
           任务分类重路由为「非标资产」，进入非标资产变动明细导出
           （lh_dc_wealth_asset_details_non 变动明细）

    Args:
        task: 任务字典（原地修改 任务分类）
        logger: 日志对象

    Returns:
        bool: 是否发生任务分类重路由（True 时调用方需重新解析适配器并重跑门禁）
    """
    content = task.get('任务内容', '') or ''
    if '非标' not in content or not any(k in content for k in ('增加', '减少', '新增')):
        return False
    try:
        from confirmation_status import get_records
        rec = get_records().get('非标资产增减口径确认')
        value = str(getattr(rec, 'value', '') or '')
    except Exception:
        return False
    scenario = _parse_feibiao_increase_scenario(value)
    if scenario is None:
        return False

    # ① 产品级占比增减：走底层资产大类占比分析视角，不重路由（记录口径即可）
    if scenario == 'product_level':
        if logger:
            logger.info('[非标资产增减口径] ① 产品级（非标资产占比增减）：'
                        '走底层资产大类占比分析，任务分类保持不变')
        return False

    # ② 具体非标资产规模增减：重路由到非标资产主题（变动明细）
    if task.get('任务分类') != '非标资产':
        if logger:
            logger.info(f"[非标资产增减口径] ② 具体非标资产规模增减：任务分类由"
                        f"「{task.get('任务分类')}」重路由为「非标资产」")
        task['任务分类'] = '非标资产'
        return True
    return False


def _apply_gushou_non_route(task: Dict[str, Any], logger=None) -> bool:
    """「固收非标口径确认」执行联动（强制确认分流，2026-08-24）

    任务内容含"固收"或"非标"关键词且用户已确认口径时的分流执行：
      - 情况一（债+非标）：向任务内容注入标准筛选词「债券+非标类」，
        各适配器经 parse_field_filters 解析为 {'投资性质三级': ['债券+非标类']}，
        任务仍走原业务主题，仅追加投资性质三级筛选条件
      - 情况二（非标资产）：任务分类重路由为「非标资产」，
        进入非标资产业务主题导出（lh_dc_wealth_asset_details_non / _scale）

    Args:
        task: 任务字典（原地修改 任务内容 / 任务分类）
        logger: 日志对象

    Returns:
        bool: 是否发生任务分类重路由（True 时调用方需重新解析适配器并重跑门禁）
    """
    content = task.get('任务内容', '') or ''
    # 固收/非标必须同时出现才触发（2026-08-24 修正：OR 语义 -> AND 语义）
    if '固收' not in content or '非标' not in content:
        return False
    try:
        from confirmation_status import get_records
        rec = get_records().get('固收非标口径确认')
        value = str(getattr(rec, 'value', '') or '')
    except Exception:
        return False
    scenario = _parse_gushou_non_scenario(value)
    if scenario is None:
        return False

    if scenario == 'scenario1':
        # 情况一：注入投资性质三级筛选标准词（已含标准词时不重复注入）
        if '债券+非标类' not in content:
            task['任务内容'] = content.rstrip() + ' 债券+非标类'
            if logger:
                logger.info('[固收非标口径] 情况一（债+非标）：'
                            '已向任务内容注入投资性质三级筛选词「债券+非标类」')
        elif logger:
            logger.info('[固收非标口径] 情况一（债+非标）：任务内容已含筛选词，无需注入')
        return False

    # 情况二：重路由到非标资产主题
    if task.get('任务分类') != '非标资产':
        if logger:
            logger.info(f"[固收非标口径] 情况二（非标资产）：任务分类由"
                        f"「{task.get('任务分类')}」重路由为「非标资产」")
        task['任务分类'] = '非标资产'
        return True
    return False


def dispatch(
    task: Dict[str, Any],
    logger=None,
    require_user_source: bool = False,
    sample_mode: bool = False,
    sample_rows: int = 30,
) -> TaskResult:
    """任务调度主入口

    根据任务分类路由到对应适配器函数并执行。

    Args:
        task: 任务字典（来自 TaskManager）
        logger: 日志对象
        require_user_source: True 时导出门禁**仅认 source='user'**（用户经 AskUserQuestion 主动确认），
             用于交互式单任务导出强制"必须用户确认"，杜绝脚本预置 batch 绕过；
             False 时沿用既有口径（user/default/batch 均放行），保证批量/脚本预置不回归。
        sample_mode: True 时进入"样例导出"阶段——仅导出前 sample_rows 条样例数据
             （产物文件名含 `_样例_`，关闭数据检查与参考 sheet），供用户在参数确认后目视核对。
        sample_rows: 样例条数（默认 30）。

    Returns:
        TaskResult 统一结果

    Raises:
        ValueError: 任务分类不支持
        ConfirmationGateError: 门禁未通过（必填确认项未被用户显式确认）
        sample_data_check.SampleNotVerifiedError: 样例数据检查未通过（决策=是但样例尚未确认无误）
        sample_data_check.SampleDecisionMissingError: 交互式场景未确认"是否导出样例数据检查"
        Exception: 业务模块执行异常

    v2.1.9 升级：dispatch 入口自动解析 col 11 路径占位符
      占位符：【序号】、【业务主题】
      解析后写回 task['导出文件路径']，所有下游函数无感

    v2.6 新增（样例数据检查）：
      非样例模式下执行"样例数据检查门禁"——交互式（require_user_source=True）必须先确认
      "是否导出样例数据检查"；选择"是"时须再确认样例无误，方可全量导出。
      详见 scripts/sample_data_check.py。
    """
    # v2.2 任务计时：标记任务开始时间（幂等；AI 交互模式可提前标记，此处兜底）
    try:
        from task_timing import mark_task_start
        mark_task_start()
    except Exception:
        pass

    # v2.5 用户原始需求记录（root-cause 修复）：dispatch 入口注册当前任务需求描述，
    #   供所有业务主题的概览"用户原始需求"模块兜底读取（含货架等未透传 task/
    #   user_requirement 的包装器），保证每个导出概览都记录用户原始提示词。
    try:
        from confirmation_status import register_task_requirement
        register_task_requirement(str(task.get('任务内容', '') or ''))
    except Exception:
        pass

    # v2.1.9 升级：自动解析 col 11 路径占位符（方案 A2）
    raw_path = task.get('导出文件路径', '')
    if raw_path and ('【序号】' in raw_path or '【业务主题】' in raw_path):
        resolved_path = resolve_path_placeholders(raw_path, task)
        task['导出文件路径'] = resolved_path
        if logger:
            logger.info(f'[路径占位符] 模板: {raw_path}')
            logger.info(f'[路径占位符] 解析: {resolved_path}')

    # 规范 37：为每个任务创建指向 output_dir 的专属日志，使日志随任务产物落盘
    _task_logger = None
    try:
        _output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
        _task_logger = my_log.MyLogger(
            name=f'task_{task.get("序号", "x")}_{make_timestamp()}',
            log_dir=_output_dir,
        )
        if logger:
            logger.info(f'[规范37] 任务日志定向到: {_output_dir}')
    except Exception:
        # 日志创建失败时降级使用传入的 logger
        _task_logger = None
    _exec_logger = _task_logger or logger

    _result = None
    try:
        category = task.get('任务分类')
        if not category:
            # 降级：用序号推断
            seq = task.get('序号')
            if seq and seq in TASK_NO_CATEGORY:
                category = TASK_NO_CATEGORY[seq]
            else:
                raise ValueError(f'任务无分类且无法按序号推断: {task}')

        # v2.6：任务分类别名归一（业务主题目录名 → 官方分类 + 附加标记/引导报错）
        category = _normalize_task_category(task, category, logger=_exec_logger)

        if category not in TASK_CATEGORY_MAP:
            raise ValueError(f'不支持的任务分类: {category}')

        func_name, desc = TASK_CATEGORY_MAP[category]
        executor = globals().get(func_name)
        if executor is None or not callable(executor):
            raise RuntimeError(f'适配器函数未找到: {func_name}')

        if _exec_logger:
            _exec_logger.info(f'=' * 60)
            _exec_logger.info(f'任务 #{task.get("序号")} [{category}] {task.get("任务主题")}')
            _exec_logger.info(f'路由到: {desc} -> {func_name}')
            _exec_logger.info(f'内容: {task.get("任务内容", "")[:100]}')
            _exec_logger.info(f'=' * 60)

        # 批量执行前确认项管理
        pre_execute_confirmation_check(
            task,
            logger=_exec_logger,
            require_user_source=require_user_source,
        )

        # 固收/非标口径强制确认分流（2026-08-24）：
        #   情况一（债+非标）-> 注入投资性质三级筛选词，走原业务主题，导出增加"投资性质三级"列
        #   情况二（非标资产）-> 任务分类重路由为「非标资产」业务主题
        # 非标资产增减口径强制确认分流（2026-08-24）：
        #   ① 产品级占比增减 -> 走底层资产大类占比分析，不重路由
        #   ② 具体非标资产规模增减 -> 任务分类重路由为「非标资产」（变动明细）
        _rerouted = _apply_gushou_non_route(task, logger=_exec_logger) \
            or _apply_feibiao_increase_route(task, logger=_exec_logger)
        if _rerouted:
            # 重路由后重新解析适配器 + 重新门禁（非标资产专项必填项需确认）
            category = task['任务分类']
            func_name, desc = TASK_CATEGORY_MAP[category]
            executor = globals().get(func_name)
            if executor is None or not callable(executor):
                raise RuntimeError(f'适配器函数未找到: {func_name}')
            if _exec_logger:
                _exec_logger.info(f'[固收非标/非标增减口径] 重路由生效: {desc} -> {func_name}')
            pre_execute_confirmation_check(
                task,
                logger=_exec_logger,
                require_user_source=require_user_source,
            )

        # 样例数据检查（导出前）：
        #   样例模式 → 打标记（export_unified_excel 据此仅写前 N 条 + _样例_ 命名）；必须先清除全量标记。
        #   全量模式 → 清除样例标记（防止同一 task 字典复用残留），并执行样例门禁：
        #       交互式（require_user_source=True）必须先确认"是否导出样例数据检查"；
        #       选择"是"时须已确认样例无误，否则暂停（抛 SampleNotVerifiedError）。
        if sample_mode:
            sample_data_check.set_sample_mode(task, sample_rows)
            if _exec_logger:
                _exec_logger.info(f'[样例数据检查] 样例导出阶段：仅导出前 {sample_rows} 条（_样例_ 产物）')
        else:
            sample_data_check.clear_sample_mode(task)
            sample_data_check.assert_sample_gate(task, require_user_source=require_user_source)
            if _exec_logger:
                _passed, _reason = sample_data_check.check_sample_gate(task, require_user_source=require_user_source)
                _exec_logger.info(f'[样例数据检查] 门禁通过：{_reason}')

        _result = executor(task, _exec_logger)
        return _result
    finally:
        # 规范 37：任务结束后关闭任务级日志 handler，释放资源
        if _task_logger:
            _task_logger.close()

        # v2.2 任务计时收尾：成功路径标记结束时间并回填产物；异常路径清空计时便于重试
        try:
            from task_timing import mark_task_end, clear, finalize_artifacts
            if sys.exc_info()[0] is not None:
                # 任务执行异常（含门禁阻断）：清空计时，保证重试后重新计算
                clear()
            else:
                mark_task_end()
                if _result is not None:
                    finalize_artifacts(
                        export_file=getattr(_result, 'export_file', None),
                        check_file=getattr(_result, 'check_file', None),
                    )
        except Exception:
            pass


class ConfirmationGateError(RuntimeError):
    """确认项门禁未通过异常（v2.1.12 新增）

    当所有必填确认项未全部确认时抛出（不再支持 auto_register_defaults 自动注册），
    用于在 batch_runner / agent 中将任务标记为「待确认」并停止后续执行。
    """

    def __init__(self, task_no, unconfirmed: list):
        self.task_no = task_no
        self.unconfirmed = unconfirmed
        super().__init__(
            f'任务 #{task_no} 确认项门禁未通过，未确认项: {unconfirmed}'
        )


def pre_execute_confirmation_check(
    task: Dict[str, Any],
    logger=None,
    require_user_source: bool = False,
) -> None:
    """批量执行前的确认项管理

    流程（v2.1.12 安全加固，v2.1.38 移除自动注册）：
      1. 调用 confirmation_inference 推导该任务需要的全部必填项
      2. 仅打印未确认项清单，不自动注册任何默认值
      3. 校验门禁（check_mandatory_gate）：
         - 通过：返回 None，继续后续导出
         - 未通过：抛出 ConfirmationGateError，调用方应将任务标记为「待确认」。
           所有必填确认项必须由用户通过 AskUserQuestion 显式确认后，
           调用 register_confirmed_with_value 注册方可放行。

    Args:
        task: 任务字典
        logger: 日志对象
        require_user_source: True 时仅认 source='user'（用户主动确认），
            用于交互式单任务导出强制"必须用户确认"。

    Raises:
        ConfirmationGateError: 门禁未通过
    """
    try:
        # 脚本目录（scripts/）应已在 sys.path 中
        from confirmation_inference import (
            infer_required_confirmations,
            infer_unconfirmed_confirmations,
            build_confirmation_checklist_text,
        )
        from confirmation_status import (
            get_status_summary,
        )
    except ImportError as e:
        # 若导入失败，保留原行为（不阻塞导出）
        if logger:
            logger.warn(f'确认项管理模块导入失败，跳过确认清单: {e}')
        return

    # 1) 打印确认清单
    required = infer_required_confirmations(task)
    unconfirmed = infer_unconfirmed_confirmations(task, require_user_source=require_user_source)
    if logger and unconfirmed:
        logger.info('=' * 60)
        logger.info(
            '【确认清单】以下必填项尚未由用户显式确认。'
            '通过 AskUserQuestion 让用户选择后调用 register_confirmed_with_value 注册；'
            '所有必填项必须由用户显式确认，未确认项不会被自动采用默认值。'
        )
        logger.info('=' * 60)
        checklist_text = build_confirmation_checklist_text(task)
        for line in checklist_text.split('\n'):
            logger.info(line)
        logger.info('=' * 60)

        # v2.1.17 强制要求：若"存续产品模式"未确认，必须把 SURVIVAL_MODES 6 种选项
        #   全部完整展示给用户（含每种模式的逻辑描述），不能简化
        #   防止主 agent 漏给"不限定结束日期"对应的模式 4/5/6 选项
        if '存续产品模式' in unconfirmed:
            try:
                from confirmation_inference import SURVIVAL_MODES
                logger.info('')
                logger.info('!' * 60)
                logger.info('【必读】存续产品模式 6 种选项完整说明（主 agent 必须按此 6 种给用户）')
                logger.info('!' * 60)
                logger.info('共 6 种 SURVIVAL_MODES（scripts/confirmation_inference.py:82-124）：')
                for k in ['1', '2', '3', '4', '5', '6']:
                    m = SURVIVAL_MODES.get(k, {})
                    logger.info(f'  {k}. {m.get("name", "?")}（code={m.get("code", "?")}）')
                    logger.info(f'     逻辑：{m.get("description", "?")}')
                logger.info('')
                logger.info('主 agent 行为规则：')
                logger.info('  1) 必须把上面 6 种选项全部以 AskUserQuestion 形式展示给用户')
                logger.info('  2) 含"不限定/不限/全部"等模糊表述 → 主动推荐模式 4（不限定日期但需要成立）')
                logger.info('  3) 含"不限定日期和状态" → 推荐模式 6（全部不限制）')
                logger.info('  4) 含"需要已经成立/已成立" → 推荐模式 5（不限定日期但需要已经成立）')
                logger.info('  5) 用户未指定 → 默认模式 1（统计日期存续）')
                logger.info('!' * 60)
            except ImportError:
                pass

        # v1.4 强制要求：若"评分组合（强制选择）"未确认（每日评价结果任务），
        #   必须把 3 个评分组合 + 辅助业务小类分批清单全部完整展示给用户，不能简化
        #   （《每日评价结果导出底层逻辑.md》§4.7.1：评分组合三选≥1，未选择 → 阻止导出）
        if '评分组合（强制选择）' in unconfirmed or '业务小类（辅助选择）' in unconfirmed \
                or '业务大类' in unconfirmed:
            try:
                from daily_evaluation_fields import (
                    BUSINESS_CATEGORIES, SCORE_PAIR_ORDER,
                    get_sub_category_batches, get_fields_by_sub_category,
                )
                logger.info('')
                logger.info('!' * 60)
                logger.info('【必读】评分组合（强制选择）与业务小类（辅助选择）完整选项'
                            '（主 agent 必须全部展示给用户）')
                logger.info('!' * 60)
                logger.info('评分组合（v1.4 强制，三选≥1，支持多选，§4.7.1）：')
                for i, p in enumerate(SCORE_PAIR_ORDER, 1):
                    logger.info(f'  {i}. {p}（6 字段）')
                logger.info('')
                logger.info('辅助业务小类（清单与批次以运行时为准，支持多选或不选，§4.8.1）：')
                for bi, batch in enumerate(get_sub_category_batches(), 1):
                    logger.info(f'  第 {bi} 批（{len(batch)} 个）：')
                    for s in batch:
                        logger.info(f'    · {s}（{len(get_fields_by_sub_category(s))} 字段）')
                logger.info('')
                logger.info(f'业务大类（v1.4 起可选兼容项，附加过滤维度，{len(BUSINESS_CATEGORIES)} 类）：')
                for i, c in enumerate(BUSINESS_CATEGORIES, 1):
                    logger.info(f'  {i}. {c}')
                logger.info('')
                logger.info('主 agent 行为规则：')
                logger.info('  1) 必须把 3 个评分组合全部以 AskUserQuestion 展示，用户至少选择一项')
                logger.info('  2) 辅助业务小类按批次展示，用户可多选或不选；'
                            '提示词含相关关键词时自动匹配并提供"全字段/指定字段（推荐）"两选项（§4.8.2）')
                logger.info('  3) 未选择评分组合 → 阻止导出（ScorePairSelectionError）')
                logger.info('  4) 未关联业务大类/业务小类字段默认剔除，强制导出项豁免（§4.6.2）')
                logger.info('!' * 60)
            except ImportError:
                pass

    # 2) 未确认项必须由用户显式确认，直接抛出门禁异常（不支持自动注册默认值）
    if unconfirmed:
        if logger:
            logger.error(
                f'❌ 任务 #{task.get("序号")} 门禁未通过：未确认 {unconfirmed}'
            )
        print(
            f'\n❌ 任务 #{task.get("序号")} 门禁未通过：未确认 {unconfirmed}\n'
            f'请在 Excel 任务表中确认/调整，或在对话中通过 AskUserQuestion 显式确认。'
            f'未确认项不会自动采用默认值。\n'
        )
        raise ConfirmationGateError(task.get('序号'), unconfirmed)

    # 3) 门禁校验（确保全部必填项已由用户显式确认）
    from confirmation_checklist import check_mandatory_gate
    passed, missing = check_mandatory_gate(task, require_user_source=require_user_source)
    if not passed:
        if logger:
            logger.error(
                f'❌ 任务 #{task.get("序号")} 门禁仍未通过：未确认 {missing}'
            )
        raise ConfirmationGateError(task.get('序号'), missing)


def preview_params(task: Dict[str, Any]) -> Dict[str, Any]:
    """预览任务解析出的参数（不执行），用于 --dry-run 模式

    Returns:
        参数字典：org_name, org_type, date_info, output_dir
    """
    content = task.get('任务内容', '')
    org_name, org_type = parse_org_scope(content)
    date_info = parse_date_info(content)
    output_dir = resolve_output_dir(task.get('导出文件路径', ''), task, create=False)
    return {
        '序号': task.get('序号'),
        '任务分类': task.get('任务分类'),
        '任务主题': task.get('任务主题'),
        'org_name': org_name,
        'org_type': org_type,
        'date_info': date_info,
        'output_dir': output_dir,
    }


# ============================================================
# v2.4 架构：业务适配器注册中心
# 18 个业务适配器已迁移至 scripts/batch/adapters/（按主题分模块，
#   2026-08-21 修正：此前注释写 11 个，实际已注册 13 个——含每日评价结果、投资范围）。
#   2026-09-17 修正：实际已注册 16 个——含非标资产投资管理、业绩比较基准、逐日序列展示）。
#   2026-09-24 修正：实际已注册 18 个——含浮动费率、指定产品导出）。
# 本段仅为注册别名（路由绑定），业务执行逻辑严禁写回 task_router
# （任务代码分离策略，见《新任务开发规范》）。
# ============================================================

_ADAPTERS_DIR = os.path.join(_THIS_DIR, 'adapters')

# 适配器函数名 -> 适配器模块名（scripts/batch/adapters/{module}.py）
_ADAPTER_MODULE_MAP = {
    '_exec_basic_info': 'basic_info',
    '_exec_issue_info': 'issue_info',
    '_exec_establishment': 'establishment',
    '_exec_underlying_asset': 'underlying_asset',
    '_exec_fixed_fee': 'fixed_fee',
    '_exec_floating_fee': 'floating_fee',  # 第17类（浮动费率）
    '_exec_maturity_performance': 'maturity_performance',
    '_exec_shelf_data': 'shelf_data',
    '_exec_net_value': 'net_value',
    '_exec_balance': 'balance',
    '_exec_purchase': 'purchase',
    '_exec_net_value_metric': 'net_value_metric',
    '_exec_daily_evaluation': 'daily_evaluation',  # 第12个业务主题（ES评价数据库）
    '_exec_investment_scope': 'investment_scope',  # 第13个业务主题（投资范围）
    '_exec_non_standard_asset': 'non_standard_asset',  # 第14个业务主题（非标资产投资管理）
    '_exec_benchmark': 'benchmark',  # 业绩比较基准主题（基准汇总）
    '_exec_daily_series': 'daily_series',  # 第16类（逐日序列展示）
    '_exec_specified_product': 'specified_product',  # 第18个业务主题（指定产品导出）
    '_exec_product_org': 'product_org',  # 第19个业务主题（产品机构）
    '_exec_win_rate': 'win_rate',  # 第20个业务主题（胜率计算）
}


def _load_adapter(module_name: str):
    """加载业务适配器模块（scripts/batch/adapters/{module_name}.py）

    适配器模块内部通过 `from task_router import ...` 复用本模块的公共能力
    （参数解析/输出路径/文件名/门禁/主题模块加载器等）。
    """
    module_path = os.path.join(_ADAPTERS_DIR, f'{module_name}.py')
    module_spec = importlib.util.spec_from_file_location(
        f'adapter_{module_name}', module_path
    )
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f'无法加载业务适配器模块: {module_path}')
    module = importlib.util.module_from_spec(module_spec)
    sys.modules.setdefault(f'adapter_{module_name}', module)
    module_spec.loader.exec_module(module)
    return module


# 兼容别名：使 task_router._exec_xxx 指向适配器模块中的实现（保持既有调用方/测试契约）
if 'task_router' not in sys.modules:
    sys.modules['task_router'] = sys.modules.get(__name__) or sys.modules['__main__']
_exec_basic_info = _load_adapter('basic_info')._exec_basic_info
_exec_issue_info = _load_adapter('issue_info')._exec_issue_info
_exec_establishment = _load_adapter('establishment')._exec_establishment
_exec_underlying_asset = _load_adapter('underlying_asset')._exec_underlying_asset
_exec_fixed_fee = _load_adapter('fixed_fee')._exec_fixed_fee
_exec_floating_fee = _load_adapter('floating_fee')._exec_floating_fee  # 第17个业务主题（浮动费率）
_exec_maturity_performance = _load_adapter('maturity_performance')._exec_maturity_performance
_exec_shelf_data = _load_adapter('shelf_data')._exec_shelf_data
_exec_net_value = _load_adapter('net_value')._exec_net_value
_exec_balance = _load_adapter('balance')._exec_balance
_exec_purchase = _load_adapter('purchase')._exec_purchase
_exec_net_value_metric = _load_adapter('net_value_metric')._exec_net_value_metric
_exec_daily_evaluation = _load_adapter('daily_evaluation')._exec_daily_evaluation  # 第12个业务主题
_exec_investment_scope = _load_adapter('investment_scope')._exec_investment_scope  # 第13个业务主题（投资范围）
_exec_non_standard_asset = _load_adapter('non_standard_asset')._exec_non_standard_asset  # 第14个业务主题（非标资产投资管理）
_exec_benchmark = _load_adapter('benchmark')._exec_benchmark  # 业绩比较基准主题（基准汇总）
_exec_daily_series = _load_adapter('daily_series')._exec_daily_series  # 第17类（逐日序列展示）
_exec_specified_product = _load_adapter('specified_product')._exec_specified_product  # 第18个业务主题（指定产品导出）
_exec_product_org = _load_adapter('product_org')._exec_product_org  # 第19个业务主题（产品机构）
_exec_win_rate = _load_adapter('win_rate')._exec_win_rate  # 第20个业务主题（胜率计算）


if __name__ == '__main__':
    # 自检：预览所有任务的解析参数
    from task_manager import TaskManager

    tm = TaskManager()
    tasks = tm.load_all_tasks()
    print('=' * 70)
    print('任务参数解析预览（dry-run）')
    print('=' * 70)
    for t in tasks:
        params = preview_params(t)
        print(f'\n[#{params["序号"]}] [{params["任务分类"]}] {params["任务主题"]}')
        print(f'  机构: name={params["org_name"]}, type={params["org_type"]}')
        print(f'  日期: {params["date_info"]}')
        print(f'  输出: {params["output_dir"]}')
