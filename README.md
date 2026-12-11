# Vesuvius Challenge — prize-pursuit

Public repository for Vesuvius Challenge contributions by Jonathan Craven.
This tree contains only Vesuvius prize work: the streaming seed-hunt tool,
range-read pipeline, tests, campaign status, and submission kits.

## The artifact: streaming seed hunt

Which voxels of a 30+ GB scroll volume are worth growing a surface patch
on — answered without downloading the volume. Stream the released surface
prediction ∩ CT occupancy from the public open-data bucket, emit spread,
growable seeds for `vc_grow_seg_from_seed`. No AWS account, no API key,
no credentials; ~40 MB per whole-volume hunt.

```
git clone https://github.com/joncraven/vesuvius-challenge.git
cd vesuvius-challenge
python3.11 -m venv .venv
.venv/bin/pip install -e ".[dev,hunt]"
.venv/bin/python -m pytest tests -q            # offline suite
.venv/bin/python -m vesuvius.seedhunt \
  --volume PHerc0483B/volumes/20251124083638-8.640um-1.2m-116keV-masked.zarr \
  --surface PHerc0483B/representations/predictions/surfaces/20251124083638-surface-20260413222639-surface-m7-L0-th0.2.zarr \
  --top 6 --nms 30 --exclude 32,115,113:42
```

Expected output and the full claim (with honest gaps) are in
`docs/vesuvius/progress-artifact-seedhunt.md`. Saved provenance of a
reference run: `docs/vesuvius/kits/2026-12/seedhunt-demo-2026-12-09.json`.

January 2027 Progress kit #2 (the filing pack after December SKIP) is
`docs/vesuvius/kits/2027-01/`. Independent verification is clone + the
commands in that `summary.html` — not `scrollprize.org/get_started`.
Owner G4 click: `docs/vesuvius/kits/2027-01/G4-FILING-CHECKLIST.md`.
The HOLD December probe pack in `docs/vesuvius/kits/2026-12/` is not
this submission.

## Supporting plumbing: the C1 range-read probe

```
.venv/bin/python -m vesuvius.p0 --json
VESUVIUS_LIVE=1 .venv/bin/python -m pytest tests -q
```

Transport-layer demo only (anonymous Range reads, ~2 MiB, nothing stored).
It is plumbing, not the filing claim — see the HOLD note in
`docs/vesuvius/kits/2026-12/G4-FILING-CHECKLIST.md`.

## Layout

- `vesuvius/` — Python package (streaming, **seedhunt**, tifxyz,
  screening, validation, evidence, P0 probe, and the P2 starters:
  **detector** (P2a), **nightly** (P2b), **filer** (P2c))
- `tests/` — offline suite plus opt-in live bucket tests (`VESUVIUS_LIVE=1`)
- `docs/vesuvius/` — architecture, gate register, FL2 notes, kits,
  `p2-execution-plan.md` / `p2-starter-report.md` (the P2 kickoff),
  and `progress-artifact-seedhunt.md` (the filing candidate)
- `campaign/` — status page (`index.html` baked from `_data/action-items.json`)

Large recon binaries (grown meshes, ink renders, zarr surfaces) live in
the campaign repo, not here. Claims in this repo are commands and byte
counts a judge re-runs, not artifacts behind a login.
