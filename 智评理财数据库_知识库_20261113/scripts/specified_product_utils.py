# -*- coding: utf-8 -*-
"""specified_product_utils - 指定产品导出 - 共享工具模块

版本: v1.4.1
创建日期: 2026-09-24
最后更新: 2026-10-09（版本元数据对齐）

职责：用户产品清单解析 + 最大范围匹配 + 不适用规则集 + 匹配结果统一提醒构造。

设计依据：2、业务数据导出/指定产品导出/指定产品导出底层逻辑.md
"""
__version__ = '1.4.1'

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import pandas as pd

AFFILIATE_TABLE = 'lh_dc_wealth_affiliate_agencies'
SUB_PRODUCT_TABLE = 'lh_dc_wealth_sub_product'
PRODUCT_TABLE = 'lh_dc_wealth_product'

# 不适用规则集（成立/存续/募集失败约束类）：由适配器以 disabled_rules 透传，
# 报告侧显示「⚪ 不适用」。语义见底层逻辑 §6.1。
SPECIFIED_PRODUCT_DISABLED_RULES = ['R015', 'R025', 'R048', 'R049', 'R092']

# 排序/唯一性专属选项（与 confirmation_checklist 同源常量）
SPECIFIED_SORT_DEFAULT = '指定产品的默认排序'          # 保持用户清单原始顺序
SPECIFIED_UNIQUENESS_FIELDS = '用户指定的产品字段'      # 以清单识别字段做唯一性检查

# 识别列标准顺序（用于唯一性字段解析）
_ID_COLS_ORDER = ['登记编码', '发行机构销售代码', '销售机构', '销售机构销售代码']

# 清单识别列别名归一（底层逻辑 §2.2）
_COLUMN_ALIASES = {
    '登记编码': ['登记编码', '产品登记编码', '银登编码', '理财产品发行代码', '发行代码'],
    '发行机构销售代码': ['发行机构销售代码', '份额代码', '销售代码（发行）', '销售代码(发行)'],
    '销售机构': ['销售机构', '销售行', '代销机构'],
    '销售机构销售代码': ['销售机构销售代码', '行内产品编号', '销售代码（代销）', '销售代码(代销)'],
}


def strip_cell(v) -> str:
    """单元格标准化：None/NaN → ''，其余转 str 去首尾空白。"""
    if v is None:
        return ''
    if isinstance(v, float) and pd.isna(v):
        return ''
    try:
        if pd.isna(v):
            return ''
    except (TypeError, ValueError):
        pass
    return str(v).strip()


def load_product_list(source) -> pd.DataFrame:
    """读取产品清单（DataFrame 或 xlsx/csv 路径）并归一识别列名。

    识别列（任一/多个）：登记编码、发行机构销售代码、销售机构、销售机构销售代码。
    未识别列原样保留（作为"用户原始列"）。
    """
    if isinstance(source, pd.DataFrame):
        df = source.copy()
    else:
        path = str(source)
        if path.lower().endswith(('.xlsx', '.xls')):
            df = pd.read_excel(path, dtype=str)
        else:
            df = pd.read_csv(path, dtype=str)
    rename = {}
    for std, aliases in _COLUMN_ALIASES.items():
        for col in df.columns:
            if strip_cell(col) in aliases:
                rename[col] = std
                break
    return df.rename(columns=rename)


_LIST_PATH_RE = re.compile(r'[^\s：，,；;、\'"“”]+\.(?:xlsx|xls|csv)', re.IGNORECASE)


def extract_list_path(content: str) -> str:
    """从任务内容中提取产品清单文件路径（.xlsx/.xls/.csv），返回最后一个命中；无则返回空串。"""
    matches = _LIST_PATH_RE.findall(str(content or ''))
    return matches[-1] if matches else ''


@dataclass
class MatchResult:
    """匹配结果容器（底层逻辑 §3/§4.3）。"""
    records: List[Dict] = field(default_factory=list)
    sub_ids: List[str] = field(default_factory=list)
    unmatched: List[Dict] = field(default_factory=list)
    ambiguous: List[Dict] = field(default_factory=list)
    duplicate_keys: List[str] = field(default_factory=list)


def _in_list(values: List[str]) -> str:
    return ','.join('%s' for _ in values)


