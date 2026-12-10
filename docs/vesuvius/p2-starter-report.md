# P2 starter report — what runs today, what remains

Recorded 2026-12-10 on task t_63b61223 (P2a/P2b/P2c kickoff). The plan
is `docs/vesuvius/p2-execution-plan.md`; this is the honest
work-started, not-finished ledger a judge or organizer can verify.

## Verified runnable (offline, this repo)

```
python3.11 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest tests -q          # 69 passed, 3 live-skipped
.venv/bin/python -m vesuvius.nightly --dry-run --state /tmp/nightly.json
.venv/bin/python -m vesuvius.filer --registry <registry.json> --as-of <iso>
```

Evidence from the actual run (2026-12-10, this machine):

- full suite: **69 passed, 3 skipped** (live bucket tests opt-in);
- `nightly --dry-run` prints `{"status": "PASS", "streak": 1,
  "candidates": 1, "verdicts": 1, "total_nights": 1}` — one synthetic
  night through seed → screen → triage → C5 validate → streak record;
- `filer` status line: `filings 1/1 within 72h | violations 0 | open 0
  | progress months 1/4 [OK -- -- --]` against a demo registry + the
  real December kit directory.

## P2a — C4 ink detector (`vesuvius/detector.py`, 8 tests)

Started: the detector seam the whole P2 stack plugs into —
`ProxyDetector` (the honest baseline that runs production tonight),
`TrainedDetector` (checkpoint contract: params + named infer fn;
fails loud, never silently degrades), `train`/`train_arrays` scaffold
lock the checkpoint shape, and `eval_report` composes the C5 gates
(held-out folds + negative-control audit) with per-fold P/R/F1 against
the proxy baseline.

Not started: training on real public fragment labels (scaffold is
model-agnostic by design; the checkpoint swap point is
`INFERENCE_REGISTRY`), and re-running community baselines (cited in
report metadata, not executed — stated honestly in the eval JSON).

## P2b — nightly screening loop (`vesuvius/nightly.py`, 10 tests)

Started: the full night — `run_night` (screen → triage → per-candidate
C5 validate → verdict), `append_night` with retry-safe per-night
records and a recomputed **streak** (consecutive non-FAILED nights —
the 14-night exit metric is a number in `nightly_state.json`, not a
claim), four exhaustive statuses (PASS / NO_PASS / NEGATIVE / FAILED),
and the offline `--dry-run`.

Not started: the cron itself and live S3 nights (window opens
2027-01-04; the FL2 Owner SWITCH/STAY decision picks the volume), and
the kit build on a PASS (evidence kit needs the paired tifxyz mesh —
the loop records `kit_id` and starts the 72 h clock, filing is P2c).

## P2c — First Letters filing (`vesuvius/filer.py`, 9 tests)

Started: `FilingRegistry` (pass → kit audit trail; `within_72h` is
derived, never typed), `check_filing_invariant` (unfiled past 72 h and
retroactively-late filings both violate; wire as the pre-ship gate),
`monthly_progress_tracker` + `monthly_invariant` over the Dec–Mar kits
tree, and the one-screen `--as-of` status line for the monthly form.

Not started: the registry's first real entries — they arrive with the
first real C5 pass (none exists yet; FL2 is a documented multi-patch
negative, which correctly files zero kits).

## What this task deliberately did NOT do

- No training data downloaded, no model trained (labels sourcing is
  the next card's work).
- No live S3 nightly night, no cron installed (window starts
  2027-01-04; running the loop on a locked-volume decision before the
  Owner answer on FL2 would screen the wrong scroll).
- No kit filed, no form clicked (P2c's clock starts at a C5 pass; the
  P1a December Progress HOLD stands, per t_3567c7ce).
- No blocker is cited or introduced for P2a/P2b/P2c.
