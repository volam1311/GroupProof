import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { api, formatDate, type Project, type ProjectSummary } from '../api'
import { Button, ErrorText, Field, Input, Loading, PageTitle, Panel, Textarea } from '../components/ui'

function CreateProject({ onCancel }: { onCancel: () => void }) {
  const [name, setName] = useState('')
  const [course, setCourse] = useState('')
  const [description, setDescription] = useState('')
  const [deadline, setDeadline] = useState('')
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const create = useMutation({
    mutationFn: () =>
      api.post<Project>('/projects', {
        name,
        course: course || null,
        description,
        deadline: new Date(`${deadline}T23:59:00`).toISOString(),
      }),
    onSuccess: (project) => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      navigate(`/projects/${project.id}/settings`)
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    create.mutate()
  }

  return (
    <Panel className="mb-8">
      <form onSubmit={submit} className="grid gap-4 md:grid-cols-2">
        <Field label="Assignment name">
          <Input value={name} onChange={(e) => setName(e.target.value)} required placeholder="CampusBite web app" />
        </Field>
        <Field label="Course" hint="Optional.">
          <Input value={course} onChange={(e) => setCourse(e.target.value)} placeholder="SWE40001" />
        </Field>
        <Field label="Deadline" hint="The statement covers the period up to this date.">
          <Input type="date" value={deadline} onChange={(e) => setDeadline(e.target.value)} required />
        </Field>
        <Field label="Short description" hint="Optional.">
          <Textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} />
        </Field>
        <div className="flex items-center gap-3 md:col-span-2">
          <Button type="submit" disabled={create.isPending}>
            Create project
          </Button>
          <Button type="button" variant="secondary" onClick={onCancel}>
            Cancel
          </Button>
          <ErrorText error={create.error} />
        </div>
      </form>
    </Panel>
  )
}

export default function ProjectsPage() {
  const [creating, setCreating] = useState(false)
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => api.get<ProjectSummary[]>('/projects') })

  return (
    <div>
      <PageTitle title="Your assignments">
        {!creating && <Button onClick={() => setCreating(true)}>New project</Button>}
      </PageTitle>
      {creating && <CreateProject onCancel={() => setCreating(false)} />}
      {projects.isLoading && <Loading />}
      <ErrorText error={projects.error} />
      {projects.data?.length === 0 && !creating && (
        <Panel>
          <p className="leading-relaxed">
            No assignments yet. Create one for your group, then invite your teammates and connect the repository you already use.
          </p>
        </Panel>
      )}
      <ul className="divide-y divide-rule rounded-lg border border-rule bg-white">
        {projects.data?.map((p) => (
          <li key={p.id}>
            <Link to={`/projects/${p.id}`} className="flex items-center justify-between gap-4 px-5 py-4 no-underline hover:bg-paper">
              <div>
                <p className="font-medium">{p.name}</p>
                <p className="text-sm text-muted">
                  {p.course ? `${p.course} · ` : ''}Due {formatDate(p.deadline)}
                </p>
              </div>
              <span className={`text-sm ${p.unsettled ? 'text-warn' : 'text-muted'}`}>
                {p.unsettled === 0 ? 'Nothing to settle' : p.unsettled === 1 ? '1 item to settle' : `${p.unsettled} items to settle`}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}
