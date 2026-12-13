@echo off
cd /d "%~dp0"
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
winget install --id Gyan.FFmpeg -e --accept-package-agreements --accept-source-agreements
if errorlevel 1 echo If installation failed, install FFmpeg manually.
:launch
call START.bat
