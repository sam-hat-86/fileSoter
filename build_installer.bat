@echo off
chcp 65001 > nul
setlocal

if exist "dist\DataSorter.exe" (
    echo [INFO] 既存の dist\DataSorter.exe から日本語インストーラを生成します...
    if exist ".\venv\Scripts\python.exe" (
        .\venv\Scripts\python.exe build.py --profile installer_only %*
    ) else if exist ".\.venv\Scripts\python.exe" (
        .\.venv\Scripts\python.exe build.py --profile installer_only %*
    ) else (
        python build.py --profile installer_only %*
    )
) else (
    echo [INFO] dist\DataSorter.exe が存在しないため、商用リリースフルビルドを実行します...
    if exist ".\venv\Scripts\python.exe" (
        .\venv\Scripts\python.exe build.py --profile release %*
    ) else if exist ".\.venv\Scripts\python.exe" (
        .\.venv\Scripts\python.exe build.py --profile release %*
    ) else (
        python build.py --profile release %*
    )
)

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] インストーラの生成に失敗しました (Code: %errorlevel%)
    pause
    exit /b %errorlevel%
)

pause
