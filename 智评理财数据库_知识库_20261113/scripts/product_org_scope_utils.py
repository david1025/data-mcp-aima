# -*- coding: utf-8 -*-
"""
product_org_scope_utils - 产品机构「机构关系口径」解析工具（v1.1.0）

职责：
  1. 从任务内容识别客户说的是哪类机构关系：发行 / 代销 / 托管 / 组合；
  2. 识别"XX银行的产品"这类未说明关系的模糊输入；
  3. 解析银行主机构及其理财子公司（lh_dc_wealth_org.parent_bank_id）；
  4. 判断"银行已无存续产品 / 存在理财子公司"是否需要追问发行主体口径；
  5. 把关系口径 + 发行主体口径解析为查询范围（org_ids + 是否含历史）。

设计原则：
  - 本模块不导出 Excel，只做口径解析与范围解析；
  - 机构名解析优先精确匹配，避免"兴业银行"误命中"法国兴业银行"；
  - 数据库不可用时"追问型"判断 fail-open（返回 True，宁可多问）。

版本：v1.1.0（2026-11-02 新增）
"""

from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Sequence, Set, Tuple

__version__ = '1.1.0'

# ============================================================
# 机构关系常量
# ============================================================
REL_ISSUE = 'issue'        # 发行
REL_SALE = 'sale'          # 代销
REL_CUSTODY = 'custody'    # 托管

ALL_RELATIONS = (REL_ISSUE, REL_SALE, REL_CUSTODY)

# 发行主体口径
ISSUER_CURRENT_BANK = 'current_bank'      # 仅当前存续的银行发行产品
ISSUER_HISTORY_BANK = 'history_bank'      # 银行之前发行的产品（含已到期）
ISSUER_SUBSIDIARY = 'subsidiary'          # 对应理财子公司的产品
ISSUER_BOTH = 'both'                      # 银行历史 + 理财子公司

# 理财子公司对应的 bank_classification（1-5）
WEALTH_SUBSIDIARY_CLASSIFICATIONS = (1, 2, 3, 4, 5)

# 关系关键词（按"包含即命中"处理；避免使用过于宽泛的"销售"）
_ISSUE_KEYWORDS = ('发行', '发行机构', '发行人')
_SALE_KEYWORDS = ('代销', '代销机构', '代销渠道', '代理销售')
_CUSTODY_KEYWORDS = ('托管', '托管机构', '托管人')

# "XX银行的产品" / "XX理财的产品"识别
_BANK_NAME_PATTERN = re.compile(
    r'([\u4e00-\u9fa5A-Za-z0-9（）()]{2,30}?'
    r'(?:银行(?:香港分行|分行|支行)?|理财有限责任公司|理财公司|理财))'
)
_SEGMENT_SPLIT_PATTERN = re.compile(r'[，,。；;、和与及\s]+')

_GENERIC_BANK_WORDS = {
    '银行', '该银行', '本银行', '这家银行', '那家银行', '银行理财',
    '银行发行', '银行代销', '银行托管',
    '所有银行', '全部银行', '各银行', '各大银行', '主要银行',
    '理财', '理财公司', '理财子', '理财子公司', '银行理财子公司',
    '国有行理财', '股份行理财', '城商行理财', '农商行理财', '合资行理财',
    '国有行理财公司', '股份行理财公司', '城商行理财公司', '农商行理财公司', '合资行理财公司',
    '国有行理财子', '股份行理财子', '城商行理财子', '农商行理财子', '合资行理财子',
    '所有理财公司', '全部理财公司',
}

_BANK_NAME_NOISE_PREFIXES = (
    '我想看', '想看', '想查', '想了解', '查一下', '查询', '查', '看看', '看',
    '对比', '比较', '分析', '关于', '对于', '请问', '以及', '还有', '同时',
)


