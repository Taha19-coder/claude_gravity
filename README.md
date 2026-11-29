# TwinForge — AI Software Engineering Command Center

TwinForge is a token-aware, multi-agent software engineering platform that coordinates three AI agents with distinct responsibilities:

1. **Claude Code — Architect and Planner**
2. **Antigravity — Developer and Implementer**
3. **Muse Code — Independent QA and Code Reviewer**

TwinForge itself is the deterministic manager. It controls task state, agent execution, Git worktrees, tests, retries, costs, logs, approvals, and the user interface.

## Core principle

> Use the minimum amount of AI necessary to complete a software task reliably.

TwinForge must not make agents constantly chat with one another. Agents communicate through structured task records, review reports, diffs, test results, and controlled handoffs.

## Target users

- Solo developers using AI coding tools
- Students building large projects
- Small software teams
- Startups with limited engineering resources
- Developers who want automated code verification and review

## Core user experience

A user connects a local Git repository, describes a task, and starts a TwinForge run.

TwinForge:

1. Analyzes the task and repository.
2. Requests a plan from Claude.
3. Creates an isolated Git worktree.
4. Assigns implementation to Antigravity.
5. Runs deterministic verification.
6. Calls Muse only when review is warranted.
7. Sends concrete review findings to Antigravity for correction.
8. Repeats verification within a strict retry budget.
9. Presents a final diff, test report, review report, and approval action.

The user must always be able to understand what happened, what changed, what passed, what failed, and how much the task cost.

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
CLAUDE PLANNER       TASK DATABASE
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
MUSE CODE REVIEWER
|
+-------------------+
|                   |
v                   v
NEEDS CHANGES    READY FOR APPROVAL
|                   |
v                   v
REWORK              MERGE
|
v
REPEAT REVIEW LOOP
```

### Recommended structure

```
twinforge/
├── apps/
│   ├── web/                    # Next.js dashboard
│   └── api/                    # FastAPI backend
├── packages/
│   ├── shared-types/
│   └── ui/
├── backend/
│   ├── api/
│   ├── core/
│   ├── orchestration/
│   ├── agents/
│   │   ├── base.py
│   │   ├── claude_adapter.py
│   │   ├── antigravity_adapter.py
│   │   └── muse_adapter.py
│   ├── workspaces/
│   ├── verification/
│   ├── reviews/
│   ├── cost/
│   ├── security/
│   ├── database/
│   └── services/
├── worker/
├── tests/
├── scripts/
├── docs/
├── docker/
├── .env.example
├── docker-compose.yml
└── README.md
```

## Technology stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js, TypeScript, Tailwind CSS, shadcn/ui, React Query |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Database | PostgreSQL |
| Task processing | Redis + Celery (or equivalent) |
| Agent integration | Claude Agent SDK, Antigravity CLI/SDK, Muse Code SDK |
| Code execution | Git, Git worktrees, Docker, Pytest, Playwright, ESLint, TypeScript compiler |
| Deployment | Docker Compose, environment-based config, GitHub Actions |

## Agent responsibilities

### Claude Code — Architect and Planner

- Understands the user's task
- Inspects relevant repository structure
- Creates an implementation plan
- Defines acceptance criteria
- Identifies affected modules
- Classifies task risk
- Identifies security-sensitive changes

### Antigravity — Developer

- Implements the planned feature
- Edits files in the assigned worktree
- Runs relevant commands
- Creates or updates tests
- Fixes ordinary implementation errors
- Reports changed files and completion status

### Muse Code — Independent QA Reviewer

- Reviews Antigravity's diff
- Compares changes against acceptance criteria
- Finds logic errors and missing edge cases
- Identifies potential regressions
- Checks security-sensitive code
- Reviews test quality
- Produces actionable findings

Muse operates in read-only mode and must not automatically modify the same workspace as Antigravity.

## Token-aware orchestration

TwinForge routes work by risk level:

- **Low risk** — CSS, documentation, simple text changes: Antigravity implements, automated checks run, Muse skipped unless checks fail
- **Medium risk** — API changes, database changes, business logic: Claude plans, Antigravity implements, Muse reviews when warranted
- **High risk** — Authentication, authorization, payments, secrets, data migrations: Claude plans, Antigravity implements, Muse review required, human approval required before merge

Cost controls include per-task AI call limits, retry limits, token budgets, cost budgets, per-agent usage tracking, and per-agent timeouts.

Default maximum correction attempts: 2.

## Git worktree management

Each task uses an isolated Git worktree:

- Verifies the repository is a valid Git repository
- Records the base branch and base commit
- Creates a unique task branch (`twinforge/task-<task-id>`)
- Creates a separate worktree
- Prevents simultaneous tasks from modifying the same worktree
- Records all changed files
- Captures the final diff
- Supports cancellation
- Cleans up temporary worktrees safely
- Preserves failed worktrees when the user wants debugging
- Never modifies the main working tree directly

Never automatically pushes, merges, or deploys. The user must explicitly approve those operations.

## Verification engine

The verification engine works without AI tokens:

- Python: pytest, Ruff, mypy when configured
- JavaScript/TypeScript: npm test, ESLint, TypeScript type checking, production build
- Web applications: Playwright tests when configured

Verification uses timeouts, captures stdout and stderr, records exit codes and execution duration, limits log size, and redacts secrets.

## Database models

- **Project** — id, name, repository_path, default_branch, project_summary, project_instructions, verification_config, created_at, updated_at
- **Task** — id, project_id, title, description, status, risk_level, plan_json, acceptance_criteria, base_commit, branch_name, worktree_path, retry_count, max_retries, token_budget, cost_budget, actual_token_usage, estimated_cost, created_at, updated_at, completed_at
- **AgentRun** — id, task_id, agent_name, role, status, session_id, started_at, completed_at, token_usage, estimated_cost, error_message, exit_code
- **VerificationRun** — id, task_id, command, status, exit_code, duration, stdout_path, stderr_path, created_at
- **Review** — id, task_id, agent_run_id, status, summary, findings_json, created_at
- **TaskEvent** — id, task_id, event_type, payload_json, created_at
- **Approval** — id, task_id, approval_type, status, requested_at, resolved_at, resolved_by

## API endpoints

```
GET    /api/health

