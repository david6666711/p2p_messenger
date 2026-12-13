@echo off
cd /d "%~dp0"
echo Optional large media packages for Python 3.11 or 3.12. Not required for Studio.
where py >nul 2>nul
if errorlevel 1 (
  python -m pip install -r requirements-media-extra.txt
) else (
  py -3 -m pip install -r requirements-media-extra.txt
)
if errorlevel 1 (
  echo Some optional packages failed to install. Studio does not require them.
  pause
  exit /b 1
)
echo Done. These packages are optional development tools, not all integrated.
pause
