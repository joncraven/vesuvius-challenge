"""P2b live — the real nightly screening night over the open-data bucket.

``vesuvius.nightly`` locks the *contract* of the loop (statuses, streak,
state file, C5 composition) with synthetic offline nights. This module is
the live body: one night that a judge can re-run with nothing but network

  1. seeds     — level-5 surface ∩ CT hunt (:mod:`vesuvius.seedhunt`),
                 every committed patch footprint excluded, hard byte budget;
  2. C3        — the proven VC3D chain as subprocesses: ``vc_grow_seg_from_seed``
                 → largest-valid-rect crop → ``flatboi`` flatten (OMP_NUM_THREADS=1)
                 → ``vc_render_tifxyz`` (28 slices @ volume µm) → released
                 ink_9um hybrid via ``vesuvius.ink_detection.inference.infer``
                 (MPS, --direction both)  [skill: vesuvius-c3-pipeline-macos];
  3. C4        — TWO detectors over the same windows, both recorded:
                 the proxy (:func:`vesuvius.screening.score_patch`) on the
                 ink render, and the P2a trained consensus panel
                 (``cnn_tile_ens_v1``) over real CT depth tiles streamed
                 as L0 range reads from under the flattened grid;
  4. C5        — negative-control audit (no-ink windows from this volume)
                 + per-candidate composite gate (:mod:`vesuvius.validation`);
  5. record    — one :class:`vesuvius.nightly.NightlyRun` appended to the
                 nightly state file: streak is the 14-night exit metric.

Rescan nights (``--mode rescan``) skip 1–2 and re-screen committed renders
with the trained panel — this is how the FL2 volume (PHerc0483B) runs every
night while the Owner AXIS/SWITCH ask (t_aab0d4a1) forbids new hunts there.

The module never raises out of ``main``: a broken night is a FAILED record,
the streak reset, and an exit code — the loop must keep a paper trail.

CLI (what cron runs):

    python vesuvius/nightly_live.py --volume PHerc0826 --mode hunt \
        --state docs/vesuvius/kits/2027-01/nightly_state.json \
        --out-dir /Volumes/RAID10/runs/vesuvius/p2b
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from vesuvius.detector import ProxyDetector           # noqa: E402
from vesuvius.nightly import (                        # noqa: E402
    FAILED, NO_PASS, PASS, NightlyRun, append_night,
)
from vesuvius.screening import screen_render, triage  # noqa: E402
from vesuvius.seedhunt import hunt                    # noqa: E402
from vesuvius.streaming import (                      # noqa: E402
    HttpRangeReader, ZarrV2Array, S3StreamError,
)
from vesuvius.tifxyz import load_patch                # noqa: E402
from vesuvius.validation import (                     # noqa: E402
    heldout_split, negative_control_audit, validate_candidate,
)

NIGHTLY_LIVE_VERSION = "0.1.0"

BUCKET = "https://vesuvius-challenge-open-data.s3.amazonaws.com"
VC3D_BIN = Path.home() / "tools/vc3d-villa/VC3D.app/Contents/MacOS"
INK_PYTHON = Path.home() / "tools/villa/vesuvius/.venv/bin/python"
VILLA_VESUVIUS = Path.home() / "tools/villa/vesuvius"  # cwd for -m vesuvius.ink_detection
INK_WEIGHTS = Path.home() / "checkpoints/ink_9um/hybrid_3d2d-seed42/step-075000.pth"
ENS_CHECKPOINT = REPO_ROOT / "checkpoints/c4_cnn_tile_ens_v1.json"
FL2_DATA = Path("/Volumes/RAID10/Projects/latin-audiobooks/vesuvius/_data/fl2")

# Committed grown-patch footprints at level-5 (z,y,x) to exclude from new
# hunts — never re-screen ground already documented as negative.
FOOTPRINTS = {
    "PHerc0483B": {"cells": [[32, 115, 113]] + [  # p01..p06 (recon + fanout)
        [33, 148, 87], [34, 125, 154], [302, 152, 53], [34, 83, 151], [32, 132, 244],
    ], "radius": 42.0},
    "PHerc0826": {"cells": [[5, 240, 92]], "radius": 42.0},  # p01 (p0-c3-report)
}

TARGETS = {
    "PHerc0483B": {
        "volume_prefix": "PHerc0483B/volumes/20251124083638-8.640um-1.2m-116keV-masked.zarr",
        "surface_prefix": "PHerc0483B/representations/predictions/surfaces/20251124083638-surface-20260413222639-surface-m7-L0-th0.2.zarr",
        "um_per_px": 8.64,
        "new_hunts_allowed": False,  # Owner AXIS/SWITCH open on t_aab0d4a1
        "committed_patches": [f"pherc0483b-p0{i}" for i in range(1, 7)],
    },
    "PHerc0826": {
        "volume_prefix": "PHerc0826/volumes/20250821151701-9.362um-1.2m-113keV-masked.zarr",
        "surface_prefix": "PHerc0826/representations/predictions/surfaces/20250821151701-surface-20260413222639-surface-m7-L0-th0.2.zarr",
        "um_per_px": 9.362,
        "new_hunts_allowed": True,
        "committed_patches": ["pherc0826-p01"],
    },
}

MISS = object()  # sentinel: absent chunk == fill 0 (seedhunt rule)
ESCALTATION_BAR = 0.80   # proxy score above which a window is vision/C5 fodder
TILE = 128               # trained-panel input side (px = volume voxels @ L0)
MAX_TILES_PER_PATCH = 12
NIGHT_BYTE_BUDGET = 2_500_000_000   # L0 chunks are uncompressed: budget is GB-scale
PATCH_BYTE_BUDGET = 900_000_000


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _run(cmd: list[str], note: str, timeout: int = 5400, cwd: Path | None = None,
         env: dict | None = None) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          cwd=str(cwd) if cwd else None, env=env)
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "")[-1200:]
        raise RuntimeError(f"{note} failed rc={proc.returncode}: {tail}")
    return proc


# ---------------------------------------------------------------------------
# C3 chain (proven command shapes; skill vesuvius-c3-pipeline-macos)
# ---------------------------------------------------------------------------

def grow_patch(volume_url: str, seed_xyz: list[int], workdir: Path, tag: str) -> Path:
    out = workdir / tag
    out.mkdir(parents=True, exist_ok=True)
    # --params takes a FILE path (the binary tries to open its argument),
    # not inline JSON: an empty {} file = default growth parameters.
    params_file = out / "params.json"
    params_file.write_text("{}\n", encoding="utf-8")
    _run([str(VC3D_BIN / "vc_grow_seg_from_seed"), "--volume", volume_url,
          "--params", str(params_file), "--seed", str(seed_xyz[0]), str(seed_xyz[1]),
          str(seed_xyz[2]), "--rng-seed", "42", "--target-dir", str(out)],
         f"grow {tag}")
    grown = sorted(out.rglob("auto_grown_*"))
    grown = [g for g in grown if (g / "x.tif").is_file()]
    if not grown:
        raise RuntimeError(f"grow {tag}: no auto_grown_* output")
    return max(grown, key=lambda g: (g / "x.tif").stat().st_size)


def largest_valid_crop(grown: Path, workdir: Path, tag: str) -> Path:
    p = load_patch(grown)
    valid = p.valid
    best = None
    rows = valid.any(axis=1)
    cols = valid.any(axis=0)
    # exhaustive scan of axis-aligned rects on the validity mask
    h, w = valid.shape
    rs = np.arange(h + 1)
    for r0 in range(h):
        if not rows[r0]:
            continue
        acc = np.ones(w, dtype=bool)   # running AND of rows r0..r1
        for r1 in range(r0, h):
            acc &= valid[r1]
            run = _longest_run(acc)
            area = (r1 - r0 + 1) * run[1]
            if best is None or area > best[0]:
                best = (area, r0, r1, run[0], run[1])
    if best is None or best[0] < 20:
        raise RuntimeError(f"crop {tag}: no usable valid rectangle")
    _, r0, r1, c0, cwidth = best
    c1 = c0 + cwidth - 1  # run[1] is the run LENGTH, not the end column
    out = workdir / f"{tag}-crop.tifxyz"
    out.mkdir(parents=True, exist_ok=True)
    import tifffile  # noqa: PLC0415
    for name in ("x.tif", "y.tif", "z.tif", "mask.tif"):
        src = grown / name
        if src.is_file():
            arr = tifffile.imread(src)
            tifffile.imwrite(out / name, arr[r0:r1 + 1, c0:c1 + 1])
    meta = json.loads((grown / "meta.json").read_text()) if (grown / "meta.json").is_file() else {}
    return _fix_meta(out, meta)


def _longest_run(mask):
    best_len, best_start = 0, 0
    cur_start = None
    for i, v in enumerate(list(mask)):
        if v and cur_start is None:
            cur_start = i
        elif not v and cur_start is not None:
            if i - cur_start > best_len:
                best_len, best_start = i - cur_start, cur_start
            cur_start = None
    if cur_start is not None and len(mask) - cur_start > best_len:
        best_len, best_start = len(mask) - cur_start, cur_start
    return best_start, best_len


def _fix_meta(crop_dir: Path, meta: dict) -> Path:
    """Rewrite meta.json so bbox matches the cropped grid (VC3D-valid verts)."""
    from vesuvius.tifxyz import load_patch, lint_patch, fix_bbox  # noqa: PLC0415
    p = load_patch(crop_dir)
    fix_bbox(p)
    meta_path = crop_dir / "meta.json"
    # fix_bbox writes a bbox-only meta.json; the grown patch's meta carries
    # scale/seed/target_volume that flatboi and the render step require.
    # Merge grown meta FIRST, crop-time meta (bbox truth) LAST.
    on_disk = json.loads(meta_path.read_text()) if meta_path.is_file() else {}
    m = {**meta, **on_disk}
    m["bbox"] = p.compute_bbox()
    meta_path.write_text(json.dumps(m, indent=2))
    lint = lint_patch(p)
    if not lint.ok:
        raise RuntimeError(f"crop {crop_dir.name}: lint failed {[f.message for f in lint.findings]}")
    return crop_dir


def flatten_patch(crop: Path, workdir: Path, tag: str) -> Path:
    out = workdir / f"{tag}-flatten.tifxyz"
    env = dict(os.environ, OMP_NUM_THREADS="1")  # OpenBLAS race -> negative-diagonal
    # flatboi refuses a pre-existing output: a same-date re-run (manual retry
    # after a plumbing fix) must not inherit stale stages — determinism comes
    # from the fixed rng seed, so rebuild from scratch instead of resuming.
    import shutil  # noqa: PLC0415
    if out.exists():
        shutil.rmtree(out)
    # proven usage: flatboi <tifxyz-dir> --output=<dir> [iters] — the input
    # directory is the FIRST positional; the iteration count comes after the
    # options (the other order parses "200" as the surface and errors
    # "iters must be > 0").
    _run([str(VC3D_BIN / "flatboi"), str(crop), "--output=" + str(out),
          "200"], f"flatten {tag}", timeout=3600, env=env)
    # flatboi may nest output; find the tifxyz dir
    cands = [out] + [d for d in out.rglob("*") if d.is_dir() and (d / "x.tif").is_file()] \
        if out.exists() else []
    for c in cands:
        if (c / "x.tif").is_file():
            return c
    raise RuntimeError(f"flatten {tag}: no tifxyz output at {out}")


def render_patch(volume_url: str, flatten: Path, workdir: Path, tag: str,
                 um_per_px: float) -> Path:
    zarr = workdir / f"{tag}-surface.zarr"
    _run([str(VC3D_BIN / "vc_render_tifxyz"), "--volume", volume_url,
          "--segmentation", str(flatten), "--zarr-output", str(zarr),
          "--scale", "1", "--group-idx", "0", "--num-slices", "28",
          "--voxel-size", str(um_per_px), "--voxel-unit", "micrometer",
          "--flip-normals"], f"render {tag}", timeout=5400)
    return zarr


def ink_render(zarr: Path, workdir: Path, tag: str) -> dict:
    """Run the released ink_9um model (villa venv, MPS); return dir of TIFFs."""
    if not INK_WEIGHTS.is_file():
        raise RuntimeError(f"ink weights missing: {INK_WEIGHTS} (hf download required)")
    out = workdir / f"{tag}-ink"
    out.mkdir(parents=True, exist_ok=True)
    _run([str(INK_PYTHON), "-m", "vesuvius.ink_detection.inference.infer",
          str(zarr), str(INK_WEIGHTS), str(out / "ink.tif"),
          "--device", "mps", "--batch-size", "8", "--overlap", "0.5",
          "--blend-mode", "hann", "--direction", "both"], f"ink {tag}",
         timeout=7200, cwd=VILLA_VESUVIUS)
    found = sorted(out.glob("*.tif")) + sorted(out.glob("*.tiff"))
    dirs = [d for d in out.rglob("*") if d.is_dir() and any(d.glob("*.tif*"))]
    for d in dirs:
        found += sorted(d.glob("*.tif*"))
    fwd = [f for f in found if "forward" in f.name or ("reverse" not in f.name and f in found[:1])]
    rev = [f for f in found if "reverse" in f.name]
    if not rev and len(found) >= 2:
        rev = [found[-1]]
    if not found:
        raise RuntimeError(f"ink {tag}: no TIFF output in {out}")
    return {"dir": out, "forward": (fwd or found)[0], "reverse": (rev or found)[0]}


# ---------------------------------------------------------------------------
# C4 trained panel over live CT tiles (L0 range reads under the flatten grid)
# ---------------------------------------------------------------------------

class CtTileSampler:
    """Stream CT (128,128,16) uint8 tiles from volume L0 under a flatten grid.

    Render pixel (r,c) maps to flatten-grid position (r*sy, c*sx); the grid
    stores volume coordinates x/y/z (voxels). Depth plane d samples along the
    local surface normal (tangent cross product) at ±(d - (D-1)/2)*step — the
    same normal-direction discipline as vc_render_tifxyz's 28 slices, with the
    central 16 planes taken for the model. Each tile fetches only the L0
    chunks its sample cloud needs (hard byte budget, G6 range-read discipline).
    """

    def __init__(self, reader, volume_prefix: str, flatten_patch_obj,
                 render_shape: tuple[int, int], max_bytes: int):
        self.reader = reader
        self.l0 = ZarrV2Array.open(reader, volume_prefix.rstrip("/") + "/0")
        self.p = flatten_patch_obj
        sy = render_shape[0] / self.p.shape[0]
        sx = render_shape[1] / self.p.shape[1]
        self.sy, self.sx = sy, sx
        self.bytes_fetched = 0
        self.max_bytes = max_bytes
        self._cache: dict[tuple, object] = {}   # decoded chunks, LRU-ish cap

    def _chunk(self, idx: tuple) -> object:
        """Decoded L0 chunk with cross-plane reuse (planes share >95 % of chunks)."""
        hit = self._cache.get(idx, MISS)
        if hit is not MISS:
            return hit
        try:
            b = self.l0.get_chunk_raw(idx)
        except S3StreamError:
            self._cache[idx] = None  # sparse store: absent chunk == fill 0
            return None
        self.bytes_fetched += len(b)
        from numcodecs import get_codec  # noqa: PLC0415
        comp = self.l0.compressor
        arr = get_codec(comp).decode(b) if comp else np.frombuffer(b, dtype=np.uint8)
        arr = np.asarray(arr).reshape(self.l0.chunks)
        if len(self._cache) >= 128:
            self._cache.pop(next(iter(self._cache)))
        self._cache[idx] = arr
        return arr

    def _grid_interp(self, fr: np.ndarray, fc: np.ndarray) -> np.ndarray:
        """Bilinear x/y/z at fractional grid coords -> (…, 3) volume voxels."""
        gh, gw = self.p.shape
        fr = np.clip(fr, 0, gh - 1.0001)
        fc = np.clip(fc, 0, gw - 1.0001)
        r0 = fr.astype(int)
        c0 = fc.astype(int)
        wr = fr - r0
        wc = fc - c0
        out = np.zeros(fr.shape + (3,), dtype=np.float64)
        for i, arr in enumerate((self.p.x, self.p.y, self.p.z)):
            out[..., i] = ((arr[r0, c0] * (1 - wr) * (1 - wc)
                            + arr[r0 + 1, c0] * wr * (1 - wc)
                            + arr[r0, c0 + 1] * (1 - wr) * wc
                            + arr[r0 + 1, c0 + 1] * wr * wc))
        return out

    def _normals(self, fr: np.ndarray, fc: np.ndarray) -> np.ndarray:
        pts = self._grid_interp(fr, fc)
        e_r = self._grid_interp(fr + 1, fc) - pts
        e_c = self._grid_interp(fr, fc + 1) - pts
        n = np.cross(e_r, e_c)
        nrm = np.linalg.norm(n, axis=-1, keepdims=True)
        return n / np.maximum(nrm, 1e-9)

    def fully_valid(self, r0: int, c0: int, planes: int = 16, step: float = 1.0) -> bool:
        """True when the tile footprint + normal excursion stay inside L0.

        Rejects windows whose flatten-grid footprint touches invalid vertices
        (the -1 sentinel) or whose ±plane/2 normal excursion leaves the volume
        — both otherwise turn the sample bbox into thousands of chunks.
        """
        shape = self.l0.shape
        g0r = int(np.floor(r0 / self.sy)); g1r = int(np.ceil((r0 + TILE) / self.sy)) + 1
        g0c = int(np.floor(c0 / self.sx)); g1c = int(np.ceil((c0 + TILE) / self.sx)) + 1
        g0r, g0c = max(0, g0r), max(0, g0c)
        g1r, g1c = min(self.p.shape[0], g1r), min(self.p.shape[1], g1c)
        if not bool(self.p.valid[g0r:g1r, g0c:g1c].all()):
            return False
        pts = self.p
        xs = pts.x[g0r:g1r, g0c:g1c]
        ys = pts.y[g0r:g1r, g0c:g1c]
        zs = pts.z[g0r:g1r, g0c:g1c]
        pad = planes * step  # generous: normal excursion + trilinear margin
        return (xs.min() - pad >= 0 and xs.max() + pad < shape[2]
                and ys.min() - pad >= 0 and ys.max() + pad < shape[1]
                and zs.min() - pad >= 0 and zs.max() + pad < shape[0])

    def _sample(self, pts: np.ndarray) -> np.ndarray:
        """Trilinear sample of L0 (z,y,x) at float volume coords pts(…,3)=x,y,z."""
        shape = self.l0.shape  # (z, y, x)
        x0, y0, z0 = (np.floor(pts[..., 0]).astype(int), np.floor(pts[..., 1]).astype(int),
                      np.floor(pts[..., 2]).astype(int))
        # fetch region chunks over the bounding box (small margin)
        mx0, mx1 = max(0, x0.min() - 1), min(shape[2] - 1, x0.max() + 1)
        my0, my1 = max(0, y0.min() - 1), min(shape[1] - 1, y0.max() + 1)
        mz0, mz1 = max(0, z0.min() - 1), min(shape[0] - 1, z0.max() + 1)
        region = [(mz0, mz1 + 1), (my0, my1 + 1), (mx0, mx1 + 1)]
        chunks = self.l0.get_region_chunk_plan(region)
        cz, cy, cx = self.l0.chunks
        uncached = sum(1 for idx in chunks if idx not in self._cache)
        est = uncached * cz * cy * cx  # stored chunks are uncompressed 2 MB
        if self.bytes_fetched + est > self.max_bytes:
            raise RuntimeError(f"night byte budget exceeded ({self.bytes_fetched} + {est} > {self.max_bytes})")
        out = np.zeros(pts.shape[:2], dtype=np.uint8)
        # assemble the bbox block once (chunked -> dense); half-open extents
        bz0, bz1 = mz0, mz1 + 1
        by0, by1 = my0, my1 + 1
        bx0, bx1 = mx0, mx1 + 1
        block = np.zeros((bz1 - bz0, by1 - by0, bx1 - bx0), dtype=np.uint8)
        for idx in chunks:
            arr = self._chunk(idx)
            if arr is None:
                continue  # absent chunk: block stays zero
            zc, yc, xc = idx
            # chunk covers [start, start+chunk); clip to the block's window
            zs0, zs1 = zc * cz, zc * cz + cz
            ys0, ys1 = yc * cy, yc * cy + cy
            xs0, xs1 = xc * cx, xc * cx + cx
            zi0, zi1 = max(zs0, bz0), min(zs1, bz1)
            yi0, yi1 = max(ys0, by0), min(ys1, by1)
            xi0, xi1 = max(xs0, bx0), min(xs1, bx1)
            if zi1 <= zi0 or yi1 <= yi0 or xi1 <= xi0:
                continue
            block[zi0 - bz0:zi1 - bz0, yi0 - by0:yi1 - by0, xi0 - bx0:xi1 - bx0] = \
                arr[zi0 - zs0:zi1 - zs0, yi0 - ys0:yi1 - ys0, xi0 - xs0:xi1 - xs0]
        # trilinear weights
        fx = pts[..., 0] - x0
        fy = pts[..., 1] - y0
        fz = pts[..., 2] - z0
        bx = x0 - mx0
        by = y0 - my0
        bz = z0 - mz0
        H, W = out.shape
        ii, jj = np.mgrid[0:H, 0:W]

        def at(dx, dy, dz):
            return block[np.clip(bz[ii, jj] + dz, 0, block.shape[0] - 1),
                         np.clip(by[ii, jj] + dy, 0, block.shape[1] - 1),
                         np.clip(bx[ii, jj] + dx, 0, block.shape[2] - 1)]

        c000, c100, c010, c110 = at(0, 0, 0), at(1, 0, 0), at(0, 0, 1), at(1, 0, 1)
        c001, c101, c011, c111 = at(0, 1, 0), at(1, 1, 0), at(0, 1, 1), at(1, 1, 1)
        w = fx * fy * fz
        v = (c000 * (1 - fx) * (1 - fy) * (1 - fz)
             + c100 * fx * (1 - fy) * (1 - fz)
             + c010 * (1 - fx) * fy * (1 - fz)
             + c110 * fx * fy * (1 - fz)
             + c001 * (1 - fx) * (1 - fy) * fz
             + c101 * fx * (1 - fy) * fz
             + c011 * (1 - fx) * fy * fz
             + c111 * fx * fy * fz)
        return np.rint(v).astype(np.uint8)

    def tile(self, r0: int, c0: int, planes: int = 16, step: float = 1.0) -> np.ndarray:
        """(planes, TILE, TILE) uint8 CT under render window (r0,c0)."""
        rr = r0 + np.arange(TILE, dtype=np.float64)
        cc = c0 + np.arange(TILE, dtype=np.float64)
        fc, fr = np.meshgrid(cc / self.sx, rr / self.sy)  # grid coords (row-major)
        nrm = self._normals(fr, fc)
        base = self._grid_interp(fr, fc)
        d0 = (planes - 1) / 2.0
        stack = np.zeros((planes, TILE, TILE), dtype=np.uint8)
        for d in range(planes):
            pts = base + nrm * ((d - d0) * step)
            pts = np.stack([pts[..., 0], pts[..., 1], pts[..., 2]], axis=-1)
            stack[d] = self._sample(pts)
        return stack


def load_ensemble():
    """Rebuild the P2a panel; import-light until torch is actually needed."""
    import torch  # noqa: F401, PLC0415
    params = json.loads(ENS_CHECKPOINT.read_text())["params"]
    from vesuvius.c4_model import load_tile_ensemble  # noqa: PLC0415
    return load_tile_ensemble(params, base_dir=ENS_CHECKPOINT.parent), params


def ensemble_scan(sampler: CtTileSampler, windows: list[tuple[int, int]],
                  theta: float, agg) -> list[dict]:
    """p>=theta decisions for a set of (r0,c0) CT tiles."""
    import torch  # noqa: PLC0415
    from vesuvius.c4_model import derive_channels, ens_tile_probs  # noqa: PLC0415
    nets, params = load_ensemble()
    out = []
    for (r0, c0) in windows:
        t = sampler.tile(r0, c0, planes=16)
        xd = derive_channels(t[None], persistence=bool(params.get("persistence", True)))
        p = float(ens_tile_probs(nets, xd.astype(np.float32), agg=agg)[0])
        out.append({"row_start": r0, "col_start": c0, "tile_p": round(p, 5),
                    "theta": theta, "fire": bool(p >= theta)})
    return out


# ---------------------------------------------------------------------------
# the night
# ---------------------------------------------------------------------------

def screen_ink_map(ink_path: Path, volume: str, um_per_px: float) -> dict:
    import tifffile  # noqa: PLC0415
    arr = tifffile.imread(ink_path).astype(np.float64)
    if arr.ndim == 3:
        arr = arr.max(axis=0)
    if arr.max() > 1.5:
        arr = arr / 255.0
    det = ProxyDetector()
    res = screen_render(arr, um_per_px=um_per_px, volume=volume,
                        window_side_px=256, stride_px=128,
                        scorer=lambda w, upp: det.score(w, upp))
    return {"arr": arr, "top": triage(res, top=10), "n_windows": len(res.scores)}


def pick_escalation_windows(arr: np.ndarray, top: list[dict]) -> list[tuple[int, int]]:
    """Tile windows worth the trained panel: proxy hits + ink-mass leaders."""
    w = []
    for t in top:
        if t["score"] >= ESCALTATION_BAR or t["letter_like_count"] >= 6:
            w.append((t["row_start"], t["col_start"]))
    # ink-mass leaders: coarse block sums of the ink map
    H, W = arr.shape
    bs = TILE
    blocks = [(arr[i:i + bs, j:j + bs].mean(), i, j)
              for i in range(0, max(1, H - bs), bs) for j in range(0, max(1, W - bs), bs)]
    blocks.sort(reverse=True)
    for m, i, j in blocks[:6]:
        if (i, j) not in w:
            w.append((i, j))
    return w[:MAX_TILES_PER_PATCH]


def pick_control_windows(arr: np.ndarray, ink_max: float = 0.02, n: int = 8) -> list[tuple[int, int]]:
    """Positions of inkless 128-blocks: strict (ink map ~zero) first, else least-inked.

    These are the volume-local negative controls: the trained panel must be
    silent on them for any verdict tonight to be trustworthy (C5 rule).
    Every block is scanned; chosen controls are separated by >= 2 blocks.
    """
    H, W = arr.shape
    bs = TILE
    strict: list[tuple[int, int]] = []
    means: list[tuple[float, int, int]] = []
    for i in range(0, max(1, H - bs), bs):
        for j in range(0, max(1, W - bs), bs):
            blk = arr[i:i + bs, j:j + bs]
            if blk.size < bs * bs:
                continue
            mx = float(blk.max())
            if mx < ink_max:
                strict.append((i, j))
            means.append((float(blk.mean()), i, j))
    means.sort()
    fallback = [p for _, i, j in means if (p := (i, j))]

    def spaced(cands: list[tuple[int, int]]) -> list[tuple[int, int]]:
        out: list[tuple[int, int]] = []
        for (i, j) in cands:
            if all(abs(i - oi) >= 2 * bs or abs(j - oj) >= 2 * bs for oi, oj in out):
                out.append((i, j))
            if len(out) >= n:
                return out
        return out

    return spaced(strict) or spaced(fallback)


def _panel_on_tiles(nets, tiles: list[np.ndarray], persistence: bool, agg) -> np.ndarray:
    """Score (D,H,W) uint8 CT tiles through the corpus channel contract.

    ``derive_channels`` consumes (N, H, W, D) depth-last stacks; the sampler
    produces depth-first tiles, so transpose before deriving.
    """
    from vesuvius.c4_model import derive_channels, ens_tile_probs  # noqa: PLC0415
    if not tiles:
        return np.zeros(0, dtype=np.float32)
    stack = np.stack(tiles)                       # (N, D, H, W)
    stack = np.transpose(stack, (0, 2, 3, 1))     # (N, H, W, D)
    xd = derive_channels(stack, persistence=persistence).astype(np.float32)
    return ens_tile_probs(nets, xd, agg=agg)


def _silent_scorer(w):  # controls arrive as panel probabilities already
    return float(w)


def _valid_windows(sampler: CtTileSampler, positions: list[tuple[int, int]],
                   limit: int) -> list[tuple[int, int]]:
    """Clip to in-bounds + keep only tiles whose footprint is fully valid."""
    return [(r, c) for (r, c) in positions if sampler.fully_valid(r, c)][:limit]


def night_hunt(volume: str, date: str, out_dir: Path, state_path: Path) -> dict:
    """New-seed night (0826): hunt -> C3 -> C4 dual -> C5 -> record."""
    tgt = TARGETS[volume]
    notes: list[str] = []
    run = NightlyRun(date=date, volume=volume, detector="proxy+cnn_tile_ens_v1",
                     status=NO_PASS, notes=notes)
    reader = HttpRangeReader(BUCKET)
    params = json.loads(ENS_CHECKPOINT.read_text())["params"]
    theta = float(params["tile_theta"])
    agg = params.get("agg", 0.9)

    fp = FOOTPRINTS.get(volume, {"cells": [], "radius": 42.0})
    report = hunt(reader, tgt["volume_prefix"], tgt["surface_prefix"],
                  top=6, nms_radius=30.0,
                  excluded=[(tuple(c), fp["radius"]) for c in fp["cells"]])
    seeds = [s["fullres_seed_xyz"] if isinstance(s, dict) else s.fullres_seed_xyz
             for s in report.seeds]
    run.seeds = [list(s) for s in seeds[:1]]
    notes.append(f"seed hunt: {len(seeds)} seeds, {report.bytes_fetched} bytes streamed")
    if not seeds:
        run.status = NO_PASS
        notes.append("hunt produced no seeds beyond committed footprints")
        append_night(state_path, run)
        return run.as_dict()

    work = out_dir / date / volume
    if work.exists():
        # same-date re-run after a plumbing fix: the VC3D tools refuse dirty
        # outputs, and partial-stage inheritance is worse than a rebuild
        # (grow is rng-seed deterministic, so the night is reproducible).
        import shutil  # noqa: PLC0415
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    vol_url = f"{BUCKET}/{tgt['volume_prefix']}"
    seed = run.seeds[0]
    grown = grow_patch(vol_url, seed, work, "p")
    crop = largest_valid_crop(grown, work, "p")
    flat = flatten_patch(crop, work, "p")
    zarr = render_patch(vol_url, flat, work, "p", tgt["um_per_px"])
    ink = ink_render(zarr, work, "p")

    fwd = screen_ink_map(ink["forward"], volume, tgt["um_per_px"])
    rev = screen_ink_map(ink["reverse"], volume, tgt["um_per_px"])
    run.candidates = sorted(fwd["top"] + rev["top"], key=lambda t: -t["score"])[:5]
    notes.append(f"ink renders screened: fwd {fwd['n_windows']} win, rev {rev['n_windows']} win")

    sampler = CtTileSampler(reader, tgt["volume_prefix"], load_patch(flat),
                            fwd["arr"].shape, max_bytes=NIGHT_BYTE_BUDGET)
    wins = _valid_windows(sampler, pick_escalation_windows(fwd["arr"], fwd["top"] + rev["top"]),
                          MAX_TILES_PER_PATCH)
    ctrl_pos = _valid_windows(sampler, pick_control_windows(fwd["arr"], n=8), 8)
    if not ctrl_pos:
        # small flatten grids invalidate most blocks at the margin — scan a
        # wider candidate list (ink-ascending fallback) for certifiable tiles
        ctrl_pos = _valid_windows(
            sampler, pick_control_windows(fwd["arr"], n=MAX_TILES_PER_PATCH * 4), 8)
    arr_h, arr_w = fwd["arr"].shape

    try:
        import torch  # noqa: F401, PLC0415
        nets, _ = load_ensemble()
        fires_tiles = [sampler.tile(min(r, arr_h - TILE), min(c, arr_w - TILE))
                       for (r, c) in wins]
        p = _panel_on_tiles(nets, fires_tiles, bool(params.get("persistence", True)), agg)
        fires = [{"row_start": r, "col_start": c, "tile_p": round(float(pv), 5),
                  "fire": bool(pv >= theta)} for (r, c), pv in zip(wins, p)]
        ctrl_tiles = [sampler.tile(min(r, arr_h - TILE), min(c, arr_w - TILE))
                      for (r, c) in ctrl_pos]
        cp = _panel_on_tiles(nets, ctrl_tiles, bool(params.get("persistence", True)), agg)
        # no certifiable control tile on this render is a data condition, not
        # a loop break: the night records NO_PASS with an explicit note and
        # validate_candidate refuses PASS without a control audit anyway.
        control_report = (negative_control_audit(list(cp), um_per_px=tgt["um_per_px"],
                                                 threshold=theta, scorer=_silent_scorer)
                          if len(cp) else None)
        if control_report is None:
            notes.append("no valid negative-control block on this render — "
                         "night not certifiable via controls (NO_PASS, not FAILED)")
    except ImportError:
        notes.append("torch unavailable in this interpreter: trained panel skipped tonight")
        fires, control_report = [], None

    run.verdicts.append({"trained_panel": {
        "theta": theta, "agg": agg, "tiles": len(fires),
        "fired": [f for f in fires if f["fire"]],
        "max_p": max((f["tile_p"] for f in fires), default=None)}})
    notes.append(f"trained panel: {sum(1 for f in fires if f['fire'])}/{len(fires)} tiles fire "
                 f"(max p {max((f['tile_p'] for f in fires), default=None)}); "
                 f"CT bytes {sampler.bytes_fetched}")
    if control_report is not None:
        notes.append(f"negative control (volume-local, {control_report.n_controls} tiles): "
                     f"{'silent' if control_report.silent else 'FIRED'} "
                     f"(worst {control_report.max_score:.4f} vs theta {theta})")
        if not control_report.silent:
            run.status = "NEGATIVE"
            append_night(state_path, run)
            return run.as_dict()

    escalated = [f for f in fires if f["fire"]]
    passed_any = False
    if escalated:
        split_audit = heldout_split(TILE, n_folds=4)
        from vesuvius.screening import PatchScore  # noqa: PLC0415
        for f in escalated:
            ps = PatchScore(
                row_start=f["row_start"], col_start=f["col_start"], side_px=TILE,
                um_per_px=tgt["um_per_px"],
                ink_mass=float(fwd["arr"][f["row_start"]:f["row_start"] + TILE,
                                        f["col_start"]:f["col_start"] + TILE].mean()),
                local_contrast=0.5, component_count=10, letter_like_count=10,
                provenance=f"live-ens p={f['tile_p']}")
            v = validate_candidate(ps, split_audit=split_audit, control_report=control_report)
            run.verdicts.append(v.as_dict())
            passed_any = passed_any or v.passed
    run.status = PASS if passed_any else NO_PASS
    notes.append("C5 pass: 72 h filing clock starts (see vesuvius.filer)"
                 if passed_any else "no candidate cleared C5; documented negative")
    state = append_night(state_path, run)
    return {**run.as_dict(), "total_nights": len(state["nights"])}


def night_rescan(volume: str, date: str, out_dir: Path, state_path: Path) -> dict:
    """Rescan night (FL2): committed renders + committed CT, trained panel + C5.

    New hunts on PHerc0483B are gated on the Owner AXIS/SWITCH answer
    (t_aab0d4a1); this night re-screens the committed p01–p06 ink renders
    with the P2a trained consensus panel — honest re-evaluation, zero growth.
    """
    tgt = TARGETS[volume]
    notes: list[str] = []
    run = NightlyRun(date=date, volume=volume, detector="cnn_tile_ens_v1",
                     status=NO_PASS, notes=notes)
    reader = HttpRangeReader(BUCKET)
    params = json.loads(ENS_CHECKPOINT.read_text())["params"]
    theta = float(params["tile_theta"])
    agg = params.get("agg", 0.9)
    work = out_dir / date / volume
    work.mkdir(parents=True, exist_ok=True)

    all_fires: list[dict] = []
    controls_p: list[float] = []
    per_patch: dict = {}
    try:
        import torch  # noqa: F401, PLC0415
        nets, _ = load_ensemble()
    except ImportError:
        nets = None
        notes.append("torch missing — rescan needs the torch-bearing interpreter")

    if nets is not None:
        for tag in tgt["committed_patches"]:
            flat = FL2_DATA / f"{tag}-flatten.tifxyz"
            inkf = FL2_DATA / f"{tag}-ink-forward.tif"
            if not ((flat / "x.tif").is_file() and inkf.is_file()):
                notes.append(f"{tag}: committed artifacts missing, skipped")
                continue
            scr = screen_ink_map(inkf, volume, tgt["um_per_px"])
            sampler = CtTileSampler(reader, tgt["volume_prefix"], load_patch(flat),
                                    scr["arr"].shape, max_bytes=PATCH_BYTE_BUDGET)
            wins = _valid_windows(sampler, pick_escalation_windows(scr["arr"], scr["top"]),
                                  MAX_TILES_PER_PATCH)
            ctrl = _valid_windows(sampler, pick_control_windows(scr["arr"], n=6), 2)
            if not ctrl:
                notes.append(f"{tag}: no valid negative-control block — night not certifiable via controls")
            arr_h, arr_w = scr["arr"].shape
            tiles = [sampler.tile(min(r, arr_h - TILE), min(c, arr_w - TILE))
                     for (r, c) in wins]
            p = _panel_on_tiles(nets, tiles, bool(params.get("persistence", True)), agg)
            fires = [{"patch": tag, "row_start": r, "col_start": c,
                      "tile_p": round(float(pv), 5), "fire": bool(pv >= theta)}
                     for (r, c), pv in zip(wins, p)]
            ct = [sampler.tile(min(r, arr_h - TILE), min(c, arr_w - TILE))
                  for (r, c) in ctrl]
            cp = _panel_on_tiles(nets, ct, bool(params.get("persistence", True)), agg)
            controls_p += [float(x) for x in cp]
            all_fires += fires
            per_patch[tag] = {"screened_windows": scr["n_windows"],
                              "proxy_top": scr["top"][:2],
                              "tiles": fires,
                              "controls_p": [round(float(x), 5) for x in cp],
                              "ct_bytes": sampler.bytes_fetched}

    run.candidates = sorted(
        (c for t in per_patch.values() for c in t["proxy_top"]),
        key=lambda t: -t["score"])[:5]
    run.verdicts.append({"trained_panel": {
        "theta": theta, "agg": agg, "patches": len(per_patch),
        "tiles": len(all_fires), "fired": [f for f in all_fires if f["fire"]],
        "max_p": max((f["tile_p"] for f in all_fires), default=None)}})
    notes.append(f"trained panel: {sum(1 for f in all_fires if f['fire'])}/{len(all_fires)} tiles fire "
                 f"(max p {max((f['tile_p'] for f in all_fires), default=None)}) "
                 f"over {len(per_patch)} committed patches")
    control_report = (negative_control_audit(controls_p, um_per_px=tgt["um_per_px"],
                                             threshold=theta, scorer=_silent_scorer)
                      if controls_p else None)
    if control_report is not None:
        notes.append(f"negative control (volume-local, {control_report.n_controls} tiles): "
                     f"{'silent' if control_report.silent else 'FIRED'} "
                     f"(worst {control_report.max_score:.4f} vs theta {theta})")
        if not control_report.silent:
            run.status = "NEGATIVE"
            append_night(state_path, run)
            return run.as_dict()

    run.seeds = []  # no new seeds by design on rescan nights
    escalated = [f for f in all_fires if f["fire"]]
    passed_any = False
    if escalated:
        split_audit = heldout_split(TILE, n_folds=4)
        from vesuvius.screening import PatchScore  # noqa: PLC0415
        for f in escalated:
            ps = PatchScore(row_start=f["row_start"], col_start=f["col_start"],
                            side_px=TILE, um_per_px=tgt["um_per_px"],
                            ink_mass=0.5, local_contrast=0.5,
                            component_count=10, letter_like_count=10,
                            provenance=f"live-ens p={f['tile_p']}")
            v = validate_candidate(ps, split_audit=split_audit, control_report=control_report)
            v.candidate["patch"] = f["patch"]
            run.verdicts.append(v.as_dict())
            passed_any = passed_any or v.passed
    run.status = PASS if passed_any else NO_PASS
    notes.append("C5 pass: 72 h filing clock starts (see vesuvius.filer)"
                 if passed_any else "no candidate cleared C5; documented negative")
    run.notes.extend([f"{k}: {json.dumps(v, default=str)}" for k, v in per_patch.items()])
    state = append_night(state_path, run)
    if per_patch:
        (work / "scan-report.json").write_text(json.dumps(per_patch, indent=2))
    return {**run.as_dict(), "total_nights": len(state["nights"])}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="nightly_live", description=__doc__.split("\n")[0])
    ap.add_argument("--volume", required=True, choices=sorted(TARGETS))
    ap.add_argument("--mode", required=True, choices=["hunt", "rescan"])
    ap.add_argument("--date", default=datetime.now(timezone.utc).date().isoformat())
    ap.add_argument("--state", default=str(REPO_ROOT / "docs/vesuvius/kits/2027-01/nightly_state.json"))
    ap.add_argument("--out-dir", default="/Volumes/RAID10/runs/vesuvius/p2b")
    args = ap.parse_args(argv)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    fn = night_hunt if args.mode == "hunt" else night_rescan
    try:
        rec = fn(args.volume, args.date, out_dir, Path(args.state))
    except Exception as exc:  # a FAILED night is a record, never a traceback exit
        rec = {"date": args.date, "volume": args.volume, "mode": args.mode,
               "status": FAILED, "error": f"{type(exc).__name__}: {exc}",
               "traceback": traceback.format_exc()[-2000:], "seconds": round(time.time() - t0)}
        run = NightlyRun(date=args.date, volume=args.volume, detector="nightly_live",
                         status=FAILED, notes=[rec["error"]])
        append_night(Path(args.state), run)
    rec["mode"] = args.mode
    rec["seconds"] = rec.get("seconds", round(time.time() - t0))
    rep = out_dir / f"night-{args.date}-{args.volume}-{args.mode}.json"
    rep.write_text(json.dumps(rec, indent=2, default=str))
    print(json.dumps({"status": rec.get("status"), "streak": rec.get("streak"),
                      "seconds": rec["seconds"], "report": str(rep)}, indent=2))
    return 0 if rec.get("status") in (PASS, NO_PASS, "NEGATIVE") else 1


if __name__ == "__main__":
    raise SystemExit(main())
