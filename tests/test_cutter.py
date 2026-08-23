import os
import tempfile
from pathlib import Path
from autoclip.segment.cutter import prepare_concat_file


class TestPrepareConcatFile:
    def test_basic(self):
        path = prepare_concat_file(["seg1.mp4", "seg2.mp4"])
        try:
            with open(path) as f:
                content = f.read()
            assert "file '" in content
            assert "seg1.mp4" in content
            assert "seg2.mp4" in content
            lines = content.strip().split("\n")
            assert len(lines) == 2
        finally:
            os.unlink(path)

    def test_single_segment(self):
        path = prepare_concat_file(["only.mp4"])
        try:
            with open(path) as f:
                content = f.read()
            assert "only.mp4" in content
        finally:
            os.unlink(path)

    def test_uses_absolute_posix_paths(self):
        path = prepare_concat_file([r"C:\test\file.mp4"])
        try:
            with open(path) as f:
                content = f.read()
            # Should be posix-style for ffmpeg concat
            assert "C:/test/file.mp4" in content or "/test/file.mp4" in content
        finally:
            os.unlink(path)

    def test_empty_list(self):
        path = prepare_concat_file([])
        try:
            with open(path) as f:
                content = f.read()
            assert content.strip() == ""
        finally:
            os.unlink(path)
