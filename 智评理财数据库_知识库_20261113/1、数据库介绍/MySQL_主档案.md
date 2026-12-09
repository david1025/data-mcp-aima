# MySQL 数据库主档案

> **版本**：v1.8
> **创建日期**：2026-06-26
> **最后更新**：2026-09-28（**H1 物理库口径收口**：删除「指标计算类再使用 `calculation_metric`」表述——业务取数一律使用连接 key `lh_dc_wealth_investment`（含指标计算），`calculation_metric` 仅为计算产物副本库；2026-09-28 用户裁定。此前 v1.7 2026-09-23：连库实核更新物理表数 1043→999、792→751）
> 联合智评所有数据库的连接信息（基于 Param_Data.py 真实配置）

---

## 📊 数据库概览

### 一、真实连接 key（`scripts/Param_Data.py::DataBaseParam`，共 10 个，2026-09-10 连库实核）

| key | 用途 | 主机 | 端口 | 字符集 |
|-----|------|------|------|--------|
| `apidata2` | 录入库（OPENVPN） | pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com | 3306 | utf8mb4 |
| `apidata2_IP` | 录入库（指定IP） | opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com | 3306 | utf8mb4 |
| **`lh_dc_wealth_investment`** | **基础库/主库（OPENVPN）** | pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com | 3306 | utf8mb4 |
| `lh_dc_wealth_investment_IP` | 基础库/主库（指定IP） | opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com | 3306 | utf8mb4 |
| `calculation_metric` | 计算库（OPENVPN） | pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com | 3306 | utf8mb4 |
| `calculation_metric_IP` | 计算库（指定IP） | opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com | 3306 | utf8mb4 |
| `spider` | 理财爬虫库（OPENVPN） | pc-2ze9375ur74et9117.rwlb.rds.aliyuncs.com | 3306 | utf8mb4 |
| `spider_IP` | 理财爬虫库（指定IP） | lxzp666.rwlb.rds.aliyuncs.com | 3306 | utf8mb4 |
| `lxzp_fund_spider` | 基金爬虫库（联合云VPN） | 103.110.132.175 | 23306 | utf8mb4 |
| `trust` | 联合云信托库（无需VPN） | 103.110.132.175 | 23306 | utf8mb4 |

> ⚠️ **2026-09-10 连库实核修正**：本表此前误将 `lh_dc_wealth_evaluation` / `_deepstat` / `_special` / `_file` / `_app` / `_other`（及各 `_IP` 变体）列为 Param_Data 的**真实连接 key**。
> 实测 `Param_Data.DataBaseParam` 仅含上表 10 个 key，且 `information_schema.schemata` 中不存在上述 schema（2026-09-23 实例可见 schema：`lh_dc_wealth_investment`(999 表)、`apidata2`(751)、`calculation_metric`(127)、`lxzp_wm_disclosure_db`(12)、`social_entity_database`(7)）。
> 该 6 个名称实为**业务逻辑库**划分（见下节），**不得**作为 `CMyDb(dbname=...)` 的连接 key 使用。

### 二、8 个业务逻辑库（业务域划分，非独立连接 key）

| 业务逻辑库 | 字典文件 | 业务内容 |
|-----------|---------|---------|
| 基础数据库 | [基础数据库_字典.md](数据库字典/基础数据库_字典.md) | 产品/子产品/业绩/底层资产/费率/机构/字典等核心基础数据 |
| 指标计算数据库 | [指标计算数据库_字典.md](数据库字典/指标计算数据库_字典.md) | 收益率/风险类指标计算表（年份分表） |
| 深度统计数据库 | [深度统计数据库_字典.md](数据库字典/深度统计数据库_字典.md) | 按机构/维度的统计聚合表 + 月度产品统计表 |
| 评价数据库 | [评价数据库_字典.md](数据库字典/评价数据库_字典.md) | 综合评价/收益/风险评价、排名、同类均值 |
| 基础文件数据库 | [基础文件数据库_字典.md](数据库字典/基础文件数据库_字典.md) | 机构财务报表、合同/附件等文件类数据 |
| APP数据库 | [APP数据库_字典.md](数据库字典/APP数据库_字典.md) | 手机银行 APP 渠道产品/货架/现金宝数据 |
| 特色数据库 | [特色数据库_字典.md](数据库字典/特色数据库_字典.md) | 创新案例、产品标签、智评指数 |
| 其他 | [其他_字典.md](数据库字典/其他_字典.md) | 母/子产品测算规模、历史净值等年份分表（外发版归入基础数据库，净差为 0） |

