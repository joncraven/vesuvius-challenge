# P4-W1b — reserved-z carve inventory (2027 GP 8–9 µm volumes)

**Lane:** P4 · 3D Ink Detection Prize ($150k, due 2027-01-10 23:59 PT) · child of `t_6f013e83`
**Card:** `t_44a602ca` · owner `macpro` · generated 2026-12-18
**Machine-readable:** `vesuvius/_data/p4_reserved_carve.json` (this doc + JSON are one deliverable; a
trainer rejects any reserved-intersecting window from the JSON alone).

---

## Why this exists

The 2026-12-10 NO-GO (addendum 2026-12-16) hinges partly on **T3**: the reserved-z training ban
(highest-z third of every Grand Prize 8–9 µm volume) was *un-audited on our corpora*. This card
produces the auditable, trainer-enforceable inventory so the ban can be checked in code, not by
memory. It closes T3's "is any of our training data inside a reserved region?" question for the
current corpora and the night-hunt volumes.

**Supersedes a stale title premise.** This card was filed as *"...for every 2027 GP 8–9 µm volume
(incl. PHerc0139)"*. A correction from the W1a init-lineage audit (`t_82abad32`, recorded in a card
comment 2026-12-18) establishes that **the 2027 GP reserved list is exactly 13 volumes and does NOT
include PHerc0139.** PHerc0139 is named on the rules page only in the *PHerc. Paris 4 Title Prize*
text ("...titles of PHerc. 172 and PHerc. 139"), not as an eligible GP scan. The inventory below is
built against the 13 GP ids and cross-references PHerc0139 (and 0814/1667/Paris4) as the
non-GP training corpora, flagging that **no carve applies to them.**

---

## Sources (fetched 2026-12-18, cited, not invented)

1. **13 GP volume ids + reserved-z rule (verbatim):** live `https://scrollprize.org/prizes`
   ("2027 Grand Prize — Eligible scroll volumes (13)"). Fetched 2026-12-18 17:03 UTC (63 KB HTML),
   grep-confirmed: the exact 13 ids appear and **1667 / 0814 appear 0×** in the GP list.
   - Rule (verbatim): *"The reserved evaluation regions are the highest-z third of each 8–9 µm scroll
     volume listed under the 2027 Grand Prize (the highest 1/3 of that listed volume's z-voxel range),
     plus any other scan, at any resolution, covering the same physical region. No data from them may
     be used for training in any form: supervised training or fine-tuning, self-supervised pretraining,
     distillation, pseudo-labels or manual labels. Nor may you use any model trained on them, whether
     as a teacher, an initialisation or a component."*
   - Local faithful capture of the same list: `docs/vesuvius/p4-init-lineage-evidence/grand-prize-2027-volumes.json`
     (from W1a `t_82abad32`), with the identical 13 ids.

2. **z-extent per volume:** S3 level-0 OME-Zarr `0/.zarray` → `shape[0]` = number of slices `Z`
   (range-read, no bulk download — G6-compliant). Bucket
   `vesuvius-challenge-open-data`. Axis orientation: `.zattrs` `multiscales` axes = `[z, y, x]`,
   so **z is axis 0 = `shape[0]`** (confirmed on PHerc0826: shape `[16920, 8169, 8169]`, chunks
   `[128,128,128]`, dtype `|u1`).

3. **Carve convention** `carve_z_threshold = floor(2·Z/3)`, reserved = `[threshold, Z)` half-open on
   voxel index: from ATLAS-15k README (rev `fabd0c5`): *"For the 13 prize reference scans, the
   reserved interval is `[floor(2 * Z / 3), Z)`, where `Z` is the number of slices at level 0."*
   **Independently cross-checked** by ATLAS-15k's per-scroll reserved-patch table: *exactly* these 13
   volumes have `3DINK_PRIZE_ALLOWED = false` (1,810 reserved patches total); every other scroll shows
   0 reserved patches. That table is a second, independent confirmation of both the volume list and
   the carve fraction.

---

## The 13 GP volumes — z-extent + highest-z-third carve boundary

`carve_z_threshold = floor(2·Z/3)`; reserved voxel-index range = `[carve_z_threshold, Z)`.
z-extent `Z` read live from each scan's level-0 `0/.zarray` on 2026-12-18.

| scroll | scan id | µm | keV | Z (slices) | z_max | carve_z_threshold | reserved [lo, hi) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PHerc0125 | 20250821151825 | 9.362 | 113 | 20840 | 20839 | **13893** | [13893, 20840) |
| PHerc0191 | 20250821151635 | 9.362 | 113 | 18977 | 18976 | **12651** | [12651, 18977) |
| PHerc0211 | 20250821151803 | 9.362 | 113 | 19416 | 19415 | **12944** | [12944, 19416) |
| PHerc0257 | 20250821151750 | 9.362 | 113 | 18872 | 18871 | **12581** | [12581, 18872) |
| PHerc0268 | 20251110183117 | 8.640 | 116 | 14833 | 14832 | **9888**  | [9888, 14833) |
| PHerc0358 | 20250821151737 | 9.362 | 113 | 14744 | 14743 | **9829**  | [9829, 14744) |
| PHerc0800 | 20250521135224 | 8.640 | 116 | 24298 | 24297 | **16198** | [16198, 24298) |
| PHerc0813 | 20250821151723 | 9.362 | 113 | 16993 | 16992 | **11328** | [11328, 16993) |
| PHerc0826 | 20250821151701 | 9.362 | 113 | 16920 | 16919 | **11280** | [11280, 16920) |
| PHerc1203 | 20250820131727 | 9.362 | 113 | 18977 | 18976 | **12651** | [12651, 18977) |
| PHerc1218 | 20250521120456 | 8.640 | 116 | 23247 | 23246 | **15498** | [15498, 23247) |
| PHerc1447 | 20250521151220 | 8.640 | 116 | 24297 | 24296 | **16198** | [16198, 24297) |
| PHerc1545 | 20250821151648 | 9.362 | 113 | 20961 | 20960 | **13974** | [13974, 20961) |

Every threshold is the exact integer `floor(2·Z/3)`; reserved fraction ≈ 0.667 for all 13
(checked programmatically; see JSON `carve_fraction` field). The reserved region is the **high
voxel-index end** ("highest-z third"), i.e. the end the scanner swept last.

### Axis-orientation note (and why it's immaterial to the carve)

The reserved region is *defined in voxel index* (`[floor(2Z/3), Z)`), not in physical mm. Each scan's
`metadata.json` records physical table coordinates (e.g. PHerc0826: `z_start = -338.3 mm`,
`z_end = -189.47 mm`, `z_step = 9.302 µm`) — these describe the *physical* sweep and **do not flip**
the voxel-index convention. Whether the high-index end is physically the "top" or "bottom" of the
sample is immaterial: the ban is "highest-z third *of that listed volume's z-voxel range*", so the
carve is the high-index third regardless of physical orientation. Recorded here so a future audit
doesn't re-litigate it. (The `z_step` ≈ 9.3 µm matches the 9.362 µm scan label within binning,
consistent with the level-0 `Z` being the true slice count.)

