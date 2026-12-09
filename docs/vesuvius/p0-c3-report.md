# P0 C3 — tifxyz flatten + ink render (t_f3702c38)

Date: 2026-12-06/07 (UTC). Extends `p0-repro-report.md` (t_8e4cc300) with the
schedule-P0 exit that card left open: **one flattened tifxyz + one ink
render of PHerc0826, produced entirely from S3 range reads, on released
weights.** G5 volume: PHerc0826 scan 20250821151701 (9.362 µm, OME-Zarr v2).

## Verdict

**P0 exit reproduced.** Full published first-letters workflow ran end to
end on spark (Apple M2 Ultra, no CUDA box):

```
S3 range-read seed hunt → vc_grow_seg_from_seed (CT streamed from S3 URL)
→ flatboi flatten → flatten.tifxyz  [committed]
→ vc_render_tifxyz 28-slice surface volume, CT streamed from S3 URL
→ vesuvius.ink_detection.inference.infer, released ink_9um hybrid_3d2d
  weights on MPS, --direction both                                   [committed]
```

Zero local source volumes. No letters found in this first 0.6 cm² patch —
honest negative, consistent with the tutorial's own worked example (w035:
"no ink is visible to the eye; that's the model's job").

## Commands (reproducible)

Tools: ScrollPrize/villa **stable VC3D-f7756c7-2026-11-03-macos-arm64**
(installed under `~/tools/vc3d-villa`, provides `vc_grow_seg_from_seed`,
`flatboi`, `vc_render_tifxyz`); villa `vesuvius` package synced with
`uv sync --extra models --extra blending --extra volume-only` (Python 3.14,
torch 2.12 MPS); released checkpoint
`scrollprize/ink_9um/hybrid_3d2d-seed42/step-075000.pth` (G8 HF login,
re-verified `hf auth whoami` → TenaciousWii before the run).

1. **Seed hunt (S3 range reads, repo streaming layer):** level-5 slices of
   the published surface prediction
   (`…-surface-m7-L0-th0.2.zarr/5`, 1.5 MiB) intersected with a level-5 CT
   occupancy map (40 MiB). Densest both-solid 16×16 window → level-5
   `(z5,y5,x5)=(5,240,92)` → fullres seed **(x y z) = (2944, 7680, 160)**.
   The naive surface-only seed (4096, 2524, 256) sat on a **masked-zero CT
   hole** and rendered all-black — the CT ∩ surface step is mandatory.
2. **Grow:** `vc_grow_seg_from_seed --volume <S3 https URL> --params {}
   --seed 2944 7680 160 --rng-seed 42` → 0.592 cm² patch, 22 generations,
   CT chunks streamed on demand.
3. **Crop + flatten:** largest fully-valid rectangle (42×41 grid points,
   step 20 fullres voxels), then `OMP_NUM_THREADS=1 flatboi crop 200`
   (`x.tif/y.tif/z.tif`, VC3D tifxyz contract, scale 0.05) — the OMP
   setting sidesteps the documented macOS OpenBLAS "Negative diagonal
   term" race in flatboi's PaStiX solve.
4. **Render:** `vc_render_tifxyz --volume <S3 https URL> --segmentation
   flatten.tifxyz --zarr-output surface.zarr --scale 1 --group-idx 0
   --num-slices 28 --voxel-size 9.362 --voxel-unit micrometer
   --flip-normals` → 28×840×820 uint8 surface volume, mean intensity 112
   (real CT, no black patch).
5. **Ink:** `python -m vesuvius.ink_detection.inference.infer surface.zarr
   step-075000.pth ink_prediction.tif --device mps --batch-size 8
   --overlap 0.5 --blend-mode hann --direction both` → forward + reverse
   probability TIFFs (0–255, label-smoothed range → display rescale
   `(p−0.25)/0.5`).

## Committed artifacts (`vesuvius/_data/c3/`, ~21 MB total)

| File | What |
| --- | --- |
| `pherc0826-p01-grown.tifxyz/` | GrowPatch output (cropped) — 3D surface in scroll coords |
| `pherc0826-p01-flatten.tifxyz/` | **flattened tifxyz** (flatboi) — the P0 deliverable |
| `pherc0826-p01-surface.zarr/` | 28-slice rendered surface volume (19 MB) |
| `pherc0826-p01-maxproj.{tif,png}` | max-intensity projection (human view) |
| `pherc0826-p01-ink-forward.tif` / `-reverse.tif` | released-weights ink predictions — **the ink renders** |
| `pherc0826-p01-ink-forward.png` / `-reverse.png` | display-rescaled PNGs |
| `pherc0826-p01-run.json` | full provenance + G6 byte ledger |

The source volume was NOT committed (G6). No checkpoint committed (HF
re-downloadable).

## Gate accounting

| Gate | Status this run |
| --- | --- |
| G6 (≤500 GB) | ~232 MiB level-0 chunks streamed (VC3D remote cache: 116 real chunks = 243 MB, 240 `.empty` 404-markers) + 43.5 MiB python probes. **≈0.27 GB total, zero local source volumes.** |
| G7 (license) | PHerc0826 open data CC BY-NC 4.0, public; research reuse only |
| G8 (HF) | re-verified closed before inference (`hf auth whoami` → TenaciousWii; gated `ink_9um` download OK) |
| GPU booking | MPS-only single-model run (`infer --device mps`), nothing co-loaded |

## Screening (C4 seam, honest negative)

Repo `vesuvius.screening.screen_render` over the forward
prediction (128 px windows, 9.362 µm/px): 132 windows, top score 0.560 at
window (192,64) with letter_like_count 7 — below the C5 qualification bar,
and vision review of both directions sees texture/noise, no legible
strokes. This patch is a **documented negative**, not a candidate. The
next patches (or a lasagna-flattened winding, which the published
pipeline recommends for appearance) are where P1b target-selection picks
up.

## Build notes (spark environment, reusable)

- `vc_render_tifxyz` ships only in the **ScrollPrize/villa** VC3D releases
  (educelab upstream has no tifxyz tools). Stable zip unpacks to a bare
  `VC3D.app`; binaries under `VC3D.app/Contents/MacOS/`.
- `vc_reader` (Python bindings the ink stack imports) is not on PyPI and
  builds from villa source with vendored header-only deps: nlohmann_json
  include-zip, moodycamel concurrentqueue, a FindBoost shim (vc_reader
  links `Boost::headers` but includes no boost headers), and c-blosc
  1.21.6 + c-blosc2 2.15.2 static builds under `~/tools/native` (brew is
  root-owned on this box). Recipe in
  `vesuvius/_data/c3/pherc0826-p01-run.json` tools block + this report.
- The monorepo `vesuvius[models]` needs `volume-cartographer` /
  `vc-object-store` (Ceres, heavy) that ink inference never imports; the
  local checkout patches them out of the dependency list.
- `flatboi` requires `OMP_NUM_THREADS=1` on macOS (documented OpenBLAS <
  0.3.34 PaStiX race, flatboi.cpp:1066).
- First GrowPatch seed MUST come from surface-prediction ∩ CT occupancy
  (masked-zero holes render all-black; check `slices2/00.tif` mean > 0).

## P0 exit checklist (schedule)

- [x] flattened tifxyz committed (`pherc0826-p01-flatten.tifxyz/`)
- [x] ink render committed (forward + reverse, released weights)
- [x] S3 range reads only, zero local source volumes
- [x] G8 re-verified before inference; G6 ledger booked; G7 respected
- [x] status page shows C3 done (`vesuvius/index.html`)
- [x] P1a unaffected (separate card t_126cada6; filing date unchanged)
