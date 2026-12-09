---
name: zhiping-data-export
description: "智评理财数据库数据导出 skill。执行 MySQL + ES 的理财数据导出任务，包括基础信息/发行情况/成立情况/底层资产/固定费率/到期表现/货架数据/净值数据/规模数据/申赎情况/指标计算/每日评价结果/投资范围（任务分类数与主题数均以运行时注册表为准）。支持单任务交互与批量执行两种模式。Invoke when user asks to export wealth-management data or run batch export tasks from the test-task management table."
---


## 本机连接选择与首次使用（2026-10-10）

连接优先级：有效环境变量 `DB_CONNECT_MODE` > 根目录 `.db_connection.json` > 已知机器 `.pc_name` 默认规则。世轩的电脑/世轩电脑、旧电脑/崔彦达的电脑用白名单 `IP`；中电脑和服务器用 `OPENVPN`。环境变量仅临时覆盖，不改写保存选择。

智能体在数据库操作前先运行 `python tools/setup_connection.py --show`，该命令不访问数据库。已有本机选择或已知机器身份时直接使用，不测试另一种网络。未知新用户必须先由智能体询问“使用白名单还是 VPN？”：白名单须确认公网 IP 已获授权；VPN 须先建立 VPN 连接。根据回答运行 `python tools/setup_connection.py --mode IP` 或 `--mode OPENVPN` 保存。终端首次配置也可运行 `--init`；已有配置保留，未知用户没有默认选项。

`.pc_name` 与 `.db_connection.json` 不随 Git 同步、不入交付 ZIP。已有用户覆盖升级保留这两个本机文件；新用户交付包不带它们。配置损坏或非法时提示修复，不自动退回其他方式。连接失败只排查当前方式的网络、授权和凭据；只有用户明确要求切换才保存新方式，禁止反复试探两种连接。

`--mode` 只修改本机配置，不修改 `scripts/Param_Data.py`。保存后新进程生效。账号密码继续使用现有环境变量，不写入本机连接配置。

# 智评理财数据导出

智评理财数据库的数据导出统一入口。封装 10 步标准流程，支持单任务交互（`task_router.dispatch()`）与批量执行（`batch_runner.py`）两种模式。

> **交互渠道桥接声明（2026-10-13）**：Trae 更新后原生 AskUserQuestion 工具已下线。本文件及 `references/`、
> 知识库底层逻辑文档中所有历史措辞 **"AskUserQuestion"一律指 `cyd-interactive-confirm` 技能的本机确认弹窗**
> （右下角 Edge/Chrome 无边框小窗；命令 `python scripts\\launch_confirm.py` / `zhiping_adapter.py`）。
> 变化的只是"弹窗怎么呈现"；以下纪律**全部不变**：必填项逐项确认、禁止自行推断/跳过、
> 选项 ≥2 且含"其他（自行输入）"、默认项标"（推荐）"、禁伪造 `source='user'`、样例门禁。
> 弹窗形态与调用协议见 `C:\Users\崔彦达\.agents\skills\cyd-interactive-confirm\SKILL.md`。

<!-- PAUSE-CONFIRM:BEGIN（由 tools/pause_confirm_popup.py 写入，勿手工删除标记） -->
> **确认渠道暂停声明（2026-11-05 起生效，恢复时间由用户另行通知）**
> 用户要求**保留** `cyd-interactive-confirm` 技能但**暂停运行**（该技能已加入本机 `skill-config.json` 的 `disabledSkills`）。
> 暂停期内，本技能的所有"确认弹窗"环节改为 **AI 在对话中逐项提问、由用户逐字作答**：
> - **不再执行** `zhiping_adapter.py prepare/run`、`launch_confirm.py run/resume/follow-up` 等弹窗命令；
> - 纪律**完全不变**：必填项逐项确认、不得自行推断/跳过、每题给出全部选项（≥2）并含"其他（自行输入）"、默认项标"（默认推荐）"、最终汇总确认后再执行；
> - 用户答案仍**逐字**注册，仍以 `source='user'`（在 `user_confirmation_context()` 内）写回，调用入口仍传 `require_user_source=True`；
>   禁止因暂停弹窗而改用 `source='batch'` 或放宽门禁；
> - 发现答案矛盾/漏项时，直接在对话中追加一轮提问，不得自行裁决；
> - 本声明优先于下文一切"必须使用弹窗/必须运行 launch_confirm"的表述。
> **恢复方式**：从 `skill-config.json` 的 `disabledSkills` 移除该技能，并删除本声明块。
<!-- PAUSE-CONFIRM:END -->

## 0. 前置条件（首次使用必做）

1. **找到知识库根目录**，优先级：
   - 环境变量 `ZHIPING_KB_ROOT`
   - 默认路径：`e:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\智评理财数据库`
   - 写入 skill 内存中的常量 `KB_ROOT`
2. **读取最新必读清单**：`{KB_ROOT}/skill_sync_manifest.json`
   - 取 `skills["zhiping-data-export"].required_docs` 全部路径（必读文档）
   - 取 `skills["zhiping-data-export"].required_code` 全部路径（必读代码）
   - 按 manifest 标记的 `required_docs_conditional` 模板，按需追加读取
3. **按任务分类追加读取**：对应主题的 `导出底层逻辑.md` 与 `README.md`（manifest 中标记为 `required_docs_conditional`）
4. **读取确认项定义**：`{KB_ROOT}/scripts/confirmation_checklist.py`，获取全部确认项的 `name`、`content`、`theme`，用于构建弹窗 payload 选项
5. **Python 环境**：`requirements.txt` 全量依赖已装（pandas/openpyxl/pymysql 等）
6. **同步性验证**（可选）：`python {KB_ROOT}/tools/check_skill_sync.py` 应返回 OK

## 0.1 底层逻辑文档约束（红线，不可绕过）

> **先读后做、不得擅自操作**：本技能执行前必须先读底层逻辑文档；凡文档未写明的，一律**停下询问用户**，
> 不得凭经验自作主张。三条数据技能（export / check / stats）统一适用。

