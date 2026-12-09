"""P2 契约测试：冻结 AI数据检查执行流程指南（独立数据检查专项流程文件）"""
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
GUIDE_FILE = REPO_ROOT / '4、已有数据检查' / 'AI数据检查执行流程指南.md'
HISTORY_FILE = REPO_ROOT / '4、已有数据检查' / 'AI数据检查执行流程指南_历史变更.md'


def _content(rel: Path) -> str:
    return rel.read_text(encoding='utf-8')


def test_p002_guide_exists() -> None:
    assert GUIDE_FILE.is_file(), '独立数据检查专项流程文件不存在'


def test_p002_guide_declares_a1_level() -> None:
    content = _content(GUIDE_FILE)
    assert 'A1' in content, '缺少 A1 分级声明'
    assert '独立数据检查专项流程文件' in content


def test_p002_guide_has_8_step_flow() -> None:
    content = _content(GUIDE_FILE)
    assert '标准执行流程（8 步）' in content
    for step in ('[Step 1]', '[Step 2]', '[Step 3]', '[Step 4]',
                 '[Step 5]', '[Step 6]', '[Step 7]', '[Step 8]'):
        assert step in content, f'缺少 {step}'


def test_p002_guide_requires_doc_reading() -> None:
    content = _content(GUIDE_FILE)
    assert '第四部分_已有数据验证.md' in content
    assert '数据检查总览.md' in content
    assert '数据提取规范.md' in content


def test_p002_guide_requires_code_modules() -> None:
    content = _content(GUIDE_FILE)
    assert 'data_check_analyzer.py' in content
    assert 'run_data_check' in content
    assert 'check_report_generator.py' in content
    assert 'check_appendix_generator.py' in content
    assert 'data_corrector.py' in content
    assert 'path_manager.py' in content
    assert 'check_rules' in content


def test_p002_guide_has_report_output_spec() -> None:
    content = _content(GUIDE_FILE)
    assert '检查报告' in content
    assert '检查附表' in content
    assert '同一文件夹' in content


def test_p002_guide_has_anomaly_handling() -> None:
    content = _content(GUIDE_FILE)
    assert 'critical' in content
    assert 'R025' in content
    assert 'R026' in content
    assert '不适用' in content
    assert '闭环' in content


def test_p002_guide_has_conclusion_levels() -> None:
    content = _content(GUIDE_FILE)
    assert '合格' in content
    assert '有条件合格' in content
    assert '不合格' in content


def test_p002_guide_has_bootstrap_constraint() -> None:
    content = _content(GUIDE_FILE)
    assert 'importlib.util' in content
    assert 'kb_path' in content
    assert 'sys.path.insert' in content  # 声明严禁手写注入


def test_p002_guide_has_history_reference() -> None:
    content = _content(GUIDE_FILE)
    assert 'AI数据检查执行流程指南_历史变更.md' in content


def test_p002_guide_uses_governance_ledger() -> None:
    content = _content(GUIDE_FILE)
    assert '事实源差异台账' in content
    assert '文档权威清单' in content


def test_p002_history_file_exists() -> None:
    assert HISTORY_FILE.is_file(), '历史变更文件不存在'
    content = _content(HISTORY_FILE)
    assert 'v1.0' in content
