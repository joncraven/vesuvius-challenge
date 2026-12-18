"""Offline tests for vesuvius.filer (P2c starter)."""

from __future__ import annotations

import pytest

from vesuvius import filer as fl
from vesuvius.filer import (
    FilingError,
    FilingRegistry,
    OwnerActionError,
    check_filing_invariant,
    monthly_invariant,
    monthly_progress_tracker,
    status_line,
)

T0 = "2027-01-05T00:00:00+00:00"


def registry_with(pass_id="p01", filed_delta_h: float | None = 70.0):
    reg = FilingRegistry()
    reg.record_pass(pass_id, T0)
    if filed_delta_h is not None:
        hours, mins = divmod(int(filed_delta_h * 60), 60)
        reg.record_filing(pass_id, f"kit-{pass_id}",
                          f"2027-01-0{5 + hours // 24}T{hours % 24:02d}:{mins:02d}:00+00:00")
    return reg


def test_within_72h_derived_not_typed():
    reg = registry_with(filed_delta_h=70)
    e = reg.get("p01")
    assert e is not None and e.within_72h() is True
    assert e not in reg.late()

    late = registry_with(filed_delta_h=73)
    assert late.get("p01").within_72h() is False
    assert [x.c5_pass_id for x in late.late()] == ["p01"]


def test_record_filing_requires_recorded_pass():
    reg = FilingRegistry()
    with pytest.raises(FilingError, match="no recorded C5 pass"):
        reg.record_filing("ghost", "kit-x", T0)


def test_record_pass_is_idempotent():
    reg = registry_with(filed_delta_h=None)
    again = reg.record_pass("p01", "2027-01-06T00:00:00+00:00")
    assert again.pass_ts == T0  # first record wins; cron retries don't re-date
    assert len(reg.entries) == 1


def test_invariant_flags_unfiled_past_72h():
    reg = registry_with(filed_delta_h=None)
    ok = check_filing_invariant(reg, as_of="2027-01-07T00:00:00+00:00")
    assert ok.ok and not ok.violations  # 48 h: clock open, not violated
    late = check_filing_invariant(reg, as_of="2027-01-08T01:00:00+00:00")
    assert not late.ok
    assert late.violations[0]["kind"] == "unfiled_past_72h"
    assert late.open_passes[0]["c5_pass_id"] == "p01"


def test_invariant_late_filing_is_retroactive_violation():
    reg = registry_with(filed_delta_h=80)
    rep = check_filing_invariant(reg, as_of="2027-01-10T00:00:00+00:00")
    assert not rep.ok
    assert rep.violations[0]["kind"] == "filed_late"


def test_registry_roundtrip(tmp_path):
    reg = registry_with(filed_delta_h=10)
    reg.save(tmp_path / "reg.json")
    loaded = FilingRegistry.load(tmp_path / "reg.json")
    e = loaded.get("p01")
    assert e is not None and e.within_72h() is True
    assert loaded.entries[0].pass_ts == T0


def test_monthly_tracker_finds_kits(tmp_path):
    (tmp_path / "2026-12").mkdir()
    (tmp_path / "2026-12" / "summary.html").write_text("x")
    (tmp_path / "2027-01" / "kit-fl-p01").mkdir(parents=True)
    rows = monthly_progress_tracker(kits_root=tmp_path)
    assert [r.kit_present for r in rows] == [True, True, False, False]
    assert rows[0].kit_path is not None and rows[0].kit_path.endswith("summary.html")
    assert not monthly_invariant(kits_root=tmp_path)
    (tmp_path / "2027-02" / "kit-fl-p02").mkdir(parents=True)
    (tmp_path / "2027-03").mkdir()
    (tmp_path / "2027-03" / "summary.html").write_text("x")
    assert monthly_invariant(kits_root=tmp_path)


# ------------------------------------------------ v0.2 filing lifecycle (P2c)


def test_clock_starts_at_pass_not_kit():
    """The 72 h invariant is pass_ts -> filed_ts, even if the kit freezes late."""
    reg = FilingRegistry()
    reg.record_pass("p01", T0, volume="PHerc0826")
    reg.record_kit_frozen("p01", "kit-p01", "docs/vesuvius/kits/2027-01/kit-p01",
                          "2027-01-05T04:00:00+00:00")
    reg.record_g11("p01", "2027-01-06T00:00:00+00:00")
    e = reg.close_filing("p01", "2027-01-07T20:00:00+00:00")  # 68 h after pass
    assert e.within_72h() is True


