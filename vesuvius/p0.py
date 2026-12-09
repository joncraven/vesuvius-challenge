"""P0 reproduction: Get Started toy path + PHerc0826 S3 range-read probe.

Phase 0's exit gate (tifxyz flatten + ink render on released weights) still
needs C3 / VC3D / HF checkpoints. This module is the C1 half that card
t_8e4cc300 can actually run from main: anonymous HTTP Range reads against
``s3://vesuvius-challenge-open-data/PHerc0826/``, never a bulk volume copy.

Verified live 2026-12-04: ListObjects 200, volume scan 20250821151701
(9.362 µm, OME-Zarr v2, six-level pyramid), lasagna surface prediction
``PHerc0826_cos.ome.zarr/1`` (shape 8460³-class, 32³ blosc/lz4 chunks).
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass, field
from typing import Any

from vesuvius.streaming import (
    HttpRangeReader,
    S3StreamError,
    ZarrV2Array,
    chunks_for_region,
)

SCROLL = "PHerc0826"
VOLUME_ID = "20250821151701"
SAMPLE_PIXEL_SIZE_UM = 9.362
VOLUME_ZARR = (
    "PHerc0826/volumes/20250821151701-9.362um-1.2m-113keV-masked.zarr"
)
VOLUME_LEVEL = "5"  # coarsest pyramid — one 128³ chunk is ~2 MiB uncompressed
LASAGNA_COS = (
    "PHerc0826/representations/predictions/lasagna/"
    "20250821151701-lasagna-20260419180421/PHerc0826_cos.ome.zarr/1"
)
TOY_URL = "https://scrollprize.org/get_started"
FL_WORKFLOW_URL = (
    "https://scrollprize.substack.com/p/from-ct-scan-to-ancient-text-a-first"
)
INK_TUTORIAL_URL = "https://scrollprize.org/tutorial5"
MAX_PROBE_CHUNKS = 8
# Known-occupied lasagna region from the 2026-11-11 live smoke (empty
# origin chunks are omitted on this sparse prediction array).
LASAGNA_PREFERRED_REGION: tuple[tuple[int, int], ...] = (
    (100, 128),
    (2000, 2048),
    (2000, 2048),
)


@dataclass
class P0Probe:
    """Bounded S3 probe of the G5 Phase-0 volume. No local source volumes."""

    scroll: str
    volume_id: str
    volume_prefix: str
    volume_shape: tuple[int, ...]
    volume_chunks: tuple[int, ...]
    volume_plan: list[tuple[int, ...]]
    volume_chunk_bytes: int
    lasagna_prefix: str
    lasagna_shape: tuple[int, ...]
    lasagna_chunks: tuple[int, ...]
    lasagna_plan: list[tuple[int, ...]]
    lasagna_chunk_bytes: int
    top_prefixes: list[str]
    bytes_fetched: int
    voxel_scale: list[float] | None = None
    sample_pixel_size_um: float = SAMPLE_PIXEL_SIZE_UM
    local_source_volumes: bool = False
    toy_url: str = TOY_URL
    fl_workflow_url: str = FL_WORKFLOW_URL
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["volume_plan"] = [list(p) for p in self.volume_plan]
        d["lasagna_plan"] = [list(p) for p in self.lasagna_plan]
        d["volume_shape"] = list(self.volume_shape)
        d["volume_chunks"] = list(self.volume_chunks)
        d["lasagna_shape"] = list(self.lasagna_shape)
        d["lasagna_chunks"] = list(self.lasagna_chunks)
        return d


class _CountingReader:
    """Wraps a range reader and totals payload bytes (metadata + chunks)."""

    def __init__(self, inner: object):
        self.inner = inner
        self.bytes_fetched = 0

    def get(self, key: str, start: int | None = None, end: int | None = None) -> bytes:
        data = self.inner.get(key, start, end)  # type: ignore[attr-defined]
        self.bytes_fetched += len(data)
        return data

    def list_prefix(
        self,
        prefix: str,
        delimiter: str | None = None,
        max_keys: int = 1000,
    ) -> tuple[list[str], list[str]]:
        return self.inner.list_prefix(prefix, delimiter=delimiter, max_keys=max_keys)  # type: ignore[attr-defined]


def _origin_chunk_region(
    shape: tuple[int, ...], chunks: tuple[int, ...]
) -> tuple[tuple[int, int], ...]:
    return tuple((0, min(chunk, size)) for size, chunk in zip(shape, chunks, strict=True))


def _scale_for_level(arr: ZarrV2Array, level: str) -> list[float] | None:
    """OME scale for this pyramid path, not datasets[0] (usually level 0)."""
    ms = arr.attrs.get("multiscales") or []
    if not ms:
        return arr.voxel_sizes_um
    for ds in ms[0].get("datasets", []):
        if str(ds.get("path")) == str(level):
            for tr in ds.get("coordinateTransformations", []):
                if tr.get("type") == "scale":
                    return [float(v) for v in tr.get("scale", [])]
    return arr.voxel_sizes_um


def _bounded_region(
    shape: tuple[int, ...],
    chunks: tuple[int, ...],
    preferred: tuple[tuple[int, int], ...] | None,
) -> tuple[tuple[int, int], ...]:
    if preferred is not None:
        plan = chunks_for_region(shape, chunks, preferred)
        if plan and len(plan) <= MAX_PROBE_CHUNKS:
            return preferred
    return _origin_chunk_region(shape, chunks)


def probe_pherc0826(reader: object) -> P0Probe:
    """List PHerc0826, open CT + lasagna arrays, fetch one bounded region each."""
    counter = _CountingReader(reader)
    _keys, prefixes = counter.list_prefix(f"{SCROLL}/", delimiter="/")
    if not prefixes:
        raise S3StreamError(f"empty listing for {SCROLL}/ — bucket missing or blocked")

    vol_prefix = f"{VOLUME_ZARR.rstrip('/')}/{VOLUME_LEVEL}"
    vol = ZarrV2Array.open(counter, vol_prefix)
    vol_region = _bounded_region(vol.shape, vol.chunks, None)
    vol_plan = vol.get_region_chunk_plan(vol_region)
    if not vol_plan:
        raise S3StreamError(f"empty chunk plan for volume {vol_prefix}")
    if len(vol_plan) > MAX_PROBE_CHUNKS:
        raise S3StreamError(f"volume plan {len(vol_plan)} exceeds cap {MAX_PROBE_CHUNKS}")
    vol_raw = vol.get_chunk_raw(vol_plan[0])

    las = ZarrV2Array.open(counter, LASAGNA_COS)
    las_region = _bounded_region(las.shape, las.chunks, LASAGNA_PREFERRED_REGION)
    las_plan = las.get_region_chunk_plan(las_region)
    if not las_plan:
        raise S3StreamError(f"empty chunk plan for lasagna {LASAGNA_COS}")
    if len(las_plan) > MAX_PROBE_CHUNKS:
        las_plan = las_plan[:MAX_PROBE_CHUNKS]
    las_raw = las.get_chunk_raw(las_plan[0])

    return P0Probe(
        scroll=SCROLL,
        volume_id=VOLUME_ID,
        volume_prefix=vol_prefix,
        volume_shape=vol.shape,
        volume_chunks=vol.chunks,
        volume_plan=vol_plan,
        volume_chunk_bytes=len(vol_raw),
        lasagna_prefix=LASAGNA_COS,
        lasagna_shape=las.shape,
        lasagna_chunks=las.chunks,
        lasagna_plan=las_plan,
        lasagna_chunk_bytes=len(las_raw),
        top_prefixes=list(prefixes),
        bytes_fetched=counter.bytes_fetched,
        voxel_scale=_scale_for_level(vol, VOLUME_LEVEL),
        notes=[
            "S3 range reads only; no local source volume downloaded.",
            "C3 ink inference and vc_render_tifxyz flatten are not in this probe.",
        ],
    )


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    reader = HttpRangeReader()
    report = probe_pherc0826(reader)
    if "--json" in args or "-j" in args:
        json.dump(report.as_dict(), sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        print(f"{report.scroll} scan {report.volume_id}")
        print(f"top prefixes: {', '.join(report.top_prefixes)}")
        print(
            f"volume {report.volume_prefix} shape={report.volume_shape} "
            f"chunk0={report.volume_chunk_bytes}B"
        )
        print(
            f"lasagna {report.lasagna_prefix} shape={report.lasagna_shape} "
            f"chunk0={report.lasagna_chunk_bytes}B"
        )
        print(f"bytes fetched={report.bytes_fetched} local_source_volumes=False")
        print(f"toy: {report.toy_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
