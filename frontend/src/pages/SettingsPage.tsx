import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { api, formatDate, type AuditEntry, type Integration } from '../api'
import { useProject } from '../components/ProjectLayout'
import { Button, ErrorText, Field, Input, Panel, SectionHeading } from '../components/ui'

const AUDIT_TEXT: Record<string, (d: Record<string, unknown>) => string> = {
  'project.created': () => 'Created the project.',
  'project.updated': () => 'Updated project details.',
  'member.joined': () => 'Joined the project.',
  'member.rejoined': () => 'Rejoined the project.',
  'member.removed': (d) => `Removed ${d.name}.`,
  'member.github_login_set': (d) => (d.github_login ? `Set their GitHub account to @${d.github_login}.` : 'Cleared their GitHub account.'),
  'invitation.created': (d) => (d.email ? `Created an invite for ${d.email}.` : 'Created an invite link.'),
  'integration.connected': (d) => `Connected ${d.repo}.`,
  'integration.disconnected': (d) => `Disconnected ${d.repo}.`,
  'integration.backfilled': () => 'Backfilled repository history.',
}

function useRefreshProject() {
  const queryClient = useQueryClient()
  const project = useProject()
  return () => {
    for (const key of [['project', project.id], ['audit', project.id], ['github', project.id], ['unsettled'], ['timeline'], ['projects']]) {
      queryClient.invalidateQueries({ queryKey: key })
    }
  }
}

function Team() {
  const project = useProject()
  const refresh = useRefreshProject()
  const isOwner = project.me.role === 'owner'
  const [login, setLogin] = useState(project.me.github_login ?? '')
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteUrl, setInviteUrl] = useState('')

  const saveLogin = useMutation({
    mutationFn: () =>
      api.patch<{ github_login: string | null }>(`/projects/${project.id}/members/me`, { github_login: login }),
    onSuccess: (data) => {
      setLogin(data.github_login ?? '')
      refresh()
    },
  })
  const invite = useMutation({
    mutationFn: () => api.post<{ url: string }>(`/projects/${project.id}/invitations`, { email: inviteEmail || null }),
    onSuccess: (data) => {
      setInviteUrl(data.url)
      refresh()
    },
  })
  const remove = useMutation({
    mutationFn: (memberId: number) => api.del(`/projects/${project.id}/members/${memberId}`),
    onSuccess: refresh,
  })

  return (
    <Panel>
      <SectionHeading>Team</SectionHeading>
      <ul className="mb-5 divide-y divide-rule">
        {project.members.map((m) => (
          <li key={m.id} className="flex items-center justify-between py-2 text-sm">
            <span>
              <span className="font-medium">{m.name}</span>
              <span className="text-muted">
                {' '}
                · {m.role === 'owner' ? 'Owner' : 'Member'}
                {m.github_login ? ` · @${m.github_login}` : ' · no GitHub account set'}
              </span>
            </span>
            {isOwner && m.id !== project.me.id && (
              <Button
                variant="quiet"
                className="text-muted"
                onClick={() => {
                  if (confirm(`Remove ${m.name} from the project? Evidence that names them stays in the log.`)) remove.mutate(m.id)
                }}
              >
                Remove
              </Button>
            )}
          </li>
        ))}
      </ul>

      <form
        className="flex items-end gap-2"
        onSubmit={(e: FormEvent) => {
          e.preventDefault()
          saveLogin.mutate()
        }}
      >
        <Field label="Your GitHub account">
          <Input
            value={login}
            onChange={(e) => {
              setLogin(e.target.value)
              saveLogin.reset()
            }}
            placeholder="octocat"
            autoCapitalize="off"
            spellCheck={false}
          />
        </Field>
        <Button type="submit" variant="secondary" disabled={saveLogin.isPending}>
          Save
        </Button>
      </form>
      <p className="mt-1 mb-5 text-xs text-muted">
        {saveLogin.isSuccess
          ? login
            ? `Saved. Repository events by @${login} are now matched to you.`
            : 'Cleared. Repository events are no longer matched to you.'
          : 'Your username or profile link. Used to match repository events to you.'}
      </p>
      <ErrorText error={saveLogin.error} />

      {isOwner && (
        <div className="border-t border-rule pt-4">
          <p className="mb-2 text-sm font-medium">Invite a teammate</p>
          <div className="flex flex-wrap items-end gap-2">
            <Input
              type="email"
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              placeholder="Email (optional, limits the link to that person)"
              className="max-w-sm"
            />
            <Button onClick={() => invite.mutate()} disabled={invite.isPending}>
              Create invite link
            </Button>
          </div>
          {inviteUrl && (
            <div className="mt-3 flex items-center gap-2">
              <Input readOnly value={inviteUrl} onFocus={(e) => e.target.select()} />
              <Button variant="secondary" onClick={() => navigator.clipboard.writeText(inviteUrl)}>
                Copy
              </Button>
            </div>
          )}
          <ErrorText error={invite.error} />
        </div>
      )}
    </Panel>
  )
}

