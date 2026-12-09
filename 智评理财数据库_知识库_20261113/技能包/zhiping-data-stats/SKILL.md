---
name: zhiping-data-stats
description: "智评理财数据库数据统计 skill。基于数据底稿执行描述/分布/加权统计，经强制排序与多表布局输出统计 Excel；统计维度、排序秩序、加权方式、布局均由运行时注册表驱动，可持续扩展。Invoke when user asks to run data statistics, aggregate/distribution/weighted stats, ranking, or produce statistics tables over exported wealth-management data."
---

# 智评理财数据统计

智评理财数据库的**数据统计**统一入口。在 zhiping-data-export 产出的数据底稿之上，执行描述统计 / 分布统计 / 加权统计，经**强制排序选择**与**多表布局选择**后，输出统一的统计表 Excel。

> **交互渠道桥接声明（2026-10-13）**：Trae 原生 AskUserQuestion 已下线。本文件及知识库文档中的历史措辞
> **"AskUserQuestion"一律指 `cyd-interactive-confirm` 技能的本机确认弹窗**（右下角小窗、一屏全量、每题末位
> "其他（自行输入）"、20 秒宽限可改、矛盾时 follow-up 追加轮；命令
> `python C:\Users\崔彦达\.agents\skills\cyd-interactive-confirm\scripts\launch_confirm.py`）。
> 统计的三类强制确认（底稿来源/加权/排序/布局）纪律不变，选项仍以运行时注册表为准。

统计链路：**前置流程（底稿检测 + 导出触发）→ 核心统计算法 → 结果验证 → 强制排序 → 表格式布局落盘**，全部复用 `scripts/` 下的统计共享模块。

> **扩展友好设计（关键）**：本 skill 的一切"数量"（统计维度、默认排序秩序、加权方式、多表布局、统计指标）**均以运行时注册表为准，不在本 skill 内硬编码**。后续需求增加时，只需在对应脚本注册一个条目 + 添加一个处理模块，**无需改写本 SKILL.md**。详见「第 6 节 持续扩展机制」。

## 0. 前置条件（首次使用必做）

1. 找到知识库根目录，优先级：
   - 环境变量 `ZHIPING_KB_ROOT`
   - 默认路径：`e:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\智评理财数据库`
   - skill 内存常量 `KB_ROOT`
2. 读取最新必读清单：`{KB_ROOT}/skill_sync_manifest.json`
   - 取 `skills["zhiping-data-stats"].required_docs` 全部路径（必读文档，含统计底层逻辑）
   - 取 `skills["zhiping-data-stats"].required_code` 全部路径（必读代码）
3. 按需追加读取：涉及具体统计主题时，追加读取对应主题 `底层逻辑.md`；涉及字段字典时追加读取 `{db}_字典.md`
4. Python 环境：`requirements.txt` 依赖已装（pandas / openpyxl / numpy）
5. 同步性验证（可选）：`python {KB_ROOT}/tools/check_skill_sync.py` 应返回 OK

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

**8. 性能红线（取数复用共享入口）**
取数一律复用 export 侧**唯一共享入口**（如 `scoped_query_builder.build_product_scope_sql`、`data_extraction_utils.query_by_sub_ids`、`year_table_lookback.*` 等）；**禁止自建 SQL、禁止大 `IN`、禁止相关子查询**。

## 0.2 数据来源红线（外部数据隔离，红线）

> **本 skill 涉及的全部数据必须来自智评数据库对接数据**（MySQL 8 库 + ES 索引，清单以运行时为准），不得掺入互联网数据。

1. **禁止联网取数**：不得调用 `WebSearch` / `WebFetch` / 浏览器 / 爬虫 / 第三方数据平台接口，获取**任何会进入本 skill 产物**的数据。
2. **禁止模型知识补全**：不得凭记忆、常识或推断填写业务值（尤其是产品名、机构名、登记编码、收益率/规模/费率等数值）。
3. **禁止与库数据混排**：互联网来源的数据**一律不得**与库数据混排（不得进入底稿 / 报告 / 附表的任何数据列）——即使只是"补一列做对照"也不允许。
4. **库外即停**：所需数据在对接数据源中确实缺失时，**必须停下并 `AskUserQuestion`** 告知用户"对接数据源无此数据"，由用户决定处置；**严禁"先联网补上再说"或"边补边猜"**。

