# TwinForge Development Guide

## Prerequisites

- Python 3.10+
- Node.js 18+
- PostgreSQL
- Redis
- Git
- Docker Desktop (Windows)

## Backend Setup

```bash
cd apps/api

# Install dependencies
pip install -r requirements.txt

# Copy environment config
copy ..\..\.env.example .env
# Edit .env with your API keys

# Run database migrations
alembic upgrade head

# Start the API server
uvicorn main:app --reload
```

## Frontend Setup

```bash
cd apps/web

# Install dependencies
npm install

# Start the development server
npm run dev
```

## Docker Compose

```bash
docker-compose up -d
```

This starts PostgreSQL, Redis, the API, the worker, and the web frontend.

## Running Tests

```bash
# From the project root
cd apps/api
python -m pytest ../tests/ -v
```

## Project Structure

```
twinforge/
├── apps/
│   ├── api/                    # FastAPI backend
│   │   ├── agents/             # Agent adapters (Claude, Antigravity, Muse)
│   │   ├── api/v1/             # REST API endpoints
│   │   ├── core/               # Configuration
│   │   ├── database/           # SQLAlchemy models and session
│   │   ├── orchestration/      # State machine, events, risk, budget
│   │   ├── security/           # Security policy, sandbox, middleware, errors
│   │   ├── verification/       # Verification engine
│   │   ├── workspaces/         # Git worktree manager
│   │   └── main.py             # Application entry point
│   └── web/                    # Next.js frontend
├── worker/                     # Celery background worker
├── tests/                      # Test suite
├── docs/                       # Documentation
├── docker/                     # Dockerfiles
├── docker-compose.yml          # Multi-service orchestration
├── .env.example                # Environment configuration template
├── alembic.ini                 # Database migration config
├── PROJECT_STATUS.md           # Project status and phase tracking
└── README.md                   # Project overview
```

## Adding a New Agent Adapter

1. Create a new file in `apps/api/agents/` following the `AgentAdapter` base class
2. Implement `execute()`, `get_status()`, `cancel()` methods
3. Add the adapter instance to `apps/api/agents/__init__.py`
4. Create API endpoints in `apps/api/api/v1/`
5. Register the router in `apps/api/main.py`

## Running on Windows

TwinForge is developed with Windows-first compatibility:

- Use forward slashes or `pathlib.Path` for cross-platform paths
- `.cmd` and `.bat` executables are resolved automatically
- PowerShell is used for command execution
- Git worktree behavior is tested on Windows
- Process termination uses `taskkill` equivalents
- File locking is handled with retry logic
- Docker Desktop is supported on Windows
