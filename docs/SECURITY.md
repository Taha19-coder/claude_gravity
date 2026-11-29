# TwinForge Security

## Security Policy

TwinForge implements a defense-in-depth security model with multiple layers of protection:

### 1. Command Policy Engine

All agent commands are validated against a security policy before execution:

- **Safe allowlist**: Only known-safe commands are allowed without approval (git status, pytest, ruff, npm test, etc.)
- **Destructive command denial**: Commands like `rm -rf`, `git push --force`, `sudo`, `format`, etc. are blocked by default
- **Approval required**: Commands like `git commit`, `npm install`, `docker build` require explicit human approval
- **Unknown command denial**: Any command not in the allowlist is denied by default

### 2. Sandbox Boundary Enforcement

Agents are restricted to their assigned worktree:

- **Path validation**: All file paths are resolved and checked against the workspace root
- **Path traversal prevention**: `../` sequences are blocked
- **Worktree isolation**: Agents cannot access files outside their assigned worktree
- **No main branch modification**: Agents never modify the main working tree directly

### 3. API Security

- **CORS**: Restricted to localhost origins (3000, 8000)
- **Security headers**: X-Content-Type-Options, X-Frame-Options, X-XSS-Protection, CSP
- **Request size limits**: 10MB maximum request body
- **Standardized error responses**: No internal details leaked to clients

### 4. Secret Protection

- **Secret redaction**: API keys, passwords, tokens, private keys are redacted from logs
- **No secret storage**: API keys are never stored in the database
- **Environment variable protection**: Secrets loaded from `.env` (never committed)
- **Log sanitization**: All command output is scanned and redacted before storage

### 5. Approval Gates

Human approval is required for:

- Merging into the base branch
- Pushing changes
- Deploying to production
- Running destructive database operations
- Modifying production credentials
- Executing commands outside the task workspace

### 6. Audit Logging

All actions are recorded:

- Task state transitions with from/to states
- Agent execution with token usage and cost
- Verification results with exit codes and duration
- Review findings with severity and file references
- Approval requests and resolutions
- Security policy violations

## Configuration

Security settings are in `.env.example`:

```env
# Security
SECRET_KEY=change-this-in-production
ALLOWED_HOSTS=localhost,127.0.0.1
```

## Reporting Security Issues

Security vulnerabilities should be reported privately, not through public issues.
