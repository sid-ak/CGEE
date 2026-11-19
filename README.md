# CGEE: Confidence-Gated Edge Evaluation

Capstone II project (CISC 699, Harrisburg University, Late Fall 2026): measuring and reducing run-to-run routing divergence in Attractor-style coding pipelines.

## Overview

In an Attractor-style pipeline, a language model chooses the next stage by judging edge conditions written in natural language. The same condition, given the same input, can be judged differently from one run to the next, and the divergence goes unrecorded.

The Confidence-Gated Edge Evaluator wraps each edge decision:

1. Evaluate the condition once and read the probability of the deciding token.
2. Accept the decision when that probability lies outside a calibrated uncertainty band.
3. Resample a bounded number of times and resolve by majority when it lies inside the band.
4. Escalate to a typed predicate or human review when the vote does not settle.
5. Write every outcome to a trace log.

The study compares three routing policies on a frozen corpus of 8–12 real edge conditions, 30 replays per edge and policy:

- P1: single-shot evaluation.
- P2: confidence-gated evaluation.
- P3: predicate-hardened evaluation.

The measured constructs are repeatability, cost and expressiveness. Decision correctness is out of scope.

## Planning

- [Individual research work plan v1](docs/planning/IndividualWorkPlan_v1.md)
- [13-week schedule v1](docs/planning/13WeekSchedule_v1.md)

Every task (T01–T31), milestone (M1–M7), completion criterion (C01–C05), expected contribution (K01–K03), risk (R1–R10) and weekly record (W01–W13) in the plan is tracked as a GitHub issue under the same ID. Tasks are sub-issues of the milestone they feed, and weekly records are sub-issues of T30.

## Status

Repository initialized November 19, 2026. Installation and reproduction steps are added as the components are built.