> **物理落点（2026-09-10 抽样实核）**：上述 8 个业务逻辑库的字典表**均位于 schema `lh_dc_wealth_investment`**（该 schema 共 999 张物理表，其中 BASE 985 + VIEW 14）；部分指标计算/评价表在计算产物库 `calculation_metric`（127 张）中存在同名副本。`apidata2`（751 张，BASE 747 + VIEW 4）为**录入库**（数据采集层），不在 8 个业务字典库之列。
> 连接一律使用第一节的真实 key；业务逻辑库名仅用于文档目录与业务域说明。

---

## 🔐 账号信息

> **v1.4 安全整改**：账号与密码**不再明文存储于文档**，统一从**系统环境变量**读取（由 `scripts/Param_Data.py` 实现，见下方映射表）。
> 各端需在系统环境变量中配置以下变量（Windows `setx` / 服务器 `export`），未配置时相关数据库连接不可用（代码会给出提醒，不会中断导入）。

| 环境变量 | 用途 | 覆盖的库 key |
|---|---|---|
| `LH_DC_WEALTH_INVESTMENT_ACCOUNT` | 理财库共用账号 | `apidata2` / `lh_dc_wealth_investment` / `calculation_metric` / `lh_dc_wealth_evaluation` / `lh_dc_wealth_deepstat` / `lh_dc_wealth_special` / `lh_dc_wealth_file` / `lh_dc_wealth_app` / `lh_dc_wealth_other` |
| `LH_DC_WEALTH_INVESTMENT_PASSWORD` | 理财库共用密码 | 同上 |
| `LH_DC_TRUST_ACCOUNT` | 联合云（基金/信托）账号 | `lxzp_fund_spider` / `trust` |
| `LH_DC_TRUST_PASSWORD` | 联合云（基金/信托）密码 | 同上 |

> ⚠️ 请勿将真实账号/密码写回本档案或其他知识库文档；各端环境变量按 [知识库移植部署指南.md](../知识库移植部署指南.md) §2.2 配置。

---

## 🔌 完整连接配置

```python
# 完整连接配置示意（真实实现以 scripts/Param_Data.py 为准）
# 账号/密码从系统环境变量读取：
#   LH_DC_WEALTH_INVESTMENT_ACCOUNT / LH_DC_WEALTH_INVESTMENT_PASSWORD（理财库共用）
#   LH_DC_TRUST_ACCOUNT / LH_DC_TRUST_PASSWORD（联合云基金/信托库）
# host 由 _pick_host 按连接模式（OPENVPN / IP）自动选择，无需手动修改
import os

DataBaseParam = {
    'apidata2': {
        "host": _pick_host("pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com", "opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com"),
        "user": os.getenv('LH_DC_WEALTH_INVESTMENT_ACCOUNT'),
        "passwd": os.getenv('LH_DC_WEALTH_INVESTMENT_PASSWORD'),
        "db": "apidata2",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'lh_dc_wealth_investment': {
        "host": _pick_host("pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com", "opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com"),
        "user": os.getenv('LH_DC_WEALTH_INVESTMENT_ACCOUNT'),
        "passwd": os.getenv('LH_DC_WEALTH_INVESTMENT_PASSWORD'),
        "db": "lh_dc_wealth_investment",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'calculation_metric': {
        "host": _pick_host("pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com", "opc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com"),
        "user": os.getenv('LH_DC_WEALTH_INVESTMENT_ACCOUNT'),
        "passwd": os.getenv('LH_DC_WEALTH_INVESTMENT_PASSWORD'),
        "db": "calculation_metric",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'spider': {
        "host": _pick_host("pc-2ze9375ur74et9117.rwlb.rds.aliyuncs.com", "lxzp666.rwlb.rds.aliyuncs.com"),
        "user": os.getenv('LH_DC_WEALTH_INVESTMENT_ACCOUNT'),
        "passwd": os.getenv('LH_DC_WEALTH_INVESTMENT_PASSWORD'),
        "db": "spider",
        "port": 3306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'lxzp_fund_spider': {
        "host": "103.110.132.175",
        "user": os.getenv('LH_DC_TRUST_ACCOUNT'),
        "passwd": os.getenv('LH_DC_TRUST_PASSWORD'),
        "db": "lxzp_fund_spider",
        "port": 23306,
        "charset": "utf8mb4",
        'use_unicode': True
    },
    'trust': {
        "host": "103.110.132.175",
        "user": os.getenv('LH_DC_TRUST_ACCOUNT'),
        "passwd": os.getenv('LH_DC_TRUST_PASSWORD'),
        "db": "spider",
        "port": 23306,
        "charset": "utf8mb4",
        'use_unicode': True
    }
}
```