POST   /api/projects
GET    /api/projects
GET    /api/projects/{project_id}
PATCH  /api/projects/{project_id}
DELETE /api/projects/{project_id}

POST   /api/tasks
GET    /api/tasks
GET    /api/tasks/{task_id}
POST   /api/tasks/{task_id}/start
POST   /api/tasks/{task_id}/cancel
POST   /api/tasks/{task_id}/retry

GET    /api/tasks/{task_id}/events
GET    /api/tasks/{task_id}/diff
GET    /api/tasks/{task_id}/logs
GET    /api/tasks/{task_id}/reviews
GET    /api/tasks/{task_id}/verification

POST   /api/tasks/{task_id}/approve
POST   /api/tasks/{task_id}/reject

GET    /api/agents/status
GET    /api/metrics/usage
GET    /api/settings
PATCH  /api/settings
```

## Real-time events

WebSocket/Server-Sent Events for task progress:

- `task.created`, `task.started`, `task.planning`, `task.plan_ready`
- `agent.started`, `agent.progress`, `agent.completed`, `agent.failed`
- `verification.started`, `verification.completed`
- `review.started`, `review.completed`
- `task.retrying`, `approval.required`
- `task.completed`, `task.failed`, `task.cancelled`

Events are persisted so the dashboard can reconstruct task history after refresh.

## Security and safety

- Repository access restrictions
- Workspace isolation
- Command allowlists and configurable policies
- Environment variable protection
- No logging of API keys
- Approval for destructive commands
- Approval for production deployment
- Approval for Git pushes
- Protection of the main branch
- Git diff review before merging
- Never expose secrets to agents unless explicitly required
- Never allow agents to execute unrestricted shell commands by default
- Never automatically deploy code to production

## Development phases

| Phase | Focus | Deliverable |
|-------|-------|-------------|
| Phase 0 | Research and architecture | Repository research docs, architecture decisions |
| Phase 1 | Foundation | Monorepo, FastAPI, Next.js, PostgreSQL, Redis, migrations, health endpoint, project registration |
| Phase 2 | Orchestrator | Task state machine, event persistence, background worker, retry policy, cancellation |
| Phase 3 | Claude planner | Claude Agent SDK integration, structured plans, acceptance criteria |
| Phase 4 | Antigravity developer | Antigravity integration, worktree creation, task execution, log capture |
| Phase 5 | Verification engine | Test execution, build checks, linting, structured results |
| Phase 6 | Muse reviewer | Muse Code SDK integration, structured review output, findings |
| Phase 7 | Dashboard completion | Task timeline, agent monitor, diff viewer, review report, approval controls |
| Phase 8 | Hardening | Security checks, error handling, Windows compatibility, E2E tests, documentation, Docker Compose |

## Installation

### Prerequisites

- Python 3.10+
- Node.js 18+
- PostgreSQL
- Redis
- Git
- Docker Desktop (Windows)

### Backend

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn main:app --reload
```

