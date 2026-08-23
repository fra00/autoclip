import os
import tempfile
from pathlib import Path
from autoclip.config import AutoClipConfig, load_config, ScoringWeights, AnalysisConfig, AudioConfig
from autoclip.cli import clamp_music_volume


class TestAutoClipConfig:
    def test_defaults(self):
        cfg = AutoClipConfig()
        assert cfg.duration == 120.0
        assert cfg.output == "montage.mp4"
        assert cfg.resolution is None
        assert cfg.transition == "cut"
        assert cfg.sort_order == "filename"
        assert cfg.output_format == "mp4"

    def test_custom_values(self):
        cfg = AutoClipConfig(duration=60.0, resolution="1920x1080",
                             transition="crossfade", sort_order="filedate")
        assert cfg.duration == 60.0
        assert cfg.resolution == "1920x1080"
        assert cfg.transition == "crossfade"
        assert cfg.sort_order == "filedate"

    def test_nested_configs(self):
        cfg = AutoClipConfig()
        assert cfg.scoring.min_score == 0.3
        assert cfg.scoring.weights.sharpness == 0.15
        assert cfg.scoring.weights.colorfulness == 0.25
        assert cfg.scoring.weights.motion_interest == 0.25
        assert cfg.scoring.weights.traffic_hint == 0.10
        assert cfg.scoring.use_traffic_hint is False
        assert cfg.scoring.weights.temporal_variation == 0.20
        assert cfg.analysis.window_duration == 3.0
        assert cfg.analysis.window_overlap == 0.5
        assert cfg.segment.min_duration == 2.0
        assert cfg.segment.max_duration == 15.0
        assert cfg.audio.mute_original is True
        assert abs(cfg.audio.music_volume - 0.3) < 0.01
        assert cfg.audio.normalize is True
        assert cfg.audio.target_loudness == -14.0
        assert cfg.blur.enabled is False
        assert cfg.blur.tool_dir is None
        assert cfg.blur.extra_args == []

    def test_scoring_weights_override(self):
        cfg = AutoClipConfig(
            scoring={"weights": {"sharpness": 0.5, "colorfulness": 0.1,
                                 "stability": 0.2, "exposure": 0.1,
                                 "motion_interest": 0.1,
                                 "temporal_variation": 0.0}}
        )
        assert cfg.scoring.weights.sharpness == 0.5
        assert cfg.scoring.weights.colorfulness == 0.1
        assert cfg.scoring.weights.temporal_variation == 0.0

    def test_load_config_default(self):
        cfg = load_config()
        assert cfg.duration == 120.0

        assert cfg.scoring.use_traffic_hint is False

    def test_load_config_from_file(self):
        import tempfile, os
        tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False)
        tmp.write("duration: 45.0\nsort_order: score\noutput: test.mp4\n")
        tmp.close()
        try:
            cfg = load_config(tmp.name)
            assert cfg.duration == 45.0
            assert cfg.sort_order == "score"
            assert cfg.output == "test.mp4"
        finally:
            os.unlink(tmp.name)

    def test_load_blur_from_file(self):
        tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False)
        tmp.write(
            "blur:\n"
            "  enabled: true\n"
            "  tool_dir: C:/OpenCode/bike-plate-blur\n"
            "  extra_args:\n"
            "    - --vehicles\n"
            "    - motorbike\n"
        )
        tmp.close()
        try:
            cfg = load_config(tmp.name)
            assert cfg.blur.enabled is True
            assert cfg.blur.tool_dir == "C:/OpenCode/bike-plate-blur"
            assert cfg.blur.extra_args == ["--vehicles", "motorbike"]
        finally:
            os.unlink(tmp.name)


class TestClampMusicVolume:
    def test_fraction(self):
        assert clamp_music_volume(0.3) == 0.3
        assert clamp_music_volume(1.0) == 1.0
        assert clamp_music_volume(0.0) == 0.0

    def test_percent(self):
        assert abs(clamp_music_volume(30) - 0.3) < 1e-9
        assert clamp_music_volume(100) == 1.0
        assert clamp_music_volume(150) == 1.0

    def test_clamp_negative(self):
        assert clamp_music_volume(-1) == 0.0
