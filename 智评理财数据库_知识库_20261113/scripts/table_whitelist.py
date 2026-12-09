#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
table_whitelist - 导出表白名单（唯一运行时权威）

版本: v1.0
创建日期: 2026-09-16
最后更新: 2026-09-16

功能：
  1. 从《1、数据库介绍/MySQL_表清单.md》正文分组解析「允许使用的表」白名单；
  2. 年份分表展开（`_2019-2027` / `_2023-2027` / `_2019~2027` → 具体年份表名）；
  3. SQL 表名提取 + 白名单校验 + 超范围表识别；
  4. 提供运行时阻断入口（供 mydb_module 护栏与 check_rules.R095 复用）。

依据：《数据提取规范》规范 48「表白名单与范围外表强制确认」
裁定：白名单唯一数据源 = 《1、数据库介绍/MySQL_表清单.md》正文分组（2026-09-16 用户确认）。

反例（本模块要防的错）：按表名相似度选用库内中间表
  `middle_latest_max_drawdown`（不在表清单内），而正确表为
  `lh_dc_wealth_max_drawdown_{年份}`（表清单明文收录）。
"""

import os
import re
import threading

__version__ = '1.0.0'

__all__ = [
    'OutOfScopeTableError',
    'get_whitelist',
    'get_whitelist_info',
    'is_allowed_table',
    'extract_tables',
    'find_out_of_scope_tables',
    'assert_sql_allowed',
    'assert_sqls_allowed',
    'set_allowed_override',
    'clear_allowed_override',
    'get_allowed_override',
    'set_enforcement',
    'is_enforcement_enabled',
    'get_enforcement_reason',
    'reset_cache',
]

_MANIFEST_RELATIVE = os.path.join('1、数据库介绍', 'MySQL_表清单.md')

_SECTION_START = '## 📋 表清单（按数据库分组）'
_SECTION_END = '## 🔍 表名命名规范'

_ROW_RE = re.compile(r'^\|\s*`([^`]+)`\s*\|')
_YEAR_SPLIT_RE = re.compile(r'^(?P<base>.+?)_(?P<start>\d{4})[-~](?P<end>\d{4})$')
_YEAR_SUFFIX_RE = re.compile(r'^(?P<base>.+)_(?P<year>\d{4})$')
_SQL_TABLE_RE = re.compile(
    r'\b(?:FROM|JOIN|UPDATE|INTO)\s+(?<!\{)([A-Za-z_][A-Za-z0-9_\.]*)',
    re.IGNORECASE,
)
_CTE_RE = re.compile(r'\b(?:WITH|,)\s*([A-Za-z_][A-Za-z0-9_]*)\s+AS\s*\(', re.IGNORECASE)
_NON_TABLE_TOKENS = frozenset({
    'dual', 'select', 'where', 'group', 'order', 'having', 'union', 'set', 'values',
})
# 系统库豁免：连库实核（SHOW TABLES / information_schema）属治理动作，不受业务表白名单约束
_SYSTEM_SCHEMAS = frozenset({
    'information_schema', 'mysql', 'performance_schema', 'sys',
})

_ENFORCE_ENV = 'TABLE_WHITELIST_ENFORCE'

_override_local = threading.local()
_enforcement = {
    'enabled': os.getenv(_ENFORCE_ENV, '1').strip() != '0',
    'reason': '',
}
_cache_lock = threading.Lock()
_whitelist = None
_year_split = None
_info = None


class OutOfScopeTableError(RuntimeError):
    """查询引用了《MySQL_表清单》白名单之外的表（规范 48）。"""

    def __init__(self, tables, sql=None):
        self.tables = list(tables)
        self.sql = sql
        joined = '、'.join(self.tables)
        message = (
            '禁止使用《MySQL_表清单》白名单之外的表：%s。\n'
            '规范 48 要求：只能用白名单内的表；确需使用范围外表时，'
            '必须经 AskUserQuestion 逐次显式确认后，'
            '用 table_whitelist.set_allowed_override([...]) 放行并留痕。' % joined
        )
        super().__init__(message)


def _project_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _manifest_path():
    return os.path.join(_project_root(), _MANIFEST_RELATIVE)


def _parse_manifest(text):
    """解析表清单正文分组，返回 (literal_tables, year_split_map, stats)。"""
    start = text.find(_SECTION_START)
    end = text.find(_SECTION_END)
    body = text[start:end] if start >= 0 and end > start else ''

    literal = set()
    year_split = {}
    plain_count = 0
    range_count = 0
    for line in body.splitlines():
        m = _ROW_RE.match(line.strip())
        if not m:
            continue
        raw = m.group(1).strip()
        if not raw:
            continue
        # 区间写法本身也是合法的表名引用（允许），并按具体年份展开
        literal.add(raw.lower())
        split_m = _YEAR_SPLIT_RE.match(raw)
        if split_m:
            range_count += 1
            year_split[split_m.group('base')] = (
                int(split_m.group('start')), int(split_m.group('end')),
            )
        else:
            plain_count += 1

    stats = {
        'manifest_path': _manifest_path(),
        'rows_parsed': plain_count + range_count,
        'literal_count': plain_count,
        'year_split_count': range_count,
    }
    return frozenset(literal), year_split, stats


def _ensure_loaded():
    global _whitelist, _year_split, _info
    if _whitelist is not None:
        return
    with _cache_lock:
        if _whitelist is not None:
            return
        path = _manifest_path()
        try:
            with open(path, 'r', encoding='utf-8') as fh:
                text = fh.read()
            literal, year_split, stats = _parse_manifest(text)
            stats['loaded'] = True
        except Exception as exc:  # 清单缺失时降级为空白名单，不阻塞包导入
            literal, year_split = frozenset(), {}
            stats = {
                'manifest_path': path,
                'rows_parsed': 0,
                'literal_count': 0,
                'year_split_count': 0,
                'loaded': False,
                'error': str(exc),
            }
        _whitelist, _year_split, _info = literal, year_split, stats


def reset_cache():
    """清空解析缓存（清单变更后调用）。"""
    global _whitelist, _year_split, _info
    with _cache_lock:
        _whitelist, _year_split, _info = None, None, None


def get_whitelist():
    """返回白名单字面量表集合（小写 frozenset）。"""
    _ensure_loaded()
    return _whitelist


def get_whitelist_info():
    """返回白名单解析统计（供文档/自检引用，禁止手写数量）。"""
    _ensure_loaded()
    return dict(_info)


def _normalize(name):
    return (name or '').strip().strip('`').split('.')[-1].lower()


def is_allowed_table(name):
    """判断表名是否在白名单内（含年份分表展开）。"""
    _ensure_loaded()
    table = _normalize(name)
    if not table:
        return False
    if table in _whitelist:
        return True
    m = _YEAR_SUFFIX_RE.match(table)
    if m:
        span = _year_split.get(m.group('base'))
        if span and span[0] <= int(m.group('year')) <= span[1]:
            return True
    return False


def get_allowed_override():
    """返回当前线程的放行表集合（小写）。"""
    return set(getattr(_override_local, 'tables', None) or ())


def set_allowed_override(tables):
    """登记当前线程的放行表（须已获用户逐次确认，规范 48）。"""
    current = getattr(_override_local, 'tables', None)
    if current is None:
        current = set()
        _override_local.tables = current
    for t in tables or ():
        norm = _normalize(t)
        if norm:
            current.add(norm)
    return set(current)


def clear_allowed_override():
    """清空当前线程的放行表（任务边界调用）。"""
    _override_local.tables = set()


def set_enforcement(enabled, reason=''):
    """开关表白名单运行时护栏（默认开启；仅指标计算引擎等非业务字典链路可关）。"""
    _enforcement['enabled'] = bool(enabled)
    _enforcement['reason'] = reason or ''
    return _enforcement['enabled']


def is_enforcement_enabled():
    """返回护栏是否启用（环境变量 TABLE_WHITELIST_ENFORCE=0 可全局关闭）。"""
    if os.getenv(_ENFORCE_ENV, '1').strip() == '0':
        return False
    return bool(_enforcement['enabled'])


def get_enforcement_reason():
    """返回护栏关闭原因（启用时为空串）。"""
    return _enforcement['reason']


def extract_tables(sql):
    """从 SQL 文本提取 FROM/JOIN/UPDATE/INTO 引用的表名（去重、保序、小写）。

    说明：派生表别名与 WITH 子句定义的 CTE 名会被剔除；
    逗号隐式连表（`FROM a, b`）不在提取范围内（与 R080 口径一致）。
    """
    text = (sql or '').replace('`', '')
    if not text:
        return []
    cte_names = {m.group(1).lower() for m in _CTE_RE.finditer(text)}
    tables = []
    seen = set()
    for m in _SQL_TABLE_RE.finditer(text):
        raw = m.group(1)
        if '.' in raw and raw.split('.')[0].lower() in _SYSTEM_SCHEMAS:
            continue
        name = _normalize(raw)
        if not name or name in cte_names or name in _NON_TABLE_TOKENS:
            continue
        if name in seen:
            continue
        seen.add(name)
        tables.append(name)
    return tables


def find_out_of_scope_tables(sqls):
    """返回给定 SQL 集合中所有超范围表（去重、保序）。"""
    if isinstance(sqls, str):
        sqls = [sqls]
    override = get_allowed_override()
    bad = []
    seen = set()
    for sql in sqls or ():
        for table in extract_tables(sql):
            if table in override or table in seen:
                continue
            if not is_allowed_table(table):
                seen.add(table)
                bad.append(table)
    return bad


def assert_sql_allowed(sql, allow=None):
    """校验单条 SQL；超范围则抛 OutOfScopeTableError。"""
    extra = {_normalize(t) for t in (allow or ())}
    bad = [t for t in find_out_of_scope_tables(sql) if t not in extra]
    if bad:
        raise OutOfScopeTableError(bad, sql=sql)
    return True


def assert_sqls_allowed(sqls, allow=None):
    """校验多条 SQL；超范围则抛 OutOfScopeTableError（一次性报全部）。"""
    extra = {_normalize(t) for t in (allow or ())}
    bad = [t for t in find_out_of_scope_tables(sqls) if t not in extra]
    if bad:
        raise OutOfScopeTableError(bad)
    return True


def _main():
    info = get_whitelist_info()
    print('[table_whitelist] 数据源: %s' % info['manifest_path'])
    print('[table_whitelist] 解析行数: %d（字面量 %d + 年份分表 %d）' % (
        info['rows_parsed'], info['literal_count'], info['year_split_count']))
    if not info.get('loaded'):
        print('[table_whitelist] 警告: 清单未加载成功 -> %s' % info.get('error'))
        return 1
    for probe in ('lh_dc_wealth_max_drawdown_2026', 'middle_latest_max_drawdown'):
        print('  %-40s -> %s' % (probe, '允许' if is_allowed_table(probe) else '禁止'))
    return 0


if __name__ == '__main__':
    raise SystemExit(_main())
