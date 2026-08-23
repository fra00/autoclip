from pathlib import Path
from unittest.mock import patch

import pytest

from autoclip.assemble.blur import (
    BlurToolError,
    find_blur_python,
    find_blur_script,
    probe_blur_tool,
    resolve_blur_tool,
    run_plate_blur,
)


def _fake_tool_dir(tmp_path: Path, with_venv: bool = True) -> Path:
    (tmp_path / "blur_plates.py").write_text("# fake\n", encoding="utf-8")
    if with_venv:
        py = tmp_path / "venv" / "Scripts" / "python.exe"
        py.parent.mkdir(parents=True)
        py.write_text("", encoding="utf-8")
    return tmp_path


class TestProbeBlurTool:
    def test_empty_dir(self):
        ok, msg = probe_blur_tool("")
        assert ok is False
        assert "Seleziona" in msg

    def test_missing_folder(self, tmp_path):
        ok, msg = probe_blur_tool(str(tmp_path / "nope"))
        assert ok is False
        assert "non valida" in msg

    def test_missing_script(self, tmp_path):
        ok, msg = probe_blur_tool(str(tmp_path))
        assert ok is False
        assert "blur_plates.py" in msg

    def test_missing_venv(self, tmp_path):
        _fake_tool_dir(tmp_path, with_venv=False)
        ok, msg = probe_blur_tool(str(tmp_path))
        assert ok is False
        assert "venv" in msg

    def test_ready(self, tmp_path):
        _fake_tool_dir(tmp_path)
        ok, msg = probe_blur_tool(str(tmp_path))
        assert ok is True
        assert "Pronto" in msg
        assert find_blur_script(tmp_path).name == "blur_plates.py"
        assert find_blur_python(tmp_path) is not None


class TestResolveAndRun:
    def test_resolve_raises(self):
        with pytest.raises(BlurToolError):
            resolve_blur_tool(None)

    def test_run_plate_blur_command(self, tmp_path):
        tool = _fake_tool_dir(tmp_path)
        inp = tmp_path / "in.mp4"
        out = tmp_path / "out.mp4"
        inp.write_bytes(b"x")
        cache = tmp_path / "cache.jsonl"

        class FakeProc:
            def __init__(self):
                self.stdout = iter(["detecting\n", "done\n"])

            def wait(self):
                out.write_bytes(b"blurred")
                return 0

        with patch("autoclip.assemble.blur.subprocess.Popen", return_value=FakeProc()) as popen:
            result = run_plate_blur(
                str(inp), str(out), str(tool),
                cache_path=str(cache),
                extra_args=["--vehicles", "motorbike"],
            )
        assert result == str(out)
        cmd = popen.call_args[0][0]
        assert cmd[0] == str(find_blur_python(tool))
        assert "-u" in cmd
        assert str(find_blur_script(tool)) in cmd
        assert str(inp) in cmd
        assert str(out) in cmd
        assert "--detect-cache" in cmd
        assert "--vehicles" in cmd
        assert popen.call_args.kwargs["cwd"] == str(tool)

    def test_run_nonzero_exit(self, tmp_path):
        tool = _fake_tool_dir(tmp_path)
        inp = tmp_path / "in.mp4"
        out = tmp_path / "out.mp4"
        inp.write_bytes(b"x")

        class FakeProc:
            stdout = iter(["fail\n"])

            def wait(self):
                return 2

        with patch("autoclip.assemble.blur.subprocess.Popen", return_value=FakeProc()):
            with pytest.raises(BlurToolError, match="codice 2"):
                run_plate_blur(str(inp), str(out), str(tool))


class TestRenderBlurGuard:
    def test_enabled_without_dir_raises(self, tmp_path):
        from autoclip.assemble.renderer import render
        from autoclip.models import Montage, Segment, Timeline

        montage = Montage(
            timeline=Timeline(output_path=str(tmp_path / "out.mp4"), target_duration=5.0),
            sources=[],
            segments=[Segment(source_id="a", start=0.0, end=3.0, score=0.9)],
        )
        with pytest.raises(RuntimeError, match="manca la cartella"):
            render(
                montage,
                workdir=str(tmp_path),
                output_path=str(tmp_path / "out.mp4"),
                blur_enabled=True,
                blur_tool_dir=None,
            )
