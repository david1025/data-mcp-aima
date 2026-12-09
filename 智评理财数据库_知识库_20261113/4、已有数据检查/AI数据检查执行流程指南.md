# AI 数据检查执行流程指南（独立数据检查专项流程文件）

> **版本**：v1.3
> **创建日期**：2026-08-02
> **最后更新**：2026-09-23（规则/豁免口径指针化：已配置豁免名单的规则清单以 `4、已有数据检查/豁免名单/` 目录实测为准、检查规则总数以运行时 `check_rules.list_rules()` 为准，正文不写死数量；此前 v1.2 2026-09-10）
> **文档定位**：A1 标准流程文档（流程文件）——当**已存在导出数据**时，AI 执行数据检查、数据核验所遵循的标准方法与流程的唯一入口
> **上级框架**：[知识体系总框架.md](../1、数据库介绍/知识体系总框架.md)
> **规范层**：[第四部分_已有数据验证.md](./第四部分_已有数据验证.md)（A1 规范文档，定义四维标准与规则语义）
> **导航层**：[数据检查总览.md](./数据检查总览.md)（A2 导航文档）
> **关联台账**：事实源差异台账、文档权威清单
> **与导出流程的关系**：数据导出任务中的检查环节（Step 7-10）见 [AI导出任务执行流程指南.md](../AI导出任务执行流程指南.md)；本文档仅覆盖"导出数据已存在、无需重新导出"的独立检查场景
> **契约测试**：`tests/test_p002_data_check_flow_guide.py`

---

## 1. 适用范围与场景判定

### 1.1 适用场景

| 场景 | 判定条件 | 是否走本文档流程 |
|---|---|---|
| **独立数据检查** | 已有导出数据文件（xlsx/csv），仅需检查、核验、出报告 | ✅ 本文档 |
| 独立数据核验 | 已有导出数据，需按数据要求说明核对字段/值域/合规 | ✅ 本文档 |
| 导出任务中的检查 | 任务本身需要重新导出（Step 1-9 全流程） | ❌ 走 [AI导出任务执行流程指南.md](../AI导出任务执行流程指南.md) |
| 底层数据修正 | 检查发现底层库数据异常（R025/R026） | ✅ 检查后按 §5.6 处置 |

### 1.2 必须读取的文档清单

- [ ] [第四部分_已有数据验证.md](./第四部分_已有数据验证.md)（A1 规范：四维标准、规则语义、检查上下文）
- [ ] [数据检查总览.md](./数据检查总览.md)（A2 导航：规则分类与入口索引）
- [ ] [数据提取规范.md](../2、业务数据导出/数据提取规范.md)（A1 规范：字段定义与值域约束）
- [ ] 对应主题的 `导出底层逻辑.md`（A1 主题规范：字段映射、字典翻译、空值填充口径）
- [ ] 涉及数据表的数据库字典（1、数据库介绍/数据库字典/）
- [ ] 涉及 ES 索引时：ES 字段映射文档（数据源与查询引擎_纵向索引.md）
- [ ] [数据库连接异常处理机制.md](../1、数据库介绍/数据库连接异常处理机制.md)（A1 专项机制：涉及数据库连接/核验时必读——连接超时阈值、错误原因分析、用户提示模板、失败日志、AI 终止与诊断流程）

### 1.3 必须读取的代码模块

- [ ] [scripts/data_check_analyzer.py](../scripts/data_check_analyzer.py)（检查分析主入口 `run_data_check()`）
- [ ] [scripts/check_report_generator.py](../scripts/check_report_generator.py)（Markdown 主报告）
- [ ] [scripts/check_appendix_generator.py](../scripts/check_appendix_generator.py)（Excel 附表）
- [ ] [scripts/check_exemption.py](../scripts/check_exemption.py)（豁免名单管理：按需加载/比对/判定/版本控制）
- [ ] [scripts/data_corrector.py](../scripts/data_corrector.py)（R025/R026 底层数据自动修正）
- [ ] [scripts/path_manager.py](../scripts/path_manager.py)（检查结果路径与文件命名权威）
- [ ] `scripts/check_rules/`（规则注册表与各规则模块，运行时 `check_rules.list_rules()`）
- [ ] [scripts/confirmation_checklist.py](../scripts/confirmation_checklist.py)（确认项清单，涉及主题确认项时）

### 1.4 核心注意事项

