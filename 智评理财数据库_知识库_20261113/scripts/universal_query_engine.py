#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
universal_query_engine - 通用表查询导出引擎

版本: v1.4.0
创建日期: 2026-07-14
最后更新: 2026-09-22
修订历史:
  v1.4.0 (2026-09-22): 数据源实况再校正 —— 连库实核（information_schema）确认 229 张业务
                       字典表**全部**物理位于 `lh_dc_wealth_investment`（`calculation_metric` 仅镜
                       像评价/深度统计/规模类同名副本，**不含**任何"指标计算"收益率表）。故
                       DB_CONNECTION_MAP 一律映射到 `lh_dc_wealth_investment`（修正 v1.3.0 中
                       "指标计算 → calculation_metric" 的错误映射）
  v1.3.0 (2026-09-22): 数据源实况校正 —— DB_CONNECTION_MAP 各业务逻辑库映射到实际连接 key
  v1.1 (2026-07-17): 应用规范 28 导出前确认机制 + CLI 参数化（--non-interactive）
  v1.0 (2026-07-14): 初版

功能：
  支持所有数据字典中包含的表结构（229 张 MySQL 业务表 + 11 个 ES 索引），
  实现条件映射配置和数据导出功能：
    1. 选择任意数据字典中的表作为数据源
    2. 配置灵活的字段映射规则
    3. 设置多样化的数据筛选条件
    4. 支持将符合条件的数据导出为 Excel / CSV / JSON 格式

架构：
  - DictParser: 从字典 md 文件解析所有数据库的表结构
  - ConfigLoader: 从 JSON 配置文件加载查询配置
  - QueryExecutor: 执行 MySQL / ES 查询
  - Exporter: 导出结果至 Excel / CSV / JSON

