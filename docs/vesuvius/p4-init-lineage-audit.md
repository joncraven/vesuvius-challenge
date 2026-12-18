# P4 — Init lineage audit: reserved-region ink exposure (W1a)

Card: t_82abad32 (lane P4, child of t_6f013e83). Date: 2026-12-18.
Question: does each candidate P4 initialization contain **ink supervision
from the reserved eval region** (highest-z third of the z-voxel range of
each 8–9 µm volume on the 2027 Grand Prize list)? Reserved data may not
appear in any init's training in any form (supervised, SSL, distillation,
pseudo-labels, manual labels), per scrollprize.org/prizes (fetched
2026-12-18, evidence mirrored in `p4-init-lineage-evidence/`).

## Headline finding — the corpus-poisoning premise is FALSE

`p4-3d-ink-go-no-go.md` (finding 3, 2026-12-10) asserts "The 2027 Grand
Prize reserved set includes **PHerc0139**". **This is wrong.** The live
prizes page lists exactly 13 Grand Prize volumes:

0125/20250821151825, 0191/20250821151635, 0211/20250821151803,
0257/20250821151750, 0268/20251110183117, 0358/20250821151737,
0800/20250521135224, 0813/20250821151723, 0826/20250821151701,
1203/20250820131727, 1218/20250521120456, 1447/20250521151220,
1545/20250821151648.

PHerc0139 (scan volume 20250728140407) is **not** on that list. On the
page, "PHerc. 139" appears only in the Paris-4 Title Prize text.
Machine transcription: `p4-init-lineage-evidence/grand-prize-2027-volumes.json`.

Consequences:

1. The aligned-21 / ink_9um corpus (0139, 1667, Paris4, 0814) contains
   **zero** GP volumes. Its big-label-source component does not need a
   highest-z carve for P4 eligibility. (1667, Paris4, 0814 also absent.)
2. The only overlap between our corpora/eval work and the reserved set is
   **PHerc0826** (G5/P0 volume) and **PHerc0268** (FL2 fallback) — and no
   candidate init below trained on ink labels from either.
3. Caveat retained: reserved also covers "any other scan covering the same
   physical region". Our 9 µm training label sources for 0826 are sparse
   hunt regions, not dense supervised corpora, and none fed the inits here.

## Per-init verdicts

### ink_9um hybrid_3d2d (scrollprize/ink_9um, step-075000, seed42) — ALLOWED (verified on-disk)

- Checkpoint on disk: `/Users/hermes/checkpoints/ink_9um/hybrid_3d2d-seed42/step-075000.pth`
  (sha256 `e635558ae6a1a807a7e5ec1e83adfd45bc3c0ac53883ea43f1d4e085d62a9cab`,
  matching the HF download metadata).
- Embedded config read directly (`torch.load`, weights_only=False): `mode=flat`,
  `model_type=vesuvius_unet_3d_stem_2d`, 5 dataset blocks covering scrolls
  {0139 (9 aligned + 5 native9), 0814 (1), 1667 (6), Paris4 (8)}; step 74999.
  None of the four scrolls is a GP volume.
- Training data per the model card (huggingface.co/scrollprize/ink_9um,
  fetched 2026-12-18): public 2.399 µm volumes pooled to ~9.6 µm plus 5
  native 9.362 µm 0139 segments — the same four scrolls. 0841 is the team's
  held-out validation scroll.
- No GP-volume ink supervision → **allowed as a P4 initialization**. (Its
  flat mode is a separate architecture problem — segmentation-dependent —
  already documented in the GO/NO-GO doc. Lineage eligibility ≠ usability.)

### reader-v3 (DomRusso2/reader-v3, checkpoint domenicor046/reader-v3) — ALLOWED (config-verified)

- Reader v2 continued on larger tiles; "architecture, training data and
  labels stayed the same (reader-v2-labels)" (README, fetched 2026-12-18).
- `train_config.json` archived at
  `p4-init-lineage-evidence/reader-v3-train_config.json`: scroll prior
  {0139, 1667, Paris4, 0814, 0009B, 0343P, 0500P2, 0172} = 8 scrolls,
  99 segment blocks. Cross-checked against the GP list: **no GP scroll**.
  Note 0172 and 0343P are GP-adjacent in name only (0125/…/1545 is the set;
  0172, 0343 are not on it).
- reader-v2-labels dataset card: 70 segments of 0139/0814/0500P2/0009B/
  0343P/0172 only. All supervised labels distilled from team ink maps of
  *finer scans of the same segment* — none of those scrolls is a GP volume.
