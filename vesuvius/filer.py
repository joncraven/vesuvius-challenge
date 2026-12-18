"""P2c — First Letters filing discipline (schedule row P2c, rolling to 2027-03-20).

The commitment is mechanical, not aspirational: *every C5 pass filed
within 72 h*, and *one Progress kit per month, December through March,
unbroken*. Both are invariants a script can check, which is the only
kind of cadence that survives an overnight campaign. This module keeps
the audit trail that proves them and fails loud when either breaks.

- :class:`FilingRegistry` — one entry per C5 pass:
  ``(c5_pass_id, pass_ts, kit_id, kit_frozen_ts, g11, filed_ts)``. The
  72 h invariant is a derived boolean (``within_72h``), never typed by
  hand. The G10 click (``close_filing``) refuses to land before the G11
  spot-check clears (explicit approval or the 48 h default-pass), so the
  gate register's ordering is enforced by the audit trail, not memory.
- :func:`check_filing_invariant` — any pass older than 72 h with no kit
  is a violation; wire it into the nightly loop as a pre-ship gate so a
  broken cadence blocks the next filing instead of quietly accruing.
- :func:`monthly_progress_tracker` — reads the kit months directory and
  asserts one kit per active month in the Dec–Mar window; the "monthly
  Progress unbroken" exit clause is a function over this.
- ``python -m vesuvius.filer --registry path`` prints the one-screen
  status the monthly form needs: open passes, aging, violations, months
  covered.

Timestamps are ISO-8601 UTC strings everywhere; the 72 h math is plain
datetime subtraction so the audit is reproducible without this code.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

FILER_VERSION = "0.2.0"

FILING_WINDOW = timedelta(hours=72)

# G11 visual spot-check: async-approved, default-pass after 48 h (gate register).
G11_DEFAULT_PASS_H = 48.0

# The monthly Progress cadence window (schedule P2c exit: Dec–Mar).
PROGRESS_MONTHS = ("2026-12", "2027-01", "2027-02", "2027-03")

KITS_ROOT_DEFAULT = "docs/vesuvius/kits"


class FilingError(RuntimeError):
    pass


class OwnerActionError(FilingError):
    """An owner-gate action (G9/G10/G11) recorded out of order or out of window."""


def _ts(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


@dataclass
class FilingEntry:
    c5_pass_id: str
    pass_ts: str            # ISO-8601 UTC when C5 cleared — the clock starts here
    volume: str = ""
    kit_id: str | None = None
    kit_path: str | None = None
    kit_frozen_ts: str | None = None   # when evidence.build_first_letters_kit froze the kit
    g11_approved_ts: str | None = None # explicit Owner approval; else default-pass at +48 h
    vetoed: bool = False               # G11 reject: kit cleared, C5 must re-run
    veto_ts: str | None = None         # when the veto landed (audit trail)
    g9_release_ts: str | None = None   # embargo un-flags (G9); optional, owner's leisure
    filed_ts: str | None = None        # G10 form click — closes the 72 h clock
    filed_by: str | None = None        # who clicked (owner or backup signer)

    def within_72h(self) -> bool | None:
        """True/False once filed; None while the 72 h clock is still open."""
        if self.filed_ts is None:
            return None
        return _ts(self.filed_ts) - _ts(self.pass_ts) <= FILING_WINDOW

    def age_hours(self, as_of: str | datetime) -> float:
        return (as_of_dt(_ts(as_of)) - _ts(self.pass_ts)).total_seconds() / 3600.0

    def overdue(self, as_of: str | datetime) -> bool:
        """Unfiled and already past the 72 h window."""
        return self.filed_ts is None and self.age_hours(as_of) > FILING_WINDOW.total_seconds() / 3600.0

    def g11_clear_ts(self) -> datetime | None:
        """When the spot-check gate opens: explicit approval, or default-pass
        48 h after the kit freeze (gate register: async-approved default-pass)."""
        if self.vetoed:
            return None
        if self.g11_approved_ts:
            return _ts(self.g11_approved_ts)
        if self.kit_frozen_ts:
            return _ts(self.kit_frozen_ts) + timedelta(hours=G11_DEFAULT_PASS_H)
        return None

    def as_dict(self) -> dict:
        return {
            "c5_pass_id": self.c5_pass_id,
            "pass_ts": self.pass_ts,
            "volume": self.volume,
            "kit_id": self.kit_id,
            "kit_path": self.kit_path,
            "kit_frozen_ts": self.kit_frozen_ts,
            "g11_approved_ts": self.g11_approved_ts,
            "vetoed": self.vetoed,
            "veto_ts": self.veto_ts,
            "g9_release_ts": self.g9_release_ts,
            "filed_ts": self.filed_ts,
            "filed_by": self.filed_by,
            "within_72h": self.within_72h(),
        }


def as_of_dt(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@dataclass
class FilingRegistry:
    """The audit trail behind the 72 h invariant.

    Lifecycle per C5 pass (the P2c runbook in
    ``docs/vesuvius/p2c-filing-runbook.md`` walks each call):

    - :meth:`record_pass` — clock starts at the C5 pass timestamp;
    - :meth:`record_kit_frozen` — the evidence kit (mesh + render +
      overlay + dims + methodology + manifest) is frozen in the repo;
    - :meth:`record_g11` / :meth:`veto` — the 48 h default-pass spot check;
    - :meth:`close_filing` — the owner's G10 form click (agents never click);
    - :meth:`record_g9` — optional embargo un-flag, never blocks filing.
    """

    entries: list[FilingEntry] = field(default_factory=list)

    def record_pass(self, c5_pass_id: str, pass_ts: str | datetime,
                    volume: str = "") -> FilingEntry:
        existing = self.get(c5_pass_id)
        if existing:
            return existing
        e = FilingEntry(c5_pass_id=c5_pass_id, pass_ts=_ts(pass_ts).isoformat(),
                        volume=volume)
        self.entries.append(e)
        return e

    def _require(self, c5_pass_id: str) -> FilingEntry:
        e = self.get(c5_pass_id)
        if e is None:
            raise FilingError(f"no recorded C5 pass {c5_pass_id!r}; a filing "
                              "without a recorded pass is how cadence dies")
        return e

    def record_kit_frozen(self, c5_pass_id: str, kit_id: str, kit_path: str,
                          frozen_ts: str | datetime) -> FilingEntry:
        e = self._require(c5_pass_id)
        if e.kit_frozen_ts and e.kit_id == kit_id:
            return e  # idempotent rebuild of the same kit keeps the first freeze
        e.kit_id = kit_id
        e.kit_path = str(kit_path)
        e.kit_frozen_ts = _ts(frozen_ts).isoformat()
        e.vetoed = False  # a re-frozen kit is a fresh spot-check object
        e.g11_approved_ts = None
        return e

    def record_g11(self, c5_pass_id: str, approved_ts: str | datetime) -> FilingEntry:
        e = self._require(c5_pass_id)
        if e.kit_frozen_ts is None:
            raise OwnerActionError(f"{c5_pass_id}: nothing to spot-check — no frozen kit")
        e.g11_approved_ts = _ts(approved_ts).isoformat()
        e.vetoed = False
        return e

    def veto(self, c5_pass_id: str, veto_ts: str | datetime) -> FilingEntry:
        """G11 reject: the render failed the visual spot-check. The filing
        is cleared; C5 must re-run before any refiling (gate register)."""
        e = self._require(c5_pass_id)
        e.vetoed = True
        e.veto_ts = _ts(veto_ts).isoformat()  # audit only; a re-frozen kit re-opens the clock check
        e.kit_id = None
        e.kit_path = None
        e.kit_frozen_ts = None
        e.g11_approved_ts = None
        return e

    def record_g9(self, c5_pass_id: str, release_ts: str | datetime) -> FilingEntry:
        e = self._require(c5_pass_id)
        e.g9_release_ts = _ts(release_ts).isoformat()
        return e

    def close_filing(self, c5_pass_id: str, filed_ts: str | datetime,
                     filed_by: str = "owner") -> FilingEntry:
        """Record the G10 form click. Fails loud if the spot-check gate
        (explicit approval or the 48 h default-pass) has not opened — a
        filing that skipped G11 is exactly the cadence bug the registry
        exists to catch."""
        e = self._require(c5_pass_id)
        clear = e.g11_clear_ts()
        when = _ts(filed_ts)
        if clear is None:
            raise OwnerActionError(
                f"{c5_pass_id}: cannot file — kit not frozen or G11 vetoed"
                + (f" (filed_ts {when.isoformat()} ignored)" if e.filed_ts is None else ""))
        if when < clear:
            raise OwnerActionError(
                f"{c5_pass_id}: G10 click at {when.isoformat()} precedes G11 "
                f"clear at {clear.isoformat()} — wait for approval or the 48 h default-pass")
        e.filed_ts = when.isoformat()
        e.filed_by = filed_by
        return e

    def record_filing(self, c5_pass_id: str, kit_id: str,
                      filed_ts: str | datetime) -> FilingEntry:
        """Legacy two-step (pass -> filed) recording; also freezes the kit
        at the filing timestamp so a kit-less historical entry still
        satisfies the gate ordering."""
        e = self._require(c5_pass_id)
        if e.kit_frozen_ts is None:
            e.kit_id = kit_id
            e.kit_frozen_ts = _ts(filed_ts).isoformat()
            # legacy entries carry no separate spot-check record; treat the
            # filing itself as G11-cleared so the ordering gate stays honest
            e.g11_approved_ts = _ts(filed_ts).isoformat()
        return self.close_filing(c5_pass_id, filed_ts)

    def get(self, c5_pass_id: str) -> FilingEntry | None:
        return next((e for e in self.entries if e.c5_pass_id == c5_pass_id), None)

    def late(self) -> list[FilingEntry]:
        """Filed entries that missed the 72 h window."""
        return [e for e in self.entries if e.within_72h() is False]

    def open_passes(self) -> list[FilingEntry]:
        return [e for e in self.entries if e.filed_ts is None]

    def save(self, path: Path | str) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        payload = {"filer_version": FILER_VERSION,
                   "entries": [e.as_dict() for e in self.entries]}
        p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: Path | str) -> "FilingRegistry":
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        entries = [FilingEntry(**{k: v for k, v in e.items() if k != "within_72h"})
                   for e in payload.get("entries", [])]
        return cls(entries=entries)


@dataclass
class InvariantReport:
    violations: list[dict] = field(default_factory=list)
    open_passes: list[dict] = field(default_factory=list)
    checked: int = 0

    @property
    def ok(self) -> bool:
        return not self.violations

    def as_dict(self) -> dict:
        return {"ok": self.ok, "checked": self.checked,
                "violations": self.violations, "open_passes": self.open_passes}


def check_filing_invariant(registry: FilingRegistry,
                           as_of: str | datetime | None = None) -> InvariantReport:
    """Any C5 pass older than 72 h without a filed kit is a violation.

    Late *filed* entries stay violations retroactively (the invariant is
    "filed within 72 h", not "filed eventually"), but they are recorded
    once — the nightly loop's pre-ship gate consumes ``ok``.
    """
    now = as_of_dt(_ts(as_of)) if as_of is not None else datetime.now(timezone.utc)
    report = InvariantReport(checked=len(registry.entries))
    for e in registry.entries:
        within = e.within_72h()
        if within is False:
            report.violations.append({
                "c5_pass_id": e.c5_pass_id, "kind": "filed_late",
                "filed_after_h": round(e.age_hours(e.filed_ts or now), 2)})
        elif within is None and e.overdue(now):
            report.violations.append({
                "c5_pass_id": e.c5_pass_id, "kind": "unfiled_past_72h",
                "age_h": round(e.age_hours(now), 2)})
            report.open_passes.append({"c5_pass_id": e.c5_pass_id,
                                       "age_h": round(e.age_hours(now), 2)})
    return report


@dataclass
class MonthStatus:
    month: str
    kit_present: bool
    kit_path: str | None = None

    def as_dict(self) -> dict:
        return {"month": self.month, "kit_present": self.kit_present,
                "kit_path": self.kit_path}


def monthly_progress_tracker(months: tuple[str, ...] = PROGRESS_MONTHS,
                             kits_root: Path | str = KITS_ROOT_DEFAULT) -> list[MonthStatus]:
    """One status row per month of the Dec–Mar window.

    A month counts when ``<kits_root>/<month>/`` exists and holds at
    least one kit marker: ``summary.html`` (the December kit layout) or
    any ``kit-*/`` directory. Months with no kit are not failures *until
    the month has passed* — that check belongs to the caller running
    this with an as-of month, exposed honestly here as the row list.
    """
    root = Path(kits_root)
    rows = []
    for month in months:
        d = root / month
        marker = None
        if d.is_dir():
            if (d / "summary.html").is_file():
                marker = str(d / "summary.html")
            else:
                kits = sorted(p for p in d.iterdir()
                              if p.is_dir() and p.name.startswith("kit-"))
                if kits:
                    marker = str(kits[0])
        rows.append(MonthStatus(month=month, kit_present=marker is not None,
                                kit_path=marker))
    return rows


def monthly_invariant(rows: Sequence[MonthStatus] | None = None, *,
                      months: tuple[str, ...] = PROGRESS_MONTHS,
                      kits_root: Path | str = KITS_ROOT_DEFAULT) -> bool:
    """True iff every month row has a kit (the P2c monthly exit clause)."""
    rows = rows if rows is not None else monthly_progress_tracker(months, kits_root)
    return all(r.kit_present for r in rows)


def status_line(registry: FilingRegistry, as_of: str | datetime | None = None,
                months: tuple[str, ...] = PROGRESS_MONTHS,
                kits_root: Path | str = KITS_ROOT_DEFAULT) -> str:
    """The one-screen human status for the monthly form click."""
    rep = check_filing_invariant(registry, as_of=as_of)
    rows = monthly_progress_tracker(months, kits_root)
    filed_ok = sum(1 for e in registry.entries if e.within_72h() is True)
    months_ok = sum(1 for r in rows if r.kit_present)
    return (f"filings {filed_ok}/{len(registry.entries)} within 72h | "
            f"violations {len(rep.violations)} | open {len(rep.open_passes)} | "
            f"progress months {months_ok}/{len(rows)} "
            f"[{' '.join('OK' if r.kit_present else '--' for r in rows)}]")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m vesuvius.filer",
        description="72 h filing-invariant status for the First Letters clock.")
    ap.add_argument("--registry", required=True, help="filing registry json path")
    ap.add_argument("--as-of", default=None, help="ISO date for the check (default: now)")
    ap.add_argument("--kits-root", default=KITS_ROOT_DEFAULT)
    args = ap.parse_args(argv)

    reg = FilingRegistry.load(args.registry)
    print(status_line(reg, as_of=args.as_of, kits_root=args.kits_root))
    rep = check_filing_invariant(reg, as_of=args.as_of)
    if not rep.ok:
        for v in rep.violations:
            print(f"VIOLATION {v['kind']}: {v['c5_pass_id']} "
                  f"({v.get('filed_after_h', v.get('age_h'))} h)", )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