**1. 先读后做**
执行前必须读取 `{KB_ROOT}/skill_sync_manifest.json` 中本技能 `required_docs` 的**全部文档**
（含当前主题的 `底层逻辑.md`）与 `required_code` 的**全部代码**；**未读完不得开始取数 / 统计 / 检查**。
按需追加：涉及具体主题 → 读该主题 `底层逻辑.md`；涉及表或字段 → 读 `{db}_字典.md` 与《MySQL_表清单.md》。

**2. 裁决链（冲突以此为准）**
**数据库实况 > A0 运行时模块 > 底层逻辑文档 > 本 skill**。三者冲突时按此顺序取值，并在回复中**报告冲突点**，
不得"就近取值"或按经验推断。

**3. 不得擅自操作（红线）**
- ❌ 不得凭经验、表名相似度或常识臆断口径（反例：误取库内中间表 `middle_latest_max_drawdown`，
  正确表为 `lh_dc_wealth_max_drawdown_{年份}`）；
- ❌ 不得跳过任何强制确认项，不得自行替用户选择默认值；
- ❌ 不得自行编造 SQL 或自选表（表白名单与范围外确认见《数据提取规范》规范 48）；
- ❌ **不得擅自修改底层逻辑文档或 `scripts/` 共享代码**。

**4. 缺口即停**
必读文档缺失、口径未写明、或文档之间相互矛盾时，**必须停下并 `AskUserQuestion` 询问用户**，
严禁"先做后补"或"边做边猜"；**用户确认前不得继续**。

**5. 改动留痕**
确需改动底层逻辑文档或共享代码时，先经用户确认，再按「版本登记四步」留痕：
① 升头部「版本 / 最后更新」；② 补写伴生 `_历史变更.md`；③ 登记 `0、治理总控/20260801数据治理/历史变更总索引.md`
（CHG-YYYYMMDD-NNN）；④ 含动态数量时重跑 `python {KB_ROOT}/scripts/runtime_stats_check.py` 回写《事实源差异台账》。

**6. 自检**
```bash
python {KB_ROOT}/tools/check_skill_sync.py     # 技能 ↔ 知识库 同步性
```

**7. 反幻觉（红线）**
- **缺失即声明**：底层数据 / 字段 / 底稿缺失或取不到时，**如实声明"缺失"并停下**，严禁编造、估算、或用同类值 / 默认值顶替。
- **常识查询**：概念 / 名词 / 口径拿不准时，**先查知识库「常识」部分**（先读 `{KB_ROOT}/0、治理总控/权威事实清单.md`（P0 必载入口）→ 再读 `{KB_ROOT}/0、治理总控/基础常识定期更新文档.md`（事实台账）），**不得凭记忆回答**；仍未覆盖再走"缺口即停"。
- **不得自行确认**：无对照内容 / 无权威依据时，**必须 `AskUserQuestion` 与用户确认**；**不得自行确认（自证）后直接执行**。

## 0.2 表白名单硬约束（红线）

> **规范 48**：所有数据导出**只允许使用《MySQL_表清单》白名单内的表**。
> 白名单唯一数据源：`{KB_ROOT}/1、数据库介绍/MySQL_表清单.md`；运行时权威：`{KB_ROOT}/scripts/table_whitelist.py`。

### 0.2.1 三条不可违反

1. **禁止猜表**：不得按"表名相似度"、物理库存量或 `information_schema` 检索结果选表。
   写任何 SQL 前，**先查《MySQL_表清单》+ 当前主题的 `导出底层逻辑.md`**，确认标准表名。
2. **运行时会被拦**：`scripts/mydb_module.py` 已对所有执行入口（execute / execute_query /
   execute_many / read_data / read_one）加白名单护栏，引用范围外表直接抛
   `table_whitelist.OutOfScopeTableError`。**不要试图绕过**：不得关闭护栏、
   不得设置 `TABLE_WHITELIST_ENFORCE=0`。
3. **范围外表 → 逐次强制确认**：确需使用白名单外的表时，必须：
   - 先用 `AskUserQuestion` **逐次**向用户确认（不得任务内复用、不得登记长期例外）；
   - 确认后调用 `table_whitelist.set_allowed_override(['表名', ...])` 放行；
   - 并写入 `product_scope['approved_out_of_scope_tables']` 留痕，供检查规则 R095 复核。

### 0.2.2 典型反例（务必记住）

某次「重点产品监测」任务按表名相似度误取了库内中间表 `middle_latest_max_drawdown`（**不在表清单内**），
正确表为 `lh_dc_wealth_max_drawdown_{年份}`（表清单「8. 指标计算数据库」明文收录）。两者差异：

| 维度 | 误取的中间表 | 正确主表 |
|------|-------------|---------|
| 存储 | 每产品 1 条最新快照 | 按 `calculate_date` 存全历史 |
| 单位 | 已 ×100 的百分数 | 原始小数（写 BP 应 ×10000） |
| 覆盖 | 少于应有产品数 | 完整覆盖 |
| 卡统计时点 | 不支持 | 支持 |

结果：回撤的**口径、单位、覆盖面、时点**全部错误——一旦选错表，后面的检查也救不回来。

### 0.2.3 自检命令

```bash
python {KB_ROOT}/scripts/table_whitelist.py
```

输出应包含：白名单数据源、解析行数；`lh_dc_wealth_max_drawdown_2026 -> 允许`、
`middle_latest_max_drawdown -> 禁止`。

## 0.3 数据来源红线（外部数据隔离，红线）

> **导出产物中的每一个字段值，必须来自智评数据库对接数据**（MySQL 8 库 + ES 索引，清单以运行时为准），不得掺入互联网数据。

1. **禁止联网取数**：不得调用 `WebSearch` / `WebFetch` / 浏览器 / 爬虫 / 第三方数据平台接口，获取**任何会进入导出产物**的数据。
2. **禁止模型知识补全**：不得凭记忆、常识或推断填写业务值（尤其是产品名、机构名、登记编码、收益率/规模/费率等数值）。
3. **禁止与库数据混排**：互联网来源的数据**一律不得**进入数据底稿 / 导出概览 / 检查报告的任何数据列——即使只是"补一列做对照"也不允许（易造成口径污染）。
4. **库外即停**：任务所需数据在对接数据源中确实缺失时，**必须停下并 `AskUserQuestion`** 告知用户"对接数据源无此数据"，由用户决定处置；**严禁"先联网补上再说"或"边补边猜"**。
5. **唯一例外**：用户**主动提供**的本地文件可作为补充来源（沿用 `lh-wealth-calculator` 先例）；与库数据合并时**必须**在导出概览「需求确认记录」中留痕。AI **不得**自行从互联网下载或检索生成同类文件。

