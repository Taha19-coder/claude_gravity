"use client"

import { useQuery } from "@tanstack/react-query"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Badge } from "@/components/ui/badge"
import { LinkComponent as Link } from "@/components/ui/link"
import { Separator } from "@/components/ui/separator"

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

export default function TasksPage() {
  const { data: tasks = [], isLoading } = useQuery({
    queryKey: ["tasks"],
    queryFn: api.listTasks,
  })

  if (isLoading) return <div className="p-8">Loading tasks...</div>

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Tasks</h1>
          <p className="text-muted-foreground">View and manage all tasks</p>
        </div>
        <Button asChild>
          <Link href="/tasks/new">Create Task</Link>
        </Button>
      </div>

      <Separator />

      <Card>
        <CardHeader>
          <CardTitle>Task List</CardTitle>
        </CardHeader>
        <CardContent>
          {tasks.length === 0 ? (
            <div className="text-center py-8 text-muted-foreground">
              No tasks yet. Create your first task to get started.
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>ID</TableHead>
                  <TableHead>Title</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Risk</TableHead>
                  <TableHead>Retries</TableHead>
                  <TableHead>Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {tasks.map((task: any) => (
                  <TableRow key={task.id}>
                    <TableCell className="font-mono text-xs">{task.id.slice(0, 8)}</TableCell>
                    <TableCell>
                      <Link href={`/tasks/${task.id}`} className="font-medium hover:underline">
                        {task.title}
                      </Link>
                    </TableCell>
                    <TableCell>
                      <Badge variant="secondary" className={STATUS_COLORS[task.status] || "bg-gray-100 text-gray-600"}>
                        {task.status}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      <Badge variant="outline">{task.risk_level.toUpperCase()}</Badge>
                    </TableCell>
                    <TableCell className="text-xs">
                      {task.retry_count}/{task.max_retries}
                    </TableCell>
                    <TableCell>
                      <Button variant="outline" size="sm">View</Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
