# APP 货架数据性能优化方案

> **版本**：v1.0
> **创建日期**：2026-07-20
> **适用数据库**：`lh_dc_wealth_app`（APP 数据库）
> **重点优化表**：`lh_dc_wealth_app_shelf_label_data`（APP 货架数据表，**数据量极大**）
> **配套模块**：[scripts/app_shelf_query_engine.py](../scripts/app_shelf_query_engine.py)
> **关联规范**：[数据提取规范.md](../2、业务数据导出/数据提取规范.md)（规范 8：SQL 利用索引；规范 31：valid 字段过滤）

---

## 0. 背景与表特征分析

### 0.1 目标表画像

| 表名 | 业务主键 | 行级特征 | 增长特征 | 风险等级 |
|------|----------|----------|----------|----------|
| `lh_dc_wealth_app_shelf_label_data` | `org_id+shelf_label+order_number+data_capture_time` | 每机构×每货架标签×每排序位×每采集时间 1 行 | **每日追加**，且 `spider_order` 每日多次采集（1=第一次，2=第二次） | 🔴 极高 |
| `lh_dc_wealth_app_daily_product_data` | `capture_date+app_product_id` | 每日×每产品 1 行 | 每日追加 | 🟡 中 |
| `lh_dc_wealth_app_product_data` | `app_product_id` | 每产品 1 行（汇总） | 缓增 | 🟢 低 |
| `lh_dc_wealth_app_shelf_label_source` | `org_id+app_name+login_type+shelf_label_mark+start_time+end_time` | 货架体系配置 | 极缓增（配置表） | 🟢 低 |

### 0.2 高风险点

1. **`lh_dc_wealth_app_shelf_label_data` 全表扫描风险**：单表数据量极大，任何缺失日期/机构下推的查询都会触发全表扫描，导致 IO 与耗时飙升。
2. **`DATE(data_capture_time)` 函数包裹**：对 datetime 列使用 `DATE()` 会使索引失效，需通过区间条件替代。
3. **跨库关联**：`lh_dc_wealth_sub_product` 位于基础数据库（`lh_dc_wealth_investment`），与 APP 数据库无法直接 JOIN，需"先取数后 merge"。
4. **重复采集**：`spider_order` 每日多次采集，`prefer_second` 模式需在内存去重，数据量大时内存压力大。

---

## 1. 查询语句优化

### 1.1 强制条件下推（已实现）

`app_shelf_query_engine.query_shelf_label_data` 已将以下条件下推到 WHERE：

| 条件 | 下推字段 | 作用 |
|------|----------|------|
| `valid = 1` | `valid` | 规范 31，过滤失效数据，走 `valid` 索引 |
| 日期精确匹配 | `data_capture_time` | 避免跨日扫描 |
| 机构过滤 | `org_id IN (...)` | 按机构分段，命中机构索引 |
| 货架标签过滤 | `shelf_label IN (...)` | 命中标签索引 |
| 采集频次过滤 | `spider_order IN (1)` / `(2)` | 减少结果集 |

### 1.2 用区间替代 `DATE()` 函数（关键优化）

❌ **反模式**（索引失效）：
```sql
WHERE DATE(data_capture_time) = '2026-07-20'
```

✅ **推荐写法**（命中 `data_capture_time` 索引）：
```sql
WHERE data_capture_time >= '2026-07-20 00:00:00'
  AND data_capture_time <  '2026-07-21 00:00:00'
```

> ⚠️ 当前 `app_shelf_query_engine.py` 为保证可读性使用 `DATE(data_capture_time) = '{date}'`。
> 若实测执行计划未走索引，应切换为上式区间写法（见 §7 落地建议）。

### 1.3 避免 `SELECT *`，使用覆盖索引友好列表

当前实现已显式列出业务字段（`org_id, shelf_label, order_number, product_code, sale_code, sale_status, shelf_yield, data_capture_time, spider_order, ...`），与推荐复合索引列对齐，提升走覆盖索引的概率（Using index）。

### 1.4 安全 LIMIT 上限

单次查询强制 `LIMIT 200000`（`SHELF_DAILY_LIMIT`），防止误操作拉全表导致 DB 与内存雪崩。

---

## 2. 索引设计与优化

### 2.1 推荐索引清单（需 DBA 评估后创建）

#### 2.1.1 `lh_dc_wealth_app_shelf_label_data`（核心大表）

| 索引名 | 列 | 类型 | 适用场景 |
|--------|------|------|----------|
| `idx_shelf_valid_org_date` | `(valid, org_id, data_capture_time)` | 复合 | 按机构+日期查询（最高频） |
| `idx_shelf_valid_date_spider` | `(valid, data_capture_time, spider_order)` | 复合 | 全机构按日期+采集频次查询 |
| `idx_shelf_org_label_date` | `(org_id, shelf_label, data_capture_time)` | 复合 | 按机构+货架标签+日期查询 |
| `idx_shelf_label_valid` | `(shelf_label, valid)` | 复合 | 按货架标签查询（跨机构） |

