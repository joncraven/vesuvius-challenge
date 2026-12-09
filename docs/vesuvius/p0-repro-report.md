# P0 reproduction report (t_8e4cc300)

> **2026-12-07 UPDATE (t_f3702c38): the C3 half is DONE.** One flattened
> tifxyz + one ink render of PHerc0826, from S3 range reads only, on
> released ink_9um weights. See `docs/vesuvius/p0-c3-report.md` and
> artifacts under `vesuvius/_data/c3/`. Schedule P0 exit achieved.

Date: 2026-12-04. Branched from `vesuvius-challenge` `main` after F1/A2 landed
(`efcd9aa`, spine 1946a7f is an ancestor). G5 volume is still **PHerc0826**
scan **20250821151701**. G1 greenlit. G6 cap 500 GB — this run used ~2.1 MiB.

This card's acceptance is the S3 path **documented or reproduced**, not the
full schedule P0 exit (committed tifxyz + ink render). The C1 half is done;
C3 flatten/ink is not.

## Toy (Get Started)

Official onboarding is in-browser, not a local GPU job:

- `https://scrollprize.org/get_started` — Part 1 label ink (paint cracked
  texture, toy model retrains); Part 2 trace one sheet on PHerc. Paris 4 CT
  and flatten. Live 2026-12-04.
- Deeper ink path: `https://scrollprize.org/tutorial5`
- First Letters writeup (P0 roadmap): `https://scrollprize.substack.com/p/from-ct-scan-to-ancient-text-a-first`
  — eligible volume → surface → `vc_render_tifxyz` →
  `python -m vesuvius.ink_detection.inference.infer` on released 9 µm weights.

No local toy binary exists in this repo. Agents cannot click the browser toy;
the URL and the two-part loop are the documented path.

## PHerc0826 S3 range-read path (reproduced)

Anonymous HTTPS against `https://vesuvius-challenge-open-data.s3.amazonaws.com`
(no AWS key). Command:

```
.venv-vesuvius/bin/python -m vesuvius.p0 --json
```

Live probe 2026-12-04 (zero local source volumes):

| Field | Value |
| --- | --- |
| Top prefixes | `photos/`, `representations/`, `volumes/` |
| CT zarr | `PHerc0826/volumes/20250821151701-9.362um-1.2m-113keV-masked.zarr` |
| Probe level | pyramid `5` (coarsest), shape `(529, 256, 256)`, chunks `128³`, compressor `null` |
| Level-5 OME scale | `[32, 32, 32]` × 9.362 µm native |
| CT chunk 0 | `(0,0,0)` = **2 097 152** bytes (exactly 128³ uint8) |
| Lasagna | `.../20250821151701-lasagna-20260419180421/PHerc0826_cos.ome.zarr/1` |
| Lasagna shape | `(8460, 4085, 4085)`, chunks `32³`, blosc/lz4 |
| Lasagna plan | 4 chunks around `(3,62,62)` (same occupied region as the 2026-11-11 smoke) |
| Lasagna chunk 0 | **28 481** bytes compressed |
| **Bytes fetched** | **2 130 730** |
| `local_source_volumes` | `false` |

Native CT (level 0) is `(16920, 8169, 8169)` at 9.362 µm, matching lasagna
`base_shape_zyx`. A second volume object exists
(`...masked-fast-q1-c64-v0.3.2.vcd3d.zarr`, Zarr v3-style `zarr.json`) — P0
uses the OME-Zarr v2 masked scan the C1 harness already speaks.

Pytest: 41 passed (`VESUVIUS_LIVE=1`), including `test_live_p0_probe_pherc0826`.

Scratch: well under G6. Do not bulk-download level 0.

## G8 re-verify (P0 day 1)

| Credential | Result | Hold |
| --- | --- | --- |
| S3 anonymous | ListObjects + Range GET 200 | none |
| GitHub | `gh` as joncraven, origin `joncraven/vesuvius-challenge` | none for this card (villa PRs are P1b) |
| HuggingFace | `hf auth whoami` → **Not logged in** | **C3 ink blocked** until Owner logs in / provisions a token (G8 48 h SLA; only no-HF fully blocks remaining P0) |
| `vc_render_tifxyz` | not on PATH | C3 flatten blocked until villa/VC3D is installed on a GPU box |
| `.venv-vesuvius` | py3.11.14, numpy, tifffile, pytest, ruff — **no torch, no numcodecs** | decode/inference not in this venv; not required for the C1 probe |

## Remaining for full P0 exit (not this card)

Schedule exit: one flattened tifxyz + one ink render committed, produced from
S3 ranges only, matching the published workflow numbers.

1. Owner: HuggingFace login for gated `ink_canonical_2um` / 9 µm hybrid weights.
2. Install villa `vc_render_tifxyz` (or equivalent) on spark; render a bounded
   surface volume from the lasagna prediction + CT via range reads / remote URL.
3. Run released-weight ink inference (C3). Book GPU; do not co-load models.
4. Commit the tifxyz + render (or a pointer under G6), not the source volume.

Slip rule unchanged: P0 past 2026-12-14 ⇒ cut P1b villa-PR scope, never move
the December filing.
