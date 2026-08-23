import os
import tempfile
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

from autoclip.config import AutoClipConfig
from autoclip.pipeline import Pipeline
from autoclip.models import Segment, SourceClip, Timeline, Montage


class TestPipeline:
    def test_init(self):
        cfg = AutoClipConfig()
        p = Pipeline(cfg)
        assert p.config is cfg

    def test_no_valid_clips_raises(self):
        cfg = AutoClipConfig()
        p = Pipeline(cfg)
        with patch("autoclip.pipeline.read_clips", return_value=[]):
            try:
                p.run(["dummy.mp4"])
                assert False, "Should have raised"
            except RuntimeError as e:
                assert "No valid input clips found" in str(e)

    def test_no_segments_raises(self):
        cfg = AutoClipConfig()
        p = Pipeline(cfg)
        clips = [SourceClip(id="a", path="a.mp4", duration=10.0, fps=30, width=1920, height=1080)]
        with patch("autoclip.pipeline.read_clips", return_value=clips):
            with patch("autoclip.pipeline.analyze_all_clips", return_value=[]):
                try:
                    p.run(["a.mp4"])
                    assert False, "Should have raised"
                except RuntimeError as e:
                    assert "No segments found" in str(e)

    @patch("autoclip.pipeline.render")
    @patch("autoclip.pipeline.select_segments")
    @patch("autoclip.pipeline.analyze_all_clips")
    @patch("autoclip.pipeline.read_clips")
    def test_successful_run(self, mock_read, mock_analyze, mock_select, mock_render):
        cfg = AutoClipConfig()
        cfg.output = os.path.join(tempfile.gettempdir(), "test_montage.mp4")
        p = Pipeline(cfg)
        clips = [SourceClip(id="a", path="a.mp4", duration=10.0, fps=30, width=1920, height=1080)]
        segs = [Segment(source_id="a", start=0.0, end=5.0, score=0.9)]
        mock_analyze.return_value = segs
        mock_select.return_value = segs
        mock_render.return_value = "/tmp/test_montage.mp4"

        result = p.run(["a.mp4"])
        assert result == "/tmp/test_montage.mp4"
        mock_analyze.assert_called_once()
        mock_select.assert_called_once()
        mock_render.assert_called_once()
        kwargs = mock_render.call_args.kwargs
        assert kwargs["blur_enabled"] is False
        assert kwargs["blur_tool_dir"] is None
