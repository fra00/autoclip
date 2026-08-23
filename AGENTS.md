# AutoClip — Automatic Video Montage Generator

Python CLI tool + PyQt6 desktop UI for GoPro/travel footage. Analyzes clips with OpenCV, selects best segments, and assembles them into a single montage.

## Project Structure

- `autoclip/` — main package
  - `cli.py` — entry point: `autoclip make`, `analyze`, `assemble`, `batch` (Click)
  - `pipeline.py` — Pipeline orchestrator (ingest → analyze → select → render)
  - `pipeline_batch.py` — Batch orchestrator (iterates folders, calls Pipeline for each)
  - `config.py` — Pydantic config model + YAML loader (incl. BatchConfig)
  - `gui.py` — PyQt6 desktop UI
  - `batch/` — batch processing modules
    - `discovery.py` — folder scanning for subfolders with video files
    - `splitter.py` — smart split logic (per_folder / smart_split based on clip density)
  - `ingest/reader.py` — ffprobe metadata extraction
  - `analyze/analyzer.py` — frame extraction via ffmpeg pipe, sliding-window scoring
  - `analyze/quality.py` — OpenCV metrics: sharpness, colorfulness, stability, exposure, motion_interest, traffic_hint
  - `analyze/scorer.py` — weighted score computation + min-max normalization
  - `analyze/scenes.py` — PySceneDetect wrapper (60s timeout fallback)
  - `select/strategy.py` — top-n and coverage segment selection + chronological reorder
  - `segment/cutter.py` — segment extraction via ffmpeg
  - `assemble/renderer.py` — concat demuxer (cut) / xfade filter (crossfade) + audio overlay
  - `assemble/blur.py` — subprocess wrapper for bike-plate-blur (optional plate redaction)
  - `models.py` — Pydantic models: Timeline, SourceClip, Segment, Montage, BatchJob, BatchReport
  - `utils/ffmpeg.py` — ffmpeg/ffprobe path resolution + run helper
- `tests/` — pytest suite (now 98 tests)
- `output/` — generated montages

## Commands

```bash
# Full pipeline
python -m autoclip make -i <folder> -o output/montage.mp4 -d 60 --resolution 1920x1080 --transition cut

# Individual steps
python -m autoclip analyze -i <folder>
python -m autoclip assemble -t timeline.json

# Batch mode (process all subfolders)
python -m autoclip batch -i ClipTest/ -o output/montaggi/ -d 180 --strategy smart_split

# Dry-run batch (preview without rendering)
python -m autoclip batch -i ClipTest/ --dry-run -d 180 --strategy smart_split

# Run UI
python -m autoclip.gui
```

## Test

```bash
python -m pytest tests/ -v
```

## Conventions

- Pydantic v2 models with `model_dump()` (not `.dict()`)
- Config via YAML (`config.default.yaml`), overridable via CLI flags
- All ffmpeg/ffprobe calls go through `autoclip.utils.ffmpeg` (path resolution)
- Segment scoring: colorfulness=0.25, motion_interest=0.25, temporal_variation=0.20, sharpness=0.15, exposure=0.10, stability=0.05
  - Static/parked scenes penalized: high temporal_variation + motion_interest weight (0.45 combined)
  - Optional traffic_hint (off by default, UI checkbox / `--traffic-hint`): +0.10 bonus from residual flow + non-landscape colour. Not a detector.
  - stability kept low (0.05) to avoid rewarding no-motion scenes
- Frame extraction: `fps=2,scale=640:360` via single ffmpeg pipe
- Segment extraction: stream copy (`-c copy`) when no re-encode needed
- Concat: concat demuxer with `-c copy` for cut transitions
- sort_order: "filename" (default), "filedate", or "score"
- File boost: add `_keep` suffix (e.g. `GX010198_keep.MP4`) to give segments +0.25 score boost
- Optional plate blur: `blur.enabled` + `blur.tool_dir` pointing at the bike-plate-blur folder; subprocess after concat, before xfade/audio. Do not vendor torch/YOLO into AutoClip.
