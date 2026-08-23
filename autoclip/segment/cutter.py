import os
import subprocess
import tempfile
import json
from pathlib import Path
from autoclip.utils.ffmpeg import FFMPEG, FFPROBE


def _encoder_params(gpu: bool) -> list[str]:
    if gpu:
        return ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "20", "-pix_fmt", "nv12", "-bf", "0"]
    return ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "22", "-pix_fmt", "yuv420p"]


def _probe_source_fps(path: str) -> float:
    try:
        r = subprocess.run(
            [FFPROBE, "-v", "quiet", "-print_format", "json",
             "-show_streams", path],
            capture_output=True, text=True, timeout=15
        )
        data = json.loads(r.stdout)
        for s in data.get("streams", []):
            if s.get("codec_type") == "video":
                sp = s.get("r_frame_rate", "30000/1001")
                parts = sp.split("/")
                return float(parts[0]) / float(parts[1]) if len(parts) == 2 else float(parts[0])
    except Exception:
        pass
    return 30000.0 / 1001.0


def extract_segment(input_path: str, output_path: str,
                    start: float, end: float,
                    resolution: str | None = None,
                    fps: float | None = None,
                    gpu: bool = False) -> str:
    duration = end - start

    effective_fps = fps if fps is not None else _probe_source_fps(input_path)

    vf = ["setpts=PTS-STARTPTS"]
    if resolution:
        vf.append(f"scale={resolution}")
    vf.append(f"fps={effective_fps}")
    vf.append("format=nv12" if gpu else "format=yuv420p")

    cmd = [
        "-ss", f"{start:.3f}",
        "-i", input_path,
        "-ss", "0",
        "-t", f"{duration:.3f}",
        "-vf", ",".join(vf),
        "-an",
    ]
    cmd += _encoder_params(gpu)
    cmd += ["-avoid_negative_ts", "make_zero", output_path]

    try:
        subprocess.run([FFMPEG, "-y"] + cmd,
                       capture_output=True, timeout=3600, check=True)
        return output_path
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"FFmpeg error: {e.stderr.decode()[-300:]}")


def prepare_concat_file(segment_paths: list[str]) -> str:
    tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".txt",
                                      delete=False, encoding="utf-8")
    for p in segment_paths:
        abs_p = Path(p).resolve().as_posix()
        tmp.write(f"file '{abs_p}'\n")
    tmp.close()
    return tmp.name
