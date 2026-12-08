import { Link } from 'react-router-dom'
import { TYPE_LABELS, formatDate, type Evidence } from '../api'
import { EvidenceLabel } from './ui'

export default function EvidenceRow({ evidence, projectId }: { evidence: Evidence; projectId: number }) {
  return (
    <li className="px-5 py-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <Link to={`/projects/${projectId}/evidence/${evidence.id}`} className="font-medium hover:text-accent">
          {evidence.title}
        </Link>
        <span className="text-xs text-muted">
          {TYPE_LABELS[evidence.evidence_type] ?? evidence.evidence_type}
          {evidence.draft ? ' (draft)' : ''} · {formatDate(evidence.occurred_at)}
        </span>
      </div>
      {evidence.recorded_line && <p className="mt-1 text-sm">{evidence.recorded_line}</p>}
      <p className="text-sm text-muted">{evidence.also_named_line}</p>
      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        {evidence.labels.map((label) => (
          <EvidenceLabel key={label} label={label} />
        ))}
        {evidence.task_links.map((link) => (
          <span key={link.task_id} className="rounded border border-rule px-1.5 py-0.5 text-xs">
            {link.task_name}
            {link.status === 'suggested' ? ' (suggested)' : ''}
          </span>
        ))}
        {evidence.source_url && (
          <a href={evidence.source_url} target="_blank" rel="noreferrer" className="ml-auto text-xs text-accent hover:underline">
            Open original
          </a>
        )}
      </div>
    </li>
  )
}
