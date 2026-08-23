from pathlib import Path
from pydantic import BaseModel


class Timeline(BaseModel):
    version: str = "1.0"
    output_path: str = "montage.mp4"
    target_duration: float
    target_format: str = "mp4"
    resolution: str | None = None
    fps: float | None = None

class SourceClip(BaseModel):
    id: str
    path: str
    duration: float
    fps: float
    width: int
    height: int

class Segment(BaseModel):
    source_id: str
    source_path: str = ""
    start: float
    end: float
    sharpness: float = 0.0
    colorfulness: float = 0.0
    stability: float = 0.0
    exposure: float = 0.0
    motion_interest: float = 0.0
    temporal_variation: float = 0.0
    traffic_hint: float = 0.0
    score: float = 0.0
    transition_in: str = "cut"
    transition_out: str = "cut"

class BatchJob(BaseModel):
    folder: str
    clips: list[SourceClip]
    target_duration: float
    strategy: str
    splits: int = 1
    split_index: int = 1
    output_path: str

class BatchReport(BaseModel):
    root_input: str
    output_root: str
    total_clips: int
    total_duration_hours: float
    jobs: list[BatchJob]
    duration_per_job: float

class Montage(BaseModel):
    timeline: Timeline
    sources: list[SourceClip]
    segments: list[Segment]
