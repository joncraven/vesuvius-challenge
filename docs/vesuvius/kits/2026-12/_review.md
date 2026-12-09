# Judge-readiness review — summary.html (December 2026 kit)

Reviewer: spark (card t_652e4af0) · Date: 2026-12-08 · File reviewed: `docs/vesuvius/kits/2026-12/summary.html`

## Verdict: **PASS** — no blocking items remain (one found, fixed in this pass).

## Checks performed (as judge, hands-on — not skimming)

1. **Understandable in under 2 minutes?** YES. Title + TL;DR box + five metric
   tiles answer "what was built / why it matters" before any jargon appears.
   The glossary sits before the technical sections and covers every specialist
   term the page uses (lasagna, chunk, OME-Zarr, recto/verso, tifxyz, embargo).
   No undefined acronyms found in a line-by-line read.
2. **Every claim backed by an artefact or link?** YES, spot-checked:
   - The Appendix JSON was diffed against `probe-evidence-2026-12-06.json`
     on disk: exact match (parsed-object equality).
   - All three external URLs return HTTP 200 today (scrollprize.org/get_started,
     scrollprize.org/tutorial5, scrollprize.substack.com/p/from-ct-scan-to-ancient-text-a-first).
   - The public S3 bucket listing URL in 4.3 returns 200 anonymously and does
     list `20250821151701-9.362um-1.2m-113keV-masked.zarr/` as claimed.
   - All in-page/relative links resolve: `README.md`, `G4-FILING-CHECKLIST.md`,
     `probe-evidence-2026-12-06.json`, `_outline.md` all exist in the kit folder.
   - Quantities cross-checked: six modules in `vesuvius/` (claim:
     six), 1,568 lines (~1,570 ✓), 13 gates G1–G13 in `prize-gate-register.md`
     (claim: 13-gate ✓), 41 tests collected by `-k vesuvius` (claim: 41 ✓),
     commit `52dc097` exists (claim: "at or after 52dc097" ✓).
3. **Reproducible verbatim on a clean machine?** YES. Executed the Section 4
   flow: `python -m vesuvius.p0 --json` against the live bucket
   produced output **byte-for-byte identical** to the filed evidence JSON
   (total 2,130,730 B; chunks 2,097,152 / 28,481; `local_source_volumes:
   false`). `VESUVIUS_LIVE=1 pytest tests -q -k vesuvius` → 41 passed,
   1 skipped in 8.3 s, matching Section 3.3's stated result. No credentials
   were used. The 4.1/4.2/4.3 split honestly routes repo-less judges to
   public verification paths.
4. **Broken links / missing images / jargon?** Links: none broken (checked
   above). Images: none embedded — deliberate and explained in §3.4 with a
   clickable official alternative, so not a defect. Jargon: covered by the
   glossary (see 1).
5. **Getting Started actionable?** YES. Concrete probe command, concrete
   no-install browser path, explicit "no configuration needed", a reading
   order, and the extension points for engineers.

## Issues found

| # | Issue | Severity | Status |
|---|-------|----------|--------|
| 1 | §3.2 flagged its own re-run as having no filed artefact ("as of writing no separate timestamped re-run file was added"), while the page simultaneously claimed the re-run as independent evidence. Traceability gap a judge could reasonably dock. | **Blocking** | **FIXED in this pass**: re-ran the probe 2026-12-08 and filed `probe-rerun-2026-12-08.json` (verified byte-identical to the 12-06 evidence via byte-level `cmp`); rewrote §3.2 to link the artefact and to state "byte-for-byte identical" (a stronger, now-proven claim than the previous "field-for-field"); added the file to the footer companion list. |
| 2 | §3.2 quoted the test-suite wall time as "7.9 s"; today's re-run took 8.3 s. | Non-blocking | Fixed opportunistically (stated as the measured 2026-12-08 run: 8.3 s). |
| 3 | Kit `README.md` line 20 shows `python -m vesuvius/p0` (slashes) where the runnable module form is dotted; summary.html uses the correct dotted form everywhere. | Non-blocking | Left alone (out of this card's file scope; README's own 4.x-style command at line 61 is already correct). |
| 4 | `docs/vesuvius/p0-repro-report.md` is cited as "in-repo" only, invisible to a judge without repo access. | Non-blocking | Acceptable as written — the sentence explicitly steers repo-less judges to 4.2/4.3, and the full evidence is reproduced in the Appendix. |

## Notes for the Owner (not blocking, informational)

- "KIT READY ... Owner form click pending" banner is accurate: filing is
  gated on the G4 click, not on this document.
- `voxel_scale: [32.0, ...]` in the evidence JSON is the level-5 (pyramid)
  scale, while `sample_pixel_size_um: 9.362` is the level-0 scale; the
  glossary's "pyramid level" entry explains this correctly, so a careful
  judge will not be misled.

## Acceptance mapping

"_review.md says PASS with no blocking items" — met: the single blocking
item (#1) was resolved in the same pass, with the fix itself verified by
byte-level comparison.
