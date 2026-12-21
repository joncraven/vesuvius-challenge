"""Offline tests for the P4-W2 crop-only stub + carve-filtered trainer wiring.

No network, no GPU: torch tests skip in the torch-free repo venv (same
convention as test_c4_detector.py). The carve gate, crop contract, patch
planner, CLI refusals, and lineage gate run everywhere.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from vesuvius.p4_carve import CarveGate, ReservedWindowError, load_carve
from vesuvius import p4_infer
from vesuvius.p4_infer import (
    CropTooLargeError,
    SurfaceAtInferenceError,
    infer_crop,
    plan_patches,
    validate_crop_shape,
)
from vesuvius.p4_trainer import (
    InitNotAllowedError,
    TRAIN_REGIONS,
    build_villa_full3d_config,
    lineage_verdict,
    preflight_windows,
)

ROOT = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------ carve gate


@pytest.fixture(scope="module")
def gate() -> CarveGate:
    return CarveGate()


def test_carve_json_covers_13_gp_volumes(gate):
    assert len(gate.gp_scrolls) == 13
    assert "0826" in gate.gp_scrolls and "0268" in gate.gp_scrolls
    assert "0139" not in gate.gp_scrolls  # W1a correction


def test_window_reject_rule_matches_contract(gate):
    # trainer_contract demo from t_44a602ca, replayed exactly:
    assert gate.window_allowed("0826", 0, 1000) is True
    assert gate.window_allowed("PHerc0826", 0, 11280) is False
    assert gate.window_allowed("0826", 11280, 16000) is False
    assert gate.window_allowed("0826", 0, 11279) is True
    # non-GP scrolls are never carved
    assert gate.window_allowed("0139", 0, 999999) is True


def test_same_region_other_resolution_recarves(gate):
    # same physical region at any resolution: highest third of THAT scan
    assert gate.threshold_for("0826", 9000) == 6000  # floor(2*9000/3)
    assert gate.window_allowed("0826", 0, 5999, z_total_slices=9000) is True
    assert gate.window_allowed("0826", 0, 6000, z_total_slices=9000) is False


def test_assert_and_clip(gate):
    gate.assert_window_allowed("0826", 0, 11279)
    with pytest.raises(ReservedWindowError):
        gate.assert_window_allowed("0826", 11000, 12000)
    assert gate.clip_z_hi("0826", 16919) == 11279
    assert gate.clip_z_hi("0139", 26000) == 26000


def test_filter_windows_partition(gate):
    allowed, rejected = gate.filter_windows(
        [("0826", 0, 1000), ("0826", 11280, 12000), ("Paris4", 0, 30000)])
    assert allowed == [("0826", 0, 1000), ("Paris4", 0, 30000)]
    assert rejected[0][0] == ("0826", 11280, 12000)
    assert rejected[0][1] == 11280


def test_train_regions_all_pass_carve_preflight():
    decided = preflight_windows()  # raises ReservedWindowError on offenders
    assert len(decided) == len(TRAIN_REGIONS)
    # and the gate still bites if a clip is lifted:
    lifted = [dict(TRAIN_REGIONS[0])]
    lifted.append({**[r for r in TRAIN_REGIONS if r["scroll"] == "0826"][0],
                   "z_hi": 16919})
    with pytest.raises(ReservedWindowError):
        preflight_windows(lifted)


# ---------------------------------------------------- crop-only contract


def test_crop_contract_caps():
    validate_crop_shape((256, 256, 256), 9.362)  # 2.4 mm — fine
    with pytest.raises(CropTooLargeError):
        validate_crop_shape((257, 257, 257), 9.362)
    with pytest.raises(CropTooLargeError):
        validate_crop_shape((256, 256, 256), 20.0)  # 5.12 mm > 2.5 mm
    with pytest.raises(CropTooLargeError):
        validate_crop_shape((64, 64), 9.362)


def test_plan_patches_pure_geometry():
    plan = plan_patches((64, 64, 64), patch_side=32, overlap=0.5)
    zs = {seg for (seg, _, _) in plan}
    assert (0, 32) in zs and (32, 64) in zs
    # full coverage
    covered = np.zeros((64, 64, 64), dtype=np.int8)
    for (z0, z1), (y0, y1), (x0, x1) in plan:
        covered[z0:z1, y0:y1, x0:x1] += 1
    assert covered.min() >= 1
    # a ragged shape still gets full coverage without any mask input
    plan2 = plan_patches((50, 33, 70), patch_side=32, overlap=0.5)
    cov = np.zeros((50, 33, 70), dtype=np.int8)
    for (z0, z1), (y0, y1), (x0, x1) in plan2:
        cov[z0:z1, y0:y1, x0:x1] += 1
    assert cov.min() == 1


def test_infer_heuristic_end_to_end(tmp_path):
    rng = np.random.default_rng(3)
    cube = rng.integers(0, 255, (48, 48, 48), dtype=np.uint8)
    res = infer_crop(cube, model="heuristic", patch_side=32)
    assert res.ink.shape == cube.shape
    assert res.ink.dtype == np.float32
    assert 0.0 <= res.ink.min() and res.ink.max() <= 1.0
    assert res.n_patches == 8  # 2x2x2 windows


def test_surface_mask_kwarg_instant_fail():
    cube = np.zeros((32, 32, 32), dtype=np.uint8)
    with pytest.raises(SurfaceAtInferenceError):
        infer_crop(cube, model="heuristic", surface_mask=np.ones((32, 32, 32)))
    with pytest.raises(SurfaceAtInferenceError):
        infer_crop(cube, model="heuristic", occupancy=np.zeros(3))
    with pytest.raises(SurfaceAtInferenceError):
        infer_crop(cube, model="heuristic", mesh="something.obj")


def test_cli_refuses_surface_mask_flag(tmp_path):
    """T2 hard rule at the CLI: a surface-mask-supplied call is REFUSED."""
    tif = tmp_path / "cube.tif"
    import tifffile
    tifffile.imwrite(tif, np.zeros((16, 16, 16), dtype=np.uint8))
    r = subprocess.run(
        [sys.executable, "-m", "vesuvius.p4_infer", "--input", str(tif),
         "--out", str(tmp_path / "ink.tif"), "--surface-mask", "s.tif"],
        capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 2
    assert "REFUSED" in r.stderr and "segmentation" in r.stderr.lower()

    r2 = subprocess.run(
        [sys.executable, "-m", "vesuvius.p4_infer", "--input", str(tif),
         "--out", str(tmp_path / "ink.tif")],
        capture_output=True, text=True, cwd=ROOT)
    assert r2.returncode == 0, r2.stderr
    import tifffile
    ink = tifffile.imread(tmp_path / "ink.tif")
    assert ink.shape == (16, 16, 16) and ink.dtype == np.uint8
    prov = json.loads((tmp_path / "ink.provenance.json").read_text())
    assert prov["segmentation_inputs_used"] == []


def test_cli_refuses_oversized_crop(tmp_path):
    import tifffile
    tif = tmp_path / "big.tif"
    tifffile.imwrite(tif, np.zeros((300, 300, 300), dtype=np.uint8))
    r = subprocess.run(
        [sys.executable, "-m", "vesuvius.p4_infer", "--input", str(tif),
         "--out", str(tmp_path / "ink.tif")],
        capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 2 and "REFUSED" in r.stderr


def test_load_zarr_slab_uncompressed(tmp_path):
    """The p4_infer zarr reader against a hand-built uncompressed v2 slab."""
    arr = np.arange(8 * 4 * 4, dtype=np.uint8).reshape(8, 4, 4)
    z = tmp_path / "slab.zarr"
    z.mkdir()
    (z / ".zarray").write_text(json.dumps({
        "zarr_format": 2, "shape": [8, 4, 4], "chunks": [4, 4, 4],
        "dtype": "|u1", "compressor": None, "fill_value": 0,
        "order": "C", "dimension_separator": "/"}))
    for zi in range(2):
        chunk = arr[zi * 4:(zi + 1) * 4]
        sub = z / str(zi) / "0"
        sub.mkdir(parents=True)
        (sub / "0").write_bytes(chunk.tobytes(order="C"))
    back = p4_infer.load_cube(z)
    assert np.array_equal(back, arr)


# ------------------------------------------------------ lineage gate


def test_lineage_verdicts_from_audit():
    assert lineage_verdict("ink_9um") == "ALLOWED"
    assert lineage_verdict("reader-v3") == "ALLOWED"
    assert lineage_verdict("reader-v4") == "ALLOWED"
    assert lineage_verdict("DINOVOL") == "ALLOWED"
    assert lineage_verdict("ATLAS-15k") == "ALLOWED"
    assert lineage_verdict("dino_guided") == "INELIGIBLE"
    assert lineage_verdict("dino_guided_v3") == "INELIGIBLE"
    assert lineage_verdict("scratch") == "SCRATCH"
    with pytest.raises(InitNotAllowedError):
        lineage_verdict("some-unknown-weights")


def test_villa_config_full3d_and_gate_enforced():
    cfg = build_villa_full3d_config()
    assert cfg["mode"] == "full_3d"
    assert cfg["p4_lineage"]["init_verdict"] == "SCRATCH"
    assert all(w["scroll"] not in {"0826", "268"} or
               w["z_hi"] < CarveGate().threshold_for(w["scroll"],
                                                     w["z_total_slices"])
               for w in cfg["p4_reserved_carve"]["training_windows"])
    # INELIGIBLE init is refused at config time
    with pytest.raises(InitNotAllowedError):
        build_villa_full3d_config(init="dino_guided_v3",
                                  checkpoint="/tmp/x.pth")


def test_committed_villa_config_matches_generator():
    committed = json.loads(
        (ROOT / "vesuvius" / "_data" / "p4_villa_full3d.json").read_text())
    fresh = build_villa_full3d_config()
    assert committed == fresh


def test_villa_parser_accepts_config_when_checkout_present():
    """Validate the emitted config against the REAL villa parser if present."""
    villa_src = Path.home() / "tools" / "villa" / "vesuvius" / "src"
    if not (villa_src / "vesuvius" / "ink_detection" / "config.py").exists():
        pytest.skip("villa checkout not present on this box")
    cfg = json.loads(
        (ROOT / "vesuvius" / "_data" / "p4_villa_full3d.json").read_text())
    pytest.importorskip("torch")
    import sys
    sys.path.insert(0, str(villa_src))
    try:
        from vesuvius.ink_detection.config import (
            TrainingConfig, resolve_training_mapping)
    finally:
        sys.path.pop(0)
    canonical = resolve_training_mapping(cfg)  # raises on an invalid config
    assert canonical["mode"] == "full_3d"
    TrainingConfig.from_mapping(cfg)  # full frozen-view construction


# --------------------------------------------------------- smoke trainer


def test_smoke_train_and_weight_lineage_roundtrip(tmp_path):
    torch = pytest.importorskip("torch")
    from vesuvius.p4_trainer import smoke_train
    out = tmp_path / "p4_smoke.pt"
    res = smoke_train(out, steps=4)
    assert out.exists()
    assert res.lineage["init_verdict"] == "SCRATCH"
    # the weight set loads through the p4_infer gate
    blob = p4_infer.load_weight_set(out)
    assert blob["weights_version"] == "p4-full3d-stub-1"
    # and a hand-corrupted verdict is refused (lineage is enforced at load)
    blob["lineage"]["init_verdict"] = "INELIGIBLE"
    torch.save(blob, str(out))
    with pytest.raises(SurfaceAtInferenceError):
        p4_infer.load_weight_set(out)


def test_smoke_train_refuses_ineligible_init():
    pytest.importorskip("torch")
    from vesuvius.p4_trainer import smoke_train
    with pytest.raises(InitNotAllowedError):
        smoke_train(tmp := Path("/tmp/p4_nope.pt"), steps=1,
                    init="dino_guided_v3")
