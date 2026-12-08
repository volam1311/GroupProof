import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api, type Evidence, type UnsettledItem } from '../api'
import EvidenceRow from '../components/EvidenceRow'
import { useProject } from '../components/ProjectLayout'
import { ErrorText, Loading, Panel, SectionHeading } from '../components/ui'

const KIND_HEADINGS: Record<string, string> = {
  who_else: 'Who else should be on this?',
  dispute: 'Corrections still open',
  suggested: 'Suggestions waiting for a person',
  no_task: 'Pull requests without a task label',
  task_missing: 'Task labels still missing a link',
  task_only_commits: 'Task labels with only commits',
  unmatched_account: 'GitHub accounts not matched to a member',
}

function itemLink(projectId: number, item: UnsettledItem): string {
  if (item.kind === 'unmatched_account') return `/projects/${projectId}/settings`
  if (item.evidence_id) return `/projects/${projectId}/evidence/${item.evidence_id}`
  return `/projects/${projectId}/tasks#task-${item.task_id}`
}

export default function SettlePage() {
  const project = useProject()
  const unsettled = useQuery({
    queryKey: ['unsettled', project.id],
    queryFn: () => api.get<UnsettledItem[]>(`/projects/${project.id}/unsettled`),
  })
  const latest = useQuery({
    queryKey: ['timeline', project.id, 'latest'],
    queryFn: () => api.get<Evidence[]>(`/projects/${project.id}/timeline?limit=5`),
  })

  const groups = new Map<string, UnsettledItem[]>()
  for (const item of unsettled.data ?? []) {
    groups.set(item.kind, [...(groups.get(item.kind) ?? []), item])
  }

  return (
    <div className="grid gap-8 lg:grid-cols-[1fr_18rem]">
      <div className="space-y-8">
        <div>
          <SectionHeading>Still to settle</SectionHeading>
          {unsettled.isLoading && <Loading />}
          <ErrorText error={unsettled.error} />
          {unsettled.data?.length === 0 && (
            <Panel>
              <p>Nothing is waiting. The statement is ready for each person to check their section.</p>
            </Panel>
          )}
          <div className="space-y-5">
            {[...groups.entries()].map(([kind, items]) => (
              <div key={kind}>
                <h3 className="mb-2 text-sm font-medium text-muted">{KIND_HEADINGS[kind] ?? kind}</h3>
                <ul className="divide-y divide-rule rounded-lg border border-rule bg-white">
                  {items.map((item, index) => (
                    <li key={`${kind}-${index}`}>
                      <Link to={itemLink(project.id, item)} className="block px-5 py-3 text-sm no-underline hover:bg-paper">
                        {item.text}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>

        <div>
          <div className="mb-3 flex items-baseline justify-between">
            <SectionHeading>Latest evidence</SectionHeading>
            <Link to="timeline" className="text-sm text-accent">
              Full timeline
            </Link>
          </div>
          {latest.isLoading && <Loading />}
          {latest.data?.length === 0 && (
            <p className="text-sm text-muted">No evidence yet. Connect the repository or add a link GitHub cannot see.</p>
          )}
          {!!latest.data?.length && (
            <ul className="divide-y divide-rule rounded-lg border border-rule bg-white">
              {latest.data.map((e) => (
                <EvidenceRow key={e.id} evidence={e} projectId={project.id} />
              ))}
            </ul>
          )}
        </div>
      </div>

      <aside className="space-y-4">
        <Panel>
          <h3 className="mb-2 text-sm font-medium">Repository</h3>
          {project.integration ? (
            <>
              <p className="text-sm">{project.integration.repo_full_name}</p>
              {project.integration.failed_deliveries > 0 && (
                <p className="mt-1 text-sm text-warn">Some GitHub deliveries failed. Retry them in Team and repository.</p>
              )}
            </>
          ) : (
            <p className="text-sm text-muted">
              Not connected yet.{' '}
              <Link to="settings" className="text-accent">
                Connect a repository
              </Link>
            </p>
          )}
        </Panel>
        <Panel>
          <h3 className="mb-2 text-sm font-medium">Work GitHub cannot see</h3>
          <p className="mb-3 text-sm text-muted">Test plans, research, meeting notes, designs, and writing.</p>
          <Link to="evidence/new" className="text-sm font-medium text-accent">
            Add a link
          </Link>
        </Panel>
        <Panel>
          <h3 className="mb-2 text-sm font-medium">Statement</h3>
          <p className="mb-3 text-sm text-muted">Each person reads and checks their own section before export.</p>
          <Link to="statement" className="text-sm font-medium text-accent">
            Open the statement
          </Link>
        </Panel>
      </aside>
    </div>
  )
}
