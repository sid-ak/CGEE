# Appendix: Identifiers and abbreviations

This appendix defines every identifier scheme used in the CGEE proposal, the Capstone II plans and the course guides, and lists every item in each scheme. It also records where two schemes share a letter or use different numbering widths, and proposes a consistent scheme. The proposal and plan v1 are not changed; the proposed scheme applies only if a later plan version adopts it.

Sources:

- Proposal: GRAD 695 Final Proposal, October 2, 2026.
- Work plan: [Individual Research Work Plan v1](planning/IndividualWorkPlan_v1.md).
- Schedule: [13-Week Schedule v1](planning/13WeekSchedule_v1.md).
- Course guides: Final Report Guide, Presentation Guide, Individual Planning Prompt Pack, Nine-Tool Project Handbook.

## 1. Identifier schemes at a glance

| Prefix | Meaning | Items | Defined in | Numbering |
|---|---|---|---|---|
| FR | Functional requirement | FR1–FR9 | Proposal Table 3.1 | Unpadded |
| QR | Quality requirement | QR1–QR5 | Proposal Table 3.1 | Unpadded |
| DR | Data requirement | DR1–DR2 | Proposal Table 3.1 | Unpadded |
| ER | Evaluation requirement | ER1 | Proposal Table 3.1 | Unpadded |
| R | Runtime-layer component | R1–R5 | Proposal Table 3.2 | Unpadded |
| C | Calibration-layer component | C1–C4 | Proposal Table 3.2 | Unpadded |
| P | Routing policy | P1–P3 | Proposal Section 4.8 | Unpadded |
| SQ | Supporting research question | SQ1–SQ5 | Proposal Section 1.6 | Unpadded |
| EQ | Evaluation question | EQ1–EQ4 | Proposal Table 4.1 | Unpadded |
| WP | Work package | WP1–WP12 | Proposal Table 5.1 | Unpadded |
| M | Milestone | M1–M7 | Proposal Table 5.2 | Unpadded |
| T | Task | T01–T31, plus T04.1 | Work plan Section 2; T04.1 added on GitHub | Two-digit |
| C | Completion criterion (commitment) | C01–C05 | Work plan Section 12 | Two-digit |
| K | Expected contribution | K01–K03 | Work plan Section 1 | Two-digit |
| R | Risk | R1–R10 | Work plan Section 7 | Unpadded, mixed width |
| W | Weekly record | W01–W13 | Work plan Section 10; schedule | Two-digit |
| W | Working week | W1–W13 (also "Week 3") | Work plan and schedule | Unpadded |
| D | Graded course package | D1–D4 | Nine-Tool Handbook | Unpadded |
| Prompt n | Planning prompt | Prompt 1–11 | Planning Prompt Pack | Unpadded |
| Prompt R | Report-writing prompt | R1–R16 | Final Report Guide | Unpadded |
| Prompt P | Presentation prompt | P1–P5 | Presentation Guide | Unpadded |
| Area, topic | Course research area and topic | Area III, A1–A3 | Course research-topics document | Unpadded |
| Pathway | Handbook tool pathway | P1–P3, T1–T3, A1–A3 | Nine-Tool Handbook | Unpadded |
| Theme | Literature source theme | T1–T5, S | Proposal Appendix (source table) | Unpadded |

## 2. Prefix collisions

Several letters carry more than one meaning. Each collision below is a place where a bare ID such as "R3" or "P1" is ambiguous without context.

