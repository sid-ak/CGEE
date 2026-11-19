# Individual Research Work Plan — CISC 699 Applied Project

| | |
|---|---|
| **Student** | Sidharth Anandkumar |
| **Course** | CISC 699 Applied Project in Computer Information Science, Late Fall 2026 — Research Continuation Pathway |
| **Instructor** | Abdel Ejnioui, Ph.D. |
| **Project** | Confidence-Gated Edge Evaluation: Measuring and Reducing Run-to-Run Routing Divergence in Attractor-Style Coding Pipelines |
| **Topic** | Area III, Attractors — A2: Natural-Language Edge Semantics and Deterministic Agent Execution |
| **Proposal version** | GRAD 695 Final Proposal, submitted October 2, 2026. No instructor feedback was received; the approved scope is carried forward unchanged. |
| **Plan version** | v1 — November 8, 2026 (DRAFT) |
| **Responsibility** | Individual project. I am solely responsible for every task, artifact and claim in this plan. There are no partner handoffs. |
| **Companion document** | Individual 13-Week Schedule v1 (same task IDs, milestones and dates) |

---

## 1. Execution objective and scope

**Objective.** Build, calibrate and evaluate the Confidence-Gated Edge Evaluator (proposal Chapter 3). Then answer the approved research question (proposal Section 1.5):

> Can confidence-gated edge evaluation reduce run-to-run routing divergence below that of single-shot evaluation, while retaining the expressiveness that typed predicates lose, at a cost well below that of resampling every transition?

**Scope carried forward (proposal Sections 1.9–1.12).**

- **Corpus:** 8–12 real natural-language edge conditions, each paired with one frozen upstream snapshot.
- **Model:** one locally served open-weight model with a pinned version and serving configuration.
- **Policies:** three routing policies are compared:
  - P1 single-shot
  - P2 confidence-gated
  - P3 predicate-hardened

  Uniform resampling is computed analytically as a cost bound.
- **Replays:** 30 per edge and policy, about 2,600 inference calls in total.
- **What is measured:** repeatability, cost and expressiveness.
- **Out of scope:** decision correctness, end-to-end pipeline re-execution, production systems, and proprietary code (Section 1.10).

**Note on the A2 topic instruction.** The Prompt Pack's A2 instruction mentions correctness labels and reference comparison. The approved proposal explicitly excludes correctness (Section 1.10, first delimitation). This plan therefore keeps repeatability as the measured construct. It records "consistency is not correctness" as a stated limitation and does not add a correctness study.

**Expected contributions (proposal Chapter 6).** These remain expected until evidence supports them. A rigorous null or negative result satisfies the completion criteria in Section 12.

| ID | Expected contribution | Evidence that would support it | Tasks |
|---|---|---|---|
| K01 | First documented measurement of edge-decision repeatability in a graph-structured coding pipeline | Per-edge P1 flip rates with Clopper–Pearson 95% intervals | T11, T23, T24 |
| K02 | Empirical test of whether the expressiveness-versus-determinism trade-off is forced | Position of P2 relative to the line joining P1 and P3 | T18, T23, T24 |
| K03 | Calibration protocol separating semantic ambiguity from serving-stack noise | Control-edge noise-floor table and per-edge noise-floor delta | T10–T12, T24 |

## 2. Work packages and task register

The twelve proposal work packages (Section 5.2) are retained. Tasks T01–T30 break them into executable steps.

- **Hours** are estimates [ESTIMATE] based on the proposal's component list and a ~2,600-call evaluation volume.
- **Week numbers** are working weeks; calendar dates are given in the schedule.
- **After** lists the tasks that must finish first.
- **C-ID:** the commitment IDs (C01–C05). They refer to the proposal Section 5.12 completion criteria, listed in Section 12.

