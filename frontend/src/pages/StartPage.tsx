import { useMutation, useQuery } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api, errorKind, errorMessage } from '../api/client'
import { Distribution, Notice } from '../components/ui'
import { usePageTitle } from '../components/usePageTitle'
import { formatDateTime, repoFromUrl, shortSha } from '../format'

// The two demo repositories, set as a build argument in the Dockerfile.
const EXAMPLES = (import.meta.env.VITE_EXAMPLE_REPOS ?? 'https://github.com/pallets/flask,https://github.com/mozilla/pdf.js')
  .split(',')
  .map((u: string) => u.trim())
  .filter(Boolean)

const STEPS: { name: string; text: string; planned?: boolean }[] = [
  { name: 'Detect', text: 'GitV reads the lockfiles at one commit and checks every package against OSV.dev.' },
  { name: 'Prioritize', text: 'Each finding gets P1 to P4 from four rules, and the page shows the calculation.' },
  { name: 'Remediate', text: 'A plan, the pull request text and the update in your repository.', planned: true },
  { name: 'Verify', text: 'CI checks and a new scan show that the finding is gone.', planned: true },
]

export function StartPage() {
  usePageTitle(null)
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
    <div className="start">
      <section className="start-intro" aria-labelledby="start-title">
        <h1 id="start-title">Find vulnerable dependencies in a public GitHub repository</h1>
        <p className="lead">
          GitV reads the lockfiles at one commit, checks every package against OSV.dev and orders the findings by what
          to fix first, with the reason for each priority.
        </p>
        <form onSubmit={submit} className="scan-form">
          <label htmlFor="repo-url">Repository URL</label>
          <div className="row">
            <input
              id="repo-url"
              name="url"
              type="url"
              inputMode="url"
              autoComplete="off"
              spellCheck={false}
              required
              maxLength={300}
              placeholder="https://github.com/owner/name"
              aria-describedby="repo-url-hint"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
            />
            <button type="submit" className="primary" disabled={mutation.isPending}>
              {mutation.isPending ? 'Starting…' : 'Scan repository'}
            </button>
          </div>
          <p id="repo-url-hint" className="hint">
            Public repositories only. Reads package-lock.json, uv.lock and requirements.txt. Up to 5&nbsp;scans per
            hour per visitor; a commit that was already scanned opens the existing result.
          </p>
        </form>
        {mutation.isError && (
          <Notice
            kind={errorKind(mutation.error)}
            title={errorKind(mutation.error) === 'wait' ? 'The scan could not start yet' : 'The scan could not start'}
          >
            <p>{errorMessage(mutation.error)}</p>
            {errorKind(mutation.error) === 'wait' && <p>The example results below are available in the meantime.</p>}
          </Notice>
        )}
      </section>

      <section className="examples" aria-labelledby="examples-title">
        <h2 id="examples-title">Example results</h2>
        <p className="muted">Demo repositories with known vulnerable packages. Their last scan opens without waiting.</p>
        <ul className="example-list">
          {EXAMPLES.map((example: string) => (
            <Example key={example} url={example} onUse={setUrl} />
          ))}
        </ul>
      </section>

      <section className="how" aria-labelledby="how-title">
        <h2 id="how-title">How GitV works</h2>
        <ol className="steps">
          {STEPS.map((step) => (
            <li key={step.name}>
              <span className="step-name">{step.name}</span>
              <span className="step-text">
                {step.text}
                {step.planned && <span className="tag">planned</span>}
              </span>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}

function Example({ url, onUse }: { url: string; onUse: (url: string) => void }) {
  const repo = repoFromUrl(url)
  const overview = useQuery({
    queryKey: ['repo', repo?.owner, repo?.name],
    queryFn: () => api.repository(repo?.owner ?? '', repo?.name ?? ''),
    enabled: repo !== null,
    retry: false,
  })
  const name = repo ? `${repo.owner}/${repo.name}` : url
  const scanId = overview.data?.latest_completed_scan_id
  const latest = overview.data?.scans.find((s) => s.id === scanId)
  const loading = repo !== null && overview.isPending

  return (
    <li className="example">
      <span className="example-name mono" translate="no">
        {name}
      </span>
      {loading && <span className="muted">Loading…</span>}
      {overview.data && scanId && latest ? (
        <>
          <span className="example-meta muted">
            Commit <span className="mono">{shortSha(latest.commit_sha)}</span>,{' '}
            {formatDateTime(latest.finished_at ?? latest.created_at)}
          </span>
          <Distribution counts={overview.data.open_findings_by_priority} label={`Open findings in ${name}`} />
          <Link to={`/scans/${scanId}`} className="example-open">
            Open result
          </Link>
        </>
      ) : (
        !loading && (
          <>
            <span className="example-meta muted">Not scanned yet.</span>
            <button type="button" className="secondary example-open" onClick={() => onUse(url)}>
              Use this URL
            </button>
          </>
        )
      )}
    </li>
  )
}