def _fetch(db, sql: str, params: Tuple = ()) -> List[Dict]:
    """Execute via the available adapter; never disguise query errors as missing data."""
    cur = getattr(db, 'cursor', None)
    if cur is not None:
        cur.execute(sql, params)
        return list(cur.fetchall())
    if params:
        raise TypeError('指定产品导出参数化查询需要数据库 cursor 接口')
    for attr in ('query_all', 'query'):
        fn = getattr(db, attr, None)
        if callable(fn):
            return list(fn(sql))
    raise TypeError('指定产品导出数据库连接缺少可用查询接口')


def resolve_sale_org_ids(db, name: str) -> List[int]:
    """Resolve a sale organisation exactly; no fuzzy expansion across banks."""
    db.cursor.execute(
        "SELECT id FROM lh_dc_wealth_org "
        "WHERE valid=1 AND (org_name=%s OR org_abbreviation=%s)",
        (name, name),
    )
    return sorted({int(row['id']) for row in db.cursor.fetchall()})


def _sort_key(r: Dict) -> Tuple[int, int, str]:
    """代表性子产品口径（规范 47）：main_flag DESC → is_initial DESC → sub_id ASC。"""
    try:
        mf = int(r.get('main_flag') or 0)
    except (TypeError, ValueError):
        mf = 0
    try:
        ini = int(r.get('is_initial') or 0)
    except (TypeError, ValueError):
        ini = 0
    return (mf, ini, strip_cell(r.get('sub_id')))


def _dedupe_by_key(rows: List[Dict], key_cols: Tuple[str, ...]) -> List[Dict]:
    best: Dict[Tuple, Dict] = {}
    for r in rows:
        k = tuple(strip_cell(r.get(c)) for c in key_cols)
        cur = best.get(k)
        if cur is None or _sort_key(r) > _sort_key(cur):
            best[k] = r
    return list(best.values())


def _sub_by_code(db, codes: List[str]) -> Dict[str, List[Dict]]:
    if not codes:
        return {}
    sql = (f"SELECT product_code, sale_code, sub_id, main_flag, is_initial "
           f"FROM {SUB_PRODUCT_TABLE} WHERE product_code IN ({_in_list(codes)})")
    out: Dict[str, List[Dict]] = {}
    for r in _fetch(db, sql, tuple(codes)):
        out.setdefault(strip_cell(r.get('product_code')), []).append(r)
    return out


def _sub_by_sale_code(db, sale_codes: List[str]) -> Dict[str, List[Dict]]:
    if not sale_codes:
        return {}
    sql = (f"SELECT product_code, sale_code, sub_id, main_flag, is_initial "
           f"FROM {SUB_PRODUCT_TABLE} WHERE sale_code IN ({_in_list(sale_codes)})")
    out: Dict[str, List[Dict]] = {}
    for r in _fetch(db, sql, tuple(sale_codes)):
        out.setdefault(strip_cell(r.get('sale_code')), []).append(r)
    return out


def _affiliate_rows(db, org_ids: List[int], sale_codes: List[str]) -> List[Dict]:
    """代销表（lh_dc_wealth_affiliate_agencies）：按 (代销机构 org_id, 代销机构销售码 sale_code) 查 (sub_id, org_id, sale_code)。"""
    if not org_ids or not sale_codes:
        return []
    ids_str = _in_list(org_ids)
    sql = (f"SELECT DISTINCT sub_id, org_id, sale_code FROM {AFFILIATE_TABLE} "
           f"WHERE org_id IN ({ids_str}) AND sale_code IN ({_in_list(sale_codes)}) "
           f"AND valid = 1")
    return _fetch(db, sql, tuple(int(i) for i in org_ids) + tuple(sale_codes))


def _sub_by_sub_id(db, sub_ids: List[str]) -> Dict[str, Dict]:
    """按 sub_id 批量取子产品键（登记编码 product_code + 发行机构销售代码 sale_code）。"""
    if not sub_ids:
        return {}
    sql = (f"SELECT sub_id, product_code, sale_code, main_flag FROM {SUB_PRODUCT_TABLE} "
           f"WHERE sub_id IN ({_in_list(sub_ids)})")
    out: Dict[str, Dict] = {}
    for r in _fetch(db, sql, tuple(sub_ids)):
        out.setdefault(strip_cell(r.get('sub_id')), r)
    return out


