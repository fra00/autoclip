from autoclip.assemble.transitions import build_transition_filter


class TestBuildTransitionFilter:
    def test_cut_returns_empty(self):
        assert build_transition_filter("cut", 0.5) == ""

    def test_crossfade(self):
        result = build_transition_filter("crossfade", 0.5)
        assert result == "fade=d=0.5:color=black"

    def test_crossfade_different_duration(self):
        result = build_transition_filter("crossfade", 1.5)
        assert result == "fade=d=1.5:color=black"

    def test_unknown_fallback_empty(self):
        assert build_transition_filter("nonexistent", 0.5) == ""
