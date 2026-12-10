"""P2b — the nightly screening loop (schedule row P2b, 2027-01-04 → 02-14).

The exit criterion is *unattended for ≥14 consecutive nights*: one cron
tick per night, one pass per target volume, one honest verdict per
night, and a streak counter that is auditable after the fact rather
than reconstructed from chat. This module is the whole loop as a
callable, with a state file as its only memory.

One night, in order (the same order the FL2 recon used by hand):

1. seeds — from :mod:`vesuvius.seedhunt` when S3 is reachable, else the
   caller-supplied local patch set (the loop must not die on a network
   miss; a local night still exercises the full chain and is labelled
   ``local_only`` in its notes);
2. screen — :func:`vesuvius.screening.screen_render` driven through a
   :class:`vesuvius.detector.BaseDetector` seam, so the proxy runs
   tonight and a trained checkpoint (P2a) drops in unchanged;
3. triage — top windows ranked;
4. validate — every escalated candidate goes through the composite C5
   gate (:func:`vesuvius.validation.validate_candidate`); nothing ships
   on proxy score alone;
5. record — a :class:`NightlyRun` appended to ``nightly_state.json``
   with a ``streak`` field: consecutive non-FAILED nights ending at this
   one. The 14-night exit metric is ``streak >= 14``, a number, not a
   claim.

Statuses are exhaustive: PASS (a candidate cleared C5 — the C6 kit
clock starts), NO_PASS (screened clean, nothing cleared — the
documented-negative path kit #3 is allowed to be), NEGATIVE (the
negative control fired, so no verdict tonight is trustworthy), and
FAILED (the loop itself broke). A FAILED night resets the streak; a
NO_PASS night does not — documented negatives are success for the
prize's negative-search clause, not outages.

``python -m vesuvius.nightly --dry-run`` runs one full synthetic night
offline: no S3, no trained detector, no GPU — the same code path a
judge can run.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from datetime import date as _date
from pathlib import Path

from .detector import BaseDetector, ProxyDetector
from .screening import screen_render, triage
from .validation import heldout_split, negative_control_audit, validate_candidate

NIGHTLY_VERSION = "0.1.0"

PASS = "PASS"
NO_PASS = "NO_PASS"
NEGATIVE = "NEGATIVE"
FAILED = "FAILED"
NIGHT_STATUSES = (PASS, NO_PASS, NEGATIVE, FAILED)

# A night is untrustworthy if the negative control fires: the detector
# cannot certify anything that night (C5 rule, encoded in validation).
DEFAULT_N_FOLDS = 4
DEFAULT_TOP = 5


@dataclass
class NightlyRun:
    """One night's full record — the entry the state file accumulates."""

    date: str
    volume: str
    detector: str
    status: str = NO_PASS
    seeds: list = field(default_factory=list)
    candidates: list = field(default_factory=list)
    verdicts: list = field(default_factory=list)
    kit_id: str | None = None
    streak: int = 0
    notes: list = field(default_factory=list)
    error: str | None = None

    def as_dict(self) -> dict:
        return {
            "nightly_version": NIGHTLY_VERSION,
            "date": self.date,
            "volume": self.volume,
            "detector": self.detector,
            "status": self.status,
            "seeds": self.seeds,
            "candidates": self.candidates,
            "verdicts": self.verdicts,
            "kit_id": self.kit_id,
            "streak": self.streak,
            "notes": self.notes,
            "error": self.error,
        }


def _valid_date(value: str) -> str:
    # Raises ValueError for anything that is not an ISO date; a nightly
    # loop must not silently accumulate mis-keyed entries.
    return _date.fromisoformat(value).isoformat()


def run_night(
    run_date: str,
    volume: str,
    render,
    detector: BaseDetector | None = None,
    controls: list | None = None,
    um_per_px: float = 9.0,
    window_side_px: int = 64,
    top: int = DEFAULT_TOP,
    n_folds: int = DEFAULT_N_FOLDS,
    seeds: list | None = None,
    kit_id: str | None = None,
) -> NightlyRun:
    """Execute one full pass over ``render`` and return the night record.

    ``render`` is a flattened 2-D ink render (the thing the C3 stack
    produces); ``controls`` are known-inkless windows for the C5
    negative-control audit — required, per validation's "never certify
    on nothing" rule. ``kit_id`` is only stamped on a PASS: the kit
    *build* (evidence.build_first_letters_kit, needs the paired tifxyz
    mesh) is the C6 filing step; this loop reports the kit clock, it
    does not click the form.
    """
    det = detector or ProxyDetector()
    run = NightlyRun(date=_valid_date(run_date), volume=volume, detector=det.name,
                     seeds=list(seeds or []))
    if controls is None or len(controls) == 0:
        raise ValueError("run_night requires negative-control windows (C5)")
    try:
        control_report = negative_control_audit(controls, um_per_px)
        run.notes.append(
            f"negative control: {'silent' if control_report.silent else 'FIRED'} "
            f"(worst {control_report.max_score:.4f} vs {control_report.threshold})"
        )
        if not control_report.silent:
            run.status = NEGATIVE
            run.notes.append("control fired: no verdict is trustworthy tonight")
            return run

        result = screen_render(
            render, um_per_px=um_per_px, volume=volume,
            window_side_px=window_side_px,
            scorer=lambda win, upp: det.score(win, upp),
        )
        ranked = triage(result, top=top)
        run.candidates = ranked
        if not ranked:
            run.status = NO_PASS
            run.notes.append("no windows scored; documented negative")
            return run

        split_audit = heldout_split(window_side_px, n_folds=n_folds)
        by_pos = {(s.row_start, s.col_start): s for s in result.scores}
        passed_any = False
        for cand in ranked[:top]:
            score = by_pos.get((cand["row_start"], cand["col_start"]))
            if score is None:
                continue
            verdict = validate_candidate(score, split_audit=split_audit,
                                         control_report=control_report)
            run.verdicts.append(verdict.as_dict())
            passed_any = passed_any or verdict.passed
        run.status = PASS if passed_any else NO_PASS
        if passed_any:
            run.kit_id = kit_id
            run.notes.append("C5 pass: 72 h filing clock starts (see vesuvius.filer)")
        else:
            run.notes.append(f"{len(run.verdicts)} candidates screened, none cleared C5")
    except Exception as exc:  # the loop records its own failures, never dies silent
        run.status = FAILED
        run.error = f"{type(exc).__name__}: {exc}"
        run.notes.append("loop broke; streak resets")
    return run


