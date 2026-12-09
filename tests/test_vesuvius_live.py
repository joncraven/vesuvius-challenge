"""Live bucket smoke test — opt-in only (network): VESUVIUS_LIVE=1.

Proves the C1 streaming discipline against the real open-data bucket:
reads only Zarr metadata + a bounded number of individual chunk objects
via HTTP, never a bulk download, and verifies the OME multiscales scale
transform is present so C4 area math has real um/px.
"""

from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.skipif(not os.environ.get("VESUVIUS_LIVE"), reason="set VESUVIUS_LIVE=1 to hit the real bucket")

from vesuvius import p0 as p0  # noqa: E402
from vesuvius.streaming import HttpRangeReader, ZarrV2Array  # noqa: E402

PHERC0826_COS = "PHerc0826/representations/predictions/lasagna/20250821151701-lasagna-20260419180421/PHerc0826_cos.ome.zarr/1"


def test_live_metadata_and_one_chunk():
    reader = HttpRangeReader()
    arr = ZarrV2Array.open(reader, PHERC0826_COS)
    assert arr.shape[0] > 1000  # real volume, verified 8460 on 2026-11-11
    assert arr.chunks == (32, 32, 32)
    assert arr.compressor and arr.compressor["id"] == "blosc"
    plan = arr.get_region_chunk_plan([(100, 128), (2000, 2048), (2000, 2048)])
    assert len(plan) <= 8  # bounded fetch regardless of volume size
    raw = arr.get_chunk_raw(plan[0])
    assert len(raw) > 0
    # blosc magic header sanity: stored bytes are container-wrapped, not raw pixels
    assert raw[:1] in (b"\x02", b"\x01") or len(raw) != 32**3


def test_live_ome_scale_present():
    reader = HttpRangeReader()
    arr = ZarrV2Array.open(reader, PHERC0826_COS)
    scales = arr.voxel_sizes_um
    assert scales and all(s > 0 for s in scales)


def test_live_p0_probe_pherc0826():
    """End-to-end C1 P0 path: list + coarsest CT chunk + lasagna chunk."""
    report = p0.probe_pherc0826(HttpRangeReader())
    assert report.scroll == "PHerc0826"
    assert report.volume_id == "20250821151701"
    assert report.local_source_volumes is False
    assert "PHerc0826/volumes/" in report.top_prefixes
    assert report.volume_shape[0] > 100
    assert report.lasagna_shape[0] > 1000
    assert report.volume_chunk_bytes > 0
    assert report.lasagna_chunk_bytes > 0
    assert report.bytes_fetched > 0
    assert len(report.volume_plan) <= p0.MAX_PROBE_CHUNKS
    assert len(report.lasagna_plan) <= p0.MAX_PROBE_CHUNKS
