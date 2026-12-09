# MySQL_主档案 - 历史变更记录

> **本文件由主文档自动分离**
> **主文档**：[MySQL_主档案.md](MySQL_主档案.md)
> **分离时间**：2026-07-26
> **目的**：保留历史变更记录，避免主文档臃肿

---

## 第 1 部分：📝 修订历史

> 原文档位置：第 292 - 319 行

## 📝 修订历史

### v1.8（2026-09-28）-- 当前最新版本

**H1 物理库口径收口**：

- 删除「数据优先落在 `lh_dc_wealth_investment`；不在其中的（如指标计算类）再使用 `calculation_metric`」表述——业务取数一律使用连接 key `lh_dc_wealth_investment`（含指标计算等全部业务域），`calculation_metric` 仅为计算产物副本库（127 张同名副本），**不作为业务取数连接 key**。
- 同步更新「业务库逻辑划分说明」§结论性说明与「v1.0 连接 key 更正」段；头部版本 v1.7→v1.8、最后更新 2026-09-28。
- **依据来源**：用户 2026-09-28 H1 裁定；2026-09-28 连库实核（`calculation_metric`=127、`lh_dc_wealth_investment`=985+14）。

### v1.7（2026-09-23）-- 历史版本

**连库实核更新：物理表数校正**：

- 物理表数按 2026-09-23 连库实核更新：`lh_dc_wealth_investment` 1043→**999**（BASE 985 + VIEW 14）、`apidata2` 792→**751**（BASE 747 + VIEW 4）；`calculation_metric`=127 不变。
- 「真实连接 key」注中实例可见 schema 表数同步；「物理落点」注中 `lh_dc_wealth_investment`/`apidata2` 表数同步（原 `lh_dc_wealth_*`/`lh_cal_wealth_*` 拆分为 BASE+VIEW 口径）。
- 头部版本 v1.6→v1.7、最后更新 2026-09-23。
- **依据来源**：2026-09-23 连库实核（`information_schema.tables`）；引用 CHG-20260923-002。

### v1.6（2026-09-10）-- 历史版本

**连库实核更正：连接 key 与业务逻辑库分层（P1-4b 用户裁决后执行）**：

- **概览表重构**：原「数据库概览」表把 `lh_dc_wealth_evaluation` / `_deepstat` / `_special` / `_file` / `_app` / `_other`（及各 `_IP` 变体）列为 Param_Data 真实连接 key，实核为**不存在**。现拆为两层：①「真实连接 key（10 个，2026-09-10 连库实核）」＝ `apidata2`/`apidata2_IP`/`lh_dc_wealth_investment`/`lh_dc_wealth_investment_IP`/`calculation_metric`/`calculation_metric_IP`/`spider`/`spider_IP`/`lxzp_fund_spider`/`trust`；②「8 个业务逻辑库（业务域划分，非连接 key）」。
- **「完整连接配置」代码块**：删除 6 个不存在的 key 块，补 `spider` 块，`trust` 的 `db` 按实况由 `trust` 修正为 `spider`，并加"仅 10 个真实 key"说明。
- **作废原「⚠️ v1.1 新增数据库配置说明」**：该节称 6 个业务库连接已补入 Param_Data 共 12 个 key，与实况不符，改为「已废止」更正说明（原表述见本文件上游 v1.1/v1.2 条目）。
- **「数据库与字典对应关系」表**：首列由"连接 key"改为"业务逻辑库"；md 补录状态由"当前登记 214、尚缺 15 张待补录"改为"**已补录至 230 张**（含 1 张外发版未收录表）"；辅助库注补 `spider`。
- **「Python 连接示例」**：`sys.path.append(r'E:\AI\knowledge')` 改为 `importlib.util + kb_path` 统一引导。
- **其他**：`Param_Data.py` 连接 key 数表述由"11 个"修正为"10 个"；头部版本 v1.5→v1.6、最后更新 2026-09-10。
- **依据来源**：2026-09-10 连库实核（`Param_Data.DataBaseParam` 键清单 + `information_schema.schemata`）；用户裁决「P1-4 全部修改」。

### v1.5（2026-09-07）-- 历史版本

**对应关系表分库分布对齐 229 权威口径**：

