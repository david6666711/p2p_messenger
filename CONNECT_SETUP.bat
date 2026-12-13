@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python -m pip install -r requirements-connect.txt
) else (
  py -3 -m pip install -r requirements-connect.txt
)
if errorlevel 1 (
  echo Dependency installation failed.
  pause
  exit /b 1
)
call START.bat
