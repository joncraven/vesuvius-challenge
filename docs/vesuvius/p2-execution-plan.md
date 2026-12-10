# P2 execution plan — P2a / P2b / P2c

Drafted 2026-12-09 on task t_63b61223. Starter code for all three
rows landed 2026-12-10 on the same task — verified runnable state in
`p2-starter-report.md`. Implements the three P2 rows
of `prize-execution-schedule.md` that are marked *Not started* on
`latin-audiobooks/vesuvius/index.html`. No blockers cited for any of the
three; this doc is the entry point for the 2026-12-15 → 2027-03-20 window.

## Scope

Three items, three modules, three starter deliverables. Each is
self-contained, has a CLI or callable seam, and is exercised by a
non-network test so a judge can run `pytest` and see real work — not
a plan on paper.

## P2a — C4 ink detector (2026-12-15 → 2027-01-15)

Goal from the schedule: *"C4 ink-detector trained on public fragment
labels; eval report vs published baselines."* Exit: detector passes the
C5-style validation harness on held-out fragments; training log in the
public experiment log.

The proxy scorer in `vesuvius/screening.py` (`score_patch`) was the
plumbing spine from t_9d6fc6d5: ink-mass × local-contrast ×
connected-component-count, scored against the prize bar
(≥10 letter-like components in a ≤4 cm² window). The trained-detector
layer plugs in via the `scorer` seam of `screen_render`.

**Starter code** — `vesuvius/detector.py`:

- `BaseDetector` protocol: `predict(window) -> float` returns a
  per-pixel ink-probability map, or `score(window) -> PatchScore`.
- `ProxyDetector` — wraps the existing `score_patch` so the nightly
  loop and the eval harness run today without a trained model.
- `TrainedDetector` — loads a checkpoint (weights dict on disk) and
  applies a fixed inference function; raises clearly if the checkpoint
  is missing so the nightly loop fails loud instead of silently
  falling back to the proxy.
- `eval_report(detector, held_out_windows, negative_controls, ...)`
  composes the C5 gates (`heldout_split` + `negative_control_audit`
  from `vesuvius.validation`) with the detector's per-fold precision/
  recall against a labeled reference and emits a JSON report that
  `evidence.py` embeds in the kit.

**Training pipeline** (not started — gated on public fragment labels
becoming available; the community has released a few but a full
training set is the open work). The training scaffold lives in
`vesuvius/detector.py::train` as a callable that takes a data
directory and produces the checkpoint `TrainedDetector` loads. No
training data ships in the repo; the scaffold is exercised with a
synthetic labeled window set in the test so the API surface is locked
before real data lands.

**Eval report vs baselines**: the `eval_report` JSON carries the
detector's name, the held-out volume id, per-fold P/R/F1, the
negative-control ceiling from C5, and the proxy-detector baseline on
the same folds so the "vs published baselines" wording is met by
comparison to our own proxy (the only baseline we control) —
community baselines are referenced in the report metadata, not run.

## P2b — Nightly screening loop (2027-01-04 → 2027-02-14)

Goal: *nightly fleet live over the chosen volumes; kit #3 = first
qualified kit OR 6-week documented negatives.* Exit: ≥14 consecutive
unattended nights; first C5-pass triggers a C6 kit filed same cycle.

**Starter code** — `vesuvius/nightly.py`:

- `NightlyRun` dataclass: date, target volume, seeds used, ranked
  candidates, C5 verdict per candidate, kit-id if filed, status
  (PASS / NO_PASS / NEGATIVE / FAILED).
- `run_night(volume, detector, controls, ...)` executes one full pass:
  `seedhunt` (if S3 reachable) → `screen_render` over each seed →
  `triage` → per-candidate `validate_candidate` → on PASS, call
  `build_first_letters_kit` with the right metadata. On a network
  miss, falls back to a local patch set so the loop can still
  demonstrate the pipeline.
- `nightly_state.json` under `docs/vesuvius/kits/<month>/` accumulates
  one entry per night; a `streak` counter is the 14-night unattended
  exit metric.
- `python -m vesuvius.nightly --dry-run` exercises the whole path
  offline on a synthetic patch so a judge can run it without S3 or a
  trained detector.

## P2c — First Letters filing (rolling, 72 h after each C5 pass → 2027-03-20)

Goal: *file every C5-pass within 72 h; monthly Progress cadence
unbroken.* Exit: filing-cadence invariant holds for Dec–Mar
(≥4 Progress kits, one per month).

**Starter code** — `vesuvius/filer.py`:

- `FilingRegistry` tracks `(c5_pass_id, pass_ts, kit_id, filed_ts,
  within_72h)` — the audit trail that proves the 72 h invariant.
- `check_filing_invariant(registry)` raises on any C5 pass older than
  72 h without a corresponding kit, so the nightly loop can wire this
  as a pre-ship gate.
- `monthly_progress_tracker(month)` reads `docs/vesuvius/kits/<month>/`
  and asserts exactly one kit is present per active month in the
  window; the 4-month invariant (Dec/Jan/Feb/Mar) is a function of
  this.
- `python -m vesuvius.filer --registry path --as-of now` prints a
  one-screen status line for the human's monthly form.

## Deliverables (this task)

Organizer-facing, under
`/Volumes/RAID10/Projects/vesuvius-challenge`:

- `docs/vesuvius/p2-execution-plan.md` — this file.
- `vesuvius/detector.py` — P2a module with tests in
  `tests/test_detector.py`.
- `vesuvius/nightly.py` — P2b module with tests in
  `tests/test_nightly.py`.
- `vesuvius/filer.py` — P2c module with tests in
  `tests/test_filer.py`.
- `docs/vesuvius/p2-starter-report.md` — what was built and what
  remains (the "work started, not finished" evidence).
- `vesuvius/__init__.py` — exposes the three new modules on the
  package top level.

## Explicit non-started items

Real training on public labels, real S3-driven nightly runs, and the
actual Discord/form filing are NOT started by this task — they are the
next cards. This task's job is to make them *runnable*, not to run
them.

## Blockers cited

None. The schedule's only P2 dependencies are P0 (done, FL2 recon
executed 2026-12-08 on PHerc0483B — see
`fl2-pherc0483b-recon.md` / `fl2-pherc0483b-fanout.md`) and P1a
(December kit — HOLD per t_3567c7ce, not a blocker for P2). No cited
blocker on starting P2a/P2b/P2c.

## Update cadence

This doc is updated by the nightly loop on each PASS and by the
`filer.py` invariant check on each monthly cycle, per the
`prize-execution-schedule.md` §"Update cadence" rule.
