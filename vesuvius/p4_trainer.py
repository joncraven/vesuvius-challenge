"""P4-W2 — carve-filtered ``full_3d`` trainer wiring for the crop-only lane.

Three jobs, one module:

1. **Init-lineage gate.** :func:`lineage_verdict` reads the per-init verdicts
   out of ``docs/vesuvius/p4-init-lineage-audit.md`` (the ONLY authority);
   :func:`assert_init_allowed` refuses every init not marked ALLOWED there —
   which currently means the villa ``dino_guided`` teacher/v1/v2/v3 chain is
   INELIGIBLE (distilled on reserved-region data) while ink_9um / reader-v3
   / reader-v4 / DINOVOL / ATLAS-15k(filtered) pass. Training from scratch
   (``init="scratch"``) carries no checkpoint and is trivially compliant.

2. **Villa ``full_3d`` config generator.** :func:`build_villa_full3d_config`
   emits the training config consumed by
   ``python -m vesuvius.ink_detection.training.train <config>`` in the villa
   tree (``~/tools/villa/vesuvius``), pinned to ``mode="full_3d"`` with the
   init + carve lineage recorded, and :func:`preflight_windows` refuses any
   dataset region window intersecting a reserved carve from
   :mod:`vesuvius.p4_carve`. Committed copy: ``vesuvius/_data/p4_villa_full3d.json``.

3. **Stub smoke trainer.** :func:`smoke_train` trains one small 3-D U-Net
   (torch, imported lazily) for a few steps on carved-clean synthetic
   windows and writes **one** weight set (``checkpoints/p4_full3d_v1.pt``)
   embedding its lineage; :mod:`vesuvius.p4_infer` re-checks that verdict at
   load time. Stub-quality weights are intentional at this stage — scoring
   on real reserved regions is card R2 (t_31f21382).

CLI::

    python -m vesuvius.p4_trainer smoke  [--out checkpoints/p4_full3d_v1.pt]
    python -m vesuvius.p4_trainer export-config [--out vesuvius/_data/p4_villa_full3d.json]
    python -m vesuvius.p4_trainer verdict  <init-name>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .p4_carve import CarveGate, ReservedWindowError

ROOT = Path(__file__).resolve().parents[1]
AUDIT_DOC = ROOT / "docs" / "vesuvius" / "p4-init-lineage-audit.md"
VILLA_CONFIG_PATH = ROOT / "vesuvius" / "_data" / "p4_villa_full3d.json"
WEIGHTS_VERSION = "p4-full3d-stub-1"

#: One weight set for the whole P4 lane (rule: same weights on every scroll).
DEFAULT_WEIGHTS = ROOT / "checkpoints" / "p4_full3d_v1.pt"


# --------------------------------------------------------- lineage gate


class InitNotAllowedError(ValueError):
    """Requested init is not marked ALLOWED by the lineage audit."""


def lineage_verdict(init: str, audit_path: Path | str | None = None) -> str:
    """Extract the verdict (ALLOWED / INELIGIBLE) for an init from the audit doc.

    The audit's per-init headings carry the verdict inline, e.g.
    ``### ink_9um hybrid_3d2d (...) — ALLOWED (verified on-disk)`` and
    ``### dino_guided chain (...) — INELIGIBLE as-is (...)``. ``scratch``
    (no checkpoint at all) is not an audit entry and returns SCRATCH.
    """
    name = init.strip().lower()
    if name in {"scratch", "none", "random"}:
        return "SCRATCH"
    text = Path(audit_path or AUDIT_DOC).read_text(encoding="utf-8")
    # Candidate forms: the name itself, then with a trailing version
    # suffix stripped ("dino_guided_v3" -> "dino_guided") so per-variant
    # request strings hit the family heading in the audit.
    import re
    candidates = [name]
    stripped = re.sub(r"[-_]v?\d+$", "", name)
    if stripped and stripped != name:
        candidates.append(stripped)
    for line in text.splitlines():
        if not line.startswith("### "):
            continue
        head = line.lower()
        if any(c in head for c in candidates):
            if "ineligible" in head:
                return "INELIGIBLE"
            if "allowed" in head:
                return "ALLOWED"
    raise InitNotAllowedError(
        f"init {init!r} has no verdict in {audit_path or AUDIT_DOC}; "
        "P4 training may only start from an init the audit marks ALLOWED "
        "(or from scratch)")


def assert_init_allowed(init: str, checkpoint: Path | None = None) -> str:
    """Gate: return the verdict or raise. A real checkpoint must accompany
    any named (non-scratch) init."""
    verdict = lineage_verdict(init)
    if verdict != "ALLOWED":
        raise InitNotAllowedError(
            f"init {init!r} is {verdict} per the lineage audit — refusing "
            "to initialise P4 training from it")
    if checkpoint is None or not Path(checkpoint).exists():
        raise FileNotFoundError(
            f"init {init!r} is ALLOWED but checkpoint not found: {checkpoint}")
    return verdict


# ------------------------------------------------- villa full_3d config

#: Training regions: (scroll, z_lo, z_hi inclusive, level-0 z_total). Every
#: GP scroll's window is clipped below its carve threshold; non-GP scrolls
#: need no carve (verified in the W1b inventory). GP scrolls 0826/0268 are
#: present as *clipped* candidates only — the trainer gate keeps rejecting
#: them if the clip is ever lifted.
TRAIN_REGIONS: list[dict] = [
    {"scroll": "0139", "z_lo": 0, "z_hi": 12000, "z_total_slices": 26000,
     "gp": False, "note": "aligned-21 corpus; non-GP (W1a)"},
    {"scroll": "0814", "z_lo": 0, "z_hi": 9000, "z_total_slices": 15000,
     "gp": False, "note": "aligned-21 corpus; non-GP (W1a)"},
    {"scroll": "1667", "z_lo": 0, "z_hi": 9000, "z_total_slices": 14000,
     "gp": False, "note": "aligned-21 corpus; non-GP (W1a)"},
    {"scroll": "Paris4", "z_lo": 0, "z_hi": 20000, "z_total_slices": 30000,
     "gp": False, "note": "aligned-21 corpus; non-GP scan of a GP-adjacent scroll"},
    {"scroll": "0826", "z_lo": 0, "z_hi": 11279, "z_total_slices": 16920,
     "gp": True, "note": "carved at floor(2*16920/3)=11280; window clipped to 11279"},
    {"scroll": "0483B", "z_lo": 0, "z_hi": 8000, "z_total_slices": 8635,
     "gp": False, "note": "FL2 volume; non-GP"},
]


def preflight_windows(regions=TRAIN_REGIONS, gate: CarveGate | None = None):
    """Return per-region decisions; raise ReservedWindowError on offenders.

    A window intersects a reserved carve iff the scroll maps to a GP volume
    and z_hi >= floor(2*Z/3) for that scan's extent (same-physical-region
    rule: recomputed for the window's declared z_total_slices).
    """
    gate = gate or CarveGate()
    decisions = []
    for r in regions:
        scroll = r["scroll"]
        thr = gate.threshold_for(scroll, r.get("z_total_slices"))
        allowed = gate.window_allowed(scroll, r["z_lo"], r["z_hi"],
                                      r.get("z_total_slices"))
        if not allowed:
            raise ReservedWindowError(
                f"training region {scroll} z=[{r['z_lo']}, {r['z_hi']}] "
                f"intersects reserved [{thr}, Z) — refusing to train")
        decisions.append({**r, "carve_z_threshold": thr, "allowed": True})
    return decisions


def build_villa_full3d_config(init: str = "scratch",
                              checkpoint: str | None = None,
                              out_dir: str = "/path/to/runs/p4-full3d-v1",
                              regions=TRAIN_REGIONS) -> dict:
    """Villa ink_detection full_3d training config, lineage- and carve-gated.

    Validated against the real villa parser
    (``vesuvius.ink_detection.config.resolve_training_mapping``) in
    ``tests/test_p4_trainer.py`` when the villa checkout is present.
    """
    verdict = lineage_verdict(init)
    if verdict not in ("ALLOWED", "SCRATCH"):
        raise InitNotAllowedError(
            f"init {init!r} is {verdict} per the lineage audit")
    decided = preflight_windows(regions)
    cfg: dict = {
        "description": "P4 crop-only full_3d ink model (card t_a6e02866). "
                       "One weight set; every dataset window cleared the "
                       "reserved-z carve gate (vesuvius/_data/"
                       "p4_reserved_carve.json); init gated by docs/"
                       "vesuvius/p4-init-lineage-audit.md.",
        "mode": "full_3d",
        "model_type": "unet",
        "model_config": {"autoconfigure": True, "z_projection_mode": "none"},
        "targets": {"ink": {"activation": "none", "out_channels": 1,
                            "z_projection_mode": "none"}},
        "in_channels": 1,
        "patch_size": [256, 256, 256],
        "patch_overlap": 0.5,
        "patch_min_labeled_coverage": 0.02,
        "patch_finding_scale": 4,
        "full_3d": {"projection_half_thickness": 3},
        "image_normalization": "percentile_minmax",
        "loss": {"terms": [{
            "name": "LabelSmoothedDCAndBCELoss", "metric_name": "base",
            "weight": 1.0, "weight_ce": 1.0, "weight_dice": 1.0,
            "bce_label_smoothing": 0.1, "dice_label_smoothing": 0.1}]},
        "optimizer": "sgd", "learning_rate": 0.01, "weight_decay": 3e-05,
        "optimizer_momentum": 0.99, "optimizer_nesterov": True,
        "scheduler": {"name": "diffusers_cosine_warmup"},
        "warmup_steps": 2000,
        "ema": {"enabled": True, "decay": 0.9995, "start_step": 1000,
                "update_every_steps": 1, "validate": True,
                "save_in_checkpoint": True},
        "mixed_precision": "bf16",
        "batch_size": 2,
        "num_iterations": 20001,
        "max_steps": 250000,
        "seed": 42,
        "save_every": 1000, "val_every": 200, "val_steps": 8,
        "dataloader_workers": 8, "prefetch_factor": 8,
        "stitch_factor": 1, "use_stitched_forward": False,
        "stitched_gradient_checkpointing": True,
        "out_dir": out_dir,
        # Villa-side dataset mounts are filled in per training box (see the
        # runbook); the gate below is what this repo enforces.
        "datasets": [
            {"segments_path": f"/path/to/ink-dataset/{r['scroll'].lower()}",
             "volume_path": f"/path/to/volumes/{r['scroll'].lower()}.zarr",
             "volume_scale": 0}
            for r in decided if r["scroll"] != "0483B"  # FL2 volume: no dense labels
        ],
        # Non-canonical annotation block: villa's parser ignores unknown
        # keys; our preflight + tests are the enforcement surface.
        "p4_lineage": {"init": init, "init_verdict": verdict,
                       "init_checkpoint": checkpoint,
                       "audit_doc": "docs/vesuvius/p4-init-lineage-audit.md"},
        "p4_reserved_carve": {
            "json": "vesuvius/_data/p4_reserved_carve.json",
            "reject_rule": "z_hi >= carve_z_threshold on a GP scroll",
            "training_windows": [
                {"scroll": r["scroll"], "z_lo": r["z_lo"], "z_hi": r["z_hi"],
                 "z_total_slices": r["z_total_slices"]} for r in decided],
        },
    }
    if checkpoint:
        cfg["checkpoint"] = checkpoint
    return cfg


# --------------------------------------------------------- smoke trainer


def build_stub_unet(base_channels: int = 8):
    """Tiny 3-D U-Net (torch). The stub weight set's architecture."""
    import torch
    import torch.nn as nn

    class Block(nn.Module):
        def __init__(self, c_in, c_out):
            super().__init__()
            self.net = nn.Sequential(
                nn.Conv3d(c_in, c_out, 3, padding=1), nn.ReLU(),
                nn.Conv3d(c_out, c_out, 3, padding=1), nn.ReLU())

        def forward(self, x):
            return self.net(x)

    class UNet3d(nn.Module):
        def __init__(self, ch):
            super().__init__()
            self.e0 = Block(1, ch)
            self.e1 = Block(ch, ch * 2)
            self.d1 = Block(ch * 3, ch)
            self.head = nn.Conv3d(ch, 1, 1)
            self.pool = nn.MaxPool3d(2)
            self.up = nn.Upsample(scale_factor=2, mode="trilinear",
                                  align_corners=False)

        def forward(self, x):
            e0 = self.e0(x)
            e1 = self.e1(self.pool(e0))
            d1 = self.d1(torch.cat([self.up(e1), e0], dim=1))
            return torch.sigmoid(self.head(d1))

    return UNet3d(base_channels)


