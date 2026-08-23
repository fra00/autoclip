import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
import cv2

from autoclip.config import AutoClipConfig
from autoclip.models import Segment, SourceClip
from autoclip.utils.ffmpeg import FFMPEG, FFPROBE
from autoclip.analyze.quality import (
    compute_sharpness,
    compute_colorfulness,
    compute_exposure,
    compute_temporal_variation,
    optical_flow,
    _stability_from_flow,
    _motion_from_flow,
    compute_traffic_hint,
)
from autoclip.analyze.scorer import compute_score, normalize_metrics
from pathlib import Path


ANALYSIS_MAX_SIZE = 640
SAMPLE_INTERVAL = 0.5

_EXTRACT_TIMEOUT = 3600
_ATTEMPT_TIMEOUT = 600


def _get_scaled_size(filepath: str, max_size: int) -> tuple[int, int]:
    try:
        cmd = [
            FFPROBE, "-v", "quiet",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-of", "csv=p=0",
            filepath,
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        parts = r.stdout.strip().split(",")
        if len(parts) == 2:
            w, h = int(parts[0]), int(parts[1])
            scale = max_size / max(w, h)
            if scale < 1.0:
                nw = int(w * scale)
                nh = int(h * scale)
                return (nw // 2 * 2, nh // 2 * 2)
    except Exception:
        pass
    return (max_size, int(max_size * 9 / 16) // 2 * 2)


def _get_duration(filepath: str) -> float:
    try:
        cmd = [FFPROBE, "-v", "quiet", "-show_entries", "format=duration", "-of", "csv=p=0", filepath]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return float(r.stdout.strip())
    except Exception:
        return 0.0


def _extract_frames_fast(filepath: str, max_size: int) -> list[np.ndarray]:
    ow, oh = _get_scaled_size(filepath, max_size)

    duration = _get_duration(filepath)
    overall_timeout = max(1200, int(duration * 10), _EXTRACT_TIMEOUT)

    scale_filter = f"scale={ow}:{oh}"
    cmd = [
        FFMPEG, "-y",
        "-i", filepath,
        "-vf", f"fps=2,{scale_filter}",
        "-f", "rawvideo",
        "-pix_fmt", "bgr24",
        "-",
    ]
    from autoclip.utils.sleep import keep_awake
    deadline = time.monotonic() + overall_timeout
    per_attempt = _ATTEMPT_TIMEOUT
    while True:
        keep_awake(display=True)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RuntimeError(f"FFmpeg timed out after {overall_timeout}s")
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=min(per_attempt, remaining), check=True)
            break
        except subprocess.TimeoutExpired:
            continue
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"FFmpeg error: {e.stderr.decode()[-300:]}")

    raw = np.frombuffer(r.stdout, dtype=np.uint8)
    frame_size = ow * oh * 3
    n_frames = len(raw) // frame_size
    raw = raw[:n_frames * frame_size]
    frames = raw.reshape(n_frames, oh, ow, 3).copy()
    return list(frames)


def analyze_clip(clip: SourceClip, config: AutoClipConfig) -> list[Segment]:
    frames = _extract_frames_fast(clip.path, ANALYSIS_MAX_SIZE)

    if not frames:
        return []

    frame_samples = []
    for i, frame in enumerate(frames):
        ts = i * SAMPLE_INTERVAL
        metrics = {
            "timestamp": ts,
            "sharpness": compute_sharpness(frame),
            "colorfulness": compute_colorfulness(frame),
            "exposure": compute_exposure(frame),
        }
        if i > 0:
            flow = optical_flow(frames[i-1], frame)
            metrics["stability"] = _stability_from_flow(flow)
            metrics["motion_interest"] = _motion_from_flow(flow)
            metrics["temporal_variation"] = compute_temporal_variation(frames[i-1], frame)
            if config.scoring.use_traffic_hint:
                metrics["traffic_hint"] = compute_traffic_hint(frame, flow=flow)
            else:
                metrics["traffic_hint"] = 0.0
        else:
            metrics["stability"] = 1.0
            metrics["motion_interest"] = 0.0
            metrics["temporal_variation"] = 0.0
            metrics["traffic_hint"] = 0.0
        frame_samples.append(metrics)

    frame_samples = normalize_metrics(frame_samples)

    for m in frame_samples:
        m["score"] = compute_score(
            m["sharpness"], m["colorfulness"],
            m["stability"], m["exposure"],
            m["motion_interest"],
            m["temporal_variation"],
            config.scoring,
            m["traffic_hint"],
        )

    segments = _sliding_windows(frame_samples, clip, config)

    stem = Path(clip.path).stem
    for suffix, boost in config.scoring.preferred_suffixes.items():
        if stem.endswith(suffix):
            for seg in segments:
                seg.score += boost
            break

    return segments


def _sliding_windows(samples: list[dict], clip: SourceClip,
                     config: AutoClipConfig) -> list[Segment]:
    window_dur = config.analysis.window_duration
    window_step = window_dur - config.analysis.window_overlap
    sample_interval_t = SAMPLE_INTERVAL
    samples_per_window = max(1, int(window_dur / sample_interval_t))
    step_in_samples = max(1, int(window_step / sample_interval_t))

    segments = []
    i = 0
    while i < len(samples):
        window_samples = samples[i:i + samples_per_window]
        if len(window_samples) < samples_per_window // 2:
            break

        start_t = window_samples[0]["timestamp"]
        end_t = window_samples[-1]["timestamp"] + sample_interval_t
        end_t = min(end_t, clip.duration)

        avg_metrics = {k: np.mean([s[k] for s in window_samples])
                       for k in ["sharpness", "colorfulness",
                                 "stability", "exposure",
                                 "motion_interest", "temporal_variation",
                                 "traffic_hint",
                                 "score"]}

        segment = Segment(
            source_id=clip.id,
            source_path=clip.path,
            start=start_t,
            end=end_t,
            sharpness=float(avg_metrics["sharpness"]),
            colorfulness=float(avg_metrics["colorfulness"]),
            stability=float(avg_metrics["stability"]),
            exposure=float(avg_metrics["exposure"]),
            motion_interest=float(avg_metrics["motion_interest"]),
            temporal_variation=float(avg_metrics["temporal_variation"]),
            traffic_hint=float(avg_metrics["traffic_hint"]),
            score=float(avg_metrics["score"]),
        )
        segments.append(segment)
        i += step_in_samples

    return segments


def analyze_all_clips(clips: list[SourceClip],
                      config: AutoClipConfig,
                      workers: int = 0) -> list[Segment]:
    n_workers = workers if workers > 0 else min(len(clips), os.cpu_count() or 4)
    n_workers = max(1, min(n_workers, 4))
    total = len(clips)
    if n_workers <= 1:
        all_segments = []
        for idx, clip in enumerate(clips, 1):
            print(f"  [{idx}/{total}] Analisi {Path(clip.path).name}...")
            try:
                segs = analyze_clip(clip, config)
                all_segments.extend(segs)
            except Exception as e:
                print(f"  [{idx}/{total}] ERRORE {Path(clip.path).name}: {e}")
        return all_segments

    all_segments = []
    done = 0
    with ThreadPoolExecutor(max_workers=n_workers) as pool:
        futures = {pool.submit(analyze_clip, clip, config): clip for clip in clips}
        for fut in as_completed(futures):
            clip = futures[fut]
            try:
                segs = fut.result()
                all_segments.extend(segs)
                done += 1
                print(f"  [{done}/{total}] Analisi completata")
            except Exception as e:
                done += 1
                print(f"  [{done}/{total}] ERRORE {Path(clip.path).name}: {e}")
    return all_segments