def match_products(df: pd.DataFrame, db, dimension: str,
                   sale_org_id: Optional[int] = None,
                   sale_org_ids_by_name: Optional[Dict[str, List[int]]] = None) -> MatchResult:
    """最大范围匹配（底层逻辑 §3）。

    dimension: 'product'（母产品维度，按登记编码）/ 'sub'（子份额维度，登记编码+发行机构销售代码）。
    优先级：①代销机构+销售机构销售代码（**代销表 lh_dc_wealth_affiliate_agencies**）→
    ②登记编码+发行机构销售代码 → ③仅登记编码 → ④仅发行机构销售代码（多义则列入 ambiguous）。

    机构维度：优先使用 sale_org_ids_by_name（按每行「销售机构」名解析其 org_id 集合，支持清单含多家机构），
    否则回退单一 sale_org_id（旧调用）。
    """
    assert dimension in ('product', 'sub'), "dimension 必须为 'product' 或 'sub'"
    res = MatchResult()

    codes, org_codes, issue_codes = [], [], []
    for _, row in df.iterrows():
        for src, acc in ((strip_cell(row.get('登记编码')), codes),
                         (strip_cell(row.get('销售机构销售代码')), org_codes),
                         (strip_cell(row.get('发行机构销售代码')), issue_codes)):
            if src and src not in acc:
                acc.append(src)

    by_code = _sub_by_code(db, codes)
    by_sale = _sub_by_sale_code(db, issue_codes)

    def _row_org_ids(row) -> set:
        if sale_org_ids_by_name is not None:
            return set(sale_org_ids_by_name.get(strip_cell(row.get('销售机构')), []))
        if sale_org_id is not None:
            return {int(sale_org_id)}
        return set()

    _all_org_ids: set = set()
    if sale_org_ids_by_name:
        for _v in sale_org_ids_by_name.values():
            _all_org_ids |= {int(x) for x in _v}
    if sale_org_id is not None:
        _all_org_ids.add(int(sale_org_id))
    aff_rows = _affiliate_rows(db, sorted(_all_org_ids), org_codes)
    _aff_ids = sorted({strip_cell(r.get('sub_id')) for r in aff_rows if strip_cell(r.get('sub_id'))})
    sub_meta = _sub_by_sub_id(db, _aff_ids)

    input_keys: List[str] = []
    for idx, row in df.iterrows():
        code = strip_cell(row.get('登记编码'))
        issue = strip_cell(row.get('发行机构销售代码'))
        org_code = strip_cell(row.get('销售机构销售代码'))
        base = {'input_index': int(idx),
                '清单序号': strip_cell(row.get('序号')) or str(int(idx) + 1),
                '登记编码': code,
                '发行机构销售代码': issue,
                '销售机构': strip_cell(row.get('销售机构')),
                '销售机构销售代码': org_code,
                'sub_id': '', 'map_src': ''}
        matched: List[Dict] = []
        incomplete_hits: List[Dict] = []

        row_org_ids = _row_org_ids(row)
        has_affiliate_anchor = bool(org_code and strip_cell(row.get('销售机构')))
        if has_affiliate_anchor and len(row_org_ids) > 1:
            res.ambiguous.append({**base, 'candidates': [
                {'org_id': org_id} for org_id in sorted(row_org_ids)]})
            continue
        if has_affiliate_anchor and row_org_ids:     # ① 代销表 affiliate_agencies（按行归属机构）
            _seen_sid = set()
            for hit in aff_rows:
                if strip_cell(hit.get('sale_code')) != org_code:
                    continue
                try:
                    if int(hit['org_id']) not in row_org_ids:
                        continue
                except (TypeError, ValueError, KeyError):
                    continue
                sid = strip_cell(hit.get('sub_id'))
                if not sid or sid in _seen_sid:
                    continue
                meta = sub_meta.get(sid)
                if not meta:
                    incomplete_hits.append({'sub_id': sid})
                    continue
                pc = strip_cell(meta.get('product_code'))
                if code and pc != code:
                    continue
                issue_code = strip_cell(meta.get('sale_code'))
                if issue and issue_code != issue:
                    continue
                if not pc or not issue_code:
                    incomplete_hits.append({'sub_id': sid, '登记编码': pc,
                                            '发行机构销售代码': issue_code})
                    continue
                _seen_sid.add(sid)
                matched.append({**base,
                                '登记编码': pc,
                                '发行机构销售代码': issue_code,
                                'sub_id': sid,
                                'main_flag': meta.get('main_flag'),
                                'map_src': 'affiliate_agencies'})

        if has_affiliate_anchor and incomplete_hits:
            res.ambiguous.append({**base, 'candidates': matched + incomplete_hits})
            continue
        if has_affiliate_anchor and matched:
            share_keys = {(m['登记编码'], m['发行机构销售代码']) for m in matched}
            if len(share_keys) > 1:
                res.ambiguous.append({**base, 'candidates': matched})
                continue
            matched = [sorted(matched, key=lambda m: (
                -int(m.get('main_flag') or 0), m['sub_id']))[0]]

        if not has_affiliate_anchor and not matched and code and issue:  # ② 份额键精确
            hit = [r for r in by_code.get(code, []) if strip_cell(r.get('sale_code')) == issue]
            if hit:
                rep = sorted(hit, key=_sort_key, reverse=True)[0]
                matched.append({**base, 'sub_id': strip_cell(rep.get('sub_id')),
                                'map_src': '份额键精确'})

        if not has_affiliate_anchor and not matched and code:         # ③ 仅登记编码
            cs = by_code.get(code, [])
            if cs and dimension == 'sub':
                for p in _dedupe_by_key(cs, ('product_code', 'sale_code')):
                    matched.append({**base, '发行机构销售代码': strip_cell(p.get('sale_code')),
                                    'sub_id': strip_cell(p.get('sub_id')), 'map_src': '登记编码展开'})
            elif cs:
                rep = sorted(cs, key=_sort_key, reverse=True)[0]
                matched.append({**base, '发行机构销售代码': strip_cell(rep.get('sale_code')),
                                'sub_id': strip_cell(rep.get('sub_id')), 'map_src': '登记编码代表份额'})

        if not has_affiliate_anchor and not matched and issue and not code:  # ④ 仅发行机构销售代码
            hit = by_sale.get(issue, [])
            if len(hit) == 1:
                matched.append({**base, '登记编码': strip_cell(hit[0].get('product_code')),
                                'sub_id': strip_cell(hit[0].get('sub_id')), 'map_src': '子产品销售代码'})
            elif len(hit) > 1:
                res.ambiguous.append({**base, 'candidates': [
                    {'登记编码': strip_cell(h.get('product_code')),
                     '发行机构销售代码': strip_cell(h.get('sale_code'))} for h in hit]})

        if matched:
            _dedup: Dict[Tuple[str, str], Dict] = {}
            for m in matched:
                _dedup.setdefault((m['登记编码'], m['发行机构销售代码']), m)
            for m in _dedup.values():
                res.records.append(m)
                if m['sub_id']:
                    res.sub_ids.append(m['sub_id'])
                if m['登记编码']:
                    input_keys.append(m['登记编码'] + '|' + m['发行机构销售代码'])
        else:
            if has_affiliate_anchor or not (issue and not code):
                res.unmatched.append(dict(base))

    res.sub_ids = sorted(set(res.sub_ids))
    seen, dup = set(), []
    for k in input_keys:
        if k in seen and k not in dup:
            dup.append(k)
        seen.add(k)
    res.duplicate_keys = dup
    return res