| Letter | Meanings | Example of the ambiguity |
|---|---|---|
| R | Runtime component R1–R5 (proposal); risk R1–R10 (work plan); report prompt R1–R16 (Final Report Guide) | "R4" is the escalation handler, the risk "Too few usable edges", and the prompt "Audit problem alignment" |
| C | Calibration component C1–C4 (proposal); completion criterion C01–C05 (work plan) | "C1" (edge corpus) and "C01" (evaluator and harness implemented) differ only by zero-padding |
| P | Routing policy P1–P3 (proposal); handbook pathway P1–P3; presentation prompt P1–P5 | "P1" is single-shot evaluation, the Seed Interpretation Probe pathway, and the prompt "Build the evidence outline" |
| T | Task T01–T31 (work plan); literature theme T1–T5 (proposal); handbook pathway T1–T3; NVIDIA T4 GPU (work plan Section 4, risk R2) | "T4" in risk R2 means the GPU, while T04 is the repository task |
| W | Working week W1–W13; weekly record W01–W13 | "W3" is Week 3, while "W03" is the record written about Week 3 |
| M | Milestone M1–M7 (proposal); "final report as M5 in Week 13" (Final Report Guide, Section 12) | The guide's M5 is the final report, while the proposal's M5 is "Complete raw data" in Week 9 |
| A | Course topic A1–A3; handbook pathway A1–A3 | Consistent: each handbook pathway A*n* serves topic A*n*. CGEE is topic A2 but follows its own proposal, not the handbook's A2 pathway |

## 3. Numbering inconsistencies

The width of the numbering follows the document that introduced the scheme, not a single rule:

- Proposal-defined schemes are unpadded: FR, QR, DR, ER, R (runtime), C (calibration), P, SQ, EQ, WP, M.
- Plan-defined schemes are mostly two-digit: T01, C01, K01, W01.
- The plan's risk register is the exception. It continues the proposal's unnumbered risk table as R1–R10, unpadded, so the IDs have mixed widths (R1 next to R10).
- Proposal milestone weeks (M1 in Week 1 through M7 in Week 10) differ from the plan's remapped dates (M1 on Nov 15 through M7 on Feb 12). The IDs are the same, only the dates moved.
- The proposal's risks (Table 5.5) and completion criteria (Section 5.12) carry no IDs. R1–R7 and C01–C05 were assigned in the work plan.

## 4. Proposed consistent scheme (not applied)

Rule: identifiers defined in the approved proposal keep their proposal form, because the final report reuses that text. Identifiers created during Capstone II planning use two-digit numbers and a prefix that no other scheme uses. External course IDs are qualified by their source document when cited.

| Current | Proposed | Reason |
|---|---|---|
| R1–R10 (risk) | RK01–RK10 | Removes the clash with runtime R1–R5 and fixes the mixed width |
| C01–C05 (completion criterion) | CC01–CC05 | Removes the near-clash with calibration C1–C4 |
| T01–T31, T04.1 | Unchanged | Two-digit already; T04.1 marks a sub-task of T04 |
| K01–K03, W01–W13 | Unchanged | Two-digit already and unique |
| W1–W13 (week) | Week 1–Week 13 | Leaves "W" only for weekly records |
| FR, QR, DR, ER, R1–R5, C1–C4, P1–P3, SQ, EQ, WP, M | Unchanged | Proposal identifiers, reused by the final report |
| Report prompt R14 | RG-R14 | Qualified by source (Report Guide) |
| Presentation prompt P1 | PG-P1 | Qualified by source (Presentation Guide) |
| Planning prompt 9 | PP-9 | Qualified by source (Prompt Pack) |
| Handbook pathway A2, package D2 | HB-A2, HB-D2 | Qualified by source (Handbook) |
| Literature theme T1–T5, S | LT1–LT5, LS | Removes the clash with tasks |
| NVIDIA T4 | "NVIDIA T4" in full | Never written as a bare "T4" |

On GitHub, only milestones (M), tasks (T) and weekly records (W) are issues, under their plan v1 IDs. Risks, completion criteria and contributions appear inside the milestone and task issue bodies, and components appear as `component:` labels. If a later plan version adopts this scheme, the issue text and this appendix change together.

## 5. Items by scheme

### 5.1 Requirements (proposal Table 3.1)

