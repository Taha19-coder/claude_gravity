# TwinForge — AI Engineering Command Center

## Project Vision

A production-oriented AI engineering orchestration platform that connects multiple AI coding agents and makes them work together as a supervised software engineering team.

**Core concept:**
- **Claude Code** = technical supervisor, planner, reviewer, decision-maker
- **Google Antigravity** = primary coding worker
- **Independent verification engine** = objective code/test/implementation checks
- **Visual command center** = coordinates the entire workflow

**Goal:** Given a software requirement, the platform autonomously plans, delegates, implements, reviews, tests, corrects, and verifies the work.

**Not a chatbot or simple AI wrapper.** This is a complete AI software engineering orchestration system.

---

## Architecture

```
USER
|
v
NEXT.JS DASHBOARD
|
v
FASTAPI ORCHESTRATOR
|
+----------------------+
|                      |
v                      v
CLAUDE SUPERVISOR    TASK DATABASE
|
v
ANTIGRAVITY WORKER
|
v
ISOLATED GIT WORKTREE
|
v
INDEPENDENT VERIFICATION
|
v
CLAUDE CODE REVIEW
|
+-------------------+
|                   |
v                   v
REJECT             APPROVE
|                   |
v                   v
REWORK              MERGE
|
v
REPEAT REVIEW LOOP
```

**Key constraints:**
- The orchestration backend controls the workflow
- Claude must not directly bypass the orchestrator to modify the production branch
- All task assignments, execution results, review decisions, and approval actions must be recorded

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js, TypeScript, Tailwind CSS, shadcn/ui, React Query, WebSockets |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Database | PostgreSQL |
| Task processing | Redis + Celery (or equivalent reliable task queue) |
| Agent integration | Claude Agent SDK, Antigravity CLI/SDK, modular agent adapter architecture |
| Code execution | Git, Git worktrees, Docker containers, Pytest, Playwright, ESLint, TypeScript compiler |
| Deployment | Docker Compose (local dev), environment-based config, GitHub Actions (CI/CD) |

**Architecture style:** Modular monolith for the MVP. No unnecessary microservices.

---

## Agent Roles

### Claude Supervisor (Technical Head)
- Understand user project requirements
- Convert requirements into structured tasks
- Define acceptance criteria
- Identify dependencies
- Assign tasks to workers
- Review implementation results
- Analyze test failures
- Generate correction instructions
- Approve or reject completed work
- Maintain project-level technical decisions

**Constraint:** Claude must not approve code merely because Antigravity reports completion. It must inspect actual code changes and verification evidence.

### Antigravity Worker (Primary Implementation Agent)
- Receive structured tasks
- Inspect assigned repository
- Implement requested features
- Create/modify files
- Run permitted commands
- Execute tests
- Report changed files
- Report errors and limitations
- Return structured completion report

**Constraint:** Works inside isolated Git worktree. Must not modify main branch directly.

### Independent Verification Engine
- Unit tests, integration tests
- Linting, type checking
- Build verification
- Security checks
- Git diff inspection
- Acceptance criteria validation

**Constraint:** Independent of worker's self-reported results.

### Optional Future Agents
Testing agent, security reviewer, debugging agent, documentation agent, architecture reviewer. Not in MVP.

---

## Core Workflow

1. **Project creation** — User creates project, selects local Git repo. Stores project name, repo path, branch, stack, instructions, env config, agent preferences.
2. **Requirement submission** — User enters requirement (e.g., "Build an authentication system...").
3. **Task decomposition** — Claude produces tasks with ID, title, description, priority, dependencies, acceptance criteria, affected files, verification commands.
4. **Task execution** — Orchestrator assigns task to Antigravity in isolated Git worktree.
5. **Execution monitoring** — Capture agent status, logs, files changed, commands, test output, errors, timestamps.
6. **Independent verification** — Run project-configured checks (pytest, ruff, mypy, npm test, lint, build, tsc).
7. **Claude review** — Structured review: decision, issues, required_changes, reasoning_summary, confidence.
8. **Correction loop** — Rejected work → correction task → Antigravity → verification → review. Max 3 attempts (configurable), then blocked for human intervention.
9. **Approval and merge** — Only approved tasks merge. Confirm verification passed + Claude approved + human approval for important merges + ability to revert.

---

## Database Models

**Projects:** id, name, repository_path, default_branch, configuration, created_at

**Tasks:** id, project_id, title, description, acceptance_criteria, status, priority, assigned_agent, retry_count, created_at, updated_at

**AgentRuns:** id, task_id, agent_name, workspace_path, status, start_time, end_time, execution_log, result

**Reviews:** id, task_id, reviewer, decision, issues, review_summary, created_at

**VerificationRuns:** id, task_id, command, status, stdout, stderr, exit_code, created_at

**ProjectEvents:** id, project_id, task_id, event_type, payload, created_at

Use proper foreign keys, indexes, validation, and migrations.

---

## Dashboard Design

**Main dashboard:** Active projects, running agents, tasks in progress, tasks awaiting review, failed tasks, completed tasks, agent success rate, average correction attempts.

**Project workspace:** Project overview, task board, agent activity, live execution logs, Git diff viewer, test results, review history, project settings.

**Agent monitoring:** Name, role, current task, status, execution duration, current workspace, recent activity.