def ensure_actionable_matches(res: MatchResult) -> None:
    """Never report an entirely unresolved list as a successful empty export."""
    if not res.sub_ids:
        raise ValueError(
            f'指定产品清单无可导出份额：待人工确认 {len(res.ambiguous)} 行，'
            f'未匹配 {len(res.unmatched)} 行'
        )


def resolve_org_ids_for_sub_ids(db, sub_ids: List[str]) -> List[int]:
    """由匹配到的 sub_id 集合反查发行机构 org_id 集合（供 mysql_query_basic_info 取值域）。"""
    if not sub_ids:
        return []
    sql = (f"SELECT DISTINCT org_id FROM {SUB_PRODUCT_TABLE} "
           f"WHERE sub_id IN ({_in_list(sub_ids)})")
    out = []
    for r in _fetch(db, sql, tuple(sub_ids)):
        if r.get('org_id') is not None:
            try:
                out.append(int(r['org_id']))
            except (TypeError, ValueError):
                pass
    return sorted(set(out))


# ============================================================
# 任务级「指定产品范围」统一入口（多主题复用，v1.4.0）
# ------------------------------------------------------------
# 让任意业务主题可按用户指定产品清单（sub_id 白名单）限定范围：
#   ① 直接给定 task['sub_id白名单']（已核验 sub_id 列表）；
#   ② 或任务内容给出清单文件路径 → 复用本模块清单匹配得到 sub_id。
# 「业绩比较基准」适配器此前已按同名键读取，此处收敛为唯一共享入口。
# 白名单仅为"范围向量"，与各主题既有 survival_type/日期条件相互独立 AND；
# 为 None/空时严格保持既有行为（不新增任何过滤）。
# ============================================================

