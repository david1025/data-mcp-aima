from pathlib import Path

import importlib.util
import sys


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
EXPORT_CONFIRMATION_PATH = SCRIPTS_DIR / "export_confirmation.py"
QUERY_ENGINE_PATH = SCRIPTS_DIR / "query_engine.py"
RUNTIME_PATH = SCRIPTS_DIR / "basic_info_fields_runtime.py"


def _bootstrap_kb_path() -> None:
    kb_path_file = SCRIPTS_DIR / "kb_path.py"
    spec = importlib.util.spec_from_file_location("kb_path", kb_path_file)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法加载 kb_path: {kb_path_file}")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("kb_path", module)
    spec.loader.exec_module(module)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_c053_export_confirmation_uses_runtime_module() -> None:
    content = _read(EXPORT_CONFIRMATION_PATH)
    assert "from basic_info_fields_runtime import resolve_field_alias, get_ambiguous_candidates" in content
    assert "sys.path.insert" not in content


def test_c053_query_engine_uses_runtime_module() -> None:
    content = _read(QUERY_ENGINE_PATH)
    assert "from basic_info_fields_runtime import (" in content
    assert "build_filter_sql_conditions" in content
    assert "apply_field_filters_dataframe" in content
    assert "sys.path.insert" not in content


def test_c053_runtime_loads_authority_module() -> None:
    _bootstrap_kb_path()
    import basic_info_fields_runtime as runtime

    module = runtime.load_basic_info_fields_module()
    assert module.__file__.endswith("basic_info_fields.py")
    assert callable(runtime.resolve_field_alias)
    assert callable(runtime.get_ambiguous_candidates)
    assert callable(runtime.build_filter_sql_conditions)
    assert callable(runtime.apply_field_filters_dataframe)
