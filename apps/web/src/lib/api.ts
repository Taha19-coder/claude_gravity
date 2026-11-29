const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
    ...options,
  })

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: "Unknown error" }))
    throw new Error(error.detail || `Request failed: ${res.status}`)
  }

  return res.json()
}

export const api = {
  // Health
  health: () => request<{ status: string; service: string }>("/api/health"),

  // Projects
  listProjects: () => request<any[]>("/api/projects"),
  createProject: (body: any) => request<any>("/api/projects", {
    method: "POST",
    body: JSON.stringify(body),
  }),
  getProject: (id: string) => request<any>(`/api/projects/${id}`),
  updateProject: (id: string, body: any) => request<any>(`/api/projects/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  }),
  deleteProject: (id: string) => request<any>(`/api/projects/${id}`, {
    method: "DELETE",
  }),

  // Tasks
  listTasks: () => request<any[]>("/api/tasks"),
  createTask: (body: any) => request<any>("/api/tasks", {
    method: "POST",
    body: JSON.stringify(body),
  }),
  getTask: (id: string) => request<any>(`/api/tasks/${id}`),
  startTask: (id: string) => request<any>(`/api/tasks/${id}/start`, {
    method: "POST",
  }),
  cancelTask: (id: string) => request<any>(`/api/tasks/${id}/cancel`, {
    method: "POST",
  }),
  retryTask: (id: string) => request<any>(`/api/tasks/${id}/retry`, {
    method: "POST",
  }),
  planTask: (id: string) => request<any>(`/api/tasks/${id}/plan`, {
    method: "POST",
  }),
  planReadyTask: (id: string, body: any) => request<any>(`/api/tasks/${id}/plan-ready`, {
    method: "POST",
    body: JSON.stringify(body),
  }),
  workspaceReadyTask: (id: string) => request<any>(`/api/tasks/${id}/workspace-ready`, {
    method: "POST",
  }),
  implementationCompleteTask: (id: string) => request<any>(`/api/tasks/${id}/implementation-complete`, {
    method: "POST",
  }),
  verificationCompleteTask: (id: string, body: any) => request<any>(`/api/tasks/${id}/verification-complete`, {
    method: "POST",
    body: JSON.stringify(body),
  }),
  reviewCompleteTask: (id: string, body: any) => request<any>(`/api/tasks/${id}/review-complete`, {
    method: "POST",
    body: JSON.stringify(body),
  }),
  approveTask: (id: string) => request<any>(`/api/tasks/${id}/approve`, {
    method: "POST",
  }),
  rejectTask: (id: string) => request<any>(`/api/tasks/${id}/reject`, {
    method: "POST",
  }),
  getTaskEvents: (id: string) => request<any[]>(`/api/tasks/${id}/events`),
  getTaskLogs: (id: string) => request<any[]>(`/api/tasks/${id}/logs`),
  getTaskDiff: (id: string) => request<any>(`/api/tasks/${id}/diff`),

  // Claude
  claudePlan: (id: string, body: any) => request<any>(`/api/tasks/${id}/claude-plan`, {
    method: "POST",
    body: JSON.stringify(body),
  }),

  // Workspaces
  createWorktree: (id: string, body: any) => request<any>(`/api/workspaces/${id}/worktree`, {
    method: "POST",
    body: JSON.stringify(body),
  }),
  removeWorktree: (id: string, body?: any) => request<any>(`/api/workspaces/${id}/worktree`, {
    method: "DELETE",
    body: JSON.stringify(body || {}),
  }),
  getTaskDiffFromWorktree: (id: string) => request<any>(`/api/workspaces/${id}/diff`),
  listWorktrees: () => request<any>("/api/workspaces/worktrees"),

  // Antigravity
  antigravityStatus: () => request<any>("/api/antigravity/status"),
  implementTask: (id: string, body: any) => request<any>(`/api/antigravity/${id}/implement`, {
    method: "POST",
    body: JSON.stringify(body),
  }),

  // Muse
  museStatus: () => request<any>("/api/muse/status"),
  museReview: (id: string, body: any) => request<any>(`/api/muse/${id}/review`, {
    method: "POST",
    body: JSON.stringify(body),
  }),

  // Verification
  runVerification: (id: string, body: any) => request<any>(`/api/tasks/${id}/run`, {
    method: "POST",
    body: JSON.stringify(body),
  }),
  getVerificationRuns: (id: string) => request<any[]>(`/api/tasks/${id}/runs`),
  detectProjectType: (id: string) => request<any>(`/api/tasks/${id}/detect`),

  // Settings
  getSettings: () => request<any>("/api/settings"),
}
