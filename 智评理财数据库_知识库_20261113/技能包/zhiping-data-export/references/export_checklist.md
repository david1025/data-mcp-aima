# 导出 Skill 速查清单

> **用途**：zhiping-data-export skill 加载时的快速参考。运行时具体值以 `{KB_ROOT}/scripts/` 下运行时模块为准。
> **路径基准**：本清单中"路径列"相对 `{KB_ROOT}/`。
> **交互渠道桥接（2026-10-13）**：本清单及知识库文档中的历史措辞 **AskUserQuestion = `cyd-interactive-confirm` 本机确认弹窗**（右下角无边框小窗、一屏全量、条件实时折叠、第二区最终确认、follow-up 追加轮）；调用方式见 SKILL.md §2.1.3，确认来源/门禁纪律不变。

---

## 1. 必填确认项（MANDATORY_ITEMS，数量以运行时为准）— 含选项与推荐项

定义于 `{KB_ROOT}/scripts/confirmation_checklist.py`，任何导出任务执行前**必须全部确认**。

> **v2.1.38 安全加固**：已移除 `--yes`/`auto_register_defaults` 自动确认通道。未确认项不会自动采用默认值。
> **v2.2 交互规范**：每项必须通过确认弹窗向用户确认，禁止只提供 1 个选项，推荐项标记"（默认推荐）"。
> **v2.3 渠道迁移（2026-10-13）**：确认弹窗由 `cyd-interactive-confirm` 技能承载（一屏全量 + 每题末位"其他（自行输入）"+ 提交即生效并立即关窗）；本清单下文出现的 AskUserQuestion 均指该弹窗。

### 1.1 确认项清单与选项

| # | 确认项 | 选项来源（confirmation_checklist.py 的 content 字段） | 推荐项（label 后缀"（推荐）"） |
|---|--------|------------------------------------------------------|------|
| 1 | 产品维度 | ①子产品维度（一行对应一个sub_id）<br>②母产品维度（一行对应一个product_id）<br>③用户自行输入 | ①子产品维度（推荐） |
| 2 | 基础排序方式 | **Group A**（基础信息/发行情况/成立情况/申赎情况）：<br>①登记编码升序+销售代码升序<br>②登记编码升序<br>③用户自行输入<br>**Group C**（固定费率/到期表现/净值数据/规模数据/指标计算）：<br>①登记编码升序+销售代码升序<br>②登记编码升序<br>③登记编码+销售代码+统计日期升序<br>④登记编码+统计日期升序<br>⑤用户自行输入 | ①登记编码+销售代码升序（推荐） |
| 3 | 唯一性检查字段组合 | **Group A**（基础信息/发行情况/成立情况/申赎情况）：<br>①登记编码+发行机构销售代码<br>②登记编码<br>③用户自行输入<br>**Group C**（固定费率/到期表现/净值数据/规模数据/指标计算）：<br>①登记编码+发行机构销售代码<br>②登记编码<br>③登记编码+销售代码+统计日期<br>④登记编码+统计日期<br>⑤用户自行输入 | ①登记编码+销售代码（推荐） |
| 4 | 唯一性检查统计日期类型 | 选择含"统计日期"的唯一性组合时触发：<br>①净值统计日期 ②货架统计日期 ③收益率统计日期 ④最大回撤统计日期<br>⑤规模统计日期 ⑥费率日期 ⑦投资周期开始日期 ⑧投资周期结束日期<br>**选择不含日期的组合（①或②）时此项自动跳过** | 按主题选择对应统计日期 |
| 5 | 导出项目名称 | 用户输入，2-50字符，中文/英文/数字/下划线/连字符 | 从任务内容推导建议名称（推荐） |
| 6 | 导出项目路径 | 默认 `./exports/{导出项目名称}/` | 默认路径（推荐） |
| 7 | 导出文件和检查文件名称 | 默认 `{导出项目名称}` | 与项目名称一致（推荐） |
| 8 | 存续产品模式 | ①统计日期存续：成立日≤统计日 AND (结束日为空 OR >统计日) AND ≠募集失败<br>②最新日期存续：同①但日期=当前日期<br>③统计区间存续：成立日≤区间结束 AND (结束日为空 OR >区间开始) AND ≠募集失败<br>④不限定日期但需要成立：仅≠募集失败<br>⑤不限定日期但需要已经成立：成立日≤统计日 AND ≠募集失败<br>⑥日期和状态不限制 | ①统计日期存续（推荐） |
| 9 | 是否需要新发、到期、成立区间确认 | ①启用：当任务含"X月新发/到期/成立"等区间语义时，追加独立区间条件<br>②不启用：仅靠存续状态过滤，无独立区间条件 | ②不启用（推荐） |
| 10 | 最终确认 | 汇总展示全部已确认参数，请用户做最终确认 | 确认执行 |

