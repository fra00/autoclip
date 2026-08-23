from pathlib import Path
from autoclip.models import SourceClip
from autoclip.batch.splitter import compute_split, compute_folder_summary


def _make_clip(clip_id: str, duration: float) -> SourceClip:
    return SourceClip(
        id=clip_id,
        path=str(Path(f"C:\\videos\\{clip_id}.MP4")),
        duration=duration,
        fps=30,
        width=3840,
        height=2160,
    )


def test_per_folder_single_job():
    clips = [_make_clip("GX010001", 60.0)] * 10
    jobs = compute_split("/test", clips, 180.0, strategy="per_folder")
    assert len(jobs) == 1
    assert jobs[0].splits == 1
    assert jobs[0].target_duration == 180.0
    assert len(jobs[0].clips) == 10


def test_duration_split_creates_multiple_batches():
    # 10 clip da 300s (5min) = 50 min totali, min_source=30 → 2 batch
    clips = [_make_clip(f"GX{n:06d}", 300.0) for n in range(10)]
    jobs = compute_split("/test", clips, 300.0,
                         min_source_minutes=30.0, strategy="duration_split")
    assert len(jobs) == 2
    assert len(jobs[0].clips) == 6  # 6×300=1800s=30min
    assert len(jobs[1].clips) == 4  # resto


def test_duration_split_single_batch_under_threshold():
    # 5 clip da 300s = 25 min totali, min_source=30 → 1 batch
    clips = [_make_clip(f"GX{n:06d}", 300.0) for n in range(5)]
    jobs = compute_split("/test", clips, 300.0,
                         min_source_minutes=30.0, strategy="duration_split")
    assert len(jobs) == 1
    assert len(jobs[0].clips) == 5


def test_duration_split_exact_threshold():
    # 6 clip da 300s = 30 min esatti, min_source=30 → 1 batch
    clips = [_make_clip(f"GX{n:06d}", 300.0) for n in range(6)]
    jobs = compute_split("/test", clips, 300.0,
                         min_source_minutes=30.0, strategy="duration_split")
    assert len(jobs) == 1
    assert len(jobs[0].clips) == 6


def test_duration_split_three_batches():
    # 20 clip da 120s (2min) = 40 min, min_source=15 → 3 batch (15+15+10)
    clips = [_make_clip(f"GX{n:06d}", 120.0) for n in range(20)]
    jobs = compute_split("/test", clips, 180.0,
                         min_source_minutes=15.0, strategy="duration_split")
    assert len(jobs) == 3
    assert len(jobs[0].clips) == 8  # 8×120=960s=16min
    assert len(jobs[2].clips) == 4  # resto 4×120=480s


def test_empty_clips():
    jobs = compute_split("/test", [], 180.0)
    assert jobs == []


def test_per_folder_ignores_min_source():
    clips = [_make_clip(f"GX{n:06d}", 300.0) for n in range(20)]
    jobs = compute_split("/test", clips, 300.0,
                         min_source_minutes=30.0, strategy="per_folder")
    assert len(jobs) == 1
    assert len(jobs[0].clips) == 20


def test_compute_folder_summary_multiple_batches():
    clips = [_make_clip(f"GX{n:06d}", 300.0) for n in range(14)]
    summary = compute_folder_summary("/test", clips, 300.0, min_source_minutes=30.0)
    assert summary["num_clips"] == 14
    assert summary["batches"] == 3  # 14×300=4200s=70min → 30+30+10=3 batch


def test_compute_folder_summary_single_batch():
    clips = [_make_clip(f"GX{n:06d}", 60.0) for n in range(8)]
    summary = compute_folder_summary("/test", clips, 180.0, min_source_minutes=30.0)
    assert summary["num_clips"] == 8
    assert summary["batches"] == 1
