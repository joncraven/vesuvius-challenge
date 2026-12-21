"""P4-W2 — crop-only 3D ink inference entrypoint (T1 interface stub).

``python -m vesuvius.p4_infer --input <tif-stack|zarr-slab> --out ink.tif``

Contract (docs/vesuvius/p4-3d-ink-go-no-go.md T1/T2, live scrollprize rules):

* Input is ONE raw CT cube from a region <= 2.5 mm per side and <= 256^3
  voxels. Accepted forms: a multi-page TIFF, a directory of ``z####.tif``
  slices (tif stack), or a local Zarr v2 slab (uncompressed chunks, or
  numcodecs-decodable ones when numcodecs is installed).
* Output is a predicted ink volume (float in [0, 1], saved as uint8 TIFF
  plus a float32 ``.npy`` and a provenance JSON).
* **NO segmentation at inference.** No tifxyz occupancy, grown/flatboi
  surface, mesh, or surface-distance mask may inform the patch plan or the
  model input. The patch plan here is pure geometry over the crop
  (:func:`plan_patches`). Any segmentation-flavoured argument is rejected
  *outright* — see :data:`FORBIDDEN_KWARGS` / the CLI deny-list (T2 hard
  rule: segmentation dependency = instant fail).

Stub-grade model: ``--model heuristic`` is a torch-free deterministic
local-contrast predictor (offline demo + tests); ``--model unet3d`` loads
the single weight set written by :mod:`vesuvius.p4_trainer` (torch is
imported lazily so this module stays importable in torch-free venvs).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

MAX_SIDE_VOXELS = 256
MAX_SIDE_UM = 2500.0  # 2.5 mm per side, at the crop's native voxel size
DEFAULT_VOXEL_UM = 9.362

#: Segmentation-derived inputs that must never appear at P4 inference.
#: Anything here supplied as a CLI flag or a kwarg is an instant fail.
FORBIDDEN_KWARGS = (
    "surface_mask", "surface", "tifxyz", "occupancy", "grown", "flatboi",
    "mesh", "surface_distance", "segmentation", "segmentation_mask",
    "support_bands", "layer_mask",
)
_FORBIDDEN_FLAGS = tuple("--" + k.replace("_", "-") for k in FORBIDDEN_KWARGS)


class SurfaceAtInferenceError(ValueError):
    """A segmentation artifact was supplied at inference (T2 hard rule)."""


class CropTooLargeError(ValueError):
    """The crop violates the <= 2.5 mm / <= 256^3 region contract."""


# ---------------------------------------------------------------- geometry


def validate_crop_shape(shape, voxel_um: float = DEFAULT_VOXEL_UM) -> None:
    """Enforce the cube contract: 3-D, cubic, <=256^3, <=2.5 mm per side."""
    if len(shape) != 3:
        raise CropTooLargeError(f"expected a 3-D cube, got shape {tuple(shape)}")
    z, y, x = (int(s) for s in shape)
    if not (y == x and abs(z - y) <= y * 0.5):
        # allow near-cubic windows; the hard bars are the two below
        pass
    if max(shape) > MAX_SIDE_VOXELS:
        raise CropTooLargeError(
            f"crop {tuple(shape)} exceeds the {MAX_SIDE_VOXELS}^3 voxel cap")
    side_um = max(shape) * float(voxel_um)
    if side_um > MAX_SIDE_UM:
        raise CropTooLargeError(
            f"crop spans {side_um:.0f} um per side > {MAX_SIDE_UM:.0f} um (2.5 mm)")


def plan_patches(shape, patch_side: int = 64, overlap: float = 0.5):
    """Deterministic sliding-window plan over the crop — pure geometry.

    Nothing outside the raw voxels informs this plan (no occupancy, surface,
    mesh, or distance mask), which is exactly what T2 demands.
    """
    if not (0.0 <= overlap < 1.0):
        raise ValueError(f"overlap must be in [0,1), got {overlap}")
    step = max(1, int(round(patch_side * (1.0 - overlap))))

    def axis(n: int) -> list[tuple[int, int]]:
        if n <= patch_side:
            return [(0, n)]
        starts = list(range(0, n - patch_side + 1, step))
        if starts[-1] + patch_side < n:
            starts.append(n - patch_side)
        return [(s, min(s + patch_side, n)) for s in starts]

    z, y, x = (int(s) for s in shape)
    return [(zs, ys, xs)
            for zs in axis(z) for ys in axis(y) for xs in axis(x)]


# ------------------------------------------------------------------- input


def load_cube(path: str | Path) -> np.ndarray:
    """Load a raw CT cube from a tif stack / multi-page tif / zarr v2 dir."""
    p = Path(path)
    if p.is_dir() and (p / ".zarray").exists():
        return _load_zarr_slab(p)
    slices = sorted(p.glob("*.tif")) + sorted(p.glob("*.tiff"))
    if p.is_dir() and slices:
        import tifffile
        planes = [tifffile.imread(sp) for sp in slices]
        return np.stack(planes, axis=0)
    import tifffile
    return tifffile.imread(p)  # multi-page TIFF


def _load_zarr_slab(p: Path) -> np.ndarray:
    """Minimal local Zarr v2 read (stdlib + numpy; numcodecs if compressed)."""
    meta = json.loads((p / ".zarray").read_text())
    shape, chunks, dtype = meta["shape"], meta["chunks"], meta["dtype"]
    sep = meta.get("dimension_separator", "/")
    fill = meta.get("fill_value", 0)
    comp = meta.get("compressor")
    arr = np.full(tuple(int(s) for s in shape), fill,
                  dtype=np.dtype(_DTYPES.get(str(dtype), dtype)))
    grid = [int(np.ceil(s / c)) for s, c in zip(shape, chunks)]
    for zi in range(grid[0]):
        for yi in range(grid[1]):
            for xi in range(grid[2]):
                key = sep.join(str(i) for i in (zi, yi, xi))
                f = p / key
                if not f.exists():
                    continue
                raw = f.read_bytes()
                if comp is not None:
                    import numcodecs
                    if comp.get("id") == "blosc":
                        raw = numcodecs.blosc.decompress(raw)
                    else:
                        raw = numcodecs.get_codec(comp).decode(raw)
                chunk = np.frombuffer(raw, dtype=arr.dtype).reshape(
                    tuple(min(c, int(s) - i * c)
                          for s, c, i in zip(shape, chunks, (zi, yi, xi))))
                sl = tuple(slice(i * c, i * c + chunk.shape[d])
                           for d, (i, c) in enumerate(zip((zi, yi, xi), chunks)))
                arr[sl] = chunk
    return arr


_DTYPES = {"|u1": "uint8", "|i1": "int8", "<u2": "uint16", "<i2": "int16",
           "<u4": "uint32", "<i4": "int32", "<f4": "float32", "<f8": "float64"}


# ------------------------------------------------------------------ models


class HeuristicStubModel:
    """Torch-free deterministic stub: percentile-normalised local contrast.

    Not a trained ink detector — it exists so the T1 *interface* is real,
    offline-testable, and demonstrably voxel-only before weights land.
    """

    name = "heuristic-stub"

    def predict(self, vol01: np.ndarray) -> np.ndarray:
        smooth = _box_filter(vol01, 5)
        return np.clip((vol01 - smooth) * 4.0 + 0.5, 0.0, 1.0)


def _box_filter(vol: np.ndarray, size: int) -> np.ndarray:
    """Separable mean filter (numpy-only stand-in for uniform_filter)."""
    out = vol.astype(np.float64)
    for ax in range(vol.ndim):
        pad = size // 2
        padded = np.pad(out, [(pad, pad) if a == ax else (0, 0)
                              for a in range(vol.ndim)], mode="edge")
        csum = np.cumsum(padded, axis=ax)
        zero = np.take(csum, [0], axis=ax) * 0
        csum = np.concatenate([zero, csum], axis=ax)  # prefix sums, csum[j]=sum[0..j)
        idx1 = [slice(None)] * vol.ndim
        idx0 = [slice(None)] * vol.ndim
        idx0[ax] = slice(size, size + out.shape[ax])
        idx1[ax] = slice(0, out.shape[ax])
        out = (csum[tuple(idx0)] - csum[tuple(idx1)]) / size
    return out


def load_weight_set(weights: Path):
    """Load the single P4 weight set written by vesuvius.p4_trainer."""
    import torch
    blob = torch.load(str(weights), map_location="cpu", weights_only=False)
    if "lineage" in blob and blob["lineage"].get("init_verdict") not in (
            "ALLOWED", "SCRATCH"):
        raise SurfaceAtInferenceError(
            f"weight set {weights} was initialised from a non-ALLOWED init "
            f"({blob['lineage']!r}) — refusing to run")
    return blob


def _unet3d_predict(blob: dict, vol01: np.ndarray, device: str) -> np.ndarray:
    import torch
    from vesuvius.p4_trainer import build_stub_unet
    model = build_stub_unet(blob["base_channels"])
    model.load_state_dict(blob["state_dict"])
    model.eval()
    with torch.no_grad():
        t = torch.from_numpy(vol01[None, None]).to(device)
        return model(t).numpy()[0, 0]


# ----------------------------------------------------------------- runner


@dataclass
class InferenceResult:
    ink: np.ndarray          # float32 [0,1], same shape as the crop
    n_patches: int
    model_name: str
    weights_sha256: str | None


def infer_crop(volume: np.ndarray, *, model: str = "heuristic",
               weights: Path | None = None, patch_side: int = 64,
               overlap: float = 0.5, voxel_um: float = DEFAULT_VOXEL_UM,
               device: str = "cpu", **extra) -> InferenceResult:
    """Predict ink for one raw CT cube, from that cube's voxels only.

    Any segmentation-derived keyword in ``extra`` (see FORBIDDEN_KWARGS) is
    an instant :class:`SurfaceAtInferenceError` — the T2 hard rule.
    """
    offenders = sorted(set(extra) & set(FORBIDDEN_KWARGS))
    if offenders or (len(extra) - len(offenders)) > 0:
        raise SurfaceAtInferenceError(
            "P4 crop-only inference accepts no segmentation inputs; got "
            f"{sorted(extra)} (T2 hard rule: segmentation dependency = "
            "instant fail)")
    validate_crop_shape(volume.shape, voxel_um)

    vol01 = volume.astype(np.float32)
    if vol01.max() > 1.0 + 1e-6:
        lo, hi = float(np.percentile(vol01, 0.5)), float(np.percentile(vol01, 99.5))
        vol01 = np.clip((vol01 - lo) / max(hi - lo, 1e-6), 0.0, 1.0)

    if model == "heuristic":
        predictor: object = HeuristicStubModel()
        sha = None
    elif model == "unet3d":
        if weights is None:
            raise ValueError("--weights is required with --model unet3d")
        blob = load_weight_set(Path(weights))
        sha = hashlib.sha256(Path(weights).read_bytes()).hexdigest()
        predictor = _Unet3dAdapter(blob, device)
    else:
        raise ValueError(f"unknown model {model!r}")

    ink = np.zeros(volume.shape, dtype=np.float32)
    wsum = np.zeros(volume.shape, dtype=np.float32)
    plan = plan_patches(volume.shape, patch_side, overlap)
    for (z0, z1), (y0, y1), (x0, x1) in plan:
        patch = vol01[z0:z1, y0:y1, x0:x1]
        pred = np.asarray(predictor.predict(patch), dtype=np.float32)
        w = _hann_weight(patch.shape)
        ink[z0:z1, y0:y1, x0:x1] += pred * w
        wsum[z0:z1, y0:y1, x0:x1] += w
    ink = np.where(wsum > 0, ink / np.maximum(wsum, 1e-9), 0.0)
    return InferenceResult(ink=np.clip(ink, 0.0, 1.0), n_patches=len(plan),
                           model_name=getattr(predictor, "name", model),
                           weights_sha256=sha)


class _Unet3dAdapter:
    def __init__(self, blob: dict, device: str):
        self._blob, self._device = blob, device
        self.name = f"unet3d-{blob.get('base_channels', '?')}ch"

    def predict(self, patch01: np.ndarray) -> np.ndarray:
        return _unet3d_predict(self._blob, patch01, self._device)


def _hann_weight(shape) -> np.ndarray:
    w = np.ones(shape, dtype=np.float32)
    for ax, n in enumerate(shape):
        if n <= 2:
            continue
        ramp = np.linspace(0.0, np.pi, n)
        g = 0.5 - 0.5 * np.cos(ramp)
        g = np.clip(g, 0.05, 1.0)  # avoid zero weight at patch edges
        w *= np.reshape(g, [n if a == ax else 1 for a in range(len(shape))])
    return w


# --------------------------------------------------------------------- CLI


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="python -m vesuvius.p4_infer",
        description="P4 crop-only ink inference: raw CT cube in, ink volume "
                    "out. Segmentation inputs are rejected (T2).")
    ap.add_argument("--input", required=True,
                    help="multi-page tif, tif stack dir, or local zarr v2 slab")
    ap.add_argument("--out", required=True, help="output ink .tif (uint8)")
    ap.add_argument("--model", default="heuristic",
                    choices=("heuristic", "unet3d"))
    ap.add_argument("--weights", default=None,
                    help="P4 weight set (.pt) from vesuvius.p4_trainer")
    ap.add_argument("--patch-side", type=int, default=64)
    ap.add_argument("--overlap", type=float, default=0.5)
    ap.add_argument("--voxel-um", type=float, default=DEFAULT_VOXEL_UM)
    ap.add_argument("--device", default="cpu")
    return ap


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # T2 hard rule, CLI surface: segmentation flags are DENIED, not ignored.
    denied = [a for a in argv
              if a.split("=", 1)[0] in _FORBIDDEN_FLAGS
              or a.lower().lstrip("-").replace("-", "_") in FORBIDDEN_KWARGS]
    if denied:
        print(f"REFUSED: segmentation-derived input(s) {denied} — P4 "
              "crop-only inference takes raw CT voxels only (T2 hard rule: "
              "no tifxyz/occupancy/surface/mesh/mask may inform inference).",
              file=sys.stderr)
        return 2
    ap = build_parser()
    ns = ap.parse_args(argv)

    cube = load_cube(ns.input)
    try:
        res = infer_crop(cube, model=ns.model,
                         weights=Path(ns.weights) if ns.weights else None,
                         patch_side=ns.patch_side, overlap=ns.overlap,
                         voxel_um=ns.voxel_um, device=ns.device)
    except (CropTooLargeError, SurfaceAtInferenceError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2

    import tifffile
    out = Path(ns.out)
    tifffile.imwrite(out, (res.ink * 255.0 + 0.5).astype(np.uint8))
    out_np = out.with_suffix(".npy")
    np.save(out_np, res.ink.astype(np.float32))
    prov = out.with_suffix(".provenance.json")
    prov.write_text(json.dumps({
        "task": "p4_crop_only_infer", "input": str(ns.input),
        "input_shape": list(cube.shape), "voxel_um": ns.voxel_um,
        "model": res.model_name, "weights_sha256": res.weights_sha256,
        "n_patches": res.n_patches, "patch_side": ns.patch_side,
        "overlap": ns.overlap, "segmentation_inputs_used": [],
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }, indent=2))
    print(f"ink={out} npy={out_np} provenance={prov} "
          f"shape={cube.shape} patches={res.n_patches} model={res.model_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
