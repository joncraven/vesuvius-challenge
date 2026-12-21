# P4-W2 — crop-only infer stub + carve-filtered full_3d trainer (runbook)

Card: t_a6e02866 (lane P4, parents t_82abad32 + t_44a602ca). Date: 2026-12-20.
Status: interface + gates live; stub weight set committed; the overnight
`full_3d` train on omenpc is the next action (NOT started on this card).

## What landed

| Piece | Path |
|---|---|
| Crop-only inference entrypoint | `vesuvius/p4_infer.py` (`python -m vesuvius.p4_infer`) |
| Carve gate (reserved-z enforcement) | `vesuvius/p4_carve.py` over `vesuvius/_data/p4_reserved_carve.json` |
| Trainer wiring + lineage gate + smoke trainer | `vesuvius/p4_trainer.py` (`python -m vesuvius.p4_trainer`) |
| Villa full_3d training config (committed) | `vesuvius/_data/p4_villa_full3d.json` |
| One weight set (stub-quality, smoke-trained) | `checkpoints/p4_full3d_v1.pt` |
| Tests (offline green; torch-gated extras) | `tests/test_p4_crop_only_stub.py` |

## The hard rules, and where they are enforced

* **Crop-only (T1):** input is one raw CT cube ≤ 256³ voxels and ≤ 2.5 mm
  per side (`validate_crop_shape`); anything bigger is REFUSED (exit 2).
* **No segmentation at inference (T2):** the CLI *denies* `--surface-mask`,
  `--tifxyz`, `--occupancy`, `--grown`, `--flatboi`, `--mesh`,
  `--surface-distance`, `--segmentation`, `--support-bands`,
  `--layer-mask` (instant fail, exit 2 — never silently ignored);
  `infer_crop()` raises `SurfaceAtInferenceError` on any such kwarg; the
  patch plan (`plan_patches`) is pure sliding-window geometry over the
  crop's own voxels. Proven by
  `test_cli_refuses_surface_mask_flag` / `test_surface_mask_kwarg_instant_fail`.
* **Init lineage:** training initialisation only from an init the audit
  (`docs/vesuvius/p4-init-lineage-audit.md`) marks ALLOWED (or from
  scratch). `dino_guided*` inits are INELIGIBLE → refused at
  config-build, train, and **weight-load** time.
* **Reserved-z ban:** every training window goes through
  `CarveGate` (`vesuvius/p4_carve.py`) — reject `z_hi >= carve_z_threshold`
  on the 13 GP volumes, recomputed `floor(2·Z/3)` for other resolutions of
  the same physical region. `preflight_windows()` runs at config build;
  committed `TRAIN_REGIONS` keeps 0826 clipped at z≤11279 (carve@11280).
* **One weight set:** `checkpoints/p4_full3d_v1.pt`; no per-scroll variants.
* **No train/predict overlap:** the overnight run trains; scoring on
  reserved regions (card R2/t_31f21382) runs *after* it, never alongside.

## Offline verification (done, this box)

```
.venv/bin/python -m pytest tests -q            # exit 0 (torch-gated tests skip)
```

With torch (villa venv; villa `vesuvius` shadows the repo one — extend
`vesuvius.__path__`, see `p4_torch_checks.py` pattern in card notes):

* `resolve_training_mapping` + `TrainingConfig.from_mapping` accept the
  committed `p4_villa_full3d.json` (mode=full_3d).
* `smoke_train` → weight set; `p4_infer --model unet3d` loads it through the
  lineage gate; hand-corrupting the embedded verdict to INELIGIBLE makes the
  load refuse.

## Overnight full_3d train on omenpc (one 3090, no co-load)

Preconditions each night (G6/G7, no co-load on the 3090):

1. **Check nothing else on the GPU** (`nvidia-smi` idle) — rule: no
   train/predict overlap on the box.
2. **Init checkpoint.** The committed config ships `init="scratch"`. To use
   an ALLOWED init (ink_9um / reader-v3 / reader-v4), set `checkpoint` in a
   copy of `p4_villa_full3d.json`; the config builder refuses
   `dino_guided*`. NOTE: those inits are flat-mode 2D-stem nets — weight
   transfer into the `full_3d` unet needs `--model_type` matching or
   strict=False partial loading; scratch is the honest default until the
   R2 signal justifies the transplant.
3. **Dataset mounts.** Replace the `/path/to/...` `segments_path` /
   `volume_path` entries with the omenpc villas/label mounts (aligned-21
   segments for 0139/0814/1667/Paris4; 0826 segments whose windows all sit
   at z ≤ 11279). Re-run `preflight_windows` afterwards — it must not raise.
4. **Launch** (villa repo, its `.venv`):

   ```bash
   cd ~/tools/villa/vesuvius
   .venv/bin/python -m vesuvius.ink_detection.training.train \
       /path/to/p4_villa_full3d.json
   ```

   `out_dir` defaults to `/path/to/runs/p4-full3d-v1` — set it to a real
   omenpc path before launching.

5. **Harvest:** take the final EMA checkpoint, re-embed the lineage dict
   (`init`, `init_verdict: ALLOWED|SCRATCH`, carve json ref) as
   `checkpoints/p4_full3d_v1.pt` (single weight set — replace, don't add),
   and hand off to card **R2 (t_31f21382)** for first reserved-region
   scoring (≥1 region with legible strokes = GO signal).

## Quick demo (torch-free, any box)

```bash
python -m vesuvius.p4_infer --input slab.tif --out ink.tif            # heuristic stub
python -m vesuvius.p4_infer --input slab.tif --out ink.tif \
       --model unet3d --weights checkpoints/p4_full3d_v1.pt           # needs torch
python -m vesuvius.p4_trainer verdict dino_guided_v3                  # -> INELIGIBLE
```

`--out` writes uint8 ink `.tif` + float32 `.npy` + `.provenance.json`
(`segmentation_inputs_used: []` recorded per run).

## Known stub limitations (by design at this stage)

* Heuristic model and smoke weights are **not** ink detectors; they make
  the T1 interface concrete and offline-testable. Legibility claims come
  only after the overnight train + R2 scoring.
* `--model unet3d` runs whole-patch forward (no tiled stitching) — fine at
  ≤256³ stub scale.
* Villa-side dataset mounts stay `/path/to/...` placeholders until the
  omenpc run pins them (box-specific; gate logic is box-independent).
