"""P2b live-night tests — offline seams only (no S3, no torch needed).

The live chain (S3 stream, VC3D subprocesses, torch panel) is exercised by
the nightly cron itself; these tests lock the pure decisions the live
driver makes: window picking, control picking, render normalisation, and
the FAILED-night bookkeeping the streak metric depends on.
"""

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vesuvius.nightly import FAILED, NO_PASS, NightlyRun, append_night, current_streak  # noqa: E402
import vesuvius.nightly_live as nl  # noqa: E402


def test_escalation_windows_prefer_bar_hits_then_ink_mass():
    arr = np.zeros((512, 512))
    arr[300:428, 100:228] = 0.9          # ink-mass leader block
    top = [{"row_start": 0, "col_start": 0, "score": 0.91, "letter_like_count": 29},
           {"row_start": 128, "col_start": 128, "score": 0.40, "letter_like_count": 3}]
    wins = nl.pick_escalation_windows(arr, top)
    assert wins[0] == (0, 0)              # proxy >= 0.8 bar first
    assert (384, 0) in wins or any(w[0] == 256 or 256 <= w[0] <= 384 for w in wins)
    assert len(wins) <= nl.MAX_TILES_PER_PATCH


def test_control_windows_fall_back_to_least_inked():
    arr = np.full((512, 512), 0.5)        # nowhere strictly inkless
    arr[0:128, 0:128] = 0.01              # least-inked block
    ctrls = nl.pick_control_windows(arr, n=4)
    assert ctrls == [(0, 0)]              # strict-inkless block wins even at < n
    assert len(ctrls) == 1
    arr2 = np.full((512, 512), 0.5)
    arr2[256:384, 256:384] = 0.0          # strictly inkless block
    assert nl.pick_control_windows(arr2, n=4) == [(256, 256)]


def test_silent_scorer_passes_panel_probabilities_through():
    # validation.negative_control_audit calls the scorer as f(window) — 1 arg
    assert nl._silent_scorer(0.42) == 0.42


def test_targets_declare_hunt_policy():
    # FL2 volume must never auto-hunt while the Owner AXIS/SWITCH ask is open
    assert nl.TARGETS["PHerc0483B"]["new_hunts_allowed"] is False
    assert nl.TARGETS["PHerc0826"]["new_hunts_allowed"] is True
    # committed footprints are excluded from every hunt
    assert [32, 115, 113] in nl.FOOTPRINTS["PHerc0483B"]["cells"]  # p01
    assert [5, 240, 92] in nl.FOOTPRINTS["PHerc0826"]["cells"]     # p01


def test_failed_night_resets_streak_live_path(tmp_path):
    state = tmp_path / "nightly_state.json"
    for day in ("2027-01-04", "2027-01-05"):
        append_night(state, NightlyRun(date=day, volume="PHerc0483B",
                                       detector="nightly_live", status=NO_PASS))
    append_night(state, NightlyRun(date="2027-01-06", volume="PHerc0483B",
                                   detector="nightly_live", status=FAILED))
    assert current_streak(state, "PHerc0483B") == 0
    append_night(state, NightlyRun(date="2027-01-07", volume="PHerc0483B",
                                   detector="nightly_live", status=NO_PASS))
    assert current_streak(state, "PHerc0483B") == 1


def test_rescan_report_written(tmp_path):
    # a fully-skipped rescan (no committed artifacts) must still record a night
    import vesuvius.nightly_live as m
    old = m.FL2_DATA
    m.FL2_DATA = tmp_path / "missing"
    try:
        rec = m.night_rescan("PHerc0483B", "2027-01-04", tmp_path / "runs",
                             tmp_path / "nightly_state.json")
    finally:
        m.FL2_DATA = old
    assert rec["status"] in (NO_PASS, "NEGATIVE", FAILED)
    assert (tmp_path / "runs" / "2027-01-04" / "PHerc0483B").is_dir()
def test_largest_valid_crop_finds_rect_on_sparse_mask(tmp_path):
    # regression: the row-AND accumulator must start all-True; with the old
    # all-False init every rectangle had area 0 and every hunt night failed
    # "no usable valid rectangle" even on a well-grown patch.
    import tifffile
    h = w = 20
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    x = 100.0 + xx
    y = 200.0 + yy
    z = np.full((h, w), 5.0)
    # invalidate the first 10 rows of the first 10 columns (L-shape valid mask)
    x[:10, :10] = -1.0
    for name, arr in (("x.tif", x), ("y.tif", y), ("z.tif", z)):
        tifffile.imwrite(tmp_path / name, arr)
    (tmp_path / "meta.json").write_text(json.dumps({"bbox": [[0, 0, 1, 0, 0, 1]]}))
    out = nl.largest_valid_crop(tmp_path, tmp_path / "out", "t")
    p = nl.load_patch(out)
    assert p.valid.all()                       # whatever it picks is fully valid
    assert p.valid.shape in ((10, 20), (20, 10))  # both maximal rects are area-200
    assert p.valid.size >= 20