# ============================================================
# 文本识别
# ============================================================
def detect_relation_from_content(content: str) -> Optional[str]:
    """从任务内容识别机构关系。

    Returns:
        'issue' / 'sale' / 'custody' / 'combined' / None
        None 表示未提及关系，需要向用户追问。
    """
    text = str(content or '')
    roles: Set[str] = set()
    if any(k in text for k in _ISSUE_KEYWORDS):
        roles.add(REL_ISSUE)
    if any(k in text for k in _SALE_KEYWORDS):
        roles.add(REL_SALE)
    if any(k in text for k in _CUSTODY_KEYWORDS):
        roles.add(REL_CUSTODY)
    if not roles:
        return None
    if len(roles) == 1:
        return next(iter(roles))
    return 'combined'


def _clean_bank_name(name: str) -> str:
    text = str(name or '').strip()
    for prefix in _BANK_NAME_NOISE_PREFIXES:
        if text.startswith(prefix):
            text = text[len(prefix):]
    return text.strip()


def extract_bank_names(content: str) -> List[str]:
    """提取任务内容中出现的银行/理财机构名（去重、保持出现顺序）。

    先按标点/连接词切段，再从每段中提取以"银行/理财"结尾的机构名，
    并清理"我想看/想看/对比"等前缀，避免把动词误当成机构名。
    """
    text = str(content or '')
    names: List[str] = []
    for segment in _SEGMENT_SPLIT_PATTERN.split(text):
        for m in _BANK_NAME_PATTERN.finditer(segment):
            name = _clean_bank_name(m.group(1))
            if name and name not in _GENERIC_BANK_WORDS and name not in names:
                names.append(name)
    return names


def is_ambiguous_bank_product(content: str) -> bool:
    """判断是否为"XX银行的产品"但未说明发行/代销/托管关系。"""
    text = str(content or '')
    if '产品' not in text:
        return False
    if detect_relation_from_content(text) is not None:
        return False
    return bool(extract_bank_names(text))


# ============================================================
# 口径归一
# ============================================================
def normalize_relation(value: str, content: str = '') -> Set[str]:
    """把用户确认值/任务内容归一为关系集合。

    支持"发行+代销""全部""组合"等多选表达。
    """
    text = str(value or '').strip()
    if not text:
        detected = detect_relation_from_content(content)
        return set(ALL_RELATIONS) if detected == 'combined' else (
            {detected} if detected else {REL_ISSUE}
        )
    if any(k in text for k in ('全部', '组合', '都看', '都要', '三类', '发行+代销+托管')):
        return set(ALL_RELATIONS)
    roles: Set[str] = set()
    if any(k in text for k in _ISSUE_KEYWORDS):
        roles.add(REL_ISSUE)
    if any(k in text for k in _SALE_KEYWORDS):
        roles.add(REL_SALE)
    if any(k in text for k in _CUSTODY_KEYWORDS):
        roles.add(REL_CUSTODY)
    return roles or {REL_ISSUE}


def normalize_issuer_scope(value: str) -> str:
    """把用户确认值归一为发行主体口径。"""
    text = str(value or '').strip()
    if not text:
        return ISSUER_CURRENT_BANK
    if any(k in text for k in ('两者', '都看', '都要', '全部')):
        return ISSUER_BOTH
    if any(k in text for k in ('子公司', '理财子', '理财公司', '理财有限责任公司')):
        return ISSUER_SUBSIDIARY
    if any(k in text for k in ('之前', '历史', '已到期', '到期', '以前')):
        return ISSUER_HISTORY_BANK
    if any(k in text for k in ('当前', '存续', '无需', '仅看当前')):
        return ISSUER_CURRENT_BANK
    return ISSUER_CURRENT_BANK


