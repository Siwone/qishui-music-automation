@echo off
cd /d "%~dp0"
title Qishui Music Automation - Console
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set "PY=%~dp0python\python.exe"

if not exist "%PY%" (
    echo ============================================
    echo  [ERROR] python runtime not found here:
    echo         %PY%
    echo.
    echo  Restore the portable package first, then
    echo  re-link its python folder to this one.
    echo ============================================
    echo.
    pause
    exit /b 1
)

echo ============================================
echo   Qishui Music Automation - Console
echo   Keep this window open while running.
echo ============================================
echo.

"%PY%" "%~dp0qishui_gui.py"
set "RC=%errorlevel%"

echo.
echo --------------------------------------------
if "%RC%"=="0" (
    echo  Console closed normally.
) else (
    echo  Console exited with code %RC%.
    echo  Scroll up to see the error above.
)
echo --------------------------------------------
echo  Press any key to close this window.
pause >nul
exit /b %RC%