- Held-out evaluation set (0841, and specific 0009B/0500P2/0343P/0172
  segments) never trained on. → **allowed**.

### reader-v4 (DomRusso2/reader-v4, checkpoint domenicor046/reader-v4) — ALLOWED (lineage-verified via corpus inheritance)

- README (fetched 2026-12-18): "Labels: Built from Reader V3's training
  corpus by reducing every ink mask to its 3-pixel medial centreline";
  trained **from scratch** with BrierNNPULoss; checkpoint sha256
  `d3bf96b910916d0a9653aaaf11d6033cbc17b3db32c0130a56084917fab8fecb`.
- Its label corpus ⊆ reader-v3's corpus (8 non-GP scrolls), so no reserved
  ink exposure. Residual unknown: v4's *unlabeled* negatives are "the rest
  of the scroll" on those same segments — no GP region involvement.
- → **allowed**. (Not on local disk; verdict rests on the published label
  lineage above, which the rules page itself blesses as an allowed example.)

### m7 surface model (scrollprize/surface_m7_nnunet) — ALLOWED for what it is (segmentation, zero ink supervision)

- Model card (fetched 2026-12-18): nnU-Net v2, `Dataset100_VesuviusSurface`,
  786 training volumes from the Kaggle *Surface Detection* competition;
  labels background/surface/ignore — **surface segmentation, no ink
  information at all**. Apache-2.0.
- The 2026 Kaggle surface-detection dataset predates the 2027 GP scan set
  (20250821…/20251110… volumes), and the rules page names m7 as an allowed
  example. Even if a training volume touched a reserved region, with no ink
  target it carries no reserved **ink** supervision; as a surface prior it
  is usable at inference only via crop-local re-prediction (P4 rule), so it
  is relevant to P4 mainly as a *data-source* prior (it generated the m7
  surface predictions our seed-hunt uses), not as an ink init.
- → **allowed** (with the exact Kaggle volume manifest recorded as
  UNRESOLVED below; low risk, no ink channel).

### DINOVOL (scrollprize/dinovol_v2_ps8_with_paris4_352500) — ALLOWED by explicit rules exception

