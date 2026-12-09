# Vesuvius Challenge — prize-pursuit

Private repository for Vesuvius Challenge contributions by Jonathan Craven.
Grant collaborators (including Challenge judges) access **here**. This tree
contains only Vesuvius prize work: range-read pipeline, tests, campaign
status, and submission kits.

## Reproduce the December 2026 Progress Prize probe

No AWS account, API key, or password. About 2 MiB transferred; nothing stored.

```
git clone https://github.com/joncraven/vesuvius-challenge.git
cd vesuvius-challenge
python3.11 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m vesuvius.p0 --json
VESUVIUS_LIVE=1 .venv/bin/python -m pytest tests -q
```

Judge-facing summary: `docs/vesuvius/kits/2026-12/summary.html`

## Layout

- `vesuvius/` — Python package (streaming, tifxyz, screening, validation, evidence, P0 probe)
- `tests/` — offline suite plus opt-in live bucket tests (`VESUVIUS_LIVE=1`)
- `docs/vesuvius/` — architecture, gate register, FL2 notes, kits
- `campaign/` — status page (`index.html` baked from `_data/action-items.json`)

Large recon binaries (grown meshes, ink renders, zarr surfaces) are not in
this repository. Kit claims are byte counts and commands, not those files.

## Granting access

Repo is **private**. Pull access for a GitHub user:

```
gh repo collaborator add joncraven/vesuvius-challenge USER --permission pull
```

Do not grant access to any other private repository in order to share this work.
