import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Navigate, useNavigate, useParams } from 'react-router-dom'
import { api, formatDate, type Project } from '../api'
import { Button, ErrorText, Loading, Panel } from '../components/ui'

type Preview = { project_name: string; course: string | null; invited_by: string; expires_at: string; already_member: boolean }

export default function JoinPage() {
  const { token } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const preview = useQuery({ queryKey: ['invite', token], queryFn: () => api.get<Preview>(`/invitations/${token}`) })
  const accept = useMutation({
    mutationFn: () => api.post<Project>(`/invitations/${token}/accept`),
    onSuccess: (project) => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      navigate(`/projects/${project.id}/settings`)
    },
  })

  if (preview.isLoading) return <Loading />
  if (preview.error) return <ErrorText error={preview.error} />
  const p = preview.data!
  if (p.already_member) return <Navigate to="/" replace />

  return (
    <Panel className="mx-auto max-w-lg">
      <p className="text-sm text-muted">{p.invited_by} invited you to</p>
      <h1 className="mt-1 font-serif text-2xl">{p.project_name}</h1>
      {p.course && <p className="text-sm text-muted">{p.course}</p>}
      <p className="mt-4 text-sm leading-relaxed">
        Joining lets you see the evidence that names you, add work GitHub cannot see, and check your own section of the statement before the team exports it.
      </p>
      <p className="mt-2 text-xs text-muted">This link expires on {formatDate(p.expires_at)}.</p>
      <div className="mt-5 flex items-center gap-3">
        <Button onClick={() => accept.mutate()} disabled={accept.isPending}>
          Join the project
        </Button>
        <ErrorText error={accept.error} />
      </div>
    </Panel>
  )
}
