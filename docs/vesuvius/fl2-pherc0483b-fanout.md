# FL2 patch fan-out — PHerc0483B (t_ed3ab9e3, tracker A11)

Date: 2026-12-09 (UTC). Sibling of `fl2-pherc0483b-recon.md`; executes the
A11 fan-out: additional grown patches over regions **spread away from
the p01 fold-ridge neighbourhood**, screened with C4, on released ~9 µm
weights. Target/volume/tools identical to the recon (PHerc0483B, volume
`20251124083638`, 8.64 µm voxels, CC BY-NC 4.0). G5/P0 (PHerc0826)
untouched.

## Verdict

**Honest multi-patch negative. Five additional patches (p02–p06,
25.45 cm² grown, jump-check clean on all five) render real CT and the
released ink_9um weights fire on every one (forward/reverse px>0.5
between 5.2 % and 8.9 %), but NO window anywhere qualifies for C5:
four proxy hits above the 0.8 escalation bar (p02 rev 0.916, p04 fwd
0.877, p05 fwd 0.942 + rev 0.820, p06 fwd 0.916) are ALL vision-
confirmed as ridge/edge/fiber texture, and every patch overview shows
grain + fold/crack texture with zero letterforms.**

With p01 this is **6 grown patches (~29.2 cm² total) over spread
regions of 0483B, including a different sheet depth (p04, z≈9680) and
the east flank (p06), all ink-dead at proxy AND vision level.** The ink
model is demonstrably alive on this volume — the failure is ink
presence on these surfaces, not tooling. This satisfies the FL2
"documented multi-patch negative" branch: **the PHerc0268 fallback
(volume `20251110183117`) is legitimately reopened** as the next FL2
decision (not executed unilaterally here — see Next steps).

## Seed selection (what changed vs p01)

p01's seed was CT-density-selected; vision review of the committed p01
maxproj showed the letterform search confounded by a bright diagonal
fold ridge (lower-left → upper-right). New seeds use the SAME rule
(level-5 surface prediction ∩ CT occupancy, densest 16×16 window,
threshold ≥185/256 both-solid) but are **spread by NMS** (pairwise ≥30
L5 cells ≈ 8.3 mm apart, Chebyshev/L2 mixed metric) and the **p01
footprint is excluded** (|Δz|<5 ∧ radius<42 L5 cells of (32,115,113)).
Scan streamed via the repo streaming layer: surface L5 1.9 MB + CT L5
37.7 MB = 39.7 MB (sparse 404→0 discipline; volume L5 chunks stored
uncompressed, surface zstd-blosc).

| patch | L5 window center (z,y,x) | fullres seed (x y z) | solid/256 | region |
| --- | --- | --- | --- | --- |
| p02 | (33,148,87) | 2800 4752 1072 | 212 | NW of p01, away from ridge |
| p03 | (34,125,154) | 4944 4016 1104 | 210 | NE quadrant same sheet |
| p04 | (302,152,53) | 1712 4880 9680 | 207 | **different sheet depth** (~70 mm along axis) |
| p05 | (34,83,151) | 4848 2672 1104 | 206 | −1.0 mm y band |
| p06 | (32,132,244) | 7824 4240 1040 | 196 | east flank (+13 mm x) |

Seeds + windows: `pherc0483b-fanout-seeds.json`.

## Pipeline (identical to t_17b1e4ec; skill vesuvius-c3-pipeline-macos)

Per patch: `vc_grow_seg_from_seed --params '{}' --rng-seed 42` → crop to
largest fully-valid rectangle → `OMP_NUM_THREADS=1 flatboi
--output=flatten.tifxyz 200` → `vc_render_tifxyz --num-slices 28
--voxel-size 8.64 --voxel-unit micrometer --flip-normals` →
`vesuvius.ink_detection.inference.infer` released
`scrollprize/ink_9um hybrid_3d2d-seed42/step-075000.pth` on MPS,
`--direction both`, display rescale `(p−0.25)/0.5`. G8 re-verified
before inference (`hf auth whoami` → TenaciousWii); checkpoint
re-downloaded (the recon's /private/tmp copy had expired).

**Jump-check (t_17b1e4ec rule) run on every grown grid before trusting
it:** all five patches p50/p99/p100 = 20.07/20.10/20.16 voxels with
**0 edges >45 → no sheet jumps** (`pherc0483b-fanout-jump-checks.json`).

| patch | grown cm² | crop grid | render shape (z,y,x) | render mean | ink fwd >0.5 | ink rev >0.5 |
| --- | --- | --- | --- | --- | --- | --- |
| p02 | 3.973 | 115×114 | 28×2320×2300 | 43.8 | 6.88 % | 6.08 % |
| p03 | 4.114 | 117×117 | 28×2360×2360 | 32.0 | 5.16 % | 6.20 % |
| p04 | 9.411 | 178×177 | 28×3580×3560 | 44.3 | 8.86 % | 7.86 % |
| p05 | 4.114 | 117×117 | 28×2360×2360 | 43.9 | 5.44 % | 7.05 % |
| p06 | 3.836 | 113×112 | 28×2280×2260 | 15.9 | 5.58 % | 5.24 % |

Note p04 (the deep-layer patch) grew to 9.41 cm² from EMPTY default
params — larger-`min_area_cm` continuity params (recon follow-up 2) are
not the limiter; ink presence is.

## C4 screening (repo `vesuvius.screening.screen_render`,
256 px windows = 2.21 mm squares at 8.64 µm/px, stride 128)

