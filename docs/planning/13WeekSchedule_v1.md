# Individual 13-Week Schedule — CISC 699 Applied Project

| | |
|---|---|
| **Student** | Sidharth Anandkumar (individual project; no partner) |
| **Course** | CISC 699 Applied Project in Computer Information Science, Late Fall 2026 — Research Continuation Pathway |
| **Instructor** | Abdel Ejnioui, Ph.D. |
| **Project** | Confidence-Gated Edge Evaluation: Measuring and Reducing Run-to-Run Routing Divergence in Attractor-Style Coding Pipelines |
| **Topic** | Area III, Attractors — A2: Natural-Language Edge Semantics and Deterministic Agent Execution |
| **Source** | GRAD 695 Final Proposal (submitted October 2, 2026), Chapter 5; Chapters 3, 4 and 6 as referenced |
| **Version** | v1 — November 8, 2026 (DRAFT) |
| **Companion document** | Individual Research Work Plan v1 (same task IDs T01–T30, milestones M1–M7 and dates) |

## How to read this schedule

- **Task IDs (T01–T30)** are defined in the Individual Research Work Plan, Section 2. Each task traces to a proposal work package (WP1–WP12) and to a completion commitment (C01–C05).
- **Milestones (M1–M7)** keep the proposal's IDs and acceptance criteria (proposal Section 5.3); only their dates are remapped to the 13-working-week calendar.
- **Hours** are planning estimates [ESTIMATE] based on the proposal's work breakdown. Planned capacity is about 10 hours per week, up to about 15 in peak weeks, plus a reserved contingency of about 16 hours (about 13%).
- **Weekly records (W01–W13):** each working week, I generate and retain a 150–300 word record covering week/date, task IDs, work actually completed, evidence paths and versions, decisions, blockers, AI use and verification, final-report use and next action. Records are retained in `docs/weekly/` in the project repository and are not submitted unless the instructor requests them.
- **Final-report writing guide:** the instructor-provided CISC 699 Final Report Guide has been received (stored in the course Resources folder as of November 8, 2026). It is applied from Week 10 onward; the Presentation Guide is applied for Weeks 6, 12 and 13.
- **Break weeks** (Nov 23–29, Dec 21–27, Dec 28–Jan 3) carry no planned work and are not numbered.

## Schedule

