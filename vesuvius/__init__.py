"""Vesuvius Challenge prize-pursuit pipeline components (t_9d6fc6d5 plan).

Implements the plumbing layers of the prize-pursuit architecture plan
(`docs/vesuvius/vesuvius-prize-architecture-plan.md`):

- C1 :mod:`vesuvius.streaming` — OME-Zarr range-read streaming
  from the AWS open-data bucket (never full-volume downloads).
- P0 :mod:`vesuvius.p0` — Get Started toy URLs + bounded
  PHerc0826 S3 probe (list + coarsest CT chunk + lasagna chunk).
- C2 :mod:`vesuvius.tifxyz` — VC3D ``tifxyz`` quad-mesh I/O
  plus stale-bbox / geometry QA lint.
- C4 :mod:`vesuvius.screening` — First-Letters candidate
  screening over flattened renders (legibility proxy, honestly scoped).
- C5 :mod:`vesuvius.validation` — held-out split, negative
  control, and train/predict-overlap gates a candidate must pass.
- C6 :mod:`vesuvius.evidence` — submission-kit builder with
  embargo enforcement generated programmatically, not assembled by hand.
- P2a :mod:`vesuvius.detector` — C4 detector seam (proxy + trained
  checkpoint) with the C5-style eval harness and training scaffold.
- P2b :mod:`vesuvius.nightly` — unattended nightly screening loop with
  an auditable state file and streak counter (14-night exit metric).
- P2c :mod:`vesuvius.filer` — 72 h First Letters filing registry and
  the Dec–Mar monthly Progress invariant checker.

C3 (ink model inference) and C7 (submission packaging/discord) are out of
scope for this card; see the plan §7.
"""

VESUVIUS_TOOLS_VERSION = "0.1.0"
