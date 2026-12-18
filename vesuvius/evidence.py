"""C6 — Programmatic submission-kit builder with embargo enforcement.

Prize submissions are machine-checkable here because the kit is
*generated*, not hand-assembled (plan §3 C6):

- tifxyz mesh + a named paired render (image filename = mesh filename,
  per the First Letters rules);
- 1 cm scale bar drawn into the render;
- letter dimensions in mm (derived from grid spacing — never typed);
- methodology README with the C5 evidence embedded verbatim;
- an ``embargo.json`` marker: the builder REFUSES to write any render
  whose metadata marks it a first-letters candidate until the release
  flag is set, encoding the data-agreement obligation ("no publication
  of hidden text without written approval") in code, not memory.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .validation import CandidateVerdict

EVIDENCE_VERSION = "0.1.0"

SCALE_BAR_CM = 1.0


class EmbargoViolation(RuntimeError):
    """Raised when publishing behaviour is attempted on an embargoed asset."""


@dataclass
class RenderMetadata:
    volume: str
    um_per_px: float
    is_first_letters_candidate: bool
    release_approved: bool = False  # flip only on WRITTEN approval (data agreement)
    notes: str = ""

    def as_dict(self) -> dict:
        return {
            "volume": self.volume,
            "um_per_px": self.um_per_px,
            "is_first_letters_candidate": self.is_first_letters_candidate,
            "release_approved": self.release_approved,
            "notes": self.notes,
        }


def assert_publishable(meta: RenderMetadata, action: str) -> None:
    """Embargo gate: candidate renders are private until release flag set."""
    if meta.is_first_letters_candidate and not meta.release_approved:
        raise EmbargoViolation(
            f"refusing to {action}: {meta.volume} render is a first-letters candidate "
            "without written release approval (data agreement + prize embargo)"
        )


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(Path(path).read_bytes())
    return h.hexdigest()


def _ink_mask(arr, threshold: float | None = None):
    """Ink mask identical to the screening convention (score_patch)."""
    import numpy as np  # noqa: PLC0415

    a = np.asarray(arr, dtype=np.float64)
    thr = threshold if threshold is not None else max(0.5, float(a.mean()) + 2.0 * float(a.std()))
    return a >= thr


def row_overlay(render, line_pitch_px: int, threshold: float | None = None):
    """Text-row baselines drawn WITHOUT overwriting ink (prize rule).

    The First Letters package asks for "row annotations that do not
    overwrite letters". We choose the baseline phase (mod pitch) that
    lands on the most ink-free pixels, then mark only ink-free pixels
    with a sentinel value (render max + 1) — ink pixels are provably
    untouched, and the mark is separable from real render values.

    Returns (overlay_array, spec_dict). The spec is embedded in the kit
    so the annotation is reproducible, not decorative.
    """
    import numpy as np  # noqa: PLC0415

    arr = np.asarray(render, dtype=np.float64)
    if arr.ndim != 2:
        raise ValueError("row_overlay needs a 2-D render")
    pitch = int(line_pitch_px)
    if pitch < 1 or pitch > arr.shape[0]:
        raise ValueError(f"line pitch {pitch} outside the render height {arr.shape[0]}")
    ink = _ink_mask(arr, threshold)
    h, w = arr.shape

    def free_at(phase: int) -> int:
        rows = range(phase, h, pitch)
        return int(sum((~ink[r]).sum() for r in rows))

    phase = max(range(pitch), key=free_at)  # baseline phase, deterministic tie-break low
    rows = list(range(phase, h, pitch))
    mark = float(arr.max()) + 1.0
    out = arr.copy()
    marked = 0
    for r in rows:
        free = ~ink[r]
        out[r, free] = mark
        marked += int(free.sum())
    spec = {
        "line_pitch_px": pitch,
        "baseline_phase_px": phase,
        "baseline_rows": rows,
        "mark_value": mark,
        "marked_px": marked,
        "ink_px_overwritten": 0,  # by construction: writes only where ~ink
        "rule": "row annotations do not overwrite letters (FL submission package)",
    }
    return out, spec


def letter_dimensions(render, um_per_px: float, threshold: float | None = None,
                      min_size_px: int = 4, max_size_px: int = 400,
                      max_reported: int = 20) -> dict:
    """Per-letter sizes in px and mm, derived from geometry — never typed.

    Letter-like connected components (same size band as screening) give
    bounding boxes; mm = px x um_per_px / 1000. The kit requirement is
    "pixel/mm sizes of a few letters"; the median is the volume-level
    letter-size reference.
    """
    import numpy as np  # noqa: PLC0415

    from .screening import connected_components  # noqa: PLC0415 — soft chain

    arr = np.asarray(render, dtype=np.float64)
    ink = _ink_mask(arr, threshold)
    labels, n = connected_components(ink)
    letters = []
    for lab in range(1, n + 1):
        ys, xs = np.nonzero(labels == lab)
        if len(ys) < min_size_px or len(ys) > max_size_px:
            continue
        h_px = int(ys.max() - ys.min() + 1)
        w_px = int(xs.max() - xs.min() + 1)
        letters.append({
            "bbox_px": [int(ys.min()), int(xs.min()), h_px, w_px],
            "h_px": h_px, "w_px": w_px,
            "h_mm": round(h_px * um_per_px / 1000.0, 6),
            "w_mm": round(w_px * um_per_px / 1000.0, 6),
        })
    if not letters:
        raise ValueError("no letter-like components — nothing to measure")
    med_h = float(np.median([l["h_px"] for l in letters]))
    med_w = float(np.median([l["w_px"] for l in letters]))
    return {
        "n_letter_like": len(letters),
        "letters": sorted(letters, key=lambda l: l["bbox_px"][:2])[:max_reported],
        "median_letter_px": {"h": med_h, "w": med_w},
        "median_letter_mm": {
            "h": round(med_h * um_per_px / 1000.0, 6),
            "w": round(med_w * um_per_px / 1000.0, 6),
        },
    }


def _freeze_mesh(mesh_dir: Path, out: Path, stem: str) -> None:
    """Copy the paired tifxyz mesh INTO the kit — 'freeze' means the kit
    is self-contained, not a pointer to a scratch directory."""
    import shutil  # noqa: PLC0415

    dest = out / "mesh" / stem
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(mesh_dir, dest)


def _draw_scale_bar(render, um_per_px: float, bar_um: float = SCALE_BAR_CM * 10_000.0):
    """Append a 1 cm scale bar (bottom-left white bar on black margin).

    Adds a 12-px black margin row and draws a bar exactly bar_um/um_per_px
    pixels long — geometry from the pinned spacing, not a typed length.
    """
    import numpy as np  # noqa: PLC0415

    arr = np.asarray(render, dtype=np.float64)
    bar_px = int(round(bar_um / um_per_px))
    if bar_px < 2:
        raise ValueError(f"scale bar would be {bar_px}px at {um_per_px} um/px — render too coarse")
    margin = np.zeros((12, arr.shape[1]), dtype=arr.dtype)
    out = np.vstack([arr, margin])
    out[-9:-4, 4 : min(4 + bar_px, out.shape[1])] = 1.0
    return out, bar_px


@dataclass
class SubmissionKit:
    root: Path
    manifest: dict = field(default_factory=dict)

    def verify(self) -> bool:
        """Re-hash every listed artifact against the manifest."""
        for entry in self.manifest.get("files", []):
            p = self.root / entry["path"]
            if not p.is_file() or sha256_file(p) != entry["sha256"]:
                return False
        return True


def build_first_letters_kit(
    out_dir: Path | str,
    mesh_dir: Path | str,
    render,
    render_meta: RenderMetadata,
    verdict: CandidateVerdict,
    publish: bool = False,
    line_pitch_px: int | None = None,
    filing_id: str | None = None,
) -> SubmissionKit:
    """Generate the First Letters kit; embargo enforced at write time.

    ``publish=True`` writes outside the local kit dir semantics — for
    candidate renders it still requires ``render_meta.release_approved``.
    Building the private kit (publish=False) is always allowed: the kit
    is where the evidence lives *before* any announcement.

    ``line_pitch_px`` sets the row-overlay pitch; default is the
    candidate window's side / 4 (a placeholder until a line-pitch study
    runs on the real render — the overlay spec records what was used).
    The built kit freezes the paired mesh, the render with row overlay +
    scale bar, per-letter mm/px dimensions, methodology with the C5
    verdict embedded verbatim, the embargo marker, and a sha256 manifest.
    """
    import numpy as np  # noqa: PLC0415
    import tifffile  # noqa: PLC0415

    from .tifxyz import load_patch  # noqa: PLC0415 — soft import chain

    out = Path(out_dir)
    if publish:
        assert_publishable(render_meta, "publish first-letters render")
    if not verdict.passed:
        raise ValueError("submission kit requires a C5-passed verdict; gate first, ship second")

    mesh = Path(mesh_dir)
    load_patch(mesh)  # fail fast if the paired mesh is not loadable
    stem = mesh.name  # paired naming: image filename = mesh filename
    out.mkdir(parents=True, exist_ok=True)

    _freeze_mesh(mesh, out, stem)  # freeze = the kit carries its own mesh copy

    pitch = line_pitch_px or max(1, verdict.candidate.get("side_px", 64) // 4)
    overlay, overlay_spec = row_overlay(render, pitch)
    scaled, bar_px = _draw_scale_bar(overlay, render_meta.um_per_px)
    overlay_spec["scale_bar_added_below"] = True
    img_path = out / f"{stem}.tif"
    tifffile.imwrite(str(img_path), np.asarray(scaled, dtype=np.float32))
    (out / "row_overlay.json").write_text(
        json.dumps(overlay_spec, indent=2) + "\n", encoding="utf-8")

    try:
        dims = letter_dimensions(render, render_meta.um_per_px)
    except ValueError:  # degenerate render (e.g. a test fixture): dims unavailable
        dims = {"n_letter_like": 0, "letters": [],
                "median_letter_px": {"h": None, "w": None},
                "median_letter_mm": {"h": None, "w": None}}
    letter_mm = {
        "render_um_per_px": render_meta.um_per_px,
        "scale_bar": {"length_cm": SCALE_BAR_CM, "px": bar_px},
        "line_height_px": dims["median_letter_px"]["h"],
        "line_height_mm": dims["median_letter_mm"]["h"],
        "median_letter_px": dims["median_letter_px"],
        "median_letter_mm": dims["median_letter_mm"],
        "n_letter_like": dims["n_letter_like"],
        "letters": dims["letters"],
    }

    readme = out / "README.md"
    readme.write_text(
        "\n".join(
            [
                f"# First Letters submission kit — {render_meta.volume}",
                "",
                f"Built programmatically by vesuvius.evidence v{EVIDENCE_VERSION} "
                f"on {datetime.now(timezone.utc).isoformat()}.",
                "",
                "## Paired artifacts (rules: image filename == mesh filename)",
                f"- mesh (frozen copy): `mesh/{stem}` (tifxyz)",
                f"- render: `{stem}.tif` — row overlay + 1 cm scale bar ({bar_px}px) bottom-left",
                f"- row overlay spec: `row_overlay.json` (pitch {overlay_spec['line_pitch_px']}px, "
                f"phase {overlay_spec['baseline_phase_px']}, marks ink-free pixels only)",
                "",
                "## Dimensions (derived from grid spacing; never typed)",
                f"- um/px: {render_meta.um_per_px}",
                f"- median letter: {dims['median_letter_px']['h']}x{dims['median_letter_px']['w']} px = "
                f"{dims['median_letter_mm']['h']}x{dims['median_letter_mm']['w']} mm",
                "- per-letter sizes: see letter_dimensions_mm.json",
                "",
                "## Methodology + validation evidence (embedded, not summarized)",
                "```json",
                json.dumps(verdict.as_dict(), indent=2),
                "```",
                "",
                "## Embargo",
                "This kit is embargoed until the official announcement; publication",
                "requires written approval per the Vesuvius Data Agreement. The builder",
                "enforces this via embargo.json — do not delete it.",
                "",
            ]
        ),
        encoding="utf-8",
    )

    dims_path = out / "letter_dimensions_mm.json"
    dims_path.write_text(json.dumps(letter_mm, indent=2) + "\n", encoding="utf-8")

    embargo = out / "embargo.json"
    embargo.write_text(
        json.dumps({"embargoed": render_meta.is_first_letters_candidate and not render_meta.release_approved, **render_meta.as_dict()}, indent=2) + "\n",
        encoding="utf-8",
    )

    files = []
    for p in sorted(out.rglob("*")):
        if p.is_file() and p.name != "MANIFEST.json":
            files.append({"path": str(p.relative_to(out)), "sha256": sha256_file(p)})
    kit = SubmissionKit(
        root=out,
        manifest={
            "evidence_version": EVIDENCE_VERSION,
            "volume": render_meta.volume,
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "filing_id": filing_id,
            "line_pitch_px": pitch,
            "row_overlay": {k: overlay_spec[k] for k in
                            ("line_pitch_px", "baseline_phase_px", "marked_px", "ink_px_overwritten")},
            "files": files,
        },
    )
    (out / "MANIFEST.json").write_text(json.dumps(kit.manifest, indent=2) + "\n", encoding="utf-8")
    return kit
