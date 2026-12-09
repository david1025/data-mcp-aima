# 服务器侧连智评理财数据库（2026-11-12 实测固化 · 主人 11-12 指令）

> **主人指令（2026-11-12）**：
> ① 现在能连上理财数据库即可；
> ② **服务器上只能用 openVPN 连接**（固定，不是二选一）；
> ③ 凡需要连智评理财数据库，**必须先读「智评理财数据库」知识库文档 + 用 `zhiping-data-export` 技能操作**。
>
> 适用：云服务器 / Linux 侧 agent 直连智评库取数。Windows 侧本机身份走 `IP` 模式，
> 与本文**不是同一套路径与解释器**，别混。

## 一句话结论

**能连、能取数。** 四道坎必须全过，缺一道就报一个完全不同的错。

## 硬约束：服务器 = OPENVPN（不可改）

**服务器身份（`VM-0-8-ubuntu`）只能用 `OPENVPN`，禁止用 `IP` 模式。**

```bash
# 已落盘（.db_connection.json，本机文件，不随 Git 传播）
python3 tools/setup_connection.py --mode OPENVPN
```

- 本机有 **tun0 VPN**（`192.168.150.70/32`，peer `192.168.150.69`）→ 走 `pc-*` 内网端点
- `opc-*` 公网端点（8.147.221.109）在这台机器上**不可达** → IP 模式本机用不了
- ⚠️ **命名坑（别被误导）**：`Param_Data._pick_host(vpn_host, ip_host)` 参数名与实现**相反** ——
  **OPENVPN 模式取第 1 个参数（`pc-*` 内网端点）**，IP 模式取 `opc-*` 公网端点。
  行为正确：**OPENVPN = 走 VPN 连内网端点**。
- 临时覆盖用环境变量 `DB_CONNECT_MODE=OPENVPN`；**不要**为了"试试看"改成 IP 模式。

## 四道坎与解法（按报错顺序）

| # | 症状 | 根因 | 解法 |
|---|------|------|------|
| 1 | `ConnectionConfigError: 请先选择数据库连接方式` | 机器身份 `VM-0-8-ubuntu` 不在 `MACHINE_MODE_MAP` | `python3 tools/setup_connection.py --mode OPENVPN`（已落盘）|
| 2 | `locale.Error: unsupported locale setting` | `mydb_module.py:77` 硬 `setlocale(LC_ALL,'zh_CN.UTF-8')` | `sudo locale-gen zh_CN.UTF-8` |
| 3 | `ModuleNotFoundError: No module named 'pymysql'` | Hermes venv 是 Python 3.14 且无科学计算栈 | **用 `/usr/bin/python3.10`**（pymysql 1.0.2 / pandas 2.3.3 / openpyxl 3.1.5 / numpy 2.2.6 全齐）|
| 4 | `[提醒] 环境变量 LH_DC_WEALTH_INVESTMENT_ACCOUNT 未设置` | 2026-09-14 安全整改：明文口令全仓清零，改读环境变量 | `~/.openclaw/secrets/zhiping_db.env`（**600**）+ 脚本层 source |

## 凭据（禁写回知识库）

```bash
# ~/.openclaw/secrets/zhiping_db.env  (chmod 600)
LH_DC_WEALTH_INVESTMENT_ACCOUNT=<账号>
LH_DC_WEALTH_INVESTMENT_PASSWORD=<密码>
# ⚠️ LH_DC_TRUST_ACCOUNT / LH_DC_TRUST_PASSWORD —— **故意留空**（主人 2026-11-12 决定
#    「基金和信托的先留空」）→ 信托库/基金库暂不可用，属**预期状态，不是漏配**。
#    因此每次导入 Param_Data.py 都会打印两行 [提醒] LH_DC_TRUST_* 未设置 —— **正常现象，无需修**。
#    需要时由主人提供后再补；不要自行猜测，也不要从旧代码/历史提交里翻明文口令。
```

**已配置范围**：`LH_DC_WEALTH_INVESTMENT_*` → 基础库 / 录入库 / 计算库 / 爬虫库（4 组）。其余组留空。
知识库 2026-09-14 审计已把**明文口令全仓清零**（含 `scripts/index_calculate/Param_Data.py`、
`8、指标计算/最新文档2026_1/Param_Data.py`）→ 密码只进 `~/.openclaw/secrets/`，**绝不写进 KB 任何位置**。

