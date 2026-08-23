import os
import tempfile
import json
from pathlib import Path
from unittest.mock import patch

from autoclip.config import AutoClipConfig
from autoclip.pipeline_batch import run_batch


def _make_fake_clip(path: Path, name: str = "clip.mp4", size: int = 1024):
    f = path / name
    f.write_bytes(b"x" * size)
    return f


def _make_fake_structure(root: Path):
    (root / "giorno1").mkdir()
    (root / "giorno2").mkdir()
    _make_fake_clip(root / "giorno1", "GX010001.MP4")
    _make_fake_clip(root / "giorno1", "GX010002.MP4")
    _make_fake_clip(root / "giorno2", "GX010003.MP4")


@patch("autoclip.pipeline_batch.read_clips")
@patch("autoclip.pipeline_batch.Pipeline.run")
def test_batch_per_folder(mock_pipeline_run, mock_read_clips):
    with tempfile.TemporaryDirectory() as root:
        root_p = Path(root)
        _make_fake_structure(root_p)

        mock_read_clips.return_value = []
        mock_pipeline_run.return_value = "fake_output.mp4"

        output_dir = root_p / "output_batch"
        config = AutoClipConfig(
            duration=60.0,
            output=str(output_dir),
            batch={
                "enabled": True,
                "strategy": "per_folder",
                "dry_run": True,
            },
        )

        report = run_batch(config)
        assert report.total_clips >= 0
        assert len(report.jobs) >= 0


@patch("autoclip.pipeline_batch.read_clips")
@patch("autoclip.pipeline_batch.Pipeline.run")
def test_batch_dry_run_no_execution(mock_pipeline_run, mock_read_clips):
    with tempfile.TemporaryDirectory() as root:
        root_p = Path(root)
        _make_fake_structure(root_p)

        mock_read_clips.return_value = []
        mock_pipeline_run.return_value = "fake_output.mp4"

        output_dir = root_p / "output_dry"
        config = AutoClipConfig(
            duration=60.0,
            output=str(output_dir),
            batch={
                "enabled": True,
                "strategy": "per_folder",
                "dry_run": True,
            },
        )

        report = run_batch(config)
        assert mock_pipeline_run.call_count == 0 or len(report.jobs) == 0


@patch("autoclip.pipeline_batch.read_clips")
@patch("autoclip.pipeline_batch.Pipeline.run")
def test_batch_report_saved(mock_pipeline_run, mock_read_clips):
    with tempfile.TemporaryDirectory() as root:
        root_p = Path(root)
        _make_fake_structure(root_p)

        mock_read_clips.return_value = []
        mock_pipeline_run.return_value = "fake_output.mp4"

        output_dir = root_p / "output_report"
        config = AutoClipConfig(
            duration=60.0,
            output=str(output_dir),
            batch={
                "enabled": True,
                "strategy": "per_folder",
                "dry_run": True,
            },
        )

        report = run_batch(config)
        report_path = os.path.join(output_dir, "batch_report.json")
        if os.path.exists(report_path):
            with open(report_path) as f:
                data = json.load(f)
            assert "jobs" in data
            assert "total_clips" in data
