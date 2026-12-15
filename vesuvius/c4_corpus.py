"""P2a corpus preparation: prepared representations -> per-object tile npz.

Reads the public Expanded9 training corpus (HF dataset
paranke/vesuvius-expanded9-training-data, CC BY-NC 4.0, labels derived from
official Vesuvius Challenge open data) and emits one npz per object with
uint8 CT tiles (128,128,16), ink-label tiles, mask tiles, and per-region
label/mask rasters kept outside the npz (re-read only for negative-control
selection by the eval step).

Split policy (leave-objects-out, object = the physical fragment/witness
prepared, never a tile or region):

- TRAIN objects: pherc0139-w016/017/028/039 (PHerc0139), fragment1/2-exposed
  (PHercParis2), phercparis4-w00 (PHercParis4), pherc0814-46527 (PHerc0814)
- HELD-OUT objects: fragment3/4-exposed (PHercParis1), fragment5-exposed +
  pherc1667-w028 (PHerc1667), fragment6-exposed (PHerc0051)

Held-out objects are different scrolls from every training object: the
documented failure mode of released ink models is failing on new scrolls,
so the C5 harness grades cross-scroll generalisation, not in-scroll recall.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

try:  # heavy deps only needed by load_object; keep the split lists importable
    import numcodecs
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = None
except ImportError:  # pragma: no cover
    numcodecs = None
    Image = None

TILE = 128
DEPTHS = 16

TRAIN_OBJECTS = [
    "pherc0139-w016", "pherc0139-w017", "pherc0139-w028", "pherc0139-w039",
    "fragment1-exposed", "fragment2-exposed", "phercparis4-w00",
    "pherc0814-46527",
]
HELDOUT_OBJECTS = [
    "fragment3-exposed", "fragment4-exposed",
    "fragment5-exposed", "pherc1667-w028",
    "fragment6-exposed",
]


def load_object(data_dir: Path | str, obj: str) -> dict:
    if numcodecs is None or Image is None:  # pragma: no cover
        raise ImportError("load_object needs numcodecs + Pillow (pip install numcodecs pillow)")
    d = Path(data_dir) / obj
    lab = np.array(Image.open(d / "label.png")) > 0
    msk = np.array(Image.open(d / "mask.png")) > 0
    t = np.load(d / "tiles.npy")
    offsets = np.load(d / "ct-tile-offsets.npy")
    raw = (d / "ct-tiles.blosc").read_bytes()
    ready = json.loads((d / "ready.json").read_text())
    X, Y, M, RC = [], [], [], []
    for i in range(len(t)):
        r, c = int(t[i, 0]), int(t[i, 1])
        if r + TILE > lab.shape[0] or c + TILE > lab.shape[1]:
            continue
        v = np.frombuffer(
            numcodecs.blosc.decompress(raw[int(offsets[i]):int(offsets[i + 1])]),
            dtype=np.uint8,
        ).reshape(TILE, TILE, DEPTHS)
        mp = msk[r : r + TILE, c : c + TILE]
        if mp.mean() < 0.5:
            continue  # tile mostly outside the supervised surface mask
        X.append(v)
        Y.append(lab[r : r + TILE, c : c + TILE])
        M.append(mp)
        RC.append((r, c))
    return {
        "obj": obj,
        "scroll": ready["scroll"],
        "pitch_um": float(ready["pitch_um"]),
        "X": np.stack(X).astype(np.uint8),
        "Y": np.stack(Y).astype(bool),
        "M": np.stack(M).astype(bool),
        "RC": np.asarray(RC, dtype=np.int32),
    }


def main(data_dir: str | Path = "/tmp/p2a", out_dir: str | Path = "/tmp/p2a/corpus") -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for split, objs in (("train", TRAIN_OBJECTS), ("heldout", HELDOUT_OBJECTS)):
        for obj in objs:
            rec = load_object(data_dir, obj)
            ink = int((rec["Y"] & rec["M"]).sum())
            np.savez_compressed(
                out / f"{obj}.npz",
                X=rec["X"], Y=rec["Y"], M=rec["M"], RC=rec["RC"],
            )
            print(
                f"{split:8s} {obj:22s} scroll={rec['scroll']:12s} "
                f"tiles={len(rec['X']):5d} ink_px={ink:8d} pitch={rec['pitch_um']}",
                flush=True,
            )


if __name__ == "__main__":
    main()
