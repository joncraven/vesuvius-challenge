# Vesuvius Challenge: current state, how to contribute, and whether the prize model helps recovery

Research snapshot dated 23 August 2026, **updated 10 November 2026** with the October/November payout news. All linked sources were re-accessed 10 November 2026 (prizes and winners pages). Facts below are taken from official Vesuvius Challenge pages and the 2026 preprint, not from memory. Open Problems was last updated 10 July 2026.[3]

**What changed on 10 November 2026 (the recent payout).** Two First Letters prizes paid in October 2026 — $50,000 on PHerc. 306B (Liam Warner and Nicola Bodill, likely reading «τὸ δι᾽ αὑτὸ αἱρετόν», "that which is in itself desirable") and $50,000 on PHerc. 343 (Erwin Nieuwlaar, «πᾶν τὸ γινόμε[νον», "everything that happens/is generated"). Both went to individuals or two-person teams, on the first genuine attempts of the current First Letters campaign. The winners-page total rose from $1,837,000 to **$2,008,500** awarded since 2023. The September 2026 Progress Prizes paid $40,500 (led by a $20,000 award to Samir Lerognon for automated fiber extraction integrated with VC3D and the spiral fitter), and the August round paid $31,000 (led by William Stevens' patch-based unwrapping, ~365 cm² on PHerc. 1667). Consequences for the prize menu: the First Letters pool has shrunk from "up to $500,000 / max 10 scrolls" to **max 8 more scrolls, up to $400,000**, over a re-published eligible set of 20 volumes (it now excludes 306B and 343 and includes several never-read scrolls); the advertised open pool is still $2,140,000; the Progress Prize next deadline is now 30 November 2026.[1][6] Details in §5 and §6, Path B.

## 1. What it is now

Vesuvius Challenge is a machine-learning, computer-vision, and geometry competition to read the Herculaneum papyri — carbonized in the 79 AD eruption of Vesuvius, excavated from the 1750s, and still sealed where physical opening would destroy them.[4] The method is non-invasive: synchrotron X-ray micro-CT, virtual unwrapping of the wound sheet, then ink recovery on the flattened surface.[3][4]

The project has awarded $2,008,500 since 2023 (up from $1,837,000 at the August snapshot — the October 2026 First Letters payouts and the August/September Progress rounds account for the change).[4][6] Two public breakthroughs are now on the record:

- 2023: first passages of Greek from inside a closed scroll (PHerc. Paris 4 / Scroll 1).[4]
- 25 June 2026: PHerc. 1667 (Scroll 4) became the first Herculaneum papyrus virtually unwrapped and read from beginning to end without physical opening — about 1.4 metres of papyrus and around twenty-two columns of Greek, a fragmentary Stoic ethical treatise naming Aristocreon.[20][7]

The same 2026 announcement reports two companion results: in PHerc. Paris 4 a higher-resolution protocol makes ink directly visible in the 3D volume (matching the 2023 Grand Prize reading one-to-one), and in PHerc. 139 the title and author are recovered as Philodemus, *On Gods*, Book 8.[20][7] The FAQ also lists PHerc. 172 as Philodemus, *On Vices*, Book 1 — the first title found.[4]

The remaining goal is no longer “can a sealed scroll be read?” It is making the same process automatic, reliable, and cheap enough for the whole collection (on the order of a few hundred extant rolls, mostly in Naples).[3][5] The live prize deadline for the 2027 Grand Prize, First Letters, and PHerc. Paris 4’s Title is 25 June 2027, 11:59pm Pacific.[1][4]

## 2. Methodology (the pipeline)

Reading is a three-stage chain.[3]

### 2.1 Scanning

Scrolls are imaged with synchrotron X-ray micro-CT. Carbon ink on carbonized papyrus has almost no attenuation contrast, so the useful signal is texture, morphology, and phase contrast (refractive-index fringes). Recent full-scroll work at ESRF BM18 uses a practical regime around 2.4 µm isotropic voxels, 22 cm propagation distance, and about 78 keV average incident energy; an earlier “good enough” recipe was about 9 µm voxels, 1.2 m propagation, and about 110 keV.[3] The 2026 complete reading used high-resolution phase-contrast µCT on BM18, in collaboration with the National Library of Naples “Vittorio Emanuele III”.[20][7]

Scan quality is local. Densely packed carbonized fibers scatter the beam into a haze (“compressed regions”) that can make adjacent sheets unresolvable. Halving voxel size cubes the voxel count three times over (8 µm → 2 µm is roughly 64× the data). Full-scroll sub-micron imaging is not yet a production workflow.[3]

### 2.2 Unwrapping

The scan is a voxel grid, not a sheet. Surface localization (typically a 3D U-Net / nnU-Net recto predictor) marks the written face; meshing then has to turn that noisy volume into a connected surface that does not jump windings.[3] The production tool is VC3D (Volume Cartographer), using a custom `tifxyz` quad-mesh format. Tracing is still semi-automated: GrowPatch, Copy Out/In, lasagna optimization, a neural copy-displacement tracer, and a global spiral fitter, all inspected and corrected in VC3D.[3]

A dedicated Kaggle contest, “Vesuvius Challenge – Surface Detection,” ran with a $200,000 prize pool (November 2025 / winners listed March 2026). Scoring was topology-aware. Winning recipes converged on long-trained, ensembled nnU-Net.[3][6]

### 2.3 Ink recovery

On some scrolls ink is a cracked surface texture or metal-rich bright spots; those cues do not generalize. The current 2.4 µm checkpoint is `ink_canonical_2um`. 1.1 µm data can be cleaner, but scanning a whole scroll at that resolution is impractical.[3] Where the signal is strong (PHerc. Paris 4), direct 3D ink segmentation is now possible.[3][20] Fragment photographs give 2D labels that do not locate ink in depth, so models often take a surface-conditioned 3D crop and emit a 2D map.[3]

Data are cloud-hosted as OME-Zarr on `s3://vesuvius-challenge-open-data/` (AWS Open Data), plus Hugging Face datasets and checkpoints. License is CC-BY-NC 4.0 unless a specific asset says otherwise. Legacy Scrolls 1–4 / Fragments 1–6 (DLS, pre-2025) are the EduceLab-Scrolls set and must be cited as such.[22][3]

## 3. Funding and organization

Scroll Prize, Inc. is a 501(c)(3) formed solely to solve the Herculaneum papyri. The FAQ says it is funded by the sponsors listed on the homepage plus volunteer time, and invites larger gifts for operations or prize increases.[4] The archived Master Plan (25 July 2025) is more specific and is kept as historical reference:[5]

- Stage 2 (scale unwrapping + generalize ink) estimated $5–6M, “partially funded,” including a $2,084,000 donation from the Musk Foundation.
- Stage 3 (systematize scanning and reading of the remaining ~300 scrolls) estimated $4–8M if an efficient accelerator protocol holds, otherwise $15M+ depending on beam time.
- Stage 4 is political: inspire excavation of the rest of the Villa dei Papiri.

No later public replacement budget was found on the live prize, FAQ, or jobs pages. Treat the dollar figures above as the July 2025 plan, not a 2026 audited statement.

The Challenge both runs an open contest and employs a team that works the same problems. The current team is not eligible for prizes. Everything it ships is open source. Its stated jobs are scanning and data release, unglamorous labeling and review, infrastructure, and prize adjudication. The FAQ says the 2026 milestones, including the first complete reading, were almost entirely team-driven, built on methods contestants pioneered, and that many staff first arrived as contestants and were hired.[4] As of this snapshot the jobs page lists no open roles; the stated path in is to contribute, win a prize, and join Discord.[21] The firstscroll writeup repeats that most of the research team that read PHerc. 1667 were former contestants.[20]

## 4. Bottlenecks

Open Problems (10 July 2026) states the pipeline works, but a person still has to check almost every stage, and failures cluster:[3]

| Bottleneck | Meaning | What would help |
|---|---|---|
| Compressed / highly curved regions | Layers lose separability in the scan itself | Scan-quality metrics; scroll-specific acquisition |
| No built-in connectivity | CT gives voxels, not sheets | Geometry priors, fiber tracing, topology-aware tools |
| Approximate surface labels | Human meshes are not voxel-exact | Label snapping, active learning, self-supervision |
| Sheet switches | A mesh jumps to a neighboring wrap | Continuity constraints; conservative failure detection |
| Ink depth ambiguity | Fragment photos are 2D | Direct 3D ink segmentation where the signal exists |
| Cross-scroll generalization | A model that reads one scroll can fail on the next | Multi-scroll training, better labels, diagnostics |
| Data scale | Full volumes are too large for laptop workflows | Streaming OME-Zarr pipelines; cheaper compute |

The project’s own diagnostic is important: when ink does not appear, it is often unknown whether the scan, the surface, the labels, the architecture, the ink chemistry, or all of the above is the limiter. That has to be assessed scroll by scroll.[3] The archived Master Plan (July 2025) put a cash number on the unwrapping bottleneck: full manual/semi-auto tracing of a 10–20 cm wide, up to 15 m long scroll could cost $1–5 million, and 300 scrolls at that rate is impractical; the hoped-for target is $5,000 or below per scroll, possibly full automation.[5] That estimate predates the June 2026 complete reading and should be read as the 2025 cost picture, not a post-1667 accounting.

Neural tracers (extrapolation mode and mesh autoregression) are documented as on hold: inference is slow at 2.4 µm, and multi-step rollouts drift.[3]

## 5. Open prizes (as of this snapshot)

The prizes page advertises an open pool of $2,140,000.[1] That arithmetic matches the four live lines below ($1,000,000 + $500,000 + $50,000 + $590,000).

### 2027 Grand Prize — $1,000,000

$800,000 to the first team or individual to fully unroll and make readable one eligible CT volume; $100,000 second; $50,000 third; $50,000 fourth. Thirteen eligible scroll volumes. Deadline 25 June 2027, 11:59pm Pacific.[1]

Hard bars include: 100% of the papyrus recto unrolled (disconnected outer patches under 10% of surface may be skipped); columns of text visible everywhere; at least 70% of each counted column’s preserved characters legible letter-by-letter without papyrological interpolation; no train/predict overlap; pipeline integrated into VC3D; fully reproducible; code open-sourced under a permissive license on GitHub to *accept* the prize (it may be closed at submit time); ML datasets CC-BY-NC 4.0; experiment tracking public; unrolling automated with at most 8 documented hours of human annotation; Discord registration at submit time; do not publish the discovery until the official announcement.[1] Ties are broken first by submission time among concurrently evaluated qualifying entries, then by counted legible lines.[1] Review is a Technical Team (reproduce, optionally transfer to other scrolls) plus an independent Papyrology Team.[1]

### First Letters — up to $400,000 remaining (updated 10 Nov 2026)

$50,000 per eligible Grand Prize volume, for the first team to uncover 10 letters inside a single 4 cm² area, methods and results open-sourced after winning. **The pool has just been drawn down:** as of 10 November 2026 it is awarded for a maximum of 8 more scrolls (was 10), up to $400,000 in total (was $500,000). The eligible set is now 20 volumes and explicitly excludes scrolls where letters have now been found. Same deadline. Same embargo and no-memorization rules. Window sizes larger than 0.5×0.5 mm for ML images are strongly discouraged.[1]

**October 2026 payouts (the recent news).** Both early First Letters slots were taken during the current campaign: PHerc. 306B — $50,000 to Liam Warner (@Prodigle) and Nicola Bodill (@polytrope), who found writing likely reading «τὸ δι᾽ αὑτὸ αἱρετόν», "that which is in itself desirable"; and PHerc. 343 — $50,000 to Erwin Nieuwlaar, who found «πᾶν τὸ γινόμε[νον», "everything that happens", deep inside the scroll.[6] Operationally the most important fact in this report: both winners were individuals or two-person teams working the official First Letters workflow (pick volume → grow a recto in VC3D → render → run or fine-tune `reader-v2`-class ink models → iterate), not labs. The 20-volume eligible set is therefore the live target list, and the remaining 8 slots are a decaying asset — each is worth $50,000 until somebody else finds 10 letters first.

### PHerc. Paris 4’s Title — $50,000

First team to produce a papyrologist-readable image of Scroll 1’s title, from any of its published scans including the 2.4 µm volumes. Same deadline. The expected title region has shown no detectable ink so far; top rows are physically missing. Submissions stay open until the prize is won — a later confirmation that an earlier method was right still pays.[1]

### Progress Prizes — $590,000 / year

$20,000 guaranteed every month to the single best open-source submission, plus discretionary $20,000 / $10,000 / $5,000 / $2,500 / $1,000 / $500 / $250 awards. Favored: released early, actually used, quantitative or qualitative gains on real data, bugfixes in tools people run, documented, using community formats (OME-Zarr, tifxyz). Next deadline stated on the prizes page (10 Nov 2026): 11:59pm Pacific, 30 November 2026. Wishlist: GitHub issues labeled `help wanted` and `good first issue`.[1][2] Recent rounds show the bar and the pace: September 2026 paid $40,500 across ~28 winners ($20,000 to automated fiber extraction with VC3D/spiral-fitter integration; $5,000 each to the ScrollFiesta pipeline and the `reader-v2` ink model distilled onto native 9.6 µm volumes; then a long tail down to $250 for merged `villa` PRs, Windows support fixes, a data-leakage fix, and single-pass Hecate inference). August 2026 paid $31,000 (led by patch-based unwrapping that produced ~365 cm² of flattened coverage on PHerc. 1667). The tail matters: $250–$2,500 awards routinely go to small, well-documented merged PRs in the official tooling.[6]

### Already paid (selected)

Winners page total is $2,008,500.[6] Recent lines include the two October 2026 First Letters wins ($50,000 PHerc. 306B; $50,000 PHerc. 343 — see §5), September 2026 Progress Prizes ($40,500, led by automated fiber extraction), August 2026 Progress Prizes ($31,000, led by patch-based unwrapping), July 2026 Progress Prizes ($33,500, led by ScrollFiesta); a $200,000 Kaggle Surface Detection split (1st $60,000); a $60,000 First Title Prize (May 2025, Marcel Roth and Micha Nowak); and the December 2024 First Automated Segmentation split ($30,000 + $30,000).[6] Get Started notes that the awarded pool has gone mostly to individuals and small teams, many of whom first met on Discord, and that the first word ever read from inside a sealed scroll (ΠΟΡΦΥΡΑϹ, “purple”) was found by a student who had joined only months earlier.[2] The October 2026 First Letters wins continue that pattern at $50,000 scale.[6]

Eligibility: anyone the organizers can legally pay (no US sanctions). Prize money is generally taxable. Team prize splits are the team leader’s problem. Scroll Prize, Inc. awards at its sole discretion and may change terms to match the spirit of the prize. Winner must supply payment information within 30 days of announcement.[1][4]

Publication constraint that sits beside the prizes: the Data Agreement allows papers, but “You won’t publish any revelation of hidden text (or associated code) without the written approval of Vesuvius Challenge,” and datasets must be cited.[4][22]

## 6. How a contributor can actually help

Official onboarding is Discord plus the Get Started toy (label ink, trace one sheet).[2] Six technical callouts in Open Problems, plus the prize menu, collapse into these actionable paths.

### Path A — Monthly Progress Prize (lowest friction, paid)

**What.** Ship an open-source tool, dataset, bugfix, or evaluation that makes an Open Problem easier. July 2026 winners included an automatic mesher, tifxyz QA, consumer-GPU spiral fitting, ink-validation harnesses, and Zarr read fixes — not new letters.[6]

**Requirements.** GitHub account; work on real Vesuvius data; accept community formats; documentation and a demo; monthly form submit by 11:59pm Pacific. Favored if released *early* in the month and used by others.[1] Hardware: a 12 GB consumer GPU is now enough for some official spiral-fitting work (a July 2026 prize made that true); full-volume work still wants cloud streaming, not a laptop download.[3][6]

**Start.** `https://github.com/ScrollPrize/villa/issues?q=is%3Aissue%20state%3Aopen%20label%3A%22good%20first%20issue%22` and the VC3D / spiral / ink tutorials.[1][3]

### Path B — First Letters on an unread eligible scroll (ML / CV)

**What.** $50,000 for 10 legible letters in 4 cm² on a Grand Prize–eligible volume that has not yet paid this prize (8 slots / $400,000 remain as of 10 Nov 2026 — the October wins on PHerc. 306B and 343 show small teams and individuals taking these slots in near-real time). Official suggested path: pick a volume → grow a recto segment in VC3D → render → run or fine-tune ink detection → iterate. Visible ink with no model also counts.[1]

**Requirements.** Discord registration at submit time; tifxyz mesh with isometric flattening; programmatic images (no painted letters); scale bar; no train/predict overlap; held-out validation; false-positive writeup; embargo until award. A GPU and the ink tutorial are enough to start; a scroll-specific model may be required because existing models may not transfer.[1][2]

### Path C — Geometry / C++ unwrapping (highest leverage on cost)

**What.** Automatic topology repair: catch holes, mergers, and sheet switches so a human is not inspecting every patch. Open Problems calls this one of the highest-leverage contributions. ScrollFiesta is the current community example (villa-compatible, zarr in / tifxyz out, spiral constraints).[3][6]

**Requirements.** Geometry processing, optimization, or C++; fluency with tifxyz / QuadSurface; ability to show fibers continuous on the flattened page and no wrap-crossing in cross-section.[1][3] Grand Prize integration requirement is VC3D, so a parallel mesher should emit tifxyz the official app can load.[1]

### Path D — Surface labels and topology-aware 3D models

**What.** Better-localized recto labels, or models that keep sheet topology in packed, curved, or damaged regions. Distance-transform representations (not just binary masks) are explicitly invited. A smaller set of precise hard-region labels may beat a large set of easy ones.[3]

**Requirements.** 3D annotation or 3D segmentation experience; public dataset release (prize rules require CC-BY-NC 4.0 for ML training sets if you are chasing a milestone prize).[1][3]

### Path E — 3D ink segmentation and self-supervised CT representations

**What.** Voxel-level ink where the signal exists; DINO-style embeddings (`dinovol`) to mint labels where it does not; diagnostics that separate “no ink” from “not recovered yet.”[3]

**Requirements.** 3D deep learning (U-Nets, self-supervision); ability to train against streaming OME-Zarr rather than local terabyte copies.[3]

### Path F — Grand Prize team (segmentation + ink)

**What.** $800,000 first place for a whole eligible volume: 100% unroll, 70% letter-level legibility, ≤8 hours of documented human input, VC3D-integrated, reproducible Docker.[1]

**Requirements.** A team (the organizers say the two stages need different skills), months of compute, Discord registration, willingness to open-source to be paid, and acceptance of the text embargo.[1] This is not a first project.

### Path G — Classics / papyrology adjacent

There is no public “transcribe for cash” prize. Recovered text is already routed to an independent Papyrology Team for prize review, and scholarly editions are a separate publication track (see the 2026 preprint author list).[1][7] A classicist who wants to help should start on Discord and treat Loeb / Dan David–style funding (companion report) as the academic-side purse, not the Challenge purse.

### Path H — Employment

No open roles on the jobs page. The documented hiring channel is: contribute, preferably win, then write `team@` with a CV. Unsolicited “I could help” notes are invited even when they are not hiring.[21][4]

## 7. Does the prize competition align with recovery, or get in the way?

**Net: it is aligned as a talent-and-method funnel, and only weakly aligned as the engine that actually finishes scrolls.** The 2026 complete reading is the evidence.

### Where the prize design helps recovery

Open-source-to-be-paid is the load-bearing rule. Milestone winners must put code on GitHub under a permissive license; Progress Prizes exist only for work the rest of the community can use; ML datasets used for a winning model must be public CC-BY-NC 4.0.[1] That is the opposite of a closed Kaggle bake-off.

Monthly Progress Prizes, with $20,000 guaranteed and a published bias toward early release and actual use, pay for plumbing (Zarr readers, tifxyz doctors, 12 GB GPU spiral fits) that never produces a headline letter but is exactly what collection-scale reading needs.[1][6]

The in-house team is barred from prizes and required to publish, which converts “we have staff” from a conflict into a baseline-raiser.[4] Hiring winners is how the team that read PHerc. 1667 was built.[20][4] The FAQ is explicit that 2026 milestones were almost entirely team-driven on contestant methods — i.e. the contest is allowed to lose the last mile to staff, which is the right allocation if staff do the unglamorous correction and scanning that contestants will not take.[4]

Review is split: technical reproduction plus independent papyrologists, held-out checks, and a hard ban on train/predict overlap and large ML windows. That is designed against the failure mode that would most damage the field (announcing letters that are model hallucinations).[1]

First Letters on *unread* eligible volumes is a direct attack on the generalization bottleneck, not another prize on the two already-readable scrolls.[1] The Title prize stays open until it is truly won, which rewards being right over being first-and-wrong.[1]

Newcomers have already won historically important results (first word; most of the $1.8M to small teams).[2] International eligibility is broad.[4]

### Where the prize design fights recovery

**Embargo vs scholarship.** Hidden text and associated code cannot be published without written approval; prize discoveries must stay private until the official announcement.[1][4] That protects a coordinated reveal, and it also delays the only thing that matters historically — other papyrologists reading the Greek. For a project whose Stage 4 goal is to catalyze excavation by showing new books, delayed text is a self-inflicted tax.[5]

**First-to-file Grand Prize.** Among concurrent qualifying submissions, first submitted wins, independent of how long verification takes.[1] That is a race. Races hoard tricks until submit time. Progress Prizes try to cancel that incentive; the $800,000 line reintroduces it for the one artifact (a whole-scroll pipeline) that most needs to be shared early.

**Closed at submit, open at cash.** Code need not be open until the prize is accepted.[1] A near-miss team can sit on a method. The organizers can refuse to pay unless it is opened, but they cannot force a non-winner to publish.

**Wrong objective if the real problem is cost and generality.** The Grand Prize pays for one eligible volume at 100% unroll / 70% letter-legibility with eight hours of human help still allowed.[1] The 2025 Master Plan said the collection is lost if unwrapping stays at $1–5M per scroll.[5] A heroic semi-manual 1667-style campaign on a second easy scroll could take first place without driving cost to $5,000 or proving the method on compressed, metal-poor, or chemically different rolls — which is where the Open Problems table says the work actually is.[3] First Letters and Progress Prizes partially correct this; they are smaller.

**Scan physics is not a contestant problem.** Compressed-region haze is an acquisition effect. Contestants cannot buy BM18 time. If the limiter on a given scroll is the scan, prize effort spent on models is wasted, and the project admits it often cannot tell which limiter it is fighting.[3]

**Compute and data scale select for labs, then the narrative celebrates students.** Terabyte OME-Zarr volumes, 3D U-Nets, and W&B-tracked training are the Grand Prize bar.[1][3] That is compatible with a well-equipped amateur; it is not the 2023 “student on a laptop finds purple” story at collection scale.

**Team capacity is spent judging.** Monthly prize review is described as substantial work requiring deep technical background.[4] Every Progress Prize cycle is recovery time not spent tracing.

**Discretion.** “If no team meets the criteria… we reserve the right to award the prizes to the teams that came closest… entirely at our discretion,” plus the right to modify terms at any time.[1] That keeps the spirit flexible; it also makes the Grand Prize a judged grant wearing a prize costume.

### Verdict

Use the Challenge if the goal is to (a) get paid to open-source geometry or ink tools, (b) attempt First Letters on a still-dark volume, or (c) join the hiring pipeline. Do not treat the $800,000 Grand Prize as a measure of whether the library will be read. The June 2026 end-to-end reading was a staff result on community methods, which is the healthiest possible reading of a hybrid prize lab — and a warning that the remaining hundreds of scrolls will be recovered by a funded production pipeline, not by a sequence of first-to-file jackpots.[4][20][3]

Companion report: `alternative-prizes.md` in this workspace.

**Update 10 Nov 2026:** the October payouts materially strengthen the "talent funnel" reading — two $50,000 First Letters prizes went to individuals/two-person teams within weeks of the campaign's eligible-set refresh, at small-team scale, using released community models. For our own pursuit posture (retain Progress Prizes as the revenue line, First Letters as a gated option on it, drop the Grand Prize as a funded line; Morgan-approved), see the sibling architecture plan: `vesuvius-prize-architecture-plan.md` in this directory.

## Sources

[1] https://scrollprize.org/prizes
[2] https://scrollprize.org/get_started
[3] https://scrollprize.org/2026_open_problems
[4] https://scrollprize.org/faq
[5] https://scrollprize.org/master_plan
[6] https://scrollprize.org/winners
[7] https://arxiv.org/abs/2606.29085
[20] https://scrollprize.org/firstscroll
[21] https://scrollprize.org/jobs
[22] https://scrollprize.org/data