def append_night(state_path: Path | str, run: NightlyRun) -> dict:
    """Append one night to the state file and return the updated state.

    The file holds ``{"nights": [...], "last_streak": n}``; entries are
    keyed by (date, volume) and a re-run of the same night replaces its
    entry (cron retries must not double-count). ``streak`` on the run is
    recomputed here — consecutive non-FAILED nights for this volume
    ending at this one.
    """
    path = Path(state_path)
    if path.is_file():
        state = json.loads(path.read_text(encoding="utf-8"))
    else:
        state = {"nights": [], "last_streak": 0}
    nights = [n for n in state["nights"]
              if not (n["date"] == run.date and n["volume"] == run.volume)]
    prior_by_date = {n["date"]: n for n in nights}

    run.streak = _compute_streak(prior_by_date, run)
    nights.append(run.as_dict())
    nights.sort(key=lambda n: (n["date"], n["volume"]))
    state["nights"] = nights
    state["last_streak"] = run.streak
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    return state


def _compute_streak(prior_by_date: dict, run: NightlyRun) -> int:
    """Consecutive non-FAILED nights (this volume) ending at ``run``."""
    if run.status == FAILED:
        return 0
    streak = 1
    day = _date.fromisoformat(run.date)
    while True:
        prev = (day - _date.resolution).isoformat()
        entry = prior_by_date.get(prev)
        if entry is None or entry["volume"] != run.volume or entry["status"] == FAILED:
            break
        streak += 1
        day = _date.fromisoformat(prev)
    return streak


def current_streak(state_path: Path | str, volume: str | None = None) -> int:
    """The streak of the most recent recorded night (exit metric reader)."""
    state = json.loads(Path(state_path).read_text(encoding="utf-8"))
    nights = [n for n in state["nights"] if volume is None or n["volume"] == volume]
    return int(nights[-1]["streak"]) if nights else 0


def synthetic_night_inputs():
    """A letter-field render + inkless controls for the offline dry run.

    The render is one 64×64 window holding 12 letter-sized blobs: the
    prize bar is per-window (10 letter-like components inside the
    window), so spreading letters across multiple windows would honestly
    screen as NO_PASS (a real flattened scroll render is what the loop
    is really run against; this fixture is the smallest PASS-capable
    input).
    """
    import numpy as np

    img = np.zeros((64, 64), dtype=np.float64)
    blob = np.zeros((9, 6))
    blob[1:-1, 1:-1] = 1.0
    for r in range(2, 64 - 9, 14):        # 4 rows, generous separation
        for c in range(2, 64 - 6, 20):    # 3 cols: 12 non-touching blobs
            img[r:r + 9, c:c + 6] = np.maximum(img[r:r + 9, c:c + 6], blob)
    controls = [np.zeros((64, 64)) for _ in range(3)]
    return img, controls


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m vesuvius.nightly",
        description="Run one screening night and update the nightly state file.")
    ap.add_argument("--dry-run", action="store_true",
                    help="offline synthetic night: no S3, no trained detector")
    ap.add_argument("--date", default=_date.today().isoformat())
    ap.add_argument("--volume", default="SYNTHETIC")
    ap.add_argument("--state", default="nightly_state.json",
                    help="state json to append to (prod: docs/vesuvius/kits/<month>/nightly_state.json)")
    args = ap.parse_args(argv)

    if not args.dry_run:
        print("nightly: live S3 nights land with the 2027-01-04 window; "
              "use --dry-run to exercise the full offline path", file=sys.stderr)
        return 2
    render, controls = synthetic_night_inputs()
    run = run_night(args.date, args.volume, render, controls=controls,
                    seeds=[[64, 64, 64]])
    state = append_night(args.state, run)
    print(json.dumps({"status": run.status, "streak": run.streak,
                      "candidates": len(run.candidates), "verdicts": len(run.verdicts),
                      "total_nights": len(state["nights"])}, indent=2))
    return 0 if run.status in (PASS, NO_PASS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
