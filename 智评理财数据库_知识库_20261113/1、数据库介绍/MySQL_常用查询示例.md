# MySQL 常用查询示例

> **版本**：v1.0
> **创建日期**：2026-06-26（知识库建档期）
> **最后更新**：2026-10-13（补齐版本头三元组；CHG-20261013-009）
> **填写说明**：记录业务方常问的查询，作为 AI 生成 SQL 的参考模板。

---

## 📊 客户相关查询

### Q1：查询2025年新增的客户数（按月统计）

```sql
SELECT 
  DATE_FORMAT(created_at, '%Y-%m') AS 月份,
  COUNT(*) AS 新增客户数
FROM customer
WHERE deleted = 0
  AND created_at BETWEEN '2025-01-01' AND '2025-12-31'
GROUP BY DATE_FORMAT(created_at, '%Y-%m')
ORDER BY 月份;
```

### Q2：查询某销售员负责的所有客户

```sql
SELECT 
  c.customer_code,
  c.name,
  c.phone,
  c.level,
  c.created_at
FROM customer c
INNER JOIN `user` u ON c.sales_id = u.id
WHERE c.deleted = 0
  AND u.name = '<销售员姓名>'
ORDER BY c.created_at DESC;
```

### Q3：查询最近30天未下单的活跃客户

```sql
SELECT 
  c.id,
  c.name,
  c.phone,
  MAX(o.created_at) AS 最后下单时间
FROM customer c
LEFT JOIN `order` o ON c.id = o.customer_id 
  AND o.created_at >= DATE_SUB(NOW(), INTERVAL 90 DAY)
WHERE c.deleted = 0
  AND c.status = 1
GROUP BY c.id
HAVING 最后下单时间 IS NULL OR 最后下单时间 < DATE_SUB(NOW(), INTERVAL 30 DAY);
```

---

## 📊 订单相关查询

### Q4：查询2025年每个月的销售总额

```sql
SELECT 
  DATE_FORMAT(created_at, '%Y-%m') AS 月份,
  COUNT(*) AS 订单数,
  SUM(total_amount) AS 订单总额,
  SUM(pay_amount) AS 实付总额
FROM `order`
WHERE created_at BETWEEN '2025-01-01' AND '2025-12-31'
  AND order_status NOT IN (5, 6)  -- 排除已取消和已退款
GROUP BY DATE_FORMAT(created_at, '%Y-%m')
ORDER BY 月份;
```

### Q5：查询销量TOP10的产品

```sql
SELECT 
  p.product_code,
  p.product_name,
  SUM(oi.quantity) AS 销售数量,
  SUM(oi.subtotal) AS 销售金额
FROM order_item oi
INNER JOIN product p ON oi.product_id = p.id
INNER JOIN `order` o ON oi.order_id = o.id
WHERE o.order_status IN (2, 3, 4)  -- 已支付/已发货/已完成
  AND o.created_at BETWEEN '2025-01-01' AND '2025-12-31'
GROUP BY p.id, p.product_code, p.product_name
ORDER BY 销售数量 DESC
LIMIT 10;
```

### Q6：查询所有未支付订单（超过24小时）

```sql
SELECT 
  order_no,
  customer_id,
  total_amount,
  created_at,
  TIMESTAMPDIFF(HOUR, created_at, NOW()) AS 超过小时数
FROM `order`
WHERE order_status = 1  -- 待支付
  AND pay_status = 0    -- 未支付
  AND created_at < DATE_SUB(NOW(), INTERVAL 24 HOUR)
ORDER BY created_at;
```

### Q7：查询客户最近一次订单

```sql
SELECT 
  c.name AS 客户,
  MAX(o.created_at) AS 最近下单时间,
  COUNT(o.id) AS 累计订单数,
  SUM(o.pay_amount) AS 累计消费
FROM customer c
LEFT JOIN `order` o ON c.id = o.customer_id
WHERE c.deleted = 0
GROUP BY c.id, c.name
ORDER BY 最近下单时间 DESC;
```

---

## 📊 财务报表查询

### Q8：查询2025年每月营收统计

```sql
SELECT 
  DATE_FORMAT(pay_time, '%Y-%m') AS 月份,
  COUNT(*) AS 支付笔数,
  SUM(amount) AS 支付总额
FROM payment
WHERE pay_time BETWEEN '2025-01-01' AND '2025-12-31'
  AND status = 1  -- 支付成功
GROUP BY DATE_FORMAT(pay_time, '%Y-%m')
ORDER BY 月份;
```

### Q9：查询退款情况

```sql
SELECT 
  DATE_FORMAT(created_at, '%Y-%m') AS 月份,
  COUNT(*) AS 退款笔数,
  SUM(refund_amount) AS 退款总额
FROM refund
WHERE created_at BETWEEN '2025-01-01' AND '2025-12-31'
  AND status = 1
GROUP BY DATE_FORMAT(created_at, '%Y-%m')
ORDER BY 月份;
```