| Week | Dates | Weekly objective | Research activities (task IDs) | Prerequisites | Est. hours (+contingency) | Retained short deliverable (contents → location) | Completion check | Required submission / presentation | Final-report use |
|---|---|---|---|---|---|---|---|---|---|
| **1** | Oct 26 – Nov 1 | Review proposal and extract execution commitments | T01 proposal extraction register (Ch5 5.1–5.13), Ch6 contribution-to-evidence map (C01–C05, K01–K03), responsibilities and access questions | Submitted GRAD 695 proposal | 3 (planned) | **W01** extraction record → `docs/weekly/W01.md` | Register covers all Ch5 sections | None | Methodology (traceability) |
| | | *Status note* | *T01 was carried into Week 2 and completed November 8, 2026; W01 records this honestly.* | | | | | | |
| **2** | Nov 2 – Nov 8 | Produce and submit both individual plans | T01 (completed); T02 draft, audit (Prompt 7) and submit plans | T01 | 8.5 | **W02** planning-decision record: decisions, open issues, instructor questions, submission confirmation → `Assignments/Week02_Individual_Plans/W02.md` (moved into the repository in Week 3) | Prompt 7 audit passes; both files uploaded | **SUBMIT individual 13-week schedule** AND **SUBMIT individual research work plan** | Methodology; appendix (plans) |
| **3** | Nov 9 – Nov 15 | Prepare environment, corpus and evaluation protocol | T04 create GitHub repository and folder structure; T03 freeze schemas (WP2); T05 serving environment on Azure (Nov 9–10, before credit expiry) and engine/model decision; T06 30-replay smoke test (WP1); T07 harvest 8–12 edge conditions; T08 freeze snapshots, hashes and control edges (WP3); T09 evaluation protocol v1 | T02; Azure access | 17.5 (peak) | **W03** environment manifest, smoke-test log, corpus inventory, protocol v1 → `docs/weekly/W03.md`, `configs/`, `corpus/` | **M1** and **M2** acceptance criteria met | None | Implementation; methodology |
| **4** | Nov 16 – Nov 22 | Calibrate and test the premise | T10 replay runner and noise-floor sweep (C2, C3); T11 noise-floor sweep and P1 baseline (30 replays/edge); T12 threshold fitting (C4), EQ2 premise check, tag gate configuration | M1, M2 | 12.5 | **W04** tool/code versions, noise-floor table, P1 baseline, premise decision → `docs/weekly/W04.md`, `data/raw/calibration/` | **M3**: gate config frozen and tagged; EQ2 decision recorded | None | Implementation; results (calibration) |
| — | Nov 23 – Nov 29 | Thanksgiving break | No planned work | — | 0 | — | — | — | — |
| **5** | Nov 30 – Dec 6 | Build and pilot the runtime gate | T13 runtime R1–R5 (WP5); T14 component tests with recorded responses (WP7); T15 pilot runs on a subset of edges, metric checks, cost estimate, protocol corrections; T16 start presentation preparation | M3 | 13.5 | **W05** pilot logs, metric checks, failures, cost estimate, protocol changes → `docs/weekly/W05.md`, `data/pilot/` | Tests pass; pilot traces complete | None | Implementation; methodology (deviations) |
| **6** | Dec 7 – Dec 13 | Present implemented tools and preliminary results | T16 finish slides, demo and evidence links; T17 present and record feedback; T18 start predicate rewrites (WP6) | T13–T15 | 7.5 (+2) | **W06** version demonstrated, findings shown, instructor feedback, resulting plan revisions → `docs/weekly/W06.md` | Presentation delivered; feedback logged | **PRESENT implemented research tools and preliminary results** (Thursday class, Dec 10) | Results (preliminary); discussion |
| **7** | Dec 14 – Dec 20 | Complete implementation and refine the protocol | T18 finish predicate rewrites and verdicts; T19 integrate into Attractor-style executor harness and dry run (WP8); T20 feedback corrections, revised task/dependency register, restart checkpoint tag | T17, T18 | 9.5 | **W07** feedback actions, dry-run trace, revised register, checkpoint tag → `docs/weekly/W07.md` | **M4**: R1–R5 tested, rewrites recorded, dry run produces complete trace; checkpoint tagged | None | Implementation |
| — | Dec 21 – Jan 3 | December break | No planned work | — | 0 | — | — | — | — |
| **8** | Jan 4 – Jan 10 | Freeze the study | T21 final protocol and analysis rules, case/data inventory, run-readiness check, tagged release; T22 analysis scripts built and tested on pilot data | M4 | 9.5 (+2) | **W08** frozen protocol version, readiness checklist, approved deviations → `docs/weekly/W08.md` | Release tagged; no changes to corpus, gate config or analysis rules after this point | None | Methodology; reproducibility |
| **9** | Jan 11 – Jan 17 | Execute final data collection | T23 final runs: P1, P2, P3 × 30 replays per edge (WP9); schema and count validation; failed/missing observations logged; evidence index | Frozen release (T21) | 6.5 (+4) | **W09** run records, raw data, validation results, evidence index → `docs/weekly/W09.md`, `data/raw/final/` | **M5**: 30 valid records per edge per policy; none missing | None | Results (raw evidence) |
| **10** | Jan 18 – Jan 24 | Analyze results and integrate report evidence | T24 metrics, band decomposition, frontier, uniform-resampling bound, success-criteria assessment (WP10); T25 map evidence to the Final Report Guide (Prompt 10) | M5 | 9.5 (+2) | **W10** reproducible analysis outputs, tables/figures, findings, limitations, evidence-to-report map → `docs/weekly/W10.md`, `analysis/` | **M6**: every metric regenerated by script; each criterion assessed | None | Results; discussion |
| **11** | Jan 25 – Jan 31 | Draft and review the final report | T26 full report draft, claim-to-evidence check, clean-environment reproducibility rerun; report-to-slide evidence map | M6 | 10.5 (+2) | **W11** report draft version, claim-check results, rerun result, review actions → `docs/weekly/W11.md` | Complete draft exists; rerun reproduces reported numbers | None | All chapters |
| **12** | Feb 1 – Feb 7 | Revise the report and prepare the final presentation | T27 revise report, verify citations and results, artifact manifest, README; T28 final slides, rehearsal, demo backup | T26 | 11.5 | **W12** revised report, verified citations/results, manifest, slides, rehearsal notes → `docs/weekly/W12.md` | Report passes Final Report Guide audit; rehearsal within time | Slides and rehearsal evidence for formative feedback (per Presentation Guide) | Final report; appendices |
| **13** | Feb 8 – Feb 12 | Present and submit | T29 final presentation, demonstration and defense; submit final report and software/evidence package | T27, T28 | 4.5 (+4) | **W13** final versions, presentation feedback, submission confirmation → `docs/weekly/W13.md` | **M7**: report and package submitted; confirmation retained | **PRESENT completed research** and **SUBMIT final Capstone II report**, software solution package, evidence/reproduction materials and slides | Submission record |

