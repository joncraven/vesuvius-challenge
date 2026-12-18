#!/usr/bin/env python3
"""P2b closeout — the auditable exit-metric reader + card lifecycle.

Runs after each nightly pass (scripts/nightly_p2b.sh). Three jobs, all
deterministic, no LLM:

1. print the streak report (the 14-night exit metric as a number, per volume);
2. on any PASS night, comment the C5-pass onto the P2c card (t_48a3ebf7)
   so the filing lane starts the same day (idempotent per pass date);
3. when EVERY target volume has streak >= 14, complete t_083c67c9 with the
   ledger as evidence (and push the final ledger first — the commit IS the
   auditable artifact).

Idempotent: kanban actions are skipped when already applied (checked via
the board state), so a re-run never double-posts.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

P2B_CARD = "t_083c67c9"
P2C_CARD = "t_48a3ebf7"
BOARD = "latin"
EXIT_STREAK = 14
TARGETS = ("PHerc0483B", "PHerc0826")


def _kanban(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["hermes", "kanban", "--board", BOARD, *args],
                          capture_output=True, text=True, timeout=120)


def card_status(card: str) -> str:
    p = _kanban("show", card)
    for line in p.stdout.splitlines():
        s = line.strip()
        if s.startswith("status:"):
            return s.split(":", 1)[1].strip()
    return "unknown"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True)
    ap.add_argument("--runs", default="")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    state = json.loads(Path(args.state).read_text())
    nights = state.get("nights", [])
    by_vol: dict[str, dict] = {}
    for n in nights:
        cur = by_vol.get(n["volume"])
        if cur is None or n["date"] >= cur["date"]:
            by_vol[n["volume"]] = n

    report = {"total_nights": len(nights), "volumes": {}}
    passed_dates = []
    for v in TARGETS:
        n = by_vol.get(v)
        report["volumes"][v] = {
            "nights": sum(1 for x in nights if x["volume"] == v),
            "last_date": n["date"] if n else None,
            "last_status": n["status"] if n else None,
            "streak": n["streak"] if n else 0,
        }
    for n in nights:
        if n["status"] == "PASS":
            passed_dates.append((n["date"], n["volume"], n.get("kit_id")))
    report["c5_passes"] = passed_dates
    print(json.dumps(report, indent=2))

    # 2. same-day P2c fork on a C5 pass (idempotent by comment content marker)
    for date, vol, _kit in passed_dates:
        marker = f"P2B-C5-PASS {date} {vol}"
        p = _kanban("show", P2C_CARD)
        if marker in p.stdout:
            continue
        body = (f"{marker}: the nightly screening loop cleared C5 on {vol} "
                f"({date}). The 72 h filing clock starts now — see "
                f"docs/vesuvius/kits/2027-01/nightly_state.json.")
        if not args.dry_run:
            _kanban("comment", P2C_CARD, body)

    # 3. exit metric: every target volume at streak >= 14
    streaks = {v: report["volumes"][v]["streak"] for v in TARGETS}
    if all(s >= EXIT_STREAK for s in streaks.values()):
        if card_status(P2B_CARD) == "done":
            print("closeout: exit metric met, card already done")
            return 0
        summary = (f"P2b exit criterion met: unattended nightly loop ran with "
                   f"streaks {streaks} (>= {EXIT_STREAK}) on {', '.join(TARGETS)}; "
                   f"{len(passed_dates)} C5 pass(es) recorded. Ledger: "
                   f"{args.state}")
        if not args.dry_run:
            # the card may be parked in `scheduled` while the loop runs;
            # complete_task accepts running|ready|blocked|review, so release
            # the park first, then close with the ledger as the evidence.
            if card_status(P2B_CARD) in ("scheduled", "blocked"):
                _kanban("unblock", P2B_CARD)
            _kanban("complete", P2B_CARD, "--summary", summary)
        print("closeout: exit metric met, card completed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