**先例依据**：`{KB_ROOT}/0、治理总控/联信智评公司问答强制纪律.md`（禁止联网搜索、禁止用自身知识补全）、
`{KB_ROOT}/0、治理总控/联信智评公司介绍.md`（最高优先约束：禁止联网）。

> 详细条款、触发处置流程与留痕要求见 `references/data_source_guard.md`。

## 0.4 性能优化强制清单（红线）

> 库大表多，**禁止每次新任务都用"最笨的办法"**（逐条查询 / 大 `IN` 批量 / 全量加载后 Python 过滤）。
> 下列四项为**红线**，各有**唯一共享入口**，禁止各脚本各写一份：

| # | 场景 | 红线做法（唯一共享入口） | 实测效果 |
|---|------|------------------------|---------|
| 1 | 界定产品范围 | **范围下沉**：全部过滤条件（机构/存续/风险等级/投资性质/白名单…）下沉到待查集合 SQL —— `scripts/scoped_query_builder.py::build_product_scope_sql()` | 城商理财公司+时点存续 **~30×**；指定机构+现金管理类 **~100×** |
| 2 | 多 `sub_id` 查询 | **禁大 `IN`**：按 `batch_size=500` 分段、段内用 `OR` 拼接 —— `scripts/data_extraction_utils.py::query_by_sub_ids()` | 避免 `IN` 丢失 / `max_allowed_packet` 截断 |
| 3 | 分年份表批量取"每产品最新一条" | **禁相关子查询**，用窗口函数 `ROW_NUMBER() OVER (...)` —— `scripts/year_table_lookback.py::build_latest_per_key_sql()` | 1532 万行表单批 500：**约 50s → 约 1.5s（~34×）** |
| 4 | 分年份表追溯 | **倒序查询 + 找到就停** —— `scripts/year_table_lookback.py::build_years_desc()` / `query_year_table_reverse()` | 8 张表 → 典型 1~2 张；**~10×** |

**其余可复用优化**（按需选用，均有共享入口）：

- **执行路径**：多主题任务**强制路径2（先限制后导出）** —— `scripts/batch/task_path_config.py::recommend_path()`
- **索引利用**：避免函数包裹索引列、前缀 `LIKE '%x%'`、`OR` 含非索引列、类型不匹配；日期**用区间替代 `DATE()`**（《MySQL_索引参考.md》《MySQL_APP货架数据性能优化方案.md》）
- **按行数选读取策略**：`<10 万` 全量 / `10 万~100 万` 分块 / `>100 万` 分块+分年份（《MySQL_性能基准表.md》）
- **字典与配置表**：`preload_dicts()` + `apply_preloaded_dicts()` 批量预加载；配置型小表 `lru_cache`
- **跨库/跨源**：跨库不可 JOIN → 先取数后 merge（`scripts/cross_db_join.py`，batch_size=500）；ES 用 `subId` `terms` 批量 + `productId` 回退（规范 17）
- **引擎现算指标**："从库取 sub_id → 本地引擎现算"走 L1 预筛 + L2 批量取数加速层 —— `scripts/supplementary_calc/bulk_engine_data.py`
- **重导**：检查未通过**优先定向重导**（`scripts/targeted_reexport.py`），禁止无条件整体重导
- **编排与产物**：并发标定、分片+断点续跑、结果指纹缓存、只导出必要列

> **红线**：优化只改**取数方式**，不得改变指标口径、字段定义、单位与检查规则。
> 详细清单、实测数据、禁用反模式速查与决策树见 `references/performance_optimization.md`。

## 0.5 防幻觉红线（缺失明示 + 常识核对 + 用户裁决）

> **宁可明示缺失，绝不编造。** 不知道就说不确定，查不到就说查不到，拿不准就去问用户。

1. **底层数据缺失 → 明确说明缺失，禁止编造**：库内结果为空 / 字段无值，按《导出空值填充规则规范》原样保留缺失（缺失 ≠ 0、≠ `"--"`，除规范明文允许的例外），并在导出概览 / 检查报告中说明"该产品无此数据"；数据源确实没有的，统一表述"**知识库暂无此数据，建议联系联信智评客服**"。**严禁**估算、用均值/上期值替代、用模型知识补一个数。
2. **概念 / 名词 / 口径拿不准 → 先查知识库"常识"**：先读 `{KB_ROOT}/0、治理总控/权威事实清单.md`（P0 必载入口）→ `基础常识定期更新文档.md`（事实台账）；涉及联信智评/联合智评公司问题时另按 `联信智评公司问答强制纪律.md`（禁止联网）。**禁止凭记忆回答**。
3. **没有对照 / 文档未写明 → 必须与用户确认**：用 `AskUserQuestion` **逐项**确认；**严禁**自行推定默认值、自行选定口径、自行直接执行；**严禁**伪造 `source='user'`；用户确认前不得继续。

> **依据**：《权威事实清单.md》§1.2（禁止无依据猜测或估算 + 无法获取时统一标准表述）、《基础常识定期更新文档.md》§〇（禁止凭记忆回答）、《数据提取规范.md》规范 28（导出前确认机制）。
> 详细判定表、处置流程与引用依据见 `references/anti_hallucination.md`。

## 0.6 口径护栏不得被任务专属脚本绕过（红线）

> **口径写进文档 ≠ 口径生效。** 共享模块里的 SQL 校验函数只保护**走该共享入口**的调用；
> 任务专属脚本（`exports/<项目>/run_task*.py`、`_tmp_*.py`）自己连库取数时，那些约束**一次都不会被检查**。
> 所以"规范里有这条"绝不能当作"这次取数受这条约束"。

**必须复用共享入口（不得手写等价 SQL）**

