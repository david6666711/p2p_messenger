@echo off
cd /d "%~dp0"
if not exist logs mkdir logs 2>nul
if exist logs\launcher.log for %%F in (logs\launcher.log) do if %%~zF GTR 2097152 move /y logs\launcher.log logs\launcher.log.1 >nul
>>logs\launcher.log echo [%date% %time%] INSTALL started
where py >nul 2>nul
if errorlevel 1 (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Install Python 3.11 or newer from python.org first.
    echo https://www.python.org/downloads/windows/
    pause
    exit /b 1
  )
)
where ffmpeg >nul 2>nul
if not errorlevel 1 goto launch
if exist "bin\ffmpeg.exe" goto launch
where winget >nul 2>nul
if errorlevel 1 (
  echo Install FFmpeg from https://ffmpeg.org/download.html
  echo Put ffmpeg.exe, ffprobe.exe and ffplay.exe into the bin folder.
  pause
  exit /b 1
)
>>logs\launcher.log echo [%date% %time%] Installing FFmpeg via winget
winget install --id Gyan.FFmpeg -e --accept-package-agreements --accept-source-agreements
set "VORTEX_INSTALL_EXIT=%errorlevel%"
>>logs\launcher.log echo [%date% %time%] winget exit %VORTEX_INSTALL_EXIT%
if not "%VORTEX_INSTALL_EXIT%"=="0" echo If installation failed, install FFmpeg manually.
:launch
call START.bat
