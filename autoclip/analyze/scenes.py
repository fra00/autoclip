import concurrent.futures
import time

from autoclip.ingest.reader import get_metadata


def detect_scenes(filepath: str, detector: str = "adaptive",
                  threshold: float = 27.0) -> list[tuple[float, float]]:
    """Detect scene changes. Falls back to whole clip as single scene on timeout."""
    try:
        from scenedetect import detect, AdaptiveDetector, ContentDetector, ThresholdDetector

        if detector == "adaptive":
            det = AdaptiveDetector(adaptive_threshold=threshold)
        elif detector == "content":
            det = ContentDetector(threshold=threshold)
        elif detector == "threshold":
            det = ThresholdDetector(threshold=threshold)
        else:
            det = AdaptiveDetector(adaptive_threshold=threshold)

        with concurrent.futures.ThreadPoolExecutor() as pool:
            fut = pool.submit(detect, filepath, det)
            scene_list = fut.result(timeout=60)

        result = [(s[0].get_seconds(), s[1].get_seconds()) for s in scene_list]
        if result:
            return result
    except Exception:
        pass

    meta = get_metadata(filepath)
    if meta:
        return [(0.0, meta["duration"])]
    return [(0.0, 0.0)]