### Frontend

```bash
cd apps/web
npm install
npm run dev
```

### Docker Compose

```bash
docker-compose up -d
```

### Windows setup

TwinForge is developed with Windows-first compatibility. Pay attention to:

- Windows paths
- `.cmd` and `.bat` executable resolution
- PowerShell command execution
- Git worktree behavior
- Process termination
- File locking
- Docker Desktop
- CLI authentication
- Path escaping

## Configuration

Create a `.env` file from `.env.example`:

```
DATABASE_URL=
REDIS_URL=

ANTHROPIC_API_KEY=
CLAUDE_CLI_PATH=

ANTIGRAVITY_CLI_PATH=
ANTIGRAVITY_RUNTIME_CONFIG=

MUSE_RUNTIME_PATH=
MUSE_CONFIGURATION=

DEFAULT_TOKEN_BUDGET=
DEFAULT_COST_BUDGET=
DEFAULT_MAX_RETRIES=

WORKSPACE_ROOT=
LOG_ROOT=

API_HOST=
API_PORT=
WEB_PORT=
```

Never commit `.env` files.

## Testing

- Unit tests: state transitions, risk classification, review routing, retry limits, token budgets
- Integration tests: database persistence, Redis job queue, agent adapter mocks, Git worktree lifecycle
- End-to-end tests: register project, create task, start task, view progress, approve task

Real agent tests are optional and explicitly enabled. Do not require API credentials for ordinary unit tests.

## Current limitations

- Muse Code SDK is a developer preview; verify runtime and integration requirements
- Antigravity CLI and Antigravity Python SDK serve different purposes — verify which fits your workflow
- Some integrations may only work on Linux or macOS; document compatibility boundaries

## Future roadmap

- Multiple workers
- Parallel task execution
- Agent performance analytics
- Project memory
- GitHub integration
- Automated issue creation
- Architecture review agent
- Security review agent
- Configurable model routing

## Repository research

Before implementation, inspect these repositories:

- [Agent Bridge (Team Nebula)](https://github.com/teamnebula-ai/agent-bridge)
- [Agent Bridge (Coreho)](https://github.com/Coreho/agent-bridge)
- [Antigravity CLI](https://github.com/google-antigravity/antigravity-cli)
- [Antigravity Python SDK](https://github.com/google-antigravity/antigravity-sdk-python)
- [Muse Code SDK](https://github.com/meta-models/muse-code-sdk)
- [Claude Agent SDK for Python](https://github.com/anthropics/claude-agent-sdk-python)
- [LangGraph](https://github.com/langchain-ai/langgraph)
- [OpenHands Software Agent SDK](https://github.com/OpenHands/software-agent-sdk)
- [Playwright](https://github.com/microsoft/playwright)

See `docs/REPOSITORY_RESEARCH.md`, `docs/INTEGRATION_DECISIONS.md`, and `docs/THIRD_PARTY_LICENSES.md` for research findings.

## License

See `docs/THIRD_PARTY_LICENSES.md` for third-party license information.

## Repository

- Local: `D:\claude_antigravity`
- Remote: `https://github.com/Taha19-coder/claude_gravity`
- Branch: `main`