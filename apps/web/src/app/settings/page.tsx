"use client"

import { useQuery } from "@tanstack/react-query"
import { api } from "@/lib/api"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Separator } from "@/components/ui/separator"
import { Switch } from "@/components/ui/switch"
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"

export default function SettingsPage() {
  const { data: settings, isLoading } = useQuery({
    queryKey: ["settings"],
    queryFn: api.getSettings,
  })

  if (isLoading) return <div className="p-8">Loading settings...</div>

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold">Settings</h1>
        <p className="text-muted-foreground">Configure TwinForge platform settings</p>
      </div>

      <Separator />

      <Card>
        <CardHeader>
          <CardTitle>General Settings</CardTitle>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <Label>Default Token Budget</Label>
                <p className="text-xs text-muted-foreground">Maximum tokens per task</p>
              </div>
              <Input defaultValue={settings?.default_token_budget || 100000} />
            </div>
            <div className="flex items-center justify-between">
              <div>
                <Label>Default Cost Budget ($)</Label>
                <p className="text-xs text-muted-foreground">Maximum cost per task</p>
              </div>
              <Input defaultValue={settings?.default_cost_budget || 10} />
            </div>
            <div className="flex items-center justify-between">
              <div>
                <Label>Default Max Retries</Label>
                <p className="text-xs text-muted-foreground">Maximum correction attempts</p>
              </div>
              <Input defaultValue={settings?.default_max_retries || 2} type="number" />
            </div>
            <div className="flex items-center justify-between">
              <div>
                <Label>Workspace Root</Label>
                <p className="text-xs text-muted-foreground">Directory for isolated worktrees</p>
              </div>
              <Input defaultValue={settings?.workspace_root || "./workspaces"} />
            </div>
            <div className="flex items-center justify-between">
              <div>
                <Label>Log Root</Label>
                <p className="text-xs text-muted-foreground">Directory for execution logs</p>
              </div>
              <Input defaultValue={settings?.log_root || "./logs"} />
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Agent Configuration</CardTitle>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <Label>Claude Agent SDK</Label>
                <p className="text-xs text-muted-foreground">Planner agent integration</p>
              </div>
              <Switch checked={false} onCheckedChange={() => {}} disabled />
            </div>
            <div className="flex items-center justify-between">
              <div>
                <Label>Antigravity CLI</Label>
                <p className="text-xs text-muted-foreground">Developer agent integration</p>
              </div>
              <Switch checked={false} onCheckedChange={() => {}} disabled />
            </div>
            <div className="flex items-center justify-between">
              <div>
                <Label>Muse Code SDK</Label>
                <p className="text-xs text-muted-foreground">QA reviewer integration</p>
              </div>
              <Switch checked={false} onCheckedChange={() => {}} disabled />
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