| ID | Requirement | Component |
|---|---|---|
| FR1 | Evaluate each edge condition with a single model call and capture the routing decision and the deciding-token probability p from that call | R1 |
| FR2 | Compare p with the calibrated uncertainty band and accept the decision without further calls when p lies outside the band | R2 |
| FR3 | For decisions inside the band, re-evaluate the condition k times against the identical frozen state and resolve by majority | R3 |
| FR4 | When the vote does not reach the calibrated margin, escalate to a typed state predicate where one exists, otherwise halt the run for human review | R4 |
| FR5 | Write one schema-stable record per transition, including accepted decisions that were not resampled | R5 |
| FR6 | Assemble a corpus of 8–12 real edge conditions, each paired with a frozen upstream state snapshot and a content hash | C1 |
| FR7 | Replay each edge and snapshot pair N times under a pinned serving configuration | C2 |
| FR8 | Replay unambiguous control edges across a sweep of batch sizes to measure the serving-stack noise floor | C3 |
| FR9 | Fit the band boundaries, the resample count k and the settlement margin above the measured noise floor, and emit them as a gate configuration | C4 |
| QR1 | Reduce the in-band flip rate relative to single-shot evaluation | R1–R4 |
| QR2 | Keep mean inference calls per transition well below uniform resampling of every transition | R2, R3 |
| QR3 | Gate every edge condition without rewording it | R1, R2 |
| QR4 | Make every decision attributable: raw traces are immutable and carry model version, serving configuration and snapshot hash | R5, C2 |
| QR5 | Support a new model or serving stack through recalibration only, without code changes | C1–C4 |
| DR1 | Use only public specifications and synthetic or seeded repositories as inputs | C1 |
| DR2 | Record the fields defined in proposal Section 3.8 in append-only JSON Lines files | R5 |
| ER1 | Run the single-shot, confidence-gated and predicate-hardened policies over the same corpus and snapshots | All |

### 5.2 Components (proposal Table 3.2)

Runtime layer, applied at every transition:

| ID | Component | Responsibility |
|---|---|---|
| R1 | Single evaluation | Issue one model call for the edge decision and read p |
| R2 | Confidence gate | Decide whether the decision needs resampling |
| R3 | Bounded resampler | Re-evaluate in-band decisions k times and resolve by majority |
| R4 | Escalation handler | Handle decisions whose vote does not settle: typed predicate or halt for review |
| R5 | Trace log | Record every transition in append-only JSON Lines |

Calibration layer, run offline once per model and serving configuration:

| ID | Component | Responsibility |
|---|---|---|
| C1 | Edge corpus | Provide real conditions with fixed inputs as edge, snapshot and hash triples |
| C2 | Replay runner | Produce N decisions and p values per edge |
| C3 | Noise floor | Measure serving-stack drift on unambiguous control edges across batch sizes |
| C4 | Threshold fitting | Set band boundaries, k and settlement margin above the noise floor |

### 5.3 Routing policies (proposal Section 4.8)

| ID | Policy | Description |
|---|---|---|
| P1 | Single-shot | One model call per transition; current Attractor behavior and the baseline |
| P2 | Confidence-gated | The proposed mechanism, R1–R5 |
| P3 | Predicate-hardened | Edge conditions rewritten as typed predicates |

Uniform resampling of every transition is not a run policy. Its cost is computed analytically as a bound.

### 5.4 Research and evaluation questions

| ID | Question | Linked to |
|---|---|---|
| SQ1 | Operationalizing determinism: identical route on every replay, or agreement above a threshold? | EQ1 |
| SQ2 | Separating ambiguity from serving-stack noise | EQ3 |
| SQ3 | Locating unstable decisions: does the deciding-token probability identify the decisions that flip? | EQ2 |
| SQ4 | Defining auditability: what agreement level makes an edge decision auditable? | EQ4 |
| SQ5 | Measuring the cost of restriction: expressiveness lost when conditions become typed predicates | EQ1 |
| EQ1 | Primary: does P2 reduce run-to-run divergence relative to P1, keep P1's expressiveness and cost materially less than uniform resampling? | Main question, SQ1, SQ5 |
| EQ2 | Premise: does the deciding-token probability locate the unstable decisions inside the calibrated band? | SQ3 |
| EQ3 | Control: how much divergence is serving-stack nondeterminism rather than semantic ambiguity? | SQ2 |
| EQ4 | Auditability: what agreement level does each policy reach across replays? | SQ4 |