function ConnectForm() {
  const project = useProject()
  const refresh = useRefreshProject()
  const [repo, setRepo] = useState('')
  const [token, setToken] = useState('')
  const [includeIssues, setIncludeIssues] = useState(true)
  const [consent, setConsent] = useState(false)
  const connect = useMutation({
    mutationFn: () =>
      api.post<Integration>(`/projects/${project.id}/github`, {
        repo_full_name: repo.trim(),
        access_token: token || null,
        include_issues: includeIssues,
        consent,
      }),
    onSuccess: refresh,
  })

  return (
    <form
      className="space-y-4"
      onSubmit={(e: FormEvent) => {
        e.preventDefault()
        connect.mutate()
      }}
    >
      <div className="rounded-md bg-paper p-4 text-sm leading-relaxed">
        <p className="font-medium">What GroupProof collects from the repository</p>
        <ul className="mt-2 list-disc space-y-1 pl-5">
          <li>Pull requests opened, updated, and merged, with title, description, link, and the GitHub account.</li>
          <li>Reviews, and names in Co-authored-by trailers, so a second person is named automatically.</li>
          <li>Issues opened and closed, if you include them.</li>
          <li>Commit headlines on a pull request, kept as detail on that pull request.</li>
        </ul>
        <p className="mt-2">
          It never reads diffs, hours, or keystrokes, and nothing outside this one repository. A recorded event shows that something happened, not who did the work or how well.
        </p>
      </div>
      <Field
        label="Repository"
        hint="The account or organisation that owns it, a slash, then its name, for example campusbite/web. You can also paste the GitHub link."
      >
        <Input value={repo} onChange={(e) => setRepo(e.target.value)} required placeholder="owner/name or https://github.com/owner/name" />
      </Field>
      <Field
        label="Read-only access token"
        hint="Optional. A fine-grained personal access token limited to this repository, with read-only Contents, Pull requests, Issues, and Metadata. Needed to backfill history and read Co-authored-by trailers on commits. Stored encrypted."
      >
        <Input type="password" value={token} onChange={(e) => setToken(e.target.value)} autoComplete="off" />
      </Field>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={includeIssues} onChange={(e) => setIncludeIssues(e.target.checked)} />
        Include issues
      </label>
      <label className="flex items-start gap-2 text-sm">
        <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-1" />
        The team has agreed to connect this repository and to what is collected.
      </label>
      <ErrorText error={connect.error} />
      <Button type="submit" disabled={!consent || connect.isPending}>
        Connect repository
      </Button>
    </form>
  )
}

