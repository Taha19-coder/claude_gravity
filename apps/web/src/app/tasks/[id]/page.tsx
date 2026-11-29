"use client"

export const dynamic = "force-dynamic"

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { useParams, useRouter } from "next/navigation"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { ScrollArea } from "@/components/ui/scroll-area"
import { useToast } from "@/components/ui/use-toast"
import { Progress } from "@/components/ui/progress"
import { useState } from "react"

const STATUS_COLORS: Record<string, string> = {
  CREATED: "bg-blue-100 text-blue-800",
  ANALYZING: "bg-yellow-100 text-yellow-800",
  PLANNING: "bg-yellow-100 text-yellow-800",
  PLAN_READY: "bg-blue-100 text-blue-800",
  WORKSPACE_CREATING: "bg-blue-100 text-blue-800",
  IMPLEMENTING: "bg-purple-100 text-purple-800",
  VERIFYING: "bg-purple-100 text-purple-800",
  REVIEW_ROUTING: "bg-indigo-100 text-indigo-800",
  REVIEW_BLOCKED: "bg-red-100 text-red-800",
  FIXING: "bg-orange-100 text-orange-800",
  READY_FOR_APPROVAL: "bg-green-100 text-green-800",
  APPROVED: "bg-green-100 text-green-800",
  REJECTED: "bg-red-100 text-red-800",
  FAILED: "bg-red-100 text-red-800",
  CANCELLED: "bg-gray-100 text-gray-800",
  BUDGET_EXCEEDED: "bg-red-100 text-red-800",
}

