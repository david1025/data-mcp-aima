#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
confirmation_inference - 确认项自动推导模块

版本: v1.1.1
最后更新: 2026-10-10（每日评价业务分类说明引用当前运行时清单）
创建日期: 2026-07-27
更新日期: 2026-07-29（v2.1.17：补充 6 种 SURVIVAL_MODES 完整文档说明）
更新日期: 2026-09-14（修正 "现金管理" 关键词误触发 "规模口径"：现金管理类为叠加/派生
  主题，涉及该主题时触发其主题必填项 "近 7 日年化收益率数据源"（现金管理确认项）；
  规模口径为条件触发，仅在需求确实涉及规模数据时确认（"存续规模"/"披露规模" 关键词
  或「规模数据」分类））

核心职责：
  根据任务字典（来自任务管理表），自动推导该任务需要的全部确认项
  （除 10 项通用必填外的专项必填项；v2.1.7 升级：原 9 项 + 存续产品模式）。

设计动机：
  原 confirmation_checklist.py 的清单是"全集"，但用户/Agent 不容易知道
  当前任务需要确认哪些。本模块提供：

    1. KEYWORD_SPECIFIC_KEYWORDS：内容关键词 → 专项确认项
    2. CATEGORY_ADDITIONAL_KEYWORDS：任务分类 → 进一步细化的专项项
    3. infer_required_confirmations(task)：返回当前任务的全部必填确认项
    4. infer_unconfirmed_confirmations(task)：返回未确认的确认项（待用户确认）
    5. build_confirmation_checklist_text(task)：生成用户友好的确认清单文本
    6. SURVIVAL_MODES：6 种存续产品判定模式（v2.1.7 新增通用项）

================================================================
v2.1.17 强制规范：存续产品模式 6 种选项的展示与解析
================================================================

背景：
  任务 11 出现用户回答"不限定结束日期"但被错误地解析为模式 1（统计日期存续），
  导致导出的数据被 `actual_end_date > 2026-07-29` 过滤，丢掉了所有已结束产品。
  根本原因：原 `get_default_value_for` 只展示"默认：1（统计日期存续）"，
            主 agent 也只给 2 个推荐选项给用户，6 种 SURVIVAL_MODES 全部被屏蔽。

强制规范（v2.1.17 起生效）：
  1) 当 `存续产品模式` 在 unconfirmed 列表中时：
     - `pre_execute_confirmation_check` 必须把 6 种 SURVIVAL_MODES 完整打印到日志
     - 主 agent 必须用 AskUserQuestion 把 6 种选项全部展示给用户
     - 不得简化、不得只给"推荐 1 + 推荐 2"

  2) value 解析逻辑（task_router.py 中两处）必须识别"不限定"等模糊表述：
     - 含"不限定"/"不限"/"不要求"/"全部" + "状态" → 模式 6
     - 含"不限定"/"不限"/"不要求"/"全部" + "已经成立"/"已成立" → 模式 5
     - 含"不限定"/"不限"/"不要求"/"全部" + 其他（如"要求成立"） → 模式 4

  3) SURVIVAL_MODES 6 种模式完整定义（必须保持同步）：
     1. 统计日期存续     - 成立 ≤ 统计日期 AND (结束为空 OR > 统计日期)
     2. 最新日期存续     - 成立 ≤ 今天 AND (结束为空 OR > 今天)
     3. 统计区间存续     - 成立 ≤ 统计结束 AND (结束为空 OR > 统计开始)
     4. 不限定日期但需要成立 - 实际募集情况说明 ≠ 5
     5. 不限定日期但需要已经成立 - 成立 ≤ 统计日期 AND ≠ 5
     6. 日期和状态不限制 - 全部不限制

================================================================

与 confirmation_checklist.py 的关系：
  - 本模块仅做"推导"（识别需要的项），不做"注册"（标记已确认）
  - 注册仍走 confirmation_checklist.register_confirmed() / register_confirmed_batch()

使用示例：
    from confirmation_inference import infer_unconfirmed_confirmations

    task = {'序号': 1, '任务分类': '基础信息',
            '任务内容': '导出2026年6月底，全市场所有存续产品的基本信息'}
    missing = infer_unconfirmed_confirmations(task)
    # 输出：['机构范围', '存续产品模式']  # v2.1.7：原 4 项专项 → 2 项
    # → 通过 AskUserQuestion 让用户逐项确认
    # 特别：若"存续产品模式"在 missing 中，必须用 SURVIVAL_MODES 6 种选项
