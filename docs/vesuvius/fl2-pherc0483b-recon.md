# FL2 recon — PHerc0483B grow + flatten + ink (t_17b1e4ec)

Date: 2026-12-08 (UTC). Sibling of `p0-c3-report.md`; executes the FL2
recon plan in `fl2-target-pherc0483b.md`. Target: **PHerc0483B**, prize
volume `20251124083638`, **8.64 µm**, CC BY-NC 4.0, first of its surfaces
grown by us (data browser showed 0 segments). G5/P0 unchanged (PHerc0826).

## Verdict

**Recon executed; pipeline transfers to the second FL scroll. Honest
negative for letters in this first patch.** The full A6/0826 chain ran
end-to-end on 0483B with zero local source volumes:

```
S3 range-read seed hunt → vc_grow_seg_from_seed (3.70 cm² recto patch,
no sheet jumps) → flatboi flatten → flatten.tifxyz                  [committed]
→ vc_render_tifxyz 28-slice surface volume (28×2260×2240 @ 8.64 µm)
→ vesuvius.ink_detection.inference.infer, released ink_9um hybrid_3d2d
  weights on MPS, --direction both                                   [committed]
```

C4 proxy screening tops out at **0.78** (reverse, r0/c1408, 17 letter-like
components) and **0.71** (forward, r1536/c384, 13) — above the 0826
first-patch negative (0.56) — but vision review of the four top windows
and both full-patch overviews sees grain and a diagonal ridge (fold /
sheet-topography) texture only, **no letterforms**. This is not a C5
pass, so no G10 filing clock starts. The ink model is *alive* on these
voxels (15.3 % / 13.9 % of pixels > 0.5 forward/reverse — the model is
not dead as it was on a wrong-scale render), which was the load-bearing
FL2 question: **released ~9 µm weights do fire on 8.64 µm renders**.

Fallback PHerc0268 (volume `20251110183117`) is NOT triggered: the card's
fallback triggers (empty GrowPatch / unusable normals / ink dead after an
honest 9 µm pass) all came back clean. Next FL2 step is target selection
across more of this scroll (lasagna-style region choice per the published
pipeline, more patches, or sheet-boundary-respecting seeds), not a new
volume.

## Commands (reproducible)

Tools identical to t_f3702c38: ScrollPrize/villa **stable
VC3D-f7756c7-2026-11-03-macos-arm64** (`~/tools/vc3d-villa`), villa
`vesuvius` package (uv py3.14, torch MPS), released checkpoint
`scrollprize/ink_9um/hybrid_3d2d-seed42/step-075000.pth`. G8 re-verified
before inference (`hf auth whoami` → TenaciousWii).

Volume: `https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0483B/volumes/20251124083638-8.640um-1.2m-116keV-masked.zarr`
Surface: `…/PHerc0483B/representations/predictions/surfaces/20251124083638-surface-20260413222639-surface-m7-L0-th0.2.zarr`

1. **Seed hunt (S3 range reads, repo streaming layer):** level-5 of the
   m7 L0 th0.2 surface prediction ∩ level-5 CT occupancy (sparse chunks
   404 → 0 fill; 39.7 MB total). Densest both-solid 16×16 window = 222/256
   at level-5 (z5,y5,x5)=(32,115,113) → fullres seed **(x y z) = (3616,
   3680, 1024)**. CT-occupancy gating applied from the 0826 lesson; seed
   rendered non-black first try.
2. **Grow:** `vc_grow_seg_from_seed --volume <S3 URL> --params {} --seed
   3616 3680 1024 --rng-seed 42` → **3.702 cm²** patch (57 generations,
   12 539 cells, grid 116×116). Growth jumped no sheets: max adjacent-step
   edge 20.16 voxels vs nominal 20.07 (0 edges > 45) — refinement for
   sheet jumps not required here.
3. **Crop + flatten:** largest fully-valid rectangle 112×111 grid points,
   then `OMP_NUM_THREADS=1 flatboi seg_crop.tifxyz --output flatten 200`
   → `x.tif/y.tif/z.tif` tifxyz (scale 0.05).
4. **Render:** `vc_render_tifxyz --volume <S3 URL> --segmentation flatten
   --zarr-output s.zarr --scale 1 --group-idx 0 --num-slices 28 --voxel-size
   8.64 --voxel-unit micrometer --flip-normals` → 28×2260×2240 uint8, mean
   52.1, max 255 (real CT; slice means 40.8–60.1, no black patch).
