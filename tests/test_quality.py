import numpy as np
from autoclip.analyze.quality import (
    compute_sharpness,
    compute_colorfulness,
    compute_exposure,
    compute_stability,
    compute_motion_interest,
    compute_temporal_variation,
    compute_traffic_hint,
)

# All tests use synthetic 100x100 BGR frames
W, H = 100, 100


def _frame(color=128):
    return np.full((H, W, 3), color, dtype=np.uint8)


def _checkerboard(size=100, tile=10):
    board = np.zeros((size, size, 3), dtype=np.uint8)
    for y in range(0, size, tile):
        for x in range(0, size, tile):
            if (x // tile + y // tile) % 2 == 0:
                board[y:y+tile, x:x+tile] = 255
    return board


def _gradient():
    grad = np.linspace(0, 255, W * H, dtype=np.uint8).reshape(H, W)
    return np.stack([grad, grad, grad], axis=2)


class TestComputeSharpness:
    def test_flat_frame_low(self):
        s = compute_sharpness(_frame(128))
        assert s < 5.0  # flat frame → low Laplacian variance

    def test_checkerboard_high(self):
        s = compute_sharpness(_checkerboard())
        assert s > 10.0  # sharp edges → high variance

    def test_gradient(self):
        s = compute_sharpness(_gradient())
        assert 0 < s < 10000  # smooth gradient, moderate sharpness


class TestComputeColorfulness:
    def test_grayscale_zero(self):
        c = compute_colorfulness(_frame(100))
        assert c < 1.0  # gray frame → near zero

    def test_pure_red(self):
        red = np.zeros((H, W, 3), dtype=np.uint8)
        red[:, :, 2] = 255
        c = compute_colorfulness(red)
        assert c > 0

    def test_full_color(self):
        colorful = np.zeros((H, W, 3), dtype=np.uint8)
        colorful[:, :, 0] = np.random.randint(0, 256, (H, W), dtype=np.uint8)
        colorful[:, :, 1] = np.random.randint(0, 256, (H, W), dtype=np.uint8)
        colorful[:, :, 2] = np.random.randint(0, 256, (H, W), dtype=np.uint8)
        c = compute_colorfulness(colorful)
        assert c > 10.0  # random color → high colorfulness


class TestComputeExposure:
    def test_mid_gray_good(self):
        e = compute_exposure(_frame(128))
        assert e > 0.9  # most pixels in [5, 250]

    def test_black_bad(self):
        e = compute_exposure(_frame(0))
        assert e < 0.05  # all pixels < 5

    def test_white_bad(self):
        e = compute_exposure(_frame(255))
        assert e < 0.05  # all pixels > 250

    def test_edge(self):
        e = compute_exposure(_frame(5))
        assert 0 <= e <= 1.0


class TestComputeStability:
    def test_identical_frames(self):
        f = _frame(128)
        s = compute_stability(f, f)
        assert s > 0.9  # no motion → high stability

    def test_different_frames(self):
        a = _checkerboard(100, 10)
        b = _gradient().astype(np.uint8)  # completely different content
        s = compute_stability(a, b)
        assert s < 0.9

    def test_range(self):
        f1 = _frame(128)
        f2 = _gradient().astype(np.uint8)
        s = compute_stability(f1, f2)
        assert 0.0 < s <= 1.0


class TestComputeMotionInterest:
    def test_identical_frames(self):
        f = _frame(128)
        m = compute_motion_interest(f, f)
        assert m < 1.0

    def test_different_frames(self):
        a = _checkerboard(100, 10)
        b = np.roll(a, shift=2, axis=1)
        m = compute_motion_interest(a, b)
        assert m > 0

    def test_non_negative(self):
        f1 = _frame(128)
        f2 = _gradient().astype(np.uint8)
        m = compute_motion_interest(f1, f2)
        assert m >= 0.0


class TestComputeTemporalVariation:
    def test_identical_frames_zero(self):
        f = _frame(128)
        v = compute_temporal_variation(f, f)
        assert v < 0.01

    def test_different_frames_positive(self):
        a = _frame(0)
        b = _frame(255)
        v = compute_temporal_variation(a, b)
        assert v > 0.5

    def test_non_negative(self):
        f1 = _frame(128)
        f2 = _gradient().astype(np.uint8)
        v = compute_temporal_variation(f1, f2)
        assert 0.0 <= v <= 1.0


class TestComputeTrafficHint:
    def test_identical_gray_low(self):
        f = _frame(128)
        h = compute_traffic_hint(f, prev_frame=f)
        assert h < 1.0

    def test_independent_blob_higher_than_global_shift(self):
        a = np.full((H, W, 3), 80, dtype=np.uint8)
        a[35:55, 15:35] = 20
        b_shift = np.roll(a, shift=3, axis=1)
        b_blob = np.full((H, W, 3), 80, dtype=np.uint8)
        b_blob[35:55, 40:60] = 20
        hint_shift = compute_traffic_hint(b_shift, prev_frame=a)
        hint_blob = compute_traffic_hint(b_blob, prev_frame=a)
        assert hint_blob > hint_shift

    def test_red_accent_higher_than_green(self):
        green = np.zeros((H, W, 3), dtype=np.uint8)
        green[:, :] = (40, 180, 40)
        red = green.copy()
        red[40:70, 30:70] = (40, 40, 220)
        h_green = compute_traffic_hint(green, prev_frame=green)
        h_red = compute_traffic_hint(red, prev_frame=red)
        assert h_red > h_green

    def test_non_negative(self):
        h = compute_traffic_hint(_frame(128), prev_frame=_gradient().astype(np.uint8))
        assert h >= 0.0