配置文件格式见 configs/query_template.json
"""

__version__ = '1.4.0'

import importlib.util
import os
import sys
import json
import re
import csv
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

import pandas as pd

# 统一通过 kb_path 建立脚本目录引导。
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_THIS_DIR, 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402,F401

import mydb_module as mm
import my_log

# v1.2 新增：pandas 版本动态适配（DeepSeek 智能体兼容 pandas 3.0+）
from version_compat import is_string_like_dtype

# 复用现有模块
from query_engine import (
    DEFAULT_BASIC_FIELDS_ORDER,
    apply_yes_no_columns,
    apply_dict_labels_batch,
    query_by_ids,
    filter_allowed_fields,
    normalize_es_to_mysql_unit,
)
from es_client import (
    get_es_client,
    cn_to_en,
    en_to_cn,
    CATEGORY_INDEX_MAP,
)
from export_confirmation import confirm_before_export, log_confirm_audit, get_default_config


# ============================================================
# 数据字典配置
# ============================================================

DICT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '数据库字典')

# 所有 MySQL 字典映射（业务域视图名 -> 字典文件名）
# 【口径】下列"业务域"是**业务逻辑视图**（非物理库）：连库实核确认其表物理上均位于
#   `lh_dc_wealth_investment`；这些 md 仅作业务域字段速查。**按物理库组织的权威字典**见
#   `数据库字典/数据字典_MySQL_229表.md`（由 `scripts/export_data_dictionary.py` 生成）。
MYSQL_DICT_FILES = {
    '基础数据库': '基础数据库_字典.md',
    '评价数据库': '评价数据库_字典.md',
    '指标计算数据库': '指标计算数据库_字典.md',
    '深度统计数据库': '深度统计数据库_字典.md',
    '特色数据库': '特色数据库_字典.md',
    '基础文件数据库': '基础文件数据库_字典.md',
    'APP数据库': 'APP数据库_字典.md',
    '其他': '其他_字典.md',
}

# 连接 key 映射（业务域视图名 -> mydb_module 连接 key）
# 【数据源实况校正 v1.4.0，2026-09-22 连库实核】229 张业务字典表**全部**物理位于
#   `lh_dc_wealth_investment`（`information_schema.TABLES` 实测）；`calculation_metric` 仅镜像
#   评价/深度统计/规模类同名副本，**不含**指标计算收益率表。故一律映射到实际连接 key
#   `lh_dc_wealth_investment`。`Param_Data.DataBaseParam` 仅 10 个 key，不存在
#   `lh_dc_wealth_app` / `_evaluation` / `_deepstat` / `_special` / `_file` / `_other` 等 key
#   （使用不存在的 key 会触发 KeyError）。
#   权威说明：`数据库字典/数据字典_MySQL_229表.md`、`MySQL_主档案.md` §「业务库逻辑划分说明」。
DB_CONNECTION_MAP = {
    '基础数据库': 'lh_dc_wealth_investment',
    '评价数据库': 'lh_dc_wealth_investment',
    '指标计算数据库': 'lh_dc_wealth_investment',
    '深度统计数据库': 'lh_dc_wealth_investment',
    '特色数据库': 'lh_dc_wealth_investment',
    '基础文件数据库': 'lh_dc_wealth_investment',
    'APP数据库': 'lh_dc_wealth_investment',
    '其他': 'lh_dc_wealth_investment',
}


# ============================================================
# 字典解析器
# ============================================================

class DictParser:
    """从字典 md 文件解析所有数据库的表结构"""

    # 解析结果缓存
    _cache = {}

    @classmethod
    def parse_dict_file(cls, dict_file_path: str) -> Dict[str, Dict[str, Any]]:
        """解析单个字典 md 文件，返回表结构信息"""
        if dict_file_path in cls._cache:
            return cls._cache[dict_file_path]

        if not os.path.exists(dict_file_path):
            return {}

        with open(dict_file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        tables = {}

        # 按 ### 标题分割表详情部分
        # 格式：### 中文表名\n\n- **表名**：`xxx`\n- **业务主键**：xxx\n...
        sections = re.split(r'\n###\s+', content)

        # 字段定义行正则：| 序号 | `字段名` | 类型 | 中文注释 | 主键 | 备注 |
        field_pattern = re.compile(
            r'\|\s*\d+\s*\|\s*`([^`]+)`\s*\|\s*(\w+(?:\([^)]+\))?)\s*\|\s*([^|]*?)\s*\|\s*([^|]*?)\s*\|\s*([^|]*?)\s*\|'
        )

        # 表名正则
        table_name_pattern = re.compile(r'\*\*表名\*\*[：:]\s*`([^`]+)`')
        # 业务主键正则
        pk_pattern = re.compile(r'\*\*业务主键\*\*[：:]\s*([^\n]+)')
        # 表说明正则
        desc_pattern = re.compile(r'\*\*表说明\*\*[：:]\s*([^\n]+)')

        for section in sections:
            # 跳过非表详情部分（如统计、表索引等）
            if '**表名**' not in section:
                continue

            # 提取表名
            tn_match = table_name_pattern.search(section)
            if not tn_match:
                continue
            table_name = tn_match.group(1).strip()

            # 第一行是中文表名（分割后 section 的开头）
            cn_table_name = section.split('\n')[0].strip()

            # 提取业务主键
            pk_match = pk_pattern.search(section)
            business_key = pk_match.group(1).strip() if pk_match else ''

            # 提取表说明
            desc_match = desc_pattern.search(section)
            table_desc = desc_match.group(1).strip() if desc_match else ''

            # 提取字段定义（仅在"字段定义"部分之后匹配）
            fields = []
            # 找到"字段定义"后的内容
            field_block_start = section.find('**字段定义**')
            if field_block_start != -1:
                field_block = section[field_block_start:]
                # 找到下一个分隔符 --- 的位置（表块结束）
                end_pos = field_block.find('\n---\n')
                if end_pos != -1:
                    field_block = field_block[:end_pos]

                for fm in field_pattern.finditer(field_block):
                    en_name = fm.group(1).strip()
                    data_type = fm.group(2).strip()
                    cn_name = fm.group(3).strip()
                    is_key = fm.group(4).strip()
                    remark = fm.group(5).strip()
                    fields.append({
                        'en_name': en_name,
                        'data_type': data_type,
                        'cn_name': cn_name,
                        'is_key': is_key,
                        'remark': remark,
                    })

            if fields:  # 只有解析到字段才记录
                tables[table_name] = {
                    'table_name': table_name,
                    'cn_table_name': cn_table_name,
                    'business_key': business_key,
                    'table_desc': table_desc,
                    'fields': fields,
                    'field_map': {f['en_name']: f['cn_name'] for f in fields},
                }

        cls._cache[dict_file_path] = tables
        return tables

    @classmethod
    def get_all_tables(cls) -> Dict[str, Dict[str, Dict[str, Any]]]:
        """获取所有数据库的所有表结构

        Returns:
            { db_name: { table_name: { table_info } } }
        """
        result = {}
        for db_name, dict_file in MYSQL_DICT_FILES.items():
            dict_path = os.path.join(DICT_DIR, dict_file)
            result[db_name] = cls.parse_dict_file(dict_path)
        return result

    @classmethod
    def find_table(cls, table_name: str) -> Tuple[Optional[str], Optional[Dict]]:
        """根据表名查找所在数据库和表结构

        Returns:
            (db_name, table_info) 或 (None, None)
        """
        all_tables = cls.get_all_tables()
        for db_name, tables in all_tables.items():
            if table_name in tables:
                return db_name, tables[table_name]
        return None, None

    @classmethod
    def list_tables(cls, db_name: str = None) -> List[Dict[str, str]]:
        """列出表清单

        Args:
            db_name: 数据库名，None 表示所有数据库

        Returns:
            [{'db_name': ..., 'table_name': ..., 'cn_table_name': ..., 'business_key': ...}, ...]
        """
        all_tables = cls.get_all_tables()
        result = []
        for db, tables in all_tables.items():
            if db_name and db != db_name:
                continue
            for table_name, info in tables.items():
                result.append({
                    'db_name': db,
                    'table_name': table_name,
                    'cn_table_name': info['cn_table_name'],
                    'business_key': info['business_key'],
                    'field_count': len(info['fields']),
                })
        return result

    @classmethod
    def get_table_fields(cls, table_name: str) -> List[Dict[str, str]]:
        """获取指定表的字段清单

        Returns:
            [{'en_name': ..., 'cn_name': ..., 'data_type': ..., 'is_key': ..., 'remark': ...}, ...]
        """
        _, table_info = cls.find_table(table_name)
        if table_info:
            return table_info['fields']
        return []


# ============================================================
# 配置加载器
# ============================================================

class ConfigLoader:
    """从 JSON 配置文件加载查询配置"""

    REQUIRED_KEYS = ['data_source', 'export']

    @staticmethod
    def load(config_path: str) -> Dict[str, Any]:
        """加载 JSON 配置文件

        配置文件结构：
        {
            "data_source": {
                "type": "mysql" | "es",
                "db_name": "基础数据库",          // MySQL 数据库名
                "table": "lh_dc_wealth_product",   // MySQL 表名
                "es_category": "score",            // ES 索引类别（type=es 时）
                "key_type": "product_id",          // 主键类型
                "key_values": ["xxx", "yyy"]       // 主键值列表（可选）
            },
            "fields": [                            // 字段配置（可选，默认全部）
                {"en_name": "product_id", "alias": "产品ID"},
                {"en_name": "product_name", "alias": "产品名称"}
            ],
            "field_mapping": {                     // 字段映射规则（英文名 -> 中文别名）
                "product_id": "产品ID",
                "product_name": "产品名称"
            },
            "filters": {                           // 筛选条件（可选）
                "where": "valid = 1",              // WHERE 条件
                "date_field": "actual_start_date", // 日期字段
                "date_range": ["2026-01-01", "2026-06-30"],  // 日期范围
                "survival_type": "point",          // 存续类型 point/range
                "dict_labels": [                   // 字典翻译配置
                    {"field": "internal_rating", "dict_type": "internal_rating"}
                ],
                "yes_no_fields": ["is_initial", "is_multi_share"]  // 布尔值转是/否
            },
            "export": {
                "format": "excel" | "csv" | "json",
                "output_dir": "./exports/universal",
                "filename_prefix": "查询结果",
                "include_raw": true
            }
        }
        """
        if not os.path.exists(config_path):
            raise FileNotFoundError(f'配置文件不存在: {config_path}')

        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)

        # 校验必填字段
        for key in ConfigLoader.REQUIRED_KEYS:
            if key not in config:
                raise ValueError(f'配置文件缺少必填字段: {key}')

        return config

    @staticmethod
    def validate(config: Dict[str, Any]) -> List[str]:
        """校验配置，返回错误信息列表"""
        errors = []

        ds = config.get('data_source', {})
        if ds.get('type') not in ('mysql', 'es'):
            errors.append('data_source.type 必须是 mysql 或 es')

        if ds.get('type') == 'mysql':
            if not ds.get('table'):
                errors.append('MySQL 数据源必须指定 table')
            if not ds.get('db_name'):
                errors.append('MySQL 数据源必须指定 db_name')

        export = config.get('export', {})
        if export.get('format') not in ('excel', 'csv', 'json'):
            errors.append('export.format 必须是 excel、csv 或 json')

        return errors


# ============================================================
# 查询执行器
# ============================================================

class QueryExecutor:
    """执行 MySQL / ES 查询"""

    def __init__(self, logger=None):
        self.logger = logger

    def execute(self, config: Dict[str, Any]) -> pd.DataFrame:
        """根据配置执行查询，返回 DataFrame"""
        ds = config['data_source']
        source_type = ds.get('type', 'mysql')

        if source_type == 'mysql':
            return self._query_mysql(config)
        elif source_type == 'es':
            return self._query_es(config)
        else:
            raise ValueError(f'不支持的数据源类型: {source_type}')

    def _query_mysql(self, config: Dict[str, Any]) -> pd.DataFrame:
        """执行 MySQL 查询"""
        ds = config['data_source']
        db_name = ds['db_name']
        table = ds['table']
        key_type = ds.get('key_type')
        key_values = ds.get('key_values', [])

        # 查找表结构
        found_db, table_info = DictParser.find_table(table)
        if not table_info:
            raise ValueError(f'表 {table} 不在数据字典中')

        if self.logger:
            self.logger.info(f'通用查询: 数据库={db_name}, 表={table}({table_info["cn_table_name"]})')

        # 构建字段列表
        fields_config = config.get('fields', [])
        if fields_config:
            en_fields = [f['en_name'] for f in fields_config]
        else:
            en_fields = [f['en_name'] for f in table_info['fields']]

        # 连接数据库
        db_key = DB_CONNECTION_MAP.get(db_name, db_name)
        db = mm.CMyDb(dbname=db_key)
        db.connect_db()

        try:
            # 构建查询
            if key_values:
                # 按主键查询（分段）
                df = query_by_ids(
                    db, table, key_values, key_type, 500,
                    extra_cols=', '.join(en_fields),
                    where='valid = 1',
                    use_log=self.logger
                )
            else:
                # 全表查询（带筛选条件）
                filters = config.get('filters', {})
                where_clause = filters.get('where', 'valid = 1')

                # 日期范围筛选
                date_field = filters.get('date_field')
                date_range = filters.get('date_range')
                if date_field and date_range:
                    where_clause += f" AND {date_field} >= '{date_range[0]}' AND {date_field} <= '{date_range[1]}'"

                # 存续时间筛选（规范 20：存续概念）
                survival_type = filters.get('survival_type')
                start_date_field = filters.get('start_date_field', 'actual_start_date')
                end_date_field = filters.get('end_date_field', 'actual_end_date')
                if survival_type and date_range:
                    if survival_type == 'range':
                        # 规范 20（v4.5）：actual_end_date > A（严格大于），actual_raising_statement != 5
                        where_clause += f" AND {start_date_field} <= '{date_range[1]}' AND ({end_date_field} IS NULL OR {end_date_field} > '{date_range[0]}') AND (actual_raising_statement IS NULL OR actual_raising_statement != 5)"
                    elif survival_type == 'point':
                        where_clause += f" AND {start_date_field} <= '{date_range[0]}' AND ({end_date_field} IS NULL OR {end_date_field} > '{date_range[0]}') AND (actual_raising_statement IS NULL OR actual_raising_statement != 5)"

                sql = f"SELECT {', '.join(en_fields)} FROM {table} WHERE {where_clause}"
                if self.logger:
                    self.logger.info(f'  SQL: {sql[:200]}...')
                r = db.read_data(sql)
                df = pd.DataFrame(r)

            if df is None or df.empty:
                if self.logger:
                    self.logger.warn(f'  查询结果为空')
                return pd.DataFrame()

            # 字段映射（英文名 -> 中文别名）
            field_mapping = config.get('field_mapping', {})
            if not field_mapping and not fields_config:
                # 默认使用字典中的中文注释
                field_mapping = table_info['field_map']

            # 先执行字典翻译和布尔值转换（使用原始英文字段名）
            filters = config.get('filters', {})

            # 字典翻译（规范 6）
            dict_labels = filters.get('dict_labels', [])
            if dict_labels:
                df = apply_dict_labels_batch(df, db, [
                    (item['field'], item['dict_type']) for item in dict_labels
                ], use_log=self.logger)

            # 布尔值转是/否（规范 7）
            yes_no_fields = filters.get('yes_no_fields', [])
            if yes_no_fields:
                df = apply_yes_no_columns(df, yes_no_fields)

            # 最后应用字段映射（英文名 -> 中文别名，含 _label 后缀列）
            # 先删除被 _label 替代的原始英文列（避免 rename 后重复）
            for en in en_fields:
                label_col = f'{en}_label'
                if label_col in df.columns and en in df.columns:
                    df = df.drop(columns=[en], errors='ignore')

            rename_map = {}
            for en in en_fields:
                # 原始列（未被 _label 替代的）
                if en in df.columns:
                    cn = field_mapping.get(en, en)
                    rename_map[en] = cn
                # 字典翻译/布尔值转换后的 _label 列
                label_col = f'{en}_label'
                if label_col in df.columns:
                    cn = field_mapping.get(en, en)
                    rename_map[label_col] = cn
            df = df.rename(columns=rename_map)

            if self.logger:
                self.logger.info(f'  查询结果: {len(df)} 行 x {len(df.columns)} 列')

            return df

        finally:
            try:
                db.condb.close()
            except Exception:
                pass

    def _query_es(self, config: Dict[str, Any]) -> pd.DataFrame:
        """执行 ES 查询"""
        ds = config['data_source']
        category = ds.get('es_category', 'main')
        key_type = ds.get('key_type', 'subId')
        key_values = ds.get('key_values', [])

        if not key_values:
            raise ValueError('ES 查询必须提供 key_values')

        # 字段配置
        fields_config = config.get('fields', [])
        if fields_config:
            cn_fields = [f.get('alias', f['en_name']) for f in fields_config]
            en_fields = [f['en_name'] for f in fields_config]
        else:
            cn_fields = []
            en_fields = []

        # 转换为 ES 英文字段名
        es_en_fields = [cn_to_en(f) if f else f for f in cn_fields] if cn_fields else en_fields
        es_en_fields = list(set(es_en_fields + ['subId', 'productId']))

        if self.logger:
            self.logger.info(f'ES 查询: category={category}, key_type={key_type}, keys={len(key_values)}')

        es = get_es_client()
        index_name = CATEGORY_INDEX_MAP.get(category, category)

        if key_type == 'subId':
            from es_client import es_query_by_sub_ids_batch
            hits = es_query_by_sub_ids_batch(
                key_values, fields_en=es_en_fields,
                category=category, batch_size=200, client=es
            )
        elif key_type == 'productId':
            from es_client import es_query_by_product_ids_batch
            hits = es_query_by_product_ids_batch(
                key_values, fields_en=es_en_fields,
                category=category, batch_size=200, client=es
            )
        else:
            raise ValueError(f'ES 查询不支持的主键类型: {key_type}')

        # 转换为 DataFrame
        rows = []
        for hit in hits:
            src = hit.get('_source', {})
            row = {}
            if key_type == 'subId':
                row['子产品ID'] = src.get('subId', '')
            else:
                row['产品ID'] = src.get('productId', '')

            for f in (fields_config or []):
                en = f['en_name']
                cn = f.get('alias', en)
                value = src.get(en)
                value = normalize_es_to_mysql_unit(value, en)
                row[cn] = value
            rows.append(row)

        df = pd.DataFrame(rows)

        if self.logger:
            self.logger.info(f'  ES 查询结果: {len(df)} 行 x {len(df.columns)} 列')

        return df


# ============================================================
# 导出器
# ============================================================

class Exporter:
    """导出结果至 Excel / CSV / JSON"""

    @staticmethod
    def export(df: pd.DataFrame, config: Dict[str, Any], logger=None) -> str:
        """根据配置导出 DataFrame

        Returns:
            输出文件路径
        """
        export_config = config['export']
        fmt = export_config.get('format', 'excel')
        output_dir = export_config.get('output_dir', './exports/universal')
        prefix = export_config.get('filename_prefix', '查询结果')

        os.makedirs(output_dir, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        if fmt == 'excel':
            return Exporter._export_excel(df, output_dir, prefix, timestamp, config, logger)
        elif fmt == 'csv':
            return Exporter._export_csv(df, output_dir, prefix, timestamp, logger)
        elif fmt == 'json':
            return Exporter._export_json(df, output_dir, prefix, timestamp, logger)
        else:
            raise ValueError(f'不支持的导出格式: {fmt}')

    @staticmethod
    def _export_excel(df: pd.DataFrame, output_dir: str, prefix: str, timestamp: str,
                      config: Dict[str, Any], logger=None) -> str:
        """导出 Excel（含数值格式化、规范 22）"""
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        from disclaimer_sheet import add_disclaimer_sheet
        import decimal

        filepath = os.path.join(output_dir, f'{prefix}_{timestamp}.xlsx')

        # 数值类型转换（规范 22）
        INTEGER_COL_NAMES = {'最短持有期限（天）', '底层资产分类序号', '排名'}
        NUMERIC_COL_KEYWORDS = ('评分', '收益率', '回撤', '波动', '夏普', '卡玛', '胜率',
                                '破净率', '规模', '期限', '天数', '费率', '比率',
                                '净值的', '净值', '增长率', '变动率')

        def _to_numeric(val):
            if val is None:
                return None
            if isinstance(val, (int, float)):
                return float(val)
            if isinstance(val, decimal.Decimal):
                return float(val)
            if isinstance(val, str):
                s = val.strip()
                if not s:
                    return None
                try:
                    return float(s)
                except (ValueError, TypeError):
                    return val
            return val

        def _to_integer(val):
            if val is None:
                return None
            try:
                if isinstance(val, float) and pd.isna(val):
                    return None
            except (TypeError, ValueError):
                pass
            if isinstance(val, (int, float)):
                return int(val)
            if isinstance(val, decimal.Decimal):
                return int(val)
            if isinstance(val, str):
                s = val.strip()
                if not s:
                    return None
                try:
                    return int(float(s))
                except (ValueError, TypeError):
                    return val
            return val

        df_fix = df.astype('object')
        for col in df_fix.columns:
            if col in INTEGER_COL_NAMES:
                df_fix[col] = df_fix[col].apply(_to_integer)
            elif any(kw in col for kw in NUMERIC_COL_KEYWORDS):
                df_fix[col] = df_fix[col].apply(_to_numeric)

        wb = Workbook()
        ws = wb.active
        ws.title = '查询结果'
        ws['A1'] = f'生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'
        ws['A2'] = f'查询结果：{len(df)} 行 x {len(df.columns)} 列'

        for j, col in enumerate(df_fix.columns, start=1):
            cell = ws.cell(row=4, column=j, value=col)
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='4472C4')

        for i, row in enumerate(df_fix.itertuples(index=False), start=5):
            for j, val in enumerate(row, start=1):
                cell = ws.cell(row=i, column=j, value=val)
                col_name = df_fix.columns[j - 1]
                if col_name in INTEGER_COL_NAMES and val is not None and not (isinstance(val, float) and pd.isna(val)):
                    cell.number_format = '0'
                elif isinstance(val, (int, float)) and not pd.isna(val):
                    cell.number_format = '0.00'

        # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
        add_disclaimer_sheet(wb)
        wb.save(filepath)

        if logger:
            logger.info(f'导出 Excel: {filepath} ({len(df)} 行)')
        return filepath

    @staticmethod
    def _export_csv(df: pd.DataFrame, output_dir: str, prefix: str, timestamp: str,
                    logger=None) -> str:
        """导出 CSV"""
        filepath = os.path.join(output_dir, f'{prefix}_{timestamp}.csv')
        df.to_csv(filepath, index=False, encoding='utf-8-sig')
        if logger:
            logger.info(f'导出 CSV: {filepath} ({len(df)} 行)')
        return filepath

    @staticmethod
    def _export_json(df: pd.DataFrame, output_dir: str, prefix: str, timestamp: str,
                     logger=None) -> str:
        """导出 JSON"""
        filepath = os.path.join(output_dir, f'{prefix}_{timestamp}.json')
        # 处理日期等不可序列化类型 + 数值类型转换
        df_json = df.copy()
        for col in df_json.columns:
            # 尝试转为数值类型（规范 22）
            # v1.2 修复：使用 is_string_like_dtype 替代 dtype == 'object'，兼容 pandas 3.0+
            if is_string_like_dtype(df_json[col]):
                # 先处理日期类型
                df_json[col] = df_json[col].apply(
                    lambda x: x.isoformat() if hasattr(x, 'isoformat') else x
                )
                # 尝试转为 float（评分等数值字段）
                try:
                    converted = pd.to_numeric(df_json[col], errors='coerce')
                    # 仅当大部分值成功转换时才替换（避免把文本列全变 NaN）
                    if converted.notna().sum() >= df_json[col].notna().sum() * 0.5:
                        df_json[col] = converted
                except Exception:
                    pass
        records = df_json.to_dict(orient='records')
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(records, f, ensure_ascii=False, indent=2, default=str)
        if logger:
            logger.info(f'导出 JSON: {filepath} ({len(df)} 行)')
        return filepath


# ============================================================
# 主入口函数
# ============================================================

def run_query(config_path: str, logger=None, interactive=False) -> str:
    """根据配置文件执行查询并导出

    规范 28（v1.1 新增）：导出前确认机制
      - interactive=False（默认）：使用配置文件中的参数作为已确认参数，记录审计日志
        ⚠️ AI 必须先用 AskUserQuestion 让用户确认参数后才可使用此模式
      - interactive=True：调用 confirm_before_export 的 input() 流程（本地终端运行）

    Args:
        config_path: JSON 配置文件路径
        logger: 日志记录器
        interactive: 是否交互模式

    Returns:
        输出文件路径
    """
    if logger is None:
        logger = my_log.MyLogger(name=f'universal_query_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

    # 加载配置
    config = ConfigLoader.load(config_path)
    errors = ConfigLoader.validate(config)
    if errors:
        raise ValueError(f'配置文件校验失败: {errors}')

    logger.info(f'通用查询引擎启动: {config_path}')

    # 规范 28：导出前确认
    ds = config.get('data_source', {})
    export_cfg = config.get('export', {})
    confirm_config = {
        'product_dimension': '通用查询',
        'target_date': datetime.now().strftime('%Y-%m-%d'),
        'org_scope': f"{ds.get('db_name', '未知')} / {ds.get('table', ds.get('es_category', '未知'))}",
        'export_scope': f"查询 {ds.get('table', ds.get('es_category', '未知'))} 表，导出 {export_cfg.get('format', 'excel')} 格式",
        'config_path': config_path,
    }

    if interactive:
        config_confirm = confirm_before_export(default_config=confirm_config)
        if config_confirm is None:
            print('用户取消导出')
            return None
    else:
        # 非交互模式：使用配置文件参数作为已确认参数
        config_confirm = get_default_config()
        config_confirm.update(confirm_config)
        print(f'（非交互模式，使用配置文件传入的已确认参数）')
        print(f'  已确认参数：')
        for k, v in confirm_config.items():
            print(f'    - {k}: {v}')
        log_confirm_audit('export_confirm', 'confirmed', config_confirm)

    # 执行查询
    try:
        executor = QueryExecutor(logger=logger)
        df = executor.execute(config)

        if df.empty:
            logger.warn('查询结果为空，不生成导出文件')
            log_confirm_audit('export_complete', 'success', config_confirm,
                              result={'rows': 0, 'cols': 0}, output_path=None)
            return None

        # 导出
        output_path = Exporter.export(df, config, logger=logger)

        print()
        print('=' * 60)
        print('通用查询导出完成')
        print('=' * 60)
        print(f'查询结果: {len(df)} 行 x {len(df.columns)} 列')
        print(f'输出文件: {output_path}')
        print(f'文件大小: {os.path.getsize(output_path) / 1024 / 1024:.2f} MB')

        log_confirm_audit('export_complete', 'success', config_confirm,
                          result={'rows': len(df), 'cols': len(df.columns)},
                          output_path=output_path)

        return output_path

    except Exception as e:
        logger.error(f'查询导出失败: {e}')
        import traceback
        logger.error(traceback.format_exc())
        log_confirm_audit('export_error', 'failed', config_confirm, result=str(e))
        raise


def list_all_tables(db_name: str = None):
    """列出所有可用的表（命令行工具）"""
    tables = DictParser.list_tables(db_name)
    print(f'{"数据库":<15} {"表名":<45} {"中文表名":<25} {"字段数":<8} {"业务主键"}')
    print('-' * 120)
    for t in tables:
        print(f'{t["db_name"]:<15} {t["table_name"]:<45} {t["cn_table_name"]:<25} {t["field_count"]:<8} {t["business_key"]}')
    print(f'\n共 {len(tables)} 张表')


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(
        description='通用表查询导出引擎',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  # 列出所有可用表
  python universal_query_engine.py --list-tables

  # 列出指定数据库的表
  python universal_query_engine.py --list-tables --db 基础数据库

  # 按配置文件执行查询导出
  python universal_query_engine.py --config configs/query_template.json

  # 查看指定表的字段
  python universal_query_engine.py --table-fields lh_dc_wealth_product
        ''',
    )
    parser.add_argument('--list-tables', action='store_true', help='列出所有可用表')
    parser.add_argument('--db', default=None, help='数据库名（配合 --list-tables 使用）')
    parser.add_argument('--table-fields', default=None, help='查看指定表的字段定义')
    parser.add_argument('--config', default=None, help='查询配置文件路径')
    parser.add_argument('--non-interactive', action='store_true',
                        help='非交互模式（使用配置文件传入的已确认参数；AI 必须先通过 AskUserQuestion 确认）')
    parser.add_argument('--interactive', action='store_true',
                        help='交互模式（调用 confirm_before_export，本地终端运行）')
    args = parser.parse_args()

    if args.list_tables:
        list_all_tables(args.db)
    elif args.table_fields:
        fields = DictParser.get_table_fields(args.table_fields)
        if fields:
            print(f'表 {args.table_fields} 字段定义 ({len(fields)} 个字段):')
            print(f'{"字段名":<35} {"类型":<20} {"中文注释":<20} {"主键"}')
            print('-' * 90)
            for f in fields:
                print(f'{f["en_name"]:<35} {f["data_type"]:<20} {f["cn_name"]:<20} {f["is_key"]}')
        else:
            print(f'表 {args.table_fields} 不在数据字典中')
    elif args.config:
        # 规范 28：默认非交互模式（配置文件即已确认参数），--interactive 切换为交互模式
        run_query(args.config, interactive=args.interactive)
    else:
        parser.print_help()
