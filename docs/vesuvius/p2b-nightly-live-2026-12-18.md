# P2b — nightly screening loop goes live (2026-12-18)

Task t_083c67c9. The schedule window opens 2027-01-04, but the exit metric
is *≥14 unattended nights* (streak in the ledger, not a claim), so the loop
starts now: every recorded night counts, and the first nights are the ones
that find the plumbing bugs while a human is awake.

## What landed

- `vesuvius/nightly_live.py` — the live night body (contract module
  `vesuvius/nightly.py` keeps its synthetic offline path untouched):
  - **hunt night** (PHerc0826): level-5 seed hunt with committed footprints
    excluded → `vc_grow_seg_from_seed` → largest-valid-rect crop →
    `flatboi` (OMP_NUM_THREADS=1) → `vc_render_tifxyz` 28 slices → released
    ink_9um hybrid on MPS, `--direction both` → dual C4 screening → C5 →
    ledger. Zero local source volumes; G6 range reads only.
  - **rescan night** (PHerc0483B): the FL2 volume's Owner AXIS/SWITCH ask
    (t_aab0d4a1) forbids new hunts, so the night re-screens the committed
    p01–p06 ink renders AND re-samples the CT under the committed flatten
    grids with the P2a trained panel — honest re-evaluation nightly, zero
    growth. The trained panel has never seen these scroll renders; that is
    exactly the generalisation P2a calibrated it for.
  - **trained panel over live CT** (`CtTileSampler`): the C4→C5 contract
    needs CT depth tiles, not the ink render. Tiles are sampled along the
    local surface normal through L0, streamed as range reads from the S3
    bucket with the sparse-chunk 404→0 rule, LRU chunk cache, hard byte
    budget; validity-gated so a window touching invalid flatten vertices or
    an off-volume normal excursion is skipped, never silently zeroed.
  - **volume-local negative controls**: 128-px blocks whose ink map is ~0
    (fallback: least-inked blocks) are sampled from CT and must stay under
    theta 0.77653 on the ensemble panel or the whole night is NEGATIVE —
    no verdict ships on a night the panel hallucinated on no-ink CT.
- `scripts/nightly_p2b.sh` — the unattended nightly entry (cron 01:30 UTC):
  rescan 0483B + hunt 0826, closeout, ledger commit+push to main.
- `scripts/p2b_closeout.py` — deterministic exit-metric reader: prints the
  streak ledger, comments any C5 pass onto P2c (t_48a3ebf7) the same day
  (idempotent), and completes this card when BOTH volumes hit streak ≥ 14.
- `tests/test_nightly_live.py` — 6 offline tests (window/control picking,
  hunt-policy locks, FAILED-streak bookkeeping, rescan recording).

## Honest state at landing

- Rescan night ran end-to-end on PHerc0483B (all 6 committed patches
  screened; panel verdicts recorded; report JSON on disk).
- The hunt night's full C3 chain (grow→flatten→render→ink, ~1–2 h) runs
  unattended via cron from the first night; the pieces it composes are the
  same commands proven in `p0-c3-report.md` / the fl2 reports.
- First real streak entry starts whenever cron fires; the ledger
  (`docs/vesuvius/kits/2027-01/nightly_state.json`) is the audit artifact.

## Boundaries kept

- No new 0483B seeds (Owner AXIS/SWITCH open); no G5/P0 change.
- The loop records a C5 pass and starts the 72 h clock; the kit build +
  G10 click stay P2c/macpro/Owner (filer registry owns it).
- A FAILED night is a ledger row + streak reset, never a silent death.
