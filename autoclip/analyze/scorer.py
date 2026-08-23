from autoclip.config import ScoringConfig


def compute_score(sharpness: float, colorfulness: float,
                  stability: float, exposure: float,
                  motion_interest: float,
                  temporal_variation: float = 0.0,
                  config: ScoringConfig | None = None,
                  traffic_hint: float = 0.0) -> float:
    w = config.weights if config else ScoringConfig().weights
    use_hint = bool(config and config.use_traffic_hint)
    score = (w.sharpness * sharpness +
             w.colorfulness * colorfulness +
             w.stability * stability +
             w.exposure * exposure +
             w.motion_interest * motion_interest +
             w.temporal_variation * temporal_variation)
    if use_hint:
        score += w.traffic_hint * traffic_hint
    return score


def normalize_metrics(metrics: list[dict]) -> list[dict]:
    keys = ["sharpness", "colorfulness", "stability", "exposure",
            "motion_interest", "temporal_variation", "traffic_hint"]
    for key in keys:
        values = [m[key] for m in metrics]
        mn, mx = min(values), max(values)
        rng = mx - mn
        if rng > 0:
            for m in metrics:
                m[key] = (m[key] - mn) / rng
        else:
            for m in metrics:
                m[key] = 0.5
    return metrics