**创建语句示例**：
```sql
ALTER TABLE lh_dc_wealth_app_shelf_label_data
  ADD INDEX idx_shelf_valid_org_date (valid, org_id, data_capture_time),
  ADD INDEX idx_shelf_valid_date_spider (valid, data_capture_time, spider_order),
  ADD INDEX idx_shelf_org_label_date (org_id, shelf_label, data_capture_time);
```

#### 2.1.2 `lh_dc_wealth_app_daily_product_data`

| 索引名 | 列 | 类型 | 适用场景 |
|--------|------|------|----------|
| `idx_daily_capture_app` | `(capture_date, app_product_id)` | 复合/UNIQUE | 按日期查询 + 精确匹配 |
| `idx_daily_org_capture` | `(sale_org_id, capture_date)` | 复合 | 按机构+日期查询 |

#### 2.1.3 `lh_dc_wealth_app_shelf_label_source`（小表）

| 索引名 | 列 | 类型 | 适用场景 |
|--------|------|------|----------|
| `idx_source_org_mark` | `(org_id, shelf_label_mark, valid)` | 复合 | 货架体系关联 |
| `idx_source_valid_time` | `(valid, start_time, end_time)` | 复合 | 日期过滤 |

### 2.2 索引设计原则

1. **最左前缀匹配**：查询 WHERE 中列的顺序需与复合索引列顺序一致。
2. **高选择性列在前**：`valid` 选择性低但过滤性强（规范 31 必带），放最左让后续列生效；`org_id`/`data_capture_time` 选择性高。
3. **覆盖索引优先**：将常用 SELECT 列尽量纳入索引，避免回表。
4. **避免冗余**：单表索引数建议 ≤ 6 个，避免写入性能下降。

---

## 3. 数据分区策略

### 3.1 按 `data_capture_time` RANGE 分区（推荐）

`lh_dc_wealth_app_shelf_label_data` 每日追加，天然适合按时间 RANGE 分区。

```sql
ALTER TABLE lh_dc_wealth_app_shelf_label_data
PARTITION BY RANGE (TO_DAYS(data_capture_time)) (
  PARTITION p202501 VALUES LESS THAN (TO_DAYS('2025-02-01')),
  PARTITION p202502 VALUES LESS THAN (TO_DAYS('2025-03-01')),
  PARTITION p202503 VALUES LESS THAN (TO_DAYS('2025-04-01')),
  -- ... 按月分区 ...
  PARTITION p202607 VALUES LESS THAN (TO_DAYS('2026-08-01')),
  PARTITION pmax    VALUES LESS THAN MAXVALUE
);
```

### 3.2 分区维护

- **新增分区**：每月提前创建下月分区，避免数据落入 `pmax`。
- **归档冷数据**：超过保留期（如 2 年）的分区可 `ALTER TABLE ... DROP PARTITION` 快速归档（比 DELETE 快数个数量级）。
- **分区裁剪**：查询带 `data_capture_time` 条件时，优化器自动裁剪无关分区，等效于"粗粒度索引"。

### 3.3 分区前提条件

- 分区键必须为主键/唯一键的一部分。该表业务主键含 `data_capture_time`，满足条件；若 `id` 为自增主键，需调整为 `(id, data_capture_time)` 联合主键。

---

## 4. 批量操作处理

### 4.1 分段查询（已实现）

`app_shelf_query_engine.py` 复用 `data_extraction_utils.query_by_ids` / `query_by_sub_ids`，按 `batch_size=500` 分段，用 `OR` 拼接替代大 `IN`（规范 9），避免：
- `IN` 列表过长导致的"丢失"问题
- 单次 SQL 过大被 `max_allowed_packet` 截断

### 4.2 按机构分段查询大表（已实现）

`query_shelf_label_data` 在指定 `org_ids` 时按每个机构单独查询，控制单次结果集，便于并行化与失败重试。

### 4.3 货架数据内存去重（prefer_second 模式）

`_dedupe_prefer_second` 按 `(org_id, shelf_label, order_number, 日期)` 分组，`spider_order DESC` 保留首条：
- 优势：单次取两次采集数据，去重逻辑集中，结果完整。
- 风险：当单日单机构数据量极大时内存占用高，必要时可改为"先查第二次，缺失键再回查第一次"的两阶段策略（见 §7）。

---

## 5. 缓存机制应用

### 5.1 货架体系表缓存（已实现）

`_load_shelf_label_source` 使用 `functools.lru_cache(maxsize=32)`：
- 货架体系表为配置型小表，同一 `target_date` 的日期过滤结果在一次任务内不变。
- 缓存命中后零 DB 开销，适合多次关联场景。

### 5.2 字典与字段值映射缓存

`sale_status_std` / `spider_order` 的中文转义通过 `field_value_maps.apply_local_value_map` 在内存映射，无 DB 查询，天然高效。