function Repository() {
  const project = useProject()
  const refresh = useRefreshProject()
  const isOwner = project.me.role === 'owner'
  const github = useQuery({
    queryKey: ['github', project.id],
    queryFn: () => api.get<Integration | null>(`/projects/${project.id}/github`),
  })
  const backfill = useMutation({
    mutationFn: () => api.post<{ pull_requests: number; issues: number }>(`/projects/${project.id}/github/backfill`),
    onSettled: refresh,
  })
  const retry = useMutation({ mutationFn: () => api.post(`/projects/${project.id}/github/retry-failed`), onSettled: refresh })
  const disconnect = useMutation({ mutationFn: () => api.del(`/projects/${project.id}/github`), onSuccess: refresh })
  const integration = github.data

  return (
    <Panel>
      <SectionHeading>Repository</SectionHeading>
      {!integration && isOwner && <ConnectForm />}
      {!integration && !isOwner && <p className="text-sm text-muted">The project owner has not connected a repository yet.</p>}
      {integration && (
        <div className="space-y-4 text-sm">
          <p>
            <span className="font-medium">{integration.repo_full_name}</span>
            <span className="text-muted"> · connected {formatDate(integration.connected_at)}</span>
          </p>
          {isOwner && integration.webhook_secret && (
            <div className="space-y-2 rounded-md bg-paper p-4">
              <p className="font-medium">Add a webhook on GitHub</p>
              <p className="text-muted">
                In the repository, open Settings, then Webhooks, then Add webhook. Choose content type application/json and select the events Pull requests, Pull request reviews, and Issues.
              </p>
              <Field label="Payload URL">
                <Input readOnly value={integration.webhook_url} onFocus={(e) => e.target.select()} />
              </Field>
              <Field label="Secret">
                <Input readOnly value={integration.webhook_secret} onFocus={(e) => e.target.select()} />
              </Field>
            </div>
          )}
          <div className="flex flex-wrap items-center gap-3">
            <Button
              variant="secondary"
              onClick={() => backfill.mutate()}
              disabled={!integration.has_token || backfill.isPending}
              title={integration.has_token ? undefined : 'Needs an access token'}
            >
              {backfill.isPending ? 'Backfilling…' : 'Backfill history'}
            </Button>
            {integration.failed_deliveries > 0 && (
              <Button variant="secondary" onClick={() => retry.mutate()}>
                Retry failed deliveries
              </Button>
            )}
            {isOwner && (
              <Button
                variant="danger"
                onClick={() => {
                  if (confirm('Disconnect the repository? Evidence already recorded stays.')) disconnect.mutate()
                }}
              >
                Disconnect
              </Button>
            )}
          </div>
          {backfill.data && <p className="text-muted">Backfill finished. Existing records were updated, not duplicated.</p>}
          {integration.last_backfill_at && (
            <p className="text-muted">Last backfill {formatDate(integration.last_backfill_at, true)}.</p>
          )}
          {integration.last_backfill_error && <p className="text-danger">{integration.last_backfill_error}</p>}
          <ErrorText error={backfill.error ?? disconnect.error} />
        </div>
      )}
    </Panel>
  )
}

function AuditTrail() {
  const project = useProject()
  const audit = useQuery({
    queryKey: ['audit', project.id],
    queryFn: () => api.get<AuditEntry[]>(`/projects/${project.id}/audit`),
  })
  return (
    <Panel>
      <SectionHeading>Membership and permission changes</SectionHeading>
      <ol className="space-y-2 text-sm">
        {audit.data?.map((a) => (
          <li key={a.id}>
            <span>
              {a.actor ? `${a.actor}: ` : ''}
              {AUDIT_TEXT[a.action]?.(a.detail) ?? a.action}
            </span>
            <span className="block text-xs text-muted">{formatDate(a.created_at, true)}</span>
          </li>
        ))}
      </ol>
    </Panel>
  )
}

function DangerZone() {
  const project = useProject()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const del = useMutation({
    mutationFn: () => api.del(`/projects/${project.id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      navigate('/')
    },
  })
  if (project.me.role !== 'owner') return null
  return (
    <Panel>
      <SectionHeading>Delete the project</SectionHeading>
      <p className="mb-3 text-sm text-muted">
        Deletes all evidence, the statement, exports, and the repository connection. This cannot be undone.
      </p>
      <Button
        variant="danger"
        onClick={() => {
          if (prompt(`Type the project name to delete it: ${project.name}`) === project.name) del.mutate()
        }}
      >
        Delete project
      </Button>
      <ErrorText error={del.error} />
    </Panel>
  )
}

export default function SettingsPage() {
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <div className="space-y-6">
        <Team />
        <AuditTrail />
      </div>
      <div className="space-y-6">
        <Repository />
        <DangerZone />
      </div>
    </div>
  )
}
