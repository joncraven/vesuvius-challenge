# P4 — 3D Ink Detection Prize: GO/NO-GO determination

Card: t_6f013e83 (lane P4, gate G14). Prize: $150,000, deadline
2027-01-10 23:59 PT. Written verdict due 2026-12-20; posted 2026-12-10.

## Verdict: **NO-GO** (as of 2026-12-10)

No crop-only 3D ink prototype exists, and building one that satisfies the
reserved-z training ban cannot be verified feasible inside the window on our
compute envelope. Per the card's own rule — "NO-GO (default if the prototype
is missing): document why; do not burn the deadline on a
segmentation-dependent model" — we do not file, and we do not spend the
overnight-compute lane on an unproven 3D-native trainer. The verdict is a
snapshot, not a lock: the restart conditions at the bottom re-open it if a
prototype materialises before 2027-01-10.

## Rules verified against the live page (2026-12-10)

Quoted/paraphrased from https://scrollprize.org/prizes (fetched 2026-12-10;
amounts unchanged from the card — we do not restate amounts beyond the
$150,000 the card itself names):

- Inference takes a single 3D crop ≤2.5 mm per side (256³ at 9 µm is fine)
  and outputs an ink prediction **from the voxels in that crop only**.
  Training may use larger patches. No segmentation, mesh, or outside
  information at inference; intermediate quantities (surfaces, fibers) may be
  *predicted from the same crop*; post-processing is crop-local. Allowed
  extras: an umbilicus file, and simple blending of overlapping crops.
- One method — same weights and settings — applied unchanged to every
  evaluation scroll; no per-scroll fine-tuning or per-scroll parameters.
- Reserved eval = highest-z third of the z-voxel range of each 8–9 µm volume
  on the 2027 Grand Prize list (13 volumes; includes PHerc0826 and
  PHerc0268 — the G5/P0 volume and the FL2 fallback target). No training in
  any form (supervised, self-supervised, distillation, pseudo-labels, manual
  labels) on reserved data, and no model trained on them as teacher or
  initialisation.
- Explicit allowances: DINOVOL checkpoints and ATLAS-15k (rev fabd0c5,
  patches outside reserved regions) despite being partly reserved-touched —
  they saw no ink information. Community models trained on non-reserved data
  (reader-v3, reader-v4, ink_9um, m7 surface model) are eligible.
- Running the model on reserved regions during development (inspection,
  hyperparameter choice) is allowed; the final model must be trained only on
  other data.
- Expected winning bar: legible text in ≥5 of the reserved scroll regions,
  each revealing ≥10 consecutive letters on one line or two consecutive
  lines. If nobody reaches it, the jury may still award.

## Why NO-GO — three findings

### 1. Every ink model we own and run is segmentation-dependent

Our proven chain (P0 C3, t_f3702c38; cross-scroll reuse t_17b1e4ec) is:
grow surface → `flatboi` flatten → `vc_render_tifxyz` render → 2D ink map.
The released weight set we use, `scrollprize/ink_9um`
`hybrid_3d2d-seed42/step-075000.pth`, is a 2D U-Net body over a depth-fusion
stem trained in **flat mode** — surface-derived 17-slice Z windows of
render-aligned patches (`vesuvius/ink_detection/configs/aligned21_hybrid_3d2d.json`
in the ScrollPrize villa tree, `"mode": "flat"`). Its input is a function of
a segmentation. It cannot be pointed at a raw cube. The production 2D
inference entrypoint takes a render zarr produced from a tifxyz surface; even
the sparse native-volume path (`infer_full3d_tifxyz.py`) plans its patches
**from tifxyz occupancy and surface-distance masks** — segmentation at
inference, so ineligible as-is. There is no segmentation-free ink model in
the repo, the villa tree, or our checkpoint cache. This is exactly the
card's named failure mode: "do not burn the deadline on a
segmentation-dependent model."

### 2. No crop-only prototype exists anywhere in our footprint

`vesuvius/` in this repo has detectors over *renders* (`vesuvius/detector.py`
P2a seam, `vesuvius/screening.py` legibility proxy). `~/tools/villa/vesuvius`
has the trainer plumbing (`"mode": "full_3d"` dataset assembly,
`dino_guided_*.json` configs) but every shipped config either runs flat mode
or (dino_guided) is a full-3D self-distillation experiment whose training
volumes and label lineage have not been reserved-z audited by us. Nothing
loads a raw CT cube, emits an ink volume, and has ever been scored.

### 3. The reserved-z ban poisons our obvious training corpora — feasibility
   is unverified, not merely unfinished

