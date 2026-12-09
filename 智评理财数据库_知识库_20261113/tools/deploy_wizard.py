#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
deploy_wizard - 智评理财数据库移植部署向导（交互式）

新电脑获取知识库后，运行本向导即可逐步完成部署：
  [1] 检查 Python 环境（缺失/过低时可引导 winget 自动安装）
  [2] 定位知识库根目录
  [3] 选择数据库连接模式（OPENVPN 内网 / IP 公网直连）
  [4] 检查 MySQL 账号/密码环境变量
  [5] 检查 Python 依赖
  [6] 连通性测试（MySQL / ES，可选）
  [7] 部署结果汇总报告

用法（在知识库任意位置）：
  python tools/deploy_wizard.py              # 交互式向导
  python tools/deploy_wizard.py --check      # 非交互检查（只读，不修改任何配置）

退出码：
  0  全部通过
  1  存在未完成项（缺失 Python/密码/依赖/连接失败等）
  2  参数错误

版本：v1.2
创建日期：2026-08-09
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import platform
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# === 路径解析 ===
SCRIPT_DIR = Path(__file__).resolve().parent
KB_ROOT = SCRIPT_DIR.parent
PARAM_DATA = KB_ROOT / "scripts" / "Param_Data.py"
SETUP_CONN = SCRIPT_DIR / "setup_connection.py"
REQ_TXT = KB_ROOT / "requirements.txt"

# Python 版本要求（requirements.txt 注明 3.9+，推荐 3.11）
MIN_PYTHON = (3, 9)
RECOMMENDED_PYTHON = "3.11"
WINGET_PYTHON_ID = "Python.Python.3.11"

# 必装依赖（用于第 4 步检测）—— (pip包名, import模块名)
REQUIRED_PACKAGES = [
    ("pandas", "pandas"),
    ("openpyxl", "openpyxl"),
    ("PyMySQL", "pymysql"),
    ("elasticsearch", "elasticsearch"),
    ("urllib3", "urllib3"),
    ("python-dateutil", "dateutil"),
    ("tqdm", "tqdm"),
]

# 数据库连接 key 映射：key -> (中文说明)
DB_KEYS = {
    "apidata2": "录入库",
    "lh_dc_wealth_investment": "基础库",
    "calculation_metric": "计算库",
    "spider": "爬虫库",
    "lxzp_fund_spider": "基金爬虫库（联合云）",
    "trust": "信托库（联合云）",
}

COLOR = {
    "green": "\033[92m",
    "yellow": "\033[93m",
    "red": "\033[91m",
    "cyan": "\033[96m",
    "bold": "\033[1m",
    "end": "\033[0m",
}


def c(text: str, color: str = "") -> str:
    """带色输出（非终端自动降级）"""
    if not sys.stdout.isatty() or not color:
        return text
    return f"{COLOR[color]}{text}{COLOR['end']}"


def banner() -> None:
    print()
    print(c("=" * 72, "cyan"))
    print(c("  智评理财数据库 · 移植部署向导", "cyan",))
    print(c("=" * 72, "cyan"))


def ask_choice(prompt: str, choices: List[Tuple[str, str]], default: str = "") -> str:
    """交互式选项输入：返回 choices 中的 value"""
    print()
    for i, (value, desc) in enumerate(choices, 1):
        mark = " (默认)" if value == default else ""
        print(f"  [{i}] {desc}{mark}")
    while True:
        raw = input(f"{prompt} [1-{len(choices)}]：").strip()
        if not raw and default:
            return default
        if raw.isdigit() and 1 <= int(raw) <= len(choices):
            return choices[int(raw) - 1][0]
        print(c("  输入无效，请重新选择。", "red"))


def ask_confirm(prompt: str, default: bool = True) -> bool:
    """交互式 Y/N 确认"""
    suffix = " [Y/n]" if default else " [y/N]"
    while True:
        raw = input(f"{prompt}{suffix}：").strip().lower()
        if not raw:
            return default
        if raw in ("y", "yes"):
            return True
        if raw in ("n", "no"):
            return False
        print(c("  输入无效，请输入 y 或 n。", "red"))


# ============================================================
# Step 1: 检查 Python 环境
# ============================================================

