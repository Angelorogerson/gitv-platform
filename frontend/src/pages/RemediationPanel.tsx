import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useId, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router'
import { api, errorKind, errorMessage, type FindingDetail, type Remediation } from '../api/client'
import { loginHref, useSession } from '../components/session'
import { Notice } from '../components/ui'
import { formatDateTime } from '../format'

/** Steps shown to the user, in order (FR-CV-01 to FR-CV-05). */
const STEPS = [
  { key: 'workflow', label: 'Update workflow in your repository' },
  { key: 'pull_request', label: 'Pull request opened by GitV' },
  { key: 'checks', label: 'Checks of the pull request' },
  { key: 'branch_scan', label: 'Scan of the pull request commit' },
  { key: 'merge', label: 'Merged by you' },
  { key: 'default_scan', label: 'Scan of the default branch' },
] as const

/** How many of STEPS are done for a given remediation step. */
const DONE: Record<string, number> = {
  dispatched: 0,
  branch_pushed: 1,
  pull_request_open: 2,
  verified_on_branch: 4,
  merged: 5,
  fixed: 6,
}

const FINISHED = new Set(['fixed', 'failed', 'closed'])

function doneCount(r: Remediation): number {
  if (r.step !== 'failed' && r.step !== 'closed') return DONE[r.step] ?? 0
  // a failed attempt stops at the step that failed
  if (r.pr_number == null) return 0
  if (r.validation === 'failed' || r.validation === 'no_checks') return 2
  return r.branch_scan_id != null ? 3 : 2
}

function checkLabel(c: Remediation['checks'][number]): string {
  if (c.status !== 'completed') return 'running'
  return c.conclusion ?? 'unknown'
}

function secondsUntil(iso: string | null | undefined, now: number): number {
  if (!iso) return 0
  return Math.max(0, Math.ceil((new Date(iso).getTime() - now) / 1000))
}

/**
 * Automatic update through the GitV App (AP-6.6, US-09, US-10). Shown when the plan is
 * update_direct with a fixed version, or when an attempt exists.
 */
export function RemediationPanel({ finding, owner, name }: { finding: FindingDetail; owner: string; name: string }) {
  const location = useLocation()
  const session = useSession()
  const client = useQueryClient()
  const ids = useId()
  const findingId = String(finding.id)
  const plan = finding.occurrences[0]?.plan
  const [confirmMajor, setConfirmMajor] = useState(false)
  const [now, setNow] = useState(() => Date.now())
  const autoRefreshed = useRef(false)

  const latest = useQuery({ queryKey: ['remediation', findingId], queryFn: () => api.remediation(findingId) })
  const remediation = latest.data ?? null

  const settle = (data: Remediation) => {
    client.setQueryData(['remediation', findingId], data)
    return client.invalidateQueries({ queryKey: ['finding', findingId] })
  }
  const start = useMutation({
    mutationFn: () => api.startRemediation(findingId, confirmMajor, session.me?.csrf_token ?? ''),
    onSuccess: (data) => {
      autoRefreshed.current = true // the run needs a moment to appear; the user checks later
      return settle(data)
    },
  })
  const refresh = useMutation({
    mutationFn: (id: number) => api.refreshRemediation(id, session.me?.csrf_token ?? ''),
    onSuccess: settle,
  })

  const active = remediation != null && !FINISHED.has(remediation.step)
  const wait = secondsUntil(remediation?.next_refresh_at, now)

  // FR-CV-02: read GitHub once when the page opens, then only on request.
  useEffect(() => {
    if (!active || !session.me || autoRefreshed.current || wait > 0 || !remediation) return
    autoRefreshed.current = true
    refresh.mutate(remediation.id)
  }, [active, session.me, wait, remediation, refresh])

  useEffect(() => {
    if (wait <= 0) return
    const timer = window.setTimeout(() => setNow(Date.now()), 1000)
    return () => window.clearTimeout(timer)
  }, [wait, now])

  const automatic = plan?.measure === 'update_direct' && plan.candidate != null
  if (!automatic && remediation == null) return null
  const canStart =
    automatic && !active && ['open', 'triaged', 'remediation_planned'].includes(finding.state)

  return (
    <section aria-labelledby={`${ids}-title`} className="stack-tight remediation">
      <h2 id={`${ids}-title`}>Automatic update</h2>
      {remediation && <Progress remediation={remediation} owner={owner} name={name} />}
      {remediation && (
        <div className="result-links">
          <a href={`/api/v1/remediations/${remediation.id}/report?format=md`}>
            Remediation report (Markdown)
          </a>
          <a href={`/api/v1/remediations/${remediation.id}/report`}>JSON</a>
        </div>
      )}

      {active && session.me && (
        <div className="remediation-actions">
          <button
            type="button"
            className="secondary"
            disabled={refresh.isPending || wait > 0}
            onClick={() => refresh.mutate(remediation.id)}
          >
            {refresh.isPending ? 'Checking GitHub…' : 'Check again'}
          </button>
          <span className="muted" aria-live="polite">
            {wait > 0 ? `Possible again in ${wait} s` : ''}
          </span>
        </div>
      )}
      {refresh.isError && (
        <Notice kind={errorKind(refresh.error)} title="GitHub was not checked">
          <p>{errorMessage(refresh.error)}</p>
        </Notice>
      )}

      {canStart && plan && (
        <>
          <p>
            GitV can start a workflow in your repository that updates{' '}
            <span translate="no">
              {finding.package_name} {plan.installed}
            </span>{' '}
            to{' '}
            <span translate="no">{plan.candidate}</span> and then open a pull request. Your CI runs on it, and the
            finding becomes Fixed only after your merge and a new scan.
          </p>
          {session.loading ? null : !session.me ? (
            <p className="muted">
              {session.loginAvailable ? (
                <>
                  <a href={loginHref(location.pathname)}>Sign in with GitHub</a> to start the update. The repository
                  needs the GitV App and the workflow <code>gitv-remediate.yml</code>.
                </>
              ) : (
                'Automatic updates need sign-in with GitHub, which this GitV instance does not offer yet.'
              )}
            </p>
          ) : (
            <form
              className="state-form"
              onSubmit={(event) => {
                event.preventDefault()
                start.mutate()
              }}
            >
              {plan.major_update && (
                <label className="choice">
                  <input type="checkbox" checked={confirmMajor} onChange={(e) => setConfirmMajor(e.target.checked)} />
                  {plan.candidate} is a new major version and may need code changes. Open the pull request anyway.
                </label>
              )}
              <div>
                <button
                  type="submit"
                  className="primary"
                  disabled={start.isPending || (plan.major_update && !confirmMajor)}
                >
                  {remediation ? 'Try the update again' : 'Open update pull request'}
                </button>
              </div>
              {start.isError && (
                <Notice kind={errorKind(start.error)} title="The update was not started">
                  <p>{errorMessage(start.error)}</p>
                </Notice>
              )}
            </form>
          )}
        </>
      )}
    </section>
  )
}

