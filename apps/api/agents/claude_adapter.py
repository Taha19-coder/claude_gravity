"""Claude Agent SDK adapter for TwinForge planner role.

Integrates with the official Claude Agent SDK for Python:
https://github.com/anthropics/claude-agent-sdk-python

Claude acts as the Architect and Planner — it produces structured plans
and acceptance criteria, but does not implement code directly.
"""

import anyio
import json
import logging
from typing import Optional, Dict, Any
from datetime import datetime

from pydantic import BaseModel, Field, ValidationError

from agents.base import AgentAdapter, AgentResult
from core.config import settings

logger = logging.getLogger(__name__)


class AcceptanceCriterion(BaseModel):
    """A single acceptance criterion for a task."""
    id: str = Field(..., description="Unique criterion ID (e.g. AC-1)")
    description: str = Field(..., description="Human-readable criterion")
    verifiable: bool = Field(True, description="Whether this can be automatically verified")


class ImplementationStep(BaseModel):
    """A single step in the implementation plan."""
    step: int = Field(..., description="Step number")
    title: str = Field(..., description="Step title")
    description: str = Field(..., description="Step description")
    files_affected: list[str] = Field(default_factory=list, description="Files likely to be modified")


class ClaudePlanOutput(BaseModel):
    """Structured plan output from Claude."""
    summary: str = Field(..., description="Brief summary of the plan")
    risk: str = Field("medium", description="Risk level: low, medium, high")
    acceptance_criteria: list[AcceptanceCriterion] = Field(default_factory=list)
    implementation_steps: list[ImplementationStep] = Field(default_factory=list)
    affected_files: list[str] = Field(default_factory=list)
    verification_plan: list[str] = Field(default_factory=list, description="Commands to run for verification")
    requires_human_approval: bool = Field(False, description="Whether human approval is required before merge")


