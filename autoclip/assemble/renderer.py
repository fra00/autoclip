import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from autoclip.assemble.blur import run_plate_blur
from autoclip.models import Montage, Segment
from autoclip.segment.cutter import extract_segment, prepare_concat_file, _encoder_params
from autoclip.utils.ffmpeg import FFMPEG, FFPROBE


def _get_duration(path: str) -> float:
    try:
        r = subprocess.run(
            [FFPROBE, "-v", "quiet", "-show_entries", "format=duration",
             "-of", "csv=p=0", path],
            capture_output=True, text=True, timeout=30,
        )
        return float(r.stdout.strip())
    except Exception:
        return 0.0


def render_cut(segment_paths: list[str], output_path: str,
               fps: float | None = None,
               resolution: str | None = None,
               gpu: bool = False) -> str:
    concat_file = prepare_concat_file(segment_paths)

    cmd = ["-f", "concat", "-safe", "0", "-i", concat_file]

    needs_reencode = resolution is not None or fps is not None

    if needs_reencode:
        vf = []
        if resolution:
            vf.append(f"scale={resolution}")
        if fps:
            vf.append(f"fps={fps}")
        vf.append("format=nv12" if gpu else "format=yuv420p")
        cmd += ["-vf", ",".join(vf)]
        cmd += _encoder_params(gpu) if gpu else ["-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p"]
    else:
        cmd += ["-c", "copy"]

    cmd.append("-an")
    cmd.append(output_path)

    try:
        subprocess.run([FFMPEG, "-y"] + cmd,
                       capture_output=True, timeout=3600, check=True)
        return output_path
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"FFmpeg concat error: {e.stderr.decode()}")
    finally:
        try:
            os.unlink(concat_file)
        except OSError:
            pass


def _segment_durations(segment_paths: list[str]) -> list[float]:
    import json
    durations = []
    for p in segment_paths:
        r = subprocess.run(
            [FFPROBE, "-v", "quiet", "-print_format", "json",
             "-show_format", p],
            capture_output=True, text=True, timeout=30
        )
        data = json.loads(r.stdout)
        durations.append(float(data["format"]["duration"]))
    return durations


def _probe_fps(path: str) -> float:
    import json
    try:
        r = subprocess.run(
            [FFPROBE, "-v", "quiet", "-print_format", "json",
             "-show_streams", path],
            capture_output=True, text=True, timeout=15
        )
        data = json.loads(r.stdout)
        for s in data.get("streams", []):
            if s.get("codec_type") == "video":
                sp = s.get("r_frame_rate", "30/1")
                parts = sp.split("/")
                return float(parts[0]) / float(parts[1]) if len(parts) == 2 else float(parts[0])
    except Exception:
        pass
    return 30.0


def render_crossfade(segment_paths: list[str], output_path: str,
                     transition_duration: float = 0.5,
                     fps: float | None = None,
                     resolution: str | None = None,
                     gpu: bool = False) -> str:
    if len(segment_paths) == 0:
        raise ValueError("No segments to render")
    if len(segment_paths) == 1:
        return render_cut(segment_paths, output_path, fps, resolution, gpu)

    durations = _segment_durations(segment_paths)
    n = len(segment_paths)

    effective_fps = fps if fps is not None else _probe_fps(segment_paths[0])

    extra_filters = [f"fps={effective_fps}"]
    if resolution:
        extra_filters.append(f"scale={resolution}")
    extra_filters.append("format=nv12" if gpu else "format=yuv420p")

    inputs = []
    for p in segment_paths:
        inputs.extend(["-i", p])

    filter_parts = []
    for i in range(n):
        filter_parts.append(f"[{i}:v]setpts=PTS-STARTPTS[v{i}]")

    prev_label = "v0"
    cum_sum = 0.0
    for i in range(1, n):
        cum_sum += durations[i - 1]
        offset = cum_sum - i * transition_duration
        label = f"xf{i-1}"
        filter_parts.append(
            f"[{prev_label}][v{i}]xfade="
            f"transition=fade:duration={transition_duration}:"
            f"offset={offset:.3f}[{label}]"
        )
        prev_label = label

    last_label = prev_label
    extra_filters = [f"fps={effective_fps}"]
    if resolution:
        extra_filters.append(f"scale={resolution}")
    extra_filters.append("format=nv12" if gpu else "format=yuv420p")
    if extra_filters:
        out_label = "out"
        filter_parts.append(f"[{last_label}]{','.join(extra_filters)}[{out_label}]")
        last_label = out_label

    filter_complex = ";".join(filter_parts)

    cmd = inputs + [
        "-filter_complex", filter_complex,
        "-map", f"[{last_label}]", "-an",
    ]
    if gpu:
        cmd += _encoder_params(gpu)
    else:
        cmd += ["-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p"]
    cmd += [output_path]

    try:
        subprocess.run([FFMPEG, "-y"] + cmd,
                       capture_output=True, timeout=3600, check=True)
        return output_path
    except subprocess.CalledProcessError as e:
        err = e.stderr.decode()
        raise RuntimeError(f"FFmpeg xfade error (offset={offset}): {err[-500:]}")


