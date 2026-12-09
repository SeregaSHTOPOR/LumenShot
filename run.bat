@echo off
cd /d "%~dp0"
if exist "dist\LumenShot\LumenShot.exe" (
    start "" "dist\LumenShot\LumenShot.exe" %*
) else (
    start "" ".venv\Scripts\pythonw.exe" "main.py" %*
)
