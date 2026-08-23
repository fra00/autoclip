import os
import json
import sys
from pathlib import Path
from datetime import datetime

from autoclip.config import AutoClipConfig
from autoclip.models import SourceClip, BatchJob, BatchReport
from autoclip.batch.discovery import discover_folders, get_video_files, get_folder_size_gb
from autoclip.batch.splitter import compute_split, compute_folder_summary
from autoclip.ingest.reader import read_clips
from autoclip.pipeline import Pipeline


def run_batch(config: AutoClipConfig, root_input: str | None = None,
              input_paths: list[str] | None = None) -> BatchReport:
    from autoclip.utils.sleep import KeepAwake
    with KeepAwake():
        return _run_batch_impl(config, root_input, input_paths)


def _run_batch_impl(config: AutoClipConfig, root_input: str | None = None,
                    input_paths: list[str] | None = None) -> BatchReport:
    root = root_input or getattr(config.batch, 'root_input', None) or config.output
    output_root = config.output
    target_duration = config.duration
    strategy = config.batch.strategy
    min_source = config.batch.min_source_minutes
    max_dur = config.batch.max_duration_per_output
    dry_run = config.batch.dry_run
    recursive = config.batch.recursive
    exclude = config.batch.exclude_patterns
    suffix = config.batch.output_suffix

    print(f"\n{'='*60}")
    print(f"  BATCH MODE - {root}")
    print(f"  Strategy: {strategy} | Target: {target_duration}s per output")
    print(f"  Min source/batch: {min_source}m | Max dur/output: {max_dur}s")
    print(f"{'='*60}\n")

    if dry_run:
        config.batch.dry_run = True

    if input_paths and len(input_paths) > 1:
        folders = [p for p in input_paths if os.path.isdir(p)]
        if not folders:
            print("  Nessuna cartella trovata tra i percorsi specificati.")
            return BatchReport(
                root_input=root, output_root=output_root,
                total_clips=0, total_duration_hours=0, jobs=[],
                duration_per_job=target_duration,
            )
    else:
        single = input_paths[0] if input_paths else root
        folders = discover_folders(single, recursive=recursive, exclude=exclude)
    if not folders:
        print("  Nessuna cartella con video trovata.")
        return BatchReport(
            root_input=root,
            output_root=output_root,
            total_clips=0,
            total_duration_hours=0,
            jobs=[],
            duration_per_job=target_duration,
        )

    print(f"  Trovate {len(folders)} cartelle con video:\n")
    for f in folders:
        name = Path(f).name
        files = get_video_files(f)
        size = get_folder_size_gb(f)
        print(f"    {name}: {len(files)} files, {size:.1f} GB")

    os.makedirs(output_root, exist_ok=True)

    all_jobs: list[BatchJob] = []
    total_clips = 0
    total_duration = 0.0

    for folder in folders:
        folder_name = Path(folder).name
        print(f"\n{'-'*50}")
        print(f"  [{folder_name}]")
        print(f"{'-'*50}")

        input_files = get_video_files(folder)
        if not input_files:
            print(f"    Nessun video, salto.")
            continue

        clips = read_clips(input_files)
        if not clips:
            print(f"    Nessun clip valido, salto.")
            continue

        total_clips += len(clips)
        total_duration += sum(c.duration for c in clips)

        summary = compute_folder_summary(
            folder, clips, target_duration,
            min_source_minutes=min_source
        )
        print(f"    Clip: {summary['num_clips']}, "
              f"Durata tot: {summary['total_duration_min']:.1f}m, "
              f"Batch: {summary['batches']}")
        if summary['batches'] > 1:
            print(f"    -> Divisione in {summary['batches']} montaggi da {summary['duration_per_batch']:.0f}s ciascuno")
        else:
            print(f"    OK -> 1 montaggio")

        folder_jobs = compute_split(
            folder, clips, target_duration,
            min_source_minutes=min_source,
            strategy=strategy,
            output_suffix=suffix,
        )
        all_jobs.extend(folder_jobs)

        for job in folder_jobs:
            out_dir = output_root
            if config.batch.keep_folder_structure:
                out_dir = os.path.join(output_root, folder_name)
            os.makedirs(out_dir, exist_ok=True)
            output_path = os.path.join(out_dir, job.output_path)

            if dry_run:
                clip_names = ", ".join(c.id for c in job.clips[:5])
                if len(job.clips) > 5:
                    clip_names += f" ... (+{len(job.clips)-5})"
                if job.splits > 1:
                    print(f"      Part {job.split_index}/{job.splits}: {job.target_duration:.0f}s -> {output_path}")
                    print(f"        Clip: {len(job.clips)} ({clip_names})")
                else:
                    print(f"      -> {output_path}")
            else:
                print(f"    Elaborazione part {job.split_index}/{job.splits} "
                      f"({len(job.clips)} clip, {job.target_duration:.0f}s target)...")

                job_config = config.model_copy(deep=True)
                job_config.duration = job.target_duration
                job_config.output = output_path
                job_config.batch.enabled = True
                job_config.audio = config.audio.model_copy(deep=True)

                pipeline = Pipeline(job_config)
                try:
                    pipeline.run([c.path for c in job.clips])
                    print(f"      OK {output_path}")
                except Exception as e:
                    print(f"      ERR Errore: {e}")
                    if config.batch.dry_run:
                        raise

    hours = total_duration / 3600
    print(f"\n{'='*60}")
    print(f"  BATCH COMPLETE")
    print(f"  Cartelle: {len(folders)}")
    print(f"  Clip totali: {total_clips}")
    print(f"  Durata totale: {hours:.1f} ore ({total_duration/60:.0f} min)")
    print(f"  Montaggi generati: {len(all_jobs)}")
    if not dry_run:
        print(f"  Output: {os.path.abspath(output_root)}")
    print(f"{'='*60}\n")

    report = BatchReport(
        root_input=root,
        output_root=output_root,
        total_clips=total_clips,
        total_duration_hours=round(hours, 2),
        jobs=all_jobs,
        duration_per_job=target_duration,
    )

    report_path = os.path.join(output_root, "batch_report.json")
    with open(report_path, "w") as f:
        json.dump(report.model_dump(), f, indent=2)
    print(f"Report salvato: {report_path}")

    return report