### 5.5 Work packages (proposal Table 5.1)

| ID | Work package | Tasks |
|---|---|---|
| WP1 | Environment setup | T05, T06 |
| WP2 | Requirements and design refinement | T03, T09 |
| WP3 | Edge corpus preparation | T07, T08 |
| WP4 | Calibration harness (C1–C4) and calibration runs | T10, T11, T12 |
| WP5 | Runtime mechanism (R1–R5) | T13 |
| WP6 | Predicate rewrites for P3 | T18 |
| WP7 | Component testing with recorded model responses | T14 |
| WP8 | Integration into an Attractor-style executor harness and dry run | T19 |
| WP9 | Evaluation runs: P1, P2, P3, 30 replays per edge | T15, T21, T23 |
| WP10 | Data analysis | T22, T24 |
| WP11 | Documentation and final report | T04, T25, T26, T27 |
| WP12 | Final presentation | T16, T17, T28, T29 |

### 5.6 Milestones

| ID | Deliverable | Plan due date | Proposal week |
|---|---|---|---|
| M1 | Pinned serving environment | Nov 15 (Week 3) | Week 1 |
| M2 | Frozen edge corpus | Nov 15 (Week 3) | Week 2 |
| M3 | Calibration results and EQ2 premise decision | Nov 22 (Week 4) | Week 3 |
| M4 | Tested runtime gate and dry run | Dec 20 (Week 7) | Week 5 |
| M5 | Complete raw data | Jan 17 (Week 9) | Week 7 |
| M6 | Analysis results | Jan 24 (Week 10) | Week 9 |
| M7 | Final report and presentation | Feb 12 (Week 13) | Week 10 |

### 5.7 Tasks (work plan Section 2)

| ID | Task | Week | Milestone |
|---|---|---|---|
| T01 | Extract Chapter 5 commitments; map Chapter 6 contributions to evidence | 1–2 | — |
| T02 | Draft, audit and submit schedule and work plan | 2 | — |
| T03 | Freeze FR1–FR9, decision-record schema and gate-config schema | 3 | M1 |
| T04 | Create repository, folder structure, README skeleton, AI-use log | 3 | M1 |
| T04.1 | Create AI-use log (`docs/ai_use_log.md`); added on GitHub as a sub-task of T04 | 4 | M1 |
| T05 | Provision serving environment; choose engine and model; confirm log-probs and batch-size pinning | 3 | M1 |
| T06 | 30-replay smoke test on one edge with full configuration manifest | 3 | M1 |
| T07 | Harvest 8–12 edge conditions from public Attractor-style sources | 3 | M2 |
| T08 | Freeze and hash a snapshot per edge; define control edges | 3 | M2 |
| T09 | Write evaluation protocol v1 | 3 | M2 |
| T10 | Implement replay runner (C2) and noise-floor sweep (C3) | 4 | M3 |
| T11 | Run control-edge sweep across batch sizes; run P1 baseline | 4 | M3 |
| T12 | Fit band, k and margin (C4); run EQ2 premise check; tag gate config | 4 | M3 |
| T13 | Implement runtime R1–R5 | 5 | M4 |
| T14 | Component tests with recorded model responses | 5 | M4 |
| T15 | Pilot P1/P2 on a subset of edges | 5 | M4 |
| T16 | Prepare Week 6 slides, demonstration and evidence links | 5–6 | M4 |
| T17 | Deliver Week 6 presentation; record feedback | 6 | M4 |
| T18 | Typed-predicate rewrites for P3 with meaning-preservation verdicts | 6–7 | M4 |
| T19 | Integrate into an Attractor-style executor harness; dry run | 7 | M4 |
| T20 | Apply feedback; revise register; tag restart checkpoint | 7 | M4 |
| T21 | Freeze final protocol, analysis rules and case inventory; tag release | 8 | M5 |
| T22 | Build and test analysis scripts on pilot data | 8 | M5 |
| T23 | Final runs: P1, P2, P3 × 30 replays per edge | 9 | M5 |
| T24 | Compute metrics, band decomposition, frontier, uniform-resampling bound; assess success criteria | 10 | M6 |
| T25 | Map evidence to the Final Report Guide | 10 | M6 |
| T26 | Full report draft; claim-to-evidence check; reproducibility rerun | 11 | M7 |
| T27 | Revise report; verify citations; artifact manifest; README | 12 | M7 |
| T28 | Final slides, rehearsal, demonstration backup | 12 | M7 |
| T29 | Final presentation and defense; submit report and package | 13 | M7 |
| T30 | Weekly short records W01–W13 | 1–13 | — |
| T31 | Optional stretch: re-run P1 and P2 with a hosted model | 10 | M6 |

