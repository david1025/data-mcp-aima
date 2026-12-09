@echo off
rem Entry point for pausing/restoring the cyd-interactive-confirm popup.
rem Usage: pause_confirm_popup.bat [--mode apply^|rollback^|verify] [--dry-run] [--kb-root PATH]
setlocal

set "SCRIPT=%~dp0pause_confirm_popup.py"
set "PY="

rem 1) Prefer the knowledge-base virtualenv
if exist "%~dp0..\.venv\Scripts\python.exe" set "PY=%~dp0..\.venv\Scripts\python.exe"

rem 2) Fallback to the py launcher
if not defined PY (
    where py >nul 2>nul
    if not errorlevel 1 set "PY=py -3"
)

rem 3) Fallback to python on PATH
if not defined PY (
    where python >nul 2>nul
    if not errorlevel 1 set "PY=python"
)

if not defined PY (
    echo [ERROR] Python 3 not found. Install it, or run with the KB virtualenv:
    echo         .venv\Scripts\python.exe tools\pause_confirm_popup.py --mode apply
    exit /b 1
)

%PY% "%SCRIPT%" %*
set "RC=%ERRORLEVEL%"

rem Keep the window open when double-clicked (no arguments)
if "%~1"=="" pause
exit /b %RC%
