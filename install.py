from pathlib import Path
import subprocess, sys, os
root=Path(__file__).resolve().parent
if os.name=="nt":subprocess.check_call(["cmd.exe","/c","INSTALL.bat"],cwd=root)
else:subprocess.check_call([sys.executable,"studio.py"],cwd=root)
