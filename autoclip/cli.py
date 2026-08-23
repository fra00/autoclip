import os
import glob as glob_mod
import click
from pathlib import Path
from autoclip.config import load_config
from autoclip.pipeline import Pipeline


VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".mts", ".m2ts", ".mpg", ".mpeg"}


def clamp_music_volume(value: float) -> float:
    """Accept 0.0-1.0, or 0-100 as percent. Clamp to [0, 1]."""
    v = float(value)
    if v > 1.0:
        v = v / 100.0
    return max(0.0, min(1.0, v))


def resolve_inputs(input_patterns: list[str]) -> list[str]:
    files = []
    for pattern in input_patterns:
        p = Path(pattern)
        if p.is_dir():
            found = [str(f) for f in sorted(p.iterdir())
                     if f.suffix.lower() in VIDEO_EXTENSIONS and f.is_file()]
            if not found:
                click.echo(f"Warning: no video files found in folder '{pattern}'")
            else:
                click.echo(f"  Folder '{pattern}': {len(found)} video files")
            files.extend(found)
        elif p.is_file():
            files.append(str(p.resolve()))
        else:
            matches = sorted(glob_mod.glob(pattern))
            if matches:
                files.extend(m.strip() for m in matches)
            else:
                click.echo(f"Warning: no matches for '{pattern}'")
    return files


@click.group()
def main():
    pass


@main.command()
@click.option("-i", "--input", "input_paths", required=True, multiple=True,
              help="Cartella radice o una o più sottocartelle specifiche")
@click.option("-o", "--output", default=None,
              help="Cartella output (default: ./output/batch/)")
@click.option("-d", "--duration", type=float, default=None,
              help="Durata target per montaggio (secondi)")
@click.option("--strategy", type=click.Choice(["per_folder", "duration_split"]),
              default=None, help="Strategia di suddivisione")
@click.option("--min-source-minutes", type=float, default=None,
              help="Minuti di sorgente per montaggio (default: 30)")
@click.option("--dry-run", is_flag=True, default=False,
              help="Mostra struttura output senza eseguire")
@click.option("--recursive", is_flag=True, default=False,
              help="Cerca cartelle annidate")
@click.option("--resolution", default=None,
              help="Output resolution (e.g. 1920x1080)")
@click.option("--transition", type=click.Choice(["cut", "crossfade"]),
              default=None, help="Transition type")
@click.option("--sort-order", type=click.Choice(["filename", "filedate", "score"]),
              default=None, help="Segment sort order")
@click.option("--workers", type=int, default=None,
              help="Parallel workers (0=auto, default)")
@click.option("--music", default=None,
              help="Background music file path")
@click.option("--music-volume", type=float, default=None,
              help="Volume musica 0.0-1.0 (o 0-100 come percentuale)")
@click.option("--gpu/--no-gpu", default=None,
              help="Use GPU acceleration (h264_nvenc)")
@click.option("--blur/--no-blur", default=None,
              help="Oscura le targhe con bike-plate-blur (dopo i tagli, prima dei fade)")
@click.option("--blur-dir", default=None,
              help="Cartella di bike-plate-blur (contenente blur_plates.py e venv)")
@click.option("--traffic-hint/--no-traffic-hint", default=None,
              help="Bonus empirico per pezzi con altro traffico/moto (colori + moto residuo)")
@click.option("-c", "--config", type=click.Path(exists=True), default=None,
              help="Config file path")
