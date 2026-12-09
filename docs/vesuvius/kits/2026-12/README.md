# Vesuvius Challenge — December 2026 Progress Prize kit #1

Status: **KIT READY** (staged 2026-12-06). Awaiting the Owner's G4 form click
(form owner: Jonathan Craven, sole, no backup). Filing window: first ~10 days
of December; target 2026-12-10, hard window through 2026-12-15. A skipped
month is unrecoverable revenue.

Card: `t_126cada6` (tag `vesuvius`). Built entirely on existing committed
scope — no new work was invented to make filing easier (gate-register rule:
"Kit content never changes to make filing easier — it files on existing
scope").

## What we are filing (existing scope, honestly stated)

1. **Reproduced S3 range-read path on PHerc0826** (volume `20250821151701`,
   9.362 µm): CT OME-Zarr pyramid probe + lasagna surface
   prediction chunks fetched by anonymous HTTPS range reads only, with
   **zero local source volumes** and ~2.13 MiB total transferred.
   - Harness: `vesuvius/p0.py`
     (`python -m vesuvius/p0 --json`, venv `.venv-vesuvius`).
   - Live evidence captured 2026-12-06: `probe-evidence-2026-12-06.json`
     in this folder — 2,130,730 bytes fetched, CT level-5 chunk `(0,0,0)`
     = 2,097,152 B (128³ uint8), lasagna chunk 0 = 28,481 B compressed,
     `local_source_volumes: false`.
   - Full writeup: `docs/vesuvius/p0-repro-report.md` (t_8e4cc300).
   - Regression evidence: `VESUVIUS_LIVE=1 pytest tests -k vesuvius` →
     **41 passed** on main (2026-12-06), incl. `test_live_p0_probe_pherc0826`.
2. **Live toy path documented** (in-browser, official onboarding):
   - Get Started (label ink + trace/flatten on PHerc. Paris 4):
     `https://scrollprize.org/get_started`
   - Deeper ink path: `https://scrollprize.org/tutorial5`
   - First Letters workflow writeup (our P0 roadmap):
     `https://scrollprize.substack.com/p/from-ct-scan-to-ancient-text-a-first`
3. **Spine + gate machinery on main**: C1 prefetch/streaming, C2 evidence,
   C5 validation, C6 kit builder with embargo enforcement
   (`vesuvius/`), 13-gate register and comms protocol
   (`docs/vesuvius/prize-gate-register.md`,
   `prize-agent-comms-protocol.md`), campaign status page
   (`vesuvius/index.html`).

## Honest gap list (what is NOT yet done — do not overstate in the form)

| Gap | State | Blocking |
| --- | --- | --- |
| tifxyz flatten (C3) | not committed | `vc_render_tifxyz` not on PATH (villa/VC3D not installed on a GPU box) |
| Ink render from released weights (C3) | not run | HuggingFace not logged in (G8, card `t_1d315930`, Owner action) |
| Level-0 CT bulk data | intentionally never bulk-downloaded | by design: range reads only, G6 500 GB cap honored |
| Villa PR (P1b) | not started | cut first if P0 slips past 2026-12-14; never moves this filing |

## Embargo / licensing (G7 sign-off 2026-12-04)

- File to judges under embargo; **no public publication of discovery-derived
  renders** (none exist yet anyway — no ink render has been produced).
- CC-BY-NC 4.0 data reused only as licensed; no commercial reuse outside
  the Challenge licence.

## Rebuild the evidence

Share repo: `https://github.com/joncraven/vesuvius-challenge` (private).

```
git clone https://github.com/joncraven/vesuvius-challenge.git
cd vesuvius-challenge
python3.11 -m venv .venv-vesuvius
.venv-vesuvius/bin/pip install -e ".[dev]"
.venv-vesuvius/bin/python -m vesuvius.p0 --json   # ~2.13 MiB, zero local volumes
VESUVIUS_LIVE=1 .venv-vesuvius/bin/python -m pytest tests -q -k vesuvius   # 41 passed
```
