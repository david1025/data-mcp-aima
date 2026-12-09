---
name: zhiping-data-check
description: "智评理财数据库数据检查 skill。对已存在的导出文件（xlsx/csv）执行独立数据检查/核验/出报告。运行时注册规则（规则数量以 `check_rules.list_rules()` 运行时为准），覆盖完整性/格式/值域/一致性/业务逻辑/合规/数据冲突等维度，支持豁免名单机制。Invoke when user asks to check, validate or audit an existing export file (NOT for re-exporting)."
---

# 智评理财数据检查

对**已存在**的导出文件执行独立数据检查的唯一入口。封装 8 步流程，自动调用运行时注册规则（数量以 `check_rules.list_rules()` 运行时为准），支持豁免名单机制。

> **交互渠道桥接声明（2026-10-13）**：本文件及知识库文档中的历史措辞 **"AskUserQuestion"一律指
> `cyd-interactive-confirm` 技能的本机确认弹窗**（右下角小窗、一屏问题、末位"其他（自行输入）"、
> 矛盾时 follow-up 追加轮）。检查链路中"缺口即停/库外即停/无对照不得自行确认"的红线语义不变——
> 需要用户裁决时改用弹窗逐项呈现，用户确认前不得继续。

## 0. 前置条件（首次使用必做）

1. **找到知识库根目录**，优先级：
   - 环境变量 `ZHIPING_KB_ROOT`
   - 默认路径：`e:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\智评理财数据库`
   - 写入 skill 内存中的常量 `KB_ROOT`
2. **读取最新必读清单**：`{KB_ROOT}/skill_sync_manifest.json`
   - 取 `skills["zhiping-data-check"].required_docs` 全部路径（必读文档）
   - 取 `skills["zhiping-data-check"].required_code` 全部路径（必读代码）
   - 按 manifest 标记的 `required_docs_conditional` 模板，按需追加读取
3. **读取规范文档**（manifest 必读）：`{KB_ROOT}/4、已有数据检查/AI数据检查执行流程指南.md`（版本以文档头部为准）+ `{KB_ROOT}/4、已有数据检查/第四部分_已有数据验证.md`（A1 规范）
4. **确认数据文件存在**（独立检查场景**不重新导出**）
5. **同步性验证**（可选）：`python {KB_ROOT}/tools/check_skill_sync.py` 应返回 OK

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

## 0.2 数据来源红线（外部数据隔离，红线）

> **本 skill 涉及的全部数据必须来自智评数据库对接数据**（MySQL 8 库 + ES 索引，清单以运行时为准），不得掺入互联网数据。

1. **禁止联网取数**：不得调用 `WebSearch` / `WebFetch` / 浏览器 / 爬虫 / 第三方数据平台接口，获取**任何会进入本 skill 产物**的数据。
2. **禁止模型知识补全**：不得凭记忆、常识或推断填写业务值（尤其是产品名、机构名、登记编码、收益率/规模/费率等数值）。
3. **禁止与库数据混排**：互联网来源的数据**一律不得**与库数据混排（不得进入底稿 / 报告 / 附表的任何数据列）——即使只是"补一列做对照"也不允许。
4. **库外即停**：所需数据在对接数据源中确实缺失时，**必须停下并 `AskUserQuestion`** 告知用户"对接数据源无此数据"，由用户决定处置；**严禁"先联网补上再说"或"边补边猜"**。

**先例依据**：`{KB_ROOT}/0、治理总控/联信智评公司问答强制纪律.md`（禁止联网搜索、禁止用自身知识补全）。

> 完整条款与处置流程见 `zhiping-data-export/references/data_source_guard.md`。

## 1. 触发场景

- 用户提供已存在的导出文件，要求"检查" / "核验" / "审计"
- 任务管理表中任务"已完成"后，用户要求"再核对一遍"
- 第三方文件（参考数据）需按规则验证
- **不适用**：需要重新导出数据 → 用 `zhiping-data-export` skill

## 2. 标准执行流程（8 步）

```
[Step 1] 接收检查任务与定位数据文件
[Step 2] 读取规范与代码清单（§1.2/§1.3）
[Step 3] 加载数据文件（data_check_analyzer._load_data_file）
[Step 4] 解析数据要求说明（CheckContext）
[Step 5] 执行检查规则（含豁免名单应用）
[Step 6] 生成检查报告（Markdown 主报告 + Excel 附表）
[Step 7] 异常分级与处置（critical 阻断 / medium 告警 / minor 记录）
[Step 8] 输出结论与留痕（合格 / 有条件合格 / 不合格）
```

完整细节见：`{KB_ROOT}/4、已有数据检查/AI数据检查执行流程指南.md`（v1.1，8 步流程 + 7 节规范）。

## 3. 关键规范速查

详见 `references/check_checklist.md`，包含：
- 规则编号与总数（**以运行时 `check_rules.list_rules()` 为准，禁止手写**）
- 异常三级分级（critical/medium/minor）
- 三态判定（不适用/通过/未通过）
- 豁免名单机制（v1.1）
- 数据缺陷修正边界（R025/R026）
- 底层逻辑文档约束（§0.1：先读后做/裁决链/不得擅自操作/缺口即停/改动留痕）
- 导出源表表白名单合规（R095，规范 48）
- 输出路径与文件命名

## 4. 输出规范

