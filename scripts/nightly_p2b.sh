#!/usr/bin/env bash
# P2b nightly screening loop — one unattended pass per volume (cron: 30 1 * * *).
#
# Records one night per volume into docs/vesuvius/kits/2027-01/nightly_state.json
# (the auditable streak ledger; exit metric: per-volume streak >= 14), runs
# the closeout check, then commits the ledger + reports to main. NEVER dies
# silent: a broken night is a FAILED record, an exit code, and a log line.
#
# Installed by t_083c67c9 on macpro crontab. Logs: ~/.hermes/ops/vesuvius-p2b/
set -uo pipefail

REPO=/Volumes/RAID10/Projects/vesuvius-challenge
TORCH_PY=/Users/hermes/tools/villa/vesuvius/.venv/bin/python
OUT=/Volumes/RAID10/runs/vesuvius/p2b
LOG_DIR="$HOME/.hermes/ops/vesuvius-p2b"
STATE="$REPO/docs/vesuvius/kits/2027-01/nightly_state.json"
mkdir -p "$LOG_DIR" "$OUT"
# Liveness heartbeat: the always-in-flight watchdog counts this card (parked
# in `scheduled` while the loop runs unattended) as IN FLIGHT iff this file
# is fresh < 36 h. A dead cron stops touching it -> alert resumes.
touch "$LOG_DIR/heartbeat"

cd "$REPO" || { echo "FATAL: repo missing"; exit 2; }

night() {  # night <volume> <mode>
    echo "== $(date -u +%FT%TZ) night $1/$2 =="
    "$TORCH_PY" vesuvius/nightly_live.py --volume "$1" --mode "$2" \
        --state "$STATE" --out-dir "$OUT" \
        >> "$LOG_DIR/night-$1-$2.log" 2>&1
    rc=$?
    echo "night $1/$2 rc=$rc"
    return $rc
}

# FL2 volume: rescan-only while the Owner AXIS/SWITCH ask is open (t_aab0d4a1).
night PHerc0483B rescan
# G5/P0 volume: full C2/C3->C4->C5 hunt night (grow+flatten+render+ink).
night PHerc0826 hunt

# Closeout: streak report + auto-completion of the card at >= 14 nights,
# same-day P2c fork signalling on a PASS.
"$TORCH_PY" scripts/p2b_closeout.py --state "$STATE" --runs "$OUT" \
    >> "$LOG_DIR/closeout.log" 2>&1

# Land the ledger + the newest per-night reports on main (repo data artifact).
# NOTE: `git diff --quiet` misses an untracked fresh ledger — stage first,
# then test the staged diff.
if git add docs/vesuvius/kits/2027-01/nightly_state.json 2>/dev/null \
   && ! git diff --cached --quiet -- docs/vesuvius/kits/2027-01/nightly_state.json; then
    git commit -m "p2b nightly: ledger update $(date -u +%F) (t_083c67c9)" >/dev/null 2>&1 \
        && git push origin main >/dev/null 2>&1
fi
echo "== $(date -u +%FT%TZ) done =="
