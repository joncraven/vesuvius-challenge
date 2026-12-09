# Vesuvius Prize Execution Strategy — master document

Drafted 24 November 2026 by @spark for task t_d2f84801. This document merges
the four section sources into one coherent whole; each section names its
source doc for full detail. Where this summary and a source doc differ, this
document wins (contradiction fixes made during synthesis are footnoted).

Sources (all on this branch under `docs/vesuvius/`):

| Section | Source doc | Task |
|---|---|---|
| §1 Strategy & pre-reqs | `prize-execution-approach.md` | t_eed605e8 |
| §2 Schedule | `prize-execution-schedule.md` | t_97fafe75 |
| §3 Human gates | `prize-gate-register.md` | t_3c367968 |
| §4 Agent comms | `prize-agent-comms-protocol.md` | t_d9bd5176 |
| §5 Risk register | new (synthesized here) | this task |

## 0. Start here (what to do next, who to call, when updates land)

**Do next (today, 2026-11-24):** the Owner (Jonathan) closes the one-time
gate cluster — G1 spend-envelope green-light, G3 name form owner + backup
signer, G5 volume pick, G6 scratch cap, G7 embargo/licensing sign-off (all
SLA **2026-11-27**; G5/G6 auto-default if silent), plus **G2 Discord
registration same-day (≤10 min)**. Meanwhile macpro merges the
`wt/t_dea635fe` spine (1946a7f) to main and revalidates `.venv-vesuvius`
(P−1 critical path).

**Who to call:** Owner = Jonathan (only person with Discord/GitHub/HF
accounts and form-click authority); escalation goes to the backup signer
(named at G3) per the §4 ladder. Agents never message the Owner directly —
the orchestrator aggregates.

**When updates land:** a one-screen status digest monthly right after each
Progress filing (Dec–Mar), plus an immediate digest row on any gate event
(C5 pass, pre-req stall >48 h, P3 review) or any escalation naming the
Owner. Daily load stays inside the ≤15-min/day envelope.

**Design rule inherited by every section:** silence never stalls the spine.
Every gate and every escalation resolves to a pre-committed default or a
fail-closed hold of its own lane only; 2027-03-31 moves only by decision.

## 1. Strategy narrative & pre-requisites

**Narrative.** Run an **iterate-and-submit-every-month** pursuit, not a
single big build: one pipeline feeding two monetization taps. The revenue
line is the monthly Progress Prize — every piece of plumbing we build
anyway (tifxyz QA lints, range-read prefetchers, benchmark harnesses,
`villa` PRs) gets packaged and filed **early** in each month. The option
line rides for free: the same nightly C2/C3/C4 loop screens
First-Letters-eligible volumes, and the moment a candidate passes the C5
gate the C6 kit builder emits the $50k submission — first-to-file beats
"wait for a better region." Execution is structured as Hermes kanban cards
(specify → implement → sdlc-review), one GPU at a time across
spark (GX10, C2/C3 inference) / omenpc (3090, C4/C5 sweeps) / macpro (M2
Ultra, C1/C6/orchestration), overnight slots that paid work leaves free
(paid work always outranks prize work). Start at Phase 0 (reproduce the
official toy workflow end-to-end) — that run de-risks everything downstream
and is the exit gate for every later phase. Hard review gate 2027-03-31:
top-5 Progress placement keeps both taps, otherwise idle-only kill-switch.

**Pre-requisite checklist — 14 items, all green before execution begins**
(full text in `prize-execution-approach.md`; gate IDs added in synthesis):

*Human/authority:*
- [ ] G1 human green-light on spend envelope (≤€100/mo electricity +
      idle-overnight compute + ≤15 min/day HITL)
- [ ] G2 Discord account registered, rules/data-agreement read (~10 min)
- [ ] G3 monthly submission-form owner (+ backup signer) named

*Access/credentials (agent re-verify day 1; G8 fires only on failure):*
- [ ] AWS access to `s3://vesuvius-challenge-open-data` from pipeline hosts
      (re-confirm anonymity under current network policy)
- [ ] GitHub identity able to push + PR `ScrollPrize/*` and `villa`
- [ ] HuggingFace account path for gated weights (ink_canonical_2um,
      reader-v2-class 9.6 µm, nnU-Net surface checkpoints)

*Environment/data:*
- [ ] `wt/t_dea635fe` spine (1946a7f) merged to main — **it is NOT an
      ancestor of main yet**; execution cards branch from main, never
      rebuild C1/C2/C4/C5/C6 (macpro owns)
