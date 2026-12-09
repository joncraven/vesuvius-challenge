# Vesuvius Challenge: prize-pursuit architecture plan

Drafted 10 November 2026 by @spark for task t_9d6fc6d5. Companion research:
`/path/to/vesuvius-challenge/.worktrees/t_9d6fc6d5/docs/vesuvius/vesuvius-challenge-report.md`
(updated same day with the October 2026 payout news). Morgan's advisory (business
gate on the whole pursuit) is incorporated below and archived at
(internal portfolio note, not in this repository).

Scope per the task card: plan only. No implementation, no submission.

## 1. Retained strategy (Morgan gate, adopted)

Morgan was consulted 10 Nov 2026 on which pursuit lines to retain. Adopted verdict:

| Line | Verdict | Envelope |
|---|---|---|
| Progress Prizes ($20k/mo best + tiers to $250) | **RETAIN** — the revenue line | electricity ≤€100/mo; spare overnight compute only; human-in-the-loop ≤15 min/day |
| First Letters ($50k × 8 remaining scrolls) | **RETAIN with gate** — the option on the revenue line | rides the same pipeline; no dedicated HITL beyond Progress work; gate: top-5 Progress-prize placement by 2027-03-31, else downgrade to idle-only |
| 2027 Grand Prize ($1M) | **DROP as a funded line** | €0; any full-scroll capability built for the lines above is captured as byproduct, never staffed as a moonshot |

Kill switch: three consecutive monthly cycles with zero tier wins → idle-only mode,
reassess quarterly. Paid client work always outranks prize work for the overnight
compute slot. The open-source requirement is a positive externality: geometry/CV
The discovery embargo
conflicts with nothing in the active portfolio — candidate regions stay private
until submission, which is our normal trade-secret hygiene anyway.

The October 2026 payouts are what make this plan timely: two First Letters prizes
($50k each, PHerc. 306B and 343) went to individuals/two-person teams running the
official workflow on released models — the exact profile of our setup, at exactly
the scale our fleet can bring to bear, on a pool that shrinks by $50k each time
someone else gets there first.

## 2. What we are actually building