def batch(input_paths, output, duration, strategy, min_source_minutes,
          dry_run, recursive, resolution, transition, sort_order, workers, music, music_volume, gpu,
          blur, blur_dir, traffic_hint, config):
    """Process all subfolders in batch mode.

    Examples:

      autoclip batch -i ClipTest/ -o montaggi/ -d 180

      autoclip batch -i ClipTest/ --dry-run

      autoclip batch -i ClipTest/ --strategy duration_split --min-source-minutes 30
    """
    cfg = load_config(config)

    if duration:
        cfg.duration = duration
    if strategy:
        cfg.batch.strategy = strategy
    if min_source_minutes is not None:
        cfg.batch.min_source_minutes = min_source_minutes
    if dry_run:
        cfg.batch.dry_run = True
    if recursive:
        cfg.batch.recursive = True
    if resolution:
        cfg.resolution = resolution
    if transition:
        cfg.transition = transition
    if sort_order:
        cfg.sort_order = sort_order
    if workers is not None:
        cfg.workers = workers
    if music:
        cfg.audio.background_music = music
    if music_volume is not None:
        cfg.audio.music_volume = clamp_music_volume(music_volume)
    if gpu is not None:
        cfg.gpu = gpu
    if blur is not None:
        cfg.blur.enabled = blur
    if blur_dir:
        cfg.blur.tool_dir = blur_dir
        if blur is None:
            cfg.blur.enabled = True
    if traffic_hint is not None:
        cfg.scoring.use_traffic_hint = traffic_hint
    cfg.batch.root_input = input_paths[0] if len(input_paths) == 1 else str(input_paths)

    if output:
        cfg.output = output
    else:
        from datetime import datetime
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        os.makedirs("output", exist_ok=True)
        cfg.output = f"output/batch_{ts}"
        click.echo(f"  Output auto: {cfg.output}")

    if cfg.blur.enabled and not dry_run:
        from autoclip.assemble.blur import resolve_blur_tool
        resolve_blur_tool(cfg.blur.tool_dir)
        click.echo(f"  Blur targhe: {cfg.blur.tool_dir}")

    from autoclip.pipeline_batch import run_batch
    report = run_batch(cfg, input_paths=list(input_paths))

    total_jobs = len(report.jobs)
    click.echo(f"\nBatch completato: {total_jobs} montaggio/i")
    if dry_run and report.jobs:
        click.echo("\nOutput previsti:")
        for job in report.jobs:
            marker = "OK" if job.splits == 1 else f"({job.split_index}/{job.splits})"
            click.echo(f"  {marker} {os.path.join(report.output_root, job.output_path)}  ({job.target_duration:.0f}s, {len(job.clips)} clip)")


@main.command()
@click.option("-i", "--input", multiple=True, required=True,
              help="Input folder, file, or glob pattern. Can use multiple times.")
@click.option("-o", "--output", default=None,
              help="Output file path (default: ./output/montage_<date>.mp4)")
@click.option("-d", "--duration", type=float, default=None,
              help="Target montage duration in seconds")
@click.option("-c", "--config", type=click.Path(exists=True), default=None,
              help="Config file path")
@click.option("--resolution", default=None,
              help="Output resolution (e.g. 1920x1080)")
@click.option("--transition", type=click.Choice(["cut", "crossfade"]),
              default=None, help="Transition type")
@click.option("--music", default=None,
              help="Background music file path")
@click.option("--music-volume", type=float, default=None,
              help="Volume musica 0.0-1.0 (o 0-100 come percentuale)")
@click.option("--sort-order", type=click.Choice(["filename", "filedate", "score"]),
              default=None, help="Segment sort order")
@click.option("--workers", type=int, default=None,
              help="Parallel workers (0=auto, default)")
@click.option("--gpu/--no-gpu", default=None,
              help="Use GPU acceleration (h264_nvenc)")
@click.option("--blur/--no-blur", default=None,
              help="Oscura le targhe con bike-plate-blur (dopo i tagli, prima dei fade)")
@click.option("--blur-dir", default=None,
              help="Cartella di bike-plate-blur (contenente blur_plates.py e venv)")
@click.option("--traffic-hint/--no-traffic-hint", default=None,
              help="Bonus empirico per pezzi con altro traffico/moto (colori + moto residuo)")
