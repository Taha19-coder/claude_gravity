"use client"

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Badge } from "@/components/ui/badge"
import { useToast } from "@/components/ui/use-toast"
import { Separator } from "@/components/ui/separator"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { Label } from "@/components/ui/label"

export default function ProjectsPage() {
  const { data: projects = [], isLoading } = useQuery({
    queryKey: ["projects"],
    queryFn: api.listProjects,
  })
  const queryClient = useQueryClient()
  const { toast } = useToast()

  const createMutation = useMutation({
    mutationFn: api.createProject,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] })
      toast({ title: "Project created" })
    },
    onError: (err: any) => toast({ title: "Error", description: err.message, variant: "destructive" }),
  })

  if (isLoading) return <div className="p-8">Loading projects...</div>

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Projects</h1>
          <p className="text-muted-foreground">Manage your connected Git repositories</p>
        </div>
        <Dialog>
          <DialogTrigger asChild>
            <Button>Register Project</Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Register Project</DialogTitle>
              <DialogDescription>Connect a local Git repository to TwinForge</DialogDescription>
            </DialogHeader>
            <form onSubmit={(e) => {
              e.preventDefault()
              const formData = new FormData(e.target as HTMLFormElement)
              createMutation.mutate({
                name: formData.get("name") as string,
                repository_path: formData.get("repository_path") as string,
                repository_url: formData.get("repository_url") as string || undefined,
                default_branch: formData.get("default_branch") as string || "main",
              })
            }}>
              <DialogContent>
                <div className="space-y-4">
                  <div className="space-y-2">
                    <Label>Project Name</Label>
                    <Input name="name" placeholder="My Project" required />
                  </div>
                  <div className="space-y-2">
                    <Label>Repository Path</Label>
                    <Input name="repository_path" placeholder="C:/path/to/repo" required />
                  </div>
                  <div className="space-y-2">
                    <Label>Repository URL (optional)</Label>
                    <Input name="repository_url" placeholder="https://github.com/user/repo" />
                  </div>
                  <div className="space-y-2">
                    <Label>Default Branch</Label>
                    <Input name="default_branch" defaultValue="main" />
                  </div>
                </div>
              </DialogContent>
              <DialogFooter>
                <Button type="submit">Register</Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>
      </div>

      <Separator />

      <Card>
        <CardHeader>
          <CardTitle>Project List</CardTitle>
        </CardHeader>
        <CardContent>
          {projects.length === 0 ? (
            <div className="text-center py-8 text-muted-foreground">
              No projects registered yet. Click "Register Project" to get started.
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead>Repository Path</TableHead>
                  <TableHead>Branch</TableHead>
                  <TableHead>Tasks</TableHead>
                  <TableHead>Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {projects.map((project: any) => (
                  <TableRow key={project.id}>
                    <TableCell className="font-medium">{project.name}</TableCell>
                    <TableCell className="text-sm text-muted-foreground">{project.repository_path}</TableCell>
                    <TableCell className="text-sm">{project.default_branch}</TableCell>
                    <TableCell className="text-sm">0</TableCell>
                    <TableCell className="text-sm">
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