> 说明：上表为**全部 10 个真实连接 key**（含 `_IP` 变体）。`lh_dc_wealth_evaluation` / `_deepstat` / `_special` / `_file` / `_app` / `_other` 等名称**不是** Param_Data 的连接 key（详见「📊 数据库概览」第一节实核修正），仅为业务逻辑库划分。

---

## 🌐 网络与权限

| 项目 | 状态 |
|------|------|
| **主机类型** | 阿里云 RDS（部分）+ 联合云服务器（部分） |
| **连接方式** | OPENVPN / 指定IP / 联合云VPN |
| **账号权限** | 理财库账号：读写（环境变量 `LH_DC_WEALTH_INVESTMENT_ACCOUNT`）；联合云账号：只读（环境变量 `LH_DC_TRUST_ACCOUNT`） |
| **是否需要 VPN** | 大部分需要 OPENVPN 或联合云VPN |
| **常见使用场景** | 基础库用于数据查询，计算库用于指标计算 |

---

## 📦 Python 连接示例

### 方式1：使用 mydb_module（推荐）

```python
# 统一引导（推荐）：以 scripts/ 为唯一代码目录，不手写 sys.path 注入（详见 scripts/README.md §统一引导规范）
import importlib.util
import sys
import os

_kb_path_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts', 'kb_path.py')
_spec = importlib.util.spec_from_file_location('kb_path', _kb_path_file)
_kb_path = importlib.util.module_from_spec(_spec)
sys.modules.setdefault('kb_path', _kb_path)
_spec.loader.exec_module(_kb_path)

import mydb_module as mm
import my_log

# 初始化日志
logger = my_log.MyLogger(name='数据导出')

# 连接基础库
db = mm.CMyDb(dbname='lh_dc_wealth_investment')

# 读取数据
df = mm.Get_DataBase_Data(
    database=db,
    sql="SELECT * FROM lh_dc_wealth_product LIMIT 100",
    name='母产品信息',
    use_log=logger
)
```

### 方式2：直接使用 pymysql

```python
import os
import pymysql

conn = pymysql.connect(
    host='pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com',
    port=3306,
    user=os.environ['LH_DC_WEALTH_INVESTMENT_ACCOUNT'],
    password=os.environ['LH_DC_WEALTH_INVESTMENT_PASSWORD'],
    database='lh_dc_wealth_investment',
    charset='utf8mb4'
)

df = pd.read_sql("SELECT * FROM lh_dc_wealth_product LIMIT 100", conn)
```

### 方式3：使用 SQLAlchemy

```python
import os
from sqlalchemy import create_engine

engine = create_engine(
    f"mysql+pymysql://{os.environ['LH_DC_WEALTH_INVESTMENT_ACCOUNT']}:"
    f"{os.environ['LH_DC_WEALTH_INVESTMENT_PASSWORD']}@"
    f"pc-2zewlxa1xkof5b31v.rwlb.rds.aliyuncs.com:3306/lh_dc_wealth_investment?charset=utf8mb4"
)

df = pd.read_sql("SELECT * FROM lh_dc_wealth_product LIMIT 100", engine)
```

---

## 🔧 数据库环境对比

| 环境 | 用途 | 推荐 |
|------|------|------|
| **OPENVPN** | 远程办公，连接 RDS | 服务器 / 中电脑 |
| **指定IP** | 内网访问 RDS | 世轩电脑（白名单直连，无需 VPN） |
| **联合云VPN** | 访问联合云服务器 | 基金/信托数据 |

> **v1.3（2026-08-18）**：连接方式已升级为**多机器自动路由**（见下节），各端无需手动切换。

---

## 🤖 多机器自动路由（连接方式按机器身份自动识别）

> 目标：**知识库代码三端 git 同步同一份**，各台电脑连接数据库时自动使用自己的连接方式，无需任何手动设置。

### 机制

```
连接模式解析优先级（scripts/Param_Data.py::_resolve_connect_mode）
  ① 环境变量 DB_CONNECT_MODE      （临时覆盖，适合单次调试）
  ② 机器身份映射 MACHINE_MODE_MAP （按 .pc_name 自动识别当前机器）★ 核心
  ③ 默认常量 _DB_CONNECT_MODE     （未识别机器兜底 = OPENVPN）
```