def make_smoke_windows(n: int = 16, side: int = 32, seed: int = 7):
    """Synthetic carved-clean windows: noisy CT cube + blob 'ink' labels."""
    rng = np.random.default_rng(seed)
    xs, ys = [], []
    for _ in range(n):
        ct = rng.integers(0, 60, (side, side, side), dtype=np.uint8)
        lab = np.zeros((side, side, side), dtype=np.uint8)
        for _b in range(3):  # three blob "letters"
            c = rng.integers(6, side - 6, 3)
            ct[c[0] - 2:c[0] + 2, c[1] - 2:c[1] + 2, c[2]:c[2] + 1] += 150
            lab[c[0] - 2:c[0] + 2, c[1] - 2:c[1] + 2, c[2]:c[2] + 1] = 1
        xs.append(ct)
        ys.append(lab)
    return np.stack(xs), np.stack(ys)


@dataclass
class SmokeResult:
    weights_path: Path
    steps: int
    final_loss: float
    lineage: dict


def smoke_train(out: Path | None = None, steps: int = 24, seed: int = 42,
                init: str = "scratch", init_checkpoint: str | None = None,
                base_channels: int = 8) -> SmokeResult:
    """Few-step torch run that proves the trainer path end-to-end.

    The dataset windows here are synthetic but declared under scroll '0139'
    semantics (non-GP); the real overnight run goes through the villa
    full_3d trainer with the committed config. The saved weight set embeds
    its lineage and p4_infer refuses to load it unless the verdict is
    ALLOWED/SCRATCH.
    """
    import torch
    verdict = lineage_verdict(init)
    if verdict not in ("ALLOWED", "SCRATCH"):
        raise InitNotAllowedError(f"init {init!r} is {verdict}")
    if verdict == "ALLOWED":
        assert_init_allowed(init, Path(init_checkpoint or ""))
    # carve preflight over the declared windows (synthetic smoke = non-GP)
    preflight_windows([{"scroll": "0139", "z_lo": 0, "z_hi": 4095,
                        "z_total_slices": 26000, "gp": False}])

    torch.manual_seed(seed)
    model = build_stub_unet(base_channels)
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    xs, ys = make_smoke_windows()
    xt = torch.from_numpy(xs.astype(np.float32) / 255.0)[:, None]
    yt = torch.from_numpy(ys.astype(np.float32))[:, None]
    rng = np.random.default_rng(seed)
    loss = float("nan")
    for step in range(steps):
        idx = rng.integers(0, len(xs), 4)
        pred = model(xt[idx])
        loss_t = torch.nn.functional.binary_cross_entropy(pred, yt[idx])
        opt.zero_grad()
        loss_t.backward()
        opt.step()
        loss = loss_t.item()
    out = Path(out or DEFAULT_WEIGHTS)
    out.parent.mkdir(parents=True, exist_ok=True)
    blob = {
        "weights_version": WEIGHTS_VERSION,
        "base_channels": base_channels,
        "state_dict": model.state_dict(),
        "lineage": {
            "init": init, "init_verdict": verdict,
            "init_checkpoint": init_checkpoint,
            "audit_doc": "docs/vesuvius/p4-init-lineage-audit.md",
            "carve_json": "vesuvius/_data/p4_reserved_carve.json",
            "smoke": True, "steps": steps, "seed": seed,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        },
    }
    torch.save(blob, str(out))
    return SmokeResult(out, steps, loss, blob["lineage"])


