import sys
import types
from pathlib import Path

import scripts.base_db_field_registry as registry


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "base_db_field_registry.py"


def _content() -> str:
    return SCRIPT_PATH.read_text(encoding="utf-8")


def test_c051_file_no_longer_hardcodes_ai_knowledge_path() -> None:
    content = _content()
    assert r"E:\AI\knowledge" not in content


def test_c051_file_no_longer_uses_sys_path_insert() -> None:
    content = _content()
    assert "sys.path.insert" not in content


def test_c051_file_still_references_field_maps() -> None:
    content = _content()
    assert "import field_maps" in content
    assert "MANUAL_MAP" in content


def test_c051_get_field_table_still_uses_manual_map(monkeypatch) -> None:
    fake_module = types.ModuleType("field_maps")
    fake_module.MANUAL_MAP = {"产品名称": "productName"}
    fake_module.METRIC_MAP = {}
    fake_module.PREDICTION_MAP = {}
    fake_module.DRAWDOWN_DETAIL_MAP = {}
    fake_module.PEER_METRIC_MAP = {}
    fake_module.PEER_RANK_SUFFIX_MAP = {}
    fake_module.PREDICTION_SUFFIX_MAP = {}

    monkeypatch.setitem(sys.modules, "field_maps", fake_module)
    monkeypatch.setattr(
        registry,
        "load_base_db_field_map",
        lambda: {"t_product": {"product_name": "产品名称", "productName": "产品名称"}},
    )

    results = registry.get_field_table("产品名称")
    assert any(item[1] == "productName" for item in results)
