# Vesuvius prize execution: schedule, milestones, and deadlines

Drafted 23 November 2026 by @spark for task t_97fafe75. Inputs: the approach
and pre-req checklist in `prize-execution-approach.md` (task 0, t_eed605e8)
and the phase structure of `vesuvius-prize-architecture-plan.md` §5. This is
the concrete calendar those documents commit to.

## Deadline assumptions (stated up front)

- **No absolute prize deadline governs the funded lines.** Progress Prize
  submissions are monthly and roll on; First Letters is first-to-file with no
  closing date. The hard dates below are therefore *our own* — cycle closes
  and the Morgan gate — not the organizers'.
- **First filing target: December cycle** (form opens at month start; judges
  weight early submissions). **Nov 30 2026 fallback**: if Phase 0+1 scope is
  demonstrably met by Nov 27, file a minimal Progress kit in the November
  cycle anyway; otherwise December is cycle 1.
- **Human green-light assumed granted by 2026-11-27** (approach doc's hard
  pre-req). If it slips, every date below shifts day-for-day; the 2027-03-31
  gate does NOT move, which compresses Phase 2 — that is the accepted risk.
- **Hard review gate: 2027-03-31** (Morgan): top-5 Progress placement keeps
  both taps; otherwise kill-switch to idle-only. The 2027-06-25 Grand Prize
  window bounds only this review, never a funded workstream.

## Execution schedule

All spans include the rework buffer noted per row (sdlc-review round-trips
and GPU preemption by paid work are the two known overrun sources; the fleet
rule "paid work outranks prize work" means buffer, not optimism, protects the
dates). Owners: **human** = Jonathan (the ≤15-min/day loop); **spark** =
GX10 box agent (C2/C3 inference); **omenpc** = 3090 box agent (C4/C5 sweeps);
**macpro** = M2 Ultra agent (C1/C6/orchestration); **orchestrator** = the
kanban planner profile that specs and routes cards.

| Phase | Start | End | Deliverable | Owner | Exit criterion |
|---|---|---|---|---|---|
| **P−1 Pre-req gate** | 2026-11-24 | 2026-11-30 | All 14 pre-req checklist items green in `prize-execution-approach.md` (corrected from "15"; see consistency note in `prize-execution-strategy.md`); spine `wt/t_dea635fe` (1946a7f) merged to main; `.venv-vesuvius` revalidated; scratch cap agreed (≤500 GB); Phase-0 volume chosen (PHerc0826 default) | human (3 items) + macpro (merge, venv) + orchestrator (ledger) | Every checkbox ticked in a commit on main; `pytest vesuvius` green on main. **This is the critical path — nothing downstream starts.** |
| **P0 Reproduce** | 2026-11-24 | 2026-12-07 | Get Started toy run end-to-end + one First-Letters-class volume (PHerc0826) flattened (tifxyz) and ink-rendered locally from S3 range reads only, on released weights | spark (renders) + macpro (C1 harness) + human (Discord, data agreement — day 1) | One flattened tifxyz + one ink render committed, produced with zero local source volumes; writeup reproduces the official workflow's published numbers. **Critical path: exit gate for every later phase.** |
| **P1a First Progress kit** | 2026-12-01 | 2026-12-15 | Progress submission #1: S3-range prefetch notes, tifxyz QA lint, ink-batch runner, ≥1 merged `villa` PR where feasible | macpro (kit) + spark (villa PRs) + human (monthly form, ≤15 min) | Kit FILED in the December cycle within the first ~10 days of the month (form owner clicks; receipt recorded). Nov-30 fallback filing = same row executed 4 days early. |
| **P1b Target selection + kit #2** | 2026-12-08 | 2026-12-31 | 2–3 First-Letters-eligible target volumes chosen (shared-surface preference); Progress submission #2 (Jan cycle, filed ≤ Jan 10); C3 per-volume fine-tune plan if targets silent | orchestrator (spec) + spark (volume eval) + human (form) | Targets recorded with surface-availability notes; second kit filed early-Jan. Buffer: 1 week absorbed here for review round-trips. |
| **P2a C4 detector** | 2026-12-15 | 2027-01-15 | C4 ink-detector trained on public fragment labels; eval report vs published baselines | omenpc | Detector passes C5-style validation harness on held-out fragments; training log in the public experiment log. Critical path into P2b. |
| **P2b Nightly screening loop** | 2027-01-04 | 2027-02-14 | Nightly fleet live: C2/C3→C4→C5 over the chosen volumes; Progress kit #3 = first qualified kit OR the negative-search writeup (6-week documented negatives) | spark + omenpc (fleet) + macpro (C6 kits) + orchestrator (triage cards) | Loop runs unattended ≥14 consecutive nights; first C5-pass triggers a C6 kit filed same cycle; OR negative writeup filed. Buffer: 2 weeks inside the span for detector rework + paid-work preemption. |
| **P2c First Letters filing** | rolling, ≤72 h after each C5 pass | 2027-03-20 | First Letters $50k kit filed the moment C5 passes (first-to-file cadence beats polish); one Progress kit per month Jan–Mar throughout | macpro (C6) + human (form/release flag) | Every C5-pass candidate has a filed kit within 72 h; embargo flag honored; monthly cadence unbroken (Dec, Jan, Feb, Mar = ≥4 Progress kits). |
| **P3 Gate review** | 2027-03-22 | 2027-03-31 | Tier-win tally vs top-5 threshold → decision memo: keep both taps through 2027-06-25 or flip idle-only kill-switch | human (binary decision) + orchestrator (memo) | Written decision committed by 2027-03-31. No Grand-Prize staffing either way. |

Total funded duration: 2026-11-24 → 2027-03-31 (~18 weeks including all
buffers), inside the 2027-03-31 gate with zero slack at the gate row itself —
slack lives inside P1/P2 buffers, not at the end.

## Critical path

P−1 (spine merge + human green-light) → P0 (reproduce; every later phase is
gated on its exit) → P2a (C4 detector; nightly loop and any First-Letters
filing wait on it) → P2c (file within 72 h of each C5 pass). Rows off the
critical path: villa PRs, target selection, and monthly Progress kits are
deliberately parallelizable and may slip a few days each without moving the
gate — except the filing-cadence invariant (one Progress submission early in
each month Dec–Mar), which is a *revenue* critical path: a skipped month is
unrecoverable revenue, so if P2 slips, kits #2–#4 still file on scope that
already exists.

## Rework buffer policy

- Every phase span above already contains its buffer (P1a 1 wk, P2b 2 wk;
  P0/P2a carry ~40% slack on estimate).
- A card that overruns its estimate >50% is blocked with a re-estimate rather
  than silently consuming the phase buffer (kanban protocol).
- GPU preemption by paid work consumes buffer, not deadline: buffer is sized
  at ~30% of compute-hours to match observed paid-work occupancy of the
  overnight slots.
- If P0 slips past 2026-12-14, cut P1b villa-PR scope (keep kit content from
  what already exists) rather than moving the December filing.

## Update cadence (feeds task 3's comms design)

Orchestrator posts a one-screen status (milestones green/red, kits filed,
critical-path drift in days) to the human **monthly, right after each
Progress filing**, and immediately on any gate event (C5 pass → filing
window, P3 review, pre-req stall >48 h).
