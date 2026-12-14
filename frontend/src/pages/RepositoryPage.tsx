import { useQuery } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { api, errorKind, errorMessage, type Schemas } from '../api/client'
import { Distribution, Loading, Notice } from '../components/ui'
import { usePageTitle } from '../components/usePageTitle'
import { formatDateTime, outcomeOf, shortSha } from '../format'

export function RepositoryPage() {
  const { owner = '', name = '' } = useParams()
  const [params, setParams] = useSearchParams()
  usePageTitle(`${name} · History`)
  const repo = useQuery({ queryKey: ['repo', owner, name], queryFn: () => api.repository(owner, name) })
  const base = params.get('base') ?? ''
  const head = params.get('head') ?? ''
  const compare = useQuery({
    queryKey: ['compare', owner, name, base, head],
    queryFn: () => api.compare(owner, name, base, head),
    enabled: Boolean(base && head),
  })

  if (repo.isError) {
    return (
      <Notice kind={errorKind(repo.error)} title="This repository could not be loaded">
        <p>{errorMessage(repo.error)}</p>
      </Notice>
    )
  }
  if (!repo.data) return <Loading label="Loading repository…" />
  const data = repo.data
  const completed = data.scans.filter((s) => s.outcome === 'completed')

  return (
    <section className="stack">
      <h1 translate="no">
        {data.owner}/{data.name}
      </h1>
      <dl className="protocol">
        <div>
          <dt>Default branch</dt>
          <dd className="mono">{data.default_branch}</dd>
        </div>
        <div>
          <dt>Scans</dt>
          <dd className="num">{data.scans.length}</dd>
        </div>
      </dl>

      {data.latest_completed_scan_id && (
        <section aria-labelledby="open-title" className="stack-tight">
          <div className="result-head">
            <h2 id="open-title">Open findings</h2>
            <Link to={`/scans/${data.latest_completed_scan_id}`}>Open latest result</Link>
          </div>
          <Distribution counts={data.open_findings_by_priority} label="Open findings by priority" />
        </section>
      )}

      <ScanTable
        scans={data.scans}
        comparable={completed.length >= 2}
        base={base}
        head={head}
        onCompare={(b, h) => setParams({ base: b, head: h })}
      />
      {completed.length < 2 && (
        <p className="muted">A comparison needs two completed scans of different commits.</p>
      )}

      {compare.isError && (
        <Notice kind={errorKind(compare.error)} title="The comparison could not be loaded">
          <p>{errorMessage(compare.error)}</p>
        </Notice>
      )}
      {compare.isPending && compare.fetchStatus === 'fetching' && <Loading label="Comparing scans…" />}
      {compare.data && <CompareResult result={compare.data} />}
    </section>
  )
}

function ScanTable(props: {
  scans: Schemas['ScanListItem'][]
  comparable: boolean
  base: string
  head: string
  onCompare: (base: string, head: string) => void
}) {
  const completed = props.scans.filter((s) => s.outcome === 'completed')
  const [base, setBase] = useState(props.base || String(completed[1]?.id ?? ''))
  const [head, setHead] = useState(props.head || String(completed[0]?.id ?? ''))
  const same = base === head

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!same) props.onCompare(base, head)
  }

  return (
    <form onSubmit={submit} className="stack-tight" aria-labelledby="scans-title">
      <h2 id="scans-title">Scans</h2>
      <table className="data scans">
        <thead>
          <tr>
            <th scope="col">Scan</th>
            <th scope="col">Started</th>
            <th scope="col">Commit</th>
            <th scope="col">Result</th>
            {props.comparable && (
              <>
                <th scope="col">Before</th>
                <th scope="col">After</th>
              </>
            )}
          </tr>
        </thead>
        <tbody>
          {props.scans.map((s) => {
            const done = s.outcome === 'completed'
            return (
              <tr key={s.id}>
                <td data-label="Scan">
                  <Link to={`/scans/${s.id}`}>Scan {s.id}</Link>
                </td>
                <td data-label="Started">{formatDateTime(s.created_at)}</td>
                <td className="mono" data-label="Commit" translate="no">
                  {shortSha(s.commit_sha)}
                </td>
                <td data-label="Result">{s.outcome ? outcomeOf(s.outcome).title : s.status}</td>
                {props.comparable && (
                  <>
                    <td data-label="Before">
                      {done && (
                        <input type="radio" name="base" value={s.id} checked={base === String(s.id)}
                          onChange={() => setBase(String(s.id))} aria-label={`Scan ${s.id} as before`} />
                      )}
                    </td>
                    <td data-label="After">
                      {done && (
                        <input type="radio" name="head" value={s.id} checked={head === String(s.id)}
                          onChange={() => setHead(String(s.id))} aria-label={`Scan ${s.id} as after`} />
                      )}
                    </td>
                  </>
                )}
              </tr>
            )
          })}
        </tbody>
      </table>
      {props.comparable && (
        <p className="row-actions">
          <button type="submit" className="secondary" disabled={same}>
            Compare scans
          </button>
          {same && <span className="muted">Choose two different scans.</span>}
        </p>
      )}
    </form>
  )
}

function displayId(ref: Schemas['FindingRef']): string {
  return ref.ids[0] ?? ref.group_key
}

function CompareResult({ result }: { result: Schemas['ComparisonOut'] }) {
  const groups: [string, string, Schemas['FindingRef'][]][] = [
    ['fixed', 'Fixed', result.fixed],
    ['new', 'New', result.new],
    ['unchanged', 'Unchanged', result.unchanged],
  ]
  return (
    <section aria-labelledby="compare-title" className="stack compare">
      <h2 id="compare-title">
        Scan {result.base} → Scan {result.head}
      </h2>
      {groups.map(([key, title, refs]) => (
        <section key={key} aria-labelledby={`compare-${key}`} className={`compare-group ${key}`}>
          <h3 id={`compare-${key}`}>
            {title} ({refs.length})
          </h3>
          {refs.length === 0 ? (
            <p className="muted">None.</p>
          ) : (
            <table className="data">
              <thead>
                <tr>
                  <th scope="col">Advisory</th>
                  <th scope="col">Package</th>
                </tr>
              </thead>
              <tbody>
                {refs.map((r) => (
                  <tr key={`${r.package_name}-${r.group_key}`}>
                    <td className="mono" translate="no" title={r.ids.join(', ')}>
                      {displayId(r)}
                      {r.ids.length > 1 && <span className="muted"> +{r.ids.length - 1}</span>}
                    </td>
                    <td className="mono" translate="no">
                      {r.package_name}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      ))}
      {result.changed_packages.length > 0 && (
        <section aria-labelledby="compare-changed" className="compare-group">
          <h3 id="compare-changed">Changed packages ({result.changed_packages.length})</h3>
          <table className="data">
            <thead>
              <tr>
                <th scope="col">Package</th>
                <th scope="col">Before</th>
                <th scope="col">After</th>
              </tr>
            </thead>
            <tbody>
              {result.changed_packages.map((c) => (
                <tr key={`${c.ecosystem}-${c.name}`}>
                  <td className="mono" translate="no">
                    {c.name}
                  </td>
                  <td className="mono">{c.old_versions.join(', ')}</td>
                  <td className="mono">{c.new_versions.join(', ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </section>
  )
}
