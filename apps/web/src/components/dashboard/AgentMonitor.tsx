"use client"

import { useQuery } from "@tanstack/react-query"
import { api } from "@/lib/api"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"
import { Progress } from "@/components/ui/progress"
import { Switch } from "@/components/ui/switch"
import { Label } from "@/components/ui/label"

const AGENTS = [
  { id: "claude", name: "Claude Code", role: "Architect & Planner", icon: "🧠" },
  { id: "antigravity", name: "Antigravity", role: "Developer & Implementer", icon: "🔧" },
  { id: "muse", name: "Muse Code", role: "Independent QA Reviewer", icon: "🔍" },
]

export default function AgentMonitor() {
  const { data: agentStatus = [], isLoading } = useQuery({
    queryKey: ["agents/status"],
    queryFn: api.antigravityStatus,
  })

  // antigravityStatus returns a single object, adapt it
  const statusMap: Record<string, any> = {}
  if (agentStatus && !Array.isArray(agentStatus)) {
    statusMap[agentStatus.agent] = agentStatus
  }

  if (isLoading) {
    return <div className="p-4">Loading agents...</div>
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Agent Monitor</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {AGENTS.map((agent) => {
          const status = statusMap[agent.id] || { available: false, status: "idle" }
          return (
            <Card key={agent.id} className="border-[1px]">
              <CardContent className="p-4">
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-3">
                    <span className="text-lg">{agent.icon}</span>
                    <div>
                      <div className="font-medium">{agent.name}</div>
                      <div className="text-xs text-muted-foreground">{agent.role}</div>
                    </div>
                  </div>
                  <Badge
                    variant={status.available ? "success" : "error"}
                    className="text-xs"
                  >
                    {status.available ? "Available" : "Unavailable"}
                  </Badge>
                </div>
                <Separator />
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <Label>Auto-approve</Label>
                    <Switch
                      checked={false}
                      onCheckedChange={() => {}}
                      disabled={!status.available}
                    />
                  </div>
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-muted-foreground">Status</span>
                    <span className="font-medium">{status.status || "idle"}</span>
                  </div>
                </div>
              </CardContent>
            </Card>
          )
        })}
      </CardContent>
    </Card>
  )
}
