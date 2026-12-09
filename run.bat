@echo off
cd /d "%~dp0"
if exist "dist\LumenShot.exe" (
    start "" "dist\LumenShot.exe" %*
) else (
    start "" ".venv\Scripts\pythonw.exe" "main.py" %*
)
