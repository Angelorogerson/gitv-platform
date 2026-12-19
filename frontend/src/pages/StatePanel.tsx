import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useId, useState, type FormEvent } from 'react'
import { useLocation } from 'react-router'
import { api, ApiError, errorKind, errorMessage, type FindingDetail, type TransitionIn } from '../api/client'
import { Notice } from '../components/ui'
import { loginHref, useSession } from '../components/session'
import { MEASURES, stateLabel } from '../format'

type Target = TransitionIn['target']
type Measure = NonNullable<TransitionIn['measure']>

const MAX_RISK_DAYS = 180 // FR-RW-02

/** What a state needs besides the target (FR-RW-02, "Pflichtangabe"). */
const NEEDS: Partial<Record<Target, 'measure' | 'risk' | 'reason' | 'pull_request'>> = {
  remediation_planned: 'measure',
  accepted_risk: 'risk',
  false_positive: 'reason',
  change_proposed: 'pull_request',
}

function isoDay(date: Date): string {
  return date.toISOString().slice(0, 10)
}

/**
 * Change the finding's status (AP-5.6). The allowed targets come from the API (11): the
 * frontend never computes them. Without sign-in the panel explains what is needed.
 */
export function StatePanel({ finding, suggestedMeasure }: { finding: FindingDetail; suggestedMeasure?: string }) {
  const location = useLocation()
  const session = useSession()
  const client = useQueryClient()
  const ids = useId()
  const targets = finding.allowed_targets as Target[]
  const [target, setTarget] = useState<Target | ''>('')
  const [measure, setMeasure] = useState<Measure>((suggestedMeasure as Measure) ?? 'update_direct')
  const [reason, setReason] = useState('')
  const [expiresOn, setExpiresOn] = useState('')
  const [pullRequest, setPullRequest] = useState('')

  const change = useMutation({
    mutationFn: (body: TransitionIn) => api.transition(String(finding.id), body, session.me?.csrf_token ?? ''),
    onSuccess: () => {
      setTarget('')
      setReason('')
      setExpiresOn('')
      setPullRequest('')
      return client.invalidateQueries({ queryKey: ['finding', String(finding.id)] })
    },
    onError: (error) => {
      if (error instanceof ApiError && error.problem.code === 'state_conflict') {
        return client.invalidateQueries({ queryKey: ['finding', String(finding.id)] })
      }
    },
  })

  const lastRisk = [...finding.history].reverse().find((h) => h.new_value === 'accepted_risk')
  const riskUntil =
    finding.state === 'accepted_risk' && typeof lastRisk?.refs.expires_on === 'string' ? lastRisk.refs.expires_on : null
  const today = new Date()
  const latest = new Date(today.getTime() + MAX_RISK_DAYS * 86_400_000)
  const needs = target ? NEEDS[target] : undefined

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!target) return
    const body: TransitionIn = { target }
    if (needs === 'measure') body.measure = measure
    if (needs === 'risk' || needs === 'reason') body.reason = reason
    if (needs === 'risk') body.expires_on = expiresOn
    if (needs === 'pull_request') body.pull_request = Number(pullRequest)
    change.mutate(body)
  }

  return (
    <section aria-labelledby={`${ids}-title`} className="stack-tight state-panel">
      <h2 id={`${ids}-title`}>Status</h2>
      <p>
        Current status: <strong>{stateLabel(finding.state)}</strong>
        {riskUntil && <> until {riskUntil}. GitV reopens the finding after that date or if its severity rises.</>}
      </p>
      {targets.length === 0 ? (
        <p className="muted">GitV changes this status itself after the next scan or check.</p>
      ) : session.loading ? null : !session.me ? (
        <p className="muted">
          {session.loginAvailable ? (
            <>
              <a href={loginHref(location.pathname)}>Sign in with GitHub</a> to change the status. Only the owner of
              the repository can change it, with the GitV App installed.
            </>
          ) : (
            'Changing the status needs sign-in with GitHub, which this GitV instance does not offer yet.'
          )}
        </p>
      ) : (
        <form onSubmit={submit} className="state-form" aria-describedby={`${ids}-hint`}>
          <fieldset>
            <legend>New status</legend>
            {targets.map((t) => (
              <label key={t} className="choice">
                <input type="radio" name="target" value={t} checked={target === t} onChange={() => setTarget(t)} />
                {stateLabel(t)}
              </label>
            ))}
          </fieldset>
          {needs === 'measure' && (
            <label className="field">
              Measure
              <select value={measure} onChange={(e) => setMeasure(e.target.value as Measure)}>
                {Object.entries(MEASURES).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
          )}
          {(needs === 'risk' || needs === 'reason') && (
            <label className="field">
              Reason
              <textarea required maxLength={2000} rows={3} value={reason} onChange={(e) => setReason(e.target.value)} />
            </label>
          )}
          {needs === 'risk' && (
            <label className="field">
              Accept until (at most {MAX_RISK_DAYS} days)
              <input
                type="date"
                required
                min={isoDay(new Date(today.getTime() + 86_400_000))}
                max={isoDay(latest)}
                value={expiresOn}
                onChange={(e) => setExpiresOn(e.target.value)}
              />
            </label>
          )}
          {needs === 'pull_request' && (
            <label className="field">
              Pull request number
              <input
                type="number"
                required
                min={1}
                inputMode="numeric"
                value={pullRequest}
                onChange={(e) => setPullRequest(e.target.value)}
              />
            </label>
          )}
          <p id={`${ids}-hint`} className="hint">
            Every change is recorded in the history with your GitHub login.
          </p>
          <div>
            <button type="submit" className="primary" disabled={!target || change.isPending}>
              Change status
            </button>
          </div>
          {change.isError && (
            <Notice kind={errorKind(change.error)} title="The status was not changed">
              <p>{errorMessage(change.error)}</p>
            </Notice>
          )}
        </form>
      )}
    </section>
  )
}
