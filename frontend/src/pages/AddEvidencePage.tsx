import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { MANUAL_TYPES, TYPE_LABELS, api, type Evidence, type Task } from '../api'
import { useProject } from '../components/ProjectLayout'
import { Button, ErrorText, Field, Input, Panel, Select, Textarea } from '../components/ui'

function CheckboxList<T extends { id: number; name: string }>({
  items,
  chosen,
  onChange,
}: {
  items: T[]
  chosen: number[]
  onChange: (ids: number[]) => void
}) {
  return (
    <div className="flex flex-wrap gap-x-5 gap-y-2">
      {items.map((item) => (
        <label key={item.id} className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={chosen.includes(item.id)}
            onChange={(e) => onChange(e.target.checked ? [...chosen, item.id] : chosen.filter((id) => id !== item.id))}
          />
          {item.name}
        </label>
      ))}
    </div>
  )
}

export default function AddEvidencePage() {
  const project = useProject()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [params] = useSearchParams()
  const tasks = useQuery({ queryKey: ['tasks', project.id], queryFn: () => api.get<Task[]>(`/projects/${project.id}/tasks`) })
  const [title, setTitle] = useState('')
  const [url, setUrl] = useState('')
  const [type, setType] = useState<string>('document')
  const [description, setDescription] = useState('')
  const [date, setDate] = useState('')
  const [taskIds, setTaskIds] = useState<number[]>(params.get('task') ? [Number(params.get('task'))] : [])
  const [others, setOthers] = useState<number[]>([])

  const create = useMutation({
    mutationFn: () =>
      api.post<Evidence>(`/projects/${project.id}/evidence`, {
        title,
        url,
        evidence_type: type,
        description,
        occurred_at: date ? new Date(`${date}T12:00:00`).toISOString() : null,
        task_ids: taskIds,
        contributor_ids: others,
      }),
    onSuccess: (evidence) => {
      for (const key of ['unsettled', 'timeline', 'statement', 'projects', 'tasks-evidence']) {
        queryClient.invalidateQueries({ queryKey: [key] })
      }
      navigate(`/projects/${project.id}/evidence/${evidence.id}`)
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    create.mutate()
  }

  return (
    <Panel className="max-w-2xl">
      <h2 className="font-serif text-xl">Add work GitHub cannot see</h2>
      <p className="mt-1 mb-5 text-sm text-muted">
        Paste a link to the document, notes, results, or design. It is labelled as manually submitted on the statement.
      </p>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Title">
          <Input value={title} onChange={(e) => setTitle(e.target.value)} required placeholder="Test plan v2" />
        </Field>
        <Field label="Link">
          <Input type="url" value={url} onChange={(e) => setUrl(e.target.value)} required placeholder="https://docs.google.com/…" />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Kind of work">
            <Select value={type} onChange={(e) => setType(e.target.value)}>
              {MANUAL_TYPES.map((t) => (
                <option key={t} value={t}>
                  {TYPE_LABELS[t]}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="When" hint="Optional. Defaults to today.">
            <Input type="date" value={date} onChange={(e) => setDate(e.target.value)} />
          </Field>
        </div>
        <Field label="Note" hint="Optional.">
          <Textarea rows={3} value={description} onChange={(e) => setDescription(e.target.value)} />
        </Field>
        {!!tasks.data?.length && (
          <div>
            <p className="mb-2 text-sm font-medium">Task label</p>
            <CheckboxList items={tasks.data} chosen={taskIds} onChange={setTaskIds} />
          </div>
        )}
        {project.members.length > 1 && (
          <div>
            <p className="mb-2 text-sm font-medium">Who else worked on this?</p>
            <CheckboxList items={project.members.filter((m) => m.id !== project.me.id)} chosen={others} onChange={setOthers} />
          </div>
        )}
        <ErrorText error={create.error} />
        <div className="flex gap-3">
          <Button type="submit" disabled={create.isPending}>
            Add to the record
          </Button>
          <Button type="button" variant="secondary" onClick={() => navigate(-1)}>
            Cancel
          </Button>
        </div>
      </form>
    </Panel>
  )
}