```
exports/{项目名称}/
├── {export_name}_检查_{timestamp}.md          # 汇总检查报告（与数据文件同目录）
├── {export_name}_检查附表_{timestamp}.xlsx    # 检查附表（与数据文件同目录）
├── {export_name}_修正清单_{timestamp}.xlsx    # 修正清单（如有）
└── 分sheet页检查报告/                          # 仅多 Sheet 时存在
```

> 检查报告与数据文件**必须同一文件夹**，禁止放到独立子目录。

## 5. 代码入口（推荐：data_check_analyzer.run_data_check）

```python
import importlib.util, sys, os
_KB = os.environ.get('ZHIPING_KB_ROOT', r'e:\AI\knowledge\cyd_knowledge\career\职业经验\数据库架构\智评理财数据库')

# 统一引导
_KB_PATH_FILE = os.path.join(_KB, 'scripts', 'kb_path.py')
_KB_PATH_SPEC = importlib.util.spec_from_file_location('kb_path', _KB_PATH_FILE)
if _KB_PATH_SPEC is None or _KB_PATH_SPEC.loader is None:
    raise ImportError(f'无法加载 kb_path: {_KB_PATH_FILE}')
_KB_PATH_MODULE = importlib.util.module_from_spec(_KB_PATH_SPEC)
sys.modules.setdefault('kb_path', _KB_PATH_MODULE)
_KB_PATH_SPEC.loader.exec_module(_KB_PATH_MODULE)
import kb_path  # noqa: E402

from data_check_analyzer import run_data_check

check_report = run_data_check(
    data_file_path='exports/某主题/某主题_导出_20260802.xlsx',
    requirement_spec='exports/某主题/数据要求说明.json',
    output_dir=None,        # None = 与数据文件同目录
    mode='standalone',      # 'auto'=导出后自动 / 'standalone'=独立检查
    enabled_rules=None,     # 白名单（None=全部启用）
    disabled_rules=None,    # 黑名单（None=不禁用）
    sheet_name=None,        # Excel 指定 sheet（None=自动选择）
    project_name='某主题',
)
print(f'主报告: {check_report.report_path}')
print(f'附表: {check_report.appendix_paths}')
```

## 6. 核心注意事项（强制）

1. **不重新导出**：独立检查场景严禁擅自触发导出流程（Step 1-9），仅针对已存在文件执行检查。
2. **规则适用性自动判定**：`run_data_check()` 会依据 `applicable_fields` 自动标记"不适用"，**不得**把"不适用"误判为"通过"或"异常"。
3. **分级处置**：critical 异常默认阻断交付，须处置闭环后才可给出"合格"结论。
4. **修正边界**：R025/R026 属于底层数据自动修正（写库），执行前需确认授权；其余规则异常不得擅自改库。
5. **路径权威**：检查结果目录与文件命名以 `path_manager.py` 为准，禁止手写拼接路径。
6. **引导规范**：所有脚本必须通过 `importlib.util + kb_path` 统一引导，严禁手写 `sys.path.insert` 注入。
7. **豁免名单机制**：仅对"有异常且配置了豁免名单"的规则按需加载；排除豁免产品后剩余异常为 0 → 规则判定通过；报告必须提示"排除了X个豁免名单中的产品后得到此结果"。

8. **表白名单合规（规范 48）**：导出链路实际执行过的 SQL 引用的表必须全部落在
   `{KB_ROOT}/1、数据库介绍/MySQL_表清单.md` 白名单内。检查规则 **R095**（critical）会逐表核对；
   命中白名单外的表（如按表名相似度误选的 `middle_latest_max_drawdown`）判为异常、阻断交付。
   已登记在 `product_scope['approved_out_of_scope_tables']` 的范围外表视为已确认放行。
   注意：**不得为"让检查通过"而放宽护栏或改用口径不明的表**。

## 7. 检查结论分级

| 结论 | 条件 |
|---|---|
| 合格 | 无 critical，medium/minor 已记录 |
| 有条件合格 | 无 critical，存在 medium 未闭环但已记录说明 |
| 不合格 | 存在 critical 且未闭环 |

> **豁免影响**：应用豁免名单后判定"通过"的规则按通过计（不含异常），不再阻断结论；应用豁免后仍"未通过"的规则按未通过计，附录中标注"已豁免X个产品"。

## 8. 维护说明

- 本 skill 内的"规则编号"以 `check_rules.list_rules()` 运行时注册表为准，勿手工维护
- 需手动更新的情况：
  - 流程步骤数量变化（8 步改 7/9 步）
  - 入口函数改名
  - 输出路径规范变更
- 知识库文档更新后，仅检查"必读清单"中相对路径是否仍有效，路径失效时修订 `{KB_ROOT}/skill_sync_manifest.json`
- 可选：每次知识库大更新后跑 `python {KB_ROOT}/tools/skill_manifest_builder.py` 自动重建 manifest 的 `actual_count`，再跑 `check_skill_sync.py` 验证
- skill 与知识库版本同步：知识库 `_历史变更.md` 记录时，若涉及流程变化，需同步修订本 SKILL.md
- **修订记录**：2026-09-23 — front-matter 去硬编码（删除"约 70+ 条"，改为"规则数量以 `check_rules.list_rules()` 运行时为准"）；新增「§0.2 数据来源红线（外部数据隔离）」，对齐 `zhiping-data-export/SKILL.md §0.3` 措辞
- **修订记录**：2026-10-09 — 审计同步统一引导示例与常识读取顺序；依据《权威事实清单》§〇及《数据提取规范》的 kb_path 引导纪律（CHG-20261009-005）。
