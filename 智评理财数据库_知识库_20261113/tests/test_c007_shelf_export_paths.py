from pathlib import Path

import pytest


_REPO_ROOT = Path(__file__).resolve().parents[1]
_SCRIPT_PATHS = [
    _REPO_ROOT / "scripts" / "export_shelf_data.py",
    _REPO_ROOT / "scripts" / "export_app_daily_products.py",
]


@pytest.mark.parametrize("script_path", _SCRIPT_PATHS, ids=[path.name for path in _SCRIPT_PATHS])
def test_c007_shelf_scripts_do_not_handwrite_relative_export_dir(script_path: Path) -> None:
    """C-007: 货架导出脚本不应再手写 ./exports/{export_name} 相对目录。"""
    content = script_path.read_text(encoding="utf-8")

    assert "./exports/{export_name}" not in content
