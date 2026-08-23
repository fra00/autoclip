import subprocess
import json
from pathlib import Path
from autoclip.utils.ffmpeg import FFPROBE
from autoclip.models import SourceClip


def get_metadata(filepath: str) -> dict | None:
    if not FFPROBE:
        print("Warning: ffprobe not found, install FFmpeg")
        return None
    try:
        result = subprocess.run(
            [FFPROBE, "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", filepath],
            capture_output=True, text=True, timeout=60
        )
        data = json.loads(result.stdout)
        video_stream = None
        for stream in data.get("streams", []):
            if stream["codec_type"] == "video":
                video_stream = stream
                break
        if not video_stream:
            return None

        duration = float(data["format"].get("duration", 0))
        fps_parts = video_stream.get("r_frame_rate", "30/1").split("/")
        fps = float(fps_parts[0]) / float(fps_parts[1]) if len(fps_parts) == 2 else float(fps_parts[0])

        return {
            "duration": duration,
            "fps": fps,
            "width": int(video_stream.get("width", 0)),
            "height": int(video_stream.get("height", 0)),
            "codec": video_stream.get("codec_name", ""),
        }
    except Exception:
        return None

def read_clips(paths: list[str]) -> list[SourceClip]:
    total = len(paths)
    clips = []
    for i, path in enumerate(paths, 1):
        print(f"  [{i}/{total}] Lettura {Path(path).name}...")
        meta = get_metadata(path)
        if meta is None:
            print(f"  Warning: impossibile leggere {path}, salto")
            continue
        clip = SourceClip(
            id=Path(path).stem,
            path=path,
            duration=meta["duration"],
            fps=meta["fps"],
            width=meta["width"],
            height=meta["height"],
        )
        clips.append(clip)
    return clips