**注入方式（关键）**：`bash -c` **不读 `.bashrc`**、`.profile.d` 也**不被自动扫描**
→ **cron 脚本必须显式 source**：

```bash
#!/usr/bin/env bash
set -euo pipefail
if [ -f "$HOME/.openclaw/secrets/zhiping_db.env" ]; then set -a; . "$HOME/.openclaw/secrets/zhiping_db.env"; set +a; fi
cd <KB_ROOT>
exec /usr/bin/python3 todo/helpers/<script>.py
```

## 取数纪律（主人指令③，最高优先）

> **凡是需要连接智评理财数据库，都通过读取「智评理财数据库」的知识库文档 + 技能 `zhiping-data-export` 操作。**

执行顺序，**不可跳过**：

1. **先读文档** —— `{KB_ROOT}/skill_sync_manifest.json` 里 `skills["zhiping-data-export"].required_docs`
   全部必读（+ `required_code`），再按任务分类追加该主题的 `导出底层逻辑.md` / `README.md`。
   口径**一律以文档为准**，不得凭记忆、凭表名相似度、凭常识推断。
2. **再按技能流程走** —— 本 SKILL.md 的 10 步流程 + §2.1 确认项逐项确认（暂停期改为对话内逐项提问）。
3. **写脚本/取数时**才用本文的连接与环境细节 —— 它只解决"能不能连上、怎么跑起来"，
   **不替代口径**。口径没写明的，**缺口即停**并向主人确认（§0.1.4）。
4. **红线照旧** —— 表白名单（规范 48）、数据来源红线（禁联网取数/禁模型补全）、
   底层逻辑文档不得擅自修改、性能共享入口不得重写、不得手改 `current_tasks.md`。

**本文只提供"怎么连"，不提供"取什么口径"。口径问题一律回知识库找答案。**

## 最小可用取数（仅用于连通性验证，不是取数姿势）

```python
import sys, os, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.join(KB_ROOT, 'scripts'))
from mydb_module import CMyDb
db = CMyDb('lh_dc_wealth_investment')   # 必须传 dbname，无参会抛「参数出现空值」
db.connect_db()
rows = db.read_data('SELECT NOW() AS t, COUNT(*) c FROM lh_dc_wealth_sub_product')
```

> ⚠️ 上面这条 SQL 仅用于**验证连通性**。正式取数一律走 `zhiping-data-export` 的主题流程。

## 库与字段速查（实测，仅供定位用）

- 基础库 `lh_dc_wealth_investment`：MySQL **8.0.13**，**999** 张表
- 子产品表 `lh_dc_wealth_sub_product`：**813,928** 条；字段名是 `sub_id` / `sub_name` / `sale_code`
  （**没有 `product_name`** —— 写错列名会报 `Unknown column`）
- 建信理财 = **org_id 515**（母产品 7,504 个）；14 家机构白名单 org_id 见《MySQL_表清单》
- 代销两张表：
  - `lh_dc_wealth_affiliate_agencies`（**子产品级**）valid=1 → 1,532,248 条 / 331,499 sub_id / 823 家机构
  - `lh_dc_wealth_chinawealth_affiliate_agencies`（**母产品级**）valid=1 → 401,691 条 / 51,348 product_code
    （**占子产品级 26%** → 母产品维度代销不是"小补充"，口径设计时必须纳入）

## 与 Windows 侧的差异（别混）

| 项 | Windows（世轩/旧/中电脑） | 服务器（VM-0-8-ubuntu） |
|---|---|---|
| 连接模式 | `IP`（白名单公网） | **OPENVPN（固定，走 tun0 内网端点）** |
| 解释器 | Windows python | **`/usr/bin/python3.10`**（venv 无 pymysql） |
| E 盘知识库 | 有（`E:\AI\knowledge\...`）| 无 → 知识库在 `/home/ubuntu/.openclaw/workspace/knowledge/...` |
| 能否直连库 | 能 | **能**（本次已验证）|

> 注：云端**能连库**这点与历史结论相反 —— 过去记录「云服务器连不上库」是因为缺 locale / 缺凭据 /
> 缺连接模式 / 用错解释器，**不是网络不可达**。
