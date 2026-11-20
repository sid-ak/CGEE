# AI-use log

This log records every AI-assisted step in the CGEE project. It is the source for the final report's AI-use disclosure and the AI-use note in the final presentation.

## Scope

- Covered: AI used for planning, coding, analysis, writing, editing and slides.
- Not covered: the locally served model whose edge decisions are studied. That model is part of the system under study, and its calls are recorded in the run traces, not here.

## Entry fields

Each entry records:

- Date.
- Tool and model.
- Purpose.
- Accepted output, with the affected artifacts.
- Verification performed. Only checks that actually happened are recorded, and checks still owed by the author are marked as pending.

## Entries

### AI-001: Project status assessment

- Date: 2026-11-19
- Tool and model: Claude Code desktop app, Claude Opus 5.5 (`claude-opus-5-5`)
- Purpose: Summarize the research proposal, work plan and schedule, and compare the planned position at Week 4 with the actual project state.
- Accepted output: Assessment only, with no artifact produced. Its conclusion was that the project had not started and that M1 and M2 (due Nov 15) were already missed.
- Verification performed: The author confirmed that implementation had not started.

### AI-002: Repository initialization

- Date: 2026-11-19
- Tool and model: Claude Code desktop app, Claude Opus 5.5
- Purpose: Initialize the Git repository and publish it to GitHub.
- Accepted output:
  - `README.md` and `.gitignore`.
  - Copies of the v1 planning documents in `docs/planning/`.
  - Commit `ecef03e`.
  - Private GitHub repository `sid-ak/CGEE`.
- Verification performed:
  - The push to `origin/main` succeeded.
  - Author review of the README text is pending.

### AI-003: Plan captured as GitHub issues

- Date: 2026-11-19
- Tool and model: Claude Code desktop app, Claude Opus 5.5
- Purpose: Convert every plan ID into a GitHub issue. A script outside the repository parsed the plan tables in `docs/planning/` to build the issues.
- Accepted output:
  - Issues #1–69:
    - M1–M7.
    - T01–T31.
    - W01–W13.
    - C01–C05.
    - K01–K03.
    - R1–R10.
  - Hierarchy: tasks are sub-issues of milestones, and W01–W13 are sub-issues of T30.
  - GitHub milestones M1–M7 with the plan's due dates, plus labels.
  - T01 and T02 closed as completed on Nov 8.
- Verification performed:
  - A dry run previewed the issue bodies and the pre-assigned issue numbers before creation.
  - Queries to the GitHub API afterwards confirmed:
    - 69 issues exist.
    - The sub-issue counts per milestone match the plan.
    - W01–W13 sit under T30.
    - The milestone due dates are set.
  - Author review of the issue content against the plan is pending.

### AI-004: Project guideline scan

- Date: 2026-11-19
- Tool and model: Claude Code desktop app, Claude Opus 5.5
- Purpose: Extract the requirements from four project guideline documents covering the final report, the presentation, planning and the project handbook.
- Accepted output:
  - A requirements summary, including whether an AI-use log is required.
  - Conflicts between the guidelines to resolve:
    - Grade weights.
    - Final presentation length.
    - Report draft timing.
- Verification performed:
  - Each requirement was located in the extracted guideline text, and quotes were taken verbatim.
  - The author has not yet checked the summary against the original documents.

### AI-005: AI-use log created

- Date: 2026-11-19
- Tool and model: Claude Code desktop app, Claude Opus 5.5
- Purpose: Create this log (T04.1, #70).
- Accepted output: `docs/ai_use_log.md` containing entries AI-001 to AI-005.
- Verification performed: Author review of the entries is pending.

### AI-006: Identifier appendix

- Date: 2026-11-19
- Tool and model: Claude Code desktop app, Claude Opus 5.5
- Purpose: List every identifier scheme in the plan, the collisions between them and a proposed consistent scheme.
- Accepted output: `docs/appendix.md` (commit `eb63a1a`), later removed as too detailed (commit `59dc28d`).
- Verification performed: A script confirmed that every identifier in the plan appeared in the appendix.

### AI-007: Issue restructuring

- Date: 2026-11-19
- Tool and model: Claude Code desktop app, Claude Opus 5.5
- Purpose: Reduce the GitHub issues to a milestone → task hierarchy.
- Accepted output:
  - 18 issues for completion criteria, contributions and risks deleted. Their content moved into Risks, Completes and Evidence for sections in the milestone issues, and risk lines in the task issues.
  - One `component:` label per task, plus a `risk triggered` label. Work-package labels deleted.
  - Tasks and weekly records set to GitHub's Task issue type, replacing the type labels.
  - Weekly records detached from T30, and T30 marked as blocked by all thirteen.
  - README updated (commits `87ce32b`, `6e6adbd`, `4ccc307`).
- Verification performed:
  - Before deletion, a scan confirmed no remaining issue linked to the deleted ones.
  - The sub-issue removal and blocked-by calls were tested on W01 before running on all records.
  - GitHub API queries confirmed the issue count, one component label per task, the Task type on every task and record, and T30's thirteen blockers.

### AI-008: Planning documents and institution references removed

- Date: 2026-11-19
- Tool and model: Claude Code desktop app, Claude Opus 5.5
- Purpose: Make the GitHub issues the only copy of the plan, and remove institution-specific references from the repository and issues.
- Accepted output:
  - `docs/planning/` deleted. Plan-document links removed from all issue bodies.
  - Issue titles, issue bodies, milestone descriptions, the repository description and this log reworded to remove institution-specific references.
- Verification performed:
  - A dry run listed every issue and milestone to change and confirmed no institution-specific term remained before applying.
  - A second run after applying reported no remaining changes.
  - Author review of the reworded issues is pending.

### AI-009: Plain-English briefs for milestone M1

- Date: 2026-11-19
- Tool and model: Claude Code desktop app, Claude Opus 5.5
- Purpose: Add a plain-English description at the top of each issue explaining what it is, how it fits the project and what it takes. Applied to M1 and its tasks first, for review before the other milestones.
- Accepted output: "What this is" and "What it takes" sections at the top of issues #1 (M1), #10 (T03), #11 (T04), #70 (T04.1), #12 (T05) and #13 (T06), followed by the existing details under a "Details" heading. A shorter single-section version was tried and rejected in favor of this one.
- Verification performed:
  - The content was drawn from the research proposal and plan, and from the Week 3 progress notes for the hosted-API limitation and the hardware options.
  - Author review of the six briefs is pending.
