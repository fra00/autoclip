import os
from pathlib import Path
import yaml
from pydantic import BaseModel

class ScoringWeights(BaseModel):
    sharpness: float = 0.15
    colorfulness: float = 0.25
    stability: float = 0.05
    exposure: float = 0.10
    motion_interest: float = 0.25
    temporal_variation: float = 0.20
    traffic_hint: float = 0.10  # used only if scoring.use_traffic_hint is true

class AnalysisConfig(BaseModel):
    scene_detector: str = "adaptive"
    scene_threshold: float = 27.0
    window_duration: float = 3.0
    window_overlap: float = 0.5

class ScoringConfig(BaseModel):
    weights: ScoringWeights = ScoringWeights()
    min_score: float = 0.3
    preferred_suffixes: dict[str, float] = {"_keep": 0.25}
    use_traffic_hint: bool = False

class SegmentConfig(BaseModel):
    min_duration: float = 2.0
    max_duration: float = 15.0

class AudioConfig(BaseModel):
    mute_original: bool = True
    background_music: str | None = None
    music_volume: float = 0.3
    normalize: bool = True
    target_loudness: float = -14.0

class BatchConfig(BaseModel):
    enabled: bool = False
    strategy: str = "per_folder"
    max_duration_per_output: float = 600.0
    min_source_minutes: float = 30.0
    keep_folder_structure: bool = True
    output_suffix: str = "montaggio"
    dry_run: bool = False
    recursive: bool = False
    exclude_patterns: list[str] = []
    root_input: str = ""

class BlurConfig(BaseModel):
    enabled: bool = False
    tool_dir: str | None = None
    extra_args: list[str] = []

class AutoClipConfig(BaseModel):
    duration: float = 120.0
    output: str = "montage.mp4"
    resolution: str | None = None
    fps: float | None = None
    transition: str = "cut"
    transition_duration: float = 0.5
    sort_order: str = "filename"
    analysis: AnalysisConfig = AnalysisConfig()
    scoring: ScoringConfig = ScoringConfig()
    segment: SegmentConfig = SegmentConfig()
    audio: AudioConfig = AudioConfig()
    batch: BatchConfig = BatchConfig()
    blur: BlurConfig = BlurConfig()
    gpu: bool = False
    workers: int = 0
    output_format: str = "mp4"

def load_config(path: str | None = None) -> AutoClipConfig:
    if path and os.path.exists(path):
        with open(path) as f:
            data = yaml.safe_load(f)
        return AutoClipConfig(**data)
    default_path = Path(__file__).parent.parent / "config.default.yaml"
    if default_path.exists():
        with open(default_path) as f:
            data = yaml.safe_load(f)
        return AutoClipConfig(**data)
    return AutoClipConfig()
