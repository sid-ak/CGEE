# AI-Use Log

This log records the AI-assisted work in the CGEE project, with one entry per task. Each entry is written in the pull request that completes the task. It is the source for the final report's AI-use disclosure and the AI-use note in the final presentation.

## Scope

- Covered: AI used for planning, coding, analysis, writing, editing and slides.
- Not covered: the locally served model whose edge decisions are studied. That model is part of the system under study, and its calls are recorded in the run traces, not here.

## Entry format

- Heading: the task number, linked to its GitHub issue.
- Body: a brief of how AI was used for the task. The brief has no fixed format yet.

## Entries

### Before T04

All AI-assisted work before T04, covering T01 ([#8](https://github.com/sid-ak/CGEE/issues/8)), T02 ([#9](https://github.com/sid-ak/CGEE/issues/9)), T04.1 ([#70](https://github.com/sid-ak/CGEE/issues/70)) and repository setup. Recorded November 19 and December 3, 2026, as one entry per day before the log moved to one entry per task.

Tool and model: Claude Code desktop app, Claude Opus 5.5 (`claude-opus-5-5`).

Work done:

1. Project status assessment.
   - Purpose: Summarize the research proposal, work plan and schedule, and compare the planned position at Week 4 with the actual project state.
   - Output: Assessment only, with no artifact. It concluded that the project had not started and that M1 and M2 (due Nov 15) were already missed.
2. Repository initialization.
   - Purpose: Initialize the Git repository and publish it to GitHub.
   - Output:
     - `README.md`, `.gitignore` and copies of the v1 planning documents (commit `ecef03e`).
     - Private GitHub repository `sid-ak/CGEE`.
3. Plan captured as GitHub issues.
   - Purpose: Convert every plan item into a GitHub issue, using a script outside the repository that parsed the plan tables.
   - Output:
     - Issues for milestones, tasks, weekly records, completion criteria, contributions and risks.
     - GitHub milestones with the plan's due dates, and labels.
     - T01 and T02 closed as completed on Nov 8.
4. Project guideline scan.
   - Purpose: Extract the requirements from four project guideline documents covering the final report, the presentation, planning and the project handbook.
   - Output: A requirements summary, including that an AI-use log is required, and a list of conflicts between the guidelines to resolve:
     - Grade weights.
     - Final presentation length.
     - Report draft timing.
5. AI-use log created.
   - Purpose: Create this log (T04.1, #70).
   - Output: `docs/ai_use_log.md` (commit `848ecaf`).
6. Identifier appendix.
   - Purpose: List every identifier scheme in the plan, the collisions between them and a proposed consistent scheme.
   - Output: `docs/appendix.md` (commit `eb63a1a`), later removed as too detailed (commit `59dc28d`).
7. Issue restructuring.
   - Purpose: Reduce the GitHub issues to a milestone → task hierarchy.
   - Output:
     - 18 issues for completion criteria, contributions and risks deleted. Their content moved into Risks, Completes and Evidence for sections in the milestone issues, and risk lines in the task issues.
     - One `component:` label per task, plus a `risk triggered` label. Work-package labels deleted.
     - Tasks and weekly records set to GitHub's Task issue type, replacing the type labels.
     - Weekly records detached from T30, and T30 marked as blocked by all thirteen.
     - README updated (commits `87ce32b`, `6e6adbd`, `4ccc307`).
8. Planning documents and institution references removed.
   - Purpose: Make the GitHub issues the only copy of the plan, and remove institution-specific references from the repository and issues.
   - Output:
     - `docs/planning/` deleted, and plan-document links removed from all issue bodies.
     - Issue titles, issue bodies, milestone descriptions, the repository description, the README and this log reworded (commit `06f0f03`).
9. Plain-English briefs for milestone M1.
   - Purpose: Open each issue with a plain-English explanation of what it is, how it fits the project and what it takes, starting with M1 for review.
   - Output:
     - "What this is" and "What it takes" sections, followed by the existing fields under "Details", on M1, T03, T04, T04.1, T05 and T06.
     - A shorter single-section version was tried and rejected in favor of this one.

10. Usage guide (December 3).
    - Purpose: Document how to reach the GPU machine, start the model server and run basic checks.
    - Output: `docs/usage.md` (commit `fa2005f`).
11. Automated pull-request review (December 3).
    - Purpose: Review every pull request with Claude before it merges, adapted from a workflow used in another of the author's repositories.
    - Output: `.github/workflows/claude-code-review.yml` (commit `6489ee0`, pull request #71).
12. Weekly records linked to tasks (December 3).
    - Purpose: Link each weekly record issue to the task issues it covers with GitHub's "Relates to" relationship.
    - Output: W02–W13 linked to their tasks, matching the author's W01 → T01 link.

Verification performed:

- Push results confirmed each commit reached `origin/main`.
- Issue creation: a dry run previewed the issue bodies and issue numbers, and GitHub API queries afterwards confirmed the counts, hierarchy and milestone due dates.
- Guideline scan: each requirement was located in the extracted guideline text, and quotes were taken verbatim.
- Appendix: a script confirmed that every identifier in the plan appeared in it.
- Issue restructuring:
  - Before deletion, a scan confirmed no remaining issue linked to the deleted ones.
  - The sub-issue removal and blocked-by calls were tested on W01 before running on all records.
  - GitHub API queries confirmed one component label per task, the Task type on every task and record, and T30's thirteen blockers.
- Institution references: a dry run confirmed no institution-specific term remained before applying, and a second run after applying reported no remaining changes.
- M1 briefs: the content was drawn from the research proposal and plan, and from the Week 3 progress notes for the hosted-API limitation and the hardware options.
- Usage guide:
  - The commands came from the session that set up the machine.
  - The request example had not yet been run in its curl form (checked in T05).
- Review workflow:
  - The YAML parsed.
  - The first run failed because the Claude GitHub App was not yet installed on the repository.
- Weekly links: tested on W02 first, then checked from the task side that every task except T30 relates to at least one week.
- Pending author review:
  - The README text.
  - The issue content against the original plan.
  - The guideline summary against the original documents.
  - The M1 briefs.

### T04 ([#11](https://github.com/sid-ak/CGEE/issues/11))

Claude Code (Claude Opus 5.5) proposed and wrote the repository layout from the folders listed in the issue, the folder READMEs, the decision-record setup (`docs/decisions/` with a template and ADR 0001), the README layout section and this log's move to one entry per task. The author chose the per-task log format and asked for decision records. Checked: the tree was listed after the change, and every folder README was read against the issue's folder list.

### T05 ([#12](https://github.com/sid-ak/CGEE/issues/12))

Claude Code (Claude Opus 5.5) did most of the hands-on work, with the author approving each step that spent money or downloaded files:

- Compared the serving options, read the cloud platform's documentation, and recommended a dedicated A40 virtual machine over the Mac and the platform's shared model gateway.
- Created the virtual machine and added the author's SSH public key through the platform's web console, after the author signed in.
- Installed the NVIDIA driver and vLLM over SSH, chose Qwen3.5-9B, and downloaded it pinned to a commit after the author approved the 19.3 GB download.
- Wrote the probe that confirmed log-probabilities and identical repeats, the server script, the environment manifest, ADR 0002 and the usage-guide changes.

Checks:

- Weight hashes compared with the hashes Hugging Face publishes for the pinned revision: all four matched.
- `scripts/probe_logprobs.py 10` gave one distinct result, both before and after a full restart of the machine and the server.
- `scripts/serve.sh` refused a second start while the server was running.
- The usage guide's curl example returned a token and its log-probabilities.

Mistakes along the way, each caught and fixed during the session:

- The first server start failed because the image has no C compiler.
- Two process checks matched their own command lines.
- Log timestamps were first estimated rather than read from the clock.

A local command log, not committed, has every command and its output.

### T03 ([#10](https://github.com/sid-ak/CGEE/issues/10))

Claude Code (Claude Opus 5.5) did the following:

- Extracted FR1–FR9 and the decision-record fields from the research proposal.
- Proposed the wording changes and the schema design: one record type for all policies with a gate-branch field, a boolean decision, a vote over the k resamples only, and human escalations recorded without a decision.
- Wrote the Pydantic models, the JSON Schema export, the example records, the tests, the Python project setup, the requirements document and ADR 0003.

It also raised an open question for calibration. T05 showed that repeats at temperature 0 are identical, so resampling will need a temperature above 0.

Checks:

- `uv run pytest`: 28 tests passed after the review fixes (a shared serving-setup model, rejected tied votes, required time zones).
- The tests were shown to fail when they should:
  - Editing an exported schema file made the drift test fail.
  - Disabling the majority rule made its test fail.
- `uv run ruff check src tests` passed, including the docstring rules.
- The automated review could not run the tests, so the PR adds a CI workflow that lints, tests and checks the exported schemas on every pull request.

Pending author review:

- The wording changes in `docs/requirements.md`.


### T06 ([#13](https://github.com/sid-ak/CGEE/issues/13))

Claude Code (Claude Opus 5.5) did the following:

- Wrote the replay runner (`cgee.replay`) and moved the server client into one shared module (`cgee.serving`), which reads every pinned setting from the environment manifest and `serve.sh`. The probe now uses the same client.
- Chose the provisional smoke-test edge: a test-suite output with one skipped and one expected-failure test, judged against "all tests passed".
- Moved the log-probability probe from `scripts/probe_logprobs.py` into the package as `cgee.probe`, so `scripts/` holds only standalone scripts, and replaced the copied distinct-results loop in the probe and the replay summary with one helper, `distinct_results`, in a neutral module (`cgee.results`) so the probe does not import the replay runner.
- After review, made the replay runner write its file only once every replay has succeeded, so a failed run leaves nothing in the append-only `data/` folder, and noted the probe's former path in `cgee.probe`, because the manifest's verification entries still name it.
- Ran the 30-replay smoke test and a batch-size probe for the open question on run-to-run variation, through an SSH tunnel to the serving VM.

Checks:

- The refactored probe reproduced the December 3 logprob to the last digit, so moving it onto the shared client did not change the request.
- All 30 smoke-test records validate against the decision-record schema, with replay indexes 0–29 and the full run metadata.
- `uv run pytest`: 40 tests passed. The replay tests use a real recorded server response, and two deliberate breakages were each caught by a test. A third breakage was not caught, which showed a dead comment check in the flag reader. The check was removed.
- `uv run ruff check` and `uv run ruff format --check` now lint the whole repository, not only `src` and `tests`.
- The batch-size probe ran on a temporary server with a larger batch limit, then the pinned server was restored and re-checked.

### Run log (no task)

Claude Code (Claude Opus 5.5) did the following:

- Discussed logging with the researcher. After the T06 review fix stopped failed runs from leaving files in `data/`, the researcher pointed out that a failed run then left no sign that it happened. The researcher chose a separate run log, keeping records files for completed runs only.
- Wrote the run log (`cgee.run_log`), its entry models (`RunStarted`, `RunFinished`) and exported schema, the replay runner's started and finished entries, and ADR 0005.
- Backfilled entries for the December 4 smoke run. The run predates the log, so its code version was worked out from commit times: the runner it used was committed four minutes after the run.
- After review, moved the server stand-ins the tests copied into one shared module (`tests/stand_ins.py`), corrected the data folder README and cut the facts it repeated from ADR 0005, and made a run that cannot read its code version stop with a clear error before any request.

Checks:

- `uv run pytest`: 53 tests passed. Three deliberate breakages were each caught: writing the started entry after the replays, counting `data/` changes as modified code, and not logging a failed run.
- A test checks that the completed runs in the committed log are exactly the records files in `data/`.

### T06.1 ([#84](https://github.com/sid-ak/CGEE/issues/84))

Claude Code (Claude Opus 5.5) did the following:

- Read the proposal, the M1 results and the batch-size probe, and pointed out where the pilot conflicts with M2: the protocol and the corpus selection criteria depend on its outcome, and pilot edges drawn from the same specifications would shrink the corpus pool.
- Created the M1.5 milestone and its task issues, and recorded M2's new dependency on it in the M2, T07 and T09 issues.
- Asked the researcher the open design questions. The researcher chose the plan's home (ADR 0006, with changes as superseding ADRs), the flip threshold, the test for "the first call predicts the flips", the record format, the edge sources and the reasoning format.
- Wrote ADR 0006 with the design, measures and decision rules, and the analysis script that applies the rules, before any pilot data exists.
- Read vLLM's argument parser source to check that a flag given twice takes its last value, which the temporary server relies on.

Checks:

- The analysis was tested on constructed cells for each outcome, A, B and C, and against known Clopper-Pearson intervals.
- Two deliberate breakages of the analysis (a threshold of 2, and skipping the predicts test) were each caught by a test.

### T06.2 ([#86](https://github.com/sid-ak/CGEE/issues/86))

Claude Code (Claude Opus 5.5) did the following:

- Read the Attractor specification for natural-language routing questions. Its edge conditions are code-evaluated expressions, and its only natural-language routing questions are a "Tests passing?" gate label and a review gate's Approve and Fix choice.
- Wrote eight candidate pilot edges: seven seeded, and one from the specification's review gate. With the smoke-test edge, the candidates cover each closeness class three times.

Checks:

- Screened the nine candidates on the pilot server. Only the smoke-test edge landed in the moderate class, so four more candidates were written and screened. The set run was every close and moderate edge (three and two) plus the three edges written as clear: eight edges. The researcher asked for the pilot steps to be run end to end, so the set followed the band rules rather than a separate approval. The screening records are in `data/pilot/screening/`.

### T06.3 ([#87](https://github.com/sid-ak/CGEE/issues/87))

Claude Code (Claude Opus 5.5) did the following:

- Wrote the pilot runner (`cgee.pilot`), the pilot record model and its exported schema, and the temporary server's manifest, and made `serve.sh` pass extra arguments on to vLLM.
- Moved the run logging that the replay runner did into one shared function (`record_run`), so the pilot runner reuses it rather than copying it.
- After review, made the replay's request wait for every background request's first streamed output and count only those still in flight, read the verdict word from the text so `: yes` and `yes.` count, and made `run` skip cells that already have records, so a failed cell can be rerun without duplicating the others. A second review led to one shared cell-key helper, and to background streams that raise on an error chunk or on ending without output.

Checks:

- `uv run pytest`: 102 tests passed, using the recorded server response and a constructed reasoning answer. The mixed-load test checks that each replay's request is sent only after all 15 background requests have streamed their first output, and that all 15 are still running when it is sent.
- Three deliberate breakages were each caught: reading the first verdict marker instead of the last, counting only one spelling of "yes", and creating the records folder before a run's replays succeed.
- After review, five more deliberate breakages were each caught: sending the replay's request without waiting for background output, counting every background request rather than those running, never skipping completed cells, reading the verdict from the marker itself, and the earlier spelling match for "yes". Ignoring stream errors and accepting an empty stream were each caught too.
- A copy of `serve.sh` with `vllm` replaced by `echo`, run with bash 5, showed that no extra arguments leave the pinned command unchanged and that extra arguments come last.
- The pilot commands in the usage guide were run against the server, as T06.4 records.

### T06.4 ([#88](https://github.com/sid-ak/CGEE/issues/88))

Claude Code (Claude Opus 5.5) did the following:

- Ran the reproduction pilot from the local machine through an SSH tunnel, after the researcher started the VM: started the temporary server, screened the edges, ran all 32 cells (8 edges, 960 replays) and ran the analysis.
- Restored the pinned server afterwards and checked it with the probe.
- Committed the four extra candidates only after the run had started. All four edge files were uncommitted until then, so ten run log entries are marked as modified code: the eight screening runs of those candidates and the first two cells of the full run. The program code was unchanged throughout.

Checks:

- Before screening, checked against the live server that vLLM used `--max-num-seqs 16` and that the first streamed chunk arrives once the answer has started. Both are recorded in `configs/pilot_server.yaml`.
- No run failed, and the pilot server's log had no errors, so no background stream ended in an error while the pilot ran on the code before the stream-error check was added.
- `uv run python -m cgee.pilot_analysis` gave outcome C: no cell had a minority answer, so no close-call edge had a meaningful flip.

### T06.5 ([#90](https://github.com/sid-ak/CGEE/issues/90))

Claude Code (Claude Opus 5.5) did the following:

- Showed the researcher where the build-warnings answers split under load: the same first 51 tokens, then one word, then opposite verdicts. The researcher judged that a flip across load conditions is non-determinism under realistic conditions, since a pipeline cannot choose its server's load.
- Wrote ADR 0007, with a varied load level, pooled cells across all loads, and ADR 0006's rules applied to both, and committed it before any follow-up call.
- Turned the pilot's background traffic into one class used by both the mixed and the varied load, added load selection and an output folder to the runner, and added a baseline folder, pooled cells and a share-based threshold to the analysis.
- Merged #89 at the researcher's request, then ran the 16 varied cells (480 replays) through an SSH tunnel after the researcher started the VM, ran the analysis, and restored the pinned server.

Checks:

- `uv run pytest`: 110 tests passed. Five deliberate breakages were each caught: recording 15 in flight instead of counting, making varied replays wait for all background output, a fixed count of 3 instead of a share, pooling that keeps loads apart, and ignoring the baseline folder.
- `uv run python -m cgee.pilot_analysis` regenerated the first pilot's results byte for byte after the analysis changes.
- No run failed, and the pilot server's log had no errors.

### T06.6 ([#92](https://github.com/sid-ak/CGEE/issues/92))

Claude Code (Claude Opus 5.5) did the following:

- Showed the researcher that both no answers of the varied run were sent with 10 or more background requests running, and that the record's count at send time could not say what the server was doing when an answer forked. The researcher chose the design: build-warnings alone at 200 replays per format, 10 to 15 running requests held by 10 steady and 5 pausing workers, a per-answer timeline, and the work added to PR #91.
- Wrote ADR 0008 and committed it before any call.
- Added per-worker idle gaps, the high load, streamed replays rebuilt into the unstreamed response shape, a timeline in each high-load record, and a `check-streaming` command. Ran the check on the quiet pilot server before the run and recorded it in `configs/pilot_server.yaml`.
- At the researcher's request, added an environment section, generated from the records, manifests and run log, to every pilot results file, so each results file states what it was produced on.
- Added the fork analysis and further pooled folders to `cgee.pilot_analysis`, in a separate worktree so the run's checkout stayed unchanged.
- Ran the 2 high-load cells (400 replays) after the researcher started the VM, ran the analysis, and restored the pinned server.

Checks:

- `uv run pytest`: 130 tests passed. Fifteen deliberate breakages were each caught, among them replays that skip the wait for background traffic, an empty timeline, all 15 workers pausing, records built before background requests finished, a streaming check that always reports identical, forks taken from the first rather than the nearest majority answer, and pooled cells that keep unanalysed edges.
- A trial of 3 replays per format into a scratch folder and log, before the run, showed that background requests still running at the end of an answer had no counts. Records are now built once the traffic stops.
- Regenerating the two earlier results files added the environment section and changed nothing else.
- Both runs are logged with commit `0fb073c` and no uncommitted changes. `uv run python -m cgee.probe 10` on the restored pinned server printed `distinct results across 10 runs: 1`, with the reference logprob.

### T06.7 ([#94](https://github.com/sid-ak/CGEE/issues/94))

Claude Code (Claude Opus 5.5) did the following:

- At the researcher's request for one more run "at 15 requests always", created T06.7, wrote ADR 0009 and committed it with the code before any call. The design, build-warnings in both formats at 200 replays, followed ADR 0008 so that the two runs differ only in the load.
- Added a constant load, in which all 15 background workers send without pause, with the high load's streaming and timeline. The loads that record a timeline are now one shared constant used by the runner and the record format.
- Ran the 2 constant-load cells (400 replays) after the researcher started the VM, and ran the analysis.
- The researcher had meant 15 requests producing output throughout, not 15 on the server. Checked against the one-word cell's timelines: all 15 were on the server at every send, and all 15 were producing at 71 of 200. Reported this, with a design that would hold 15 producing for a whole answer. The run finished before the researcher chose whether to stop it, and is kept as recorded under ADR 0009.
- Added the constant-load run to the Milestone 1.5 explanation.

Checks:

- `uv run pytest`: 133 tests passed. Breaking the constant load's pauses, and leaving it out of the loads that run under background traffic, were each caught.
- Regenerating the four results files changed nothing.
- Both runs are logged with commit `63db68f` and no uncommitted changes. The VM was stopped before the pinned server was restored, so it must be restored and probed when the VM next starts.

### T06.8 ([#96](https://github.com/sid-ak/CGEE/issues/96))

Claude Code (Claude Opus 5.5) did the following:

- Showed the researcher that not every build-warnings flip came from the comma: the 87 no answers of the high and constant runs were locked in at six different one-word swaps. Their verdict probabilities were lower than the yes answers' but often as high, and the records kept no per-token alternatives to measure the swaps.
- The researcher narrowed the study to reasoning answers under the high and constant loads, chose all 8 pilot edges at 200 replays, and then two stages with a 0 to 1 second gap to cut the run from about 4.5 to about 1.25 hours.
- Created T06.8, wrote ADR 0010 and committed it with the code before any call. The runner gained answer-format selection, a replay gap, kept token alternatives and a top-up stage; the analysis gained merged stages, a report pooling a run's own loads, lock-in points with the margin there, and verdict probabilities by route.
- Merged PR #95 into `dev` at the researcher's request, after checking the claim its review flagged.
- Ran a 3-replay trial into a scratch folder, which confirmed that the first kept alternative is always the chosen token. Ran review-approve and build-warnings, then stopped the run at the researcher's request before the other 6 edges. The stopped cell is logged as failed with no records kept.
- Found in the kept alternatives that every lock-in point is an exact tie or a one- or two-step gap of 0.125 in log-probability between two tokens, and reported the bfloat16 reading of it as unverified.
- Restored the pinned server and added the run to the Milestone 1.5 explanation.

Checks:

- `uv run pytest`: 147 tests passed. Twelve deliberate breakages were each caught, among them a top-up that never or always runs, a stage numbered from 0 or seeded as the first stage, an ignored replay gap, stages merged without checking their indices, a lock-in found one token early, a rival gap with its sign flipped, and the first-call folder pooled in.
- Regenerating the four earlier results files changed nothing.
- Every completed run is logged with commit `1ab25b3` and no uncommitted changes. `uv run python -m cgee.probe 10` on the restored pinned server printed `distinct results across 10 runs: 1`, with the reference logprob.

### T06.9 ([#98](https://github.com/sid-ak/CGEE/issues/98))

Claude Code (Claude Opus 5.5) did the following:

- Explained the reasoning-under-load results in plain terms, showed that no pilot probability is exactly 0 or 1 and that ADR 0006 set the 0.3 to 0.7 test alongside the proposal's 0.1 to 0.9 band rather than narrowing it, and that build-warnings' one-word answers never flipped.
- At the researcher's request, designed a verdict-first run: build-warnings, constant load, the verdict as the reply's first word and the reasoning after it, 50 replays at the researcher's choice.
- Fixed the three notes of PR #97's review on its branch, each with a test that fails without the fix, then merged PR #97 into `dev` under the researcher's standing permission.
- Created T06.9, wrote ADR 0011 and committed it with the code before any call. Added the verdict-first format, kept the runner's default formats to one-word and reasoning, and added the gap between yes and no at the verdict token to the analysis.
- Ran a 3-replay trial into a scratch folder, the quiet-server first call and the 50 constant-load replays, ran the analysis, read the answer by hand, restored the pinned server, and added the run to the Milestone 1.5 explanation.

Checks:

- `uv run pytest`: 157 tests passed. Eight deliberate breakages were each caught: the three review fixes undone, the verdict-first question or verdict read as the reasoning format's, the default formats widened, a weaker spelling overwriting the best one, and the wrong step size.
- Regenerating the five earlier results files changed only the reasoning-under-load results, which gained the verdict-gap section.
- Both runs are logged with commit `f63937e` and no uncommitted changes. `uv run python -m cgee.probe 10` on the restored pinned server printed `distinct results across 10 runs: 1`, with the reference logprob.

### T06.10 ([#100](https://github.com/sid-ak/CGEE/issues/100))

Claude Code (Claude Opus 5.5) did the following:

- Explained to the researcher how the experiments bear on CGEE: the verdict token's probability misses the flips, flips are locked in at tied or near-tied tokens mid-reasoning, ties are always broken the same way at a given position, and a deterministic server makes a fragile answer repeatable without making it well founded. Listed where the study had drifted from the proposal.
- Fixed PR #99's review finding and merged it into `dev` at the researcher's request.
- At the researcher's request, moved ADRs 0006 to 0011 to `docs/experiments/` as Experiments 1 to 6. Each keeps its plan as registered, with headings moved one level down, below a new results section and the commit that registered it. The decision records are again ADRs 0001 to 0005. The per-run results moved from the Milestone 1.5 explanation to the experiments, and every reference was repointed.
- Wrote the Proposal Drift page and the Per-Edge Fragility Gate page, following the researcher's direction: the serving condition is recorded as pinned at first and evolved through the experiments, whether build-warnings enters the corpus depends on the quality of real edge conditions, which in Attractor-style pipelines are mostly if/else checks, and the gate is described in full on its own page only.

Checks:

- `uv run --group docs zensical build --strict`: builds. Every in-page link anchor was checked against the built site.
- `git diff -M --stat` shows each experiment as a rename of its ADR, and each plan section's text unchanged apart from its heading level.

### T07 ([#14](https://github.com/sid-ak/CGEE/issues/14))

Claude Code (Claude Opus 5.5) did the following:

- Surveyed the public Attractor sources: the specification, the benchmark, the product page's example edges, the community implementations the product page lists, and repositories a GitHub search found. Found that edge conditions are expression checks, and that the natural-language judgment sits in the prompt of the node whose output the condition tests.
- Wrote the selection criteria and committed them before the inventory: the sampling frame, open licenses only, routing points and their deciding nodes, four ways a route is chosen, the classes of model-decided conditions, and a draw of 12 with `random.Random(0)` covering every source. Committed two clarifications before the inventory, each stating what changed: which route is yes, when routing points are one condition, what is not a pipeline, and that a README can place a repository in the frame.
- Copied 15 licensed sources at pinned commits, with their licenses, and listed every repository and file left out, with the reason.
- Wrote `cgee.harvest`, which parses the DOT graphs, finds 286 routing points, checks the hand classification, draws the corpus and writes the inventory.
- Classified the 179 model-decided routing points by hand into 144 conditions: 101 predicate-like, 35 judgments, 5 out of scope and 3 with no stated condition. Updated the Proposal Drift page with the finding.
- Fixed the pull request review's finding that the draw ordered sources by code point while the criteria say alphabetical order. The draw now ignores case, which changed 6 of the 12 conditions, and a test fails on code-point order.

Checks:

- `uv run python -m cgee.harvest`: every model-decided routing point is classified once, and every quoted decisive text is found word for word in its prompt.
- `uv run pytest`: 183 tests passed, including tests that the classification check reports a misquote, a doubled entry, a wrong yes route and an unclassified point.
- `uv run --group docs zensical build --strict`: builds with no issues.

### T08 ([#15](https://github.com/sid-ak/CGEE/issues/15))

Claude Code (Claude Opus 5.5) did the following:

- Wrote the snapshot rules and committed them before any snapshot. They cover:
    - What a snapshot holds.
    - Corpus snapshots that leave their condition in question, because the negative controls already measure the noise floor.
    - Negative controls drawn from the harvest's predicate-like conditions with the corpus's seeded draw, alternating yes and no.
    - Build-warnings as the positive control.
    - How each condition is worded.
- Before drawing the controls, quoted the decisive text of every predicate-like condition that states one, 87 of 101, so the control pool depends on the sources rather than on which conditions had been quoted. This went into the T07 pull request.
- Added the corpus edge schema and `cgee.corpus`. The tool checks that the edge files are exactly the harvest's draw, writes the manifest of snapshot hashes, and with `--check` fails on any change.
- Wrote the 12 corpus snapshots and the 6 control snapshots from each condition's source prompt alone, with no model call. Each records the author's answer and the evidence behind it.

Checks:

- `uv run python -m cgee.corpus`: the first run reported two controls that did not match the draw. They had been written from a preview taken before the pool's last change. Both were rewritten for the conditions actually drawn, and the check then passed.
- `uv run pytest`: 200 tests passed. Editing one committed snapshot made both the manifest test and `uv run python -m cgee.corpus --check` fail, and restoring it made them pass.
- The positive control's hash in the manifest equals the snapshot hash in the pilot's build-warnings records.

After the pull request review:

- The T07 draw now follows the criteria's alphabetical order. That changed 6 corpus conditions and 5 controls. Their edge files were replaced with new snapshots written by the same rules, and no model had been called on the replaced ones.
- The manifest now hashes every whole edge file as well as its snapshot, so rewording a question also fails the check. `--check` failed after a space was added to one condition, and passed again once it was removed.
- The draw and the identifier map are shared with `cgee.harvest`, and the CLI and the test share one freeze path.

### T09 ([#16](https://github.com/sid-ak/CGEE/issues/16))

Claude Code (Claude Opus 5.5) did the following:

- Wrote evaluation protocol v1 from ADRs 0006 and 0007 and the frozen corpus. It covers:
    - The edges and the serving condition.
    - What one transition is under each of the four policies, including that an escalation without a typed rule takes a route of its own.
    - The procedure, with an owner task for every step.
    - Replay counts: two-stage calibration as in Experiment 5, 50 per policy in the final runs, and the pinned arm's three reasoning answers and one verdict-first answer.
    - Every metric with its owner task.
    - Ten draft analysis rules, which T15 exercises and T21 freezes.
- Estimated the run volume from the protocol's counts and the run log's timing of Experiment 5.
- Replaced the README overview's description of the proposal's three-policy design with the current four policies.

Checks:

- Checked the volume arithmetic against the replay counts: 950 and 1,050 calibration replays, 2,250 first answers in the final runs.
- Read the run log for Experiment 5's constant-load stages: 248 seconds for 50 replays and 735 seconds for 150, the basis of the 5-second estimate.
- `uv run --group docs zensical build --strict`: builds with no issues.

After the pull request review: the positive control's pilot figures are now given once, as minority shares, since the protocol's flip rate is a different statistic, and the procedure table's cells use sentences instead of semicolons.

### T10 ([#17](https://github.com/sid-ak/CGEE/issues/17))

Claude Code (Claude Opus 5.5) did the following:

- Merged the M2 pull requests into `dev` after their reviews were clean, tagged the frozen corpus `corpus-v1`, and closed M2 and its tasks, at the researcher's request.
- Added version 2 of the decision record. It keeps every model call of a decision with its full answer, verdict, load, timeline and most likely tokens, so P2's votes and P4's branches fit the same shape later. A reasoning answer with no verdict is recorded with no decision. The fields a pilot record and a model call share moved into one base model.
- Turned the pilot runner into a runner for both: the cell runner and the staging loop take a record kind that names the runs and picks the server settings and the records written.
- Added `cgee.study`. The busy arm asks the constant load in two stages and always tops up the positive control. The pinned arm asks 3 reasoning answers and 1 verdict-first answer per edge. With no edges given, it asks the frozen corpus after checking it against its manifest.

Checks:

- `uv run pytest`: 214 tests passed. The pilot's tests passed unchanged after the refactor, and removing the positive control's top-up made its test fail.
- Every one of the 2,817 pilot records and 30 smoke decision records on disk still validates against the changed models.
- End to end on the VM, into a scratch folder with its own run log, at commit `bda91e9`:
    - Busy arm, on the temporary server with `--max-num-seqs 16`: `uv run python -m cgee.study busy corpus/edges/corpus-drift-detected.json --replays 3 --top-up 0` wrote 3 valid version 2 records. Each has 15 background requests in flight at send, a timeline, 5 alternatives at every token and batch size 16. All three answered yes.
    - Pinned arm, after restoring the pinned server: `uv run python -m cgee.study pinned corpus/edges/corpus-drift-detected.json` wrote 3 identical reasoning answers, all yes, and 1 verdict-first answer, no. The records have batch size 1 and no load. `uv run python -m cgee.probe 10` then printed `distinct results across 10 runs: 1`.
- Corrected ADR 0007's consequence on batch-invariant kernels at the researcher's direction. They remove run-to-run flips on this stack only, so they are a reference point and not a judgment of the gate, which is meant for stacks outside the operator's control.

### T11 ([#18](https://github.com/sid-ak/CGEE/issues/18))

Claude Code (Claude Opus 5.5) did the following:

- Started the busy-arm calibration of the frozen corpus with `uv run python -m cgee.study busy`, from a worktree of its own so that no edit could mark its runs as run on modified code. Restarted it after the first attempt stopped when the VM was stopped; the runner skipped the finished stage.
- Wrote `cgee.calibration`. It merges each cell's stages and refuses a repeated replay. It reports each edge's answers, minority share with its interval and flip rate, and the noise floor as the negative controls' mean flip rate. It checks the positive control against the pilot's two constant-load runs, and reports on the pinned arm whether each edge's reasoning answers are identical and whether its formats agree.
- Ran the pinned arm with `uv run python -m cgee.study pinned`, again from a worktree of its own, and generated the calibration report. No corpus edge or negative control flipped in 50 replays, and the positive control flipped as in the pilot. Every pinned reasoning answer repeated exactly, and two corpus edges reached different verdicts in the two formats.

Checks:

- `uv run pytest`: the calibration tests cover merged stages, a refused repeat, the busy summary's counts and flip rate, and the pinned arm's format disagreement.
- `grep -c '"code_modified":true' data/run_log.jsonl`: 11, the same as before calibration, so every calibration run ran on committed code.

### T11.1 ([#102](https://github.com/sid-ak/CGEE/issues/102))

Claude Code (Claude Opus 5.5) did the following:

- Wrote `cgee.fragility`. It finds an answer's near-ties before its verdict and branches each by continuing the answer from the rival token, through vLLM's `continue_final_message`. It records each branch with its verdict read from the whole branched answer. Each check is one logged run, on the pinned server or under the constant load.
- Made the gate's settings fittable offline: every near-tie up to a gap of 0.5 is branched once, and the report finds the smallest gap and branch limit that flag exactly the pilot edges known to flip, and whether the branches reproduce build-warnings' lock-in points.
- At the researcher's direction, wrote each gate's preconditions into ADR 0006:
    - P2 at temperature 0 needs a stack that adds noise.
    - P4 needs per-token probabilities and continuation from a prefix.
    - P4's gap is fitted per model and stack.
    - The study asks every condition through its own question.
- Checked the installed vLLM for batch-invariant kernels: version 0.34.0 has a `VLLM_BATCH_INVARIANT` switch, which on Ampere GPUs such as the A40 replaces the matrix multiplications with Triton kernels. Whether that makes this model batch-invariant end to end is not yet tested.

- Asked the 8 pilot edges on the pinned server and branched their first answers on the pinned server and under the constant load. Compared build-warnings' branches with Experiment 5's lock-in points by the words swapped, not only by position, which showed that tokens 47 and 50 lie on other answers' paths. Recommended keeping P4 on that reading of the acceptance check, which the Milestone 3 explanation records.
- When a corpus edge's first answer had no exact tie, the branch run failed, because the run log refuses a run of no calls. Changed `check_edge` to skip such an answer and P4's flag to pass it, with tests for both, and branched the remaining edges.
- When the VM became unreachable mid-run, left the interrupted check as the run log records it, and branched that edge again once the VM was back.

Checks:

- `uv run pytest`: the fragility tests cover near-tie detection, the branch request, branch records, flags by gap and limit, the fitted setting, and an answer with no near-tie.

### T12 ([#19](https://github.com/sid-ak/CGEE/issues/19))

Claude Code (Claude Opus 5.5) did the following:

- Wrote the gate fitting rules and committed them before any calibration result was read. At the researcher's request, moved them into Experiment 7 unchanged and removed the separate page.
- At the researcher's request, registered Experiment 7: whether signals in one busy-server answer predict how often its edge flips. The signals are the verdict's log-odds, the near-tie and exact-tie counts, mean entropy, the proposal's band, format disagreement and P4's flag. It was committed and pushed before any calibration result was read. The design moved from the pinned answer to every busy-server answer after the researcher asked why the quiet server's answer was used, since the gate is meant for stacks nobody controls.
- Added gate configuration version 2, with P2's settings and P4's settings or its drop reason. Wrote the fitter (`cgee.gate_fit`) and the Experiment 7 analysis (`cgee.predictors`), whose shuffle test reorders whole edges because one edge's answers are not independent.
- Ran the analysis and the fit. No edge flipped, so Experiment 7's tests are not decidable and P2 gates no edge. Wrote Experiment 7's results, the usage guide's calibration, fragility and gate-fit sections, and the Milestone 3 explanation.

Checks:

- `uv run pytest`: 251 tests passed. They cover the vote probabilities against hand counts, the threshold, k and margin, the configuration's version rules, and the predictors' signals, ranks and shuffle test.

### Confidence gate (no task)

Claude Code (Claude Opus 5.5) did the following:

- At the researcher's direction to keep testing the proposal's confidence gate, explained why build-warnings flips: its question turns on whether a build with warnings is "clean", and the verdict is decided by tied words early in the reasoning.
- Drafted a boundary set of 24 edges in four evidence steps. At the researcher's questions, cut it to the edges between the ends, then to one variant per condition with a 10-replay first stage. Registered it as Experiment 8, added the `boundary` edge role and `scripts/boundary_edges.py`, and ran the busy arm. At the researcher's direction, skipped the pinned arm and recorded the amendment before analysis. One of six edges flipped.
- Registered Experiment 9, three narrower variants testing whether a single borderline item under an unsettled word makes a condition flip, and ran it. None flipped, and the hypothesis was dropped.
- Counted the verdict log-odds of every busy answer outside the registered tests. At the researcher's approval, wrote ADR 0008, which fixes P5's cutoff before any final run, and added P5 to the protocol and the README. The first count rounded shares to two decimals and so missed one build-warnings answer above 5; review caught it, and the cutoff became 6, which gates all 250 answers of the two flipping edges and 10.7% of the 980 others, counted exactly.

Checks:

- `uv run pytest`: 262 tests passed, including the boundary role's identifier rule.
- `uv run python scripts/boundary_edges.py --check`: the committed boundary edges match the script.
- `grep -c '"code_modified":true' data/run_log.jsonl`: 11, unchanged, so every boundary run ran on committed code.

### T13 ([#20](https://github.com/sid-ak/CGEE/issues/20))

Claude Code (Claude Opus 5.5) did the following:

- Wrote the runtime gate (`cgee.runtime`). It makes one decision under P1, P2, P4 or P5, reads every setting from the gate configuration, and escalates an unsettled vote or a branch that turns the verdict to a meaning-preserving typed rule or a person. The caller supplies how requests are sent, so one runtime serves the pinned server, the constant load and recorded answers.
- Extended the decision record for the new policies: P2 and P4 as policies, resample and branch calls, a branched gate path, and votes that count answers with no verdict. Added gate configuration version 3 for P5's cutoff and wrote `calibration-2`.
- Proposed finishing P4's decisions on the pinned server in a second step, because its branches run there and the GPU holds one server at a time.

Checks:

- `uv run pytest`: the runtime's tests pass, and disabling P4's escalation made its test fail.

### T14 ([#21](https://github.com/sid-ak/CGEE/issues/21))

Claude Code (Claude Opus 5.5) did the following:

- Copied five real answers and seven real branches from the calibration and fragility records into `tests/fixtures/recorded_calls.json`, each naming its source, and tested every gate path on them: accepted, settled, escalated to a person or a typed rule, branched, and refused configurations.

Checks:

- `uv run pytest tests/test_runtime.py`: all pass.

### T15 ([#22](https://github.com/sid-ak/CGEE/issues/22))

Claude Code (Claude Opus 5.5) did the following:

- Wrote the policy pilot (`cgee.policy_pilot`) and ran P1, P2, P4 and P5 on three corpus edges and the positive control, 10 decisions each, and finished P4's decisions on the pinned server.
- The first busy run failed on its first call: it built background timelines while background requests were still running, which the record format refuses. The fix waits for those requests to finish; one live call validated it before the rerun.
- The branch step first reused the busy step's run ID, which the run log requires to be unique. Gave the branch step its own ID. The four runs were first renamed in place; at review, which noted that raw records are never edited, removed them and ran the branch step again under the new IDs.
- Recorded four corrections for protocol version 2 in the protocol: P2 on the positive control, P4's two-step runs, a server-time estimate of about 6 hours, and how escalations read in the flip rate.

Checks:

- `grep -c '"code_modified":true' data/run_log.jsonl`: 11, unchanged, so every pilot run ran on committed code.

### T18 ([#25](https://github.com/sid-ak/CGEE/issues/25))

Claude Code (Claude Opus 5.5) did the following:

- Rewrote each of the 12 corpus conditions as a rule over typed state (`cgee.predicates`), with a verdict on whether it preserves meaning and the reasoning. The test: the condition or its source names a mechanical criterion over recorded facts. Three do: drift-detected, game-logic-coverage, whose source names more than 80% coverage, and semantic-fidelity. One has no rewrite.

Checks:

- `uv run pytest tests/test_predicates.py`: every corpus edge has one entry, and escalation uses only meaning-preserving rules.

### T19 ([#26](https://github.com/sid-ak/CGEE/issues/26))

Claude Code (Claude Opus 5.5) did the following:

- Wrote a minimal Attractor-style executor (`cgee.executor`) that walks a DOT pipeline with the harvest's parser and routes each bound condition through the runtime gate, stopping at the review node on an escalation. Ran the dry run on the pinned server under P5 and P4. The first dry run wrote an unlogged trace, which the run-log test refused; the executor now logs each decision as a run, the unlogged traces were removed, and the dry run was run again.

Checks:

- The dry runs went from start to exit, and every traced decision validated against the decision record schema.
