# Vesuvius Challenge — January 2027 kit #2

Status: **STAGED** (2026-12-11, `t_d7ff29f5`). Original public work only.
Owner G4 click is still required. Workers do **not** submit the form.

This is **not** a resubmission of the HOLD December probe pack
(`docs/vesuvius/kits/2026-12/`). That pack's independent-verification path
was the organizers' own `get_started` / tutorial5 pages. December was
**SKIP** on `t_ccb38bfd` (Owner dashboard comment 2026-12-11).

## What a judge clones and runs

Public repo: `https://github.com/joncraven/vesuvius-challenge` (topic `vesuvius`).

Commands are in `summary.html` §Reproduce. They are **our** modules:

1. `python -m vesuvius.seedhunt …` — streaming occupancy∩prediction seed hunt
   (~40 MB Range reads, no credentials). Claim:
   `docs/vesuvius/progress-artifact-seedhunt.md`.
2. `python -m pytest tests -q` — offline suite.
3. `python -m vesuvius.nightly --dry-run` — P2b scaffolding.
4. Detector seam import / eval harness — P2a starter (`vesuvius.detector`).

Do **not** open `scrollprize.org/get_started` or `tutorial5` as verification.

## Bundle (one Progress submission)

Organizers ask to bundle small contributions in a month. This kit is that bundle:

| Piece | Module / doc | What it is | What it is not |
| --- | --- | --- | --- |
| Seed hunt | `vesuvius.seedhunt` | Where to grow, at streaming cost | Not a letters discovery |
| Detector starter | `vesuvius.detector` | C4 seam + C5-style eval harness | Not a trained ink model |
| Nightly loop | `vesuvius.nightly` | Unattended night + streak counter | Not 14 live nights yet |
| Filer | `vesuvius.filer` | 72 h + Dec–Mar Progress invariant | Not a First Letters filing |
| Honest negatives | `honest-negatives.md` | Documented 0483B multi-patch miss | Not embargoed text |

FL targets stay **PHerc0826** + **PHerc0483B** (fallback PHerc0268). G6 ≤500 GB
scratch, range-reads only. G7 embargo + CC-BY-NC. No 3D-ink model (P4 NO-GO).

## Owner next step

`G4-FILING-CHECKLIST.md` (HTML view: `G4-FILING-CHECKLIST.html`). Form owner:
Jonathan Craven (sole). File by
2027-01-10; January cycle closes 2027-01-31 23:59 PT. Early public release is
already this repo.