- 每台电脑在**知识库根目录**维护 `.pc_name` 文件（内容 = 机器身份，如"世轩的电脑"）。
- `.pc_name` 已在 `.gitignore` 中排除，**不随 git 同步冲突**，各端各自维护。
- 读不到 `.pc_name` 时回退系统主机名匹配映射。

### 当前三端路由规则（MACHINE_MODE_MAP）

| 机器（.pc_name） | 连接模式 | 说明 |
|---|---|---|
| `世轩的电脑` | **IP** | 公网白名单直连（opc-xxx），无需 VPN |
| `中电脑` | **OPENVPN** | 走 VPN（该电脑 .pc_name 请写为"中电脑"） |
| `服务器` | **OPENVPN** | 走 VPN（服务器知识库根目录 .pc_name 请写为"服务器"） |
| （未识别） | OPENVPN（兜底） | 新电脑默认 VPN，直接可用 |

### 新增电脑接入步骤（一次即可）

1. 拉取/同步知识库（`sync_kb.ps1 -Pull`）。
2. 运行 `python tools/setup_connection.py --init`，按提示输入本机身份（或手动在知识库根目录创建 `.pc_name`，内容与 `MACHINE_MODE_MAP` 的 key 一致）。
3. 若该身份不在映射表中：在 `scripts/Param_Data.py` 的 `MACHINE_MODE_MAP` 加一行（如 `'新电脑': 'OPENVPN'`），提交后随 git 同步到所有端。

### 常用命令

```powershell
# 查看当前机器身份与生效连接模式
python tools/setup_connection.py --show
# 新电脑初始化本机身份（引导写入 .pc_name）
python tools/setup_connection.py --init
```

> 说明：`*_IP` 后缀的 key（如 `lh_dc_wealth_investment_IP`）保留兼容旧代码；host 已由连接模式统一决定，`CMyDb('数据库名')` 调用无需任何改动。
> 配套历史副本 `scripts/index_calculate/Param_Data.py` 已同步支持自动路由（复用主模块 `_pick_host`）。

---

## 📚 数据库与字典对应关系

> 8 个**业务逻辑库**与字典文件的对应关系（参考 [数据库字典/README_字典总索引.md](数据库字典/README_字典总索引.md)）。
> ⚠️ 下表首列为**业务逻辑库名**，**不是** `Param_Data` 连接 key（连接 key 见「📊 数据库概览」第一节）。

| 业务逻辑库 | 字典数据库名 | 表数量（外发版权威口径） | 字典文件 |
|---------|------------|--------|---------|
| 基础数据库 | 基础数据库 | 62 | [基础数据库_字典.md](数据库字典/基础数据库_字典.md) |
| 指标计算数据库 | 指标计算数据库 | 71 | [指标计算数据库_字典.md](数据库字典/指标计算数据库_字典.md) |
| 评价数据库 | 评价数据库 | 27 | [评价数据库_字典.md](数据库字典/评价数据库_字典.md) |
| 深度统计数据库 | 深度统计数据库 | 32 | [深度统计数据库_字典.md](数据库字典/深度统计数据库_字典.md) |
| 特色数据库 | 特色数据库 | 5 | [特色数据库_字典.md](数据库字典/特色数据库_字典.md) |
| 基础文件数据库 | 基础文件数据库 | 23 | [基础文件数据库_字典.md](数据库字典/基础文件数据库_字典.md) |
| APP数据库 | APP数据库 | 9 | [APP数据库_字典.md](数据库字典/APP数据库_字典.md) |
| 其他 | 其他（md 归档视图） | 0（外发版无独立分组；md 已登记 4 张：3 张年份分表外发版归基础库、1 张 `net_worth_history_cash` 外发版未收录） | [其他_字典.md](数据库字典/其他_字典.md) |
| **合计** | | **229**（2026-08-26 外发版字典校准，权威清单见 [MySQL_表清单.md](MySQL_表清单.md)）；**md 8 库字典已补录至 230 张**（含上述 1 张外发版未收录表） | |

> 注：`apidata2`（录入库）、`spider`（理财爬虫库）、`lxzp_fund_spider`（基金爬虫库）、`trust`（联合云信托库）为辅助数据库，不在 8 个业务字典库范围内。

---

## ⚠️ 已废止：原「v1.1 新增数据库配置说明」

