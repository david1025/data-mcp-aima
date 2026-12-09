@echo off
chcp 65001 >nul
title 智评理财数据库 - 本机身份配置
cd /d "%~dp0"

echo ==============================================
echo    智评理财数据库 - 本机身份配置
echo ==============================================
echo 正在启动配置向导，首次选择连接方式，已有选择会保留。
echo 可填写的身份（需与 Param_Data.py 的 MACHINE_MODE_MAP 一致）：
echo    世轩的电脑     -> IP 白名单直连（无需 VPN）
echo    中电脑         -> VPN 连接
echo    服务器         -> VPN 连接
echo 旧电脑 / 崔彦达的电脑 -> IP 白名单直连
echo 其他新电脑必须选择白名单或 VPN；选择仅保存在本机。
echo.

python setup_connection.py --init
if errorlevel 1 (
    echo.
    echo [提示] 执行出错，请确认本机已安装 Python（3.9+）。
    echo        若未安装，请先安装 Python 后重试。
)

echo.
pause