1. **不重新导出**：独立检查场景严禁擅自触发导出流程（Step 1-9），仅针对已存在文件执行检查。
2. **规则适用性自动判定**：`run_data_check()` 会依据 `applicable_fields` 自动标记"不适用"，AI 不得把"不适用"误判为"通过"或"异常"。
3. **分级处置**：critical 异常默认阻断交付，须处置闭环后才可给出"合格"结论；medium/minor 按需记录。
4. **修正边界**：R025/R026 属于底层数据自动修正（写库），执行前需确认授权；其余规则异常不得擅自改库，只记录。
5. **路径权威**：检查结果目录与文件命名以 [scripts/path_manager.py](../scripts/path_manager.py) 为准，禁止手写拼接路径。
6. **引导规范**：所有脚本必须通过 `importlib.util + kb_path` 统一引导，严禁手写 `sys.path.insert` 注入。
7. **豁免名单机制（v1.1）**：`run_data_check()` 在规则执行后按需加载豁免名单（[scripts/check_exemption.py](../scripts/check_exemption.py)），仅对"有异常且配置了豁免名单"的规则生效；排除豁免产品后剩余异常为 0 → 该规则判定通过；应用豁免的规则必须在报告中提示"排除了X个豁免名单中的产品后得到此结果"。

---

## 2. 标准执行流程（8 步）

```
[Step 1] 接收检查任务与定位数据文件
  ├─ 明确待检查文件路径（xlsx/csv）与可选 sheet 名
  ├─ 明确检查目的（全面检查 / 字段核验 / 合规性检查 / 质量分析）
  ├─ 明确数据要求说明来源（结构化 dict / JSON / MD 文档 / 文字描述）
  └─ 确认是否需要指定输出目录（默认与数据文件同目录）
  ↓
[Step 2] 读取规范与代码清单（§1.2/§1.3）
  ├─ 读取第四部分_已有数据验证.md 与对应主题底层逻辑.md
  ├─ 读取涉及数据表字典与检查规则模块
  └─ 确认数据要求说明中的字段、值域、合规口径与检查规则对齐
  ↓
[Step 3] 加载数据文件
  ├─ data_check_analyzer._load_data_file()（自动识别 sheet，Excel 多 sheet 自动选择）
  ├─ 底层强制排序（规范 35：登记编码升序 -> 发行机构销售代码升序）
  └─ 加载失败 -> 终止并报告文件问题
  ↓
[Step 4] 解析数据要求说明
  ├─ _parse_requirement_spec()：结构化 dict / JSON / MD 文档 / 文字描述
  └─ 生成 CheckContext（产品范围、字段约束、导出规范）
  ↓
[Step 5] 执行检查规则
  ├─ load_all_rules() + filter_rules(enabled/disabled)
  ├─ 规则适用性自动判定（applicable_fields 不匹配 -> 标记"不适用"）
  ├─ 规则执行异常记录但不中断
  ├─ 豁免名单应用（v1.1）：仅对"有异常且配置了豁免名单"的规则按需加载豁免名单
  │    ├─ 仅统计当前导出数据中实际存在的豁免产品（豁免名单 ∩ 当前导出数据）
  │    ├─ 排除豁免产品后剩余异常为 0 -> 判定该规则通过
  │    └─ 豁免信息写入 result.summary（供主报告提示语与附表豁免 sheet 使用）
  └─ 汇总 compliance / anomaly / field_quality 三类结果
  ↓
[Step 6] 生成检查报告
  ├─ Markdown 主报告（check_report_generator.generate_markdown_report）
  │    └─ 应用豁免的规则：展示"豁免名单应用情况"小节 + "排除了X个豁免名单中的产品后得到此结果"提示语
  ├─ Excel 附表（check_appendix_generator.generate_appendix）
  │    └─ 同步输出豁免产品名单 sheet（豁免_{规则ID}_{规则名}，仅含当前导出数据中实际存在的豁免产品）
  └─ 报告与数据文件必须同一目录（path_manager 权威命名）
  ↓
[Step 7] 异常分级与处置
  ├─ critical：阻断交付 -> 进入 §5.6 处置闭环（修正或登记待确认）
  ├─ medium/minor：记录并纳入结论
  ├─ 数据缺陷（R025/R026）：确认授权后 data_corrector.py 自动修正并复检
  └─ 规则误报/代码缺陷：修正 check_rules 或主题代码 + 补契约测试 + 更新进度记录
  ↓
[Step 8] 输出结论与留痕
  ├─ 结论分级：合格 / 有条件合格（含 medium 记录）/ 不合格（critical 未闭环）
  ├─ 检查报告落盘（命名见 §4）
  ├─ 更新进度记录与异常知识库（如适用）
  └─ 过程稿归档或删除，避免冗余
```

> **闭环原则**：Step 7 是本流程的收口环节，不得跳过。critical 异常必须完成"修正→复检→结论"闭环后才算完成检查。

