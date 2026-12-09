"""C2 — VC3D ``tifxyz`` quad-mesh I/O and QA lint.

A ``tifxyz`` patch is a directory of ``x.tif`` / ``y.tif`` / ``z.tif``
float32 coordinate grids (cell (row, col) = one 3D vertex) plus an
optional ``mask.tif`` and a ``meta.json`` sidecar. This module reproduces
VC3D's loader validity semantics exactly (mirrored from the C++
``load_quad_from_tifxyz_impl`` in villa/volume-cartographer
``QuadSurface.cpp``, as independently re-verified by the community tool
``tifxyz-repair`` against the same source):

1. ``z <= 0`` → the loader rewrites the vertex to (-1, -1, -1);
2. ``mask.tif`` channel 0 below 255 invalidates the vertex (an integer
   multiple upscale is block-min'd, per the loader's ``invalidate()``);
3. ``x == -1`` is the sentinel ``QuadSurface::bbox()`` itself tests.

IEEE note: the C++ test is ``z <= 0``, and NaN comparisons are false, so
a NaN z is *not* invalidated by the loader — negating the same predicate
reproduces that; NaN vertices are a separate lint finding.

Why this exists here (plan C2/C5): the September-2026 class of prize-
relevant bugs is metadata drift — stale ``meta.json`` bboxes make
bbox-filtering tools (e.g. villa's z-range spiral-fit selection, villa
#1272) *silently drop valid patches*. Our pipeline treats every mesh we
touch with :func:`lint_patch` before it feeds screening, and
:func:`fix_bbox` recomputes the bbox over VC3D-valid vertices only.
The plan's hard rules — no train/predict overlap and ML image windows
≤ 0.5×0.5 mm — are checkable from the grid spacing and are enforced here
(:func:`check_window_size_mm`, :func:`check_no_overlap`).
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

COORD_FILES = ("x.tif", "y.tif", "z.tif")
INVALID_SENTINEL = -1.0
MASK_RETAIN_THRESHOLD = 255
# First Letters rule: ML image windows larger than 0.5 x 0.5 mm are
# strongly discouraged (prizes page, verified 2026-11-10 in research doc).
MAX_ML_WINDOW_MM = 0.5

TIFXYZ_VERSION = "0.1.0"


class TifxyzError(RuntimeError):
    pass


def _load_tif(path: Path):
    import tifffile  # noqa: PLC0415 — optional heavy import, tests inject

    return tifffile.imread(str(path))


def _write_tif(path: Path, array) -> None:
    import tifffile  # noqa: PLC0415

    tifffile.imwrite(str(path), array)


@dataclass
class TifxyzPatch:
    """A loaded tifxyz patch with VC3D-validity semantics."""

    path: Path
    x: Any  # numpy float32 grids; typed Any so tifffile/numpy stay soft imports
    y: Any
    z: Any
    meta: dict | None = None
    mask: Any | None = None
    meta_error: str | None = None

    @property
    def shape(self) -> tuple[int, int]:
        return (int(self.x.shape[0]), int(self.x.shape[1]))

    @property
    def valid(self):
        """Boolean validity under all three VC3D loader rules."""
        import numpy as np  # noqa: PLC0415

        if self.x.shape != self.y.shape or self.x.shape != self.z.shape:
            return np.zeros(self.x.shape, dtype=bool)
        with np.errstate(invalid="ignore"):
            valid = (self.x != INVALID_SENTINEL) & ~(self.z <= 0)
        mask = self._mask_valid()
        if mask is not None:
            valid = valid & mask
        return valid

    def _mask_valid(self):
        """Per-vertex mask validity, mirroring the loader's invalidate()."""

        if self.mask is None or self.x.size == 0:
            return None
        m = self.mask
        if m.ndim == 3:
            m = m[..., 0] if (m.shape[-1] <= 4 and m.shape[0] > 4) else m[0]
        if m.ndim != 2:
            return None
        h, w = self.x.shape
        mh, mw = m.shape
        if (mh, mw) != (h, w):
            if h == 0 or w == 0 or mh % h or mw % w:
                return None  # non-integer ratio: VC3D ignores the mask
            sy, sx = mh // h, mw // w
            m = m[: h * sy, : w * sx].reshape(h, sy, w, sx).min(axis=(1, 3))
        if m.shape != (h, w):
            return None
        return m >= MASK_RETAIN_THRESHOLD

    def compute_bbox(self) -> list[list[float]] | None:
        """True bbox over VC3D-valid vertices: [[minx,miny,minz],[max…]]."""
        import numpy as np  # noqa: PLC0415

        v = self.valid
        if not v.any():
            return None
        finite = np.isfinite(self.x) & np.isfinite(self.y) & np.isfinite(self.z)
        sel = v & finite
        if not sel.any():
            return None
        mins = [
            float(np.min(self.x[sel])),
            float(np.min(self.y[sel])),
            float(np.min(self.z[sel])),
        ]
        maxs = [
            float(np.max(self.x[sel])),
            float(np.max(self.y[sel])),
            float(np.max(self.z[sel])),
        ]
        return [mins, maxs]

    def grid_spacing(self) -> float | None:
        """Median spacing (µm in mesh units) between adjacent valid vertices.

        Uses the same estimator family as VC3D's ``calculateScaleFromGrid``
        (differences to the left/up neighbour over valid interior cells).
        """
        import numpy as np  # noqa: PLC0415

        v = self.valid
        diffs: list[float] = []
        x, y, z = self.x, self.y, self.z
        both_h = v[:, 1:] & v[:, :-1]
        if both_h.any():
            d = np.sqrt((x[:, 1:] - x[:, :-1]) ** 2 + (y[:, 1:] - y[:, :-1]) ** 2 + (z[:, 1:] - z[:, :-1]) ** 2)
            diffs.extend(d[both_h].tolist())
        both_v = v[1:, :] & v[:-1, :]
        if both_v.any():
            d = np.sqrt((x[1:, :] - x[:-1, :]) ** 2 + (y[1:, :] - y[:-1, :]) ** 2 + (z[1:, :] - z[:-1, :]) ** 2)
            diffs.extend(d[both_v].tolist())
        if not diffs:
            return None
        return float(np.median(diffs))


