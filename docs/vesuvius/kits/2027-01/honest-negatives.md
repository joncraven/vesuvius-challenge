# Honest negatives bundled with January kit #2

Progress prizes can be a documented negative search. This is not a First
Letters filing and not a discovery claim.

## PHerc0483B (FL2) — multi-patch negative

Volume `20251124083638`, 8.64 µm, FL-eligible (not Grand Prize set).

- Recon p01 (`docs/vesuvius/fl2-pherc0483b-recon.md`): first grown / flattened
  / inked patch from S3 range reads on released `ink_9um` weights. Honest
  negative; ink model fires; no legible letters.
- Fan-out p02–p06 (`docs/vesuvius/fl2-pherc0483b-fanout.md`): five more patches
  spread by the seed hunt (NMS + p01 footprint exclusion), 25.45 cm², jump-check
  clean, ink-dead at proxy **and** vision. Total with p01 ~29.2 cm² including a
  different sheet depth (p04).

Seeds for p02–p06 are exactly the lines `python -m vesuvius.seedhunt` reproduces
(see `summary.html` and `seedhunt-demo-2026-12-09.json` in the December folder,
kept as provenance — not as a Progress filing).

## PHerc0826 (G5 / P0) — first patch negative

`docs/vesuvius/p0-c3-report.md`: 0.6 cm² flattened patch, no legible letters.
Transport and flatten path work; letters-proof (C5) has not fired.

## What we are not claiming

- No 10 letters in 4 cm² on any volume.
- No 3D-ink model (P4 is a written NO-GO: `docs/vesuvius/p4-3d-ink-go-no-go.md`).
- Detector / nightly starters in this repo are scaffolding, disclosed as such
  in `docs/vesuvius/p2-starter-report.md`.
