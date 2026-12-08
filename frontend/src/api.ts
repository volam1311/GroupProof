export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    credentials: 'include',
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!response.ok) {
    let message = `Request failed (${response.status})`
    try {
      const data = await response.json()
      if (typeof data.detail === 'string') message = data.detail
      else if (Array.isArray(data.detail)) message = data.detail.map((d: { msg: string }) => d.msg).join(' ')
    } catch {
      /* keep the generic message */
    }
    throw new ApiError(response.status, message)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const api = {
  get: <T>(path: string) => request<T>('GET', path),
  post: <T>(path: string, body: unknown = {}) => request<T>('POST', path, body),
  put: <T>(path: string, body: unknown) => request<T>('PUT', path, body),
  patch: <T>(path: string, body: unknown) => request<T>('PATCH', path, body),
  del: <T>(path: string) => request<T>('DELETE', path),
}

export type User = { id: number; email: string; name: string }

export type Member = {
  id: number
  user_id: number
  name: string
  email: string
  role: 'owner' | 'member'
  github_login: string | null
  joined_at: string
}

export type Integration = {
  id: number
  repo_full_name: string
  include_issues: boolean
  has_token: boolean
  webhook_url: string
  connected_at: string
  last_backfill_at: string | null
  last_backfill_error: string | null
  failed_deliveries: number
  webhook_secret?: string
}

export type Project = {
  id: number
  name: string
  description: string
  course: string | null
  starts_at: string | null
  deadline: string
  me: Member
  members: Member[]
  integration: Integration | null
}

export type ProjectSummary = {
  id: number
  name: string
  course: string | null
  deadline: string
  role: string
  unsettled: number
}

export type Task = { id: number; name: string; group: string | null; expects: 'any' | 'document' | 'code' }

export type PersonRef = { member_id: number; name: string }

export type Evidence = {
  id: number
  source: 'github' | 'manual'
  evidence_type: string
  source_id: string
  source_url: string | null
  title: string
  description: string
  occurred_at: string
  ingested_at: string
  actor_login: string | null
  actor: PersonRef | null
  recorded_line: string | null
  also_named_line: string
  named: PersonRef[]
  contributors: { member_id: number; name: string; basis: string; added_by: string | null; added_at: string }[]
  who_else_state: 'not_applicable' | 'open' | 'answered' | 'skipped'
  labels: string[]
  task_links: { task_id: number; task_name: string; status: 'suggested' | 'team_confirmed'; origin: string }[]
  disputes: {
    id: number
    raised_by: string
    reason: string
    status: 'open' | 'resolved'
    resolution: string | null
    resolved_by: string | null
    created_at: string
    resolved_at: string | null
  }[]
  commits: { sha: string; headline: string; author_login: string | null; url: string | null }[]
  draft: boolean
}

export type HistoryEntry = { action: string; actor: string | null; detail: Record<string, unknown>; created_at: string }

export type UnsettledItem = { kind: string; text: string; evidence_id: number | null; task_id: number | null }

export type Section = {
  member_id: number
  name: string
  body: string
  checked_at: string | null
  is_me: boolean
  items: Evidence[]
}

export type Statement = {
  id: number
  project_name: string
  course: string | null
  period_start: string | null
  period_end: string | null
  sections: Section[]
  unsettled: UnsettledItem[]
}

export type Snapshot = {
  id: number
  created_at: string
  exported_by: string
  checked: { member_id: number; name: string; checked_at: string | null }[]
  markdown?: string
}

export type AuditEntry = {
  id: number
  action: string
  target_type: string
  target_id: number | null
  actor: string | null
  detail: Record<string, unknown>
  created_at: string
}

export const TYPE_LABELS: Record<string, string> = {
  pull_request_merged: 'Pull request merged',
  pull_request_opened: 'Pull request opened',
  pull_request_closed: 'Pull request closed without merge',
  issue_opened: 'Issue opened',
  issue_closed: 'Issue closed',
  document: 'Document',
  spreadsheet: 'Spreadsheet',
  research_notes: 'Research notes',
  meeting_notes: 'Meeting notes',
  test_results: 'Test results',
  design: 'Design',
  presentation: 'Presentation',
  other: 'Other link',
}

export const MANUAL_TYPES = [
  'document',
  'spreadsheet',
  'research_notes',
  'meeting_notes',
  'test_results',
  'design',
  'presentation',
  'other',
] as const

export function formatDate(value: string | null | undefined, withTime = false): string {
  if (!value) return 'Not set'
  const date = new Date(value)
  return date.toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    ...(withTime ? { hour: 'numeric', minute: '2-digit' } : {}),
  })
}