T30 (weekly records, about 0.5 h per week) is included in every week's hours.

## Effort summary [ESTIMATE]

| | Hours |
|---|---|
| Planned task effort, Weeks 1–13 | ≈ 121 |
| Reserved contingency | ≈ 16 |
| **Total** | **≈ 137** (≈ 10.5 per working week) |

Week 3 (17.5 h) is the only week above the 15-hour peak. It front-loads environment work to use Azure credit expiring around November 10. If it overruns, T08's control-edge set moves to the first two days of Week 4 without changing M3.

## Milestone dates

| Milestone (proposal 5.3) | Proposal week (10-week plan) | Remapped due date |
|---|---|---|
| M1 Pinned serving environment | Week 1 | Nov 15 (end of Week 3) |
| M2 Frozen edge corpus | Week 2 | Nov 15 (end of Week 3) |
| M3 Calibration results and premise decision | Week 3 | Nov 22 (end of Week 4) |
| M4 Tested runtime gate and dry run | Week 5 | Dec 20 (end of Week 7) |
| M5 Complete raw data | Week 7 | Jan 17 (end of Week 9) |
| M6 Analysis results | Week 9 | Jan 24 (end of Week 10) |
| M7 Final report and presentation | Week 10 | Feb 12 (Week 13) |

## Commitment-to-week map

| Commitment (proposal 5.12) | Tasks | Weeks |
|---|---|---|
| C01 Evaluator (R1–R5) and calibration harness (C1–C4) implemented and tested | T03, T05, T06, T10, T12–T14, T19 | 3–7 |
| C02 Corpus, control set and gate configuration frozen, documented and tagged | T07, T08, T12, T21 | 3, 4, 8 |
| C03 Protocol executed for P1, P2, P3; uniform-resampling bound computed | T11, T15, T23, T24 | 4, 5, 9, 10 |
| C04 Each success criterion assessed; threats and limitations documented | T24, T26 | 10, 11 |
| C05 Final report and presentation delivered; every number regenerable | T22, T26–T29 | 8, 11–13 |

## Decisions and notes

1. **Serving engine and GPU:** decided in Week 3 (task T05) by testing, before M1 (Nov 15). The options are vLLM on a new Azure NVIDIA T4 VM, llama.cpp/ROCm on the existing Azure AMD V710 VM, or llama.cpp on a local Mac. Each option uses a local serving engine that exposes log-probabilities, as proposal Section 5.6 requires.
2. **Instructor feedback:** no feedback was received on the GRAD 695 proposal. The plan carries the approved proposal forward without changes in scope.
3. **Final presentation:** follows the CISC 699 Presentation Guide, which specifies 15 minutes including a 2-minute demonstration, followed by 5 minutes of questions.
