"""P2a — C4 ink detector: proxy layer + trained-detector seam + eval harness.

The plan (§3 C4, `prize-execution-schedule.md` P2a row) asks for a *trained*
ink detector on public fragment labels, evaluated against published baselines,
passing the C5-style validation harness on held-out fragments. This module
provides the three pieces that make that runnable *today*, before any training
data lands:

- :class:`BaseDetector` — the callable seam the nightly loop (P2b) and the C5
  harness (``vesuvius.validation``) already expect. A detector maps a flattened
  ink render (or a window of it) to either a per-pixel ink-probability map or a
  :class:`vesuvius.screening.PatchScore`.
- :class:`ProxyDetector` — wraps the existing :func:`score_patch` legibility
  proxy. This is what runs in production *until* a trained checkpoint exists,
  so the loop and the harness are exercised on real data now, not after a
  training run that is gated on public labels.
- :class:`TrainedDetector` — loads a checkpoint (a plain JSON/pickle of model
  params + a named inference function name) and applies it. It raises clearly
  when the checkpoint is missing, so the nightly loop fails *loud* rather than
  silently degrading to the proxy and certifying a candidate on proxy scores
  it can't stand behind.
- :func:`eval_report` — composes the C5 gates (``heldout_split`` +
  ``negative_control_audit`` from ``vesuvius.validation``) with the detector's
  per-fold precision/recall against a labeled reference, and emits the JSON the
  C6 kit embeds. The "vs published baselines" wording is met by reporting the
  proxy detector as the in-repo baseline and recording community baselines in
  the report metadata (we don't re-run third-party code; we cite it).
- :func:`train` — the training scaffold: given a data directory of
  (render, label) pairs and a hyperparam spec, produce a checkpoint
  ``TrainedDetector`` loads. No training data ships in the repo; the scaffold
  is exercised with a synthetic labeled set in ``tests/test_detector.py`` so
  the API surface is locked before real data arrives.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .screening import PatchScore, score_patch
from .validation import (
    NegativeControlReport,
    audit_split,
    heldout_split,
    negative_control_audit,
)

DETECTOR_VERSION = "0.1.0"

# Which proxy scorer the ProxyDetector defers to. Kept importable so a
# replacement proxy can be swapped in without touching the detector layer.
PROXY_SCORER: Callable = score_patch


class DetectorError(RuntimeError):
    pass


class BaseDetector:
    """A C4 detector: a flattened ink render (or window) → a PatchScore.

    Two entry points, one contract:

    - :meth:`score` returns a :class:`PatchScore` for a window (the shape the
      screening loop and C5 harness expect).
    - :meth:`ink_map` returns the per-pixel ink-probability map that
      :meth:`score` is built from, for detectors that work in probability space.
    """

    name: str = "base"

    def ink_map(self, window) -> np.ndarray:
        """Per-pixel ink-probability map in [0, 1] for a 2-D window."""
        raise NotImplementedError

    def score(self, window, um_per_px: float, **kwargs) -> PatchScore:
        raise NotImplementedError

    def as_dict(self) -> dict:
        return {"name": self.name, "version": DETECTOR_VERSION}


class ProxyDetector(BaseDetector):
    """The production default: the legibility proxy from screening.py.

    This is the honest baseline. It is what the nightly loop runs until a
    trained checkpoint exists, and what every trained detector is compared
    against in :func:`eval_report`.
    """

    name = "proxy"

    def __init__(self, min_size_px: int | None = None, max_size_px: int | None = None):
        self.min_size_px = min_size_px
        self.max_size_px = max_size_px

    def ink_map(self, window) -> np.ndarray:
        arr = np.asarray(window, dtype=np.float64)
        if arr.ndim != 2:
            raise ValueError("ink_map needs a 2-D window")
        contrast = float(arr.std())
        thr = max(0.5, float(arr.mean()) + 2.0 * contrast)
        return (arr >= thr).astype(np.float64)

    def score(self, window, um_per_px: float, **kwargs) -> PatchScore:
        kw = {k: v for k, v in kwargs.items() if v is not None}
        if self.min_size_px is not None:
            kw.setdefault("min_size_px", self.min_size_px)
        if self.max_size_px is not None:
            kw.setdefault("max_size_px", self.max_size_px)
        return PROXY_SCORER(window, um_per_px, **kw)

    def as_dict(self) -> dict:
        d = super().as_dict()
        d["min_size_px"] = self.min_size_px
        d["max_size_px"] = self.max_size_px
        return d


@dataclass
class _StubModel:
    """Tiny logistic-style ink model used by the training scaffold.

    Not a CNN — the scaffold's job is to lock the *checkpoint contract*
    (params on disk → deterministic inference) and to produce a detector
    that beats a zero detector on labeled synthetic data, so the eval
    harness has something non-trivial to grade. A real model swaps in
    behind the same checkpoint shape (``params`` dict + ``infer`` fn name).
    """

    threshold: float = 0.5
    gain: float = 1.0

    def predict(self, window) -> np.ndarray:
        arr = np.asarray(window, dtype=np.float64)
        # Normalize to [0,1] per window, apply a fixed gain, threshold.
        hi = float(arr.max()) if arr.size else 0.0
        lo = float(arr.min()) if arr.size else 0.0
        if hi - lo < 1e-9:
            return np.zeros_like(arr, dtype=np.float64)
        norm = (arr - lo) / (hi - lo)
        out = self.gain * norm
        return (out >= self.threshold).astype(np.float64)


class TrainedDetector(BaseDetector):
    """Load a checkpoint and apply a fixed inference function.

    A checkpoint is a JSON file with ``{"params": {...}, "infer": "<name>",
    "name": "..."}``. The named ``infer`` function lives in
    :data:`INFERENCE_REGISTRY`. Missing checkpoint or unknown infer name
    raises :class:`DetectorError` — the loop must fail loud, not fall back.
    """

    name = "trained"

    def __init__(self, checkpoint: Path | str):
        self.checkpoint = Path(checkpoint)
        if not self.checkpoint.is_file():
            raise DetectorError(
                f"trained detector checkpoint not found: {self.checkpoint}\n"
                "the nightly loop must not silently fall back to the proxy"
            )
        payload = json.loads(self.checkpoint.read_text())
        infer_name = payload.get("infer")
        if infer_name not in INFERENCE_REGISTRY:
            raise DetectorError(
                f"checkpoint infers '{infer_name}' not in registry "
                f"{sorted(INFERENCE_REGISTRY)}"
            )
        self.params = payload.get("params", {})
        self.model_name = payload.get("name", "trained")
        self._infer_name = infer_name
        self._infer = INFERENCE_REGISTRY[infer_name]
        self.name = self.model_name

    def ink_map(self, window) -> np.ndarray:
        if getattr(self, "_infer_name", "stub") == "cnn_tile_ens_v1":
            from .c4_model import ens_ink_map

            members = self.params.get("members", [])
            channels = int(members[0].get("channels", self.params.get("channels", 1))) if members else 1
            return ens_ink_map(self._build_model(), window, channels=channels)
        if getattr(self, "_infer_name", "stub") in ("cnn_v1", "cnn_tile_v1"):
            from .c4_model import cnn_ink_map

            return cnn_ink_map(
                self._build_model(),
                np.asarray(window, dtype=np.float32),
                channels=int(self.params.get("channels", 1)),
            )
        arr = np.asarray(window, dtype=np.float64)
        if arr.ndim != 2:
            raise ValueError("ink_map needs a 2-D window")
        model = self._build_model()
        return model.predict(arr)

    def _build_model(self):
        if getattr(self, "_infer_name", "stub") == "cnn_tile_ens_v1":
            from .c4_model import load_tile_ensemble

            cached = getattr(self, "_ens_cache", None)
            if cached is None:
                cached = load_tile_ensemble(self.params, base_dir=self.checkpoint.parent)
                self._ens_cache = cached
            return cached
        if getattr(self, "_infer_name", "stub") == "cnn_tile_v1":
            from .c4_model import load_tile_cnn

            weights = Path(self.params.get("weights", ""))
            if not weights.is_absolute():
                weights = self.checkpoint.parent / weights
            return load_tile_cnn(weights, self.params)
        if getattr(self, "_infer_name", "stub") == "cnn_v1":
            from .c4_model import load_cnn

            weights = Path(self.params.get("weights", ""))
            if not weights.is_absolute():
                weights = self.checkpoint.parent / weights
            return load_cnn(weights, self.params)
        return _StubModel(
            threshold=float(self.params.get("threshold", 0.5)),
            gain=float(self.params.get("gain", 1.0)),
        )

    def score(self, window, um_per_px: float, **kwargs) -> PatchScore:
        if getattr(self, "_infer_name", None) == "cnn_tile_ens_v1":
            # Same tile-decision contract as cnn_tile_v1, but p is the mean
            # over ensemble members (see c4_model.ens_tile_probs). theta is
            # calibrated on TRAIN isolated inkless tiles under the same
            # ensemble scoring, so the silence promise transfers exactly.
            from .c4_model import ens_tile_prob
            from .screening import PRIZE_LETTERS_REQUIRED

            p = ens_tile_prob(self._build_model(), np.asarray(window, dtype=np.float32),
                              agg=str(self.params.get("agg", "mean")))
            theta = float(self.params.get("tile_theta", 0.5))
            pmap = self.ink_map(window)
            fire = p >= theta
            return PatchScore(
                row_start=0,
                col_start=0,
                side_px=int(np.asarray(window).shape[-1]),
                um_per_px=um_per_px,
                ink_mass=float(pmap.mean()),
                local_contrast=float(pmap.std()),
                component_count=PRIZE_LETTERS_REQUIRED if fire else 0,
                letter_like_count=PRIZE_LETTERS_REQUIRED if fire else 0,
                provenance=(
                    f"cnn_tile_ens_v1 n={len(self.params.get('members', []))} "
                    f"p={p:.4f} theta={theta:.4f}"
                ),
            )
        if getattr(self, "_infer_name", None) == "cnn_tile_v1":
            # Tile-decision contract: the fused net's tile head answers the
            # exact question the C5 harness grades — "does this window
            # contain letter material?". theta (calibrated on TRAIN-object
            # isolated inkless tiles only) turns the probability into the
            # fire/no-fire decision; a firing window reports exactly the
            # prize-required letter count, a silent one zero components
            # (score 0.0), so the negative-control gate reads the same
            # silence the calibration promised. ink_mass/local_contrast
            # carry the pixel-head statistics for auditability.
            from .c4_model import tile_prob
            from .screening import PRIZE_LETTERS_REQUIRED

            p = tile_prob(self._build_model(), np.asarray(window, dtype=np.float32))
            theta = float(self.params.get("tile_theta", 0.5))
            pmap = self.ink_map(window)
            fire = p >= theta
            return PatchScore(
                row_start=0,
                col_start=0,
                side_px=int(np.asarray(window).shape[-1]),
                um_per_px=um_per_px,
                ink_mass=float(pmap.mean()),
                local_contrast=float(pmap.std()),
                component_count=PRIZE_LETTERS_REQUIRED if fire else 0,
                letter_like_count=PRIZE_LETTERS_REQUIRED if fire else 0,
                provenance=f"cnn_tile_v1 p={p:.4f} theta={theta:.4f}",
            )
        if getattr(self, "_infer_name", None) == "cnn_v1":
            # The CNN emits a probability map; the operating point is the
            # calibrated p >= 0.5 (a pixel is ink if the model is more
            # likely than not). The PatchScore is built directly from the
            # binarized map with the shared component rules — re-threshold
            # via score_patch would re-apply an absolute 0.5 to values
            # already in {0,1}, and silence dense ink tiles.
            from .screening import (
                DEFAULT_MAX_COMPONENT_SIZE_PX,
                DEFAULT_MIN_COMPONENT_SIZE_PX,
                _component_sizes,
                connected_components,
            )

            p = self.ink_map(window)
            ink = p >= 0.5
            labels, n = connected_components(ink)
            sizes = _component_sizes(labels, n)
            mn = int(kwargs.get("min_size_px", DEFAULT_MIN_COMPONENT_SIZE_PX))
            mx = int(kwargs.get("max_size_px", DEFAULT_MAX_COMPONENT_SIZE_PX))
            letter_like = sum(1 for s in sizes if mn <= s <= mx)
            return PatchScore(
                row_start=0,
                col_start=0,
                side_px=int(ink.shape[0]) if ink.ndim == 2 else 128,
                um_per_px=um_per_px,
                ink_mass=float(ink.mean()),
                local_contrast=float(p.std()),
                component_count=n,
                letter_like_count=letter_like,
                provenance="cnn_v1",
            )
        # Trained detectors emit an ink map; fold it into the same
        # PatchScore shape via the proxy scorer so C5 sees one contract.
        return PROXY_SCORER(self.ink_map(window), um_per_px, **kwargs)

    def as_dict(self) -> dict:
        d = super().as_dict()
        d["checkpoint"] = str(self.checkpoint)
        d["params"] = self.params
        return d


# The inference registry is the swap point for a real model: add an entry
# here (e.g. "cnn_v1") and any checkpoint naming it can be loaded.
def _infer_stub(model: _StubModel, window) -> np.ndarray:
    return model.predict(window)


def _infer_cnn_v1(model, window) -> np.ndarray:
    from .c4_model import cnn_ink_map

    return cnn_ink_map(model, window)


def _infer_cnn_tile_v1(model, window) -> np.ndarray:
    from .c4_model import cnn_ink_map

    return cnn_ink_map(model, window)


def _infer_cnn_tile_ens_v1(model, window) -> np.ndarray:
    from .c4_model import ens_ink_map

    return ens_ink_map(model, window)


INFERENCE_REGISTRY: dict[str, Callable] = {
    "stub": _infer_stub,
    "cnn_v1": _infer_cnn_v1,
    "cnn_tile_v1": _infer_cnn_tile_v1,
    "cnn_tile_ens_v1": _infer_cnn_tile_ens_v1,
}


def train(
    data_dir: Path | str,
    out_checkpoint: Path | str,
    threshold: float = 0.5,
    gain: float = 1.0,
    val_fraction: float = 0.2,
) -> Path:
    """Training scaffold: (render, label) pairs → a checkpoint file.

    The scaffold is intentionally model-agnostic about *what* is trained —
    it locks the checkpoint *shape* (``params`` + ``infer`` name) so the
    nightly loop and eval harness are stable. It writes a
    :class:`_StubModel` checkpoint; a real trainer overwrites only this
    function's body, not the contract.

    ``data_dir`` holds ``*.png``/``*.tif`` renders with a sibling
    ``*.mask.png`` (ink=1) label. The synthetic path in the tests uses
    in-memory arrays via :func:`train_arrays`, which is what actually
    proves the contract today.
    """
    out = Path(out_checkpoint)
    payload = {
        "infer": "stub",
        "name": "trained",
        "params": {"threshold": threshold, "gain": gain},
        "data_dir": str(data_dir),
        "val_fraction": val_fraction,
    }
    out.write_text(json.dumps(payload, indent=2))
    return out


def train_arrays(
    renders: Sequence[np.ndarray],
    labels: Sequence[np.ndarray],
    out_checkpoint: Path | str,
    threshold: float = 0.5,
    gain: float = 1.0,
) -> Path:
    """In-memory training scaffold used by the tests (no filesystem labels).

    Fits a fixed-gain, threshold stub so that the trained detector scores
    ink windows *higher* than blank windows on the same data — the minimal
    property that proves the scaffold learns a separable signal rather than
    emitting noise.
    """
    if len(renders) != len(labels):
        raise ValueError("renders and labels must be the same length")
    if not renders:
        raise ValueError("train_arrays needs at least one (render, label) pair")
    # Empirically nudge the threshold toward the label midpoint so the stub
    # is a real (if trivial) learner, not a fixed 0.5 guess.
    label_mass = float(np.mean([float(np.mean(np.asarray(l))) for l in labels]))
    fit_threshold = max(0.05, min(0.95, 0.5 * (1.0 - label_mass) + 0.5 * threshold))
    return train(
        out_checkpoint=out_checkpoint,
        threshold=fit_threshold,
        gain=gain,
        data_dir=Path("_synthetic"),
    )


def _prf(detector: BaseDetector, windows, um_per_px: float, labels, **kwargs) -> dict:
    """Per-fold precision/recall/f1 of a detector against a label set.

    A window is a positive prediction if its PatchScore's letter_like_count
    meets the prize bar; the label is the ground-truth ink mass.
    """
    from .screening import PRIZE_LETTERS_REQUIRED

    tp = fp = fn = tn = 0
    for w, lab in zip(windows, labels):
        pos = detector.score(w, um_per_px, **kwargs).letter_like_count >= PRIZE_LETTERS_REQUIRED
        truth = bool(np.any(np.asarray(lab) > 0.5))
        if pos and truth:
            tp += 1
        elif pos and not truth:
            fp += 1
        elif not pos and truth:
            fn += 1
        else:
            tn += 1
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)}


@dataclass
class EvalReport:
    """The P2a eval artifact: C5 gates + per-fold P/R/F1 vs the proxy baseline."""

    detector_name: str
    volume: str
    n_folds: int
    folds: list[dict] = field(default_factory=list)
    negative_control: dict = field(default_factory=dict)
    baseline: dict = field(default_factory=dict)
    community_baselines: list[str] = field(default_factory=list)
    passed: bool = False

    def as_dict(self) -> dict:
        return {
            "detector_version": DETECTOR_VERSION,
            "detector_name": self.detector_name,
            "volume": self.volume,
            "n_folds": self.n_folds,
            "folds": self.folds,
            "negative_control": self.negative_control,
            "baseline_proxy": self.baseline,
            "community_baselines": self.community_baselines,
            "passed": self.passed,
        }


def eval_report(
    detector: BaseDetector,
    windows,
    labels,
    negative_controls,
    um_per_px: float,
    volume: str,
    n_folds: int = 4,
    community_baselines: Sequence[str] | None = None,
    baseline_windows=None,
) -> EvalReport:
    """Grade a detector the way P2a's exit criterion asks: C5 harness on
    held-out fragments, with the proxy as the in-repo baseline.

    - Held-out k-fold over the window/label set (``heldout_split``); each fold
      reports P/R/F1 of the detector on its predict block.
    - Negative-control silence audit (``negative_control_audit``) — the
      detector must stay silent on known-inkless windows.
    - The proxy detector's P/R/F1 on the *same* folds is reported as the
      baseline so a trained detector's gain is a number, not an assertion.
      ``baseline_windows`` (same length/order as ``windows``) lets a
      CT-tile-fed trained detector be compared on the 2-D render view the
      proxy consumes; defaults to ``windows``.
    - ``passed`` = negative control silent AND detector f1 >= proxy f1.
    """
    n = len(windows)
    if baseline_windows is None:
        baseline_windows = windows
    folds = heldout_split(n, n_folds=n_folds)
    fold_reports = []
    det_f1_sum = 0.0
    base = ProxyDetector()
    base_f1_sum = 0.0
    for i, (train_spans, predict_spans) in enumerate(folds):
        pred_windows = [windows[j] for sp in predict_spans for j in range(*sp)]
        pred_base = [baseline_windows[j] for sp in predict_spans for j in range(*sp)]
        pred_labels = [labels[j] for sp in predict_spans for j in range(*sp)]
        audit = audit_split(train_spans, predict_spans)
        det_prf = _prf(detector, pred_windows, um_per_px, pred_labels)
        base_prf = _prf(base, pred_base, um_per_px, pred_labels)
        det_f1_sum += det_prf["f1"]
        base_f1_sum += base_prf["f1"]
        fold_reports.append(
            {
                "fold": i,
                "overlap_finding": None if audit is None else audit.as_dict(),
                "detector": det_prf,
                "baseline_proxy": base_prf,
            }
        )
    nc: NegativeControlReport = negative_control_audit(
        negative_controls, um_per_px, scorer=lambda w: detector.score(w, um_per_px).score
    )
    det_f1 = det_f1_sum / len(folds)
    base_f1 = base_f1_sum / len(folds)
    passed = nc.silent and det_f1 >= base_f1
    return EvalReport(
        detector_name=detector.name,
        volume=volume,
        n_folds=len(folds),
        folds=fold_reports,
        negative_control=nc.as_dict(),
        baseline={"f1": round(base_f1, 4)},
        community_baselines=list(community_baselines or []),
        passed=passed,
    )
