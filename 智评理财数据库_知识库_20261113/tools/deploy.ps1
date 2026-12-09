# ============================================
# 智评理财数据库 · 一键部署（deploy.bat 调用本脚本）
# 功能：检测 Python -> 缺失则 winget 自动安装 -> 启动部署向导
# ============================================
$ErrorActionPreference = 'Continue'

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  智评理财数据库 一键部署" -ForegroundColor Cyan
Write-Host "  仅需双击 deploy.bat，按提示操作即可" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

# ===== 1/2 检测 Python 环境 =====
$pyCmd = $null
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command py -ErrorAction SilentlyContinue }
if ($py) { $pyCmd = $py.Source }

if (-not $pyCmd) {
    Write-Host "[1/2] 未检测到 Python，尝试自动安装 Python 3.11 ..." -ForegroundColor Yellow
    Write-Host ""
    winget install -e --id Python.Python.3.11 --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "[失败] 自动安装未完成。请手动操作：" -ForegroundColor Red
        Write-Host "  1) 打开 https://www.python.org/downloads/"
        Write-Host "  2) 下载并安装 Python 3.11（安装时务必勾选 Add Python to PATH）"
        Write-Host "  3) 安装完成后，重新运行本脚本"
    } else {
        Write-Host ""
        Write-Host "[成功] Python 3.11 已安装。" -ForegroundColor Green
        Write-Host "  [重要] 请关闭本窗口，重新打开后再次运行 deploy.bat，使 Python 生效。" -ForegroundColor Yellow
    }
    Write-Host ""
    Write-Host "按任意键退出..."
    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
    exit 1
}

Write-Host "[1/2] 检测到 Python：" -ForegroundColor Green
& $pyCmd --version
Write-Host ""
Write-Host "[2/2] 启动部署向导（按提示逐步完成即可）..." -ForegroundColor Green
Write-Host ""
& $pyCmd (Join-Path $PSScriptRoot "deploy_wizard.py")

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  部署向导已结束。如有未完成项，请重新运行 deploy.bat。" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "按任意键退出..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