def step1_check_python(root: Path, check_only: bool) -> bool:
    """检查当前 Python 版本；过低时引导 winget 自动安装推荐版本"""
    print()
    print(c("=" * 72, "cyan"))
    print(c("  [1/7] 检查 Python 环境", "cyan"))
    print(c("=" * 72, "cyan"))
    ver = sys.version_info
    current = f"{ver.major}.{ver.minor}.{ver.micro}"
    print(f"  当前 Python 版本：{c(current, 'yellow')}（{sys.executable}）")
    print(f"  要求：Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+（推荐 {RECOMMENDED_PYTHON}）")

    ok = (ver.major, ver.minor) >= MIN_PYTHON
    if ok:
        print(f"  {c('✓', 'green')} Python 版本满足要求")
        return True

    print(f"  {c('✗', 'red')} 当前 Python 版本过低，无法运行本项目依赖。")
    if check_only:
        print(c("  --check 模式不修改。建议升级 Python 后重跑。", "yellow"))
        return False

    # 交互模式：尝试自动安装
    if platform.system() == "Windows":
        print()
        if ask_confirm(f"  是否尝试用 winget 自动安装 Python {RECOMMENDED_PYTHON}？", default=True):
            print(f"  正在安装 {WINGET_PYTHON_ID} ...（可能需要几分钟，请勿关闭窗口）")
            result = subprocess.run(
                ["winget", "install", "-e", "--id", WINGET_PYTHON_ID,
                 "--accept-source-agreements", "--accept-package-agreements"],
                capture_output=False,
            )
            if result.returncode == 0:
                print(c(f"  Python {RECOMMENDED_PYTHON} 安装完成！", "green"))
                print(c("  [重要] 请关闭本窗口，重新打开终端后再次运行本向导，"
                        "让新安装的 Python 生效。", "yellow"))
            else:
                print(c("  自动安装失败。请手动安装：", "red"))
                print("    1) 访问 https://www.python.org/downloads/ 下载安装")
                print("    2) 安装时务必勾选 'Add Python to PATH'")
                print("    3) 安装完成后重开终端，再次运行本向导")
            return False  # 安装后需重开终端才能生效，当前进程仍为旧版本
        print(c("  已跳过自动安装。请手动安装 Python 后重跑本向导。", "yellow"))
        return False

    print(c("  当前系统不是 Windows，无法自动安装。", "yellow"))
    print("    请手动安装 Python 3.9+ 后重跑本向导。")
    return False


# ============================================================
# Step 2: 定位知识库根目录
# ============================================================

def detect_kb_root() -> Path:
    """检测知识库根目录（优先级：环境变量 > 本脚本上级 > 当前目录）"""
    # 1) 环境变量
    env = os.getenv("ZHIPING_KB_ROOT", "").strip()
    if env and Path(env).exists():
        return Path(env)
    # 2) 本脚本上级（tools/..）
    if (KB_ROOT / "skill_sync_manifest.json").exists():
        return KB_ROOT
    # 3) 当前目录
    if (Path.cwd() / "skill_sync_manifest.json").exists():
        return Path.cwd()
    raise RuntimeError("无法自动定位知识库根目录（未找到 skill_sync_manifest.json）")


def step2_locate_root(check_only: bool) -> Path:
    print()
    print(c("=" * 72, "cyan"))
    print(c("  [2/7] 定位知识库根目录", "cyan"))
    print(c("=" * 72, "cyan"))
    root = detect_kb_root()
    print(f"  自动检测到知识库根目录：{c(str(root), 'green')}")
    valid = (root / "skill_sync_manifest.json").exists() and (root / "scripts").exists()
    if not valid:
        print(c("  [警告] 该目录缺少 skill_sync_manifest.json 或 scripts/，可能不是完整知识库。", "yellow"))
    if not check_only:
        if not ask_confirm("  使用此目录？", default=True):
            while True:
                custom = input("  请输入知识库根目录绝对路径：").strip().strip('"').strip("'")
                p = Path(custom)
                if p.exists() and (p / "skill_sync_manifest.json").exists():
                    root = p
                    break
                print(c("  路径不存在或不是知识库根目录，请重试。", "red"))
            print(f"  已确认知识库根目录：{c(str(root), 'green')}")
    else:
        print(f"  知识库根目录：{root}")
    return root


# ============================================================
# Step 3: 选择连接模式
# ============================================================

def get_current_mode() -> str:
    spec = importlib.util.spec_from_file_location('connection_config', PARAM_DATA.parent / 'connection_config.py')
    config = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config)
    try:
        return config.resolve_connection(PARAM_DATA.parent.parent)['mode']
    except config.ConnectionConfigError:
        return 'UNKNOWN'


def step3_choose_mode(root: Path, check_only: bool) -> str:
    print('  [3/7] 本机连接配置（已有配置保留，不测试其他网络）')
    result = subprocess.run(
        [sys.executable, str(SETUP_CONN), '--show' if check_only else '--init'],
    )
    if result.returncode != 0:
        raise SystemExit('连接配置未完成；请修复或明确选择后重新运行。')
    return get_current_mode()


