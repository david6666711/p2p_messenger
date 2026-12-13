@echo off
cd /d "%~dp0"
echo Faster Whisper uses an isolated Python 3.12 x64 environment.
where py >nul 2>nul
if errorlevel 1 goto missing
py -3.12 -c "import struct,sys;sys.exit(0 if struct.calcsize('P')==8 else 1)"
if errorlevel 1 goto missing
if not exist ".venv-whisper\Scripts\python.exe" (
  py -3.12 -m venv .venv-whisper
  if errorlevel 1 goto failed
)
".venv-whisper\Scripts\python.exe" -c "import sys,struct;sys.exit(0 if sys.version_info[:2]==(3,12) and struct.calcsize('P')==8 else 1)"
if errorlevel 1 goto failed
".venv-whisper\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto failed
".venv-whisper\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements-whisper.txt
if errorlevel 1 goto failed
".venv-whisper\Scripts\python.exe" -m pip check
if errorlevel 1 goto failed
".venv-whisper\Scripts\python.exe" -c "import onnxruntime;import faster_whisper;print('Whisper import OK')"
if errorlevel 1 goto failed
echo Whisper installed in .venv-whisper. Models are not downloaded.
echo Speech recognition is not yet integrated in the editor.
pause
exit /b 0
:missing
echo Install official Python 3.12 x64, then run this script again:
echo winget install --id Python.Python.3.12 -e
echo Existing Python versions do not need to be removed.
pause
exit /b 1
:failed
echo Whisper installation or import failed. See the error above.
echo Other Studio libraries are unaffected.
pause
exit /b 1
