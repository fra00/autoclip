import os
import tempfile
from pathlib import Path

from autoclip.batch.discovery import discover_folders, has_videos, get_video_files


def _make_fake_clip(path: Path, name: str = "test.mp4"):
    f = path / name
    f.write_text("fake video content")
    return f


def test_discover_folders_finds_subfolders():
    with tempfile.TemporaryDirectory() as root:
        root_p = Path(root)
        d1 = root_p / "giorno1"
        d2 = root_p / "giorno2"
        d1.mkdir()
        d2.mkdir()
        _make_fake_clip(d1)
        _make_fake_clip(d2, "test2.mp4")

        folders = discover_folders(root)
        assert len(folders) == 2
        assert any("giorno1" in f for f in folders)
        assert any("giorno2" in f for f in folders)


def test_discover_folders_skips_empty_folders():
    with tempfile.TemporaryDirectory() as root:
        root_p = Path(root)
        (root_p / "vuota").mkdir()
        (root_p / "con_video").mkdir()
        _make_fake_clip(root_p / "con_video")

        folders = discover_folders(root)
        assert len(folders) == 1
        assert "con_video" in folders[0]


def test_discover_folders_exclude():
    with tempfile.TemporaryDirectory() as root:
        root_p = Path(root)
        (root_p / "include").mkdir()
        (root_p / "exclude_me").mkdir()
        _make_fake_clip(root_p / "include")
        _make_fake_clip(root_p / "exclude_me")

        folders = discover_folders(root, exclude=["exclude_me"])
        assert len(folders) == 1
        assert "include" in folders[0]


def test_discover_folders_nonexistent():
    folders = discover_folders("C:\\nonexistent_path_xyz")
    assert folders == []


def test_has_videos_true():
    with tempfile.TemporaryDirectory() as d:
        _make_fake_clip(Path(d))
        assert has_videos(d) is True


def test_has_videos_false():
    with tempfile.TemporaryDirectory() as d:
        assert has_videos(d) is False


def test_get_video_files():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        _make_fake_clip(p, "a.mp4")
        _make_fake_clip(p, "b.MOV")
        (p / "not_video.txt").write_text("text")
        (p / "sub").mkdir()

        files = get_video_files(d)
        assert len(files) == 2
        assert any(f.endswith("a.mp4") for f in files)
        assert any(f.endswith("b.MOV") for f in files)