# ============================================================
# Step 4: MySQL 账号/密码环境变量
# ============================================================

ENV_CREDENTIALS = [
    ("LH_DC_WEALTH_INVESTMENT_PASSWORD", "基础库/录入库/计算库/爬虫库密码"),
    ("LH_DC_WEALTH_INVESTMENT_ACCOUNT", "基础库/录入库/计算库/爬虫库账号"),
    ("LH_DC_TRUST_PASSWORD", "信托库密码"),
    ("LH_DC_TRUST_ACCOUNT", "信托库账号"),
]


def step4_check_credentials(root: Path, check_only: bool) -> bool:
    print()
    print(c("=" * 72, "cyan"))
    print(c("  [4/7] 检查 MySQL 账号/密码环境变量", "cyan"))
    print(c("=" * 72, "cyan"))
    all_ok = True
    for var, desc in ENV_CREDENTIALS:
        val = os.getenv(var, "")
        if val:
            print(f"  {c('✓', 'green')} {var}  已设置（{desc}）")
        else:
            all_ok = False
            print(f"  {c('✗', 'red')} {var}  未设置（{desc}）")

    if not all_ok and not check_only:
        print()
        if ask_confirm("  是否由向导写入账号/密码环境变量？（setx 永久生效，需重开终端）", default=False):
            for var, desc in ENV_CREDENTIALS:
                if os.getenv(var):
                    continue
                while True:
                    val = input(f"  请输入 {var}（{desc}）：").strip()
                    if val:
                        subprocess.run(["setx", var, val], capture_output=True, text=True)
                        print(f"  {c('✓', 'green')} 已写入 {var}（需重开终端生效）")
                        os.environ[var] = val  # 当前进程临时生效
                        break
                    print(c("  值不能为空，请重试。", "red"))
            all_ok = True
        else:
            print(c("  [提示] 请手动设置：", "yellow"))
            for var, desc in ENV_CREDENTIALS:
                if not os.getenv(var):
                    print(f"    setx {var} \"你的值\"")
    return all_ok


# ============================================================
# Step 5: Python 依赖
# ============================================================

def step5_check_deps(root: Path, check_only: bool) -> bool:
    print()
    print(c("=" * 72, "cyan"))
    print(c("  [5/7] 检查 Python 依赖", "cyan"))
    print(c("=" * 72, "cyan"))
    missing: List[str] = []
    for pip_name, import_name in REQUIRED_PACKAGES:
        try:
            __import__(import_name)
            print(f"  {c('✓', 'green')} {pip_name}")
        except ImportError:
            missing.append(pip_name)
            print(f"  {c('✗', 'red')} {pip_name}")

    if missing and not check_only:
        print()
        if ask_confirm("  是否执行 pip install -r requirements.txt 安装缺失依赖？", default=True):
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", "-r", str(REQ_TXT)],
                capture_output=False,
            )
            if result.returncode == 0:
                print(c("  依赖安装完成。", "green"))
                missing = []
            else:
                print(c("  依赖安装失败，请手动执行 pip install -r requirements.txt", "red"))
    return len(missing) == 0


# ============================================================
# Step 6: 连通性测试
# ============================================================

def step6_connectivity(root: Path, check_only: bool) -> bool:
    print()
    print(c("=" * 72, "cyan"))
    print(c("  [6/7] 连通性测试（MySQL / ES）", "cyan"))
    print(c("=" * 72, "cyan"))

    if check_only or ask_confirm("  是否执行数据库连通性测试？", default=True):
        pass
    else:
        print("  跳过连通性测试。")
        return True

    ok = True
    # MySQL 冒烟（基础库）
    try:
        import importlib.util
        # 通过脚本方式调用 mydb_module，避免 import 失败影响本向导
        code = (
            "import sys; sys.path.insert(0, r'%s'); "
            "from mydb_module import CMyDb; "
            "db = CMyDb('lh_dc_wealth_investment'); db.connect_db(); "
            "print('CONNECT_OK')" % str(root / "scripts")
        )
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=15)
        if "CONNECT_OK" in result.stdout:
            print(f"  {c('✓', 'green')} MySQL（基础库 lh_dc_wealth_investment）连接成功")
        else:
            ok = False
            print(f"  {c('✗', 'red')} MySQL 连接失败：{result.stderr.strip() or result.stdout.strip()}")
            print(c("     [提示] 请排查已选方式的网络、授权及凭据；明确要求切换后使用 setup_connection.py --mode", "yellow"))
    except subprocess.TimeoutExpired:
        ok = False
        print(f"  {c('✗', 'red')} MySQL 连接超时（15s）。请排查已选方式的网络、授权及凭据；明确要求切换后使用 setup_connection.py --mode")
    except Exception as e:
        ok = False
        print(f"  {c('✗', 'red')} MySQL 连接测试异常：{e}")

    # ES 冒烟
    try:
        code = (
            "import sys; sys.path.insert(0, r'%s'); "
            "from es_client import get_es_client; "
            "c = get_es_client(timeout=10); "
            "print('ES_OK', c.info().get('version', {}).get('number', '?'))" % str(root / "scripts")
        )
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=15)
        if "ES_OK" in result.stdout:
            ver = result.stdout.split("ES_OK")[1].strip()
            print(f"  {c('✓', 'green')} ES 连接成功（版本 {ver}）")
        else:
            ok = False
            print(f"  {c('✗', 'red')} ES 连接失败：{result.stderr.strip() or result.stdout.strip()}")
            print(c("     [提示] 确认 field_maps.py 中 ES_HOST 当前网络可达", "yellow"))
    except subprocess.TimeoutExpired:
        ok = False
        print(f"  {c('✗', 'red')} ES 连接超时（15s）。确认 field_maps.py 中 ES_HOST 当前网络可达")
    except Exception as e:
        ok = False
        print(f"  {c('✗', 'red')} ES 连接测试异常：{e}")

    return ok