> **字段范围固定（2026-11-12 起）**：不再确认"字段范围"；所有导出统一为「基础信息 + 特定信息」（净值主题的特定信息即净值字段），固定口径见 `confirmation_checklist.FIXED_FIELD_SCOPE`。

### 1.2 选项构建规则（强制）

1. **读取选项**：从 `confirmation_checklist.py` 对应 `ConfirmationItem` 的 `content` 字段读取（`zhiping_adapter.py prepare` 自动预切分①②③）
2. **≥2 个选项**：禁止只提供 1 个选项，必须有替代方案；弹窗对每题**自动追加**"其他（自行输入）"单选+文本框，无需手工构造；无结构化选项的题目以开放式文本题呈现
3. **推荐标记**：代码库标注"默认"的选项 → label 加"（默认推荐）"后缀（`badge=default_recommend`），排第一；会话强信号项可加"（建议）"+理由
4. **选项描述**：description 必须包含业务含义说明
5. **锁定保护**：库生选项 `locked: true`，AI 不得删除/改 value（run 前与 `*.locked.json` 基线比对）

### 1.3 主题专项确认项

除通用必填项（`MANDATORY_ITEMS`）外，还需确认当前任务主题对应的专项确认项。专项项来源：

| 主题 | 专项确认项 | 来源文件 |
|------|-----------|---------|
| 存续规模 | 产品维度、规模口径、统计方式、追溯范围 | `存续规模导出底层逻辑.md` §3.1 + `confirmation_checklist.py` theme='存续规模确认项' |
| 净值数据 | 净值类型、净值日期获取方式、历史追溯范围 | `净值数据导出底层逻辑.md` + `confirmation_checklist.py` theme='净值数据确认项' |
| 固定费率 | 费率类型、费率日期获取方式 | `固定费率信息导出底层逻辑.md` + `confirmation_checklist.py` theme='固定费率信息确认项' |
| 其他主题 | 见对应底层逻辑文档 | `{KB_ROOT}/2、业务数据导出/<主题>/` |

> 专项确认项同样遵循 §1.2 的选项构建规则（≥2 选项 + 推荐标记 + 选项描述 + 末位"其他（自行输入）"）。

### 1.4 样例数据检查（最终确认后的前置环节，交互式单任务）

> **定位**：参数**全部确认（最终确认 CONFIRM）之后**、全量导出之前，追加的“是否需要样例数据检查”环节。
> **实现**：`{KB_ROOT}/scripts/sample_data_check.py`（决策/结论以**动态确认记录**写入 `confirmation_status`，不新增 `_ITEMS` 项）。

**流程**

```
[最终确认 CONFIRM]（弹窗第二区，样例出口与全量出口同屏，实时汇总全部已选）
  ├─ 选【确认执行·先导30条样例】→ dispatch(task, sample_mode=True, sample_rows=30)   # 仅前 30 条（_样例_ 产物，不生成检查报告）
  │     ↓ 第二个确认弹窗：样例数据是否正确？
  │          ① 正确 → dispatch(task)  全量导出
  │          ② 有误 → 暂停：不产出全量；follow-up 窗收集调整原因，等待会话重新发起
  └─ 选【确认执行·全量】→ dispatch(task)  全量导出
  （提交后 20 秒宽限内可在原窗点【修改答案】撤回）
```

**登记方式（必须经 cyd-interactive-confirm 弹窗由用户主动选择，禁止脚本预置为 user）**