### 5.3 应用层缓存建议

- **机构→货架标签映射**：可缓存"机构当日有效的货架标签集合"，避免每次全量扫描 `shelf_label`。
- **子产品基本信息**：跨库关联 `lh_dc_wealth_sub_product` 时，对高频 `sub_id` 可加进程内 LRU 缓存（注意失效策略）。

---

## 6. 实施效果评估

| 优化项 | 预期效果 | 验证方式 |
|--------|----------|----------|
| 条件下推 + 区间替代 `DATE()` | 全表扫描 → 索引范围扫描，耗时降 1~2 个数量级 | `EXPLAIN` 看 `type=range`、`rows` 大幅下降 |
| 复合索引 `(valid, org_id, data_capture_time)` | 走覆盖索引，回表消除 | `EXPLAIN` 看 `Extra=Using index` |
| 按月 RANGE 分区 | 单日查询仅扫 1 个分区，IO 降 90%+ | `EXPLAIN PARTITIONS` 看分区裁剪 |
| 分段批量查询 | 避免 IN 丢失与单次大结果集 | 日志确认批量数与每批行数 |
| 货架体系表 LRU 缓存 | 重复关联 0 DB 开销 | 第二次调用日志无 SQL 输出 |
| `prefer_second` 内存去重 | 一次查询拿到完整结果，逻辑集中 | 结果行数 ≤ 单次采集行数 |

---

## 7. 潜在风险与应对

| 风险 | 影响 | 应对措施 |
|------|------|----------|
| `DATE(data_capture_time)` 导致索引失效 | 查询退化为全表扫描，耗时剧增 | 切换为 `>= 当日0点 AND < 次日0点` 区间写法；以 `EXPLAIN` 验证 |
| 分区键与主键冲突 | 分区创建失败 | 调整主键为 `(id, data_capture_time)` 联合主键（需评估业务影响） |
| 大量索引拖慢写入 | 采集任务 INSERT/UPDATE 变慢 | 索引数控制在 6 个以内；写入高峰期暂停非关键索引维护 |
| `prefer_second` 内存去重 OOM | 单日数据量极大时内存溢出 | 改两阶段策略：①查第二次；②对缺失业务键回查第一次 |
| 跨库关联网络往返 | `sub_id` 关联基础库耗时 | 控制 `sub_id` 批量大小（500）；必要时在应用层缓存子产品信息 |
| `shelf_label_source` 日期格式不一致 | `start_time/end_time` 为 `varchar(10)`，格式不统一导致过滤错漏 | 统一为 `YYYY-MM-DD`；若存在 `YYYYMMDD` 需在查询前归一化 |
| LIMIT 上限截断真实数据 | 超过 20 万行的日期被截断，结果不完整 | 日志告警；按机构拆分查询以突破单次上限 |
| 分区维护遗漏 | 数据落入 `pmax`，无法裁剪 | 建立月度定时任务提前创建下月分区并告警 |

---

## 8. 落地建议（优先级排序）

1. **P0 立即执行**：将 `query_shelf_label_data` 中的 `DATE(data_capture_time) = '{date}'` 替换为区间写法，并以 `EXPLAIN` 验证执行计划。
2. **P0 立即执行**：确认 `lh_dc_wealth_app_shelf_label_data` 是否已存在 `(valid, org_id, data_capture_time)` 或等价索引；缺失则提 DBA 创建。
3. **P1 短期**：评估并落地按月 RANGE 分区（需先处理主键）。
4. **P1 短期**：对 `lh_dc_wealth_app_daily_product_data` 补建 `(capture_date, app_product_id)` 复合索引。
5. **P2 中期**：`prefer_second` 改为两阶段查询策略，降低内存峰值。
6. **P2 中期**：应用层缓存机构→货架标签映射与高频子产品信息。

---

## 9. 验证 SQL 速查

```sql
-- 9.1 查看执行计划（确认走索引）
EXPLAIN
SELECT org_id, shelf_label, order_number, product_code, spider_order, data_capture_time
FROM lh_dc_wealth_app_shelf_label_data
WHERE valid = 1
  AND data_capture_time >= '2026-07-20 00:00:00'
  AND data_capture_time <  '2026-07-21 00:00:00'
  AND org_id = 491;

-- 9.2 查看分区裁剪
EXPLAIN PARTITIONS
SELECT count(*) FROM lh_dc_wealth_app_shelf_label_data
WHERE data_capture_time >= '2026-07-20 00:00:00'
  AND data_capture_time <  '2026-07-21 00:00:00';

-- 9.3 单日数据量预估（决定是否分段）
SELECT org_id, spider_order, count(*) AS cnt
FROM lh_dc_wealth_app_shelf_label_data
WHERE valid = 1
  AND data_capture_time >= '2026-07-20 00:00:00'
  AND data_capture_time <  '2026-07-21 00:00:00'
GROUP BY org_id, spider_order
ORDER BY cnt DESC;
```
