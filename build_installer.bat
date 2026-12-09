@echo off
setlocal
cd /d "%~dp0"

echo === [1/2] Building --onedir LumenShot application ===
call build_exe.bat
if errorlevel 1 exit /b 1

echo.
echo === [2/2] Compiling clean native Windows installer (Inno Setup 6) ===
set "ISCC="
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if exist "C:\Program Files\Inno Setup 6\ISCC.exe" set "ISCC=C:\Program Files\Inno Setup 6\ISCC.exe"

if "%ISCC%"=="" (
    echo ERROR: Inno Setup 6 ^(ISCC.exe^) not found! Install via: winget install JRSoftware.InnoSetup
    exit /b 1
)

"%ISCC%" "lumenshot.iss"
if errorlevel 1 exit /b 1

echo.
echo Clean Inno Setup Installer ready: "%~dp0dist\LumenShot_Setup.exe"
endlocal
