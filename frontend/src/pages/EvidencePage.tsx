import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { TYPE_LABELS, api, formatDate, type Evidence, type HistoryEntry, type Task } from '../api'
import { useProject } from '../components/ProjectLayout'
import { Button, ErrorText, EvidenceLabel, Loading, Panel, SectionHeading, Select, Textarea } from '../components/ui'

const BASIS_TEXT: Record<string, string> = {
  actor: 'GitHub recorded this account',
  reviewer: 'Reviewed on GitHub',
  co_author: 'Co-authored-by on GitHub',
  team_added: 'Named by the team',
  submitter: 'Submitted this link',
}

const HISTORY_TEXT: Record<string, (d: Record<string, unknown>) => string> = {
  'evidence.recorded': (d) => `GitHub event received${d.actor_login ? `, recorded as @${d.actor_login}` : ''}.`,
  'evidence.submitted': () => 'Link submitted.',
  'evidence.who_else_answered': (d) =>
    Array.isArray(d.added) && d.added.length ? `Answered “who else”: added ${d.added.join(', ')}.` : 'Answered “who else”.',
  'evidence.who_else_skipped': () => 'Skipped “who else”.',
  'evidence.contributor_added': (d) => `Added ${d.name}.`,
  'evidence.contributor_removed': (d) => `Removed ${d.name} from the names the team added.`,
  'evidence.task_linked': (d) => `Linked to “${d.task}”.`,
  'evidence.task_confirmed': (d) => `Confirmed the suggested label “${d.task}”.`,
  'evidence.task_unlinked': (d) => `Removed the label “${d.task}”.`,
  'evidence.dispute_opened': (d) => `Opened a correction: ${d.reason}`,
  'evidence.dispute_resolved': (d) => `Resolved a correction: ${d.resolution}`,
}

function WhoElse({ evidence, run }: { evidence: Evidence; run: (path: string, body?: unknown) => void }) {
  const project = useProject()
  const named = new Set(evidence.named.map((p) => p.member_id))
  const candidates = project.members.filter((m) => !named.has(m.id))
  const [chosen, setChosen] = useState<number[]>([])

  if (evidence.who_else_state !== 'open') return null
  return (
    <div className="mt-4 rounded-md border border-warn/30 bg-warn-soft p-4">
      <p className="font-medium">Who else should be on this?</p>
      <p className="mt-1 text-sm text-muted">
        Adding someone keeps the GitHub line as it is. It is the normal step, not a complaint against anyone.
      </p>
      {candidates.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-x-5 gap-y-2">
          {candidates.map((m) => (
            <label key={m.id} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={chosen.includes(m.id)}
                onChange={(e) => setChosen(e.target.checked ? [...chosen, m.id] : chosen.filter((id) => id !== m.id))}
              />
              {m.name}
            </label>
          ))}
        </div>
      )}
      <div className="mt-3 flex gap-3">
        <Button disabled={!chosen.length} onClick={() => run('who-else', { member_ids: chosen })}>
          Add {chosen.length > 1 ? 'them' : 'this person'}
        </Button>
        <Button variant="secondary" onClick={() => run('who-else', { skip: true })}>
          Skip, no one else
        </Button>
      </div>
    </div>
  )
}

