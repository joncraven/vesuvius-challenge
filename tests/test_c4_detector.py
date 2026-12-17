"""Offline tests for the real P2a detector: corpus split, channels, checkpoint.

torch is an optional heavy dependency here: tests that need it skip when it
is absent (the repo venv stays torch-free; training runs on the workstation
python that has it).
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from vesuvius import detector as dt
from vesuvius.c4_corpus import HELDOUT_OBJECTS, TRAIN_OBJECTS
from vesuvius.detector import TrainedDetector

torch = pytest.importorskip  # marker helper; real skip below per-test


def _torch():
    pytest.importorskip("torch")


# ------------------------------------------------------------------ split

def test_split_objects_disjoint():
    assert set(TRAIN_OBJECTS).isdisjoint(HELDOUT_OBJECTS)
    assert TRAIN_OBJECTS and HELDOUT_OBJECTS


def test_split_is_cross_scroll():
    """Held-out objects must be different scrolls from every train object.

    Encoded in the naming: each object id carries its scroll stem. The
    documented failure mode is cross-scroll collapse, so the harness must
    not grade on same-scroll objects.
    """
    def scroll_of(obj: str) -> str:
        for stem in ("pherc0139", "pherc0814", "pherc1667", "phercparis4", "fragment"):
            if obj.startswith(stem):
                if stem == "fragment":
                    # PHercParis1 = fragments 3/4; PHercParis2 = 1/2;
                    # PHerc1667 = fragment5; PHerc0051 = fragment6.
                    return {"fragment1": "PHercParis2", "fragment2": "PHercParis2",
                            "fragment3": "PHercParis1", "fragment4": "PHercParis1",
                            "fragment5": "PHerc1667", "fragment6": "PHerc0051"}[obj.split("-")[0]]
                return stem
        raise AssertionError(f"unknown object {obj}")

    train_scrolls = {scroll_of(o) for o in TRAIN_OBJECTS}
    heldout_scrolls = {scroll_of(o) for o in HELDOUT_OBJECTS}
    assert train_scrolls.isdisjoint(heldout_scrolls)


# --------------------------------------------------------------- channels

def test_derive_channels_shape_and_range():
    pytest.importorskip("torch")
    from vesuvius.c4_model import derive_channels

    rng = np.random.default_rng(1)
    x = rng.integers(0, 256, size=(4, 128, 128, 16), dtype=np.uint8)
    d = derive_channels(x)
    assert d.shape == (4, 16, 128, 128)
    assert d.dtype == np.float32
    # per-plane per-tile z-score: ~zero mean, ~unit std
    assert abs(float(d[0, 0].mean())) < 0.01
    assert abs(float(d[0, 0].std()) - 1.0) < 0.05


def test_pixel_roc_perfect_and_random():
    from vesuvius.c4_train import _pixel_roc

    y = np.array([1, 0, 1, 0, 1, 0], dtype=np.float32)
    p_perfect = np.array([0.9, 0.1, 0.8, 0.2, 0.7, 0.3], dtype=np.float64)
    auc, ap = _pixel_roc(y, p_perfect)
    assert auc == pytest.approx(1.0)
    assert ap == pytest.approx(1.0)
    # a constant score gives AUC 0.5-ish; at minimum it's not perfect
    flat = np.full_like(p_perfect, 0.5)
    auc_f, _ = _pixel_roc(y, flat)
    assert 0.0 <= auc_f < 1.0


# ------------------------------------------------------------- checkpoint

def test_cnn_checkpoint_contract_roundtrip(tmp_path):
    """checkpoint_from_weights → TrainedDetector loads cnn_v1 from disk."""
    torch = pytest.importorskip("torch")
    from vesuvius.c4_model import build_net, checkpoint_from_weights

    net = build_net(channels=16, base=4)
    weights = tmp_path / "tiny.pt"
    torch.save(net.state_dict(), weights)
    ckpt = checkpoint_from_weights(weights, tmp_path / "tiny.json", {"channels": 16, "base": 4})
    payload = json.loads(ckpt.read_text())
    assert payload["infer"] == "cnn_v1"
    assert payload["params"]["weights"] == "tiny.pt"  # portable same-dir ref

    det = TrainedDetector(ckpt)
    assert det.name == "c4-cnn-v1"
    window = np.random.default_rng(2).random((16, 128, 128), dtype=np.float32)
    p = det.ink_map(window)
    assert p.shape == (128, 128)
    assert p.min() >= 0.0 and p.max() <= 1.0

    sc = det.score(window, um_per_px=9.0)
    assert 0.0 <= sc.score <= 1.0


def test_cnn_ink_map_2d_backcompat(tmp_path):
    pytest.importorskip("torch")
    from vesuvius.c4_model import build_net, cnn_ink_map

    net = build_net(channels=4, base=4)
    img = np.random.default_rng(3).random((64, 64))
    p = cnn_ink_map(net, img, channels=4)
    assert p.shape == (64, 64)


def test_registry_has_cnn_entry():
    assert "cnn_v1" in dt.INFERENCE_REGISTRY
    assert "cnn_tile_v1" in dt.INFERENCE_REGISTRY
    assert "stub" in dt.INFERENCE_REGISTRY


# ------------------------------------------------------------- tile model

def test_tile_net_forward_shapes():
    pytest.importorskip("torch")
    import torch

    from vesuvius.c4_model import build_tile_net

    net = build_tile_net(channels=16, base=4)
    x = torch.randn(2, 16, 128, 128)
    m, t = net(x)
    assert m.shape == (2, 1, 128, 128)  # pixel map head
    assert t.shape == (2,)  # tile logit


def test_tile_checkpoint_roundtrip_and_fire(tmp_path):
    """Fused net checkpoint → TrainedDetector fires/silences at theta."""
    pytest.importorskip("torch")
    import torch

    from vesuvius.c4_model import build_tile_net, checkpoint_from_weights, tile_prob
    from vesuvius.screening import PRIZE_LETTERS_REQUIRED

    net = build_tile_net(channels=4, base=2)
    w = tmp_path / "t.pt"
    torch.save(net.state_dict(), w)
    ck = checkpoint_from_weights(
        w, tmp_path / "t.json", {"channels": 4, "base": 2, "tile_theta": 0.5},
        name="c4-cnn-tile-v1", infer="cnn_tile_v1",
    )
    det = TrainedDetector(ck)
    assert det.name == "c4-cnn-tile-v1"
    window = np.random.default_rng(5).normal(size=(4, 64, 64)).astype(np.float32)
    p = tile_prob(det._build_model(), window)
    sc = det.score(window, um_per_px=9.0)
    assert sc.provenance.startswith("cnn_tile_v1")
    if p >= 0.5:
        assert sc.letter_like_count == PRIZE_LETTERS_REQUIRED
    else:
        assert sc.letter_like_count == 0
        assert sc.score == 0.0
    # ink_map still works through the shared seam
    assert det.ink_map(window).shape == (64, 64)


def test_theta_calibration_is_heldout_blind():
    """calibrate_tile_theta only consumes TRAIN objects (source-level check)."""
    import inspect

    from vesuvius import c4_train

    src = inspect.getsource(c4_train.calibrate_tile_theta)
    assert "TRAIN_OBJECTS" in src
    assert "HELDOUT_OBJECTS" not in src


def test_tile_ensemble_contract(tmp_path):
    """cnn_tile_ens_v1 checkpoint: member nets load, mean-p score, fire/silence."""
    pytest.importorskip("torch")
    import torch

    from vesuvius.c4_model import build_tile_net, ens_tile_prob
    from vesuvius.screening import PRIZE_LETTERS_REQUIRED

    member_params = []
    for i in range(2):
        net = build_tile_net(channels=4, base=2)
        w = tmp_path / f"m{i}.pt"
        torch.save(net.state_dict(), w)
        member_params.append({"weights": f"m{i}.pt", "channels": 4, "base": 2})
    ck = tmp_path / "ens.json"
    ck.write_text(json.dumps({
        "infer": "cnn_tile_ens_v1", "name": "c4-cnn-tile-ens-v1",
        "params": {"members": member_params, "tile_theta": 0.5, "channels": 4},
    }))
    det = TrainedDetector(ck)
    window = np.random.default_rng(11).normal(size=(4, 64, 64)).astype(np.float32)
    p = ens_tile_prob(det._build_model(), window)
    assert 0.0 <= p <= 1.0
    sc = det.score(window, um_per_px=9.0)
    assert sc.provenance.startswith("cnn_tile_ens_v1 n=2")
    if p >= 0.5:
        assert sc.letter_like_count == PRIZE_LETTERS_REQUIRED
    else:
        assert sc.letter_like_count == 0
        assert sc.score == 0.0
    # mean ink map through the shared seam
    assert det.ink_map(window).shape == (64, 64)
    # ensemble mean equals mean of member probs (decorrelation contract)
    from vesuvius.c4_model import load_tile_cnn, tile_prob

    manual = float(np.mean([
        tile_prob(load_tile_cnn(tmp_path / f"m{i}.pt", member_params[i]), window)
        for i in range(2)
    ]))
    assert abs(manual - p) < 1e-6


def test_checkpoint_from_weights_absolute_elsewhere(tmp_path):
    """Weights outside the checkpoint dir keep an absolute path reference."""
    from vesuvius.c4_model import checkpoint_from_weights

    other = tmp_path / "sub"
    other.mkdir()
    w = other / "w.pt"
    w.write_bytes(b"x")
    ckpt = checkpoint_from_weights(w, tmp_path / "c.json", {})
    assert json.loads(ckpt.read_text())["params"]["weights"] == str(w)
