"""Offline checks for the P4 init lineage audit (t_82abad32).

Locks the facts the verdicts in docs/vesuvius/p4-init-lineage-audit.md rest
on: the 2027 Grand Prize volume list, the non-GP training corpora of the
archived reader-v3 config, and the pinned ATLAS-15k evidence. No network.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "vesuvius" / "p4-init-lineage-evidence"
AUDIT = ROOT / "docs" / "vesuvius" / "p4-init-lineage-audit.md"


def _gp() -> dict:
    return json.loads((EVIDENCE / "grand-prize-2027-volumes.json").read_text())


def test_grand_prize_list_shape():
    gp = _gp()
    vols = gp["volumes"]
    assert len(vols) == 13
    ids = {v["volume_id"] for v in vols}
    assert len(ids) == 13
    names = {v["scroll"] for v in vols}
    # The reserved set the P4 lane plans around (GO/NO-GO doc + cards).
    assert "PHerc0826" in names and "PHerc0268" in names
    # Headline correction: PHerc0139 is NOT a 2027 Grand Prize volume.
    assert "PHerc0139" not in names
    assert not any(v["volume_id"] == "20250728140407" for v in vols)


def test_reader_v3_corpus_excludes_gp_scrolls():
    cfg = json.loads((EVIDENCE / "reader-v3-train_config.json").read_text())
    scrolls = {ds["sampling_scroll"] for ds in cfg["datasets"]}
    gp_nums = {v["scroll"].removeprefix("PHerc") for v in _gp()["volumes"]}
    overlap = scrolls & gp_nums
    assert overlap == set(), f"reader-v3 trained on GP scroll(s): {overlap}"
    assert {"0139", "0814", "1667", "Paris4"} <= scrolls  # ink_9um corpus ⊂ this


def test_ink9um_corpus_scrolls_are_non_gp():
    # The four ink_9um scrolls named in the model card and embedded config.
    ink9um = {"0139", "0814", "1667", "Paris4"}
    gp_nums = {v["scroll"].removeprefix("PHerc") for v in _gp()["volumes"]}
    assert ink9um & gp_nums == set()


def test_atlas_readme_pinned_revision_has_allowed_flag():
    txt = (EVIDENCE / "atlas-15k-readme-at-fabd0c5.md").read_text()
    assert "3DINK_PRIZE_ALLOWED" in txt
    assert "[floor(2 * Z / 3), Z)" in txt  # reserved interval convention


def test_audit_doc_covers_all_in_scope_inits():
    txt = AUDIT.read_text()
    for name in ("reader-v3", "reader-v4", "ink_9um", "m7", "DINOVOL", "ATLAS-15k"):
        assert name in txt, f"audit missing init {name}"
    for verdict in ("ALLOWED", "INELIGIBLE"):
        assert verdict in txt