| 场景 | 唯一共享入口 | 内置护栏 |
|------|--------------|----------|
| 代销机构 / 销售渠道 | `scripts/export_purchase.py::export_distributor()` | `scripts/purchase_utils.py::validate_sql_no_is_initial_main_flag_filter()`：SQL 含 `is_initial =` / `main_flag =` 直接抛错 |
| 销售对象（个人/机构） | `export_purchase.export_purchase()` | 同上（代销与销售对象共用 sub_id 收集口径） |
| 赎回 | `export_purchase.export_redemption()` | 同上 |

> 代销与销售对象的 sub_id 收集一律**不过滤 `main_flag` / `is_initial`**：须合并产品下**全部** sub_id
> 后再归到 `main_flag=1` 的代表份额（口径见《数据提取规范》规范 40 与对应主题 `导出底层逻辑.md`）。
> 只取代表份额 / 只取初始份额会漏掉挂在副份额上的渠道与销售对象 —— 产出的表"看着完整、实则明显有错"，
> 且检查环节无法发现（字段有值、无格式异常）。

**自建脚本红线**

- ❌ 自写 `SELECT ... FROM lh_dc_wealth_affiliate_agencies` / `lh_dc_wealth_purchase` 后自行决定取哪些 sub_id
- ❌ 把"只取初始份额 / 只取主份额"当默认
- ✅ 业务独有逻辑可以放 `exports/<项目>/`（规范 37.1 允许），但**取数与 sub_id 收集必须委托共享入口**

**交付前自检（命中即说明绕过了护栏，改走共享入口后再交付）**

```bash
grep -nE "is_initial|main_flag" {KB_ROOT}/exports/<项目>/run_task*.py {KB_ROOT}/exports/<项目>/_tmp_*.py
grep -nE "FROM[[:space:]]+lh_dc_wealth_(affiliate_agencies|purchase)" {KB_ROOT}/exports/<项目>/*.py
```

**新增检查规则前**：不要照抄文档里的"未来新增规则从 RXXX 开始"——该起点可能已被后续代码占用。
必须实扫 `{KB_ROOT}/scripts/check_rules/` 已注册的 `rule_id` 取最大可用编号后再分配。

## 0.7 服务器侧（Linux / 云服务器）连库补充（2026-11-12 主人指令）

> 本节只解决「**能不能连上、怎么跑起来**」，**不提供任何业务口径**。口径一律回知识库找。

### 硬约束：服务器身份固定 OPENVPN

**云服务器 / Linux 侧 agent 只能用 `OPENVPN` 模式，禁止用 `IP` 模式**（主人 2026-11-12 明确指令）。

```bash
python3 {KB_ROOT}/tools/setup_connection.py --mode OPENVPN   # 落盘 .db_connection.json（本机文件，不随 Git 传播）
```

- 服务器有 tun0 VPN → 走 `pc-*` **内网**端点；`opc-*` 公网端点在本机**不可达**
- ⚠️ `_pick_host(vpn_host, ip_host)` **参数名与实现相反**：OPENVPN 取第 1 个参数（`pc-*` 内网端点）
- 临时覆盖用 `DB_CONNECT_MODE=OPENVPN` 环境变量；**不要**为"试试看"改成 IP 模式

### 四道坎（按报错顺序，缺一道报一个完全不同的错）

| # | 症状 | 解法 |
|---|------|------|
| 1 | `ConnectionConfigError: 请先选择数据库连接方式` | 机器身份不在 `MACHINE_MODE_MAP` → 跑上面的 `--mode OPENVPN` |
| 2 | `locale.Error: unsupported locale setting` | `sudo locale-gen zh_CN.UTF-8` |
| 3 | `ModuleNotFoundError: No module named 'pymysql'` | **用 `/usr/bin/python3.10`**（Hermes venv 是 Py3.14 且无 pandas/pymysql） |
| 4 | `环境变量 LH_DC_WEALTH_INVESTMENT_ACCOUNT 未设置` | 凭据在 `~/.openclaw/secrets/zhiping_db.env`（600），**脚本层显式 source** |

### 凭据与注入

- 凭据：`~/.openclaw/secrets/zhiping_db.env`（**600**）→ `LH_DC_WEALTH_INVESTMENT_ACCOUNT/PASSWORD`
- ⚠️ **`LH_DC_TRUST_*`（信托库/基金库）故意留空**（主人 2026-11-12 决定「基金和信托的先留空」）→
  该组库不可用属**预期状态，不是漏配**；每次导入 `Param_Data.py` 打印的两行
  `[提醒] LH_DC_TRUST_* 未设置` **属正常现象，无需修**。需要时由主人提供后再补，
  **不要自行猜测，也不要从旧代码/历史提交里翻明文口令**。
- 2026-09-14 安全整改后**明文口令全仓清零**，密码**只进 secrets 文件，绝不写进 KB 任何位置**
- ⚠️ `bash -c` **不读 `.bashrc`**、`.profile.d` **不被自动扫描** → **cron 脚本必须显式 source**：
  ```bash
  if [ -f "$HOME/.openclaw/secrets/zhiping_db.env" ]; then set -a; . "$HOME/.openclaw/secrets/zhiping_db.env"; set +a; fi
  ```

### 取数纪律（最高优先，不可跳过）

> **凡是需要连接智评理财数据库，都通过读取「智评理财数据库」的知识库文档 + 技能 `zhiping-data-export` 操作。**

1. **先读文档** —— `skill_sync_manifest.json` 的 `required_docs` / `required_code` 全部必读 + 该主题 `导出底层逻辑.md`
   → 口径**一律以文档为准**，不得凭记忆 / 表名相似度 / 常识推断
2. **再按本技能 10 步流程 + §2.1 确认项逐项确认**（暂停期改为对话内逐项提问）
3. 本节只提供"怎么连"，**不替代口径**；口径没写明的 → **缺口即停**，向主人确认（§0.1.4）
4. 红线照旧：表白名单（规范 48）、数据来源红线、共享代码不得重写、底层逻辑文档不得擅改

**完整踩坑表 + 连通性验证代码 + 库/字段速查 → `references/server_conn.md`**

## 1. 触发场景