---

## 3. 代码调用入口

### 3.1 推荐入口（data_check_analyzer.run_data_check）

```python
import importlib.util
import sys
import os

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_KB_PATH_FILE = os.path.join(_THIS_DIR, 'scripts', 'kb_path.py')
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
    requirement_spec='exports/某主题/数据要求说明.json',   # dict / 路径 / 文字描述
    output_dir=None,        # None = 与数据文件同目录
    mode='standalone',      # 'auto'=导出后自动 / 'standalone'=独立检查
    enabled_rules=None,     # 白名单（None=全部启用）
    disabled_rules=None,    # 黑名单（None=不禁用）
    sheet_name=None,        # Excel 指定 sheet（None=自动选择）
    project_name='某主题',   # 提供后输出到规范化检查报告目录
)
print(f'主报告: {check_report.report_path}')
print(f'附表: {check_report.appendix_paths}')
```

### 3.2 检查报告对象（CheckReport）关键字段

| 字段 | 含义 |
|---|---|
| `report_path` | Markdown 主报告路径 |
| `appendix_paths` | Excel 附表路径列表 |
| `compliance_results` | 合规性检查结果（category='compliance'） |
| `anomaly_results` | 异常检查结果（category != 'compliance'） |
| `field_quality_results` | 字段质量分析结果 |
| `summary['rules_passed']` / `rules_failed` | 通过/未通过规则数 |
| `summary['executed_rule_ids']` | 实际执行规则 ID 集合（区分"不适用"） |
| `summary['planned_rule_ids']` | 计划执行规则 ID 集合 |

---

## 4. 输出路径与文件命名规范

> 权威规则见 [scripts/path_manager.py](../scripts/path_manager.py)（规范 37/38/39），禁止手写拼接。

```
exports/{项目名称}/
  ├── {export_name}_检查_{timestamp}.md          ← 汇总检查报告（与数据文件同目录）
  ├── {export_name}_检查附表_{timestamp}.xlsx    ← 检查附表（与数据文件同目录）
  ├── {export_name}_修正清单_{timestamp}.xlsx    ← 修正清单（如有 R025/R026 修正）
  └── 分sheet页检查报告/                          ← 仅多 Sheet 时存在
```

> 检查报告与数据文件**必须同一文件夹**，禁止放到独立子目录。

---

## 5. 异常处置细则

### 5.1 异常等级

| 等级 | 判定 | 处置 |
|---|---|---|
| critical（严重） | 阻断交付 | 必须闭环：修正→复检→结论 |
| medium（中等） | 告警 | 记录并纳入结论 |
| minor（轻微） | 记录 | 记录即可 |

### 5.2 规则适用性判定（"不适用"≠"通过"）

`run_data_check()` 对 `applicable_fields` 全部不在 df 列中的规则标记 `is_skipped=True` 并显示"不适用"。AI 在总结中必须区分：
- **不适用**：规则注册表中有但未执行（字段不匹配）
- **通过**：规则执行了且无异常
- **未通过**：规则执行了且有异常

### 5.3 数据缺陷处置（R025/R026）

- R025/R026 属于底层数据自动修正（data_corrector.py）。
- 执行前需确认授权（涉及写库操作）。
- 修正后必须复检，并在检查报告中记录修正记录、保留修正清单文件。
- **豁免联动（v1.1）**：命中豁免名单（登记编码/子产品ID）的产品不参与自动修正，不进入修正清单（data_corrector 接收 check_exemption 传递的豁免键）。

### 5.4 规则误报 / 过时断言处置

- 若检查发现规则断言与当前生产实现/文档不一致，按"运行时以代码为准、文档待更新"原则裁决。
- 修正 `check_rules` 注册规则或主题测试断言后，必须新增/更新契约测试冻结行为。
- 同步更新事实源差异台账与进度记录。

### 5.5 代码缺陷处置

- 定位到字段映射/字典翻译/字段顺序等代码缺陷时，修正对应主题导出代码或共享代码。
- 修正后重导复核（注意：仅受影响主题重导，不擅自全量重导）。
- 检查未通过需重导时，**优先**使用定向重导机制（[targeted_reexport.py](../scripts/targeted_reexport.py)，v4.0 精细化管理）：
  - **共性列数据问题**：仅定向补导受影响列（受影响产品 + 受影响字段），不整体重导。
  - **特定产品数据问题**：按子产品ID/产品ID 精确重导受影响产品，未涉及产品直接复用。
  - **产品范围问题**：重叠产品直接复用原导出结果，仅补差重导。
  - 闭环链路：`localize_problems_from_appendix()`（定位）→ `analyze_impact()`（影响分析）→
    `build_reexport_plan()`（计划）→ 定向查询 → `merge_patch()`（合并回原导出）。