SUB_ID_WHITELIST_KEY = 'sub_id白名单'


def normalize_sub_ids(values) -> List[str]:
    """归一 sub_id 列表：去空、去重、保持首次出现顺序。"""
    out, seen = [], set()
    for v in values or []:
        s = strip_cell(v)
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def resolve_sub_id_whitelist(task: Dict, db=None, *, dimension: str = 'sub'
                             ) -> Optional[List[str]]:
    """统一解析任务级「指定产品范围」为 sub_id 列表。

    1. ``task['sub_id白名单']`` 非空 → 归一返回；
    2. 否则任务内容含清单文件路径（.xlsx/.xls/.csv）→
       ``load_product_list`` + ``match_products`` → 匹配份额 sub_id 去重；
    3. 均无 → 返回 ``None``（保持既有机构/日期圈定行为，不新增过滤）。
    """
    direct = normalize_sub_ids(task.get(SUB_ID_WHITELIST_KEY))
    if direct:
        return direct
    list_path = extract_list_path(task.get('任务内容', ''))
    if not list_path:
        return None
    if db is None:
        raise TypeError('按清单文件限定产品范围需要数据库连接（用于清单匹配）')
    df_in = load_product_list(list_path)
    res = match_products(df_in, db, dimension=dimension)
    ensure_actionable_matches(res)
    return normalize_sub_ids(res.sub_ids)


@dataclass
class SpecifiedScope:
    """指定产品范围解析结果（sub_id 白名单 + 由白名单反查的发行机构 ID）。"""
    sub_ids: List[str] = field(default_factory=list)
    org_ids: List[int] = field(default_factory=list)


def resolve_specified_scope(task: Dict, db=None, *, dimension: str = 'sub'
                            ) -> Optional[SpecifiedScope]:
    """解析任务级指定产品范围；无白名单时返回 None。

    各主题适配器据此把范围下沉到取数 SQL：
    ``target_sub_ids=scope.sub_ids``（``mysql_query_basic_info``）或
    ``sub_id_whitelist=scope.sub_ids``（``build_product_scope_sql``）。
    """
    whitelist = resolve_sub_id_whitelist(task, db, dimension=dimension)
    if whitelist is None:
        return None
    org_ids = resolve_org_ids_for_sub_ids(db, whitelist) if db is not None else []
    return SpecifiedScope(sub_ids=whitelist, org_ids=org_ids)


def build_reminder(res: MatchResult, df: pd.DataFrame) -> Dict[str, List]:
    """构造三类统一提醒清单（底层逻辑 §5）：匹配失败 / 匹配重复 / 匹配募集失败。"""
    raising_failed = []
    seen_rf = set()
    if df is not None and not df.empty and '实际募集情况说明' in df.columns:
        for _, row in df.iterrows():
            v = strip_cell(row.get('实际募集情况说明'))
            if v in ('5', '5.0', '募集失败', '失败'):
                key = (strip_cell(row.get('登记编码')), strip_cell(row.get('发行机构销售代码')))
                if key in seen_rf:
                    continue
                seen_rf.add(key)
                raising_failed.append({'登记编码': key[0], '发行机构销售代码': key[1],
                                       '实际募集情况说明': v})
    return {
        'unmatched': list(res.unmatched),
        'ambiguous': list(res.ambiguous),
        'duplicates': list(res.duplicate_keys),
        'raising_failed': raising_failed,
    }


def build_check_requirement_spec(reminder: Dict, dimension: str, target_date: str,
                                 uniqueness_fields: List[str] = None) -> Dict:
    """构造 check_requirement_spec；product_scope 为自由 dict，承载提醒清单供 R107 读取。"""
    return {
        'product_scope': {
            'dimension': dimension,
            'task_category': '指定产品导出',
            'target_date': target_date,
            'survival_type': 'no_filter',
            'date_method': 'not_applicable',
            'specified_product_reminder': reminder,
        },
        'uniqueness_fields': list(uniqueness_fields) if uniqueness_fields else ['登记编码', '发行机构销售代码'],
        'uniqueness_dimension': dimension,
        'uniqueness_composite_enabled': True,
        'uniqueness_date_type': '',
    }