- 用户提出"导出 XX 机构 XX 日期的 XX 数据"
- 用户提出"批量跑测试任务管理表里的待执行任务"
- 用户给出"任务分类 + 任务主题 + 任务内容"的 dict 结构

## 2. 标准执行流程（10 步）

```
[Step 1] 任务接收与参数解析
[Step 2] 确认项门禁检查（通用必填项 + 业务专项；数量以 `MANDATORY_ITEMS` 为准）
[Step 3] 任务路由（TASK_CATEGORY_MAP → 主题适配器；类别数以运行时 `task_router.TASK_CATEGORY_MAP` 为准）
[Step 4] 数据查询（MySQL + ES）
[Step 5] 字段处理（字典翻译 / 布尔转义 / 空值填充）
[Step 6] Excel 导出（export_unified_excel 统一入口）
[Step 7] 数据检查（auto_check=True，含 IC-1~IC-5 完整性校验）
[Step 8] 检查报告生成（MD 主报告 + Excel 附表）
[Step 9] 文件落盘（exports/{项目名称}/）
[Step 10] 异常处置与代码修正（闭环）
```

完整细节见：`{KB_ROOT}/AI导出任务执行流程指南.md`（主流程）+ `{KB_ROOT}/2、业务数据导出/数据提取规范.md`（最高层级指导）。

> **Step 2 后置（交互式新增）· 样例数据检查**：参数全部确认（最终确认 CONFIRM）后、全量导出前，
> 追加"是否需要导出样例数据检查"环节；选"是"先导出前 30 条（`_样例_` 产物）供核对，核对无误方可全量导出，
> 有误则暂停等待用户调整描述/中断任务。实现与门禁见 §2.1.3 [Phase 4]/[Phase 5] 与 `scripts/sample_data_check.py`。

## 2.1 确认项交互规范（强制，不可跳过）

> **核心原则**：无论用户如何提出导出需求（哪怕需求中已隐含某些参数），AI 都**必须向用户逐项确认
> 全部适用的必填项**，**不得自行推断或跳过任何一项**。
> 确认渠道：默认 `cyd-interactive-confirm` 弹窗（一屏全部展示，条件项随答案实时折叠/展开）；
> **2026-11-05 起暂停期内改为对话内逐项提问**（详见文首"确认渠道暂停声明"），纪律与注册来源不变。

### 2.1.1 必须确认的项

| 类别 | 项数 | 来源 |
|------|------|------|
| 通用必填确认项 | 以 `MANDATORY_ITEMS` 为准 | `{KB_ROOT}/scripts/confirmation_checklist.py::MANDATORY_ITEMS` |
| 主题专项确认项 | 按主题不同 | 对应主题的 `导出底层逻辑.md` 中的确认流程 + `confirmation_checklist.py` 中该主题的 `ConfirmationItem` |

### 2.1.2 选项构建规则（强制）

对每一个确认项，AI 必须：

1. **读取选项来源**：从 `{KB_ROOT}/scripts/confirmation_checklist.py` 中对应 `ConfirmationItem` 的 `content` 字段读取全部选项，或从对应主题的 `导出底层逻辑.md` 的确认流程章节读取；智评链路直接用 `zhiping_adapter.py prepare` 自动预切分 ①②③ 选项并生成 payload。
2. **一屏展示全部选项**：新弹窗不再有"每题 2-4 个选项/每批最多 4 题"的旧上限——全部适用问题与各题选项一次性列出；每题末尾由弹窗**固定追加**"其他（自行输入）"单选+文本框，payload 中不要手工造该项。若原始 `content` 无结构化选项，则该题以开放式文本题呈现。禁止只有 1 个实质选项（必须有可选替代方案）。
3. **标记推荐项**：代码库中标注"（默认）"/"默认"的选项，在选项 label 中改为"（默认推荐）"后缀（适配器自动标记为 `badge=default_recommend`）并排在第一位。会话中有明确强信号时，AI 可对另一项加"（建议）"（`badge=suggest` + `suggest_reason` 写明"代码库默认为 X，因你提到 Y 故建议"）；**弱信号不得加建议标记**，最终选择权始终在用户。
4. **选项描述**：每个选项的 `description` 必须包含该选项的业务含义说明，从 `content` 字段或底层逻辑文档中提取。
5. **锁定项保护**：适配器生成的库生选项带 `locked: true`，AI 只能改文案/加建议标记，**不得删除或改 value**；`zhiping_adapter.py run` 启动前会与 `*.locked.json` 基线比对，删改直接拒绝启动。

### 2.1.3 交互流程（强制）

> 旧的"分批提问（每批最多 4 个问题）"已被**一屏全量弹窗**取代；条件门控语义不变，
> 由弹窗服务端调用运行时规则实时裁决（`is_item_applicable`/`get_conditional_skipped`，
> 含 DIMENSION 别名归一化），不由 JS 或 AI 临场复刻。
>
> **暂停期执行方式（2026-11-05 起）**：下述 [Phase 1]/[Phase 3] 的弹窗命令一律不执行，
> 改为在对话中按相同顺序逐项提问、收集用户逐字答案；条件项适用性仍以运行时函数裁决
> （可调用 `confirmation_checklist.py` 的 `is_item_applicable`/`get_effective_mandatory_items` 判断，不得临场臆造）；
> [Phase 4] 的 `source='user'` 注册与 `require_user_source=True`、[Phase 5] 样例门禁均保持不变。

