"use client"

import { useQuery } from "@tanstack/react-query"
import { api } from "@/lib/api"
import MetricsCard from "@/components/dashboard/MetricsCard"
import TaskBoard from "@/components/dashboard/TaskBoard"
import AgentMonitor from "@/components/dashboard/AgentMonitor"
import { Separator } from "@/components/ui/separator"

type ChangeType = "positive" | "negative" | "neutral"

interface Metric {
  label: string
  value: string | number
  change?: string
  changeType?: ChangeType
  icon: string
}

export default function DashboardPage() {
  const { data: tasks = [], isLoading } = useQuery({
    queryKey: ["tasks"],
    queryFn: api.listTasks,
  })

  const metrics: Metric[] = [
    {
      label: "Active Tasks",
      value: tasks.filter((t: any) => !["APPROVED", "REJECTED", "FAILED", "CANCELLED", "BUDGET_EXCEEDED"].includes(t.status)).length,
      change: "12% from last week",
      changeType: "positive",
      icon: "📋",
    },
    {
      label: "Completed",
      value: tasks.filter((t: any) => t.status === "APPROVED").length,
      change: "8% from last week",
      changeType: "positive",
      icon: "✅",
    },
    {
      label: "Failed",
      value: tasks.filter((t: any) => t.status === "FAILED").length,
      change: "2 from last week",
      changeType: "negative",
      icon: "❌",
    },
    {
      label: "Avg Duration",
      value: "4.2 min",
      change: "0.5 min faster",
      changeType: "positive",
      icon: "⏱️",
    },
  ]

  if (isLoading) {
    return (
      <div className="p-8">
        <div className="animate-pulse h-8 w-64 bg-muted rounded"></div>
      </div>
    )
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold">Command Center</h1>
        <p className="text-muted-foreground">
          TwinForge AI Engineering Orchestration Platform
        </p>
      </div>

      <MetricsCard metrics={metrics} />

      <Separator />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        <div className="lg:col-span-2">
          <TaskBoard />
        </div>
        <div className="space-y-8">
          <AgentMonitor />
        </div>
      </div>
    </div>
  )
}