**先例依据**：`{KB_ROOT}/0、治理总控/联信智评公司问答强制纪律.md`（禁止联网搜索、禁止用自身知识补全）。

> 完整条款与处置流程见 `zhiping-data-export/references/data_source_guard.md`。

## 1. 触发场景

- 用户提出"统计一下这批理财数据"，或"做风险等级/投资性质分布"，或"算收益均值/中位数/加权"
- 用户提出"把这些统计结果排序展示"，或"多个统计表怎么排布"
- 用户给出「数据底稿」或「统计维度 + 统计指标 + 排序 + 布局」的诉求
- 用户要求对已导出数据做量化度量/聚合/排名并出统计表

> **与 zhiping-data-export 的分工**：缺少数据底稿时，本 skill 触发 `zhiping-data-export` 生成底稿；本 skill 只负责"统计 + 排序 + 布局"，不负责原始查询导出。

> **底稿来源强制纪律（v1.4，覆盖全部业务主题，不可绕过）**：统计底稿**必须先经 zhiping-data-export 标准导出**（`*_导出_{14位时间戳}.xlsx` 且含 `数据底稿` sheet，provenance='export'）。`ensure_data_draft` / `run_statistics` **默认 `require_export_provenance=True`**：注入的无来源 DataFrame、手写 SQL 构造的底稿一律不放行，抛 `DraftNotReadyError`。
> 收到 `DraftNotReadyError` 后须按 `e.trigger` 走 zhiping-data-export 标准链路产出底稿再回填统计。dispatch 任务分类以运行时 `task_router.TASK_CATEGORY_MAP` 为准；`2、业务数据导出/` 下的业务主题目录**以实际目录为准**，其中产品系列（一级/二级系列）、现金管理类、净值指标补充计算等以扩展字段/子能力方式挂靠既有标准主题（如系列随基础产品信息经 `_exec_basic_info`+`enrich_product_series` 输出）。任何主题都**不得**以手写 SQL 兜底；主题缺标准入口时正确动作是先补适配器/权威导出入口。
> **红线（禁止）**：脚本内建库连接 / `SELECT` 窄字段构造统计底稿；复制 exports/ 历史坏样例（已归档至 `exports/_坏样例归档/`）。仅受控算法单测可显式传 `require_export_provenance=False`。

## 2. 标准执行流程

```
[Step 0] 统计底稿来源选择（cyd-interactive-confirm 弹窗强制二选一，见 §2.7 底层逻辑）
          ├─ ① 统计已有数据：引用既有标准导出产物（is_export_artifact，含数据底稿 sheet）
          └─ ② 当前现导出后统计：先走 zhiping-data-export 标准链路现导，产物须经
                is_full_export_artifact 校验（数据底稿 + 导出概览 + 声明页 三 sheet 齐全）再统计
[Step 1] 数据底稿检测（detect_data_draft）
[Step 2] 底稿就绪判定（ensure_data_draft）
          ├─ 有底稿 → 加载 DataFrame
          └─ 无底稿 → 触发 zhiping-data-export 技能生成底稿，再回填
[Step 3] 核心统计（stat_engine：求和/计数/中位数/均值/众数/分布/加权）
[Step 4] 加权统计确认（confirm_weighted_stat：加权方式/权重来源/计算逻辑）
[Step 5] 统计结果验证（verify_stat_result / verify_stat_series）
[Step 6] 强制排序选择（confirm_sort_selection：a 高→低 / b 低→高 / c 默认秩序）
[Step 7] 统计表格式与多表布局（write_stat_tables：分sheet / 横向间隔3空列 / 纵向间隔3空行）
[Step 8] 落盘与回复（输出统计分析 xlsx + 关键结果摘要）
```

完整细节见：`{KB_ROOT}/3、导出数据统计/导出数据统计底层逻辑.md`（主流程 + 伪代码）+ `{KB_ROOT}/3、导出数据统计/第三部分_导出数据统计.md`（框架）。

