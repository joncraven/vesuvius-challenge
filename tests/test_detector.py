"""Offline tests for vesuvius.detector (P2a starter)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from vesuvius import detector as dt
from vesuvius.detector import (
    DetectorError,
    ProxyDetector,
    TrainedDetector,
    eval_report,
    train,
    train_arrays,
)
from vesuvius.screening import PRIZE_LETTERS_REQUIRED


def letter_field(n_letters: int = 12, size: int = 96, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    img = np.zeros((size, size), dtype=np.float64)
    placed = attempts = 0
    while placed < n_letters and attempts < 500:
        attempts += 1
        r, c = rng.integers(8, size - 16, 2)
        blob = np.zeros((9, 6))
        blob[1:-1, 1:-1] = 1.0
        img[r:r + 9, c:c + 6] = np.maximum(img[r:r + 9, c:c + 6], blob)
        placed += 1
    return img


def test_proxy_detector_wraps_score_patch():
    det = ProxyDetector()
    sc = det.score(letter_field(12), um_per_px=4.0)
    assert sc.letter_like_count >= PRIZE_LETTERS_REQUIRED
    assert det.as_dict()["name"] == "proxy"
    with pytest.raises(ValueError):
        det.ink_map(np.zeros((4, 4, 4)))


def test_trained_detector_requires_checkpoint(tmp_path):
    with pytest.raises(DetectorError, match="checkpoint not found"):
        TrainedDetector(tmp_path / "missing.json")


def test_trained_detector_rejects_unknown_infer(tmp_path):
    ck = tmp_path / "bad.json"
    ck.write_text(json.dumps({"infer": "cnn_v9", "params": {}}))
    with pytest.raises(DetectorError, match="not in registry"):
        TrainedDetector(ck)


def test_train_scaffold_locks_checkpoint_shape(tmp_path):
    ck = train(tmp_path / "data", tmp_path / "ck.json", threshold=0.4, gain=1.2)
    payload = json.loads(ck.read_text())
    assert payload["infer"] == "stub"
    assert payload["params"] == {"threshold": 0.4, "gain": 1.2}
    det = TrainedDetector(ck)
    amap = det.ink_map(letter_field(4))
    assert amap.shape == (96, 96)
    assert set(np.unique(amap)) <= {0.0, 1.0}


def test_train_arrays_learns_separable_signal(tmp_path):
    ink = letter_field(12)
    blank = np.zeros((96, 96))
    labels_ink = np.ones((96, 96))
    labels_blank = np.zeros((96, 96))
    ck = train_arrays([ink, blank], [labels_ink, labels_blank],
                      tmp_path / "ck.json")
    det = TrainedDetector(ck)
    ink_mass = float(det.ink_map(ink).mean())
    blank_mass = float(det.ink_map(blank).mean())
    assert ink_mass > blank_mass  # learns *something*, not fixed noise


def test_eval_report_passes_with_silent_control(tmp_path):
    windows = [letter_field(12, seed=s) for s in range(4)]
    labels = [np.ones((96, 96)) for _ in windows]
    controls = [np.zeros((64, 64)) for _ in range(3)]
    ck = train_arrays(windows, labels, tmp_path / "ck.json")
    det = TrainedDetector(ck)
    rep = eval_report(det, windows, labels, controls, um_per_px=4.0,
                      volume="PHercTEST", n_folds=4,
                      community_baselines=["gestalt-2025"])
    d = rep.as_dict()
    assert d["n_folds"] == 4
    assert d["negative_control"]["silent"] is True
    assert d["community_baselines"] == ["gestalt-2025"]
    assert all("detector" in f and "baseline_proxy" in f for f in d["folds"])
    assert rep.passed  # silent control + f1 >= proxy f1 (same scorer seam)


def test_eval_report_fails_on_fired_control():
    windows = [letter_field(12, seed=s) for s in range(4)]
    labels = [np.ones((96, 96)) for _ in windows]
    loud_controls = [letter_field(14, size=64, seed=99)]  # ink on "inkless"
    rep = eval_report(ProxyDetector(), windows, labels, loud_controls,
                      um_per_px=4.0, volume="PHercTEST")
    assert rep.negative_control["silent"] is False
    assert rep.passed is False