---

## Cross-reference: do our candidate training sources fall in a reserved region?

| training source | scrolls / objects | GP? | reserved overlap | verdict |
| --- | --- | :---: | --- | --- |
| **aligned-21 corpus** (`aligned21_fixed_scroll_prior.json`) | 0139, 0814, 1667, Paris4 (21 reps) | **no** | none | all four non-GP (0 reserved patches each in ATLAS-15k; 0 mentions in live GP list). **No carve applies.** |
| **Expanded9 C4/C5** (`c4_corpus.py`) | train: 0139-w016/017/028/039, Paris2 frag1/2, Paris4-w00, 0814-46527; held-out: Paris1 frag3/4, 0051 frag6, 1667-w028/029 | **no** | none | all objects non-GP. **PHerc0139 objects are NOT in the reserved third because PHerc0139 is not a GP volume.** C4/C5 train split is carve-clean as-is. |
| **night-hunt: PHerc0826** | p0-c3 (t_f3702c38) + 2026-12-18 nightly | **YES** | seed z below carve | **GP volume** (227/618 ATLAS-15k patches reserved). Documented seeds are at z=160 (p0-c3) and z=1008 (nightly) — both **below** carve@11280, so outside the reserved third. **BUT any 0826 training window must be rejected if its z-range intersects [11280, 16920).** |
| **night-hunt: PHerc0483B** | 2026-12-18 nightly rescan | **no** | none | non-GP (0 reserved patches). Nightly rescan is carve-clean. |
| **FL2 fallback: PHerc0268** | `fl2-pherc0483b-recon.md` fallback | **YES** | carve applies if used | **GP volume** (19/22 reserved patches). Not triggered on 0483B (FL2 stayed on 0483B), but **if ever used for training, carve z in [9888, 14833).** |

**Headline for T3:** the only GP volumes our work actually touches are **PHerc0826** (night-hunt,
G5/P0 + nightly) and **PHerc0268** (FL2 fallback, not yet triggered). The current corpora
(aligned-21, Expanded9 C4/C5) are entirely on **non-GP** scrolls, so **no reserved-third overlap
exists in the present training data.** The carve matters going forward only for 0826/0268, and
their documented seed z-coordinates are both in the allowed (non-reserved) region.

---

## Trainer contract (how to enforce from the JSON alone)

The JSON carries a `trainer_contract` block. Rule:

1. Resolve a candidate training window's scroll to a GP volume id (match on scan name = `voxel_um`
   + `kev`, or by physical region — the rule covers "any other scan at any resolution covering the
   same physical region").
2. If the scroll is GP, look up `carve_z_threshold`.
3. **Reject** the window if its z-range `[z_lo, z_hi]` intersects `[carve_z_threshold, Z)` —
   equivalently `z_hi >= carve_z_threshold`. To clip instead of reject: `z_hi = min(z_hi,
   carve_z_threshold - 1)`.
4. For the same physical region at *other* resolutions (2.4 µm, 8 µm level-1/2, surface models),
   carve at the equivalent highest-third fraction of *that* scan's own z range.

The JSON is self-sufficient: every volume entry carries `scroll`, `volume_id`, `scan_url`,
`voxel_um`, `kev`, `z_min`, `z_max`, `z_total_slices`, `carve_z_threshold`,
`carve_interval_half_open`, and `carve_note`; the top level carries the verbatim rule, the carve
convention + cross-check, and the sources. No external call is needed to enforce the ban.

---

## Reproducibility

- Generator: `vesuvius/_data/_gen_carve.py` (deterministic; reads no network — the 13 z-extents are
  hard-coded from the 2026-12-18 S3 level-0 `0/.zarray` reads and recomputes `floor(2Z/3)`).
- Validation: JSON re-parses; every `carve_z_threshold == (2·Z)//3` and `carve_fraction ≈ 0.667`
  (asserted in the generator's check line).
- G6: no bulk download — only per-volume `0/.zarray` (≈240 B each) and `.zattrs`/`metadata.json`
  range reads from the Vesuvius open-data S3 bucket. G7: open data CC BY-NC 4.0; research reuse only.
- No prize amounts changed ($150k, deadline 2027-01-10 23:59 PT unchanged).
