"""C4 — First-Letters candidate screening over flattened renders.

The October 2026 First Letters wins (PHerc. 306B, PHerc. 343) came from
individuals iterating *semi-manually*: grow a recto → render → eyeball →
run ink models → repeat. The plan (§3 C4) turns the eyeball step into an
automated needle-finding loop, which is itself Progress-Prize-class work.

Honest scope: this module is a **legibility proxy detector**, not a
letterform recognizer. It scores flattened ink renders with classical
image statistics — per-patch ink mass, local contrast, and connected-
component statistics shaped after the prize bar ("10 legible letters in
4 cm²"): letters are compact mid-size components whose count in the
target area must plausibly reach the bar. A trained detector (Gestalt-
class or fine-tuned on public fragment labels) replaces
:func:`score_patch` via its callable seam — the ranking/triage/audit
machinery around it does not change.

Area math: patch scoring takes ``um_per_px`` so cm² windows are exact
(the prize bar is metric, grid spacing varies per volume/level).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

SCREENING_VERSION = "0.1.0"

# The First Letters bar, in metric terms (prizes page, see research doc §5).
PRIZE_AREA_CM2 = 4.0
PRIZE_LETTERS_REQUIRED = 10

# Proxy thresholds are deliberately conservative defaults; C5 validation
# (negative-control silence) is what licenses any candidate, not these.
DEFAULT_MIN_COMPONENT_SIZE_PX = 4
DEFAULT_MAX_COMPONENT_SIZE_PX = 400
MIN_INK_MASS = 0.002  # fraction of window pixels above contrast threshold
MIN_LOCAL_CONTRAST = 0.05  # std-of-intensity floor on normalized [0,1] renders


@dataclass
class PatchScore:
    """One screened window of a flattened render."""

    row_start: int
    col_start: int
    side_px: int
    um_per_px: float
    ink_mass: float
    local_contrast: float
    component_count: int
    letter_like_count: int
    provenance: str = "proxy-v1"

    @property
    def area_cm2(self) -> float:
        side_cm = self.side_px * self.um_per_px / 10_000.0
        return side_cm * side_cm

    @property
    def score(self) -> float:
        """Composite ranking score in [0, 1]-ish; higher = more letter-y.

        Components beyond the prize-required count are log-damped; mass
        and contrast act as confidence gates, not multipliers of noise.
        """
        import math  # noqa: PLC0415

        if self.letter_like_count <= 0:
            return 0.0
        count_term = math.log1p(self.letter_like_count) / math.log1p(PRIZE_LETTERS_REQUIRED * 4)
        gate = min(1.0, self.ink_mass / max(MIN_INK_MASS, 1e-9)) * min(1.0, self.local_contrast / max(MIN_LOCAL_CONTRAST, 1e-9))
        return round(count_term * gate, 6)

    def meets_bar(self) -> bool:
        """Proxy-only bar check — NEVER qualifies a candidate alone (C5 does)."""
        return (
            self.letter_like_count >= PRIZE_LETTERS_REQUIRED
            and self.area_cm2 <= PRIZE_AREA_CM2 + 1e-9
        )

    def as_dict(self) -> dict:
        return {
            "row_start": self.row_start,
            "col_start": self.col_start,
            "side_px": self.side_px,
            "um_per_px": self.um_per_px,
            "ink_mass": round(self.ink_mass, 6),
            "local_contrast": round(self.local_contrast, 6),
            "component_count": self.component_count,
            "letter_like_count": self.letter_like_count,
            "area_cm2": round(self.area_cm2, 6),
            "score": self.score,
            "provenance": self.provenance,
        }


def connected_components(binary):
    """8-connected labelling (numpy only; scipy-free for fleet portability).

    Returns (labels, n) with 0 = background. Iterative flood fill — fine
    for screening-sized windows, not for whole surfaces.
    """
    import numpy as np  # noqa: PLC0415

    binary = np.asarray(binary, dtype=bool)
    h, w = binary.shape
    labels = np.zeros((h, w), dtype=np.int32)
    n = 0
    stack: list[tuple[int, int]] = []
    for r0 in range(h):
        for c0 in range(w):
            if not binary[r0, c0] or labels[r0, c0]:
                continue
            n += 1
            labels[r0, c0] = n
            stack.append((r0, c0))
            while stack:
                r, c = stack.pop()
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        rr, cc = r + dr, c + dc
                        if 0 <= rr < h and 0 <= cc < w and binary[rr, cc] and not labels[rr, cc]:
                            labels[rr, cc] = n
                            stack.append((rr, cc))
    return labels, n


def _component_sizes(labels, n: int) -> list[int]:
    import numpy as np  # noqa: PLC0415

    if n == 0:
        return []
    counts = np.bincount(labels.ravel(), minlength=n + 1)
    return [int(c) for c in counts[1:]]


def score_patch(
    patch,
    um_per_px: float,
    min_size_px: int = DEFAULT_MIN_COMPONENT_SIZE_PX,
    max_size_px: int = DEFAULT_MAX_COMPONENT_SIZE_PX,
) -> PatchScore:
    """Score one flattened ink render window (proxy detector core).

    ``patch`` is a 2-D array in [0, 1] (ink-probability map or normalized
    grayscale render). Replace with a trained detector by passing a
    different callable to :func:`screen_render`.
    """
    import numpy as np  # noqa: PLC0415

    arr = np.asarray(patch, dtype=np.float64)
    if arr.ndim != 2 or arr.size == 0:
        raise ValueError("score_patch needs a non-empty 2-D window")
    contrast = float(arr.std())
    thr = max(0.5, float(arr.mean()) + 2.0 * contrast)  # ink = confidently bright
    ink = arr >= thr
    mass = float(ink.mean())
    labels, n = connected_components(ink)
    sizes = _component_sizes(labels, n)
    letter_like = sum(1 for s in sizes if min_size_px <= s <= max_size_px)
    return PatchScore(
        row_start=0,
        col_start=0,
        side_px=int(arr.shape[0]),
        um_per_px=um_per_px,
        ink_mass=mass,
        local_contrast=contrast,
        component_count=n,
        letter_like_count=letter_like,
    )


@dataclass
class ScreeningResult:
    volume: str
    window_side_px: int
    um_per_px: float
    scores: list[PatchScore] = field(default_factory=list)
    negative_control_silent: bool | None = None  # filled by C5; None = not audited

    def ranked(self, top: int | None = None) -> list[PatchScore]:
        ordered = sorted(self.scores, key=lambda s: s.score, reverse=True)
        return ordered[:top] if top else ordered

    def as_dict(self) -> dict:
        return {
            "volume": self.volume,
            "window_side_px": self.window_side_px,
            "um_per_px": self.um_per_px,
            "negative_control_silent": self.negative_control_silent,
            "candidates": [s.as_dict() for s in self.ranked()],
        }


def screen_render(
    render,
    um_per_px: float,
    volume: str,
    window_side_px: int = 256,
    stride_px: int | None = None,
    scorer: Callable[..., PatchScore] = score_patch,
) -> ScreeningResult:
    """Slide the scorer over a full flattened render → ranked windows.

    Windows are non-overlapping by default (stride = side); overlap via
    ``stride_px`` for denser needle-finding at extra compute.
    """
    import numpy as np  # noqa: PLC0415

    arr = np.asarray(render)
    if arr.ndim != 2:
        raise ValueError("screen_render needs a 2-D flattened render")
    stride = window_side_px if stride_px is None else stride_px
    if stride <= 0 or window_side_px <= 0:
        raise ValueError("window/stride must be positive")
    result = ScreeningResult(volume=volume, window_side_px=window_side_px, um_per_px=um_per_px)
    h, w = arr.shape
    for r0 in range(0, max(1, h - window_side_px + 1), stride):
        for c0 in range(0, max(1, w - window_side_px + 1), stride):
            win = arr[r0 : r0 + window_side_px, c0 : c0 + window_side_px]
            if win.shape[0] < window_side_px or win.shape[1] < window_side_px:
                continue  # no partial windows: area math must stay exact
            sc = scorer(win, um_per_px)
            result.scores.append(
                PatchScore(
                    row_start=r0,
                    col_start=c0,
                    side_px=sc.side_px,
                    um_per_px=sc.um_per_px,
                    ink_mass=sc.ink_mass,
                    local_contrast=sc.local_contrast,
                    component_count=sc.component_count,
                    letter_like_count=sc.letter_like_count,
                    provenance=sc.provenance,
                )
            )
    return result


def triage(result: ScreeningResult, top: int = 20) -> list[dict]:
    """Agent-card payload: the top windows worth a human/model look."""
    return [s.as_dict() for s in result.ranked(top)]
