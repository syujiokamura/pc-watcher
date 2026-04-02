"""Tests for domain model."""

from unittest.mock import patch

import numpy as np
import pytest
from datetime import datetime

from pc_watcher.domain.model import (
    ScreenArea,
    Threshold,
    PollingInterval,
    Snapshot,
    WatchRegion,
)
from pc_watcher.domain.events import ChangeDetected


class TestScreenArea:
    def test_valid(self):
        area = ScreenArea(x=0, y=0, width=100, height=100)
        assert area.width == 100

    def test_invalid_size(self):
        with pytest.raises(ValueError):
            ScreenArea(x=0, y=0, width=0, height=100)

    def test_as_dict(self):
        area = ScreenArea(x=10, y=20, width=30, height=40)
        assert area.as_dict() == {"left": 10, "top": 20, "width": 30, "height": 40}


class TestThreshold:
    def test_valid(self):
        assert Threshold(5.0).percentage == 5.0

    def test_out_of_range(self):
        with pytest.raises(ValueError):
            Threshold(101.0)


class TestPollingInterval:
    def test_valid(self):
        assert PollingInterval(3.0).seconds == 3.0

    def test_too_small(self):
        with pytest.raises(ValueError):
            PollingInterval(0.5)


class TestSnapshot:
    def test_diff_identical(self):
        pixels = np.zeros((100, 100, 3), dtype=np.uint8)
        s1 = Snapshot(pixels=pixels, captured_at=datetime.now())
        s2 = Snapshot(pixels=pixels.copy(), captured_at=datetime.now())
        assert s1.diff_percentage(s2) == 0.0

    def test_diff_completely_different(self):
        black = np.zeros((100, 100, 3), dtype=np.uint8)
        white = np.full((100, 100, 3), 255, dtype=np.uint8)
        s1 = Snapshot(pixels=black, captured_at=datetime.now())
        s2 = Snapshot(pixels=white, captured_at=datetime.now())
        assert s1.diff_percentage(s2) == 100.0

    def test_diff_shape_mismatch(self):
        s1 = Snapshot(pixels=np.zeros((10, 10, 3), dtype=np.uint8), captured_at=datetime.now())
        s2 = Snapshot(pixels=np.zeros((20, 20, 3), dtype=np.uint8), captured_at=datetime.now())
        with pytest.raises(ValueError):
            s1.diff_percentage(s2)


class TestWatchRegion:
    def _make_region(self, threshold=5.0):
        return WatchRegion(
            name="test",
            area=ScreenArea(0, 0, 100, 100),
            threshold=Threshold(threshold),
            interval=PollingInterval(1.0),
        )

    def test_start_stop(self):
        r = self._make_region()
        assert not r.is_active
        r.start()
        assert r.is_active
        r.stop()
        assert not r.is_active

    def test_compare_no_baseline(self):
        r = self._make_region()
        snap = Snapshot(pixels=np.zeros((100, 100, 3), dtype=np.uint8), captured_at=datetime.now())
        event, value = r.compare_with(snap)
        assert event is None

    def test_compare_no_change(self):
        r = self._make_region()
        pixels = np.zeros((100, 100, 3), dtype=np.uint8)
        r.update_baseline(Snapshot(pixels=pixels, captured_at=datetime.now()))
        event, value = r.compare_with(Snapshot(pixels=pixels.copy(), captured_at=datetime.now()))
        assert event is None
        assert value == 0.0

    def test_compare_detects_change(self):
        r = self._make_region(threshold=5.0)
        black = np.zeros((100, 100, 3), dtype=np.uint8)
        white = np.full((100, 100, 3), 255, dtype=np.uint8)
        r.update_baseline(Snapshot(pixels=black, captured_at=datetime.now()))
        event, value = r.compare_with(Snapshot(pixels=white, captured_at=datetime.now()))
        assert isinstance(event, ChangeDetected)
        assert event.changed_percentage == 100.0
        assert value == 100.0


