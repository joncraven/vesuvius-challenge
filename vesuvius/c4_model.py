"""P2a — the real C4 ink model: a small CNN over CT depth-derived channels.

Replaces the :class:`vesuvius.detector._StubModel` placeholder behind the
same checkpoint contract (JSON params + ``infer`` registry name). The
weights themselves live in a PyTorch ``.pt`` file next to the checkpoint
JSON; the JSON records the path, architecture params, and the training
provenance (data split, epochs, final losses) so the checkpoint is
self-describing.

Input channels per 128x128 tile (derived in :mod:`vesuvius.c4_train`
from the 16-plane CT stack of the public Expanded9 corpus):

- ``cp``  : centre CT plane (depth index 8 of 16), /255
- ``dm``  : depthmax minus centre — the carbonisation "dimming" signal
- ``ds``  : std across the 16 planes — voxel instability at ink boundaries

Architecture: 4-layer conv stack with pooling and bilinear upsample back
to tile resolution (~12k params). Deliberately tiny: the public corpus
supports a few thousand tiles, and cross-scroll generalisation is the
C5 gate, not capacity.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

MODEL_VERSION = "cnn_v1"
CT_PLANES = 16


def derive_channels(x_u8: np.ndarray) -> np.ndarray:
    """(N,128,128,16) uint8 CT tiles → (N,16,128,128) float32 model input.

    Each depth plane is standardized *per tile*: the published corpus
    shows the ink-vs-background CT contrast flipping sign between prepared
    objects (ink dark at the darkest plane on pherc0139-w016, bright at
    plane 8 on pherc0139-w017 — a depth-registration artifact of label
    meshes sitting a plane off the ink). Absolute brightness and a fixed
    centre plane are therefore not cross-scroll features; a per-plane,
    per-tile z-score lets the network learn the dip/halo shape wherever
    the ink landed in the depth stack.
    """
    x = x_u8.astype(np.float32)
    mean = x.mean(axis=(1, 2), keepdims=True)
    std = x.std(axis=(1, 2), keepdims=True)
    z = (x - mean) / (std + 1e-3)
    return np.moveaxis(z, -1, 1)  # (N,H,W,D) → (N,D,H,W)


def build_net(channels: int = 3, base: int = 16, arch: str = "1stage"):
    """Conv ink-net: (channels, H, W) logits → (1, H, W).

    ``arch='1stage'`` is the original tiny net (effective footprint ~14px —
    smaller than a 30-60px glyph, which is why v1 stayed underconfident).
    ``arch='2stage'`` pools twice for a ~34px footprint with a symmetric
    decoder; checkpoints record ``arch`` in params so loaders rebuild the
    right graph.
    """
    import torch.nn as nn

    class InkNet(nn.Module):  # pragma: no cover - exercised via train/eval
        def __init__(self):
            super().__init__()
            if arch == "2stage":
                self.down = nn.Sequential(
                    nn.Conv2d(channels, base, 3, padding=1), nn.ReLU(),
                    nn.Conv2d(base, base, 3, padding=1), nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(base, base * 2, 3, padding=1), nn.ReLU(),
                    nn.Conv2d(base * 2, base * 2, 3, padding=1), nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(base * 2, base * 4, 3, padding=1), nn.ReLU(),
                )
                self.up = nn.Sequential(
                    nn.Upsample(scale_factor=2, mode="bilinear", align_corners=False),
                    nn.Conv2d(base * 4, base * 2, 3, padding=1), nn.ReLU(),
                    nn.Upsample(scale_factor=2, mode="bilinear", align_corners=False),
                    nn.Conv2d(base * 2, base, 3, padding=1), nn.ReLU(),
                    nn.Conv2d(base, 1, 1),
                )
            else:
                self.down = nn.Sequential(
                    nn.Conv2d(channels, base, 3, padding=1), nn.ReLU(),
                    nn.Conv2d(base, base, 3, padding=1), nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(base, base * 2, 3, padding=1), nn.ReLU(),
                )
                self.up = nn.Sequential(
                    nn.Upsample(scale_factor=2, mode="bilinear", align_corners=False),
                    nn.Conv2d(base * 2, base, 3, padding=1), nn.ReLU(),
                    nn.Conv2d(base, 1, 1),
                )

        def forward(self, x):
            return self.up(self.down(x))

    return InkNet()


def load_cnn(weights_path: Path | str, params: dict):
    """Rebuild the net and load state_dict from a .pt file (CPU-safe)."""
    import torch

    net = build_net(
        channels=int(params.get("channels", 3)),
        base=int(params.get("base", 16)),
        arch=str(params.get("arch", "1stage")),
    )
    state = torch.load(Path(weights_path), map_location="cpu", weights_only=True)
    net.load_state_dict(state)
    net.eval()
    return net


def cnn_ink_map(net, window, channels: int = 1) -> np.ndarray:
    """Ink probability map.

    Accepts a derived (C,H,W) window (C matching the net) or a plain 2-D
    render, which is broadcast to the net's channel count (the plane z-
    features are unknown for a bare render; replication keeps the contract
    usable, e.g. from the screening loop, and is recorded as such).
    """
    import torch

    arr = np.asarray(window, dtype=np.float32)
    if arr.ndim == 2:
        arr = np.broadcast_to(arr[None], (channels, *arr.shape))
    if arr.ndim != 3:
        raise ValueError("cnn ink_map needs a (C, H, W) or (H, W) window")
    if arr.shape[0] != channels:
        raise ValueError(f"cnn ink_map expects {channels} channels, got {arr.shape[0]}")
    with torch.no_grad():
        logits = net(torch.from_numpy(np.ascontiguousarray(arr))[None])
        p = torch.sigmoid(logits)[0, 0]
    return p.numpy().astype(np.float64)


def checkpoint_from_weights(
    weights_path: Path | str,
    out_checkpoint: Path | str,
    params: dict,
    name: str = "c4-cnn-v1",
) -> Path:
    """Write the JSON checkpoint that TrainedDetector loads (cnn_v1 infer)."""
    weights_path = Path(weights_path)
    out = Path(out_checkpoint)
    # Store a portable reference: bare filename when the weights sit next to
    # the checkpoint JSON, absolute path otherwise.
    stored = weights_path.name if weights_path.parent == out.parent else str(weights_path)
    payload = {
        "infer": MODEL_VERSION,
        "name": name,
        "params": {"weights": stored, **params},
    }
    out.write_text(json.dumps(payload, indent=2))
    return out
