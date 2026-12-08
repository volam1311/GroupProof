import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react'

type Variant = 'primary' | 'secondary' | 'quiet' | 'danger'

const variants: Record<Variant, string> = {
  primary: 'bg-accent text-white hover:bg-[#184d3c] disabled:bg-[#8aa79b]',
  secondary: 'border border-rule bg-white text-ink hover:border-[#c9c3b8] disabled:text-muted',
  quiet: 'text-accent hover:underline disabled:text-muted',
  danger: 'border border-rule bg-white text-danger hover:border-danger',
}

export function Button({
  variant = 'primary',
  className = '',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  const padding = variant === 'quiet' ? 'px-0 py-1' : 'px-3.5 py-2'
  return (
    <button
      className={`${padding} rounded-md text-sm font-medium transition-colors disabled:cursor-not-allowed ${variants[variant]} ${className}`}
      {...props}
    />
  )
}

export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-muted">{hint}</span>}
    </label>
  )
}

const control =
  'w-full rounded-md border border-rule bg-white px-3 py-2 text-sm outline-none placeholder:text-[#a9a49a] focus:border-accent focus:ring-2 focus:ring-accent-soft'

export function Input(props: InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={`${control} ${props.className ?? ''}`} />
}

export function Textarea(props: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea {...props} className={`${control} leading-relaxed ${props.className ?? ''}`} />
}

export function Select(props: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={`${control} ${props.className ?? ''}`} />
}

export function ErrorText({ error }: { error: unknown }) {
  if (!error) return null
  const message = error instanceof Error ? error.message : String(error)
  return <p className="text-sm text-danger">{message}</p>
}

export function PageTitle({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <h1 className="font-serif text-2xl">{title}</h1>
      {children}
    </div>
  )
}

export function Panel({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-lg border border-rule bg-white p-5 ${className}`}>{children}</section>
}

export function SectionHeading({ children }: { children: ReactNode }) {
  return <h2 className="mb-3 font-serif text-lg">{children}</h2>
}

const LABEL_STYLE: Record<string, [string, string]> = {
  source_verified: ['GitHub recorded', 'bg-accent-soft text-accent'],
  manually_submitted: ['Manually submitted', 'bg-[#eeebe5] text-ink'],
  suggested: ['Suggestion waiting', 'bg-warn-soft text-warn'],
  team_confirmed: ['Team confirmed', 'bg-accent-soft text-accent'],
  disputed: ['Correction open', 'bg-[#f7e4e4] text-danger'],
}

export function EvidenceLabel({ label }: { label: string }) {
  const [text, style] = LABEL_STYLE[label] ?? [label, 'bg-[#eeebe5]']
  return <span className={`rounded px-1.5 py-0.5 text-xs font-medium ${style}`}>{text}</span>
}

export function Loading() {
  return <p className="text-sm text-muted">Loading…</p>
}