```
[Phase 1] 生成确认 payload
  ├─ python scripts\zhiping_adapter.py prepare --out payload.json
  │     --topics "<当前主题>" --requirement "<用户原始需求>" --project-suggestion "<建议项目名>"
  ├─ 自动读取 confirmation_checklist 全部适用 ConfirmationItem（通用必填 + 主题专项）
  ├─ content 中①②③选项预切分；默认项自动标"（默认推荐）"；条件项标注"取决于第X题"
  └─ 同目录产出 payload.json.locked.json 基线（库生选项锁定）
  ↓
[Phase 2] AI 按会话调整（仅允许）
  ├─ 对有明确强信号的选项加"（建议）"+理由；改项目名称/路径建议值
  ├─ 禁止删除 locked 选项、禁止改业务口径 value（run 前基线比对拦截）
  └─ 禁止把答案/默认值写进 payload 代替用户选择
  ↓
[Phase 3] 一屏弹窗（全部适用问题 + 第二区最终确认）
  ├─ python scripts\zhiping_adapter.py run --payload payload.json
  ├─ 第一区：全部问题一次展示；条件项初始灰显标注依赖，触发项选择后实时折叠/展开，
  │          折叠原因来自运行时规则；每题末位固定"其他（自行输入）"+文本框
  ├─ 第二区（吸底）：实时汇总全部已选结果 + 全局补充说明文本框
  └─ 三个出口：【确认执行·全量】【确认执行·先导30条样例】【取消任务】
       提交后 20 秒宽限内可点【修改答案】撤回；关窗不等于取消（resume 可恢复，最长等 60 分钟）
  ↓ 退出码 0=全量 / 2=样例 / 3=取消 / 4=超时（3/4 必须停止，不得自行替用户选择）
[Phase 4] 注册答案（防伪纪律不变）
  ├─ 读 stdout 的 ANSWERS_FILE（answers.json）；任务专属 run_task.py 内在
  │  user_confirmation_context() 中把每题取值逐字 register_active_user_confirmed(...)
  ├─ 被折叠的条件项不注册（门禁经 get_effective_mandatory_items 自动豁免）
  ├─ python scripts\launch_confirm.py snapshot --run-id <id> --project-dir exports\<项目>\
  │  （项目目录创建后立即复制"需求确认记录_时间戳.json"留痕）
  └─ dispatch(require_user_source=True, sample_mode=...)
  ↓（Phase 3 选"先导样例"时）
[Phase 5] 样例核对（第二个弹窗）
  ├─ dispatch(sample_mode=True, sample_rows=30) 导出 _样例_ 产物
  ├─ 再开一个一题窗：样例数据是否正确？
  │    ① 正确 → dispatch(task) 全量导出
  │    ② 有误 → 暂停：不产出全量；转为 follow-up 窗收集调整原因，等待会话重新发起
  └─ 登记：sample_data_check.record_decision(...) / record_verdict(True/False)
```

**追加确认轮（follow-up，新增）**：最终确认之后若发现答案互相矛盾、必填漏答、
执行中冒出新口径缺口，或样例核对"有误"，**不得自行裁决**，用
`launch_confirm.py follow-up --parent-run-id <id> --payload only_new.json --reason "<原因>"`
发追加窗：顶部回显历史答案、只问新增/冲突题、答案合并进父 answers.json 的 `rounds[]` 留痕；
硬上限 5 轮，第 5 轮强制【仍按当前答案全量执行】/【取消任务】收尾；无新信息不得重问已确认题目。

### 2.1.4 禁止行为（红线）

| 禁止行为 | 说明 |
|----------|------|
| ❌ 跳过任何必填项 | 即使需求中已隐含答案，也必须通过弹窗显式确认 |
| ❌ 只提供 1 个选项 | 每个确认项至少 2 个选项（末位"其他（自行输入）"由弹窗自动追加），确保用户有选择权 |
| ❌ 不标记推荐项 | 代码库中的"默认"选项必须标记"（默认推荐）" |
| ❌ 合并多个确认项为一个问题 | 每个确认项独立呈现，不可合并 |
| ❌ 自行推断用户意图 | 用户说"存续"不等于自动选择 point，仍需确认 |
| ❌ 使用空选项描述 | 每个选项的 description 必须有业务含义说明 |
| ❌ 批量注册不提问 | 必须由用户逐项作答后注册（弹窗或暂停期对话确认），不可直接代码注册 |
| ❌ 删除/改 locked 库生选项 | run 前基线比对拦截；只能改文案/加"（建议）"标记 |
| ❌ 矛盾时自行裁决 | 最终确认后发现答案矛盾/漏项/新缺口，必须追加确认（弹窗期走 follow-up 追加窗≤5 轮；暂停期在对话内追加一轮提问），不得自行替用户决定 |

### 2.1.5 选项构建示例

**正确示例**（规模口径确认项）：

```
读取 confirmation_checklist.py 中 name='规模口径' 的 content：
  ①公告披露的存续规模（母产品 source IN (1,8)，子产品 source IN (1,4)）
  ②测算的存续规模（母产品 source != 6，子产品 source != 6）

转化为弹窗 payload 的一个 question（"其他（自行输入）"由弹窗自动追加，不写入 payload）：
  id: "规模口径"
  title: "存续规模的口径选择哪种？"
  options:
    - value: "opt1", label: "公告披露（默认推荐）", badge: "default_recommend", locked: true,
      description: "母产品 source IN (1,8)：季度报告+成立公告；子产品 source IN (1,4)"
    - value: "opt2", label: "测算",
      description: "母产品 source != 6：包含季度报告、特殊渠道、测算数据等；子产品 source != 6"
```

**错误示例**（导出项目路径确认项）：

```
❌ 只提供 1 个选项：
  title: "导出项目路径确认？"
  options:
    - label: "默认路径"
      description: "默认路径"
  → 只有 1 个实质选项，payload 校验直接拒绝（至少 2 个选项），等于强制确认
```

**正确示例**（导出项目路径确认项）：

```
✅ 提供 2 个选项（末位"其他（自行输入）"由弹窗自动追加，用户可填自定义路径）：
  id: "导出项目路径"
  title: "导出项目路径选择哪个？"
  options:
    - value: "default", label: "默认路径 exports/{导出项目名称}/（默认推荐）",
      badge: "default_recommend", locked: true,
      description: "{KB_ROOT}/exports/{导出项目名称}/"
    - value: "custom", label: "自定义路径", description: "在"其他"中填写完整路径"
```

### 2.1.6 通用必填确认项速查（数量以 `MANDATORY_ITEMS` 为准）

以下为 `MANDATORY_ITEMS` 中的通用必填项（数量以运行时为准），每项都必须通过确认弹窗确认：