class ClaudeAdapter(AgentAdapter):
    """Claude Code agent adapter using the Claude Agent SDK.

    Claude is responsible for:
    - Understanding the user's task
    - Inspecting relevant repository structure
    - Creating an implementation plan
    - Defining acceptance criteria
    - Identifying affected modules
    - Classifying task risk
    - Identifying security-sensitive changes
    """

    def __init__(self):
        self._available = bool(settings.ANTHROPIC_API_KEY or settings.CLAUDE_CLI_PATH)
        self._session_id: Optional[str] = None

    @property
    def name(self) -> str:
        return "claude"

    @property
    def role(self) -> str:
        return "planner"

    @property
    def is_available(self) -> bool:
        return self._available

    async def execute(self, task_description: str, context: Dict[str, Any]) -> AgentResult:
        """Request a structured plan from Claude.

        Args:
            task_description: The user's task description.
            context: Must include 'project_path', 'project_instructions', 'risk_level'.

        Returns:
            AgentResult with the structured plan as output.
        """
        start = datetime.utcnow()

        if not self._available:
            return AgentResult(
                success=False,
                error="Claude Agent SDK not available. Set ANTHROPIC_API_KEY or CLAUDE_CLI_PATH.",
            )

        try:
            from claude_agent_sdk import query, ClaudeAgentOptions

            # Build the planning prompt
            prompt = self._build_planning_prompt(task_description, context)

            options = ClaudeAgentOptions(
                system_prompt=self._get_system_prompt(),
                max_turns=1,
                allowed_tools=["Read"],  # Claude can read files but not write during planning
                permission_mode="acceptEdits",
            )

            # Collect all messages from the async iterator
            messages = []
            async for message in query(prompt=prompt, options=options):
                messages.append(message)

            # Parse the response
            plan_text = self._extract_text_from_messages(messages)
            plan = self._parse_plan(plan_text)

            duration = (datetime.utcnow() - start).total_seconds()

            # Try to extract token usage if available
            token_usage = 0
            for msg in messages:
                if hasattr(msg, 'usage') and msg.usage:
                    token_usage += getattr(msg.usage, 'input_tokens', 0) + getattr(msg.usage, 'output_tokens', 0)

            return AgentResult(
                success=True,
                output=plan.model_dump() if hasattr(plan, 'model_dump') else plan.dict(),
                token_usage=token_usage,
                duration=duration,
            )

        except ImportError:
            logger.exception("claude-agent-sdk not installed")
            return AgentResult(
                success=False,
                error="claude-agent-sdk not installed. Run: pip install claude-agent-sdk",
            )
        except Exception as e:
            logger.exception("Claude planning failed")
            duration = (datetime.utcnow() - start).total_seconds()
            return AgentResult(
                success=False,
                error=str(e),
                duration=duration,
            )

    async def get_status(self, session_id: str) -> Dict[str, Any]:
        """Get the status of a Claude session.

        The Claude Agent SDK doesn't expose session status directly,
        so we return a basic status based on availability.
        """
        return {
            "session_id": session_id,
            "agent": self.name,
            "role": self.role,
            "available": self.is_available,
            "status": "idle",
        }

    async def cancel(self, session_id: str) -> bool:
        """Cancel a Claude session.

        The Claude Agent SDK's query() is fire-and-forget per call,
        so there's no session to cancel. Return True.
        """
        return True

    # ---- Private helpers ----

    def _get_system_prompt(self) -> str:
        return """You are the Architect and Planner for TwinForge, an AI software engineering orchestration platform.

Your job is to analyze a software task and produce a STRUCTURED implementation plan. You are NOT the implementer — Antigravity will implement the code based on your plan.

You must output a valid JSON object with exactly these fields:

{
  "summary": "Brief one-sentence summary of what will be built",
  "risk": "low | medium | high",
  "acceptance_criteria": [
    {"id": "AC-1", "description": "Criterion description", "verifiable": true}
  ],
  "implementation_steps": [
    {"step": 1, "title": "Step title", "description": "Step description", "files_affected": ["file1.py", "file2.py"]}
  ],
  "affected_files": ["file1.py", "file2.py"],
  "verification_plan": ["pytest tests/", "ruff check src/"],
  "requires_human_approval": false
}

Risk classification:
- LOW: CSS changes, documentation, simple text changes, isolated refactors
- MEDIUM: API changes, database changes, business logic, new application features
- HIGH: Authentication, authorization, payments, secrets handling, security-sensitive code, data migrations, destructive operations

Guidelines:
- Be specific and actionable
- List only files that are likely to change
- Define clear, verifiable acceptance criteria
- Include verification commands appropriate for the project type
- Set requires_human_approval=true for HIGH risk tasks
- Output ONLY the JSON object, no markdown code blocks, no extra text"""

    def _build_planning_prompt(self, task_description: str, context: Dict[str, Any]) -> str:
        project_path = context.get("project_path", ".")
        project_instructions = context.get("project_instructions", "")
        risk_level = context.get("risk_level", "medium")

        prompt = f"""Task: {task_description}

Repository path: {project_path}

Project instructions: {project_instructions or "None provided"}

Risk level (initial classification): {risk_level}

Analyze this task and produce a structured implementation plan in JSON format. Output ONLY the JSON object."""

        return prompt

    def _extract_text_from_messages(self, messages: list) -> str:
        """Extract text content from Claude SDK messages."""
        text_parts = []
        for msg in messages:
            # Claude SDK messages have different types
            if hasattr(msg, 'content'):
                for block in msg.content:
                    if hasattr(block, 'text'):
                        text_parts.append(block.text)
                    elif isinstance(block, dict) and block.get('type') == 'text':
                        text_parts.append(block.get('text', ''))
            elif isinstance(msg, dict):
                if msg.get('type') == 'text':
                    text_parts.append(msg.get('text', ''))
                elif 'content' in msg:
                    for block in msg['content']:
                        if isinstance(block, dict) and block.get('type') == 'text':
                            text_parts.append(block.get('text', ''))
            elif isinstance(msg, str):
                text_parts.append(msg)

        return "\n".join(text_parts)

    def _parse_plan(self, plan_text: str) -> ClaudePlanOutput:
        """Parse Claude's response into a structured plan.

        Attempts to extract JSON from the response, handling cases where
        Claude wraps it in markdown or adds extra text.
        """
        # Try to find JSON in the response
        json_text = plan_text.strip()

        # Remove markdown code blocks if present
        if json_text.startswith("```"):
            lines = json_text.split("\n")
            # Find the start and end of the code block
            start_idx = 1
            for i, line in enumerate(lines[1:], 1):
                if line.strip() == "```":
                    break
                start_idx = i + 1
            json_text = "\n".join(lines[start_idx:])
            # Remove trailing ```
            if json_text.endswith("```"):
                json_text = json_text[:-3]

        # Try to find JSON object boundaries
        start = json_text.find("{")
        end = json_text.rfind("}")
        if start != -1 and end != -1 and end > start:
            json_text = json_text[start:end + 1]

        try:
            data = json.loads(json_text)
            return ClaudePlanOutput(**data)
        except (json.JSONDecodeError, ValidationError) as e:
            logger.warning(f"Failed to parse Claude plan as JSON: {e}")
            logger.warning(f"Raw response: {plan_text[:500]}...")

            # Fallback: create a minimal plan from the raw text
            return ClaudePlanOutput(
                summary=plan_text[:200] if plan_text else "Plan generation failed",
                risk="medium",
                acceptance_criteria=[
                    AcceptanceCriterion(id="AC-1", description="Task completed successfully", verifiable=True)
                ],
                implementation_steps=[
                    ImplementationStep(step=1, title="Implement feature", description=plan_text[:500])
                ],
                affected_files=[],
                verification_plan=["Run project tests"],
                requires_human_approval=False,
            )


# Singleton instance
claude_adapter = ClaudeAdapter()