## 3. 统计维度与指标（运行时注册表为准）

| 类别 | 注册表 / 模块 | 说明 |
|------|--------------|------|
| 默认排序秩序 | `stat_sort_rules.py::DEFAULT_ORDER_RULES` | 风险等级 / 投资性质 / 投资性质二级 / 开放类型 / 币种 / 最短持有期限（维度数与清单以 `DEFAULT_ORDER_RULES` 为准） |
| 风险等级别名 | `stat_sort_rules.py::_RISK_ALIAS` | 一级/1级/1/低风险 等同义归一 |
| 加权方式 | `stat_engine.py::WEIGHT_METHOD_*` | uniform / user / column / frequency |
| 多表布局 | `stat_table_format.py::LAYOUT_OPTIONS` | separate_sheets / horizontal / vertical |
| 基础统计指标 | `stat_engine.py` | sum/count/mean/median/mode/min/max/range/variance/std/quantile |

> 以上清单为**快照**。实际可用维度 / 布局 / 加权方式以运行时读取为准，新增即扩展。

## 4. 确认项交互规范（强制，不可跳过）

> **核心原则**：涉及**加权统计**、**排序方向**、**多表布局**时，AI **必须**通过 `cyd-interactive-confirm` 弹窗逐项向用户确认（一屏全部展示），不得自行推断默认。此三类为统计链路的"强制确认项"（另有 Step 0 底稿来源二选一同样强制）。弹窗命令：`launch_confirm.py run --payload <json>`，payload 按 `cyd-interactive-confirm` schema 构造，选项取自下列运行时注册表；退出码 3（取消）/4（超时）必须停止。

### 4.1 加权统计确认（confirm_weighted_stat）

必须明确三要素，缺一不可：

| 确认项 | 取值 | 说明 |
|--------|------|------|
| 加权方式 | `uniform` / `user` / `column` / `frequency` | ① 均匀 ② 用户逐一权重 ③ 数据列权重 ④ 频次权重 |
| 权重来源 | `user` / `data` / `auto` | 用户输入 / 底稿字段 / 自动推导 |
| 计算逻辑 | 字符串 | 必填，用于审计与核对 |

> **红线**：未确认即拒绝计算，抛出 `WeightedStatConfigError`；用户权重缺失时不自动代填默认权重。

### 4.2 排序方向确认（confirm_sort_selection）

三选一，用户必须明确：

- a) 从高到低排序（需指定排序列）
- b) 从低到高排序（需指定排序列）
- c) 默认排序方式（按维度秩序，如风险等级一级→五级）

> 所有排序一律**空值置尾**（`apply_sort` 统一 `na_position='last'`）。

### 4.3 多表布局确认（confirm_table_layout）

- a) 分置于不同 sheet 页
- b) 同一 sheet 横向铺开，表间间隔 3 个空白列
- c) 同一 sheet 纵向铺开，表间间隔 3 个空白行

### 4.4 选项构建规则（强制）

1. 从对应脚本注册表读取全部选项（`WEIGHT_METHOD_OPTIONS` / `SORT_DIR_OPTIONS` / `LAYOUT_OPTIONS`），按 `cyd-interactive-confirm` payload schema 构造一屏问题；
2. 每题 ≥2 个选项，选项 `description` 含业务含义；弹窗自动追加末位"其他（自行输入）"文本框，**禁止只提供 1 个选项**；
3. 代码库标注"默认/推荐"的选项加"（默认推荐）"后缀（`badge=default_recommend`）并置于第一位；会话有强信号时可加"（建议）"+理由；
4. 答案信封（answers.json）在任务脚本中经 `user_confirmation_context()` 注册为 `source='user'`，随后按 §5 代码入口执行统计；注册纪律与导出链路一致。

## 5. 代码入口

