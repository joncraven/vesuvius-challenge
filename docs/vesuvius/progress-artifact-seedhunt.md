# Progress-Prize artifact — streaming seed hunt (`vesuvius.seedhunt`)

Status: **this is the artifact we would file**, not the December probe pack.
Filing itself stays an owner decision (G4); everything below is reproducible
today by anyone with `git` and Python — no private invite, no AWS account,
no API key, no credentials of any kind.

## The claim (one sentence)

A dependency-light, credential-free tool that streams two public OME-Zarr
pyramids over anonymous HTTP Range reads and emits *growable* surface seeds
— surface-prediction ∩ CT-occupancy cells, spread apart — which is the
step that made a 10-patch / 47.4 cm² First-Letters search of PHerc0483B
possible **without ever downloading the 30+ GB source volume** (the CT
volume is 102.6 × 72.1 × 72.1 mm at 8.64 µm).

## Why this is original work, not tutorial onboarding

`scrollprize.org/get_started` and tutorial 5 walk a newcomer through the
organizers' own tools. Nothing in that path answers: *which voxels of a
multi-hundred-GB volume are worth feeding `vc_grow_seg_from_seed`, and at
what streaming cost?* Our answer:

1. **Occupancy gate.** Intersect the released surface prediction with CT
   matter at level 5 before choosing a seed. This is not cosmetic: a seed
   on a masked-zero CT hole makes the official renderer return an
   all-black surface with exit code 0 (found the hard way on PHerc0826,
   2026-12-07; see `p0-c3-report.md`).
2. **Sparse-array discipline.** The prediction arrays omit absent chunks;
   we treat the ListObjectsV2 result as authoritative and never GET a
   missing key, so a whole-level L5 scan costs one listing per array
   instead of thousands of 404 round-trips.
3. **Integral-image density scan + NMS spread + footprint exclusion**
   turn one 39.7 MB scan into many *independent* patch candidates
   (`--exclude z,y,x:R`, `--nms R`), which is what let us fan out p02–p06
   and the same-sheet flat-band sweep p07–p11 with a stated geometric
   separation guarantee — not luck.
4. **Bounded-budget streaming.** The hunt refuses to exceed a byte budget
   it reports exactly (`--max-bytes`, default 250 MB), so the cost of seed
   selection on any prize volume is known up front.

None of these are steps in the official onboarding; each was learned from
running the full grow→flatten→render→ink chain on two volumes.

## What a judge runs (the reproduction)

```
git clone https://github.com/joncraven/vesuvius-challenge.git
cd vesuvius-challenge
python3.11 -m venv .venv
.venv/bin/pip install -e ".[dev,hunt]"
.venv/bin/python -m pytest tests -q          # 46 offline tests, no network
.venv/bin/python -m vesuvius.seedhunt \
  --volume PHerc0483B/volumes/20251124083638-8.640um-1.2m-116keV-masked.zarr \
  --surface PHerc0483B/representations/predictions/surfaces/20251124083638-surface-20260413222639-surface-m7-L0-th0.2.zarr \
  --top 6 --nms 30 --exclude 32,115,113:42
```

~1–3 minutes, ~40 MB transferred, no S3 credentials (public bucket,
anonymous HTTPS). Success = the six seed lines below. That exact command
reproduces, line for line, the committed provenance of the fan-out that
produced grown patches p02–p06 (`docs/vesuvius/kits/2026-12/seedhunt-demo-2026-12-09.json`
stores a saved run):

```
seed xyz=(2800, 4752, 1072)  l5=(33, 148, 87)   solid=212/256   → p02
seed xyz=(4944, 4016, 1104)  l5=(34, 125, 154)  solid=210/256   → p03
seed xyz=(1712, 4880, 9680)  l5=(302, 152, 53)  solid=207/256   → p04 (other sheet)
seed xyz=(4848, 2672, 1104)  l5=(34, 83, 151)   solid=206/256   → p05
seed xyz=(7824, 4240, 1040)  l5=(32, 132, 244)  solid=196/256   → p06
seed xyz=(1904, 3472, 1040)  l5=(32, 108, 59)   solid=192/256   (6th candidate)
windows >= 185: 3013; bytes fetched: 39693470
```

