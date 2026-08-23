# AutoClip — Automatic Video Montage Generator

Python CLI + PyQt6 desktop UI for GoPro/travel footage. OpenCV scoring, segment selection, ffmpeg assemble.

## Layout

- `autoclip/` — package
  - `cli.py` — `python -m autoclip make|analyze|assemble|batch` (Click)
  - `gui.py` — PyQt6 (`python -m autoclip.gui`)
  - `pipeline.py` / `pipeline_batch.py`
  - `config.py` — Pydantic + YAML (`config.default.yaml`)
  - `models.py` — Timeline, SourceClip, Segment, Montage, BatchJob, BatchReport
  - `ingest/reader.py` — ffprobe; `gopro_mtp.py` — GoPro import
  - `analyze/analyzer.py` — ffmpeg pipe, sliding windows
  - `analyze/quality.py` — sharpness, colorfulness, stability, exposure, motion_interest, temporal_variation, traffic_hint
  - `analyze/scorer.py` — weighted score + min-max normalize
  - `analyze/scenes.py` — PySceneDetect, 60s timeout fallback
  - `select/strategy.py` — top-n / coverage + reorder
  - `segment/cutter.py` — ffmpeg extract
  - `assemble/renderer.py` — concat (`cut`) / xfade (`crossfade`) + music
  - `assemble/blur.py` — subprocess `bike-plate-blur` (`blur_plates.py` + venv)
  - `batch/discovery.py`, `batch/splitter.py` — `per_folder` / `duration_split`
  - `utils/ffmpeg.py` — resolve bundled `ffmpeg/bin`, PATH, `C:\ffmpeg\bin`
- `tests/` — pytest (120 tests)
- `docs/guida_utente.md` — in-app help (F1)

## Commands

```bash
python -m autoclip.gui
python -m autoclip make -i <folder> -o output/montage.mp4 -d 60 --resolution 1920x1080 --transition cut
python -m autoclip analyze -i <folder>
python -m autoclip assemble -t timeline.json
python -m autoclip batch -i ClipTest/ -o output/montaggi/ -d 180 --strategy duration_split
python -m autoclip batch -i ClipTest/ --dry-run -d 180 --strategy per_folder
python -m pytest tests/ -v
```

`make`/`batch` flags: `--sort-order filename|filedate|score`, `--workers N`, `--gpu/--no-gpu`, `--music`, `--music-volume`, `--blur --blur-dir <dir>`, `--traffic-hint`, `-c config.yaml`.

## Conventions

- Pydantic v2: `model_dump()` (not `.dict()`)
- Config: `config.default.yaml`
- All ffmpeg/ffprobe via `autoclip.utils.ffmpeg`
- Scoring weights: colorfulness 0.25, motion_interest 0.25, temporal_variation 0.20, sharpness 0.15, exposure 0.10, stability 0.05
  - Parked/static scenes: motion_interest + temporal_variation = 0.45
  - Optional `traffic_hint` (off by default, UI / `--traffic-hint`): +0.10 residual flow + non-landscape colour. Not a detector
- Frames: `fps=2,scale=640:360` single ffmpeg pipe
- Cuts: stream copy (`-c copy`) when possible; concat demuxer + `-c copy` for `cut`
- `sort_order`: `filename` (default), `filedate`, `score`
- Preferred clips: `_keep` in stem (e.g. `GX010198_keep.MP4`) → +0.25
- Plate blur: `blur.enabled` + `blur.tool_dir` → sibling `bike-plate-blur` with `blur_plates.py` + venv; after concat, before xfade/audio. Do not vendor torch/YOLO
- Original clip audio is muted; `audio.music_volume` default 0.3
