import { useState, type FormEvent } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api, type User } from '../api'
import { Button, ErrorText, Field, Input } from '../components/ui'

export default function AuthPage() {
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [params] = useSearchParams()

  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const user =
        mode === 'login'
          ? await api.post<User>('/auth/login', { email, password })
          : await api.post<User>('/auth/signup', { name, email, password })
      queryClient.setQueryData(['me'], user)
      const next = params.get('next')
      navigate(next && next.startsWith('/') && next !== '/login' ? next : '/', { replace: true })
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto grid min-h-screen max-w-4xl items-center gap-12 px-6 py-12 md:grid-cols-2">
      <div>
        <p className="font-serif text-3xl leading-snug">GroupProof</p>
        <p className="mt-4 max-w-sm leading-relaxed text-muted">
          A contribution statement your team checks before you hand it in. It links to the pull requests, reviews, and documents behind each section.
        </p>
        <p className="mt-4 max-w-sm text-sm leading-relaxed text-muted">
          It does not score anyone, and it does not count commits.
        </p>
      </div>
      <form onSubmit={submit} className="space-y-4 rounded-lg border border-rule bg-white p-6">
        <h1 className="font-serif text-xl">{mode === 'login' ? 'Sign in' : 'Create an account'}</h1>
        {mode === 'signup' && (
          <Field label="Your name" hint="Shown on the statement.">
            <Input value={name} onChange={(e) => setName(e.target.value)} required autoComplete="name" />
          </Field>
        )}
        <Field label="Email">
          <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
        </Field>
        <Field label="Password" hint={mode === 'signup' ? 'At least 8 characters.' : undefined}>
          <Input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={mode === 'signup' ? 8 : undefined}
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
          />
        </Field>
        <ErrorText error={error} />
        <Button type="submit" disabled={busy} className="w-full">
          {mode === 'login' ? 'Sign in' : 'Create account'}
        </Button>
        <p className="text-center text-sm text-muted">
          {mode === 'login' ? 'New here? ' : 'Already have an account? '}
          <button
            type="button"
            className="text-accent hover:underline"
            onClick={() => {
              setMode(mode === 'login' ? 'signup' : 'login')
              setError(null)
            }}
          >
            {mode === 'login' ? 'Create an account' : 'Sign in'}
          </button>
        </p>
      </form>
    </div>
  )
}
