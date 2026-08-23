import cv2
import numpy as np


def compute_sharpness(frame: np.ndarray) -> float:
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    return float(lap.var())


def compute_colorfulness(frame: np.ndarray) -> float:
    b, g, r = cv2.split(frame)
    rg = r.astype(float) - g.astype(float)
    yb = 0.5 * (r.astype(float) + g.astype(float)) - b.astype(float)
    rg_mean, rg_std = np.mean(rg), np.std(rg)
    yb_mean, yb_std = np.mean(yb), np.std(yb)
    std_hybrid = np.sqrt(rg_std**2 + yb_std**2)
    mean_hybrid = np.sqrt(rg_mean**2 + yb_mean**2)
    return float(std_hybrid + 0.3 * mean_hybrid)


def compute_exposure(frame: np.ndarray) -> float:
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    good = np.sum((gray > 5) & (gray < 250))
    return float(good / gray.size)


def optical_flow(prev_frame: np.ndarray, curr_frame: np.ndarray) -> np.ndarray:
    prev_gray = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY)
    curr_gray = cv2.cvtColor(curr_frame, cv2.COLOR_BGR2GRAY)
    return cv2.calcOpticalFlowFarneback(
        prev_gray, curr_gray, None, 0.5, 3, 15, 3, 5, 1.2, 0
    )


def _stability_from_flow(flow: np.ndarray) -> float:
    mag = np.sqrt(flow[..., 0]**2 + flow[..., 1]**2)
    return float(1.0 / (1.0 + np.std(mag)))


def _motion_from_flow(flow: np.ndarray) -> float:
    mag = np.sqrt(flow[..., 0]**2 + flow[..., 1]**2)
    return float(np.mean(mag))


def compute_stability(prev_frame: np.ndarray,
                      curr_frame: np.ndarray) -> float:
    return _stability_from_flow(optical_flow(prev_frame, curr_frame))


def compute_motion_interest(prev_frame: np.ndarray,
                            curr_frame: np.ndarray) -> float:
    return _motion_from_flow(optical_flow(prev_frame, curr_frame))


def _road_band(h: int, w: int) -> tuple[int, int, int, int]:
    """Skip sky (top) and handlebar/tank (very bottom)."""
    return int(h * 0.28), int(h * 0.90), int(w * 0.08), int(w * 0.92)


def compute_traffic_hint(curr_frame: np.ndarray,
                         flow: np.ndarray | None = None,
                         prev_frame: np.ndarray | None = None) -> float:
    """Empirical proxy for other vehicles on the road.

    Residual optical flow (motion that does not match the camera) plus
    saturated non-landscape colours in the lower frame. Not a detector:
    a clean vista scores low, a pack of bikes tends to score higher.
    """
    if flow is None:
        if prev_frame is None:
            return 0.0
        flow = optical_flow(prev_frame, curr_frame)

    h, w = curr_frame.shape[:2]
    y0, y1, x0, x1 = _road_band(h, w)
    if y1 <= y0 or x1 <= x0:
        return 0.0

    roi_flow = flow[y0:y1, x0:x1]
    med_x = float(np.median(roi_flow[..., 0]))
    med_y = float(np.median(roi_flow[..., 1]))
    residual = np.sqrt(
        (roi_flow[..., 0] - med_x) ** 2 + (roi_flow[..., 1] - med_y) ** 2
    )
    residual_p90 = float(np.percentile(residual, 90))

    hsv = cv2.cvtColor(curr_frame[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    hue, sat, val = cv2.split(hsv)
    green = (hue >= 40) & (hue <= 80)
    sky_blue = (hue >= 90) & (hue <= 135)
    accent = (sat > 60) & (val > 40) & ~green & ~sky_blue
    accent_frac = float(np.mean(accent))

    return residual_p90 * 0.7 + accent_frac * 8.0


def compute_temporal_variation(prev_frame: np.ndarray,
                               curr_frame: np.ndarray) -> float:
    prev_gray = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY).astype(float)
    curr_gray = cv2.cvtColor(curr_frame, cv2.COLOR_BGR2GRAY).astype(float)
    diff = np.abs(curr_gray - prev_gray)
    return float(np.mean(diff) / 255.0)