| Task | WP | C-ID | Research action | Output | Acceptance check | After | Week | Est. h | Status |
|---|---|---|---|---|---|---|---|---|---|
| T01 | — | All | Extract Ch5 commitments (5.1–5.13); map Ch6 contributions to evidence | Extraction register; contribution–evidence map | All Ch5 sections present; K01–K03 linked to evidence | — | 1→2 | 3 | Required (done Nov 8) |
| T02 | — | — | Draft, audit (Prompt 7) and submit schedule and work plan | Two submitted plans; W02 record | Audit passes; submission confirmation retained | T01 | 2 | 5 | Required |
| T03 | WP2 | C01 | Freeze FR1–FR9, decision-record schema and gate-config schema (Pydantic / JSON Schema) | `schemas/` committed | Schemas validate sample records | T02 | 3 | 2 | Required |
| T04 | WP11 | C05 | Create Git repository with off-machine remote, folder structure, README skeleton, AI-use log | Repository | Remote push succeeds | — | 3 | 1 | Required |
| T05 | WP1 | C01 | Provision serving environment; choose engine and model; confirm log-probabilities and batch-size pinning | Environment manifest; decision note | Model returns token log-probs at a pinned batch size | T04 | 3 | 4 | Required |
| T06 | WP1 | C01 | 30-replay smoke test on one edge with full configuration manifest | Smoke-test log | **M1** criterion met | T05 | 3 | 1.5 | Required |
| T07 | WP3 | C02 | Harvest 8–12 edge conditions from the Attractor specification, attractorbench and other public Attractor-style specifications; document sources | Corpus inventory | ≥ 8 edges with documented source | T03 | 3 | 4 | Required |
| T08 | WP3 | C02 | Freeze an upstream snapshot per edge, hash it, define control edges, commit | Hashed corpus; control-edge set | **M2** criterion met | T07 | 3 | 3 | Required |
| T09 | WP2 | C03 | Write versioned evaluation protocol v1 (proposal 4.10 procedure, comparison conditions P1–P3, draft analysis rules) | `docs/protocol_v1.md` | Every procedure step and metric has an owner task | T03 | 3 | 1.5 | Required |
| T10 | WP4 | C01 | Implement replay runner (C2) and noise-floor sweep (C3) | Calibration code | Runs one edge end-to-end, writes valid records | M1, M2 | 4 | 6 | Required |
| T11 | WP4 | C03 | Run control-edge sweep across batch sizes; run P1 baseline (30 replays/edge) | Noise-floor table; P1 baseline traces | All planned records present and schema-valid | T10 | 4 | 3 | Required |
| T12 | WP4 | C01, C02 | Fit band, k and settlement margin above the noise floor (C4); run EQ2 premise check; freeze and tag gate configuration | Gate config; premise decision note | **M3** criterion met; gating basis (confidence vs. instability fallback) recorded | T11 | 4 | 3 | Required |
| T13 | WP5 | C01 | Implement runtime R1–R5 (evaluation, gate, resampler, escalation, trace log) | Runtime package | Runs against tagged gate config | M3 | 5 | 6 | Required |
| T14 | WP7 | C01 | Component tests with recorded model responses | pytest suite | Confident decision costs exactly one call; split vote escalates; all tests pass | T13 | 5 | 3 | Required |
| T15 | WP9 | C03 | Pilot: P1/P2 on a subset of edges; metric checks; cost estimate; protocol corrections | Pilot traces (labeled development, excluded from final data) | Metrics compute from pilot records | T14 | 5 | 3 | Required |
| T16 | WP12 | C05 | Prepare Week 6 slides, demonstration and evidence links | Slide deck; demo plan | Demo runs on tagged version | T15 | 5–6 | 4 | Required |
| T17 | WP12 | C05 | Deliver Week 6 presentation; record feedback and plan revisions | Feedback log | Feedback actions listed with owner tasks | T16 | 6 | 2 | Required |
| T18 | WP6 | C03 | Typed-predicate rewrites for P3 with meaning-preservation verdicts and reasoning | Rewrite records | Every edge has a rewrite or a recorded reason none is possible | T08 | 6–7 | 4 | Required |
| T19 | WP8 | C01 | Integrate into an Attractor-style executor harness; dry run | Dry-run trace | **M4** criterion met | T14, T18 | 7 | 5 | Required |
| T20 | — | — | Apply feedback; revise task/dependency register; tag restart checkpoint before break | Checkpoint tag; register v2 | Clean checkout reproduces dry run | T17, T19 | 7 | 2 | Required |
| T21 | WP9 | C02, C03 | Freeze final protocol and analysis rules, case inventory, run-readiness checklist; tag release | Tagged release; protocol final | No open changes to corpus, gate config or analysis rules | T20 | 8 | 4 | Required |
| T22 | WP10 | C05 | Build and test analysis scripts on pilot data (flip rate, Clopper–Pearson, sign test, Krippendorff's alpha, figures) | `analysis/` scripts | All Ch4 metrics compute from pilot records | T15 | 8 | 5 | Required |
| T23 | WP9 | C03 | Final runs: P1, P2, P3 × 30 replays per edge; validation; failure log; evidence index | Final raw traces; evidence index | **M5** criterion met | T21 | 9 | 6 | Required |
| T24 | WP10 | C03, C04 | Compute metrics, band decomposition, frontier, uniform-resampling bound; assess each success criterion | Results tables and figures | **M6** criterion met | T22, T23 | 10 | 6 | Required |
| T25 | WP11 | C05 | Map evidence to the Final Report Guide (Prompt 10) | Evidence-to-report map | Every required section has evidence or a stated gap | T24 | 10 | 3 | Required |
| T26 | WP11 | C04, C05 | Full report draft; claim-to-evidence check; clean-environment reproducibility rerun | Report draft | Rerun reproduces reported numbers | T25 | 11 | 10 | Required |
| T27 | WP11 | C05 | Revise report; verify citations and results; artifact manifest; README | Revised report; manifest | Passes the Final Report Guide's final audit | T26 | 12 | 7 | Required |
| T28 | WP12 | C05 | Final slides, rehearsal, demonstration backup | Final deck; rehearsal notes | Rehearsal within 15 minutes | T26 | 12 | 4 | Required |
| T29 | WP12 | C05 | Final presentation and defense; submit final report and package | Submission confirmation | **M7** criterion met | T27, T28 | 13 | 4 | Required |
| T30 | — | — | Weekly short records W01–W13 | 13 records | One record per working week | — | 1–13 | 6.5 | Required |
| T31 | — | — | Stretch: re-run P1 and P2 with a hosted decision model (proposal 5.4) | Secondary comparison | Started only if M5 is met on schedule | M5 | 10 | — | Optional |

**Controlling dependency chain:** T05 → T06 (M1) → T07 → T08 (M2) → T10 → T11 → T12 (M3) → T13 → T14 → T19 (M4) → T21 → T23 (M5) → T24 (M6) → T26 → T27 → T29 (M7).

## 3. Milestones

Milestone IDs and acceptance criteria are those of proposal Section 5.3. Only the dates are remapped from the proposal's 10-week plan to the course's 13 working weeks.

| ID | Due | Deliverable | Acceptance criterion | Depends on |
|---|---|---|---|---|
| M1 | Nov 15 (W3) | Pinned serving environment | Model serves with log-probabilities at a pinned batch size; 30-replay smoke test on one edge logged with full manifest | — |
| M2 | Nov 15 (W3) | Frozen edge corpus | 8–12 edges, snapshots and control-edge set hashed and committed; each source documented | M1 |
| M3 | Nov 22 (W4) | Calibration results | Noise-floor table, P1 baseline and gate configuration frozen and tagged; EQ2 premise check decides confidence gating vs. instability fallback | M1, M2 |
| M4 | Dec 20 (W7) | Tested runtime gate | R1–R5 pass component tests; predicate rewrites recorded; dry run produces complete trace | M3 |
| M5 | Jan 17 (W9) | Complete raw data | Every edge has 30 records per policy with valid schema and manifest; none missing | M4 |
| M6 | Jan 24 (W10) | Analysis results | Every Chapter 4 metric regenerated from raw records by script; each success criterion assessed | M5 |
| M7 | Feb 12 (W13) | Final report and presentation | Report and presentation submitted; results, limitations and threats to validity documented | M6 |

Course checkpoints that are not proposal milestones:

| Checkpoint | Date |
|---|---|
| Submission of both plans | Nov 8 (W2) |
| Implemented-tools presentation | Dec 10 (W6) |
| Restart checkpoint tag | Dec 20 (W7) |
| Study freeze | Jan 10 (W8) |
| Slides and rehearsal evidence | W12 |

## 4. Resources and access

| Resource | Status |
|---|---|
| Cloud compute | **Confirmed.** Azure pay-as-you-go subscription (spending limit off). Existing VM `ic-llm01` (Standard_NV8ads_V710_v5: AMD Radeon PRO V710, 1/3 partition, 8 GB GPU memory). Available quota for one Standard_NC4as_T4_v3 (NVIDIA T4, 16 GB). Free-account credit expires around Nov 10, 2026; later usage is self-funded. |
| Local compute | **Available:** personal Mac (llama.cpp candidate). |
| Model | Open-weight model with a research-permitting license, sized to the chosen GPU. **Chosen in T05.** |
| Edge sources | Attractor specification, attractorbench repository and other public Attractor-style specifications. A local copy of each is taken in T07. |
| Software | Open-source only (Section 5). No licenses required. |
| Participants, IRB, proprietary data | **None required** (proposal 5.5). |
| Budget | Estimated out-of-pocket cloud cost under $20 [ESTIMATE]: about 5–15 GPU-hours at $0.67–0.87/h on-demand, plus small storage and IP charges. |
| Course guides | CISC 699 Final Report Guide, Presentation Guide and Individual Planning Prompt Pack. **Received** (course Resources folder). |

## 5. Technical environment

As proposal Section 5.6, with specific versions pinned in T05 and recorded in the environment manifest.

| Category | Choice |
|---|---|
| Language | Python 3 |
| Model serving | A local serving engine that exposes token log-probabilities and allows pinning of batch size. Candidates, decided in T05: vLLM on NVIDIA T4; llama.cpp or vLLM-ROCm on AMD V710; llama.cpp on Mac. |
| Structured decisions | Pydantic and JSON Schema |
| Graph framework (P3) | An open-source graph orchestration framework with typed state |
| Storage | Append-only JSON Lines |
| Testing | pytest with recorded model responses |
| Analysis | pandas, SciPy, Krippendorff's alpha implementation |
| Visualization | matplotlib |
| Version control | Git with GitHub remote; one tag per milestone |

## 6. Individual responsibilities

This is an individual project. I perform every task in Section 2, including all judgments the proposal assigns to the researcher:

- edge selection
- control-edge design
- predicate-rewrite verdicts
- review of calibration output
- handling of escalations

There are no partner inputs or handoffs. AI assistance is disclosed under Section 10.

## 7. Risks

Risks R1–R7 are from proposal Section 5.8, with triggers re-dated. R8–R10 are new for execution.

| ID | Risk | Prob. | Impact | Trigger (week) | Mitigation | Contingency |
|---|---|---|---|---|---|---|
| R1 | Model confidence does not locate unstable decisions | Med | High | EQ2 premise check fails at M3 (W4) | Test premise before building runtime gate | Gate on measured per-edge instability (proposal 3.13); schedule unchanged |
| R2 | Serving stack hides log-probabilities or batch size | Low | High | T05/T06 smoke test fails (W3) | Test candidate engines in T05 | Switch engine or model in W3; T4 + vLLM is the default fallback |
| R3 | Edges show no instability on the pinned stack | Med | Med | P1 flips do not exceed noise floor (W4) | Sweep batch sizes | Report repeatability on that stack as a finding |
| R4 | Too few usable edges | Med | Med | < 8 edges by end of W3 | Draw on several public sources | Add seeded scenarios, labeled synthetic |
| R5 | Correlated resamples weaken the vote | Med | Med | Fitted k exceeds cost criterion (W4) | Fit k and margin empirically | Report cost criterion as not met; rely on escalation |
| R6 | Compute slower or unavailable | Low | Med | Throughput below plan at M1 (W3) | Small run volume; frozen snapshots | Move to the other Azure GPU option or local Mac |
| R7 | Timeline slips | Med | High | M3 not met by end of W5 (Dec 6) | Checkable milestones; stretch work only after M5 | Report calibration study as standalone result |
| R8 | Week 3 overload (17.5 h) | Med | Low | T08 incomplete on Nov 15 | Environment work front-loaded Nov 9–10 | Move control-edge set to first two days of W4; M3 unchanged |
| R9 | Cloud cost exceeds estimate after credit expiry | Low | Low | Spend > $20 (monthly check with `Scripts/azure_status.sh`) | Auto-shutdown; deallocate between runs; budget alert | Run on local Mac |
| R10 | Loss of momentum across the December break | Med | Med | Clean checkout fails to reproduce dry run on Jan 4 | Restart checkpoint tag and notes in T20 | Use W8 contingency hours |

## 8. Quality and data-validation checks

As proposal Section 5.9:

- **Testing:** component tests run on recorded responses. A confident decision costs exactly one call, and a split vote escalates.
- **Data quality:**
  - Every record is schema-validated on write.
  - Snapshot hashes are checked before each run.
  - Record counts are checked against 30 per edge and policy.
  - Failed or missing observations are logged, not dropped.
- **Development/final separation:** pilot (T15) and calibration traces are stored separately from final traces (T23). Final data is collected only after the W8 freeze.
- **Reproducibility:**
  - Every reported number is regenerated by script from raw records.
  - A clean-environment rerun is performed in W11.
- **Corpus integrity:** the corpus is frozen before any policy run. Every edge is reported, so none is removed after results are seen.

## 9. Configuration and version management

- **Single repository:** one Git repository with an off-machine remote holds:
  - code and prompts
  - the corpus and its hashes
  - gate configurations
  - run manifests
  - raw and derived data
  - analysis scripts
  - figures
  - report drafts
- **Raw data** are append-only, and cleaning happens only in derived files.
- **Tags:**
  - one Git tag per milestone (M1–M7)
  - a restart checkpoint tag (W7)
  - a frozen release tag (W8)
- **Frozen gate configuration:** the configuration tagged at M3 does not change during final runs.
- **Plan versions:** planning documents are versioned (v1 = this submission). Any change after submission is made through Prompt 9 and logged with its date and reason.

## 10. Weekly records and evidence retention

**What each record contains.** Each working week produces a 150–300 word record (W01–W13) in `docs/weekly/`. It contains:

- week and dates
- objective and task IDs
- work actually completed
- evidence paths and commit/tag versions
- observations and decisions
- deviations and blockers
- individual contribution
- AI assistance and how it was verified
- final-report use
- next action

**Additional content for some weeks.**

- **Presentation weeks (W6, W13):** the record also covers the version demonstrated, findings shown, feedback received and actions taken.
- **W13:** the record also covers the final report version and the submission confirmation.

**Rules.** Records describe only completed work and link to real artifacts. Planned work is never recorded as done.

**AI use.** AI assistants (Claude, Anthropic) support planning, drafting, coding and debugging. Every AI-assisted step is logged in `docs/ai_use_log.md` with:

- date
- purpose
- accepted output
- verification performed

The model under study is a separate locally served model and is not a writing aid.

## 11. Documentation and final-report preparation

The documents maintained are those of proposal Section 5.11:

- design notes
- corpus inventory
- prompt and AI-use log
- evaluation protocol, with dated changes
- risk register, reviewed at each milestone
- result log linking each run to its configuration tag
- README with installation and reproduction steps
- the final report

**Report guide.** The instructor-provided **CISC 699 Final Report Guide** has been received. It governs report structure, and approved proposal text is reused where it remains accurate. The writing timeline is:

| Week | Report work |
|---|---|
| W10 | Evidence integration (T25) |
| W11 | Full draft and review (T26) |
| W12 | Revision and verification (T27) |
| W13 | Submission of the **final Capstone II report** (T29) |

**Presentations.** The **Presentation Guide** governs the W6 and W13 presentations.

## 12. Completion and acceptance checklist

Capstone II is complete when the following hold (proposal Section 5.12). A null or negative result does not prevent completion.

| ID | Completion criterion | Evidence |
|---|---|---|
| C01 | Evaluator R1–R5 and calibration harness C1–C4 implemented; component tests pass | Tagged code; test report (M4) |
| C02 | Edge corpus, control-edge set and gate configuration frozen, documented and tagged | Corpus inventory, hashes, M3 and W8 tags |
| C03 | Chapter 4 protocol executed for P1, P2, P3; uniform-resampling bound computed | Final raw traces (M5); bound calculation (M6) |
| C04 | Each success criterion in proposal 4.13 assessed, met or not; threats and limitations documented against results | Results chapter; validity discussion |
| C05 | Final report and presentation delivered; every reported number regenerable from the repository | Submission confirmation; reproducibility rerun (W11) |

Course deliverables:

- **Week 2:** submit the individual 13-week schedule and this work plan.
- **Week 6:** present the implemented tools and preliminary results.
- **Week 13:** present the completed work and submit the final Capstone II report, software package, evidence/reproduction materials and slides.

## 13. Changes from the proposal

| # | Change | Reason | Effect |
|---|---|---|---|
| 1 | The 10-week plan is remapped to 13 working weeks; milestone dates moved (Section 3) | Course calendar | No scope change. The extra weeks hold the pilot, the W6 presentation, the W8 freeze and report revision. |
| 2 | Pilot (T15) and W6 presentation added | Syllabus requirements | Pilot traces are labeled development and excluded from final data |
| 3 | Study freeze (T21) added before final runs | Syllabus W8; separation of final evaluation | Strengthens the pre-specification of analysis rules |
| 4 | WP1 starts in W3 rather than Week 1; R2 and R6 triggers re-dated | Plans submitted in W2 | M1 is due Nov 15 |
| 5 | Compute is specified as Azure GPU or a local Mac; engine chosen in T05 | Confirmed access | Consistent with the proposal's "local serving engine such as vLLM" |
