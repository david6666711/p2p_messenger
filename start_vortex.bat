@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if not errorlevel 1 (
    python -m vortex.admin
) else (
    py -3 -m vortex.admin
)
if errorlevel 1 (
    echo VORTEX failed. Check Python, tkinter and ports 9100-9102.
    pause
)
endlocal
