@echo off
setlocal
cd /d "%~dp0"

echo === [1/2] Building LumenShot.exe ===
call build_exe.bat
if errorlevel 1 exit /b 1

echo.
echo === [2/2] Building single-file dist\LumenShot_Setup.exe ===
".venv\Scripts\pyinstaller.exe" ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --onefile ^
    --name LumenShot_Setup ^
    --icon "assets\lumenshot.ico" ^
    --add-data "dist\LumenShot.exe;payload" ^
    --exclude-module PySide6.QtWebEngineCore ^
    --exclude-module PySide6.QtWebEngineWidgets ^
    --exclude-module PySide6.QtWebEngineQuick ^
    --exclude-module PySide6.QtPdf ^
    --exclude-module PySide6.QtPdfWidgets ^
    --exclude-module PySide6.Qt3DCore ^
    --exclude-module PySide6.Qt3DRender ^
    --exclude-module PySide6.QtMultimedia ^
    --exclude-module PySide6.QtMultimediaWidgets ^
    --exclude-module PySide6.QtQml ^
    --exclude-module PySide6.QtQuick ^
    --exclude-module PySide6.QtQuickWidgets ^
    --exclude-module PySide6.QtDesigner ^
    --exclude-module PySide6.QtSql ^
    --exclude-module PySide6.QtTest ^
    --exclude-module PIL ^
    --exclude-module pyzbar ^
    installer.py

if errorlevel 1 exit /b 1
echo.
echo Installer ready: "%~dp0dist\LumenShot_Setup.exe"
endlocal
