#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
document_summary - 系统底层文档结构化摘要模块

版本: v1.0.0
创建日期: 2026-07-22

功能：
  1. 存储知识库中 21 个核心文档的结构化摘要（名称、类型、版本、关键参数、适用场景）
  2. 提供触发关键词到文档的映射，根据任务关键词返回需要读取的文档列表
  3. 提供 should_read_full_doc 判断函数，在导出操作前智能决定是否需要读取完整文档

设计原则：
  - 摘要层优先：先读取摘要，根据摘要内容判断是否需要进一步读取完整文档
  - 关键词驱动：通过任务关键词匹配文档，减少无关文档的加载
  - 与「文档摘要机制与分层索引.md」的三层架构对齐

使用方式：
    from document_summary import get_documents_for_keywords, get_summary, should_read_full_doc

    # 根据任务关键词获取需要读取的文档列表
    docs = get_documents_for_keywords(['费率', '导出确认'])

    # 获取某个文档的摘要
    summary = get_summary('数据提取规范.md')

    # 判断是否需要读取完整文档
    if should_read_full_doc('数据提取规范.md', ['费率']):
        # 读取完整文档内容
        ...
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

__version__ = '1.0.0'


# ============================================================
# 数据结构定义
# ============================================================

@dataclass
class DocumentSummary:
    """单个文档的结构化摘要。"""
    name: str
    doc_type: str
    summary: str
    version: str
    key_params: Dict[str, object] = field(default_factory=dict)
    scenario: str = ''
    size: str = ''


# ============================================================
# 21 个文档摘要数据
# ============================================================

