# Vesuvius prize execution: agent progress-reporting & blocker-escalation protocol

Drafted 23 November 2026 by @spark for task t_d9bd5176. Inputs: the cadence
commitments in `prize-execution-schedule.md` §"Update cadence" (t_97fafe75)
and the escalation/SLA/defaults machinery in `prize-gate-register.md`
(t_3c367968). This protocol must not contradict either; where it names an
SLA or a fallback, the gate register is authoritative.

Design rule (same as the gate register): **every message has a sender, a
channel, a recipient, a deadline, and a documented consequence if it is
never read.** Nothing in this protocol requires a human to be reachable;
silence always resolves to a pre-committed branch, never to a stall.

## 0. Channels

The kanban board is the single transport. There is exactly one primary
channel and one digest channel:

- **Card thread** (`kanban_comment` on the task's own card) — all machine
  messages: status, blocks, completions. This is where a message must exist
  to count as sent.
- **Owner digest** — the orchestrator's roll-up to Jonathan. Agents never
  message the Owner directly; the orchestrator aggregates card-thread
  messages into the cadences in §1.4. The Owner's only inbound surface is
  the digest plus the board UI; the Owner's only outbound actions are board
  comments (`ACK`, `reject <id>`, unblock) and the form clicks in the gate
  register.

Message IDs are globally unique and minted by the sender:
`<task_id>.<type>.<yyyymmddThhmmz>` (UTC), e.g.
`t_dea635fe.status.20261201T0930z`. Quote the ID in any reply or escalation.

## 1. Progress reporting

### 1.1 Who reports, and where

Every in-flight card's assigned agent reports on **its own card thread**.
The orchestrator additionally reports lane-level status on the root/phase
card it owns. A worker never edits another agent's card.

### 1.2 Cadence (triggers, not a polling schedule)

A `status` message is required when **any** of the following fires:

| Trigger | Deadline to post |
|---|---|
| Card claimed and work started | ≤5 min after claim ("started" status) |
| Milestone reached (a sub-deliverable exists, a test suite goes green, a run completes) | immediately, before starting the next step |
| Work in flight >4 h continuously with no milestone | every 4 h (`kanban_heartbeat` note + status message) |
| Card running >24 h total (any pattern, milestones or not) | daily at card-local 09:00 UTC minimum |
| Phase-level: after each monthly Progress filing, and immediately on any gate event (C5 pass, pre-req stall >48 h, P3 review) | orchestrator posts the one-screen status per the schedule doc |

If none of these fire (card finished in 40 minutes), no standalone status
is required — the completion message (§3) carries the record.

### 1.3 Status message format

One `kanban_comment` whose body starts with a fenced `json` block in the
schema of §4 (`type: "status"`), followed by at most 5 lines of prose.
The whole comment must fit on one screen. `progress_pct` is percent of the
card's *acceptance criteria verifiably met* — not effort spent; "lots of
compute, nothing verifiable" is 0%.

### 1.4 Human-facing cadence (unchanged from the schedule)

The Owner sees: a **one-screen status digest** from the orchestrator monthly
right after each Progress filing, plus an immediate digest row on any gate
event or any escalation (§2) that names the Owner. Individual card statuses
are board-internal — visible if the Owner looks, never pinged. This keeps
the ≤15-min/day envelope: the Owner reads digests, not streams.

## 2. Blocker escalation

### 2.1 Threshold — when work becomes a blocker

Work is a blocker (not a status update) when **any** of:

- the agent cannot proceed for >30 min wall time on an issue outside its
  control (missing credential, human decision, failed dependency, paywall,
  destructive-merge risk, flaky infra after 2 retries);
- a dependency card the schedule marks **critical path** is not done by its
  scheduled start minus 24 h;
- a card overruns its estimate by >50% (this triggers the G13 re-estimate
  path specifically);
- a pre-req / gate checklist item is still open at its register SLA.

At threshold, the agent must, in this order: (1) post a `block` message
(§2.2), (2) call `kanban_block` with the matching `kind`
(`dependency` | `needs_input` | `capability` | `transient`), (3) stop work
on the card. It must not spin re-trying past the threshold.

### 2.2 Block message format

A `kanban_comment` with the §4 schema (`type: "block"`) **before** the
`kanban_block` call, so the machine-readable record and the required
`kind`/reason are both present. The `block` message names: what is needed,
who can unblock it (`who`), the needed-by deadline (`needed_by`), and the
default that applies if nobody answers (`default_on_silence` — copy from
the gate register when a gate applies; state your proposed conservative
default when none does).

### 2.3 Escalation ladder, notification, SLA

Recipients in order. "Acknowledged" means: an `ACK <msg_id>` (or
`reject <msg_id>`) comment by that role on the blocked card, or a board
action that resolves it (unblock, gate closure).

| Level | Notified | How | Ack SLA | On no ack |
|---|---|---|---|---|
| L0 | Orchestrator | block message on card (automatic: the card is `blocked`, orchestrator polls the board) | within its next board pass, ≤4 h | orchestrator files/links the dependency and re-checks at next pass |
| L1 | Owner | next Owner digest **and**, if `needed_by` is on the critical path or within 48 h, an immediate digest ping naming the Owner | per the gate register row if a gate applies; otherwise **24 h** for critical path, **72 h** otherwise | auto-escalate to L2 |
| L2 | Backup signer (G3), if named, else Owner via escalation-only channel (daily board comment + digest re-ping) | daily, same as G4 ladder | **24 h** | L3 |
| L3 | Auto-resolution | the pre-committed default or fail-closed hold in the gate register executes; card stays `blocked` for triage; the outcome ("resolved by default X") is posted as an `ack`-style comment so the record is closed | — | — |

Key property (inherited from the gate register): **L3 always exists.** An
unacknowledged blocker never deadlocks the fleet — it either resolves by its
documented default (G5 PHerc0826, G6 ≤500 GB, G9 file-embargoed, G11
default-pass, G12 kill-switch, G13 rules-on-silence) or holds exactly its
own lane (fail-closed) while the fleet continues. Escalation measures
downside; it never manufactures attention.

### 2.4 Special-case ladders

- **G10 (First Letters filing, race-critical):** hourly escalation in the
  final 24 h of the 72 h window (overrides the daily default above); on
  silence the candidate waits and the fleet starts the next candidate — the
  screening loop never idles on an unfiled kit.
- **G13 (>50% overrun / pre-req stall >48 h):** the block message carries
  the orchestrator's re-estimate and the rule that applies; the human SLA
  is 24 h *to overrule*, and absence ratifies the rule.
- **`transient` blocks** (flaky failure): auto-unblock retry once after
  ≤1 h without human contact; a second block for the same reason escalates
  as `capability` (per the unblock-loop rule).

## 3. Completion signal (how downstream unblocks)

### 3.1 The one and only completion action

`kanban_complete` with a `summary` (1–3 sentences of what a downstream
reader needs) and `metadata` (machine facts: commit, changed_files,
absolute deliverable paths, verification results). This is the *only*
mechanism that moves a card to `done`; a comment saying "finished" is not a
completion and a card left `running` with no heartbeat stalls per the
dispatcher's stale timeout.

### 3.2 How the unblock actually happens

Task-graph dependency gating, not prose: every downstream card that consumes
this output must list this card in its `parents`. When this card reaches
`done`, the board promotes each child `todo → ready` and the dispatcher
assigns it. Therefore a completion message must:

1. enumerate every created card in `created_cards` (verified ids — never a
   remembered or invented id);
2. put every deliverable a human wants in `artifacts` (absolute paths) so
   it lands with the notification;
3. put everything a *machine* downstream needs in `metadata` (commit sha,
   branch, file paths, exit codes) — the child worker's context includes
   the parent summary + metadata verbatim, so the handoff is complete
   without opening chat.

If a new need is discovered mid-work that no existing child covers, create
it (`kanban_create` with `parents=[this card]`, correct assignee) **before**
completing, so promotion picks it up in the same pass.

### 3.3 Review lanes

If the card's graph has a pre-created review/QA child, completion releases
it — do not also `kanban_request_review` on the same card, and never
sticky-block a parent for "review-required" (that strands the child).

## 4. Minimal message schema

JSON object in the first fenced block of the comment. Required keys per
type (`*` = required; `—` = must be absent or null):

| key | type | status | block | done | notes |
|---|---|---|---|---|---|
| `v` | int | * 1 | * 1 | * 1 | schema version |
| `type` | "status"\|"block"\|"done" | * | * | * | |
| `msg_id` | str | * | * | * | per §0 mint rule |
| `task_id` | str | * | * | * | the card it is posted on |
| `ts` | ISO-8601 UTC | * | * | * | |
| `agent` | profile name | * | * | * | sender |
| `phase` | "P−1".."P3" | — | — | — | optional phase tag from the schedule |
| `state` | str | * | — | — | `started`/`working`/`milestone`/`waiting` |
| `milestone` | str | — | — | — | present only when state=milestone |
| `progress_pct` | 0–100 | * | — | — | % acceptance criteria verifiably met |
| `evidence` | [str] | — | — | — | commit shas, test results, absolute file paths |
| `next_check_at` | ISO time | * | * | — | when sender expects next update / retry |
| `blocker` | str | — | * | — | one sentence: what cannot proceed |
| `kind` | dependency\|needs_input\|capability\|transient | — | * | — | matches `kanban_block` kind |
| `who` | owner\|orchestrator\|<profile> | — | * | — | who can unblock |
| `needed_by` | ISO time | — | * | — | deadline that triggers the next ladder level |
| `default_on_silence` | str | — | * | — | gate-register row or stated conservative default |
| `result` | str | — | — | * | what is now true (human-readable) |
| `artifacts` | [abs paths] | — | — | * | may be `[]` |
| `children_unblocked` | [task ids] | — | — | * | may be `[]` |

Anything not in the table is prose below the block, never a new key.
`kanban_block`, `kanban_complete`, and `kanban_heartbeat` carry the same
information structurally; the JSON block exists so escalators and the
orchestrator can parse history mechanically.

## 5. Concrete examples (one per case)

### 5.1 Status (worker, milestone) — `kanban_comment` on t_dea635fe

````text
```json
{"v":1,"type":"status","msg_id":"t_dea635fe.status.20261201T0930z",
 "task_id":"t_dea635fe","ts":"2026-12-01T09:30:00Z","agent":"macpro",
 "phase":"P0","state":"milestone","milestone":"PHerc0826 flattened tifxyz complete",
 "progress_pct":60,
 "evidence":["commit 3f9a1c2: tifxyz 4,112 tiles, QA lint 0 errors","pytest vesuvius: 118 passed"],
 "next_check_at":"2026-12-01T13:30:00Z"}
```
Ink render (the last P0 sub-deliverable) is queued on the GX10 overnight
slot; if it misses tonight I repost status rather than silently extend.
````

### 5.2 Block (gate event, Owner-facing) — `kanban_comment` on the C5-pass card, immediately before `kanban_block(kind="needs_input")`

````text
```json
{"v":1,"type":"block","msg_id":"t_a1b2c3d4.block.20270118T2210z",
 "task_id":"t_a1b2c3d4","ts":"2027-01-18T22:10:00Z","agent":"macpro",
 "phase":"P2c","blocker":"C5 pass on candidate PHerc0826 frag 47 — need G9 release-flag flip + G10 First Letters form click inside the 72h first-to-file window",
 "kind":"needs_input","who":"owner","needed_by":"2027-01-21T22:00:00Z",
 "default_on_silence":"G9: file embargoed, render stays unpublished; screening proceeds on next candidate (fleet does not idle)",
 "next_check_at":"2027-01-19T22:10:00Z"}
```
L0 opened; escalates hourly in the final 24 h of the window per §2.4.
ACK by commenting `ACK t_a1b2c3d4.block.20270118T2210z` after the clicks.
````

### 5.3 Done (completion, unblocks children) — `kanban_complete` call itself

````text
```json
{"v":1,"type":"done","msg_id":"t_dea635fe.done.20261204T1605z",
 "task_id":"t_dea635fe","ts":"2026-12-04T16:05:00Z","agent":"spark",
 "phase":"P0","result":"PHerc0826 reproduced end-to-end (flattened tifxyz + ink render) from S3 range reads only; published workflow numbers matched within tolerance",
 "artifacts":["/path/to/vesuvius-challenge/docs/vesuvius/p0-repro-report.md"],
 "children_unblocked":["t_97fafe75","t_eed605e8"]}
```
Same payload in kanban_complete(metadata=...); summary: "P0 exit met —
repro verified with zero local source volumes; P0 report on main at commit
c0ffee1. P1 cards now promote automatically."
````

## 6. Implementability checklist (acceptance self-check)

- Any agent on the board can execute every step with only `kanban_comment`,
  `kanban_block`, `kanban_heartbeat`, `kanban_complete`, `kanban_create` —
  no external chat, no credentials beyond board access.
- Trigger-based cadence (§1.2) leaves no "is it time to report?" ambiguity:
  4-hour in-flight rule, 24-hour floor, milestone-immediate, plus the
  orchestrator's monthly/gate-event digest commitments copied verbatim from
  the schedule doc.
- Escalation has explicit thresholds (>30 min stuck, >50% overrun, SLA
  breach), explicit recipients, explicit ack definition, numeric SLAs
  (4 h / 24 h / 72 h / hourly-in-final-24-h), and a terminal L3 default
  every time — matching the gate register's "silence never stalls" rule.
- Completion is the board's own parent→child promotion mechanism, with the
  handoff payload standardized so the child worker needs no sibling context.
- One concrete example per case (§5.1 status, §5.2 block, §5.3 done), each
  valid against the §4 table.