### 5.8 Completion criteria (work plan Section 12, from proposal Section 5.12)

| ID | Criterion |
|---|---|
| C01 | Evaluator R1–R5 and calibration harness C1–C4 implemented; component tests pass |
| C02 | Edge corpus, control-edge set and gate configuration frozen, documented and tagged |
| C03 | Chapter 4 protocol executed for P1, P2, P3; uniform-resampling bound computed |
| C04 | Each success criterion in proposal Section 4.13 assessed, met or not; threats and limitations documented |
| C05 | Final report and presentation delivered; every reported number regenerable from the repository |

### 5.9 Expected contributions (work plan Section 1, from proposal Chapter 6)

| ID | Contribution |
|---|---|
| K01 | First documented measurement of edge-decision repeatability in a graph-structured coding pipeline |
| K02 | Empirical test of whether the expressiveness-versus-determinism trade-off is forced |
| K03 | Calibration protocol separating semantic ambiguity from serving-stack noise |

### 5.10 Risks (work plan Section 7)

R1–R7 continue the proposal's unnumbered risk register (Table 5.5). R8–R10 were added for execution.

| ID | Risk |
|---|---|
| R1 | Model confidence does not locate unstable decisions |
| R2 | Serving stack hides log-probabilities or batch size |
| R3 | Edges show no instability on the pinned stack |
| R4 | Too few usable edges |
| R5 | Correlated resamples weaken the vote |
| R6 | Compute slower or unavailable |
| R7 | Timeline slips |
| R8 | Week 3 overload (17.5 h) |
| R9 | Cloud cost exceeds estimate after credit expiry |
| R10 | Loss of momentum across the December break |

### 5.11 Weekly records and working weeks (schedule)

Break weeks (Nov 23–29, Dec 21–Jan 3) are not numbered.

| Record | Week | Dates |
|---|---|---|
| W01 | Week 1 | Oct 26 – Nov 1 |
| W02 | Week 2 | Nov 2 – Nov 8 |
| W03 | Week 3 | Nov 9 – Nov 15 |
| W04 | Week 4 | Nov 16 – Nov 22 |
| W05 | Week 5 | Nov 30 – Dec 6 |
| W06 | Week 6 | Dec 7 – Dec 13 |
| W07 | Week 7 | Dec 14 – Dec 20 |
| W08 | Week 8 | Jan 4 – Jan 10 |
| W09 | Week 9 | Jan 11 – Jan 17 |
| W10 | Week 10 | Jan 18 – Jan 24 |
| W11 | Week 11 | Jan 25 – Jan 31 |
| W12 | Week 12 | Feb 1 – Feb 7 |
| W13 | Week 13 | Feb 8 – Feb 12 |

### 5.12 Course guide identifiers

Graded packages (Nine-Tool Handbook):

| ID | Due | Weight | Contents |
|---|---|---|---|
| D1 | Week 2 | 15% | Execution plan: work plan and 13-week schedule |
| D2 | Week 6 | 25% | Prototype and pilot: runnable tool, tests, fixtures, actual preliminary results, protocol, demonstration |
| D3 | Week 10 | 25% | Evaluation findings: evidence index, reproducible scripts and figures, findings memo |
| D4 | Week 13 | 35% | Final capstone: report, tagged software, reproduction instructions, slides, defense |

Planning prompts (Planning Prompt Pack):

