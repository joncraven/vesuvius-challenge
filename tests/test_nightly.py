"""Offline tests for vesuvius.nightly (P2b starter)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from vesuvius import nightly as nl
from vesuvius.nightly import (
    FAILED,
    NEGATIVE,
    NO_PASS,
    PASS,
    append_night,
    current_streak,
    run_night,
    synthetic_night_inputs,
)

CONTROLS = [np.zeros((64, 64)) for _ in range(3)]


def test_run_night_passes_on_letter_field():
    render, controls = synthetic_night_inputs()
    run = run_night("2027-01-04", "PHercTEST", render, controls=controls,
                    seeds=[[64, 64, 64]], kit_id="FL-p01")
    assert run.status == PASS
    assert run.kit_id == "FL-p01"
    assert any(v["passed"] for v in run.verdicts)
    assert run.seeds == [[64, 64, 64]]


def test_run_night_no_pass_on_blank():
    run = run_night("2027-01-04", "PHercTEST", np.zeros((128, 128)),
                    controls=CONTROLS)
    assert run.status == NO_PASS
    assert run.kit_id is None


def test_run_night_negative_when_control_fires():
    # letter-sized blobs on an "inkless" control: the detector fires on
    # known-no-ink material, so no verdict tonight is trustworthy.
    import numpy as np

    loud = np.zeros((64, 64))
    for i in range(4):
        loud[8 + i * 12:15 + i * 12, 8:12] = 1.0
    run = run_night("2027-01-04", "PHercTEST", np.zeros((128, 128)),
                    controls=[loud])
    assert run.status == NEGATIVE
    assert any("FIRED" in n for n in run.notes)


def test_run_night_records_its_own_failure():
    from vesuvius.detector import BaseDetector

    class Boom(BaseDetector):
        name = "boom"

        def score(self, window, um_per_px, **kw):
            raise RuntimeError("model exploded")

    run = run_night("2027-01-04", "PHercTEST", np.zeros((128, 128)),
                    detector=Boom(), controls=CONTROLS)
    assert run.status == FAILED
    assert "model exploded" in (run.error or "")


def test_run_night_requires_controls():
    with pytest.raises(ValueError, match="negative-control"):
        run_night("2027-01-04", "v", np.zeros((64, 64)), controls=[])


def test_run_night_rejects_bad_date():
    with pytest.raises(ValueError):
        run_night("01/04/2027", "v", np.zeros((64, 64)), controls=CONTROLS)


def test_append_night_streak_across_dates(tmp_path):
    state = tmp_path / "nightly_state.json"
    blank = np.zeros((128, 128))
    for day, status in [("2027-01-04", NO_PASS), ("2027-01-05", NO_PASS),
                        ("2027-01-06", FAILED), ("2027-01-07", NO_PASS)]:
        render = blank
        run = run_night(day, "PHercTEST", render, controls=CONTROLS)
        if day == "2027-01-06":
            run.status = FAILED  # simulate a broken loop night
        append_night(state, run)
    nights = json.loads(state.read_text())["nights"]
    assert [n["streak"] for n in nights] == [1, 2, 0, 1]
    assert current_streak(state, "PHercTEST") == 1


def test_append_night_re_run_replaces_same_night(tmp_path):
    state = tmp_path / "nightly_state.json"
    run = run_night("2027-01-04", "PHercTEST", np.zeros((128, 128)),
                    controls=CONTROLS)
    append_night(state, run)
    append_night(state, run)  # cron retry
    data = json.loads(state.read_text())
    assert len(data["nights"]) == 1
    assert data["last_streak"] == 1


def test_streak_counts_fourteen_nights(tmp_path):
    state = tmp_path / "nightly_state.json"
    blank = np.zeros((128, 128))
    from datetime import date, timedelta

    day = date(2027, 1, 4)
    for _ in range(14):
        append_night(state, run_night(day.isoformat(), "PHercTEST", blank,
                                      controls=CONTROLS))
        day += timedelta(days=1)
    assert current_streak(state) == 14  # the P2b exit metric is a number


def test_dry_run_cli(tmp_path, capsys):
    rc = nl.main(["--dry-run", "--state", str(tmp_path / "s.json"),
                  "--date", "2027-01-04"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] in (PASS, NO_PASS)
    assert out["total_nights"] == 1
