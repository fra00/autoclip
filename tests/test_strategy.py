from autoclip.models import Segment, SourceClip
from autoclip.select.strategy import (
    select_segments, _topn, _coverage, _adjust_durations,
    _calc_segment_count, _reorder,
)


def _seg(source_id, start, end, score=0.5):
    return Segment(source_id=source_id, start=start, end=end, score=score)


def _clip(id_):
    return SourceClip(id=id_, path=f"{id_}.mp4", duration=100.0, fps=30,
                      width=1920, height=1080)


class TestCalcSegmentCount:
    def test_basic(self):
        segs = [_seg("a", 0, 10)]
        n, dur = _calc_segment_count(segs, 30.0, 2.0, 15.0)
        # avg_dur=10 → n = max(1, round(30/10)) = 3 → min(3,1) = 1
        # actual_dur = 30/1 = 30 → clamped to max_dur=15
        assert n == 1
        assert dur == 15.0

    def test_empty(self):
        n, dur = _calc_segment_count([], 30.0, 2.0, 15.0)
        assert n == 0
        assert dur == 0.0

    def test_clamps_to_available(self):
        segs = [_seg("a", 0, 10)] * 2
        n, dur = _calc_segment_count(segs, 300.0, 2.0, 15.0)
        assert n == 2

    def test_min_segment_duration(self):
        segs = [_seg("a", 0, 1)]
        n, dur = _calc_segment_count(segs, 10.0, 5.0, 15.0)
        assert dur >= 5.0

    def test_max_segment_duration(self):
        segs = [_seg("a", 0, 100)]
        n, dur = _calc_segment_count(segs, 10.0, 2.0, 8.0)
        assert dur <= 8.0

    def test_single_segment_match(self):
        segs = [_seg("a", 0, 10)]
        n, dur = _calc_segment_count(segs, 10.0, 2.0, 15.0)
        assert n == 1
        assert dur == 10.0


class TestAdjustDurations:
    def test_basic(self):
        segs = [_seg("a", 0, 20)]
        adj = _adjust_durations(segs, 10.0)
        assert abs((adj[0].end - adj[0].start) - 10.0) < 0.001

    def test_centers_on_midpoint(self):
        segs = [_seg("a", 0, 20)]
        adj = _adjust_durations(segs, 4.0)
        assert adj[0].start == 8.0
        assert adj[0].end == 12.0

    def test_clips_to_source_boundaries(self):
        segs = [_seg("a", 0, 5)]
        adj = _adjust_durations(segs, 10.0)
        assert adj[0].start == 0.0
        assert adj[0].end == 5.0

    def test_empty(self):
        assert _adjust_durations([], 10.0) == []

    def test_preserves_independent_segments(self):
        segs = [_seg("a", 0, 10), _seg("a", 20, 30)]
        adj = _adjust_durations(segs, 6.0)
        assert len(adj) == 2
        assert adj[0].start == 2.0
        assert adj[1].start == 22.0


class TestTopN:
    def test_selects_by_score(self):
        segs = [_seg("a", 0, 10, score=0.5), _seg("a", 10, 20, score=0.9)]
        sel = _topn(segs, 10.0, 2.0, 15.0)
        assert len(sel) == 1
        assert abs(sel[0].score - 0.9) < 0.01

    def test_multiple_sources(self):
        segs = [_seg("a", 0, 10, score=0.9), _seg("b", 0, 10, score=0.8)]
        sel = _topn(segs, 10.0, 2.0, 15.0)
        assert len(sel) == 1
        assert sel[0].source_id == "a"

    def test_empty_input(self):
        sel = _topn([], 30.0, 2.0, 15.0)
        assert sel == []


class TestCoverage:
    def test_basic(self):
        segs = [_seg("a", 0, 10, score=0.9), _seg("b", 0, 10, score=0.8)]
        sel = _coverage(segs, 10.0, 2.0, 15.0)
        assert len(sel) >= 1

    def test_round_robin_sources(self):
        segs = [_seg("a", 0, 10, score=0.9), _seg("b", 0, 10, score=0.8),
                _seg("a", 10, 20, score=0.7), _seg("b", 10, 20, score=0.6)]
        sel = _coverage(segs, 20.0, 2.0, 15.0)
        sources = [s.source_id for s in sel]
        assert len(sources) >= 2

    def test_empty(self):
        sel = _coverage([], 30.0, 2.0, 15.0)
        assert sel == []


class TestReorder:
    def test_filename_order(self):
        clips = [_clip("a"), _clip("b")]
        segs = [_seg("b", 10, 20), _seg("a", 5, 15), _seg("a", 30, 40)]
        r = _reorder(segs, "filename", clips)
        # clips index: a→0, b→1 → sort key: a(0,5), a(0,30), b(1,10)
        assert [s.source_id for s in r] == ["a", "a", "b"]
        assert r[0].start == 5.0
        assert r[1].start == 30.0

    def test_score_order_preserves_input(self):
        clips = [_clip("a"), _clip("b")]
        segs = [_seg("b", 10, 20), _seg("a", 5, 15)]
        r = _reorder(segs, "score", clips)
        assert r == segs

    def test_filedate_order(self):
        import tempfile, os
        f1 = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
        f2 = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
        f1.close()
        f2.close()
        try:
            os.utime(f1.name, (0, 1000))
            os.utime(f2.name, (0, 2000))
            clips = [SourceClip(id="old", path=f1.name, duration=10, fps=30, width=100, height=100),
                     SourceClip(id="new", path=f2.name, duration=10, fps=30, width=100, height=100)]
            segs = [_seg("new", 0, 5), _seg("old", 0, 5)]
            r = _reorder(segs, "filedate", clips)
            assert r[0].source_id == "old"
            assert r[1].source_id == "new"
        finally:
            if os.path.exists(f1.name):
                os.unlink(f1.name)
            if os.path.exists(f2.name):
                os.unlink(f2.name)

    def test_empty_sources(self):
        segs = [_seg("a", 0, 10)]
        r = _reorder(segs, "filename", [])
        assert r[0].source_id == "a"

    def test_missing_source_goes_last(self):
        clips = [_clip("a")]
        segs = [_seg("a", 0, 5), _seg("z", 0, 5)]
        r = _reorder(segs, "filename", clips)
        assert r[-1].source_id == "z"


class TestSelectSegments:
    def test_basic_integration(self):
        segs = [_seg("a", 0, 10, score=0.9), _seg("a", 10, 20, score=0.3)]
        clips = [_clip("a")]
        sel = select_segments(segs, 10.0, sort_order="filename", sources=clips)
        assert len(sel) >= 1

    def test_all_below_min_score(self):
        segs = [_seg("a", 0, 10, score=0.1), _seg("a", 10, 20, score=0.2)]
        clips = [_clip("a")]
        sel = select_segments(segs, 10.0, min_score=0.5, sort_order="filename", sources=clips)
        assert len(sel) > 0

    def test_many_clips_topn(self):
        segs = [_seg(f"c{i}", 0, 10, score=1.0 - i * 0.1) for i in range(20)]
        clips = [_clip(f"c{i}") for i in range(20)]
        sel = select_segments(segs, 30.0, strategy="topn", sort_order="filename", sources=clips)
        assert len(sel) > 0

    def test_coverage_strategy(self):
        segs = [_seg("a", 0, 10, score=0.9), _seg("b", 0, 10, score=0.8),
                _seg("a", 10, 20, score=0.7), _seg("b", 10, 20, score=0.6)]
        clips = [_clip("a"), _clip("b")]
        sel = select_segments(segs, 20.0, strategy="coverage", sort_order="filename", sources=clips)
        assert len(sel) > 1