---

## 📊 库存与产品查询

### Q10：查询库存不足的商品

```sql
SELECT 
  product_code,
  product_name,
  stock AS 当前库存,
  price AS 售价
FROM product
WHERE stock < 10  -- 阈值，可调整
  AND status = 1  -- 在售
ORDER BY stock ASC;
```

### Q11：查询滞销商品（90天无销售）

```sql
SELECT 
  p.id,
  p.product_name,
  p.stock,
  MAX(o.created_at) AS 最后销售时间
FROM product p
LEFT JOIN order_item oi ON p.id = oi.product_id
LEFT JOIN `order` o ON oi.order_id = o.id
WHERE p.status = 1
GROUP BY p.id, p.product_name, p.stock
HAVING 最后销售时间 IS NULL OR 最后销售时间 < DATE_SUB(NOW(), INTERVAL 90 DAY);
```

---

## 📊 复杂业务查询

### Q12：查询客户消费排行（VIP客户识别）

```sql
SELECT 
  c.id,
  c.name AS 客户,
  c.level,
  COUNT(o.id) AS 订单数,
  SUM(o.pay_amount) AS 累计消费,
  MAX(o.created_at) AS 最近消费
FROM customer c
INNER JOIN `order` o ON c.id = o.customer_id
WHERE c.deleted = 0
  AND o.pay_status IN (1, 2)  -- 已支付或部分退款
  AND o.created_at BETWEEN '2025-01-01' AND '2025-12-31'
GROUP BY c.id, c.name, c.level
HAVING 累计消费 >= 10000  -- VIP阈值
ORDER BY 累计消费 DESC
LIMIT 50;
```

### Q13：销售员业绩排行

```sql
SELECT 
  u.name AS 销售员,
  COUNT(DISTINCT c.id) AS 客户数,
  COUNT(DISTINCT o.id) AS 订单数,
  SUM(o.pay_amount) AS 销售额,
  AVG(o.pay_amount) AS 客单价
FROM `user` u
INNER JOIN customer c ON u.id = c.sales_id AND c.deleted = 0
LEFT JOIN `order` o ON c.id = o.customer_id 
  AND o.pay_status IN (1, 2)
  AND o.created_at BETWEEN '2025-01-01' AND '2025-12-31'
WHERE u.role = 'SALES'
GROUP BY u.id, u.name
ORDER BY 销售额 DESC;
```

### Q14：复购率分析

```sql
-- 计算2025年客户的复购率
SELECT 
  COUNT(DISTINCT t1.customer_id) AS 至少购买2次的客户数,
  (SELECT COUNT(DISTINCT customer_id) FROM `order` 
   WHERE pay_status IN (1,2) AND created_at BETWEEN '2025-01-01' AND '2025-12-31') AS 总付费客户数,
  ROUND(
    COUNT(DISTINCT t1.customer_id) * 100.0 / 
    (SELECT COUNT(DISTINCT customer_id) FROM `order` 
     WHERE pay_status IN (1,2) AND created_at BETWEEN '2025-01-01' AND '2025-12-31')
  , 2) AS 复购率百分比
FROM (
  SELECT customer_id
  FROM `order`
  WHERE pay_status IN (1, 2)
    AND created_at BETWEEN '2025-01-01' AND '2025-12-31'
  GROUP BY customer_id
  HAVING COUNT(*) >= 2
) t1;
```

---

## 🛠️ Python 调用示例

### 场景：执行上面的Q4并导出为CSV

```python
import pymysql
import pandas as pd

# 1. 连接数据库
conn = pymysql.connect(
    host='<host>',
    port=3306,
    user='<user>',
    password='<password>',
    database='<database>',
    charset='utf8mb4'
)

# 2. 执行查询（直接复制Q4的SQL）
sql = """
SELECT 
  DATE_FORMAT(created_at, '%Y-%m') AS 月份,
  COUNT(*) AS 订单数,
  SUM(total_amount) AS 订单总额,
  SUM(pay_amount) AS 实付总额
FROM `order`
WHERE created_at BETWEEN '2025-01-01' AND '2025-12-31'
  AND order_status NOT IN (5, 6)
GROUP BY DATE_FORMAT(created_at, '%Y-%m')
ORDER BY 月份;
"""

# 3. 用 pandas 读取
df = pd.read_sql(sql, conn)

# 4. 导出为 CSV（UTF-8 with BOM，Excel 打开不乱码）
df.to_csv('monthly_sales_2025.csv', index=False, encoding='utf-8-sig')

# 5. 关闭连接
conn.close()

print(f"导出完成！共 {len(df)} 行数据")
```

---

## 📝 补充说明

> 在此添加其他常用查询：

### Q15：`<查询场景描述>`
```sql
-- 在此粘贴 SQL
```

---

## 🏷️ 标签

- #MySQL #查询示例
- #SQL模板
