import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api, type Evidence, type Task, type UnsettledItem } from '../api'
import { useProject } from '../components/ProjectLayout'
import { Button, ErrorText, Field, Input, Loading, Select } from '../components/ui'

const EXPECTS: Record<Task['expects'], string> = {
  any: 'Any evidence',
  document: 'A document or link',
  code: 'A pull request',
}

export default function TasksPage() {
  const project = useProject()
  const queryClient = useQueryClient()
  const tasks = useQuery({ queryKey: ['tasks', project.id], queryFn: () => api.get<Task[]>(`/projects/${project.id}/tasks`) })
  const evidence = useQuery({
    queryKey: ['tasks-evidence', project.id],
    queryFn: () => api.get<Evidence[]>(`/projects/${project.id}/timeline`),
  })
  const unsettled = useQuery({
    queryKey: ['unsettled', project.id],
    queryFn: () => api.get<UnsettledItem[]>(`/projects/${project.id}/unsettled`),
  })
  const [name, setName] = useState('')
  const [group, setGroup] = useState('')
  const [expects, setExpects] = useState<Task['expects']>('any')

  const refresh = () => {
    for (const key of ['tasks', 'tasks-evidence', 'unsettled', 'projects', 'timeline']) {
      queryClient.invalidateQueries({ queryKey: [key] })
    }
  }
  const create = useMutation({
    mutationFn: () => api.post<Task>(`/projects/${project.id}/tasks`, { name, group: group || null, expects }),
    onSuccess: () => {
      setName('')
      refresh()
    },
  })
  const remove = useMutation({
    mutationFn: (id: number) => api.del(`/projects/${project.id}/tasks/${id}`),
    onSuccess: refresh,
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    create.mutate()
  }

  const groups = new Map<string, Task[]>()
  for (const t of tasks.data ?? []) {
    const key = t.group ?? ''
    groups.set(key, [...(groups.get(key) ?? []), t])
  }

  return (
    <div className="space-y-8">
      <p className="max-w-2xl text-sm text-muted">
        Optional labels for evidence to hang on, mostly for work that has no GitHub issue. This is not a board: there is no status, assignee, or due date. Those stay in GitHub.
      </p>

      <form onSubmit={submit} className="grid items-end gap-3 rounded-lg border border-rule bg-white p-4 sm:grid-cols-[2fr_1fr_1fr_auto]">
        <Field label="Label">
          <Input value={name} onChange={(e) => setName(e.target.value)} required placeholder="Write the test plan" />
        </Field>
        <Field label="Group" hint="Optional, such as a milestone word.">
          <Input value={group} onChange={(e) => setGroup(e.target.value)} placeholder="Milestone 2" />
        </Field>
        <Field label="Expects">
          <Select value={expects} onChange={(e) => setExpects(e.target.value as Task['expects'])}>
            {Object.entries(EXPECTS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        <Button type="submit" disabled={create.isPending}>
          Add label
        </Button>
        <div className="sm:col-span-4">
          <ErrorText error={create.error} />
        </div>
      </form>

      {tasks.isLoading && <Loading />}
      {tasks.data?.length === 0 && <p className="text-sm text-muted">No labels yet.</p>}

      {[...groups.entries()].map(([groupName, groupTasks]) => (
        <div key={groupName}>
          {groupName && <h3 className="mb-2 font-serif text-lg">{groupName}</h3>}
          <ul className="space-y-3">
            {groupTasks.map((task) => {
              const attached = (evidence.data ?? []).filter((e) =>
                e.task_links.some((l) => l.task_id === task.id && l.status === 'team_confirmed'),
              )
              const gaps = (unsettled.data ?? []).filter((u) => u.task_id === task.id && !u.evidence_id)
              return (
                <li key={task.id} id={`task-${task.id}`} className="rounded-lg border border-rule bg-white p-4">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <p className="font-medium">{task.name}</p>
                    <span className="text-xs text-muted">Expects {EXPECTS[task.expects].toLowerCase()}</span>
                  </div>
                  {gaps.map((g) => (
                    <p key={g.text} className="mt-1 text-sm text-warn">
                      {g.text}
                    </p>
                  ))}
                  {attached.length > 0 && (
                    <ul className="mt-2 space-y-1 text-sm">
                      {attached.map((e) => (
                        <li key={e.id}>
                          <Link to={`/projects/${project.id}/evidence/${e.id}`} className="hover:text-accent">
                            {e.title}
                          </Link>
                          <span className="text-muted"> · {e.source === 'github' ? 'GitHub' : 'Manually submitted'}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                  <div className="mt-3 flex gap-5">
                    <Link to={`/projects/${project.id}/evidence/new?task=${task.id}`} className="text-sm text-accent">
                      Attach a link
                    </Link>
                    <Button
                      variant="quiet"
                      className="text-muted"
                      onClick={() => {
                        if (confirm(`Delete the label “${task.name}”? Evidence stays; only the label goes.`)) remove.mutate(task.id)
                      }}
                    >
                      Delete label
                    </Button>
                  </div>
                </li>
              )
            })}
          </ul>
        </div>
      ))}
    </div>
  )
}