def _key_of(rec: Dict, dimension: str) -> Tuple[str, ...]:
    if dimension == 'product':
        return (strip_cell(rec.get('登记编码')),)
    return (strip_cell(rec.get('登记编码')), strip_cell(rec.get('发行机构销售代码')))


def build_output(df_in: pd.DataFrame, res: MatchResult, df_fields: pd.DataFrame,
                 dimension: str) -> Tuple[pd.DataFrame, List[Dict]]:
    """组装导出结果（底层逻辑 §4.3）：

    - 按用户清单匹配记录**逐行展开**（重复全部保留），携带「清单序号」「匹配来源」与用户原始识别列；
    - 返回 (输出的 DataFrame, 匹配到产品但基础信息缺失的记录列表)。

    基础信息字段块来自 df_fields（按维度去重后的 21/18 列）；缺失字段的记录不静默丢弃，
    统一并入「匹配失败」类提醒。
    """
    field_index: Dict[Tuple[str, ...], Dict] = {}
    if df_fields is not None and not df_fields.empty:
        for _, r in df_fields.iterrows():
            field_index.setdefault(_key_of(r.to_dict(), dimension), r.to_dict())

    user_id_cols = [c for c in _ID_COLS_ORDER if c in df_in.columns]
    extra_user_cols = [c for c in df_in.columns if c not in user_id_cols]

    rows: List[Dict] = []
    missing: List[Dict] = []
    for rec in sorted(res.records, key=lambda x: x.get('input_index', 0)):
        idx = rec.get('input_index', 0)
        base = field_index.get(_key_of(rec, dimension))
        if base is None:
            missing.append(dict(rec))
            continue
        seq = strip_cell(df_in.iloc[idx].get('序号'))
        if seq.isdigit():
            seq = int(seq)
        elif not seq:
            seq = int(idx) + 1
        out = {'清单序号': seq, '匹配来源': rec.get('map_src', '')}
        out.update(base)
        for c in user_id_cols + extra_user_cols:
            if c not in out:
                out[c] = strip_cell(df_in.iloc[idx].get(c))
        rows.append(out)

    return pd.DataFrame(rows), missing


def resolve_sort_config(sort_choice: str) -> Optional[Dict]:
    """按确认项「基础排序方式」解析 sort_config（底层逻辑 §4.4）。

    - 指定产品的默认排序 → 按「清单序号」升序（保持用户清单原始顺序）；
    - 登记编码升序+发行机构销售代码升序 → 按 登记编码/发行机构销售代码 升序；
    - 其他/自定义 → None（沿用导出引擎默认，不排序）。
    """
    choice = strip_cell(sort_choice)
    if not choice or SPECIFIED_SORT_DEFAULT in choice:
        return {'sort_columns': [('清单序号', True)], 'description': '指定产品清单顺序'}
    if '发行机构销售代码' in choice and '登记编码' in choice:
        return {'sort_columns': [('登记编码', True), ('发行机构销售代码', True)],
                'description': '登记编码 + 发行机构销售代码升序'}
    if '登记编码' in choice:
        return {'sort_columns': [('登记编码', True)], 'description': '登记编码升序'}
    return None


def resolve_uniqueness_fields(uniqueness_choice: str, present_cols: List[str]) -> List[str]:
    """按确认项「唯一性检查字段组合」解析唯一性字段（底层逻辑 §4.5）。

    - 用户指定的产品字段 → 取清单识别列中实际存在于输出列者（标准顺序）；
    - 登记编码+发行机构销售代码 / 登记编码 → 按对应键；
    - 其他 → 回退 [登记编码, 发行机构销售代码]。
    """
    choice = strip_cell(uniqueness_choice)
    if SPECIFIED_UNIQUENESS_FIELDS in choice:
        picked = [c for c in _ID_COLS_ORDER if c in present_cols]
        return picked or ['登记编码', '发行机构销售代码']
    if '发行机构销售代码' in choice:
        return ['登记编码', '发行机构销售代码']
    if '登记编码' in choice:
        return ['登记编码']
    return ['登记编码', '发行机构销售代码']