| 环节 | 记录项名 | 取值 | 登记调用 |
|------|---------|------|---------|
| 决策 | `样例数据检查` | `yes` / `no` | `sample_data_check.record_decision('yes'/'no')` |
| 结论 | `样例数据检查结果` | `approved` / `rejected` | `sample_data_check.record_verdict(True/False, note=...)` |

**门禁（`sample_data_check.check_sample_gate` / `assert_sample_gate`，dispatch 自动执行）**

- 样例导出阶段（task 带 `__sample_rows__` 标记）→ 放行（样例自身不被拦）。
- 未登记决策：交互式（`require_user_source=True`）→ **阻断**（必须先问用户）；批量/脚本 → 放行（按不启用）。
- 决策=否 → 放行；决策=是 → **须结论=无误**才放行，否则抛 `SampleNotVerifiedError`（暂停）。

**输出与口径**

- 样例产物文件名：`{base}_样例{ext}`（如 `任务1_xxx_20260630_导出_143022_样例.xlsx`），**不覆盖**全量产物。
- 样例与全量走**同一取数与字段处理管线**（样例=真实输出的前 N 条前缀）；样例模式**关闭数据检查与参考 sheet**（仅用于目视核对）。
- 样例阶段查询范围与全量一致（保证前缀一致性），其价值在于**在错误参数下不产出全量产物与检查报告**，提前暴露口径/字段问题。

---

## 2. 存续产品模式（survival_type）

定义于 `{KB_ROOT}/scripts/confirmation_inference.py::SURVIVAL_MODES` + `new_issue`（数量以运行时为准）：

| 模式                | 触发关键词    | 判定逻辑                                                          |
| ------------------- | ------------- | ----------------------------------------------------------------- |
| point               | "存续"        | 成立日 <= 统计日期 AND (结束日为空 OR > 统计日期) AND != 募集失败 |
| point_today         | "当前/最新"   | 同 point，A = CURRENT_DATE                                        |
| range               | "区间/期间"   | 成立日 <= B AND (结束日为空 OR > A) AND != 募集失败               |
| no_date_founded     | "已成立"      | 仅 != 募集失败                                                    |
| no_date_established | "截至X已成立" | 成立日 <= 统计日期 AND != 募集失败                                |
| no_filter           | "全部/所有"   | 无 WHERE 条件                                                     |
| new_issue           | "新发"        | 募集开始日期属于 [A, B]                                           |

---

## 3. 任务分类路由表（TASK_CATEGORY_MAP）

定义于 `{KB_ROOT}/scripts/batch/task_router.py`，适配器位于 `{KB_ROOT}/scripts/batch/adapters/`。

> 任务分类的**类别清单、编号与适配器绑定一律以运行时 `task_router.TASK_CATEGORY_MAP` 与 `scripts/batch/adapters/` 目录实测为准，本文件不再列举具体分类（避免快照滞后）**；各分类对应的主题 `导出底层逻辑文档` 见 `./2、业务数据导出/<主题>/`。

> 现金管理类不作为独立任务分类路由，而是 `investment_type=5` 的特殊处理分支（`./2、业务数据导出/现金管理类/`）。

---

## 4. 输出路径与文件命名（规范 37/37.1/38/39）

### 4.1 路径结构

```
exports/{项目名称}/
├── {export_name}_导出_{timestamp}.xlsx
├── {export_name}_导出_{timestamp}_概览.md
├── {export_name}_检查_{timestamp}.md
├── {export_name}_检查附表_{timestamp}.xlsx
├── {export_name}_修正清单_{timestamp}.xlsx
├── {YYYYMMDD_HHMMSS}.txt
├── run_task*.py / _tmp_*.py / _diag*.py
└── 分sheet页检查报告/                # 仅多 Sheet 时存在
```

### 4.2 命名格式

