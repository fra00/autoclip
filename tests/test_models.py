import json
from autoclip.models import Timeline, SourceClip, Segment, Montage


class TestTimeline:
    def test_defaults(self):
        t = Timeline(target_duration=60.0)
        assert t.version == "1.0"
        assert t.output_path == "montage.mp4"
        assert t.target_format == "mp4"
        assert t.target_duration == 60.0
        assert t.resolution is None
        assert t.fps is None

    def test_custom_values(self):
        t = Timeline(output_path="out.mp4", target_duration=120.0,
                      target_format="mov", resolution="1920x1080", fps=30.0)
        assert t.output_path == "out.mp4"
        assert t.target_duration == 120.0
        assert t.target_format == "mov"
        assert t.resolution == "1920x1080"
        assert t.fps == 30.0


class TestSourceClip:
    def test_minimal(self):
        c = SourceClip(id="clip1", path="/videos/clip1.mp4",
                       duration=100.0, fps=29.97, width=3840, height=2160)
        assert c.id == "clip1"
        assert c.path == "/videos/clip1.mp4"
        assert c.duration == 100.0
        assert abs(c.fps - 29.97) < 0.01
        assert c.width == 3840
        assert c.height == 2160


class TestSegment:
    def test_minimal(self):
        s = Segment(source_id="clip1", start=10.0, end=20.0)
        assert s.source_id == "clip1"
        assert s.start == 10.0
        assert s.end == 20.0
        assert s.score == 0.0
        assert s.sharpness == 0.0
        assert s.temporal_variation == 0.0
        assert s.transition_in == "cut"

    def test_full(self):
        s = Segment(source_id="clip1", source_path="clip1.mp4",
                     start=5.0, end=15.0,
                     sharpness=0.8, colorfulness=0.7, stability=0.9,
                     exposure=0.6, motion_interest=0.5,
                     temporal_variation=0.4, traffic_hint=0.3, score=0.75,
                     transition_in="fade", transition_out="fade")
        assert s.source_path == "clip1.mp4"
        assert s.score == 0.75
        assert s.temporal_variation == 0.4
        assert s.transition_in == "fade"
        assert s.transition_out == "fade"


class TestMontage:
    def test_create(self):
        timeline = Timeline(target_duration=30.0)
        sources = [
            SourceClip(id="a", path="a.mp4", duration=50.0, fps=30, width=1920, height=1080),
            SourceClip(id="b", path="b.mp4", duration=60.0, fps=30, width=1920, height=1080),
        ]
        segments = [
            Segment(source_id="a", start=0.0, end=10.0, score=0.9),
            Segment(source_id="b", start=5.0, end=15.0, score=0.8),
        ]
        m = Montage(timeline=timeline, sources=sources, segments=segments)
        assert len(m.sources) == 2
        assert len(m.segments) == 2
        assert m.timeline.target_duration == 30.0

    def test_serialization(self):
        timeline = Timeline(target_duration=30.0)
        sources = [SourceClip(id="a", path="a.mp4", duration=50.0, fps=30, width=1920, height=1080)]
        segments = [Segment(source_id="a", start=0.0, end=10.0, score=0.9)]
        m = Montage(timeline=timeline, sources=sources, segments=segments)
        d = m.model_dump()
        assert d["timeline"]["target_duration"] == 30.0
        assert d["sources"][0]["id"] == "a"
        assert d["segments"][0]["score"] == 0.9
        restored = Montage(**json.loads(json.dumps(d)))
        assert restored.timeline.target_duration == 30.0
        assert restored.segments[0].score == 0.9
