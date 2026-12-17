import type { components } from './schema'

export type Schemas = components['schemas']
export type ScanSummary = Schemas['ScanSummary']
export type FindingItem = Schemas['FindingItem']
export type FindingPage = Schemas['FindingPage']
export type FindingDetail = Schemas['FindingDetail']
export type Comparison = Schemas['ComparisonOut']
export type RepositoryOverview = Schemas['RepositoryOverview']
export type Reason = Schemas['Reason']
export type Plan = Schemas['PlanOut']
export type Drafts = Schemas['DraftsOut']
export type Me = Schemas['MeOut']
export type SessionStatus = Schemas['SessionOut']
export type TransitionIn = Schemas['TransitionIn']
export type TransitionOut = Schemas['TransitionOut']
export type Remediation = Schemas['RemediationOut']

export interface Problem {
  status: number
  code: string
  detail: string
  reset_at?: string | null
  field?: string | null
  login_available?: boolean
}

export class ApiError extends Error {
  readonly problem: Problem
  constructor(problem: Problem) {
    super(problem.detail)
    this.problem = problem
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    ...init,
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      ...(init?.headers as Record<string, string> | undefined),
    },
  })
  if (!response.ok) {
    let problem: Problem = { status: response.status, code: 'error', detail: response.statusText }
    try {
      const body = (await response.json()) as Partial<Problem>
      problem = {
        status: response.status,
        code: body.code ?? 'error',
        detail: body.detail ?? problem.detail,
        reset_at: body.reset_at ?? null,
        field: body.field ?? null,
        login_available: body.login_available,
      }
    } catch {
      // body was not JSON; keep the status text
    }
    throw new ApiError(problem)
  }
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

/** Writing calls send the session's CSRF token (SEC-07, AK-06.4). */
function writing(csrf: string, body?: unknown): RequestInit {
  return {
    method: 'POST',
    headers: { 'X-CSRF-Token': csrf },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  }
}

export const api = {
  createScan: (url: string) =>
    request<ScanSummary>('/scans', { method: 'POST', body: JSON.stringify({ url }) }),
  scan: (id: string) => request<ScanSummary>(`/scans/${encodeURIComponent(id)}`),
  findings: (id: string, query: URLSearchParams) =>
    request<FindingPage>(`/scans/${encodeURIComponent(id)}/findings?${query.toString()}`),
  finding: (id: string) => request<FindingDetail>(`/findings/${encodeURIComponent(id)}`),
  drafts: (id: string) => request<Drafts>(`/findings/${encodeURIComponent(id)}/drafts`),
  repository: (owner: string, name: string) =>
    request<RepositoryOverview>(`/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(name)}`),
  me: () => request<Me>('/me'),
  session: () => request<SessionStatus>('/auth/session'),
  logout: (csrf: string) => request<undefined>('/auth/logout', writing(csrf)),
  transition: (id: string, body: TransitionIn, csrf: string) =>
    request<TransitionOut>(`/findings/${encodeURIComponent(id)}/transitions`, writing(csrf, body)),
  remediation: (findingId: string) =>
    request<Remediation | null>(`/findings/${encodeURIComponent(findingId)}/remediation`),
  startRemediation: (findingId: string, confirmMajor: boolean, csrf: string) =>
    request<Remediation>(
      `/findings/${encodeURIComponent(findingId)}/remediations`,
      writing(csrf, { confirm_major: confirmMajor }),
    ),
  refreshRemediation: (id: number, csrf: string) =>
    request<Remediation>(`/remediations/${id}/refresh`, writing(csrf)),
  compare: (owner: string, name: string, base: string, head: string) =>
    request<Comparison>(
      `/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(name)}/compare?base=${encodeURIComponent(base)}&head=${encodeURIComponent(head)}`,
    ),
}

const MESSAGES: Record<string, string> = {
  invalid_repository_url: 'Please enter a public GitHub URL like https://github.com/owner/name.',
  not_found_or_private: 'Repository not found. GitV only scans public repositories.',
  rate_limit_exceeded: 'You started too many scans this hour. Please try again later.',
  daily_limit_exceeded: 'GitV reached its daily scan limit. Please try again tomorrow.',
  queue_full: 'Too many scans are waiting right now. Please try again in a minute.',
  rate_limited: 'GitHub is limiting requests right now. Please try again later.',
  repository_host_unavailable: 'GitHub is not reachable right now.',
  not_authenticated: 'Your session has ended. Please sign in again.',
  csrf_failed: 'The page is out of date. Please reload it and try again.',
  installation_required:
    'Only the owner of this repository can change its findings, and only with the GitV App installed on it.',
  installation_unavailable: 'Changing findings is not available on this GitV instance yet.',
  invalid_transition: 'This status change is not allowed from the current status.',
  state_conflict: 'Someone changed this finding in the meantime. The page now shows the current status.',
  measure_not_automatic: 'GitV opens pull requests only for direct dependencies with a fixed version.',
  major_update_needs_confirmation: 'This update is a new major version. Confirm it to continue.',
  remediation_active: 'An update for this finding is already in progress.',
  branch_exists: 'The branch for this update already exists in the repository.',
  pull_request_exists: 'A pull request for this update already exists.',
  workflow_missing:
    'The repository has no gitv-remediate.yml workflow yet. Add it to the default branch first.',
  app_permission_missing: 'The GitV App is missing a permission for this step. Check its installation.',
  refresh_too_soon: 'GitV checks GitHub at most every 30 seconds. Please wait a moment.',
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.problem.code === 'validation_error' && error.problem.field) return error.problem.detail
    const message = MESSAGES[error.problem.code] ?? error.problem.detail
    const reset = error.problem.reset_at ? new Date(error.problem.reset_at) : null
    if (error.problem.code === 'rate_limited' && reset && !Number.isNaN(reset.getTime())) {
      return `${message} GitHub allows new requests again at ${reset.toLocaleTimeString()}.`
    }
    return message
  }
  return 'GitV did not answer. Check your connection and try again.'
}

const WAITING = new Set([
  'rate_limited',
  'rate_limit_exceeded',
  'daily_limit_exceeded',
  'queue_full',
  'repository_host_unavailable',
  'refresh_too_soon',
])

/** "wait" for limits and unavailable services the visitor did not cause, "error" otherwise. */
export function errorKind(error: unknown): 'wait' | 'error' {
  return error instanceof ApiError && WAITING.has(error.problem.code) ? 'wait' : 'error'
}
