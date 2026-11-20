# AI-use log

This log records all AI-assisted work in the CGEE project, with one entry per day. It is the source for the final report's AI-use disclosure and the AI-use note in the final presentation.

## Scope

- Covered: AI used for planning, coding, analysis, writing, editing and slides.
- Not covered: the locally served model whose edge decisions are studied. That model is part of the system under study, and its calls are recorded in the run traces, not here.

## Entry fields

Each daily entry records:

- Date.
- Tool and model.
- Work done: each AI-assisted activity that day, with its purpose and the accepted output and affected artifacts.
- Verification performed. Only checks that actually happened are recorded, and checks still owed by the author are marked as pending.

## Entries

### 2026-11-19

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
- Pending author review:
  - The README text.
  - The issue content against the original plan.
  - The guideline summary against the original documents.
  - The M1 briefs.
