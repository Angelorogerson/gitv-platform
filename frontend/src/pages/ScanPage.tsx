import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { api, errorKind, errorMessage, type FindingItem, type ScanSummary } from '../api/client'
import { Breadcrumbs, DependencyPath, Distribution, Loading, Notice, PriorityBadge } from '../components/ui'
import { usePageTitle } from '../components/usePageTitle'
import { formatDateTime, formatTime, outcomeOf, reasonLine, severityName, shortSha } from '../format'

const FILTERS = ['priority', 'severity', 'scope', 'direct'] as const
// Largest page the API serves (MAX_LIMIT); further pages are loaded with "Show more" (R-0).
const PAGE_SIZE = '100'
// A queued scan that has not started after this time is most likely waiting for a sleeping server (R-09).
const COLD_START_MS = 20_000

export function ScanPage() {
  const { scanId = '' } = useParams()
  const scan = useQuery({
    queryKey: ['scan', scanId],
    queryFn: () => api.scan(scanId),
    refetchInterval: (query) => (query.state.data?.status === 'finished' ? false : 2000),
  })
  const data = scan.data
  usePageTitle(data ? `${data.repository.name} · Scan ${data.id}` : 'Scan')

  if (scan.isError) {
    return (
      <Notice kind={errorKind(scan.error)} title="This scan could not be loaded">
        <p>{errorMessage(scan.error)}</p>
      </Notice>
    )
  }
  if (!data) return <Loading label="Loading scan…" />
  const owner = data.repository.owner
  const name = data.repository.name

  return (
    <section className="stack">
      <Breadcrumbs items={[{ to: `/repositories/${owner}/${name}`, label: `${owner}/${name}` }, { label: `Scan ${data.id}` }]} />
      <h1 translate="no">
        {owner}/{name}
      </h1>
      <Protocol scan={data} />
      {data.status !== 'finished' ? <Progress scan={data} /> : <Finished scan={data} />}
    </section>
  )
}

/** What was checked: commit, lockfiles, packages, time. */
function Protocol({ scan }: { scan: ScanSummary }) {
  return (
    <dl className="protocol">
      <div>
        <dt>Commit</dt>
        <dd className="mono" translate="no" title={scan.commit_sha}>
          {shortSha(scan.commit_sha)}
        </dd>
      </div>
      {scan.lockfiles.length > 0 && (
        <div>
          <dt>{scan.lockfiles.length === 1 ? 'Lockfile' : 'Lockfiles'}</dt>
          <dd className="mono" translate="no">
            {scan.lockfiles.join(', ')}
          </dd>
        </div>
      )}
      {scan.status === 'finished' && scan.outcome === 'completed' && (
        <div>
          <dt>Packages</dt>
          <dd className="num">{scan.package_count}</dd>
        </div>
      )}
      <div>
        <dt>{scan.finished_at ? 'Finished' : 'Started'}</dt>
        <dd>{formatDateTime(scan.finished_at ?? scan.created_at)}</dd>
      </div>
    </dl>
  )
}

const STEPS = [
  { status: 'queued', label: 'Waiting in queue' },
  { status: 'running', label: 'Scanning lockfiles and advisories' },
  { status: 'finished', label: 'Result' },
]

/** True once a queued scan has waited longer than COLD_START_MS. */
function useColdStart(createdAt: string, queued: boolean): boolean {
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    if (!queued) return
    const remaining = COLD_START_MS - (Date.now() - new Date(createdAt).getTime())
    const timer = setTimeout(() => setSlow(true), Math.max(0, remaining))
    return () => clearTimeout(timer)
  }, [createdAt, queued])
  return queued && slow
}

function Progress({ scan }: { scan: ScanSummary }) {
  const current = STEPS.findIndex((s) => s.status === scan.status)
  const waiting = useColdStart(scan.created_at, scan.status === 'queued')
  return (
    <div className="progress">
      <ol className="progress-steps">
        {STEPS.map((step, i) => (
          <li key={step.status} className={i < current ? 'done' : i === current ? 'current' : 'todo'}>
            {step.label}
          </li>
        ))}
      </ol>
      <p role="status" className="progress-text">
        {STEPS[current]?.label ?? scan.status}…
      </p>
      {waiting && (
        <p className="muted">
          The server may be waking up after a quiet period. This takes about a minute; the page updates by itself.
        </p>
      )}
    </div>
  )
}

function Finished({ scan }: { scan: ScanSummary }) {
  const code = scan.outcome ?? 'internal_error'
  if (code !== 'completed') {
    const result = outcomeOf(code)
    return (
      <Notice kind={result.kind} title={result.title}>
        {result.text && <p>{result.text}</p>}
        {code === 'rate_limited' && scan.rate_limit_reset_at && (
          <p>GitHub allows new requests again at {formatTime(scan.rate_limit_reset_at)}.</p>
        )}
        {scan.unsupported.length > 0 && (
          <p>
            Found but not supported yet: <span className="mono">{scan.unsupported.join(', ')}</span>
          </p>
        )}
        <p>
          <Link to="/">Scan another repository</Link>
        </p>
      </Notice>
    )
  }
  const counts = scan.findings_by_priority
  const total = ['P1', 'P2', 'P3', 'P4'].reduce((sum, p) => sum + (counts[p] ?? 0), 0)
  return (
    <>
      <div className="result-head">
        {total > 0 ? (
          <p className="result-total">
            <span className="num">{total}</span> {total === 1 ? 'finding' : 'findings'}
          </p>
        ) : (
          <p className="result-total">No known vulnerabilities</p>
        )}
        <div className="result-links">
          <a href={`/api/v1/scans/${scan.id}/report?format=md`}>Report (Markdown)</a>
          <Link to={`/repositories/${scan.repository.owner}/${scan.repository.name}`}>History</Link>
        </div>
      </div>
      {total > 0 ? (
        <Distribution counts={counts} label="Findings by priority" />
      ) : (
        <p>
          OSV.dev lists no vulnerability for the {scan.package_count} packages at commit{' '}
          <span className="mono">{shortSha(scan.commit_sha)}</span>.
        </p>
      )}
      {scan.notices.map((n, i) => (
        <Notice key={i} kind="info" title={n.lockfile ? `Note on ${n.lockfile}` : 'Note'}>
          <p>{n.detail}</p>
        </Notice>
      ))}
      {total > 0 && <FindingList scanId={String(scan.id)} total={total} />}
    </>
  )
}

