import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'
import { api, errorMessage } from '../api/client'
import { ErrorBox, PriorityBadge } from '../components/Layout'
import { reasonText, severityLabel, stateLabel } from '../format'

export function FindingPage() {
  const { findingId = '' } = useParams()
  const finding = useQuery({ queryKey: ['finding', findingId], queryFn: () => api.finding(findingId) })
  if (finding.isError) return <ErrorBox message={errorMessage(finding.error)} />
  if (!finding.data) return <p aria-busy="true">Loading…</p>
  const f = finding.data
  const first = f.occurrences[0]

  return (
    <article>
      <p className="meta">
        <Link to={`/scans/${f.last_seen_scan}`}>
          ← {f.repository.owner}/{f.repository.name}
        </Link>
      </p>
      <h1>
        <PriorityBadge value={f.priority} /> {f.advisory.display_id} in {f.package_name}
      </h1>
      {/* Advisory text is shown as plain text only (SEC-08). */}
      <p className="summary-text">{f.summary || 'No summary provided by the advisory.'}</p>
      <dl className="facts">
        <dt>Severity</dt>
        <dd>
          {severityLabel(f.severity.level, f.severity.score)}
          {f.severity.method && (
            <span className="muted">
              {' '}
              · {f.severity.method}
              {f.severity.source && <> from {f.severity.source}</>}
            </span>
          )}
        </dd>
        <dt>Fixed in</dt>
        <dd>
          {first?.fixed_version ?? 'no fixed version known'}
          <span className="muted small block">
            "Fixed in" is the smallest version above yours that the advisory marks as no longer affected. GitV marks a
            finding as Fixed only after a new scan no longer contains it.
          </span>
        </dd>
        <dt>Fix within</dt>
        <dd>{f.due_days ? `${f.due_days} days` : 'no deadline (P4)'}</dd>
        <dt>Identifiers</dt>
        <dd>
          {f.links.map((l) => (
            <a key={l.id} href={l.url} rel="noreferrer noopener" className="id-link">
              {l.id}
            </a>
          ))}
        </dd>
      </dl>
      {first && (
        <section>
          <h2>Why this priority</h2>
          <ul>
            {first.reasons.map((r) => (
              <li key={r.key}>{reasonText(r)}</li>
            ))}
            <li className="muted">Status: {stateLabel(f.state)} (does not change the priority)</li>
          </ul>
        </section>
      )}
      <section>
        <h2>Where it is used</h2>
        <table className="findings">
          <thead>
            <tr>
              <th scope="col">Version</th>
              <th scope="col">Lockfile</th>
              <th scope="col">Path</th>
              <th scope="col">Fixed in</th>
              <th scope="col">Priority</th>
            </tr>
          </thead>
          <tbody>
            {f.occurrences.map((o, i) => (
              <tr key={i}>
                <td>{o.version}</td>
                <td>{o.lockfile}</td>
                <td className="path">
                  {o.path.length > 0 ? o.path.join(' › ') : <span className="muted">listed in {o.lockfile}</span>}
                  {o.other_paths > 0 && <span className="muted"> (+{o.other_paths} more)</span>}
                </td>
                <td>{o.fixed_version ?? <span className="muted">none</span>}</td>
                <td>
                  <PriorityBadge value={o.priority} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section>
        <h2>History</h2>
        <ol className="history">
          {f.history.map((h, i) => (
            <li key={i}>
              {new Date(h.at).toLocaleString()} · {h.type.replace(/_/g, ' ')}
              {h.old_value && h.new_value && (
                <>
                  {' '}
                  ({h.old_value} → {h.new_value})
                </>
              )}
            </li>
          ))}
        </ol>
      </section>
    </article>
  )
}