The 2027 Grand Prize reserved set includes **PHerc0139**, and PHerc0139 is
one of four scrolls in the aligned-21 ink corpus our flat-mode trainer
indexes (`aligned21_fixed_scroll_prior.json` covers scrolls 0139, 0814,
1667, Paris4 across 29 representations). A crop-only model trained "on our
usual data" therefore inherits a reserved-volume component: every PHerc0139
patch overlapping its highest-z third must be carved out and the resulting
region list audited — a carve-up we have not started and cannot price inside
~6 weeks on idle overnight compute. The other big label source, PHerc. Paris
4 (2.4 µm, outside the reserved 8–9 µm set), differs ~4× in voxel scale from
the 8–9 µm eval regime; cross-scale transfer is exactly the generalisation
risk the rules reward against ("works across many scrolls").

## What would flip this to GO (restart conditions)

1. A crop-only prototype in this repo that takes a ≤256³ raw CT cube, emits
   an ink volume, trains on a region list with the highest-z third of every
   Grand Prize volume excluded, and uses one weight set. Cheapest credible
   path: the villa `full_3d` trainer initialised from the **rule-allowed**
   reader-v3/reader-v4/ink_9um or DINOVOL weights (per the rules these are
   permissible as teacher/initialisation because the allowance list covers
   them — verify the reader-v3/v4 lineage excludes reserved-region *ink*
   before relying on it), trained on non-reserved volumes only (0826/0483B
   lower two-thirds after region carve, plus any non-Grand-Prize 8–9 µm
   volume), evaluated by running the model on reserved regions purely as
   inspection.
2. Evidence of legible strokes in ≥1 reserved region from that prototype —
   the ≥5-region bar is a tuning target, the 1-region smoke signal is the GO
   signal.
3. Owner (G14) re-opens the lane with compute budget; per
   `vesuvius-prize-architecture-plan.md` the Grand-Prize-class line is not a
   funded lane, and P4 inherited that posture.

## What this does NOT close

- FL2, P2a/b/c, the Progress line, and the Grand Prize unroll are untouched
  (both explicitly out of scope on the card).
- The owner's G14 form click, if ever taken, remains a human gate; this card
  does not click it.
- If a prototype lands before 2027-01-10 23:59 PT, reopen t_6f013e83 with
  the restart evidence; the prize itself stays open to anyone until the
  deadline.

## Re-check addendum — 2026-12-16 (early look; verdict UNCHANGED: NO-GO)

The dispatcher pulled the card forward of the planned 2026-12-20 written
look, so the T1 re-check on disk was run today instead. Result is the same
and one new datum deserves recording honestly:

- **T1 (crop-only prototype) re-verified unmet.** No entrypoint in this repo
  takes a raw ≤256³ CT cube and emits an ink volume (grep for a crop-only
  path: zero hits in `vesuvius/`). Villa still ships `full_3d` plumbing
  only, unaudited by us.
- **New since 10 Dec: C4 ink CNN** (`c4_model.py`, `c4_train.py`, main @
  435a22c, 2026-12-15). This is real 3D-aware ink work — per-plane
  z-scored 16-plane CT input, InkNet v1 + v2-probe, leave-objects-out
  cross-scroll eval (heldout Paris1/1667/0051), heldout tile-AUC 0.666,
  P2a/C5 gate currently RED on negative-control silence. But it is **not**
  the P4 prototype: it consumes *prepared* Expanded9 128×128×16 tile
  stacks (a prepared-representation dependency, not a raw crop), and its
  **train split includes PHerc0139 objects** — a 2027 Grand Prize reserved
  volume — with no highest-z-third carve audit, so it is ineligible for P4
  training data as-is. It does not meet T1/R1/R2 and does not flip the
  verdict.
- **R1, R2 unchanged** (no in-repo crop-only trainer, no reserved-region
  smoke). **R3 (Owner compute/G14 reopen) still unanswered** as of this
  look; the 15 Dec dashboard comment is a reschedule, not R3.

The 2026-12-20 look should re-check T1/R1/R2 on disk again (C4 lineage
notably) and restate R3 state. Restart conditions above are unchanged.

## Re-check addendum — 2026-12-18 (R3 ANSWERED; verdict on disk UNCHANGED: NO-GO; restart lane OPEN)

The Owner answered the R3 question on the card (2026-12-18): **"R3" was
never a real gate.** Compute is delegated by kanban dispatch — if a task
exists and is prioritized, the resource is allocated. No budget re-open was
ever owed, and no work was being held back pending approval. The blockage
was ours: the technical bars (T1 crop-only prototype, T2 segmentation-free
inference, T3 reserved-z ban audit) are engineering work, not funding.

Disk re-check today (not the calendar):

- **T1 still unmet.** No entrypoint in `vesuvius/` takes a raw ≤256³ CT
  cube and emits an ink volume. Villa still ships `full_3d` plumbing only.
- **New since 16 Dec, assessed honestly: C5 harness went GREEN**
  (`cnn_tile_ens_v1`, 10-seed consensus, theta 0.77653, fold F1 0.8662,
  vesuvius-challenge main @ 2b09294). Still **not** the P4 prototype: same
  two disqualifiers as the 16 Dec addendum — it consumes prepared
  Expanded9 tile stacks, not a raw crop, and `c4_corpus.py` trains on
  pherc0139 objects with no highest-z-third carve audit.
