# Design: one fiber-visible grown patch for the 2026-12 packet

Card `t_c25daaae`. Design only — do not grow, flatten, render, or edit packet HTML in this pass.

**Virtue.** See the true shape: *fiber* here is papyrus grain on a flattened sheet, not a software log/metrics layer. Auto-decompose text on `t_2bc55b1c` (“fiber-level diagnostics / logs / metrics”) is a misread and is **out of scope**.

**Goal.** Strengthen the December packet so a judge can see that a `vesuvius.seedhunt` seed actually grew into a **sheet-faithful patch on which papyrus fibers are visible**, without claiming the organizers’ grower and without committing recon binaries.

The packet today ships seeds and byte counts (`seedhunt-demo-2026-12-09.json`, `summary.html` §2.2 / §3.2). Grown meshes live outside this tree by policy. That gap is honest; it also leaves the hunt’s “growable” claim unverified *in the kit*.

## (a) Source of the patch

**Chosen patch: PHerc0483B p04.** Third seed in the committed hunt provenance:

| | |
| --- | --- |
| Volume | `20251124083638` (8.64 µm) |
| L5 window | `(302, 152, 53)` |
| Full-res seed | `(1712, 4880, 9680)` |
| Why p04 | Fan-out vision already named **grain/fiber banding**; jump-check clean (0 edges > 45); other sheet depth (`z≈9680`); 9.41 cm²; seed is in the kit JSON |

**Obtain, in this order (stop at first success):**

1. **Internal (preferred).** Copy *display* artifacts from the t_ed3ab9e3 run if they still exist on the machine that grew p04 (`campaign/_data/fl2/` is gitignored and **absent from this checkout**). Take only `pherc0483b-p04-maxproj.png` plus the p04 row of `pherc0483b-fanout-jump-checks.json`. Do not copy tifxyz / surface.zarr / ink TIFFs into the kit.
2. **Generated (fallback).** Re-run the documented FL2 chain **once** on spark from the seed above (`vc_grow_seg_from_seed` → crop → `flatboi` → `vc_render_tifxyz` → maxproj + jump-check). Commands: `docs/vesuvius/fl2-pherc0483b-fanout.md`. Then extract the same two display artifacts. Do not bulk-download level-0; G6 still applies.
3. **Upstream.** **None.** 0483B had 0 published segments at recon. Do not substitute an organizer mesh or a tutorial screenshot.

If (1) and (2) both fail, **do not invent a patch**. Leave the packet seedhunt-only and record NO-GO on the implement card.

## (b) What “grown” and “fiber-visible” add

**Grown** means the surface exists because `vc_grow_seg_from_seed` expanded that hunt seed into a tifxyz grid (57+ generations on p01-class runs; p04 grew to 9.41 cm² on empty default params). The *new packet surface* is not the grower (we still do not claim villa/VC3D). It is **proof-of-growability**: this seed is not a dead coordinate.

**Fiber-visible** (prize geometry, not ink):

- Papyrus **fiber banding is visible** on the flattened max-intensity projection (human review; already the p04 vision note).
- **No wrap-crossing:** jump-check `p50/p99/p100 ≈ 20.07/20.10/20.16` voxels and **0 edges > 45**.
- **Not letters.** p04 is an honest negative for C5. Do not file First Letters from this patch. Do not publish ink as a discovery claim (G7).

Out of scope: software “fiber” traces, new metrics exporters, changing `vesuvius.seedhunt` ranking, PHerc0268, extra patches p07–p11.

## (c) Packet build / test integration

Implement on `vesuvius-challenge` `main` (not the mis-assigned latin-audiobooks worktree). Tag the commit message with `2026-12` and `t_2bc55b1c`.

**Add (small, display-only):**

| Path | Role |
| --- | --- |
| `docs/vesuvius/kits/2026-12/p04-fiber-maxproj.png` | Fiber-visible flatten view (cap 2 MiB) |
| `docs/vesuvius/kits/2026-12/p04-jump-check.json` | Sheet-jump numbers for this patch only |
| `docs/vesuvius/kits/2026-12/p04-fiber-visible.md` | ½-page caption: seed ↔ PNG ↔ jump-check, honest negative, “we do not claim the grower” |

**Edit (minimal):**

- `summary.html`: one short §3.x that *links* those three files; keep §4.3 as the seedhunt command. Do not point judges at `scrollprize.org` tutorials as verification of the patch.
- `progress-artifact-seedhunt.md` honest gap 2: note that growability for **one** listed seed is now evidenced in-kit; letters remain unfound.
- `G4-FILING-CHECKLIST.md`: this patch does **not** lift HOLD by itself. Filing stays an owner call on the seedhunt claim.

**Tests (offline only):**

- Assert kit JSON seed `[2].fullres_seed_xyz == [1712, 4880, 9680]` (p04).
- Assert `p04-jump-check.json` records `edges_over_45 == 0` (or equivalent key from the fan-out schema).
- Assert the PNG exists and `stat.st_size < 2_097_152`.
- Do **not** call `vc_grow_seg_from_seed` in pytest. Do **not** add `VESUVIUS_LIVE` grow. Existing 69-offline / 3-live split stays.

**Do not commit:** grown/crop/flatten tifxyz, 28-slice zarr, ink TIFFs, VC3D caches.

## (d) Rollback if validation fails

Validation = PNG present + size cap + jump-check 0 sheet jumps + vision still “fiber/grain, no letters” + offline tests green.

On any failure:

1. Delete the three new kit files; revert the `summary.html` / seedhunt-doc sentences.
2. Leave `seedhunt-demo-2026-12-09.json` and the hunt module untouched — the packet falls back to the 2026-12-09 filing candidate.
3. Do not delete campaign gitignore rules; do not keep a half-grown spark cache as kit evidence.
4. HOLD on G4 remains HOLD. A bad patch must not become a Progress screenshot.

## Acceptance checklist (implement card)

Verified 2026-12-16 by `t_c3b4cf8f` against commit `8de5988`: full offline
suite `81 passed, 6 skipped` (3 live + 3 torch); `VESUVIUS_LIVE=1 pytest
tests -k vesuvius` → `41 passed`; `tests/test_kit_2026_12_fiber_patch.py`
5/5; independent vision re-check on the committed PNG (1,173,756 B < 2 MiB
cap): fiber banding visible, zero letterforms; jump-check JSON cross-checked
against `docs/vesuvius/fl2-pherc0483b-fanout.md` p04 rows (seed, 9.411 cm²,
0 edges > 45). Kit folder holds display artifacts only.

- [x] Source was (1) internal p04 display artifacts or (2) one documented re-grow from seed `(1712, 4880, 9680)` — not upstream meshes, not tutorials.
- [x] Kit contains PNG + jump-check JSON + caption only; no tifxyz/zarr/ink binaries.
- [x] Caption states: grown from seedhunt p04 seed; fibers visible; 0 sheet-jump edges; honest negative for letters; grower not claimed.
- [x] Offline tests cover seed identity, jump-check, PNG size; no grower in CI.
- [x] `summary.html` does not send independent verification to official onboarding pages.
- [x] G4 stays HOLD unless the owner separately files seedhunt.
- [x] No software-fiber logs/metrics work.
- [x] On validation fail, kit files reverted; seedhunt provenance intact. (n/a — validation passed)

Downstream: `t_2bc55b1c` implements this spec; `t_c3b4cf8f` verifies. Audit `t_c918a26e` may still NO-GO a *new grow* if p04 display files are recovered — that is compatible with source step (1).