class TestWatchRegionMatchMode:
    """Tests for reference-image (match mode) comparison."""

    def _make_region_with_ref(self, ref_pixels, threshold=80.0):
        """Create a WatchRegion with a reference image via mocked cv2.imread."""
        with patch("pc_watcher.domain.model.cv2.imread", return_value=ref_pixels):
            return WatchRegion(
                name="match-test",
                area=ScreenArea(0, 0, 100, 100),
                threshold=Threshold(threshold),
                interval=PollingInterval(1.0),
                reference_image_path="dummy.png",
            )

    def test_is_match_mode(self):
        pixels = np.zeros((50, 50, 3), dtype=np.uint8)
        r = self._make_region_with_ref(pixels)
        assert r.is_match_mode is True

    def test_identical_image_returns_100_percent_match(self):
        pixels = np.full((100, 100, 3), 128, dtype=np.uint8)
        r = self._make_region_with_ref(pixels, threshold=90.0)
        snap = Snapshot(pixels=pixels.copy(), captured_at=datetime.now())
        event, value = r.compare_with(snap)
        assert value == 100.0
        assert isinstance(event, ChangeDetected)
        assert event.is_match_mode is True

    def test_completely_different_image_returns_0_percent_match(self):
        ref = np.zeros((100, 100, 3), dtype=np.uint8)
        r = self._make_region_with_ref(ref, threshold=80.0)
        snap = Snapshot(
            pixels=np.full((100, 100, 3), 255, dtype=np.uint8),
            captured_at=datetime.now(),
        )
        event, value = r.compare_with(snap)
        assert value == 0.0
        assert event is None

    def test_match_below_threshold_no_event(self):
        ref = np.zeros((100, 100, 3), dtype=np.uint8)
        current = ref.copy()
        # Change 50% of pixels significantly
        current[:50, :, :] = 255
        r = self._make_region_with_ref(ref, threshold=80.0)
        snap = Snapshot(pixels=current, captured_at=datetime.now())
        event, value = r.compare_with(snap)
        assert value == 50.0
        assert event is None

    def test_match_above_threshold_fires_event(self):
        ref = np.zeros((100, 100, 3), dtype=np.uint8)
        current = ref.copy()
        # Change only 10% of pixels
        current[:10, :, :] = 255
        r = self._make_region_with_ref(ref, threshold=80.0)
        snap = Snapshot(pixels=current, captured_at=datetime.now())
        event, value = r.compare_with(snap)
        assert value == 90.0
        assert isinstance(event, ChangeDetected)
        assert event.is_match_mode is True

    def test_reference_resized_to_match_snapshot(self):
        """Reference image with different size is resized before comparison."""
        ref = np.full((50, 50, 3), 128, dtype=np.uint8)
        r = self._make_region_with_ref(ref, threshold=90.0)
        # Snapshot is larger than reference
        snap = Snapshot(
            pixels=np.full((100, 100, 3), 128, dtype=np.uint8),
            captured_at=datetime.now(),
        )
        event, value = r.compare_with(snap)
        assert value == 100.0
        assert isinstance(event, ChangeDetected)

    def test_bgr_color_order_consistency(self):
        """Regression test: reference image must stay in BGR to match mss capture.

        If the reference were converted to RGB while capture stays BGR,
        the R/B swap would cause nearly 0% match on coloured images.
        """
        # A BGR image where B=200, G=0, R=0 (pure blue in BGR)
        bgr_pixels = np.zeros((100, 100, 3), dtype=np.uint8)
        bgr_pixels[:, :, 0] = 200  # B channel

        r = self._make_region_with_ref(bgr_pixels, threshold=90.0)

        # Simulated mss capture of the same blue screen (also BGR)
        capture = bgr_pixels.copy()
        snap = Snapshot(pixels=capture, captured_at=datetime.now())
        event, value = r.compare_with(snap)
        assert value == 100.0, (
            f"Expected 100% match for identical BGR images, got {value}%. "
            "Reference image may have been incorrectly converted to RGB."
        )

    def test_load_reference_invalid_path(self):
        with patch("pc_watcher.domain.model.cv2.imread", return_value=None):
            with pytest.raises(ValueError, match="Cannot load reference image"):
                WatchRegion(
                    name="bad-ref",
                    area=ScreenArea(0, 0, 100, 100),
                    threshold=Threshold(50.0),
                    interval=PollingInterval(1.0),
                    reference_image_path="nonexistent.png",
                )
