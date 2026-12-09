# Vesuvius prize execution: approach, pre-requisites, and scope

Drafted 23 November 2026 by @spark for task t_eed605e8. Foundation: task
t_dea635fe (branch `wt/t_dea635fe`, commit 1946a7f), which landed the plan
docs (`docs/vesuvius/vesuvius-prize-architecture-plan.md`, §§1–8) and the
codec-free plumbing spine `vesuvius/` — C1 OME-Zarr streaming,
C2 tifxyz I/O + QA gates, C4 screening proxy, C5 fail-closed validation,
C6 submission-kit builder, all green (37 vesuvius tests incl. live-bucket
smoke; full repo suite 1590 passed). This section defines how execution of
that plan proceeds from the spine to money in the bank.

## Strategy narrative (one paragraph)

Run an **iterate-and-submit-every-month** pursuit, not a single big build:
one pipeline feeding two monetization taps, exactly as the Morgan-gated plan
(architecture plan §1) retains them. The revenue line is the monthly Progress
Prize — every piece of plumbing we are forced to build anyway (tifxyz QA
lints, range-read prefetchers, benchmark harnesses, villa PRs against
`help wanted`) gets packaged and filed early in each month, so the fleet is
constantly shipping small verifiable wins while the option line rides for
free: the same nightly C2/C3/C4 loop screens First-Letters-eligible volumes,
and the moment a candidate passes the C5 gate the C6 kit builder emits the
$50k submission — first-to-file beats "wait for a better region." The whole
execution is structured as Hermes kanban cards (specify → implement →
sdlc-review) booked one-GPU-at-a-time across spark/omenpc/macpro in the
overnight slots that paid work leaves free, with the human loop capped at
≤15 min/day for exactly the steps machines cannot do (Discord registration,
monthly form, VC3D spot-checks). Execution starts at Phase 0 (reproduce the
official toy workflow end-to-end) because that single end-to-end run
de-risks everything downstream and is the exit gate for every later phase;
the pursuit holds a hard review gate at 2027-03-31 (top-5 Progress placement
keeps both taps, otherwise idle-only per the kill switch).

## Pre-requisite checklist (all must be green before execution begins)

Human/authority gate:
- [ ] **Human green-light on spend envelope** — the plan (§7) says implementation
      cards open only after the human approves the ≤€100/mo electricity +
      idle-overnight-compute + ≤15-min/day HITL budget. Nothing ships without it.
- [ ] **Discord account registered** in the Vesuvius Challenge server and the
      rules/data-agreement read (human step, ~10 min, prerequisite for all
      Progress submissions and any public posting).
- [ ] **Monthly submission form owner named** (whoever clicks the form at month
      start; submissions released EARLY in the month are weighted by judges).

Access/credentials:
- [ ] AWS access to `s3://vesuvius-challenge-open-data` confirmed from the
      pipeline hosts (anonymous request confirmed 2026-11-11 via
      `VESUVIUS_LIVE=1` smoke tests — re-verify under current network policy;
      no key needed if still public).
- [ ] GitHub identity able to push permissive-licensed repos and open PRs
      against `ScrollPrize/*` and `villa` (rules require public open-source code).
- [ ] Weights-download path for released models (HuggingFace account if a
      license gate applies: ink_canonical_2um, reader-v2-class 9.6 µm,
      nnU-Net surface checkpoints).

Environment/data:
- [ ] `wt/t_dea635fe` spine merged to main (it is NOT an ancestor of main as
      of today) — execution cards branch from main and must not rebuild C1/C2/C4/C5/C6.
- [ ] `.venv-vesuvius` (py3.11, numpy+tifffile+pytest+ruff) revalidated on main
      post-merge; numcodecs/blosc added when C3 hookup needs chunk decoding.
- [ ] local scratch-disk quota reserved for the C1 chunk cache (bounded plan
      already asserted in code; agree a cap, e.g. ≤500 GB).
- [ ] GPU booking rule wired: one card per job on the `vesuvius` kanban lane —
      spark GX10 (C2/C3 heavy inference), omenpc 3090 (C4/C5 sweeps),
      macpro (C1/C6/orchestration); paid work always outranks prize work.
- [ ] One tutorial volume selected for Phase 0 reproduction (guidance: prefer
      PHerc0826 — published end-to-end First Letters workflow writeup = roadmap).

Approvals/policy (encoded in code, but need sign-off once):
- [ ] Embargo policy acknowledged: no publication of candidate renders until
      the C6 release flag is set (enforced in code; human must never bypass).
- [ ] Dataset licensing confirmed CC-BY-NC 4.0 for anything we release; no
      discovery-derived asset reused commercially.
- [ ] Experiment-log venue decided (W&B-style public log vs repo-hosted log) —
      decided by orchestrator, recorded in the Phase 0 card body.

## In scope

- Phase 0 reproduction end-to-end: Get Started toy + one First-Letters-class
  volume flattened (tifxyz) and ink-rendered locally from S3 range reads only
  — C3 (ink inference, released weights, no training) is the new work.
- Phase 1 packaging: bundle the spine's lints/prefetchers/notes into 1–2
  Progress submissions per month, incl. ≥1 merged villa PR where feasible;
  submit early in the month.
- Phase 2 screening loop: train the C4 detector on public fragment labels
  (omenpc), nightly C2/C3→C4→C5 fleet over 2–3 chosen eligible volumes,
  C6 kit filed the instant C5 passes; a 6-week negative search is itself
  packaged as a Progress submission.
- Per-volume fine-tune of ink models where a target volume is silent, with
  strict train/predict region split (ruleset hard rule, already gated in C2).
- The W&B-style public experiment log and Docker image for C6 kits.
- Kill-switch/gate machinery: monthly tier-win tracking feeding the
  2027-03-31 review and the three-zero-cycle idle-only rule.

## Out of scope

- The 2027 $1M Grand Prize as a funded line (Morgan: DROP; byproducts only,
  never staffed).
- New hardware purchases (fleet is what exists: GX10 / 3090 / M2 Ultra).
- Anything beyond the ≤15-min/day human loop: no interactive VC3D tracing
  as a planned workstream (cards bias toward automated meshers), no community
  management, no conference posts.
- Manual hand-assembled submission kits (C6 generates or the candidate
  doesn't advance) and any publication of embargoed renders pre-submission.
- Rebuilding the C1/C2/C4/C5/C6 spine delivered by t_dea635fe — extend it,
  don't reimplement it.
- Commercial integrations of any discovery-derived data into other products
  or font products.

## Deadlines (assumption stated)

Progress submissions are monthly and roll on; assume the first realistic
filing is the December cycle (Nov 30 fallback if Phase 0+1 scope slips).
First Letters has no deadline — it drains slot by slot, which is why
first-to-file cadence (submit the moment C5 passes) outranks polish. The
2027 Grand Prize window closing 2027-06-25 bounds only the Phase 3 gate
review, not the funded lines.
