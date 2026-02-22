@echo off
setlocal

cd /d "%~dp0"

where uv >nul 2>nul
if %errorlevel%==0 (
    uv run notion-batch-importer
    goto :end
)

if exist ".venv\Scripts\python.exe" (
    set "PYTHONPATH=%CD%\src"
    ".venv\Scripts\python.exe" -m notion_batch_importer
    goto :end
)

echo [ERROR] Could not find a runnable environment.
echo Install uv and run "uv sync", or create a local .venv first.
pause

:end
endlocal
