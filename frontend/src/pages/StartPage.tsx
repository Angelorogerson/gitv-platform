import { useMutation } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { useNavigate } from 'react-router'
import { api, errorMessage } from '../api/client'
import { ErrorBox } from '../components/Layout'

// Replaced by the two demo repositories once they are public (VITE_EXAMPLE_REPOS).
const EXAMPLES = (import.meta.env.VITE_EXAMPLE_REPOS ?? 'https://github.com/pallets/flask,https://github.com/mozilla/pdf.js')
  .split(',')
  .map((u: string) => u.trim())
  .filter(Boolean)

export function StartPage() {
  const [url, setUrl] = useState('')
  const navigate = useNavigate()
  const mutation = useMutation({
    mutationFn: api.createScan,
    onSuccess: (scan) => navigate(`/scans/${scan.id}`),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    mutation.mutate(url.trim())
  }

  return (
    <section>
      <h1>Scan a public GitHub repository</h1>
      <p className="lead">
        GitV reads the lockfiles (package-lock.json, uv.lock, requirements.txt), checks every package against OSV and
        tells you what to fix first.
      </p>
      <form onSubmit={submit} className="scan-form">
        <label htmlFor="repo-url">Repository URL</label>
        <div className="row">
          <input
            id="repo-url"
            name="url"
            type="url"
            required
            maxLength={300}
            placeholder="https://github.com/owner/name"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
          <button type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? 'Starting…' : 'Scan'}
          </button>
        </div>
      </form>
      <p className="examples">
        Try:{' '}
        {EXAMPLES.map((example: string) => (
          <button key={example} type="button" className="link" onClick={() => setUrl(example)}>
            {example.replace('https://github.com/', '')}
          </button>
        ))}
      </p>
      {mutation.isError && <ErrorBox message={errorMessage(mutation.error)} />}
      <p className="muted small">
        Public repositories only. Up to 5 scans per hour per visitor and 200 per day in total. A commit that was
        already scanned opens the existing result.
      </p>
    </section>
  )
}
