import type { Reason } from './api/client'

const SEVERITY: Record<string, string> = {
  critical: 'Critical',
  high: 'High',
  medium: 'Medium',
  low: 'Low',
  unknown: 'Unknown',
}

export function severityName(level: string): string {
  return SEVERITY[level] ?? level
}

export function severityLabel(level: string, score: number | null | undefined): string {
  const name = severityName(level)
  return score != null ? `${name} ${score.toFixed(1)}` : name
}

/** Signed delta with a real minus sign; zero is shown as ±0. */
export function signed(delta: number): string {
  if (delta > 0) return `+${delta}`
  if (delta < 0) return `−${Math.abs(delta)}`
  return '±0'
}

export interface ReasonRow {
  key: string
  label: string
  detail?: string
  value: string
}

/**
 * The priority as a calculation in the fixed order of FR-PR-05, built only from
 * structured data (FR-PR-02). The first row is the base, the others are adjustments.
 */
export function reasonRows(reasons: Reason[]): ReasonRow[] {
  return reasons.map((reason) => {
    const p = reason.params as Record<string, unknown>
    switch (reason.key) {
      case 'severity': {
        const method = p.method ? String(p.method) : null
        const source = p.source ? String(p.source) : null
        return {
          key: reason.key,
          label: `Severity ${severityLabel(String(p.level ?? 'unknown'), p.score as number | null)}`,
          detail: method ? `${method}${source ? ` from ${source}` : ''}` : undefined,
          value: `P${String(p.base ?? '?')}`,
        }
      }
      case 'dependency':
        return {
          key: reason.key,
          label: p.direct ? 'Direct dependency' : 'Transitive dependency',
          value: signed(reason.delta),
        }
      case 'scope':
        return {
          key: reason.key,
          label: p.scope === 'dev' ? 'Development only' : 'Used in production',
          value: signed(reason.delta),
        }
      case 'fix':
        return {
          key: reason.key,
          label: p.available ? `Fix available (${String(p.version)})` : 'No fix available',
          value: signed(reason.delta),
        }
      default:
        return { key: reason.key, label: String(reason.key), value: signed(reason.delta) }
    }
  })
}

const SHORT: Record<string, (p: Record<string, unknown>) => string> = {
  dependency: (p) => (p.direct ? 'direct' : 'transitive'),
  scope: (p) => (p.scope === 'dev' ? 'dev only' : 'production'),
  fix: (p) => (p.available ? 'fix available' : 'no fix'),
}

/** One-line form of the calculation for the finding list: base and non-zero adjustments. */
export function reasonLine(reasons: Reason[]): string {
  const base = reasons.find((r) => r.key === 'severity')
  if (!base) return ''
  const parts = [`P${String((base.params as Record<string, unknown>).base ?? '?')} base`]
  for (const r of reasons) {
    if (r.key === 'severity' || r.delta === 0) continue
    const short = SHORT[r.key]?.(r.params as Record<string, unknown>) ?? r.key
    parts.push(`${signed(r.delta)} ${short}`)
  }
  return parts.length === 1 ? `${parts[0]}, no adjustment` : parts.join(', ')
}

const DATE_TIME = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short' })
const TIME = new Intl.DateTimeFormat('en-GB', { timeStyle: 'short' })

export function formatDateTime(iso: string): string {
  const date = new Date(iso)
  return Number.isNaN(date.getTime()) ? iso : DATE_TIME.format(date)
}

export function formatTime(iso: string): string {
  const date = new Date(iso)
  return Number.isNaN(date.getTime()) ? iso : TIME.format(date)
}

export function shortSha(sha: string): string {
  return sha.slice(0, 12)
}

export type NoticeKind = 'info' | 'wait' | 'error'

export interface Outcome {
  title: string
  text: string
  kind: NoticeKind
}

export const OUTCOMES: Record<string, Outcome> = {
  completed: { title: 'Scan completed', text: '', kind: 'info' },
  no_supported_manifests: {
    title: 'No supported lockfile found',
    text: 'GitV reads package-lock.json, uv.lock and requirements.txt.',
    kind: 'info',
  },
  not_found_or_private: {
    title: 'Repository not found or not public',
    text: 'GitV only scans public GitHub repositories. Check the spelling of owner and name.',
    kind: 'error',
  },
  rate_limited: {
    title: 'GitHub rate limit reached',
    text: 'GitHub is not answering GitV for a while. This is not caused by your repository.',
    kind: 'wait',
  },
  repository_host_unavailable: {
    title: 'GitHub was not reachable',
    text: 'Start the scan again in a few minutes.',
    kind: 'wait',
  },
  advisory_source_unavailable: {
    title: 'Advisory source OSV was not reachable',
    text: 'GitV could not check the packages, so this scan has no result. It does not mean that there are no findings.',
    kind: 'error',
  },
  internal_error: {
    title: 'Internal error',
    text: 'The scan stopped because of an error in GitV. Start it again later.',
    kind: 'error',
  },
}

export function outcomeOf(code: string): Outcome {
  return OUTCOMES[code] ?? { title: code, text: '', kind: 'error' }
}

const STATES: Record<string, string> = {
  open: 'Open',
  triaged: 'Triaged',
  remediation_planned: 'Remediation planned',
  change_proposed: 'Change proposed',
  validation_running: 'Validation running',
  fixed: 'Fixed',
  accepted_risk: 'Accepted risk',
  false_positive: 'False positive',
}

export const MEASURES: Record<string, string> = {
  update_direct: 'Update the direct dependency',
  update_parent: 'Update the package that pulls it in',
  no_fix_monitor: 'No fix yet: monitor the advisory',
  manual: 'Manual measure',
}

export function stateLabel(state: string): string {
  return STATES[state] ?? state
}

const EVENTS: Record<string, string> = {
  finding_detected: 'Finding detected',
  priority_changed: 'Priority changed',
  scan_finished: 'Scan finished',
  state_changed: 'Status changed',
  remediation_started: 'Update started',
  remediation_step: 'Update progress',
}

export function eventLabel(type: string): string {
  if (EVENTS[type]) return EVENTS[type]
  const text = type.replace(/_/g, ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

/** Repository owner and name from a GitHub URL, or null. */
export function repoFromUrl(url: string): { owner: string; name: string } | null {
  const match = /^https:\/\/github\.com\/([^/\s]+)\/([^/\s]+?)\/?$/.exec(url.trim())
  return match ? { owner: match[1], name: match[2] } : null
}
