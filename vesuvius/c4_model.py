"""P2a — the real C4 ink model: CNNs over CT depth-derived channels.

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

``build_tile_net`` is the v3 fused architecture. Why it exists (measured
in the 2026-12 runs, docs/vesuvius/p2a-*.json): a pixel-only head can
never satisfy the C5 harness on this corpus. The ground-truth
letter-like component count of a 128px tile is ~0 even on labelled ink
tiles (strokes merge into blobs > the 400px component cap), and pixel
BCE on ~1.5% ink drives the map to the class prior — there is no
operating point that both fires on ink and stays silent on isolated
inkless tiles (v1/v2 control scores: 0.59 against a 0.05 ceiling). The
C5 contract is a *tile decision* ("does this window contain letter
material?"), so the tile decision gets its own supervised head; the
pixel head is kept as an auxiliary task and as ``ink_map``.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

MODEL_VERSION = "cnn_v1"
TILE_MODEL_VERSION = "cnn_tile_v1"
TILE_ENS_MODEL_VERSION = "cnn_tile_ens_v1"
CT_PLANES = 16


def derive_channels(x_u8: np.ndarray, persistence: bool = False) -> np.ndarray:
    """(N,128,128,16) uint8 CT tiles → (N,C,128,128) float32 model input.

    Each depth plane is standardized *per tile*: the published corpus
    shows the ink-vs-background CT contrast flipping sign between prepared
    objects (ink dark at the darkest plane on pherc0139-w016, bright at
    plane 8 on pherc0139-w017 — a depth-registration artifact of label
    meshes sitting a plane off the ink). Absolute brightness and a fixed
    centre plane are therefore not cross-scroll features; a per-plane,
    per-tile z-score lets the network learn the dip/halo shape wherever
    the ink landed in the depth stack.

    ``persistence=True`` appends two depth-persistence channels: the
    fraction of the 16 planes with z>+1.5 and z<-1.5 at each pixel. Ink
    is *depth-sparse* (it lives in one to three planes — carbonised
    pigment on the sheet surface); fold ridges and mineral blobs are
    *depth-dense* (bright in every plane, they are bulk volume). On
    pherc1667-w028 (weakest-contrast heldout scroll, measured ink-vs-bg
    per-plane z +0.11) the 16-plane-only net scored isolated fold-ridge
    controls at p≈0.99: with contrast that weak, plane-relative
    brightness alone cannot separate ink from ridge, but persistence
    fraction can (ink ≈ 0.1-0.2, ridge ≈ 1.0).
    """
    x = x_u8.astype(np.float32)
    mean = x.mean(axis=(1, 2), keepdims=True)
    std = x.std(axis=(1, 2), keepdims=True)
    z = (x - mean) / (std + 1e-3)
    z = np.moveaxis(z, -1, 1)  # (N,H,W,D) → (N,D,H,W)
    if persistence:
        dense_hi = (z > 1.5).mean(axis=1, keepdims=True).astype(np.float32)
        dense_lo = (z < -1.5).mean(axis=1, keepdims=True).astype(np.float32)
        z = np.concatenate([z, dense_hi, dense_lo], axis=1)
    return z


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


def build_tile_net(channels: int = CT_PLANES, base: int = 32, topk: int = 8,
                   arch: str = "v1", block: int = 0):
    """Fused net: shared encoder → (pixel map logits, tile letterform logit).

    ``arch='v1'``: two pooling stages, 3x3 stem. ``arch='geom'``: 5x5
    stem + a dilated block at 32x32, giving stroke-width-and-curvature
    scale without pooling away the geometry. Rationale (measured, 2026-12
    runs): on the heldout pherc1667-w028 the v1 encoder hit tile-AUC 0.51
    with its *strongest* false-positive confidence on fold-ridge blobs
    (p=0.9997) — it keyed on local intensity statistics, and CT contrast
    strength varies ~4x across the public scrolls (ink-vs-bg per-plane z:
    +0.44 phercparis4 vs +0.11 pherc1667). Wider-kernel + dilated context
    makes stroke shape (not brightness) the discriminative feature.

    The tile readout is top-k evidence pooling with learned calibration
    (a·mean(top-k evidence) + b): a letter sits SOMEWHERE in the tile, so
    mean pooling dilutes the signal, a hard max lets one spurious blob
    fire, and logsumexp — while better — still let single false evidence
    sites dominate (measured: an isolated 1667 control scored 0.99 under
    LSE). Requiring the evidence to recur at k distinct locations is the
    natural "letter, not flake" prior; k is recorded in params.
    The pixel head upsamples the 32x32 features back to tile resolution;
    it is an auxiliary task that anchors the encoder to stroke geometry
    and serves :meth:`vesuvius.detector.TrainedDetector.ink_map`.
    """
    import torch
    import torch.nn as nn

    class FusedNet(nn.Module):  # pragma: no cover - exercised via train/eval
        def __init__(self, topk: int = 8, block: int = 0):
            super().__init__()
            self.topk = topk
            self.block = block
            stem = [
                nn.Conv2d(channels, base, 5 if arch == "geom" else 3, padding=2 if arch == "geom" else 1, bias=False),
                nn.BatchNorm2d(base), nn.LeakyReLU(0.01),
                nn.Conv2d(base, base, 3, padding=1, bias=False),
                nn.BatchNorm2d(base), nn.LeakyReLU(0.01),
                nn.MaxPool2d(2),                                   # 64
                nn.Conv2d(base, base * 2, 3, padding=1, bias=False),
                nn.BatchNorm2d(base * 2), nn.LeakyReLU(0.01),
                nn.Conv2d(base * 2, base * 2, 3, padding=1, bias=False),
                nn.BatchNorm2d(base * 2), nn.LeakyReLU(0.01),
                nn.MaxPool2d(2),                                   # 32
            ]
            if arch == "geom":
                stem += [
                    nn.Conv2d(base * 2, base * 2, 3, padding=2, dilation=2, bias=False),
                    nn.BatchNorm2d(base * 2), nn.LeakyReLU(0.01),
                ]
            stem += [
                nn.Conv2d(base * 2, base * 2, 3, padding=1, bias=False),
                nn.BatchNorm2d(base * 2), nn.LeakyReLU(0.01),
            ]
            self.enc = nn.Sequential(*stem)
            self.evidence = nn.Conv2d(base * 2, 1, 1)              # 32x32 evidence
            self.tile_a = nn.Parameter(torch.tensor(4.0))
            self.tile_b = nn.Parameter(torch.tensor(-2.0))
            self.map_up = nn.Sequential(
                nn.Upsample(scale_factor=2, mode="bilinear", align_corners=False),
                nn.Conv2d(base * 2, base, 3, padding=1), nn.ReLU(),
                nn.Upsample(scale_factor=2, mode="bilinear", align_corners=False),
                nn.Conv2d(base, base // 2, 3, padding=1), nn.ReLU(),
                nn.Conv2d(base // 2, 1, 1),
            )

        def forward(self, x):
            f = self.enc(x)
            if self.block:
                # Block-pooled evidence: max over s x s cells of the 32x32
                # evidence map (s = block). A single 8x8-pixel (1-px
                # original) bright blob can no longer dominate all top-k
                # slots — its evidence is capped at one cell — so the
                # top-k mean counts *distinct spatial regions* carrying
                # letter evidence, not one mineral blob k times. Measured
                # failure mode this targets: isolated mineral-blob controls
                # firing at p=1.0 under pixel-level top-k (2026-12 tile
                # harness, fragment6 control #67).
                e = nn.functional.max_pool2d(
                    self.evidence(f), kernel_size=self.block, stride=self.block
                ).flatten(1)
            else:
                e = self.evidence(f).flatten(1)                    # (B, 1024)
            k = min(self.topk, e.shape[1])
            tile_logit = self.tile_a * e.topk(k, dim=1).values.mean(dim=1) + self.tile_b
            return self.map_up(f), tile_logit

    return FusedNet(topk=topk, block=block)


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


def load_tile_cnn(weights_path: Path | str, params: dict):
    """Rebuild the fused net and load its state_dict (CPU-safe)."""
    import torch

    net = build_tile_net(
        channels=int(params.get("channels", CT_PLANES)),
        base=int(params.get("base", 32)),
        topk=int(params.get("topk", 8)),
        arch=str(params.get("arch", "v1")),
        block=int(params.get("block", 0)),
    )
    state = torch.load(Path(weights_path), map_location="cpu", weights_only=True)
    net.load_state_dict(state)
    net.eval()
    return net


def tile_prob(net, tile: np.ndarray) -> float:
    """Tile-level letterform probability for one derived (C,H,W) window."""
    import torch

    arr = np.asarray(tile, dtype=np.float32)
    if arr.ndim != 3:
        raise ValueError("tile_prob needs a (C, H, W) derived window")
    with torch.no_grad():
        _, logit = net(torch.from_numpy(np.ascontiguousarray(arr))[None])
        return float(torch.sigmoid(logit).reshape(-1)[0])


def tile_probs(net, tiles: np.ndarray, batch_size: int = 256) -> np.ndarray:
    """Tile probabilities for a stack (N,C,H,W) of derived windows."""
    import torch

    out = []
    with torch.no_grad():
        for i0 in range(0, len(tiles), batch_size):
            _, logit = net(
                torch.from_numpy(np.ascontiguousarray(tiles[i0 : i0 + batch_size]))
            )
            out.append(torch.sigmoid(logit).numpy())
    return np.concatenate(out)


def load_tile_ensemble(params: dict, base_dir: Path | str | None = None) -> list:
    """Rebuild every member net of a ``cnn_tile_ens_v1`` checkpoint.

    ``params["members"]`` is a list of single-model param dicts (each with
    its own ``weights`` and architecture params). Relative weight paths
    resolve against ``base_dir`` (the checkpoint directory), keeping the
    checkpoint portable. All members share the corpus channel derivation
    (per-plane z, optional persistence channels), so one derived window
    feeds every member unchanged.
    """
    nets = []
    for m in params.get("members", []):
        w = Path(m.get("weights", ""))
        if not w.is_absolute() and base_dir is not None:
            w = Path(base_dir) / w
        nets.append(load_tile_cnn(w, m))
    if not nets:
        raise ValueError("ensemble checkpoint has no members")
    return nets


def ens_tile_probs(nets: list, tiles: np.ndarray, batch_size: int = 128,
                   agg: str | float = "mean") -> np.ndarray:
    """Member-consensus tile letterform probability for a stack (N,C,H,W).

    ``agg="mean"`` averages per-member :func:`tile_probs`; ``agg="median"``
    takes the member median; any numeric ``agg`` (e.g. ``0.95``) is the
    member-quantile — the upper-confidence consensus that survived the
    harness frontier (run 2577: mean/median leave the inkless-tile
    hallucination tail above every usable theta; the 0.95 quantile of a
    10-seed panel keeps the negative-control line at 0.7918 where fold F1
    0.866 >= proxy 0.8607). Rationale (measured): the mineral-blob false
    positives that pin the silence gate are single-network
    hallucinations — seeds of the identical architecture and training
    recipe disagree on blob evidence sites while agreeing on real
    letterforms — so consensus across seeds decorrelates exactly the
    failure mode that survives every single-net lever (capacity, topk,
    block-pooling, geometry, polarity, control upweighting).
    """
    import torch

    q = _agg_quantile(agg)
    outs = []
    with torch.no_grad():
        for i0 in range(0, len(tiles), batch_size):
            xb = torch.from_numpy(np.ascontiguousarray(tiles[i0 : i0 + batch_size]))
            probs = [torch.sigmoid(net(xb)[1]) for net in nets]
            s = torch.stack(probs, 0)
            if q is None:
                outs.append(s.mean(0).numpy())
            elif agg == "median":
                outs.append(s.median(0).values.numpy())
            else:
                outs.append(torch.quantile(s.float(), q, dim=0).numpy())
    return np.concatenate(outs)


def _agg_quantile(agg) -> float | None:
    """Quantile for member aggregation: mean->None, median->0.5, number->q."""
    if isinstance(agg, str):
        a = agg.strip().lower()
        if a in ("mean", ""):
            return None
        if a == "median":
            return 0.5
        try:
            return float(a)
        except ValueError:
            return None
    return float(agg)


def ens_tile_prob(nets: list, tile: np.ndarray, agg: str | float = "mean") -> float:
    """Member-consensus tile letterform probability for one (C,H,W) window."""
    return float(ens_tile_probs(nets, np.asarray(tile, dtype=np.float32)[None], agg=agg)[0])


def ens_ink_map(nets: list, window, channels: int = 1) -> np.ndarray:
    """Member-mean ink map (audit view; the decision head is the tile head)."""
    maps = [cnn_ink_map(net, window, channels=channels) for net in nets]
    return np.mean(np.stack(maps, 0), axis=0)


def cnn_ink_map(net, window, channels: int = 1) -> np.ndarray:
    """Ink probability map.

    Accepts a derived (C,H,W) window (C matching the net) or a plain 2-D
    render, which is broadcast to the net's channel count (the plane z-
    features are unknown for a bare render; replication keeps the contract
    usable, e.g. from the screening loop, and is recorded as such).
    Works for both :func:`build_net` (single output) and
    :func:`build_tile_net` (tuple output; the map head is the first).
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
        out = net(torch.from_numpy(np.ascontiguousarray(arr))[None])
        logits = out[0] if isinstance(out, tuple) else out
        p = torch.sigmoid(logits)[0, 0]
    return p.numpy().astype(np.float64)


def checkpoint_from_weights(
    weights_path: Path | str,
    out_checkpoint: Path | str,
    params: dict,
    name: str = "c4-cnn-v1",
    infer: str = MODEL_VERSION,
) -> Path:
    """Write the JSON checkpoint that TrainedDetector loads."""
    weights_path = Path(weights_path)
    out = Path(out_checkpoint)
    # Store a portable reference: bare filename when the weights sit next to
    # the checkpoint JSON, absolute path otherwise.
    stored = weights_path.name if weights_path.parent == out.parent else str(weights_path)
    payload = {
        "infer": infer,
        "name": name,
        "params": {"weights": stored, **params},
    }
    out.write_text(json.dumps(payload, indent=2))
    return out
