@echo off
cd /d "%~dp0"
if not exist logs mkdir logs 2>nul
if exist logs\launcher.log if not exist logs\launcher.log.1 for %%F in (logs\launcher.log) do if %%~zF GTR 2097152 move /y logs\launcher.log logs\launcher.log.1 >nul
if exist logs\launcher.log for %%F in (logs\launcher.log) do if %%~zF GTR 2097152 move /y logs\launcher.log logs\launcher.log.1 >nul
>>logs\launcher.log echo [%date% %time%] START
where py >nul 2>nul
if errorlevel 1 (
  python studio.py
) else (
  py -3 studio.py
)
set "VORTEX_EXIT=%errorlevel%"
>>logs\launcher.log echo [%date% %time%] EXIT %VORTEX_EXIT%
if not "%VORTEX_EXIT%"=="0" pause
exit /b %VORTEX_EXIT%