5. **Ink:** `python -m vesuvius.ink_detection.inference.infer s.zarr
   step-075000.pth ink_prediction.tif --device mps --batch-size 8
   --overlap 0.5 --blend-mode hann --direction both` → forward + reverse
   probability TIFFs (display rescale `(p−0.25)/0.5`).

Weights choice: 8.64 µm is the ~9 µm BM18 class (organizers' own surface
run on this volume is tagged `surface-inference-9um-pherc0483b`); the
released **ink_9um** hybrid is the right-scale released model — no silent
resampling of level-0, no 2 µm canonical model on these voxels.

## Committed artifacts (`vesuvius/_data/fl2/`, ~47 MB)

| File | What |
| --- | --- |
| `pherc0483b-p01-grown.tifxyz/` | GrowPatch output (full 116×116 grid) |
| `pherc0483b-p01-grown-crop.tifxyz/` | grown patch cropped to largest valid rect |
| `pherc0483b-p01-flatten.tifxyz/` | **flattened tifxyz** (flatboi) — the FL2 mesh deliverable |
| `pherc0483b-p01-surface.zarr/` | 28-slice rendered surface volume (zstd-9 recompressed, verified identical stats) |
| `pherc0483b-p01-maxproj.{tif,png}` | max-intensity projection (human view) |
| `pherc0483b-p01-ink-forward.tif` / `-reverse.tif` | released-weights ink predictions — **the ink renders** |
| `pherc0483b-p01-ink-forward.png` / `-reverse.png` | display-rescaled PNGs |
| `pherc0483b-p01-screen-*.png` | top C4 windows (fwd top1/top2, rev top1, rev highest-ink-mass) |
| `pherc0483b-p01-run.json` | full provenance + G6 byte ledger |

Source volume NOT committed (G6); checkpoint not committed (HF
re-downloadable).

## Gate accounting

| Gate | Status this run |
| --- | --- |
| G6 (≤500 GB) | VC3D remote cache +1.497 GB new this run (grow + 28-slice render streamed from S3; 1.741 GB cumulative) + 39.7 MB python seed-hunt probes. **≈1.54 GB this run, zero local source volumes.** |
| G7 (license) | PHerc0483B open data CC BY-NC 4.0, public; research reuse only; no discovery claim → no embargo tension |
| G8 (HF) | re-verified before inference (`hf auth whoami` → TenaciousWii; gated `ink_9um` checkpoint reachable) |
| G9 | second-FL-target lock (PHerc0483B) honored; G5/P0 (PHerc0826) untouched |
| GPU booking | MPS-only single-model run, nothing co-loaded |

## Screening detail (C4 seam, honest negative)

Repo `vesuvius.screening.screen_render` over both predictions
(256 px windows = 2.21 cm × 2.21 cm at 8.64 µm/px, stride 128): 256
windows per direction. Top forward 0.7107 at (1536,384), letter_like 13;
top reverse 0.7783 at (0,1408), letter_like 17; highest ink-mass window
(1280,640) ink_mass 0.045. Vision review (both overviews + 4 crops):
grain + one diagonal bright ridge across the patch; no stems, terminals,
baselines, or repetition. Proxy scores above the 0826 negative bar but
the C5 qualification bar (10 legible letters in 4 cm²) is **not met**.

## What this changes for FL2

- The 0826 pipeline transfers unchanged to a second volume (different
  zarr, different voxel size, different surface model) — the campaign's
  "FL path must generalize" requirement holds so far for the tooling.
- First patch of a large scroll (volume is 102.6 × 72.1 × 72.1 mm) is a
  density-selected seed, not a text-dense region pick. The published FL
  guidance + the ridge texture suggest trying regions where the render
  shows banded relief away from fold lines, and/or many parallel patches.
- Ink model alive ⇒ no PHerc0268 fallback; FL2 stays in-flight on 0483B.

## Follow-ups (tracked on tracker, not this card)

1. FL2 patch fan-out: screen additional grown patches over promising
   render bands (next card; owner spark).
2. Consider `--inpaint` + larger `min_area_cm` params file for growth
   continuity across the next patches.