def transcode_to_h264(src: str, dst: str, gpu: bool = False) -> str:
    """Re-encode blur HEVC (or any) output to AutoClip's H.264."""
    cmd = ["-i", src, "-an"]
    cmd += _encoder_params(gpu) if gpu else [
        "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
    ]
    cmd.append(dst)
    try:
        subprocess.run([FFMPEG, "-y"] + cmd,
                       capture_output=True, timeout=3600, check=True)
        return dst
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"FFmpeg transcode post-blur error: {e.stderr.decode()[-300:]}")


def split_by_durations(src: str, durations: list[float], workdir: str,
                       gpu: bool = False) -> list[str]:
    """Frame-accurate split of a concatenated video back into segments (for xfade)."""
    paths: list[str] = []
    t = 0.0
    for i, dur in enumerate(durations):
        out = os.path.join(workdir, f"blur_seg_{i:04d}.mp4")
        cmd = [
            "-i", src,
            "-ss", f"{t:.3f}",
            "-t", f"{dur:.3f}",
            "-an",
        ]
        cmd += _encoder_params(gpu) if gpu else [
            "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
        ]
        cmd.append(out)
        try:
            subprocess.run([FFMPEG, "-y"] + cmd,
                           capture_output=True, timeout=3600, check=True)
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"FFmpeg split post-blur error: {e.stderr.decode()[-300:]}")
        paths.append(out)
        t += dur
    return paths


def apply_plate_blur(concat_path: str, workdir: str, tool_dir: str,
                     extra_args: list[str] | None = None,
                     gpu: bool = False) -> str:
    """Blur plates on a silent concat, then transcode to H.264. Returns that path."""
    hevc_out = os.path.join(workdir, "_montage_blur_hevc.mp4")
    h264_out = os.path.join(workdir, "_montage_blur.mp4")
    cache = os.path.join(workdir, "blur_detect.jsonl")
    print("  Oscuramento targhe (bike-plate-blur)...")
    run_plate_blur(concat_path, hevc_out, tool_dir, cache_path=cache,
                   extra_args=extra_args)
    print("  Ricodifica post-blur (H.264)...")
    transcode_to_h264(hevc_out, h264_out, gpu=gpu)
    try:
        os.unlink(hevc_out)
    except OSError:
        pass
    return h264_out


def add_audio(video_path: str, music_path: str | None,
              output_path: str, music_volume: float = 0.3,
              normalize: bool = True,
              target_loudness: float = -14.0,
              fade_out_duration: float = 3.0) -> str:
    if music_path is None or not os.path.exists(music_path):
        if output_path != video_path:
            os.replace(video_path, output_path)
        return output_path

    dur = _get_duration(video_path)

    af_parts = []
    if music_volume != 1.0:
        af_parts.append(f"volume={music_volume}")
    if normalize:
        af_parts.append(f"loudnorm=I={target_loudness}:TP=-1.5:LRA=11")
    if fade_out_duration > 0 and dur > fade_out_duration:
        fade_start = dur - fade_out_duration
        af_parts.append(f"afade=t=out:st={fade_start:.2f}:d={fade_out_duration:.1f}")

    filter_str = ",".join(af_parts) if af_parts else "anull"

    cmd = ["-i", video_path,
           "-stream_loop", "-1", "-i", music_path,
           "-filter_complex", f"[1:a]{filter_str}[music]",
           "-map", "0:v", "-map", "[music]",
           "-c:v", "copy",
           "-c:a", "aac", "-b:a", "192k",
           "-shortest", output_path]

    try:
        subprocess.run([FFMPEG, "-y"] + cmd,
                       capture_output=True, timeout=3600, check=True)
        return output_path
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"FFmpeg audio error: {e.stderr.decode()}")


