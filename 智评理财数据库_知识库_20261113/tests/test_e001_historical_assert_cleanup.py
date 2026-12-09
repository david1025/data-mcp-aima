from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]

AUTO_BATCH = REPO_ROOT / "scripts" / "auto_batch_confirm.py"
TEST_ABC = REPO_ROOT / "tests" / "test_auto_batch_confirm.py"
TEST_NORMS = REPO_ROOT / "tests" / "test_norms_33_34.py"
TEST_QE = REPO_ROOT / "tests" / "test_query_engine.py"


def _content(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_e001a_version_regex_supports_blockquote() -> None:
    content = _content(AUTO_BATCH)

    assert "\\*\\*版本\\*\\*" in content
    assert "最后更新|最近更新" in content


def test_e001b_subject_doc_asserts_last_updated() -> None:
    content = _content(TEST_ABC)

    assert "spec.last_updated" in content
    assert "主题文档版本号由历史变更文档管理" in content


def test_e001c_product_sort_option3_input_semantics() -> None:
    content = _content(TEST_NORMS)

    assert "产品实际成立日期:升序" in content
    assert "io.StringIO('3\\n产品实际成立日期:升序')" in content


def test_e001d_fee_date_removed_from_blacklist() -> None:
    content = _content(TEST_QE)

    assert "费率日期为业务对外字段" in content
    assert "assertNotIn('费率日期', qe.FEE_RELATED_CN)" in content