- [ ] `.venv-vesuvius` (py3.11, numpy+tifffile+pytest+ruff) revalidated on
      main post-merge; numcodecs/blosc when C3 needs chunk decoding
- [ ] G6 local scratch-disk cap for C1 chunk cache (default ≤500 GB)
- [ ] GPU booking rule wired (one card per job on the `vesuvius` lane)
- [ ] G5 Phase-0 volume selected (default **PHerc0826**)

*Approvals/policy:*
- [ ] G7a embargo policy acknowledged (no publication until C6 release flag;
      code-enforced, never bypassed)
- [ ] G7b dataset licensing CC-BY-NC 4.0; no discovery-derived reuse in
      other commercial products
- [ ] Experiment-log venue decided — orchestrator decides, records in the
      Phase-0 card body (deliberately **not** a human gate)

**In scope:** P0 reproduction end-to-end; monthly Progress packaging; C4
detector training + nightly screening over 2–3 eligible volumes; per-volume
fine-tunes with strict train/predict region split (C2-gated); public
experiment log + Docker for C6 kits; kill-switch machinery. **Out of
scope:** funded Grand Prize chase (Morgan: DROP), new hardware, interactive
VC3D tracing, hand-assembled kits, commercial reuse of discoveries,
rebuilding the spine.

## 2. Schedule

Deadline assumptions: **no external deadline governs funded lines** —
Progress is monthly/rolling, First Letters is first-to-file with no closing
date. Hard dates below are ours (cycle closes + the Morgan gate). First
filing target December cycle; Nov-30 fallback if P0+P1 scope is
demonstrably met by Nov 27. Green-light assumed by 2026-11-27; slips shift
every date day-for-day **except** 2027-03-31, which compresses Phase 2 —
accepted risk (see §5 R2).

| Phase | Start | End | Deliverable | Owner | Exit criterion |
|---|---|---|---|---|---|
| **P−1 Pre-req gate** | 2026-11-24 | 2026-11-30 | §1 checklist green; spine merged to main; venv revalidated; scratch cap agreed; Phase-0 volume chosen | human (G1,2,3,5,6,7) + macpro + orchestrator | All 14 checkboxes ticked in a commit on main; `pytest vesuvius` green. Critical path — nothing downstream starts |
| **P0 Reproduce** | 2026-11-24 | 2026-12-07 | Toy + PHerc0826 flattened (tifxyz) + ink-rendered locally from S3 range reads only, released weights | spark + macpro + human (G2 day 1) | tifxyz + ink render committed, zero local source volumes; matches published workflow numbers. **Exit gate for all later phases** |
| **P1a First Progress kit** | 2026-12-01 | 2026-12-15 | Kit #1: prefetch notes, tifxyz QA lint, ink-batch runner, ≥1 merged villa PR where feasible | macpro + spark + human (G4 form ≤15 min) | **Filed** in December cycle within first ~10 days; receipt recorded (Nov-30 fallback = 4 days early) |
| **P1b Targets + kit #2** | 2026-12-08 | 2026-12-31 | 2–3 First-Letters targets chosen; kit #2 filed ≤ Jan 10; fine-tune plan if targets silent | orchestrator + spark + human | Targets with surface notes; kit #2 filed early-Jan. Buffer: 1 wk here |
| **P2a C4 detector** | 2026-12-15 | 2027-01-15 | Detector trained on public fragment labels + eval report | omenpc | Passes C5-style validation on held-out fragments; log in public experiment log. Critical path into P2b |
| **P2b Nightly loop** | 2027-01-04 | 2027-02-14 | Fleet live: C2/C3→C4→C5 nightly; kit #3 = first qualified kit OR 6-week negative-search writeup | spark + omenpc + macpro + orchestrator | ≥14 consecutive unattended nights; first C5 pass → C6 kit filed same cycle. Buffer: 2 wk |
| **P2c First Letters filing** | rolling, ≤72 h per C5 pass | 2027-03-20 | $50k kit filed the moment C5 passes; one Progress kit/month Jan–Mar | macpro + human (G9/G10) | Every C5 pass filed ≤72 h; embargo honored; cadence unbroken (≥4 kits Dec–Mar) |
| **P3 Gate review** | 2027-03-22 | 2027-03-31 | Tier tally vs top-5 → decision memo: both taps through 2027-06-25 or idle-only | human (G12 binary) + orchestrator | Written decision committed by 2027-03-31 |

