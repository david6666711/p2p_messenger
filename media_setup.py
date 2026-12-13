"""Install optional media packages with independent failure handling."""
import pathlib
import subprocess
import sys
import platform

ROOT = pathlib.Path(__file__).resolve().parent

def install(*args):
    return subprocess.call([sys.executable, "-m", "pip", "install", *args], cwd=ROOT) == 0

def main():
    print(f"Python {platform.python_version()} | {platform.machine()} | {sys.executable}", flush=True)
    requirements = ROOT / "requirements-media-extra.txt"
    print("Installing optional video and audio libraries (Whisper excluded).", flush=True)
    if install("-r", str(requirements)):
        print("All media libraries installed. Whisper: use WHISPER_SETUP.bat.")
        return 0
    print("Combined installation failed. Trying each library separately.", flush=True)
    failed = []
    for line in requirements.read_text(encoding="utf-8").splitlines():
        spec = line.strip()
        if not spec or spec.startswith("#"):
            continue
        print(f"Installing {spec}", flush=True)
        if not install(spec):
            failed.append(spec)
    result = subprocess.call([sys.executable, "-m", "pip", "check"], cwd=ROOT)
    if failed:
        print("Unavailable packages: " + ", ".join(failed))
        print("Use 64-bit CPython 3.12 if wheels are unavailable. Other libraries remain installed.")
    if result:
        print("pip check reported dependency conflicts; see output above.")
    print("Optional packages are not required for Studio. Whisper is a separate installation.")
    return 1 if failed or result else 0

if __name__ == "__main__":
    raise SystemExit(main())