# ----------------------------------------------------------------- CLI


def _repo_sha() -> str | None:
    try:
        import subprocess
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                              capture_output=True, text=True,
                              timeout=5).stdout.strip() or None
    except Exception:
        return None


def write_villa_config(out: Path | None = None) -> Path:
    out = Path(out or VILLA_CONFIG_PATH)
    cfg = build_villa_full3d_config()
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m vesuvius.p4_trainer")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("smoke", help="few-step torch smoke train -> one weight set")
    p.add_argument("--out", default=None)
    p.add_argument("--steps", type=int, default=24)
    p.add_argument("--init", default="scratch")
    p.add_argument("--init-checkpoint", default=None)

    p = sub.add_parser("export-config", help="write the villa full_3d config")
    p.add_argument("--out", default=None)

    p = sub.add_parser("verdict", help="print the audit verdict for an init")
    p.add_argument("init")

    ns = ap.parse_args(argv)
    if ns.cmd == "verdict":
        v = lineage_verdict(ns.init)
        print(f"{ns.init}: {v}")
        return 0 if v in ("ALLOWED", "SCRATCH") else 1
    if ns.cmd == "export-config":
        out = write_villa_config(Path(ns.out) if ns.out else None)
        sha = hashlib.sha256(out.read_bytes()).hexdigest()[:12]
        print(f"wrote {out} (sha256 {sha}…)")
        return 0
    if ns.cmd == "smoke":
        res = smoke_train(Path(ns.out) if ns.out else None, steps=ns.steps,
                          init=ns.init, init_checkpoint=ns.init_checkpoint)
        print(f"weights={res.weights_path} steps={res.steps} "
              f"loss={res.final_loss:.4f} lineage={res.lineage['init']} "
              f"({res.lineage['init_verdict']})")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
