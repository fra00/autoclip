from autoclip.config import ScoringConfig, ScoringWeights
from autoclip.analyze.scorer import compute_score, normalize_metrics


class TestComputeScore:
    def test_default_weights(self):
        cfg = ScoringConfig()
        s = compute_score(0.5, 0.5, 0.5, 0.5, 0.5, 0.5, cfg)
        assert abs(s - 0.5) < 1e-6

    def test_all_max(self):
        cfg = ScoringConfig()
        s = compute_score(1.0, 1.0, 1.0, 1.0, 1.0, 1.0, cfg)
        assert abs(s - 1.0) < 1e-6

    def test_all_zero(self):
        cfg = ScoringConfig()
        s = compute_score(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, cfg)
        assert s == 0.0

    def test_sharpness_weighted(self):
        cfg = ScoringConfig(weights=ScoringWeights(sharpness=1.0, colorfulness=0.0,
                                                    stability=0.0, exposure=0.0,
                                                    motion_interest=0.0,
                                                    temporal_variation=0.0,
                                                    traffic_hint=0.0))
        s = compute_score(0.8, 0.0, 0.0, 0.0, 0.0, 0.0, cfg)
        assert s == 0.8

    def test_custom_weights(self):
        cfg = ScoringConfig(weights=ScoringWeights(sharpness=0.5, colorfulness=0.5,
                                                    stability=0.0, exposure=0.0,
                                                    motion_interest=0.0,
                                                    temporal_variation=0.0,
                                                    traffic_hint=0.0))
        s = compute_score(0.2, 0.8, 0.0, 0.0, 0.0, 0.0, cfg)
        assert s == 0.5  # (0.5*0.2 + 0.5*0.8) = 0.1 + 0.4 = 0.5

    def test_traffic_hint_off_by_default(self):
        cfg = ScoringConfig()
        without = compute_score(0.5, 0.5, 0.5, 0.5, 0.5, 0.5, cfg, 1.0)
        assert abs(without - 0.5) < 1e-6

    def test_traffic_hint_on_adds_bonus(self):
        cfg = ScoringConfig(use_traffic_hint=True)
        s = compute_score(0.5, 0.5, 0.5, 0.5, 0.5, 0.5, cfg, 1.0)
        assert abs(s - 0.6) < 1e-6  # 0.5 + 0.10 * 1.0


class TestNormalizeMetrics:
    def test_basic(self):
        metrics = [
            {"sharpness": 0.0, "colorfulness": 0.0, "stability": 0.0, "exposure": 0.0, "motion_interest": 0.0, "temporal_variation": 0.0, "traffic_hint": 0.0},
            {"sharpness": 10.0, "colorfulness": 20.0, "stability": 5.0, "exposure": 100.0, "motion_interest": 1.0, "temporal_variation": 0.5, "traffic_hint": 2.0},
        ]
        result = normalize_metrics(metrics)
        assert result[0]["sharpness"] == 0.0
        assert result[1]["sharpness"] == 1.0
        assert result[0]["colorfulness"] == 0.0
        assert result[1]["colorfulness"] == 1.0
        assert result[0]["exposure"] == 0.0
        assert result[1]["exposure"] == 1.0

    def test_single_metric(self):
        metrics = [
            {"sharpness": 5.0, "colorfulness": 5.0, "stability": 5.0, "exposure": 5.0, "motion_interest": 5.0, "temporal_variation": 5.0, "traffic_hint": 5.0},
        ]
        result = normalize_metrics(metrics)
        assert result[0]["sharpness"] == 0.5
        assert result[0]["colorfulness"] == 0.5
        assert result[0]["stability"] == 0.5

    def test_all_same_values(self):
        metrics = [
            {"sharpness": 7.0, "colorfulness": 7.0, "stability": 7.0, "exposure": 7.0, "motion_interest": 7.0, "temporal_variation": 7.0, "traffic_hint": 7.0},
            {"sharpness": 7.0, "colorfulness": 7.0, "stability": 7.0, "exposure": 7.0, "motion_interest": 7.0, "temporal_variation": 7.0, "traffic_hint": 7.0},
        ]
        result = normalize_metrics(metrics)
        assert result[0]["sharpness"] == 0.5
        assert result[1]["sharpness"] == 0.5

    def test_negative_values(self):
        metrics = [
            {"sharpness": -5.0, "colorfulness": -5.0, "stability": -5.0, "exposure": -5.0, "motion_interest": -5.0, "temporal_variation": -5.0, "traffic_hint": -5.0},
            {"sharpness": 5.0, "colorfulness": 5.0, "stability": 5.0, "exposure": 5.0, "motion_interest": 5.0, "temporal_variation": 5.0, "traffic_hint": 5.0},
        ]
        result = normalize_metrics(metrics)
        assert result[0]["sharpness"] == 0.0
        assert result[1]["sharpness"] == 1.0

    def test_preserves_order(self):
        metrics = [
            {"sharpness": 5.0, "colorfulness": 5.0, "stability": 5.0, "exposure": 5.0, "motion_interest": 5.0, "temporal_variation": 5.0, "traffic_hint": 5.0},
            {"sharpness": 0.0, "colorfulness": 0.0, "stability": 0.0, "exposure": 0.0, "motion_interest": 0.0, "temporal_variation": 0.0, "traffic_hint": 0.0},
        ]
        result = normalize_metrics(metrics)
        assert result[0]["sharpness"] == 1.0
        assert result[1]["sharpness"] == 0.0