- 补契约测试 + 更新台账 + 归档过程稿。

### 5.6 检查结论分级

| 结论 | 条件 |
|---|---|
| 合格 | 无 critical，medium/minor 已记录 |
| 有条件合格 | 无 critical，存在 medium 未闭环但已记录说明 |
| 不合格 | 存在 critical 且未闭环 |

> **豁免影响（v1.1）**：应用豁免名单后判定"通过"的规则按通过计（不含异常），不再阻断结论；应用豁免后仍"未通过"的规则按未通过计，附录中标注"已豁免X个产品"。

### 5.7 豁免名单管理机制（v1.1）

豁免名单用于对特定规则（如 R026）的业务性豁免，由 [scripts/check_exemption.py](../scripts/check_exemption.py) 统一管理：

> **全局生效（重要）**：豁免名单机制在检查引擎公共入口（`run_data_check()` Step 4.5）执行，**对所有业务主题自动生效**——基础信息、净值、货架、存续规模、底层资产、申赎、指标计算等任何主题的检查，只要规则发现异常且该规则配置了豁免名单，即自动应用豁免并调整判定结果。豁免名单按"规则ID"配置（`4、已有数据检查/豁免名单/{规则ID}_豁免名单.xlsx`），同一规则在所有主题中共享同一份豁免名单，无需按主题重复配置。

**存储与字段**
- Excel 格式存储，按规则ID建立独立文件：`4、已有数据检查/豁免名单/{规则ID}_豁免名单.xlsx`（业务视角归属"已有数据检查"域，与检查流程文档同目录）
- 标准字段（完整）：产品ID、子产品ID、登记编码、发行机构销售代码
- 文件含两个 Sheet："豁免名单"（+ 添加时间/操作人员/备注）与"维护记录"（版本控制）

**判定逻辑**
1. 规则发现异常 → 按需加载对应规则豁免名单（无豁免名单则跳过）
2. 仅统计当前导出数据中实际存在的豁免产品（豁免名单 ∩ 当前导出数据）
3. 排除豁免产品后剩余异常为 0 → 该规则判定通过；仍有异常 → 保留非豁免异常数据
4. 无论结果如何，只要应用了豁免名单，报告必须提示"排除了X个豁免名单中的产品后得到此结果"（X 为当前导出中实际存在的豁免产品数）

**动态维护**
- `add_exemption` / `update_exemption` / `delete_exemption`：新增、修改、删除豁免记录
- `query_products_by_register_code`：通过登记编码从基础数据库 `lh_dc_wealth_sub_product` 查询补充完整产品信息（一个登记编码可对应多个子产品/销售代码，需完整补充）
- 每次修改记录版本号、时间、内容及操作人员（维护记录 Sheet）

**报告输出**
- 主报告：异常章节"豁免名单应用情况"小节 + 附录状态标注（通过（豁免X个产品后）/ 未通过（已豁免X个产品））
- 附表：同步输出"豁免_{规则ID}_{规则名}"Sheet（仅含当前导出数据中实际存在的豁免产品，完整4字段）

**初始配置**：R026 已配置豁免名单（登记编码 C1083225000255、C1155826A000001，共 3 条子产品记录）。

> **口径以运行时为准**：检查规则总数以运行时 `check_rules.list_rules()` 为准；已配置豁免名单的规则清单以 `4、已有数据检查/豁免名单/` 目录实测为准（本节不写死规则数或已配置规则全集）。

---

## 6. 检查清单（AI 执行前自查）

- [ ] 已确认场景为"独立检查"（不重新导出）
- [ ] 已读取 §1.2 必须读取的文档
- [ ] 已查阅 §1.3 必须读取的代码模块
- [ ] 已确认数据要求说明与检查规则对齐
- [ ] 已确认输出路径与命名走 path_manager 权威
- [ ] 已区分"不适用/通过/未通过"三态
- [ ] 已确认豁免名单机制（§5.7）：应用豁免的规则已在报告中提示豁免数量
- [ ] critical 异常已闭环（修正→复检→结论）
- [ ] 已同步治理台账（如涉及规则/代码修正）

---

## 7. 历史变更

> 本流程文件 v1.0 于 2026-08-02 新建（P2 治理项闭环）；v1.1 于 2026-08-07 新增豁免名单管理机制。后续修订记录独立维护于 [AI数据检查执行流程指南_历史变更.md](./AI数据检查执行流程指南_历史变更.md)。