function Progress({ remediation: r, owner, name }: { remediation: Remediation; owner: string; name: string }) {
  const done = doneCount(r)
  const stopped = r.step === 'failed' || r.step === 'closed'
  return (
    <div className="stack-tight">
      <p>
        <span translate="no">
          {r.package} {r.installed_version} → {r.target_version}
        </span>{' '}
        on branch <code translate="no">{r.branch}</code>, started {formatDateTime(r.created_at)}.
      </p>
      {r.step === 'verified_on_branch' && (
        <p className="tag verified">Verified on branch: checks passed and the finding is gone there. Merge to finish.</p>
      )}
      {r.step === 'fixed' && <p className="tag verified">Fixed and confirmed on the default branch.</p>}
      <ol className="fix-steps">
        {STEPS.map((step, index) => {
          const state = index < done ? 'done' : index === done && stopped ? 'stopped' : index === done ? 'current' : 'todo'
          return (
            <li key={step.key} className={`fix-step fix-${state}`}>
              <span className="fix-mark" aria-hidden="true">
                {state === 'done' ? '✓' : state === 'stopped' ? '×' : index + 1}
              </span>
              <span>
                {step.label}
                <span className="visually-hidden">
                  {' '}
                  ({state === 'todo' ? 'not yet' : state})
                </span>
                {step.key === 'workflow' && r.workflow_run_url && (
                  <>
                    {' · '}
                    <a href={r.workflow_run_url}>run</a>
                  </>
                )}
                {step.key === 'pull_request' && r.pr_url && (
                  <>
                    {' · '}
                    <a href={r.pr_url}>#{r.pr_number}</a>
                  </>
                )}
              </span>
            </li>
          )
        })}
      </ol>
      {r.checks.length > 0 && (
        <table className="checks">
          <caption>Checks at {r.head_sha?.slice(0, 7)}</caption>
          <thead>
            <tr>
              <th scope="col">Check</th>
              <th scope="col">Result</th>
            </tr>
          </thead>
          <tbody>
            {r.checks.map((c) => (
              <tr key={c.name}>
                <th scope="row">{c.url ? <a href={c.url}>{c.name}</a> : c.name}</th>
                <td>{checkLabel(c)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {r.failure && (
        <Notice
          kind={r.step === 'closed' ? 'info' : 'error'}
          title={r.step === 'closed' ? 'Pull request closed' : 'The update did not work'}
        >
          <p>
            {r.failure.detail}
            {r.failure.url && (
              <>
                {' '}
                <a href={r.failure.url}>Details on GitHub</a>
              </>
            )}
          </p>
        </Notice>
      )}
      {r.after_scan_id != null && r.step === 'fixed' && (
        <p>
          <Link to={`/repositories/${owner}/${name}?base=${r.before_scan_id}&head=${r.after_scan_id}`}>
            Compare before and after
          </Link>
        </p>
      )}
    </div>
  )
}
