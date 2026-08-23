import subprocess
import shutil
import sys
from pathlib import Path

_BUNDLE_CANDIDATES = [
    Path(__file__).resolve().parent.parent.parent / "ffmpeg" / "bin",
]

if getattr(sys, "frozen", False):
    _BUNDLE_CANDIDATES.insert(0, Path(sys.executable).parent / "ffmpeg" / "bin")

_COMMON_PATHS = [
    r"C:\ffmpeg\bin",
    r"C:\Program Files\ffmpeg\bin",
    "/usr/bin",
    "/usr/local/bin",
]


def _find(exe: str) -> str:
    name = f"{exe}.exe" if sys.platform.startswith("win") else exe
    for base in _BUNDLE_CANDIDATES:
        p = base / name
        if p.exists():
            return str(p)
    found = shutil.which(exe)
    if found:
        return found
    for base in _COMMON_PATHS:
        p = Path(base) / name
        if p.exists():
            return str(p)
    return exe


FFMPEG = _find("ffmpeg")
FFPROBE = _find("ffprobe")


def run_ffmpeg(args: list[str], timeout: int = 3600) -> bool:
    if not FFMPEG:
        print("Warning: ffmpeg not found")
        return False
    try:
        subprocess.run([FFMPEG, "-y"] + args,
                       capture_output=True, timeout=timeout, check=True)
        return True
    except subprocess.CalledProcessError:
        return False
