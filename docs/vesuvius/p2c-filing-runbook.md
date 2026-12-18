# P2c filing runbook — the 72 h invariant on a real C5 pass

Card `t_48a3ebf7`. Written 2026-12-18, the day the C5-style harness went
GREEN (`p2a-detector-status-2026-12-18.md`). This is the standing
procedure the fleet runs **the moment P2b records its first real
nightly PASS** — not a plan for one lucky scroll.

**Honest state:** zero C5 passes exist yet (P2b's live nights start
2027-01-04). What this card delivered is the machinery + drill, so the
72 h clock never starts cold. Nothing here invents a pass.

## What counts as a C5 pass (no invention)

A candidate passes when `vesuvius.validation.validate_candidate`
returns `passed=True` inside a real `vesuvius.nightly.run_night` on a
grown patch from an **eligible unread volume** (the 17-volume FL set;
PHerc0826 + PHerc0483B are our picks). The harness-GREEN detector
`cnn_tile_ens_v1` licenses the *detector*; the *candidate* still needs
its own gate run (prize-bar proxy + overlap audit + negative-control
silence). The FL2 recon's 0483B hits remain documented negatives.

## The 72 h clock (mechanical, not aspirational)

All timestamps ISO-8601 UTC in `docs/vesuvius/filing_registry.json`
(the canonical registry; `python -m vesuvius.filer --registry
docs/vesuvius/filing_registry.json` prints the one-screen status).

| Step | Who | Call | Deadline |
| --- | --- | --- | --- |
| 1. C5 PASS recorded | agent (nightly) | `FilingRegistry.record_pass(pass_id, now, volume)` | t0 — clock starts |
| 2. Freeze + build kit | agent | `evidence.build_first_letters_kit(...)` then `record_kit_frozen(pass_id, kit_id, path, now)` | ≤ ~24 h (same-cycle) |
| 3. G11 render notice | agent → Owner | post kit path on the P2c card | render-ready = freeze ts |
| 4. G11 spot-check | Owner | `record_g11` (approve) / `veto` | default-pass at +48 h |
| 5. G10 form click | **Owner only** | `close_filing(pass_id, click_ts, filed_by)` | ≤ 72 h from t0 |
| 6. G9 release flag | Owner, leisure | `record_g9(pass_id, ts)` | none (file embargoed) |
| 7. Resume screening | agents | the nightly loop never idles on an unfiled kit | same night |

`close_filing` raises `OwnerActionError` if the G11 gate has not
cleared (explicit approval or the 48 h default-pass) — the gate
register's ordering is enforced by the registry, not memory. The 72 h
result itself is always derived (`within_72h`), never typed.

## The frozen kit (package checklist, all programmatic)

`vesuvius.evidence.build_first_letters_kit` writes, into
`docs/vesuvius/kits/fl/<pass_id>/` and hashes into `MANIFEST.json`:

- `mesh/<stem>/` — the tifxyz mesh **frozen into the kit** (the kit is
  self-contained; scratch dirs rot);
- `<stem>.tif` — the paired render (image filename == mesh filename)
  with the **row overlay** (baseline phase chosen to hit ink-free
  pixels; writes only where ~ink, so it provably *does not overwrite
  letters*) and the **1 cm scale bar** (length derived from um/px);
- `row_overlay.json` — pitch, phase, rows, mark value, `ink_px_overwritten: 0`;
- `letter_dimensions_mm.json` — per-letter px+mm sizes and medians,
  derived from component geometry × grid spacing (never typed);
- `README.md` — methodology with the C5 `CandidateVerdict` embedded verbatim;
- `embargo.json` — G7/G9 marker; `publish=True` without
  `release_approved` raises `EmbargoViolation`. Text is never
  published pre-announcement (G7).

Held-out validation evidence: the harness artifacts
(`p2a-c5-harness-ens.json`, `p2a-heldout-eval-ens.json`) are cited by
path in the registry entry context; the per-candidate verdict embeds
the negative-control audit that licensed *this* candidate.

## Escalation (alert-policy.md shapes the mail)

- t0+24 h without a frozen kit → agent-side urgency, kit build is the
  only lane allowed to preempt screening.
- t0+48 h (G11 silent) → default-pass fires; post the notice mail.
- t0+72 h−24 h → hourly Owner escalation for the G10 click
  (gate register G10); backup: Owner→triage, candidate waits, fleet
  keeps screening.

## Monthly Progress cadence (same card, separate invariant)

`monthly_progress_tracker` over `docs/vesuvius/kits/<YYYY-MM>/` is the
Dec–Mar unbroken-cadence check the monthly form needs. FL kits live in
`kits/fl/` deliberately — they are First Letters filings, not monthly
Progress kits; conflating them would fake the month rows.

## Do NOT

- Click the G10 form as an agent (Owner-only, G3).
- Publish renders or text before the official announcement (G7).
- File anything whose verdict did not pass C5 — the builder refuses.
- Idle the screening fleet while one filing waits on a human gate.