_DOCUMENT_SUMMARIES: List[DocumentSummary] = [
    DocumentSummary(
        name='数据提取规范.md',
        doc_type='规范',
        summary='定义从联信智评MySQL和ES提取数据时必须遵循的40项规范',
        version='v4.2',
        key_params={'规范总数': 40, 'MySQL表总数': 210, 'ES索引数': 11},
        scenario='任何涉及数据提取、SQL编写、Python脚本编写、数据导出任务时',
        size='约1936行',
    ),
    DocumentSummary(
        name='MySQL_主档案.md',
        doc_type='参考',
        summary='记录所有MySQL数据库连接信息',
        version='v1.1',
        key_params={'数据库总数': 12, '主RDS主机': 'pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com:3306'},
        scenario='需要连接任何MySQL数据库时',
        size='约323行',
    ),
    DocumentSummary(
        name='MySQL_业务数据表.md',
        doc_type='参考',
        summary='按业务域组织核心业务表清单，提供ER图和场景速查表',
        version='v1.3',
        key_params={'核心业务域数': 12},
        scenario='需要了解某业务问题对应哪张表时',
        size='约511行',
    ),
    DocumentSummary(
        name='MySQL_详细表结构.md',
        doc_type='字典索引',
        summary='索引页，将详细表结构指向数据库字典目录下的各字典文件',
        version='无',
        key_params={'MySQL表合计': 211, 'ES索引数': 11},
        scenario='需要查找某张表的完整字段定义时',
        size='约40行',
    ),
    DocumentSummary(
        name='MySQL_表清单.md',
        doc_type='参考',
        summary='8个MySQL数据库共210张表的完整速查地图',
        version='v1.0',
        key_params={'MySQL表总数': 210},
        scenario='需要快速查找某张表是否存在、确认表名拼写时',
        size='约386行',
    ),
    DocumentSummary(
        name='MySQL_表关系图.md',
        doc_type='参考',
        summary='基于320条外键关系绘制核心表的ER图，提供JOIN路径SQL示例',
        version='v1.0',
        key_params={'外键关系总数': 320, '核心表数': 9},
        scenario='需要编写多表JOIN SQL、理解表间关联关系时',
        size='约441行',
    ),
    DocumentSummary(
        name='MySQL_索引参考.md',
        doc_type='参考',
        summary='列出基础数据库中12个关键表的索引详情和使用最佳实践',
        version='无',
        key_params={'总索引数': 4691, '收录关键表数': 12},
        scenario='编写SQL需要确保走索引、排查慢查询时',
        size='约409行',
    ),
    DocumentSummary(
        name='MySQL_常用查询示例.md',
        doc_type='参考',
        summary='业务方常问的查询SQL模板（当前为电商占位模板，待替换）',
        version='无',
        key_params={'查询示例数': 15, '状态': '占位模板'},
        scenario='需要参考SQL查询模板格式时',
        size='约318行',
    ),
    DocumentSummary(
        name='MySQL_数据类型映射参考.md',
        doc_type='参考',
        summary='MySQL数据类型到Python和pandas的完整映射表，含业务特殊约定',
        version='v1.2',
        key_params={'decimal字段数': 3305, '日期特殊值': '2099-12-31=至今'},
        scenario='AI生成Python代码处理MySQL数据时',
        size='约437行',
    ),
    DocumentSummary(
        name='MySQL_性能基准表.md',
        doc_type='参考',
        summary='各数据库表的行数基准和读取策略推荐（当前为占位模式）',
        version='无',
        key_params={'收录表数': '约140+', '状态': '占位模式'},
        scenario='需要了解某张表的数据量级以决定读取策略时',
        size='约226行',
    ),
    DocumentSummary(
        name='MySQL_Python模块参考.md',
        doc_type='参考',
        summary='记录mydb_module.py中所有可用的类和函数',
        version='v1.1',
        key_params={'核心函数数': 28},
        scenario='AI生成Python数据导出脚本时',
        size='约852行',
    ),
    DocumentSummary(
        name='MySQL_Python导出模板.py',
        doc_type='脚本',
        summary='基于mydb_module.py的标准数据导出模板脚本',
        version='无',
        key_params={'CLI模式': 'normal/large/compare'},
        scenario='需要快速创建数据导出脚本时',
        size='约326行',
    ),
    DocumentSummary(
        name='MySQL_APP货架数据性能优化方案.md',
        doc_type='参考',
        summary='针对APP货架数据库大数据量表的性能优化方案',
        version='v1.0',
        key_params={'重点优化表': 'lh_dc_wealth_app_shelf_label_data'},
        scenario='涉及APP货架数据查询或导出、需要优化查询性能时',
        size='约250行',
    ),
    DocumentSummary(
        name='MySQL_日志模块参考.md',
        doc_type='参考',
        summary='记录my_log.py自定义日志模块的使用方法',
        version='无',
        key_params={'日志目录': './日志/'},
        scenario='AI生成Python脚本需要添加日志功能时',
        size='约292行',
    ),
    DocumentSummary(
        name='scripts/README.md',
        doc_type='参考',
        summary='智评理财数据库工具脚本目录的完整清单和使用说明',
        version='v4.2',
        key_params={'顶层模块数': 23, '检查规则总数': 22},
        scenario='需要了解scripts目录中有哪些可用脚本时',
        size='约300行',
    ),
    DocumentSummary(
        name='scripts/export_task_initializer.py',
        doc_type='脚本',
        summary='导出任务初始化模块，定义底层逻辑文件清单',
        version='v1.2.0',
        key_params={'底层逻辑文件数': 9},
        scenario='新建导出任务时',
        size='约180行',
    ),
    DocumentSummary(
        name='scripts/export_confirmation.py',
        doc_type='脚本',
        summary='导出前确认模块，实现规范28的强制确认机制',
        version='v1.3.0',
        key_params={'确认主题数': 18, '最大批量': 10},
        scenario='任何数据导出任务执行前',
        size='大型',
    ),
    DocumentSummary(
        name='scripts/query_engine.py',
        doc_type='脚本',
        summary='统一查询引擎v3.1，整合MySQL和ES查询、字段过滤、整合输出',
        version='v3.1.0',
        key_params={'费率黑名单字段数': 60},
        scenario='需要编写数据查询/导出脚本时',
        size='大型',
    ),
    DocumentSummary(
        name='scripts/app_shelf_query_engine.py',
        doc_type='脚本',
        summary='APP货架数据库底层逻辑整合引擎v1.1',
        version='v1.1.0',
        key_params={'核心表数': 5, '采集频次模式': 4},
        scenario='涉及APP货架数据查询或导出时',
        size='大型',
    ),
    DocumentSummary(
        name='configs/query_template.json',
        doc_type='配置',
        summary='通用查询导出引擎配置模板',
        version='无',
        key_params={'数据源类型': 'mysql'},
        scenario='使用universal_query_engine.py时',
        size='约73行',
    ),
    DocumentSummary(
        name='configs/app_shelf_query_template.json',
        doc_type='配置',
        summary='APP货架数据库底层逻辑整合引擎配置模板',
        version='无',
        key_params={'采集频次模式默认值': 'prefer_second'},
        scenario='使用app_shelf_query_engine.py时',
        size='约44行',
    ),
]


# ============================================================
# 触发关键词到文档的映射
# ============================================================

