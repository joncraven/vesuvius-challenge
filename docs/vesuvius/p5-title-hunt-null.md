# P5 title hunt — documented null (2026-12-18)

Kanban `t_cbea23dd`. Scroll: **PHerc. Paris. 4 (Scroll 1)**. Prize: $50,000 title, deadline 2027-06-25 23:59 Pacific. This pass does **not** produce a filing image.

## Official constraints (pinned)

- Mesh in tifxyz with low-distortion flattening; image generated programmatically from CT + that mesh; 1 cm scale bar; name the image after the mesh; no manual character annotations.
- Ink-model outputs of the title region must not overlap training data.
- Do not make a title discovery public until the prize is announced.
- Organizers: expected title region has shown **no detectable ink** (possibly a different ink); **top rows are physically missing**.

`cnn_tile_ens_v1` was trained on `phercparis4-w00`. It was **not** run on this scroll.

## Volumes used (streamed metadata / coarse prior only)

| Volume | Voxel | Shape zyx | Extent (mm) | Role |
|---|---|---|---|---|
| `20260411134726` 78 keV | 2.4 µm | 75784 × 32693 × 32693 | 181.9 × 78.5 × 78.5 | Full-scroll hunt frame |
| `20260608103018` 78 keV | 1.129 µm | 59969 × 36006 × 32354 | 67.7 × 40.7 × 36.5 | High-res ROI — **mid-scroll body**, not the title strip |
| `20260310170716` 74 keV | 45.532 µm | 4071 × 2264 × 2264 | 185.4 × 103.1 × 103.1 | Overview (metadata only) |

1.129 µm → 2.4 µm landmark box (zyx, 2.4 µm voxels): `[31041, 7609, 10044]`–`[53441, 17728, 19524]`. That box sits in the Grand Prize / readable body, not at the cylinder ends.

No full CT volume was downloaded. Bytes streamed this pass: **62.3 MB** of 3D-ink L5 chunks + ~24 MB of downsampled ink JPEGs (scratch, not committed).

## Expected title region (coordinates)

Published 2.4 µm tifxyz meshes for outer (`w010-027`), banner (`w028-037`), and inner (`w128-129`) windings share the same z window:

| Segment | Mesh | bbox xyz (2.4 µm voxels of `20260411134726`) |
|---|---|---|
| `20260623141924-w010-027` | `…-on-20260411134726-2.4um.tifxyz` | `[14707, 11252, 27964]`–`[21576, 23096, 68063]` |
| `20260623142658-w028-037` | same volume | `[13924, 10498, 27952]`–`[22610, 23940, 68057]` |
| `20260623171929-w128-129` | same volume | `[5916, 5128, 28017]`–`[30529, 29898, 67986]` |

**Missing top/bottom of the sheet** (the organizers’ “top rows are physically missing”) is the cylinder-axis remainder **outside every published winding mesh**:

- **Low-z strip:** z = `0 … 27951` (0–67.1 mm) in `20260411134726`
- **High-z strip:** z = `68064 … 75783` (163.4–181.9 mm)

Umbilicus (inner core) on the same volume: z `2252 … 72960`, xy roughly `(12568–19632, 13180–23860)`.

## Bounded search

1. **Released 3D-ink** `…/ink-3d/20260411134726-ink3d-20260428123845-v3-78k-fullsup.zarr` at pyramid **L5** (~76.8 µm/voxel). Fetched z-chunks `{0, 5, 9}` only (low end, mid-scroll control, high end). Community prior for a silence map — **not** a filing image.
2. **Flattened ink, ds8 JPEG** (~19.2 µm/px) of the same three windings, scoring the top 2 cm of the 2D sheet vs mid-sheet. JPEGs stayed in `/tmp`; body text is under the scroll’s publication reservation until 2027-06-25 and is not committed.

### 3D-ink L5 (inner 12 mm vs umbilicus)

| Slab | fullres z | inner max | inner p99.9 | inner mean |
|---|---|---|---|---|
| low-z end | 0–8192 | 250 | 185 | 14.6 |
| mid control | 40960–49152 | 248 | 184 | 12.7 |
| high-z end | 73728–75808 | 224 | 127 | 5.9 |

L5 lights up papyrus-scale texture at both ends. It **cannot resolve letters**. It does not contradict a silent title; it only says the coarse prior is not uniformly zero at the cylinder ends.

### Flattened ink, top of sheet (the title-shaped question)

| Winding | render px | top 2 cm p99 | mid 20% p99 | bot 2 cm p99 |
|---|---|---|---|---|
| inner `w128-129` | 8820 × 19470 | **0.0** | 214 | 55 |
| outer `w010-027` | 5969 × 22588 | **0.0** | 230 | 230 |
| banner `w028-037` (known text, control) | 6160 × 23470 | **0.0** | 232 | 232 |

The top ~2 cm of every published flatten is empty (padding / missing papyrus). Mid-sheet ink is strong, including on the inner winding. That matches “top rows physically missing” and “expected title region has shown no detectable ink.”

## Verdict

**NO_PASS / documented null.** No papyrologist-readable title image. No tifxyz+1 cm-bar kit. No form filing (G15).

A later method that recovers ink in the missing z-strips, on the verso, or with a non-overlapping detector still wins the open prize.

## What this pass did not do (on purpose)

- Download the 2.4 µm or 1.129 µm CT volumes.
- Run `cnn_tile_ens_v1` on Paris 4 (train/predict overlap with `phercparis4-w00`).
- Grow a new VC3D patch in the missing z-strips (no surface there in the published winding set).
- Commit flattened body-text JPEGs.

## Next methods worth a separate card

- Surface prediction **inside** z `< 27952` or z `> 68064` on `20260411134726` (the papyrus that the winding meshes never covered).
- A detector **not** trained on Paris 4 body labels, applied only to that new surface.
- Do not treat the 1.129 µm volume as a title ROI; it maps to mid-scroll body.

Machine-readable companion: `docs/vesuvius/p5-title-hunt-l5.json`. Re-run: `.venv/bin/python scripts/p5_title_hunt.py docs/vesuvius/p5-title-hunt-l5.json`.
