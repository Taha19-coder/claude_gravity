"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"

type ChangeType = "positive" | "negative" | "neutral"

interface Metric {
  label: string
  value: string | number
  change?: string
  changeType?: ChangeType
  icon: string
}

export default function MetricsCard({ metrics }: { metrics: Metric[] }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
      {metrics.map((metric) => (
        <Card key={metric.label}>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-xs font-normal">{metric.label}</CardTitle>
            <Badge variant="outline" className="h-8 w-8 text-xs p-0">
              {metric.icon}
            </Badge>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{metric.value}</div>
            {metric.change && (
              <div className={`text-xs mt-1 ${metric.changeType === "positive" ? "text-green-600" : metric.changeType === "negative" ? "text-red-600" : "text-muted-foreground"}`}>
                {metric.change}
              </div>
            )}
          </CardContent>
        </Card>
      ))}
    </div>
  )
}