> **2026-09-10 连库实核更正**：本节原结论（称 6 个 `lh_dc_wealth_*` 业务库为独立数据库、其连接配置已补入 `Param_Data.py` 共 12 个 key）**与实况不符，已废止**。
> - 实测 `Param_Data.DataBaseParam` 仅 **10 个 key**（见「📊 数据库概览」第一节），**不存在** `lh_dc_wealth_evaluation` / `_deepstat` / `_special` / `_file` / `_app` / `_other` 及其 `_IP` 变体；
> - 该 6 个名称是**业务逻辑库**划分（同属物理 schema `lh_dc_wealth_investment`），不存在独立 `CREATE DATABASE`，因此也无需连接 key；
> - AI 生成代码连接数据时，一律使用「数据库概览」第一节的 10 个真实 key（**业务取数一律 `lh_dc_wealth_investment`（含指标计算）**；`calculation_metric` 仅为计算产物副本库）；使用不存在的 key 会触发 `KeyError`，属文档误导而非参数缺失。
> 原始表述保留于 [MySQL_主档案_历史变更.md](MySQL_主档案_历史变更.md) 供追溯。

---

## 📌 业务库逻辑划分说明（业务常识，避免反复提问）

> **结论性说明（2026-08-11 业务负责人确认）**：本知识库登记的 8 个数据库（投资/评价/指标计算/深度统计/特色/基础文件/APP/其他），**在物理层面均归属于 `lh_dc_wealth_investment` 同一 RDS 实例下的同一物理库**，是业务层面对"产品/机构/费率/评价/指标/统计"等业务域的逻辑划分，而非 MySQL 层面的物理分库。**业务取数一律使用连接 key `lh_dc_wealth_investment`（含指标计算等全部业务域）；`calculation_metric` 仅为计算产物副本库（127 张同名副本），不作为业务取数连接 key（2026-09-28 用户裁定 H1）。**

### 业务含义
- 8 份"数据库字典"对应 8 个业务域的逻辑表集合（外发版 IT 表-20260826），表结构与字段含义以字典为准；
- 同一物理表在 8 个字典中的角色/归类按业务维度划分，跨字典引用（例如基础库 + 指标库 JOIN）实际上是同一物理库内的不同逻辑表；
- 因此 SQL 编写无需 `database_name.table_name` 跨库语法，直接按字典表名查询即可。

### 工程影响
- **不要把"229 张 MySQL 表 = 8 库相加"误读为"物理层存在 8 个独立库"**：`information_schema.tables` 实测当前账号可见库通常仅返回 `lh_dc_wealth_investment` 等 1~3 个物理库（账号权限所限），不代表 8 库不存在；
- **不要尝试去 MySQL 层面"创建"或"配置"评价/指标等业务库**：这些业务域的扩展仍走同一物理库的新增表或新增字典条目，由 DBA 在 `lh_dc_wealth_investment` 物理库内维护；
- `Param_Data.py` 中共 **10 个连接 key**（理财库 8 个：`apidata2`/`apidata2_IP`/`lh_dc_wealth_investment`/`lh_dc_wealth_investment_IP`/`calculation_metric`/`calculation_metric_IP`/`spider`/`spider_IP`；联合云 2 个：`lxzp_fund_spider`/`trust`），是为了满足"按业务库路由 + 跨网接入"两类使用场景，业务建模上仍视为同一库。

### 复盘记录
本说明纳入本节是源于 2026-08-11 知识库审计：自动化核对脚本对 8 个业务库逐一 `SELECT COUNT(*) FROM information_schema.tables`，仅 3 个返回非零（`apidata2`、`calculation_metric`、`lh_dc_wealth_investment`），其余 5 个业务库返回 0，初步判断为"业务数据库不存在"。经业务负责人确认：6 个 `lh_dc_wealth_*` 业务库与 `lh_dc_wealth_investment` 同属一个物理库的业务逻辑划分，不存在独立的 `CREATE DATABASE`。该结论作为业务常识写入本主档案，并在 [1、数据库介绍/数据库介绍总览.md](数据库介绍总览.md) §MySQL 数据源总览开头给出速览。

---

## 🏷️ 标签

- #MySQL #主档案
- #Param_Data #连接配置


---

## 历史变更引用

> 本文档的历史变更记录已分离到独立文档：[MySQL_主档案_历史变更.md](MySQL_主档案_历史变更.md)
>
> 包含所有修订历史、版本历史、版本变更、修改记录等内容。
