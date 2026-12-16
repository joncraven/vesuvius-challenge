# p04: a grown patch with visible papyrus fibers

Card `t_2bc55b1c` (2026-12 packet). Design: `fiber-visible-grown-patch-design.md`.

**What this is.** `p04-fiber-maxproj.png` is the max-intensity projection of a
flattened sheet patch that `vc_grow_seg_from_seed` grew from the third seed in
[`seedhunt-demo-2026-12-09.json`](seedhunt-demo-2026-12-09.json): full-res seed
`(1712, 4880, 9680)` on PHerc0483B volume `20251124083638` (8.64 µm voxels),
level-5 window `(302, 152, 53)` — a different sheet depth (~70 mm along the
axis) from the other fan-out patches. The seed grew to **9.41 cm²** on empty
default params. This is proof-of-growability: the hunt seed is not a dead
coordinate.

**Fibers visible.** On the flatten, papyrus **fiber banding** is visible to
human review (vision note in
`docs/vesuvius/fl2-pherc0483b-fanout.md`: grain, fold ridges, and
papyrus-fiber banding; the C4 proxy hit at 0.8773 on this patch was
vision-confirmed as grain/fiber texture only).

**Sheet-faithful.** [`p04-jump-check.json`](p04-jump-check.json) records the
grow-time sheet-jump check: 62,971 edges, p50/p99/p100 = 20.07/20.10/20.16
voxels, **0 edges > 45** — no wrap-crossing, no sheet jumps.

**Honest negative.** p04 shows **no letterforms**. It is an honest negative
for C5 (letters): nothing here is filed as a discovery, and no ink render is
published (G7). The PNG is a downsampled display copy (1800 px wide); the
grown tifxyz, 28-slice zarr, and ink TIFFs stay outside this repository.

**What we do not claim.** We do not claim the organizers' grower (villa /
VC3D binaries are used, not authored). G4 HOLD is unchanged: this patch does
not by itself lift the filing decision, which remains an owner call against
the seedhunt claim in `docs/vesuvius/progress-artifact-seedhunt.md`.

## Changelog

- 2026-12-16 — packet item **done** (`t_c3b4cf8f` verification pass against
  `8de5988`): full offline suite `81 passed, 6 skipped` (3 live + 3 torch
  skips); `VESUVIUS_LIVE=1 pytest tests -k vesuvius` → `41 passed`; kit test
  file `tests/test_kit_2026_12_fiber_patch.py` 5/5. Independent vision
  re-check on this committed PNG: fiber banding visible, zero letterforms —
  honest negative for C5 stands. Jump-check cross-checked against the p04
  rows in `docs/vesuvius/fl2-pherc0483b-fanout.md` (seed `(1712, 4880,
  9680)`, 9.411 cm², 0 edges > 45). Note: "fiber" here is papyrus grain per
  the design doc, not software-fiber logs/metrics (auto-decompose wording,
  out of scope). No regressions in existing packet items; G4 HOLD and G7
  embargo unchanged.