```python
import importlib.util, os, sys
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

from stat_pipeline import run_statistics, ensure_data_draft, DraftNotReadyError
from stat_sort_rules import confirm_sort_selection, apply_sort
from stat_table_format import StatTable, confirm_table_layout, write_stat_tables, LAYOUT_VERTICAL
from stat_engine import confirm_weighted_stat, stat_mean, stat_distribution, WeightSpec

# 1) 前置：底稿就绪（无底稿则触发 zhiping-data-export）
try:
    draft = ensure_data_draft(context, draft_path=None)   # 仅接受标准导出产物(provenance='export')；注入 df 将抛 DraftNotReadyError
except DraftNotReadyError as e:
    # 2) 按 e.trigger 走 zhiping-data-export 标准链路（dispatch / 主题权威导出入口，如业绩比较基准=export_benchmark_summary），产出标准底稿后用其路径回填
    draft = ensure_data_draft(context, draft_path=e.trigger.suggested_path,
                              export_trigger_fn=export_fn,
                              require_export_provenance=True)
df = draft.df

# 3) 核心统计 + 加权确认
distribution = stat_distribution(df['风险等级'])
weighted = confirm_weighted_stat(default_method='uniform')      # 强制确认后计算
mean = stat_mean(df['规模(万元)'])

# 4) 强制排序 + 布局确认，落盘
sel = confirm_sort_selection(dimension='风险等级', default_sort_col='数量')
layout = confirm_table_layout(default=LAYOUT_VERTICAL)
tables = [StatTable(title='风险等级分布', df=dist_df, remark='备注：空值置尾')]
path = write_stat_tables(tables, layout, '统计分析.xlsx')
```

> 单条链路也可直接用编排入口：`run_statistics(context, sort_selection=sel, layout=layout, output_path=...)`。

## 6. 持续扩展机制（后续不断增加的情况）

统计能力按"注册表 + 模块"分层，**新增能力只加注册表条目与处理模块，不改本 SKILL.md**：

| 想新增… | 操作（只在 scripts/ 改） | 需要同步 |
|--------|--------------------------|----------|
| 一个新的**默认维度秩序**（如"募集方式"） | 在 `stat_sort_rules.py::DEFAULT_ORDER_RULES` 加一个键值 | 无需改 skill |
| 一种新的**加权方式** | 在 `stat_engine.py` 增加 `WEIGHT_METHOD_*` + 权重解析分支 + `WEIGHT_METHOD_OPTIONS` 条目 | 无需改 skill |
| 一种新的**多表布局** | 在 `stat_table_format.py::LAYOUT_OPTIONS` 加条目并实现 `_write_<layout>` | 无需改 skill |
| 一个新的**统计主题**（如"机构分布"） | 在 `stat_engine.py` 增加统计函数，或新增 `stat_<xxx>.py` 并登记 | 更新 `skill_sync_manifest.json` 的 `required_code` |
| 一个新的**导出主题**（先出底稿再统计） | 复用 `zhiping-data-export`，本 skill 无需改 | 无 |

**扩展约定**：
- 统计模块统一放 `scripts/`，命名 `stat_*.py`，遵循 `importlib.util + kb_path` 统一引导；
- 统计表统一用 `StatTable` 结构 + `write_stat_tables` 落盘，保证样式/布局一致；
- 新增指标必须配套单元测试（并入 `scripts/test_stat_engine.py`）；
- 任何"计数/编号"（维度数、布局数、加权方式数）以运行时注册表为准，**勿在本 skill 内手写固定数字**。

## 7. 维护说明

- 本 skill 内的计数以运行时注册表为准，勿手工更新（含任务分类数、主题目录数、排序维度数等）；
- 知识库统计逻辑文档或共享模块改名/移位后，仅检查 `skill_sync_manifest.json` 中 `zhiping-data-stats.required_docs/required_code` 相对路径是否仍有效，路径失效时修订 manifest 并重跑 `python {KB_ROOT}/tools/skill_manifest_builder.py`。
- **修订记录**：2026-09-23 — 新增「§0.2 数据来源红线（外部数据隔离）」与「§0.1 性能红线（取数复用共享入口）」

- **修订记录**：2026-10-09 — 审计同步统一引导示例与常识读取顺序；依据《权威事实清单》§〇及《数据提取规范》的 kb_path 引导纪律（CHG-20261009-005）。