export default function EvidencePage() {
  const project = useProject()
  const evidenceId = Number(useParams().evidenceId)
  const base = `/projects/${project.id}/evidence/${evidenceId}`
  const queryClient = useQueryClient()
  const evidence = useQuery({ queryKey: ['evidence', evidenceId], queryFn: () => api.get<Evidence>(base) })
  const history = useQuery({ queryKey: ['history', evidenceId], queryFn: () => api.get<HistoryEntry[]>(`${base}/history`) })
  const tasks = useQuery({ queryKey: ['tasks', project.id], queryFn: () => api.get<Task[]>(`/projects/${project.id}/tasks`) })
  const [addPerson, setAddPerson] = useState('')
  const [addTask, setAddTask] = useState('')
  const [reason, setReason] = useState('')
  const [resolution, setResolution] = useState<Record<number, string>>({})

  const action = useMutation({
    mutationFn: ({ method, path, body }: { method: 'post' | 'del'; path: string; body?: unknown }) =>
      method === 'del' ? api.del<Evidence>(`${base}/${path}`) : api.post<Evidence>(`${base}/${path}`, body ?? {}),
    onSuccess: (data) => {
      queryClient.setQueryData(['evidence', evidenceId], data)
      for (const key of ['history', 'unsettled', 'timeline', 'statement', 'projects', 'tasks-evidence']) {
        queryClient.invalidateQueries({ queryKey: [key] })
      }
    },
  })
  const run = (path: string, body?: unknown) => action.mutate({ method: 'post', path, body })
  const remove = (path: string) => action.mutate({ method: 'del', path })

  if (evidence.isLoading) return <Loading />
  if (evidence.error || !evidence.data) return <ErrorText error={evidence.error} />
  const e = evidence.data
  const named = new Set(e.named.map((p) => p.member_id))
  const linkedTasks = new Set(e.task_links.map((l) => l.task_id))

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_20rem]">
      <div className="space-y-6">
        <Panel>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-sm text-muted">
                {TYPE_LABELS[e.evidence_type] ?? e.evidence_type}
                {e.draft ? ' (draft)' : ''} · {formatDate(e.occurred_at, true)}
              </p>
              <h2 className="mt-1 font-serif text-2xl">{e.title}</h2>
            </div>
            {e.source_url && (
              <a href={e.source_url} target="_blank" rel="noreferrer" className="text-sm font-medium text-accent">
                Open original
              </a>
            )}
          </div>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {e.labels.map((l) => (
              <EvidenceLabel key={l} label={l} />
            ))}
          </div>
          <div className="mt-5 space-y-1 border-t border-rule pt-4">
            {e.recorded_line && <p className="font-medium">{e.recorded_line}</p>}
            <p>{e.also_named_line}</p>
          </div>
          {e.draft && (
            <p className="mt-3 text-sm text-muted">
              This is a draft pull request. It shows the work is under way, not that it is finished.
            </p>
          )}
          <WhoElse evidence={e} run={run} />
          <ErrorText error={action.error} />
        </Panel>

        <Panel>
          <SectionHeading>People named</SectionHeading>
          <ul className="divide-y divide-rule">
            {e.contributors.map((c) => (
              <li key={`${c.member_id}-${c.basis}`} className="flex items-center justify-between py-2 text-sm">
                <span>
                  <span className="font-medium">{c.name}</span>{' '}
                  <span className="text-muted">
                    · {BASIS_TEXT[c.basis] ?? c.basis}
                    {c.added_by && c.basis === 'team_added' ? ` by ${c.added_by}` : ''}
                  </span>
                </span>
                {c.basis === 'team_added' && (
                  <Button variant="quiet" onClick={() => remove(`contributors/${c.member_id}`)}>
                    Remove
                  </Button>
                )}
              </li>
            ))}
          </ul>
          {project.members.some((m) => !named.has(m.id)) && (
            <div className="mt-3 flex gap-2">
              <Select value={addPerson} onChange={(ev) => setAddPerson(ev.target.value)} className="max-w-xs">
                <option value="">Add another person…</option>
                {project.members
                  .filter((m) => !named.has(m.id))
                  .map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
              </Select>
              <Button
                variant="secondary"
                disabled={!addPerson}
                onClick={() => {
                  run('contributors', { member_id: Number(addPerson) })
                  setAddPerson('')
                }}
              >
                Add
              </Button>
            </div>
          )}
        </Panel>

        <Panel>
          <SectionHeading>Task label</SectionHeading>
          {e.task_links.length === 0 && <p className="mb-3 text-sm text-muted">No task label. That is fine if none fits.</p>}
          <ul className="mb-3 space-y-2">
            {e.task_links.map((l) => (
              <li key={l.task_id} className="flex items-center justify-between text-sm">
                <span>
                  {l.task_name}{' '}
                  {l.status === 'suggested' && (
                    <span className="text-warn">· suggested because the text cites it</span>
                  )}
                </span>
                <span className="flex gap-4">
                  {l.status === 'suggested' && (
                    <Button variant="quiet" onClick={() => run(`tasks/${l.task_id}/confirm`)}>
                      Confirm
                    </Button>
                  )}
                  <Button variant="quiet" onClick={() => remove(`tasks/${l.task_id}`)}>
                    {l.status === 'suggested' ? 'Reject' : 'Remove'}
                  </Button>
                </span>
              </li>
            ))}
          </ul>
          {tasks.data && tasks.data.some((t) => !linkedTasks.has(t.id)) && (
            <div className="flex gap-2">
              <Select value={addTask} onChange={(ev) => setAddTask(ev.target.value)} className="max-w-xs">
                <option value="">Link a task label…</option>
                {tasks.data
                  .filter((t) => !linkedTasks.has(t.id))
                  .map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
              </Select>
              <Button
                variant="secondary"
                disabled={!addTask}
                onClick={() => {
                  run('tasks', { task_id: Number(addTask) })
                  setAddTask('')
                }}
              >
                Link
              </Button>
            </div>
          )}
        </Panel>

        {(e.description || e.commits.length > 0) && (
          <Panel>
            {e.description && (
              <>
                <SectionHeading>Description</SectionHeading>
                <p className="whitespace-pre-wrap text-sm leading-relaxed">{e.description}</p>
              </>
            )}
            {e.commits.length > 0 && (
              <details className="mt-4">
                <summary className="cursor-pointer text-sm text-muted">Commits on this branch</summary>
                <ul className="mt-2 space-y-1 font-mono text-xs">
                  {e.commits.map((c) => (
                    <li key={c.sha}>
                      {c.url ? (
                        <a href={c.url} target="_blank" rel="noreferrer" className="text-accent">
                          {c.sha.slice(0, 7)}
                        </a>
                      ) : (
                        c.sha.slice(0, 7)
                      )}{' '}
                      {c.headline}
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </Panel>
        )}
      </div>

      <div className="space-y-6">
        <Panel>
          <SectionHeading>Corrections</SectionHeading>
          <p className="mb-3 text-sm text-muted">
            For something wrong beyond a missing name: a wrong label, a link that is not this work. The original event stays.
          </p>
          <ul className="mb-3 space-y-3">
            {e.disputes.map((d) => (
              <li key={d.id} className="rounded-md border border-rule p-3 text-sm">
                <p>
                  <span className="font-medium">{d.raised_by}:</span> {d.reason}
                </p>
                {d.status === 'resolved' ? (
                  <p className="mt-1 text-muted">
                    Resolved by {d.resolved_by}: {d.resolution}
                  </p>
                ) : (
                  <div className="mt-2 space-y-2">
                    <Textarea
                      rows={2}
                      placeholder="What changed?"
                      value={resolution[d.id] ?? ''}
                      onChange={(ev) => setResolution({ ...resolution, [d.id]: ev.target.value })}
                    />
                    <Button
                      variant="secondary"
                      disabled={!resolution[d.id]?.trim()}
                      onClick={() => run(`disputes/${d.id}/resolve`, { resolution: resolution[d.id] })}
                    >
                      Mark resolved
                    </Button>
                  </div>
                )}
              </li>
            ))}
          </ul>
          <Textarea rows={2} placeholder="What is wrong with this record?" value={reason} onChange={(ev) => setReason(ev.target.value)} />
          <Button
            variant="secondary"
            className="mt-2"
            disabled={!reason.trim()}
            onClick={() => {
              run('disputes', { reason })
              setReason('')
            }}
          >
            Open a correction
          </Button>
        </Panel>

        <Panel>
          <SectionHeading>History</SectionHeading>
          <ol className="space-y-2 text-sm">
            {history.data?.map((h, i) => (
              <li key={i}>
                <p>{HISTORY_TEXT[h.action]?.(h.detail) ?? h.action}</p>
                <p className="text-xs text-muted">
                  {h.actor ? `${h.actor} · ` : ''}
                  {formatDate(h.created_at, true)}
                </p>
              </li>
            ))}
          </ol>
        </Panel>
      </div>
    </div>
  )
}
