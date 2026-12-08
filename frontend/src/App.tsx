import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, Navigate, Route, Routes, useLocation, useSearchParams } from 'react-router-dom'
import { api, type User } from './api'
import { Loading } from './components/ui'
import ProjectLayout from './components/ProjectLayout'
import AuthPage from './pages/AuthPage'
import JoinPage from './pages/JoinPage'
import ProjectsPage from './pages/ProjectsPage'
import SettlePage from './pages/SettlePage'
import TimelinePage from './pages/TimelinePage'
import EvidencePage from './pages/EvidencePage'
import AddEvidencePage from './pages/AddEvidencePage'
import TasksPage from './pages/TasksPage'
import StatementPage from './pages/StatementPage'
import SettingsPage from './pages/SettingsPage'

export function useMe() {
  return useQuery({ queryKey: ['me'], queryFn: () => api.get<User>('/auth/me') })
}

function TopBar({ user }: { user: User }) {
  const queryClient = useQueryClient()
  async function signOut() {
    await api.post('/auth/logout')
    queryClient.clear()
    window.location.assign('/login')
  }
  return (
    <header className="border-b border-rule bg-paper">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-3">
        <Link to="/" className="font-serif text-lg no-underline">
          GroupProof
        </Link>
        <div className="flex items-center gap-4 text-sm text-muted">
          <span>{user.name}</span>
          <button onClick={signOut} className="hover:text-ink">
            Sign out
          </button>
        </div>
      </div>
    </header>
  )
}

function AfterSignIn() {
  const [params] = useSearchParams()
  const next = params.get('next')
  const safe = next && next.startsWith('/') && !next.startsWith('//') && next !== '/login'
  return <Navigate to={safe ? next : '/'} replace />
}

export default function App() {
  const me = useMe()
  const location = useLocation()

  if (me.isLoading) {
    return (
      <div className="p-8">
        <Loading />
      </div>
    )
  }

  if (!me.data) {
    return (
      <Routes>
        <Route path="/login" element={<AuthPage />} />
        <Route path="*" element={<Navigate to={`/login?next=${encodeURIComponent(location.pathname)}`} replace />} />
      </Routes>
    )
  }

  return (
    <>
      <TopBar user={me.data} />
      <main className="mx-auto max-w-5xl px-6 py-8">
        <Routes>
          <Route path="/" element={<ProjectsPage />} />
          <Route path="/login" element={<AfterSignIn />} />
          <Route path="/join/:token" element={<JoinPage />} />
          <Route path="/projects/:projectId" element={<ProjectLayout />}>
            <Route index element={<SettlePage />} />
            <Route path="timeline" element={<TimelinePage />} />
            <Route path="evidence/new" element={<AddEvidencePage />} />
            <Route path="evidence/:evidenceId" element={<EvidencePage />} />
            <Route path="tasks" element={<TasksPage />} />
            <Route path="statement" element={<StatementPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
          <Route path="*" element={<p className="text-muted">Page not found.</p>} />
        </Routes>
      </main>
    </>
  )
}
