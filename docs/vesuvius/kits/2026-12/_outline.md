# Outline — Vesuvius December 2026 Progress Prize kit #1

Inventory of `docs/vesuvius/kits/2026-12/` for downstream authoring
(t_c889a7f5 judge-facing `summary.html`). Compiled 2026-12-08 by
t_31dadd46. Every claim below was re-verified live on 2026-12-08 (see
§2.4) — the probe reproduces byte-identically and the live suite passes.

## 0. File inventory (3 files, no images/scripts in the kit folder)

| File | Kind | Role |
| --- | --- | --- |
| `README.md` (63 lines) | doc | Kit manifest: what is filed, honest gaps, embargo, rebuild commands |
| `G4-FILING-CHECKLIST.md` (32 lines) | doc | ≤15-min Owner checklist for the December submission-form click |
| `probe-evidence-2026-12-06.json` (76 lines) | evidence | Machine-readable live S3 probe output, captured 2026-12-06 |

Staged on commit `52dc097` ("t_126cada6: stage December Progress kit #1
(KIT READY) and open G4 December form click", 2026-12-06). Card
`t_126cada6`. Status **KIT READY**; filing window: target 2026-12-10,
hard close 2026-12-15; form owner Jonathan Craven (sole, no backup).

Referenced-but-external artefacts (not inside the kit folder):
`docs/vesuvius/p0-repro-report.md` (full writeup),
`docs/vesuvius/prize-gate-register.md` (13-gate register),
`docs/vesuvius/prize-agent-comms-protocol.md`, `vesuvius/index.html`
(campaign status page), and the harness `vesuvius/` (6
modules, 1,568 lines incl. `__init__.py`).

## 1. WHAT WAS BUILT

### 1.1 Purpose (one sentence)

A reproducible, zero-download pipeline that reads the Vesuvius Challenge
open-data S3 bucket by **anonymous HTTPS Range requests only** — proving
we can work on a multi-terabyte CT scan of a carbonized Herculaneum
scroll (PHerc0826) while transferring ~2.1 MiB and keeping **zero local
source volumes** — packaged as an honest, machine-checkable submission
kit for the December 2026 Progress Prize.

### 1.2 The three filed items (from README "What we are filing")

1. **Reproduced S3 range-read path on PHerc0826** — volume
   `20250821151701` (9.362 µm voxel): CT OME-Zarr pyramid probe +
   "lasagna" surface-prediction chunks, chunk-level fetches only.
   Harness: `vesuvius/p0.py`
   (`python -m vesuvius.p0 --json`).
2. **Live toy path documented** — official in-browser onboarding:
   `https://scrollprize.org/get_started` (label ink + trace/flatten on
   PHerc. Paris 4), deeper ink path `https://scrollprize.org/tutorial5`,
   First Letters workflow writeup
   `https://scrollprize.substack.com/p/from-ct-scan-to-ancient-text-a-first`.
   (Documentation, not a local tool — no toy binary exists in-repo.)
3. **Spine + gate machinery on main** — components C1/C2/C5/C6 under
   `vesuvius/` plus the 13-gate register, comms protocol,
   and campaign status page.

### 1.3 Component inventory (the code behind the kit)

| Module | Plan component | What it does |
| --- | --- | --- |
| `vesuvius/streaming.py` (389 L) | C1 | Stdlib-only HTTP Range transport (`HttpRangeReader`), Zarr v2 metadata parsing (`ZarrV2Array`), chunk-key arithmetic and chunk-plan computation (`chunks_for_region`, `chunk_key`), array discovery (`find_multiscale_arrays`). Chunk decoding delegated to numcodecs when present; pure-logic parts are codec-free and offline-testable. |
| `vesuvius/p0.py` (214 L) | C1 harness | Bounded probe of PHerc0826: list bucket prefixes, open CT level-5 + lasagna level-1 arrays, fetch ≤8 chunks each, byte-count everything (`_CountingReader`), emit JSON report. |
| `vesuvius/tifxyz.py` (349 L) | C2 | VC3D `tifxyz` quad-mesh I/O + QA lint mirroring villa/volume-cartographer loader validity semantics exactly (`lint_patch`, `fix_bbox`, `check_window_size_mm`, `check_no_overlap`). Guards against the stale-`meta.json`-bbox bug class that silently drops valid patches. |
| `vesuvius/screening.py` (243 L) | C4 | First-Letters candidate screening: legibility proxy (ink mass, contrast, connected components shaped to the "10 legible letters in 4 cm²" bar). Honest scope: proxy, not letterform recognizer; `score_patch` is a swappable seam. |
| `vesuvius/validation.py` (157 L) | C5 | Three validation gates as data: held-out row-block split, negative-control audit, composite `validate_candidate`. Rule: no candidate advances without C5 passing. |
| `vesuvius/evidence.py` (193 L) | C6 | Programmatic submission-kit builder: 1 cm scale bar drawn in, letter dimensions derived from grid spacing (never typed), methodology README with C5 evidence embedded verbatim, `embargo.json` marker — builder **refuses to write** a first-letters render until the release flag is set (embargo encoded in code). |

### 1.4 Key decisions (with sources)

- **Range reads only; never bulk-download** — native level-0 CT is
  `(16920, 8169, 8169)` (tens of TB); the kit deliberately probes the
  coarsest pyramid level (level 5, scale `[32,32,32]` × 9.362 µm) and a
  known-occupied lasagna region only. (README; p0-repro-report.md)
- **Kit files on existing scope** — gate-register rule G4: "Kit content
  never changes to make filing easier." C3 (flatten/ink) not done does
  not block the December filing.
- **Honest gap list over overstating** — README carries an explicit
  "what is NOT yet done" table that the form text must echo.
- **Embargo fail-closed** (G7 sign-off 2026-12-04) — file to judges
  under embargo; no public publication of discovery-derived renders
  (none exist yet); CC-BY-NC 4.0 data reused only as licensed, no
  commercial reuse in the other commercial products.
- **Sole form owner, no backup** (G3 decision 2026-12-04) — escalation
  ladder only: daily reminder from day 3, day-5 non-response → triage.
- **Transport stdlib-only** — runs on every fleet box without installs;
  the `vesuvius` pyproject extra pins only `numpy>=1.24`,
  `tifffile>=2024.1`.

## 2. EVIDENCE

### 2.1 In-kit artefact: `probe-evidence-2026-12-06.json`

Live probe output captured 2026-12-06. Key fields (verified
byte-identical against a fresh run on 2026-12-08, §2.4):

| Field | Value |
| --- | --- |
| `scroll` / `volume_id` | PHerc0826 / `20250821151701` |
| CT prefix | `.../20250821151701-9.362um-1.2m-113keV-masked.zarr/5`, shape `(529,256,256)`, chunks `128³` |
| CT chunk `(0,0,0)` | **2,097,152 B** (exactly 128³ uint8, compressor null) |
| Lasagna prefix | `.../20250821151701-lasagna-20260419180421/PHerc0826_cos.ome.zarr/1`, shape `(8460,4085,4085)`, chunks `32³` |
| Lasagna plan | 4 chunks around `(3,62,62)`; chunk 0 = **28,481 B** compressed (blosc/lz4) |
| `top_prefixes` | `photos/`, `representations/`, `volumes/` (bucket listing works anonymously) |
| `voxel_scale` | `[32.0, 32.0, 32.0]` µm (OME level-5 scale) |
| `bytes_fetched` | **2,130,730** total (~2.13 MiB, incl. metadata) |
| `local_source_volumes` | **false** — the headline claim |

### 2.2 Regression evidence

`VESUVIUS_LIVE=1 .venv-vesuvius/bin/python -m pytest tests -q -k
vesuvius` → **41 passed, 1 skipped** (2026-12-06 on main, re-run green
2026-12-08, §2.4). Tests: `tests/test_vesuvius_pipeline.py` (38
offline tests over C1–C6 logic) + `tests/test_vesuvius_live.py` (3
opt-in live-bucket tests, incl. `test_live_p0_probe_pherc0826` — gated
on `VESUVIUS_LIVE=1`).

### 2.3 Narrative evidence

- `docs/vesuvius/p0-repro-report.md` — full reproduction writeup
  (t_8e4cc300): toy URLs verified live, per-chunk byte table, native
  level-0 shape cross-check against lasagna `base_shape_zyx`, credential
  re-verification table (S3 anonymous ✓, HF not logged in → C3 blocked,
  `vc_render_tifxyz` not on PATH).
- External corroboration the kit links: official toy pages live
  (get_started, tutorial5) and the published First Letters workflow
  (substack) our pipeline mirrors.

### 2.4 Independent re-verification at inventory time (2026-12-08)

- `.venv-vesuvius/bin/python -m vesuvius.p0 --json` from the
  main checkout: output **matches the staged evidence JSON field-for-field**
  (`bytes_fetched: 2130730`, chunk sizes 2097152 / 28481, plan identical).
- `VESUVIUS_LIVE=1 ... -m pytest tests -q -k vesuvius`:
  `41 passed, 1 skipped, 1889 deselected in 7.89s`.
- Note: this re-verification was performed by t_31dadd46; it strengthens
  §2.1/§2.2 but is not itself a file inside the kit folder (see gap G-6).

## 3. REPRODUCTION (rebuild the evidence from scratch)

### 3.1 Environment requirements

- Repo: `vesuvius-challenge` (private; judges get pasted evidence, not a
  repo link). Checked out at/after `52dc097`.
- Python 3.11 venv at repo root named `.venv-vesuvius` (created
  2026-11-11). Declared extra: `pip install -e ".[vesuvius]"` →
  `numpy>=1.24`, `tifffile>=2024.1`. Observed venv also carries pytest,
  ruff, numcodecs, imagecodecs; **torch is NOT installed and NOT
  required** for this kit (no inference runs).
- Network: anonymous HTTPS to
  `https://vesuvius-challenge-open-data.s3.amazonaws.com` — **no AWS
  key, no credentials of any kind**.
- Disk: well under the G6 500 GB scratch cap — the probe fetches ~2.1 MiB
  and stores nothing.

### 3.2 Step-by-step (exact commands, from README, verified 2026-12-08)

```
cd /path/to/vesuvius-challenge        # or any clone of main
.venv-vesuvius/bin/python -m vesuvius.p0 --json    # ~2.13 MiB fetched, zero local volumes
VESUVIUS_LIVE=1 .venv-vesuvius/bin/python -m pytest tests -q -k vesuvius   # expect: 41 passed, 1 skipped
```

Fresh-venv bootstrap (not written down anywhere in the kit — see gap
G-5): `python3.11 -m venv .venv-vesuvius && .venv-vesuvius/bin/pip
install -e ".[vesuvius]" && .venv-vesuvius/bin/pip install pytest`.

### 3.3 Expected output

JSON on stdout matching `probe-evidence-2026-12-06.json` field-for-field
(chunk bytes 2097152 / 28481, `bytes_fetched` 2130730,
`local_source_volumes: false`). The probe is deterministic against the
public bucket; if a byte count differs the bucket contents changed —
investigate, don't silently re-baseline.

## 4. USAGE (how a new user / judge starts)

- **Entry point (code):** `python -m vesuvius.p0` (add
  `--json` for the machine-readable report; plain mode prints a
  5-line human summary incl. the toy URL).
- **Entry point (no install):** open
  `https://scrollprize.org/get_started` — the official in-browser toy
  (label ink Part 1, trace+flatten Part 2 on PHerc. Paris 4). This is
  the fastest way for a judge to *feel* the workflow the kit documents.
- **Config:** none — no keys, no env vars for the probe. The only env
  var in the flow is the test opt-in `VESUVIUS_LIVE=1` (offline unit
  tests run without it). Bucket endpoint, volume, and level constants
  are module-level in `p0.py` / `streaming.py`.
- **First-run reading order:** kit `README.md` → run the probe command →
  `p0-repro-report.md` for the full table → `G4-FILING-CHECKLIST.md` to
  see exactly what gets submitted and by whom.
- **Extending:** swap in a trained detector at `screening.score_patch`;
  validate via `validation.validate_candidate`; package with
  `evidence.build_first_letters_kit` (embargo enforced at write time).

## 5. GAPS (flagged — do not overstate in judge-facing copy)

| # | Gap | Detail | Blocking |
| --- | --- | --- | --- |
| G-1 | No tifxyz flatten produced (C3) | `vc_render_tifxyz` not on PATH; villa/VC3D not installed on a GPU box. Kit's flatten proof is the C2 lint/loader-semantics layer, not a rendered mesh. | C3 exit, not the December filing |
| G-2 | No ink render from released weights | HuggingFace not logged in (G8, card `t_1d315930`, Owner action); no renders exist → nothing embargoed is being published. | C3 ink only |
| G-3 | Level-0 CT bulk never downloaded | Intentional (by design, G6 cap honored) — a judge expecting full-resolution output from this kit should be pointed at the toy instead. | nothing |
| G-4 | Villa PR (P1b) not started | Explicitly cut first if P0 slips past 2026-12-14; never moves this filing. | nothing |
| G-5 | **Repro gap: no documented venv creation** | README says "rebuild" but never states how `.venv-vesuvius` was made; a fresh machine must infer `python3.11 -m venv` + `pip install -e ".[vesuvius]"` + pytest. Fix candidate for the HTML summary's How-to-Reproduce section (documented in §3.2 here). | fresh-machine repro |
| G-6 | **Evidence gap: re-verification not persisted** | The 2026-12-08 re-run (byte-identical probe, 41 green) exists only in this outline; no timestamped rerun artefact was added to the kit folder. Optional: save a rerun JSON alongside the 12-06 evidence. | nothing (traceability only) |
| G-7 | **Evidence gap: no screenshots/images** | Kit folder contains zero images; the toy-path claim (#2 filed item) is URL-only. A judge-facing page should note images are absent by design (agents cannot click the browser toy) rather than fabricate them. | judge-friendliness |
| G-8 | Repo is private | Judges cannot clone; evidence must be pasted/attached per the G4 checklist step 5. | public code verification |
| G-9 | Filing action pending | G4 form click not done as of this inventory (checklist all `[ ]`); kit is READY, not FILED. Owner click target 2026-12-10, hard 2026-12-15. | revenue |

## 6. NOTES FOR THE DOWNSTREAM HTML SUMMARY (t_c889a7f5)

- Audience: judge with zero Vesuvius context. Define: CT scan, OME-Zarr,
  chunk, "lasagna" (the organizers' surface-prediction representation),
  recto/verso, tifxyz, Progress Prize, First Letters, embargo, PHerc
  numbers (Herculaneum catalog indices).
- Headline metric set: **2,130,730 bytes fetched · 0 local source
  volumes · 2.13 MiB vs tens of TB · 41 live tests green · reproducible
  with one command and no credentials**.
- Structure per child-card spec: TL;DR (≤5 sentences) → Overview →
  What Was Done → Evidence (link `probe-evidence-2026-12-06.json`;
  embed the §2.1 table) → How to Reproduce (§3.2 `<pre>` blocks; cover
  G-5 with the fresh-venv bootstrap) → Getting Started/Usage (§4) →
  Honest gaps (§5, at least G-1/G-2/G-7/G-8, plain-language).
- Do NOT imply a flatten or ink render exists; the toy URLs are the
  "see it work with your own eyes" path.
