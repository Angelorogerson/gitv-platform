import { useQuery } from '@tanstack/react-query'
import { Link, useParams, useSearchParams } from 'react-router'
import { api, errorMessage, type FindingItem, type ScanSummary } from '../api/client'
import { ErrorBox, PriorityBadge } from '../components/Layout'
import { OUTCOMES, severityLabel } from '../format'

const FILTERS = ['priority', 'severity', 'scope', 'direct'] as const

export function ScanPage() {
  const { scanId = '' } = useParams()
  const scan = useQuery({
    queryKey: ['scan', scanId],
    queryFn: () => api.scan(scanId),
    refetchInterval: (query) => (query.state.data?.status === 'finished' ? false : 2000),
  })

  if (scan.isError) return <ErrorBox message={errorMessage(scan.error)} />
  if (!scan.data) return <p aria-busy="true" role="status">Loading…</p>
  const data = scan.data
  const repo = `${data.repository.owner}/${data.repository.name}`

  return (
    <section>
      <h1>{repo}</h1>
      <p className="meta">
        Commit <code>{data.commit_sha.slice(0, 12)}</code>
        {data.finished_at && <> · finished {new Date(data.finished_at).toLocaleString()}</>}
      </p>
      {data.status !== 'finished' ? (
        <p role="status" className="status">
          {data.status === 'queued' ? 'Waiting in queue…' : 'Scanning lockfiles and advisories…'}
        </p>
      ) : (
        <Finished scan={data} />
      )}
    </section>
  )
}

function Finished({ scan }: { scan: ScanSummary }) {
  const outcome = scan.outcome ?? 'internal_error'
  if (outcome !== 'completed') {
    return (
      <div role="status" className="status">
        <p>{OUTCOMES[outcome] ?? outcome}.</p>
        {outcome === 'rate_limited' && scan.rate_limit_reset_at && (
          <p>GitHub allows new requests again at {new Date(scan.rate_limit_reset_at).toLocaleTimeString()}.</p>
        )}
        {scan.unsupported.length > 0 && <p>Not supported yet: {scan.unsupported.join(', ')}</p>}
        <Link to="/">Scan another repository</Link>
      </div>
    )
  }
  const counts = scan.findings_by_priority
  return (
    <>
      <dl className="summary">
        <div>
          <dt>Packages</dt>
          <dd>{scan.package_count}</dd>
        </div>
        {['P1', 'P2', 'P3', 'P4'].map((p) => (
          <div key={p}>
            <dt>{p}</dt>
            <dd>{counts[p] ?? 0}</dd>
          </div>
        ))}
      </dl>
      <p className="meta">
        Lockfiles: {scan.lockfiles.join(', ')} ·{' '}
        <a href={`/api/v1/scans/${scan.id}/report?format=md`}>Report (Markdown)</a> ·{' '}
        <Link to={`/repositories/${scan.repository.owner}/${scan.repository.name}`}>History</Link>
      </p>
      {scan.notices.length > 0 && (
        <ul className="notices">
          {scan.notices.map((n, i) => (
            <li key={i}>{n.detail}</li>
          ))}
        </ul>
      )}
      <FindingList scanId={String(scan.id)} />
    </>
  )
}

function FindingList({ scanId }: { scanId: string }) {
  const [params, setParams] = useSearchParams()
  const query = new URLSearchParams()
  for (const key of FILTERS) {
    const value = params.get(key)
    if (value) query.set(key, value)
  }
  query.set('limit', '100')
  const findings = useQuery({
    queryKey: ['findings', scanId, query.toString()],
    queryFn: () => api.findings(scanId, query),
  })

  function setFilter(key: string, value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next, { replace: true })
  }

  return (
    <>
      <div className="filters" role="group" aria-label="Filters">
        <Select label="Priority" name="priority" value={params.get('priority')} onChange={setFilter}
          options={[['1', 'P1'], ['2', 'P2'], ['3', 'P3'], ['4', 'P4']]} />
        <Select label="Severity" name="severity" value={params.get('severity')} onChange={setFilter}
          options={[['critical', 'Critical'], ['high', 'High'], ['medium', 'Medium'], ['low', 'Low'], ['unknown', 'Unknown']]} />
        <Select label="Scope" name="scope" value={params.get('scope')} onChange={setFilter}
          options={[['prod', 'Production'], ['dev', 'Development']]} />
        <Select label="Dependency" name="direct" value={params.get('direct')} onChange={setFilter}
          options={[['true', 'Direct'], ['false', 'Transitive']]} />
      </div>
      {findings.isError && <ErrorBox message={errorMessage(findings.error)} />}
      {findings.data && findings.data.items.length === 0 && <p>No findings match these filters.</p>}
      {findings.data && findings.data.items.length > 0 && <FindingTable items={findings.data.items} />}
    </>
  )
}

function Select(props: {
  label: string
  name: string
  value: string | null
  options: [string, string][]
  onChange: (name: string, value: string) => void
}) {
  return (
    <label>
      {props.label}
      <select value={props.value ?? ''} onChange={(e) => props.onChange(props.name, e.target.value)}>
        <option value="">All</option>
        {props.options.map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
    </label>
  )
}

function FindingTable({ items }: { items: FindingItem[] }) {
  return (
    <table className="findings">
      <thead>
        <tr>
          <th scope="col">Priority</th>
          <th scope="col">Package</th>
          <th scope="col">Advisory</th>
          <th scope="col">Severity</th>
          <th scope="col">Fixed in</th>
          <th scope="col">Path</th>
        </tr>
      </thead>
      <tbody>
        {items.map((f) => (
          <tr key={f.id}>
            <td>
              <PriorityBadge value={f.priority} />
            </td>
            <td>
              {f.package.name} <span className="muted">{f.package.version}</span>
              {f.scope === 'dev' && <span className="tag">dev</span>}
            </td>
            <td>
              <Link to={`/findings/${f.id}`}>{f.advisory.display_id}</Link>
            </td>
            <td>{severityLabel(f.severity.level, f.severity.score)}</td>
            <td>{f.fixed_version ?? <span className="muted">none</span>}</td>
            <td className="path">
              {f.path.length > 0 ? f.path.join(' › ') : <span className="muted">listed in {f.lockfile}</span>}
              {f.other_paths > 0 && <span className="muted"> (+{f.other_paths} more)</span>}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
