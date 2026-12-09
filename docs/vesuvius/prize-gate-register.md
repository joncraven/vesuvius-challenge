# Vesuvius prize execution: human-intervention & decision-gate register

Drafted 23 November 2026 by @spark for task t_3c367968. Source of truth: the
8-phase calendar in `prize-execution-schedule.md` (t_97fafe75) and the
pre-req checklist in `prize-execution-approach.md` (t_eed605e8). Every gate
below is **explicit and actionable** — trigger condition, required human
role, turnaround SLA, and a concrete fallback. No "maybe human" entries:
anything an agent or a pre-committed default can close is listed in
§"Explicitly NOT gates" instead.

Roles: **Owner** = Jonathan (project owner; the ≤15-min/day loop and the only
person with Discord/GitHub/HF accounts and form-clicking authority).
**Backup signer** = a second adult designated by G3, needed only for form
clicks and release flags.

## Gate register

| ID | Gate | Type | Trigger condition | Human role | Turnaround SLA | Fallback if human unavailable |
|---|---|---|---|---|---|---|
| **G1** | Green-light on spend envelope (≤€100/mo electricity + idle-overnight compute + ≤15 min/day HITL) | one-time binary approval | Execution start; P−1 checklist opens 2026-11-24 | Owner | by **2026-11-27** (schedule's stated assumption) | **Default is NO** (fail-closed): all funded cards stay parked, calendar shifts day-for-day, 2027-03-31 gate does not move. If still unsigned 2026-12-08, orchestrator blocks the `vesuvius` lane for triage — no silent execution. |
| **G2** | Discord registration + rules/data-agreement read | one-time human action (accounts are personal) | Day 1 of P0 (2026-11-24); hard prerequisite for any Progress submission or public posting | Owner | **same day, ≤10 min; by 2026-11-25** | P0 compute continues (reproduction needs no Discord). Kit packaging holds. If not done by 2026-12-05 the December filing slips one cycle → orchestrator escalates as revenue-critical (daily pings until closed). |
| **G3** | Name monthly submission-form owner **and backup signer** | one-time decision (delegation) | P−1 checklist | Owner | by **2026-11-27** | Default: Owner is sole owner, **no backup**. Consequence is made explicit in G4/G9/G10: with no backup, their unavailability during a filing window has escalation only, never automation. |
| **G4** | Progress form click × 4 (Dec, Jan, Feb, Mar cycles) — recurring, ≤15 min each | recurring human action (external form; cannot be automated) | "Kit ready" notice from macpro/orchestrator, early in each month | Form owner (G3) | **within the first 10 days of the month**; ideally ≤48 h after kit-ready notice | No automation possible (human-owned form). Escalation ladder: daily reminder from day 3; a skipped month is unrecoverable revenue, so day-5 non-response escalates to the backup signer (G3), then to triage. Kit content never changes to make filing easier — it files on existing scope. |
| **G5** | Phase-0 volume selection | one-time pick with **pre-committed default** | P−1 checklist | Owner | by **2026-11-27** | **Auto-default: PHerc0826** (published end-to-end First Letters workflow = roadmap). Gate resolves by default at the SLA — it can never stall the critical path. |
| **G6** | local scratch-disk cap for the C1 chunk cache | one-time resource allocation with default | P−1 checklist | Owner | by **2026-11-27** | **Auto-default: ≤500 GB.** Cache eviction honors the cap either way; gate resolves by default at the SLA. |
| **G7** | Embargo-policy acknowledgement + CC-BY-NC 4.0 licensing sign-off (no discovery-derived reuse in other commercial products) | one-time legal/policy approval | P−1 checklist | Owner | by **2026-11-27** | **Fail-closed**: without sign-off nothing is ever published publicly; kits still file to judges under embargo (that path needs no publication). Commercial reuse stays prohibited by default forever. |
| **G8** | Credentials provisioning: GitHub identity able to push + PR `ScrollPrize/*`/`villa`; HuggingFace account for gated weights (ink_canonical_2um, reader-v2-class 9.6 µm, nnU-Net surfaces); confirm S3 anonymity under current network policy | one-time human action, agent-verified | Agents re-verify on P0 day 1; gate fires **only on failure** | Owner | **48 h** from failure notification | Partial holds, stated per credential: no GitHub → villa PRs and public code release block (Progress kits can still file with repo-push deferred); no HF account → P0 ink inference cannot run at all → P0 blocks and the calendar shifts day-for-day; S3 no longer anonymous → Owner provisions an AWS key, work holds meanwhile. |
| **G9** | C6 release-flag flip per candidate (un-embargo of the winning render) | recurring binary action per C5-pass candidate | C5 pass event (fail-closed validation green) | Owner or backup signer | **≤72 h** (co-located with the G10 filing window) | **Safe default: file embargoed, keep render unpublished.** First Letters scoring does not require publication; flag flips later at the human's leisure. There is never a bypass — code refuses to publish unflagged renders. |
| **G10** | First Letters $50k form click per candidate | recurring human action, race-critical | C5 pass event; schedule commits to filing **within 72 h** | Form owner (G3), backup signer if named | **≤72 h from C5 pass**, hourly escalation in the final 24 h | No automation (external form). Fallback: escalate Owner→backup→triage; if truly unreachable the candidate waits — accepted, quantified risk: first-to-file is the whole game, so every elapsed hour is measured downside, and the fleet starts the next candidate meanwhile (screening never idles on an unfiled kit). |
| **G11** | VC3D visual spot-check of ink renders | recurring human input, **async-approved (default-pass)** | (a) once at P0 exit — render vs published reference; (b) once per C5-pass candidate before G10 click | Owner | **48 h** from render-ready notice | **Default-pass:** after 48 h with no objection the render is treated as checked and filing proceeds (quantitative comparison is already the machine-side exit criterion; the spot-check only vetoes). Veto = human posts "reject" on the card; C5-pass re-runs before refiling. |
| **G12** | P3 gate review: keep both taps through 2027-06-25 **or** flip idle-only kill-switch | one-time binary decision (the gate the whole calendar ends at) | Tier-win tally vs top-5 threshold known by 2027-03-22; orchestrator memo ready | Owner | decision **committed by 2027-03-31** | **Default is the kill-switch: idle-only.** Grand-Prize staffing never happens without an explicit human YES, so silence = the conservative branch; no gate-day risk. |
| **G13** | Re-estimate / cut-scope arbitration on critical-path drift | conditional human input, pre-decided fallback rules | Pre-req stall >48 h; any card overrun >50% of estimate; P0 slipping past 2026-12-14 | Owner | **24 h** from escalation notice | **Pre-committed rules apply without waiting:** P0 slip past 2026-12-14 ⇒ cut P1b villa-PR scope (keep kit content that already exists), never move the December filing; >50% overrun ⇒ card re-estimates and consumes phase buffer, not deadline. The human gate exists only to overrule the rule within 24 h; absence ratifies it. |

## One-time vs recurring load on the human

- One-time gates G1, G3, G5, G6, G7 all cluster in the 2026-11-24 → 11-27
  window: ~45–60 min total, of which 5 have pre-committed defaults (G5, G6)
  or safe-fail closes (G1, G7), so silence never stalls the spine — it just
  picks the documented conservative branch.
- G2/G8 are one-time actions that fire from day 1 and hold only their narrow
  lane (documented per-credential holds above).
- Recurring: G4 = 4 form clicks (Dec–Mar, ≤15 min each), G9/G10 = one pair of
  actions per C5-pass candidate inside a 72 h window, G11 = async-approved
  spot-checks, G13 = only on escalation. Total recurring load stays inside
  the ≤15-min/day envelope the plan caps HITL at.

## Explicitly NOT gates (kept out so the register has zero ambiguity)

- **Experiment-log venue** (W&B vs repo-hosted): orchestrator decides and
  records in the Phase-0 card body (approach checklist assigns it).
- **villa upstream merge**: gated by external maintainers, not our human;
  we control only filing the PR (agent work), so it is a dependency, not a gate.
- **Train/predict region split** on fine-tunes: hard rule already gated in
  C2 code — no human decision exists to make.
- **Kit generation, receipt recording, status posting**: macpro/orchestrator
  outputs. Status posts are human-*consumed* but require no input to ship.
- **GPU booking / paid-work preemption**: fleet rule, not a decision
  ("paid work always outranks prize work" — no discretion involved).
- **Re-estimate computation itself**: orchestrator's job; only the *overrule*
  is human (G13).
- **Monthly post-filing status**: cadence communication, not an approval.

## Cross-check against the schedule

Every schedule row with a human in its Owner column maps to at least one
register gate, and every register gate maps back to a phase:
P−1 → G1,G2,G3,G5,G6,G7,G8 · P0 → G2,G8,G11(a) · P1a/P1b/P2b → G4 ·
P2c → G9,G10,G11(b) · P3 → G12 · buffer policy (all rows) → G13.
No human-owned obligation in the calendar is left without a trigger, SLA, and
fallback, and no gate above depends on a human being reachable — each has a
default or a quantified-risk hold, which is what keeps the 2027-03-31 gate
movable *only by decision*, never by silence.