# ============================================================
# Step 7: 汇总报告
# ============================================================

def step7_summary(root: Path, mode: str, py_ok: bool, pw_ok: bool, dep_ok: bool, conn_ok: bool) -> int:
    print()
    print(c("=" * 72, "cyan"))
    print(c("  [7/7] 部署结果汇总", "cyan"))
    print(c("=" * 72, "cyan"))
    print(f"  知识库根目录     : {root}")
    print(f"  连接模式         : {c(mode, 'yellow')}")
    print(f"  Python 环境      : {c('✓ 满足要求' if py_ok else '✗ 版本过低/缺失', 'green' if py_ok else 'red')}")
    print(f"  MySQL 账号/密码  : {c('✓ 已设置' if pw_ok else '✗ 未设置', 'green' if pw_ok else 'red')}")
    print(f"  Python 依赖      : {c('✓ 完整' if dep_ok else '✗ 缺失', 'green' if dep_ok else 'red')}")
    print(f"  连通性测试       : {c('✓ 通过' if conn_ok else '✗ 未通过/未测', 'green' if conn_ok else 'red')}")
    print()
    all_ok = py_ok and pw_ok and dep_ok and conn_ok
    if all_ok:
        print(c("  ✅ 部署完成，全部检查通过，可以开始使用。", "green"))
    else:
        print(c("  ⚠ 存在未完成项，请按上方提示处理后重跑本向导。", "yellow"))
        print("    修复提示：")
        if not py_ok:
            print("      - 安装/升级 Python 3.9+（见 [1/7]）")
        if not pw_ok:
            print("      - 设置账号/密码环境变量（见 [4/7]）")
        if not dep_ok:
            print("      - pip install -r requirements.txt")
        if not conn_ok:
            print("      - 检查网络/连接模式（python tools/setup_connection.py --show）")
    print()
    print(c("  相关工具：", "cyan"))
    print("    python tools/setup_connection.py --show     查看/切换连接模式")
    print("    python tools/check_skill_sync.py             Skill 同步检测")
    print("    python tools/deploy_wizard.py --check        再次运行本向导检查")
    return 0 if all_ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="智评理财数据库移植部署向导")
    parser.add_argument("--check", action="store_true", help="非交互检查（只读，不修改任何配置）")
    args = parser.parse_args()
    check_only = args.check

    banner()
    print(c("  模式：" + ("非交互检查（只读）" if check_only else "交互式向导"), "yellow"))

    try:
        py_ok = step1_check_python(KB_ROOT, check_only)
        root = step2_locate_root(check_only)
        # 重新定位：若交互中改变了 root，需刷新全局
        global PARAM_DATA, REQ_TXT
        PARAM_DATA = root / "scripts" / "Param_Data.py"
        REQ_TXT = root / "requirements.txt"

        mode = step3_choose_mode(root, check_only)
        pw_ok = step4_check_credentials(root, check_only)
        dep_ok = step5_check_deps(root, check_only)
        conn_ok = step6_connectivity(root, check_only)
        return step7_summary(root, mode, py_ok, pw_ok, dep_ok, conn_ok)
    except RuntimeError as e:
        print(c(f"  [错误] {e}", "red"))
        print("  [提示] 请将本向导放在知识库 tools/ 目录下，或在知识库根目录运行。")
        return 2
    except KeyboardInterrupt:
        print(c("\n  已取消。", "yellow"))
        return 2


if __name__ == "__main__":
    sys.exit(main())