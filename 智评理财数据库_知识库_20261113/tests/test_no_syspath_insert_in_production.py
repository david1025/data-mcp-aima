"""契约：scripts/ 生产代码禁止手写 sys.path.insert（统一引导规范）。

规范口径（见 `.trae/skills/zhiping-kb-audit/SKILL.md` §三.7 与 `scripts/README.md`「统一引导规范」）：
  - 生产代码（`scripts/` 下所有 `.py`，排除 `test_*.py` 与任意 `tests/` 目录）仅允许 `kb_path` 统一引导，
    严禁手写 `sys.path.insert()`；
  - 豁免文件：`kb_path.py`（引导器自身）、`scripts/__init__.py`（包双身份机制）、
    `mydb_module.py` / `index_calculate/mydb_module.py`（`With_Temporary_Path` 受限目录解析器）；
  - 测试文件（`test_*.py` / `tests/*.py`）为**显式豁免**：pytest 以包名导入测试时需把测试自身目录
    加入 `sys.path`，属测试脚手架，不计为生产代码违规。
  - 备份/快照目录（2026-09-17 新增）：`_sync_backup/`、`_backup/`、`backup/` 等**备份产物目录**
    不计为生产代码——同步工具会在此留存模块副本（如 `mydb_module.py`，其内部含豁免的
    `With_Temporary_Path`），按路径扫描会被误判为违规。
  - **合规替代（2026-09-17 新增）**：需脱离本仓库独立运行的脚本（如 `index_calculate/table_runner.py`、
    `version_runner.py` 被复制进各「版本目录」执行）改用「**受限目录解析器**」——以 `sys.meta_path`
    按需解析本目录内的模块名，**完全不修改 `sys.path`**，且置于 PathFinder 之前以保持"本目录优先"；
    完整模板见 `scripts/README.md` §统一引导规范「自部署脚本的受限目录解析器」。

本测试用 AST 静态分析（忽略注释与文档字符串），冻结生产代码层的统一引导要求。
"""

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts"

EXEMPT_FILES = {
    "kb_path.py",
    "__init__.py",
    "mydb_module.py",
    "index_calculate/mydb_module.py",
}


def _is_backup_dir(part: str) -> bool:
    """备份/快照目录判定（2026-09-17 新增）

    同步工具的备份区（如 `scripts/_sync_backup/<时间戳>/`）内含模块副本，
    属备份产物而非生产代码，不参与生产契约扫描。
    """
    name = str(part).lower()
    return name in ("_backup", "backup") or name.startswith("_sync_backup")


def _is_production_py(path: Path) -> bool:
    name = path.name
    if name.startswith("test_") or name == "conftest.py":
        return False
    parts = path.relative_to(SCRIPTS).parts
    if "tests" in parts or "__pycache__" in parts:
        return False
    if any(_is_backup_dir(p) for p in parts):
        return False
    return path.suffix == ".py"


def _has_syspath_insert(path: Path) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            continue
        insert_attr = node.func
        if insert_attr.attr != "insert":
            continue
        path_attr = insert_attr.value
        if not (isinstance(path_attr, ast.Attribute) and path_attr.attr == "path"):
            continue
        base = path_attr.value
        if isinstance(base, ast.Name) and base.id.lstrip("_") == "sys":
            return True
    return False


def test_no_syspath_insert_in_production_code() -> None:
    offenders = []
    for path in sorted(SCRIPTS.rglob("*.py")):
        if not _is_production_py(path):
            continue
        rel = path.relative_to(SCRIPTS).as_posix()
        if rel in EXEMPT_FILES:
            continue
        if _has_syspath_insert(path):
            offenders.append(rel)
    assert not offenders, (
        "生产代码禁止手写 sys.path.insert（统一走 kb_path）；违规文件："
        f"{offenders}"
    )
