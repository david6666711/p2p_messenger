"""VORTEX Studio launcher/installer for the current GitHub branch."""
from pathlib import Path
import subprocess, sys, os, shutil

here = Path(__file__).resolve().parent
if (here / "studio.py").is_file() and (here / "ai_studio.py").is_file():
    root = here
else:
    if not shutil.which("git"):
        sys.exit("Install Git for Windows first: https://git-scm.com/download/win")
    target = Path.home() / "VortexStudio_GitHub"
    if target.exists():
        sys.exit(f"Folder exists: {target}. Update with git pull in that folder, then run vortex-studio/INSTALL.bat.")
    subprocess.check_call(["git","clone","-b","vortex-studio","--single-branch","https://github.com/david6666711/p2p_messenger.git",str(target)])
    root = target / "vortex-studio"
if os.name == "nt":
    subprocess.check_call(["cmd.exe","/c","INSTALL.bat"],cwd=root)
else:
    subprocess.check_call([sys.executable,"studio.py"],cwd=root)
