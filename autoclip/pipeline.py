import os
import json
import sys
import traceback
import tempfile
from pathlib import Path

from autoclip.config import AutoClipConfig
from autoclip.models import Montage, Timeline, SourceClip
from autoclip.ingest.reader import read_clips
from autoclip.analyze.analyzer import analyze_all_clips
from autoclip.select.strategy import select_segments
from autoclip.assemble.renderer import render
from autoclip.utils.logging import setup_logging


class Pipeline:
    def __init__(self, config: AutoClipConfig):
        self.config = config
        setup_logging()

    def run(self, input_paths: list[str]) -> str:
        from autoclip.utils.sleep import KeepAwake
        with KeepAwake():
            try:
                return self._run(input_paths)
            except Exception:
                traceback.print_exc()
                sys.stdout.flush()
                raise

    def _run(self, input_paths: list[str]) -> str:
        from autoclip.utils.sleep import keep_awake
        keep_awake(display=True)

        print(f"Lettura metadata {len(input_paths)} clip...")
        clips = read_clips(input_paths)
        if not clips:
            raise RuntimeError("No valid input clips found")

        for c in clips:
            print(f"  {c.id}: {c.duration:.1f}s, {c.width}x{c.height}, {c.fps:.2f}fps")

        print(f"\nAnalyzing clips (workers={self.config.workers or 'auto'})...")
        all_segments = analyze_all_clips(clips, self.config, workers=self.config.workers)
        print(f"  Found {len(all_segments)} candidate segments")

        if not all_segments:
            raise RuntimeError("No segments found - check input videos")

        avg_score = sum(s.score for s in all_segments) / len(all_segments)
        max_score = max(s.score for s in all_segments)
        min_score_val = min(s.score for s in all_segments)
        print(f"  Score range: {min_score_val:.3f} - {max_score:.3f} (avg: {avg_score:.3f})")

        print(f"\nSelecting segments (target: {self.config.duration}s, "
              f"sort: {self.config.sort_order})...")
        selected = select_segments(
            all_segments,
            target_duration=self.config.duration,
            strategy="topn",
            min_segment_duration=self.config.segment.min_duration,
            max_segment_duration=self.config.segment.max_duration,
            min_score=self.config.scoring.min_score,
            sort_order=self.config.sort_order,
            sources=clips,
        )
        total_dur = sum(s.end - s.start for s in selected)
        print(f"  Selected {len(selected)} segments ({total_dur:.1f}s total)")

        timeline = Timeline(
            output_path=self.config.output,
            target_duration=self.config.duration,
            target_format=self.config.output_format,
            resolution=self.config.resolution,
            fps=self.config.fps,
        )

        montage = Montage(
            timeline=timeline,
            sources=clips,
            segments=selected,
        )

        timeline_path = Path(self.config.output).with_suffix(".timeline.json")
        with open(timeline_path, "w") as f:
            json.dump(montage.model_dump(), f, indent=2)
        print(f"  Timeline saved to {timeline_path}")

        workdir = tempfile.mkdtemp(prefix="autoclip_")

        print(f"\nRendering montage (workers={self.config.workers or 'auto'})...")
        keep_awake(display=True)
        result = render(
            montage,
            workdir=workdir,
            output_path=self.config.output,
            transition=self.config.transition,
            transition_duration=self.config.transition_duration,
            resolution=self.config.resolution,
            fps=self.config.fps,
            music_path=self.config.audio.background_music,
            music_volume=self.config.audio.music_volume,
            normalize_audio=self.config.audio.normalize,
            target_loudness=self.config.audio.target_loudness,
            gpu=self.config.gpu,
            workers=self.config.workers,
            blur_enabled=self.config.blur.enabled,
            blur_tool_dir=self.config.blur.tool_dir,
            blur_extra_args=self.config.blur.extra_args,
        )

        try:
            import shutil
            shutil.rmtree(workdir, ignore_errors=True)
        except Exception:
            pass

        print(f"\nDone: {result}")
        return result
