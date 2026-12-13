@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python media_setup.py
) else (
  py -3 media_setup.py
)
set "VORTEX_EXIT=%errorlevel%"
echo.
echo Installer exit code: %VORTEX_EXIT%
echo Whisper is separate: WHISPER_SETUP.bat
pause
exit /b %VORTEX_EXIT%
