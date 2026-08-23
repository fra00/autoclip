import os
import math
from autoclip.models import Segment, SourceClip


def select_segments(segments: list[Segment], target_duration: float,
                    strategy: str = "topn",
                    min_segment_duration: float = 2.0,
                    max_segment_duration: float = 15.0,
                    min_score: float = 0.3,
                    sort_order: str = "filename",
                    sources: list[SourceClip] | None = None) -> list[Segment]:
    candidates = [s for s in segments if s.score >= min_score]

    if not candidates:
        candidates = sorted(segments, key=lambda s: s.score, reverse=True)[:5]

    if strategy == "coverage":
        selected = _coverage(candidates, target_duration,
                             min_segment_duration, max_segment_duration)
    else:
        selected = _topn(candidates, target_duration,
                         min_segment_duration, max_segment_duration)

    return _reorder(selected, sort_order, sources or [])


def _reorder(segments: list[Segment], sort_order: str,
             sources: list[SourceClip]) -> list[Segment]:
    if sort_order == "score":
        return segments

    src_index: dict[str, int] = {}
    for i, s in enumerate(sources):
        src_index[s.id] = i

    src_mtime: dict[str, float] = {}
    for s in sources:
        try:
            src_mtime[s.id] = os.path.getmtime(s.path)
        except OSError:
            src_mtime[s.id] = 0.0

    def sort_key(seg: Segment) -> tuple:
        idx = src_index.get(seg.source_id, 999999)
        mtime = src_mtime.get(seg.source_id, 0.0)
        if sort_order == "filedate":
            return (mtime, idx, seg.start)
        return (idx, seg.start)

    return sorted(segments, key=sort_key)


def _calc_segment_count(segments: list[Segment], target_duration: float,
                        min_dur: float, max_dur: float) -> tuple[int, float]:
    if not segments:
        return 0, 0.0

    avg_dur = sum(s.end - s.start for s in segments) / len(segments)
    avg_dur = max(min_dur, min(max_dur, avg_dur))

    n = max(1, round(target_duration / avg_dur))
    n = min(n, len(segments))

    actual_dur = target_duration / n
    actual_dur = max(min_dur, min(max_dur, actual_dur))

    return n, actual_dur


def _topn(segments: list[Segment], target_duration: float,
          min_dur: float, max_dur: float) -> list[Segment]:
    sorted_segs = sorted(segments, key=lambda s: s.score, reverse=True)
    n, seg_dur = _calc_segment_count(sorted_segs, target_duration, min_dur, max_dur)
    selected = sorted_segs[:n]
    return _adjust_durations(selected, seg_dur)


def _coverage(segments: list[Segment], target_duration: float,
              min_dur: float, max_dur: float) -> list[Segment]:
    by_source: dict[str, list[Segment]] = {}
    for s in segments:
        by_source.setdefault(s.source_id, []).append(s)

    for src in by_source:
        by_source[src].sort(key=lambda s: s.score, reverse=True)

    sources = list(by_source.keys())
    total_sources = len(sources)

    n, seg_dur = _calc_segment_count(segments, target_duration, min_dur, max_dur)

    selected = []
    used_sources = set()

    pass_idx = 0
    while len(selected) < n and sources:
        idx = pass_idx % len(sources)
        src = sources[idx]
        available = [s for s in by_source[src] if s not in selected]
        if available:
            selected.append(available[0])
            used_sources.add(src)
        pass_idx += 1
        if pass_idx > len(segments) * 2:
            break

    while len(selected) < n:
        remaining = sorted(
            [s for s in segments if s not in selected],
            key=lambda s: s.score, reverse=True
        )
        if not remaining:
            break
        selected.append(remaining[0])

    return _adjust_durations(selected, seg_dur)


def _adjust_durations(segments: list[Segment],
                      target_seg_dur: float) -> list[Segment]:
    if not segments:
        return segments

    import copy
    adjusted = []
    for s in segments:
        new = copy.deepcopy(s)
        mid = (s.start + s.end) / 2.0
        half = target_seg_dur / 2.0
        new.start = max(s.start, mid - half)
        new.end = min(s.end, mid + half)
        adjusted.append(new)

    return adjusted