def make(input, output, duration, config, resolution, transition, music, music_volume, sort_order, workers, gpu,
         blur, blur_dir, traffic_hint):
    """Create a montage from input videos.

    Examples:

      autoclip make -i ./clip_folder -o montaggio.mp4 -d 60

      autoclip make -i ./clip_folder -o output/finale.mp4 -d 120 --music sottofondo.mp3

      autoclip make -i clip1.MP4 -i clip2.MP4 -o montaggio.mp4 -d 30 --transition crossfade
    """
    cfg = load_config(config)

    if duration:
        cfg.duration = duration
    if resolution:
        cfg.resolution = resolution
    if transition:
        cfg.transition = transition
    if music:
        cfg.audio.background_music = music
    if music_volume is not None:
        cfg.audio.music_volume = clamp_music_volume(music_volume)
    if sort_order:
        cfg.sort_order = sort_order
    if workers is not None:
        cfg.workers = workers
    if gpu is not None:
        cfg.gpu = gpu
    if blur is not None:
        cfg.blur.enabled = blur
    if blur_dir:
        cfg.blur.tool_dir = blur_dir
        if blur is None:
            cfg.blur.enabled = True
    if traffic_hint is not None:
        cfg.scoring.use_traffic_hint = traffic_hint

    if output:
        cfg.output = output
    else:
        os.makedirs("output", exist_ok=True)
        from datetime import datetime
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        cfg.output = f"output/montage_{ts}.mp4"
        click.echo(f"  Output auto: {cfg.output}")

    click.echo("\nScanning input...")
    input_files = resolve_inputs(list(input))

    if not input_files:
        click.echo("Error: no input files found")
        return

    total_size_gb = sum(os.path.getsize(f) for f in input_files) / (1024**3)
    click.echo(f"\nInput: {len(input_files)} files ({total_size_gb:.1f} GB)")
    click.echo(f"Target: {cfg.duration}s montage")
    click.echo(f"Output: {cfg.output}")
    click.echo(f"Transition: {cfg.transition}")
    if cfg.blur.enabled:
        from autoclip.assemble.blur import resolve_blur_tool
        resolve_blur_tool(cfg.blur.tool_dir)
        click.echo(f"Blur targhe: {cfg.blur.tool_dir}")
    if cfg.scoring.use_traffic_hint:
        click.echo("Traffic hint: on")

    pipeline = Pipeline(cfg)
    result = pipeline.run(input_files)
    click.echo(f"\nDone: {result}")


@main.command()
@click.option("-i", "--input", multiple=True, required=True,
              help="Input folder, file, or glob pattern")
def analyze(input):
    """Analyze input clips and show segment quality scores."""
    click.echo("Analyzing clips...")
    input_files = resolve_inputs(list(input))
    if not input_files:
        click.echo("Error: no input files found")
        return

    from autoclip.ingest.reader import read_clips
    from autoclip.analyze.analyzer import analyze_all_clips

    cfg = load_config()
    clips = read_clips(input_files)

    for c in clips:
        print(f"  {c.id}: {c.duration:.0f}s  {c.width}x{c.height}")

    segments = analyze_all_clips(clips, cfg)
    segments.sort(key=lambda s: s.score, reverse=True)

    print(f"\n{'SOURCE':<14} {'TIME':<12} {'SCORE':<8} {'S':<7} {'C':<7} {'ST':<7} {'E':<7} {'M':<7} {'T':<7}")
    print("-" * 80)
    for s in segments[:20]:
        print(f"{s.source_id:<14} {s.start:.0f}-{s.end:.0f}s  {s.score:<8.3f} {s.sharpness:<7.3f} {s.colorfulness:<7.3f} {s.stability:<7.3f} {s.exposure:<7.3f} {s.motion_interest:<7.3f} {s.traffic_hint:<7.3f}")

    print(f"\nTotal: {len(segments)} segments from {len(clips)} clips")
    print(f"Score range: {min(s.score):.3f} - {max(s.score):.3f}")


@main.command()
@click.option("-t", "--timeline", required=True, type=click.Path(exists=True),
              help="Timeline JSON file")
@click.option("-o", "--output", default=None,
              help="Output file path")
def assemble(timeline, output):
    """Assemble montage from a saved timeline file."""
    import json
    from autoclip.models import Montage
    from autoclip.assemble.renderer import render

    with open(timeline) as f:
        data = json.load(f)

    montage = Montage(**data)
    out = output or montage.timeline.output_path

    click.echo(f"Assembling from {timeline}...")
    click.echo(f"  Segments: {len(montage.segments)}")
    click.echo(f"  Output: {out}")

    import tempfile
    workdir = tempfile.mkdtemp(prefix="autoclip_")

    from autoclip.config import load_config
    cfg = load_config()

    result = render(
        montage, workdir=workdir, output_path=out,
        transition=cfg.transition,
        transition_duration=cfg.transition_duration,
        resolution=montage.timeline.resolution,
        fps=montage.timeline.fps,
        music_path=cfg.audio.background_music,
        music_volume=cfg.audio.music_volume,
        normalize_audio=cfg.audio.normalize,
        target_loudness=cfg.audio.target_loudness,
        gpu=cfg.gpu,
        blur_enabled=cfg.blur.enabled,
        blur_tool_dir=cfg.blur.tool_dir,
        blur_extra_args=cfg.blur.extra_args,
    )

    import shutil
    shutil.rmtree(workdir, ignore_errors=True)
    click.echo(f"Done: {result}")
