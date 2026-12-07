@echo off
chcp 65001 > nul
setlocal

if exist ".\venv\Scripts\python.exe" (
    .\venv\Scripts\python.exe build.py %*
) else if exist ".\.venv\Scripts\python.exe" (
    .\.venv\Scripts\python.exe build.py %*
) else (
    python build.py %*
)

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] ビルドプロセスがエラーで終了しました (Code: %errorlevel%)
    pause
    exit /b %errorlevel%
)

pause
