import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { TYPE_LABELS, api, type Evidence, type Task } from '../api'
import EvidenceRow from '../components/EvidenceRow'
import { useProject } from '../components/ProjectLayout'
import { ErrorText, Field, Input, Loading, Select } from '../components/ui'

const FILTERS = ['member_id', 'source', 'evidence_type', 'task_id', 'date_from', 'date_to'] as const

export default function TimelinePage() {
  const project = useProject()
  const [params, setParams] = useSearchParams()
  const tasks = useQuery({ queryKey: ['tasks', project.id], queryFn: () => api.get<Task[]>(`/projects/${project.id}/tasks`) })

  const query = new URLSearchParams()
  for (const key of FILTERS) {
    const value = params.get(key)
    if (!value) continue
    if (key === 'date_from') query.set(key, new Date(`${value}T00:00:00`).toISOString())
    else if (key === 'date_to') query.set(key, new Date(`${value}T23:59:59`).toISOString())
    else query.set(key, value)
  }
  const evidence = useQuery({
    queryKey: ['timeline', project.id, query.toString()],
    queryFn: () => api.get<Evidence[]>(`/projects/${project.id}/timeline?${query}`),
  })

  function setFilter(key: (typeof FILTERS)[number], value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next, { replace: true })
  }

  return (
    <div>
      <p className="mb-4 max-w-2xl text-sm text-muted">
        The same evidence in time order. Filters help you find an event. Commits stay inside their pull request, not as separate rows.
      </p>
      <div className="mb-6 grid gap-3 rounded-lg border border-rule bg-white p-4 sm:grid-cols-3 lg:grid-cols-6">
        <Field label="Person">
          <Select value={params.get('member_id') ?? ''} onChange={(e) => setFilter('member_id', e.target.value)}>
            <option value="">Anyone</option>
            {project.members.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Source">
          <Select value={params.get('source') ?? ''} onChange={(e) => setFilter('source', e.target.value)}>
            <option value="">Any</option>
            <option value="github">GitHub</option>
            <option value="manual">Manually submitted</option>
          </Select>
        </Field>
        <Field label="Type">
          <Select value={params.get('evidence_type') ?? ''} onChange={(e) => setFilter('evidence_type', e.target.value)}>
            <option value="">Any</option>
            {Object.entries(TYPE_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Task label">
          <Select value={params.get('task_id') ?? ''} onChange={(e) => setFilter('task_id', e.target.value)}>
            <option value="">Any</option>
            {tasks.data?.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="From">
          <Input type="date" value={params.get('date_from') ?? ''} onChange={(e) => setFilter('date_from', e.target.value)} />
        </Field>
        <Field label="To">
          <Input type="date" value={params.get('date_to') ?? ''} onChange={(e) => setFilter('date_to', e.target.value)} />
        </Field>
      </div>
      {evidence.isLoading && <Loading />}
      <ErrorText error={evidence.error} />
      {evidence.data?.length === 0 && <p className="text-sm text-muted">No evidence matches these filters.</p>}
      {!!evidence.data?.length && (
        <ul className="divide-y divide-rule rounded-lg border border-rule bg-white">
          {evidence.data.map((e) => (
            <EvidenceRow key={e.id} evidence={e} projectId={project.id} />
          ))}
        </ul>
      )}
    </div>
  )
}
