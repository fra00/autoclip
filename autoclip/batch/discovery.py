import os
from pathlib import Path

VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".mts", ".m2ts", ".mpg", ".mpeg"}


def is_video_file(path: Path) -> bool:
    return path.suffix.lower() in VIDEO_EXTENSIONS and path.is_file()


def has_videos(folder: str) -> bool:
    if not os.path.isdir(folder):
        return False
    return any(is_video_file(f) for f in Path(folder).iterdir())


def discover_folders(root: str, recursive: bool = False,
                     exclude: list[str] | None = None) -> list[str]:
    if not os.path.isdir(root):
        return []

    exclude_set = set(exclude or [])
    root_resolved = str(Path(root).resolve())

    folders = []
    if has_videos(root):
        folders.append(root_resolved)

    if recursive:
        for entry in sorted(Path(root).rglob("*")):
            if entry.is_dir() and entry.name not in exclude_set:
                if has_videos(str(entry)):
                    folders.append(str(entry.resolve()))
    else:
        for entry in sorted(Path(root).iterdir()):
            if entry.is_dir() and entry.name not in exclude_set:
                if has_videos(str(entry)):
                    folders.append(str(entry.resolve()))

    return sorted(set(folders))


def get_video_files(folder: str) -> list[str]:
    if not os.path.isdir(folder):
        return []
    return sorted([
        str(f) for f in Path(folder).iterdir()
        if is_video_file(f)
    ])


def get_folder_size_gb(folder: str) -> float:
    total = 0.0
    for f in get_video_files(folder):
        try:
            total += os.path.getsize(f)
        except OSError:
            pass
    return total / (1024**3)
