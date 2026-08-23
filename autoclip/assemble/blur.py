"""Call the external bike-plate-blur CLI (subprocess, separate venv)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


class BlurToolError(RuntimeError):
    """bike-plate-blur is missing, incomplete, or failed."""


_PYTHON_CANDIDATES = (
    "venv/Scripts/python.exe",
    "venv/Scripts/python",
    "venv/bin/python",
    "venv/bin/python3",
    ".venv/Scripts/python.exe",
    ".venv/Scripts/python",
    ".venv/bin/python",
    ".venv/bin/python3",
)


def default_blur_tool_dir() -> str:
    """Sibling folder next to the AutoClip repo, if it looks like bike-plate-blur."""
    sibling = Path(__file__).resolve().parent.parent.parent.parent / "bike-plate-blur"
    if (sibling / "blur_plates.py").is_file():
        return str(sibling)
    return ""


def find_blur_python(tool_dir: str | Path) -> Path | None:
    root = Path(tool_dir)
    for rel in _PYTHON_CANDIDATES:
        candidate = root / rel
        if candidate.is_file():
            return candidate
    return None


def find_blur_script(tool_dir: str | Path) -> Path | None:
    script = Path(tool_dir) / "blur_plates.py"
    return script if script.is_file() else None


def probe_blur_tool(tool_dir: str | None) -> tuple[bool, str]:
    """Return (ok, status message) for the UI / CLI."""
    if not tool_dir or not str(tool_dir).strip():
        return False, "Seleziona la cartella di bike-plate-blur"
    root = Path(tool_dir)
    if not root.is_dir():
        return False, "Cartella non valida"
    if find_blur_script(root) is None:
        return False, "Manca blur_plates.py in questa cartella"
    if find_blur_python(root) is None:
        return False, "Manca il venv di bike-plate-blur (venv\\Scripts\\python.exe)"
    return True, "Pronto (blur_plates.py + venv)"


def resolve_blur_tool(tool_dir: str | None) -> tuple[Path, Path]:
    """Return (python, blur_plates.py) or raise BlurToolError."""
    ok, msg = probe_blur_tool(tool_dir)
    if not ok:
        raise BlurToolError(msg)
    root = Path(tool_dir)
    python = find_blur_python(root)
    script = find_blur_script(root)
    assert python is not None and script is not None
    return python, script


def run_plate_blur(
    input_path: str,
    output_path: str,
    tool_dir: str,
    cache_path: str | None = None,
    extra_args: list[str] | None = None,
) -> str:
    """Run blur_plates.py on a silent concat. cwd is tool_dir so config.toml / weights resolve."""
    python, script = resolve_blur_tool(tool_dir)
    cmd = [str(python), "-u", str(script), input_path, output_path]
    if cache_path:
        cmd += ["--detect-cache", cache_path]
    if extra_args:
        cmd += list(extra_args)

    print(f"    bike-plate-blur: {script}")
    proc = subprocess.Popen(
        cmd,
        cwd=str(Path(tool_dir)),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        sys.stdout.write(f"    [blur] {line}")
        sys.stdout.flush()
    rc = proc.wait()
    if rc != 0:
        raise BlurToolError(
            f"bike-plate-blur è uscito con codice {rc}. "
            "Vedi le righe [blur] nel log (ffmpeg / detection)."
        )
    if not os.path.isfile(output_path):
        raise BlurToolError("bike-plate-blur non ha prodotto il file di output")
    return output_path
