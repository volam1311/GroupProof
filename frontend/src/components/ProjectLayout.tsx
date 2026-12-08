import { useQuery } from '@tanstack/react-query'
import { NavLink, Outlet, useOutletContext, useParams } from 'react-router-dom'
import { api, formatDate, type Project } from '../api'
import { ErrorText, Loading } from './ui'

export function useProject(): Project {
  return useOutletContext<Project>()
}

export function useProjectId(): number {
  return Number(useParams().projectId)
}

const tabs = [
  { to: '', label: 'Still to settle', end: true },
  { to: 'timeline', label: 'Timeline' },
  { to: 'statement', label: 'Statement' },
  { to: 'tasks', label: 'Task labels' },
  { to: 'settings', label: 'Team and repository' },
]

export default function ProjectLayout() {
  const projectId = useProjectId()
  const project = useQuery({
    queryKey: ['project', projectId],
    queryFn: () => api.get<Project>(`/projects/${projectId}`),
  })

  if (project.isLoading) return <Loading />
  if (project.error || !project.data) return <ErrorText error={project.error ?? 'Project not found.'} />

  const p = project.data
  return (
    <div>
      <div className="mb-6">
        <p className="text-sm text-muted">
          {p.course ? `${p.course} · ` : ''}Due {formatDate(p.deadline)}
        </p>
        <h1 className="font-serif text-3xl">{p.name}</h1>
      </div>
      <nav className="mb-8 flex flex-wrap gap-x-6 gap-y-2 border-b border-rule text-sm">
        {tabs.map((tab) => (
          <NavLink
            key={tab.label}
            to={tab.to}
            end={tab.end}
            className={({ isActive }) =>
              `-mb-px border-b-2 pb-2 no-underline ${
                isActive ? 'border-accent font-medium text-ink' : 'border-transparent text-muted hover:text-ink'
              }`
            }
          >
            {tab.label}
          </NavLink>
        ))}
      </nav>
      <Outlet context={p} />
    </div>
  )
}
