"""P5 bounded title hunt on PHerc. Paris. 4 (Scroll 1).

Streams the official 3D-ink prediction at pyramid level 5 only
(~76.8 µm/voxel) plus mesh metadata and downsampled ink renders for
the innermost and outermost published windings. Never downloads a
full CT volume. Does not run cnn_tile_ens_v1 (trained on
phercparis4-w00 — train/predict overlap).

Exit product is a JSON report with coordinates. A plausible title
image is NOT claimed here; silence in the expected top-of-column /
inner-end region is a documented null.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

from vesuvius.streaming import HttpRangeReader, ZarrV2Array

S3 = "https://vesuvius-challenge-open-data.s3.amazonaws.com"
INK3D = (
    "PHercParis4/representations/predictions/ink-3d/"
    "20260411134726-ink3d-20260428123845-v3-78k-fullsup.zarr"
)
VOL_UM = 2.4
L5_SCALE = 32
L5_UM = VOL_UM * L5_SCALE  # 76.8
MAX_BYTES = 400_000_000  # end-slabs + mid control only; not the full L5 volume
END_Z_CHUNKS = 1  # 256 L5 voxels ≈ 19.7 mm along z per end
# Official note: top rows physically missing. Search both cylinder ends
# and the inner core (end-title analogue).
END_CM = 1.97  # one L5 z-chunk at 76.8 µm
INNER_RADIUS_MM = 12.0  # around umbilicus at L5

# Published winding segments (2026-06 spiral set).
INNER_SEG = "PHercParis4/segments/20260623171929-w128-129"
OUTER_SEG = "PHercParis4/segments/20260623141924-w010-027"
BANNER_SEG = "PHercParis4/segments/20260623142658-w028-037"  # known text, control


class BudgetReader:
    def __init__(self, inner: HttpRangeReader, max_bytes: int):
        self.inner = inner
        self.max_bytes = max_bytes
        self.bytes_fetched = 0

    def get(self, key, start=None, end=None):
        data = self.inner.get(key, start, end)
        self.bytes_fetched += len(data)
        if self.bytes_fetched > self.max_bytes:
            raise RuntimeError(f"streamed {self.bytes_fetched} > budget {self.max_bytes}")
        return data

    def list_prefix(self, prefix, delimiter=None, max_keys=1000):
        return self.inner.list_prefix(prefix, delimiter=delimiter, max_keys=max_keys)

    def head_size(self, key):
        return self.inner.head_size(key)


def _codec(compressor):
    if not compressor:
        return None
    import numcodecs

    return numcodecs.get_codec(compressor)


def list_all_keys(reader, prefix, page_limit=80):
    """Paginated LIST (ListObjects v2)."""
    import urllib.parse
    import xml.etree.ElementTree as ET

    ns = "{http://s3.amazonaws.com/doc/2006-03-01/}"
    token = None
    keys = []
    for _ in range(page_limit):
        url = f"{S3}/?list-type=2&prefix={urllib.parse.quote(prefix)}&max-keys=1000"
        if token:
            url += f"&continuation-token={urllib.parse.quote(token)}"
        with urllib.request.urlopen(url, timeout=60) as resp:
            body = resp.read()
        root = ET.fromstring(body)
        batch = [el.text or "" for el in root.iter(ns + "Key")]
        keys.extend(batch)
        trunc = root.find(ns + "IsTruncated")
        if trunc is None or trunc.text != "true":
            break
        tok = root.find(ns + "NextContinuationToken")
        if tok is None or not tok.text:
            break
        token = tok.text
    return keys


def stream_l5(reader, prefix, level=5, z_chunks=None):
    arr = ZarrV2Array.open(reader, f"{prefix.rstrip('/')}/{level}")
    shape, chunks, sep = arr.shape, arr.chunks, arr.separator
    codec = _codec(arr.compressor)
    keys = list_all_keys(reader.inner if hasattr(reader, "inner") else reader, arr.prefix + "/")
    present = set(keys)
    out = np.zeros(shape, dtype=np.uint8)
    grid = [int(np.ceil(s / c)) for s, c in zip(shape, chunks, strict=True)]
    if z_chunks is None:
        z_iter = range(grid[0])
    else:
        z_iter = [z for z in z_chunks if 0 <= z < grid[0]]
    n_present = 0
    n_got = 0
    for z in z_iter:
        for y in range(grid[1]):
            for x in range(grid[2]):
                key = f"{arr.prefix}/{sep.join(map(str, (z, y, x)))}"
                if key not in present:
                    continue
                n_present += 1
                raw = reader.get(key)
                dec = codec.decode(raw) if codec else raw
                block = np.frombuffer(bytes(dec), dtype=np.uint8).reshape(chunks)
                sz = tuple(
                    min(c, s - i * c)
                    for c, s, i in zip(chunks, shape, (z, y, x), strict=True)
                )
                out[
                    z * chunks[0] : z * chunks[0] + sz[0],
                    y * chunks[1] : y * chunks[1] + sz[1],
                    x * chunks[2] : x * chunks[2] + sz[2],
                ] = block[: sz[0], : sz[1], : sz[2]]
                n_got += 1
    return arr, out, {
        "n_keys_listed": len(keys),
        "n_chunks_present": n_present,
        "n_decoded": n_got,
        "z_chunks": list(z_iter),
        "grid": grid,
    }


def umbilicus_l5(reader):
    raw = reader.get(
        "PHercParis4/representations/umbilicus/20260411134726-umbilicus-20260524235033.json"
    )
    u = json.loads(raw)
    pts = u["control_points"]
    return np.array([[p["z"] / L5_SCALE, p["y"] / L5_SCALE, p["x"] / L5_SCALE] for p in pts], dtype=np.float64)


def nearest_umb(umb, z):
    i = int(np.argmin(np.abs(umb[:, 0] - z)))
    return umb[i]


def summarize_slab(vol, z0, z1, umb, inner_r_l5):
    slab = vol[z0:z1]
    if slab.size == 0:
        return {"empty": True}
    # radial mask around umbilicus at slab mid-z
    zmid = 0.5 * (z0 + z1)
    uc = nearest_umb(umb, zmid)
    yy, xx = np.mgrid[0 : slab.shape[1], 0 : slab.shape[2]]
    dist = np.sqrt((yy - uc[1]) ** 2 + (xx - uc[2]) ** 2)
    inner = dist <= inner_r_l5
    outer = ~inner
    def stats(mask):
        pix = slab[:, mask] if mask.ndim == 2 else slab[mask]
        if pix.size == 0:
            return {"n": 0}
        return {
            "n": int(pix.size),
            "max": int(pix.max()),
            "mean": float(pix.mean()),
            "p99": float(np.percentile(pix, 99)),
            "p99.9": float(np.percentile(pix, 99.9)),
            "gt32": int((pix > 32).sum()),
            "gt64": int((pix > 64).sum()),
            "gt128": int((pix > 128).sum()),
        }
    # hottest voxel in slab
    am = int(np.argmax(slab))
    zz, yy, xx = np.unravel_index(am, slab.shape)
    return {
        "z_l5": [z0, z1],
        "fullres_z": [int(z0 * L5_SCALE), int(z1 * L5_SCALE)],
        "umb_yx_l5": [float(uc[1]), float(uc[2])],
        "all": stats(np.ones(slab.shape[1:], dtype=bool)),
        "inner": stats(inner),
        "outer": stats(outer),
        "hot_l5_zyx": [int(z0 + zz), int(yy), int(xx)],
        "hot_fullres_zyx": [int((z0 + zz) * L5_SCALE), int(yy * L5_SCALE), int(xx * L5_SCALE)],
        "hot_value": int(slab[zz, yy, xx]),
    }


def json_get(reader, key):
    try:
        return json.loads(reader.get(key))
    except Exception as exc:
        return {"_error": f"{type(exc).__name__}: {exc}"}


def list_seg(reader, prefix):
    k, p = reader.list_prefix(prefix.rstrip("/") + "/", delimiter="/", max_keys=1000)
    return {"keys": k[:40], "prefixes": p}


def main(out_path: Path) -> int:
    t0 = time.time()
    inner = HttpRangeReader(timeout_s=90, retries=3)
    reader = BudgetReader(inner, MAX_BYTES)
    report: dict = {
        "task": "t_cbea23dd",
        "scroll": "PHercParis4",
        "prize": "PHerc. Paris. 4 Title $50k",
        "volume": "20260411134726-2.400um-0.2m-78keV-masked",
        "voxel_um": VOL_UM,
        "search": {
            "ink3d": INK3D,
            "level": 5,
            "level_um": L5_UM,
            "end_cm": END_CM,
            "inner_radius_mm": INNER_RADIUS_MM,
            "detector": "released 3D-ink v3-78k-fullsup at L5 (not cnn_tile_ens_v1)",
            "train_predict_note": (
                "cnn_tile_ens_v1 trained on phercparis4-w00; not used on this scroll. "
                "Released 3D-ink is a community prior for a silence map, not a filing image."
            ),
        },
        "volumes_physical_mm": {
            "2.4um_78keV": {"shape_zyx": [75784, 32693, 32693], "extent_mm": [75784 * 2.4 / 1000, 32693 * 2.4 / 1000, 32693 * 2.4 / 1000]},
            "1.129um_ROI": {
                "shape_zyx": [59969, 36006, 32354],
                "extent_mm": [59969 * 1.129 / 1000, 36006 * 1.129 / 1000, 32354 * 1.129 / 1000],
                "maps_to_2.4um_landmark_box_zyx": [[31041.4, 7608.8, 10043.8], [53441.4, 17728.3, 19523.6]],
                "note": "mid-scroll high-res ROI (GP/readable body), NOT the cylinder-end title strip",
            },
        },
    }

    print("umbilicus...", flush=True)
    umb = umbilicus_l5(reader)
    report["umbilicus_l5"] = {
        "n": int(len(umb)),
        "z": [float(umb[:, 0].min()), float(umb[:, 0].max())],
        "y": [float(umb[:, 1].min()), float(umb[:, 1].max())],
        "x": [float(umb[:, 2].min()), float(umb[:, 2].max())],
    }

    print("stream 3D-ink L5 end+mid slabs...", flush=True)
    # Peek grid from .zarray only (tiny), then fetch z-chunks 0, mid, last.
    peek = ZarrV2Array.open(reader, f"{INK3D.rstrip('/')}/5")
    z_grid = int(np.ceil(peek.shape[0] / peek.chunks[0]))
    z_chunks = sorted({0, z_grid // 2, z_grid - 1})
    arr, vol, meta = stream_l5(reader, INK3D, 5, z_chunks=z_chunks)
    cz = arr.chunks[0]
    report["ink3d_l5"] = {
        "shape": list(arr.shape),
        "chunks": list(arr.chunks),
        "dtype": arr.dtype_str,
        **meta,
        "bytes_fetched": reader.bytes_fetched,
        "fetched_max": int(vol.max()),
        "n_gt64_fetched": int((vol > 64).sum()),
        "n_gt128_fetched": int((vol > 128).sum()),
    }
    print("  shape", vol.shape, "max", vol.max(), "bytes", reader.bytes_fetched, "z_chunks", z_chunks, flush=True)

    inner_r_l5 = INNER_RADIUS_MM * 1000 / L5_UM
    zlen = vol.shape[0]
    low_hi = min(cz, zlen)
    high_lo = max(0, (z_grid - 1) * cz)
    mid_lo = (z_grid // 2) * cz
    mid_hi = min(zlen, mid_lo + cz)
    report["slabs"] = {
        "low_z_end": summarize_slab(vol, 0, low_hi, umb, inner_r_l5),
        "high_z_end": summarize_slab(vol, high_lo, zlen, umb, inner_r_l5),
        "mid_control": summarize_slab(vol, mid_lo, mid_hi, umb, inner_r_l5),
    }

    print("segment listings...", flush=True)
    segs = {}
    for name, pref in (("inner_w128-129", INNER_SEG), ("outer_w010-027", OUTER_SEG), ("banner_w028-037", BANNER_SEG)):
        segs[name] = list_seg(reader, pref)
        # mesh meta if present
        k, p = reader.list_prefix(pref + "/mesh/", delimiter="/", max_keys=50)
        segs[name]["mesh_prefixes"] = p
        segs[name]["mesh_keys"] = k[:20]
        ink_k, ink_p = reader.list_prefix(pref + "/ink-detection/", delimiter="/", max_keys=50)
        segs[name]["ink_prefixes"] = ink_p
        segs[name]["ink_keys"] = ink_k[:20]
    report["segments"] = segs

    report["bytes_fetched"] = reader.bytes_fetched
    report["elapsed_s"] = round(time.time() - t0, 1)
    # silence verdict: inner core at both cylinder ends vs mid-scroll control
    lo = report["slabs"]["low_z_end"]["inner"]
    hi = report["slabs"]["high_z_end"]["inner"]
    mid = report["slabs"]["mid_control"]["inner"]
    report["verdict"] = {
        "kind": "documented_null_pending_image_confirm",
        "inner_low_z_p99.9": lo.get("p99.9"),
        "inner_high_z_p99.9": hi.get("p99.9"),
        "inner_mid_p99.9": mid.get("p99.9"),
        "note": (
            "Title expected at physically missing top rows + possibly inner end-title. "
            "L5 3D-ink (~77 µm) cannot resolve letters; it only maps whether the "
            "released 3D-ink prior lights up in the end strips. A filing image needs "
            "a flattened tifxyz of that strip at 2.4 µm or 1.129 µm."
        ),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n")
    print("wrote", out_path, "bytes", reader.bytes_fetched, "s", report["elapsed_s"], flush=True)
    return 0


if __name__ == "__main__":
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("docs/vesuvius/p5-title-hunt-l5.json")
    raise SystemExit(main(dest))