The seed coordinates are the ones actually grown on 2026-12-09 (the
`pherc0483b-fanout-seeds.json` provenance in the campaign repo; this repo
carries the independent re-run above). Mapping convention:
`fullres = l5_center × 2^level + 2^(level−1)`. The p01 recon recorded its
seed without the half-cell offset (3616, 3680, 1024 vs mapped 3632, 3696,
1040 — 16-voxel shift, same sheet cell); both grow fine and the difference
is noted here so the numbers above can be checked exactly.

The seed→grown-patch→ink chain around these seeds uses the organizers'
released tools (`vc_grow_seg_from_seed`, `flatboi`, `vc_render_tifxyz`,
released `ink_9um` weights). **We do not claim those tools and we do not
offer official tutorials as verification of anything** — our claim is the
seed-selection layer in front of them, and the command above verifies
*that* claim independently.

## Existing-solutions comparison (honest)

- `tensorstore`/`fsspec`+`zarr` can stream the same arrays with more
  features; they don't answer the prize question (where to grow) and
  pull in a heavier stack. Our hunt is `numpy` + stdlib (`numcodecs`
  only when chunks are compressed; CT level-5 is stored uncompressed).
- The published FL workflow is semi-manual at the seed step (operator
  picks a region in a viewer). Our rule + spread + exclusion is the
  automated version of exactly that judgement call, with an audit trail.
- The measured advantage is concrete: 40 MB streamed per whole-volume
  seed hunt vs tens of GB to get the same region knowledge locally.

## Honest gaps (all of them)

1. **No discovery claim yet.** The 10-patch PHerc0483B sweep is a
   documented *negative* (ink model alive, no letterforms found at proxy
   or vision level). The artifact is the tool + the reproducible search,
   not "we found letters."
2. **Validation is indirect.** The hunt reproduces our own committed seed
   provenance; the letters-proof loop (C5, 10 legible letters in 4 cm²)
   has not yet fired on any volume. Update (`t_2bc55b1c`, 2026-12):
   growability for **one** listed seed (p04, `(1712, 4880, 9680)`) is now
   evidenced in-kit — a fiber-visible grown flatten with a clean sheet-jump
   check in `docs/vesuvius/kits/2026-12/p04-fiber-visible.md`. Letters
   remain unfound; that honest negative stands.
3. **Level-5 grid assumption.** Density windows run on the 32× downsample;
   a sheet visible only at finer levels is invisible to the hunt. Not
   tested against a volume where that matters.
4. **Coherence gate (`--flat-band`) is ported from the p07–p11 sweep but
   its live demo lives in the campaign repo**, not re-verified end-to-end
   here; the offline suite covers it only at import level. Treat
   `--flat-band` as research-grade, the density+NMS path as demonstrated.
5. **One-bucket scope.** Key layout, sparse-array behaviour, and the
   2^level scale rule were verified on `vesuvius-challenge-open-data`
   volumes PHerc0826 + PHerc0483B only (other levels are not guaranteed
   to halve cleanly; `--scale` exists because of this).
6. **No CI badge / release yet** — reproducible by command, not yet
   machine-policed on every push.

## Relation to the December kit

The old kit's §4.3 "reproduction" pointed judges at the organizers' own
pages; that is recast to HOLD in `kits/2026-12/G4-FILING-CHECKLIST.md`
and is *not* resurrected here. This document supersedes the probe pack as
the filing candidate. The C1 2 MiB range-read probe stays in the repo as
supporting plumbing (it demos the transport layer the hunt builds on),
never as the claim.

December 2026 Owner decision on `t_ccb38bfd`: **SKIP**. The January 2027
Progress pack that points judges at *this* artifact is
`docs/vesuvius/kits/2027-01/` (card `t_d7ff29f5`). Do not resubmit the
HOLD probe pack. Owner G4 for January is `kits/2027-01/G4-FILING-CHECKLIST.md`.
The hunt command above remains the independent verification.