- **R1/R2 unmet.** No crop-only trainer wired to a carve list; no
  reserved-region smoke.

**Because R3 evaporated, the restart path is now kanban work, not an Owner
gate.** The NO-GO stays the written verdict (it is accurate on disk), but
the lane is OPEN and executing: Week-1 cards are on the board under
t_6f013e83 — t_82abad32 (init lineage audit), t_44a602ca (reserved-z carve
inventory), t_a6e02866 (crop-only stub + carve-filtered `full_3d` trainer
wiring, depends on both), t_65437100 (final written checkpoint at execution
day). The scheduled 2026-12-20 "written look" duty moved to t_65437100.
Per the Owner's directive, do not expect the P4 lane to idle until 2027-01-10;
GO is posted only when R1+R2 hold on evidence. No G14 click. Prize facts
unchanged: $150,000, 2027-01-10 23:59 PT.

## Final written checkpoint — 2026-12-21 (t_65437100; verdict on disk: NO-GO maintained, restart executing)

The 2026-12-20 written-look duty (moved here by the 12-18 addendum) was run on
2026-12-21, the day after the last restart card (t_a6e02866) landed. Re-checked
on disk at vesuvius-challenge `main` @ 81bb7df, not from card claims:

- **T1 — crop-only entrypoint: MET.** `python -m vesuvius.p4_infer` exists and
  runs (`--help` verified live): raw CT cube in (multi-page tif / tif dir /
  local zarr v2 slab, ≤256³, ≤2.5 mm voxel rule), ink volume out (uint8
  .tif). T2 (no segmentation at inference) is enforced, not just documented:
  segmentation-derived flags/kwargs are refused outright (CLI exit 2, never
  silently ignored — `tests/test_p4_crop_only_stub.py` proves it; offline
  suite re-run green today, 4 torch-gated tests skip on the repo venv).
- **R1 — trainer wired to the reserved-z carve: MET.** `vesuvius/p4_carve.py`
  (CarveGate, single source of truth `vesuvius/_data/p4_reserved_carve.json`,
  reject rule z_hi ≥ floor(2Z/3) half-open, same-region other-resolution
  re-carve) is wired into `vesuvius/p4_trainer.py`: `preflight_windows()`
  refuses any training window intersecting a reserved carve at config build,
  and the committed villa config `vesuvius/_data/p4_villa_full3d.json` keeps
  GP 0826 clipped at z≤11279 (carve@11280) and excludes 0268 from train
  regions. Init lineage is gated too (dino_guided* refused at config-build,
  train, and weight-load). Weight set on disk: `checkpoints/p4_full3d_v1.pt`
  (50-step smoke train only, lineage-embedded).
- **R2 — legible reserved-region stroke evidence: NOT MET.** Zero reserved-
  region scoring output exists anywhere on disk. The harvest step is specced
  in the runbook (`docs/vesuvius/p4-crop-only-stub.md`), but no inference has
  been run on any reserved region, so there is no evidence of legible strokes
  in ≥1 reserved region. (Card-trail note: the runbook names t_31f21382 as
  the first R2 scorer, while that card itself puts R2 inspection out of
  scope for the overnight-train card — the R2 lane needs an explicit owner
  once the train produces real weights.)

**Verdict: NO-GO maintained** under the card's own rule (GO requires R1 **and**
R2 on evidence; R2 is empty). Open items, exactly:

- **T1: closed.** **R1: closed** (wiring + gates enforced and tested; a real
  multi-day train has *not* yet run — the smoke weights are not a candidate
  submission model). **R2: open** — the only remaining evidence bar.
- **Week-2 overnight train: CLEARED to run.** Card t_31f21382 (omenpc, one
  3090, no co-load, carve-filtered region list, allowed-init only) has both
  prerequisite artifacts on `main` (carve json @ b533b78, stub+trainer+runbook
  @ 81bb7df) and is promoted to `ready`. Nothing on the checkpoint path gates
  it; R2 scoring is downstream of the train, not upstream.

Prize facts unchanged: $150,000, deadline 2027-01-10 23:59 PT. G14 remains a
human click — not clicked. The NO-GO here is the *written-verdict* state, not
a lane closure: the restart lane is mid-flight (train → harvest → R2), and GO
gets posted when R2 evidence lands.

## Constraints check (card compliance)

- G6 (scratch cap): honored — this determination streamed no volumes beyond
  one rules-page fetch; the cited artifacts were already on disk.
- G7 (embargo/CC-BY-NC): honored — this doc publishes no candidate-region
  secrets; all cited corpora are public.
- No train/predict overlap: the doc *enforces* it by refusing a training run
  whose overlap audit doesn't exist yet.
- Prize amounts: $150,000 and deadlines restated from the live page and the
  card; not modified.
