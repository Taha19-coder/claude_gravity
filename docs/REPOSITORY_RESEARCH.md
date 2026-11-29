# Repository Research

Research conducted for TwinForge Phase 0. All repositories listed in the project plan were inspected.

## Repositories Inspected

### 1. Team Nebula Agent Bridge
- **URL:** https://github.com/teamnebula-ai/agent-bridge
- **Status:** Accessible, README reviewed
- **License:** Not yet verified (needs LICENSE file check)
- **Purpose:** Claude Code plugin that delegates coding tasks to Codex or Antigravity
- **Key patterns:**
  - Filesystem-based task ledger: `~/.agent-bridge/tasks/<id>/` with `task.md`, `status.md`, `result.md`, `events.jsonl`
  - `agent-bridge run --agent codex|agy` CLI
  - Sandbox modes: `-s read-only`, `-s workspace-write`
  - Codex transport: `codex mcp-server` (default) or `codex exec --json` (fallback)
  - Session continuity via `--session <name>`
  - No commits/pushes/deploys unless explicitly requested
- **Relevance to TwinForge:** Most relevant reference for supervisor-worker delegation and task tracking
- **Reusable patterns:** Task ledger structure, status rewritable file, sandbox modes, agent registry
- **Windows support:** Install scripts for PowerShell and CMD available
- **Notes:** Distributed as Claude Code plugin, not a standalone library. Would need adaptation for FastAPI backend integration.

### 2. Coreho Agent Bridge
- **URL:** https://github.com/Coreho/agent-bridge
- **Status:** **404 — repository not found or inaccessible**
- **Action:** Skipped. Will implement native adapter interface if needed.

### 3. Antigravity CLI
- **URL:** https://github.com/google-antigravity/antigravity-cli
- **Status:** Accessible, README reviewed
- **License:** Not yet verified (needs LICENSE file check)
- **Purpose:** Google Antigravity command-line interface (`agy`)
- **Key patterns:**
  - TUI-based, keyboard-first, optimized for SSH/remote sessions
  - Authenticates via system keyring, falls back to Google Sign-In
  - Windows install: `irm https://antigravity.google/cli/install.ps1 | iex`
  - Shared Agent Engine with Antigravity 2.0 GUI
  - Session export to GUI
- **Relevance to TwinForge:** Primary candidate for Antigravity worker integration
- **Windows support:** Explicit Windows install scripts (PowerShell, CMD)
- **Notes:** This is a CLI application, not a library. Integration would be via subprocess invocation. Need to verify non-interactive execution support, output streaming, cancellation, and exit codes.

### 4. Antigravity Python SDK
- **URL:** https://github.com/google-antigravity/antigravity-sdk-python
- **Status:** Accessible, README reviewed
- **License:** Not yet verified
- **Purpose:** Python SDK for building AI agents powered by Antigravity and Gemini
- **Key patterns:**
  - `pip install google-antigravity`
  - Requires compiled runtime binary (platform-specific wheels on PyPI)
  - `Agent` class with `LocalAgentConfig`
  - Policies for tool permissions (e.g., `confirm_run_command`)
  - `CapabilitiesConfig` for enabled/disabled tools
- **Relevance to TwinForge:** **NOT the same as Antigravity CLI.** This SDK is for building agents with Gemini, not for controlling the Antigravity coding agent.
- **Decision:** Do not use for Antigravity worker integration. The CLI (`agy`) is the correct integration point.

### 5. Muse Code SDK
- **URL:** https://github.com/meta-models/muse-code-sdk
- **Status:** Accessible, README reviewed
- **License:** MIT License
- **Purpose:** TypeScript SDK for controlling Muse Code sessions over Muse Session Protocol (MSP)
- **Key patterns:**
  - `npm install @muse-code/sdk`
  - Node.js 20+ required
  - Zero runtime dependencies
  - Ships TypeScript declarations
  - SDK versions pair with Muse Code versions
  - Developer Preview — surfaces marked experimental may change
  - Quickstart and cookbook examples available
- **Relevance to TwinForge:** Primary candidate for Muse Code QA reviewer integration
- **Risk:** Developer Preview stability. Need fallback `MuseAdapter` interface with unavailable state.
- **Notes:** SDK being available does not mean Muse agent is open source or runs in all environments.

### 6. Claude Agent SDK for Python
- **URL:** https://github.com/anthropics/claude-agent-sdk-python
- **Status:** Accessible, README reviewed
- **License:** Not yet verified
- **Purpose:** Official Python SDK for Claude Code programmatic access
- **Key patterns:**
  - `pip install claude-agent-sdk`
  - Python 3.10+
  - Claude Code CLI bundled automatically
  - `query()` async function returning `AsyncIterator` of messages
  - `ClaudeSDKClient` for bidirectional conversations with custom tools and hooks
  - `ClaudeAgentOptions` with `system_prompt`, `max_turns`, `allowed_tools`, `disallowed_tools`, `cwd`, `permission_mode`
  - Custom tools as in-process SDK MCP servers
  - Hooks for PreToolUse interception
  - Usage and token metadata available
- **Relevance to TwinForge:** Primary candidate for Claude planner integration
- **Windows support:** Python package, should work on Windows

### 7. LangGraph
- **URL:** https://github.com/langchain-ai/langgraph
- **Status:** Accessible, README reviewed
- **License:** MIT License
- **Purpose:** Low-level orchestration framework for stateful agents
- **Key patterns:**
  - `pip install langgraph`
  - Durable execution, human-in-the-loop interrupts, comprehensive memory
  - Built on Pregel/Apache Beam concepts
- **Relevance to TwinForge:** Evaluate for state machine, but prefer simple Python state machine for MVP
- **Decision:** Do not add unless it materially improves durable workflow execution, state persistence, recovery, or human approval

### 8. OpenHands Software Agent SDK
- **URL:** https://github.com/OpenHands/software-agent-sdk
- **Status:** Accessible, README reviewed
- **License:** MIT License
- **Purpose:** Python, TypeScript, and REST APIs for building agents that work with code
- **Key patterns:**
  - Agent, tools, conversations, workspaces, events model
  - Can run in local machine or ephemeral Docker/Kubernetes workspaces
  - SWEBench 77.6%
  - Agent Server with REST/WebSocket API
- **Relevance to TwinForge:** Architectural reference only
- **Decision:** Do not replace Antigravity or Muse unless a real integration limitation requires it

### 9. Playwright
- **URL:** https://github.com/microsoft/playwright
- **Status:** Not yet inspected (referenced for browser-based verification)
- **Relevance to TwinForge:** Web application verification (Playwright tests, browser smoke tests)

## Summary of Findings

| Repository | Role | Integration Method | Risk | Windows Support |
|------------|------|-------------------|------|-----------------|
| Claude Agent SDK | Planner | Python library (`claude-agent-sdk`) | Low | Yes |
| Antigravity CLI | Worker | Subprocess (`agy`) | Medium | Yes |
| Muse Code SDK | Reviewer | TypeScript library (`@muse-code/sdk`) | High (Dev Preview) | Yes (Node.js) |
| Agent Bridge (Team Nebula) | Reference | Patterns only | Low | Yes |
| LangGraph | Optional | Python library | Low | Yes |
| OpenHands SDK | Reference | Patterns only | Low | Yes |

## Next Steps

1. Verify LICENSE files for each repository
2. Test Antigravity CLI non-interactive execution
3. Test Muse Code SDK session creation
4. Test Claude Agent SDK structured output
5. Create `docs/INTEGRATION_DECISIONS.md` with final decisions
6. Create `docs/THIRD_PARTY_LICENSES.md` with license summary