_KEYWORD_TO_DOCUMENTS: Dict[str, List[str]] = {
    '费率': [
        '数据提取规范.md',
        'MySQL_业务数据表.md',
        'MySQL_索引参考.md',
        'scripts/query_engine.py',
        'MySQL_数据类型映射参考.md',
    ],
    '底层资产': [
        '数据提取规范.md',
        'MySQL_业务数据表.md',
        'MySQL_表关系图.md',
        'MySQL_表清单.md',
    ],
    '到期产品': [
        '数据提取规范.md',
        'MySQL_业务数据表.md',
        'MySQL_表清单.md',
    ],
    'APP货架': [
        'MySQL_APP货架数据性能优化方案.md',
        'scripts/app_shelf_query_engine.py',
        'configs/app_shelf_query_template.json',
        'MySQL_表关系图.md',
        'MySQL_表清单.md',
        '数据提取规范.md',
    ],
    '现金管理': [
        '数据提取规范.md',
        'MySQL_表清单.md',
        'scripts/export_confirmation.py',
        'MySQL_业务数据表.md',
    ],
    '规模': [
        '数据提取规范.md',
        'MySQL_表清单.md',
        'MySQL_业务数据表.md',
        'MySQL_数据类型映射参考.md',
    ],
    'ES评价数据': [
        '数据提取规范.md',
        '数据库字典/ES评价数据库_字典.md',
        'scripts/es_client.py',
        'scripts/field_maps.py',
        'scripts/query_engine.py',
    ],
    'SQL优化': [
        'MySQL_索引参考.md',
        'MySQL_APP货架数据性能优化方案.md',
        '数据提取规范.md',
        'MySQL_性能基准表.md',
    ],
    '导出确认': [
        'scripts/export_confirmation.py',
        '数据提取规范.md',
        'scripts/export_task_initializer.py',
    ],
    '检查报告': [
        '数据提取规范.md',
        'scripts/README.md',
        'scripts/export_confirmation.py',
    ],
}


# ============================================================
# 内部索引（名称 -> DocumentSummary），加速查找
# ============================================================

_SUMMARY_INDEX: Dict[str, DocumentSummary] = {d.name: d for d in _DOCUMENT_SUMMARIES}


# ============================================================
# 公共 API
# ============================================================

def get_documents_for_keywords(keywords: List[str]) -> List[str]:
    """根据任务关键词返回需要读取的文档列表（去重，保持插入顺序）。

    Args:
        keywords: 任务关键词列表，如 ['费率', '导出确认']。

    Returns:
        去重后的文档名称列表，按首次匹配顺序排列。
    """
    result: List[str] = []
    seen: set = set()
    for kw in keywords:
        docs = _KEYWORD_TO_DOCUMENTS.get(kw)
        if not docs:
            continue
        for doc in docs:
            if doc not in seen:
                seen.add(doc)
                result.append(doc)
    return result


def get_summary(doc_name: str) -> Optional[DocumentSummary]:
    """获取指定文档的结构化摘要。

    Args:
        doc_name: 文档名称，如 '数据提取规范.md'。

    Returns:
        DocumentSummary 实例；若文档不存在则返回 None。
    """
    return _SUMMARY_INDEX.get(doc_name)


def should_read_full_doc(doc_name: str, task_keywords: List[str]) -> bool:
    """判断是否需要读取完整文档内容。

    判断逻辑：
      1. 若文档不在摘要索引中，返回 False（无法判断，不读取）。
      2. 若文档被任意一个任务关键词映射命中，返回 True。
      3. 若文档类型为「规范」且任务关键词包含数据操作类关键词，返回 True。
      4. 其他情况返回 False（摘要已足够）。

    Args:
        doc_name: 文档名称。
        task_keywords: 当前任务的关键词列表。

    Returns:
        True 表示需要读取完整文档，False 表示摘要已足够。
    """
    summary = _SUMMARY_INDEX.get(doc_name)
    if summary is None:
        return False

    # 规则 2：关键词映射命中
    for kw in task_keywords:
        docs = _KEYWORD_TO_DOCUMENTS.get(kw)
        if docs and doc_name in docs:
            return True

    # 规则 3：规范类文档 + 数据操作类关键词
    _DATA_OP_KEYWORDS = {
        '费率', '底层资产', '到期产品', 'APP货架', '现金管理',
        '规模', 'ES评价数据', 'SQL优化', '导出确认', '检查报告',
        '数据提取', '数据导出', 'SQL编写', 'Python脚本',
    }
    if summary.doc_type == '规范' and any(kw in _DATA_OP_KEYWORDS for kw in task_keywords):
        return True

    # 默认：摘要已足够
    return False


# ============================================================
# 模块自省
# ============================================================

def list_all_documents() -> List[str]:
    """返回所有已收录文档的名称列表。"""
    return [d.name for d in _DOCUMENT_SUMMARIES]


def list_all_keywords() -> List[str]:
    """返回所有已注册的触发关键词列表。"""
    return list(_KEYWORD_TO_DOCUMENTS.keys())


if __name__ == '__main__':
    # 快速自测
    print(f'document_summary v{__version__}')
    print(f'已收录文档数: {len(_DOCUMENT_SUMMARIES)}')
    print(f'已注册关键词数: {len(_KEYWORD_TO_DOCUMENTS)}')
    print()

    demo_keywords = ['费率', '导出确认']
    docs = get_documents_for_keywords(demo_keywords)
    print(f'关键词 {demo_keywords} -> 需要读取的文档:')
    for d in docs:
        s = get_summary(d)
        print(f'  - {d} ({s.doc_type if s else "?"}) | 需读全文: {should_read_full_doc(d, demo_keywords)}')