Total funded duration 2026-11-24 → 2027-03-31 (~18 weeks incl. buffers);
zero slack at the gate row itself — slack lives inside P1a (1 wk) and P2b
(2 wk).

**Critical path:** P−1 (spine merge + G1) → P0 → P2a → P2c (file ≤72 h per
C5 pass). Off-path (may slip days without moving the gate): villa PRs,
target selection, kit polish — **except** the filing invariant: one
Progress submission early each month Dec–Mar is *revenue* critical path;
a skipped month is unrecoverable, so if P2 slips, kits still file on
existing scope.

**Buffer policy:** spans already contain buffers (~30% of compute-hours
sized to observed paid-work occupancy); card overrun >50% → block +
re-estimate (G13), never silent buffer burn; P0 slip past 2026-12-14 ⇒ cut
P1b villa-PR scope, never move the December filing.

## 3. Human-gate register (13 gates, G1–G13)

Full trigger/SLA/fallback detail in `prize-gate-register.md`. Compact view;
**every row resolves without the human being reachable**:

| ID | Gate | Role | SLA | Silence resolves to |
|---|---|---|---|---|
| G1 | Spend-envelope green-light | Owner | 2026-11-27 | **Default NO** (fail-closed): cards parked, calendar shifts, gate holds; lane triage 2026-12-08 |
| G2 | Discord + rules/data agreement | Owner | day 1, by 2026-11-25 | P0 compute proceeds; kit packaging holds; slip past 2026-12-05 ⇒ Dec filing slips one cycle, daily pings |
| G3 | Name form owner + backup signer | Owner | 2026-11-27 | Default: Owner sole, no backup (escalation only, never automation) |
| G4 | Progress form click ×4 (Dec–Mar) | Form owner | first 10 days of month | daily pings d3; d5 → backup signer → triage; kit never shrinks to fit |
| G5 | Phase-0 volume pick | Owner | 2026-11-27 | **Auto-default PHerc0826** |
| G6 | local scratch-disk cap | Owner | 2026-11-27 | **Auto-default ≤500 GB** |
| G7 | Embargo ack + CC-BY-NC sign-off | Owner | 2026-11-27 | Fail-closed: nothing published; kits still file embargoed; commercial reuse prohibited forever by default |
| G8 | Credential provisioning (GitHub/HF/S3) | Owner, agent-verified | 48 h from failure | Per-credential hold: no GitHub ⇒ public code/villa block; **no HF ⇒ P0 blocks**; S3 non-anon ⇒ Owner provisions key |
| G9 | Release-flag flip per candidate | Owner/backup | ≤72 h | **File embargoed, render unpublished** — safe default; code refuses unflagged publication |
| G10 | First Letters form click per candidate | Form owner/backup | ≤72 h from C5 pass | Candidate waits, hourly escalation final 24 h; fleet starts next candidate (never idles) |
| G11 | VC3D spot-check (P0 exit + per candidate) | Owner | 48 h | **Default-pass**: silence = checked, filing proceeds; veto = "reject" on card |
| G12 | P3: both taps vs idle-only | Owner | committed by 2027-03-31 | **Default kill-switch: idle-only**; Grand-Prize staffing needs explicit YES |
| G13 | Overrun >50% / pre-req stall >48 h arbitration | Owner | 24 h to overrule | Pre-committed rules apply; **absence ratifies the rule** |

Explicitly NOT gates (kept out for zero ambiguity): experiment-log venue
(orchestrator), villa upstream merge (external dependency), train/predict
region split (code-gated in C2), kit generation/receipts/status posting
(agent output), GPU booking & paid-work preemption (fleet rule),
re-estimate computation (only its overrule is G13).

Coverage cross-check (verified in synthesis): every human-owned schedule
row maps to a gate and every gate maps to a phase: P−1 → G1,2,3,5,6,7,8 ·
P0 → G2,8,11a · P1/P2b → G4 · P2c → G9,10,11b · P3 → G12 · buffers → G13.
One-time load clusters 2026-11-24→27 (~45–60 min); recurring stays inside
the ≤15 min/day cap.

## 4. Agent communications protocol

Full schema + worked examples in `prize-agent-comms-protocol.md`. Operative
rules:

