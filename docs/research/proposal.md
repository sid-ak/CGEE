# Research proposal

The research proposal this project carries out, dated October 2, 2026. It is reproduced in full, without its title page and acknowledgments. The plan as it is being executed lives in the [GitHub issues](https://github.com/sid-ak/CGEE/issues).

## AI Use Disclosure

I prepared this proposal with the assistance of an AI model, Claude (Anthropic), used through the Claude application. I disclose its use here following guidance on the responsible use of AI.

Purposes. I used the model to support literature searching and screening, to summarize candidate sources, to conduct the targeted prior-art check reported in Section 2.9, to draft and edit prose in all chapters under my direction, to generate the figures and the scripts that produce them, and to assemble and format this document from its source files.

Verification. Every cited source was opened at its landing page, abstract or full text before I cited it, and each claim drawn from it was checked against that text. A verification log records the level at which each source was checked and the claims confirmed. I removed claims that could not be confirmed rather than citing them. Figures showing illustrative or placeholder values are labeled as such in their captions.

Responsibility. I defined the research problem, made the design and methodological decisions, reviewed and edited every chapter, and take full responsibility for the content. I provided no confidential, proprietary or personal data to the model.

Distinction from the study. The LLM whose edge decisions are studied in the execution phase is a separate, locally served model and is part of the system under study, not a writing aid.

## Abstract

Attractor-style coding pipelines route work between phases using edge conditions written in natural language and judged by a large language model (LLM). Each transition rests on a single model call whose confidence is not read and whose decision is not recorded, so two runs of the same workflow can take different paths without detection. Research on LLM judges shows that their decisions vary between runs, most strongly on close calls and even at temperature zero, and that part of this variation originates in the serving infrastructure. Orchestration research responds by replacing natural-language conditions with typed predicates, at a cost in expressiveness that has been argued but not measured.

This proposal presents the Confidence-Gated Edge Evaluator, a runtime mechanism that accepts confident edge decisions after one call, re-evaluates uncertain decisions a bounded number of times, escalates decisions that do not settle to a typed predicate or human review, and records every outcome. Its uncertainty band, resample count and settlement margin are fitted offline, above a measured serving-stack noise floor. A targeted prior-art check found precedents for confidence-adaptive resampling and accept-or-escalate gating, but no study that applies them to workflow edge decisions with repeatability as the objective.

The planned evaluation compares single-shot, confidence-gated and predicate-hardened routing on a frozen corpus of 8–12 real edge conditions, with 30 replays per edge and policy on one locally served model. It measures consistency, cost and expressiveness against pre-specified success criteria. A ten-week execution plan sets out the work, milestones and risks. The expected contribution is evidence: a first measurement of edge-decision repeatability in a graph-structured coding pipeline, a test of whether the trade-off between expressive and deterministic edges is forced, and a calibration protocol that separates semantic ambiguity from serving-stack noise.

Keywords: LLM-as-a-judge, agent orchestration, edge conditions, reproducibility, inference nondeterminism, selective resampling, software factories

## List of Abbreviations and Acronyms

| Abbreviation | Meaning |
|--------------|-------------------------------------------------------|
| A2 | Research topic: Natural-Language Edge Semantics and Deterministic Agent Execution |
| AI | Artificial intelligence |
| API | Application programming interface |
| C1–C4 | Calibration-layer components: edge corpus, replay runner, noise floor and threshold fitting |
| DAG | Directed acyclic graph |
| DR | Data requirement |
| EQ1–EQ4 | Evaluation questions |
| ER | Evaluation requirement |
| FR | Functional requirement |
| GPU | Graphics processing unit |
| JSON | JavaScript Object Notation |
| k | Number of re-evaluations of an uncertain decision |
| LLM | Large language model |
| M1–M7 | Execution milestones |
| N | Number of replays per edge and policy |
| p | Probability of the deciding token, read from the evaluation call |
| P1 | Single-shot policy: one call per transition |
| P2 | Confidence-gated policy: the proposed mechanism |
| P3 | Predicate-hardened policy: edge conditions rewritten as typed predicates |
| QR | Quality requirement |
| R1–R5 | Runtime-layer components: single evaluation, confidence gate, bounded resampler, escalation handler and trace log |
| SQ1–SQ5 | Supporting research questions |
| WP1–WP12 | Execution work packages |

## Glossary of Key Terms

| Term | Definition |
|-------------------|-------------------------------------------------------|
| Attractor | StrongDM's non-interactive coding agent, which runs work as a graph of phases connected by edges; the reference architecture for this proposal |
| Calibration | The offline process that replays edges, measures the noise floor and fits the gate configuration |
| Control edge | An unambiguous edge condition used to measure serving-stack noise rather than semantic ambiguity |
| Edge condition | A natural-language statement, judged by an LLM, that decides which edge a pipeline follows after a phase completes |
| Escalation | Handing a decision that does not settle to a typed predicate, where one exists, or to human review |
| Expressiveness coverage | The share of the edge corpus that a routing policy can state without changing an edge condition's meaning |
| Flip rate | The share of replay pairs, for one edge under one policy, that route differently; zero means every replay took the same route |
| Frozen snapshot | A recorded upstream pipeline state, hashed and reused unchanged across replays |
| Gate configuration | The fitted band boundaries, resample count k and settlement margin, with the model and serving configuration for which they were fitted |
| Noise floor | The flip rate observed on control edges, attributed to the serving stack rather than to the edge condition |
| Replay | One evaluation of an edge on its frozen snapshot under a given policy |
| Routing divergence | Two runs of the same pipeline state taking different edges |
| Serving stack | The inference engine, hardware and configuration, including batch size, that run the model |
| Settlement margin | The minimum vote margin among k re-evaluations for a decision to be accepted rather than escalated |
| Typed predicate | A machine-checkable condition over structured pipeline state, used in place of a natural-language edge condition |
| Uncertainty band | The calibrated range of p, initially 0.1 to 0.9, within which a decision is treated as uncertain and re-evaluated |

## 1. Introduction and Problem Definition {#ch1}

### 1.1 Background and Context

Software engineering is changing in how work is divided between people and automated systems. In AI-enabled development, coding agents increasingly perform implementation and repair, while people define the specifications, scenarios, constraints and validation methods that direct those agents [[1]](#ref-ejnioui2026topics). Specifically, non-interactive "software factories" aim to carry a specification to working software without a human writing or reviewing the code. StrongDM's AI team operates such a factory under two explicit rules: code must not be written by humans, and code must not be reviewed by humans [[2]](#ref-willison2026). In place of human review, the team validates behavior with end-to-end scenarios run against behavioral clones of the third-party services its software depends on, such as Okta, Jira, Slack and Google Drive [[2]](#ref-willison2026).

Attractor is StrongDM's non-interactive coding agent and the reference architecture for this proposal. It composes models, prompts and tools into a graph-structured pipeline in which nodes are phases of work, such as Implement, Identify, Optimize and Validate, forming what StrongDM calls a generative software development life cycle (SDLC) [[3]](#ref-strongdm_attractor). The edges between nodes determine which phase runs next. StrongDM states that these edges "are expressed in natural language and evaluated by the LLM," where LLM denotes a large language model, and gives conditions such as "Proceed once a bottleneck is identified" as examples [[3]](#ref-strongdm_attractor). [Figure 1.1](#fig-edges) illustrates a pipeline of this kind.

<figure id="fig-edges" markdown>
![Figure 1.1](figures/fig1_1_edges.png)
<figcaption markdown>Figure 1.1. Example natural-language edge conditions between phases of an Attractor-style coding pipeline. The phase names and conditions are illustrative.</figcaption>
</figure>

This arrangement changes the nature of a quality gate. In a conventional pipeline, the gate between phases is typically a test or a rule that returns the same result whenever it runs on the same input. In an Attractor-style pipeline, the gate is a model's judgment about whether a natural-language condition has been met. That judgment introduces a new source of nondeterminism into the development process itself, at the point where the pipeline decides what happens next.

An illustrative scenario, based on the components of StrongDM's documented factory [[2]](#ref-willison2026), makes the setting concrete. A pipeline updates access-management software so that a departing contractor loses access to every connected service. After the implementation phase, a model judges whether the change is complete enough to proceed. In one run, the model judges the change complete and the pipeline ships it. In a second run on identical input, the model judges the change incomplete and the pipeline loops back for further work. Neither run records why the decision differed. StrongDM has not reported such an incident. The scenario only combines documented components to show how a single unrecorded judgment can split two otherwise identical runs, as summarized in [Figure 1.2](#fig-divergence).

<figure id="fig-divergence" markdown>
![Figure 1.2](figures/fig1_2_divergence.png)
<figcaption markdown>Figure 1.2. The same transition judged twice. Identical pipeline state, edge condition and model produce different routes, and nothing records that the divergence occurred.</figcaption>
</figure>

### 1.2 Project Domain

Open research problems in AI-era software factories have been organized into three areas: principles, techniques and attractors [[1]](#ref-ejnioui2026topics). This proposal belongs to Area III, Attractors, and addresses topic A2, Natural-Language Edge Semantics and Deterministic Agent Execution. The research topics document states the A2 research problem as follows: natural-language edge conditions "are expressive but may be ambiguous, inconsistent, model-dependent, or difficult to audit. This creates tension between flexible AI orchestration and deterministic software engineering control" [[1]](#ref-ejnioui2026topics).

The proposal is deliberately separated from the two neighboring topics. Topic A1 concerns how a development life cycle should be represented as an executable graph; this proposal takes the graph as given. Topic A3 concerns the use of satisfaction scores to decide when a pipeline has converged; this proposal concerns the reliability of individual transition decisions inside the graph. The unit of study is therefore a single edge decision, and the central concern is whether that decision is repeatable.

### 1.3 Research or Practice Gap

Attractor's product page lists "deterministic given the same inputs" among the system's key properties [[3]](#ref-strongdm_attractor). The Attractor specification supports this claim for the routing engine. After a node completes, the engine selects the next edge through a fixed priority order over condition expressions, preferred labels, suggested next nodes, edge weights and a lexical tiebreak [[4]](#ref-strongdm_spec). The inputs to that procedure, however, include an outcome produced by the node's handler, which may be an LLM, and that outcome carries the status and the preferred next edge [[4]](#ref-strongdm_spec). Routing is therefore deterministic only given an identical outcome. Whether the model produces the same outcome when the same pipeline state is evaluated again is neither specified nor checked. The companion benchmark, attractorbench, evaluates whether coding agents can implement a natural-language specification, and its maintainers state that run-to-run variability has not yet been characterized [[5]](#ref-strongdm_bench).

Two bodies of research approach this question without answering it. Evaluation research shows that LLM judges disagree with themselves on identical input. Haldar and Hockenmaier [[6]](#ref-haldar2025) report low intra-rater reliability, with ratings that become "almost arbitrary in the worst case," and Lau [[7]](#ref-lau2026) reports substantial score variability across five models despite expectations of stability at temperature zero. Ayyagari [[8]](#ref-ayyagari2026) reports per-item verdict flip rates of roughly 5% on average, and about 40% on close-call items, for judges held at temperature zero. These studies, however, measure scoring and ranking tasks rather than control-flow decisions inside a pipeline. Agent research has begun to measure repeatability within multi-step pipelines. Specifically, Yagubyan [[9]](#ref-yagubyan2026) measures whether agents select the same tools, in the same order and with the same arguments, across repeated identical invocations. That work concerns tool calls rather than routing decisions and does not propose a mitigation.

Orchestration research approaches the problem from the opposite direction. GraphBit replaces model-driven routing, which its authors associate with "hallucinated routing, infinite loops, and non-reproducible execution," with conditional control flow over structured state predicates [[10]](#ref-sarker2026). Wei [[11]](#ref-wei2026) frames the same move as a design choice that trades some expressiveness for controllability and verifiability, and describes the work as a position paper without empirical results. In both cases, the unreliability of natural-language routing is assumed rather than measured.

The gap is therefore specific. No documented study measures the run-to-run repeatability of LLM-judged edge decisions in a graph-structured coding pipeline, separates that variability from noise introduced by the serving infrastructure, or tests whether the trade-off between expressive natural-language edges and typed predicates is forced. As a result, the choice between the two is currently made without data. The gap is also current. Purpose-built decision models are now being offered for this kind of routing, with vendor claims that they return "similar answers for similar inputs" [[12]](#ref-typesafe2026), but such claims have not been independently measured. A targeted prior-art check, conducted at a reviewer's request and documented in Section 2.9, supports this statement of the gap and identifies the closest related work.

### 1.4 Problem Statement

Teams that run Attractor-style, non-interactive coding pipelines cannot determine whether an LLM-judged transition will route the same way when the same pipeline state is evaluated again. Each transition receives a single model call, the model's confidence in that call is not read, and the decision is not recorded in a form that would reveal disagreement across runs. As a result, two runs of an identical workflow can take different paths without detection.

The consequences depend on which way a misjudged transition falls. If an incomplete change is allowed through, the resulting defect may surface only after delivery, where it is typically far more expensive to correct. Boehm and Basili [[13]](#ref-boehm2001) describe post-delivery fixes as often 100 times more expensive than fixes made during requirements and design, while noting that the factor is closer to 5:1 for small, noncritical systems. If an acceptable change is sent back instead, the pipeline spends compute on repair loops that a second run might have skipped.

The contributing condition is structural. The routing engine is deterministic, but the judgment that feeds it is a single sample from a model whose output can vary between runs, and nothing in the pipeline measures or responds to that variation. This proposal addresses one aspect of the problem: the repeatability of individual edge decisions, and whether that repeatability can be improved without giving up natural-language edge conditions.

### 1.5 Research Question

The main research question is:

> Can confidence-gated edge evaluation reduce run-to-run routing divergence below that of single-shot evaluation, while retaining the expressiveness that typed predicates lose, at a cost well below that of resampling every transition?

Confidence-gated edge evaluation refers to the mechanism proposed in Chapter 3. Each edge is evaluated once, and the probability of the deciding token is read from the same call. Decisions that fall outside a calibrated band of uncertainty are accepted at no additional cost. Decisions inside the band are re-evaluated a bounded number of times and resolved by majority, and decisions that remain split are escalated to a typed predicate or to human review.

### 1.6 Supporting Questions

Five supporting questions decompose the main question:

1. Operationalizing determinism. How should the determinism of a single edge decision be measured: as an identical route on every replay, or as agreement above a stated threshold?
2. Separating ambiguity from noise. Can disagreement caused by ambiguity in an edge condition be separated from variation introduced by the serving stack, such as batch-size-dependent numerical effects?
3. Locating unstable decisions. Does the probability of the deciding token identify the decisions that flip, so that instability concentrates inside the uncertainty band rather than spreading evenly across all transitions?
4. Defining auditability. What level of agreement across repeated evaluations is sufficient for an edge decision to be treated as auditable?
5. Measuring the cost of restriction. How much expressiveness is lost when natural-language edge conditions are rewritten as typed state predicates?

### 1.7 Purpose of the Proposed Work

The purpose of the proposed work is to design, build, calibrate and evaluate a runtime mechanism that makes LLM-judged edge decisions repeatable and auditable while preserving natural-language edge conditions. Specifically, the work will:

- design the Confidence-Gated Edge Evaluator, a component that wraps each edge evaluation in an Attractor-style pipeline;
- develop an offline calibration harness that fits the mechanism's thresholds above a measured serving-stack noise floor;
- compare three routing policies (single-shot, confidence-gated and predicate-hardened) on a common corpus of real edge conditions; and
- report the outcome, including a null result if the trade-off between expressiveness and determinism proves to be forced.

The work follows the design science paradigm, in which an artifact is built to address an identified problem and is then evaluated for its utility [[14]](#ref-hevner2004).

### 1.8 Significance of the Proposed Work

The work is expected to benefit practitioners who run agent pipelines in which an LLM decides transitions, including small teams adopting non-interactive software factories, and maintainers of benchmarks and tooling who need a reproducible baseline for comparing pipeline variants. Unrecorded routing divergence affects several roles at once:

- engineers, who cannot reproduce a failure that a second run does not repeat;
- the teams paying for compute, when repair loops run that a second run would have skipped;
- customers, whose access and security depend on the decision being right; and
- auditors, who have no record from which to tell a judgment apart from chance.

The last concern reflects a broader question about software that is built and tested by agents, where the same class of technology that writes the code also decides whether the code works [[15]](#ref-codex2026).

For research, the expected contribution is evidence rather than a new algorithm. Confidence-based selective resampling and escalation have clear precedents in adaptive self-consistency and in selective evaluation with LLM judges [[16]](#ref-aggarwal2023), [[17]](#ref-jung2025), and threshold gates have recently been applied inside agentic coding to veto low-confidence actions [[18]](#ref-grotov2026). The proposed work is expected to provide:

- the first documented measurement of edge-decision repeatability in a graph-structured coding pipeline;
- an empirical test of whether the expressiveness-versus-determinism trade-off between natural-language edges and typed predicates is forced; and
- a calibration protocol that separates semantic ambiguity from serving-stack noise.

The work is also characteristic of software engineering in the era of AI, and of graduate-level study. In a conventional pipeline, the gate is a test that behaves the same way every time. Here, the gate is a model's judgment, a source of nondeterminism that software engineering does not yet measure in a standard way. Answering the research question requires a controlled experiment with frozen inputs, repeated trials, a measured noise floor and agreement statistics, rather than the construction of a tool alone.

### 1.9 Scope

The proposed work includes:

- Pipelines: Attractor-style, graph-structured coding pipelines, with the Attractor specification as the reference architecture.
- Edge conditions: 8–12 real natural-language edge conditions harvested from the Attractor specification and from public Attractor-style graph specifications, each paired with one frozen upstream pipeline state.
- Model: one locally served LLM with a pinned version and serving configuration. A hosted decision model may be added only as an optional stretch comparison.
- Policies: three routing policies (single-shot, confidence-gated and predicate-hardened), with uniform resampling of every transition computed analytically as a cost bound.
- Measures: the repeatability, cost and expressiveness of edge decisions, using approximately 30 replays per edge condition per policy.

### 1.10 Delimitations

- The work will not evaluate whether edge decisions are correct. It measures repeatability only, and a consistent decision can still be consistently wrong.
- The work will not re-execute full pipelines end to end. Frozen state snapshots isolate the edge decision from upstream variation.
- The work will not deploy any pipeline to production or run against a live orchestration system.
- The work will not evaluate every model, agent or orchestration framework, and will not claim generalization beyond the studied model, serving configuration and edge corpus.
- The work will not use confidential or proprietary code. Only public specifications and synthetic or seeded repositories will be used.

### 1.11 Assumptions

- The local serving stack will expose token log-probabilities for each edge decision.
- Edge conditions drawn from public specifications are representative enough of practice to indicate the direction of an effect.
- Within a pinned serving configuration, the noise floor measured on control edges will remain stable for the duration of data collection.
- LLM outputs will vary between runs, and their behavior must be measured rather than assumed.
- The open-source tools required for local serving and analysis will remain available during the execution phase.

### 1.12 Constraints

- Time: the work must be completed within one ten-week execution term.
- Computing resources: the evaluation is sized for a single GPU workstation or a modest cloud instance, with approximately 2,600 inference calls planned.
- Model access: hosted model APIs often do not expose log-probabilities or allow control of batch size, so the primary model must be served locally. This limits which models can be studied.
- Corpus: each edge condition requires a hand-built state snapshot and a manual attempt at a typed-predicate rewrite. This, together with the limited number of public Attractor-style specifications, caps the corpus size.
- Participants: the study involves no human participants. Manual judgments, such as whether a predicate rewrite preserves an edge's meaning, are made by the researcher and must be documented for review.

### 1.13 Organization of the Report

- Chapter 2 reviews the literature on LLM judge consistency, inference nondeterminism, graph orchestration and restricted output formats, documents the prior-art check, and establishes the foundation for the proposed solution.
- Chapter 3 presents the Confidence-Gated Edge Evaluator, its runtime and calibration layers, and its requirements and design rationale.
- Chapter 4 describes the evaluation design, metrics, data collection and analysis plan.
- Chapter 5 sets out the execution plan, including milestones, resources and risks.
- Chapter 6 summarizes the expected contributions and the readiness of the work to proceed.

### 1.14 Chapter Summary

This chapter introduced the setting of the proposed work: non-interactive, graph-structured coding pipelines in which an LLM judges whether each transition should fire. The routing engine in such pipelines is deterministic, but the model judgment that feeds it is not measured, recorded or controlled, so identical runs can diverge without detection. Existing research measures judge inconsistency on scoring tasks and agent inconsistency on tool calls, while orchestration research replaces natural-language routing without measuring it. The proposed work will measure edge-decision repeatability directly and will test whether a confidence-gated mechanism can improve it without giving up natural-language conditions. [Table 1.1](#tbl-trace1) summarizes how the elements of this chapter connect.

| Element | Statement | Developed in |
|------|----------------|-------|
| Gap | No documented study measures the run-to-run repeatability of LLM-judged edge decisions in a graph-structured coding pipeline, or tests whether the expressiveness-versus-determinism trade-off is forced. | Sections 1.3, 2.9 and 2.11 |
| Problem | Teams cannot tell whether an LLM-judged transition will route the same way twice; identical runs can diverge without detection. | Section 1.4 |
| Main question | Can confidence-gated edge evaluation reduce routing divergence below single-shot evaluation, retain expressiveness and cost well below uniform resampling? | Sections 1.5 and 4.3 |
| Supporting questions | Determinism measure, ambiguity versus serving noise, location of unstable decisions, auditability threshold, cost of restriction. | Sections 1.6 and 4.3 |
| Scope | 8–12 real edges, one pinned local model, three policies, repeatability only. | Sections 1.9 to 1.12 |
| Expected contribution | First documented measurement of edge-decision repeatability; empirical test of the trade-off; calibration protocol separating ambiguity from serving noise. | Sections 1.8 and 6.4 |

<p class="table-caption" id="tbl-trace1" markdown>Table 1.1. Traceability from gap to expected contribution for Chapter 1.</p>

## 2. Literature Review and Foundation {#ch2}

### 2.1 Introduction

This chapter reviews the literature that bears on the repeatability of LLM-judged edge decisions in graph-structured coding pipelines. The review is organized around a single observation that emerged during the search: the two bodies of work closest to the problem rarely meet. Evaluation research measures how consistently LLMs judge, but on scoring and ranking tasks without workflow context. Orchestration research replaces natural-language transitions with structured predicates, but asserts rather than measures the reliability of what it replaces.

Section 2.2 documents the search strategy. Sections 2.3 to 2.6 synthesize four themes: judge decision consistency, inference nondeterminism, graph orchestration and agent reproducibility, and restricted conditions with aggregation and selective evaluation. Section 2.7 covers the methods, benchmarks and frameworks relevant to measurement. Section 2.8 compares existing approaches, and Section 2.9 reports the prior-art check for the proposed mechanism. Sections 2.10 to 2.13 state the limitations of existing work, the refined gap, the foundation for the proposed solution and its design implications.

### 2.2 Literature Search Strategy

The primary search was conducted between 21 and 24 July 2026 and was organized around four keyword sets, one per anticipated theme:

- Judge consistency: LLM-as-judge consistency; intra-rater reliability; repeated-run evaluation variance; judge self-inconsistency.
- Determinism and nondeterminism: LLM inference nondeterminism; temperature-zero reproducibility; batch invariance; deterministic decoding.
- Graph workflow routing: agent workflow orchestration; graph-based software development workflows; natural-language workflow conditions; hallucinated routing; autonomous coding pipelines.
- Restricted condition formats: constrained decoding; structured output schemas; self-consistency sampling; the expressiveness and controllability trade-off.

Sources were drawn from arXiv (cs.SE, cs.AI and cs.CL), Google Scholar with backward and forward citation chasing, the ACM Digital Library, IEEE Xplore, ScienceDirect, and primary tool documentation and benchmark repositories. Sources were included if they were published in 2023 or later (unless foundational to the method); addressed decision consistency, workflow routing, determinism or agreement measurement; were peer reviewed or came from an authoritative technical organization or primary specification; and reported a method, framework, benchmark, metric or empirical finding. Blog posts or vendor material without method, data or specification detail, general capability claims with no link to software engineering, prompt-engineering advice without measurement, and superseded pre-2023 evaluation work were excluded.

The search screened 189 results and retained 18 sources, as summarized in [Table 2.1](#tbl-search). On 1 October 2026, a targeted prior-art check was added to establish whether the proposed mechanism had already been explored; its method and results are reported in Section 2.9. Because a large share of the relevant work appeared in 2025 and 2026, many sources are arXiv preprints. They are used for what they measured, and claims that depend on a single preprint are treated as starting points to be checked by the proposed calibration rather than as settled findings.

| Date | Source | Query focus | Screened | Retained |
|------|-----------|-------------------------|------|------|
| 21 Jul 2026 | Google Scholar, arXiv | LLM-as-judge consistency across repeated runs | 41 | 4 |
| 21 Jul 2026 | arXiv | Inference nondeterminism, temperature zero, batch invariance | 28 | 3 |
| 22 Jul 2026 | arXiv, ACM DL | Agent workflow orchestration and natural-language routing reliability | 35 | 4 |
| 22 Jul 2026 | arXiv, IEEE Xplore | Constrained decoding and structured output consistency | 26 | 2 |
| 23 Jul 2026 | Google Scholar | Inter-rater reliability and Krippendorff's alpha for repeated sampling | 22 | 1 |
| 23 Jul 2026 | arXiv, benchmark pages | Autonomous coding agent benchmarks and reproducibility | 31 | 1 |
| 24 Jul 2026 | GitHub, tool documentation | Attractor specification and attractorbench | 6 | 2 |
| 24 Jul 2026 | Backward citation chase | Cross-trial consistency, hallucinated routing, expressiveness | 0 | 1 |
| Total | | | 189 | 18 |
| 1 Oct 2026 | arXiv, ACL Anthology, ICLR, MDPI | Prior-art check: adaptive sampling, selective evaluation, gating, agent reproducibility | 16 searches | 14 related works |

<p class="table-caption" id="tbl-search" markdown>Table 2.1. Literature search log.</p>

### 2.3 Theme 1: Judge Decision Consistency

A consistent finding across recent evaluation research is that an LLM acting as a judge does not reliably agree with itself. Haldar and Hockenmaier [[6]](#ref-haldar2025) measured intra-rater reliability by presenting identical inputs to LLM judges across repeated runs and found it low enough that individual ratings can become "almost arbitrary in the worst case," usable only with aggregation. Lau [[7]](#ref-lau2026) extended the observation across five models on enterprise question-answer pairs and reported substantial variability despite expectations of stability at temperature zero, with lower temperature helping some models but having limited or inconsistent effects on others. Tamba [[19]](#ref-tamba2026) found the same pattern in safety grading: evaluation harnesses often leave temperature unspecified, and even with temperature pinned to zero, one to two of seven borderline items remained non-reproducible across 690 calls.

Two studies sharpen where this inconsistency is located. Gupta and Kumar [[20]](#ref-gupta2026) showed that aggregate statistics can hide it: transitivity violations occurred at aggregate rates of only 0.8% to 4.1%, yet 33% to 67% of documents showed at least one directed three-cycle in the judge's preferences. Ayyagari [[8]](#ref-ayyagari2026) reported that judges held at temperature zero flipped their verdicts on roughly 5% of items on average but on about 40% of close-call items, which are the items that decide rankings. Together, these results suggest that inconsistency is not spread evenly. It concentrates on the decisions closest to a boundary, and it is invisible in pooled agreement figures.

Software engineering has its own version of the problem. Zhao, Esmaeili and Fard [[21]](#ref-zhao2026) audited LLM judges on code generation, repair and test generation tasks and found that "judge decisions are highly sensitive to prompt biases even when the underlying code snippet is unchanged," with effects large enough to change task-level conclusions. This finding matters for edge conditions, whose wording is itself a prompt.

The common limitation of this theme is the task. Every study above measures scoring, ranking or grading. None measures a binary control-flow decision whose outcome changes what a pipeline does next. The theme therefore establishes that single-shot LLM judgments are unstable and that instability concentrates near decision boundaries, but it does not establish how often a routing decision flips inside a pipeline.

### 2.4 Theme 2: Inference Nondeterminism

A second body of work explains why a model can disagree with itself even when sampling is nominally deterministic. Thinking Machines Lab [[22]](#ref-he2025) identified the lack of batch invariance in inference kernels as the primary cause: kernels produce slightly different results depending on batch size, and because server load varies, the batch size of any given request varies with it. In their experiment, 1,000 identical temperature-zero requests to a large model produced 80 unique completions, while batch-invariant kernels made all 1,000 identical, at a throughput cost.

Fu et al. [[23]](#ref-fu2026) examined the same phenomenon at the level of token probabilities rather than generated text. They found that the effects of nondeterminism are significant for token probabilities between 0.1 and 0.9 and much smaller near 0 or 1, and suggested that the impact can be estimated from a single inference by inspecting token-level probabilities. Messina and Scotta [[24]](#ref-messina2026) formalized the residual randomness as a "background temperature," the effective temperature induced by the inference environment at nominal temperature zero, and proposed an empirical protocol to estimate it.

For this proposal, the theme has two consequences. First, some run-to-run disagreement is caused by the serving stack rather than by the meaning of an edge condition, so any measurement of edge repeatability must separate the two. Second, serving-stack noise acts most strongly on decisions whose deciding probability is already near the middle of the range. A decision at a probability of 0.97 is unlikely to change; one at 0.51 can flip. The limitation is that this work analyzes tokens and completions, not the downstream effect on a workflow.

### 2.5 Theme 3: Graph Orchestration and Agent Reproducibility

Orchestration research has largely responded to unreliable model-driven control flow by removing the model from routing. GraphBit [[10]](#ref-sarker2026) associates prompted orchestration with "hallucinated routing, infinite loops, and non-reproducible execution" and replaces it with an engine-governed directed acyclic graph over structured state predicates, reporting 67.6% accuracy on GAIA tasks, zero framework-induced hallucinations and 11.9 ms of latency overhead. Wei [[11]](#ref-wei2026) frames agent execution in scheduler-theoretic terms and, after surveying 70 systems, proposes explicit graphs whose design choices "trade some expressiveness for controllability, verifiability, and implementability," while stating that the work is a position paper without empirical results. Rosen and Rosen [[25]](#ref-rosen2026) take a similar route with execution lineage, a directed acyclic graph of artifact-producing computations with identity-based replay, and Wahi [[26]](#ref-wahi2026) argues that self-improving agent loops need deterministic guardrails in which a mechanical rejection always overrides an LLM approval.

Not all evidence favors more orchestration. Dennis et al. [[27]](#ref-dennis2026) compared external orchestration frameworks with in-context prompting on procedural tasks and found that the orchestrated system failed on 24%, 9% and 17% of conversations in three domains, compared with 11.5%, 0.5% and 5% for the in-context baseline. Yang and Zhu [[28]](#ref-yang2026) model the design of LLM-enabled workflows as an explicit trade-off between latency, reliability and cost. These results indicate that rigid structure has costs of its own and that reliability is something to be purchased deliberately, not assumed.

Agent research has also begun to measure reproducibility directly. Yagubyan [[9]](#ref-yagubyan2026) measured whether agents select the same tools, in the same order and with the same arguments, across repeated identical invocations of multi-step tool-calling pipelines. This is the closest existing measurement to the one proposed here, but it concerns tool calls rather than routing decisions and proposes no mitigation. Finally, the Attractor specification itself defines a deterministic edge-selection procedure over an outcome that an LLM handler may produce [[4]](#ref-strongdm_spec), and its benchmark maintainers have not yet characterized run-to-run variability [[5]](#ref-strongdm_bench).

The pattern across this theme is consistent. Structured orchestration is presented as the remedy for unreliable natural-language routing, but none of these works measures how unreliable the natural-language baseline actually is, or what is lost when it is replaced.

### 2.6 Theme 4: Restricted Conditions, Aggregation and Selective Evaluation

A fourth line of work stabilizes model outputs without removing the model. Constrained decoding restricts what a model can emit. Geng et al. [[29]](#ref-geng2025) evaluated six constrained-decoding frameworks on JSONSchemaBench, a benchmark of 10,000 real-world JSON schemas, across efficiency, coverage of constraint types and output quality. Constrained decoding makes an edge decision well formed, but schema compliance is a different property from repeatability: a decision can be valid and still change between runs.

Aggregation is the second approach. Self-consistency samples several reasoning paths and takes the majority answer, improving accuracy over a single greedy decode [[30]](#ref-wang2023). Structured self-consistency combines schema validation with structure-aware voting, pruning invalid outputs before voting over canonicalized forms [[31]](#ref-xu2026). Aggregation, however, multiplies inference cost, and a majority vote reports an answer while hiding the disagreement that produced it.

A third approach spends additional inference only where it is needed. Adaptive-Consistency stops sampling once agreement is sufficient, reducing the sample budget by up to 7.9 times with an average accuracy loss below 0.1% [[16]](#ref-aggarwal2023). Reliability-aware adaptive self-consistency resolves confident cases from a single response and accumulates further samples only when needed, reporting up to 70% lower inference cost [[32]](#ref-kim2026). Selective evaluation applies the same logic to judges: Trust or Escalate estimates judge confidence, trusts confident verdicts and escalates the rest to stronger judges or abstains [[17]](#ref-jung2025); Judge, Retrieve, or Abstain calibrates uncertainty thresholds that route a judge from parametric judgment to retrieval to abstention [[33]](#ref-badshah2026); and SURE uses agreement across repeated scoring to send low-certainty grades to human reviewers [[34]](#ref-korthals2026). LLM cascades such as FrugalGPT escalate from cheaper to stronger models when a scorer's confidence is low [[35]](#ref-chen2023). Within agentic coding, a draft-model gate scores an agent's action before execution and vetoes it below a calibrated threshold [[18]](#ref-grotov2026).

Two recent studies qualify the value of repeated sampling. VStress found that repeated verifier calls help only when they contribute new information, and that repeats of the same model contributed the least conditional information of the channels studied [[36]](#ref-hu2026). Kohli [[37]](#ref-kohli2026) found that a panel of nine judges from seven model families carried roughly two independent votes' worth of information because their errors were correlated. A majority vote over resamples of one model should therefore not be expected to behave like a vote among independent judges.

The limitation of this theme is its objective. These methods optimize accuracy, agreement with humans or cost on reasoning, grading and question-answering tasks. None targets the run-to-run repeatability of workflow routing, and none calibrates its thresholds against measured serving-stack noise.

### 2.7 Relevant Methods, Benchmarks and Frameworks

Several established methods and benchmarks inform how repeatability can be measured and evaluated:

- Agreement statistics. Krippendorff's alpha generalizes inter-rater agreement to any number of raters. Values of 0.80 or above are generally considered satisfactory, and values from about 0.67 to 0.79 are often treated as the lower bound for tentative conclusions [[38]](#ref-marzi2024). These thresholds offer a defensible reference for when an edge decision can be treated as auditable, with the caveat that repeated runs of one model are not independent raters.
- Flaky-test research. Software engineering already studies tests whose outcomes are nondeterministic with unchanged code. Luo et al. [[39]](#ref-luo2014) analyzed 201 commits that fixed flaky tests across 51 open-source projects and classified root causes such as asynchronous waits, concurrency and test-order dependency. This work provides the software engineering precedent for treating rerun disagreement as a defect class to be detected and attributed.
- Selective prediction. Selective classification formalizes a reject option, in which a model abstains when its confidence is too low, trading coverage for risk [[40]](#ref-geifman2017). The proposed escalation path is an instance of this pattern applied to routing.
- Process-oriented benchmarks. RigorBench evaluates autonomous coding agents on process discipline rather than outcomes alone and reports that structured process discipline improved process quality scores by an average of 41% and outcome correctness by 17% [[41]](#ref-madiraju2026). attractorbench, by contrast, evaluates whether agents implement a specification, not whether routing is repeatable [[5]](#ref-strongdm_bench).
- Design science research. Design science provides the method frame for building an artifact to address an identified problem and then evaluating its utility [[14]](#ref-hevner2004).

### 2.8 Comparison of Existing Approaches

[Table 2.2](#tbl-compare) compares the main families of existing work by the problem each addresses, the method used, its main strength and its limitation with respect to the proposed work.

| Approach | Problem addressed | Method | Strength | Limitation for this proposal |
|--------------|----------------|----------------|----------------|------------------|
| Repeated-run judge studies [[6]](#ref-haldar2025), [[7]](#ref-lau2026), [[8]](#ref-ayyagari2026), [[19]](#ref-tamba2026) | Judge self-inconsistency | Repeat identical inputs; measure score or verdict variance | Establishes instability, including at temperature zero and on close calls | Scoring and grading tasks; no control flow |
| Per-instance diagnostics [[20]](#ref-gupta2026) | Aggregate metrics hiding unreliability | Conformal prediction sets; transitivity checks | Shows why per-decision reporting is needed | No workflow setting |
| Inference determinism [[22]](#ref-he2025), [[23]](#ref-fu2026), [[24]](#ref-messina2026) | Nondeterminism at temperature zero | Kernel analysis; token-probability analysis; background temperature | Separates serving noise from meaning; locates the 0.1 to 0.9 band | Tokens and completions, not routing |
| Agent reproducibility [[9]](#ref-yagubyan2026) | Run-to-run variation in agent behavior | Repeated invocations of tool-calling pipelines | Measures repeatability inside a multi-step pipeline | Tool calls, not routing decisions; no mitigation |
| Structured orchestration [[10]](#ref-sarker2026), [[11]](#ref-wei2026), [[25]](#ref-rosen2026), [[26]](#ref-wahi2026) | Hallucinated or non-reproducible routing | Typed predicates; explicit graphs; deterministic guardrails | Removes model-driven routing errors | Baseline unreliability assumed, not measured; expressiveness lost |
| Constrained decoding and aggregation [[29]](#ref-geng2025), [[30]](#ref-wang2023), [[31]](#ref-xu2026) | Invalid or unstable outputs | Schema enforcement; majority voting | Well-formed outputs; higher accuracy | Validity is not repeatability; uniform voting multiplies cost |
| Confidence-adaptive sampling and selective evaluation [[16]](#ref-aggarwal2023), [[32]](#ref-kim2026), [[17]](#ref-jung2025), [[33]](#ref-badshah2026), [[34]](#ref-korthals2026), [[35]](#ref-chen2023), [[18]](#ref-grotov2026) | Cost or reliability of model judgments | Spend more inference or escalate only when confidence is low | Proportionate cost; principled abstention | Targets accuracy, agreement or cost; not routing repeatability; no noise-floor calibration |

<p class="table-caption" id="tbl-compare" markdown>Table 2.2. Comparison of existing approaches.</p>

### 2.9 Prior-Art Check for the Proposed Mechanism

At a reviewer's request, a targeted prior-art check was conducted on 1 October 2026 to determine whether the proposed Confidence-Gated Edge Evaluator, or the study it supports, had been explored before. The check comprised 16 targeted searches across arXiv (through late September 2026), the ACL Anthology, ICLR proceedings and MDPI, covering adaptive and confidence-based self-consistency, confidence-gated and cascade routing, selective evaluation for LLM judges, agent and tool-calling reproducibility, temperature-zero judge reproducibility, deterministic agent graphs, Attractor edge-condition repeatability, and correlated errors in repeated voting. Two claims were tested separately: a measurement claim, that no prior study measures the run-to-run repeatability of LLM-judged edge decisions in a graph-structured coding pipeline, and a mechanism claim, that the gating design is new. [Table 2.3](#tbl-priorart) lists the closest work found.

| Prior work | What it does | Overlap with this proposal | What it does not do |
|-----------|-------------------|----------------|------------------|
| Yagubyan [[9]](#ref-yagubyan2026) | Measures repeatability of tool selection, order and arguments across repeated runs | Measures repeatability inside a multi-step agent pipeline | No routing decisions, no graph workflow, no mitigation |
| Ayyagari [[8]](#ref-ayyagari2026) | Measures verdict flip rates of temperature-zero judges | Instability concentrated on close calls | Leaderboard judging; no gating; no serving-stack analysis |
| Adaptive-Consistency [[16]](#ref-aggarwal2023); ReASC [[32]](#ref-kim2026) | Sample further only until agreement or confidence is sufficient | Selective resampling driven by confidence | Accuracy and cost on reasoning tasks; no routing or repeatability objective |
| Trust or Escalate [[17]](#ref-jung2025); Judge, Retrieve, or Abstain [[33]](#ref-badshah2026); FrugalGPT [[35]](#ref-chen2023) | Trust confident judgments; escalate or abstain otherwise | Accept, escalate or abstain on calibrated thresholds | Agreement with humans, factual accuracy or cost; not workflow edges |
| SURE [[34]](#ref-korthals2026) | Uses agreement across repeated grading to route uncertain cases to humans | Self-consistency as a gate to human review, applied to coding exercises | Resamples every item; grading, not routing |
| Speculative Uncertainty [[18]](#ref-grotov2026) | Vetoes low-confidence agentic-coding actions before execution | Threshold gate inside agentic coding | Gates action execution, not edge routing; no resampling; repeatability not measured |
| VStress [[36]](#ref-hu2026); Kohli [[37]](#ref-kohli2026) | Show that repeated or multiple judgments share correlated errors | Bears on the value of majority voting | Not routing; identify a risk rather than a competing design |

<p class="table-caption" id="tbl-priorart" markdown>Table 2.3. Closest prior work identified by the prior-art check.</p>

The check supports the measurement claim in narrowed form. Repeatability has been measured for judge scoring and for agent tool-calling sequences, but no study found measures the repeatability of LLM-judged edge decisions in a graph-structured coding pipeline, separates that variability from a measured serving-stack noise floor, or tests whether the trade-off between natural-language edges and typed predicates is forced. The mechanism claim does not hold in general form. Confidence-adaptive resampling, accept-or-escalate gating and threshold gates in agentic coding all have precedents. What was not found is their combination applied to workflow edge decisions, with run-to-run repeatability as the objective and thresholds calibrated above a measured noise floor.

The contribution of this proposal is therefore stated accordingly. It is not confidence-gated resampling itself. It is the first documented application of that pattern to LLM-judged edge decisions in Attractor-style coding pipelines, with repeatability as the objective, thresholds calibrated against a measured serving-stack noise floor, and a direct test of whether the expressiveness-versus-determinism trade-off is forced. The check also identified a risk that the design must address: because resamples of one model are correlated [[36]](#ref-hu2026), [[37]](#ref-kohli2026), the value of a majority vote must be measured rather than assumed. The check was targeted rather than exhaustive, and its conclusion is limited to work found in a documented search.

### 2.10 Limitations of Existing Work

The reviewed literature leaves five limitations that bear directly on the proposed work:

- Scoring, not control flow. Judge-consistency studies measure ratings, rankings and grades, not routing decisions whose consequences propagate through a pipeline.
- Tokens, not pipelines. Nondeterminism research analyzes token probabilities and completions without connecting them to workflow outcomes.
- Baseline assumed, not measured. Orchestration research replaces natural-language routing without measuring how unreliable it was.
- Trade-off argued, not measured. The loss of expressiveness that comes with typed predicates is described in theory but has not been quantified for software engineering workflows.
- Statistics built for independent raters. Agreement coefficients were designed for independent human coders, and repeated runs of one model share weights, prompts and serving environments. No retained source formally adapts these coefficients to repeated sampling of a single model.

### 2.11 Refined Gap

Evaluation research shows that LLM judgments vary between runs, most strongly near decision boundaries and even at temperature zero. Agent research has measured the repeatability of tool-calling behavior, and orchestration research advocates replacing natural-language transitions with typed predicates. No documented study, however, measures the run-to-run repeatability of LLM-judged edge decisions inside a graph-structured coding pipeline, separates that variability from a measured serving-stack noise floor, or tests whether a selective mechanism can improve repeatability without giving up natural-language conditions. As a result, the choice between expressive edges and deterministic ones is currently made without empirical data.

### 2.12 Theoretical and Technical Foundation

The proposed solution is grounded in design science research, which treats the construction and evaluation of an artifact as a means of addressing an identified problem [[14]](#ref-hevner2004). Within that frame, the design of the Confidence-Gated Edge Evaluator draws on the specific prior work listed in [Table 2.4](#tbl-foundation). Each basis was selected because it explains a mechanism the design relies on and shapes a specific part of the artifact or its evaluation.

| Basis | Why it applies | What it shapes |
|--------------|-------------------------|--------------------|
| Token-probability nondeterminism [[23]](#ref-fu2026) | Nondeterminism concentrates where token probabilities fall between 0.1 and 0.9 | The uncertainty band, used as a starting value and refitted by calibration |
| Repeated-run judge reliability [[6]](#ref-haldar2025), [[7]](#ref-lau2026), [[8]](#ref-ayyagari2026) | Single-shot judgments are unstable, including at temperature zero and on close calls | The replay protocol and the number of replays per edge |
| Batch invariance and background temperature [[22]](#ref-he2025), [[24]](#ref-messina2026) | Serving-stack noise can be isolated and measured | The noise-floor control sweep |
| Scheduler-theoretic agent execution [[11]](#ref-wei2026) | Frames the expressiveness and controllability trade-off | The two evaluation axes: consistency and expressiveness coverage |
| Structured-predicate orchestration [[10]](#ref-sarker2026) | Typed predicates remove model-driven routing errors | The escalation target and the predicate-hardened comparison policy |
| Self-consistency and adaptive sampling [[30]](#ref-wang2023), [[32]](#ref-kim2026) | Majority voting stabilizes answers, and confidence can limit how often it is needed | The resampler's resolution rule and its bounded budget |
| Selective prediction [[40]](#ref-geifman2017) | A reject option trades coverage for risk | Escalation to a typed predicate or human review when a vote will not settle |
| Flaky-test research [[39]](#ref-luo2014) | Rerun disagreement is a recognized software defect class | Treating edge flips as detectable, attributable events in the trace log |
| Agreement statistics [[38]](#ref-marzi2024) | Established thresholds exist for acceptable agreement | The reference point for when an edge is treated as auditable |

<p class="table-caption" id="tbl-foundation" markdown>Table 2.4. Theoretical and technical foundation of the proposed solution.</p>

### 2.13 Implications for the Proposed Solution

The literature translates into specific design decisions, summarized in [Table 2.5](#tbl-implications). These decisions are developed in Chapter 3 and evaluated in Chapter 4.

| Literature finding | Design implication |
|--------------------------|--------------------------|
| Judges disagree with themselves even at temperature zero [[7]](#ref-lau2026), [[19]](#ref-tamba2026) | Setting temperature to zero is not treated as a fix; repeatability is measured directly by replay |
| Instability concentrates on close calls and mid-range probabilities [[8]](#ref-ayyagari2026), [[23]](#ref-fu2026) | Gate on the deciding-token probability and spend extra inference only inside the uncertainty band |
| Serving-stack noise causes disagreement without any change in meaning [[22]](#ref-he2025) | Measure a noise floor on unambiguous control edges and subtract it before attributing flips to the edge condition |
| Aggregate agreement hides per-decision unreliability [[20]](#ref-gupta2026) | Report flip rates per edge, not only pooled across the corpus |
| Typed predicates remove routing errors but lose expressiveness [[10]](#ref-sarker2026), [[11]](#ref-wei2026) | Use typed predicates as the escalation target and as a comparison policy, and measure the expressiveness each policy retains |
| Repeated samples of one model have correlated errors [[36]](#ref-hu2026), [[37]](#ref-kohli2026) | Fit the number of resamples empirically, record the vote split, and escalate rather than force a decision when the vote does not settle |
| Edge-condition wording acts as a prompt that can bias judgment [[21]](#ref-zhao2026) | Hold each condition's wording fixed during measurement and record it with every replay |

<p class="table-caption" id="tbl-implications" markdown>Table 2.5. Implications of the literature for the proposed solution.</p>

### 2.14 Chapter Summary

The literature establishes that LLM judgments vary between runs, that the variation concentrates near decision boundaries, that part of it originates in the serving stack, and that selective resampling and escalation are effective ways to manage model uncertainty in other settings. It does not establish how repeatable LLM-judged edge decisions are inside a coding pipeline, how much of their variation is semantic rather than infrastructural, or whether the expressiveness given up by typed predicates is necessary. The prior-art check confirms that this measurement gap remains open while showing that the gating pattern itself has precedents. The proposed solution is therefore grounded in design science and in the specific findings summarized in [Table 2.4](#tbl-foundation), and its contribution is framed as an application and measurement study rather than as a new sampling algorithm.

## 3. Proposed Solution and Technical Design {#ch3}

### 3.1 Introduction

This chapter describes the Confidence-Gated Edge Evaluator, the artifact proposed for the execution phase. It presents the solution overview and its position relative to prior work, the design goals, the stakeholders, the requirements, the architecture and its components, the data and interfaces, the role of AI, human oversight, and security and ethical considerations. The chapter closes with a traceability table, a feasibility assessment and a definition of the artifact to be delivered. All features described here are proposed; none has yet been implemented.

### 3.2 Solution Overview

The Confidence-Gated Edge Evaluator is a runtime mechanism that wraps the evaluation of each natural-language edge condition in an Attractor-style pipeline so that inference is spent in proportion to how uncertain a routing decision actually is. Specifically, the edge condition is evaluated once, and the probability of the deciding token, denoted p, is read from that same call. A calibrated gate then decides what happens next. A decision whose p falls outside a calibrated uncertainty band is accepted at no additional cost. A decision inside the band is re-evaluated a bounded number of times, k, against the identical frozen pipeline state and resolved by majority. A decision whose vote does not settle is escalated to a typed state predicate where one exists, or the run halts for human review. Every outcome is written to a trace log, so a divergence becomes a recorded event rather than a silent one.

The gate's thresholds are not assumed. They are fitted by an offline calibration layer built from a corpus of real edge conditions with frozen state snapshots, a replay runner and a noise-floor sweep that isolates serving-stack drift. That layer never executes in production, but without it the gate would be arbitrary. The artifact therefore has three parts: the runtime mechanism, which is the primary artifact; the calibration instrument that configures it; and an evaluation protocol, described in Chapter 4, that compares three routing policies on a common corpus.

The design rests on the observation that run-to-run variation is not spread evenly across transitions. It concentrates where the deciding probability lies between roughly 0.1 and 0.9 [[23]](#ref-fu2026), and close-call decisions flip far more often than clear ones [[8]](#ref-ayyagari2026). A uniform policy of one call per transition therefore under-serves the small set of transitions that carry risk, while uniform resampling pays the same extra price for the large set that carries none. [Figure 3.1](#fig-band) illustrates this distribution and the gate's response to it.

<figure id="fig-band" markdown>
![Figure 3.1](figures/fig3_3_band.png)
<figcaption markdown>Figure 3.1. The gate's response across the range of the deciding-token probability p. Decisions outside the uncertainty band are accepted after one call; decisions inside it are resampled and escalated if the vote does not settle. The curve is illustrative, and the band boundaries are starting values to be refitted by calibration [[23]](#ref-fu2026).</figcaption>
</figure>

The mechanism builds on established patterns rather than inventing a new one. Confidence-adaptive resampling has precedents in adaptive self-consistency [[16]](#ref-aggarwal2023), [[32]](#ref-kim2026), self-consistency has been used to route uncertain grades to human reviewers [[34]](#ref-korthals2026), and a calibrated threshold gate has been applied to agentic-coding actions [[18]](#ref-grotov2026). The proposed design differs from these in four respects, as established in Section 2.9:

- it targets workflow edge decisions rather than answers, grades or actions;
- its objective is run-to-run repeatability rather than accuracy or cost alone;
- its thresholds are fitted above a measured serving-stack noise floor; and
- it is evaluated against both the single-shot baseline and the predicate-hardened alternative, so that the expressiveness-versus-determinism trade-off can be tested directly.

### 3.3 Design Goals

The design pursues six goals:

- Repeatability: the same edge, given the same frozen state, should route the same way across runs more often than under single-shot evaluation.
- Proportionate cost: extra inference should be spent only on uncertain decisions, keeping mean cost per transition well below uniform resampling.
- Preserved expressiveness: no edge condition should need rewording to be gated, so the flexibility that motivates natural-language edges is retained.
- Auditability: every routing decision should be attributable to its inputs, configuration and gate outcome, so that a divergence can be detected and explained after the fact.
- Honest handling of uncertainty: when a decision remains uncertain after resampling, the mechanism should escalate rather than force an answer.
- Portability through recalibration: moving to a new model, version or serving stack should require rerunning calibration, not changing code.

### 3.4 Stakeholders and Intended Users

The primary users are developers and small teams who run Attractor-style or other graph-structured agent pipelines in which an LLM decides transitions. Secondary stakeholders include maintainers of benchmarks and tooling, who need a reproducible baseline for comparing pipeline variants; auditors and quality assurance reviewers, who need a record of how each routing decision was made; and researchers studying the reliability of coding agents. Indirectly, the customers of software produced by such pipelines are affected, because their access, data or service depends on transitions being judged consistently.

### 3.5 Solution Requirements

[Table 3.1](#tbl-requirements) lists the proposed requirements. Functional requirements (FR) define what the runtime and calibration layers must do, quality requirements (QR) define the properties the evaluation will test, data requirements (DR) constrain inputs and records, and the evaluation requirement (ER) ensures the artifact supports the comparison described in Chapter 4.

| ID | Requirement | Component |
|----|----------------------------------------|------|
| FR1 | Evaluate each edge condition with a single model call and capture the routing decision and the deciding-token probability p from that call. | R1 |
| FR2 | Compare p with the calibrated uncertainty band and accept the decision without further calls when p lies outside the band. | R2 |
| FR3 | For decisions inside the band, re-evaluate the condition k times against the identical frozen state and resolve by majority. | R3 |
| FR4 | When the vote does not reach the calibrated margin, escalate to a typed state predicate where one exists, otherwise halt the run for human review. | R4 |
| FR5 | Write one schema-stable record per transition, including accepted decisions that were not resampled. | R5 |
| FR6 | Assemble a corpus of 8–12 real edge conditions, each paired with a frozen upstream state snapshot and a content hash. | C1 |
| FR7 | Replay each edge and snapshot pair N times under a pinned serving configuration. | C2 |
| FR8 | Replay unambiguous control edges across a sweep of batch sizes to measure the serving-stack noise floor. | C3 |
| FR9 | Fit the band boundaries, the resample count k and the settlement margin above the measured noise floor, and emit them as a gate configuration. | C4 |
| QR1 | Reduce the in-band flip rate relative to single-shot evaluation (tested in Chapter 4). | R1 to R4 |
| QR2 | Keep mean inference calls per transition well below uniform resampling of every transition. | R2, R3 |
| QR3 | Gate every edge condition without rewording it. | R1, R2 |
| QR4 | Make every decision attributable: raw traces are immutable and carry model version, serving configuration and snapshot hash. | R5, C2 |
| QR5 | Support a new model or serving stack through recalibration only, without code changes. | C1 to C4 |
| DR1 | Use only public specifications and synthetic or seeded repositories as inputs. | C1 |
| DR2 | Record the fields defined in Section 3.8 in append-only JSON Lines files. | R5 |
| ER1 | Run the single-shot, confidence-gated and predicate-hardened policies over the same corpus and snapshots. | All |

<p class="table-caption" id="tbl-requirements" markdown>Table 3.1. Proposed requirements for the Confidence-Gated Edge Evaluator.</p>

### 3.6 Proposed Architecture

The architecture has two layers, shown in [Figure 3.2](#fig-architecture). The runtime layer (R1 to R5) wraps edge evaluation on every transition. The calibration layer (C1 to C4) runs offline, once per model and serving configuration, and produces the gate configuration that the runtime layer reads. Nothing in the calibration layer executes in production. The only stochastic element in the system is the edge evaluation itself; the gate, resampler, escalation handler and trace log are deterministic code.

<figure id="fig-architecture" markdown>
![Figure 3.2](figures/fig3_1_architecture.png)
<figcaption markdown>Figure 3.2. Architecture of the Confidence-Gated Edge Evaluator: five runtime components applied at every transition and four offline calibration components that configure the gate.</figcaption>
</figure>

[Figure 3.3](#fig-runtime) shows the decision flow at a single transition. The graph executor passes the edge condition and the frozen pipeline state to R1. If R2 finds p outside the band, the decision is accepted after one call. Otherwise R3 resamples, and either the majority settles the decision or R4 escalates it. Every branch writes to R5.

<figure id="fig-runtime" markdown>
![Figure 3.3](figures/fig3_2_runtime.png)
<figcaption markdown>Figure 3.3. Runtime decision flow at one graph transition. Most transitions take the first branch and cost a single call.</figcaption>
</figure>

[Figure 3.4](#fig-runtimeseq) presents the same transition as a sequence of messages between the graph executor, the evaluator, the model and the trace log. It makes the cost of each branch explicit: the confident branch exchanges one call with the model, the uncertain branch exchanges k further calls on the identical frozen state, and every branch ends with a write to the trace log.

<figure id="fig-runtimeseq" markdown>
![Figure 3.4](figures/fig3_4_runtime_sequence.png)
<figcaption markdown>Figure 3.4. Runtime sequence at one graph transition. The alternative fragment shows the three proportionate responses: accept, resample and resolve by majority, or escalate.</figcaption>
</figure>

[Figure 3.5](#fig-calibrationseq) shows how the gate obtains its configuration. The researcher harvests real edge conditions and freezes their upstream state, the replay runner evaluates each pair N times under a pinned serving configuration, and a sweep of unambiguous control edges across batch sizes establishes the serving-stack noise floor. The band boundaries, the resample count k and the settlement margin are then fitted above that floor and shipped to the runtime layer. This sequence runs once per model and serving configuration and never in production.

<figure id="fig-calibrationseq" markdown>
![Figure 3.5](figures/fig3_5_calibration_sequence.png)
<figcaption markdown>Figure 3.5. Calibration sequence, run offline once per model and serving configuration. Its output is the gate configuration read by the runtime layer.</figcaption>
</figure>

### 3.7 Major Components

[Table 3.2](#tbl-components) describes each component's responsibility, inputs, outputs and dependencies.

| Component | Responsibility | Input | Output | Depends on |
|-----------|---------------------|--------------|--------------|----------|
| R1 Single evaluation | Issue one model call for the edge decision | Edge condition; frozen state | Decision d₁; deciding-token probability p | Local model with log-probabilities |
| R2 Confidence gate | Decide whether the decision needs resampling | p; band boundaries | Accept or resample | Gate configuration (C4) |
| R3 Bounded resampler | Re-evaluate in-band decisions and resolve by majority | Same input as R1; k | Majority decision; vote split | R1; k and margin (C4) |
| R4 Escalation handler | Handle decisions whose vote does not settle | Vote split; edge identifier | Typed-predicate decision or halt for review | Predicate library; human reviewer |
| R5 Trace log | Record every transition for audit and analysis | Outputs of R1 to R4; run metadata | Append-only JSON Lines record | Storage |
| C1 Edge corpus | Provide real conditions with fixed inputs | Public Attractor-style specifications; seeded runs | Edge, snapshot and hash triples | Researcher curation |
| C2 Replay runner | Produce decision and confidence distributions | Corpus; pinned serving configuration | N decisions and p values per edge | Local serving |
| C3 Noise floor | Measure serving-stack drift on unambiguous edges | Control edges; batch-size sweep | Flip rate per batch size | Local serving with batch control |
| C4 Threshold fitting | Set the gate parameters above the noise floor | Outputs of C2 and C3 | Band boundaries, k and settlement margin | C2, C3 |

<p class="table-caption" id="tbl-components" markdown>Table 3.2. Components of the runtime and calibration layers.</p>

The trace log deserves particular attention, because logging alone is not new: replay ledgers that freeze decisions before they are scored already exist for repeated verifier calls [[36]](#ref-hu2026). The distinct contribution of R5 is what it records and why. For every edge decision it captures the condition, a hash of the frozen state, the deciding probability, the gate branch taken, the vote split if the decision was resampled, and any escalation. This corresponds to the "edge audit trail" direction that the research topics document identifies for A2, an explanation record per transition covering the condition, evidence, model judgment, confidence and trace link [[1]](#ref-ejnioui2026topics). In a single-shot pipeline, two runs that diverge leave no trace of why. With R5 in place, a divergence becomes a detectable event that can be attributed to a specific edge, a specific probability and a specific gate outcome.

### 3.8 Data, Inputs, Outputs and Interfaces

The artifact exchanges four kinds of data:

- Edge corpus entries: the natural-language condition, its source specification, the serialized frozen upstream state, a content hash of that state and, where one can be written, a typed-predicate rewrite with a recorded verdict on whether it preserves the condition's meaning.
- Gate configuration: the lower and upper band boundaries, the resample count k, the settlement margin, and the model identifier, version and serving configuration for which they were fitted.
- Decision records: one JSON Lines record per transition containing the routing decision, the deciding-token probability, the gate branch, the vote distribution, any escalation and its reason, inference call and token counts, wall-clock latency, and run metadata (model version, batch size, seed and snapshot hash).
- Noise-floor reference table: the flip rate of each control edge at each batch size, stored separately from policy results.

The runtime interface is deliberately narrow. The graph executor calls the evaluator with an edge condition and a pipeline state and receives a routing decision, exactly as it would from a single model call. Nothing else in the pipeline changes, which allows the evaluator to be placed around an existing transition without modifying the graph.

### 3.9 Role of Artificial Intelligence

AI is both the component being wrapped and the object of study:

- Why AI is used: the edge conditions are natural language, and judging whether a condition such as "the implementation looks complete" holds requires interpreting pipeline state in a way a fixed rule cannot.
- Model input: the edge condition and a frozen snapshot of the pipeline state. On resampling, the identical input is sent again.
- Model task: decide which way the pipeline routes.
- Model output: a routing decision and the probability of the deciding token, read from the token log-probabilities of the same call. Verbalized confidence, in which the model states how sure it is, is not used, because it is itself a generated output that can vary.
- Validation: decisions are checked by agreement across bounded resampling and, on escalation, against a typed predicate or a human reviewer. Every outcome is traced.
- Failure handling: if the vote does not settle, the mechanism escalates rather than forcing a route.
- Known limitations: model confidence is not correctness, and LLM confidence can be poorly calibrated, which is why the band is fitted empirically and escalation exists as a backstop. All fitted values are specific to one model, version and serving stack.

Purpose-built decision models that claim calibrated probabilities and consistent answers are now available [[12]](#ref-typesafe2026). Such a model is treated as a candidate judge that the gate could wrap, not as a replacement for it, and its consistency claims are treated as something to test rather than assume.

### 3.10 Human Oversight and Validation

Because the research theme concerns pipelines in which humans do not review each step, human responsibility is placed in the design of the mechanism rather than in reviewing individual decisions. People will select and curate the edge corpus and the control edges, write and judge the typed-predicate rewrites, review the calibration output before a gate configuration is used, and receive the escalations that the mechanism cannot resolve. The escalation rate is reported as a primary metric in Chapter 4, so that the human burden the mechanism creates is visible rather than hidden.

### 3.11 Security, Privacy and Ethical Considerations

Only public specifications and synthetic or seeded repositories will be used; no proprietary code and no third-party production pipelines will enter the corpus. The study involves no human participants, so no personal data will be collected. All experiments will run against local serving on isolated infrastructure, and nothing will be executed against a live orchestration system. Any security-relevant issue noticed incidentally in a public repository will be reported privately rather than published. Raw traces and fitted thresholds will be stored with their configuration metadata, so that reported numbers can be audited rather than taken on trust.

### 3.12 Traceability to the Problem and Literature

[Table 3.3](#tbl-trace3) traces each element of the problem defined in Chapter 1 to the requirement that addresses it, the component that implements it, the literature that motivates it and the metric that will evaluate it in Chapter 4.

| Problem element | Requirement | Component | Literature basis | Evaluated by |
|---------------|-----------|---------|------------------|-------------|
| One call per transition, however close the call | FR1, FR2, FR3 | R1, R2, R3 | Instability concentrates near decision boundaries [[23]](#ref-fu2026), [[8]](#ref-ayyagari2026) | Band-conditional flip rate |
| Confidence of the call is not read | FR1, FR2 | R1, R2 | Single-inference estimation from token probabilities [[23]](#ref-fu2026) | Band-conditional flip rate |
| Divergence is not recorded | FR5, DR2 | R5 | Per-decision reporting [[20]](#ref-gupta2026); edge audit trail [[1]](#ref-ejnioui2026topics) | Completeness of trace records |
| Serving noise is confused with ambiguity | FR8, FR9 | C3, C4 | Batch invariance and background temperature [[22]](#ref-he2025), [[24]](#ref-messina2026) | Noise-floor delta |
| Typed predicates lose expressiveness | QR3, ER1 | R4, policy P3 | Expressiveness and controllability trade-off [[11]](#ref-wei2026), [[10]](#ref-sarker2026) | Expressiveness coverage |
| Extra inference is costly | QR2 | R2, R3 | Adaptive sampling [[16]](#ref-aggarwal2023), [[32]](#ref-kim2026) | Inference calls per transition |
| Uncertain decisions are forced | FR4 | R4 | Selective prediction [[40]](#ref-geifman2017) | Escalation rate |

<p class="table-caption" id="tbl-trace3" markdown>Table 3.3. Traceability from problem to requirement, component, literature and metric.</p>

### 3.13 Feasibility

The design is sized for a single execution term:

- Compute: about 2,600 inference calls on one locally served model, covering 10 edges, three policies, 30 replays each, resampling and the noise-floor sweep. This fits a single GPU workstation or a modest cloud instance.
- Freezing state: snapshots mean that full pipelines are never re-executed, which keeps cost and time tractable.
- Tools: Python for the mechanism and harness, JSON Schema or Pydantic for structured decisions, an open graph framework for the predicate-hardened policy, and a local serving engine that exposes log-probabilities and allows batch size to be pinned.
- Skills: Python instrumentation, LLM serving configuration, and descriptive and reliability statistics.

The main technical risk is that the model's confidence may prove too poorly calibrated to gate on. In that case the gate will key on the per-edge instability measured during calibration, and the mechanism's framing will shift from confidence-gated to instability-gated. A second risk is that hosted APIs hide log-probabilities and batch size, which is why the primary model is served locally. If time runs short, the calibration study stands alone as a reportable result.

### 3.14 Proposed Artifact

The execution phase is expected to deliver:

- the Confidence-Gated Edge Evaluator (R1 to R5) as a Python component that can wrap an edge evaluation in an Attractor-style pipeline;
- the calibration harness (C1 to C4), including the frozen edge corpus, the control-edge set and the fitted gate configuration;
- the predicate rewrites and their coverage verdicts;
- the raw and derived trace data, versioned with their configuration metadata; and
- an evaluation report presenting the results of the protocol described in Chapter 4.

### 3.15 Chapter Summary

This chapter presented the Confidence-Gated Edge Evaluator, a runtime mechanism that spends extra inference only on uncertain edge decisions, escalates decisions that will not settle, and records every outcome, together with an offline calibration layer that fits its thresholds above a measured noise floor. The design builds on established patterns of adaptive sampling and selective evaluation, and applies them to workflow routing with repeatability as the objective. Its requirements and components trace directly to the problem in Chapter 1 and the literature in Chapter 2, and its feasibility rests on a small, frozen corpus and a single locally served model. Chapter 4 describes how the artifact will be evaluated.

## 4. Evaluation and Research Methodology {#ch4}

### 4.1 Introduction

This chapter describes how the execution phase will produce credible evidence about the Confidence-Gated Edge Evaluator. It states the purpose of the evaluation and the questions it will answer, the evaluation design, the units of analysis and data sources, the metrics and baselines, the instruments and procedure, data management, the analysis plan, the success criteria, and the threats to validity and limitations that bound what the results can show. All evaluation described here is planned; no data has yet been collected.

### 4.2 Evaluation Purpose

The evaluation is intended to determine whether confidence-gated edge evaluation makes LLM-judged routing decisions more repeatable than single-shot evaluation, without giving up the expressiveness of natural-language edge conditions and at a cost well below resampling every transition. Following the design science paradigm, the artifact is evaluated for its utility against the problem it was built to address [[14]](#ref-hevner2004). The evaluation also tests the premise on which the mechanism rests: that run-to-run instability concentrates in decisions whose deciding probability is uncertain.

### 4.3 Evaluation Questions

Four evaluation questions (EQ) operationalize the research question and the supporting questions (SQ) from Chapter 1, as shown in [Table 4.1](#tbl-eq).

| ID | Evaluation question | Role | Answers |
|----|-------------------------------------------|-------|-------|
| EQ1 | Does the confidence-gated policy (P2) reduce run-to-run routing divergence relative to single-shot evaluation (P1), while retaining P1's expressiveness and costing materially less than uniform resampling? | Primary | Main question; SQ1, SQ5 |
| EQ2 | Does the deciding-token probability locate the unstable decisions, so that instability concentrates inside the calibrated band rather than spreading evenly? | Premise | SQ3 |
| EQ3 | How much of the observed divergence is attributable to serving-stack nondeterminism rather than to semantic ambiguity in the edge condition? | Control | SQ2 |
| EQ4 | What level of agreement does each policy reach across replays, relative to established agreement thresholds? | Auditability | SQ4 |

<p class="table-caption" id="tbl-eq" markdown>Table 4.1. Evaluation questions and their link to the research questions.</p>

### 4.4 Research and Evaluation Design

The evaluation is a controlled comparison of three routing policies over one common edge corpus, executed as a frozen-snapshot replay experiment and supported by trace analysis. It has two stages:

- Calibration study (offline). Each edge condition is replayed against a fixed upstream state snapshot under a pinned serving configuration to obtain the empirical distribution of decisions and deciding probabilities. A sweep of deliberately unambiguous control edges across batch sizes establishes the serving-stack noise floor, and the band boundaries, the resample count k and the settlement margin are fitted above that floor.
- Policy comparison. All three policies are run over the same corpus, the same snapshots and the same model, and divergence, cost and expressiveness coverage are measured.

Freezing the upstream state is what makes the comparison interpretable. If whole pipelines were re-executed, everything upstream of the edge would also vary, and a routing difference could not be attributed to the edge judgment. [Figure 4.1](#fig-design) summarizes the design.

<figure id="fig-design" markdown>
![Figure 4.1](figures/fig4_1_design.png)
<figcaption markdown>Figure 4.1. Evaluation design: one frozen edge corpus, three routing policies, a replay runner and three families of measured outputs. Uniform resampling serves as an analytically computed cost bound.</figcaption>
</figure>

### 4.5 Units of Analysis

The primary unit of analysis is the edge-snapshot pair: one natural-language edge condition paired with one frozen upstream pipeline state. The corpus will contain 8–12 such pairs, harvested from the Attractor specification and from public Attractor-style graph specifications, and fixed before any policy run. Each pair will be replayed 30 times under each policy, so the replay is the unit of observation and the edge is the unit of reporting. A separate set of control edges, whose answer is unambiguous given the frozen state, will be used only to measure the noise floor. Cost and escalation are measured per transition.

### 4.6 Data Sources

- Edge condition corpus: the conditions, their source specifications and their frozen snapshots.
- Replay traces: one record per replay containing the routing decision, the deciding-token probability, the gate branch, the vote distribution and any escalation.
- Control-edge sweeps: replays of control edges across pinned batch sizes under local serving.
- Cost logs: inference call counts, token counts and wall-clock latency emitted by the harness.
- Predicate rewrites: for each edge, a typed state predicate where one can be written, with a recorded verdict and reason where one cannot.

### 4.7 Variables, Metrics and Measures

The independent variable is the routing policy (P1, P2 or P3). The dependent variables are consistency, cost and expressiveness. [Table 4.2](#tbl-metrics) defines each metric operationally. For an edge replayed N times, let nⱼ be the number of replays that take route j.

| Metric | Operational definition | Answers |
|--------------|-------------------------------------------------|--------|
| Edge-decision flip rate | Share of replay pairs, for one edge under one policy, that route differently: 1 − Σⱼ nⱼ(nⱼ − 1) / [N(N − 1)]. Zero means every replay took the same route. | EQ1 |
| Band-conditional flip rate | Flip rate computed separately for edges inside and outside the calibrated band, where an edge is classed by the median deciding probability of its calibration replays. | EQ2 |
| Noise-floor delta | An edge's flip rate minus the control-edge flip rate at the same batch size. | EQ3 |
| Inference calls per transition | Mean number of model calls consumed per routing decision. | EQ1 |
| Escalation rate | Share of transitions that reach the typed-predicate fallback or halt for review. | EQ1 |
| Expressiveness coverage | Share of the corpus a policy can state without changing the condition's intended meaning. | EQ1 |
| Agreement coefficient | Krippendorff's alpha across replays for each edge and policy, reported with the caveat that replays are not independent raters [[38]](#ref-marzi2024). | EQ4 |

<p class="table-caption" id="tbl-metrics" markdown>Table 4.2. Operational definitions of the evaluation metrics.</p>

### 4.8 Baseline and Comparison

Three policies are compared over the same corpus, as listed in [Table 4.3](#tbl-policies). Single-shot evaluation is the primary baseline, and the predicate-hardened policy is the upper comparator; together they bracket the trade-off that the proposal disputes. A fourth reference point, uniform resampling of every transition k times, is computed analytically rather than run. It defines the cost the gate must beat to justify its complexity.

| Policy | Description | Represents |
|------------|----------------------------------------------|--------------------|
| P1 Single-shot | One model call per transition; the decision is accepted as returned | Current Attractor-style behavior; primary baseline |
| P2 Confidence-gated | Single evaluation, gate, bounded resampling and escalation | The proposed mechanism |
| P3 Predicate-hardened | Every eligible edge rewritten as a typed state predicate | The orchestration literature's prescription [[10]](#ref-sarker2026), [[11]](#ref-wei2026) |
| Uniform resampling | Every transition resampled k times (calculated, not run) | The cost bound for P2 |

<p class="table-caption" id="tbl-policies" markdown>Table 4.3. Routing policies compared in the evaluation.</p>

### 4.9 Data Collection Instruments

- Replay harness: Python code that executes each policy over the corpus under a pinned configuration and writes one record per replay.
- Decision record schema: the append-only JSON Lines schema defined in Section 3.8, identical for all policies.
- Control-edge set: the unambiguous edges and the batch sizes at which they are swept.
- Predicate-rewrite record: for each edge, the rewrite attempt, the verdict on whether meaning is preserved, and the reasoning behind the verdict.
- Configuration manifest: the model identifier and version, serving engine settings, batch size, kernel selection, temperature and seeds, recorded for every run.
- Analysis scripts: version-controlled scripts that compute every metric from the raw records, so that each reported number can be regenerated.

### 4.10 Evaluation Procedure

1. Harvest 8–12 real edge conditions and pair each with a frozen upstream snapshot; hash and version the corpus before any run.
2. Pin the serving configuration (local serving, fixed model version, fixed batch size and deterministic kernel selection where available) and record it in every log line.
3. Sweep the control edges across batch sizes and store the noise floor as a separate reference table.
4. Replay every edge-snapshot pair 30 times under single-shot evaluation to obtain the baseline decision and confidence distributions.
5. Fit the band boundaries, k and the settlement margin above the noise floor, and freeze the resulting gate configuration.
6. Attempt a typed-predicate rewrite of each edge and record the verdict and its reasoning.
7. Run P1, P2 and P3 over the identical corpus and snapshots, 30 replays each, recording every transition, including those P2 accepts without resampling.
8. Compute the uniform-resampling cost bound from the fitted k.
9. Compute all metrics from the raw records using the analysis scripts.
10. Compare the policies, subtracting the noise floor before attributing divergence to an edge condition.
11. Document limitations and the conditions under which the fitted thresholds would need refitting.

The planned volume is on the order of 2,600 inference calls: 10 edges by three policies by 30 replays, plus resampling and the control sweep.

### 4.11 Data Management

The corpus, snapshots and snapshot hashes will be fixed and version-controlled before any run, so that no input drifts during the experiment. Raw traces will be written to append-only JSON Lines files and treated as immutable; all cleaning and aggregation will happen in derived files, so that any disputed number can be traced back to the replays that produced it. Code, prompts, configuration manifests, raw and derived data, and figures will be stored in a single version-controlled repository on the researcher's workstation with an off-machine backup. No personal data will be collected, so no anonymization is required. Data will be retained for the duration of the execution phase and for any subsequent review of the reported results.

### 4.12 Data Analysis Plan

The analysis is descriptive and comparative rather than heavily inferential, because the sample is a small corpus of edges rather than a population. It proceeds in four steps:

1. Baseline characterization. For P1, compute each edge's flip rate and the distribution of deciding-token probabilities across the corpus.
2. Band-conditional decomposition. Split flip rates for edges inside and outside the fitted band. This tests the mechanism's premise (EQ2): if instability does not concentrate inside the band, gating on confidence has no basis. [Figure 4.2](#fig-decomposition) shows the intended layout.
3. Noise-floor subtraction. Subtract the control-edge flip rate at the matching batch size before attributing any divergence to semantic ambiguity (EQ3).
4. Policy comparison on two axes. Place each policy on consistency against expressiveness coverage, with calls per transition reported alongside, and compare P2 with the line joining P1 and P3 (EQ1), as shown in [Figure 4.3](#fig-frontier).

<figure id="fig-decomposition" markdown>
![Figure 4.2](figures/fig4_2_decomposition.png)
<figcaption markdown>Figure 4.2. Band-conditional decomposition: the layout the primary comparison will produce. The values shown are placeholders that illustrate the layout and are not predictions.</figcaption>
</figure>

For each edge, the share of replays taking the minority route will be reported with an exact binomial (Clopper-Pearson) 95% interval. Policies will be compared within each edge, since every edge is run under every policy on the same snapshot, and the direction of the P1-to-P2 difference will be summarized across edges with a sign test. Krippendorff's alpha will be reported per edge and policy as a supplementary agreement measure (EQ4). Because replays share a model, prompt and serving environment, these statistics describe repeatability on the studied configuration and are not treated as population inferences.

<figure id="fig-frontier" markdown>
![Figure 4.3](figures/fig4_3_frontier.png)
<figcaption markdown>Figure 4.3. The claim under test. If the trade-off is forced, P2 lands on the line joining P1 and P3; if it is not, P2 lands above it.</figcaption>
</figure>

### 4.13 Success Criteria

The evaluation will support the proposal if three pre-specified conditions hold together across the corpus:

- Consistency: after noise-floor subtraction, P2's in-band flip rate is no more than 50% of P1's.
- Expressiveness: P2's expressiveness coverage equals P1's; no edge condition had to be reworded to be gated.
- Cost: P2's mean inference calls per transition are no more than 40% of the uniform-resampling cost bound.

Geometrically, P2 lands above the line joining P1 and P3. The premise test (EQ2) is a prerequisite: if P1's in-band flip rate does not clearly exceed its out-of-band flip rate, the confidence gate will be replaced by the instability-gated fallback described in Section 3.13, and the result will be reported as such. If P2 lands on the line, the trade-off assumed by the orchestration literature is real. That null result is still reportable, because it would be the first measurement of the trade-off rather than an assumption about it.

### 4.14 Reliability and Validity

Several features of the design are intended to make the results dependable:

- Replay count. Thirty replays per edge and policy allow an edge that flips 10% of the time to show about three minority routes. If an edge shows no minority route in 30 replays, its true minority-route rate is below 10% with 95% confidence (the rule of three). Thirty replays cannot resolve rare flips precisely: at a 10% rate the standard error is about 5.5 percentage points. The calibration stage can therefore raise N for the few borderline edges where precision matters.
- Fixed inputs. The corpus is frozen and hashed before any policy run, and every edge is reported, so that edges cannot be selected after the fact to favor a policy.
- Pinned configuration. Every record carries the model version, serving configuration and snapshot hash, so that each result is attributable and repeatable.
- Paired comparison. Every policy runs on the same edges and snapshots, removing between-edge variation from the policy comparison.
- Recorded judgment. Each predicate-rewrite verdict is recorded with its reasoning and is open to review.
- External reference point. Close-call verdicts of temperature-zero judges have been reported to flip about 40% of the time [[8]](#ref-ayyagari2026), which provides an independent reference for the magnitude of in-band instability.

### 4.15 Threats to Validity

| Threat | Type | Mitigation |
|---------------------|----------|-------------------------------|
| Resamples of one model share errors, so a vote of k carries less information than k independent judgments [[36]](#ref-hu2026), [[37]](#ref-kohli2026) | Internal | Fit k and the settlement margin empirically; record the vote split; report realized flip-rate reduction rather than an independence bound |
| Replays are not independent raters, so agreement statistics can overstate reliability | Statistical conclusion | Lead with per-edge flip rates; report alpha only as a supplementary measure, with this caveat |
| Consistency is not correctness: a policy can be consistently wrong | Construct | State the scope explicitly; do not interpret consistency results as accuracy results |
| Serving-stack noise is mistaken for semantic ambiguity | Internal | Measure and subtract the control-edge noise floor at matched batch size [[22]](#ref-he2025), [[24]](#ref-messina2026) |
| Small, non-random corpus drawn from public specifications | External | Report per-edge results and direction rather than general effect sizes; document corpus sources |
| One model, version and serving stack | External | Treat fitted thresholds as configuration-specific; transfer the protocol, not the numbers |
| Frozen snapshots remove the upstream variation a live pipeline carries | External | Acknowledge that edges are tested in isolation, not as end-to-end pipeline behavior |
| Researcher judgment in rewriting predicates and selecting edges | Construct | Fix the corpus before runs; record every rewrite verdict with its reasoning |

<p class="table-caption" id="tbl-threats" markdown>Table 4.4. Threats to validity and their mitigations.</p>

### 4.16 Ethical, Privacy and Security Considerations

The considerations described in Section 3.11 apply in full. In addition, the evaluation involves no human participants and therefore no consent or identity protection. Experiments will run only against local serving on isolated infrastructure, and no live or production orchestration system will be contacted. Any security-relevant issue observed incidentally in a public repository will be reported privately. AI use is disclosed explicitly: the edge evaluation under study is a model call, while the mechanism, harness and analysis around it are deterministic code.

### 4.17 Limitations

The evaluation will measure the repeatability of edge decisions, not their correctness, and only for one model and serving configuration, on a small corpus of edges from public specifications, tested in isolation from upstream variation. Its results will indicate the direction and approximate size of an effect for that configuration; they will not establish a general effect size for edge conditions or pipelines at large. The agreement statistics used are reported with a known caveat, and the literature reviewed in Chapter 2 does not yet provide a formal adaptation of them to repeated sampling of a single model.

### 4.18 Chapter Summary

This chapter defined a controlled, frozen-snapshot comparison of three routing policies, measured on consistency, cost and expressiveness, with a serving-stack noise floor subtracted before any divergence is attributed to an edge condition. Success is pre-specified, and a null result is interpretable. [Table 4.5](#tbl-evaltrace) traces each evaluation question to its metrics, data, procedure and success criterion.

| Evaluation question | Metric | Data source | Steps | Success criterion |
|----------|---------------|------------|------|----------------------|
| EQ1 Divergence, expressiveness and cost | Flip rate; expressiveness coverage; calls per transition; escalation rate | Replay traces; predicate rewrites; cost logs | 6, 7, 8, 9, 10 | In-band flip rate at most 50% of P1 after noise subtraction; coverage equal to P1; calls at most 40% of uniform resampling |
| EQ2 Premise | Band-conditional flip rate | Calibration and P1 replay traces | 4, 5, 9 | P1 in-band flip rate clearly exceeds out-of-band; otherwise use the instability-gated fallback |
| EQ3 Serving noise | Noise-floor delta | Control-edge sweeps | 3, 10 | Divergence attributed to edges only above the matched noise floor |
| EQ4 Auditability | Krippendorff's alpha per edge and policy | Replay traces | 9 | Reported against the 0.67 and 0.80 reference thresholds, with the independence caveat |

<p class="table-caption" id="tbl-evaltrace" markdown>Table 4.5. Evaluation traceability from question to success criterion.</p>

## 5. Execution Plan {#ch5}

### 5.1 Introduction

This chapter converts the design in Chapter 3 and the evaluation protocol in Chapter 4 into a work plan for the execution phase. It sets out the work breakdown, milestones and schedule, the resources and technical environment, the dependencies, the risks and their mitigation, the quality assurance and version management practices, the documentation to be maintained, and the criteria for completion. The schedule is expressed in execution weeks; calendar dates will be assigned to each week once the term calendar is published.

### 5.2 Work Breakdown

The work is divided into twelve work packages (WP), shown in [Table 5.1](#tbl-wbs). They follow the order the evaluation requires: the serving environment and the edge corpus must be fixed before calibration, calibration must be complete before the runtime gate can be configured, and the gate must be tested before any policy is run.

| ID | Work package | Main output | Depends on |
|------|---------------------------------|----------------------------|-------|
| WP1 | Environment setup: install the local serving engine and model; confirm log-probability access and batch-size pinning | Environment manifest; one-edge smoke test | None |
| WP2 | Requirements and design refinement: confirm FR1 to FR9, the decision record schema and the gate configuration format | Frozen requirements and schemas | None |
| WP3 | Edge corpus preparation: harvest 8–12 edge conditions, freeze upstream snapshots, define control edges | Hashed corpus and control-edge set | WP2 |
| WP4 | Calibration harness (C1 to C4) and calibration runs: noise-floor sweep, P1 baseline, threshold fitting | Noise-floor table; gate configuration | WP1, WP3 |
| WP5 | Runtime mechanism (R1 to R5): single-call evaluation, gate, resampler, escalation, trace log | Working gate component | WP2, WP4 |
| WP6 | Predicate rewrites for P3 in an open graph framework | Rewrite records with verdicts | WP3 |
| WP7 | Component testing with recorded model responses | Passing test suite | WP5 |
| WP8 | Integration into an Attractor-style executor harness and a dry run | End-to-end trace from a dry run | WP5, WP6, WP7 |
| WP9 | Evaluation runs: P1, P2 and P3, 30 replays per edge | Complete raw trace set | WP8 |
| WP10 | Data analysis: metrics, decomposition, frontier, statistics | Results tables and figures | WP9 |
| WP11 | Documentation and final report | Final report | All |
| WP12 | Final presentation | Presentation and defense | WP10, WP11 |

<p class="table-caption" id="tbl-wbs" markdown>Table 5.1. Work breakdown.</p>

### 5.3 Milestones

Seven milestones, listed in [Table 5.2](#tbl-milestones), mark the points at which a work product is complete and can be checked. Each has an acceptance criterion that can be verified from the repository rather than by judgment.

| ID | Due (end of) | Deliverable | Acceptance criterion | Depends on |
|----|-------|-------------|--------------------------------------|-------|
| M1 | Week 1 | Pinned serving environment | The model serves with log-probabilities at a pinned batch size; a 30-replay smoke test on one edge is logged with a full configuration manifest | None |
| M2 | Week 2 | Frozen edge corpus | 8–12 edges, their snapshots and the control-edge set are hashed and committed; each edge's source is documented | M1 |
| M3 | Week 3 | Calibration results | Noise-floor table, P1 baseline distributions and the gate configuration are frozen and tagged; the premise check (EQ2) decides between confidence gating and the instability-gated fallback | M1, M2 |
| M4 | Week 5 | Tested runtime gate | R1 to R5 pass the component tests; predicate rewrites are recorded; a dry run produces a complete trace | M3 |
| M5 | Week 7 | Complete raw data | Every edge has 30 records per policy, each with a valid schema and manifest; no records are missing | M4 |
| M6 | Week 9 | Analysis results | Every metric in Chapter 4 is regenerated from the raw records by script; each success criterion is assessed | M5 |
| M7 | Week 10 | Final report and presentation | Report and presentation are submitted; results, limitations and threats to validity are documented | M6 |

<p class="table-caption" id="tbl-milestones" markdown>Table 5.2. Milestones and acceptance criteria.</p>

M3 is the decision point of the plan. If the premise check shows that instability does not concentrate inside the band, the runtime gate in WP5 is built on the per-edge instability measured during calibration instead, as described in Section 3.13, and the schedule is unchanged.

### 5.4 Schedule

The work runs in four phases over ten weeks, shown in [Table 5.3](#tbl-phases) and [Figure 5.1](#fig-schedule). Documentation runs throughout and intensifies in the final two weeks. If the execution term is longer than ten weeks, the additional weeks are held as contingency before the final presentation rather than used to expand scope.

| Phase | Weeks | Work packages | Milestones |
|----------------------|-------|--------------------|-------|
| Calibration | 1–3 | WP1, WP2, WP3, WP4 | M1, M2, M3 |
| Runtime | 4–5 | WP5, WP6, WP7, WP8 | M4 |
| Data collection | 6–7 | WP9 | M5 |
| Analysis and reporting | 8–10 | WP10, WP11, WP12 | M6, M7 |

<p class="table-caption" id="tbl-phases" markdown>Table 5.3. Execution phases.</p>

An optional stretch task re-runs P1 and P2 with a purpose-built decision model as a second judge [[12]](#ref-typesafe2026). Because that model is hosted, its serving configuration cannot be pinned and no noise floor can be measured for it, so it would serve as a secondary comparison only. It will be started only if M5 is met on schedule.

<figure id="fig-schedule" markdown>
![Figure 5.1](figures/fig5_1_schedule.png)
<figcaption markdown>Figure 5.1. Execution schedule by week. Bars show work packages, colored by phase; diamonds mark milestones at the end of the week in which they fall. The dashed row is optional stretch work.</figcaption>
</figure>

### 5.5 Required Resources

The project requires no participants, no institutional review, no software licenses, no proprietary codebase and no paid data. The resources are:

- Compute: one GPU workstation or a modest cloud GPU instance, sufficient for about 2,600 inference calls on one locally served model.
- AI model: one open-weight model whose license permits research use and whose size fits the available GPU.
- Edge sources: the Attractor specification [[4]](#ref-strongdm_spec), the attractorbench repository [[5]](#ref-strongdm_bench), and other public Attractor-style graph specifications.
- Software: open-source tools only, listed in [Table 5.4](#tbl-environment).
- Evaluation instruments: the replay harness, decision record schema, control-edge set, predicate-rewrite record, configuration manifest and analysis scripts defined in Section 4.9.

### 5.6 Technical Environment

[Table 5.4](#tbl-environment) lists the planned environment. Specific package versions will be pinned in WP1 and recorded in the environment manifest.

| Category | Planned choice | Purpose |
|--------------------|-------------------------------------|----------------------------------------|
| Language | Python 3 | Mechanism, harness and analysis |
| Model serving | A local serving engine such as vLLM | Exposes log-probabilities; allows batch size and kernel selection to be pinned |
| AI model | One open-weight model, chosen in WP1 | The edge judge under study |
| Structured decisions | Pydantic and JSON Schema | Validate model output and decision records |
| Graph framework | An open-source graph orchestration framework with typed state | Express the predicate-hardened policy (P3) |
| Storage and logging | JSON Lines files, append-only | Raw decision records and traces |
| Testing | pytest | Component tests with recorded model responses |
| Analysis | pandas, SciPy and a Krippendorff's alpha implementation | Flip rates, exact binomial intervals, sign test, agreement |
| Visualization | matplotlib | Decomposition and frontier figures |
| Version control | Git with an off-machine remote | Code, corpus, configuration, data and report |

<p class="table-caption" id="tbl-environment" markdown>Table 5.4. Planned technical environment.</p>

### 5.7 Dependencies

The plan depends on the following external conditions:

- GPU access for local serving, either on a workstation or through a cloud instance.
- Model availability: an open-weight model with a license that permits research use, and a serving engine that returns token log-probabilities and allows batch size to be pinned.
- Edge source availability: the public Attractor specification and related repositories remaining accessible; a local copy of each source will be taken in WP3.
- Approval of this proposal before the execution phase begins.
- Hosted model access for the stretch task only; no core work package depends on it.

### 5.8 Risks and Mitigation

[Table 5.5](#tbl-risks) is the risk register. Probability and impact are rated low, medium or high. Each risk has a trigger that can be observed at a specific point in the schedule, so that the contingency is invoked by evidence rather than by judgment late in the term.

| Risk | Prob. | Impact | Trigger | Mitigation | Contingency |
|---------------|-------|-------|-------------|--------------|--------------|
| Model confidence does not locate unstable decisions | Medium | High | The premise check at M3 fails | Test the premise before building the runtime gate | Gate on measured per-edge instability (Section 3.13) |
| Serving stack hides log-probabilities or batch size | Low | High | The WP1 smoke test fails | Serve the primary model locally | Change serving engine or model in Week 1 |
| Edges show no instability on the pinned stack | Medium | Medium | P1 flips do not exceed the noise floor | Sweep batch sizes, as production serving varies them | Report repeatability on that stack as a finding |
| Too few usable edges | Medium | Medium | Fewer than 8 edges by the end of Week 2 | Draw on several public sources | Add seed scenarios based on specification patterns, labeled as synthetic |
| Correlated resamples weaken the vote | Medium | Medium | The fitted k exceeds the cost criterion | Fit k and the settlement margin empirically | Report the cost criterion as not met; rely on escalation |
| Compute slower or unavailable | Low | Medium | Replay throughput below plan at M1 | Small run volume; frozen snapshots | Move to a cloud GPU instance |
| Timeline slips | Medium | High | M3 not met by the end of Week 4 | Milestones with checkable criteria; stretch work only after M5 | Report the calibration study as a standalone result |

<p class="table-caption" id="tbl-risks" markdown>Table 5.5. Risk register.</p>

### 5.9 Quality Assurance

Quality will be controlled at the code, data and reporting levels:

- Testing: component tests will run the gate against recorded model responses; a confident decision must cost exactly one call, and a split vote must escalate.
- Data quality: every record will be schema-validated on write, snapshot hashes will be checked before each run, and record counts will be checked against the planned 30.
- Reproducibility: every reported number will be regenerated from the raw records by script, and a sample of replays will be re-run under the recorded manifest.
- Corpus quality: each edge will be documented with its source, and the corpus will be frozen before any policy run, so that no edge is added or removed after results are seen.
- Traceability and review: each result will be traced to its evaluation question and success criterion through [Table 4.5](#tbl-evaltrace), and milestone outputs will be shared with reviewers.

### 5.10 Configuration and Version Management

All artifacts will be kept in one Git repository with an off-machine remote: code, prompts, the frozen corpus and its hashes, gate configurations, run manifests, raw and derived data, analysis scripts, figures and report drafts. Raw records will be append-only; all cleaning will happen in derived files. Each milestone will be marked with a Git tag, so that the code, configuration and data behind every result can be recovered. The gate configuration tagged at M3 will not change during the evaluation runs.

### 5.11 Documentation Plan

Eight documents will be maintained: design notes with the reasons for each decision; a corpus inventory of each edge, its source, snapshot hash and rewrite verdict; a prompt and AI-use log; the evaluation protocol in Chapter 4, with any change dated; the risk register in [Table 5.5](#tbl-risks), reviewed at each milestone; a result log linking each run to its configuration tag; a README that explains how to install the environment, run the harness and regenerate the results; and the final report, drafted from Week 1.

### 5.12 Completion and Acceptance Criteria

The execution phase will be considered complete when all of the following hold:

- The Confidence-Gated Edge Evaluator (R1 to R5) and the calibration harness (C1 to C4) are implemented and pass their component tests.
- The edge corpus, control-edge set and gate configuration are frozen, documented and tagged.
- The evaluation protocol in Chapter 4 has been executed for P1, P2 and P3, and the uniform-resampling cost bound has been computed.
- Each success criterion in Section 4.13 has been assessed, whether met or not, and threats to validity and limitations are documented against the results.
- The final report and presentation are delivered, and every reported number can be regenerated from the repository.

### 5.13 Chapter Summary

This chapter set out a ten-week plan in four phases, each ending in a milestone with a checkable acceptance criterion. The main technical risk, that model confidence may not locate unstable decisions, is tested in Week 3, before the runtime gate is built, and has a defined fallback. Because the project needs only open-source tools, one locally served model, public edge sources and modest compute, and involves no participants, it is feasible within a single execution term.

## 6. Expected Contributions and Conclusion {#ch6}

### 6.1 Proposal Summary

Attractor-style coding pipelines route work between phases using edge conditions written in natural language and judged by an LLM. Each transition receives a single model call whose confidence is not read and whose decision is not recorded in a form that would reveal disagreement across runs. As a result, two runs of the same workflow can take different paths without detection, and teams cannot tell whether a route reflects a stable judgment or a chance outcome.

The literature reviewed in Chapter 2 shows that LLM judgments vary between runs, most strongly near decision boundaries and even at temperature zero, and that part of this variation originates in the serving stack rather than in the model's reading of the input. Orchestration research responds by replacing natural-language conditions with typed predicates, at a cost in expressiveness that has been argued but not measured. The prior-art check in Section 2.9 found precedents for confidence-adaptive resampling and accept-or-escalate gating, but no study that applies them to workflow edge decisions with repeatability as the objective.

In response, this proposal presents the Confidence-Gated Edge Evaluator (Chapter 3). The evaluator accepts confident decisions after one call, re-evaluates uncertain decisions a bounded number of times, escalates decisions that do not settle, and records every outcome. Its thresholds are fitted offline, above a measured serving-stack noise floor. The evaluation (Chapter 4) compares single-shot, confidence-gated and predicate-hardened routing on a frozen corpus of real edge conditions, measuring consistency, cost and expressiveness against pre-specified success criteria. Chapter 5 sets out a ten-week plan for building and evaluating the mechanism in the execution phase.

### 6.2 Expected Artifact and Research Outcome

At the end of the execution phase, the following are expected to exist:

- The Confidence-Gated Edge Evaluator: a Python component (R1 to R5) that wraps an edge evaluation in an Attractor-style pipeline and writes an auditable record of every decision.
- The calibration harness: a replay runner, noise-floor sweep and threshold-fitting procedure (C1 to C4), together with the frozen edge corpus, the control-edge set and the fitted gate configuration.
- The evaluation data: raw and derived trace data for all three policies, versioned with their configuration metadata, and the predicate-rewrite records with their verdicts.
- The evaluation report: the results of the protocol in Chapter 4, including the band-conditional decomposition, the consistency-expressiveness comparison and an assessment of each success criterion, whether or not it is met.

### 6.3 Expected Contribution to Practice

The work is intended to make LLM-judged routing in coding pipelines more auditable. For teams that run such pipelines, the evaluator is expected to show where routing decisions are unstable and to make those decisions repeatable without requiring edge conditions to be rewritten. Because extra inference is spent only on uncertain decisions, the expected cost of that repeatability is a fraction of the cost of resampling every transition. The decision records are intended to give engineers and auditors a way to tell a stable judgment from a chance outcome after the fact, which is not possible from a single unrecorded call.

The calibration protocol is also expected to be useful on its own. A team could apply it to its own model and serving configuration to measure how often its edge decisions flip, and how much of that variation comes from the serving stack, before deciding whether to gate, restrict or leave its edge conditions unchanged.

### 6.4 Expected Contribution to Knowledge

The anticipated contribution is evidence rather than a new algorithm. As Section 2.9 established, confidence-gated resampling has precedents; what is new is its application, measurement and test in this setting. [Table 6.1](#tbl-contrib) lists the three intended contributions and the evidence that would support each.

| Intended contribution | Evidence that would support it | Answers |
|--------------------------------|--------------------------------------|--------|
| A first documented measurement of the run-to-run repeatability of LLM-judged edge decisions in a graph-structured coding pipeline | Per-edge flip rates with exact intervals for the single-shot baseline | EQ2, EQ4 |
| An empirical test of whether the expressiveness-versus-determinism trade-off between natural-language edges and typed predicates is forced | The position of the confidence-gated policy relative to the line joining the single-shot and predicate-hardened policies | EQ1 |
| A calibration protocol that separates semantic ambiguity from serving-stack noise | The control-edge noise floor and the noise-floor delta for each edge | EQ3 |

<p class="table-caption" id="tbl-contrib" markdown>Table 6.1. Intended contributions to knowledge and the evidence that would support them.</p>

A null result would also contribute. If the confidence-gated policy lands on the line joining the other two, the trade-off assumed by the orchestration literature would be measured rather than assumed. If model confidence does not locate the unstable decisions, that finding bears directly on every design that gates on LLM confidence.

### 6.5 Anticipated Limitations

The results are expected to be bounded in five ways:

- Consistency, not correctness. The study measures whether a decision repeats, not whether it is right; a policy can be consistently wrong.
- One configuration. The fitted thresholds apply to one model, version and serving stack. The protocol is expected to transfer; the numbers are not.
- A small corpus. Eight to twelve edge conditions drawn from public specifications support conclusions about direction and approximate size, not a general effect size.
- Edges in isolation. Frozen snapshots remove the upstream variation that a live pipeline carries, so the study describes individual edge decisions rather than end-to-end pipeline behavior.
- Statistics for independent raters. Agreement coefficients assume independent raters, which repeated samples of one model are not, so they are reported as supplementary measures with that caveat.

### 6.6 Readiness for Execution

The project is ready to proceed. The gap has been verified against the literature and narrowed by a documented prior-art check. The research question, supporting questions and evaluation questions are fixed and traced to one another. The mechanism and calibration harness are specified down to their components, interfaces and decision record. The evaluation design, metrics, baselines and success criteria are pre-specified, and a null result is interpretable. The work plan has milestones with checkable acceptance criteria, its main technical risk is tested in Week 3 with a defined fallback, and it requires only open-source tools, one locally served model, public edge sources and modest compute. No participants, proprietary code or institutional approvals are needed beyond approval of this proposal. The execution phase begins with the environment setup and the freezing of the edge corpus.

### 6.7 Conclusion

Natural-language edge conditions give coding pipelines expressive routing, but they make each transition depend on a single, unmeasured model judgment. This proposal sets out to measure how often those judgments change between runs, to separate model ambiguity from serving-stack noise, and to test whether a gate that spends extra inference only where the model is uncertain can make routing repeatable without giving up natural-language conditions. Whether the gate succeeds or the trade-off proves to be forced, the execution phase is expected to replace an untested assumption with evidence.

## Appendix: Literature Synthesis Matrix {#appendix}

This appendix extends the earlier synthesis matrix to the 18 sources retained by the primary literature search described in Section 2.2. Sources are grouped by the themes of Chapter 2: T1, judge decision consistency; T2, inference nondeterminism; T3, graph orchestration and routing; T4, restricted conditions and aggregation; T5, measurement of agreement and process; and S, the primary Attractor system sources. The sources added by the prior-art check are compared in [Table 2.3](#tbl-priorart).

| Source | Theme | Method | Key finding | Limitation and relevance to this proposal |
|------------|------|----------------|--------------------|----------------------|
| Haldar and Hockenmaier [[6]](#ref-haldar2025) | T1 | Repeated scoring of identical inputs by LLM judges | Intra-rater reliability is low; individual ratings can become "almost arbitrary in the worst case" | Rating scales, not routing decisions. Shows that a single judgment cannot be trusted alone |
| Lau [[7]](#ref-lau2026) | T1 | Repeated scoring across five models | Substantial variability despite expectations of stability at temperature zero | Single-turn scoring. Shows that setting temperature to zero does not fix repeatability |
| Gupta and Kumar [[20]](#ref-gupta2026) | T1 | Conformal prediction sets and transitivity checks | Aggregate violation rates of 0.8% to 4.1% hide that 33% to 67% of documents contain a directed 3-cycle | No workflow setting. Supports per-edge rather than pooled reporting |
| Zhao, Esmaeili and Fard [[21]](#ref-zhao2026) | T1 | Bias audit of judges on code generation, repair and test generation | Judge decisions shift with prompt biases while the code is unchanged, enough to change task-level conclusions | Bias direction, not repeatability. Shows that edge-condition wording acts as a prompt |
| Thinking Machines Lab [[22]](#ref-he2025) | T2 | Kernel-level diagnosis; batch-invariant kernels; 1,000-completion test | Lack of batch invariance is the primary cause; 80 unique completions of 1,000 without intervention, all identical with batch-invariant kernels | Requires control of the serving stack. Motivates local serving and the batch-size sweep |
| Fu et al. [[23]](#ref-fu2026) | T2 | Token-probability analysis across repeated inferences | Nondeterminism is significant for probabilities between 0.1 and 0.9 and small near 0 or 1; it can be estimated from one inference | Tokens, not workflow outcomes. Source of the initial uncertainty band |
| Messina and Scotta [[24]](#ref-messina2026) | T2 | Background temperature with an empirical estimation protocol | Formalizes the effective temperature induced by the inference environment at nominal temperature zero | Not yet independently replicated. Framing for the noise floor |
| Sarker et al. (GraphBit) [[10]](#ref-sarker2026) | T3 | Engine-governed graph over structured state predicates; GAIA tasks | Associates prompted routing with hallucinated routing and non-reproducible execution; replaces it with typed predicates | Asserts reproducibility without measuring the natural-language baseline. Template for P3 |
| Wei [[11]](#ref-wei2026) | T3 | Scheduler-theoretic framework; survey of 70 systems | Explicit graphs "trade some expressiveness for controllability, verifiability, and implementability" | Position paper without empirical results. Defines the trade-off this proposal tests |
| Dennis et al. [[27]](#ref-dennis2026) | T3 | Orchestration framework against in-context prompting on procedural tasks | Orchestrated system failed on 24%, 9% and 17% of conversations, against 11.5%, 0.5% and 5% in context | Conversational procedures, not coding. Questions whether graph routing pays for itself |
| Yang and Zhu [[28]](#ref-yang2026) | T3 | Design formulation for LLM-enabled workflows | Treats latency, reliability and cost as an explicit, designable trade-off | Workflow level; does not isolate the transition. Frames the cost criterion |
| Geng et al. [[29]](#ref-geng2025) | T4 | JSONSchemaBench: 10,000 real-world schemas, six constrained-decoding frameworks | Frameworks differ substantially in efficiency, coverage of constraint types and output quality | Measures validity, not repeatability. Informs structured decisions in the gate |
| Wang et al. [[30]](#ref-wang2023) | T4 | Self-consistency: majority over sampled reasoning paths | Majority voting improves accuracy over a single greedy decode | Accuracy, not auditability; resamples every input. Basis for the bounded resampler |
| Xu, Huang and Zhang [[31]](#ref-xu2026) | T4 | Schema validation with structure-aware voting | Pruning invalid outputs before voting over canonical forms improves robustness | Embodied planning, not workflow routing. Supports validating decisions before voting |
| Marzi, Balzano and Marchiori [[38]](#ref-marzi2024) | T5 | Krippendorff's alpha and its calculator | Alpha of at least 0.80 is satisfactory; 0.67 to 0.79 is the lower bound for tentative conclusions | Built for independent human raters. Reference thresholds for EQ4, with a caveat |
| Madiraju and Madiraju (RigorBench) [[41]](#ref-madiraju2026) | T5 | Process-discipline benchmark for autonomous coding agents | Structured process discipline improved process quality by 41% and outcome correctness by 17% on average | Per-run process quality, not run-to-run comparison. Precedent for evaluating pipeline behavior |
| StrongDM, Attractor specification [[4]](#ref-strongdm_spec) | S | Primary specification | Edges are selected by a fixed priority order over an outcome that an LLM handler may produce | Describes intended behavior only. Establishes where routing depends on a model call |
| StrongDM, attractorbench [[5]](#ref-strongdm_bench) | S | Specification-following benchmark | Evaluates whether agents implement a specification; run-to-run variability not yet characterized | Vendor-maintained. Confirms the measurement gap in the target system |

<p class="table-caption" markdown>Appendix Table. Literature synthesis matrix of the sources retained by the primary search.</p>

## References

<p id="ref-ejnioui2026topics" markdown>[1] Ejnioui, A. (2026). *Open research topics in software engineering in the era of AI: Principles, techniques, and attractors for non-interactive software factories* [Unpublished document].</p>

<p id="ref-willison2026" markdown>[2] Willison, S. (2026, February 7). *How StrongDM's AI team build serious software without even looking at the code*. https://simonwillison.net/2026/Feb/7/software-factory/</p>

<p id="ref-strongdm_attractor" markdown>[3] StrongDM. (n.d.). *Attractor*. StrongDM Software Factory. Retrieved October 1, 2026, from https://factory.strongdm.ai/products/attractor</p>

<p id="ref-strongdm_spec" markdown>[4] StrongDM. (n.d.). *Attractor specification* (attractor-spec.md) [Technical specification]. GitHub. Retrieved October 1, 2026, from https://github.com/strongdm/attractor/blob/main/attractor-spec.md</p>

<p id="ref-strongdm_bench" markdown>[5] StrongDM. (n.d.). *attractorbench: NLSpec instruction following benchmark* [Software repository]. GitHub. Retrieved October 1, 2026, from https://github.com/strongdm/attractorbench</p>

<p id="ref-haldar2025" markdown>[6] Haldar, R., & Hockenmaier, J. (2025). Rating roulette: Self-inconsistency in LLM-as-a-judge frameworks. In *Findings of the Association for Computational Linguistics: EMNLP 2025*. arXiv:2510.27106. https://arxiv.org/abs/2510.27106</p>

<p id="ref-lau2026" markdown>[7] Lau, F. (2026). *Same input, different scores: A multi model study on the inconsistency of LLM judge* (arXiv:2603.04417). arXiv. https://arxiv.org/abs/2603.04417</p>

<p id="ref-ayyagari2026" markdown>[8] Ayyagari, K. C. (2026). *Pinned and still unstable: Within-judge verdict variance and the noise floor of LLM-as-judge leaderboards* (arXiv:2609.33044). arXiv. https://arxiv.org/abs/2609.33044</p>

<p id="ref-yagubyan2026" markdown>[9] Yagubyan, A. (2026). *How consistent are LLM agents? Measuring behavioral reproducibility in multi-step tool-calling pipelines* (arXiv:2605.28840). arXiv. https://arxiv.org/abs/2605.28840</p>

<p id="ref-sarker2026" markdown>[10] Sarker, Y., Ullah, M. R., Molla, M., & Joty, S. (2026). *GraphBit: A graph-based agentic framework for non-linear agent orchestration* (arXiv:2605.13848). arXiv. https://arxiv.org/abs/2605.13848</p>

<p id="ref-wei2026" markdown>[11] Wei, H. (2026). *From agent loops to structured graphs: A scheduler-theoretic framework for LLM agent execution* (arXiv:2604.11378). arXiv. https://arxiv.org/abs/2604.11378</p>

<p id="ref-typesafe2026" markdown>[12] Almeida, D. (2026, September 15). *Introducing System One models & Jev*. TypeSafe AI. https://typesafe.ai/blog/introducing-system-one-models-and-jev</p>

<p id="ref-boehm2001" markdown>[13] Boehm, B., & Basili, V. R. (2001). Software defect reduction top 10 list. *IEEE Computer, 34*(1), 135–137. https://doi.org/10.1109/2.962984</p>

<p id="ref-hevner2004" markdown>[14] Hevner, A. R., March, S. T., Park, J., & Ram, S. (2004). Design science in information systems research. *MIS Quarterly, 28*(1), 75–105. https://doi.org/10.2307/25148625</p>

<p id="ref-codex2026" markdown>[15] Stanford CodeX. (2026, February 8). *Built by agents, tested by agents, trusted by whom?* Stanford Law School. https://law.stanford.edu/2026/02/08/built-by-agents-tested-by-agents-trusted-by-whom/</p>

<p id="ref-aggarwal2023" markdown>[16] Aggarwal, P., Madaan, A., Yang, Y., & Mausam. (2023). Let's sample step by step: Adaptive-consistency for efficient reasoning and coding with LLMs. In *Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing*. Association for Computational Linguistics. https://aclanthology.org/2023.emnlp-main.761/</p>

<p id="ref-jung2025" markdown>[17] Jung, J., Brahman, F., & Choi, Y. (2025). Trust or escalate: LLM judges with provable guarantees for human agreement. In *Proceedings of the International Conference on Learning Representations (ICLR 2025)*. arXiv:2407.18370. https://arxiv.org/abs/2407.18370</p>

<p id="ref-grotov2026" markdown>[18] Grotov, K., & Malykh, V. (2026). *How to speculate about uncertainty in agentic coding? A draft-model gate method* (arXiv:2609.05274). arXiv. https://arxiv.org/abs/2609.05274</p>

<p id="ref-tamba2026" markdown>[19] Tamba, H. (2026). *Necessary but not sufficient: Temperature control and reproducibility in LLM-as-judge safety evaluations* (arXiv:2606.26185). arXiv. https://arxiv.org/abs/2606.26185</p>

<p id="ref-gupta2026" markdown>[20] Gupta, M., & Kumar, D. (2026). *Diagnosing LLM judge reliability: Conformal prediction sets and transitivity violations* (arXiv:2604.15302). arXiv. https://arxiv.org/abs/2604.15302</p>

<p id="ref-zhao2026" markdown>[21] Zhao, Z., Esmaeili, A., & Fard, F. (2026). *Bias in the loop: Auditing LLM-as-a-judge for software engineering* (arXiv:2604.16790). arXiv. https://arxiv.org/abs/2604.16790</p>

<p id="ref-he2025" markdown>[22] He, H., & Thinking Machines Lab. (2025, September 10). *Defeating nondeterminism in LLM inference*. Thinking Machines Lab: Connectionism. https://thinkingmachines.ai/blog/defeating-nondeterminism-in-llm-inference/</p>

<p id="ref-fu2026" markdown>[23] Fu, T., Martínez, G., Conde, J., Arriaga, C., Reviriego, P., Qi, X., & Liu, S. (2026). *Beyond reproducibility: Token probabilities expose large language model nondeterminism* (arXiv:2601.06118). arXiv. https://arxiv.org/abs/2601.06118</p>

<p id="ref-messina2026" markdown>[24] Messina, A., & Scotta, S. (2026). Introducing background temperature to characterise hidden randomness in large language models. *Transactions on Machine Learning Research*. arXiv:2604.22411. https://arxiv.org/abs/2604.22411</p>

<p id="ref-rosen2026" markdown>[25] Rosen, J., & Rosen, S. (2026). *From agent loops to deterministic graphs: Execution lineage for reproducible AI-native work* (arXiv:2605.06365). arXiv. https://arxiv.org/abs/2605.06365</p>

<p id="ref-wahi2026" markdown>[26] Wahi, V. (2026). *LLM-as-a-judge is not an oracle: Why self-improving agents need deterministic guardrails* (arXiv:2609.02246). arXiv. https://arxiv.org/abs/2609.02246</p>

<p id="ref-dennis2026" markdown>[27] Dennis, S., Diamond, M., Patil, R., Shabahang, K., & Guo, H. (2026). *In-context prompting obsoletes agent orchestration for procedural tasks* (arXiv:2604.27891). arXiv. https://arxiv.org/abs/2604.27891</p>

<p id="ref-yang2026" markdown>[28] Yang, Y.-T., & Zhu, Q. (2026). *Toward reliable design of LLM-enabled agentic workflows: Optimizing latency-reliability-cost tradeoffs* (arXiv:2605.23929). arXiv. https://arxiv.org/abs/2605.23929</p>

<p id="ref-geng2025" markdown>[29] Geng, S., Cooper, H., Moskal, M., Jenkins, S., Berman, J., Ranchin, N., West, R., Horvitz, E., & Nori, H. (2025). *JSONSchemaBench: A rigorous benchmark of structured outputs for language models* (arXiv:2501.10868). arXiv. https://arxiv.org/abs/2501.10868</p>

<p id="ref-wang2023" markdown>[30] Wang, X., Wei, J., Schuurmans, D., Le, Q., Chi, E., Narang, S., Chowdhery, A., & Zhou, D. (2023). Self-consistency improves chain of thought reasoning in language models. In *Proceedings of the International Conference on Learning Representations (ICLR 2023)*. arXiv:2203.11171. https://arxiv.org/abs/2203.11171</p>

<p id="ref-xu2026" markdown>[31] Xu, J., Huang, T., & Zhang, K. (2026). *Structured self-consistency: A multi-task evaluation of LLMs on VirtualHome* (arXiv:2602.00611). arXiv. https://arxiv.org/abs/2602.00611</p>

<p id="ref-kim2026" markdown>[32] Kim, J., Yang, N., Min, K., & Jung, K. (2026). Reliability-aware adaptive self-consistency for efficient sampling in LLM reasoning. In *Findings of the Association for Computational Linguistics: ACL 2026*. https://aclanthology.org/2026.findings-acl.1085/</p>

<p id="ref-badshah2026" markdown>[33] Badshah, S., Emami, A., & Sajjad, H. (2026). Judge, retrieve, or abstain: Uncertainty-guarded LLM judging with provable risk guarantees. In *Proceedings of the Conference on Language Modeling (COLM 2026)*. arXiv:2608.17994. https://arxiv.org/abs/2608.17994</p>

<p id="ref-korthals2026" markdown>[34] Korthals, L., Akrong, E., Geller, G., Rosenbusch, H., Grasman, R., & Visser, I. (2026). Towards reliable LLM grading through self-consistency and selective human review: Higher accuracy, less work. *Machine Learning and Knowledge Extraction, 8*(3), 74. https://www.mdpi.com/2504-4990/8/3/74</p>

<p id="ref-chen2023" markdown>[35] Chen, L., Zaharia, M., & Zou, J. (2023). *FrugalGPT: How to use large language models while reducing cost and improving performance* (arXiv:2305.05176). arXiv. https://arxiv.org/abs/2305.05176</p>

<p id="ref-hu2026" markdown>[36] Hu, M., Hu, S., Guo, X., Wang, X., Wang, B., Zhang, P., Zha, D., & Xiao, J. (2026). *VStress: Correlation-aware auditing and adaptive budget allocation for repeated verifiers* (arXiv:2609.36958). arXiv. https://arxiv.org/abs/2609.36958</p>

<p id="ref-kohli2026" markdown>[37] Kohli, G. (2026). *Nine judges, two effective votes: Correlated errors undermine LLM evaluation panels* (arXiv:2605.29800). arXiv. https://arxiv.org/abs/2605.29800</p>

<p id="ref-marzi2024" markdown>[38] Marzi, G., Balzano, M., & Marchiori, D. (2024). K-Alpha Calculator, Krippendorff's alpha calculator: A user-friendly tool for computing Krippendorff's alpha inter-rater reliability coefficient. *MethodsX, 12*, 102545. https://www.sciencedirect.com/science/article/pii/S2215016123005411</p>

<p id="ref-luo2014" markdown>[39] Luo, Q., Hariri, F., Eloussi, L., & Marinov, D. (2014). An empirical analysis of flaky tests. In *Proceedings of the 22nd ACM SIGSOFT International Symposium on Foundations of Software Engineering (FSE 2014)* (pp. 643–653). https://doi.org/10.1145/2635868.2635920</p>

<p id="ref-geifman2017" markdown>[40] Geifman, Y., & El-Yaniv, R. (2017). Selective classification for deep neural networks. In *Advances in Neural Information Processing Systems 30 (NeurIPS 2017)*. https://proceedings.neurips.cc/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html</p>

<p id="ref-madiraju2026" markdown>[41] Madiraju, M. B., & Madiraju, M. S. P. (2026). *RigorBench: Benchmarking engineering process discipline in autonomous AI coding agents* (arXiv:2606.22678). arXiv. https://arxiv.org/abs/2606.22678</p>