# ============================================================
# 机构解析
# ============================================================
def resolve_primary_org_ids(db, org_name: Optional[str], org_type: Optional[str] = None) -> List[int]:
    """解析机构范围。

    具体机构名优先**精确匹配**（org_abbreviation / org_name），
    精确无命中时才做最短名称模糊匹配，避免"兴业银行"误命中"法国兴业银行"。
    仅给机构类型时回退到 task_router.resolve_org_ids。
    """
    if org_name:
        rows = db.read_data(
            "SELECT id FROM lh_dc_wealth_org WHERE valid=1 "
            "AND (org_abbreviation = %s OR org_name = %s) ORDER BY id",
            (org_name, org_name),
        ) or []
        if rows:
            return [r['id'] for r in rows]
        rows = db.read_data(
            "SELECT id FROM lh_dc_wealth_org WHERE valid=1 "
            "AND (org_abbreviation LIKE %s OR org_name LIKE %s) "
            "ORDER BY CHAR_LENGTH(org_abbreviation), id LIMIT 1",
            (f'%{org_name}%', f'%{org_name}%'),
        ) or []
        return [r['id'] for r in rows]

    if org_type:
        try:
            from task_router import resolve_org_ids
            return list(resolve_org_ids(None, org_type, db=db) or [])
        except Exception:
            return []
    return []


def query_wealth_subsidiaries(db, org_ids: Sequence[int]) -> List[Tuple[int, str]]:
    """查询给定银行机构对应的理财子公司。

    Returns:
        [(org_id, org_abbreviation), ...]
    """
    ids = [int(i) for i in (org_ids or []) if i is not None]
    if not ids:
        return []
    placeholders = ','.join(['%s'] * len(ids))
    class_values = ','.join(str(v) for v in WEALTH_SUBSIDIARY_CLASSIFICATIONS)
    rows = db.read_data(
        f"SELECT id, org_abbreviation FROM lh_dc_wealth_org "
        f"WHERE valid=1 AND parent_bank_id IN ({placeholders}) "
        f"AND bank_classification IN ({class_values}) ORDER BY id",
        tuple(ids),
    ) or []
    return [(r['id'], r.get('org_abbreviation') or '') for r in rows]


def count_current_issued_products(db, org_ids: Sequence[int], target_date: str) -> int:
    """统计给定机构在统计日期存续的发行产品数（按子产品去重）。"""
    ids = [int(i) for i in (org_ids or []) if i is not None]
    if not ids:
        return 0
    placeholders = ','.join(['%s'] * len(ids))
    rows = db.read_data(
        f"SELECT COUNT(DISTINCT s.sub_id) AS c FROM lh_dc_wealth_sub_product s "
        f"WHERE s.valid=1 AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product=0) "
        f"AND s.org_id IN ({placeholders}) "
        f"AND s.actual_start_date <= %s "
        f"AND (s.actual_end_date IS NULL OR s.actual_end_date > %s) "
        f"AND (s.actual_raising_statement IS NULL OR s.actual_raising_statement <> 5)",
        tuple(ids) + (target_date, target_date),
    ) or []
    return int(rows[0]['c']) if rows else 0


def issuer_scope_followup_needed(db, org_name: Optional[str], target_date: str,
                                 org_type: Optional[str] = None) -> bool:
    """判断发行关系下是否需要追问发行主体口径。

    口径（用户 2026-11-02 确认）：
      - 银行当前无存续发行产品 → 需要追问（看历史 or 子公司）；
      - 银行存在理财子公司 → 需要追问（看银行 or 子公司）；
      - 两者都不满足 → 不需要追问。
    数据库异常时 fail-open 返回 True，避免漏问。
    """
    try:
        primary_ids = resolve_primary_org_ids(db, org_name, org_type)
        if not primary_ids:
            return True
        current_count = count_current_issued_products(db, primary_ids, target_date)
        subsidiaries = query_wealth_subsidiaries(db, primary_ids)
        return current_count == 0 or bool(subsidiaries)
    except Exception:
        return True


