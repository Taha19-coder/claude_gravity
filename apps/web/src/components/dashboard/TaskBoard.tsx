"use client"

import { useQuery } from "@tanstack/react-query"
import { api } from "@/lib/api"
import { Task } from "@/types"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Separator } from "@/components/ui/separator"
import { cn } from "@/lib/utils"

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

export default function TaskBoard() {
  const { data: tasks = [], isLoading } = useQuery({
    queryKey: ["tasks"],
    queryFn: api.listTasks,
  })

  if (isLoading) {
    return <div className="p-4">Loading tasks...</div>
  }

  const statusGroups = [
    { title: "Backlog / Planned", statuses: ["CREATED", "ANALYZING", "PLANNING", "PLAN_READY"] },
    { title: "In Progress", statuses: ["WORKSPACE_CREATING", "IMPLEMENTING", "VERIFYING", "REVIEW_ROUTING", "FIXING"] },
    { title: "Review Blocked", statuses: ["REVIEW_BLOCKED"] },
    { title: "Ready for Approval", statuses: ["READY_FOR_APPROVAL"] },
    { title: "Completed", statuses: ["APPROVED", "REJECTED"] },
    { title: "Failed / Cancelled", statuses: ["FAILED", "CANCELLED", "BUDGET_EXCEEDED"] },
  ]

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Task Board</h2>
        <Button variant="outline" size="sm">Create Task</Button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {statusGroups.map((group) => {
          const groupTasks = tasks.filter((t) => group.statuses.includes(t.status))
          return (
            <Card key={group.title}>
              <CardHeader>
                <CardTitle className="text-sm">{group.title}</CardTitle>
                <Badge variant="secondary">{groupTasks.length}</Badge>
              </CardHeader>
              <CardContent className="space-y-3 max-h-[600px] overflow-y-auto">
                {groupTasks.length === 0 ? (
                  <div className="text-xs text-muted-foreground text-center py-4">
                    No tasks
                  </div>
                ) : (
                  groupTasks.map((task) => (
                    <div key={task.id} className="p-3 rounded-lg border border-input bg-muted/50 hover:bg-muted/100 cursor-pointer transition-colors">
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-xs font-medium">{task.title}</span>
                        <Badge
                          variant="secondary"
                          className={cn("text-xs", STATUS_COLORS[task.status] || "bg-gray-100 text-gray-600")}
                        >
                          {task.status}
                        </Badge>
                      </div>
                      <p className="text-xs text-muted-foreground line-clamp-2">
                        {task.description}
                      </p>
                      <div className="mt-2 flex items-center gap-2">
                        <span className="text-[10px] text-muted-foreground">
                          Retries: {task.retry_count}/{task.max_retries}
                        </span>
                        <span className="text-[10px] text-muted-foreground ml-auto">
                          {task.risk_level.toUpperCase()} risk
                        </span>
                      </div>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          )
        })}
      </div>
    </div>
  )
}
