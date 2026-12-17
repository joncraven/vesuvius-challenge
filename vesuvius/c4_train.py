"""P2a — train and evaluate the C4 ink CNN on the public Expanded9 corpus.

Pipeline (all three run from this module's CLI):

1. :func:`derive_channels` — CT tile stack (128,128,16) uint8 → model
   input (3,128,128) float32 in [0,1]: centre plane, depthmax−centre,
   per-voxel std across planes.
2. :func:`train_model` — fit InkNet on TRAIN objects only (see
   :mod:`vesuvius.c4_corpus` for the leave-objects-out split), with
   mask-weighted BCE. Logs every epoch (loss + ink/background predicted-
   probability separation) and writes ``weights.pt``, the JSON checkpoint
   (``infer: cnn_v1``), and a JSONL training log.
3. :func:`evaluate_heldout` — the C5-style harness over HELD-OUT objects
   (different scrolls than every training object): per-object ROC-AUC and
   average precision at pixel level, plus the fold-based
   :func:`vesuvius.detector.eval_report` (detector vs proxy baseline,
   negative-control silence, train/predict overlap audit).

Exit criterion for card t_d730f91c: harness green on held-out fragments,
training log public, no train/predict overlap (guaranteed by object-level
split; audited again in the report).

Run (system python on the macpro host, torch installed under user-site)::

    python3 -m vesuvius.c4_train --corpus /tmp/p2a/corpus \
        --out checkpoints docs/vesuvius
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from .c4_corpus import HELDOUT_OBJECTS, TRAIN_OBJECTS
from .c4_model import CT_PLANES, MODEL_VERSION, TILE_MODEL_VERSION, build_net, checkpoint_from_weights, derive_channels

TRAIN_LOG_VERSION = "1"


def _load_split(corpus_dir: Path, objs: list[str], persistence: bool = False,
                with_rc: bool = False):
    """Concatenate per-object npz into X float32 (N,C,H,W), Y, M float32.

    ``with_rc=True`` also returns the concatenated per-tile (row, col)
    grid coordinates, needed to locate isolated inkless control tiles
    (hard negatives) across the joined split.
    """
    Xs, Ys, Ms, RCs = [], [], [], []
    for obj in objs:
        with np.load(corpus_dir / f"{obj}.npz") as z:
            Xs.append(derive_channels(z["X"], persistence=persistence))
            Ys.append(z["Y"].astype(np.float32))
            Ms.append(z["M"].astype(np.float32))
            RCs.append(z["RC"])
    out = (
        np.concatenate(Xs).astype(np.float32),
        np.concatenate(Ys).astype(np.float32),
        np.concatenate(Ms).astype(np.float32),
    )
    return (out + (np.concatenate(RCs),)) if with_rc else out


def train_model(
    corpus_dir: Path | str,
    out_dir: Path | str,
    epochs: int = 120,
    base: int = 32,
    lr: float = 3e-3,
    seed: int = 0,
    device: str = "auto",
    batch_size: int = 32,
    log_path: Path | str | None = None,
):
    """Fit InkNet on TRAIN objects; return (weights_path, checkpoint_path, log).

    ``device='auto'`` prefers MPS then CPU (single-workstation training).
    Overfit probes (docs/vesuvius/p2a-c4-detector.md) show in-sample AUC
    still climbing at 80 epochs with bs 32 — small batches and a long
    schedule are what fit the stroke signal; full-batch training collapses
    to the class prior.
    """
    import torch

    torch.manual_seed(seed)
    if device == "auto":
        device = "mps" if torch.backends.mps.is_available() else "cpu"
    dev = torch.device(device)

    corpus_dir = Path(corpus_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    X, Y, M = _load_split(corpus_dir, TRAIN_OBJECTS)
    x = torch.from_numpy(np.ascontiguousarray(X)).to(dev)
    y = torch.from_numpy(Y[:, None]).to(dev)
    m = torch.from_numpy(M[:, None]).to(dev)

    net = build_net(channels=CT_PLANES, base=base).to(dev)
    opt = torch.optim.Adam(net.parameters(), lr)
    lossf = torch.nn.BCEWithLogitsLoss(reduction="none")

    log_entries: list[dict] = []
    t0 = time.time()
    for ep in range(epochs):
        net.train()
        perm = torch.randperm(x.shape[0], device=dev)
        running = 0.0
        for i0 in range(0, x.shape[0], batch_size):
            idx = perm[i0 : i0 + batch_size]
            opt.zero_grad()
            loss = (lossf(net(x[idx]), y[idx]) * m[idx]).sum() / m[idx].sum()
            loss.backward()
            opt.step()
            running += float(loss.detach()) * len(idx)
        train_loss = running / x.shape[0]
        net.eval()
        with torch.no_grad():
            outs = []
            for i0 in range(0, x.shape[0], 512):
                outs.append(torch.sigmoid(net(x[i0 : i0 + 512])))
            p = torch.cat(outs)
            ink = (y > 0) & (m > 0)
            bg = (y == 0) & (m > 0)
            ink_p = float(p[ink].mean())
            bg_p = float(p[bg].mean())
        in_auc = in_ap = None
        if (ep + 1) % 10 == 0 or ep == epochs - 1:
            # in-sample separability on a fixed 1M-pixel subsample
            ink_np = ink[:, 0].reshape(-1).cpu().numpy()
            bg_np = bg[:, 0].reshape(-1).cpu().numpy()
            pn = p[:, 0].reshape(-1).cpu().numpy()
            ii = np.flatnonzero(ink_np)
            bb = np.flatnonzero(bg_np)
            rs = np.random.default_rng(7)
            pi = rs.choice(ii, min(200_000, len(ii)), replace=False)
            pb = rs.choice(bb, min(800_000, len(bb)), replace=False)
            ys = np.concatenate([np.ones(len(pi), np.float32), np.zeros(len(pb), np.float32)])
            ps = np.concatenate([pn[pi], pn[pb]])
            in_auc, in_ap = _pixel_roc(ys, ps)
            in_auc, in_ap = round(in_auc, 4), round(in_ap, 4)
        log_entries.append(
            {
                "epoch": ep,
                "train_loss": round(train_loss, 5),
                "ink_prob": round(ink_p, 4),
                "bg_prob": round(bg_p, 4),
                "separation": round(ink_p - bg_p, 4),
                "in_sample_auc": in_auc,
                "in_sample_ap": in_ap,
                "secs": round(time.time() - t0, 1),
            }
        )
        print(
            f"epoch {ep:02d} loss {train_loss:.4f} ink {ink_p:.3f} bg {bg_p:.3f} "
            f"auc {in_auc} [{log_entries[-1]['secs']}s]",
            flush=True,
        )

    weights = out_dir / "c4_cnn_v1.pt"
    import torch as _t

    _t.save(net.state_dict(), weights)
    params = {
        "channels": CT_PLANES,
        "base": base,
        "epochs": epochs,
        "lr": lr,
        "seed": seed,
        "device": device,
        "corpus": str(corpus_dir),
        "train_objects": list(TRAIN_OBJECTS),
        "heldout_objects": list(HELDOUT_OBJECTS),
        "final_train_loss": log_entries[-1]["train_loss"],
    }
    ckpt = checkpoint_from_weights(weights, out_dir / "c4_cnn_v1.json", params)

    log = log_path or (out_dir / "c4_cnn_v1.train.jsonl")
    Path(log).write_text("\n".join(json.dumps(e) for e in log_entries) + "\n")
    return weights, ckpt, log_entries


# ------------------------------------------------------------------- eval

def _pixel_roc(y: np.ndarray, p: np.ndarray) -> tuple[float, float]:
    """ROC-AUC and average precision (positive class = ink) on masked pixels."""
    order = np.argsort(p)
    t = y[order].astype(np.int64)
    n_pos = int(t.sum())
    n_neg = len(t) - n_pos
    if n_pos == 0 or n_neg == 0:
        return float("nan"), float("nan")
    ranks = np.arange(1, len(t) + 1)
    auc = float((ranks[t == 1].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))
    # precision curve over descending score
    ts = y[np.argsort(-p)].astype(np.int64)
    csum = np.cumsum(ts)
    precs = csum / np.arange(1, len(ts) + 1)
    ap = float((precs * ts).sum() / n_pos)
    return auc, ap


def score_tiles_cnn(weights_path: Path | str, params: dict, X3: np.ndarray) -> np.ndarray:
    """P(ink) map (N,H,W) for derived-channel tiles (N,C,H,W) on CPU."""
    import torch

    net = build_net(channels=int(params.get("channels", CT_PLANES)), base=int(params.get("base", 16)))
    net.load_state_dict(torch.load(Path(weights_path), map_location="cpu", weights_only=True))
    net.eval()
    out = []
    with torch.no_grad():
        for i0 in range(0, X3.shape[0], 256):
            out.append(
                torch.sigmoid(net(torch.from_numpy(np.ascontiguousarray(X3[i0 : i0 + 256]))))
                .numpy()[:, 0]
            )
    return np.concatenate(out)


def evaluate_heldout(corpus_dir: Path | str, checkpoint: Path | str) -> dict:
    """Per-object pixel metrics on held-out scrolls + overlap audit facts."""
    payload = json.loads(Path(checkpoint).read_text())
    weights = Path(payload["params"]["weights"])
    if not weights.is_absolute():
        weights = Path(checkpoint).parent / weights
    corpus_dir = Path(corpus_dir)

    report = {"checkpoint": str(checkpoint), "infer": payload.get("infer"), "objects": []}
    for obj in HELDOUT_OBJECTS:
        with np.load(corpus_dir / f"{obj}.npz") as z:
            X3 = derive_channels(z["X"])
            Y, M = z["Y"].astype(np.float32), z["M"].astype(np.float32)
        p = score_tiles_cnn(weights, payload["params"], X3)
        sel = M > 0
        auc, ap = _pixel_roc(Y[sel], p[sel])
        report["objects"].append(
            {"object": obj, "tiles": int(len(Y)), "roc_auc": round(auc, 4), "avg_precision": round(ap, 4)}
        )
        print(f"heldout {obj:22s} AUC {auc:.4f} AP {ap:.4f}", flush=True)
    aucs = [o["roc_auc"] for o in report["objects"]]
    aps = [o["avg_precision"] for o in report["objects"]]
    report["mean_roc_auc"] = round(float(np.mean(aucs)), 4)
    report["mean_avg_precision"] = round(float(np.mean(aps)), 4)
    return report


def _tile_targets(Y: np.ndarray, M: np.ndarray, ink_thresh: float = 0.02,
                  amb_weight: float = 0.15,
                  neg_weight: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """Tile-level letterform targets + loss weights from labelled ink fraction.

    Positive tile: >``ink_thresh`` of its masked pixels carry labelled ink —
    the exact granularity the C5 harness grades. Tiles with *some* ink below
    the threshold are ambiguous (a stroke tip, a label-mesh sliver); they get
    a small loss weight instead of a hard 0 so the head is not forced to
    contradict the pixel evidence, and never counted in calibration.
    ``neg_weight`` > 1 upweights clean inkless tiles: the harness silence
    gate is graded on exactly that class, and the corpus ratio (~1 clean
    control per 2 inked tiles) under-weights it against the F1 half of the
    gate.
    """
    inkf = (Y.astype(bool) & M.astype(bool)).sum((1, 2)) / np.maximum(
        M.astype(bool).sum((1, 2)), 1
    )
    target = (inkf > ink_thresh).astype(np.float32)
    weight = np.where(inkf > ink_thresh, 1.0,
                      np.where(inkf > 0, amb_weight, neg_weight)).astype(np.float32)
    return target, weight


def calibrate_tile_theta(net, corpus_dir: Path, ink_thresh: float = 0.02,
                         device: str = "cpu", persistence: bool = False) -> tuple[float, int]:
    """Fire threshold from TRAIN-object isolated inkless tiles only.

    theta = 1.05x the highest tile probability the net assigns to any
    *isolated* inkless TRAIN tile (whole radius-neighbourhood label-free,
    :func:`_isolated_negative_tiles`) — the same control definition the
    C5 harness grades, restricted to TRAIN objects so heldout scrolls
    never influence the operating point. The stricter all-inkless max
    (including stroke-adjacent inkless tiles) is reported by the trainer
    for audit but does not set theta: screening ranking handles
    stroke-adjacent false positives, the harness gate grades controls.
    """
    import torch

    dev = torch.device(device)
    net.to(dev).eval()
    worst = 0.0
    n = 0
    for obj in TRAIN_OBJECTS:
        with np.load(Path(corpus_dir) / f"{obj}.npz") as z:
            X, Y, M, RC = z["X"], z["Y"], z["M"], z["RC"]
        P = _tile_probs_on(net, derive_channels(X, persistence=persistence), dev)
        iso = _isolated_negative_tiles(Y, M, RC)
        if iso:
            worst = max(worst, float(P[iso].max()))
            n += len(iso)
    return round(worst * 1.05, 6), n


def _tile_probs_on(net, Xd: np.ndarray, dev, batch_size: int = 256) -> np.ndarray:
    import torch

    outs = []
    with torch.no_grad():
        for i0 in range(0, len(Xd), batch_size):
            _, logit = net(
                torch.from_numpy(np.ascontiguousarray(Xd[i0 : i0 + batch_size])).to(dev)
            )
            outs.append(torch.sigmoid(logit).cpu().numpy())
    return np.concatenate(outs)


def train_tile_model(
    corpus_dir: Path | str,
    out_dir: Path | str,
    epochs: int = 150,
    base: int = 32,
    lr: float = 3e-3,
    seed: int = 0,
    device: str = "auto",
    batch_size: int = 32,
    ink_thresh: float = 0.02,
    topk: int = 8,
    arch: str = "v1",
    persistence: bool = False,
    signflip: bool = False,
    block: int = 0,
    neg_weight: float = 1.0,
    init_weights: Path | str | None = None,
    theta_margin: float = 1.05,
    log_path: Path | str | None = None,
):
    """Fit the fused pixel+tile net on TRAIN objects only.

    Returns (weights_path, checkpoint_path, log). The checkpoint records
    ``tile_theta`` — calibrated on TRAIN inkless tiles via
    :func:`calibrate_tile_theta` — so every consumer of the
    ``cnn_tile_v1`` infer name fires/silences at one audited operating
    point. Tile BCE uses :func:`_tile_targets` weights; the pixel BCE is
    mask-weighted as in :func:`train_model`. Flip/rot90 augmentation is
    applied jointly to input+label+mask (glyph orientation is not signal
    across scrolls; the 2-stage v2 probe showed it lifts heldout tile-AUC).
    """
    import torch

    torch.manual_seed(seed)
    if device == "auto":
        device = "mps" if torch.backends.mps.is_available() else "cpu"
    dev = torch.device(device)

    corpus_dir = Path(corpus_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    X, Y, M, RC = _load_split(corpus_dir, TRAIN_OBJECTS, persistence=persistence,
                              with_rc=True)
    t_target, t_weight = _tile_targets(Y, M, ink_thresh)
    if neg_weight != 1.0:
        # upweight exactly the class the silence gate grades: isolated
        # inkless controls (whole radius-neighbourhood label-free). The
        # single fragment6 mineral-blob control that survived every
        # capacity/architecture variant shows the blanket class weight
        # cannot push worst-case control probability down enough.
        iso = _isolated_negative_tiles(Y.astype(bool), M.astype(bool), RC)
        t_weight[iso] = float(neg_weight)
    x = torch.from_numpy(np.ascontiguousarray(X)).to(dev)
    y = torch.from_numpy(Y[:, None].astype(np.float32)).to(dev)
    m = torch.from_numpy(M[:, None].astype(np.float32)).to(dev)
    tt = torch.from_numpy(t_target[:, None]).to(dev)
    tw = torch.from_numpy(t_weight[:, None]).to(dev)

    from .c4_model import build_tile_net

    net = build_tile_net(channels=CT_PLANES + (2 if persistence else 0), base=base,
                         topk=topk, arch=arch, block=block).to(dev)
    if init_weights is not None:
        # warm start: same architecture (arch/topk/block/channels must
        # match); fine-tune the tile head + encoder against the upweighted
        # control class instead of training from scratch.
        import torch as _iw

        net.load_state_dict(_iw.load(Path(init_weights), map_location=dev,
                                     weights_only=True))
    opt = torch.optim.Adam(net.parameters(), lr)
    pixl = torch.nn.BCEWithLogitsLoss(reduction="none")
    tll = torch.nn.BCEWithLogitsLoss(reduction="none")

    log_entries: list[dict] = []
    log = log_path or (out_dir / "c4_cnn_tile_v1.train.jsonl")
    t0 = time.time()
    n = x.shape[0]
    for ep in range(epochs):
        net.train()
        perm = torch.randperm(n, device=dev)
        running = 0.0
        for i0 in range(0, n, batch_size):
            idx = perm[i0 : i0 + batch_size]
            xb, yb, mb = x[idx], y[idx], m[idx]
            tb, wb = tt[idx], tw[idx]
            if bool(torch.rand(1) > 0.5):
                xb, yb, mb = torch.flip(xb, [-1]), torch.flip(yb, [-1]), torch.flip(mb, [-1])
            if bool(torch.rand(1) > 0.5):
                xb = torch.rot90(xb, 1, [-2, -1])
                yb = torch.rot90(yb, 1, [-2, -1])
                mb = torch.rot90(mb, 1, [-2, -1])
            if signflip and bool(torch.rand(1) > 0.5):
                # depth-contrast polarity flip: the public corpus inverts the
                # ink-vs-background CT sign between prepared surfaces
                # (measured ink-minus-bg |z| delta: +0.105 fragment1,
                # -0.101 pherc1667-w028). Negating the whole z-stack is a
                # label-preserving symmetry that teaches the encoder shape
                # features polarity-invariant — the one augmentation the
                # contrast diagnostics (2026-12-17) say the heldout
                # inversion actually needs. With persistence channels the
                # flip also swaps them: negated polarity turns the z>+1.5
                # density channel into the z<-1.5 one and vice versa.
                xb = -xb
                if persistence:
                    xb = torch.cat([xb[:, :-2], xb[:, -1:], xb[:, -2:-1]], dim=1)
            # photometric jitter: cross-scroll CT statistics differ far more
            # than glyph shapes do (the 1667 heldout collapse at tile-AUC
            # 0.52 under flip/rot-only aug); scale + offset + noise on the
            # z-scored stack teaches invariance to plane contrast levels.
            xb = xb * (0.8 + 0.4 * torch.rand_like(xb[:, :1, :1])) \
                + 0.3 * torch.randn_like(xb[:, :1, :1])
            xb = xb + 0.15 * torch.randn_like(xb)
            opt.zero_grad()
            ml, tl = net(xb)
            loss = (pixl(ml, yb) * mb).sum() / mb.sum() \
                + (tll(tl.unsqueeze(-1), tb) * wb).sum() / wb.sum()
            loss.backward()
            opt.step()
            running += float(loss.detach()) * len(idx)
        train_loss = running / n
        net.eval()
        with torch.no_grad():
            pos = t_target > 0
            neg = (t_target == 0) & (t_weight > 0.9)  # clean inkless, excl. ambiguous
            pos_p = neg_p = neg_max = float("nan")
            if pos.any():
                outs = []
                for i0 in range(0, n, 512):
                    _, l = net(x[i0 : i0 + 512])
                    outs.append(torch.sigmoid(l))
                tp_all = torch.cat(outs)
                pos_p = float(tp_all[pos].mean())
                if neg.any():
                    neg_p = float(tp_all[neg].mean())
                    neg_max = float(tp_all[neg].max())
        sep = pos_p - neg_p if pos_p == pos_p and neg_p == neg_p else float("nan")
        log_entries.append(
            {
                "epoch": ep,
                "train_loss": round(train_loss, 5),
                "tile_pos_prob": round(pos_p, 4),
                "tile_neg_prob": round(neg_p, 4),
                "tile_neg_max": round(neg_max, 4),
                "tile_separation": round(sep, 4),
                "secs": round(time.time() - t0, 1),
            }
        )
        print(
            f"epoch {ep:02d} loss {train_loss:.4f} tile pos {pos_p:.3f} neg {neg_p:.3f} "
            f"negmax {neg_max:.3f} sep {sep:.3f} [{log_entries[-1]['secs']}s]",
            flush=True,
        )
        # Rolling checkpoint every epoch: a killed worker must not lose a
        # 120-epoch MPS run (attempt 5 died at epoch 110 with save-at-end).
        import torch as _t

        _t.save(net.state_dict(), out_dir / "c4_cnn_tile_v1.pt")
        Path(log).write_text("\n".join(json.dumps(e) for e in log_entries) + "\n")

    weights = out_dir / "c4_cnn_tile_v1.pt"
    import torch as _t

    _t.save(net.state_dict(), weights)
    theta, n_calib = calibrate_tile_theta(
        net, corpus_dir, ink_thresh=ink_thresh, device="cpu", persistence=persistence
    )
    n_channels = CT_PLANES + (2 if persistence else 0)
    params = {
        "channels": n_channels,
        "base": base,
        "epochs": epochs,
        "lr": lr,
        "seed": seed,
        "device": str(device),
        "corpus": str(corpus_dir),
        "ink_thresh": ink_thresh,
        "topk": topk,
        "arch": arch,
        "persistence": persistence,
        "signflip": signflip,
        "block": block,
        "neg_weight": neg_weight,
        "init_weights": str(init_weights) if init_weights else None,
        "tile_theta": theta,
        "theta_calib_tiles": n_calib,
        "theta_margin": theta_margin,
        "train_objects": list(TRAIN_OBJECTS),
        "heldout_objects": list(HELDOUT_OBJECTS),
        "final_train_loss": log_entries[-1]["train_loss"],
    }
    ckpt = checkpoint_from_weights(
        weights, out_dir / "c4_cnn_tile_v1.json", params,
        name="c4-cnn-tile-v1", infer=TILE_MODEL_VERSION,
    )
    Path(log).write_text("\n".join(json.dumps(e) for e in log_entries) + "\n")
    return weights, ckpt, log_entries


def evaluate_heldout_tiles(corpus_dir: Path | str, checkpoint: Path | str) -> dict:
    """Per-object TILE-level metrics on held-out scrolls (tile model).

    Grades the same decision the head was trained on and the harness
    screens at: "this 128x128 window of a supervised surface contains
    labelled ink". Also reports, per object, the fraction of isolated
    inkless control tiles that fire at the checkpoint's theta (the
    harness's silence gate, object-resolved so a single bad scroll is
    visible, not averaged away).
    """
    from .c4_model import load_tile_cnn
    import torch

    payload = json.loads(Path(checkpoint).read_text())
    persistence = bool(payload["params"].get("persistence", False))
    if payload.get("infer") == "cnn_tile_ens_v1":
        from .c4_model import load_tile_ensemble

        nets = load_tile_ensemble(payload["params"], base_dir=Path(checkpoint).parent)
        agg = payload["params"].get("agg", "mean")
    else:
        nets = None
        net = None
        agg = "mean"
    if nets is None:
        weights = Path(payload["params"]["weights"])
        if not weights.is_absolute():
            weights = Path(checkpoint).parent / weights
        net = load_tile_cnn(weights, payload["params"])
    theta = float(payload["params"].get("tile_theta", 0.5))
    corpus_dir = Path(corpus_dir)

    report = {
        "checkpoint": str(checkpoint), "infer": payload.get("infer"),
        "tile_theta": theta, "ink_thresh": payload["params"].get("ink_thresh", 0.02),
        "objects": [],
    }
    for obj in HELDOUT_OBJECTS:
        with np.load(corpus_dir / f"{obj}.npz") as z:
            X, Y, M, RC = z["X"], z["Y"], z["M"], z["RC"]
        Xd = derive_channels(X, persistence=persistence)
        if nets is not None:
            from .c4_model import ens_tile_probs

            p = ens_tile_probs(nets, Xd.astype(np.float32), agg=agg)
        else:
            p = _tile_probs_on(net, Xd, torch.device("cpu"))
        inkf = (Y & M).sum((1, 2)) / np.maximum(M.sum((1, 2)), 1)
        has = (inkf > report["ink_thresh"]).astype(np.float32)
        auc, ap = _pixel_roc(has, p) if 0 < has.sum() < len(has) else (float("nan"),) * 2
        iso = _isolated_negative_tiles(Y, M, RC)
        fires = sum(1 for i in iso if p[i] >= theta)
        report["objects"].append(
            {
                "object": obj, "tiles": int(len(X)),
                "roc_auc": round(auc, 4), "avg_precision": round(ap, 4),
                "inked_tiles": int(has.sum()),
                "isolated_controls": len(iso), "controls_fired": int(fires),
                "max_control_prob": round(float(max([p[i] for i in iso], default=0.0)), 4),
                "recall_at_theta": round(
                    float(np.mean(p[has > 0] >= theta)) if has.any() else float("nan"), 4
                ),
            }
        )
        print(f"heldout {obj:22s} tileAUC {auc:.4f} AP {ap:.4f} "
              f"recall@theta {report['objects'][-1]['recall_at_theta']} "
              f"controls {fires}/{len(iso)} fired", flush=True)
    aucs = [o["roc_auc"] for o in report["objects"] if o["roc_auc"] == o["roc_auc"]]
    aps = [o["avg_precision"] for o in report["objects"] if o["avg_precision"] == o["avg_precision"]]
    report["mean_roc_auc"] = round(float(np.mean(aucs)), 4)
    report["mean_avg_precision"] = round(float(np.mean(aps)), 4)
    return report


def _isolated_negative_tiles(Y: np.ndarray, M: np.ndarray, RC: np.ndarray, radius: int = 2):
    """Indices of tiles whose whole `radius`-neighbourhood is label-free.

    Tile isolation, not pixel dilation: control tiles must be (a) ink-free
    themselves and (b) surrounded (in grid neighbourhood, ~radius*128 px)
    by other ink-free tiles, so they are honestly far from labelled ink
    instead of sitting at a stroke's edge inside a sparsely labelled tile.
    """
    n = len(Y)
    inked = np.array(
        [float((Y[i] & M[i]).sum()) / max(int(M[i].sum()), 1) > 0.005 for i in range(n)]
    )
    key = {(int(r) // 128, int(c) // 128): i for i, (r, c) in enumerate(RC)}
    out = []
    for i in range(n):
        if inked[i]:
            continue
        gr, gc = int(RC[i, 0]) // 128, int(RC[i, 1]) // 128
        clear = True
        for dr in range(-radius, radius + 1):
            for dc in range(-radius, radius + 1):
                j = key.get((gr + dr, gc + dc))
                if j is not None and inked[j]:
                    clear = False
                    break
            if not clear:
                break
        if clear:
            out.append(i)
    return out


def run_c5_harness(
    corpus_dir: Path | str,
    checkpoint: Path | str,
    tiles_per_object: int = 40,
    seed: int = 0,
    n_folds: int = 4,
) -> dict:
    """Compose the trained detector into the repo C5 harness on held-out tiles.

    The detector consumes per-plane z-scored CT tiles (N,16,128,128); the
    proxy baseline consumes the 2-D centre-plane render (per-tile min-max
    normalized) — both view the same tiles, graded on the same tile-level
    truth ("this 128x128 window of a supervised surface contains labelled
    ink"), the granularity the prize bar screens at. The fold set is
    balanced: half inked tiles, half label-free tiles, so precision and
    recall both mean something. Negative controls are tiles whose
    whole 5x5-tile neighbourhood carries no label — the detector must
    score those silently. Objects are held-out scrolls only, so
    train/predict overlap is impossible by construction (audited per fold).
    """
    from .detector import TrainedDetector, eval_report

    payload = json.loads(Path(checkpoint).read_text())
    if payload.get("infer") == "cnn_tile_ens_v1":
        # Ensemble: weights live inside each params["members"] entry;
        # load_tile_ensemble resolves them relative to the checkpoint dir.
        pass
    else:
        weights = Path(payload["params"]["weights"])
        if not weights.is_absolute():
            weights = Path(checkpoint).parent / weights
    det = TrainedDetector(checkpoint)

    rng = np.random.default_rng(seed)
    corpus_dir = Path(corpus_dir)
    persistence = bool(payload["params"].get("persistence", False))
    windows, base_windows, labels, negatives, pitches = [], [], [], [], []
    for obj in HELDOUT_OBJECTS:
        with np.load(corpus_dir / f"{obj}.npz") as z:
            X, Y, M, RC = z["X"], z["Y"], z["M"], z["RC"]
        Xd = derive_channels(X, persistence=persistence)  # per-plane z (+ persistence)
        isolated = set(_isolated_negative_tiles(Y, M, RC))
        idx = rng.choice(len(X), size=min(tiles_per_object, len(X)), replace=False)
        pos = neg = 0
        for i in idx:
            cp = X[i][..., 8].astype(np.float64)
            cp = (cp - cp.min()) / max(cp.max() - cp.min(), 1e-9)
            m = M[i]
            ink_frac = float((Y[i] & m).sum()) / max(int(m.sum()), 1)
            if ink_frac > 0.02 and pos < tiles_per_object // 2:
                windows.append(Xd[i].astype(np.float32))
                base_windows.append(cp)
                labels.append((Y[i] & m).astype(np.float64))
                pitches.append(9.0)
                pos += 1
            elif int(i) in isolated:
                if neg < tiles_per_object // 2:
                    windows.append(Xd[i].astype(np.float32))
                    base_windows.append(cp)
                    labels.append(np.zeros((128, 128), dtype=np.float64))
                    pitches.append(9.0)
                    neg += 1
                if len(negatives) < 60:
                    negatives.append(Xd[i].astype(np.float32))

    # Negative controls are inkless tiles fed through the detector's own
    # score contract (eval_report audits detector.score on them) — the
    # detector must stay silent on its own view of known-inkless material.
    rep = eval_report(
        det,
        windows,
        labels,
        negatives,
        um_per_px=float(np.mean(pitches)),
        volume="expanded9-heldout",
        n_folds=n_folds,
        community_baselines=[
            "Vesuvius Challenge ink models (GGNN/VX-series) — pixel-ink F1 "
            "on in-domain holdouts; not re-run here, cited only",
        ],
        baseline_windows=base_windows,
    )
    d = rep.as_dict()
    d["heldout_objects"] = list(HELDOUT_OBJECTS)
    d["train_objects"] = list(TRAIN_OBJECTS)
    d["n_windows"] = len(windows)
    d["n_negative_controls"] = len(negatives)
    return d


def cli_main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m vesuvius.c4_train")
    ap.add_argument("--corpus", default="/tmp/p2a/corpus")
    ap.add_argument("--out", default="checkpoints")
    ap.add_argument("--epochs", type=int, default=120)
    ap.add_argument("--lr", type=float, default=3e-3)
    ap.add_argument("--base", type=int, default=32)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--device", default="auto")
    ap.add_argument("--model", choices=["pixel", "tile"], default="pixel",
                    help="'tile' trains the fused pixel+tile net (cnn_tile_v1)")
    ap.add_argument("--topk", type=int, default=8, help="tile readout evidence locations")
    ap.add_argument("--arch", default="v1", choices=["v1", "geom"],
                    help="tile net stem: 'geom' = 5x5 stem + dilated block")
    ap.add_argument("--persistence", action="store_true",
                    help="append 2 depth-persistence channels (18-plane input)")
    ap.add_argument("--signflip", action="store_true",
                    help="train with z-stack polarity-flip augmentation")
    ap.add_argument("--block", type=int, default=0,
                    help="block-pool tile evidence over s x s cells (0 = pixel-level top-k)")
    ap.add_argument("--neg-weight", type=float, default=1.0,
                    help="tile-loss weight on isolated inkless control tiles (silence-gate class)")
    ap.add_argument("--init-weights", default=None,
                    help="warm-start fine-tune from a matching .pt (same arch/topk/block/channels)")
    ap.add_argument("--skip-train", action="store_true",
                    help="eval only, using the checkpoint in --out for --model")
    ap.add_argument("log_dir", nargs="?", default=None, help="copy the public training log here")
    args = ap.parse_args(argv)

    ckpt_name = "c4_cnn_tile_v1.json" if args.model == "tile" else "c4_cnn_v1.json"
    log_name = "c4_cnn_tile_v1.train.jsonl" if args.model == "tile" else "c4_cnn_v1.train.jsonl"
    if args.skip_train:
        ckpt = Path(args.out) / ckpt_name
    elif args.model == "tile":
        _, ckpt, _ = train_tile_model(
            args.corpus, args.out, epochs=args.epochs, base=args.base, lr=args.lr,
            seed=args.seed, device=args.device,
            topk=args.topk, arch=args.arch, persistence=args.persistence,
            signflip=args.signflip, block=args.block,
            neg_weight=args.neg_weight, init_weights=args.init_weights,
        )
    else:
        _, ckpt, _ = train_model(
            args.corpus, args.out, epochs=args.epochs, base=args.base, seed=args.seed, device=args.device
        )
    if args.model == "tile":
        ev = evaluate_heldout_tiles(args.corpus, ckpt)
        ev["model_version"] = TILE_MODEL_VERSION
    else:
        ev = evaluate_heldout(args.corpus, ckpt)
        ev["model_version"] = MODEL_VERSION
    print(json.dumps(ev, indent=2))
    c5 = run_c5_harness(args.corpus, ckpt)
    print("C5 harness passed:", c5["passed"], flush=True)
    if args.log_dir:
        ld = Path(args.log_dir)
        ld.mkdir(parents=True, exist_ok=True)
        suffix = "-tile" if args.model == "tile" else ""
        (ld / f"p2a-heldout-eval{suffix}.json").write_text(json.dumps(ev, indent=2) + "\n")
        (ld / f"p2a-c5-harness{suffix}.json").write_text(json.dumps(c5, indent=2) + "\n")
        src = Path(args.out) / log_name
        if src.is_file():
            (ld / f"p2a-training-log{suffix}.jsonl").write_text(src.read_text())
    return ev


if __name__ == "__main__":
    cli_main()
