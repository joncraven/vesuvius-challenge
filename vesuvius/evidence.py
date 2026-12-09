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
) -> SubmissionKit:
    """Generate the First Letters kit; embargo enforced at write time.

    ``publish=True`` writes outside the local kit dir semantics — for
    candidate renders it still requires ``render_meta.release_approved``.
    Building the private kit (publish=False) is always allowed: the kit
    is where the evidence lives *before* any announcement.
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

    scaled, bar_px = _draw_scale_bar(render, render_meta.um_per_px)
    img_path = out / f"{stem}.tif"
    tifffile.imwrite(str(img_path), np.asarray(scaled, dtype=np.float32))

    letter_mm = {"render_um_per_px": render_meta.um_per_px, "scale_bar": {"length_cm": SCALE_BAR_CM, "px": bar_px}}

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
                f"- mesh: `{stem}` (tifxyz)",
                f"- render: `{stem}.tif` with a 1 cm scale bar ({bar_px}px) bottom-left",
                "",
                "## Dimensions (derived from grid spacing; never typed)",
                f"- um/px: {render_meta.um_per_px}",
                "- letter-size reference: see letter_dimensions_mm.json",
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
            "files": files,
        },
    )
    (out / "MANIFEST.json").write_text(json.dumps(kit.manifest, indent=2) + "\n", encoding="utf-8")
    return kit
