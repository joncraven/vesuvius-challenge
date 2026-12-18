"""Offline tests for the Vesuvius prize-pursuit components (plan C1-C6).

Everything here runs without network or GPU: S3 transport is exercised
through FakeRangeReader against recorded-shaped metadata (verified live
2026-11-11 against s3://vesuvius-challenge-open-data), tifxyz through
temp-dir TIFFs, screening/validation/evidence through synthetic renders.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import tifffile

from vesuvius import evidence as ev
from vesuvius import p0 as p0
from vesuvius import screening as sc
from vesuvius import tifxyz as tx
from vesuvius import validation as va
from vesuvius.streaming import (
    FakeRangeReader,
    S3StreamError,
    ZarrV2Array,
    chunk_index_for_coord,
    chunk_key,
    chunks_for_region,
    parse_list_objects,
)

# ---------------------------------------------------------------- C1 streaming


# .zarray body copied verbatim (shape reduced) from PHerc0826_cos.ome.zarr/1
# fetched live 2026-11-11; keeps the real dtype/compressor/separator combo.
PHERC0826_ZARRAY = {
    "shape": [128, 256, 256],
    "chunks": [32, 32, 32],
    "dtype": "|u1",
    "fill_value": 0,
    "order": "C",
    "filters": None,
    "dimension_separator": "/",
    "compressor": {"id": "blosc", "cname": "lz4", "clevel": 5, "shuffle": 1, "blocksize": 0},
    "zarr_format": 2,
}
OME_ATTRS = {
    "multiscales": [
        {
            "version": "0.4",
            "name": "cos",
            "axes": [{"name": a, "type": "space", "unit": "pixel"} for a in ("z", "y", "x")],
            "datasets": [
                {
                    "path": "1",
                    "coordinateTransformations": [{"type": "scale", "scale": [2.0, 2.0, 2.0]}],
                }
            ],
        }
    ]
}


def make_fake_volume(prefix: str = "PHercTEST/volumes/x.ome.zarr/1") -> tuple[FakeRangeReader, str]:
    objs: dict[str, bytes] = {
        prefix + "/.zarray": json.dumps(PHERC0826_ZARRAY).encode(),
        prefix + "/.zattrs": json.dumps(OME_ATTRS).encode(),
    }
    rng = np.random.default_rng(42)
    for z in range(4):
        for y in range(8):
            for x in range(8):
                objs[chunk_key(prefix, (z, y, x), "/")] = rng.bytes(32 * 32 * 32)
    return FakeRangeReader(objs), prefix


def test_zarr_open_and_metadata():
    reader, prefix = make_fake_volume()
    arr = ZarrV2Array.open(reader, prefix)
    assert arr.shape == (128, 256, 256)
    assert arr.chunks == (32, 32, 32)
    assert arr.dtype_str == "|u1"
    assert arr.numpy_dtype() == "uint8"
    assert arr.separator == "/"
    assert arr.compressor == PHERC0826_ZARRAY["compressor"]
    assert arr.voxel_sizes_um == [2.0, 2.0, 2.0]


def test_zarr_open_rejects_v3():
    bad = dict(PHERC0826_ZARRAY, zarr_format=3)
    reader = FakeRangeReader({"a/.zarray": json.dumps(bad).encode(), "a/.zattrs": b"{}"})
    with pytest.raises(S3StreamError, match="zarr_format"):
        ZarrV2Array.open(reader, "a")


def test_zarr_open_inherits_parent_ome_attrs():
    # real buckets (PHerc0826) put multiscales on the .ome.zarr root, not
    # the level dir — the opener must still resolve voxel scales.
    level = "V/volumes/x.ome.zarr/1"
    reader = FakeRangeReader(
        {
            level + "/.zarray": json.dumps(PHERC0826_ZARRAY).encode(),
            level + "/.zattrs": b"{}",
            "V/volumes/x.ome.zarr/.zattrs": json.dumps(OME_ATTRS).encode(),
        }
    )
    arr = ZarrV2Array.open(reader, level)
    assert arr.voxel_sizes_um == [2.0, 2.0, 2.0]


def test_chunk_math():
    assert chunk_index_for_coord(0, 32) == 0
    assert chunk_index_for_coord(31, 32) == 0
    assert chunk_index_for_coord(32, 32) == 1
    assert chunk_key("p/1", (1, 2, 3), "/") == "p/1/1/2/3"
    assert chunk_key("p/1/", (0, 0, 0), ".") == "p/1/0.0.0"


def test_chunks_for_region_exact():
    # tiny region inside one chunk
    plan = chunks_for_region((128, 256, 256), (32, 32, 32), [(10, 12), (100, 108), (200, 210)])
    assert plan == [(0, 3, 6)]
    # spanning chunk boundaries: rows 30..34 -> chunks 0,1 on axis1
    plan = chunks_for_region((128, 256, 256), (32, 32, 32), [(0, 1), (30, 34), (0, 1)])
    assert plan == [(0, 0, 0), (0, 1, 0)]
    # whole volume -> 4*8*8 chunks
    plan = chunks_for_region((128, 256, 256), (32, 32, 32), [(0, 128), (0, 256), (0, 256)])
    assert len(plan) == 4 * 8 * 8
    # empty region -> nothing, no downloads
    assert chunks_for_region((128, 256, 256), (32, 32, 32), [(5, 5), (0, 10), (0, 10)]) == []
    # clipped out-of-range
    assert chunks_for_region((128, 256, 256), (32, 32, 32), [(-100, 1), (0, 1), (0, 1)]) == [(0, 0, 0)]


def test_get_region_fetches_only_needed_chunks():
    reader, prefix = make_fake_volume()
    arr = ZarrV2Array.open(reader, prefix)
    region = [(4, 8), (4, 8), (4, 8)]
    chunks = arr.get_region(region)
    assert set(chunks) == {(0, 0, 0)}
    fetches = [k for k, s, e in reader.requests if k.endswith(("0/0/0", ".zarray", ".zattrs"))]
    assert fetches == [prefix + "/.zarray", prefix + "/.zattrs", chunk_key(prefix, (0, 0, 0), "/")]
    # never touched other chunks
    assert all(k.endswith((".zarray", ".zattrs")) or k.endswith("0/0/0") for k, _, _ in reader.requests)


def test_chunk_index_out_of_range():
    reader, prefix = make_fake_volume()
    arr = ZarrV2Array.open(reader, prefix)
    with pytest.raises(S3StreamError):
        arr.get_chunk_raw((4, 0, 0))


def test_parse_list_objects_live_shape():
    body = (
        b'<?xml version="1.0" encoding="UTF-8"?>\n'
        b'<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
        b"<Prefix>PHerc0009B/</Prefix>"
        b"<Contents><Key>PHerc0009B/LICENSE.txt</Key></Contents>"
        b"<Contents><Key>PHerc0009B/photos/a.jpg</Key></Contents>"
        b"<CommonPrefixes><Prefix>PHerc0009B/photos/</Prefix></CommonPrefixes>"
        b"<CommonPrefixes><Prefix>PHerc0009B/volumes/</Prefix></CommonPrefixes>"
        b"</ListBucketResult>"
    )
    keys, prefixes = parse_list_objects(body)
    assert keys == ["PHerc0009B/LICENSE.txt", "PHerc0009B/photos/a.jpg"]
    assert prefixes == ["PHerc0009B/photos/", "PHerc0009B/volumes/"]


def test_fake_reader_range_semantics():
    reader = FakeRangeReader({"k": bytes(range(100))})
    assert reader.get("k", 10, 19) == bytes(range(10, 20))  # inclusive end, S3-style
    assert reader.get("k") == bytes(range(100))
    with pytest.raises(S3StreamError):
        reader.get("missing")


# ------------------------------------------------------------------ C2 tifxyz


def write_patch(
    root: Path,
    name: str = "patch.tifxyz",
    x=None,
    y=None,
    z=None,
    mask=None,
    meta: dict | None = None,
) -> Path:
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    g = np.zeros((4, 4), dtype=np.float32)
    tifffile.imwrite(str(d / "x.tif"), x if x is not None else g + np.arange(4, dtype=np.float32))
    tifffile.imwrite(str(d / "y.tif"), y if y is not None else g + np.arange(4, dtype=np.float32)[:, None])
    tifffile.imwrite(str(d / "z.tif"), z if z is not None else g + 10.0)
    if mask is not None:
        tifffile.imwrite(str(d / "mask.tif"), mask)
    if meta is not None:
        (d / "meta.json").write_text(json.dumps(meta, indent=4) + "\n", encoding="utf-8")
    return d


def test_validity_rule_z_le_zero(tmp_path):
    z = np.full((4, 4), 5.0, dtype=np.float32)
    z[1, 1] = 0.0  # loader invalidates z<=0
    p = tx.load_patch(write_patch(tmp_path, z=z))
    assert not p.valid[1, 1]
    assert p.valid.sum() == 15


def test_validity_rule_x_sentinel_and_partial(tmp_path):
    x = np.full((4, 4), 3.0, dtype=np.float32)
    x[2, 2] = -1.0  # classic sentinel
    p = tx.load_patch(write_patch(tmp_path, x=x))
    assert not p.valid[2, 2]
    rep = tx.lint_patch(p)
    assert any(f.code == "partial-sentinel" for f in rep.findings) is False  # x sentinel = clean invalid


def test_validity_rule_nan_not_invalid_by_loader(tmp_path):
    # IEEE: C++ 'z <= 0' is false for NaN, so the loader KEEPS NaN vertices;
    # our lint flags them separately instead.
    z = np.full((4, 4), 5.0, dtype=np.float32)
    z[0, 0] = np.nan
    p = tx.load_patch(write_patch(tmp_path, z=z))
    assert p.valid[0, 0]  # kept by loader semantics...
    rep = tx.lint_patch(p)
    assert any(f.code == "nan-vertices" and f.severity == "error" for f in rep.findings)


def test_mask_rule_block_min(tmp_path):
    # 8x8 mask over 4x4 grid, integer upscale: ONE dark pixel kills the block
    mask = np.full((8, 8), 255, dtype=np.uint8)
    mask[3, 3] = 0  # maps to grid cell (1,1)
    p = tx.load_patch(write_patch(tmp_path, mask=mask))
    assert p.valid[1, 1] is np.False_
    assert p.valid[0, 0]
    rep = tx.lint_patch(p)
    assert rep.ok


def test_stale_bbox_detected_and_fixed(tmp_path):
    stale = {"bbox": [[0, 0, 999], [3, 3, 1001]]}  # z-range wildly wrong (villa #1272 class)
    d = write_patch(tmp_path, meta=stale)
    p = tx.load_patch(d)
    rep = tx.lint_patch(p)
    finding = next(f for f in rep.findings if f.code == "stale-bbox")
    assert finding.severity == "error"
    assert not rep.ok
    changed = tx.fix_bbox(p)
    assert changed
    rep2 = tx.lint_patch(tx.load_patch(d))
    assert rep2.ok


def test_save_patch_atomic_and_recomputes_bbox(tmp_path):
    d = write_patch(tmp_path, meta={"bbox": [[-1e9, -1e9, -1e9], [1e9, 1e9, 1e9]]})
    p = tx.load_patch(d)
    tx.save_patch(p)
    meta = json.loads((d / "meta.json").read_text())
    assert meta["bbox"][0][2] == pytest.approx(10.0)
    assert not (d / "meta.json.tmp").exists()


def test_grid_spacing(tmp_path):
    p = tx.load_patch(write_patch(tmp_path))  # unit grid
    assert p.grid_spacing() == pytest.approx(1.0)


def test_window_size_gate():
    # 250 px at 4 um = 1.0 mm > 0.5 mm -> error
    f = tx.check_window_size_mm(250, 4.0)
    assert f is not None and f.severity == "error"
    assert tx.check_window_size_mm(100, 4.0) is None  # exactly 0.4mm
    w = tx.check_window_size_mm(100, None)
    assert w is not None and w.severity == "warning"


def test_overlap_gate():
    assert tx.check_no_overlap([(0, 10)], [(10, 20)]) is None
    f = tx.check_no_overlap([(0, 10)], [(9, 20)])
    assert f is not None and f.code == "train-predict-overlap"


def test_lint_shape_mismatch(tmp_path):
    d = write_patch(tmp_path)
    tifffile.imwrite(str(d / "y.tif"), np.zeros((5, 5), dtype=np.float32))
    rep = tx.lint_patch(tx.load_patch(d))
    assert any(f.code == "grid-shape-mismatch" and f.severity == "error" for f in rep.findings)


# --------------------------------------------------------------- C4 screening


def letter_field(n_letters: int = 12, size: int = 96, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    img = np.zeros((size, size), dtype=np.float64)
    placed = 0
    attempts = 0
    while placed < n_letters and attempts < 500:
        attempts += 1
        r, c = rng.integers(8, size - 16, 2)
        blob = np.zeros((9, 6))
        blob[1:-1, 1:-1] = 1.0  # mid-size compact component ~ letter-sized
        img[r : r + 9, c : c + 6] = np.maximum(img[r : r + 9, c : c + 6], blob)
        placed += 1
    return img


def test_score_patch_counts_letter_like_components():
    img = letter_field(12)
    s = sc.score_patch(img, um_per_px=4.0)
    assert s.component_count >= 10
    assert s.letter_like_count >= 10
    assert s.meets_bar()  # 10 letters in 96px*4um = 0.384mm -> 0.0147 cm2 <= 4 cm2
    assert s.score > 0.1


def test_score_patch_silent_on_flat():
    s = sc.score_patch(np.zeros((64, 64)), um_per_px=4.0)
    assert s.score == 0.0
    assert not s.meets_bar()


def test_screen_render_windows_and_ranking():
    big = np.zeros((256, 256))
    big[10:19, 200:206] = 1.0  # one letter blob, bottom-right-ish
    big[100:109, 100:106] = 1.0
    res = sc.screen_render(big, um_per_px=4.0, volume="PHercTEST", window_side_px=64)
    assert len(res.scores) == 16  # 4x4 non-overlapping windows
    top = res.ranked(1)[0]
    assert top.col_start == 192 or top.col_start == 96
    area = top.area_cm2
    assert area == pytest.approx((64 * 4 / 10000.0) ** 2)


def test_screen_render_rejects_partial_windows():
    res = sc.screen_render(np.ones((70, 70)), um_per_px=2.0, volume="t", window_side_px=64)
    assert len(res.scores) == 1


def test_area_cm2_metric_exact():
    s = sc.PatchScore(row_start=0, col_start=0, side_px=1000, um_per_px=10.0, ink_mass=0, local_contrast=0, component_count=0, letter_like_count=0)
    assert s.area_cm2 == pytest.approx(1.0)


# --------------------------------------------------------------- C5 validation


def test_heldout_split_disjoint_and_covers():
    folds = va.heldout_split(100, n_folds=4)
    assert len(folds) == 4
    for train, predict in folds:
        assert va.audit_split(train, predict) is None
        total = sum(hi - lo for lo, hi in train + predict)
        assert total == 100


def test_negative_control_audit_requires_windows():
    with pytest.raises(ValueError):
        va.negative_control_audit([], um_per_px=4.0)


def test_negative_control_silent_on_noise():
    rng = np.random.default_rng(1)
    controls = [rng.random((64, 64)) * 0.02 for _ in range(5)]
    rep = va.negative_control_audit(controls, um_per_px=4.0)
    assert rep.silent and rep.n_controls == 5


def test_negative_control_fires_on_false_positive():
    # a detector scoring inkless controls as letters must NOT certify silent
    controls = [letter_field(12) for _ in range(3)]
    rep = va.negative_control_audit(controls, um_per_px=4.0)
    assert not rep.silent


def test_validate_candidate_fails_closed():
    s = sc.score_patch(letter_field(12), um_per_px=4.0)
    verdict = va.validate_candidate(s)  # no split, no control
    assert not verdict.passed
    names = {c["name"]: c["passed"] for c in verdict.checks}
    assert names["prize-bar-proxy"] and not names["train-predict-overlap"] and not names["negative-control"]


def test_validate_candidate_passes_with_full_evidence():
    s = sc.score_patch(letter_field(12), um_per_px=4.0)
    folds = [(train, pred) for train, pred in va.heldout_split(96)]
    controls = va.negative_control_audit([np.zeros((64, 64)) for _ in range(3)], um_per_px=4.0)
    verdict = va.validate_candidate(s, split_audit=folds, control_report=controls)
    assert verdict.passed


# ---------------------------------------------------------------- C6 evidence


def make_candidate_kit_inputs(tmp_path):
    d = write_patch(tmp_path)  # unit spacing
    img = letter_field(12)
    meta = ev.RenderMetadata(volume="PHercTEST", um_per_px=4.0, is_first_letters_candidate=True)
    s = sc.score_patch(img, um_per_px=4.0)
    folds = va.heldout_split(96)
    controls = va.negative_control_audit([np.zeros((64, 64)) for _ in range(3)], um_per_px=4.0)
    verdict = va.validate_candidate(s, split_audit=folds, control_report=controls)
    return d, img, meta, verdict


def test_embargo_blocks_publish_not_build(tmp_path):
    mesh, img, meta, verdict = make_candidate_kit_inputs(tmp_path)
    kit = ev.build_first_letters_kit(tmp_path / "kit", mesh, img, meta, verdict)
    assert kit.verify()
    with pytest.raises(ev.EmbargoViolation):
        ev.build_first_letters_kit(tmp_path / "pub", mesh, img, meta, verdict, publish=True)
    meta.release_approved = True
    kit2 = ev.build_first_letters_kit(tmp_path / "pub2", mesh, img, meta, verdict, publish=True)
    assert kit2.verify()


def test_kit_requires_passed_verdict(tmp_path):
    mesh, img, meta, verdict = make_candidate_kit_inputs(tmp_path)
    verdict.checks.append({"name": "extra", "passed": False, "detail": "injected failure"})
    with pytest.raises(ValueError, match="C5-passed"):
        ev.build_first_letters_kit(tmp_path / "kit", mesh, img, meta, verdict)


def test_row_overlay_never_overwrites_ink():
    img = letter_field(12)
    overlay, spec = ev.row_overlay(img, line_pitch_px=8)
    ink = ev._ink_mask(img)
    # every inked pixel keeps its value; marks are sentinel (above render max)
    assert np.array_equal(overlay[ink], img[ink])
    assert (overlay[~ink] <= img.max() + 1.0).all()
    assert spec["ink_px_overwritten"] == 0
    assert len(spec["baseline_rows"]) >= 1


def test_row_overlay_rejects_bad_pitch():
    with pytest.raises(ValueError):
        ev.row_overlay(letter_field(4), line_pitch_px=0)


def test_letter_dimensions_derived_from_geometry():
    img = letter_field(12)
    dims = ev.letter_dimensions(img, um_per_px=10.0)
    assert dims["n_letter_like"] >= 10
    for l in dims["letters"]:
        assert abs(l["h_mm"] - l["h_px"] * 10.0 / 1000.0) < 1e-9
    with pytest.raises(ValueError):
        ev.letter_dimensions(np.zeros((32, 32)), um_per_px=10.0)


def test_kit_files_paired_and_manifested(tmp_path):
    mesh, img, meta, verdict = make_candidate_kit_inputs(tmp_path)
    kit = ev.build_first_letters_kit(tmp_path / "kit", mesh, img, meta, verdict)
    stem = mesh.name
    assert (kit.root / f"{stem}.tif").is_file()  # image name == mesh name
    assert (kit.root / "embargo.json").is_file()
    assert (kit.root / "letter_dimensions_mm.json").is_file()
    readme = (kit.root / "README.md").read_text()
    assert "negative-control" in readme  # evidence embedded verbatim
    manifest = json.loads((kit.root / "MANIFEST.json").read_text())
    assert {e["path"] for e in manifest["files"]} >= {f"{stem}.tif", "README.md", "embargo.json"}
    assert kit.verify()


def test_kit_manifest_detects_tampering(tmp_path):
    mesh, img, meta, verdict = make_candidate_kit_inputs(tmp_path)
    kit = ev.build_first_letters_kit(tmp_path / "kit", mesh, img, meta, verdict)
    victim = kit.root / "README.md"
    victim.write_text("tampered")
    assert not kit.verify()


def test_scale_bar_geometry(tmp_path):
    # at 10 um/px a 1 cm bar must be exactly 1000 px on a wide render
    img = np.zeros((200, 1200))
    mesh, _, meta, verdict = make_candidate_kit_inputs(tmp_path)
    meta.um_per_px = 10.0
    s = sc.score_patch(img, um_per_px=10.0)
    verdict2 = va.CandidateVerdict(candidate=s.as_dict(), checks=[{"name": "x", "passed": True, "detail": ""}])
    kit = ev.build_first_letters_kit(tmp_path / "kit", mesh, img, meta, verdict2)
    out = tifffile.imread(str(kit.root / f"{mesh.name}.tif"))
    bar = out[-9:-4, 4:1004]
    assert (bar > 0).all()
    assert out[-9:-4, 1010:].max(initial=0) == 0


def test_p2c_drill_pass_to_filing_end_to_end(tmp_path):
    """The P2c drill as an offline test: freeze the kit from a passing
    verdict, run the registry clock pass -> freeze -> G11 -> G10, and
    prove the built kit is self-contained (frozen mesh, overlay spec,
    derived dims, manifest verifies)."""
    from vesuvius.filer import FilingRegistry

    mesh, img, meta, verdict = make_candidate_kit_inputs(tmp_path)
    kit_dir = tmp_path / "kits" / "fl" / "drill-01"
    kit = ev.build_first_letters_kit(kit_dir, mesh, img, meta, verdict,
                                     line_pitch_px=16, filing_id="drill-01")
    assert kit.verify()  # every frozen artifact hashes against the manifest
    assert (kit.root / "mesh" / mesh.name / "x.tif").is_file()  # mesh frozen in
    spec = json.loads((kit.root / "row_overlay.json").read_text())
    assert spec["ink_px_overwritten"] == 0
    # the overlay's ink guarantee, verified on the shipped render: over the
    # body (above the appended scale-bar margin) every inked pixel survives
    out = tifffile.imread(str(kit.root / f"{mesh.name}.tif"))
    ink = ev._ink_mask(img)
    assert np.array_equal(out[:img.shape[0]][ink], img[ink])
    dims = json.loads((kit.root / "letter_dimensions_mm.json").read_text())
    assert dims["median_letter_mm"]["h"] > 0

    reg = FilingRegistry()
    reg.record_pass("drill-01", "2027-01-05T00:00:00+00:00", volume=meta.volume)
    reg.record_kit_frozen("drill-01", "drill-01", str(kit_dir), "2027-01-05T06:00:00+00:00")
    reg.record_g11("drill-01", "2027-01-06T00:00:00+00:00")
    entry = reg.close_filing("drill-01", "2027-01-06T12:00:00+00:00")
    assert entry.within_72h() is True
    rep = va and entry.as_dict()  # registry-derived, never typed
    assert rep["within_72h"] is True


# ---------------------------------------------------------------- P0 S3 probe


def make_fake_p0_bucket() -> FakeRangeReader:
    """Recorded-shaped PHerc0826 layout (live 2026-12-04), tiny chunk payloads."""
    vol_level = p0.VOLUME_ZARR.rstrip("/") + "/" + p0.VOLUME_LEVEL
    las_level = p0.LASAGNA_COS
    vol_zarray = {
        "shape": [529, 256, 256],
        "chunks": [128, 128, 128],
        "dtype": "|u1",
        "fill_value": 0,
        "order": "C",
        "filters": None,
        "dimension_separator": "/",
        "compressor": None,
        "zarr_format": 2,
    }
    vol_root_attrs = {
        "multiscales": [
            {
                "version": "0.4",
                "name": "/",
                "axes": [{"name": a, "type": "space"} for a in ("z", "y", "x")],
                "datasets": [
                    {
                        "path": "5",
                        "coordinateTransformations": [
                            {"type": "scale", "scale": [32.0, 32.0, 32.0]}
                        ],
                    }
                ],
            }
        ]
    }
    objs: dict[str, bytes] = {
        vol_level + "/.zarray": json.dumps(vol_zarray).encode(),
        vol_level + "/.zattrs": b"{}",
        p0.VOLUME_ZARR.rstrip("/") + "/.zattrs": json.dumps(vol_root_attrs).encode(),
        las_level + "/.zarray": json.dumps(PHERC0826_ZARRAY).encode(),
        las_level + "/.zattrs": json.dumps(OME_ATTRS).encode(),
        p0.LASAGNA_COS.rsplit("/", 1)[0] + "/.zattrs": json.dumps(OME_ATTRS).encode(),
        p0.SCROLL + "/photos/PHerc0826_mask.png": b"png",
    }
    rng = np.random.default_rng(7)
    objs[chunk_key(vol_level, (0, 0, 0), "/")] = rng.bytes(64)
    objs[chunk_key(las_level, (0, 0, 0), "/")] = rng.bytes(96)
    return FakeRangeReader(objs)


def test_p0_constants_keep_g5_volume():
    assert p0.SCROLL == "PHerc0826"
    assert p0.VOLUME_ID == "20250821151701"
    assert p0.VOLUME_ID in p0.VOLUME_ZARR
    assert p0.TOY_URL.startswith("https://scrollprize.org/get_started")
    assert "from-ct-scan-to-ancient-text" in p0.FL_WORKFLOW_URL


def test_p0_probe_lists_prefixes_and_bounded_chunks():
    reader = make_fake_p0_bucket()
    report = p0.probe_pherc0826(reader)
    assert report.scroll == "PHerc0826"
    assert "PHerc0826/photos/" in report.top_prefixes
    assert "PHerc0826/volumes/" in report.top_prefixes
    assert report.volume_shape[0] > 100
    assert report.lasagna_shape == (128, 256, 256)
    assert len(report.volume_plan) <= p0.MAX_PROBE_CHUNKS
    assert len(report.lasagna_plan) <= p0.MAX_PROBE_CHUNKS
    assert report.volume_chunk_bytes == 64
    assert report.lasagna_chunk_bytes == 96
    assert report.bytes_fetched > 0
    assert report.local_source_volumes is False
    assert report.voxel_scale == [32.0, 32.0, 32.0]
    assert len(reader.requests) < 30


def test_p0_probe_uses_named_volume_and_lasagna_keys():
    reader = make_fake_p0_bucket()
    p0.probe_pherc0826(reader)
    keys_hit = {k for k, _s, _e in reader.requests}
    assert any(k.endswith("/.zarray") and p0.VOLUME_LEVEL in k for k in keys_hit)
    assert any("PHerc0826_cos.ome.zarr/1/.zarray" in k for k in keys_hit)