| # | 确认项名称 | 选项来源 | 推荐项 |
|---|-----------|---------|--------|
| 1 | 产品维度 | `confirmation_checklist.py` name='产品维度' 的 content | ①子产品维度（推荐） |
| 2 | 字段范围 | `confirmation_checklist.py` name='字段范围' 的 content | ③基础信息+特定信息（推荐） |
| 3 | 基础排序方式 | `confirmation_checklist.py` name='基础排序方式' 的 content（按任务分类选 Group） | ①登记编码+销售代码升序（推荐） |
| 4 | 唯一性检查字段组合 | `confirmation_checklist.py` name='唯一性检查字段组合' 的 content（按任务分类选 Group） | ①登记编码+销售代码（推荐） |
| 5 | 唯一性检查统计日期类型 | `confirmation_checklist.py` name='唯一性检查统计日期类型' 的 content；选择不含日期的唯一性组合时此项自动跳过 | 按主题选择对应统计日期 |
| 6 | 导出项目名称 | 用户输入，2-50 字符 | 从任务内容推导一个建议名称（推荐） |
| 7 | 导出项目路径 | 默认 `./exports/{导出项目名称}/` | 默认路径（推荐） |
| 8 | 导出文件和检查文件名称 | 默认 `{导出项目名称}` | 与项目名称一致（推荐） |
| 9 | 存续产品模式 | `confirmation_checklist.py` name='存续产品模式' 的 content（6 选 1） | ①统计日期存续（推荐） |
| 10 | 是否需要新发、到期、成立区间确认 | `confirmation_checklist.py` name='是否需要新发、到期、成立区间确认' 的 content | ②不启用（推荐） |
| 11 | 最终确认 | 汇总全部参数后请用户确认 | 确认执行 |

> **注意**：上表"推荐项"列为代码库中的默认值。AI 在构建弹窗 payload 时，必须将推荐项的 label 加上"（默认推荐）"后缀（`badge=default_recommend`），并放在 options 数组第一个位置；上表标题中的"（推荐）"为历史快照写法。

> **样例数据检查（最终确认后的附加环节，非 `MANDATORY_ITEMS`）**：最终确认（CONFIRM）后，须再问"是否需要导出样例数据检查"。
> 决策/结论以动态确认记录留痕（`sample_data_check`）；交互式（`require_user_source=True`）下 dispatch 会强制校验：
> 未登记决策即阻断；决策=是但样例未确认无误则抛 `SampleNotVerifiedError`（暂停）。详见 `references/export_checklist.md` §1.4。

### 2.1.7 条件项门控（一屏折叠，强制）

> **背景**：部分确认项存在**互斥**——前置选择的答案会决定后续项是否适用。若前置已选定某项、使后续项"实际不生效"，则该题在窗内**灰显折叠并标注原因**（如已选「子产品维度」时折叠「母产品维度销售对象口径」，或唯一性字段组合选①②时折叠「唯一性检查统计日期类型」）。
> **权威登记与实现**：`{KB_ROOT}/scripts/confirmation_checklist.py` 的 `CONDITIONAL_ITEMS`（触发项 → 条件项 + 生效取值）与 `DIMENSION_CANONICAL` / `DIMENSION_ALIAS_ITEMS`（维度联动去重）；唯一裁决实现为 `is_item_applicable` / `get_applicable_items` / `get_conditional_batches` / `get_effective_mandatory_items` / `get_conditional_skipped`。弹窗通过 `zhiping_adapter.py` 的 applicable 钩子**在服务端实时调用这些函数**，JS 与 AI 均不得复刻规则。
> **规则速查**：见《5、纵向专项索引/互动确认项_纵向索引.md》§7.1（条件项总表）。

执行要求：

1. **一屏全展示、窗内实时折叠**：全部问题同时呈现；触发项答案变化时，条件项即时灰显/展开（不再做跨批次提问；`get_conditional_batches(...)` 仅作为规则同源参考，弹窗排序可沿用触发项在前）。
2. **条件项是否生效由已确认答案决定**：命中"免问条件"即在窗内折叠、提交时跳过并回传 `skipped_conditional` 原因；触发项尚未确认时**保守保留**（不擅自折叠）。
3. **维度联动去重**：多主题任务中「产品维度」类确认只问一次（以通用「产品维度」为准；指定产品导出「输出产品维度」为强制无默认项，除外）。
4. **门禁一致**：因互斥而折叠未答的项，门禁以 `get_effective_mandatory_items` 自动豁免，**不会阻断导出**；**不得**为凑门禁而反向补问不生效项。

## 3. 关键规范速查

### 3.1 速查清单

详见 `references/export_checklist.md`，包含：
- 底层逻辑文档约束（§0.1：先读后做/裁决链/不得擅自操作/缺口即停/改动留痕）
- 表白名单硬约束（规范 48）与范围外确认流程
- 必填确认项清单（数量以 `MANDATORY_ITEMS` 为准；含选项与推荐项）
- 存续产品模式（survival_type，含 `new_issue`；以 `confirmation_inference.SURVIVAL_MODES` 为准）
- 任务分类路由表（类别数以 `task_router.TASK_CATEGORY_MAP` 为准）
- 输出路径与文件命名规范（规范 37/37.1/38/39）
- 机构类型关键词（ORG_TYPE_KEYWORDS，数量以运行时为准）
- 数据完整性校验 IC-1~IC-5
- 范围下沉规范（v3.0）
- 历史任务隔离机制（§15 硬性规定）
- 样例数据检查（§1.4：最终确认后的前置环节、决策/结论登记、`check_sample_gate` 门禁与 `_样例_` 产物）
- 口径护栏与任务专属脚本自检（§0.6：代销/销售对象类字段必须复用共享取数入口；交付前 grep 自检；新规则编号须实扫已占用号）

### 3.2 数据来源红线

详见 `references/data_source_guard.md`，包含：
- 唯一合法数据源（MySQL 8 库 + ES 索引）与"对接数据"定义
- 四条不可违反（禁止联网取数 / 禁止模型知识补全 / 禁止与库数据混排 / 库外即停）
- 唯一例外：用户主动提供的本地文件（先例与留痕要求）
- 触发处置流程与先例依据

### 3.3 性能优化清单

