import type { Reason } from './api/client'

const SEVERITY: Record<string, string> = {
  critical: 'Critical',
  high: 'High',
  medium: 'Medium',
  low: 'Low',
  unknown: 'Unknown',
}

export function severityLabel(level: string, score: number | null | undefined): string {
  const name = SEVERITY[level] ?? level
  return score != null ? `${name} (${score.toFixed(1)})` : name
}

function signed(delta: number): string {
  return delta > 0 ? `+${delta}` : String(delta)
}

/** Human-readable reason, built only from structured data (FR-PR-02). */
export function reasonText(reason: Reason): string {
  const p = reason.params as Record<string, unknown>
  switch (reason.key) {
    case 'severity': {
      const origin = p.method ? ` (${String(p.method)}${p.source ? ` from ${String(p.source)}` : ''})` : ''
      return `Severity ${severityLabel(String(p.level ?? 'unknown'), p.score as number | null)}${origin}: base P${String(p.base ?? '')}`
    }
    case 'dependency':
      return `${p.direct ? 'Direct' : 'Transitive'} dependency: ${signed(reason.delta)}`
    case 'scope':
      return `${p.scope === 'dev' ? 'Development only' : 'Used in production'}: ${signed(reason.delta)}`
    case 'fix':
      return p.available
        ? `Fix available (${String(p.version)}): ${signed(reason.delta)}`
        : `No fix available: ${signed(reason.delta)}`
    default:
      return `${String(reason.key)}: ${signed(reason.delta)}`
  }
}

export const OUTCOMES: Record<string, string> = {
  completed: 'Scan completed',
  no_supported_manifests: 'No supported lockfile found',
  not_found_or_private: 'Repository not found or not public',
  rate_limited: 'GitHub rate limit reached',
  repository_host_unavailable: 'GitHub was not reachable',
  advisory_source_unavailable: 'Advisory source OSV was not reachable',
  internal_error: 'Internal error',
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

export function stateLabel(state: string): string {
  return STATES[state] ?? state
}
