@echo off
cd /d "%~dp0"
title Qishui Music Auto - CLI

rem Prefer the local platform-tools folder so adb always resolves
if exist "%~dp0platform-tools\adb.exe" set "PATH=%~dp0platform-tools;%PATH%"

echo ========================================
echo   Qishui Music Auto - CLI mode
echo ========================================
echo.

rem Only use the bundled runtime: system Python 3.13/3.14 cannot run rapidocr
set "PY=%~dp0python\python.exe"
if not exist "%PY%" (
    echo [ERROR] python runtime not found in this folder.
    echo         Restore the portable package and re-link its python folder.
    echo         Or use the GUI launcher bat in this folder (same runtime needed).
    pause
    exit /b 1
)

if not exist "%~dp0platform-tools\adb.exe" (
    echo [ERROR] adb not found. Check the platform-tools folder.
    pause
    exit /b 1
)

echo [CHECK] adb devices ...
adb devices
echo.

"%PY%" -c "import cv2, numpy, rapidocr_onnxruntime" >nul 2>&1
if errorlevel 1 (
    echo [WARN] OCR dependency missing.
    echo        Install: pip install -r requirements.txt
    echo.
)

echo [START] qishui_auto.py
echo Press Ctrl + C to stop
echo.
"%PY%" qishui_auto.py

echo.
echo Script exited.
pause
