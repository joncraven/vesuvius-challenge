"""C5 — Validation gates: held-out split, negative control, overlap audit.

The plan's rule: *no candidate advances without C5 passing*. The prizes
rulesets require a false-positive writeup and forbid train/predict
overlap; the documented failure mode of released ink models is saying
confident wrong things on new scrolls. This module encodes the three
gates as data, not memory:

1. :func:`heldout_split` — row-block k-fold over a patch's row range;
   prediction rows and training rows must be disjoint (audited with
   :func:`vesuvius.tifxyz.check_no_overlap`).
2. :func:`negative_control_audit` — score a control window drawn from a
   *different* scroll's ink statistics (or a no-ink control region);
   the detector must stay silent (scores near zero). If the proxy fires
   on known-inkless material the detector is untrustworthy at any score.
3. :func:`validate_candidate` — the composite gate a :class:`PatchScore`
   must pass before :mod:`vesuvius.evidence` will package it.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from .screening import PatchScore, score_patch
from .tifxyz import Finding, check_no_overlap

VALIDATION_VERSION = "0.1.0"

# Negative-control ceiling: the mean top-window score on known-bad input
# must stay under this for the detector to be considered silent. Tuned
# against the proxy's own behaviour on uniform-noise windows; a trained
# detector gets its own threshold pinned at calibration time.
NEGATIVE_CONTROL_MAX_SCORE = 0.05


def heldout_split(
    n_rows: int,
    n_folds: int = 4,
    stride_rows: int = 1,
) -> list[tuple[list[tuple[int, int]], list[tuple[int, int]]]]:
    """Row-block k-fold: list of (train_spans, predict_spans) per fold.

    Blocks are contiguous row spans; fold i predicts block i and trains
    on the rest. Spans are half-open [lo, hi). Guarantees disjointness by
    construction — :func:`audit_split` exists so downstream code *checks*
    rather than trusts it.
    """
    if n_rows <= 0 or n_folds <= 1:
        raise ValueError("need n_rows > 0 and n_folds > 1")
    if stride_rows != 1:
        raise NotImplementedError("row-block split is at row granularity")
    bounds = [round(i * n_rows / n_folds) for i in range(n_folds + 1)]
    folds = []
    for i in range(n_folds):
        predict = [(bounds[i], bounds[i + 1])]
        train = [(bounds[j], bounds[j + 1]) for j in range(n_folds) if j != i and bounds[j] < bounds[j + 1]]
        folds.append((train, predict))
    return folds


def audit_split(
    train: Sequence[tuple[int, int]],
    predict: Sequence[tuple[int, int]],
) -> Finding | None:
    """Overlap audit using the tifxyz-module gate (single source of truth)."""
    return check_no_overlap(train, predict)


@dataclass
class NegativeControlReport:
    mean_top_score: float
    max_score: float
    n_controls: int
    silent: bool
    threshold: float = NEGATIVE_CONTROL_MAX_SCORE

    def as_dict(self) -> dict:
        return {
            "mean_top_score": round(self.mean_top_score, 6),
            "max_score": round(self.max_score, 6),
            "n_controls": self.n_controls,
            "silent": self.silent,
            "threshold": self.threshold,
        }


def negative_control_audit(
    control_windows: Sequence,
    um_per_px: float,
    threshold: float = NEGATIVE_CONTROL_MAX_SCORE,
    scorer: Callable | None = None,
) -> NegativeControlReport:
    """Run the scorer on known-inkless controls; require silence.

    ``control_windows`` are flattened renders of regions with no ink
    (different scroll's interior, or compressed/no-signal regions).
    ``scorer`` overrides the proxy :func:`score_patch` so a trained
    detector can be audited through its own :meth:`score` contract.
    """
    if not control_windows:
        raise ValueError("negative control needs at least one window (never certify on nothing)")
    score_fn = scorer or (lambda w: score_patch(w, um_per_px).score)
    scores = [float(score_fn(w)) for w in control_windows]
    mean_top = max(scores)  # worst-case single control is what matters
    return NegativeControlReport(
        mean_top_score=mean_top,
        max_score=max(scores),
        n_controls=len(scores),
        silent=mean_top < threshold,
        threshold=threshold,
    )


@dataclass
class CandidateVerdict:
    """The gate result for one screening candidate."""

    candidate: dict
    checks: list[dict] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(c["passed"] for c in self.checks) and bool(self.checks)

    def as_dict(self) -> dict:
        return {"candidate": self.candidate, "passed": self.passed, "checks": self.checks}


def validate_candidate(
    score: PatchScore,
    split_audit: Sequence[tuple[Sequence[tuple[int, int]], Sequence[tuple[int, int]]]] | None = None,
    control_report: NegativeControlReport | None = None,
) -> CandidateVerdict:
    """Composite C5 gate. Every check is explicit evidence, never assumed.

    - bar: the proxy meets the 10-letters / 4 cm² shape (necessary, not
      sufficient);
    - overlap: every (train, predict) fold pair audits clean;
    - negative control: the detector was certified silent on no-ink input.
    """
    verdict = CandidateVerdict(candidate=score.as_dict())

    verdict.checks.append(
        {"name": "prize-bar-proxy", "passed": score.meets_bar(), "detail": f"letter_like={score.letter_like_count}, area_cm2={score.area_cm2:.4f}"}
    )
    if split_audit is None:
        verdict.checks.append({"name": "train-predict-overlap", "passed": False, "detail": "no held-out split provided"})
    else:
        bad = [audit_split(tr, pr) for tr, pr in split_audit]
        finding = next((f for f in bad if f is not None), None)
        verdict.checks.append(
            {"name": "train-predict-overlap", "passed": finding is None, "detail": finding.message if finding else f"{len(split_audit)} folds audited clean"}
        )
    if control_report is None:
        verdict.checks.append({"name": "negative-control", "passed": False, "detail": "no negative-control audit provided"})
    else:
        verdict.checks.append(
            {"name": "negative-control", "passed": control_report.silent, "detail": f"worst control score {control_report.max_score:.4f} vs threshold {control_report.threshold}"}
        )
    return verdict