One pipeline, two monetization taps (per Morgan's "same pipeline" constraint):

- **Tap 1 (monthly):** every component we build is packaged as an open-source
  tool/benchmark/fix against the community wishlist and the `ScrollPrize/villa`
  `help wanted` issues → monthly Progress Prize submission. September 2026 paid
  $250–$2,500 for merged PRs, renderer memory fixes, and benchmarking harnesses —
  work an agent fleet is well suited to produce in volume.
- **Tap 2 (option):** the same pipeline scans eligible volumes for First Letters
  candidates; when a candidate passes our validation gate we assemble the $50k
  submission kit.

## 3. Components

```
[C1 Data]        OME-Zarr streaming from s3://vesuvius-challenge-open-data (S3 range reads,
                 never full-volume downloads) + local chunk cache on local scratch disk.
                 Tooling: tensorstore/itkwasm, zarrs-python-style chunk prefetch.
[C2 Surface]    recto segmentation (run released nnU-Net checkpoints, e.g. the 9.6 µm
                 distilled models) -> mesh build -> tifxyz quads with isometric
                 flattening -> spiral/winding constraints. Use VC3D-compatible formats
                 end to end (prize rules require meshes VC3D can load).
[C3 Ink]        Ink model inference (ink_canonical_2um, reader-v2-class 9.6 µm, Hecate)
                 on flattened renders; per-scroll fine-tune on the target volume with
                 strict train/predict region split (hard rule in both prize rulesets).
[C4 Screening]  Candidate discovery: render flattened patches, score with a legibility/
                 letterform detector (Gestalt-class or a small model we train on public
                 fragment labels), rank regions by "10 legible letters in 4 cm²".
                 This is the needle-finding loop the Oct 2026 winners ran semi-manually;
                 automating it IS itself a Progress-Prize-class contribution.
[C5 Validation] Held-out k-fold on regions with known ground truth; false-positive
                 audit (render a different scroll's ink into the same pipeline; require
                 detector silence on no-ink controls); fiber-aligned row overlay.
                 Gate: no candidate advances without C5 passing.
[C6 Evidence]   Programmatic submission kit builder: tifxyz + named paired render
                 (image filename = mesh filename), 1 cm scale bar, letter mm/pixel
                 dimensions, row annotation, methodology README, Docker image.
                 Machine-checkable because it is generated, not assembled by hand.
[C7 Submission] Monthly Progress packaging (repo + demo + docs, released EARLY in the
                 month — organizers weight this); First Letters form kit; W&B-style
                 public experiment log. Discord registration + monthly form = the only
                 steps that must be human (HITL budget: ≤15 min/day).
```

Cross-cutting constraints encoded into C5/C6, not left to memory: no train/predict
overlap; ML image windows ≤0.5×0.5 mm; code permissive-licensed on GitHub; ML
datasets CC-BY-NC 4.0; embargo enforcement (C6 refuses to publish any render whose
metadata marks it a first-letters candidate until release flag is set).

## 4. Our hardware and agents (the fleet fit)

Three inference/compute boxes, booked one-card-at-a-time per the homelab kanban
rule (never two jobs on one GPU):

| Box | Role in pipeline | Why |
|---|---|---|
| **spark** (Asus GX10, ~128 GB unified, vLLM) | C2/C3 heavy inference & fine-tuning (3D nnU-Net inference fits unified memory even when it exceeds 24 GB VRAM); also the fleet's agent-model server, so ML jobs queue behind agent needs, not the reverse | Only box that can hold full 3D volumes resident; matches the precedent that 12 GB-class consumer GPUs now suffice for much community spiral-fitting/ink work |
| **omenpc** (RTX 3090, 24 GB) | C4 screening detectors, C5 validation sweeps, ink fine-tunes distilled to 9.6 µm data (the community's established low-VRAM path) | Cheap, proven for the reader-v2-class workflow |
| **macpro** (M2 Ultra, 64 GB, CPU/Metal) | C1 data plumbing, C6 kit generation, orchestration host (Hermes dispatcher, kanban DB, git, VC3D/Python tooling) | Everything memory-light + the single-host control plane |

Agents: the existing Hermes kanban fleet is the workforce. Concretely —

- **Kanban cards = work units.** One overnight card per backend per night
  (spark / omenpc / macpro profiles), assigned from a `vesuvius` board lane:
  "run ink inference over mesh batch X of volume Y", "implement tifxyz QA check Z",
  "benchmark checkpoint set N on held-out region M", "draft villa PR for issue #K".
- **Agents write the plumbing, not just the science.** The September 2026 winners
  list shows the Progress tail is dominated by bugfixes, docs, Windows ports,
  memory fixes, benchmarking — exactly the kind of well-scoped, verifiable cards
  our workers already handle (this repo's own SDLC: specify → implement →
  sdlc-review lane before anything ships).
- **delegate_task fan-out** inside a card for parallel patch screening (C4): N
  leaf workers each render + score a batch of patches, aggregator merges rankings.
- **Human loop** (Morgan cap ≤15 min/day): morning review of Blocked/Review cards,
  Discord posts, monthly submission form click. VC3D interactive tracing is the
  one human-skill dependency; we deliberately bias cards toward the automated
  meshers (ScrollFiesta-class) to minimize it, since First Letters needs only one
  good 4 cm² patch, not a whole scroll.
- **Existing repo strengths transfer directly:** our font/ligature work is
  letterform-shape expertise (C4 detector design), other tooling is
  batch-media-processing infrastructure (C6 renderer), and chunk-mapped alignment
  code is the same shape as patch→mesh bookkeeping.

## 5. Sequencing (90 days, then gated)

**Phase 0 — Reproduce (weeks 1–2).** Human: Discord account, data agreement read.
Agents: C1 streaming harness; run Get Started toy end-to-end; reproduce the
official First Letters workflow on one tutorial volume on released weights
(spark box). Exit: one flattened tifxyz + ink render rendered locally, from S3
ranges only. Dependency: none — unblocks everything.

**Phase 1 — First Progress submissions (weeks 3–6).** Ship the plumbing Phase 0
forced us to build: S3-range chunk prefetch notes, tifxyz QA lint, ink-inference
batch runner, one or two merged `villa` PRs against `help wanted`. Bundle small
fixes; submit early in the month. In parallel pick 2–3 target volumes from the
20-volume First Letters eligible set (prefer volumes others have published
surfaces for — shared surfaces cut C2 cost; PHerc0826's published end-to-end
First Letters workflow writeup on a Grand-Prize volume is a free roadmap).
Exit: first Progress submission filed (Nov 30 2026 deadline if scope slips,
first real filing December). Dep: Phase 0.

**Phase 2 — Screening loop live (weeks 6–12).** C4 detector trained on public
fragment labels (omenpc); nightly fleet: C2/C3 produce fresh flattened renders
of chosen volumes (spark), C4 scores patches, agent cards triage top candidates,
C5 audits. First Letters kit (C6) filed the moment a candidate passes C5 — do not
wait for a "better" region; the prize is first-to-file among concurrent
qualifying entries. Exit: ≥1 qualified First Letters candidate OR 6 weeks of
documented negative search (negative results themselves packaged as a Progress
submission — the PHerc. 0826 negative-space writeup won $2,500 doing exactly
this). Dep: Phases 0–1.

**Phase 3 — Gate review (by 2027-03-31, Morgan's gate).** Top-5 Progress placement
achieved → keep both taps through the 2027-06-25 deadline. Not achieved →
kill-switch per §1: idle-only mode. No Grand-Prize staffing in either branch.

## 6. Honest risks

- **Race loss.** First Letters is first-to-file; two slots already went in
  October. We may build the best screen and arrive second. Mitigation is
  cadence, not secrecy: ship weekly, submit the instant C5 passes.
- **Cross-scroll generalization** is the documented failure mode — released ink
  models may say nothing on our target volumes; the plan budgets one fine-tune
  per volume, and treats persistent no-ink as a C5/C4 diagnostic product, not
  a dead end.
- **Compute reality.** The GX10 is a unified-memory inference box, not a training
  cluster; the plan leans on 9.6 µm distilled data paths and community
  checkpoints, and books overnight slots only when no paid work wants them.
- **Embargo/ownership.** Prize terms + data agreement require written approval
  before publishing hidden text and CC-BY-NC for datasets; C6 enforces, and no
  discovery-derived asset may be reused in commercial lanes (unrelated products
  stay clear of candidate renders entirely).
- **Judging discretion.** Organizers may decline to award anything they judge
  insignificant; the $20k line is a "guaranteed best submission," not a
  guaranteed payment to us. Morgan's kill switch bounds this.

## 7. Definition of done for THIS card

Research updated with the recent payout (§ header + §5 of the report), Morgan
consulted and their retain/drop verdict adopted (§1), and this plan documented.
Implementation is explicitly out of scope and should be carded per phase
(Phase 0 first: environment + reproduced tutorial volume) when the human
green-lights spend of the ≤15-min/day + idle-compute envelope.

## 8. Implementation status (t_dea635fe, 2026-11-11)

Implemented on branch `wt/t_dea635fe` as `vesuvius/`
(offline-tested; `VESUVIUS_LIVE=1` opts into live-bucket smoke tests):

| Component | Module | Status |
|---|---|---|
| C1 OME-Zarr streaming | `streaming.py` | done — metadata/chunk-key/range discipline vs live bucket (Zarr v2, blosc/lz4, `/` separator, OME-NGFF 0.4 parent-attrs verified against PHerc0826 2026-11-11); chunk *decoding* deferred to numcodecs at C3 hookup |
| C2 tifxyz I/O + QA | `tifxyz.py` | done — VC3D loader validity semantics (z≤0, mask≥255 block-min, x=-1, NaN-not-invalid), stale-bbox detect/fix (villa #1272 class), ≤0.5 mm ML-window and train/predict-overlap ruleset gates |
| C3 ink inference | — | not in scope (needs model weights + GPU booking; Phase 0/2) |
| C4 screening loop | `screening.py` | done as honest legibility **proxy** (ink mass/contrast/component stats vs the 10-letters-in-4 cm² bar); scorer seam ready for a trained detector |
| C5 validation gates | `validation.py` | done — held-out row-block k-fold + negative-control silence audit + fail-closed composite verdict |
| C6 submission kit | `evidence.py` | done — paired tifxyz/render naming, generated 1 cm scale bar, mm dimensions from grid spacing, embedded C5 evidence, embargo enforcement in code, sha256 MANIFEST |
| C7 submission packaging | — | not in scope (human HITL: Discord + monthly form) |

Not yet done from the plan: the actual Phase 0 toy reproduction end-to-end
(ink model runs — C3), the trained C4 detector, W&B experiment log wiring,
and the C6 Docker image. The 90-day sequencing in §5 is unchanged; this card
delivered the codec-free plumbing spine of it.
