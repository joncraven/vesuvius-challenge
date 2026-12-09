# FL2 second prize target — PHerc0483B

Date: 2026-12-06. Card `t_1de19f9d`. Orchestrator decision on `t_d34955ae`
(do not re-litigate): second First Letters target is **PHerc0483B**. Fallback
if recon fails: **PHerc0268** (volume `20251110183117`). Phase-0 volume
**PHerc0826** is unchanged (G5).

G6: range reads only; no bulk level-0 download. G7: Vesuvius Challenge embargo
until a prize is officially announced; CC BY-NC 4.0 reuse only as licensed.

## Identity

| Field | Value |
| --- | --- |
| Scroll | PHerc0483B (PHerc. 483B) |
| Prize volume id | **20251124083638** (the id listed on `/prizes`) |
| Acquisition scan id | **20250509113134** (data browser “Scan” column; metadata `date` 2025-05-09T13:31:34+02:00) |
| Resolution | **8.64 µm** isotropic (`samplePixelSize` 0.00864 mm) |
| Energy / geometry | 116 keV, 1.2 m sample–detector, ESRF BM18, helical, IRIS_15 bin×2 |
| Native CT shape (level 0) | `(11880, 8343, 8343)` ≈ 102.6 × 72.1 × 72.1 mm |
| License | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) |
| S3 prefix | `s3://vesuvius-challenge-open-data/PHerc0483B/` |
| HTTP | `https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0483B/` |
| Data browser | `https://scrollprize.org/data_browser/PHerc0483B` |
| Status | Scanned · 1 volume · 1 surface prediction · **0 segments** |

The campaign card called `20251124083638` a “scan id”. Same convention as
PHerc0826 (`20250821151701`): that token is the **volume** id on the prize
list. The helical acquisition id is `20250509113134`.

## First Letters eligibility (live 2026-12-06)

Source: `https://scrollprize.org/prizes` § First Letters Prizes.

- **On the FL eligible set** (17 volumes), row 9:
  PHerc0483B — `20251124083638`.
- **Not** on the 2027 Grand Prize set (13 volumes). A FL win here is $50k
  First Letters only; it does not by itself qualify for Grand Prize.
- Prize: **$50,000 per scroll**, first-to-file, **10 visible and legible
  letters in one 4 cm² area**. Deadline **2027-06-25 11:59pm Pacific**.
  Maximum **5 more** scrolls (up to $250k).
- Submission form: `https://forms.gle/TM5ao8GwC2mDrdLk9`
- Suggested start: *From CT Scan to Ancient Text* writeup
  (`https://scrollprize.substack.com/p/from-ct-scan-to-ancient-text-a-first`)
  plus VC3D GrowPatch on the **recto surface prediction**, then flatten +
  ink (`https://scrollprize.org/tutorial5`).

### Submission package (FL)

Must include: tifxyz mesh(es) of the letter region with a low-distortion
isometric 2D parametrization; one static image generated programmatically
from the CT volume + those meshes (no manual character annotations, no
train/predict overlap); scroll named; 1 cm scale bar plus pixel/mm sizes of
a few letters; image named after the tifxyz; row annotations that do not
overwrite letters; methodology (Docker or HITL video); false-positive
mitigation; held-out validation on public GT.

**Embargo (G7):** do not make a discovery public until the prize is
officially announced. File embargoed (G9 default). Open-source of code /
data / weights / results is required **after winning**, not at submit time.

## S3 inventory (range reads, 2026-12-06)

Anonymous HTTPS ListObjects + Range GET. **No level-0 bulk download.**
Payload this session: metadata + one coarsest-pyramid CT chunk + one
surface-prediction chunk ≈ **2.7 MiB** (scratch << G6 500 GB).
`local_source_volumes = false`.

### Top prefixes

`photos/` · `representations/` · `volumes/`

Absent (empty listings): `segments/`, `meshes/`, `tifxyz/`, `layers/`,
`surface_volumes/`, `paths/`, `vcps/`,
`representations/predictions/lasagna/`,
`representations/predictions/ink/`.

Data-browser **Segments: 0** matches the bucket: **no published meshes**.
Recon must grow patches in VC3D from the volume-level surface prediction.

### CT volume (OME-Zarr v2)

`PHerc0483B/volumes/20251124083638-8.640um-1.2m-116keV-masked.zarr`

| Level | Shape (z,y,x) | Chunks | dtype | compressor |
| --- | --- | --- | --- | --- |
| 0 | 11880 × 8343 × 8343 | 128³ | `\|u1` | none |
| 1 | 5940 × 4172 × 4172 | 128³ | `\|u1` | none |
| 2 | 2970 × 2086 × 2086 | 128³ | `\|u1` | none |
| 3 | 1485 × 1043 × 1043 | 128³ | `\|u1` | none |
| 4 | 743 × 522 × 522 | 128³ | `\|u1` | none |
| 5 | 372 × 261 × 261 | 128³ | `\|u1` | none |