| 文件类型     | 命名格式                                      |
| ------------ | --------------------------------------------- |
| 导出文件     | `{export_name}_导出_{timestamp}.xlsx`       |
| 概览 MD      | `{export_name}_导出_{timestamp}_概览.md`    |
| 汇总检查报告 | `{export_name}_检查_{timestamp}.md`         |
| 检查附表     | `{export_name}_检查附表_{timestamp}.xlsx`   |
| 修正清单     | `{export_name}_修正清单_{timestamp}.xlsx`   |
| 分项检查报告 | `{export_name}_{sheet_name}_{timestamp}.md` |

### 4.3 文件夹命名（规范 38）

允许中文/英文/数字/下划线/连字符，长度 2-50 字符，自动移除 `\/:*?"<>|` 等非法字符。

### 4.4 任务专属代码（规范 37.1，强制）

`scripts/` 为仓库唯一代码目录（通用框架 + 批量框架 + 主题标准模块）。
任务专属单次代码（`run_task*`、`_tmp_*`、`_diag*`、`diagnose*`、`_smoke_*`）必须存入：

- 批量测试任务 → `{KB_ROOT}/6、批量测试/测试数据/<主题>/<任务N、任务名称>/`
- 单次独立任务 → `{KB_ROOT}/exports/{项目名称}/`

**严禁**放入 `scripts/`、`{KB_ROOT}/` 根目录、`{KB_ROOT}/tests/` 根目录。
违反者由契约测试 `tests/test_r100_task_code_location.py` 拦截。

---

## 5. 机构类型关键词（ORG_TYPE_KEYWORDS）

定义于 `{KB_ROOT}/scripts/batch/task_router.py::ORG_TYPE_KEYWORDS`。

### 5.1 含"理财"的机构（理财子）

| 关键词                                                  | bank_classification | 说明            |
| ------------------------------------------------------- | ------------------- | --------------- |
| 国有理财公司 / 国有理财 / 国有行理财子                  | 1                   | 国有行理财子    |
| 股份理财公司 / 股份制理财公司 / 股份理财 / 股份行理财子 | 2                   | 股份行理财子    |
| 城商理财公司 / 城商理财 / 城商行理财子                  | 3                   | 城商行理财子    |
| 农商理财公司 / 农商理财 / 农商行理财子                  | 4                   | 农商行理财子    |
| 合资理财公司 / 合资理财 / 合资行理财子                  | 5                   | 合资行理财子    |
| 理财公司（泛指）                                        | 1-5                 | 全部 5 类理财子 |

### 5.2 含"银行/行"的机构（银行本体）

| 关键词       | bank_classification | 说明         |
| ------------ | ------------------- | ------------ |
| 国有银行     | 6                   | 国有银行     |
| 股份制银行   | 7                   | 股份制银行   |
| 城商行       | 8                   | 城商行       |
| 农商行       | 9                   | 农商行       |
| 外资银行     | 10                  | 外资银行     |
| 农村合作联社 | 11                  | 农村合作联社 |

### 5.3 全市场

关键词 `全市场 / 所有 / 银行 / 全部银行` → `valid=1` 全部（不过滤 bank_classification）。

> **关键规则**：含"理财"的关键词专指理财子（不含母行），含"银行/行"的关键词专指银行本体（不含理财子）。SQL 中 bank_classification 必须用数字 IN，不能用字符串 IN。
>
> ⚠️ 关键词**数量**一律以运行时 `task_router.ORG_TYPE_KEYWORDS` 为准，禁止手写。

---

## 6. 数据完整性校验 IC-1~IC-5（v2.9，v3.1 修订）

实现于 `{KB_ROOT}/scripts/data_integrity_checker.py`：

| 编号               | 检查项                          | 说明                                                                 |
| ------------------ | ------------------------------- | -------------------------------------------------------------------- |
| IC-1               | 存续过滤校验                    | 待查产品 SQL 是否应用`survival_type`（point/range/no_filter 例外） |
| IC-2               | 去重键校验                      | 唯一性字段组合是否合理                                               |
| IC-3               | 字段命名校验                    | 列名中文化、空值填充是否符合白名单                                   |
| IC-4               | 关键字段非空校验                | 必填字段是否有空值                                                   |
| IC-5               | 表头元数据校验                  | 必填表头是否存在                                                     |
| DI-CONSISTENCY-001 | 募集情况一致性校验（v1.1 新增） | 未成立产品带日期/规模 → minor                                       |