export default function TaskDetailPage() {
  const params = useParams()
  const router = useRouter()
  const { taskId } = params as { taskId: string }
  const queryClient = useQueryClient()
  const { toast } = useToast()
  const [showPlanForm, setShowPlanForm] = useState(false)

  const { data: task, isLoading } = useQuery({
    queryKey: ["task", taskId],
    queryFn: () => api.getTask(taskId),
    enabled: !!taskId,
  })

  const startMutation = useMutation({
    mutationFn: () => api.startTask(taskId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["task", taskId] })
      router.refresh()
    },
  })

  const planMutation = useMutation({
    mutationFn: () => api.claudePlan(taskId, { project_path: "", project_instructions: "" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["task", taskId] })
      router.refresh()
      setShowPlanForm(false)
    },
    onError: (err: any) => toast({ title: "Error", description: err.message, variant: "destructive" }),
  })

  if (isLoading) return <div className="p-8">Loading task...</div>
  if (!task) return <div className="p-8">Task not found</div>

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Task: {task.title}</h1>
          <p className="text-muted-foreground">{task.description}</p>
        </div>
        <div className="flex gap-2">
          {task.status === "CREATED" && (
            <Button onClick={() => startMutation.mutate()}>Start Task</Button>
          )}
          {task.status === "PLANNING" && (
            <Button onClick={() => setShowPlanForm(true)}>Request Plan from Claude</Button>
          )}
          {task.status === "READY_FOR_APPROVAL" && (
            <Button onClick={() => api.approveTask(taskId)}>Approve</Button>
          )}
          {task.status === "READY_FOR_APPROVAL" && (
            <Button variant="destructive" onClick={() => api.rejectTask(taskId)}>Reject</Button>
          )}
        </div>
      </div>

      <Separator />

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <div className="lg:col-span-3">
          <Card>
            <CardHeader>
              <CardTitle>Task Status</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex items-center gap-4 mb-4">
                <Badge variant="secondary" className={STATUS_COLORS[task.status] || "bg-gray-100 text-gray-600"}>
                  {task.status}
                </Badge>
                <Badge variant="outline">{task.risk_level.toUpperCase()} Risk</Badge>
                <span className="text-xs text-muted-foreground ml-auto">
                  Retry {task.retry_count}/{task.max_retries}
                </span>
              </div>
              <div className="space-y-4">
                <div>
                  <div className="text-xs text-muted-foreground">Progress</div>
                  <Progress value={getProgress(task.status)} />
                </div>
                {task.base_commit && (
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <span>Base Commit:</span>
                    <span className="font-mono">{task.base_commit.slice(0, 7)}</span>
                  </div>
                )}
                {task.branch_name && (
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <span>Branch:</span>
                    <span className="font-mono">{task.branch_name}</span>
                  </div>
                )}
              </div>
            </CardContent>
          </Card>

          {showPlanForm && (
            <Card>
              <CardHeader>
                <CardTitle>Request Plan from Claude</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={(e) => {
                  e.preventDefault()
                  planMutation.mutate()
                }}>
                  <div className="space-y-4">
                    <div className="space-y-1">
                      <label className="text-xs font-medium">Project Path</label>
                      <input type="text" defaultValue="" className="border border-input p-2 rounded" />
                    </div>
                    <div className="space-y-1">
                      <label className="text-xs font-medium">Project Instructions (optional)</label>
                      <textarea defaultValue="" className="border border-input p-2 rounded" rows={3} />
                    </div>
                  </div>
                  <Button type="submit">Request Plan</Button>
                  <Button type="button" variant="outline" onClick={() => setShowPlanForm(false)}>Cancel</Button>
                </form>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Timeline</CardTitle>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-64">
                <div className="space-y-4">
                  {[
                    { status: "CREATED", label: "Task Created", time: task.created_at },
                    { status: "ANALYZING", label: "Analysis Started", time: task.updated_at },
                    { status: "PLANNING", label: "Planning", time: task.updated_at },
                    { status: "PLAN_READY", label: "Plan Ready", time: task.updated_at },
                    { status: "IMPLEMENTING", label: "Implementation", time: task.updated_at },
                    { status: "VERIFYING", label: "Verification", time: task.updated_at },
                    { status: "REVIEW_ROUTING", label: "Review", time: task.updated_at },
                    { status: "READY_FOR_APPROVAL", label: "Ready for Approval", time: task.updated_at },
                    { status: "APPROVED", label: "Approved", time: task.completed_at },
                  ].filter((step) => getStepIndex(task.status) >= getStepIndex(step.status)).map((step, idx) => (
                    <div key={step.status} className="flex items-start gap-3">
                      <div className={`w-2 h-2 rounded-full ${getStepIndex(task.status) >= getStepIndex(step.status) + 1 ? "bg-green-500" : "bg-primary"}`} />
                      <div className="flex-1">
                        <div className="text-sm font-medium">{step.label}</div>
                        <div className="text-xs text-muted-foreground">{step.time}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </div>

        <div className="lg:col-span-1 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Quick Actions</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {task.status === "CREATED" && (
                <Button onClick={() => startMutation.mutate()} className="w-full">Start Analysis</Button>
              )}
              {task.status === "ANALYZING" && (
                <Button onClick={() => startMutation.mutate()} className="w-full">Request Plan</Button>
              )}
              {task.status === "PLANNING" && (
                <Button onClick={() => setShowPlanForm(true)} className="w-full">Get Claude Plan</Button>
              )}
              {task.status === "PLAN_READY" && (
                <Button onClick={() => api.workspaceReadyTask(taskId)} className="w-full">Create Workspace</Button>
              )}
              {task.status === "IMPLEMENTING" && (
                <Button onClick={() => api.implementationCompleteTask(taskId)} className="w-full">Mark Implementation Complete</Button>
              )}
              {task.status === "VERIFYING" && (
                <Button onClick={() => api.verificationCompleteTask(taskId, { passed: true, exit_code: 0, duration: 0 })} className="w-full">Mark Verification Complete</Button>
              )}
              {task.status === "READY_FOR_APPROVAL" && (
                <>
                  <Button onClick={() => api.approveTask(taskId)} className="w-full">Approve Task</Button>
                  <Button variant="destructive" onClick={() => api.rejectTask(taskId)} className="w-full">Reject Task</Button>
                </>
              )}
              {(task.status === "FAILED" || task.status === "CANCELLED") && (
                <Button onClick={() => api.retryTask(taskId)} className="w-full">Retry Task</Button>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      <Separator />

      <Tabs defaultValue="overview">
        <TabsList className="grid w-full grid-cols-4">
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="plan">Plan</TabsTrigger>
          <TabsTrigger value="verification">Verification</TabsTrigger>
          <TabsTrigger value="review">Review</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="mt-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle>Acceptance Criteria</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm">{task.acceptance_criteria || "No criteria defined"}</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Token Usage</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-2">
                  <div className="flex justify-between text-sm">
                    <span>Budget:</span>
                    <span>{task.token_budget}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span>Used:</span>
                    <span>{task.actual_token_usage}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span>Cost:</span>
                    <span>${task.estimated_cost.toFixed(2)}</span>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="plan" className="mt-4">
          <Card>
            <CardHeader>
              <CardTitle>Implementation Plan</CardTitle>
            </CardHeader>
            <CardContent>
              {task.plan_json ? (
                <pre className="text-xs p-3 bg-muted rounded overflow-x-auto">
                  {JSON.stringify(task.plan_json, null, 2)}
                </pre>
              ) : (
                <p className="text-muted-foreground">No plan available</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="verification" className="mt-4">
          <div className="space-y-4">
            <Button onClick={() => api.runVerification(taskId, { commands: [], timeout: 120 })}>
              Run Verification
            </Button>
            <div className="text-xs text-muted-foreground">
              Verification results will appear here after running checks.
            </div>
          </div>
        </TabsContent>

        <TabsContent value="review" className="mt-4">
          <div className="space-y-4">
            <div className="text-xs text-muted-foreground">
              Review results from Muse Code will appear here.
            </div>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  )
}

function getProgress(status: string): number {
  const progressMap: Record<string, number> = {
    CREATED: 5,
    ANALYZING: 15,
    PLANNING: 25,
    PLAN_READY: 35,
    WORKSPACE_CREATING: 40,
    IMPLEMENTING: 55,
    VERIFYING: 70,
    REVIEW_ROUTING: 80,
    FIXING: 75,
    READY_FOR_APPROVAL: 90,
    APPROVED: 100,
    REJECTED: 100,
    FAILED: 0,
    CANCELLED: 0,
    BUDGET_EXCEEDED: 0,
  }
  return progressMap[status] || 0
}

function getStepIndex(status: string): number {
  const order: string[] = ["CREATED", "ANALYZING", "PLANNING", "PLAN_READY", "WORKSPACE_CREATING", "IMPLEMENTING", "VERIFYING", "REVIEW_ROUTING", "READY_FOR_APPROVAL", "APPROVED"]
  return order.indexOf(status)
}
