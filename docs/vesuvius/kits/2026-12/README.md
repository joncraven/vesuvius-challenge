# Vesuvius Challenge — December 2026 kit #1

Status: **HOLD** (recast 2026-12-09, `t_3567c7ce`). Do **not** file as a
Progress Prize as written.

Why: independent verification without our code was "open the organizers'
get_started and tutorial5 pages." That is not a contribution. The C1 probe
(2.13 MiB anonymous range-read on PHerc0826) is internal plumbing, not a
significant advantage over existing Zarr/S3 tools. (Recast 2026-12-09,
`t_626bd9d0`: the share repo is now **public**, and the real filing
candidate is the streaming seed hunt —
`docs/vesuvius/progress-artifact-seedhunt.md` — not this pack.)

Card: `t_126cada6` (kit staged 2026-12-06) superseded by `t_3567c7ce`.

## What this folder actually contains (honest)

1. **Reproduced S3 range-read path on PHerc0826** (volume `20250821151701`,
   9.362 µm): CT OME-Zarr pyramid probe + lasagna surface prediction chunks
   fetched by anonymous HTTPS range reads only, ~2.13 MiB, zero local source
   volumes. Harness: `vesuvius/p0.py`. Evidence:
   `probe-evidence-2026-12-06.json` (byte-identical re-run
   `probe-rerun-2026-12-08.json`).
2. **Links to official onboarding** (`scrollprize.org/get_started`,
   `tutorial5`, First Letters writeup) — **context, not a prize item**.
3. **Spine + gate machinery** in this repo (`vesuvius/`). Useful internally.
   Not a Progress filing until a judge can clone and run it without
   substituting the organizers' pages.
4. **`seedhunt-demo-2026-12-09.json`** — saved provenance of the live
   seed-hunt reproduction run (`t_626bd9d0`), filed here because it
   re-emits the committed fan-out seeds p02–p06 exactly. The seed hunt
   itself is the repo's filing candidate:
   `docs/vesuvius/progress-artifact-seedhunt.md`.

## Do not overstate

| Gap | State |
| --- | --- |
| Progress Prize qualification | HOLD — does not qualify as written |
| Independent verification without code | was official tutorials; that is circular |
| Share repository | public since 2026-12-09 (`github.com/joncraven/vesuvius-challenge`, topic `vesuvius`) — a judge can clone and run without an invite |
| tifxyz flatten + ink (C3) | later work exists on this repo; not in this kit's original scope |

## Rebuild the evidence (requires this repo)

```
git clone https://github.com/joncraven/vesuvius-challenge.git
cd vesuvius-challenge
python3.11 -m venv .venv-vesuvius
.venv-vesuvius/bin/pip install -e ".[dev]"
.venv-vesuvius/bin/python -m vesuvius.p0 --json
VESUVIUS_LIVE=1 .venv-vesuvius/bin/python -m pytest tests -q -k vesuvius
```