function FindingList({ scanId, total }: { scanId: string; total: number }) {
  const [params, setParams] = useSearchParams()
  const query = new URLSearchParams()
  for (const key of FILTERS) {
    const value = params.get(key)
    if (value) query.set(key, value)
  }
  query.set('limit', PAGE_SIZE)
  const filtered = FILTERS.some((key) => params.get(key))
  const findings = useInfiniteQuery({
    queryKey: ['findings', scanId, query.toString()],
    queryFn: ({ pageParam }) => {
      const page = new URLSearchParams(query)
      if (pageParam) page.set('cursor', pageParam)
      return api.findings(scanId, page)
    },
    initialPageParam: '',
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })
  const items = findings.data?.pages.flatMap((p) => p.items) ?? []

  function setFilter(key: string, value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next, { replace: true })
  }

  function reset() {
    const next = new URLSearchParams(params)
    for (const key of FILTERS) next.delete(key)
    setParams(next, { replace: true })
  }

  return (
    <section className="stack-tight" aria-labelledby="findings-title">
      <h2 id="findings-title" className="visually-hidden">
        Findings
      </h2>
      <div className="filters" role="group" aria-label="Filters">
        <Select label="Priority" name="priority" value={params.get('priority')} onChange={setFilter}
          options={[['1', 'P1'], ['2', 'P2'], ['3', 'P3'], ['4', 'P4']]} />
        <Select label="Severity" name="severity" value={params.get('severity')} onChange={setFilter}
          options={[['critical', 'Critical'], ['high', 'High'], ['medium', 'Medium'], ['low', 'Low'], ['unknown', 'Unknown']]} />
        <Select label="Scope" name="scope" value={params.get('scope')} onChange={setFilter}
          options={[['prod', 'Production'], ['dev', 'Development']]} />
        <Select label="Dependency" name="direct" value={params.get('direct')} onChange={setFilter}
          options={[['true', 'Direct'], ['false', 'Transitive']]} />
        <p className="filter-count" aria-live="polite">
          {findings.data && (
            <>
              Showing <span className="num">{items.length}</span>
              {!filtered && <> of <span className="num">{total}</span></>}
              {findings.hasNextPage && '+'}
            </>
          )}
          {filtered && (
            <button type="button" className="link" onClick={reset}>
              Reset filters
            </button>
          )}
        </p>
      </div>
      {findings.isError && (
        <Notice kind={errorKind(findings.error)} title="The findings could not be loaded">
          <p>{errorMessage(findings.error)}</p>
        </Notice>
      )}
      {findings.isPending && <Loading label="Loading findings…" />}
      {findings.data && items.length === 0 && <p>No findings match these filters.</p>}
      {items.length > 0 && <FindingTable items={items} />}
      {findings.hasNextPage && (
        <p>
          <button
            type="button"
            className="secondary"
            onClick={() => void findings.fetchNextPage()}
            disabled={findings.isFetchingNextPage}
          >
            {findings.isFetchingNextPage ? 'Loading…' : 'Show more findings'}
          </button>
        </p>
      )}
    </section>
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
    <label className="field">
      <span>{props.label}</span>
      <select name={props.name} value={props.value ?? ''} onChange={(e) => props.onChange(props.name, e.target.value)}>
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
      <caption className="visually-hidden">Findings, most urgent first</caption>
      <thead>
        <tr>
          <th scope="col">Priority</th>
          <th scope="col">Package and reason</th>
          <th scope="col">Advisory</th>
          <th scope="col">Severity</th>
          <th scope="col">Fix</th>
        </tr>
      </thead>
      <tbody>
        {items.map((f) => (
          <tr key={f.id}>
            <td className="col-priority">
              <PriorityBadge value={f.priority} />
            </td>
            <td className="col-package">
              <span className="pkg">
                <strong translate="no">{f.package.name}</strong> <span className="mono muted">{f.package.version}</span>
                {f.scope === 'dev' && <span className="tag">dev</span>}
              </span>
              <span className="sub">
                <DependencyPath path={f.path} lockfile={f.lockfile} otherPaths={f.other_paths} />
              </span>
              {f.reasons.length > 0 && <span className="sub reason">{reasonLine(f.reasons)}</span>}
            </td>
            <td className="col-advisory" data-label="Advisory">
              <Link to={`/findings/${f.id}`} className="mono" translate="no">
                {f.advisory.display_id}
              </Link>
            </td>
            <td className="col-severity" data-label="Severity">
              {severityName(f.severity.level)}
              {f.severity.score != null && <span className="num muted"> {f.severity.score.toFixed(1)}</span>}
            </td>
            <td className="col-fix" data-label="Fix">
              {f.fixed_version ? <span className="mono">{f.fixed_version}</span> : <span className="muted">No fix</span>}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