- "数据库与字典对应关系"章节分库分布对齐 [MySQL_表清单.md](MySQL_表清单.md) 229 权威口径（2026-08-26 外发版 7 库分组：基础 62 / 指标计算 71 / 评价 27 / 深度统计 32 / 特色 5 / 基础文件 23 / APP 9，合计 229；"其他"降为 md 归档视图、外发版无独立分组；md 字典当前登记 214、尚缺 15 张待补录）
- 外发版字典日期口径同步更新（20260521 → 20260826）
- 头部版本 v1.5、最后更新 2026-09-07

### v1.4（2026-08-18）-- 历史版本

**凭据安全整改（账号/密码不再明文存储）**：

- 删除"账号信息"表中全部明文账号/密码，改为"环境变量 → 覆盖库 key"映射表
- "完整连接配置"代码块账号/密码改为 `os.getenv(...)` 环境变量引用，并注明真实实现以 `scripts/Param_Data.py` 为准
- Python 连接示例（pymysql / SQLAlchemy）改为从环境变量读取账号密码
- "网络与权限"、"v1.1 新增数据库配置说明"中的明文账号/密码同步清除
- 配套：`知识库移植部署指南.md` 同步更新（2.1/2.2 节），清除残留明文账号、示例与真实实现对齐
- 新增工具 `tools/设置本机身份.bat`（双击运行，引导写入 .pc_name，供中电脑等新电脑使用）

### v1.3（2026-08-18）-- 历史版本

**连接方式升级为多机器自动路由**：

- `scripts/Param_Data.py` 新增机器身份识别（读知识库根目录 `.pc_name`，回退系统主机名）+ `MACHINE_MODE_MAP` 映射表
- 连接模式解析优先级：环境变量 `DB_CONNECT_MODE` > 机器身份映射 > 默认常量（OPENVPN）
- 三端路由规则：世轩的电脑 → IP（白名单直连，无需 VPN）；中电脑 / 服务器 → OPENVPN
- 新增电脑接入：`python tools/setup_connection.py --init` 引导写入 `.pc_name`（已 gitignore，不同步冲突）
- `tools/setup_connection.py` 升级 v2.0：`--show` 显示机器身份与生效模式；新增 `--init`
- 配套历史副本 `scripts/index_calculate/Param_Data.py` 同步支持自动路由（复用主模块 `_pick_host`）
- 新增"🤖 多机器自动路由"章节（v1.3）

### v1.2（2026-07-22）-- 历史版本

**6 个新增库连接配置落地 Param_Data.py**：

- v1.1 推断的 6 个库（评价/深度统计/特色/基础文件/APP/其他）连接配置已补充到 `Param_Data.py` 中（共 12 个 key：6 个 OPENVPN 版 + 6 个 _IP 版）
- AI 生成代码连接这些库时不再会报 KeyError

### v1.1（2026-07-20）-- 历史版本

**补充 6 个数据库连接配置**：

| 连接 key | 字典数据库名 | 表数量 | 用途 |
|---------|------------|--------|------|
| `lh_dc_wealth_evaluation` | 评价数据库 | 27 | 理财产品评价（综合/收益/风险评价、排名、同类平均值/中位数） |
| `lh_dc_wealth_deepstat` | 深度统计数据库 | 18 | 理财产品按机构/维度的统计聚合（收益率、波动率、夏普、卡玛等） |
| `lh_dc_wealth_special` | 特色数据库 | 5 | 创新案例、产品标签、智评指数等特色维度数据 |
| `lh_dc_wealth_file` | 基础文件数据库 | 23 | 机构信息、机构财务、投资经理、产品策略、附件等 |
| `lh_dc_wealth_app` | APP数据库 | 7 | 各销售银行 APP 渠道展示数据、货架数据、现金宝组合 |
| `lh_dc_wealth_other` | 其他 | 3 | 按年份分表的历史净值、测算规模数据（2019~2027） |

**变更内容**：
- 数据库概览表追加 12 行（6 库 × OPENVPN/_IP 变体）
- 账号信息表追加 6 行
- Python 连接配置追加 6 个 dict 条目
- 新增"数据库与字典对应关系"章节（8 库 210 表映射）
- 新增"v1.1 新增数据库配置说明"（推断依据 + 待确认事项）

### v1.0（2026-06-26）-- 历史版本

- 初始版本：基于 Param_Data.py 真实配置，列出 apidata2 / lh_dc_wealth_investment / calculation_metric / spider / lxzp_fund_spider / trust 6 个库

---

---

## 汇总信息

- **分离章节数**：1
- **总行数**：28
- **分离时间**：2026-07-26

## 章节列表

1. **📝 修订历史** (第 292-319 行)