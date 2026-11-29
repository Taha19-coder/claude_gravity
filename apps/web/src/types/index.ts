export type TaskStatus =
  | "CREATED"
  | "ANALYZING"
  | "PLANNING"
  | "PLAN_READY"
  | "WORKSPACE_CREATING"
  | "IMPLEMENTING"
  | "VERIFYING"
  | "REVIEW_ROUTING"
  | "REVIEW_BLOCKED"
  | "FIXING"
  | "READY_FOR_APPROVAL"
  | "APPROVED"
  | "REJECTED"
  | "FAILED"
  | "CANCELLED"
  | "BUDGET_EXCEEDED"

export type RiskLevel = "low" | "medium" | "high"

export type AgentRole = "planner" | "developer" | "reviewer"

export interface Project {
  id: string
  name: string
  repository_path: string
  repository_url?: string
  default_branch: string
  project_summary?: string
  project_instructions?: string
  verification_config?: any
  created_at: string
  updated_at: string
}

export interface Task {
  id: string
  project_id: string
  title: string
  description: string
  status: TaskStatus
  risk_level: RiskLevel
  plan_json?: any
  acceptance_criteria?: string
  base_commit?: string
  branch_name?: string
  worktree_path?: string
  retry_count: number
  max_retries: number
  token_budget: number
  cost_budget: number
  actual_token_usage: number
  estimated_cost: number
  created_at: string
  updated_at: string
  completed_at?: string
}

export interface AgentRun {
  id: string
  task_id: string
  agent_name: string
  role: AgentRole
  status: string
  session_id?: string
  started_at?: string
  completed_at?: string
  token_usage: number
  estimated_cost: number
  error_message?: string
  exit_code?: number
}

export interface VerificationRun {
  id: string
  task_id: string
  command: string
  status: string
  exit_code?: number
  duration?: number
  stdout_path?: string
  stderr_path?: string
  created_at: string
}

export interface Review {
  id: string
  task_id: string
  agent_run_id?: string
  status: string
  summary?: string
  findings_json?: any[]
  created_at: string
}

export interface TaskEvent {
  id: string
  task_id: string
  event_type: string
  payload_json?: any
  created_at: string
}

export interface Approval {
  id: string
  task_id: string
  approval_type: string
  status: string
  requested_at: string
  resolved_at?: string
  resolved_by?: string
}

export interface AgentStatus {
  agent: string
  role: string
  available: boolean
  [key: string]: any
}

export interface MetricsUsage {
  default_token_budget: number
  default_cost_budget: number
  default_max_retries: number
  workspace_root: string
  log_root: string
  api_host: string
  api_port: number
  web_port: number
}
