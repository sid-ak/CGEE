# AI-use log

This log records every AI-assisted step in the CGEE project. It is the source for the final report's AI-use disclosure (Final Report Guide, front matter and Appendix F) and the AI-use note in the final presentation.

## Scope

- Covered: AI used for planning, coding, analysis, writing, editing and slides.
- Not covered: the locally served model whose edge decisions are studied. That model is part of the system under study, and its calls are recorded in the run traces, not here.

## Entry fields

Each entry records the fields required by the Individual Planning Prompt Pack and work plan v1, Section 10:

- Date.
- Tool and model.
- Purpose.
- Accepted output, with the affected artifacts.
- Verification performed. Only checks that actually happened are recorded, and checks still owed by the student are marked as pending.

## Entries

### AI-001: Project status assessment

- Date: 2026-11-19
- Tool and model: Claude Code desktop app, Claude Opus 5.5 (`claude-opus-5-5`)
- Purpose: Summarize the GRAD 695 proposal, work plan v1 and 13-week schedule v1, and compare the planned position at Week 4 with the actual project state.
- Accepted output: Assessment only, with no artifact produced. Its conclusion was that the project had not started and that M1 and M2 (due Nov 15) were already missed.
- Verification performed: The student confirmed that implementation had not started.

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
  - Student review of the README text is pending.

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
  - Student review of the issue content against the plan is pending.

### AI-004: Course resource scan

- Date: 2026-11-19
- Tool and model: Claude Code desktop app, Claude Opus 5.5
- Purpose: Extract the requirements from the four course guides in the course Resources folder:
  - Final Report Guide.
  - Presentation Guide.
  - Individual Planning Prompt Pack.
  - Nine-Tool Project Handbook.
- Accepted output:
  - A requirements summary, including whether an AI-use log is required.
  - Conflicts between the guides to raise with the instructor:
    - Grade weights.
    - Final presentation length.
    - Report draft timing.
- Verification performed:
  - Each requirement was located in the extracted guide text, and quotes were taken verbatim.
  - The student has not yet checked the summary against the original documents.

### AI-005: AI-use log created

- Date: 2026-11-19
- Tool and model: Claude Code desktop app, Claude Opus 5.5
- Purpose: Create this log (T04.1, #70).
- Accepted output: `docs/ai_use_log.md` containing entries AI-001 to AI-005.
- Verification performed: Student review of the entries is pending.