- **Transport:** the kanban board only. Workers post on their own card
  thread (`kanban_comment`); the Owner's only inbound surface is the
  orchestrator's **digest**; outbound actions are board comments (`ACK
  <id>`, `reject <id>`, unblock) and the G4/G9/G10 form clicks. Message
  IDs `<task_id>.<type>.<yyyymmddThhmmz>` are quoted in every reply.
- **Status cadence (trigger-based, not polling):** on claim (≤5 min), on
  every milestone (immediately), every 4 h of un-milestoned in-flight work,
  daily ≥24 h cards; `progress_pct` = % acceptance criteria *verifiably*
  met, not effort spent.
- **Blocker threshold:** >30 min stuck outside agent control, critical-path
  dependency late at start−24 h, overrun >50 % (⇒ G13), or a gate item
  open at its SLA. Protocol: post machine-readable `block` message →
  `kanban_block(kind)` → stop; no spinning retries.
- **Escalation ladder:** L0 orchestrator (≤4 h pass) → L1 Owner digest
  (24 h critical-path / 72 h other; immediate ping if `needed_by` ≤48 h) →
  L2 backup signer (daily) → **L3 pre-committed default executes** (G5/G6/
  G9/G11/G12/G13 table) and the card holds only its own lane. L3 always
  exists — unacknowledged blockers never deadlock the fleet.
- **Race-critical override:** inside the final 24 h of a 72 h First Letters
  window (G10), escalation is hourly, and screening rolls on to the next
  candidate regardless.
- **Completion:** `kanban_complete` only (summary + metadata + artifacts +
  verified `created_cards`); downstream unblocks via `parents` promotion,
  never prose. Review-lane cards complete — never sticky-block — to release
  pre-created review children.

## 5. Risk register (top 5, with mitigations)

| # | Risk | Likelihood × impact | Mitigation (where encoded) |
|---|---|---|---|
| R1 | **Missed filing window on a C5-pass candidate** (Owner unreachable inside 72 h → out-filed by a rival; first-to-file is the whole game) | medium × high | Hourly escalation in final 24 h + backup signer (G3/G10, §4 §2.4); file-embargoed safe default (G9); fleet never idles on an unfiled kit; elapsed-hour downside is measured and reported (§2.4 special ladder) |
| R2 | **Green-light / spine-merge slip eats Phase 2** (gate 2027-03-31 cannot move, so every day of P−1/P0 slip compresses screening) | medium × high | G1 fail-closed with day-for-day shift made explicit; spine merge is a named P−1 critical-path deliverable with owner (macpro) and pytest-green exit criterion; pre-req stall >48 h auto-escalates (G13/comms §2.1); accepted risk stated in §2 |
| R3 | **Paid-work preemption starves overnight compute** (fleet rule: paid outranks prize) | high × medium | ~30% compute buffer inside every span, sized to observed occupancy; >50% overrun ⇒ re-estimate consumes buffer not deadline (G13); P0 slip past 2026-12-14 ⇒ cut villa-PR scope, never the filing date |
| R4 | **Credential/access loss** (S3 loses anonymity, HF weights gated, GitHub push denied → P0 or public-code release halts) | low-medium × high | G8 re-verification P0 day 1 with per-credential partial-hold table (only no-HF blocks P0 fully); 48 h SLA; kits can file embargoed/repo-push-deferred while GitHub/embargo lanes hold |
| R5 | **Skipped Progress month = unrecoverable revenue** (form owner sick/vacation in the first-10-days window; judges weight early filings) | medium × high | G4 ladder: daily pings day 3, backup signer day 5, triage after; kit always files on *existing* scope (content never waits for polish); filing invariant is declared revenue-critical in §2 so kits #2–#4 ship even if P2 slips |

Watchlist (monitored, not top-5): negative-first-Letters search (mitigated —
6-week negatives are themselves kit #3, P2b row); judge-weighting drift
(monthly early-filing cadence); embargo leak (code-enforced G7a/G9, human
bypass impossible).

---

*Consistency notes from synthesis:* (1) the schedule doc's P−1 row said
"15 pre-req items"; the approach doc holds **14** checkboxes — §1/§2 use 14
and enumerate them with gate IDs. (2) Approach's single
"monthly-form-owner" item and the register's G3 (owner **and** backup) are
unified here as G3. (3) All SLAs/dates cross-checked: G4 filing window
(first 10 days) ⊂ P1a/P1b/P2c exit criteria; G10/G9 72 h ≡ P2c row; G1 2026-
11-27 ≡ schedule's green-light assumption; G12 2027-03-31 ≡ P3 row; comms
§1.4 digest cadence ≡ schedule "Update cadence". No contradictions remain.