| patch | direction | top score | window | letter_like | >0.8 escalation |
| --- | --- | --- | --- | --- | --- |
| p02 | fwd | 0.7466 | r1408 c1280 | 15 | — |
| p02 | rev | **0.9159** | r1408 c640 | 29 | **yes → vision: texture only** |
| p03 | fwd | 0.7629 | r384 c1280 | 16 | — (vision-checked anyway: texture) |
| p03 | rev | 0.6457 | r512 c1152 | 10 | — |
| p04 | fwd | **0.8773** | r768 c896 | 25 | **yes → vision: grain/fiber banding only** |
| p04 | rev | 0.7783 | r2944 c1536 | 17 | — |
| p05 | fwd | **0.9415** | r1792 c0 | 32 | **yes → vision: col-0 patch-edge artifact band** |
| p05 | rev | **0.8198** | r1920 c0 | 20 | **yes → vision: same edge artifact** |
| p06 | fwd | **0.9159** | r896 c384 | 29 | **yes → vision: diffuse texture/edge** |
| p06 | rev | 0.7292 | r896 c768 | 14 | — |

Vision review covered every escalated window PLUS each patch's full
maxproj overview (5 overviews + 7 crops): grain, fold ridges, one
crack, papyrus-fiber banding, and a recurring **patch-edge bright-band
artifact** (p05/p06) the proxy counts as compact components. Zero stems,
terminals, baselines, or repetition anywhere. The ">0.8 WITH stroke-like
structure" escalation rule did its job: structure veto killed every hit.
**No C5 candidate named → no G10 filing clock.**

## Committed artifacts (`vesuvius/_data/fl2/`, per patch p0N ≈ p01 layout)

`pherc0483b-p0N-{grown,grown-crop,flatten}.tifxyz/`,
`-surface.zarr/` (v2 layout, lz4→zstd-9 SHUFFLE recompressed,
array-equality verified), `-maxproj.{tif,png}`,
`-ink-forward/reverse.{tif,png}` (PNGs display-rescaled),
`-screen-*.png` top windows, `-run.json` (provenance, per-patch G6
ledger, verdict). Shared: `pherc0483b-fanout-seeds.json`,
`pherc0483b-fanout-jump-checks.json`. Source volume NOT committed (G6);
checkpoint not committed (HF re-downloadable).

## Gate accounting

| Gate | This run |
| --- | --- |
| G6 (≤500 GB) | VC3D remote cache 1,699,944 KB → 6,568,386,560 B: **≈4.83 GB new across the 5-patch fan-out** (grow+render streamed from S3; p04's 28×3580×3560 render dominates), plus 39.7 MB seed-hunt probes. Zero local source volumes. Campaign cumulative still ≈2 % of cap. |
| G7 | CC BY-NC 4.0 open data; research reuse; no C5 pass → no filing, no public claim, embargo respected |
| G8 | `hf auth whoami` OK pre-inference; gated `ink_9um` checkpoint re-downloaded |
| G9 | PHerc0483B second-FL-target lock honored; G5/P0 (PHerc0826) untouched |

## What this changes for FL2

- Six patches, two sheet depths, ~29 cm², spread >8 mm apart: **0483B is
  holding honest-negative across regions, not just at one unlucky seed.**
  A11's documented-multi-patch-negative acceptance branch is met — the
  PHerc0268 fallback (volume `20251110183117`) is now legitimately in
  scope as the next FL2 decision.
- Proxy calibration: on 0483B the 256 px proxy saturates ~0.9 on ridge
  texture and patch edges ALONE; `letter_like_count` in grain runs 15–32
  where real text needs ≥10 IN ONE 4 cm² with structure. The vision
  structure-veto is load-bearing at this voxel scale — keep it, and
  consider masking the outer ~2 % patch border before scoring.

## Next steps (tracker, not this card)

1. **Decision card (owner):** close FL2-on-0483B as an honest-negative
   fan-out and open the PHerc0268 recon (its own G9-style target lock
   check first), OR one deeper 0483B sweep (e.g. 5 more seeds restricted
   to same-sheet flat bands with edge-masked screening). Cost per patch
   ≈ 0.7–2.5 GB stream + ~10 min MPS.
2. Screening hygiene (cheap, do with next batch): border-mask + raise
   the stroke-structure bar in the escalation rule.
