# ES 字段类型映射参考

> **版本**：v1.2
> **创建日期**：2026-07-02
> **最后更新**：2026-10-10（完整时间窗口解析、中文字段后缀与按索引元数据映射示例修正）
> **数据源**：Elasticsearch 7.17
> **关联主文档**：[ES评价数据库_字典.md](ES评价数据库_字典.md)

---

## 1. ES 类型 → Python / Pandas 类型

| ES Type | Python Type | Pandas Type | 代码示例 |
|---------|-------------|-------------|---------|
| `keyword` | `str` | `object` | `col.astype('object')` |
| `text` | `str` | `object` | 默认，无需转换 |
| `date` | `str` (ISO format) | `datetime64[ns]` | `pd.to_datetime(col)` |
| `long` | `int` | `int64` | `pd.to_numeric(col)` |
| `integer` | `int` | `int32` | `pd.to_numeric(col)` |
| `double` | `float` | `float64` | `pd.to_numeric(col)` |
| `float` | `float` | `float32` | `pd.to_numeric(col)` |
| `boolean` | `bool` | `bool` | `col.astype('bool')` |

---

## 2. 特殊类型处理规则

### 2.1 text 类型存储数值

**问题**：ES 中大量业绩指标字段（如 `annualizedReturn`、`maxDrawdown`、`salesFee` 等）存储为 **text 类型而非 double**。这是因为同一字段中可能包含非数值（如 `"--"` 或 `"未披露"`）。

**处理方式**：
```python
# 推荐：强制转为数值，非数值的为 NaN
df['annualizedReturn'] = pd.to_numeric(df['annualizedReturn'], errors='coerce')
```

### 2.2 date 类型

**格式**：ISO 8601 (`"2026-06-29T00:00:00"`)

**处理方式**：
```python
df['productEstablishDate'] = pd.to_datetime(df['productEstablishDate'])
```

### 2.3 keyword 类型中的字典值

**格式**：直接存储中文文本（如 `风险等级 = "二级（中低风险）"`、`productStatus = "存续"`）

**处理方式**：不需要额外翻译（ES 中已翻译为中文），但可能需要与 MySQL dict_label 对齐。

---

## 3. 动态字段解析规则

### 3.1 performance 索引（3 段命名）

**格式**：`{时间窗口}_{基础指标}[_score]`

```python
import re

WINDOW = r'(?:7d|1m|3m|6m|1y|2y|3y|ytd|sinceInception|sinceQuarterStart|lastOpenCycle|maxOpenCycle|minOpenCycle)'
PATTERN_PERF = re.compile(rf'^({WINDOW})_(.+?)(_score)?$')
# 示例: "3m_annualizedReturn_score" → ('3m', 'annualizedReturn', '_score')
# 示例: "ytd_maxDrawdown"         → ('ytd', 'maxDrawdown', None)
```

### 3.2 peer 索引（同类分组与聚合后缀）

**格式**：`{时间窗口}_{基础指标}_{聚合方式}`

```python
PATTERN_PEER = re.compile(rf'^({WINDOW})_(.+?)_((?:peerSameTerm|peer)_.+)$')
# 示例: "1m_annualizedReturn_peerSameTerm_max" → ('1m', 'annualizedReturn', 'peerSameTerm_max')
# 示例: "sinceInception_calmarRatio_peerSameTerm_排名评分"
#       → ('sinceInception', 'calmarRatio', 'peerSameTerm_排名评分')
```

### 3.3 drawdown_detail 索引（2 段命名）

**格式**：`{时间窗口}_{详细指标}`

```python
PATTERN_DD = re.compile(rf'^({WINDOW})_(.+?)$')
# 示例: "1m_drawdownCount" → ('1m', 'drawdownCount')
```

### 3.4 prediction 索引（1 段后缀）

**格式**：`{预测类型}_{聚合后缀}`

```python
PATTERN_PRED = re.compile(r'^(.+?)_(\w+)$')
# 示例: "returnPredictionModelScore_rank"
```

---

### 3.5 字段原名与类型边界

「英文字段」列存储 ES 字段原名，允许中文后缀。`_排名评分` 与 `_rank` 不等价，查询和分类时须保留原名。解析示例用于识别命名结构，不负责判断字段是否存在；实际可查询字段由当前 ES mapping 决定。`text` 字段的 `keyword` 子字段不另算业务字段。

上述正则共用 §3.1 的 `WINDOW` 常量；新增时间窗口须按实际 mapping 扩展。评分等基础字段不具有时间前缀时，直接按完整字段名处理。

## 4. 中英文映射代码参考

### 4.1 从 field_maps.MANUAL_MAP 反向映射

```python
import field_maps

# 合并所有映射常量
all_maps = [
    field_maps.MANUAL_MAP,
    getattr(field_maps, 'METRIC_MAP', {}),
    getattr(field_maps, 'PREDICTION_MAP', {}),
    getattr(field_maps, 'DRAWDOWN_DETAIL_MAP', {}),
    getattr(field_maps, 'PEER_METRIC_MAP', {}),
]

# 英文 → 中文（反向）
en_to_cn = {}
for mp in all_maps:
    for cn, en in mp.items():
        if en not in en_to_cn:
            en_to_cn[en] = cn
```

### 4.2 从 evaluates_field_mapping 索引获取

```python
from es_client import get_es_client
from elasticsearch.helpers import scan

es = get_es_client()
cn_map = {}
for hit in scan(es, index='evaluates_field_mapping',
                query={'query': {'match_all': {}}}, size=1000):
    src = hit['_source']
    # 同名字段的元数据须按 category 区分，enName 可包含中文。
    cn_map[(src['category'], src['enName'])] = src['cnName']
```

业务分类以最新 Excel 及其生成映射为准，元数据索引只提供字段名解释；ES 当前类型必须直接查看 mapping。

---

## 5. 索引文档数量参考

索引与文档数量随 ES 更新变化，以 `python scripts/runtime_stats_check.py --with-es` 的实际连接结果为准。评价家族、其他业务索引和运维索引须分开统计。字典中的有日期快照用于追溯，不能当作当前值。

字段分类记录数与当前 mapping 字段数是不同口径：最新 Excel 保留历史字段，查询时须核验当前存在性，不能仅凭分类映射发起字段查询。

历史修订见 [ES_字段类型映射_历史变更.md](ES_字段类型映射_历史变更.md)。
