# Schedule and work plan

The current plan for carrying out the [research proposal](proposal.md), as of December 4, 2026 (week 5). It summarizes the [GitHub issues](https://github.com/sid-ak/CGEE/issues), which stay the authoritative copy: each task issue holds its steps, acceptance check and risks, and each milestone's due date is set on GitHub. The first version of the plan is kept in the [archive](archive/schedule-v1.md).

## Objective

Build the Confidence-Gated Edge Evaluator and its calibration harness, then compare three routing policies on a frozen corpus of 8–12 edge conditions, 30 replays per edge and policy:

- P1: single-shot evaluation.
- P2: confidence-gated evaluation.
- P3: predicate-hardened evaluation.

The study measures repeatability, cost and expressiveness. Decision correctness is out of scope.

## Status

- Done: [T01](https://github.com/sid-ak/CGEE/issues/8), [T02](https://github.com/sid-ak/CGEE/issues/9) and [T04.1](https://github.com/sid-ak/CGEE/issues/70).
- In review: [T03](https://github.com/sid-ak/CGEE/issues/10), [T04](https://github.com/sid-ak/CGEE/issues/11) and [T05](https://github.com/sid-ak/CGEE/issues/12), in [#74](https://github.com/sid-ak/CGEE/pull/74).
- Next: [T06](https://github.com/sid-ak/CGEE/issues/13), the 30-replay smoke test, which also settles the [open question on run-to-run variation](https://github.com/sid-ak/CGEE/issues/13#issuecomment-7422828162).
- Behind schedule: M1, M2 and M3 were due November 15–22 and are not yet met. Their due dates have not been moved.

## Milestones

The acceptance criterion of each milestone is in the proposal's [milestone table](proposal.md#tbl-milestones).

| Milestone | Due | Status |
| --- | --- | --- |
| [M1](https://github.com/sid-ak/CGEE/issues/1): Pinned serving environment | Nov 15 | In progress, overdue |
| [M2](https://github.com/sid-ak/CGEE/issues/2): Frozen edge corpus | Nov 15 | Not started, overdue |
| [M3](https://github.com/sid-ak/CGEE/issues/3): Calibration results | Nov 22 | Not started, overdue |
| [M4](https://github.com/sid-ak/CGEE/issues/4): Tested runtime gate | Dec 20 | Not started |
| [M5](https://github.com/sid-ak/CGEE/issues/5): Complete raw data | Jan 17 | Not started |
| [M6](https://github.com/sid-ak/CGEE/issues/6): Analysis results | Jan 24 | Not started |
| [M7](https://github.com/sid-ak/CGEE/issues/7): Final report and presentation | Feb 12 | Not started |

## Schedule

Weeks follow the term calendar. [T30](https://github.com/sid-ak/CGEE/issues/37), the weekly records, runs every week.

| Week | Dates | Tasks | Milestone or event |
| --- | --- | --- | --- |
| 1 | Oct 26 – Nov 1 | [T01](https://github.com/sid-ak/CGEE/issues/8) | |
| 2 | Nov 2 – Nov 8 | [T01](https://github.com/sid-ak/CGEE/issues/8), [T02](https://github.com/sid-ak/CGEE/issues/9) | |
| 3 | Nov 9 – Nov 15 | [T03](https://github.com/sid-ak/CGEE/issues/10)–[T09](https://github.com/sid-ak/CGEE/issues/16) | M1, M2 |
| 4 | Nov 16 – Nov 22 | [T04.1](https://github.com/sid-ak/CGEE/issues/70), [T10](https://github.com/sid-ak/CGEE/issues/17)–[T12](https://github.com/sid-ak/CGEE/issues/19) | M3 |
| Break | Nov 23 – Nov 29 | | |
| 5 | Nov 30 – Dec 6 | [T13](https://github.com/sid-ak/CGEE/issues/20)–[T16](https://github.com/sid-ak/CGEE/issues/23) | |
| 6 | Dec 7 – Dec 13 | [T16](https://github.com/sid-ak/CGEE/issues/23)–[T18](https://github.com/sid-ak/CGEE/issues/25) | Mid-project presentation, Dec 10 |
| 7 | Dec 14 – Dec 20 | [T18](https://github.com/sid-ak/CGEE/issues/25)–[T20](https://github.com/sid-ak/CGEE/issues/27) | M4 |
| Break | Dec 21 – Jan 3 | | |
| 8 | Jan 4 – Jan 10 | [T21](https://github.com/sid-ak/CGEE/issues/28), [T22](https://github.com/sid-ak/CGEE/issues/29) | Study frozen and tagged |
| 9 | Jan 11 – Jan 17 | [T23](https://github.com/sid-ak/CGEE/issues/30) | M5 |
| 10 | Jan 18 – Jan 24 | [T24](https://github.com/sid-ak/CGEE/issues/31), [T25](https://github.com/sid-ak/CGEE/issues/32), [T31](https://github.com/sid-ak/CGEE/issues/38) (optional) | M6 |
| 11 | Jan 25 – Jan 31 | [T26](https://github.com/sid-ak/CGEE/issues/33) | |
| 12 | Feb 1 – Feb 7 | [T27](https://github.com/sid-ak/CGEE/issues/34), [T28](https://github.com/sid-ak/CGEE/issues/35) | |
| 13 | Feb 8 – Feb 12 | [T29](https://github.com/sid-ak/CGEE/issues/36) | M7 |

## Environment

- Serving: a cloud virtual machine with one NVIDIA A40 GPU, running vLLM and Qwen3.5-9B in bf16 at batch size 1. It is started only for work sessions. The choice and its alternatives are recorded in [T05](https://github.com/sid-ak/CGEE/issues/12).
- Code and records: this repository. Every change goes through a pull request with an automated review and CI, and the documentation is published to this site from `main`.
- Analysis: Python scripts that regenerate every reported number from the raw records.

## Changes from the first plan

- Serving moved from the Azure GPU and the local Mac candidate to a dedicated A40 virtual machine, because the Azure credit expired and the method needs pinned batch size and log-probabilities.
- The model is Qwen3.5-9B, chosen in T05.
- The AI-use log moved to one entry per task ([T04.1](https://github.com/sid-ak/CGEE/issues/70)), and design decisions are written as decision records.
- [T31](https://github.com/sid-ak/CGEE/issues/38), a re-run with a hosted decision model, is an optional stretch task.
- Risks, completion criteria and expected contributions live in the milestone and task issues instead of separate registers.

## Open questions

- Where run-to-run variation comes from: at temperature 0 and batch size 1 the server is fully repeatable, so the replays need a stated source of variation. The analysis and options are on [T06](https://github.com/sid-ak/CGEE/issues/13#issuecomment-7422828162).
- Milestone dates: M1–M3 are overdue, and later milestones may need to move once T06 shows how long calibration takes.