"""

__version__ = '1.1.1'

import importlib.util
import os
import re
import sys
from datetime import date as _date
from typing import Dict, List, Set

# 统一通过 kb_path 建立脚本目录引导，保留 _THIS_DIR 兼容变量。
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_THIS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402,F401

from confirmation_checklist import (
    MANDATORY_ITEMS,
    CATEGORY_SPECIFIC_MANDATORY,
    get_dynamic_mandatory_items,
    get_confirmed_registry,
    is_item_applicable,
)


def filter_applicable_confirmations(items, answers=None):
    """按条件依赖/互斥剔除已判定"不生效"的确认项（v1.4 新增）。

    触发项未确认时保守保留，行为与历史一致；触发项已确认且条件不成立时剔除，
    使批量预置/门禁不再要求这些"实际不生效"的项。
    """
    return {i for i in items if is_item_applicable(i, '', answers)}


# ============================================================
# 6 种存续产品判定模式（v2.1.7 新增：通用必填项）
# ============================================================
# 设计动机：
#   原"存续类型/存续边界口径"是两个独立的专项确认项，但实际场景下它们共同决定了
#   产品过滤逻辑，且容易组合出 6+ 种典型模式。本节将"存续产品模式"提升为通用必填项
#   （2026-08-21 修正：通用必填实际为 11 项，MANDATORY_ITEMS 含"是否需要新发、到期、成立区间确认"），
#   并提供 6 种明确的判定模式供用户/Agent 选择。
#
# 6 种模式对照表：
#   1. 统计日期存续：
#      实际成立日期 ≤ 统计日期 AND (实际结束日期 IS NULL OR 实际结束日期 > 统计日期)
#      AND 实际募集情况说明 ≠ 5（不是募集失败）
#   2. 最新日期存续：
#      实际成立日期 ≤ CURRENT_DATE AND (实际结束日期 IS NULL OR 实际结束日期 > CURRENT_DATE)
#      AND 实际募集情况说明 ≠ 5
#   3. 统计区间存续：
#      实际成立日期 ≤ 统计结束日期 AND (实际结束日期 IS NULL OR 实际结束日期 > 统计开始日期)
#      AND 实际募集情况说明 ≠ 5
#   4. 不限定日期但需要成立：
#      实际募集情况说明 ≠ 5
#   5. 不限定日期但需要已经成立：
#      实际成立日期 ≤ 统计日期 AND 实际募集情况说明 ≠ 5
#   6. 日期和状态不限制：
#      不限制实际成立日期、不限定实际结束日期、不限定实际募集情况说明
#
# v2.1.17 强制：所有依赖"存续产品模式"的下游代码必须支持全部 6 种，
#   不得兜底为模式 1（如 task_router.py 中的"value 解析"必须识别"不限定"等表述）

SURVIVAL_MODES: Dict[str, Dict[str, str]] = {
    '1': {
        'code': 'point_by_stat_date',
        'name': '统计日期存续',
        'description': (
            '产品实际成立日期 ≤ 统计日期 AND (产品实际结束日期为空 OR > 统计日期) '
            'AND 实际募集情况说明 ≠ 5（不是募集失败）'
        ),
    },
    '2': {
        'code': 'point_by_today',
        'name': '最新日期存续',
        'description': (
            '产品实际成立日期 ≤ 当前日期 AND (产品实际结束日期为空 OR > 当前日期) '
            'AND 实际募集情况说明 ≠ 5（不是募集失败）'
        ),
    },
    '3': {
        'code': 'range_by_stat_period',
        'name': '统计区间存续',
        'description': (
            '产品实际成立日期 ≤ 统计结束日期 AND (产品实际结束日期为空 OR > 统计开始日期) '
            'AND 实际募集情况说明 ≠ 5（不是募集失败）'
        ),
    },
    '4': {
        'code': 'founded_only',
        'name': '不限定日期但需要成立',
        'description': '实际募集情况说明 ≠ 5（即不是募集失败），无日期限制',
    },
    '5': {
        'code': 'established_only',
        'name': '不限定日期但需要已经成立',
        'description': (
            '产品实际成立日期 ≤ 统计日期 AND 实际募集情况说明 ≠ 5'
        ),
    },
    '6': {
        'code': 'no_filter',
        'name': '日期和状态不限制',
        'description': '不限制产品实际成立日期、不限定产品实际结束日期、不限定实际募集情况说明',
    },
}


# ============================================================
# 关键词 → 专项确认项 映射
# ============================================================
# 设计思路：v2.1.7 升级后 48 项确认清单中除通用 10 项外，部分专项项需要根据"任务内容"
# 中的关键词进一步触发。本表给出"内容关键词 → 应确认的专项项"的映射规则。

# 逐日序列（逐日宽表）展示的四项口径确认项
#   （2026-09-17 新增，主题「逐日序列确认项」，依据《逐日序列展示导出底层逻辑.md》）
DAILY_SERIES_CONFIRM_ITEMS: Set[str] = {
    '逐日序列日期范围与粒度',   # 自然日 / 交易日
    '逐日序列空值填充规则',     # 前向填充 / 不填充
    '逐日序列成立日截断基准',   # 按维度自动（母产品规模→母，子产品规模及其余→子）/ 统一子 / 不截断
    '逐日序列历史前值回溯范围',  # 回溯至最早年份（2019）/ 仅上一年 / 不回溯
}

# 关键词（必须出现在"任务内容"中）→ 专项确认项集合
KEYWORD_SPECIFIC_KEYWORDS: Dict[str, Set[str]] = {
    # 胜率计算（2026-11-09 新增）：出现"胜率/战胜基准/跑赢基准"即触发阈值口径确认；
    #   统计周期（'胜率统计周期'）为**非强制**项——需求已写明周期时不提问，
    #   故不放入关键词触发集合，仅由任务分类补充项（CATEGORY_ADDITIONAL_KEYWORDS）承载。
    '胜率': {
        '胜率达标口径',
    },
    '战胜基准': {
        '胜率达标口径',
    },
    '跑赢基准': {
        '胜率达标口径',
    },

    # 业绩比较基准：固定费率/到期表现/指标计算常涉及
    # 2026-08-21 修复：原引用 '业绩比较基准方向' 不存在，改为实际确认项 '业绩比较基准比较维度'
    '业绩比较基准': {
        '业绩比较基准比较维度',  # 上限 / 下限 / 区间 / 与下限差异
    },

    # 区间：到期/成立/费率/净值场景的区间边界确认
    # 2026-08-21 修复：原引用 '区间边界确认' 不存在；区间语义已由通用必填项
    #   '是否需要新发、到期、成立区间确认'（MANDATORY_ITEMS）覆盖，此处不再重复触发。
    '区间': set(),

    # 募集规模：规模数据/成立情况场景
    # v2.1.15 修复：'募集规模'不再触发'规模统计口径'
    #   原因：成立情况模块的"募集规模"是固定字段 actual_raising_amount（元->万元转换），
    #         不是规模数据模块的口径选择（披露/存续/测算）。
    #         关键词匹配过于宽泛，导致成立情况任务被误触发。
    #   现仅由'存续规模'/'披露规模'关键词触发，或由规模数据分类专项触发。
    # （此条目保留为空注释，实际触发已移除）

    # 存续规模：规模数据场景
    # 2026-08-21 修复：原引用 '规模统计口径' 不存在，改为实际确认项 '规模口径'
    '存续规模': {
        '规模口径',
    },

    # 披露规模：规模数据场景
    '披露规模': {
        '规模口径',
    },

    # 新发：发行信息场景
    # v2.1.15 修复：'新发日期字段'从通用必填项移至此处，改为条件必填项
    #   仅在"新发"语义下触发，避免成立情况等非新发任务被要求确认
    '新发': {
        '新发或发行类型',
        '新发或发行标准确认',
        '新发日期字段',
    },

    # 货架：APP 货架数据场景
    # 2026-08-21 修复：原引用 '货架位置确认'/'销售渠道确认' 均不存在（已从清单移除），
    #   货架专属确认项现由 CATEGORY_SPECIFIC_MANDATORY['货架数据'] 处理，此处不再触发。
    '货架': set(),

    # 现金管理类：叠加/派生主题（非独立数据主题），其专项确认项按"主题"触发
    # 修正（2026-09-14，用户反馈）：原映射 '现金管理' → {'规模口径'} 系 2026-08-21
    #   由已移除的 '现金管理类统计口径' 占位替换而来，属语义错配——任何含"现金管理"
    #   字样的任务（含"仅导出基本信息"的现金管理任务，如"指定机构类型的当前存续
    #   现金管理类产品查询"）都会被误触发"规模口径"。
    # 修正口径（与主题级 get_trigger_keywords() 对齐）：只要涉及现金管理类主题，
    #   即触发其主题确认项「现金管理确认项」的必填项——近7日年化收益率数据源；
    #   规模口径属**条件触发**（《现金管理类导出底层逻辑.md》§5.1），仅在需求确实
    #   涉及规模数据时确认，由 '存续规模'/'披露规模' 关键词或「规模数据」分类触发。
    '现金管理': {
        '近7日年化收益率数据源',
    },
    '近7日年化': {
        '近7日年化收益率数据源',
    },
    '万份收益': {
        '近7日年化收益率数据源',
    },

    # 到期：到期表现场景
    '到期': {
        '到期收益率口径',     # revenue_end / nav_end
    },

    # 净值：净值数据场景
    # v2.1.31 修正：移除 '净值日期类型' 关键词触发
    #   原因：'净值日期类型' 与 '时间点指标日期获取方式' 语义重复
    #         （两者默认值均为 latest_before），且 '时间点指标日期获取方式'
    #         已通过 CATEGORY_SPECIFIC_MANDATORY['净值数据'] 作为必填项触发。
    #         保留冗余关键词触发会导致概览中出现两条相同语义的确认记录。
    #   现统一保留 '时间点指标日期获取方式' 作为唯一确认项。
    '净值': set(),   # 空集合，不再触发额外专项项（必填项由分类路由处理）

    # 固收/非标口径：不再通过 KEYWORD_SPECIFIC_KEYWORDS 触发（2026-08-24 修正）
    #   原因：KEYWORD_SPECIFIC_KEYWORDS 为 OR 语义——任一带"固收"或"非标"的任务都会触发，
    #         而用户要求"同时含有固收和非标任一关键词"（即固收+非标必须**同时出现**，AND 语义）。
    #         现改由 infer_required_confirmations() 中的显式 AND 判断处理，见下方。
    #   来源：《非标资产导出底层逻辑.md》§4.1

    # 打包价：可选派生字段（规范 40.9）
    #   仅当任务内容**明确提到"打包价"**时，才把「是否导出打包价」列为需确认项
    #   （避免对全部业绩比较基准/固定费率任务强制新增必填项而阻断既有批量任务）。
    '打包价': {
        '是否导出打包价',
    },

    # 逐日序列（逐日宽表）展示（2026-09-17 新增）
    #   仅当需求要求"指定字段在日期序列（逐日/宽表）形式下展示"时触发主题「逐日序列确认项」
    #   的四项口径确认；分类「逐日序列展示」下由 CATEGORY_SPECIFIC_MANDATORY 直接必填。
    '逐日': DAILY_SERIES_CONFIRM_ITEMS,
    '逐日序列': DAILY_SERIES_CONFIRM_ITEMS,
    '每日序列': DAILY_SERIES_CONFIRM_ITEMS,
    '日期序列': DAILY_SERIES_CONFIRM_ITEMS,
    '宽表': DAILY_SERIES_CONFIRM_ITEMS,
}

# 非标资产增加/减少口径确认触发关键词（2026-08-24）
#   用户要求：谈及"非标资产增加/减少/新增"时强制确认是"产品级非标资产占比增减"
#   还是"具体非标资产规模增减"。由 infer_required_confirmations() 显式判断触发。
NON_SCALE_INCREASE_KEYWORDS = ('增加', '减少', '新增')


# ============================================================
# 任务分类 → 额外的专项确认项（在 CATEGORY_SPECIFIC_MANDATORY 之上补充）
# ============================================================
CATEGORY_ADDITIONAL_KEYWORDS: Dict[str, Set[str]] = {
    '指标计算': {
        # 2026-08-21 修复：原引用 '指标口径确认' 不存在，改为实际确认项 '净值指标统计方式'
        '净值指标统计方式',   # 近7日/近1月/近3月等口径选择
    },
    # 逐日序列展示（2026-09-17 新增）：四项日期序列口径确认
    #   （与 CATEGORY_SPECIFIC_MANDATORY['逐日序列展示'] 同源，二者并集后仍为这四项）
    '逐日序列展示': DAILY_SERIES_CONFIRM_ITEMS,
    # 胜率计算（2026-11-09 新增）：仅在任务内部注释说明，不注入补充项——
    #   '胜率达标口径'由关键词触发（强制）；'胜率统计周期'为非强制项，
    #   需求已写明周期时不得提问，由 adapter 从任务内容解析，故不放入本表。
    # '胜率计算': {'胜率达标口径', '胜率统计周期'},
}


# ============================================================
# 公共 API
# ============================================================

def _extract_target_date(content: str) -> str:
    """从任务内容提取统计日期；失败时返回今天。"""
    m = re.search(r'(\d{4})[-年/](\d{1,2})[-月/](\d{1,2})', str(content or ''))
    if m:
        try:
            return f'{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}'
        except ValueError:
            pass
    return _date.today().isoformat()


def _product_org_issuer_followup_required(content: str) -> bool:
    """产品机构·发行关系：判断是否需要追问发行主体口径。

    规则（用户 2026-11-02 确认）：
      - 银行当前无存续发行产品 → 需要追问；
      - 银行存在理财子公司 → 需要追问；
      - 数据库不可用/无法解析机构 → fail-open（返回 True，宁可多问）。
    """
    try:
        from product_org_scope_utils import (
            extract_bank_names, issuer_scope_followup_needed,
        )
        names = extract_bank_names(content)
        if not names:
            return True
        import mydb_module as mm
        db = mm.CMyDb(dbname='lh_dc_wealth_investment')
        db.connect_db()
        try:
            target_date = _extract_target_date(content)
            return any(
                issuer_scope_followup_needed(db, name, target_date)
                for name in names
            )
        finally:
            try:
                db.condb.close()
            except Exception:
                pass
    except Exception:
        return True


def infer_required_confirmations(task: Dict) -> Set[str]:
    """根据任务字典推导该任务需要的全部确认项

    推导规则（按优先级合并）：
      1. 通用必填项（MANDATORY_ITEMS，11 项：含存续产品模式、是否需要新发/到期/成立区间确认）
      2. 任务分类对应专项项（CATEGORY_SPECIFIC_MANDATORY）
      3. 任务分类补充项（CATEGORY_ADDITIONAL_KEYWORDS）
      4. 任务内容关键词触发的项（KEYWORD_SPECIFIC_KEYWORDS）

    Args:
        task: 任务字典，必须包含 '任务分类' 和 '任务内容'

    Returns:
        全部必填确认项名称的 set（去重）
    """
    if not task:
        return set(MANDATORY_ITEMS)

    required = set(MANDATORY_ITEMS)
    category = task.get('任务分类') or ''
    content = (task.get('任务内容') or '').lower()

    # 分类专项
    if category in CATEGORY_SPECIFIC_MANDATORY:
        required |= set(CATEGORY_SPECIFIC_MANDATORY[category])

    # 分类补充
    if category in CATEGORY_ADDITIONAL_KEYWORDS:
        required |= set(CATEGORY_ADDITIONAL_KEYWORDS[category])

    # 内容关键词专项
    for keyword, items in KEYWORD_SPECIFIC_KEYWORDS.items():
        if keyword.lower() in content:
            required |= items

    # 固收/非标口径确认（AND 语义，2026-08-24 修正）：
    #   用户要求"同时含有固收或非标任一关键词"——即任务内容必须**同时出现**"固收"和"非标"
    #   才触发「固收非标口径确认」；仅含其一不触发。（OR -> AND）
    if '固收' in content and '非标' in content:
        required |= {'固收非标口径确认'}

    # 非标资产增减口径确认（2026-08-24 新增）：
    #   用户要求：谈及"非标资产增加/减少/新增"时强制确认
    #     ①产品级：非标资产占比增加/减少（检查底层资产大类占比中非标资产比例变化）
    #     ②具体：某个具体非标资产规模增加/减少
    if '非标' in content and any(k in content for k in NON_SCALE_INCREASE_KEYWORDS):
        required |= {'非标资产增减口径确认'}

    # 固收/非标口径确认豁免（2026-08-24）：任务分类已是「非标资产」时，
    #   该任务本身就是"情况二：进入非标资产业务主题"（路由已明确），
    #   不再要求重复确认「固收非标口径确认」，避免冗余提问。
    if category == '非标资产':
        required.discard('固收非标口径确认')

    # 业绩比较基准 × 净值指标计算 双主题判定（v1.4 新增）
    # 规则（用户确认，权威落点见《业绩比较基准导出底层逻辑.md》§1.1）：
    #   1. 需求提到"业绩比较基准"但未涉及"净值指标计算"相关内容
    #      → 默认产品层面的业绩比较基准数据，进入业绩比较基准业务主题
    #   2. 需求同时提到"业绩比较基准"与"净值指标计算"相关内容
    #      → 必须确认两个内容：
    #        ① 是否需要导出产品级业绩比较基准内容（即进入业绩比较基准业务主题）
    #        ② 根据净值计算指标业务主题，是否需要导出业绩比较基准的表现
    if '业绩比较基准' in content:
        try:
            from benchmark_utils import infer_benchmark_requirement_scope
            scope_info = infer_benchmark_requirement_scope(content)
            if scope_info.get('scope') == 'both':
                required |= {
                    '产品级业绩比较基准导出',   # ① 是否导出产品级业绩比较基准内容
                    '净值指标业绩比较基准',     # ② 净值计算指标主题是否导出业绩比较基准的表现
                }
        except Exception:
            pass  # 判定失败不阻断，仍按关键词规则兜底

    # 产品机构：明确"银行的产品"是发行/代销/托管（2026-11-02 新增）
    #   - 未提及关系（如"兴业银行和中信银行的产品收益对比"）→ 必须追问关系口径；
    #     同时乐观加入发行主体口径，待用户选"发行"后由条件规则生效；
    #   - 明确发行 → 若银行无存续产品或存在理财子公司，追问"历史发行 vs 理财子公司"；
    #   - 明确代销/托管 → 不追问发行主体口径。
    if category == '产品机构':
        try:
            from product_org_scope_utils import (
                detect_relation_from_content, REL_ISSUE,
            )
            relation = detect_relation_from_content(content)
            if relation is None:
                required.add('产品机构关系口径')
                required.add('产品机构发行主体口径')
            elif relation in (REL_ISSUE, 'combined'):
                required.add('产品机构关系口径')
                if _product_org_issuer_followup_required(content):
                    required.add('产品机构发行主体口径')
        except Exception:
            # 解析失败时保守要求关系口径，避免"银行的产品"歧义直接开跑
            required.add('产品机构关系口径')

    return required


def infer_unconfirmed_confirmations(task: Dict,
                                    require_user_source: bool = False,
                                    answers=None) -> List[str]:
    """推导任务需要的、且尚未确认的确认项（确认 provenance 强制）

    Args:
        task: 任务字典
        require_user_source: True 时仅认 source='user'（用户经 AskUserQuestion 主动确认），
            batch/default/programmatic 一律不算；用于交互式单任务导出强制"必须用户确认"。

    Returns:
        未确认的确认项名称列表（已排序）

    说明：
      仅靠裸集合注册（register_confirmed / register_confirmed_batch）不足以视为用户确认；
      本函数与门禁 check_mandatory_gate 口径一致，要求每项均带来源与真实取值。
    """
    required = infer_required_confirmations(task)
    required = filter_applicable_confirmations(required, answers)
    try:
        from confirmation_status import is_item_user_confirmed, is_item_active_confirmed
        check = is_item_active_confirmed if require_user_source else is_item_user_confirmed
        confirmed = {i for i in required if check(i)}
    except Exception:
        confirmed = get_confirmed_registry()
    return sorted(required - confirmed)


def get_default_value_for(item_name: str) -> str:
    """返回某确认项的默认取值（用于"采用默认值"显式确认）

    Args:
        item_name: 确认项名称

    Returns:
        默认取值描述字符串，若无明确默认值则返回 'auto'
    """
    defaults = {
        # 通用必填项（10 项，MANDATORY_ITEMS：含存续产品模式、是否需要新发/到期/成立区间确认）
        '产品维度': 'sub（子产品维度）',
        # v2.1.32 升级：基础排序方式默认值改为标准选项名
        '基础排序方式': '登记编码升序+发行机构销售代码升序',
        # v2.1.32 升级：唯一性检查字段组合默认值改为标准选项名
        '唯一性检查字段组合': '登记编码+发行机构销售代码',
        '唯一性检查统计日期类型': '不使用日期类型',
        '导出项目名称': '任务主题',
        '导出项目路径': '6、批量测试/测试数据/{任务分类}/{序号}、{任务主题}',
        '导出文件和检查文件名称': '任务{序号}_{任务主题}_{YYYYMMDD}_导出_{HHMMSS}.xlsx',
        '最终确认': 'CONFIRM',
        # v2.1.7 新增：存续产品模式（6 种模式之一）
        # v2.1.30 修正：存续产品模式已内置募集情况说明过滤（模式 1-5 含 != 5）
        '存续产品模式': '1（统计日期存续，含实际募集情况说明 ≠ 5）',
        # v2.1.30 移除：'募集情况说明过滤' 已合并到'存续产品模式'
        # v2.1.13 新增：新发日期字段（仅"新发"语义下生效）
        '新发日期字段': '①first_raising_start_date（募集开始日期，推荐）',
        # v2.1.14 新增（v2.1.16 改名）：是否需要新发、到期、成立区间确认
        '是否需要新发、到期、成立区间确认': '①启用（提示需要设置需要新发、到期、成立区间确认）',
        # v2.1.16 新增：产品名称 OR 匹配字段
        '匹配的产品名称字段': '①子产品名称',

        # 基础信息专项
        '机构范围': '全部发行人（含非理财公司）',

        # 指标日期专项
        '统计日期': 'YYYY-MM-DD（取自任务内容）',
        '时间点指标日期获取方式': 'latest_before',

        # 业绩比较基准相关
        # 2026-08-21 修复：原 '业绩比较基准方向' 确认项不存在，改用实际确认项 '业绩比较基准比较维度'
        '业绩比较基准比较维度': '下限',
        # v1.4 新增：需求同时提到"业绩比较基准"与"净值指标计算"内容时的产品级基准导出确认
        # 依据《业绩比较基准导出底层逻辑.md》§1.1：默认产品层面的业绩比较基准数据
        '产品级业绩比较基准导出': '①是（导出产品级业绩比较基准内容，进入业绩比较基准业务主题）',

        # 打包价（规范 40.9，可选派生字段）：默认不追加
        '是否导出打包价': '②否（默认，不追加打包价下限/中枢/上限三列）',

        # 规模/区间相关
        # 2026-08-21 修复：'区间边界确认'/'规模统计口径'/'现金管理类统计口径' 已从清单移除，
        #   区间语义由 '是否需要新发、到期、成立区间确认'（通用必填）覆盖；
        #   规模口径统一使用实际确认项 '规模口径'
        '规模口径': '披露规模（disclosure）',
        '到期收益率口径': 'revenue_end',
        # v2.1.31 移除：'净值日期类型' 已合并到 '时间点指标日期获取方式'
        #   原因：两者语义重复，统一使用 '时间点指标日期获取方式' 作为唯一确认项

        # 发行/货架
        '新发或发行类型': '时间点成立',
        '新发或发行标准确认': 'sub（子产品标准）',
        # 2026-08-21 修复：'货架位置确认'/'销售渠道确认' 已从清单移除（货架专属项由分类路由处理）

        # 指标计算
        # 2026-08-21 修复：原 '指标口径确认' 不存在，改用实际确认项 '净值指标统计方式'
        '净值指标统计方式': '取自任务内容（近7日/近1月/近3月/...）',

        # v1.4 每日评价结果：评分组合（强制选择，§4.7.1）+ 业务小类（辅助选择，§4.8.1）
        #   评分组合三选≥1（支持多选）；业务小类以当前 AUXILIARY_SUB_CATEGORIES 为准（可选）；
        #   业务大类为 v1.4 起可选兼容项（附加过滤维度）。
        '评分组合（强制选择）': '收益评分+收益评分击败、风险评分+风险评分击败、综合评分+综合评分击败（三选≥1，支持多选）',
        '业务小类（辅助选择）': '（辅助选择，可多选或不选；按提示词关键词自动匹配并提供全字段/指定字段两选项）',
        '业务大类': '理财产品收益评价结果表、理财产品风险评价结果表、理财产品综合评价结果表（v1.4 起可选）',

        # v1.0 投资范围（《投资范围导出底层逻辑.md》§6 确认流程）
        '投资范围导出字段': '全部 11 类（货币类/固定收益类/标债类/非标类/权益类/商品类/其他类/是否类/优先股类/国债期货类/其他字段）',
        '投资范围产品维度': '母产品维度（product，product_id 关联）',

        # v1.0 逐日序列展示（2026-09-17 新增，《逐日序列展示导出底层逻辑.md》）
        '逐日序列日期范围与粒度': '①自然日（含周末与节假日，逐日各占一列）',
        '逐日序列空值填充规则': '①前向填充（空值用左侧最近一个非空值向后填充）',
        '逐日序列成立日截断基准': (
            '①按数据维度自动选择（母产品规模→母产品实际成立日期；'
            '子产品规模及其余→子产品实际成立日期）'
        ),
        '逐日序列历史前值回溯范围': '①倒序回溯至最早年份（默认，当前 2019）',
    }
    # v2.1.17 修复：存续产品模式的默认提示列出 6 种 SURVIVAL_MODES 选项
    #   原"默认：1（统计日期存续...）"只显示一种，用户无法选择其他 5 种
    if item_name == '存续产品模式':
        return (
            '共 6 种模式可选（详见 SURVIVAL_MODES）：\n'
            '    1. 统计日期存续 - 成立 ≤ 统计日期 AND (结束为空 OR > 统计日期)\n'
            '    2. 最新日期存续 - 成立 ≤ 今天 AND (结束为空 OR > 今天)\n'
            '    3. 统计区间存续 - 成立 ≤ 统计结束 AND (结束为空 OR > 统计开始)\n'
            '    4. 不限定日期但需要成立 - 实际募集情况说明 ≠ 5\n'
            '    5. 不限定日期但需要已经成立 - 成立 ≤ 统计日期 AND ≠ 5\n'
            '    6. 日期和状态不限制 - 全部不限制\n'
            '  默认：1（统计日期存续）'
        )
    # v2.1.31：净值数据任务的字段范围默认值
    #   修正原"基础信息+净值+费率信息"错误表述，统一为"基础信息+净值"
    # 2026-11-12：字段范围不再是确认项（统一为基础信息+特定信息），相关默认值/选项函数已移除。
    return defaults.get(item_name, 'auto')


# ============================================================
# v2.1.32 新增：按业务主题分类的唯一性检查与排序默认值
# ============================================================

def get_uniqueness_default_for_theme(theme: str, product_dimension: str = 'sub') -> str:
    """返回指定业务主题的唯一性检查字段组合默认值（v2.1.32 新增）

    根据业务主题返回对应的默认选项描述：
      - Group A（基础信息/发行情况/成立情况/申赎情况）: "登记编码+发行机构销售代码"
      - Group C（固定费率/到期表现/净值数据/规模数据/指标计算）: "登记编码+发行机构销售代码"

    v2.1.38 安全加固：已移除 auto 模式，所有主题统一返回第一个选项（默认选项），
    最终取值仍须由用户显式确认。

    Args:
        theme: 业务主题名称
        product_dimension: 产品维度（'sub' 或 'product'）

    Returns:
        默认值描述字符串
    """
    # v2.1.32：延迟导入避免循环依赖
    from confirmation_checklist import (
        get_theme_uniqueness_options,
    )

    # mandatory 模式：返回第一个选项（即默认选项）
    options = get_theme_uniqueness_options(theme)
    if options:
        return options[0]
    return '登记编码+发行机构销售代码'


def get_sort_default_for_theme(theme: str, product_dimension: str = 'sub') -> str:
    """返回指定业务主题的排序方式默认值（v2.1.32 新增）

    根据业务主题返回对应的默认选项描述。

    v2.1.38 安全加固：已移除 auto 模式，所有主题统一返回第一个选项（默认选项），
    最终取值仍须由用户显式确认。

    Args:
        theme: 业务主题名称
        product_dimension: 产品维度（'sub' 或 'product'）

    Returns:
        默认值描述字符串
    """
    from confirmation_checklist import (
        get_theme_sort_options,
    )

    # mandatory 模式：返回第一个选项（即默认选项）
    options = get_theme_sort_options(theme)
    if options:
        return options[0]
    return '登记编码升序+发行机构销售代码升序'


def get_uniqueness_options_for_theme(theme: str) -> list:
    """返回指定业务主题的唯一性检查选项列表（v2.1.32 新增）

    Args:
        theme: 业务主题名称

    Returns:
        选项列表（3选项或5选项）
    """
    from confirmation_checklist import get_theme_uniqueness_options
    return get_theme_uniqueness_options(theme)


def get_sort_options_for_theme(theme: str) -> list:
    """返回指定业务主题的排序选项列表（v2.1.32 新增）

    Args:
        theme: 业务主题名称

    Returns:
        选项列表（3选项或5选项）
    """
    from confirmation_checklist import get_theme_sort_options
    return get_theme_sort_options(theme)


def build_confirmation_checklist_text(
    task: Dict,
    include_default_hints: bool = True,
    answers=None,
) -> str:
    """构建任务的确认清单文本（Markdown 格式）

    用于：
      - 在执行前向用户展示"该任务需要确认哪些参数"
      - 通过 AskUserQuestion 逐项确认
      - 用户无法确认时，可选择"采用默认值"

    Args:
        task: 任务字典
        include_default_hints: 是否在每项后展示默认值提示

    Returns:
        Markdown 格式的确认清单字符串
    """
    raw_required = infer_required_confirmations(task)
    required = filter_applicable_confirmations(raw_required, answers)
    skipped_conditional = sorted(raw_required - required)
    try:
        from confirmation_status import is_item_user_confirmed
        confirmed = {i for i in required if is_item_user_confirmed(i)}
    except Exception:
        confirmed = get_confirmed_registry()
    unconfirmed = sorted(required - confirmed)

    task_no = task.get('序号', '?')
    task_title = task.get('任务主题', '?')
    task_category = task.get('任务分类', '?')
    task_content = task.get('任务内容', '')

    mandatory_applicable = [i for i in sorted(MANDATORY_ITEMS) if i in required]

    lines = [
        f'## 任务 #{task_no} - {task_title} 确认清单',
        '',
        f'**任务分类**：{task_category}',
        f'**任务内容**：{task_content}',
        '',
        f'**已确认**：{len(required & confirmed)}/{len(required)}',
        f'**门禁状态**：{"通过 ✓" if not unconfirmed else "阻断 ✗"}',
        '',
        f'### 通用确认项（{len(mandatory_applicable)} 项，数量以 MANDATORY_ITEMS 为准）',
        '',
    ]

    # 通用项
    for item in mandatory_applicable:
        mark = '✓' if item in confirmed else '☐'
        line = f'- {mark} **{item}**'
        if include_default_hints and item not in confirmed:
            line += f' _(默认：{get_default_value_for(item)})_'
        lines.append(line)

    # 专项项
    specific = sorted(required - MANDATORY_ITEMS)
    if specific:
        lines.append('')
        lines.append('### 专项确认项')
        lines.append('')
        for item in specific:
            mark = '✓' if item in confirmed else '☐'
            line = f'- {mark} **{item}**'
            if include_default_hints and item not in confirmed:
                line += f' _(默认：{get_default_value_for(item)})_'
            lines.append(line)

    # 因互斥/条件不生效而未提问的项（前置选择的答案使其不适用）
    if skipped_conditional:
        lines.append('')
        lines.append('### 因互斥/条件不生效而未提问（无需确认）')
        lines.append('')
        for item in skipped_conditional:
            lines.append(f'- ~~{item}~~（前置选择的答案使其不适用，门禁已自动豁免）')

    # 未确认项汇总
    if unconfirmed:
        lines.append('')
        lines.append('---')
        lines.append('')
        lines.append('### 待确认项汇总')
        lines.append('')
        lines.append('以下项目前**未确认**，需要通过 AskUserQuestion 或调用 '
                     '`register_confirmed()` 注册，或显式选择"采用默认值"：')
        lines.append('')
        for item in unconfirmed:
            lines.append(f'- [ ] **{item}** _(默认：{get_default_value_for(item)})_')

    return '\n'.join(lines)


# ============================================================
# 自检
# ============================================================

if __name__ == '__main__':
    # 演示：任务1 的确认清单
    task = {
        '序号': 1,
        '任务分类': '基础信息',
        '任务主题': '存续产品基本信息',
        '任务内容': '导出2026年6月底，全市场所有存续产品的基本信息',
    }
    print(build_confirmation_checklist_text(task))
