"use client"

import { useQuery } from "@tanstack/react-query"
import { api } from "@/lib/api"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"
import { Progress } from "@/components/ui/progress"

const AGENTS = [
  { id: "claude", name: "Claude Code", role: "Architect & Planner", icon: "🧠" },
  { id: "antigravity", name: "Antigravity", role: "Developer & Implementer", icon: "🔧" },
  { id: "muse", name: "Muse Code", role: "Independent QA Reviewer", icon: "🔍" },
]

export default function AgentsPage() {
  const { data: agentStatus, isLoading } = useQuery({
    queryKey: ["agents/status"],
    queryFn: api.antigravityStatus,
  })

  const statusMap: Record<string, any> = {}
  if (agentStatus && !Array.isArray(agentStatus)) {
    statusMap[agentStatus.agent] = agentStatus
  }

  if (isLoading) return <div className="p-8">Loading agent status...</div>

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold">Agent Monitor</h1>
        <p className="text-muted-foreground">Monitor AI agent status and activity</p>
      </div>

      <Separator />

      <div className="space-y-4">
        {AGENTS.map((agent) => {
          const status = statusMap[agent.id] || { available: false, status: "idle" }
          return (
            <Card key={agent.id}>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <div className="flex items-center gap-3">
                  <span className="text-2xl">{agent.icon}</span>
                  <div>
                    <CardTitle className="text-sm">{agent.name}</CardTitle>
                    <div className="text-xs text-muted-foreground">{agent.role}</div>
                  </div>
                </div>
                <Badge
                  variant={status.available ? "success" : "error"}
                  className="text-xs"
                >
                  {status.available ? "Available" : "Unavailable"}
                </Badge>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">Status</span>
                    <span className="font-medium">{status.status || "idle"}</span>
                  </div>
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">Available</span>
                    <span className="font-medium">{status.available ? "Yes" : "No"}</span>
                  </div>
                </div>
                <div className="pt-2">
                  <div className="text-xs text-muted-foreground mb-1">Session Activity</div>
                  <Progress value={status.available ? 100 : 0} />
                </div>
              </CardContent>
            </Card>
          )
        })}
      </div>
    </div>
  )
}