> **"未成立"（=1）不属于存续过滤范畴**（存续判定仅排除募集失败=5）：未成立产品带成立日期/规模属底层数据矛盾，由募集情况一致性校验提示，**不得**判定为"存续过滤未应用"（v3.1 修订）。

---

## 7. 范围下沉规范（v3.0 强制）

实现于 `{KB_ROOT}/scripts/scoped_query_builder.py`：

- `build_product_scope_sql(org_ids, survival_type, target_date, date_range, field_filters, ...)`
- `build_org_scope_sql(org_ids, bank_classification)`

**所有**用户确认的过滤条件（机构/存续/风险等级/投资性质等）必须**全部下沉到 SQL**，禁止：

- ❌ `SELECT * FROM lh_dc_wealth_sub_product WHERE valid=1` 全量加载
- ❌ 先全量加载再 Python 层过滤的反模式

效率提升示例：

| 场景                    | 优化前                    | 优化后                 | 提升倍数 |
| ----------------------- | ------------------------- | ---------------------- | -------- |
| 城商理财公司 + 时点存续 | 10万+ sub_id → 100+ 批次 | ~3000 sub_id → 3 批次 | ~30x     |
| 全市场 + 风险等级 3     | 10万+ sub_id → 100+ 批次 | ~2万 sub_id → 20 批次 | ~5x      |

---

## 8. 历史任务隔离机制（§15 硬性规定）

| 隔离对象     | 技术实现                                             | 实现位置                               |
| ------------ | ---------------------------------------------------- | -------------------------------------- |
| 确认注册项   | `clear_confirmed_registry()` 每次任务初始化时清空  | `scripts/export_task_initializer.py` |
| 历史确认复用 | Agent 不调用`load_confirmations()`（v2.1.39 起）   | `scripts/batch/agent.py`             |
| 历史样例     | `reference_historical=False` 默认不读取历史样例（规范 36） | `init_export_task()`                 |
| 任务专属代码 | 与导出结果同目录落盘                                 | `scripts/path_manager.py`            |
| 执行上下文   | 任务级日志定向到当前任务`output_dir`               | `task_router` / `batch_runner`     |
| 输出隔离     | 写入`exports/{项目名称}/` 独立目录                 | `path_manager.py`                    |

---

## 9. Python/pandas 版本动态适配（v2.9，DeepSeek 修复）

实现于 `{KB_ROOT}/scripts/version_compat.py`：

- `get_pandas_version()`：检测 pandas 版本
- `is_string_like_dtype(series)`：兼容 `object` / `str` / `string` 三种字符串 dtype

**强制**：所有 dtype 判断逻辑必须通过 `is_string_like_dtype()`，禁止散落 `dtype == 'object'`。

---

## 10. 任务计时规范（v2.8）

| 字段         | 格式                               |
| ------------ | ---------------------------------- |
| 任务开始时间 | `YYYY-MM-DD HH:MM:SS`            |
| 任务结束时间 | `YYYY-MM-DD HH:MM:SS`            |
| 任务用时     | 时分秒形式（剔除用户确认等待时间） |

**展示位置（3 处强制）**：

1. 导出概览 sheet "三、核心信息"
2. 检查报告头部（报告版本信息之后）
3. AI 对话回复（用 `task_timing.get_current()` 读取）

实现：`{KB_ROOT}/scripts/task_timing.py`
入口：`mark_task_start()` / `begin_confirmation_wait()` / `end_confirmation_wait()` / `mark_task_end()` / `get_current()`

---

## 11. 批量测试任务管理表（关键读取约定）

- 文件路径：`{KB_ROOT}/6、批量测试/智评理财数据库_测试任务管理表.xlsx`
- 读取公式值**必须**用 `openpyxl.load_workbook(path, data_only=True)`，否则会拿到公式字符串
- 用户录入完毕后需在 Excel 中保存一次，确保公式值被缓存

### 11.1 任务清单列结构