OME-NGFF 0.4 `multiscales`; scale `[32,32,32]` at level 5 × 8.64 µm native.
Level-5 chunk `(0,0,0)` = **2 097 152** bytes (exactly 128³ uint8).

Companion (do not use for the C1 harness): Zarr v3-style
`...masked-fast-q1-c64-v0.3.2.vcd3d.zarr` (`zarr.json`, OME 0.5, 8 pyramid
levels). Same pattern as PHerc0826. P0/C1 speaks OME-Zarr v2.

### Surface prediction (volume-level)

One prediction, matching the data browser:

`.../predictions/surfaces/20251124083638-surface-20260413222639-surface-m7-L0-th0.2.zarr`

| Field | Value |
| --- | --- |
| Purpose | surface |
| Base volume | 20251124083638 |
| Model | `20260413222639` (`m7_nnunet`, run tagged `surface-inference-9um-pherc0483b-...`) |
| Level / threshold | L0 / 0.2 |
| Kind | `surface-inference` (metadata `generated_at` 2026-05-06T08:31:48Z) |
| Shape | same pyramid as CT (level 0 11880×8343×8343) |
| Chunks | 192³, dtype `\|u1`, blosc/zstd (clevel 1, shuffle) |
| Level-5 origin chunk | **578 391** bytes compressed |

Also present: `...th0.2.normal-grids/` (xy/xz/yz + `_img`, `grid-step` 64,
`spiral-step` 20, `sparse-volume` 1) and a vcd3d companion zarr. **No
lasagna** product (unlike PHerc0826). Official FL workflow uses the surface
prediction + GrowPatch, so this is the geometry we reuse — not a lasagna
COS array.

### Photos (listed only; not fetched)

HEAD: `PHerc0483B_mask.png` 35 358 B; `PHerc0483B_photo.jpg` 9 112 524 B.
Exterior photograph / mask. Not CT. Do not treat as ink GT.

## Pipeline reuse (A6 / `t_f3702c38`)

Do **not** invent a second flatten stack. When `vc_render_tifxyz` is on
PATH (A6 remaining blocker; G8 HF login already closed as TenaciousWii):

1. Open PHerc0483B from the VC3D open-data catalog (remote OME-Zarr URL,
   range reads / remote, never a local level-0 copy).
2. Grow a recto segment on the **m7 L0 th0.2 surface prediction**
   (`Create Segment` / GrowPatch); refine where growth jumps sheets.
3. Flatten with `vc_render_tifxyz` to a bounded tifxyz (commit the mesh +
   render, not the source volume; stay under G6).
4. Ink inference with **released** weights, same command family as 0826:
   `python -m vesuvius.ink_detection.inference.infer` (tutorial5 /
   First Letters writeup). Gated checkpoints already reachable (G8).
5. Screen for 10 letters in 4 cm² (~2.31k × 2.31k voxels at 8.64 µm for a
   2 cm × 2 cm square; 4 cm² is area, not a required aspect). File via G10
   within 72 h of a C5 pass; G9 default = embargoed.

Until A6 unblocks, FL2 recon is **planned, not executed**. This card’s
exit is eligibility + inventory + the reuse plan.

## Cross-scroll / weights (8.64 µm vs 9.362 µm)

Campaign constraint: an FL win path must **generalize**. Do not train or
fine-tune a per-scroll ink model unless a later Owner decision allows it.

- PHerc0826 native: **9.362 µm**. PHerc0483B native: **8.64 µm** (~7.7%
  finer). Both are the BM18 ~9 µm / ~1.2 m / ~110 keV class, not 2.4 µm.
- Released ink checkpoints in our plan: `ink_canonical_2um` (2.4 µm
  regime) and reader-v2-class **~9 µm / 9.6 µm** hybrids. First try the
  **9 µm** released weights on 0483B renders. The 2 µm canonical model is
  the wrong voxel scale unless we resample (do not silently resample
  level-0).
- Official surface run on this volume is already tagged
  `surface-inference-9um-pherc0483b` / `work/9um-m7/` even though voxels
  are 8.640 µm — organizers treat 8.64 as 9 µm-class geometry.
- FL rules (live 2026-12-06): “We don’t yet know whether our existing ink
  models will work on these scrolls… it may be necessary to train a
  scroll-specific model.” That **permits** per-scroll training; this
  campaign **does not start there**. 3D Ink Detection Prize forbids
  per-scroll fine-tune; FL does not. Keep the distinction.
- No train/predict overlap on the submission region. Higher-resolution
  scans of **this** volume must not be used (Grand Prize compute clause;
  treat as FL hygiene too).

## Fallback

If surface-guided recon on 0483B fails (empty GrowPatch, unusable
normals, ink model dead on 8.64 µm renders after an honest 9 µm-weight
pass): switch to **PHerc0268** volume `20251110183117` (also FL-eligible;
also Grand Prize). Do not change G5/P0 (0826).

## Tracker

A8 / campaign milestone **FL2** on `vesuvius/_data/action-items.json`,
card `t_1de19f9d`. Bookmark: `file:///path/to/vesuvius-challenge/vesuvius/index.html`.