# ============================================================
# 查询范围解析
# ============================================================
def resolve_product_org_scope(
    db,
    org_name: Optional[str],
    org_type: Optional[str],
    relation_value: str,
    issuer_scope_value: str,
    target_date: str,
    content: str = '',
    org_names: Optional[Sequence[str]] = None,
) -> Dict[str, object]:
    """解析产品机构查询范围。

    Args:
        org_names: 多个具体机构名（如"兴业银行、中信银行"）；优先于 org_name。
        org_name: 单个具体机构名（向后兼容）。
        org_type: 机构类型（仅当没有具体机构名时生效）。
    """
    roles = normalize_relation(relation_value, content=content)
    issuer_scope = normalize_issuer_scope(issuer_scope_value)

    names: List[str] = [str(n).strip() for n in (org_names or []) if str(n).strip()]
    if not names and org_name:
        names = [str(org_name).strip()]

    primary_ids: List[int] = []
    for name in names:
        primary_ids.extend(resolve_primary_org_ids(db, name))
    primary_ids = list(dict.fromkeys(primary_ids))
    if not primary_ids and org_type:
        primary_ids = resolve_primary_org_ids(db, None, org_type)

    subsidiaries = query_wealth_subsidiaries(db, primary_ids)
    subsidiary_ids = [sid for sid, _name in subsidiaries]

    issue_org_ids: List[int] = []
    issue_history = False
    if REL_ISSUE in roles:
        if issuer_scope == ISSUER_SUBSIDIARY:
            # 机构类型场景没有明确的"母行→理财子"关系，回退到原机构范围
            issue_org_ids = subsidiary_ids or primary_ids
        elif issuer_scope == ISSUER_BOTH:
            issue_org_ids = list(dict.fromkeys(primary_ids + subsidiary_ids)) or primary_ids
            issue_history = True
        elif issuer_scope == ISSUER_HISTORY_BANK:
            issue_org_ids = primary_ids
            issue_history = True
        else:
            issue_org_ids = primary_ids

    return {
        'roles': roles,
        'primary_org_ids': primary_ids,
        'subsidiary_ids': subsidiary_ids,
        'issue_org_ids': issue_org_ids,
        'issue_history': issue_history,
        'sale_org_ids': list(primary_ids) if REL_SALE in roles else [],
        'custody_org_ids': list(primary_ids) if REL_CUSTODY in roles else [],
        'issuer_scope': issuer_scope,
    }


# ============================================================
# 机构范围文本解析（共享；禁止代码内默认任何机构范围）
# ============================================================
SCOPE_ALL_KEYWORDS = ('全市场', '全部发行人', '所有发行人', '全部机构', '所有机构', '不限机构')
_SCOPE_OPTION_PREFIXES = ('①', '②', '③', '④', '⑤', '⑥')
_SCOPE_LABEL_PREFIXES = (
    '指定机构名称', '指定机构', '机构名称', '按机构分类筛选', '按机构类型筛选',
    '指定org_id列表', '指定org_id', '机构范围',
)


def _normalize_scope_text(value: str) -> str:
    """把用户给定/确认的机构范围文本归一化（去序号、前缀、括号说明）。"""
    text = str(value or '').strip()
    for p in _SCOPE_OPTION_PREFIXES:
        if text.startswith(p):
            text = text[len(p):].strip()
    for p in _SCOPE_LABEL_PREFIXES:
        if text.startswith(p):
            text = text[len(p):].strip(' ：:，,')
    text = re.sub(r'[（(].*?[)）]', '', text).strip()
    for p in ('全部', '所有', '仅', '限定为', '限定'):
        text = text.replace(p, '')
    return text.strip(' ：:，,')


def _load_org_type_maps():
    """加载 task_router 的机构类型映射（单一口径来源；不修改 sys.path）。"""
    try:
        import task_router as _tr
        return _tr.ORG_TYPE_KEYWORDS, _tr.BANK_CLASSIFICATION_LABEL_TO_VALUE, _tr.BANK_CLASSIFICATION_DICT
    except ImportError:
        # 非 batch 运行上下文（如根目录 CLI）：按文件路径加载，避免手写 sys.path.insert
        import importlib.util
        import sys as _sys
        _path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'batch', 'task_router.py')
        _tr = _sys.modules.get('task_router')
        if _tr is None:
            _spec = importlib.util.spec_from_file_location('task_router', _path)
            if _spec is None or _spec.loader is None:
                raise ImportError(f'无法加载 task_router: {_path}')
            _tr = importlib.util.module_from_spec(_spec)
            _sys.modules['task_router'] = _tr
            _spec.loader.exec_module(_tr)
        return _tr.ORG_TYPE_KEYWORDS, _tr.BANK_CLASSIFICATION_LABEL_TO_VALUE, _tr.BANK_CLASSIFICATION_DICT


