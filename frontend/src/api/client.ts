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

export interface Problem {
  status: number
  code: string
  detail: string
  reset_at?: string | null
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
    headers: { Accept: 'application/json', ...(init?.body ? { 'Content-Type': 'application/json' } : {}) },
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
      }
    } catch {
      // body was not JSON; keep the status text
    }
    throw new ApiError(problem)
  }
  return (await response.json()) as T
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
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const message = MESSAGES[error.problem.code] ?? error.problem.detail
    const reset = error.problem.reset_at ? new Date(error.problem.reset_at) : null
    if (error.problem.code === 'rate_limited' && reset && !Number.isNaN(reset.getTime())) {
      return `${message} GitHub allows new requests again at ${reset.toLocaleTimeString()}.`
    }
    return message
  }
  return 'GitV did not answer. Check your connection and try again.'
}

const WAITING = new Set(['rate_limited', 'rate_limit_exceeded', 'daily_limit_exceeded', 'queue_full', 'repository_host_unavailable'])

/** "wait" for limits and unavailable services the visitor did not cause, "error" otherwise. */
export function errorKind(error: unknown): 'wait' | 'error' {
  return error instanceof ApiError && WAITING.has(error.problem.code) ? 'wait' : 'error'
}