详见 `references/performance_optimization.md`，包含：
- 唯一共享入口对照表（禁止重写）
- 8 类优化清单（取数范围 / 查询写法 / 分年份表 / 字典与缓存 / 跨库跨源 / 引擎现算 / 执行编排 / 产物写出）
- 禁用反模式速查表
- 按任务形态的决策树
- 出处索引（各底层逻辑文档与共享代码）

### 3.4 防幻觉规则

详见 `references/anti_hallucination.md`，包含：
- 三条红线（缺失明示不编造 / 概念口径先查常识 / 无对照必须问用户不得自行确认执行）
- 判定与处置流程
- 引用依据汇总（《权威事实清单.md》《基础常识定期更新文档.md》《导出空值填充规则规范.md》规范 28 等）

## 4. 输出规范

```
exports/{项目名称}/
├── {export_name}_导出_{timestamp}.xlsx        # 导出数据文件
├── {export_name}_导出_{timestamp}_概览.md     # 导出概览
├── {export_name}_检查_{timestamp}.md          # 汇总检查报告
├── {export_name}_检查附表_{timestamp}.xlsx   # 检查附表
├── {export_name}_修正清单_{timestamp}.xlsx   # 修正清单（如有）
├── {YYYYMMDD_HHMMSS}.txt                      # 任务执行日志
└── run_task*.py / _tmp_*.py / _diag*.py       # 任务专属代码（规范 37.1 强制）
```

> 检查报告与导出文件**必须同一文件夹**，禁止放到独立子目录。
> 任务专属代码**严禁**放入 `scripts/`。

## 5. 代码入口

### 5.1 单任务交互模式

```python
import importlib.util, sys, os
_KB = os.environ.get('ZHIPING_KB_ROOT', r'e:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\智评理财数据库')
# 通过统一模块引导，兼容从知识库以外的目录启动。
_KB_PATH_FILE = os.path.join(_KB, 'scripts', 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402
from scripts.batch.task_router import dispatch
result = dispatch(task)  # task 是包含'序号'/'任务分类'/'任务主题'/'任务内容'/'导出文件路径' 的 dict
```

### 5.2 批量执行模式

```bash
# 全部待执行任务（默认 3 Agent 并行）
python {KB_ROOT}/scripts/batch/batch_runner.py

# 指定任务
python {KB_ROOT}/scripts/batch/batch_runner.py --task-no 1
python {KB_ROOT}/scripts/batch/batch_runner.py --task-no 1 5 8

# 预览参数（不执行）
python {KB_ROOT}/scripts/batch/batch_runner.py --dry-run

# 查看任务状态汇总
python {KB_ROOT}/scripts/batch/batch_runner.py --summary

# 预览确认项清单
python {KB_ROOT}/scripts/batch/batch_runner.py --check-confirmations
```

> **v2.1.38 安全加固**：`--yes` 自动确认参数已移除。所有必填项必须由用户通过 AskUserQuestion 显式确认后，方可放行。

## 6. AI 对话回复规范（强制）

每次完成导出后，AI 必须在对话回复中明确包含：
- **任务开始时间**（`YYYY-MM-DD HH:MM:SS`）
- **任务结束时间**（`YYYY-MM-DD HH:MM:SS`）
- **任务用时**（时分秒形式，剔除用户确认等待时间）

读取方式：`task_timing.get_current()`

格式规则：
- 不足一小时：`5分3秒`
- 不足一分钟：`3秒`
- 一小时及以上：`1小时2分3秒`

## 7. 历史任务隔离机制（硬性规定）

新建任务**默认全新独立执行**，不继承任何历史：
- `_confirmed_registry`（确认注册项）→ 每次初始化清空
- `run_task*` / `_tmp_*` / `_diag*` 等任务专属代码 → 与导出结果同级落盘
- 历史导出 Excel / 检查报告 / 修正清单 → 不覆盖
- 仅允许依赖**当前版本**的底层逻辑文档与 `scripts/` 共享代码

唯一例外：用户**显式**要求"参考历史样例 / 复用历史参数"时，且必须在概览中记录引用来源。

## 8. 维护说明

- 本 skill 内的"计数/编号"以运行时模块为准（确认项、规则、主题），勿手工更新
- 需手动更新的情况：
  - 流程步骤数量变化（如 10 步变 9 步）
  - 入口函数改名（如 `dispatch()` 改名）
  - 输出路径规范变更
- 知识库文档更新后，仅检查"必读清单"中相对路径是否仍有效，路径失效时修订 `{KB_ROOT}/skill_index.md`
- skill 与知识库版本同步：知识库 `_历史变更.md` 记录时，若涉及流程变化，需同步修订本 SKILL.md
- 性能优化共享入口改名/新增时，需同步修订 `references/performance_optimization.md` 的 §2 唯一共享入口对照表
- **修订记录**：2026-09-23 — 统一「常识」查询顺序（§0.1.7 改为"先《权威事实清单》→ 再《基础常识定期更新文档》"，与 §0.5.2 及 `references/anti_hallucination.md` 一致）
- **修订记录**：2026-09-23 — 新增「样例数据检查」前置环节：§2 增加 Step 2 后置说明、§2.1.3 增加 [Phase 4]/[Phase 5]、§2.1.6 增加样例说明、§3.1 增加速查条目；对外部共享模块 `scripts/sample_data_check.py` 与 `dispatch(sample_mode=...)`

- **修订记录**：2026-10-09 — 审计同步统一引导示例与常识读取顺序；依据《权威事实清单.md》§〇及《数据提取规范》的 kb_path 引导纪律（CHG-20261009-005）。
- **修订记录**：新增 §0.6 口径护栏红线：代销/销售对象类字段必须复用 `export_purchase` 共享入口（内置 `validate_sql_no_is_initial_main_flag_filter`），任务专属脚本自写 SQL 会绕过该护栏；附交付前 grep 自检与新规则编号实扫要求。
- **修订记录**：2026-11-12 — 新增 §0.7 服务器侧连库补充（主人指令：服务器**只能用 OPENVPN**；凡连智评库**必须先读知识库文档 + 用本技能操作**）+ `references/server_conn.md`（四道坎、凭据注入、连通性验证代码）。历史修正：旧记录「云服务器连不上智评库」经实测**证伪**（实为缺 locale / 凭据 / 连接模式 / 解释器，非网络不可达）。