def resolve_org_scope_text(db, scope_text: str) -> Tuple[List[int], Optional[List[int]], str]:
    """把用户给定/确认的机构范围文本解析为 (org_ids, bank_classifications, label)。

    口径要求：**不得提供默认机构范围**——scope_text 为空直接抛 ValueError，
    必须由调用方从用户提示词或确认项取得。

    支持：全市场/全部发行人；全部理财公司；机构类型词（国有银行/城商行/…）；
    指定机构名称（精确优先、模糊兜底）；指定 org_id 列表。
    """
    raw = str(scope_text or '').strip()
    if not raw:
        raise ValueError('机构范围未指定：必须由用户提示词或确认项明确给出，代码不提供默认机构范围')

    # 1) 全市场 / 全部发行人
    if raw in ('全部', '不限') or any(k in raw for k in SCOPE_ALL_KEYWORDS):
        rows = db.read_data("SELECT id FROM lh_dc_wealth_org WHERE valid=1") or []
        ids = [r['id'] for r in rows]
        if not ids:
            raise ValueError('机构范围为全部发行人，但机构表无有效机构')
        return ids, None, '全部发行人（含非理财公司）'

    normalized = _normalize_scope_text(raw)
    if not normalized:
        raise ValueError(f'机构范围取值无法识别: {raw!r}')

    # 2) 指定 org_id 列表
    if re.fullmatch(r'[\d,，、\s]+', normalized):
        ids = [int(x) for x in re.findall(r'\d+', normalized)]
        if ids:
            return ids, None, f'指定机构（org_id 列表，{len(ids)} 家）'

    org_type_keywords, label_to_value, class_dict = _load_org_type_maps()

    # 3) 机构类型词
    if normalized in org_type_keywords:
        labels = org_type_keywords[normalized]
        label_list = list(WEALTH_SUBSIDIARY_CLASSIFICATIONS) if labels is None else [
            l for l in labels if l in label_to_value
        ]
        codes = [label_to_value[l] if isinstance(l, str) else int(l) for l in label_list]
        if codes:
            codes_str = ','.join(str(c) for c in codes)
            rows = db.read_data(
                f"SELECT id FROM lh_dc_wealth_org WHERE valid=1 AND bank_classification IN ({codes_str})"
            ) or []
            ids = [r['id'] for r in rows]
            type_labels = '、'.join(class_dict.get(c, str(c)) for c in codes)
            return ids, codes, f'{normalized}（{type_labels}）'

    # 4) 具体机构名（精确优先，模糊兜底）
    ids = resolve_primary_org_ids(db, normalized)
    if not ids:
        raise ValueError(f'机构范围未匹配到机构: {raw!r}')
    return ids, None, f'指定机构：{normalized}（{len(ids)} 家）'


def describe_scope(scope: Dict[str, object]) -> str:
    """把范围字典转为概览用中文描述。"""
    role_names = {'issue': '发行', 'sale': '代销', 'custody': '托管'}
    roles = scope.get('roles') or set()
    role_text = '+'.join(role_names[r] for r in ALL_RELATIONS if r in roles) or '发行'
    issuer_scope = scope.get('issuer_scope', ISSUER_CURRENT_BANK)
    scope_names = {
        ISSUER_CURRENT_BANK: '银行当前存续发行产品',
        ISSUER_HISTORY_BANK: '银行历史发行产品（含已到期）',
        ISSUER_SUBSIDIARY: '银行对应理财子公司产品',
        ISSUER_BOTH: '银行历史发行产品 + 理财子公司产品',
    }
    return f'关系={role_text}；发行主体={scope_names.get(issuer_scope, str(issuer_scope))}'
