"""January 2027 Progress kit #2 is staged and judge-runnable from this repo."""

from pathlib import Path

from vesuvius.filer import monthly_progress_tracker

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "docs" / "vesuvius" / "kits" / "2027-01"


def test_january_kit_marker_present():
    assert (KIT / "summary.html").is_file()
    assert (KIT / "G4-FILING-CHECKLIST.md").is_file()
    assert (KIT / "G4-FILING-CHECKLIST.html").is_file()
    assert (KIT / "honest-negatives.md").is_file()
    rows = {r.month: r for r in monthly_progress_tracker(kits_root=ROOT / "docs" / "vesuvius" / "kits")}
    assert rows["2026-12"].kit_present
    assert rows["2027-01"].kit_present
    assert rows["2027-01"].kit_path.endswith("2027-01/summary.html")


def test_january_kit_verification_is_our_code_not_tutorials():
    html = (KIT / "summary.html").read_text(encoding="utf-8")
    checklist = (KIT / "G4-FILING-CHECKLIST.md").read_text(encoding="utf-8")
    checklist_html = (KIT / "G4-FILING-CHECKLIST.html").read_text(encoding="utf-8")
    readme = (KIT / "README.md").read_text(encoding="utf-8")
    for text in (html, checklist, checklist_html, readme):
        assert "python -m vesuvius.seedhunt" in text or "vesuvius.seedhunt" in text
        assert "HOLD" in text or "not" in text.lower()
    # Reproduce block must not send a judge to official onboarding.
    reproduce = html.split('id="reproduce"', 1)[1].split("<h2>", 1)[0]
    assert "vesuvius.seedhunt" in reproduce
    assert "get_started" not in reproduce
    assert "tutorial5" not in reproduce
    assert "git clone https://github.com/joncraven/vesuvius-challenge.git" in reproduce
    assert "Do not file the C1" in checklist or "Do **not** paste the C1" in checklist
