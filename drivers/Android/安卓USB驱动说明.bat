@echo off
chcp 65001 >nul
setlocal
title Android USB Driver Help
cd /d "%~dp0..\.."
if not exist "python\python.exe" (
  echo [ERROR] Bundled Python not found.
  pause
  exit /b 1
)
"python\python.exe" "launcher.py" --android-driver-help
pause