def render(montage: Montage, workdir: str,
           output_path: str,
           transition: str = "cut",
           transition_duration: float = 0.5,
           resolution: str | None = None,
           fps: float | None = None,
           music_path: str | None = None,
           music_volume: float = 0.3,
           normalize_audio: bool = True,
           target_loudness: float = -14.0,
           gpu: bool = False,
           workers: int = 0,
           blur_enabled: bool = False,
           blur_tool_dir: str | None = None,
           blur_extra_args: list[str] | None = None) -> str:
    os.makedirs(workdir, exist_ok=True)

    if blur_enabled and not blur_tool_dir:
        raise RuntimeError(
            "Oscuramento targhe attivo ma manca la cartella di bike-plate-blur"
        )

    segments_list = list(montage.segments)
    n_workers = workers if workers > 0 else min(len(segments_list), os.cpu_count() or 4)
    n_workers = max(1, min(n_workers, 4))
    total = len(segments_list)

    print(f"  Estrazione {total} segmenti ({n_workers} worker)...")
    segment_paths = [None] * len(segments_list)
    if n_workers <= 1:
        for i, seg in enumerate(segments_list, 1):
            print(f"    Segmento {i}/{total}...")
            seg_out = os.path.join(workdir, f"seg_{i:04d}.mp4")
            extract_segment(seg.source_path, seg_out, seg.start, seg.end,
                            resolution=resolution, fps=fps, gpu=gpu)
            segment_paths[i - 1] = seg_out
    else:
        done = 0
        def extract(i_seg):
            i, seg = i_seg
            seg_out = os.path.join(workdir, f"seg_{i:04d}.mp4")
            extract_segment(seg.source_path, seg_out, seg.start, seg.end,
                            resolution=resolution, fps=fps, gpu=gpu)
            return i, seg_out

        with ThreadPoolExecutor(max_workers=n_workers) as pool:
            for i, seg_out in pool.map(extract, enumerate(segments_list)):
                segment_paths[i] = seg_out
                done += 1
                print(f"    Segmento {done}/{total} completato")

    temp_out = os.path.join(workdir, "_montage_noaudio.mp4")
    extra_temps: list[str] = []

    if blur_enabled:
        pre_blur = os.path.join(workdir, "_montage_preblur.mp4")
        extra_temps.append(pre_blur)
        print("  Assemblaggio temporaneo (cut) per oscuramento targhe...")
        render_cut(segment_paths, pre_blur, fps, resolution, gpu)
        blurred = apply_plate_blur(
            pre_blur, workdir, blur_tool_dir,
            extra_args=blur_extra_args, gpu=gpu,
        )
        extra_temps.append(blurred)
        if transition == "crossfade" and len(segment_paths) > 1:
            durations = _segment_durations(segment_paths)
            print(f"  Assemblaggio con crossfade ({transition_duration}s)...")
            blurred_segs = split_by_durations(blurred, durations, workdir, gpu)
            extra_temps.extend(blurred_segs)
            render_crossfade(blurred_segs, temp_out,
                             transition_duration, fps, resolution, gpu)
        else:
            os.replace(blurred, temp_out)
            extra_temps.remove(blurred)
    elif transition == "crossfade" and len(segment_paths) > 1:
        print(f"  Assemblaggio con crossfade ({transition_duration}s)...")
        render_crossfade(segment_paths, temp_out,
                         transition_duration, fps, resolution, gpu)
    else:
        print("  Assemblaggio con cut (concat demuxer)...")
        render_cut(segment_paths, temp_out, fps, resolution, gpu)

    if music_path:
        print("  Aggiunta musica di sottofondo...")
    result = add_audio(temp_out, music_path, output_path,
                       music_volume, normalize_audio, target_loudness)

    for p in list(segment_paths) + extra_temps:
        try:
            os.unlink(p)
        except OSError:
            pass
    try:
        os.unlink(temp_out)
    except OSError:
        pass

    return result
