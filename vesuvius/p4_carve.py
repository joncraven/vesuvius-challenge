"""P4 — machine-enforced gate over the 2027 reserved-z carve.

Single source of truth: ``vesuvius/_data/p4_reserved_carve.json`` (built by
card t_44a602ca from the live scrollprize.org/prizes page plus per-volume
level-0 S3 ``.zarray`` extents). This module is the *only* thing a trainer
or window sampler needs to reject every training window that intersects a
reserved region.

Contract (verbatim from the carve JSON ``trainer_contract``): a window
``[z_lo, z_hi]`` (inclusive voxel indices at level 0) for scroll ``S`` is
FORBIDDEN when ``S`` maps to one of the 13 Grand Prize volumes (same
physical region at any resolution) and ``z_hi >= carve_z_threshold``.
Equivalently ``clip_z_hi(S, z_hi) = min(z_hi, threshold - 1)``.

stdlib-only so every fleet box (and every offline test) can enforce it.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

_DATA = Path(__file__).resolve().parent / "_data" / "p4_reserved_carve.json"


class ReservedWindowError(ValueError):
    """Raised when a training window intersects a reserved region."""


@dataclass(frozen=True)
class GpVolume:
    """One 2027 Grand Prize volume with its reserved-z carve."""

    scroll: str
    volume_id: str
    scan: str
    voxel_um: float
    z_total_slices: int
    carve_z_threshold: int

    @property
    def scroll_number(self) -> str:
        """Bare scroll number used in dataset/segment naming ('PHerc0826' -> '0826')."""
        return self.scroll.removeprefix("PHerc")


def load_carve(path: Path | str | None = None) -> dict:
    """Load the carve JSON (default: the repo-pinned copy)."""
    p = Path(path) if path is not None else _DATA
    return json.loads(p.read_text(encoding="utf-8"))


class CarveGate:
    """Rejects training windows that touch any reserved eval region.

    Windows are level-0 voxel-index ranges [z_lo, z_hi] inclusive, the same
    convention the carve JSON and the trainer contract use.
    """

    def __init__(self, carve: dict | None = None, path: Path | str | None = None):
        data = carve if carve is not None else load_carve(path)
        self._by_number: dict[str, GpVolume] = {}
        self._by_scroll: dict[str, GpVolume] = {}
        for v in data["volumes"]:
            gp = GpVolume(
                scroll=v["scroll"],
                volume_id=v["volume_id"],
                scan=v["scan"],
                voxel_um=float(v["voxel_um"]),
                z_total_slices=int(v["z_total_slices"]),
                carve_z_threshold=int(v["carve_z_threshold"]),
            )
            self._by_number[gp.scroll_number] = gp
            self._by_scroll[gp.scroll] = gp
        self._contract = data.get("trainer_contract", {})

    # -- lookup ----------------------------------------------------------

    def gp_volume(self, scroll: str) -> GpVolume | None:
        """The GP volume for a scroll name/number, or None if not Grand Prize."""
        key = scroll.strip()
        if key.startswith("PHerc"):
            return self._by_scroll.get(key)
        return self._by_number.get(key.zfill(4))

    @property
    def gp_scrolls(self) -> frozenset[str]:
        return frozenset(self._by_number)

    def threshold_for(self, scroll: str, z_total_slices: int | None = None) -> int | None:
        """Carve threshold for a GP scroll.

        With ``z_total_slices`` given, recompute ``floor(2*Z/3)`` for THAT
        scan's extent — the contract's same-physical-region rule: other
        resolutions of a GP region carve at the highest third of their own
        z range. Without it, return the pinned level-0 threshold.
        """
        gp = self.gp_volume(scroll)
        if gp is None:
            return None
        if z_total_slices is not None:
            return math.floor(2 * int(z_total_slices) / 3)
        return gp.carve_z_threshold

    # -- decision --------------------------------------------------------

    def window_allowed(self, scroll: str, z_lo: int, z_hi: int,
                       z_total_slices: int | None = None) -> bool:
        """True when window [z_lo, z_hi] may be trained on."""
        thr = self.threshold_for(scroll, z_total_slices)
        if thr is None:  # not a Grand Prize volume: no carve
            return True
        if int(z_lo) > int(z_hi):
            raise ValueError(f"empty window [{z_lo}, {z_hi}]")
        return int(z_hi) < thr  # half-open reserved [thr, Z): hi >= thr intersects

    def assert_window_allowed(self, scroll: str, z_lo: int, z_hi: int,
                              z_total_slices: int | None = None) -> None:
        """Raise :class:`ReservedWindowError` on a reserved-intersecting window."""
        if not self.window_allowed(scroll, z_lo, z_hi, z_total_slices):
            thr = self.threshold_for(scroll, z_total_slices)
            raise ReservedWindowError(
                f"window z=[{z_lo}, {z_hi}] on GP scroll {scroll} intersects "
                f"the reserved region [{thr}, Z) — no training data allowed"
            )

    def clip_z_hi(self, scroll: str, z_hi: int,
                  z_total_slices: int | None = None) -> int:
        """Clip a window's z_hi below the carve (min(z_hi, thr-1)); non-GP passes through."""
        thr = self.threshold_for(scroll, z_total_slices)
        if thr is None:
            return int(z_hi)
        return min(int(z_hi), thr - 1)

    def filter_windows(self, windows):
        """Split (scroll, z_lo, z_hi) windows into (allowed, rejected).

        Rejected entries come back as ``(window, carve_z_threshold)`` pairs
        so callers can log why.
        """
        allowed, rejected = [], []
        for scroll, z_lo, z_hi in windows:
            if self.window_allowed(scroll, z_lo, z_hi):
                allowed.append((scroll, z_lo, z_hi))
            else:
                rejected.append(((scroll, z_lo, z_hi), self.threshold_for(scroll)))
        return allowed, rejected
