@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python -m pip install -r requirements-windows.txt
) else (
  py -3 -m pip install -r requirements-windows.txt
)
if errorlevel 1 (
  echo Drag and drop dependency failed. Clipboard and menus still work without it.
  pause
  exit /b 1
)
call START.bat
