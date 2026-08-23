from pathlib import Path
from autoclip.models import SourceClip, BatchJob


def compute_split(folder: str, clips: list[SourceClip],
                  target_duration: float,
                  min_source_minutes: float = 30.0,
                  strategy: str = "per_folder",
                  output_suffix: str = "montaggio") -> list[BatchJob]:
    if not clips:
        return []

    folder_name = Path(folder).name

    if strategy == "per_folder":
        return [
            BatchJob(
                folder=folder, clips=clips,
                target_duration=target_duration,
                strategy=strategy, splits=1,
                split_index=1,
                output_path=f"{folder_name}_{output_suffix}.mp4",
            )
        ]

    # duration_split: accumula clip in ordine fino a coprire min_source_minutes
    min_source_sec = min_source_minutes * 60
    jobs = []
    current_clips = []
    current_dur = 0.0
    split_idx = 1

    for clip in clips:
        current_clips.append(clip)
        current_dur += clip.duration
        if current_dur >= min_source_sec:
            out_name = f"{folder_name}_{output_suffix}_p{split_idx}.mp4"
            jobs.append(BatchJob(
                folder=folder, clips=list(current_clips),
                target_duration=target_duration,
                strategy=strategy, splits=0,
                split_index=split_idx,
                output_path=out_name,
            ))
            current_clips = []
            current_dur = 0.0
            split_idx += 1

    if current_clips:
        out_name = f"{folder_name}_{output_suffix}_p{split_idx}.mp4"
        jobs.append(BatchJob(
            folder=folder, clips=current_clips,
            target_duration=target_duration,
            strategy=strategy, splits=0,
            split_index=split_idx,
            output_path=out_name,
        ))

    for job in jobs:
        job.splits = len(jobs)

    return jobs


def compute_folder_summary(folder: str, clips: list[SourceClip],
                           target_duration: float,
                           min_source_minutes: float = 30.0) -> dict:
    num = len(clips)
    total_dur = sum(c.duration for c in clips)
    total_min = total_dur / 60
    min_source_sec = min_source_minutes * 60

    batches = 0
    acc = 0.0
    for clip in clips:
        acc += clip.duration
        if acc >= min_source_sec:
            batches += 1
            acc = 0.0
    if acc > 0:
        batches += 1

    return {
        "folder": folder,
        "folder_name": Path(folder).name,
        "num_clips": num,
        "total_duration_min": round(total_min, 1),
        "min_source_minutes": min_source_minutes,
        "batches": batches,
        "duration_per_batch": target_duration,
    }
