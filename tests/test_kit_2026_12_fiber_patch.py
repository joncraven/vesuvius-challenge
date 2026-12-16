"""2026-12 kit: the p04 fiber-visible grown patch is real kit evidence (t_2bc55b1c).

Offline only — no grower, no S3, no VESUVIUS_LIVE. Asserts the three kit
artifacts (seed JSON, jump-check JSON, PNG) agree with each other, and that
summary.html links them. Design: fiber-visible-grown-patch-design.md.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "docs" / "vesuvius" / "kits" / "2026-12"
P04_MAXPROJ_PNG = KIT / "p04-fiber-maxproj.png"
P04_JUMP_CHECK = KIT / "p04-jump-check.json"
P04_CAPTION = KIT / "p04-fiber-visible.md"

PNG_SIZE_CAP = 2_097_152  # 2 MiB kit cap


def _seedhunt_kit():
    return json.loads((KIT / "seedhunt-demo-2026-12-09.json").read_text(encoding="utf-8"))


def test_seedhunt_kit_seed_p04_identity():
    seeds = _seedhunt_kit()["seeds"]
    assert seeds[2]["fullres_seed_xyz"] == [1712, 4880, 9680]
    assert seeds[2]["l5"] == [302, 152, 53]


def test_p04_jump_check_clean_sheet():
    jc = json.loads(P04_JUMP_CHECK.read_text(encoding="utf-8"))
    assert jc["patch"] == "p04"
    assert jc["fullres_seed_xyz"] == [1712, 4880, 9680]
    assert jc["edges_gt45"] == 0
    assert jc["verdict"] == "no sheet jumps"


def test_p04_maxproj_png_present_and_under_cap():
    assert P04_MAXPROJ_PNG.is_file()
    assert P04_MAXPROJ_PNG.stat().st_size < PNG_SIZE_CAP


def test_p04_caption_links_seed_png_and_jump_check():
    caption = P04_CAPTION.read_text(encoding="utf-8")
    assert "(1712, 4880, 9680)" in caption
    assert "p04-fiber-maxproj.png" in caption
    assert "p04-jump-check.json" in caption
    for claim in ("fiber", "grow", "honest negative", "do not claim"):
        assert claim.lower() in caption.lower()


def test_summary_links_p04_kit_artifacts():
    html = (KIT / "summary.html").read_text(encoding="utf-8")
    for name in ("p04-fiber-maxproj.png", "p04-jump-check.json", "p04-fiber-visible.md"):
        assert f'href="{name}"' in html
    # The p04 patch section must stand on kit files, not official tutorials.
    p04_section = html.split("<h3>3.4 ", 1)[1].split("<h3>", 1)[0]
    assert "scrollprize.org" not in p04_section
    # Reproduction still runs our own seed hunt command.
    reproduce = html.split('id="reproduce"', 1)[1].split("<h2>", 1)[0]
    assert "vesuvius.seedhunt" in reproduce
