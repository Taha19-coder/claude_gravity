# Integration Decisions

Final integration decisions for TwinForge, based on repository research.

## Decision 1: Claude Planner — Claude Agent SDK for Python

**Selected:** https://github.com/anthropics/claude-agent-sdk-python  
**Integration method:** Python library (`pip install claude-agent-sdk`)  
**Rationale:** Official Anthropic SDK, supports structured output via Pydantic validation, working directory control, tool allowlists, usage/token metadata, custom tools and hooks.  
**Usage:** `query()` for one-shot planning, `ClaudeSDKClient` for interactive sessions if needed.  
**Risk:** Low — well-maintained, official SDK, Python 3.10+, Windows compatible.  
**Fallback:** None needed — this is the canonical integration path.

## Decision 2: Antigravity Worker — Antigravity CLI (`agy`)

**Selected:** https://github.com/google-antigravity/antigravity-cli  
**Integration method:** Subprocess invocation of `agy` CLI  
**Rationale:** The Antigravity CLI is the actual Antigravity coding agent. The Antigravity Python SDK (`google-antigravity`) is a different product — it builds agents with Gemini, not the Antigravity coding agent.  
**Usage:** `agy` invoked non-interactively with task description, workspace path, and permission flags. Output captured via stdout/stderr.  
**Risk:** Medium — CLI application, not a library. Need to verify non-interactive mode, output streaming, cancellation, exit codes, and Windows path handling.  
**Fallback:** Implement `AntigravityAdapter` interface with CLI subprocess. If CLI cannot be used non-interactively, mark as unavailable with clear configuration state.

## Decision 3: Muse Code Reviewer — Muse Code SDK

**Selected:** https://github.com/meta-models/muse-code-sdk  
**Integration method:** TypeScript library (`@muse-code/sdk`) via Node.js subprocess or bridge  
**Rationale:** Official TypeScript SDK for Muse Code sessions over MSP. Zero runtime dependencies.  
**Risk:** High — Developer Preview. SDK versions pair with Muse Code versions. Experimental surfaces may change.  
**Fallback:** Implement `MuseAdapter` interface with a clearly labeled unavailable/configuration state. Do not fake successful reviews. If Muse cannot be integrated, the system continues without Muse review (verification engine results still used).

## Decision 4: State Machine — Custom Python (not LangGraph)

**Selected:** Custom Python state machine in FastAPI backend  
**Rationale:** The MVP workflow is a linear state machine with well-defined transitions. LangGraph adds durable execution and human-in-the-loop features that may be valuable later but are not required for MVP.  
**Fallback:** LangGraph can be added in Phase 7+ if durable workflow persistence becomes necessary.

## Decision 5: Agent Bridge — Reference Only

**Selected:** Team Nebula Agent Bridge as architectural reference  
**Integration method:** None — extract patterns only  
**Rationale:** The bridge is a Claude Code plugin, not a library suitable for FastAPI backend integration. However, its filesystem task ledger pattern (`task.md`, `status.md`, `result.md`, `events.jsonl`) is a useful reference for task tracking.  
**Fallback:** Native database-backed task tracking (SQLAlchemy models already defined).

## Decision 6: OpenHands — Reference Only

**Selected:** OpenHands Software Agent SDK as architectural reference  
**Integration method:** None  
**Rationale:** Useful reference for agent execution, workspace isolation, events, and agent APIs. Not a replacement for Antigravity or Muse.

## Decision 7: Task Queue — Celery with Redis

**Selected:** Celery + Redis  
**Rationale:** Reliable background job system, well-integrated with Python/FastAPI, supports retries and task persistence.  
**Fallback:** RQ (Redis Queue) if Celery proves too complex.

## Decision 8: Database — PostgreSQL with SQLAlchemy + Alembic

**Selected:** PostgreSQL, SQLAlchemy ORM, Alembic migrations  
**Rationale:** Production-grade relational database, proven ORM, migration support for schema evolution.

## Open Questions Requiring Verification

1. **Antigravity CLI non-interactive mode:** Does `agy` support non-interactive execution with programmatic input/output? Need to test.
2. **Antigravity CLI output format:** Is output structured (JSON) or free-form text? Need to verify parsing approach.
3. **Muse Code SDK runtime:** Does the Muse agent binary need to be installed separately? Need to verify.
4. **Windows path handling:** Test `agy` and `@muse-code/sdk` on Windows with backslash paths.
5. **Authentication:** How are API keys and credentials managed for each agent? Need secure configuration.

## Files Created

- `docs/REPOSITORY_RESEARCH.md` — Detailed research findings for all 9 repositories
- `docs/INTEGRATION_DECISIONS.md` — This document
- `docs/THIRD_PARTY_LICENSES.md` — License summary (pending LICENSE file verification)