def is_tifxyz_dir(path: Path | str) -> bool:
    p = Path(path)
    return all((p / f).is_file() for f in COORD_FILES)


def find_patches(root: Path | str) -> list[Path]:
    """All tifxyz directories under ``root`` (root itself included)."""
    root = Path(root)
    out: list[Path] = []
    if is_tifxyz_dir(root):
        return [root]
    for dirpath in sorted(root.rglob("*")):
        if dirpath.is_dir() and is_tifxyz_dir(dirpath):
            out.append(dirpath)
    return sorted(out)


def load_patch(path: Path | str) -> TifxyzPatch:
    path = Path(path)
    if not is_tifxyz_dir(path):
        raise TifxyzError(f"not a tifxyz dir (need {', '.join(COORD_FILES)}): {path}")
    grids = [_load_tif(path / f) for f in COORD_FILES]
    mask = None
    mask_path = path / "mask.tif"
    if mask_path.is_file():
        mask = _load_tif(mask_path)
    meta = None
    meta_error = None
    meta_path = path / "meta.json"
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            meta_error = f"meta.json unreadable: {exc}"
    return TifxyzPatch(path=path, x=grids[0], y=grids[1], z=grids[2], meta=meta, mask=mask, meta_error=meta_error)


def save_patch(patch: TifxyzPatch, at: Path | str | None = None, recompute_bbox: bool = True) -> Path:
    """Write a patch in VC3D's canonical layout (atomic meta.json swap)."""
    dest = Path(at or patch.path)
    dest.mkdir(parents=True, exist_ok=True)
    _write_tif(dest / "x.tif", patch.x)
    _write_tif(dest / "y.tif", patch.y)
    _write_tif(dest / "z.tif", patch.z)
    if patch.mask is not None:
        _write_tif(dest / "mask.tif", patch.mask)
    meta = dict(patch.meta or {})
    if recompute_bbox:
        bbox = patch.compute_bbox()
        if bbox is not None:
            meta["bbox"] = bbox
        else:
            meta.pop("bbox", None)
    tmp = dest / "meta.json.tmp"
    tmp.write_text(json.dumps(meta, indent=4) + "\n", encoding="utf-8")
    tmp.replace(dest / "meta.json")
    return dest


@dataclass
class Finding:
    code: str
    severity: str  # "error" | "warning"
    message: str

    def as_dict(self) -> dict:
        return {"code": self.code, "severity": self.severity, "message": self.message}


@dataclass
class LintReport:
    path: str
    findings: list[Finding] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(f.severity == "error" for f in self.findings)

    def as_dict(self) -> dict:
        return {"path": self.path, "ok": self.ok, "findings": [f.as_dict() for f in self.findings]}


