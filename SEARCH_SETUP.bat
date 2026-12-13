@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python -m pip install -r requirements-search.txt
) else (
  py -3 -m pip install -r requirements-search.txt
)
if errorlevel 1 (
  echo Search dependencies failed. Standard library fallback is available.
  pause
  exit /b 1
)
call START.bat
