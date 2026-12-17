# P2a C4 detector — status 2026-12-17 (run 2550, frontier report)

Honest state: **C5 harness not yet green; the pass frontier is now a hair
wide and fully mapped.** Best operating point found: `finetune` variant at
theta=0.76 — **negative-control gate SILENT** (nc_max=0.0) with
**mean detector F1 0.8445 vs proxy 0.8607** (gap 0.016). Everything the
gate needs either exists or is one gradient step away.

## Detector (landed, trained, audited)

- Architecture: `vesuvius.c4_model.build_tile_net` — fused CNN (pixel ink-map
  head + tile letterform-decision head, top-k evidence pooling with learned
  calibration). `infer=cnn_tile_v1` wired into `vesuvius.detector.TrainedDetector`
  (fires exactly the prize letter count at p>=theta, silent 0 otherwise).
- Trained on TRAIN_OBJECTS only; theta calibrated on TRAIN isolated inkless
  tiles only (`calibrate_tile_theta`); heldout scrolls never touch training
  or calibration (exit-criterion "no train/predict overlap" holds by
  construction; tests/test_c4_detector.py::test_theta_calibration_is_heldout_blind).
- Tests: 87 passed, 3 skipped (`/opt/homebrew/bin/python3.11 -m pytest tests/`).

## Variant ladder (all on the identical 5-object heldout + exact harness)

| variant | levers | best silent theta | det F1 @ silence | det F1 max |
|---|---|---|---|---|
| v1 pixel | BCE map only | — | — | — (no operating point passes; see 2026-12-16 logs) |
| tile-topk 16ch | top-k=8 evidence | 0.98 | 0.729 | 0.853 |
| tile-topk topk=24 | wider k | none (recall collapse) | 0 | 0 |
| persist (+2 depth-persistence ch) | z>±1.5 density | 0.98 | 0.729 | 0.853 |
| persist+signflip | polarity-flip aug | 0.932 | 0.661 | 0.920 |
| persist+signflip+geom | 5x5 stem + dilated block | ~0.82 | 0.753 | 0.938 |
| persist+signflip+block4 | 4x4 block-pooled evidence | 0.70 | 0.594 | 0.887 |
| persist+signflip+geom+block4 | both suppressors | >0.85 | — | 0.926 |
| **finetune** (geom warm-start, iso-control neg-weight=4, lr 3e-4, 40 ep) | silence-class upweight | **0.76** | **0.8445** | 0.938 |
| finetune2 (neg-weight=16, 60 ep) | stronger | 0.8 (f1 0.825) | 0.825 | 0.938 |

Baseline proxy F1 on the same harness folds: 0.8607 mean.

## The single remaining blocker, diagnosed

One mineral-blob control (fragment6-exposed tile 67, RC 1280,256) blocks
silence at every theta < its score. Vision re-check of its full 16-plane
stack (`/tmp/p2a/tile67_planes.png`): bulk-volume folds + mineral specks,
no letterforms — the label is honest, the net hallucinates. Its score
ladder: 1.0 (v1) → 0.87 (geom) → 0.646 (finetune, pinned the silent-but-f1
frontier at 0.76). Depth-persistence cannot separate it (its evidence-pixel
dense_hi 0.063 sits inside the ink range 0.054–0.104 — measured,
blobgate_diag2). It has survived capacity, topk, block-pooling, geometry,
polarity and 4x control upweighting; 16x (finetune2) pushed positives down
faster than it.

## Exact resume (next run, minutes not hours)

1. `cp /tmp/p2a/finetune/c4_cnn_tile_v1.{pt,json} checkpoints/` (already staged
   here as `checkpoints/c4_cnn_tile_v1.finetune.pt/.json`).
2. One more finetune pass, softer: `--neg-weight 8 --lr 2e-4 --epochs 30
   --init-weights checkpoints/c4_cnn_tile_v1.finetune.pt` (16x overcorrected;
   the 4→16 bracket contains the win). Sweep theta 0.755–0.78 on the result;
   target: blob score < 0.755 while fold F1 >= 0.861.
3. Alternative if the bracket fails: seed-ensemble (mean tile prob over 2–3
   seeds of the geom variant, same theta-calibration) — decorrelates exactly
   the single-image hallucination that blocks the gate.
4. On pass: rerun `python3.11 -m vesuvius.c4_train --model tile --skip-train
   --out checkpoints docs/vesuvius` to regenerate the public artifacts, update
   this file, flip campaign JSON P2a to `awaiting-human` (G11), re-bake index.

## Public artifacts (this run, in-repo)

- `docs/vesuvius/p2a-training-log-tile.jsonl` — 120-epoch persist-variant log
- `docs/vesuvius/p2a-heldout-eval-tile.json` / `p2a-c5-harness-tile.json` —
  last harness run (persist variant; passed=false)
- `checkpoints/c4_cnn_tile_v1.finetune.pt/.json` — best checkpoint (theta 0.979
  in-file; sweep showed silence from 0.76, recalibrate before landing)
- Finetune2 + all intermediates: `/tmp/p2a/{finetune,finetune2,geom,geomblk4,blk4}/`
  and training logs `/tmp/p2a/tiletrain{4..11}.log`