黄色底色（用户录入）：序号/任务分类/任务主题/任务内容/导出文件路径
蓝色底色（系统回填）：开始时间/结束时间/用时/产品数量/数据行数/sheet数量/导出文件路径/导出文件名称/检查文件名称/任务状态/执行Agent

### 11.2 任务状态

下拉：待执行 / 执行中 / 已完成 / 异常

### 11.3 并行执行

`batch_runner.py` 默认 3 Agent 并行（`--agents N` 可调），通过全局锁 `claim_next_task()` 实现领取互斥。任务执行失败不重试，直接标记"异常"。

---

## 12. 表白名单与范围外确认（规范 48，强制）

> **白名单唯一数据源**：`{KB_ROOT}/1、数据库介绍/MySQL_表清单.md` 正文分组；
> 运行时权威 `{KB_ROOT}/scripts/table_whitelist.py`（数量以模块运行时统计为准，禁止手写）。

### 12.1 红线

1. **只用白名单表**：写 SQL 前先查《MySQL_表清单》+ 主题 `导出底层逻辑.md`；
   禁止按表名相似度 / 物理库存量 / `information_schema` 检索结果选表。
2. **运行时护栏**：`scripts/mydb_module.py::_guard_sql` 对全部执行入口前置阻断，
   超范围即抛 `table_whitelist.OutOfScopeTableError`（系统库 `information_schema` 等豁免）。
3. **范围外表逐次确认**：`AskUserQuestion` 逐次确认 → `table_whitelist.set_allowed_override([...])`
   → 写入 `product_scope['approved_out_of_scope_tables']` 留痕。
4. **导出后强校验**：检查规则 **R095**（critical）逐表核对，命中即阻断交付；
   `approved_out_of_scope_tables` 中已登记的范围外表视为已确认放行。
5. **不可自行放宽**：仅指标计算引擎链路（`lc_product*` / `bs_*` 等录入库源表）由引擎入口
   `calculator_runner.ensure_index_calculate_path()` 显式豁免；其余一律不得关闭护栏。

### 12.2 典型禁止表

| 类别 | 示例 |
|------|------|
| 库内中间/加工表 | `middle_*`（如 `middle_latest_max_drawdown`） |
| 录入库原始表 | `lc_product*` / `bs_*` / `app_lc_product` / `sys_dict_data` |
| 物理库其他表 | `lh_dc_wealth_investment` 下未被表清单收录的表 |

### 12.3 反例

误取 `middle_latest_max_drawdown`（不在表清单内）→ 正确表 `lh_dc_wealth_max_drawdown_{年份}`：
口径（最新快照 vs 按日全历史）、单位（已×100 vs 原始小数，BP 应×10000）、覆盖面、统计时点全错。

---

## 13. 修订记录

| 日期       | 版本 | 变更                                              |
| ---------- | ---- | ------------------------------------------------- |
| 2026-08-09 | v1.0 | 新建速查清单（基于 AI 导出任务执行流程指南 v3.1） |
| 2026-08-12 | v1.1 | 确认项清单增加选项详情与推荐项标记；增加选项构建规则（强制 2-4 选项 + 推荐标记） |
| 2026-09-16 | v1.2 | 新增 §12 表白名单与范围外确认（规范 48）：白名单唯一数据源、运行时护栏（`mydb_module._guard_sql`）、范围外逐次强制确认放行、检查规则 R095 强校验 |
| 2026-09-20 | v1.3 | 动态数量去硬编码：必填确认项/存续模式/任务分类/机构类型关键词/基础字段/任务清单列数一律改指针式（以运行时注册表为准），§3/§5 表标注为快照 |
| 2026-09-23 | v1.4 | §3 删除具体任务分类编号表（快照仅 11 类、运行时 16 类），改为指针式：任务分类以运行时 `task_router.TASK_CATEGORY_MAP` 与 `scripts/batch/adapters/` 为准 |
| 2026-09-23 | v1.5 | 新增 §1.4 样例数据检查（最终确认后的前置环节）：决策/结论登记、门禁口径、`_样例_` 产物与口径说明（实现于 `scripts/sample_data_check.py`，dispatch 自动执行门禁） |
