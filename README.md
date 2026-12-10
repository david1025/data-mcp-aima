# 理财数据 MCP

客户内网使用的理财数据服务。Agent 通过 MCP 检索已购买的数据字典，按数据集选择字段并做只读查询。净值、收益率仍保留原来的快捷工具。大结果以 CSV 或 Excel 下载。管理后台用来签发调用令牌、发布字典、查看字段覆盖和试跑报表。

设计说明见 [docs/technical-design.md](docs/technical-design.md)。

## 本地演示

MCP 自己的库和理财库是两个数据库、两个账号：

| 环境变量 | 库 | 账号 |
|---|---|---|
| `PLATFORM_DATABASE_URL` | MCP 控制面，保存令牌、字典、口径、审计 | 读写 |
| `BUSINESS_DATABASE_URL` | Doris 上的理财数据。库名写 `ods_lhzp`，这是原来的理财 MySQL | 只读，只授予 `SELECT` |

启动时如果两个连接指向同一个库，或理财账号带有插入、更新、删除、建表权限，进程会拒绝启动。授权示例见 `deploy/mysql/01-accounts.sql`。

本地 MCP 库用本机 MySQL 的 `wealth_mcp`。连接写在 `var/local.env`，这个文件不进入版本库。还没写 Doris 地址时，理财库继续用 sqlite 样本。

理财数据在 Doris 上，一个只读账号同时读四个库：

| 库 | 内容 |
|---|---|
| `ods_lhzp` | 原来的理财 MySQL，联合智评云数据，表名仍是 `lh_*` |
| `cdm` | 本次周报和看板新建的宽表 |
| `ods_apd` | 业务部门补录 |
| `ods_funds_test` | 资金系统 |

这样接：

1. 控制面仍用自己的库，不要和这四个 Doris 库共用账号。
2. 单独建一个只读账号，只授予这四个库的 `SELECT`。不要用 root。
3. 在 `var/local.env` 写成下面这样，然后重启服务。Doris 走 MySQL 协议，端口一般是 9030：

```sh
BUSINESS_DIALECT=doris
BUSINESS_DATABASES=cdm,ods_apd,ods_funds_test,ods_lhzp
BUSINESS_DATABASE_URL=mysql+pymysql://只读账号:密码@doris-fe:9030/ods_lhzp?charset=utf8mb4
```

示例账号见 `deploy/mysql/01-accounts.sql`。启动时会检查这个账号的 `SHOW GRANTS`，出现插入、更新、删除或建表权限就会拒绝启动。

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/python -m wealth_mcp.seed
.venv/bin/python -m wealth_mcp
```

管理员账号 `admin`，口令 `local-admin-password`。调用令牌写在 `var/dev-token.txt`，只生成这一次。

后台开发：

```sh
cd web && npm install && npm run dev
```

打开 `http://127.0.0.1:5173`。生产构建 `npm run build` 后，由 8080 端口直接托管 `web/dist`。

MCP 地址是 `http://127.0.0.1:8080/mcp`，请求头 `Authorization: Bearer <调用令牌>`。

## 测试

```sh
.venv/bin/pytest
```

最大回撤和产品评价默认关闭。回撤要在「业务口径」里确认公式后才对调用方可见。评价需要许可中的 `evaluation` 数据包，并在「业务口径」里把评价表绑定到评价机构、评价日、评价对象、等级和有效标志。同一评价日出现互相矛盾的等级时，该份额记为无法计算。

支持 MCP 的 Agent 可以读取名为 `wealth-report` 的 Prompt，内容与可下载的 Skill 相同。导出文件按后台「保留天数」清理，默认 7 天。

客户内网可以用 `compose.yaml` 启动平台库和服务。先设置 `BUSINESS_DATABASE_URL` 为理财库的只读账号，再执行 `docker compose up --build`。