def test_g10_before_g11_clear_raises():
    reg = FilingRegistry()
    reg.record_pass("p01", T0)
    reg.record_kit_frozen("p01", "kit-p01", "kits/kit-p01",
                          "2027-01-05T02:00:00+00:00")
    # default-pass is 48 h after freeze = 2027-01-07T02:00; earlier click rejected
    with pytest.raises(OwnerActionError, match="precedes G11"):
        reg.close_filing("p01", "2027-01-06T12:00:00+00:00")
    e = reg.close_filing("p01", "2027-01-07T03:00:00+00:00")  # after default-pass
    assert e.filed_ts is not None and e.within_72h() is True


def test_explicit_approval_outranks_default_pass():
    reg = FilingRegistry()
    reg.record_pass("p01", T0)
    reg.record_kit_frozen("p01", "kit-p01", "kits/kit-p01", "2027-01-05T02:00:00+00:00")
    reg.record_g11("p01", "2027-01-05T05:00:00+00:00")
    e = reg.close_filing("p01", "2027-01-05T06:00:00+00:00")  # 30 h total
    assert e.within_72h() is True


def test_close_without_frozen_kit_raises():
    reg = FilingRegistry()
    reg.record_pass("p01", T0)
    with pytest.raises(OwnerActionError, match="kit not frozen"):
        reg.close_filing("p01", T0)


def test_g11_veto_clears_kit_and_blocks_filing():
    reg = FilingRegistry()
    reg.record_pass("p01", T0)
    reg.record_kit_frozen("p01", "kit-p01", "kits/kit-p01", "2027-01-05T02:00:00+00:00")
    reg.veto("p01", "2027-01-05T10:00:00+00:00")
    e = reg.get("p01")
    assert e.vetoed and e.kit_id is None and e.g11_clear_ts() is None
    with pytest.raises(OwnerActionError):
        reg.close_filing("p01", "2027-01-06T00:00:00+00:00")
    # re-freeze (after C5 re-run) re-opens the spot-check window fresh
    reg.record_kit_frozen("p01", "kit-p01-rev2", "kits/kit-p01-rev2",
                          "2027-01-06T00:00:00+00:00")
    assert reg.get("p01").vetoed is False


def test_g9_does_not_block_filing_order():
    reg = FilingRegistry()
    reg.record_pass("p01", T0)
    reg.record_kit_frozen("p01", "kit-p01", "kits/kit-p01", T0)
    reg.record_g11("p01", T0)
    reg.close_filing("p01", T0)  # filed embargoed — G9 flips later at owner's leisure
    reg.record_g9("p01", "2027-02-01T00:00:00+00:00")
    assert reg.get("p01").g9_release_ts is not None


def test_registry_roundtrip_preserves_lifecycle(tmp_path):
    reg = FilingRegistry()
    reg.record_pass("p01", T0, volume="PHerc0483B")
    reg.record_kit_frozen("p01", "kit-p01", "kits/kit-p01", "2027-01-05T01:00:00+00:00")
    reg.record_g11("p01", "2027-01-05T04:00:00+00:00")
    reg.close_filing("p01", "2027-01-06T00:00:00+00:00", filed_by="owner")
    reg.save(tmp_path / "reg.json")
    loaded = FilingRegistry.load(tmp_path / "reg.json")
    e = loaded.get("p01")
    assert e.volume == "PHerc0483B" and e.filed_by == "owner"
    assert e.within_72h() is True


def test_status_line_and_cli(tmp_path, capsys):
    reg = registry_with(filed_delta_h=5)
    reg.save(tmp_path / "reg.json")
    line = status_line(reg, as_of="2027-01-06T00:00:00+00:00",
                       kits_root=tmp_path / "kits")
    assert "filings 1/1 within 72h" in line
    assert "violations 0" in line
    rc = fl.main(["--registry", str(tmp_path / "reg.json"),
                  "--as-of", "2027-01-06T00:00:00+00:00",
                  "--kits-root", str(tmp_path / "kits")])
    assert rc == 0
    assert "progress months 0/4" in capsys.readouterr().out
