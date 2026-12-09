from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]

FLOW_GUIDE = REPO_ROOT / "AI导出任务执行流程指南.md"
OPERATION_SPEC = REPO_ROOT / "2、业务数据导出" / "操作流程规范文档.md"
AUTHORITY_LIST = REPO_ROOT / "0、治理总控" / "20260801数据治理" / "文档权威清单.md"


def test_flow_guide_promoted_to_standard() -> None:
    content = FLOW_GUIDE.read_text(encoding="utf-8")

    assert "标准流程文档" in content
    assert "B1" in content and "A1" in content
    assert "唯一流程入口" in content
    assert "v2.6.0" in content  # R018 已于 v2.6.0 恢复启用（指南 v3.3 口径更新，2026-09-07）


def test_operation_spec_uses_current_metrics() -> None:
    content = OPERATION_SPEC.read_text(encoding="utf-8")

    assert "49 项正式主编号" in content  # 数据提取规范 v7.20：1-48、12B（49 项正式主编号，2026-09-18 口径）
    assert "confirmation_checklist.py" in content  # 确认函数数改为指针式（不手写动态数量，2026-09-18）
    assert "规范 1-42" not in content
    assert "49 个" not in content
    assert "v2.1.17" in content  # 2026-10-13 术语桥接（AskUserQuestion → interactive-confirm 本机确认弹窗），升 v2.1.17


def test_authority_list_marks_flow_docs_a1() -> None:
    content = AUTHORITY_LIST.read_text(encoding="utf-8")

    assert "AI导出任务执行流程指南.md" in content
    assert "流程标准文档" in content
    assert "操作流程规范文档.md" in content
    assert "已转正" in content
