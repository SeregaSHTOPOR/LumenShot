@echo off
setlocal
cd /d "%~dp0"

echo [1/2] Generating LumenShot Windows icon...
".venv\Scripts\python.exe" -c "from pathlib import Path; from PySide6.QtWidgets import QApplication; from lumenshot.icons import export_ico_file; app = QApplication([]); export_ico_file(Path('assets/lumenshot.ico')); print('Icon generated.')"
if errorlevel 1 exit /b 1

echo [2/2] Building fast, Defender-friendly --onedir dist\LumenShot\LumenShot.exe...
".venv\Scripts\pyinstaller.exe" ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --onedir ^
    --name LumenShot ^
    --icon "assets\lumenshot.ico" ^
    --version-file "version_info.txt" ^
    --collect-binaries pyzbar ^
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
    main.py

if errorlevel 1 exit /b 1
echo.
echo Build complete: "%~dp0dist\LumenShot\LumenShot.exe"
endlocal
