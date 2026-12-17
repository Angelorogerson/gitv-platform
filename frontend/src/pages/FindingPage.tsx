import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router'
import { api, errorKind, errorMessage, type Plan } from '../api/client'
import { Breadcrumbs, CopyBlock, DependencyPath, Icon, Loading, Notice, PriorityBadge } from '../components/ui'
import { usePageTitle } from '../components/usePageTitle'
import { RemediationPanel } from './RemediationPanel'
import { StatePanel } from './StatePanel'
import { eventLabel, formatDateTime, MEASURES, reasonRows, stateLabel } from '../format'

export function FindingPage() {
  const { findingId = '' } = useParams()
  const finding = useQuery({ queryKey: ['finding', findingId], queryFn: () => api.finding(findingId) })
  const f = finding.data
  usePageTitle(f ? `${f.advisory.display_id} in ${f.package_name}` : 'Finding')

  if (finding.isError) {
    return (
      <Notice kind={errorKind(finding.error)} title="This finding could not be loaded">
        <p>{errorMessage(finding.error)}</p>
      </Notice>
    )
  }
  if (!f) return <Loading label="Loading finding…" />
  const first = f.occurrences[0]
  const repo = `${f.repository.owner}/${f.repository.name}`

  return (
    <article className="stack">
      <Breadcrumbs
        items={[
          { to: `/repositories/${f.repository.owner}/${f.repository.name}`, label: repo },
          { to: `/scans/${f.last_seen_scan}`, label: `Scan ${f.last_seen_scan}` },
          { label: f.package_name },
        ]}
      />
      <header className="finding-head">
        <h1>
          <PriorityBadge value={f.priority} /> <span translate="no">{f.advisory.display_id}</span> in{' '}
          <span translate="no">{f.package_name}</span>
        </h1>
        {/* Advisory text is shown as plain text only (SEC-08). */}
        <p className="lead">{f.summary || 'The advisory has no summary.'}</p>
        <p className="muted">
          Status: {stateLabel(f.state)}. The status does not change the priority.
        </p>
      </header>

      <div className="finding-grid">
        <section className="fix" aria-labelledby="fix-title">
          <h2 id="fix-title">Fix</h2>
          {first && <PlanFacts plan={first.plan} displayId={f.advisory.display_id} dueDays={f.due_days} />}
          {first?.plan.command && <CopyBlock label="Command" text={first.plan.command} />}
          <p className="hint">
            “Fixed in” is the smallest version above yours that the advisory marks as no longer affected. GitV marks a
            finding as fixed only after a new scan no longer contains it.
          </p>
        </section>

        {first && (
          <section className="why" aria-labelledby="why-title">
            <h2 id="why-title">Why this priority</h2>
            <table className="calc">
              <caption className="visually-hidden">Priority calculation, base first, then adjustments</caption>
              <tbody>
                {reasonRows(first.reasons).map((row, i) => (
                  <tr key={row.key}>
                    <th scope="row">
                      {row.label}
                      {row.detail && <span className="calc-detail">{row.detail}</span>}
                    </th>
                    <td>
                      {i === 0 && <span className="visually-hidden">base </span>}
                      {row.value}
                    </td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr>
                  <th scope="row">Result</th>
                  <td>
                    <PriorityBadge value={first.priority} />
                  </td>
                </tr>
              </tfoot>
            </table>
            {f.occurrences.length > 1 && (
              <p className="hint">
                Calculated for <span className="mono">{first.lockfile}</span>. Other lockfiles are listed below with
                their own priority.
              </p>
            )}
          </section>
        )}
      </div>

      <section aria-labelledby="where-title">
        <h2 id="where-title">Where it is used</h2>
        <table className="data">
          <thead>
            <tr>
              <th scope="col">Lockfile</th>
              <th scope="col">Path</th>
              <th scope="col">Version</th>
              <th scope="col">Fixed in</th>
              <th scope="col">Priority</th>
            </tr>
          </thead>
          <tbody>
            {f.occurrences.map((o, i) => (
              <tr key={i}>
                <td className="mono" data-label="Lockfile">
                  {o.lockfile}
                </td>
                <td data-label="Path">
                  <DependencyPath path={o.path} lockfile={o.lockfile} otherPaths={o.other_paths} />
                </td>
                <td className="mono" data-label="Version">
                  {o.version}
                </td>
                <td data-label="Fixed in">
                  {o.fixed_version ? <span className="mono">{o.fixed_version}</span> : <span className="muted">None</span>}
                </td>
                <td data-label="Priority">
                  <PriorityBadge value={o.priority} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <StatePanel finding={f} suggestedMeasure={first?.plan.measure} />

      <RemediationPanel finding={f} owner={f.repository.owner} name={f.repository.name} />

      <Drafts findingId={findingId} />

      <section aria-labelledby="ids-title">
        <h2 id="ids-title">Identifiers</h2>
        <ul className="ids">
          {f.links.map((l) => (
            <li key={l.id}>
              <a href={l.url} rel="noreferrer noopener" className="mono" translate="no">
                {l.id}
                <Icon name="external" />
              </a>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="history-title">
        <h2 id="history-title">History</h2>
        {f.history.length === 0 ? (
          <p className="muted">No events recorded yet.</p>
        ) : (
          <table className="data">
            <thead>
              <tr>
                <th scope="col">Time</th>
                <th scope="col">By</th>
                <th scope="col">Event</th>
              </tr>
            </thead>
            <tbody>
              {f.history.map((h, i) => (
                <tr key={i}>
                  <td data-label="Time">{formatDateTime(h.at)}</td>
                  <td data-label="By">{h.actor}</td>
                  <td data-label="Event">
                    {eventLabel(h.type)}
                    {h.old_value && h.new_value && (
                      <span className="muted">
                        {' '}
                        {h.type === 'state_changed'
                          ? `${stateLabel(h.old_value)} → ${stateLabel(h.new_value)}`
                          : `${h.old_value} → ${h.new_value}`}
                      </span>
                    )}
                    {h.reason && <span className="history-reason">{h.reason}</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </article>
  )
}

/** The plan of the most urgent occurrence (FR-RW-05). */
function PlanFacts({ plan, displayId, dueDays }: { plan: Plan; displayId: string; dueDays: number | null }) {
  const others = plan.resolved.filter((id) => id !== displayId)
  const open = plan.unresolved.filter((id) => id !== displayId)
  return (
    <dl className="facts">
      <dt>Measure</dt>
      <dd>{MEASURES[plan.measure] ?? plan.measure}</dd>
      <dt>Update to</dt>
      <dd>
        {plan.candidate ? (
          <>
            <span className="mono" translate="no">
              {plan.package} {plan.candidate}
            </span>
            {plan.major_update && <span className="tag tag-warn">major update</span>}
          </>
        ) : (
          'No fixed version is known yet.'
        )}
      </dd>
      {plan.parent && (
        <>
          <dt>Through</dt>
          <dd>
            <span className="mono" translate="no">
              {plan.parent}
            </span>
            , the package that pulls <span className="mono">{plan.package}</span> in
          </dd>
        </>
      )}
      {others.length > 0 && (
        <>
          <dt>Also fixes</dt>
          <dd className="mono" translate="no">
            {others.join(', ')}
          </dd>
        </>
      )}
      {open.length > 0 && (
        <>
          <dt>Not fixed by this</dt>
          <dd className="mono" translate="no">
            {open.join(', ')}
          </dd>
        </>
      )}
      <dt>Fix within</dt>
      <dd>{dueDays ? `${dueDays} days` : 'No deadline (P4)'}</dd>
    </dl>
  )
}

/** Issue and pull request text from fixed templates (FR-RW-06), ready to copy. */
function Drafts({ findingId }: { findingId: string }) {
  const drafts = useQuery({ queryKey: ['drafts', findingId], queryFn: () => api.drafts(findingId) })
  return (
    <section aria-labelledby="drafts-title" className="stack-tight">
      <h2 id="drafts-title">Drafts</h2>
      <p className="muted">
        Text for an issue and a pull request in your repository. Package names and advisory text are set as code, so
        GitHub shows them without links or mentions.
      </p>
      {drafts.isPending && <Loading label="Loading drafts…" />}
      {drafts.isError && (
        <Notice kind={errorKind(drafts.error)} title="The drafts could not be loaded">
          <p>{errorMessage(drafts.error)}</p>
        </Notice>
      )}
      {drafts.data && (
        <div className="drafts">
          <CopyBlock label="Issue" title={drafts.data.issue.title} text={drafts.data.issue.body} />
          {drafts.data.pull_request ? (
            <CopyBlock label="Pull request" title={drafts.data.pull_request.title} text={drafts.data.pull_request.body} />
          ) : (
            <p className="muted">No pull request draft: there is no fixed version yet.</p>
          )}
        </div>
      )}
    </section>
  )
}