def lint_patch(patch: TifxyzPatch) -> LintReport:
    """QA the patch: shape agreement, sentinels, NaN/Inf, stale bbox, spacing."""
    import numpy as np  # noqa: PLC0415

    rep = LintReport(path=str(patch.path))
    if patch.meta_error:
        rep.findings.append(Finding("meta-error", "error", patch.meta_error))
    if patch.x.shape != patch.y.shape or patch.x.shape != patch.z.shape:
        rep.findings.append(
            Finding("grid-shape-mismatch", "error", f"shapes {patch.x.shape}/{patch.y.shape}/{patch.z.shape}")
        )
        return rep
    if not patch.valid.any():
        rep.findings.append(Finding("no-valid-vertices", "error", "every vertex invalid under VC3D semantics"))
    with np.errstate(invalid="ignore"):
        bad = ~(np.isfinite(patch.x) & np.isfinite(patch.y) & np.isfinite(patch.z))
    bad_valid = int(np.count_nonzero(bad & patch.valid))
    if bad_valid:
        rep.findings.append(Finding("nan-vertices", "error", f"{bad_valid} valid-flagged vertices carry NaN/Inf"))
    # partial-sentinel: loader keeps the vertex (x != -1, z > 0) but a
    # coordinate still sits at the -1 sentinel — geometry is corrupt.
    partial = patch.valid & ((patch.y == INVALID_SENTINEL) | (patch.z == INVALID_SENTINEL))
    if int(np.count_nonzero(partial)):
        rep.findings.append(
            Finding("partial-sentinel", "warning", f"{int(np.count_nonzero(partial))} kept vertices have y/z == -1")
        )
    if patch.meta is not None and "bbox" in patch.meta:
        true_bbox = patch.compute_bbox()
        stored = patch.meta["bbox"]
        if true_bbox is None:
            rep.findings.append(Finding("bbox-without-valid-vertices", "error", "bbox present but no valid vertices"))
        elif not _bbox_close(stored, true_bbox):
            rep.findings.append(
                Finding(
                    "stale-bbox",
                    "error",
                    f"meta bbox {stored!r} != recomputed {true_bbox!r} (bbox filters will silently drop this patch)",
                )
            )
    spacing = patch.grid_spacing()
    if spacing is not None and (spacing <= 0 or math.isnan(spacing)):
        rep.findings.append(Finding("bad-spacing", "error", f"grid spacing {spacing}"))
    return rep


def _bbox_close(stored, true_bbox, tol: float = 1e-3) -> bool:
    try:
        s = [[float(c) for c in corner] for corner in stored]
    except (TypeError, ValueError):
        return False
    if len(s) != 2 or any(len(c) != 3 for c in s):
        return False
    scale = max(1.0, max(abs(v) for c in true_bbox for v in c))
    return all(abs(a - b) <= tol * scale for row_a, row_b in zip(s, true_bbox, strict=True) for a, b in zip(row_a, row_b, strict=True))


def fix_bbox(patch: TifxyzPatch, *, dry_run: bool = False) -> bool:
    """Rewrite meta.json bbox to the recomputed truth. Return True if changed."""
    bbox = patch.compute_bbox()
    if patch.meta is None:
        patch.meta = {}
    if (patch.meta or {}).get("bbox") == bbox:
        return False
    if not dry_run:
        save_patch(
            TifxyzPatch(path=patch.path, x=patch.x, y=patch.y, z=patch.z, meta={**(patch.meta or {}), "bbox": bbox}, mask=patch.mask),
            recompute_bbox=False,
        )
        patch.meta["bbox"] = bbox
    return True


# --- Prize-rules gates (plan §3 cross-cutting constraints) --------------

def check_window_size_mm(window_px: int | float, spacing_um: float | None) -> Finding | None:
    """First Letters rule: ML image windows ≤ 0.5 mm side. None = compliant."""
    if spacing_um is None:
        return Finding("unknown-spacing", "warning", "cannot verify ≤0.5 mm ML window without grid spacing")
    side_mm = window_px * spacing_um / 1000.0
    if side_mm > MAX_ML_WINDOW_MM + 1e-9:
        return Finding("window-too-large", "error", f"ML window {window_px}px ≈ {side_mm:.3f} mm > {MAX_ML_WINDOW_MM} mm")
    return None


def check_no_overlap(
    train_regions: Iterable[tuple[int, int]],
    predict_regions: Iterable[tuple[int, int]],
    epsilon: float = 0.0,
) -> Finding | None:
    """Hard both-prizes rule: predicted regions must not touch training regions.

    Regions are (row_start, row_end) spans over the patch grid; overlap is
    checked on the 1-D axis the screening loop batches over (rows of the
    flattened render), conservative by ``epsilon`` cells of slack.
    """
    for plo, phi in predict_regions:
        for tlo, thi in train_regions:
            if plo < thi + epsilon and tlo < phi + epsilon:
                return Finding(
                    "train-predict-overlap",
                    "error",
                    f"predict rows [{plo},{phi}) overlap train rows [{tlo},{thi}) — hard ruleset violation",
                )
    return None
