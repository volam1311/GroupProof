import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { TYPE_LABELS, api, formatDate, type Section, type Snapshot, type Statement } from '../api'
import { useProject } from '../components/ProjectLayout'
import { Button, ErrorText, EvidenceLabel, Input, Loading, Panel, SectionHeading, Textarea } from '../components/ui'

function toDateInput(value: string | null): string {
  if (!value) return ''
  const d = new Date(value)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

function MySection({ section, projectId }: { section: Section; projectId: number }) {
  const queryClient = useQueryClient()
  const [body, setBody] = useState(section.body)
  useEffect(() => setBody(section.body), [section.body])
  const update = useMutation({
    mutationFn: (action: 'save' | 'check' | 'uncheck') => {
      const base = `/projects/${projectId}/statement/sections/me`
      if (action === 'save') return api.put<Statement>(base, { body })
      if (action === 'check') return api.post<Statement>(`${base}/check`)
      return api.del<Statement>(`${base}/check`)
    },
    onSuccess: (data) => queryClient.setQueryData(['statement', projectId], data),
  })
  const dirty = body !== section.body

  return (
    <div className="mt-3 space-y-3">
      <Textarea
        rows={5}
        value={body}
        onChange={(e) => setBody(e.target.value)}
        placeholder="In your own words, what you did. Keep it as short as it needs to be."
      />
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="secondary" disabled={!dirty || update.isPending} onClick={() => update.mutate('save')}>
          Save paragraph
        </Button>
        {section.checked_at ? (
          <Button variant="quiet" onClick={() => update.mutate('uncheck')}>
            Undo my check
          </Button>
        ) : (
          <Button disabled={dirty || update.isPending} onClick={() => update.mutate('check')}>
            I have checked my section
          </Button>
        )}
        {dirty && <span className="text-xs text-muted">Save first. Changing the words clears an earlier check.</span>}
        <ErrorText error={update.error} />
      </div>
    </div>
  )
}

function SectionBlock({ section, projectId }: { section: Section; projectId: number }) {
  return (
    <article className="border-t border-rule pt-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-serif text-xl">{section.name}</h3>
        <span className={`text-sm ${section.checked_at ? 'text-accent' : 'text-muted'}`}>
          {section.checked_at ? `Checked on ${formatDate(section.checked_at)}` : 'Not checked yet'}
        </span>
      </div>
      {section.is_me ? (
        <MySection section={section} projectId={projectId} />
      ) : section.body.trim() ? (
        <p className="mt-3 whitespace-pre-wrap leading-relaxed">{section.body}</p>
      ) : (
        <p className="mt-3 text-sm text-muted">No paragraph written yet.</p>
      )}
      <ul className="mt-4 space-y-3">
        {section.items.map((e) => (
          <li key={e.id} className="text-sm">
            <div className="flex flex-wrap items-baseline gap-x-2">
              <Link to={`/projects/${projectId}/evidence/${e.id}`} className="font-medium hover:text-accent">
                {e.title}
              </Link>
              <span className="text-muted">
                {TYPE_LABELS[e.evidence_type] ?? e.evidence_type} · {formatDate(e.occurred_at)}
              </span>
              {e.labels.map((l) => (
                <EvidenceLabel key={l} label={l} />
              ))}
            </div>
            {e.recorded_line && <p className="text-muted">{e.recorded_line}</p>}
            <p className="text-muted">{e.also_named_line}</p>
          </li>
        ))}
      </ul>
      {section.items.length === 0 && section.is_me && (
        <p className="mt-3 text-sm text-muted">
          Nothing names you yet. If a pull request or document is yours, add yourself on it or{' '}
          <Link to={`/projects/${projectId}/evidence/new`} className="text-accent">
            add a link
          </Link>
          .
        </p>
      )}
    </article>
  )
}

function Snapshots({ projectId }: { projectId: number }) {
  const queryClient = useQueryClient()
  const [preview, setPreview] = useState<Snapshot | null>(null)
  const snapshots = useQuery({
    queryKey: ['snapshots', projectId],
    queryFn: () => api.get<Snapshot[]>(`/projects/${projectId}/statement/snapshots`),
  })
  const exportNow = useMutation({
    mutationFn: () =>
      api.post<Snapshot>(`/projects/${projectId}/statement/export`, {
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      }),
    onSuccess: (snap) => {
      setPreview(snap)
      queryClient.invalidateQueries({ queryKey: ['snapshots', projectId] })
    },
  })
  const open = useMutation({
    mutationFn: (id: number) => api.get<Snapshot>(`/projects/${projectId}/statement/snapshots/${id}`),
    onSuccess: setPreview,
  })

  return (
    <Panel>
      <SectionHeading>Export</SectionHeading>
      <p className="mb-3 text-sm text-muted">
        Exports Markdown and keeps a copy that records who had checked their section at the time.
      </p>
      <Button onClick={() => exportNow.mutate()} disabled={exportNow.isPending}>
        Export Markdown
      </Button>
      <ErrorText error={exportNow.error} />
      {!!snapshots.data?.length && (
        <ul className="mt-4 space-y-2 text-sm">
          {snapshots.data.map((s) => (
            <li key={s.id} className="flex items-baseline justify-between gap-2">
              <button className="text-left hover:text-accent" onClick={() => open.mutate(s.id)}>
                {formatDate(s.created_at, true)}
                <span className="block text-xs text-muted">by {s.exported_by}</span>
              </button>
              <a
                className="text-xs text-accent"
                href={`/api/projects/${projectId}/statement/snapshots/${s.id}/download`}
              >
                Download
              </a>
            </li>
          ))}
        </ul>
      )}
      {preview?.markdown && (
        <div className="fixed inset-0 z-10 flex items-center justify-center bg-ink/30 p-6" onClick={() => setPreview(null)}>
          <div className="max-h-full w-full max-w-3xl overflow-auto rounded-lg bg-white p-6" onClick={(e) => e.stopPropagation()}>
            <div className="mb-4 flex items-center justify-between">
              <h3 className="font-serif text-lg">Export from {formatDate(preview.created_at, true)}</h3>
              <div className="flex gap-4">
                <a className="text-sm text-accent" href={`/api/projects/${projectId}/statement/snapshots/${preview.id}/download`}>
                  Download .md
                </a>
                <button className="text-sm text-muted hover:text-ink" onClick={() => setPreview(null)}>
                  Close
                </button>
              </div>
            </div>
            <pre className="whitespace-pre-wrap font-mono text-xs leading-relaxed">{preview.markdown}</pre>
          </div>
        </div>
      )}
    </Panel>
  )
}

export default function StatementPage() {
  const project = useProject()
  const queryClient = useQueryClient()
  const statement = useQuery({
    queryKey: ['statement', project.id],
    queryFn: () => api.get<Statement>(`/projects/${project.id}/statement`),
  })
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  useEffect(() => {
    if (statement.data) {
      setStart(toDateInput(statement.data.period_start))
      setEnd(toDateInput(statement.data.period_end))
    }
  }, [statement.data])
  const period = useMutation({
    mutationFn: () =>
      api.patch<Statement>(`/projects/${project.id}/statement/period`, {
        period_start: start ? new Date(`${start}T00:00:00`).toISOString() : null,
        period_end: end ? new Date(`${end}T23:59:59`).toISOString() : null,
      }),
    onSuccess: (data) => queryClient.setQueryData(['statement', project.id], data),
  })

  if (statement.isLoading) return <Loading />
  if (statement.error || !statement.data) return <ErrorText error={statement.error} />
  const s = statement.data

  return (
    <div className="grid gap-8 lg:grid-cols-[1fr_18rem]">
      <div>
        <div className="mb-6">
          <h2 className="font-serif text-2xl">Contribution statement</h2>
          <p className="mt-1 text-sm text-muted">
            One section per person, in name order. Shared work is listed under everyone named on it. You can edit and check only your own section.
          </p>
        </div>
        <div className="space-y-8">
          {s.sections.map((section) => (
            <SectionBlock key={section.member_id} section={section} projectId={project.id} />
          ))}
        </div>
      </div>

      <aside className="space-y-4">
        <Panel>
          <SectionHeading>Period</SectionHeading>
          <div className="space-y-2">
            <Input type="date" value={start} onChange={(e) => setStart(e.target.value)} aria-label="Period start" />
            <Input type="date" value={end} onChange={(e) => setEnd(e.target.value)} aria-label="Period end" />
          </div>
          <Button variant="secondary" className="mt-3" onClick={() => period.mutate()} disabled={period.isPending}>
            Set period
          </Button>
          <ErrorText error={period.error} />
        </Panel>
        <Panel>
          <SectionHeading>Gaps before export</SectionHeading>
          {s.unsettled.length === 0 ? (
            <p className="text-sm text-muted">Nothing is unsettled.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {s.unsettled.map((item, i) => (
                <li key={i}>
                  <Link
                    to={
                      item.evidence_id
                        ? `/projects/${project.id}/evidence/${item.evidence_id}`
                        : `/projects/${project.id}/tasks#task-${item.task_id}`
                    }
                    className="hover:text-accent"
                  >
                    {item.text}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Panel>
        <Snapshots projectId={project.id} />
      </aside>
    </div>
  )
}
