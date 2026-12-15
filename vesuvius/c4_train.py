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
from .c4_model import CT_PLANES, MODEL_VERSION, build_net, checkpoint_from_weights, derive_channels

TRAIN_LOG_VERSION = "1"


def _load_split(corpus_dir: Path, objs: list[str]):
    """Concatenate per-object npz into X float32 (N,C,H,W), Y, M float32."""
    Xs, Ys, Ms = [], [], []
    for obj in objs:
        with np.load(corpus_dir / f"{obj}.npz") as z:
            Xs.append(derive_channels(z["X"]))
            Ys.append(z["Y"].astype(np.float32))
            Ms.append(z["M"].astype(np.float32))
    return (
        np.concatenate(Xs).astype(np.float32),
        np.concatenate(Ys).astype(np.float32),
        np.concatenate(Ms).astype(np.float32),
    )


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
    weights = Path(payload["params"]["weights"])
    if not weights.is_absolute():
        weights = Path(checkpoint).parent / weights
    det = TrainedDetector(checkpoint)

    rng = np.random.default_rng(seed)
    corpus_dir = Path(corpus_dir)
    windows, base_windows, labels, negatives, pitches = [], [], [], [], []
    for obj in HELDOUT_OBJECTS:
        with np.load(corpus_dir / f"{obj}.npz") as z:
            X, Y, M, RC = z["X"], z["Y"], z["M"], z["RC"]
        Xd = derive_channels(X)  # (N,16,128,128) per-plane z-scores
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
    ap.add_argument("--base", type=int, default=32)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--device", default="auto")
    ap.add_argument("--skip-train", action="store_true", help="eval only, using --out/c4_cnn_v1.json")
    ap.add_argument("log_dir", nargs="?", default=None, help="copy the public training log here")
    args = ap.parse_args(argv)

    if args.skip_train:
        ckpt = Path(args.out) / "c4_cnn_v1.json"
    else:
        _, ckpt, _ = train_model(
            args.corpus, args.out, epochs=args.epochs, base=args.base, seed=args.seed, device=args.device
        )
    ev = evaluate_heldout(args.corpus, ckpt)
    ev["model_version"] = MODEL_VERSION
    print(json.dumps(ev, indent=2))
    c5 = run_c5_harness(args.corpus, ckpt)
    print("C5 harness passed:", c5["passed"], flush=True)
    if args.log_dir:
        ld = Path(args.log_dir)
        ld.mkdir(parents=True, exist_ok=True)
        (ld / "p2a-heldout-eval.json").write_text(json.dumps(ev, indent=2) + "\n")
        (ld / "p2a-c5-harness.json").write_text(json.dumps(c5, indent=2) + "\n")
        src = Path(args.out) / "c4_cnn_v1.train.jsonl"
        if src.is_file():
            (ld / "p2a-training-log.jsonl").write_text(src.read_text())
    return ev


if __name__ == "__main__":
    cli_main()
