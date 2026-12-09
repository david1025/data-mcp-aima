from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]

BATCH_DIR = REPO_ROOT / "6、批量测试"
BATCH_TESTS_DIR = BATCH_DIR / "tests"
ROOT_TESTS_DIR = REPO_ROOT / "tests"
ARCHIVE_DIR = REPO_ROOT / "0、治理总控" / "20260801数据治理" / "临时脚本归档"

TEMP_PREFIXES = ("_tmp_", "_diag", "diag_r", "_rebuild_", "_smoke_", "_run_task", "diagnose")

# 任务专属代码已按规范 37.1 迁移至对应任务导出结果目录（6、批量测试/测试数据/<主题>/<任务N、名称>/）
TASK_SCRIPT_LOCATIONS = [
    # 成立情况：任务 17/18/19/20
    ("6、批量测试/测试数据/成立情况/17、全市场区间募集规模查询", "run_task17.py"),
    ("6、批量测试/测试数据/成立情况/18、指定机构募集规模查询", "run_task18.py"),
    ("6、批量测试/测试数据/成立情况/19、全市场权益类产品成立情况查询", "run_task19.py"),
    ("6、批量测试/测试数据/成立情况/20、全市场外币公募产品成立情况查询", "run_task20.py"),
    # 固定费率：任务 24
    ("6、批量测试/测试数据/固定费率/24、指定日期存续产品的固定费率查询", "run_task24.py"),
    # 基础信息：任务 1
    ("6、批量测试/测试数据/基础信息/1、指定产品名称关键词查询", "check_tables.py"),
    ("6、批量测试/测试数据/基础信息/1、指定产品名称关键词查询", "check_source8.py"),
    ("6、批量测试/测试数据/基础信息/1、指定产品名称关键词查询", "check_app_name5.py"),
    ("6、批量测试/测试数据/基础信息/1、指定产品名称关键词查询", "diag_r015.py"),
    # 底层资产：任务 23
    ("6、批量测试/测试数据/底层资产/23、指定机构类型产品的前十大资产查询", "_rebuild_t23.py"),
    # 申赎情况：任务 43
    ("6、批量测试/测试数据/申赎情况/43、指定理财公司权益类产品申赎情况查询", "_run_task43_equity_purchase.py"),
]


def test_batch_root_no_temp_scripts() -> None:
    for f in BATCH_DIR.iterdir():
        if f.is_file() and f.name.startswith(TEMP_PREFIXES):
            raise AssertionError(f"临时脚本未迁移: {f.name}")


def test_batch_tests_no_temp_scripts() -> None:
    if not BATCH_TESTS_DIR.exists():
        # 仓库当前无 6、批量测试/tests 子目录（批量契约测试位于 scripts/batch/tests），
        # 目录不存在时视为无临时脚本残留，直接通过（兼容打包后精简目录结构）
        return
    for f in BATCH_TESTS_DIR.iterdir():
        if f.is_file() and f.name.startswith(TEMP_PREFIXES):
            raise AssertionError(f"临时脚本未迁移: {f.name}")


def test_root_tests_no_diagnose_scripts() -> None:
    for f in ROOT_TESTS_DIR.iterdir():
        if f.is_file() and f.name.startswith("diagnose"):
            raise AssertionError(f"诊断脚本未迁移: {f.name}")


def test_root_tests_no_diag_txt_artifacts() -> None:
    """tests/ 根目录禁止残留诊断输出 .txt 产物（diag*/out*/output* 前缀）"""
    for f in ROOT_TESTS_DIR.iterdir():
        if f.is_file() and f.suffix == ".txt" and f.name.lower().startswith(("diag", "out", "output")):
            raise AssertionError(f"诊断输出产物未清理: {f.name}")


def test_task_export_dirs_hold_task_scripts() -> None:
    """任务专属代码已迁移至对应任务导出结果目录（规范 37.1）"""
    for dir_rel, name in TASK_SCRIPT_LOCATIONS:
        p = REPO_ROOT / dir_rel / name
        assert p.is_file(), f"任务导出目录缺少任务专属代码: {p}"


def test_archive_dir_only_holds_readme() -> None:
    """归档区不再持有任务专属代码，仅保留迁移说明 README"""
    archived = [p for p in ARCHIVE_DIR.rglob("*") if p.is_file()]
    for p in archived:
        assert p.name == "README.md", f"归档区不应残留任务专属代码: {p}"
    assert (ARCHIVE_DIR / "README.md").is_file(), "归档区缺少迁移说明 README.md"


ROOT_ARCHIVED_NAMES = [
    "run_task17.py",
    "run_task18.py",
    "run_task19.py",
    "run_task20.py",
    "run_task24.py",
    "check_tables.py",
    "check_app_name5.py",
    "check_source8.py",
]


def test_root_level_scripts_archived() -> None:
    """根目录一次性/诊断脚本已迁移，不再残留根目录"""
    for name in ROOT_ARCHIVED_NAMES:
        assert not (REPO_ROOT / name).exists(), f"根目录不应残留已迁移脚本: {name}"