- Model card (fetched 2026-12-18): DINOv2/v3-style **self-supervised**
  pretraining (DINO + iBOT + KoLeo + Gram anchoring), no task head, no
  labels, hence no ink supervision by construction. Training data: 11
  open-data volumes — 0009B, 0500P2, 0814, 1299, 0343P, 0332, **0139**,
  MAN5, 1451, MANB, Paris4. None of them is a GP volume, so it does not
  even need the exception; the page names DINOVOL checkpoints as an
  explicit allowance anyway ("trained or produced partly using reserved
  data, but without information about ink").
- Our local reference copy of the identical weights: the dino_guided
  reproduction doc pins `checkpoint_step_352500_paris4.pt` sha256
  `5fb1cf4bd831275bdea28ba522ee76641aa1e42f194a61a7fdb25b0c6670083a`
  (`~/tools/villa/vesuvius/docs/dino_guided_ink_reproduction.md`).
- Lineage citation: github.com/ScrollPrize/villa/tree/main/dinovol +
  huggingface.co/scrollprize/dinovol_v2_ps8_with_paris4_352500.
- → **allowed**.

### ATLAS-15k (Qualzz20/ATLAS-15k, rev fabd0c5) — ALLOWED (explicit exception, with a patch filter to apply)

- Dataset card at the pinned revision (README mirrored to
  `p4-init-lineage-evidence/atlas-15k-readme-at-fabd0c5.md`): 14,678 recto
  **surface-geometry** patches over 28 scrolls; no ink labels. Matches the
  rules wording "It contains surface geometry only".
- The dataset ships a `3DINK_PRIZE_ALLOWED` bool (true 12,868 / false
  1,810; reserved interval `[floor(2Z/3), Z)` at level 0 over the 13 GP
  reference scans). Usage rule for us: **train only on rows where
  `3DINK_PRIZE_ALLOWED == true`**, and re-check any CT crops taken around a
  patch separately (card's own caveat).
- → **allowed as geometry supervision when patch-filtered**.

### dino_guided chain (villa teacher/v1/v2/v3 — candidate full_3d inits) — INELIGIBLE as-is (derived from a reserved-touching teacher on reserved data)

Not on the card's five-init list, but it is the villa `full_3d` lineage the
W2 restart path would most naturally initialise from, so audited here:
`dino_guided_teacher.json` trains on 8 roots incl. **pherc0139** (non-GP,
fine) — but the v1/v2/v3 phases train **exclusively on PHerc. Paris 4**,
whose **native 9 µm scan is a GP volume** (Paris 4 2.4 µm is fine; the
9 µm volume 20251124… class of the same physical region is inside the
reserved-region clause "any other scan, at any resolution, covering the
same physical region"). The v1/v2/v3 checkpoints are additionally distilled
pseudo-labels (teacher × DINO similarity), i.e. "training in any form".
The teacher (step-60000, W&B 76ezvyks) is the only link whose full 8-volume
label list we can see; its own Paris-4 9 µm component is not resolvable
from our docs. Until someone re-derives them with a reserved carve, treat
v1/v2/v3 (and the teacher if it touched Paris-4 9 µm) as
**INELIGIBLE for P4 initialization** (evidence:
`~/tools/villa/vesuvius/src/vesuvius/ink_detection/configs/dino_guided_*.json`,
`~/tools/villa/vesuvius/docs/dino_guided_ink_reproduction.md`).

## Summary table

| Init | Ink supervision from reserved region? | Verdict for P4 init |
|---|---|---|
| ink_9um hybrid_3d2d step-075000 | No (4 scrolls, none GP; on-disk config verified) | **ALLOWED** |
| reader-v3 | No (8 scrolls, none GP; archived config) | **ALLOWED** |
| reader-v4 | No (label corpus ⊆ reader-v3 corpus) | **ALLOWED** |
| m7 surface model | No ink channel at all (segmentation) | **ALLOWED** (Kaggle manifest UNRESOLVED, low risk) |
| DINOVOL paris4-352500 | No (SSL, no task labels; 11 vols, none GP) | **ALLOWED** (explicit rules exception too) |
| ATLAS-15k @ fabd0c5 | No ink (surface geometry only) | **ALLOWED** filtered by `3DINK_PRIZE_ALLOWED` |
| dino_guided v1/v2/v3 (and possibly teacher) | Yes — distilled pseudo-labels trained on PHerc Paris 4 9 µm (GP physical region) | **INELIGIBLE as-is** |

## Unresolved / follow-ups (recorded, not blocking)

1. m7 / Dataset100 exact volume manifest — Kaggle competition data list not
   re-fetched here; m7 carries no ink target so residual risk is only
   surface geometry from a reserved region (the rules bar *any* training
   "in any form" on reserved data — geometry too. If we ever initialise an
   ink net from m7, cite the Kaggle dataset listing then).
2. reader-v4 checkpoint bytes not on local disk (verdict is lineage-based,
   not hash-verified here).
3. "Any other scan covering the same physical region" means the W1b carve
   inventory (t_44a602ca) must map each GP volume to all its resolutions
   (e.g. PHerc1447 has 8.64 µm AND appeared in FL lists; PHerc0343 ≠ 0343P
   naming trap: 0343P is the FL scroll, 0358 not 0343 — verify ids, not
   names).
4. The p4-3d-ink-go-no-go.md claim "reserved set includes PHerc0139" and
   the C4/C5 disqualifier phrasing "PHerc0139 — a 2027 Grand Prize reserved
   volume" need correction (0139 is NOT GP; the C4/C5 0139 exposure is a
   2.4 µm-scan corpus fact, and 0139's own volumes are outside the reserved
   set; its Title-Prize mention is what likely caused the confusion). The
   C4/C5 ineligibility reasoning changes; the tile-dependency disqualifier
   stands.

## Method (reproducible)

- Live rules page fetched 2026-12-18, GP volume list and reserved/exception
  wording extracted from HTML (`/tmp/prizes.html`, transcription in
  `p4-init-lineage-evidence/grand-prize-2027-volumes.json`).
- ink_9um checkpoint loaded with torch on `main` host, embedded `config`
  dumped (datasets/segments/scrolls above).
- reader-v3 `train_config.json` (GitHub main) archived into this evidence
  dir; scroll set cross-checked against the GP list programmatically.
- HF cards fetched 2026-12-18: scrollprize/ink_9um,
  scrollprize/surface_m7_nnunet, scrollprize/dinovol_v2_ps8_with_paris4_352500,
  Qualzz20/ATLAS-15k (README at fabd0c5 mirrored), domenicor046/reader-v2-labels,
  github.com/DomRusso2/reader-v3|v4 READMEs.
