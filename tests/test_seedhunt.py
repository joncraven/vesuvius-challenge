"""Offline tests for vesuvius.seedhunt (no network, no numcodecs needed).

Synthetic stores use FakeRangeReader with compressor=None (CT level-5 on
the real bucket is stored uncompressed, so the decode-free path is the
faithful one) and deliberately MISSING chunks: FakeRangeReader raises on
an unknown key, which proves the LIST-first sparse discipline. Volume and
surface prefixes share ONE reader, as on the real bucket.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from vesuvius import seedhunt as sh
from vesuvius.streaming import FakeRangeReader

SHAPE = (32, 32, 32)
CHUNKS = (16, 16, 16)


def _zarray() -> bytes:
    return json.dumps({
        "zarr_format": 2, "shape": list(SHAPE), "chunks": list(CHUNKS),
        "dtype": "|u1", "compressor": None, "fill_value": 0,
        "order": "C", "filters": None, "dimension_separator": "/",
    }).encode()


def _store_objects(dense: np.ndarray, present: list[tuple[int, int, int]],
                   prefix: str) -> dict[str, bytes]:
    objects = {
        f"{prefix}/5/.zarray": _zarray(),
        f"{prefix}/5/.zattrs": b"{}",
    }
    for (z, y, x) in present:
        objects[f"{prefix}/5/{z}/{y}/{x}"] = dense[
            z * 16:(z + 1) * 16, y * 16:(y + 1) * 16, x * 16:(x + 1) * 16
        ].tobytes()
    return objects


def _reader(surface: np.ndarray, ct: np.ndarray,
            present: list[tuple[int, int, int]]) -> FakeRangeReader:
    objs: dict[str, bytes] = {}
    objs.update(_store_objects(surface, present, "S"))
    objs.update(_store_objects(ct, present, "V"))
    return FakeRangeReader(objs)


PRESENT = [(z, y, x) for z in (0, 1) for y in (0, 1) for x in (0, 1)]


def _solid_blob() -> np.ndarray:
    a = np.zeros(SHAPE, dtype=np.uint8)
    a[16:32, 0:16, 0:16] = 1
    return a


def test_hunt_finds_blob_and_maps_fullres():
    dense = _solid_blob()
    reader = _reader(dense, dense, PRESENT)
    report = sh.hunt(reader, "V", "S", top=4, nms_radius=30.0)
    assert report.seeds, "expected at least one seed over the solid blob"
    s = report.seeds[0]
    assert s.window_solid == 256  # the fully-solid 16x16 window
    z, y, x = s.l5
    # scale defaults to 2**level = 32 (level 5), centre offset scale//2
    assert s.fullres_seed_xyz == (x * 32 + 16, y * 32 + 16, z * 32 + 16)


def test_sparse_discipline_never_gets_missing_keys():
    dense = _solid_blob()
    reader = _reader(dense, dense, PRESENT)
    sh.hunt(reader, "V", "S", top=1)
    got = {key for (key, _s, _e) in reader.requests}
    for key in got:
        assert key in reader.objects  # FakeRangeReader raised on any 404 key


def test_occupancy_gate_kills_surface_without_ct():
    """Surface predicts a sheet but CT is empty there -> no seeds (black-render trap)."""
    surf = _solid_blob()
    ct = np.zeros(SHAPE, dtype=np.uint8)
    reader = _reader(surf, ct, PRESENT)
    report = sh.hunt(reader, "V", "S", top=4)
    assert report.seeds == []


def test_nms_and_exclusion_spread_seeds():
    dense = np.zeros(SHAPE, dtype=np.uint8)
    dense[16:32, 0:16, 0:16] = 1        # blob A (upper z, small y/x)
    dense[0:16, 16:32, 16:32] = 1       # blob B (lower z, far y/x)
    reader = _reader(dense, dense, PRESENT)
    rep = sh.hunt(reader, "V", "S", top=4, nms_radius=30.0)
    zs = sorted({s.l5[0] for s in rep.seeds})
    assert len(zs) == 2, "expected one seed per blob"
    a = max((s.l5 for s in rep.seeds), key=lambda t: t[0])  # blob A's z
    reader2 = _reader(dense, dense, PRESENT)
    rep2 = sh.hunt(reader2, "V", "S", top=4, nms_radius=30.0,
                   excluded=[(a, 42.0)])
    assert {s.l5[0] for s in rep2.seeds} == {zs[0]}


def test_parse_exclusion_and_cli_shape():
    (pos, r) = sh.parse_exclusion("32,115,113:42")
    assert pos == (32, 115, 113) and r == 42.0
    with pytest.raises(Exception):
        sh.parse_exclusion("nope")


def test_report_json_roundtrip():
    dense = _solid_blob()
    reader = _reader(dense, dense, PRESENT)
    report = sh.hunt(reader, "V", "S", top=2)
    payload = json.dumps(report.as_dict())  # must be serialisable
    d = json.loads(payload)
    assert d["bytes_fetched"] == report.bytes_fetched
    assert d["surface_shape"] == list(SHAPE)