| ID | Purpose |
|---|---|
| Prompt 1 | Request and extract the submitted proposal |
| Prompt 2 | Confirm individual scope and constraints |
| Prompt 3 | Map contributions to required evidence |
| Prompt 4 | Build a feasible individual task breakdown |
| Prompt 5 | Generate the individual 13-week schedule |
| Prompt 6 | Generate the individual research work plan |
| Prompt 7 | Audit and finalize the Week 2 submission |
| Prompt 8 | Generate the week's tasks and short research record |
| Prompt 9 | Update the schedule after a blocker or feedback |
| Prompt 10 | Map weekly evidence to the Final Report Guide |
| Prompt 11 | Verify and submit the final course report |

Report-writing prompts (Final Report Guide):

| ID | Purpose |
|---|---|
| R1 | Proposal migration audit |
| R2 | Draft the final abstract |
| R3 | Draft Chapter 1 |
| R4 | Audit problem alignment |
| R5 | Draft the literature synthesis |
| R6 | Audit sources and design links |
| R7 | Draft the implementation chapter |
| R8 | Draft the executed methodology |
| R9 | Draft results without overclaiming |
| R10 | Numerical audit |
| R11 | Draft the discussion |
| R12 | Challenge the claims |
| R13 | Draft the conclusion |
| R14 | Draft the AI disclosure |
| R15 | Cross-chapter audit |
| R16 | Final proofread |

Presentation prompts (Presentation Guide):

| ID | Purpose |
|---|---|
| P1 | Build the evidence outline |
| P2 | Draft slide text and notes |
| P3 | Specify a results visual |
| P4 | Audit the deck |
| P5 | Practice the defense |

Handbook pathways (one per course topic; each has weekly prompts named like `A2-01A`):

| ID | Pathway |
|---|---|
| P1 | Seed Interpretation Probe |
| P2 | Scenario Oracle Challenger |
| P3 | Repair Loop Policy Lab |
| T1 | Twin Evidence Mapper |
| T2 | Pattern Transfer Preconditions Checker |
| T3 | Agent Memory Validity Auditor |
| A1 | Workflow Evidence Path Checker |
| A2 | Transition Decision Boundary Tester |
| A3 | Convergence Decision Stress Tester |

Course topics in Area III, Attractors:

| ID | Topic |
|---|---|
| A1 | Representing the development life cycle as an executable graph |
| A2 | Natural-Language Edge Semantics and Deterministic Agent Execution (the CGEE topic) |
| A3 | Satisfaction scores for deciding pipeline convergence |

Literature source themes (proposal source table):

| ID | Theme |
|---|---|
| T1 | Judge decision consistency |
| T2 | Inference nondeterminism |
| T3 | Graph orchestration and routing |
| T4 | Restricted conditions and aggregation |
| T5 | Measurement of agreement and process |
| S | Primary Attractor system sources |

## 6. Symbols and general abbreviations

| Term | Meaning |
|---|---|
| p | Probability of the deciding token, read from the evaluation call |
| k | Number of re-evaluations of an uncertain decision |
| N | Number of replays per edge and policy (30 in the final runs) |
| Band | Range of p inside which a decision is resampled; fitted by C4 |
| Settlement margin | Vote margin a resampled decision needs to be accepted; fitted by C4 |
| Noise floor | Flip rate of unambiguous control edges at a given batch size |
| Flip rate | Share of replay pairs for one edge and policy that route differently |
| AI | Artificial intelligence |
| API | Application programming interface |
| CGEE | Confidence-Gated Edge Evaluator / Evaluation |
| CISC 699 | Applied Project in Computer Information Science (Capstone II) |
| DAG | Directed acyclic graph |
| GPU | Graphics processing unit |
| GRAD 695 | Research Methodology and Writing (Capstone I, where the proposal was written) |
| IRB | Institutional review board |
| JSON, JSONL | JavaScript Object Notation; JSON Lines (one JSON record per line) |
| LLM | Large language model |
| ROCm | AMD's GPU compute platform |
| vLLM, llama.cpp | Candidate local model-serving engines |