**Review interface:** Changed files, code diff, Claude's review, failed checks, required corrections, approve/reject actions.

**Task board statuses:** Backlog, Planned, Ready, Running, Verifying, Under review, Rework, Approved, Blocked.

---

## Security and Safety

- Repository access restrictions
- Workspace isolation
- Command allowlists and configurable policies
- Environment variable protection
- No logging of API keys
- Approval for destructive commands
- Approval for production deployment
- Approval for Git pushes
- Protection of main branch
- Git diff review before merging
- Never expose secrets to agents unless explicitly required
- Never allow agents to execute unrestricted shell commands by default
- Never automatically deploy code to production

---

## Development Roadmap

### Phase 1: Foundation
Project structure, FastAPI backend, Next.js frontend, PostgreSQL integration, database migrations, Docker Compose, environment configuration.
**Deliverable:** Working application with project creation and basic dashboard.

### Phase 2: Agent Adapters
Common agent interface (`AgentAdapter` with `execute`, `get_status`, `cancel`). Claude supervisor adapter, Antigravity worker adapter.
**Deliverable:** Claude can assign a simple task to Antigravity and receive the result.

### Phase 3: Git Worktree Management
Worktree creation, branch creation, workspace cleanup, diff generation, commit management, merge approval.
**Deliverable:** Every task executes in an isolated workspace.

### Phase 4: Verification Engine
Test discovery, test execution, build checks, linting, type checking, structured verification results.
**Deliverable:** System can objectively verify worker output.

### Phase 5: Review and Correction Loop
Claude code review, structured approval/rejection, correction task generation, configurable retry limits, failure handling.
**Deliverable:** Complete autonomous implementation and correction loop.

### Phase 6: Dashboard
Project overview, task board, agent activity, live logs, code diff viewer, review interface, verification results.
**Deliverable:** Entire system operable through web dashboard.

### Phase 7: Advanced Features
Multiple workers, parallel task execution, agent performance analytics, project memory, GitHub integration, automated issue creation, architecture review agent, security review agent, configurable model routing.

---

## MVP Acceptance Criteria

The MVP is complete only when:

1. Create a project
2. Connect a local Git repository
3. Submit a coding requirement
4. Receive a structured plan from Claude
5. Approve the plan
6. Assign a task to Antigravity
7. Watch the worker execute
8. View the files changed
9. Run independent tests
10. Receive a Claude review
11. Automatically send rejected work back for correction
12. Approve a successful implementation
13. Merge the task branch
14. View the complete execution history

**Constraint:** The entire workflow must function end-to-end. Do not mark features complete if only represented by mock data or placeholder buttons.

---

## Working Instructions (Lead Developer)

- First inspect the current repository
- Research linked repositories before choosing architecture
- Produce an implementation plan
- Create a detailed TODO list
- Start building immediately after the plan
- Work incrementally
- Test every major component
- Keep the project runnable
- Do not generate the entire codebase in one enormous response
- Do not replace working code unnecessarily
- Do not invent APIs or unsupported CLI commands
- Do not silently skip errors
- Do not use mock agents in the final implementation
- Use real supported agent integrations
- If an integration cannot be completed, clearly identify the blocker and implement the adapter interface so it can be completed later

**After each phase:**
1. Run the relevant tests
2. Fix errors
3. Update the README
4. Update the TODO list
5. Report what was completed and what remains

**Starting point:** Inspect the repository and research the linked projects (Agent Bridge, Orkestra, OpenHands SDK, LangGraph, Claude Agent SDK, Qwen Coder). Then create the architecture document and begin Phase 1.

---

## Existing Repositories to Research

| Repository | Purpose | Relevance |
|------------|---------|-----------|
| [Agent Bridge](https://github.com/teamnebula-ai/agent-bridge) | Claude as planner/supervisor, Antigravity as executor, agent delegation, Git worktrees, task tracking | Most relevant starting point |
| [Orkestra](https://github.com/andyyaro/orkestra) | Multi-agent coding orchestration, director/worker architecture, isolated workspaces, approval workflows | Reusable patterns for supervisor-worker |
| [OpenHands SDK](https://github.com/OpenHands/software-agent-sdk) | Programmatic coding agents, file editing, terminal execution, Docker, agent APIs | Evaluate as future worker backend (not MVP) |
| [LangGraph](https://github.com/langchain-ai/langgraph) | Stateful workflows, task execution graphs, persistent state, retry/recovery, human approval | Evaluate; prefer simple Python state machine for MVP |
| [Claude Agent SDK](https://github.com/anthropics/claude-agent-sdk-python) | Official Claude Agent SDK for programmatic supervisor functionality | Use where appropriate |
| [Qwen Coder](https://github.com/QwenLM/Qwen3-Coder) | Possible future local coding/review model | Evaluate only; do not train from scratch |

**Constraint:** Do not blindly copy entire repositories. Reuse compatible components and architectural patterns while preserving licenses and attribution. If a repository is unavailable, explain the limitation and continue using public documentation or available source code.

---

## Repository Status

- **Local folder:** `D:\claude_antigravity`
- **Remote:** `https://github.com/Taha19-coder/claude_gravity`
- **Branch:** `main` (tracking `origin/main`)
- **Current content:** `README.md` only (initial commit)
